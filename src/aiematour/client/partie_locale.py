"""Adaptateur local de ``PartieClient`` : le solo contre l'IA, dans le processus.

Il possède son ``GestionnaireParties`` et sa session, fait avancer la simulation
par pas fixes dans ``mettre_a_jour`` et fournit la vue par le même chemin que le
futur client réseau (sérialiseur, puis ``vue_depuis_snapshot``) : le rendu est
identique dans les deux modes.

C'est le seul module du client, avec les contrôles et la boucle en transition
(étape 1), à connaître le gestionnaire de parties local. Les poses sont jugées
au début du tick, comme sur le serveur : ``poser`` ne rend jamais de verdict.
"""

from __future__ import annotations

import logging

from aiematour.client.partie_client import (
    EtatConnexion,
    StatutConnexion,
    refus_connexion_indisponible,
)
from aiematour.client.vue import VueJeu, parametres_depuis_dict, vue_depuis_snapshot
from aiematour.commun.actions import ResultatAction
from aiematour.commun.timing import AccumulateurDePas
from aiematour.server.game_manager import (
    AccesRefuse,
    GestionnaireParties,
    PartieInconnue,
)
from aiematour.server.moteur.rules import Regles
from aiematour.server.serializer import parametres_partie_vers_dict, serialiser_snapshot

log = logging.getLogger(__name__)


class PartieLocale:
    def __init__(
        self,
        difficulte: str = "normal",
        regles: Regles | None = None,
        *,
        seed: int | None = None,
    ) -> None:
        self._gestionnaire = GestionnaireParties()
        self._session = self._gestionnaire.creer(difficulte, regles=regles, seed=seed)
        self._parametres = parametres_depuis_dict(
            self._session.camp,
            parametres_partie_vers_dict(self._session.partie, self._session.camp),
        )
        self._accumulateur = AccumulateurDePas()
        self._resultats: list[ResultatAction] = []
        self._ferme = False
        self._tick_de_la_vue: int | None = None
        self._vue: VueJeu
        self._rafraichir_vue()

    # -- Contrat ---------------------------------------------------------------

    def mettre_a_jour(self, ecoule: float) -> None:
        if self._ferme or not ecoule > 0:  # ignore 0, négatif et NaN
            return
        for _ in range(self._accumulateur.pas_dus(ecoule)):
            self._gestionnaire.avancer(self._session.partie_id)
        self._collecter_resultats()
        self._rafraichir_vue()

    def vue(self) -> VueJeu:
        return self._vue

    def poser(self, nom: str, x: float, y: float) -> None:
        if self._ferme:
            self._resultats.append(refus_connexion_indisponible(self.connexion))
            return
        session = self._session
        try:
            self._gestionnaire.programmer_poser(
                session.partie_id, session.owner_token, nom, x, y
            )
            if session.partie.etat != "en_cours":
                # Plus aucun tick à venir : le moteur juge (et refuse) tout de
                # suite, sinon la pose resterait en file sans résultat.
                with session.verrou:
                    self._gestionnaire.appliquer_actions(session)
                self._collecter_resultats()
        except (AccesRefuse, PartieInconnue):
            log.warning("Pose impossible : la session locale n'existe plus")
            self._ferme = True
            self._resultats.append(refus_connexion_indisponible(self.connexion))

    def retirer_resultats(self) -> list[ResultatAction]:
        resultats, self._resultats = self._resultats, []
        return resultats

    @property
    def connexion(self) -> StatutConnexion:
        etat = EtatConnexion.FERMEE if self._ferme else EtatConnexion.CONNECTEE
        return StatutConnexion(etat)

    def fermer(self) -> None:
        if self._ferme:
            return
        self._ferme = True
        self._gestionnaire.detruire(self._session.partie_id)

    # -- Interne ---------------------------------------------------------------

    def _collecter_resultats(self) -> None:
        for pose in self._session.retirer_poses_executees():
            self._resultats.append(pose.resultat)

    def _rafraichir_vue(self) -> None:
        """Recalcule la vue seulement si la simulation a avancé (20 Hz, pas 60 fps)."""
        session = self._session
        with session.verrou:
            if session.tick != self._tick_de_la_vue:
                snapshot = serialiser_snapshot(session, seq=1, pour_camp=session.camp)
                self._vue = vue_depuis_snapshot(self._parametres, snapshot)
                self._tick_de_la_vue = session.tick

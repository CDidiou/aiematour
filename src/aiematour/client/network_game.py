"""Adaptateur réseau de ``PartieClient`` : une partie jouée sur un serveur.

``PartieReseau`` traduit les messages du protocole (reçus par une
``LiaisonServeur``) en ce que le client graphique attend : une ``VueJeu``, des
résultats de pose et un statut de connexion. Le client n'y voit ni socket, ni
``seq``, ni ``action_id``.

Rôles :

- **Vue** : ``debut_partie`` fixe les paramètres statiques de la partie ; chaque
  ``snapshot`` devient une ``VueJeu`` absolue, rangée dans un tampon temporel
  (``client/tampon.py``) qui affiche l'état avec un léger retard, interpolé entre
  les deux snapshots voisins. Pendant une coupure, la dernière vue reste
  affichée (le rendu ne se vide pas).
- **Poses** : ``poser`` envoie une ``action`` avec un ``action_id`` neuf et
  garde la demande en attente jusqu'à son ``action_result``. Le serveur étant
  idempotent par ``action_id``, une pose sans réponse est renvoyée telle quelle
  après une reprise de liaison : elle ne peut pas être exécutée deux fois.
- **Trous de séquence** : la liaison signale le trou ; l'adaptateur demande un
  ``resync_request`` (une seule fois jusqu'au snapshot qui répond) et renvoie
  les poses en attente.
- **Statut** : ``CONNEXION`` jusqu'à la première vue, ``CONNECTEE`` ensuite,
  ``RECONNEXION`` pendant les nouvelles tentatives, ``FERMEE`` en fin
  définitive avec un message lisible.

Hors périmètre ici : le parcours salon (créer, rejoindre, prêt), porté par
``SessionDuel`` (``client/session_duel.py``), qui ne lui transmet que les messages de jeu.

Tout se passe dans ``mettre_a_jour`` (fil de la boucle graphique) : la liaison
ne fait que ranger les messages dans une file.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections import OrderedDict
from typing import Any

from pydantic import ValidationError

from aiematour.client.buffer import RETARD_DEFAUT, TamponTemporel
from aiematour.client.game_client import (
    CODE_CONNEXION_INDISPONIBLE,
    EtatConnexion,
    StatutConnexion,
    refus_connexion_indisponible,
)
from aiematour.client.link import (
    LiaisonReprise,
    LiaisonServeur,
    MessageRecu,
    RuptureSequence,
)
from aiematour.client.view import (
    ParametresVue,
    VueJeu,
    construire_vue,
    parametres_depuis_debut,
)
from aiematour.common.actions import ResultatAction
from aiematour.common.messages import DebutPartiePayload, EtatPublic
from aiematour.common.protocol import ErreurProtocole
from aiematour.common.timing import DT, MAX_RATTRAPAGE

log = logging.getLogger(__name__)

# Le serveur n'envoie qu'un code ; le texte affiché au joueur est ici.
MESSAGES_REFUS = {
    "partie_terminee": "La partie est terminée.",
    "personnage_inconnu": "Personnage inconnu.",
    "position_invalide": "Le placement est hors de votre zone.",
    "energie_insuffisante": "Énergie insuffisante.",
    "partie_suspendue": "La partie est suspendue : un joueur est déconnecté.",
    "action_id_reutilise": "Pose refusée par le serveur.",
    "partie_inconnue": "Cette partie n'existe plus.",
    "partie_non_demarree": "La partie n'a pas encore commencé.",
    "non_identifie": "Connexion non identifiée.",
}


def _refus(code: str) -> ResultatAction:
    return ResultatAction(
        False, code, MESSAGES_REFUS.get(code, f"Pose refusée ({code}).")
    )


class PartieReseau:
    def __init__(
        self,
        liaison: LiaisonServeur,
        *,
        intervalle_resync: float = 1.0,
        retard_ticks: float = RETARD_DEFAUT,
    ) -> None:
        self._liaison = liaison
        self._tampon = TamponTemporel(retard_ticks)
        self._intervalle_resync = intervalle_resync  # entre deux demandes, en secondes
        self._dernier_resync = float("-inf")
        self._ferme = False
        self._parametres: ParametresVue | None = None
        self._partie_id: str | None = None
        self._vue: VueJeu | None = None
        self._dernier_tick: int | None = None
        # action_id -> (personnage, x, y), dans l'ordre des poses
        self._en_attente: OrderedDict[str, tuple[str, float, float]] = OrderedDict()
        self._resultats: list[ResultatAction] = []
        self._liaison_morte_traitee = False
        self._silence = 0.0  # secondes écoulées sans nouveau snapshot

    # -- PartieClient ----------------------------------------------------------------

    def mettre_a_jour(self, ecoule: float) -> None:
        if self._ferme:
            return
        for evenement in self._liaison.recevoir():
            if isinstance(evenement, MessageRecu):
                self._traiter(evenement.message)
            elif isinstance(evenement, RuptureSequence):
                self._resynchroniser(evenement)
            elif isinstance(evenement, LiaisonReprise):
                self._renvoyer_en_attente()
        if ecoule > 0:  # un temps négatif ou nul est ignoré ; une veille est plafonnée
            self._tampon.avancer(min(ecoule, MAX_RATTRAPAGE) / DT)
            self._silence += min(ecoule, MAX_RATTRAPAGE)
        self._vue = self._tampon.vue()
        if (
            self._liaison.statut.etat is EtatConnexion.FERMEE
            and not self._liaison_morte_traitee
        ):
            self._liaison_morte_traitee = True
            self._refuser_en_attente(CODE_CONNEXION_INDISPONIBLE)

    def vue(self) -> VueJeu | None:
        return self._vue

    def poser(self, nom: str, x: float, y: float) -> None:
        statut = self.connexion
        if statut.etat is not EtatConnexion.CONNECTEE or self._partie_id is None:
            self._resultats.append(refus_connexion_indisponible(statut))
            return
        action_id = uuid.uuid4().hex
        try:
            parti = self._envoyer_pose(action_id, nom, x, y)
        except ErreurProtocole:  # NaN, nom hors format : jamais d'exception
            log.warning("Pose impossible à encoder : %r (%r, %r)", nom, x, y)
            parti = False
        if not parti:
            self._resultats.append(refus_connexion_indisponible(self.connexion))
            return
        self._en_attente[action_id] = (nom, x, y)

    def retirer_resultats(self) -> list[ResultatAction]:
        resultats, self._resultats = self._resultats, []
        return resultats

    @property
    def connexion(self) -> StatutConnexion:
        if self._ferme:
            return StatutConnexion(EtatConnexion.FERMEE)
        statut = self._liaison.statut
        if statut.etat is EtatConnexion.CONNECTEE and self._vue is None:
            return StatutConnexion(EtatConnexion.CONNEXION, "En attente de la partie")
        return statut

    def fermer(self) -> None:
        if self._ferme:
            return
        self._ferme = True
        self._liaison.fermer()
        self._refuser_en_attente(CODE_CONNEXION_INDISPONIBLE)

    # -- Extras (hors contrat) -----------------------------------------------------

    @property
    def secondes_sans_snapshot(self) -> float:
        """Temps écoulé depuis le dernier snapshot appliqué.

        La simulation est suspendue quand un joueur est déconnecté : le serveur
        n'envoie alors plus rien. L'écran s'en sert pour dire que la partie attend.
        """
        return self._silence

    @property
    def dernier_tick(self) -> int | None:
        """Tick du dernier snapshot appliqué (pour l'affichage de debug et les tests)."""
        return self._dernier_tick

    # -- Messages -----------------------------------------------------------------

    def _traiter(self, message: dict[str, Any]) -> None:
        type_message = message["type"]
        if type_message == "debut_partie":
            self._debut_partie(message)
        elif type_message == "snapshot":
            self._snapshot(message)
        elif type_message == "action_result":
            self._action_result(message["payload"])
        elif (
            type_message == "refus"
            and message["payload"].get("type_demande") == "action"
        ):
            self._refus_action(message["payload"]["code"])
        elif type_message == "partie_finished":
            self._refuser_en_attente("partie_terminee")
        elif type_message == "error":
            log.warning("Erreur du serveur : %s", message["payload"])
        # welcome, connecte, salons, pong, game_event : rien à faire ici

    def _debut_partie(self, message: dict[str, Any]) -> None:
        try:
            debut = DebutPartiePayload.model_validate(message["payload"])
            parametres = parametres_depuis_debut(debut)
        except (ValidationError, ValueError):
            log.exception("debut_partie inexploitable")
            return
        self._refuser_en_attente("partie_terminee")  # poses de la partie précédente
        self._parametres = parametres
        self._partie_id = message.get("partie_id")
        self._tampon.vider()
        self._vue = None
        self._dernier_tick = None
        self._silence = 0.0

    def _snapshot(self, message: dict[str, Any]) -> None:
        if self._parametres is None or message.get("partie_id") != self._partie_id:
            return
        try:
            etat = EtatPublic.model_validate(message["payload"])
            vue = construire_vue(self._parametres, etat)
        except (ValidationError, ValueError):
            log.warning("Snapshot inexploitable ignoré", exc_info=True)
            return
        tick = message.get("tick")
        if not isinstance(tick, int):
            log.warning("Snapshot sans tick ignoré")
            return
        self._tampon.ajouter(tick, vue)
        self._dernier_tick = tick
        self._silence = 0.0

    def _action_result(self, payload: dict[str, Any]) -> None:
        demande = self._en_attente.pop(payload["action_id"], None)
        if demande is None:
            return  # résultat déjà livré (renvoi après reprise) ou inconnu
        if payload["status"] == "accepted":
            cout = (
                self._parametres.couts.get(demande[0], 0.0) if self._parametres else 0.0
            )
            self._resultats.append(ResultatAction(True, "ok", "Placé.", cout))
        else:
            self._resultats.append(_refus(payload.get("reason") or "refuse"))

    def _refus_action(self, code: str) -> None:
        """Refus sans ``action_id`` : il vise la plus ancienne pose en attente."""
        if self._en_attente:
            self._en_attente.popitem(last=False)
            self._resultats.append(_refus(code))

    # -- Reprise -------------------------------------------------------------------

    def _resynchroniser(self, rupture: RuptureSequence) -> None:
        maintenant = time.monotonic()
        if (
            self._partie_id is None
            or maintenant - self._dernier_resync < self._intervalle_resync
        ):
            return  # une demande récente attend encore sa réponse
        self._dernier_resync = maintenant
        payload: dict[str, Any] = {}
        if self._dernier_tick is not None:
            payload["dernier_tick_recu"] = self._dernier_tick
        if rupture.attendu > 1:
            payload["derniere_seq_recue"] = rupture.attendu - 1
        self._liaison.envoyer("resync_request", payload, partie_id=self._partie_id)
        self._renvoyer_en_attente()

    def _renvoyer_en_attente(self) -> None:
        for action_id, (nom, x, y) in list(self._en_attente.items()):
            try:
                self._envoyer_pose(action_id, nom, x, y)
            except ErreurProtocole:
                log.warning("Renvoi de pose impossible", exc_info=True)

    def _envoyer_pose(self, action_id: str, nom: str, x: float, y: float) -> bool:
        return self._liaison.envoyer(
            "action",
            {
                "action_id": action_id,
                "action_type": "poser_personnage",
                "personnage": nom,
                "x": x,
                "y": y,
            },
            partie_id=self._partie_id,
        )

    def _refuser_en_attente(self, code: str) -> None:
        for _ in self._en_attente:
            self._resultats.append(
                refus_connexion_indisponible(self.connexion)
                if code == CODE_CONNEXION_INDISPONIBLE
                else _refus(code)
            )
        self._en_attente.clear()

"""Double de test d'un ``PartieClient`` : sans moteur, sans réseau, sans thread.

Il juge les poses au prochain ``mettre_a_jour`` (comme le moteur les juge au tick),
devient connecté et fournit sa vue à la première mise à jour, et respecte le
contrat de ``aiematour.client.partie_client``. Utile aux tests des contrôles et
de la boucle, et pour valider la suite ``ContratPartieClient`` elle-même.
"""

from __future__ import annotations

from aiematour.client.partie_client import (
    EtatConnexion,
    StatutConnexion,
    refus_connexion_indisponible,
)
from aiematour.client.vue import VueJeu
from aiematour.commun.actions import ResultatAction
from aiematour.commun.camp import Camp
from aiematour.commun.characters import PERSONNAGES


def vue_minimale(energie: float = 100.0) -> VueJeu:
    return VueJeu(
        mon_camp=Camp.A,
        issue="en_cours",
        energie=energie,
        energie_max=100.0,
        portee_tour=150.0,
        couts={p.nom: 3.0 for p in PERSONNAGES},  # tout le catalogue : le rendu le lit
        tours=(),
        soldats=(),
        tirs=(),
    )


class PartieClientFactice:
    def __init__(self, vue: VueJeu | None = None) -> None:
        self._vue_future = vue or vue_minimale()
        self._vue: VueJeu | None = None
        self._etat = EtatConnexion.CONNEXION
        self._en_attente: list[tuple[str, float, float]] = []
        self._resultats: list[ResultatAction] = []
        self.poses_envoyees: list[tuple[str, float, float]] = []

    def mettre_a_jour(self, ecoule: float) -> None:
        if self._etat is EtatConnexion.FERMEE:
            return
        if self._etat is EtatConnexion.CONNEXION:
            self._etat = EtatConnexion.CONNECTEE
            self._vue = self._vue_future
        if ecoule <= 0:
            return
        for nom, *_ in self._en_attente:
            self._resultats.append(self._juger(nom))
        self._en_attente.clear()

    def _juger(self, nom: str) -> ResultatAction:
        cout = (self._vue_future.couts or {}).get(nom)
        if cout is None:
            return ResultatAction(False, "personnage_inconnu", "Personnage inconnu.")
        if cout > self._vue_future.energie:
            return ResultatAction(False, "energie_insuffisante", "Pas assez d'énergie.")
        return ResultatAction(True, "ok", "Placé.", cout)

    def vue(self) -> VueJeu | None:
        return self._vue

    def poser(self, nom: str, x: float, y: float) -> None:
        if self._etat is not EtatConnexion.CONNECTEE:
            self._resultats.append(refus_connexion_indisponible(self.connexion))
            return
        self.poses_envoyees.append((nom, x, y))
        self._en_attente.append((nom, x, y))

    def retirer_resultats(self) -> list[ResultatAction]:
        resultats, self._resultats = self._resultats, []
        return resultats

    @property
    def connexion(self) -> StatutConnexion:
        return StatutConnexion(self._etat)

    def fermer(self) -> None:
        self._etat = EtatConnexion.FERMEE
        self._en_attente.clear()

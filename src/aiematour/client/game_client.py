"""Contrat entre le client graphique et une partie, locale ou réseau.

Le client (contrôles, rendu, boucle) ne parle qu'à un ``PartieClient``. Il ne
sait pas si la partie tourne dans le même processus (solo) ou sur un serveur
(duel) : chaque adaptateur cache son mode de transport, son propre cadencement
et ses propres erreurs.

Principes du contrat :

- **Un seul fil d'exécution côté client.** Tous les appels viennent de la boucle
  graphique. Un adaptateur qui reçoit des messages dans un autre fil les range
  dans une file thread-safe et ne les rend visibles que dans ``mettre_a_jour``.
- **Rien ne bloque.** Aucun appel n'attend le réseau, le serveur ni un
  snapshot : la boucle graphique dessine à chaque image, quoi qu'il arrive.
- **Le client tire, l'adaptateur ne pousse pas.** Pas de rappels. La boucle
  appelle ``mettre_a_jour`` à chaque image, puis lit ``vue``, ``connexion`` et
  ``retirer_resultats``.
- **Le client n'avance pas la simulation.** Le solo fait avancer son moteur dans
  ``mettre_a_jour`` ; en réseau, c'est le serveur qui avance et ``mettre_a_jour``
  vide ce qui est arrivé. Aucun accès aux objets du moteur ou du serveur.
- **Le serveur (ou le moteur local) reste seul juge** : ``poser`` envoie une
  demande, jamais un verdict.

Ce module n'importe que ``commun`` et ``client.vue``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol, runtime_checkable

from aiematour.client.view import VueJeu
from aiematour.common.actions import ResultatAction

# Code de refus d'une pose que l'on ne peut pas envoyer : connexion absente,
# perdue ou partie fermée. Le moteur et le serveur n'émettent jamais ce code.
CODE_CONNEXION_INDISPONIBLE = "connexion_indisponible"


class EtatConnexion(Enum):
    CONNEXION = "connexion"  # établissement initial, pas encore de partie
    CONNECTEE = "connectee"  # la partie est jouable
    RECONNEXION = "reconnexion"  # liaison perdue, nouvelle tentative en cours
    FERMEE = "fermee"  # terminée : ``fermer()``, fin définitive ou erreur


@dataclass(frozen=True, slots=True)
class StatutConnexion:
    """État de la liaison à la partie, avec une explication à afficher au joueur."""

    etat: EtatConnexion
    message: str | None = None
    # Vrai si le serveur n'a jamais répondu (aucune connexion établie) : il n'est
    # peut-être pas encore lancé, ce qui n'est pas une erreur définitive.
    injoignable: bool = False


def refus_connexion_indisponible(statut: StatutConnexion) -> ResultatAction:
    """Refus à renvoyer pour une pose demandée alors que la partie n'est pas jouable."""
    detail = statut.message or f"connexion {statut.etat.value}"
    return ResultatAction(
        acceptee=False,
        code=CODE_CONNEXION_INDISPONIBLE,
        message=f"Pose impossible : {detail}.",
    )


@runtime_checkable
class PartieClient(Protocol):
    """Ce dont le client graphique a besoin d'une partie, et rien de plus."""

    def mettre_a_jour(self, ecoule: float) -> None:
        """Fait vivre la partie de ``ecoule`` secondes de temps réel, sans bloquer.

        À appeler à chaque image. Le solo y fait avancer la simulation ; le réseau
        y absorbe les messages reçus et fait avancer son horloge de présentation.
        Un temps négatif ou nul est ignoré ; un très grand temps (veille de la
        machine) est plafonné par l'adaptateur, sans rattrapage massif.
        Ne lève pas d'exception pour une cause réseau : l'erreur passe par
        ``connexion``.
        """
        ...

    def vue(self) -> VueJeu | None:
        """Vue à afficher maintenant, ou ``None`` tant qu'il n'y en a pas.

        Lecture pure : deux appels sans ``mettre_a_jour`` entre eux donnent la
        même vue. Après une perte de liaison, renvoie la dernière vue connue : le
        rendu ne se vide pas. Le réseau y applique son tampon temporel et
        ``interpoler`` ; le client n'en voit rien.
        """
        ...

    def poser(self, nom: str, x: float, y: float) -> None:
        """Demande le placement d'un personnage, sans attendre le verdict.

        Chaque appel produit exactement un résultat, livré plus tard par
        ``retirer_resultats`` : accepté, refusé par le jeu (code métier stable)
        ou refusé faute de liaison (``CODE_CONNEXION_INDISPONIBLE``). Ne lève
        pas d'exception, même après ``fermer()``.
        """
        ...

    def retirer_resultats(self) -> list[ResultatAction]:
        """Résultats des poses jugées depuis le dernier appel, dans l'ordre où le jeu les a jugées.

        Chaque résultat n'est livré qu'une seule fois. Liste vide s'il n'y en a pas.
        """
        ...

    @property
    def connexion(self) -> StatutConnexion:
        """État de la liaison. Le solo local est ``CONNECTEE`` jusqu'à ``fermer()``."""
        ...

    def fermer(self) -> None:
        """Libère la partie (fil, socket, session). Idempotent ; état ``FERMEE``.

        Après la fermeture, ``mettre_a_jour``, ``vue`` et ``retirer_resultats``
        restent appelables sans effet.
        """
        ...

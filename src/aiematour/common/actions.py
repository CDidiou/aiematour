"""Résultat métier d'une action de joueur, partagé par le moteur et les clients.

Une pose est jugée au tick (decisions.md §7) ; son issue, acceptée ou refusée
avec un code stable, est ce contrat. Le moteur le produit, le serveur le met
sur le réseau (``action_result``), le client l'affiche.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ResultatAction:
    """Résultat explicite de la validation d'une action du joueur."""

    acceptee: bool
    code: str
    message: str
    cout: float = 0.0

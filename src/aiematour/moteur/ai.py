"""Décisions de l'adversaire contrôlé par l'ordinateur.

L'IA décide des apparitions d'ennemis ; le moteur reste responsable de créer
les soldats et de les ajouter à l'état de la partie.
"""

import random
from dataclasses import dataclass

from aiematour.moteur.personnages import PERSONNAGES


@dataclass(frozen=True)
class ApparitionEnnemi:
    """Décision d'apparition : personnage et position dans le terrain."""

    personnage: object
    x: int
    y: int


class IntelligenceArtificielle:
    """IA associée à une seule partie.

    La première version reproduit le comportement historique : une vague
    apparaît à chaque échéance, avec un personnage et une abscisse tirés
    aléatoirement pour chaque ennemi.
    """

    def __init__(self, regles, rng=None):
        self.regles = regles
        self.attente_ennemi = regles.pause_ennemi
        # L'injection d'un générateur permet des tests reproductibles.
        self._rng = rng if rng is not None else random

    def decider_apparitions(self, dt):
        """Retourne les apparitions à exécuter pendant ce pas de simulation.

        Cette méthode ne modifie pas la partie et ne crée aucun Soldat.

        Le moteur ne doit appeler cette méthode que tant que la partie est
        en cours. La gestion de l'état terminal appartient à ``Partie``.
        """
        self.attente_ennemi -= dt

        if self.attente_ennemi > 0:
            return []

        # Conserve le comportement historique : une seule vague est traitée
        # par appel, même si dt dépasse le délai de plusieurs vagues.
        self.attente_ennemi += self.regles.pause_ennemi

        apparitions = []
        for _ in range(self.regles.nombre_ennemis):
            apparitions.append(
                ApparitionEnnemi(
                    personnage=self._rng.choice(PERSONNAGES),
                    x=self._rng.randint(
                        self.regles.position_ennemi_min,
                        self.regles.position_ennemi_max,
                    ),
                    y=self.regles.position_ennemi_y,
                )
            )

        return apparitions

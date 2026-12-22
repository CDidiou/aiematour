"""Effets courts du terrain : emoji de réaction qui montent puis s'estompent.

Ce module garde l'état des effets (emoji, camp d'origine, âge, durée) et rien
d'autre : il ne dessine pas et ne connaît pas Pygame. Le dessin est une fonction
pure de l'âge, dans ``rendering/champ``.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from enum import Enum

DUREE_EFFET_S = 2.5
COLONNES_EFFET = 3


class Origine(Enum):
    """Qui a envoyé la réaction : le joueur de cet écran ou son adversaire."""

    MOI = "moi"
    ADVERSAIRE = "adversaire"


@dataclass(frozen=True, slots=True)
class Effet:
    """Un emoji en cours d'animation ; ``colonne`` évite que deux effets se superposent."""

    emoji: str
    origine: Origine
    age: float = 0.0
    duree: float = DUREE_EFFET_S
    colonne: int = 0

    @property
    def progression(self) -> float:
        """Avancement de l'animation, de 0 (naissance) à 1 (expiré)."""
        if self.duree <= 0:
            return 1.0
        return min(1.0, max(0.0, self.age / self.duree))

    @property
    def expire(self) -> bool:
        return self.age >= self.duree

    def vieilli(self, ecoule: float) -> Effet:
        return replace(self, age=self.age + max(0.0, ecoule))


class Effets:
    """Les effets en cours : plusieurs peuvent coexister, dans les deux camps."""

    def __init__(self) -> None:
        self._effets: list[Effet] = []
        self._cree = 0

    def ajouter(
        self, emoji: str, origine: Origine, duree: float = DUREE_EFFET_S
    ) -> Effet:
        effet = Effet(emoji, origine, duree=duree, colonne=self._cree % COLONNES_EFFET)
        self._cree += 1
        self._effets.append(effet)
        return effet

    def mettre_a_jour(self, ecoule: float) -> None:
        """Fait vieillir les effets et retire ceux qui ont expiré."""
        vieillis = (effet.vieilli(ecoule) for effet in self._effets)
        self._effets = [effet for effet in vieillis if not effet.expire]

    @property
    def actifs(self) -> tuple[Effet, ...]:
        return tuple(self._effets)

    def __iter__(self) -> Iterator[Effet]:
        return iter(self._effets)

    def __len__(self) -> int:
        return len(self._effets)


__all__ = ["COLONNES_EFFET", "DUREE_EFFET_S", "Effet", "Effets", "Origine"]

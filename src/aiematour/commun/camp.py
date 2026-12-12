"""Les deux camps, symétriques. Aucun rôle (joueur, ennemi) ici."""

from __future__ import annotations

from enum import Enum


class Camp(str, Enum):
    A = "A"  # moitié basse du terrain
    B = "B"  # moitié haute du terrain

    @property
    def adverse(self) -> Camp:
        return Camp.B if self is Camp.A else Camp.A

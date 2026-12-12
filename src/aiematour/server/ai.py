"""Contrôleur IA : décide des poses d'un camp.

L'IA ne crée aucun soldat et ne touche à aucun état de partie. Elle propose
des ``ActionPose`` ; le moteur les soumet à la même validation que celles d'un
humain (énergie, zone de pose). L'IA n'a donc aucun privilège.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar

from aiematour.commun.camp import Camp
from aiematour.commun.personnages import PERSONNAGES, Personnage
from aiematour.commun.terrain import y_depuis_le_fond
from aiematour.server.moteur.parametres import ParametresIA

_T = TypeVar("_T")


class Aleatoire(Protocol):
    """Sous-ensemble du générateur aléatoire utilisé par l'IA."""

    def choice(self, sequence: Sequence[_T]) -> _T: ...

    def randint(self, a: int, b: int) -> int: ...


# Tolérance d'arrondi : 140 pas de 0,05 s retirés à 7 s laissent un reste de
# l'ordre de 1e-15, qui ne doit pas retarder la vague d'un pas entier.
_TOLERANCE = 1e-9


@dataclass(frozen=True)
class ActionPose:
    """Intention de poser un personnage (par son nom) à une position absolue."""

    personnage: str
    x: float
    y: float


class IntelligenceArtificielle:
    """IA associée à un camp d'une seule partie.

    Comportement : à chaque échéance, une vague de ``nombre_par_vague``
    personnages tirés au hasard parmi ceux que le camp peut payer, à une
    abscisse tirée au hasard. Si l'énergie manque, l'IA reste prête et
    réessaie dès qu'elle peut payer.
    """

    def __init__(
        self, params: ParametresIA, camp: Camp, rng: Aleatoire | None = None
    ) -> None:
        self.params, self.camp = params, camp
        self.attente = params.pause
        self._rng = rng if rng is not None else random

    def decider(
        self, dt: float, energie: float, cout_de: Callable[[Personnage], float]
    ) -> list[ActionPose]:
        """Retourne les poses à tenter pendant ce pas de simulation.

        ``energie`` est l'énergie actuelle du camp et ``cout_de(personnage)``
        le coût d'un personnage pour ce camp : l'IA s'en sert pour ne proposer
        que des poses payables, sans jamais lire ni modifier la partie.

        Le moteur ne doit appeler cette méthode que tant que la partie est
        en cours. La gestion de l'état terminal appartient à ``Partie``.
        """
        self.attente -= dt

        if self.attente > _TOLERANCE:
            return []

        # Une seule vague est traitée par appel, même si dt dépasse le délai
        # de plusieurs vagues.
        y = y_depuis_le_fond(self.camp, self.params.distance_fond)
        budget = energie
        actions = []
        for _ in range(self.params.nombre_par_vague):
            abordables = [p for p in PERSONNAGES if cout_de(p) <= budget]
            if not abordables:
                break
            perso = self._rng.choice(abordables)
            budget -= cout_de(perso)
            actions.append(
                ActionPose(
                    personnage=perso.nom,
                    x=self._rng.randint(self.params.x_min, self.params.x_max),
                    y=y,
                )
            )

        if actions:
            self.attente += self.params.pause
        else:
            # Pas assez d'énergie : on reste prêt, sans accumuler de retard
            # qui déclencherait ensuite des vagues en rafale.
            self.attente = 0.0

        return actions

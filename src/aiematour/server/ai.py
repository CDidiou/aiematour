"""Contrôleur IA : décide des poses d'un camp.

L'IA ne crée aucun soldat et ne touche à aucun état de partie. Elle propose
des ``ActionPose`` ; le moteur les soumet à la même validation que celles d'un
humain (énergie, zone de pose). L'IA n'a donc aucun privilège.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar

from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES, Personnage
from aiematour.common.terrain import (
    HAUTEUR_TERRAIN,
    LARGEUR_TERRAIN,
    MILIEU,
    RIVIERE_Y_MIN,
    y_depuis_le_fond,
)
from aiematour.server.engine.parameters import ParametresIA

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


@dataclass(frozen=True)
class Vu:
    """Ce qu'un humain voit à l'écran : un soldat ou une tour."""

    id: int
    camp: Camp
    nom: str  # "" pour une tour
    x: float
    y: float
    pv: float


# Pour chaque personnage, celui qui est fort contre lui.
_CONTRE = {p.fort_contre: p for p in PERSONNAGES}
_PAR_NOM = {p.nom: p for p in PERSONNAGES}


class IAStrategique:
    """IA qui défend, contre et attaque par couloir, avec des limites humaines.

    Elle ne lit ni l'énergie ni les intentions de l'adversaire : seulement les
    soldats et les tours, avec un temps de réaction.
    """

    def __init__(
        self, params: ParametresIA, camp: Camp, rng: random.Random | None = None
    ) -> None:
        self.params, self.camp = params, camp
        self._rng = rng if rng is not None else random.Random()
        self.temps = 0.0
        self.attente = self._delai()
        self._apparu: dict[int, float] = {}
        self._soutien: tuple[float, float] | None = None  # (x, échéance)

    def _delai(self) -> float:
        return self.params.reflexion * self._rng.uniform(0.6, 1.6)

    def _fond(self, y: float) -> float:
        """Distance au bord arrière de son propre camp."""
        return y if self.camp is Camp.B else HAUTEUR_TERRAIN - y

    def _pose(self, perso: Personnage, x: float, fond: float) -> ActionPose:
        e = self.params.imprecision
        x = min(max(x + self._rng.randint(-e, e), 10), LARGEUR_TERRAIN - 10)
        fond = min(max(fond + self._rng.randint(-e, e), 40), RIVIERE_Y_MIN - 1)
        return ActionPose(perso.nom, x, y_depuis_le_fond(self.camp, fond))

    def decider(
        self,
        dt: float,
        energie: float,
        cout_de: Callable[[Personnage], float],
        vue: Sequence[Vu] = (),
    ) -> list[ActionPose]:
        self.temps += dt
        for v in vue:
            self._apparu.setdefault(v.id, self.temps)
        self.attente -= dt
        if self.attente > _TOLERANCE:
            return []
        self.attente = self._delai()

        soldats = [
            v
            for v in vue
            if v.nom and self.temps - self._apparu[v.id] >= self.params.reaction
        ]
        adverses = [v for v in soldats if v.camp is not self.camp]
        miens = [v for v in vue if v.nom and v.camp is self.camp]
        abordables = [p for p in PERSONNAGES if cout_de(p) <= energie]

        # 1. Défendre : la menace la plus avancée qui n'est pas déjà couverte.
        menaces = sorted(
            (v for v in adverses if self._fond(v.y) < MILIEU + 40),
            key=lambda v: self._fond(v.y),
        )
        for m in menaces:
            cout_menace = _PAR_NOM[m.nom].cout
            couverture = sum(
                _PAR_NOM[a.nom].cout
                for a in miens
                if math.hypot(a.x - m.x, a.y - m.y) < 130
            )
            if couverture >= cout_menace:
                continue
            if self._rng.random() < self.params.justesse:
                choix = _CONTRE[m.nom]
                if cout_de(choix) > energie:
                    return []  # elle économise pour le bon contre
            elif abordables:
                choix = self._rng.choice(abordables)
            else:
                return []
            recul = 90 if choix.portee > 100 else 40
            return [self._pose(choix, m.x, self._fond(m.y) - recul)]

        if not abordables:
            return []

        # 2. Soutenir l'attaque en cours avec un tireur.
        if self._soutien and self.temps <= self._soutien[1]:
            tireurs = [p for p in abordables if p.portee > 60]
            if tireurs:
                x, self._soutien = self._soutien[0], None
                return [self._pose(self._rng.choice(tireurs), x, MILIEU - 110)]
            return []

        # 3. Attaquer le couloir le plus faible, un gros personnage en tête.
        if energie < self.params.seuil_attaque - _TOLERANCE:
            return []
        tours = [v for v in vue if not v.nom and v.camp is not self.camp and v.pv > 0]
        if not tours:
            return []

        def resistance(t: Vu) -> float:
            defense = sum(1 for a in adverses if abs(a.x - t.x) < 90)
            return t.pv + 300 * defense + self._rng.uniform(0, 150)

        cible = min(tours, key=resistance)
        gros = [p for p in abordables if p.cout >= 4] or abordables
        self._soutien = (cible.x, self.temps + 8)
        return [self._pose(self._rng.choice(gros), cible.x, MILIEU - 20)]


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

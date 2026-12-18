"""Tampon temporel : affiche le passé proche pour que le mouvement reste fluide.

Le serveur envoie un snapshot par tick (20 Hz) ; le rendu tourne à 60 images/s
ou plus. Afficher le dernier snapshot reçu donnerait des saccades de 50 ms et
des à-coups à chaque retard du réseau. Le tampon garde les derniers snapshots et
affiche l'état à un instant **légèrement en retard** sur le plus récent, interpolé
entre les deux snapshots qui l'encadrent (``vue.interpoler``).

L'instant affiché ``temps`` est exprimé en **ticks** (nombre réel) : le tick est
l'horloge de la partie, indépendante de celle de la machine.

- ``temps`` avance au rythme réel (``avancer``), un tick par ``DT`` secondes.
- Il ne dépasse jamais le dernier snapshot : **pas d'extrapolation**. Si le réseau
  prend du retard, l'image se fige sur le dernier état connu et repart quand un
  snapshot arrive.
- Le retard visé est ``retard`` ticks derrière le dernier snapshot, mesuré à
  l'arrivée d'un snapshot ; il décroît ensuite d'un tick jusqu'au suivant. Avec
  ``retard = 2``, l'image montre donc un état vieux de 50 à 100 ms, et un snapshot
  peut arriver jusqu'à 50 ms en retard avant que l'image ne se fige. Pour revenir
  au retard visé sans saut visible, l'horloge accélère ou ralentit d'au plus 10 %.
- Si l'écart devient grand (veille de la machine, longue coupure, ``resync``),
  l'horloge saute au retard visé : mieux vaut un saut qu'un long rattrapage.
- Un trou de plus de ``trou_max`` ticks entre deux snapshots ne s'interpole pas
  (les entités glisseraient sur une longue distance) : le tampon repart de zéro.
- Un snapshot dont le tick recule (nouvelle partie) vide aussi le tampon.

Le temps de ``avancer`` est du temps réel écoulé ; le tampon n'appelle aucune horloge.
Ce module ne connaît ni le réseau ni le protocole.
"""

from __future__ import annotations

import math
from collections import deque

from aiematour.client.view import VueJeu, interpoler

RETARD_DEFAUT = 2.0  # ticks (100 ms à l'arrivée, 50 ms avant le suivant)
ECART_MAX = 3.0  # ticks d'écart au retard visé avant de sauter
TROU_MAX = 4  # ticks sans snapshot au-delà desquels on n'interpole plus
CAPACITE = 32
CORRECTION_MAX = 0.10  # écart de vitesse de l'horloge pour revenir au retard visé
GAIN_CORRECTION = 0.1  # par tick d'écart


class TamponTemporel:
    def __init__(
        self,
        retard: float = RETARD_DEFAUT,
        *,
        ecart_max: float = ECART_MAX,
        trou_max: int = TROU_MAX,
    ) -> None:
        if not (math.isfinite(retard) and retard >= 0):
            raise ValueError(f"retard invalide : {retard!r}")
        self._retard = retard
        self._ecart_max = ecart_max
        self._trou_max = trou_max
        self._snapshots: deque[tuple[int, VueJeu]] = deque(maxlen=CAPACITE)
        self._temps = 0.0

    # -- Entrées ---------------------------------------------------------------------

    def ajouter(self, tick: int, vue: VueJeu) -> None:
        """Range le snapshot d'un tick. Un tick déjà connu est remplacé."""
        if self._snapshots:
            dernier = self._snapshots[-1][0]
            if tick < dernier or tick - dernier > self._trou_max:
                self._snapshots.clear()
            elif tick == dernier:
                self._snapshots[-1] = (tick, vue)
                return
        premier = not self._snapshots
        self._snapshots.append((tick, vue))
        if premier:
            self._temps = float(tick)  # rien à interpoler : on montre ce qu'on a

    def avancer(self, ticks: float) -> None:
        """Fait avancer l'instant affiché de ``ticks`` ticks de temps réel (≥ 0)."""
        if not self._snapshots or not ticks > 0:
            return
        dernier = float(self._snapshots[-1][0])
        cible = dernier - self._retard
        ecart = (dernier - self._temps) - self._retard  # > 0 : trop en retard
        if abs(ecart) > self._ecart_max:
            self._temps = max(cible, float(self._snapshots[0][0]))
            return
        correction = max(-CORRECTION_MAX, min(CORRECTION_MAX, ecart * GAIN_CORRECTION))
        self._temps = min(self._temps + ticks * (1.0 + correction), dernier)

    def vider(self) -> None:
        self._snapshots.clear()
        self._temps = 0.0

    # -- Sortie ---------------------------------------------------------------------

    @property
    def vide(self) -> bool:
        return not self._snapshots

    @property
    def temps(self) -> float:
        return self._temps

    @property
    def dernier_tick(self) -> int | None:
        return self._snapshots[-1][0] if self._snapshots else None

    def vue(self) -> VueJeu | None:
        """Vue à l'instant affiché, ou ``None`` si aucun snapshot n'est arrivé."""
        if not self._snapshots:
            return None
        premier_tick, premiere = self._snapshots[0]
        if self._temps <= premier_tick:
            return premiere
        precedent = premiere
        tick_precedent = premier_tick
        for tick, vue in list(self._snapshots)[1:]:
            if self._temps <= tick:
                alpha = (self._temps - tick_precedent) / (tick - tick_precedent)
                return interpoler(precedent, vue, min(1.0, max(0.0, alpha)))
            precedent, tick_precedent = vue, tick
        return precedent  # au-delà du dernier snapshot : on s'arrête, sans extrapoler

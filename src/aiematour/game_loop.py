"""Boucle serveur de simulation pour les parties hébergées.

Indépendante de Flask et de Socket.IO : elle fait avancer les parties via
``GestionnaireParties`` et invoque un callback optionnel après chaque tick
(par exemple pour émettre des snapshots).
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional

from aiematour.game_manager import GestionnaireParties

# Callback(gestionnaire, dt) appelé après chaque tick réussi.
TickCallback = Callable[[GestionnaireParties, float], None]


class BoucleServeur:
    """Fait progresser périodiquement toutes les parties éligibles.

    Typiquement lancée dans un thread dédié par le backend web. Le callback
    ``sur_tick`` permet d'émettre les états (Socket.IO, files, etc.) sans
    coupler cette boucle au transport.
    """

    def __init__(
        self,
        gestionnaire: GestionnaireParties,
        *,
        intervalle: float = 0.05,
        dt_max: float = 0.05,
        sur_tick: Optional[TickCallback] = None,
        horloge: Optional[Callable[[], float]] = None,
    ):
        if intervalle <= 0:
            raise ValueError("intervalle doit être strictement positif")
        if dt_max <= 0:
            raise ValueError("dt_max doit être strictement positif")

        self.gestionnaire = gestionnaire
        self.intervalle = intervalle
        self.dt_max = dt_max
        self.sur_tick = sur_tick
        self._horloge = horloge or time.monotonic

        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._verrou = threading.Lock()
        self.ticks = 0

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def demarrer(self) -> None:
        """Démarre la boucle dans un thread daemon (no-op si déjà active)."""
        with self._verrou:
            if self.active:
                return
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._run,
                name="aiematour-game-loop",
                daemon=True,
            )
            self._thread.start()

    def arreter(self, timeout: float = 1.0) -> None:
        """Demande l'arrêt et attend la fin du thread."""
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)
        with self._verrou:
            if self._thread is thread:
                self._thread = None

    def tick_une_fois(self, dt: Optional[float] = None) -> float:
        """Exécute un seul cycle de simulation (utile pour les tests).

        Retourne le ``dt`` effectivement appliqué.
        """
        if dt is None:
            dt = self.intervalle
        dt = min(max(dt, 0.0), self.dt_max)
        self.gestionnaire.avancer_toutes(dt)
        self.gestionnaire.purger_abandonnees()
        self.ticks += 1
        if self.sur_tick is not None:
            self.sur_tick(self.gestionnaire, dt)
        return dt

    def _run(self) -> None:
        precedent = self._horloge()
        while not self._stop.is_set():
            debut = self._horloge()
            dt = min(max(debut - precedent, 0.0), self.dt_max)
            precedent = debut

            if dt > 0:
                self.gestionnaire.avancer_toutes(dt)
                self.gestionnaire.purger_abandonnees()
                self.ticks += 1
                if self.sur_tick is not None:
                    self.sur_tick(self.gestionnaire, dt)

            ecoule = self._horloge() - debut
            pause = self.intervalle - ecoule
            if pause > 0:
                self._stop.wait(pause)

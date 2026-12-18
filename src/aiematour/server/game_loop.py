"""Boucle serveur de simulation pour les parties hébergées.

Indépendante du transport réseau (WebSocket) : elle fait avancer les parties via
``GestionnaireParties`` et invoque un callback optionnel après chaque pas
(par exemple pour émettre des snapshots).

La simulation avance par pas fixes de ``DT`` (20 Hz). La boucle lit une
horloge monotone, accumule le temps écoulé et exécute autant de pas entiers
que nécessaire. Le temps rattrapé est plafonné (``max_rattrapage``) : après un
blocage, le jeu ralentit au lieu de simuler plusieurs secondes d'un coup.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from aiematour.common.timing import DT, MAX_RATTRAPAGE, AccumulateurDePas
from aiematour.server.game_manager import GestionnaireParties

# Callback(gestionnaire) appelé après chaque pas réussi.
TickCallback = Callable[[GestionnaireParties], None]


class BoucleServeur:
    """Fait progresser périodiquement toutes les parties éligibles.

    Typiquement lancée dans un thread dédié par le serveur de parties. Le
    callback ``sur_tick`` permet d'émettre les états (WebSocket, files, etc.) sans
    coupler cette boucle au transport.
    """

    def __init__(
        self,
        gestionnaire: GestionnaireParties,
        *,
        max_rattrapage: float = MAX_RATTRAPAGE,
        sur_tick: TickCallback | None = None,
        horloge: Callable[[], float] | None = None,
    ):
        self.gestionnaire = gestionnaire
        self.sur_tick = sur_tick
        self._horloge = horloge or time.monotonic
        self._accumulateur = AccumulateurDePas(DT, max_rattrapage)

        self._thread: threading.Thread | None = None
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

    def tick_une_fois(self) -> None:
        """Exécute exactement un pas de simulation (utile pour les tests)."""
        self.gestionnaire.avancer_toutes()
        self.gestionnaire.purger_abandonnees()
        self.ticks += 1
        if self.sur_tick is not None:
            self.sur_tick(self.gestionnaire)

    def avancer_du_temps(self, ecoule: float) -> int:
        """Convertit ``ecoule`` secondes réelles en pas et les exécute.

        Retourne le nombre de pas exécutés (au plus ``max_rattrapage / DT``).
        """
        pas = self._accumulateur.pas_dus(ecoule)
        for _ in range(pas):
            self.tick_une_fois()
        return pas

    def _run(self) -> None:
        precedent = self._horloge()
        while not self._stop.is_set():
            maintenant = self._horloge()
            self.avancer_du_temps(maintenant - precedent)
            precedent = maintenant

            # Dormir jusqu'au prochain pas : ce qu'il manque pour compléter DT.
            attente = DT - self._accumulateur.reste
            self._stop.wait(max(attente, 0.001))

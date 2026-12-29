"""Tâches asyncio détachées : envois et fermetures en arrière-plan."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

from websockets.asyncio.server import ServerConnection

logger = logging.getLogger(__name__)


class TachesDeFond:
    def __init__(self) -> None:
        # On garde une référence pour qu'elles ne soient pas ramassées avant la fin.
        self.en_cours: set[asyncio.Task[None]] = set()

    def lancer(self, coroutine: Coroutine[Any, Any, None]) -> asyncio.Task[None] | None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:  # aucune boucle : aucune connexion à servir
            coroutine.close()
            return None
        tache = asyncio.create_task(coroutine)
        self.en_cours.add(tache)
        tache.add_done_callback(self.en_cours.discard)
        return tache

    def fermer_en_fond(self, ws: ServerConnection, code: int, raison: str) -> None:
        """Ferme ``ws`` sans bloquer l'appelant.

        L'ancienne connexion d'un joueur qui reprend sa session est souvent à
        moitié morte (changement de réseau) : sa poignée de main de fermeture
        peut durer jusqu'à ``close_timeout`` et ne doit pas retarder la nouvelle.
        """
        self.lancer(self._fermer_silencieusement(ws, code, raison))

    @staticmethod
    async def _fermer_silencieusement(
        ws: ServerConnection, code: int, raison: str
    ) -> None:
        try:
            await ws.close(code=code, reason=raison)
        except Exception:
            logger.debug("Fermeture de la connexion remplacée en erreur", exc_info=True)

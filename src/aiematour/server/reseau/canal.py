"""Émission ordonnée des messages vers une connexion."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from websockets.asyncio.server import ServerConnection
from websockets.exceptions import ConnectionClosed

from aiematour.common.protocol import encoder_message
from aiematour.server.connection_manager import Connexion, preparer_enveloppe_serveur

if TYPE_CHECKING:
    from aiematour.server.reseau.joueurs import Joueur

logger = logging.getLogger(__name__)


def _oublier_echec(futur: asyncio.Future[None]) -> None:
    """Consomme le résultat d'un envoi en fond : seul l'inattendu est journalisé."""
    if futur.cancelled():
        return
    erreur = futur.exception()
    if erreur is not None and not isinstance(erreur, ConnectionClosed):
        logger.error("Échec d'un envoi en fond", exc_info=erreur)


@dataclass(eq=False)
class CanalClient:
    """Point unique d'émission vers une connexion WebSocket.

    Tout message serveur → client passe par ce canal, dans une file unique :
    l'ordre d'émission est l'ordre *de la demande*, quelle que soit la façon
    dont elle est faite. ``envoyer`` attend que le message soit parti ;
    ``envoyer_en_fond`` rend la main aussitôt (notification à un autre
    joueur). Le ``seq`` est attribué au moment de l'écriture sur la socket,
    seul moment où l'ordre ne peut plus changer : l'ordre d'arrivée suit
    exactement celui des ``seq`` (decisions.md §6 : toute rupture de ``seq``
    déclenche une resync) *et* celui des changements d'état qu'ils annoncent.
    """

    ws: ServerConnection
    connexion: Connexion
    # Joueur identifié sur ce canal ; ``None`` tant que ``connexion`` n'a pas abouti.
    joueur: Joueur | None = None
    # Adresse réelle du client (celle derrière le proxy local), notée à la connexion.
    adresse: str = ""
    # --- Diffusion de partie (voir ``DiffusionParties.servir``) -------------
    # ``True`` dès que la partie a été présentée à ce canal (début ou reprise) :
    # avant cela, la diffusion périodique ne lui envoie rien.
    presente: bool = False
    # Tick du dernier snapshot envoyé sur ce canal.
    dernier_tick_envoye: int | None = None
    # Un snapshot plus récent est attendu ; plusieurs demandes se fondent en une.
    snapshot_demande: bool = False
    tache_service: asyncio.Task[None] | None = field(default=None, repr=False)
    # Spectateur : partie déjà présentée (``debut_partie`` parti) sur ce canal.
    partie_regardee: str | None = None
    spectacle_demande: bool = False
    tache_spectacle: asyncio.Task[None] | None = field(default=None, repr=False)
    _file: deque[tuple[Callable[[], Awaitable[None]], asyncio.Future[None]]] = field(
        default_factory=deque, init=False, repr=False
    )
    _pompe: asyncio.Task[None] | None = field(default=None, init=False, repr=False)

    def _poster(self, ecrire: Callable[[], Awaitable[None]]) -> asyncio.Future[None]:
        """Met une écriture en file ; démarre la pompe si elle est au repos."""
        futur: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._file.append((ecrire, futur))
        if self._pompe is None or self._pompe.done():
            self._pompe = asyncio.create_task(self._vider())
        return futur

    async def _vider(self) -> None:
        while self._file:
            ecrire, futur = self._file.popleft()
            if futur.done():  # l'appelant a renoncé (annulation)
                continue
            try:
                await ecrire()
            except asyncio.CancelledError:
                futur.cancel()  # pompe arrêtée : personne ne doit attendre indéfiniment
                raise
            except Exception as exc:  # noqa: BLE001  (l'échec est transmis à l'appelant)
                if not futur.done():
                    futur.set_exception(exc)
            else:
                if not futur.done():
                    futur.set_result(None)

    def fermer(self) -> None:
        """Abandonne les envois en attente : la connexion est terminée."""
        if self._pompe is not None and not self._pompe.done():
            self._pompe.cancel()
        while self._file:
            self._file.popleft()[1].cancel()

    async def _ecrire(
        self,
        type_message: str,
        payload: dict[str, Any],
        partie_id: str | None,
        tick: int | None,
    ) -> None:
        message = preparer_enveloppe_serveur(
            type_message,
            payload,
            connexion=self.connexion,
            partie_id=partie_id,
            tick=tick,
        )
        await self.ws.send(encoder_message(message, direction="serveur"))

    async def envoyer(
        self,
        type_message: str,
        payload: dict[str, Any],
        *,
        partie_id: str | None = None,
        tick: int | None = None,
    ) -> None:
        """Envoie un message et attend qu'il soit écrit ; propage l'échec d'écriture."""
        await self._poster(lambda: self._ecrire(type_message, payload, partie_id, tick))

    def envoyer_en_fond(
        self,
        type_message: str,
        payload: dict[str, Any],
        *,
        partie_id: str | None = None,
        tick: int | None = None,
    ) -> None:
        """Met un message en file sans attendre (le destinataire n'est pas l'appelant).

        Un destinataire parti n'est pas une erreur : il se resynchronisera à
        son retour. Tout autre échec est journalisé.
        """
        futur = self._poster(
            lambda: self._ecrire(type_message, payload, partie_id, tick)
        )
        futur.add_done_callback(_oublier_echec)

    async def envoyer_snapshot(
        self, construire: Callable[[int], dict[str, Any]]
    ) -> int:
        """Envoie un snapshot construit *au moment de l'écriture*, et renvoie son tick.

        ``construire(seq)`` est appelée quand vient le tour du message : l'état
        envoyé est donc le plus récent possible. Le ``seq`` n'est consommé que
        si la construction réussit (un échec ne laisse pas de trou).
        """
        ticks: list[int] = []

        async def ecrire() -> None:
            message = construire(self.connexion.dernier_seq_emis + 1)
            self.connexion.prochain_seq()
            await self.ws.send(encoder_message(message, direction="serveur"))
            ticks.append(message["tick"])

        await self._poster(ecrire)
        return ticks[0]

    async def refuser(self, demande: str, code: str, message: str) -> None:
        await self.envoyer(
            "refus",
            {"code": code[:128], "message": message[:256], "type_demande": demande},
        )

"""Serveur démarré par son chemin de production, dans la boucle du test.

``ws_bench`` monte un serveur « de laboratoire » : horloge simulée, boucle de
simulation absente, options WebSocket par défaut. Ce module-ci appelle
``ServeurWebSocket.demarrer()`` : mêmes options de transport (taille maximale
des messages, pings), vraie boucle de simulation dans son thread, vraie boucle
d'expiration, horloge réelle. À réserver aux comportements qui dépendent de
ce démarrage ou du temps réel ; les délais sont courts (``reconnect_delay_s``).
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest
from websockets.asyncio.client import ClientConnection, connect

from aiematour.server.websocket_server import ServeurWebSocket
from tests.support.network.ws_bench import Client, msg, recevoir


@dataclass
class ServeurReel:
    serveur: ServeurWebSocket
    port: int
    tache: asyncio.Task[None]
    clients: list[ClientConnection]

    async def ouvrir(
        self, pseudo: str, jeton: str | None = None
    ) -> tuple[ClientConnection, dict]:
        """Handshake complet ; renvoie (socket, réponse à ``connexion``)."""
        ws = await connect(f"ws://127.0.0.1:{self.port}")
        self.clients.append(ws)
        await ws.send(msg("hello", {"version_client": "test"}))
        await recevoir(ws)
        payload = {"pseudo": pseudo}
        if jeton is not None:
            payload["jeton_reprise"] = jeton
        await ws.send(msg("connexion", payload))
        return ws, await recevoir(ws)

    async def joueur(self, pseudo: str) -> Client:
        ws, connecte = await self.ouvrir(pseudo)
        profil = connecte["payload"]["profil"]
        return Client(
            ws, profil["joueur_id"], connecte["payload"]["jeton_reprise"], pseudo
        )

    async def lancer_duel(self) -> tuple[Client, Client, str]:
        """Alice et Bob dans un duel démarré ; renvoie (alice, bob, partie_id)."""
        alice, bob = await self.joueur("Alice"), await self.joueur("Bob")
        await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
        salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
        await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
        await alice.ws.send(msg("pret"))
        await bob.ws.send(msg("pret"))
        partie_id = None
        for ws in (alice.ws, bob.ws):
            while True:
                message = await recevoir(ws, 5.0)
                if message["type"] == "snapshot":
                    partie_id = message["partie_id"]
                    break
        assert partie_id is not None
        return alice, bob, partie_id


@pytest.fixture(name="serveur_reel")
async def serveur_reel(request: pytest.FixtureRequest) -> AsyncIterator[ServeurReel]:
    """Serveur réel ; ``@pytest.mark.parametrize('serveur_reel', [{...}], indirect=True)``
    permet de régler ``delai_reconnexion_s`` et ``intervalle_expiration_s``."""
    options = {"delai_reconnexion_s": 2, "intervalle_expiration_s": 0.05}
    options.update(getattr(request, "param", {}) or {})
    serveur = ServeurWebSocket(host="127.0.0.1", port=0, **options)
    tache = asyncio.create_task(serveur.demarrer())
    for _ in range(400):
        if serveur._server is not None:
            break
        await asyncio.sleep(0.01)
    assert serveur._server is not None, "le serveur n'a pas démarré"
    port = serveur._server.sockets[0].getsockname()[1]
    reel = ServeurReel(serveur, port, tache, [])
    yield reel
    for ws in reel.clients:
        with contextlib.suppress(Exception):
            await ws.close()
    await serveur.fermer()
    tache.cancel()
    await asyncio.gather(tache, return_exceptions=True)

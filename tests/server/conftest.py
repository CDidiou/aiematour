"""Fixtures des tests du serveur."""

import pytest
from banc_ws import DELAI_RECONNEXION, Banc, Horloge
from websockets.asyncio.server import serve

from aiematour.server.serveur_websocket import ServeurWebSocket


@pytest.fixture
async def banc():
    """Serveur WebSocket réel sur un port libre, avec horloge simulée."""
    horloge = Horloge()
    serveur = ServeurWebSocket(
        host="127.0.0.1",
        port=0,
        delai_reconnexion_s=DELAI_RECONNEXION,
        horloge=horloge,
    )
    serveur._server = await serve(serveur._gerer_client, "127.0.0.1", 0)
    port = serveur._server.sockets[0].getsockname()[1]
    banc = Banc(serveur, horloge, port)
    yield banc
    for ws in banc.clients:
        await ws.close()
    await serveur.fermer()

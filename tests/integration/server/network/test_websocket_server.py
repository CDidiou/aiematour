import json

import pytest
from tests.support.tickets import payload_connexion
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from aiematour.common.messages import VERSION_CONTRAT
from aiematour.common.protocol import encoder_message
from aiematour.server.websocket_server import ServeurWebSocket


@pytest.mark.asyncio
async def test_handshake_et_identification():
    serveur = ServeurWebSocket(host="127.0.0.1", port=0)
    serveur._server = await serve(serveur._gerer_client, "127.0.0.1", 0)
    port = serveur._server.sockets[0].getsockname()[1]
    try:
        async with connect(f"ws://127.0.0.1:{port}") as ws:
            await ws.send(
                encoder_message(
                    {
                        "version_protocole": "2.0",
                        "type": "hello",
                        "payload": {"version_client": "test"},
                    },
                    direction="client",
                )
            )
            welcome = json.loads(await ws.recv())
            assert welcome["type"] == "welcome"
            assert welcome["payload"]["version_acceptee"] is True
            assert welcome["payload"]["triche_autorisee"] is False
            assert welcome["payload"]["version_contrat"] == VERSION_CONTRAT
            await ws.send(
                encoder_message(
                    {
                        "version_protocole": "2.0",
                        "type": "connexion",
                        "payload": payload_connexion("Alice"),
                    },
                    direction="client",
                )
            )
            connecte = json.loads(await ws.recv())
            assert connecte["type"] == "connecte"
            assert connecte["payload"]["profil"]["pseudo"] == "Alice"
            assert connecte["seq"] == 2
    finally:
        serveur._server.close()
        await serveur._server.wait_closed()


@pytest.mark.asyncio
async def test_premier_message_non_hello_refuse():
    serveur = ServeurWebSocket(host="127.0.0.1", port=0)
    serveur._server = await serve(serveur._gerer_client, "127.0.0.1", 0)
    port = serveur._server.sockets[0].getsockname()[1]
    try:
        async with connect(f"ws://127.0.0.1:{port}") as ws:
            await ws.send(
                encoder_message(
                    {
                        "version_protocole": "2.0",
                        "type": "ping",
                        "payload": {"horodatage_client": 1.0},
                    },
                    direction="client",
                )
            )
            erreur = json.loads(await ws.recv())
            assert erreur["type"] == "error"
            assert erreur["payload"]["code"] == "hello_requis"
    finally:
        serveur._server.close()
        await serveur._server.wait_closed()

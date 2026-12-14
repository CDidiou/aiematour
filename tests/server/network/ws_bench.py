"""Banc d'essai WebSocket partagé : vrais sockets sur 127.0.0.1, horloge simulée.

La fixture ``banc`` est définie ici et importée par les modules qui l'utilisent
(pas de second ``conftest.py`` : mypy refuse deux modules ``conftest`` quand il
analyse tout ``tests/``). Aucun test n'attend réellement 60 secondes :
l'écoulement du temps passe par ``Horloge``.
"""

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any

import pytest
from websockets.asyncio.client import ClientConnection, connect
from websockets.asyncio.server import serve

from aiematour.commun.protocole import encoder_message
from aiematour.server.serveur_websocket import ServeurWebSocket

DELAI_RECONNEXION = 60


class Horloge:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def msg(type_, payload=None, **enveloppe):
    """Message client encodé ; ``enveloppe`` ajoute des champs (ex. ``partie_id``)."""
    return encoder_message(
        {
            "version_protocole": "1.0",
            "type": type_,
            "payload": payload or {},
            **enveloppe,
        },
        direction="client",
    )


async def recevoir(ws: ClientConnection, delai: float = 2.0) -> dict[str, Any]:
    message: dict[str, Any] = json.loads(await asyncio.wait_for(ws.recv(), timeout=delai))
    return message


async def rien_a_recevoir(ws: ClientConnection, delai: float = 0.2) -> None:
    """Vérifie qu'aucun message n'arrive pendant ``delai`` secondes."""
    try:
        brut = await asyncio.wait_for(ws.recv(), timeout=delai)
    except TimeoutError:
        return
    raise AssertionError(f"message inattendu : {brut!r}")


async def attendre(condition, delai=2.0):
    """Attend qu'une condition côté serveur devienne vraie (sans sleep fixe)."""
    fin = asyncio.get_running_loop().time() + delai
    while not condition():
        if asyncio.get_running_loop().time() > fin:
            raise AssertionError("condition non atteinte dans le délai")
        await asyncio.sleep(0.005)


@dataclass
class Client:
    """Un joueur identifié : sa socket, son identifiant et son jeton de reprise."""

    ws: ClientConnection
    joueur_id: str
    jeton: str
    pseudo: str = ""


@dataclass
class Banc:
    serveur: ServeurWebSocket
    horloge: Horloge
    port: int
    clients: list = field(default_factory=list)

    async def saluer(self) -> tuple[ClientConnection, dict]:
        """Ouvre une socket et fait le hello ; renvoie (socket, welcome)."""
        ws = await connect(f"ws://127.0.0.1:{self.port}")
        self.clients.append(ws)
        await ws.send(msg("hello", {"version_client": "test"}))
        return ws, await recevoir(ws)

    async def ouvrir(self, pseudo, jeton=None):
        """Handshake complet ; renvoie (socket, welcome, réponse à connexion)."""
        ws, welcome = await self.saluer()
        payload = {"pseudo": pseudo}
        if jeton is not None:
            payload["jeton_reprise"] = jeton
        await ws.send(msg("connexion", payload))
        return ws, welcome, await recevoir(ws)

    async def joueur(self, pseudo: str) -> Client:
        """Raccourci : un nouveau joueur identifié."""
        ws, _, connecte = await self.ouvrir(pseudo)
        profil = connecte["payload"]["profil"]
        return Client(ws, profil["joueur_id"], connecte["payload"]["jeton_reprise"], pseudo)

    async def couper(self, ws, joueur_id):
        """Ferme la socket et attend que le serveur ait enregistré la déconnexion."""
        await ws.close()
        await attendre(lambda: self.serveur.joueurs[joueur_id].connexion is None)


@pytest.fixture(name="banc")
async def serveur_banc():
    """Serveur WebSocket réel sur un port libre, avec horloge simulée.

    Se demande par le paramètre ``banc`` ; le module de test importe la fonction
    sous le nom ``serveur_banc`` pour que pytest la découvre.
    """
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

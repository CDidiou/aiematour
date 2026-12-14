"""Banc d'essai WebSocket partagé : vrais sockets sur 127.0.0.1, horloge simulée.

La fixture ``banc`` est définie dans ``conftest.py``. Aucun test n'attend
réellement 60 secondes : l'écoulement du temps passe par ``Horloge``.
"""

import asyncio
import json
from dataclasses import dataclass, field

from websockets.asyncio.client import ClientConnection, connect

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


async def recevoir(ws: ClientConnection, delai: float = 2.0) -> dict:
    return json.loads(await asyncio.wait_for(ws.recv(), timeout=delai))


async def rien_a_recevoir(ws: ClientConnection, delai: float = 0.2) -> None:
    """Vérifie qu'aucun message n'arrive pendant ``delai`` secondes."""
    try:
        brut = await asyncio.wait_for(ws.recv(), timeout=delai)
    except TimeoutError:
        return
    raise AssertionError(f"message inattendu : {brut}")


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

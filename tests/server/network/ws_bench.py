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

from aiematour.commun.protocol import encoder_message
from aiematour.server.websocket_server import ServeurWebSocket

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
    message: dict[str, Any] = json.loads(
        await asyncio.wait_for(ws.recv(), timeout=delai)
    )
    return message


async def rien_a_recevoir(ws: ClientConnection, delai: float = 0.2) -> None:
    """Vérifie qu'aucun message n'arrive pendant ``delai`` secondes."""
    try:
        brut = await asyncio.wait_for(ws.recv(), timeout=delai)
    except TimeoutError:
        return
    raise AssertionError(f"message inattendu : {brut!r}")


async def vider(ws: ClientConnection, delai: float = 0.1) -> list[dict[str, Any]]:
    """Lit tout ce qui arrive jusqu'à un court silence (une socket jamais lue gêne sa fermeture)."""
    lus: list[dict[str, Any]] = []
    while True:
        try:
            lus.append(await recevoir(ws, delai))
        except TimeoutError:
            return lus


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


# ----------------------------------------------------------------------
# Parties : lancer un duel, faire avancer la simulation, poser une action
# ----------------------------------------------------------------------

POSE_A = (100, 450)  # le camp A joue en bas du terrain, le camp B en haut
POSE_B = (100, 150)


async def lire_jusqu(
    ws: ClientConnection, type_message: str, delai: float = 2.0
) -> list[dict[str, Any]]:
    """Lit les messages jusqu'au premier de ce type (inclus) et les renvoie tous."""
    lus: list[dict[str, Any]] = []
    while not lus or lus[-1]["type"] != type_message:
        lus.append(await recevoir(ws, delai))
    return lus


def action(
    partie_id: str,
    action_id: str,
    personnage: str = "Ninja",
    pos: tuple[float, float] = POSE_A,
) -> str:
    """Message client ``action`` : poser ``personnage`` en ``pos``."""
    x, y = pos
    return msg(
        "action",
        {
            "action_id": action_id,
            "action_type": "poser_personnage",
            "personnage": personnage,
            "x": x,
            "y": y,
        },
        partie_id=partie_id,
    )


async def resultat_de_pose(
    banc: "Banc", ws: ClientConnection, duel: "Duel"
) -> dict[str, Any]:
    """Attend que l'action envoyée soit en file, fait un tick, renvoie son ``action_result``.

    L'``action_result`` d'une pose part après son exécution au tick (decisions.md §7).
    """
    await attendre(lambda: len(duel.session.file_actions) > 0)
    await banc.avancer()
    return (await lire_jusqu(ws, "action_result"))[-1]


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
        return Client(
            ws, profil["joueur_id"], connecte["payload"]["jeton_reprise"], pseudo
        )

    async def couper(self, ws, joueur_id):
        """Ferme la socket et attend que le serveur ait enregistré la déconnexion."""
        await ws.close()
        await attendre(lambda: self.serveur.joueurs[joueur_id].connexion is None)

    async def avancer(self, pas: int = 1) -> None:
        """Fait avancer la simulation de ``pas`` pas, sans thread ni attente réelle."""
        for _ in range(pas):
            self.serveur.boucle.tick_une_fois()
            await asyncio.sleep(
                0
            )  # laisse la boucle réseau traiter la notification du pas

    async def lancer_duel(self, energie: float = 100) -> "Duel":
        """Alice crée un duel, Bob le rejoint, les deux se déclarent prêts.

        Renvoie la partie une fois ``debut_partie`` et le premier snapshot reçus
        par les deux joueurs. Les deux camps reçoivent ``energie`` pour que les
        poses ne dépendent pas de la recharge.
        """
        alice = await self.joueur("Alice")
        bob = await self.joueur("Bob")
        await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
        salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
        await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
        await alice.ws.send(msg("pret"))
        await bob.ws.send(msg("pret"))
        avant_alice = await lire_jusqu(alice.ws, "snapshot")
        avant_bob = await lire_jusqu(bob.ws, "snapshot")
        partie_id = avant_alice[-1]["partie_id"]
        duel = Duel(self, alice, bob, salon_id, partie_id, avant_alice, avant_bob)
        for camp in duel.partie().energie:
            duel.partie().energie[camp] = energie
        return duel


@dataclass
class Duel:
    """Une partie en cours entre Alice (camp A) et Bob (camp B)."""

    banc: Banc
    alice: Client
    bob: Client
    salon_id: str
    partie_id: str
    avant_alice: list[
        dict[str, Any]
    ]  # tout ce qu'Alice a reçu jusqu'au premier snapshot
    avant_bob: list[dict[str, Any]]

    @property
    def session(self):
        return self.banc.serveur.parties.obtenir(self.partie_id)

    def partie(self):
        return self.session.partie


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

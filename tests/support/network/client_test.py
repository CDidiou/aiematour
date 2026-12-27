"""Client de test minimal : un joueur qui parle le protocole, sans logique de jeu.

Il sert aux tests de bout en bout du serveur (vraies sockets, temps réel).
Il ne reconnecte rien tout seul : chaque test dit quand revenir et avec quel
jeton.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed

from tests.support.network.ws_bench import msg

Message = dict[str, Any]
DELAI_S = 10.0


class JoueurTest:
    def __init__(self, ws: ClientConnection, pseudo: str, port: int) -> None:
        self.ws = ws
        self.pseudo = pseudo
        self.port = port
        self.joueur_id = ""
        self.jeton = ""
        self.salon_id = ""
        self.partie_id = ""

    @classmethod
    async def connecter(
        cls, port: int, pseudo: str, jeton: str | None = None
    ) -> JoueurTest:
        """Ouvre la liaison et s'identifie ; ``jeton`` reprend une place."""
        joueur = cls(await connect(f"ws://127.0.0.1:{port}"), pseudo, port)
        await joueur.envoyer("hello", {"version_client": "test"})
        await joueur.attendre("welcome")
        payload: dict[str, str] = {"pseudo": pseudo}
        if jeton is not None:
            payload["jeton_reprise"] = jeton
        await joueur.envoyer("connexion", payload)
        reponse = await joueur.recevoir()
        assert reponse["type"] == "connecte", reponse
        joueur.joueur_id = reponse["payload"]["profil"]["joueur_id"]
        joueur.jeton = reponse["payload"]["jeton_reprise"]
        return joueur

    async def envoyer(
        self, type_: str, payload: dict[str, Any] | None = None, **enveloppe: Any
    ) -> None:
        await self.ws.send(msg(type_, payload, **enveloppe))

    async def recevoir(self, delai: float = DELAI_S) -> Message:
        message: Message = json.loads(await asyncio.wait_for(self.ws.recv(), delai))
        return message

    async def attendre(
        self,
        type_: str,
        condition: Callable[[Message], bool] = lambda _: True,
        delai: float = DELAI_S,
    ) -> Message:
        """Lit jusqu'au premier message de ce type qui remplit ``condition``."""
        async with asyncio.timeout(delai):
            while True:
                message = await self.recevoir(delai)
                if message["type"] == type_ and condition(message):
                    return message

    async def lire_pendant(self, secondes: float) -> list[Message]:
        """Tout ce qui arrive pendant ``secondes``."""
        lus: list[Message] = []
        boucle = asyncio.get_running_loop()
        fin = boucle.time() + secondes
        while (reste := fin - boucle.time()) > 0:
            try:
                lus.append(await self.recevoir(reste))
            except TimeoutError:
                break
        return lus

    async def attendre_fermeture(self, delai: float = DELAI_S) -> None:
        async with asyncio.timeout(delai):
            try:
                while True:
                    await self.ws.recv()
            except ConnectionClosed:
                return

    # -- Salons et parties ---------------------------------------------------------

    async def salon(
        self, condition: Callable[[dict[str, Any]], bool] = lambda _: True
    ) -> dict[str, Any]:
        message = await self.attendre(
            "salon", lambda m: condition(m["payload"]["salon"])
        )
        salon: dict[str, Any] = message["payload"]["salon"]
        return salon

    async def creer_salon(self, mode: str = "duel", **options: Any) -> dict[str, Any]:
        await self.envoyer("creer_salon", {"mode": mode, **options})
        salon = await self.salon()
        self.salon_id = salon["salon_id"]
        return salon

    async def rejoindre(self, salon_id: str) -> dict[str, Any]:
        await self.envoyer("rejoindre_salon", {"salon_id": salon_id})
        salon = await self.salon(lambda s: s["salon_id"] == salon_id)
        self.salon_id = salon_id
        return salon

    async def debut(self) -> Message:
        """Attend ``debut_partie`` et retient l'identifiant de la partie."""
        message = await self.attendre("debut_partie")
        self.partie_id = message["partie_id"]
        return message

    async def snapshot(self, tick_min: int = 0) -> Message:
        return await self.attendre(
            "snapshot",
            lambda m: m["partie_id"] == self.partie_id and m["tick"] >= tick_min,
        )

    async def poser(
        self, action_id: str, pos: tuple[float, float], personnage: str = "Ninja"
    ) -> None:
        await self.envoyer(
            "action",
            {
                "action_id": action_id,
                "action_type": "poser_personnage",
                "personnage": personnage,
                "x": pos[0],
                "y": pos[1],
            },
            partie_id=self.partie_id,
        )

    async def abandonner(self) -> None:
        await self.envoyer("abandonner", partie_id=self.partie_id)

    async def fermer(self) -> None:
        await self.ws.close()


async def lancer_duel(alice: JoueurTest, bob: JoueurTest) -> None:
    """Les deux joueurs d'un même salon se déclarent prêts et reçoivent la partie."""
    await alice.envoyer("pret")
    await bob.envoyer("pret")
    for joueur in (alice, bob):
        await joueur.debut()
        await joueur.snapshot()

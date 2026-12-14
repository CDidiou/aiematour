"""Canal d'émission : l'ordre d'arrivée suit l'ordre des ``seq``.

Le protocole (decisions.md §6) traite toute rupture de ``seq`` comme une perte
de synchronisation. Quand plusieurs tâches émettent vers le même client, il ne
suffit donc pas d'attribuer les ``seq`` dans l'ordre : il faut aussi que les
écritures sur la socket se fassent dans cet ordre.
"""

import asyncio
import json

import pytest
from websockets.exceptions import ConnectionClosedError

from aiematour.server.gestionnaire_connexions import Connexion
from aiematour.server.serveur_websocket import CanalClient


class FausseSocket:
    """Socket dont chaque envoi dure d'autant moins que son ``seq`` est grand.

    Sans protection, les messages tardifs (petits ``seq``) seraient donc
    dépassés par les suivants : l'arrivée serait dans l'ordre inverse.
    """

    def __init__(self, total: int) -> None:
        self.total = total
        self.recus: list[dict] = []

    async def send(self, brut: str) -> None:
        message = json.loads(brut)
        await asyncio.sleep((self.total - message["seq"]) * 0.002)
        self.recus.append(message)


async def test_emissions_concurrentes_arrivent_dans_l_ordre_des_seq():
    total = 12
    ws = FausseSocket(total)
    canal = CanalClient(ws, Connexion())

    await asyncio.gather(
        *(canal.envoyer("pong", {"horodatage_client": float(i)}) for i in range(total))
    )

    assert [m["seq"] for m in ws.recus] == list(range(1, total + 1))
    # Et le contenu suit : le i-ième appel porte le i-ième seq.
    assert [m["payload"]["horodatage_client"] for m in ws.recus] == [
        float(i) for i in range(total)
    ]


async def test_le_seq_repart_a_1_sur_un_canal_neuf():
    premier = CanalClient(FausseSocket(1), Connexion())
    second = CanalClient(FausseSocket(1), Connexion())

    await premier.envoyer("pong", {"horodatage_client": 1.0})
    await premier.envoyer("pong", {"horodatage_client": 2.0})
    await second.envoyer("pong", {"horodatage_client": 1.0})

    assert [m["seq"] for m in premier.ws.recus] == [1, 2]
    assert [m["seq"] for m in second.ws.recus] == [1]


async def test_un_envoi_en_echec_ne_bloque_pas_les_suivants():
    class SocketCapricieuse(FausseSocket):
        async def send(self, brut: str) -> None:
            if not self.recus and not getattr(self, "deja_echoue", False):
                self.deja_echoue = True
                raise ConnectionClosedError(None, None)
            await super().send(brut)

    ws = SocketCapricieuse(total=1)
    canal = CanalClient(ws, Connexion())

    with pytest.raises(ConnectionClosedError):
        await canal.envoyer("pong", {"horodatage_client": 1.0})
    await asyncio.wait_for(canal.envoyer("pong", {"horodatage_client": 2.0}), timeout=1)

    assert len(ws.recus) == 1  # le verrou a bien été libéré

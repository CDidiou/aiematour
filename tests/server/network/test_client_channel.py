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

from aiematour.server.connection_manager import Connexion
from aiematour.server.websocket_server import CanalClient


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


# ----------------------------------------------------------------------
# File d'émission : l'ordre est celui des demandes
# ----------------------------------------------------------------------


class SocketLente(FausseSocket):
    """Chaque envoi dure le même temps : seule la file garantit l'ordre."""

    def __init__(self, duree: float = 0.01) -> None:
        super().__init__(total=0)
        self.duree = duree

    async def send(self, brut: str) -> None:
        await asyncio.sleep(self.duree)
        self.recus.append(json.loads(brut))


async def test_un_envoi_en_fond_precede_un_envoi_demande_apres_lui():
    """Régression : la notification d'un état ne doit pas arriver après un état plus récent."""
    ws = SocketLente()
    canal = CanalClient(ws, Connexion())

    canal.envoyer_en_fond("pong", {"horodatage_client": 1.0})  # ancienne notification
    await canal.envoyer("pong", {"horodatage_client": 2.0})  # réponse plus récente

    assert [m["payload"]["horodatage_client"] for m in ws.recus] == [1.0, 2.0]
    assert [m["seq"] for m in ws.recus] == [1, 2]


async def test_un_envoi_en_fond_ne_fait_pas_attendre_l_appelant():
    ws = SocketLente(duree=0.05)
    canal = CanalClient(ws, Connexion())

    canal.envoyer_en_fond("pong", {"horodatage_client": 1.0})

    assert ws.recus == []  # rien n'est encore parti : l'appelant a déjà la main
    await asyncio.sleep(0.2)
    assert len(ws.recus) == 1


async def test_un_destinataire_parti_n_empeche_pas_les_envois_suivants_et_ne_fait_pas_de_bruit(
    caplog,
):
    class SocketMorte(FausseSocket):
        def __init__(self) -> None:
            super().__init__(total=0)
            self.vivante = False

        async def send(self, brut: str) -> None:
            if not self.vivante:
                raise ConnectionClosedError(None, None)
            await super().send(brut)

    ws = SocketMorte()
    canal = CanalClient(ws, Connexion())

    canal.envoyer_en_fond("pong", {"horodatage_client": 1.0})
    await asyncio.sleep(0.05)
    ws.vivante = True
    await canal.envoyer("pong", {"horodatage_client": 2.0})

    assert len(ws.recus) == 1
    assert "Échec d'un envoi en fond" not in caplog.text


async def test_un_echec_inattendu_en_fond_est_journalise(caplog):
    class SocketCassee(FausseSocket):
        async def send(self, brut: str) -> None:
            raise RuntimeError("panne")

    canal = CanalClient(SocketCassee(total=0), Connexion())

    canal.envoyer_en_fond("pong", {"horodatage_client": 1.0})
    await asyncio.sleep(0.05)

    assert "Échec d'un envoi en fond" in caplog.text


async def test_fermer_libere_ceux_qui_attendent_un_envoi():
    ws = SocketLente(duree=0.2)
    canal = CanalClient(ws, Connexion())
    en_cours = asyncio.create_task(canal.envoyer("pong", {"horodatage_client": 1.0}))
    en_attente = asyncio.create_task(canal.envoyer("pong", {"horodatage_client": 2.0}))
    await asyncio.sleep(0.02)  # le premier est en train d'être écrit, le second attend

    canal.fermer()

    for tache in (en_cours, en_attente):
        resultat = await asyncio.gather(tache, return_exceptions=True)
        assert isinstance(
            resultat[0], asyncio.CancelledError
        )  # personne ne reste bloqué
    assert ws.recus == []


async def test_un_snapshot_qui_ne_peut_etre_construit_ne_consomme_pas_de_seq():
    ws = SocketLente(duree=0)
    canal = CanalClient(ws, Connexion())

    def construire_en_echec(seq: int) -> dict:
        raise LookupError("partie disparue")

    with pytest.raises(LookupError):
        await canal.envoyer_snapshot(construire_en_echec)
    etat = {
        "etat": "en_cours",
        "mon_camp": "A",
        "energie": 1,
        "energie_max": 10,
        "tours": [],
        "soldats": [],
        "tirs": [],
    }
    tick = await canal.envoyer_snapshot(
        lambda seq: {
            "version_protocole": "1.0",
            "type": "snapshot",
            "partie_id": "p",
            "tick": 7,
            "seq": seq,
            "payload": etat,
        }
    )

    assert tick == 7
    assert [m["seq"] for m in ws.recus] == [1]  # aucun trou

"""Accès et limites sur de vraies sockets ; le proxy est simulé par son en-tête."""

import asyncio
import json

from tests.support.tickets import payload_connexion, ticket
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from aiematour.server.protection import ControleAcces
from aiematour.server.websocket_server import ServeurWebSocket

CODE = "tour-secrete"
INTERNET = {"X-Forwarded-For": "8.8.8.8"}


def _message(type_, **payload):
    return json.dumps({"version_protocole": "2.0", "type": type_, "payload": payload})


async def _demarrer(**options):
    serveur = ServeurWebSocket(host="127.0.0.1", port=0, **options)
    pret = asyncio.Event()
    tache = asyncio.create_task(serveur.demarrer(pret=lambda *_: pret.set()))
    await asyncio.wait_for(pret.wait(), 5)
    return serveur, tache


async def _arreter(serveur, tache):
    serveur.demander_arret("test")
    await asyncio.wait_for(tache, 5)


async def _recevoir(ws):
    return json.loads(await asyncio.wait_for(ws.recv(), 3))


async def _ouvrir(serveur, *, en_tetes=None, **hello):
    """Envoie ``hello`` et renvoie la liaison avec la première réponse."""
    ws = await connect(
        f"ws://127.0.0.1:{serveur.port_effectif}", additional_headers=en_tetes
    )
    await ws.send(_message("hello", version_client="test", **hello))
    return ws, await _recevoir(ws)


async def _saluer_et_entrer(serveur, **connexion):
    """Invité venu d'Internet : ``hello`` puis ``connexion`` avec son ticket."""
    ws, welcome = await _ouvrir(serveur, en_tetes=INTERNET)
    assert welcome["type"] == "welcome"  # aucun code demandé à ce stade
    await ws.send(_message("connexion", ticket=ticket(None), **connexion))
    return ws, await _recevoir(ws)


async def test_par_le_proxy_seul_le_bon_code_ouvre_la_partie():
    serveur, tache = await _demarrer(acces=ControleAcces(CODE))
    try:
        for connexion in ({}, {"code_acces": "faux"}):
            ws, reponse = await _saluer_et_entrer(serveur, **connexion)
            assert reponse["payload"]["code"] == "acces_refuse"
            await asyncio.wait_for(ws.wait_closed(), 3)
            assert ws.close_code == 1008

        ws, reponse = await _saluer_et_entrer(serveur, code_acces=CODE)
        assert reponse["type"] == "connecte"
        await ws.close()
        ws, _ = await _ouvrir(serveur)  # la machine elle-même : sans code
        await ws.send(_message("connexion", ticket=ticket(None)))
        assert (await _recevoir(ws))["type"] == "connecte"
        await ws.close()
    finally:
        await _arreter(serveur, tache)


async def test_le_motif_arrive_avant_la_fermeture():
    """Godot perd un message reçu en même temps que la fermeture."""
    serveur, tache = await _demarrer(acces=ControleAcces(CODE))
    try:
        ws, reponse = await _saluer_et_entrer(serveur)
        assert reponse["type"] == "error"
        await asyncio.sleep(0.2)
        assert ws.close_code is None  # le client a le temps de fermer lui-même
        await ws.close()
        assert ws.close_code == 1000
    finally:
        await _arreter(serveur, tache)


async def test_un_client_trop_bavard_est_deconnecte():
    serveur, tache = await _demarrer(messages_max_par_s=5)
    try:
        ws, _ = await _ouvrir(serveur)
        recus = []
        try:
            for _ in range(30):
                await ws.send(_message("ping", horodatage_client=1.0))
            while True:
                recus.append(await _recevoir(ws))
        except ConnectionClosed:
            pass
        assert recus[-1]["payload"]["code"] == "trop_de_messages"
        assert ws.close_code == 1008
    finally:
        await _arreter(serveur, tache)


async def test_les_connexions_sont_plafonnees_et_la_place_se_libere():
    serveur, tache = await _demarrer(connexions_max=1)
    try:
        premier, _ = await _ouvrir(serveur)
        second, reponse = await _ouvrir(serveur)
        assert reponse["payload"]["code"] == "serveur_complet"
        await second.close()
        await premier.close()
        await asyncio.sleep(0.1)
        troisieme, reponse = await _ouvrir(serveur)
        assert reponse["type"] == "welcome"
        await troisieme.close()
    finally:
        await _arreter(serveur, tache)


async def test_au_dela_du_maximum_de_parties_le_demarrage_est_refuse():
    serveur, tache = await _demarrer(parties_max=1)

    async def solo(pseudo):
        ws, _ = await _ouvrir(serveur)
        await ws.send(_message("connexion", **payload_connexion(pseudo)))
        await _recevoir(ws)
        await ws.send(_message("creer_salon", mode="solo", difficulte="easy"))
        await _recevoir(ws)
        await ws.send(_message("pret"))
        return ws, await _recevoir(ws)

    try:
        alice, _ = await solo("Alice")
        bob, reponse = await solo("Bob")
        assert reponse["type"] == "refus"
        assert reponse["payload"]["code"] == "serveur_complet"
        await alice.close()
        await bob.close()
    finally:
        await _arreter(serveur, tache)

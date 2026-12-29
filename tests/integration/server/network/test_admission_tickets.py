"""Entrée sur le serveur : ticket, pseudo des invités, délai de connexion."""

import json

from tests.support.network.ws_bench import msg, recevoir
from tests.support.network.ws_bench import serveur_banc as serveur_banc  # noqa: PLC0414 (fixture)
from tests.support.tickets import ticket


async def _presenter(banc, payload):
    ws, _ = await banc.saluer()
    await ws.send(msg("connexion", payload))
    return ws, await recevoir(ws)


async def test_un_invite_recoit_un_pseudo_impose_et_unique(banc):
    pseudos = set()
    for _ in range(3):
        _, reponse = await _presenter(banc, {"ticket": ticket(None)})
        profil = reponse["payload"]["profil"]
        assert profil["compte"] is False
        assert profil["pseudo"].startswith("Invité-")
        pseudos.add(profil["pseudo"])
    assert len(pseudos) == 3


async def test_un_compte_garde_son_pseudo(banc):
    _, reponse = await _presenter(banc, {"ticket": ticket("Alice")})
    profil = reponse["payload"]["profil"]
    assert (profil["pseudo"], profil["compte"]) == ("Alice", True)


async def test_un_ticket_ne_sert_qu_une_fois(banc):
    jeton = ticket(None)
    await _presenter(banc, {"ticket": jeton})
    ws, reponse = await _presenter(banc, {"ticket": jeton})
    assert reponse["type"] == "error"
    assert reponse["payload"]["code"] == "ticket_deja_utilise"
    await ws.wait_closed()
    assert ws.close_code == 1008
    assert len(banc.serveur.joueurs) == 1


async def test_un_ticket_d_une_autre_instance_est_refuse(banc):
    _, reponse = await _presenter(banc, {"ticket": ticket(None, aud="ailleurs")})
    assert reponse["payload"]["code"] == "ticket_autre_instance"
    assert banc.serveur.joueurs == {}


async def test_sans_ticket_ni_jeton_le_message_est_invalide(banc):
    ws, _ = await banc.saluer()
    message = {"version_protocole": "2.0", "type": "connexion", "payload": {}}
    await ws.send(json.dumps(message))  # ``msg`` refuserait de le composer
    assert (await recevoir(ws))["payload"]["code"] == "message_invalide"


async def test_un_client_muet_perd_sa_place(banc):
    banc.serveur.delai_connexion_s = 0.05
    ws, _ = await banc.saluer()
    reponse = await recevoir(ws)
    assert reponse["payload"]["code"] == "delai_connexion_depasse"
    await ws.wait_closed()
    assert ws.close_code == 1008


async def test_un_client_identifie_n_est_pas_coupe(banc):
    banc.serveur.delai_connexion_s = 0.05
    client = await banc.joueur("Alice")
    await client.ws.send(msg("lister_salons"))
    assert (await recevoir(client.ws))["type"] == "salons"
    await client.ws.send(msg("ping", {"horodatage_client": 1.0}))
    assert (await recevoir(client.ws, 0.5))["type"] == "pong"

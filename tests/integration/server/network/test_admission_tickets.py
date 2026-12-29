"""Entrée sur le serveur : ticket, pseudo des invités, délai de connexion."""

import asyncio
import json

from tests.support.network.ws_bench import msg, recevoir
from tests.support.network.ws_bench import serveur_banc as serveur_banc  # noqa: PLC0414 (fixture)
from tests.support.tickets import ticket
from websockets.asyncio.client import connect

from aiematour.server.protection import ControleAcces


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


async def test_une_instance_peut_refuser_les_invites(banc):
    banc.serveur._admission.invites_acceptes = False
    jeton = ticket(None)
    ws, reponse = await _presenter(banc, {"ticket": jeton})
    assert reponse["payload"]["code"] == "invites_refuses"
    await ws.wait_closed()
    assert ws.close_code == 1008
    assert banc.serveur.joueurs == {}
    # Un compte n'est pas concerné.
    _, reponse = await _presenter(banc, {"ticket": ticket("Alice")})
    assert reponse["type"] == "connecte"


async def test_quatre_invites_au_plus_par_adresse(banc):
    invites = [await _presenter(banc, {"ticket": ticket(None)}) for _ in range(4)]
    jeton = ticket(None)
    _, reponse = await _presenter(banc, {"ticket": jeton})
    assert reponse["payload"]["code"] == "trop_de_connexions_invitees"
    # La limite ne touche pas les comptes.
    _, reponse = await _presenter(banc, {"ticket": ticket("Alice")})
    assert reponse["type"] == "connecte"
    # Une déconnexion libère la place, et le ticket refusé n'est pas consommé.
    ws, connecte = invites[0]
    await ws.close()
    for _ in range(100):
        _, reponse = await _presenter(banc, {"ticket": jeton})
        if reponse["type"] == "connecte":
            break
        await asyncio.sleep(0.02)
    assert reponse["type"] == "connecte"
    # La reprise n'est pas bloquée, même la limite atteinte.
    jeton_reprise = connecte["payload"]["jeton_reprise"]
    _, reponse = await _presenter(banc, {"jeton_reprise": jeton_reprise})
    assert reponse["type"] == "connecte"
    # Revenu, il compte de nouveau : cinq invités connectés, aucun de plus.
    _, reponse = await _presenter(banc, {"ticket": ticket(None)})
    assert reponse["payload"]["code"] == "trop_de_connexions_invitees"


async def test_la_limite_suit_l_adresse_derriere_le_proxy(banc):
    banc.serveur._admission.connexions_invitees_max = 1
    admission = banc.serveur._admission
    admission.acces = ControleAcces("tour-secrete")

    async def depuis(adresse):
        url = f"ws://127.0.0.1:{banc.port}"
        ws = await connect(url, additional_headers={"X-Forwarded-For": adresse})
        await ws.send(msg("hello", {"version_client": "essai"}))
        await recevoir(ws)
        charge = {"ticket": ticket(None), "code_acces": "tour-secrete"}
        await ws.send(msg("connexion", charge))
        return ws, await recevoir(ws)

    ouvertes = []
    for adresse, attendu in (
        ("203.0.113.1", "connecte"),
        ("203.0.113.2", "connecte"),
        ("203.0.113.1", "error"),
    ):
        ws, reponse = await depuis(adresse)
        ouvertes.append(ws)
        assert reponse["type"] == attendu
    for ws in ouvertes:
        await ws.close()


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

"""Comportement du serveur face à chaque type de message, tel que vu du client.

Tests de caractérisation écrits avant le découpage de ``_gerer_client`` en
handlers : ils figent les codes de refus et les réponses de l'existant, pour
que le refactor ne change rien d'observable.
"""

import json
from pathlib import Path

import pytest
from tests.support.network.ws_bench import msg, recevoir, serveur_banc  # noqa: F401  (fixture « banc »)
from tests.support.tickets import payload_connexion

PING = {"horodatage_client": 12.5}
EXEMPLES_CLIENT = Path(__file__).resolve().parents[4] / "contracts/examples/client"


async def refus_de(ws, type_message, payload=None, **enveloppe):
    await ws.send(msg(type_message, payload, **enveloppe))
    reponse = await recevoir(ws)
    assert reponse["type"] == "refus", reponse
    assert reponse["payload"]["type_demande"] == type_message
    return reponse["payload"]["code"]


# ----------------------------------------------------------------------
# Avant l'identification
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("type_message", "payload", "enveloppe"),
    [
        ("lister_salons", {}, {}),
        ("creer_salon", {"mode": "duel"}, {}),
        ("rejoindre_salon", {"salon_id": "inconnu"}, {}),
        ("pret", {}, {}),
        ("quitter_salon", {}, {}),
        ("abandonner", {}, {"partie_id": "p1"}),
    ],
)
async def test_operation_refusee_tant_que_non_identifie(
    banc, type_message, payload, enveloppe
):
    ws, _ = await banc.saluer()

    code = await refus_de(ws, type_message, payload, **enveloppe)

    assert code == "non_identifie"


async def test_ping_repond_pong_meme_non_identifie(banc):
    ws, _ = await banc.saluer()

    await ws.send(msg("ping", PING))
    pong = await recevoir(ws)

    assert pong["type"] == "pong"
    assert pong["payload"] == PING
    assert pong["seq"] == 2  # welcome = 1


async def test_ping_repond_pong_une_fois_identifie(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(msg("ping", PING))
    pong = await recevoir(alice.ws)

    assert (pong["type"], pong["payload"]) == ("pong", PING)


async def test_seconde_identification_sur_la_meme_connexion_refusee(banc):
    alice = await banc.joueur("Alice")

    code = await refus_de(alice.ws, "connexion", payload_connexion("Autre"))

    assert code == "deja_identifie"
    # La connexion reste utilisable et le joueur inchangé.
    await alice.ws.send(msg("ping", PING))
    assert (await recevoir(alice.ws))["type"] == "pong"
    assert banc.serveur.joueurs[alice.joueur_id].pseudo == "Alice"


async def test_second_hello_n_est_pas_une_operation_supportee(banc):
    alice = await banc.joueur("Alice")

    code = await refus_de(alice.ws, "hello", {"version_client": "test"})

    assert code == "operation_non_supportee"


# ----------------------------------------------------------------------
# Parties : pas encore branchées sur le transport
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("type_message", "payload"),
    [
        (
            "action",
            {
                "action_id": "a1",
                "action_type": "poser_personnage",
                "personnage": "Ninja",
                "x": 100,
                "y": 450,
            },
        ),
        ("resync_request", {}),
        ("abandonner", {}),
    ],
)
async def test_messages_de_partie_refuses_tant_que_les_parties_ne_demarrent_pas(
    banc, type_message, payload
):
    alice = await banc.joueur("Alice")

    code = await refus_de(alice.ws, type_message, payload, partie_id="p1")

    assert code == "partie_non_demarree"


# ----------------------------------------------------------------------
# Salons : réponses au demandeur
# ----------------------------------------------------------------------


async def test_creer_salon_repond_l_etat_du_salon(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(msg("creer_salon", {"mode": "duel", "difficulte": "normal"}))
    reponse = await recevoir(alice.ws)

    salon = reponse["payload"]["salon"]
    assert reponse["type"] == "salon"
    assert (salon["mode"], salon["difficulte"], salon["statut"]) == (
        "duel",
        "normal",
        "attente",
    )
    assert salon["participants"] == [
        {
            "pseudo": "Alice",
            "pret": False,
            "camp": "A",
            "joueur_id": alice.joueur_id,
            "compte": True,
        }
    ]
    assert salon["capacite_max"] == 2


async def test_creer_un_second_salon_est_refuse(banc):
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    await recevoir(alice.ws)

    code = await refus_de(alice.ws, "creer_salon", {"mode": "duel"})

    assert code == "deja_dans_un_salon"


@pytest.mark.parametrize("exemple", ["creer_salon", "creer_salon_solo"])
async def test_les_exemples_publies_de_creer_salon_sont_acceptes(banc, exemple):
    """Un exemple valide pour le schéma doit aussi l'être pour le serveur."""
    message = json.loads((EXEMPLES_CLIENT / f"{exemple}.json").read_text("utf-8"))
    alice = await banc.joueur("Alice")

    await alice.ws.send(json.dumps(message))
    reponse = await recevoir(alice.ws)

    assert reponse["type"] == "salon", reponse


async def test_creer_salon_mode_inconnu_refuse(banc):
    alice = await banc.joueur("Alice")

    code = await refus_de(alice.ws, "creer_salon", {"mode": "battle_royale"})

    assert code == "mode_invalide"


async def test_lister_salons_ne_montre_que_les_salons_rejoignables(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]

    await bob.ws.send(msg("lister_salons"))
    avant = await recevoir(bob.ws)
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)
    await bob.ws.send(msg("lister_salons"))
    apres = await recevoir(bob.ws)

    assert [s["salon_id"] for s in avant["payload"]["salons"]] == [salon_id]
    assert apres["payload"]["salons"] == []  # complet


async def test_rejoindre_repond_l_etat_a_deux_joueurs(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]

    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    reponse = await recevoir(bob.ws)

    assert reponse["type"] == "salon"
    assert reponse["payload"]["salon"]["participants"] == [
        {
            "pseudo": "Alice",
            "pret": False,
            "camp": "A",
            "joueur_id": alice.joueur_id,
            "compte": True,
        },
        {
            "pseudo": "Bob",
            "pret": False,
            "camp": "B",
            "joueur_id": bob.joueur_id,
            "compte": True,
        },
    ]


async def test_rejoindre_un_salon_inconnu_refuse(banc):
    bob = await banc.joueur("Bob")

    code = await refus_de(bob.ws, "rejoindre_salon", {"salon_id": "inconnu"})

    assert code == "salon_introuvable"


async def test_rejoindre_un_salon_complet_refuse(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    carl = await banc.joueur("Carl")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)

    code = await refus_de(carl.ws, "rejoindre_salon", {"salon_id": salon_id})

    assert code == "salon_complet"


async def test_rejoindre_un_salon_solo_refuse(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "solo"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]

    code = await refus_de(bob.ws, "rejoindre_salon", {"salon_id": salon_id})

    assert code == "salon_solo_prive"


async def test_pret_repond_l_etat_du_salon(banc):
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    await recevoir(alice.ws)

    await alice.ws.send(msg("pret"))
    reponse = await recevoir(alice.ws)

    assert reponse["type"] == "salon"
    assert reponse["payload"]["salon"]["participants"][0]["pret"] is True


async def test_pret_hors_salon_refuse(banc):
    alice = await banc.joueur("Alice")

    code = await refus_de(alice.ws, "pret")

    assert code == "pas_dans_un_salon"


async def test_quitter_repond_l_etat_restant(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)

    await bob.ws.send(msg("quitter_salon"))
    reponse = await recevoir(bob.ws)

    assert reponse["type"] == "salon"
    assert [p["pseudo"] for p in reponse["payload"]["salon"]["participants"]] == [
        "Alice"
    ]


async def test_quitter_hors_salon_refuse(banc):
    alice = await banc.joueur("Alice")

    code = await refus_de(alice.ws, "quitter_salon")

    assert code == "pas_dans_un_salon"


# ----------------------------------------------------------------------
# Handshake et messages invalides
# ----------------------------------------------------------------------


async def test_version_de_protocole_incompatible_ferme_la_connexion(banc):
    from websockets.asyncio.client import connect

    ws = await connect(f"ws://127.0.0.1:{banc.port}")
    banc.clients.append(ws)
    await ws.send(
        json.dumps(
            {
                "version_protocole": "9.9",
                "type": "hello",
                "payload": {"version_client": "test"},
            }
        )
    )

    welcome = await recevoir(ws)
    await ws.wait_closed()

    assert welcome["type"] == "welcome"
    assert welcome["payload"]["version_acceptee"] is False
    assert ws.close_code == 1002


async def test_message_invalide_repond_error_et_ferme(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(json.dumps({"n": "importe quoi"}))
    erreur = await recevoir(alice.ws)
    await alice.ws.wait_closed()

    assert erreur["type"] == "error"
    assert erreur["payload"]["code"] == "message_invalide"
    assert alice.ws.close_code == 1002

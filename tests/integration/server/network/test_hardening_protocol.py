"""Durcissement V2 (roadmap, étape 3) : actions non autorisées, resynchronisation, arrêt.

Deux bancs :

- ``banc`` (``ws_bench``) : horloge simulée, pas de simulation pilotés à la main ;
- ``serveur_reel`` (``live_server``) : serveur démarré par son chemin de
  production (options WebSocket réelles, vraie boucle de simulation, temps
  réel), pour ce qui en dépend : taille maximale des messages, arrêt, expiration.
"""

import asyncio
import json
import threading
import time

import pytest
from tests.support.network.live_server import serveur_reel  # noqa: F401  (fixture)
from tests.support.network.ws_bench import (
    POSE_A,
    POSE_B,
    action,
    attendre,
    lire_jusqu,
    msg,
    recevoir,
    resultat_de_pose,
    rien_a_recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
    vider,
)
from websockets.exceptions import ConnectionClosed

from aiematour.common.camp import Camp


def brut(type_message, payload, **enveloppe):
    """Message client *sans* validation locale : pour envoyer ce que le protocole refuse."""
    return json.dumps(
        {
            "version_protocole": "1.0",
            "type": type_message,
            "payload": payload,
            **enveloppe,
        }
    )


# ----------------------------------------------------------------------
# Actions non autorisées
# ----------------------------------------------------------------------


async def test_un_tiers_identifie_ne_peut_rien_dans_la_partie_des_autres(banc):
    duel = await banc.lancer_duel()
    chloe = await banc.joueur("Chloé")

    for message in (
        action(duel.partie_id, "c1"),
        msg("resync_request", {}, partie_id=duel.partie_id),
        msg("abandonner", partie_id=duel.partie_id),
    ):
        await chloe.ws.send(message)
        refus = await recevoir(chloe.ws)
        assert refus["type"] == "refus"
        assert refus["payload"]["code"] == "partie_non_demarree"

    assert duel.partie().etat == "en_cours"  # l'abandon d'un tiers ne finit rien
    assert duel.partie().soldats == []
    await banc.avancer()
    assert (await recevoir(duel.alice.ws))["type"] == "snapshot"  # la partie continue
    await rien_a_recevoir(chloe.ws)  # le tiers ne reçoit aucun état de la partie


async def test_un_joueur_ne_peut_pas_abandonner_a_la_place_de_l_autre(banc):
    duel = await banc.lancer_duel()

    await duel.bob.ws.send(msg("abandonner", partie_id=duel.partie_id))
    fin = (await lire_jusqu(duel.alice.ws, "partie_finished"))[-1]

    # Bob a abandonné : c'est lui qui perd, jamais Alice.
    assert fin["payload"]["vainqueur"] == "A"


@pytest.mark.parametrize(
    ("pose", "motif"),
    [
        (POSE_B, "position_invalide"),  # zone du camp adverse
        ((99999, 99999), "position_invalide"),  # très loin du terrain
        ((-50, 450), "position_invalide"),  # hors du terrain
    ],
)
async def test_une_pose_hors_de_sa_zone_est_refusee_sans_couter_d_energie(
    banc, pose, motif
):
    duel = await banc.lancer_duel(energie=100)
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", pose))
    resultat = await resultat_de_pose(banc, duel.alice.ws, duel)

    assert resultat["payload"]["status"] == "rejected"
    assert resultat["payload"]["reason"] == motif
    assert duel.partie().soldats == []
    # Rien n'a été dépensé : l'énergie est à son plafond (celui que le tick impose).
    assert (
        duel.partie().energie[Camp.A] == duel.partie().regles.pour(Camp.A).energie_max
    )
    await vider(duel.bob.ws)


async def test_une_pose_refusee_peut_etre_corrigee_avec_un_nouvel_identifiant(banc):
    duel = await banc.lancer_duel(energie=100)
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", POSE_B))
    refusee = await resultat_de_pose(banc, duel.alice.ws, duel)
    assert refusee["payload"]["status"] == "rejected"

    await duel.alice.ws.send(action(duel.partie_id, "a2", "Ninja", POSE_A))
    acceptee = await resultat_de_pose(banc, duel.alice.ws, duel)

    assert acceptee["payload"]["status"] == "accepted"
    assert len(duel.partie().soldats) == 1
    await vider(duel.bob.ws)


@pytest.mark.parametrize(
    "payload",
    [
        {"action_id": "a1", "action_type": "poser_personnage", "personnage": "Ninja"},
        {
            "action_id": "a" * 65,
            "action_type": "poser_personnage",
            "personnage": "Ninja",
            "x": 100,
            "y": 450,
        },
        {
            "action_id": "a1",
            "action_type": "poser_personnage",
            "personnage": "Ninja",
            "x": "gauche",
            "y": 450,
        },
        {
            "action_id": "a1",
            "action_type": "lancer_une_bombe",
            "personnage": "Ninja",
            "x": 100,
            "y": 450,
        },
    ],
    ids=["champ_manquant", "action_id_trop_long", "x_non_numerique", "type_inconnu"],
)
async def test_une_action_malformee_ferme_la_connexion_sans_toucher_la_partie(
    banc, payload
):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(brut("action", payload, partie_id=duel.partie_id))
    erreur = await recevoir(duel.alice.ws)
    await duel.alice.ws.wait_closed()

    assert erreur["type"] == "error" and erreur["payload"]["code"] == "message_invalide"
    assert duel.alice.ws.close_code == 1002
    assert duel.partie().etat == "en_cours" and duel.partie().soldats == []
    # Alice est désormais déconnectée : la partie est suspendue, pas détruite,
    # et elle peut reprendre avec son jeton.
    await attendre(lambda: not duel.session.connecte)
    ws, _, connecte = await banc.ouvrir("Alice", jeton=duel.alice.jeton)
    assert connecte["type"] == "connecte"
    assert (await recevoir(ws))["type"] == "snapshot"
    assert duel.session.connecte


async def test_un_message_qui_n_est_pas_du_json_ferme_la_connexion_de_son_auteur_seul(
    banc,
):
    duel = await banc.lancer_duel()

    await duel.bob.ws.send("ceci n'est pas du json")
    await duel.bob.ws.wait_closed()

    assert duel.bob.ws.close_code == 1002
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)  # Alice reste utilisable
    assert duel.partie().etat == "en_cours"


# ----------------------------------------------------------------------
# Séquences et resynchronisation
# ----------------------------------------------------------------------


async def test_une_rafale_de_resynchronisations_garde_des_seq_contigus(banc):
    duel = await banc.lancer_duel()
    await banc.avancer(2)
    await vider(duel.alice.ws)

    for _ in range(25):
        await duel.alice.ws.send(msg("resync_request", {}, partie_id=duel.partie_id))
    recus = await vider(duel.alice.ws, delai=0.3)

    assert recus, "au moins un snapshot de resynchronisation"
    assert len(recus) <= 25  # les demandes simultanées se fondent, jamais plus
    assert all(m["type"] == "snapshot" for m in recus)
    seqs = [m["seq"] for m in recus]
    assert seqs == list(
        range(seqs[0], seqs[0] + len(seqs))
    )  # aucun trou, aucun doublon
    assert recus[-1]["tick"] == duel.session.tick  # le dernier est l'état courant
    await banc.avancer()
    suivant = await recevoir(duel.alice.ws)
    assert suivant["seq"] == seqs[-1] + 1  # le flux normal reprend sans trou
    await vider(duel.bob.ws)


async def test_une_resynchronisation_ne_change_ni_le_tick_ni_l_autre_joueur(banc):
    duel = await banc.lancer_duel()
    await banc.avancer(3)
    await vider(duel.bob.ws)
    tick = duel.session.tick

    for _ in range(5):
        await duel.alice.ws.send(msg("resync_request", {}, partie_id=duel.partie_id))
    await vider(duel.alice.ws, delai=0.2)

    assert duel.session.tick == tick
    await rien_a_recevoir(duel.bob.ws)


async def test_apres_une_resynchronisation_une_pose_reste_confirmee_une_fois(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Golem", POSE_A))
    await attendre(lambda: len(duel.session.file_actions) == 1)
    await duel.alice.ws.send(msg("resync_request", {}, partie_id=duel.partie_id))
    await banc.avancer()
    recus = await vider(duel.alice.ws, delai=0.3)

    resultats = [m for m in recus if m["type"] == "action_result"]
    assert [r["payload"]["status"] for r in resultats] == ["accepted"]
    assert len(duel.partie().soldats) == 1
    await vider(duel.bob.ws)


# ----------------------------------------------------------------------
# Taille des messages, arrêt, temps réel (serveur démarré comme en production)
# ----------------------------------------------------------------------


async def test_un_message_trop_gros_ferme_la_connexion_de_son_auteur_seulement(
    serveur_reel,  # noqa: F811
):
    alice, bob, partie_id = await serveur_reel.lancer_duel()

    await alice.ws.send(brut("ping", {"horodatage_client": 1, "x": "a" * 5000}))
    with pytest.raises(ConnectionClosed):
        await asyncio.wait_for(alice.ws.recv(), 2.0)

    assert alice.ws.close_code == 1009  # message trop grand
    await bob.ws.send(msg("ping", {"horodatage_client": 7}))  # ni le serveur ni Bob
    pong = (await lire_jusqu(bob.ws, "pong"))[-1]
    assert pong["payload"]["horodatage_client"] == 7
    # Alice n'est qu'absente : elle reprend sa partie.
    ws, connecte = await serveur_reel.ouvrir("Alice", jeton=alice.jeton)
    assert connecte["type"] == "connecte"
    assert (await lire_jusqu(ws, "snapshot"))[-1]["partie_id"] == partie_id


async def test_un_message_de_la_taille_maximale_reste_accepte(serveur_reel):  # noqa: F811
    alice = await serveur_reel.joueur("Alice")
    corps = {"horodatage_client": 1}
    rempli = brut("ping", corps, partie_id="p" * 10)
    assert len(rempli) < 4096

    await alice.ws.send(rempli)

    assert (await recevoir(alice.ws))["type"] == "pong"


async def test_l_arret_du_serveur_en_pleine_partie_ferme_tout_sans_rien_laisser(
    serveur_reel,  # noqa: F811
):
    alice, bob, _ = await serveur_reel.lancer_duel()
    assert any(t.name == "aiematour-game-loop" for t in threading.enumerate())

    debut = time.monotonic()
    await serveur_reel.serveur.fermer()
    duree = time.monotonic() - debut

    assert duree < 3.0, "l'arrêt ne doit pas attendre les clients"
    for client in (alice, bob):
        await asyncio.wait_for(client.ws.wait_closed(), 3.0)
        assert client.ws.close_code in (1001, 1006)
    assert not serveur_reel.serveur.boucle.active
    assert not any(t.name == "aiematour-game-loop" for t in threading.enumerate())


async def test_un_serveur_arrete_ne_reprend_plus_les_anciens_jetons(serveur_reel):  # noqa: F811
    """Après perte de l'hébergeur il n'y a pas de migration : plus rien n'écoute."""
    await serveur_reel.lancer_duel()
    port = serveur_reel.port

    await serveur_reel.serveur.fermer()

    with pytest.raises(OSError):
        _, _ = await asyncio.wait_for(
            asyncio.open_connection("127.0.0.1", port), timeout=1.0
        )


@pytest.mark.parametrize("serveur_reel", [{"delai_reconnexion_s": 1}], indirect=True)
async def test_en_temps_reel_le_delai_expire_et_l_adversaire_gagne(serveur_reel):  # noqa: F811
    alice, bob, _ = await serveur_reel.lancer_duel()

    debut = time.monotonic()
    await alice.ws.close()
    fin = (await lire_jusqu(bob.ws, "partie_finished"))[-1]
    attente = time.monotonic() - debut

    assert fin["payload"]["vainqueur"] == "B" and fin["payload"]["raison"] == "abandon"
    assert 0.9 <= attente < 3.0  # ni avant le délai, ni bien après
    _, reponse = await serveur_reel.ouvrir("Alice", jeton=alice.jeton)
    assert reponse["payload"]["code"] == "jeton_invalide"


@pytest.mark.parametrize("serveur_reel", [{"delai_reconnexion_s": 2}], indirect=True)
async def test_en_temps_reel_une_reprise_dans_le_delai_relance_la_simulation(
    serveur_reel,  # noqa: F811
):
    alice, bob, partie_id = await serveur_reel.lancer_duel()
    await alice.ws.close()
    await asyncio.sleep(0.6)  # absente un moment, bien avant la fin du délai
    ticks_bob = [
        m["tick"] for m in await vider(bob.ws, delai=0.2) if m["type"] == "snapshot"
    ]
    gele = max(ticks_bob, default=0)

    ws, connecte = await serveur_reel.ouvrir("Alice", jeton=alice.jeton)
    reprise = (await lire_jusqu(ws, "snapshot"))[-1]
    plus_tard = await lire_jusqu(ws, "snapshot")

    assert connecte["type"] == "connecte"
    assert reprise["tick"] >= gele
    assert reprise["partie_id"] == partie_id
    # la simulation tourne de nouveau, au rythme du serveur
    suite = [m["tick"] for m in plus_tard if m["type"] == "snapshot"]
    assert suite == sorted(suite)
    deadline = time.monotonic() + 3
    tick = suite[-1]
    while tick <= reprise["tick"] and time.monotonic() < deadline:
        tick = (await lire_jusqu(ws, "snapshot"))[-1]["tick"]
    assert tick > reprise["tick"]


# ----------------------------------------------------------------------
# resync_request : payloads incohérents (valeurs informatives côté serveur)
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {"dernier_tick_recu": -1, "derniere_seq_recue": 1},
        {"dernier_tick_recu": 10**9, "derniere_seq_recue": 1},
        {"dernier_tick_recu": 0, "derniere_seq_recue": 0},
        {"dernier_tick_recu": 0, "derniere_seq_recue": -5},
        {},  # tout omit
    ],
    ids=[
        "tick_negatif",
        "tick_futur",
        "seq_nulle",
        "seq_negative",
        "payload_vide",
    ],
)
async def test_resync_request_avec_valeurs_incoherentes_renvoie_letat_courant(
    banc, payload
):
    """Le serveur ignore les compteurs client : un snapshot complet courant suffit."""
    duel = await banc.lancer_duel()
    await banc.avancer(3)
    await vider(duel.alice.ws)
    tick = duel.session.tick

    await duel.alice.ws.send(msg("resync_request", payload, partie_id=duel.partie_id))
    snap = await recevoir(duel.alice.ws)

    assert snap["type"] == "snapshot"
    assert snap["tick"] == tick
    assert snap["partie_id"] == duel.partie_id
    assert duel.session.tick == tick  # la simulation n'a pas bougé
    await vider(duel.bob.ws)

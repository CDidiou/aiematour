"""Critères d'acceptation du duel LAN (decisions.md §9), de bout en bout.

Chaque test porte le numéro du critère qu'il valide. Vrais sockets sur
127.0.0.1, horloge simulée : aucun test n'attend réellement 60 secondes.
Le critère 11 est celui dont seule la moitié serveur est testable ici : le
client n'existe pas encore (voir la docstring du test).
"""

import json

from tests.support.network.ws_bench import (
    DELAI_RECONNEXION,
    POSE_A,
    POSE_B,
    action,
    attendre,
    lire_jusqu,
    msg,
    recevoir,
    resultat_de_pose,
    serveur_banc,  # noqa: F401  (fixture « banc »)
    vider,
)
from websockets.asyncio.client import connect

from aiematour.common.camp import Camp


async def reprendre(banc, client):
    ws, _, connecte = await banc.ouvrir(client.pseudo, jeton=client.jeton)
    client.ws = ws
    if connecte["type"] == "connecte":
        client.jeton = connecte["payload"]["jeton_reprise"]
    return ws, connecte


# 1 --------------------------------------------------------------------


async def test_01_deux_clients_obtiennent_deux_identites_distinctes(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")

    assert alice.joueur_id != bob.joueur_id
    assert alice.jeton != bob.jeton


# 2 --------------------------------------------------------------------


async def test_02_une_version_incompatible_est_refusee(banc):
    ws = await connect(f"ws://127.0.0.1:{banc.port}")
    banc.clients.append(ws)

    await ws.send(
        json.dumps(
            {
                "version_protocole": "0.9",
                "type": "hello",
                "payload": {"version_client": "t"},
            }
        )
    )
    welcome = await recevoir(ws)
    await ws.wait_closed()

    assert (
        welcome["type"] == "welcome" and welcome["payload"]["version_acceptee"] is False
    )
    assert ws.close_code == 1002


# 3 --------------------------------------------------------------------


async def test_03_un_joueur_reprend_son_identite_avec_son_jeton(banc):
    alice = await banc.joueur("Alice")
    await banc.couper(alice.ws, alice.joueur_id)

    _, connecte = await reprendre(banc, alice)

    assert connecte["payload"]["profil"]["joueur_id"] == alice.joueur_id


# 4 --------------------------------------------------------------------


async def test_04_un_ancien_jeton_ne_sert_plus_apres_renouvellement(banc):
    alice = await banc.joueur("Alice")
    ancien = alice.jeton
    await banc.couper(alice.ws, alice.joueur_id)
    await reprendre(banc, alice)  # le jeton est renouvelé
    assert alice.jeton != ancien

    _, _, reponse = await banc.ouvrir("Alice", jeton=ancien)

    assert reponse["payload"]["code"] == "jeton_invalide"


# 5 --------------------------------------------------------------------


async def test_05_une_nouvelle_connexion_remplace_l_ancienne(banc):
    alice = await banc.joueur("Alice")
    ancienne = alice.ws

    _, connecte = await reprendre(banc, alice)
    await ancienne.wait_closed()

    assert connecte["payload"]["profil"]["joueur_id"] == alice.joueur_id
    assert ancienne.close_code == 4001


# 6 --------------------------------------------------------------------


async def test_06_un_joueur_deconnecte_garde_sa_place_dans_son_salon(banc):
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]

    await banc.couper(alice.ws, alice.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION - 1

    assert banc.serveur.expirer_joueurs() == []
    assert [p.pseudo for p in banc.serveur.salons.obtenir(salon_id).participants] == [
        "Alice"
    ]
    await reprendre(banc, alice)
    assert banc.serveur.salons.salon_du_joueur(alice.joueur_id).salon_id == salon_id


# 7 --------------------------------------------------------------------


async def test_07_une_deconnexion_en_partie_suspend_la_simulation(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    await banc.avancer(5)

    assert duel.session.tick == 0
    assert not duel.session.connecte


# 8 --------------------------------------------------------------------


async def test_08_la_reconnexion_reprend_la_partie_au_meme_tick_logique(banc):
    duel = await banc.lancer_duel()
    await banc.avancer(4)
    await lire_jusqu(duel.bob.ws, "snapshot")
    tick_avant = duel.session.tick
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    await banc.avancer(3)  # suspendue : le tick ne bouge pas

    ws, _ = await reprendre(banc, duel.alice)
    reprise = await recevoir(ws)
    await banc.avancer()

    assert reprise["type"] == "snapshot" and reprise["tick"] == tick_avant == 4
    assert (await recevoir(ws))[
        "tick"
    ] == tick_avant + 1  # la partie continue au tick suivant


# 9 --------------------------------------------------------------------


async def test_09_une_action_repetee_renvoie_le_resultat_initial_sans_etre_rejouee(
    banc,
):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    initial = await resultat_de_pose(banc, duel.alice.ws, duel)

    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    repete = (await lire_jusqu(duel.alice.ws, "action_result"))[-1]

    assert repete["payload"] == initial["payload"]
    assert len(duel.partie().soldats) == 1


async def test_09_bis_l_action_repetee_apres_une_reprise_n_est_pas_rejouee(banc):
    """Le cas réel : la réponse s'est perdue avec la connexion, le client renvoie."""
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    initial = await resultat_de_pose(banc, duel.alice.ws, duel)
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    ws, _ = await reprendre(banc, duel.alice)
    await recevoir(ws)  # snapshot de reprise

    await ws.send(action(duel.partie_id, "a1"))

    assert (await lire_jusqu(ws, "action_result"))[-1]["payload"] == initial["payload"]
    assert len(duel.partie().soldats) == 1


# 10 -------------------------------------------------------------------


async def test_10_un_action_id_reutilise_avec_un_autre_contenu_est_rejete(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", POSE_A))
    await resultat_de_pose(banc, duel.alice.ws, duel)

    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", (300, 450)))
    refus = (await lire_jusqu(duel.alice.ws, "refus"))[-1]

    assert refus["payload"]["code"] == "action_id_reutilise"
    assert len(duel.partie().soldats) == 1


# 11 -------------------------------------------------------------------


async def test_11_une_rupture_de_seq_se_corrige_par_une_resynchronisation(banc):
    """Moitié serveur du critère : à la demande du client, un snapshot complet.

    Le suivi de ``seq`` et la décision de demander la resynchronisation
    appartiennent au client (specification.md §8.4), qui reste à écrire. Ici,
    un client simulé constate un trou dans les ``seq`` qu'il a reçus, demande
    la resynchronisation et reconstruit son état à partir de la réponse.
    """
    duel = await banc.lancer_duel()
    recus = []
    for _ in range(3):
        await banc.avancer()
        recus.append(await recevoir(duel.alice.ws))
    vus = [recus[0]["seq"], recus[2]["seq"]]  # le client « perd » le message du milieu
    assert vus[1] - vus[0] > 1  # trou détecté

    await duel.alice.ws.send(
        msg(
            "resync_request",
            {"dernier_tick_recu": recus[0]["tick"], "derniere_seq_recue": vus[0]},
            partie_id=duel.partie_id,
        )
    )
    reference = await recevoir(duel.alice.ws)

    assert reference["type"] == "snapshot" and reference["tick"] == 3
    assert reference["seq"] == recus[2]["seq"] + 1  # le flux reprend sans nouveau trou


# 12 -------------------------------------------------------------------


async def test_12_un_snapshot_reconstruit_integralement_l_etat_de_la_partie(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Golem", POSE_A))
    await duel.bob.ws.send(action(duel.partie_id, "b1", "Archer", POSE_B))
    await attendre(lambda: len(duel.session.file_actions) == 2)
    await banc.avancer()
    await lire_jusqu(duel.alice.ws, "action_result")
    await lire_jusqu(duel.bob.ws, "action_result")
    await banc.avancer(40)  # les soldats avancent, des tirs peuvent partir
    courant = await recevoir(duel.alice.ws)
    while courant["tick"] < duel.session.tick:  # les snapshots arrivent fusionnés
        courant = await recevoir(duel.alice.ws)
    etat = courant["payload"]
    partie = duel.partie()

    assert etat["etat"] == "en_cours" and etat["mon_camp"] == "A"
    assert abs(etat["energie"] - partie.energie[Camp.A]) < 1e-6
    assert [(t["id"], t["camp"], t["pv"], t["vivant"]) for t in etat["tours"]] == [
        (t.id, t.camp.value, t.pv, t.vivant) for t in partie.tours
    ]
    assert [(s["id"], s["camp"], s["nom"], s["pv"]) for s in etat["soldats"]] == [
        (s.id, s.camp.value, s.perso.nom, s.pv) for s in partie.soldats
    ]
    for vu, reel in zip(etat["soldats"], partie.soldats, strict=True):
        assert abs(vu["x"] - reel.x) < 1e-6 and abs(vu["y"] - reel.y) < 1e-6
    assert len(etat["tirs"]) == len(partie.tirs)
    await vider(duel.bob.ws)  # Bob n'a rien lu : on vide sa file avant la fermeture


# 13 -------------------------------------------------------------------


async def test_13_l_expiration_retire_du_salon_en_attente_et_abandonne_en_partie(banc):
    # Salon en attente : le joueur expiré est retiré, l'autre est prévenu.
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)
    await recevoir(alice.ws)
    await banc.couper(bob.ws, bob.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION
    assert banc.serveur.expirer_joueurs() == [bob.joueur_id]
    notification = await recevoir(alice.ws)
    assert [p["pseudo"] for p in notification["payload"]["salon"]["participants"]] == [
        "Alice"
    ]

    # Partie en cours : défaite par abandon.
    banc.horloge.t = 0
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION
    await banc.avancer()
    fin = await lire_jusqu(duel.bob.ws, "partie_finished")
    assert (
        fin[-1]["payload"]["vainqueur"] == "B"
        and fin[-1]["payload"]["raison"] == "abandon"
    )


# 14 -------------------------------------------------------------------


async def test_14_aucun_jeton_ne_circule_dans_les_messages_de_partie(banc):
    duel = await banc.lancer_duel()
    jetons = {duel.alice.jeton, duel.bob.jeton} | {
        p.token for p in duel.session.participants
    }
    vus = duel.avant_alice + duel.avant_bob
    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    vus.append(await resultat_de_pose(banc, duel.alice.ws, duel))
    await banc.avancer(2)
    vus += await vider(duel.bob.ws)
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    ancien = duel.alice.jeton
    ws, connecte = await reprendre(banc, duel.alice)
    jetons |= {ancien, duel.alice.jeton}
    vus.append(await recevoir(ws))  # snapshot de reprise
    await duel.bob.ws.send(msg("resync_request", {}, partie_id=duel.partie_id))
    vus.append(await recevoir(duel.bob.ws))
    assert (
        connecte["type"] == "connecte"
    )  # seul message autorisé à porter un jeton de reprise

    brut = json.dumps(vus)

    for jeton in jetons:
        assert jeton not in brut


# Scénario complet ------------------------------------------------------


async def test_un_duel_complet_du_salon_a_la_victoire(banc):
    """Le parcours d'une soirée LAN : salon, partie, coupure réseau, victoire."""
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")

    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("lister_salons"))
    assert [s["salon_id"] for s in (await recevoir(bob.ws))["payload"]["salons"]] == [
        salon_id
    ]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await alice.ws.send(msg("pret"))
    await bob.ws.send(msg("pret"))
    debut_a = await lire_jusqu(alice.ws, "snapshot")
    await lire_jusqu(bob.ws, "snapshot")
    partie_id = debut_a[-1]["partie_id"]
    session = banc.serveur.parties.obtenir(partie_id)
    for camp in Camp:
        session.partie.energie[camp] = 100

    await alice.ws.send(action(partie_id, "a1", "Golem", POSE_A))
    await bob.ws.send(action(partie_id, "b1", "Ninja", POSE_B))
    await attendre(lambda: len(session.file_actions) == 2)
    await banc.avancer()
    assert (await lire_jusqu(alice.ws, "action_result"))[-1]["payload"][
        "status"
    ] == "accepted"
    assert (await lire_jusqu(bob.ws, "action_result"))[-1]["payload"][
        "status"
    ] == "accepted"
    await banc.avancer()

    await banc.couper(bob.ws, bob.joueur_id)  # coupure réseau chez Bob
    await banc.avancer(3)
    tick = session.tick
    ws_b, _ = await reprendre(banc, bob)
    reprise = (await lire_jusqu(ws_b, "snapshot"))[-1]
    assert reprise["tick"] == tick

    for tour in session.partie.tours:
        if tour.camp is Camp.B:
            tour.pv = 0
    await banc.avancer()
    fin_a = (await lire_jusqu(alice.ws, "partie_finished"))[-1]
    fin_b = (await lire_jusqu(ws_b, "partie_finished"))[-1]

    assert fin_a["payload"]["vainqueur"] == fin_b["payload"]["vainqueur"] == "A"
    await alice.ws.send(msg("creer_salon", {"mode": "solo"}))
    assert (await recevoir(alice.ws))["type"] == "salon"  # prête à rejouer


# Capacité des salons ----------------------------------------------------


async def test_un_salon_n_accepte_que_deux_joueurs_au_plus(banc):
    alice = await banc.joueur("Alice")

    for capacite in (1, 3, 16):
        await alice.ws.send(
            msg("creer_salon", {"mode": "duel", "capacite_max": capacite})
        )
        refus = await recevoir(alice.ws)
        assert (
            refus["type"] == "refus"
            and refus["payload"]["code"] == "capacite_non_supportee"
        )
    assert banc.serveur.salons.lister() == []  # aucun salon n'a été créé

    await alice.ws.send(msg("creer_salon", {"mode": "duel", "capacite_max": 2}))
    assert (await recevoir(alice.ws))["payload"]["salon"]["capacite_max"] == 2


async def test_un_troisieme_joueur_ne_rejoint_pas_un_duel_complet(banc):
    duel = await banc.lancer_duel()
    chloe = await banc.joueur("Chloé")

    await chloe.ws.send(msg("rejoindre_salon", {"salon_id": duel.salon_id}))
    refus = await recevoir(chloe.ws)

    assert refus["type"] == "refus" and refus["payload"]["code"] in {
        "salon_complet",
        "salon_introuvable",
    }

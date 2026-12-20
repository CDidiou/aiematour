"""Échanges pendant la partie : snapshots, ``action``, ``resync_request``, ``abandonner``, fin.

La simulation est menée pas à pas (``banc.avancer``) : aucune attente réelle,
aucun thread. Le pont thread → asyncio est testé à part, avec le vrai thread.
"""

import asyncio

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

from aiematour.common.camp import Camp

# ----------------------------------------------------------------------
# Snapshots à chaque pas
# ----------------------------------------------------------------------


async def test_chaque_pas_envoie_un_snapshot_aux_deux_joueurs_de_leur_point_de_vue(
    banc,
):
    duel = await banc.lancer_duel()

    await banc.avancer()
    snap_a = await recevoir(duel.alice.ws)
    snap_b = await recevoir(duel.bob.ws)

    assert (snap_a["type"], snap_a["tick"], snap_a["partie_id"]) == (
        "snapshot",
        1,
        duel.partie_id,
    )
    assert (snap_a["payload"]["mon_camp"], snap_b["payload"]["mon_camp"]) == ("A", "B")
    assert snap_b["tick"] == 1


async def test_sans_pas_de_simulation_rien_n_est_envoye(banc):
    duel = await banc.lancer_duel()

    await rien_a_recevoir(duel.alice.ws)
    await rien_a_recevoir(duel.bob.ws)


async def test_les_snapshots_se_suivent_sans_trou_de_seq(banc):
    duel = await banc.lancer_duel()
    dernier = duel.avant_alice[-1]["seq"]

    for tick in (1, 2, 3):
        await banc.avancer()
        snap = await recevoir(duel.alice.ws)
        assert (snap["tick"], snap["seq"]) == (tick, dernier + tick)


async def test_un_client_en_retard_recoit_l_etat_le_plus_recent_pas_une_file_perimee(
    banc,
):
    """Dix pas avant que la boucle réseau ne passe : un seul snapshot, le plus récent."""
    duel = await banc.lancer_duel()

    for _ in range(10):
        banc.serveur.boucle.tick_une_fois()  # sans rendre la main à la boucle réseau
    snap = await recevoir(duel.alice.ws)

    assert snap["tick"] == 10
    await rien_a_recevoir(duel.alice.ws)  # pas de snapshots périmés derrière


# ----------------------------------------------------------------------
# action / action_result
# ----------------------------------------------------------------------


async def test_une_pose_n_est_ni_appliquee_ni_confirmee_avant_le_tick(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", POSE_A))
    await rien_a_recevoir(duel.alice.ws)  # l'accusé ne vaut pas acceptation

    assert duel.partie().soldats == []


async def test_une_pose_acceptee_est_confirmee_apres_le_tick_puis_visible_dans_le_snapshot(
    banc,
):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", POSE_A))
    await attendre(lambda: len(duel.session.file_actions) == 1)
    await banc.avancer()
    resultat = await recevoir(duel.alice.ws)

    assert resultat["type"] == "action_result"  # avant le snapshot du même tick
    assert resultat["partie_id"] == duel.partie_id
    assert resultat["payload"] == {
        "action_id": "a1",
        "status": "accepted",
        "applied_tick": 1,
    }
    assert resultat["tick"] == 1

    for client in (duel.alice, duel.bob):  # les deux voient le soldat d'Alice
        snap = (await lire_jusqu(client.ws, "snapshot"))[-1]
        assert snap["tick"] == 1
        assert [(s["nom"], s["camp"]) for s in snap["payload"]["soldats"]] == [
            ("Ninja", "A")
        ]


async def test_une_pose_refusee_donne_un_motif_et_pas_de_tick(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(
        action(duel.partie_id, "a1", "Ninja", POSE_B)
    )  # zone de Bob
    resultat = await resultat_de_pose(banc, duel.alice.ws, duel)

    assert resultat["payload"] == {
        "action_id": "a1",
        "status": "rejected",
        "reason": "position_invalide",
    }
    assert "tick" not in resultat
    assert duel.partie().soldats == []


async def test_un_personnage_inconnu_ou_une_energie_insuffisante_sont_refuses_avec_leur_motif(
    banc,
):
    duel = await banc.lancer_duel(energie=0)

    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", POSE_A))
    sans_energie = await resultat_de_pose(banc, duel.alice.ws, duel)
    await duel.alice.ws.send(action(duel.partie_id, "a2", "Licorne", POSE_A))
    inconnu = await resultat_de_pose(banc, duel.alice.ws, duel)

    assert sans_energie["payload"]["reason"] == "energie_insuffisante"
    assert inconnu["payload"]["reason"] == "personnage_inconnu"


async def test_chaque_joueur_pose_pour_son_propre_camp(banc):
    duel = await banc.lancer_duel()

    await duel.bob.ws.send(action(duel.partie_id, "b1", "Golem", POSE_B))
    resultat = await resultat_de_pose(banc, duel.bob.ws, duel)

    assert resultat["payload"]["status"] == "accepted"
    assert [s.camp for s in duel.partie().soldats] == [Camp.B]


async def test_repeter_une_action_renvoie_son_resultat_sans_la_rejouer(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    premier = await resultat_de_pose(banc, duel.alice.ws, duel)
    await banc.avancer(2)  # le temps passe entre l'action et sa répétition
    await vider(duel.alice.ws)

    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    second = await recevoir(
        duel.alice.ws
    )  # rejeu : réponse immédiate, sans attendre de tick

    assert second["type"] == "action_result"
    assert second["payload"] == premier["payload"]  # même applied_tick que l'original
    assert len(duel.partie().soldats) == 1


async def test_une_action_repetee_pendant_qu_elle_est_en_file_n_est_pas_dupliquee(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    await attendre(lambda: len(duel.session.file_actions) >= 1)
    await banc.avancer()
    resultats = [m for m in await vider(duel.alice.ws) if m["type"] == "action_result"]

    assert [r["payload"]["action_id"] for r in resultats] == ["a1"]  # un seul résultat
    assert len(duel.partie().soldats) == 1


async def test_reutiliser_un_identifiant_pour_une_autre_action_est_refuse(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja"))
    await resultat_de_pose(banc, duel.alice.ws, duel)

    await duel.alice.ws.send(action(duel.partie_id, "a1", "Golem"))
    refus = (await lire_jusqu(duel.alice.ws, "refus"))[
        -1
    ]  # après le snapshot du tick déjà parti

    assert refus["type"] == "refus"
    assert refus["payload"]["code"] == "action_id_reutilise"
    assert refus["payload"]["type_demande"] == "action"
    assert [s.perso.nom for s in duel.partie().soldats] == ["Ninja"]  # rien d'exécuté
    await duel.alice.ws.send(msg("ping", {"horodatage_client": 1.0}))
    assert (await recevoir(duel.alice.ws))[
        "type"
    ] == "pong"  # la connexion reste ouverte


async def test_les_deux_joueurs_peuvent_employer_le_meme_identifiant(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(action(duel.partie_id, "x", "Ninja", POSE_A))
    await duel.bob.ws.send(action(duel.partie_id, "x", "Ninja", POSE_B))
    await attendre(lambda: len(duel.session.file_actions) == 2)
    await banc.avancer()

    assert (await lire_jusqu(duel.alice.ws, "action_result"))[-1]["payload"][
        "status"
    ] == "accepted"
    assert (await lire_jusqu(duel.bob.ws, "action_result"))[-1]["payload"][
        "status"
    ] == "accepted"
    assert len(duel.partie().soldats) == 2


async def test_une_action_pour_une_autre_partie_est_refusee(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(action("partie-d-un-autre", "a1"))
    refus = await recevoir(duel.alice.ws)

    assert refus["type"] == "refus" and refus["payload"]["code"] == "partie_inconnue"
    assert duel.partie().soldats == []


async def test_on_ne_peut_pas_agir_dans_la_partie_d_un_autre(banc):
    premier = await banc.lancer_duel()
    second = await banc.lancer_duel()

    await premier.alice.ws.send(
        action(second.partie_id, "a1")
    )  # Alice vise la partie des autres
    refus = await recevoir(premier.alice.ws)

    assert refus["payload"]["code"] == "partie_inconnue"
    assert second.partie().soldats == []


async def test_une_action_hors_partie_est_refusee(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(action("p1", "a1"))
    refus = await recevoir(alice.ws)

    assert refus["payload"]["code"] == "partie_non_demarree"


# ----------------------------------------------------------------------
# resync_request
# ----------------------------------------------------------------------


async def test_resync_request_renvoie_un_snapshot_complet_et_courant(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1"))
    await resultat_de_pose(banc, duel.alice.ws, duel)
    await vider(duel.alice.ws)

    await duel.alice.ws.send(
        msg(
            "resync_request",
            {"dernier_tick_recu": 0, "derniere_seq_recue": 1},
            partie_id=duel.partie_id,
        )
    )
    snap = await recevoir(duel.alice.ws)

    assert snap["type"] == "snapshot" and snap["partie_id"] == duel.partie_id
    assert snap["payload"]["mon_camp"] == "A"
    assert [s["nom"] for s in snap["payload"]["soldats"]] == [
        "Ninja"
    ]  # l'état d'aujourd'hui
    assert (
        snap["seq"] > duel.avant_alice[-1]["seq"] + 2
    )  # la séquence reste continue après les envois du tick


async def test_resync_request_ne_derange_pas_l_autre_joueur(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(msg("resync_request", {}, partie_id=duel.partie_id))
    await recevoir(duel.alice.ws)

    await rien_a_recevoir(duel.bob.ws)


async def test_resync_request_pour_une_autre_partie_est_refuse(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(msg("resync_request", {}, partie_id="ailleurs"))

    assert (await recevoir(duel.alice.ws))["payload"]["code"] == "partie_inconnue"


# ----------------------------------------------------------------------
# abandonner
# ----------------------------------------------------------------------


async def test_abandonner_termine_la_partie_pour_les_deux_joueurs(banc):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(msg("abandonner", partie_id=duel.partie_id))
    fin_a = await lire_jusqu(duel.alice.ws, "partie_finished")
    fin_b = await lire_jusqu(duel.bob.ws, "partie_finished")

    assert [m["type"] for m in fin_a] == ["snapshot", "partie_finished"]
    assert (
        fin_a[0]["payload"]["etat"] == "defaite"
        and fin_b[0]["payload"]["etat"] == "victoire"
    )
    assert fin_a[0]["payload"]["raison_fin"] == "abandon"
    for fin in (fin_a[-1], fin_b[-1]):
        assert fin["partie_id"] == duel.partie_id
        assert fin["payload"]["vainqueur"] == "B"
        assert fin["payload"]["egalite"] is False
        assert fin["payload"]["raison"] == "abandon"
    assert (
        fin_a[-1]["seq"] == fin_a[0]["seq"] + 1
    )  # aucun trou entre snapshot final et fin


async def test_apres_la_fin_le_salon_du_duel_est_conserve_et_annonce(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(msg("abandonner", partie_id=duel.partie_id))
    await lire_jusqu(duel.alice.ws, "partie_finished")
    await lire_jusqu(duel.bob.ws, "partie_finished")

    salon_alice = await recevoir(duel.alice.ws)
    salon_bob = await recevoir(duel.bob.ws)

    for annonce in (salon_alice, salon_bob):
        salon = annonce["payload"]["salon"]
        assert annonce["type"] == "salon"
        assert (salon["salon_id"], salon["statut"]) == (duel.salon_id, "attente")
        assert [(p["pseudo"], p["pret"]) for p in salon["participants"]] == [
            ("Alice", False),
            ("Bob", False),
        ]
    assert banc.serveur.salons.salon_du_joueur(duel.alice.joueur_id) is not None
    assert banc.serveur.salons.salon_du_joueur(duel.bob.joueur_id) is not None


async def test_apres_la_fin_les_joueurs_relancent_une_partie_dans_le_meme_salon(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(msg("abandonner", partie_id=duel.partie_id))
    await lire_jusqu(duel.alice.ws, "salon")
    await lire_jusqu(duel.bob.ws, "salon")
    await vider(duel.alice.ws)
    await vider(duel.bob.ws)

    await duel.alice.ws.send(msg("pret"))
    await duel.bob.ws.send(msg("pret"))
    debut = (await lire_jusqu(duel.alice.ws, "debut_partie"))[-1]
    await lire_jusqu(duel.bob.ws, "debut_partie")

    assert debut["partie_id"] != duel.partie_id  # une nouvelle partie
    assert debut["payload"]["salon_id"] == duel.salon_id  # dans le même salon
    assert banc.serveur.salons.obtenir(duel.salon_id).statut == "en_cours"


async def test_un_solo_garde_son_salon_a_la_fin_et_peut_rejouer(banc):
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "solo"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await alice.ws.send(msg("pret"))
    partie_id = (await lire_jusqu(alice.ws, "snapshot"))[-1]["partie_id"]

    await alice.ws.send(msg("abandonner", partie_id=partie_id))
    await lire_jusqu(alice.ws, "partie_finished")

    annonce = await recevoir(alice.ws)  # le salon l'attend, en attente
    assert annonce["type"] == "salon"
    assert annonce["payload"]["salon"]["salon_id"] == salon_id
    assert annonce["payload"]["salon"]["statut"] == "attente"
    assert banc.serveur.salons._salons[salon_id].statut == "attente"
    await rien_a_recevoir(alice.ws)

    await alice.ws.send(msg("pret"))  # nouvelle partie, sans repasser par le menu
    debut = (await lire_jusqu(alice.ws, "debut_partie"))[-1]
    assert debut["partie_id"] != partie_id


async def test_apres_la_fin_plus_aucun_snapshot_ni_action(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(msg("abandonner", partie_id=duel.partie_id))
    await lire_jusqu(duel.alice.ws, "partie_finished")
    await lire_jusqu(duel.bob.ws, "partie_finished")

    await banc.avancer(3)
    assert (await recevoir(duel.alice.ws))["type"] == "salon"  # puis plus rien
    await rien_a_recevoir(duel.alice.ws)
    await duel.alice.ws.send(action(duel.partie_id, "a1"))

    assert (await recevoir(duel.alice.ws))["payload"]["code"] == "partie_non_demarree"


async def test_abandonner_deux_fois_ne_produit_qu_une_fin(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(msg("abandonner", partie_id=duel.partie_id))
    await lire_jusqu(duel.alice.ws, "partie_finished")
    assert (await recevoir(duel.alice.ws))["type"] == "salon"

    await duel.alice.ws.send(msg("abandonner", partie_id=duel.partie_id))

    assert (await recevoir(duel.alice.ws))["payload"]["code"] == "partie_non_demarree"
    await lire_jusqu(duel.bob.ws, "partie_finished")
    assert (await recevoir(duel.bob.ws))["type"] == "salon"
    await rien_a_recevoir(duel.bob.ws)  # une seule fin


async def test_abandonner_hors_partie_est_refuse(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(msg("abandonner", partie_id="p1"))

    assert (await recevoir(alice.ws))["payload"]["code"] == "partie_non_demarree"


async def test_abandonner_en_solo_donne_la_victoire_a_l_ia(banc):
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "solo"}))
    await recevoir(alice.ws)
    await alice.ws.send(msg("pret"))
    partie_id = (await lire_jusqu(alice.ws, "snapshot"))[-1]["partie_id"]

    await alice.ws.send(msg("abandonner", partie_id=partie_id))
    fin = await lire_jusqu(alice.ws, "partie_finished")

    assert fin[-1]["payload"]["vainqueur"] == "B"
    assert fin[0]["payload"]["etat"] == "defaite"


# ----------------------------------------------------------------------
# Fin naturelle
# ----------------------------------------------------------------------


async def test_la_destruction_des_tours_termine_la_partie_avec_son_vainqueur(banc):
    duel = await banc.lancer_duel()
    for tour in duel.partie().tours:
        if tour.camp is Camp.B:
            tour.pv = 0

    await banc.avancer()
    fin_a = await lire_jusqu(duel.alice.ws, "partie_finished")
    fin_b = await lire_jusqu(duel.bob.ws, "partie_finished")

    assert (
        fin_a[-2]["payload"]["etat"] == "victoire"
        and fin_b[-2]["payload"]["etat"] == "defaite"
    )
    assert fin_a[-2]["tick"] == 1
    assert fin_a[-1]["payload"] == {
        "vainqueur": "A", "egalite": False, "statistiques": {"ticks": 1}, "raison": "tours_detruites",
    }  # fmt: skip
    assert fin_a[-1]["tick"] == 1


async def test_la_destruction_simultanee_des_deux_camps_est_une_egalite(banc):
    duel = await banc.lancer_duel()
    for tour in duel.partie().tours:
        tour.pv = 0

    await banc.avancer()
    fin = await lire_jusqu(duel.alice.ws, "partie_finished")

    assert fin[-1]["payload"]["vainqueur"] is None
    assert fin[-1]["payload"]["egalite"] is True
    assert fin[-2]["payload"]["etat"] == "egalite"


# ----------------------------------------------------------------------
# Pont avec le vrai thread de simulation
# ----------------------------------------------------------------------


async def test_le_thread_de_simulation_alimente_les_clients_sans_toucher_aux_sockets(
    banc,
):
    duel = await banc.lancer_duel()

    banc.serveur.boucle.demarrer()  # vrai thread, vraie horloge : 20 pas par seconde
    try:
        ticks = [(await recevoir(duel.alice.ws, delai=3.0))["tick"] for _ in range(3)]
    finally:
        banc.serveur.boucle.arreter()

    assert ticks == sorted(ticks) and len(set(ticks)) == 3  # croissants, sans doublon
    assert ticks[0] >= 1


async def test_un_pas_apres_l_arret_de_la_boucle_reseau_ne_leve_rien(banc):
    duel = await banc.lancer_duel()
    boucle_fermee = asyncio.new_event_loop()
    boucle_fermee.close()
    banc.serveur._loop = boucle_fermee  # le serveur réseau est arrêté

    banc.serveur.boucle.tick_une_fois()  # le thread de simulation n'en est pas informé

    assert duel.session.tick == 1  # et la simulation continue sans erreur

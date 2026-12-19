"""Déconnexion et reprise en pleine partie (decisions.md §5 et §11.2).

Dès qu'un joueur humain se déconnecte, la simulation est suspendue pour toute
la partie. Il a 60 s pour revenir : il reçoit alors un snapshot complet avant
la reprise. Passé ce délai, il a abandonné et son adversaire l'emporte.
"""

from tests.support.network.ws_bench import (
    DELAI_RECONNEXION,
    POSE_A,
    action,
    lire_jusqu,
    msg,
    recevoir,
    resultat_de_pose,
    rien_a_recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
)


async def reprendre(banc, client):
    """Rouvre une connexion avec le jeton du client ; renvoie (socket, connecte)."""
    ws, _, connecte = await banc.ouvrir(client.pseudo, jeton=client.jeton)
    client.jeton = connecte["payload"]["jeton_reprise"]
    client.ws = ws
    return ws, connecte


# ----------------------------------------------------------------------
# Suspension
# ----------------------------------------------------------------------


async def test_la_deconnexion_d_un_joueur_suspend_la_simulation_aussitot(banc):
    duel = await banc.lancer_duel()
    await banc.avancer()
    await recevoir(duel.bob.ws)

    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    tick = duel.session.tick
    await banc.avancer(5)

    assert duel.session.tick == tick  # aucun pas, même pour Bob qui reste connecté
    await rien_a_recevoir(duel.bob.ws)  # donc aucun snapshot


async def test_une_action_pendant_la_suspension_est_refusee_puis_acceptable_apres_la_reprise(
    banc,
):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    await duel.bob.ws.send(action(duel.partie_id, "b1", "Golem", (100, 150)))
    refus = await recevoir(duel.bob.ws)
    assert refus["payload"] == {
        "action_id": "b1",
        "status": "rejected",
        "reason": "partie_suspendue",
    }

    await reprendre(banc, duel.alice)
    await lire_jusqu(duel.alice.ws, "snapshot")
    await duel.bob.ws.send(
        action(duel.partie_id, "b1", "Golem", (100, 150))
    )  # même identifiant
    resultat = await resultat_de_pose(
        banc, duel.bob.ws, duel
    )  # exécutée au tick, après la reprise
    assert resultat["payload"]["status"] == "accepted"


# ----------------------------------------------------------------------
# Reprise dans le délai
# ----------------------------------------------------------------------


async def test_la_reprise_envoie_un_snapshot_complet_apres_connecte(banc):
    duel = await banc.lancer_duel()
    await duel.alice.ws.send(action(duel.partie_id, "a1", "Ninja", POSE_A))
    await resultat_de_pose(banc, duel.alice.ws, duel)
    await recevoir(duel.bob.ws)
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = 30

    ws, connecte = await reprendre(banc, duel.alice)
    snap = await recevoir(ws)

    assert connecte["type"] == "connecte" and connecte["seq"] == 2
    assert (
        snap["type"] == "snapshot" and snap["seq"] == 3
    )  # nouveau flux : seq repart à 1
    assert snap["partie_id"] == duel.partie_id
    assert snap["tick"] == 1  # l'état figé à la déconnexion
    assert snap["payload"]["mon_camp"] == "A"
    assert [s["nom"] for s in snap["payload"]["soldats"]] == ["Ninja"]


async def test_la_simulation_reprend_apres_la_reprise_et_les_deux_joueurs_la_suivent(
    banc,
):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    ws, _ = await reprendre(banc, duel.alice)
    reprise = await recevoir(ws)

    await banc.avancer()

    suivant = await recevoir(ws)
    assert suivant["tick"] == reprise["tick"] + 1
    assert (await recevoir(duel.bob.ws))["tick"] == suivant["tick"]


async def test_la_partie_ne_reprend_que_quand_les_deux_joueurs_sont_la(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    await banc.couper(duel.bob.ws, duel.bob.joueur_id)

    ws_a, _ = await reprendre(banc, duel.alice)
    await recevoir(ws_a)
    await banc.avancer(3)
    assert duel.session.tick == 0  # Bob manque encore

    ws_b, _ = await reprendre(banc, duel.bob)
    await recevoir(ws_b)
    await banc.avancer()

    assert (await recevoir(ws_a))["tick"] == 1
    assert (await recevoir(ws_b))["tick"] == 1


async def test_reprendre_avec_une_nouvelle_connexion_remplace_l_ancienne_sans_suspendre(
    banc,
):
    duel = await banc.lancer_duel()
    ancienne = duel.alice.ws

    ws, _ = await reprendre(banc, duel.alice)  # sans avoir fermé l'ancienne
    snap = await recevoir(ws)
    await banc.avancer()

    assert snap["type"] == "snapshot"
    assert (await recevoir(ws))["tick"] == 1  # le nouveau canal est servi
    assert duel.session.connecte  # la partie n'a jamais été suspendue
    await ancienne.wait_closed()
    assert ancienne.close_code == 4001


async def test_le_joueur_qui_reprend_ne_recoit_pas_un_second_debut_de_partie(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    ws, _ = await reprendre(banc, duel.alice)

    assert (await recevoir(ws))["type"] == "snapshot"
    await rien_a_recevoir(ws)


async def test_reprendre_hors_partie_n_envoie_pas_de_snapshot(banc):
    alice = await banc.joueur("Alice")
    await banc.couper(alice.ws, alice.joueur_id)

    ws, _ = await reprendre(banc, alice)

    await rien_a_recevoir(ws)


# ----------------------------------------------------------------------
# Abandon à l'expiration
# ----------------------------------------------------------------------


async def test_un_joueur_absent_pendant_le_delai_perd_par_abandon(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION
    await banc.avancer()
    fin = await lire_jusqu(duel.bob.ws, "partie_finished")

    assert fin[-2]["payload"]["etat"] == "victoire"
    assert fin[-2]["payload"]["raison_fin"] == "abandon"
    assert fin[-1]["payload"]["vainqueur"] == "B"
    assert fin[-1]["payload"]["raison"] == "abandon"


async def test_la_partie_n_est_pas_abandonnee_avant_la_fin_du_delai(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION - 1
    await banc.avancer()

    await rien_a_recevoir(duel.bob.ws)
    assert duel.partie().etat == "en_cours"


async def test_le_gagnant_par_abandon_est_libre_de_rejouer(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION
    await banc.avancer()
    await lire_jusqu(duel.bob.ws, "partie_finished")

    await duel.bob.ws.send(msg("creer_salon", {"mode": "solo"}))

    assert (await recevoir(duel.bob.ws))["type"] == "salon"


async def test_le_perdant_par_abandon_n_a_plus_de_session_ensuite(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION
    await banc.avancer()
    await lire_jusqu(duel.bob.ws, "partie_finished")

    _, _, reponse = await banc.ouvrir("Alice", jeton=duel.alice.jeton)

    assert reponse["type"] == "refus" and reponse["payload"]["code"] == "jeton_invalide"


async def test_l_expiration_reseau_ne_purge_pas_un_joueur_dont_la_partie_court_encore(
    banc,
):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION
    purges = banc.serveur.expirer_joueurs()

    assert purges == []  # l'abandon est l'affaire de la partie, qui en informera Bob
    assert duel.alice.joueur_id in banc.serveur.joueurs


async def test_celui_qui_etait_deconnecte_apprend_la_fin_quand_il_revient(banc):
    """Bob abandonne pendant qu'Alice est hors ligne : Alice l'apprend à son retour."""
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = 10
    await duel.bob.ws.send(msg("abandonner", partie_id=duel.partie_id))
    await lire_jusqu(duel.bob.ws, "partie_finished")

    ws, _ = await reprendre(banc, duel.alice)
    recus = await lire_jusqu(ws, "partie_finished")

    assert [m["type"] for m in recus] == ["snapshot", "partie_finished"]
    assert recus[0]["payload"]["etat"] == "victoire"  # Bob a abandonné : Alice gagne
    assert recus[1]["payload"]["vainqueur"] == "A"
    assert recus[1]["payload"]["raison"] == "abandon"
    salon = await recevoir(ws)  # le salon l'attend : il l'apprend avec le résultat
    assert (salon["type"], salon["payload"]["salon"]["statut"]) == ("salon", "attente")
    await rien_a_recevoir(ws)
    assert banc.serveur._parties_reseau == {}  # tout a été livré : plus rien à suivre


async def test_une_reprise_apres_le_delai_est_refusee_et_la_partie_est_abandonnee(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = (
        DELAI_RECONNEXION + 5
    )  # délai passé, sans qu'aucun pas ne l'ait encore constaté

    _, _, reponse = await banc.ouvrir("Alice", jeton=duel.alice.jeton)
    await banc.avancer()
    fin_bob = await lire_jusqu(duel.bob.ws, "partie_finished")

    assert reponse["payload"]["code"] == "jeton_invalide"  # le jeton ne vaut plus rien
    assert duel.session.connecte is False  # et la simulation n'a pas repris pour autant
    assert fin_bob[-1]["payload"]["vainqueur"] == "B"
    assert fin_bob[-1]["payload"]["raison"] == "abandon"


async def test_la_fin_non_livree_est_oubliee_quand_le_joueur_est_purge(banc):
    """Le joueur hors ligne ne revient pas : plus rien à lui livrer, rien ne fuit."""
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = 10
    await duel.bob.ws.send(msg("abandonner", partie_id=duel.partie_id))
    await lire_jusqu(duel.bob.ws, "partie_finished")
    assert banc.serveur._parties_reseau != {}  # la fin attend encore Alice

    banc.horloge.t = DELAI_RECONNEXION
    purges = banc.serveur.expirer_joueurs()

    assert purges == [duel.alice.joueur_id]
    assert banc.serveur._parties_reseau == {}
    assert duel.alice.joueur_id not in banc.serveur._partie_du_joueur

"""Durcissement V2 (roadmap, étape 3) : cas limites de la reconnexion, côté serveur.

L'étape 2 couvre le cas nominal (un joueur revient dans le délai). Ici : les
bornes exactes de la fenêtre de reprise, les déconnexions répétées ou
simultanées, et l'absence de reste en mémoire une fois tout le monde parti.
Vrais sockets sur 127.0.0.1, horloge simulée : aucun test n'attend 60 secondes.
"""

import pytest
from tests.support.network.ws_bench import (
    DELAI_RECONNEXION,
    lire_jusqu,
    msg,
    recevoir,
    rien_a_recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
)


async def reprendre(banc, client):
    """Rouvre une connexion avec le jeton du client ; renvoie (socket, réponse)."""
    ws, _, reponse = await banc.ouvrir(client.pseudo, jeton=client.jeton)
    if reponse["type"] == "connecte":
        client.jeton = reponse["payload"]["jeton_reprise"]
        client.ws = ws
    return ws, reponse


# ----------------------------------------------------------------------
# Bornes exactes de la fenêtre de reprise
# ----------------------------------------------------------------------


async def test_une_reprise_a_la_derniere_milliseconde_du_delai_est_acceptee(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION - 0.001
    ws, reponse = await reprendre(banc, duel.alice)

    assert reponse["type"] == "connecte"
    assert (await recevoir(ws))["type"] == "snapshot"
    assert duel.session.connecte  # la partie n'est plus suspendue
    assert duel.partie().etat == "en_cours"


async def test_une_reprise_a_l_instant_exact_du_delai_est_refusee_et_abandonne(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION
    _, reponse = await reprendre(banc, duel.alice)
    await banc.avancer()
    fin = (await lire_jusqu(duel.bob.ws, "partie_finished"))[-1]

    assert reponse["payload"]["code"] == "jeton_invalide"
    assert fin["payload"]["vainqueur"] == "B" and fin["payload"]["raison"] == "abandon"


@pytest.mark.parametrize("secondes", [0, 1, 30, DELAI_RECONNEXION - 1])
async def test_la_partie_reste_suspendue_et_intacte_pendant_toute_la_fenetre(
    banc, secondes
):
    duel = await banc.lancer_duel()
    await banc.avancer(3)
    tick = duel.session.tick
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)

    banc.horloge.t = secondes
    await banc.avancer(5)

    assert duel.session.tick == tick
    assert duel.partie().etat == "en_cours"
    assert duel.alice.joueur_id in banc.serveur.joueurs


# ----------------------------------------------------------------------
# Déconnexions répétées
# ----------------------------------------------------------------------


async def test_les_coupures_successives_ne_s_additionnent_pas(banc):
    """Chaque coupure a sa propre fenêtre : 3 × 40 s d'absence ne font pas un abandon."""
    duel = await banc.lancer_duel()

    for _ in range(3):
        await banc.couper(duel.alice.ws, duel.alice.joueur_id)
        banc.horloge.t += 40
        ws, reponse = await reprendre(banc, duel.alice)
        assert reponse["type"] == "connecte"
        assert (await recevoir(ws))["type"] == "snapshot"
        await banc.avancer()
        assert (await recevoir(ws))["type"] == "snapshot"
        await banc.avancer()
        await recevoir(ws)
        await recevoir(duel.bob.ws)
        await recevoir(duel.bob.ws)

    assert duel.partie().etat == "en_cours"
    assert banc.horloge.t == 120  # deux fois le délai écoulé au total, sans abandon


async def test_une_deuxieme_coupure_apres_reprise_redemarre_un_delai_complet(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = 50
    ws, _ = await reprendre(banc, duel.alice)
    await recevoir(ws)

    await banc.couper(ws, duel.alice.joueur_id)  # nouvelle coupure à t = 50
    banc.horloge.t = 50 + DELAI_RECONNEXION - 1
    await banc.avancer()

    assert duel.partie().etat == "en_cours"
    banc.horloge.t = 50 + DELAI_RECONNEXION
    await banc.avancer()
    fin = (await lire_jusqu(duel.bob.ws, "partie_finished"))[-1]
    assert fin["payload"]["raison"] == "abandon"


# ----------------------------------------------------------------------
# Les deux joueurs absents
# ----------------------------------------------------------------------


async def test_le_premier_deconnecte_est_celui_qui_abandonne(banc):
    """Alice part à t=0, Bob à t=30 : à t=100 les deux sont expirés, Alice perd."""
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = 30
    await banc.couper(duel.bob.ws, duel.bob.joueur_id)

    banc.horloge.t = 100
    await banc.avancer()

    assert duel.partie().etat != "en_cours"
    assert duel.partie().vainqueur.value == "B"
    assert duel.session.raison_fin == "abandon"


async def test_l_autre_joueur_revenu_apres_l_abandon_du_premier_apprend_qu_il_a_gagne(
    banc,
):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = 30
    await banc.couper(duel.bob.ws, duel.bob.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION  # Alice expire, Bob a encore 30 s
    await banc.avancer()

    ws, reponse = await reprendre(banc, duel.bob)
    recus = await lire_jusqu(ws, "partie_finished")

    assert reponse["type"] == "connecte"
    assert recus[-1]["payload"]["vainqueur"] == "B"
    assert recus[-1]["payload"]["raison"] == "abandon"
    salon = await recevoir(ws)
    assert salon["type"] == "salon" and salon["payload"]["salon"]["statut"] == "attente"


async def test_la_reprise_d_un_seul_joueur_ne_relance_pas_la_partie(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    await banc.couper(duel.bob.ws, duel.bob.joueur_id)
    tick = duel.session.tick

    banc.horloge.t = 10
    ws, _ = await reprendre(banc, duel.alice)
    assert (await recevoir(ws))["type"] == "snapshot"
    await banc.avancer(4)

    assert duel.session.tick == tick  # Bob est toujours absent
    await rien_a_recevoir(ws)

    ws_b, _ = await reprendre(banc, duel.bob)
    await recevoir(ws_b)
    await banc.avancer()
    assert duel.session.tick == tick + 1


async def test_les_deux_joueurs_expires_ne_laissent_rien_en_memoire(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    await banc.couper(duel.bob.ws, duel.bob.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION
    await banc.avancer()  # abandon constaté, salon rouvert
    purges = banc.serveur.expirer_joueurs()

    assert sorted(purges) == sorted([duel.alice.joueur_id, duel.bob.joueur_id])
    serveur = banc.serveur
    assert serveur.joueurs == {}
    assert serveur._jetons == {}
    assert serveur._parties_reseau == {}
    assert serveur._partie_du_joueur == {}
    assert serveur.salons.lister() == []
    assert serveur.salons.salon_du_joueur(duel.alice.joueur_id) is None
    assert serveur.salons.salon_du_joueur(duel.bob.joueur_id) is None
    # Les jetons de reprise des deux joueurs ne valent plus rien.
    for client in (duel.alice, duel.bob):
        _, reponse = await reprendre(banc, client)
        assert reponse["payload"]["code"] == "jeton_invalide"


async def test_une_partie_abandonnee_est_detruite_apres_sa_conservation(banc):
    duel = await banc.lancer_duel()
    await banc.couper(duel.alice.ws, duel.alice.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION
    await banc.avancer()
    assert banc.serveur.parties.nombre_parties() == 1  # conservée pour le résultat

    banc.horloge.t += banc.serveur.parties.ttl_abandon_secondes
    await banc.avancer()

    assert banc.serveur.parties.nombre_parties() == 0


# ----------------------------------------------------------------------
# Salon en attente
# ----------------------------------------------------------------------


async def test_l_hote_qui_expire_dans_un_salon_vide_ferme_le_salon(banc):
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await banc.couper(alice.ws, alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION
    assert banc.serveur.expirer_joueurs() == [alice.joueur_id]

    assert banc.serveur.salons.lister() == []
    bob = await banc.joueur("Bob")
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    refus = await recevoir(bob.ws)
    # Le salon d'un hôte parti n'accueille plus personne.
    assert refus["type"] == "refus"
    assert refus["payload"]["code"] == "salon_introuvable"


async def test_l_invite_qui_revient_dans_le_delai_retrouve_le_salon_tel_qu_il_est(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)
    await recevoir(alice.ws)
    await banc.couper(bob.ws, bob.joueur_id)

    await alice.ws.send(msg("pret"))  # pendant l'absence de Bob
    await recevoir(alice.ws)
    banc.horloge.t = DELAI_RECONNEXION - 1
    ws, _ = await reprendre(banc, bob)
    salon = (await recevoir(ws))["payload"]["salon"]

    assert salon["statut"] == "attente"
    pretes = {p["pseudo"]: p["pret"] for p in salon["participants"]}
    assert pretes == {"Alice": True, "Bob": False}

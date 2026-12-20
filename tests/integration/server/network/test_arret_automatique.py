"""Arrêt automatique du serveur (inactivité, durée de vie) et port réellement écouté.

L'écoulement du temps passe par l'horloge simulée du banc ; seuls les deux tests
« boucle de fond » utilisent des durées réelles très courtes.
"""

import asyncio

from tests.support.network.ws_bench import (
    attendre,
    serveur_banc,  # noqa: F401  (fixture « banc »)
)
from websockets.asyncio.client import connect

from aiematour.server.websocket_server import (
    RAISON_DUREE_MAX,
    RAISON_INACTIVITE,
    ServeurWebSocket,
)

MINUTE = 60.0


async def test_aucun_arret_automatique_par_defaut(banc):
    banc.horloge.t = 10**7

    assert banc.serveur.raison_d_arret() is None


async def test_un_serveur_que_personne_n_a_rejoint_s_arrete_apres_le_delai(banc):
    banc.serveur.inactivite_max_s = 60 * MINUTE

    banc.horloge.t = 60 * MINUTE - 1
    assert banc.serveur.raison_d_arret() is None
    banc.horloge.t = 60 * MINUTE
    assert banc.serveur.raison_d_arret() == RAISON_INACTIVITE


async def test_une_connexion_ouverte_maintient_le_serveur(banc):
    banc.serveur.inactivite_max_s = 60 * MINUTE
    await banc.joueur("Alice")

    banc.horloge.t = 24 * 60 * MINUTE

    assert banc.serveur.raison_d_arret() is None


async def test_le_delai_repart_a_la_fermeture_de_la_derniere_connexion(banc):
    banc.serveur.inactivite_max_s = 60 * MINUTE
    alice = await banc.joueur("Alice")
    banc.horloge.t = 30 * MINUTE
    await banc.couper(alice.ws, alice.joueur_id)

    banc.horloge.t = 30 * MINUTE + 60 * MINUTE - 1
    assert banc.serveur.raison_d_arret() is None
    banc.horloge.t = 30 * MINUTE + 60 * MINUTE
    assert banc.serveur.raison_d_arret() == RAISON_INACTIVITE


async def test_tant_qu_un_joueur_reste_connecte_le_delai_ne_court_pas(banc):
    banc.serveur.inactivite_max_s = 10 * MINUTE
    alice = await banc.joueur("Alice")
    await banc.joueur("Bob")
    banc.horloge.t = 5 * MINUTE
    await banc.couper(alice.ws, alice.joueur_id)

    banc.horloge.t = 60 * MINUTE  # Bob est toujours là

    assert banc.serveur.raison_d_arret() is None


async def test_la_duree_de_vie_maximale_s_applique_meme_avec_des_connexions(banc):
    banc.serveur.duree_vie_max_s = 60 * MINUTE
    await banc.joueur("Alice")

    banc.horloge.t = 60 * MINUTE - 1
    assert banc.serveur.raison_d_arret() is None
    banc.horloge.t = 60 * MINUTE
    assert banc.serveur.raison_d_arret() == RAISON_DUREE_MAX


async def test_demander_arret_garde_la_premiere_raison(banc):
    banc.serveur.demander_arret("premiere")
    banc.serveur.demander_arret("seconde")

    assert banc.serveur.raison_arret == "premiere"


async def test_la_boucle_de_fond_arrete_un_serveur_inactif():
    serveur = ServeurWebSocket(
        host="127.0.0.1",
        port=0,
        inactivite_max_s=0.2,
        intervalle_expiration_s=0.02,
    )

    await asyncio.wait_for(serveur.demarrer(), timeout=5)

    assert serveur.raison_arret == RAISON_INACTIVITE


async def test_la_boucle_de_fond_attend_la_fin_des_connexions():
    serveur = ServeurWebSocket(
        host="127.0.0.1",
        port=0,
        inactivite_max_s=0.3,
        intervalle_expiration_s=0.02,
    )
    ports = []
    execution = asyncio.create_task(
        serveur.demarrer(pret=lambda _h, p: ports.append(p))
    )
    await attendre(lambda: ports)
    async with connect(f"ws://127.0.0.1:{ports[0]}"):
        await attendre(lambda: serveur._connexions_ouvertes == 1)
        await asyncio.sleep(0.6)  # deux fois le délai : connecté, donc encore actif
        assert not execution.done()

    await asyncio.wait_for(execution, timeout=5)  # fermée : le délai court alors
    assert serveur.raison_arret == RAISON_INACTIVITE


async def test_le_port_zero_donne_un_port_reel_annonce_au_rappel():
    serveur = ServeurWebSocket(host="127.0.0.1", port=0)
    annonces = []
    execution = asyncio.create_task(
        serveur.demarrer(pret=lambda hote, port: annonces.append((hote, port)))
    )
    try:
        await attendre(lambda: annonces)
        hote, port = annonces[0]
        assert hote == "127.0.0.1"
        assert port != 0
        assert port == serveur.port_effectif
        async with connect(f"ws://127.0.0.1:{port}"):
            await attendre(lambda: serveur._connexions_ouvertes == 1)
    finally:
        await serveur.fermer()
        await asyncio.gather(execution, return_exceptions=True)

"""``PartieReseau`` contre le vrai serveur WebSocket (horloge simulée, sockets réelles).

Bob est le client testé (``LiaisonServeur`` + ``PartieReseau``), Alice un joueur
brut du banc. Les appels du client ne bloquent pas : on les fait tourner depuis
la boucle d'événements du test, entre deux ``await asyncio.sleep``.

Le parcours salon (créer, rejoindre, prêt) passe ici par la liaison : l'écran
de salon du client est l'objet de l'étape 2, pas de l'adaptateur de partie.
"""

import asyncio
import time

from tests.support.network.ws_bench import (
    POSE_A,
    POSE_B,
    lire_jusqu,
    msg,
    recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
    vider,
)

from aiematour.client.game_client import EtatConnexion
from aiematour.client.link import LiaisonServeur, ParametresLiaison
from aiematour.client.network_game import PartieReseau
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.timing import DT

NOM = PERSONNAGES[0].nom


async def jusqu_a(client, condition, delai=5.0) -> bool:
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        client.mettre_a_jour(DT)
        if condition():
            return True
        await asyncio.sleep(0.005)
    return False


async def lancer(banc, **kw):
    """Alice crée un duel, Bob (client testé) le rejoint ; renvoie (client, alice, session)."""
    alice = await banc.joueur("Alice")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    liaison = LiaisonServeur(
        ParametresLiaison(
            hote="127.0.0.1",
            port=banc.port,
            pseudo="Bob",
            delais_nouvel_essai=(0.02, 0.05),
            **kw,
        )
    )
    client = PartieReseau(liaison)
    for _ in range(1000):
        if liaison.statut.etat is EtatConnexion.CONNECTEE:
            break
        await asyncio.sleep(0.005)
    assert liaison.envoyer("rejoindre_salon", {"salon_id": salon_id})
    await alice.ws.send(msg("pret"))
    assert liaison.envoyer("pret", {})
    partie_id = (await lire_jusqu(alice.ws, "snapshot"))[-1]["partie_id"]
    assert await jusqu_a(client, lambda: client.vue() is not None), client.connexion
    session = banc.serveur.parties.obtenir(partie_id)
    for camp in Camp:
        session.partie.energie[camp] = 100
    return client, alice, session


async def avancer(banc, client, pas=1):
    for _ in range(pas):
        await banc.avancer()
        await asyncio.sleep(0.02)
        client.mettre_a_jour(DT)


async def resultats_apres_tick(banc, client, essais=200):
    resultats = []
    for _ in range(essais):
        await banc.avancer()
        await asyncio.sleep(0.01)
        client.mettre_a_jour(DT)
        resultats += client.retirer_resultats()
        if resultats:
            break
    return resultats


async def test_bob_voit_la_partie_depuis_son_camp_et_les_snapshots_avancent(banc):
    client, _alice, _session = await lancer(banc)
    try:
        assert client.connexion.etat is EtatConnexion.CONNECTEE
        assert client.vue().mon_camp is Camp.B
        avant = client.dernier_tick

        await avancer(banc, client, 3)

        assert await jusqu_a(client, lambda: client.dernier_tick == avant + 3)
    finally:
        client.fermer()


async def test_une_pose_acceptee_apparait_dans_la_vue(banc):
    client, _alice, _session = await lancer(banc)
    try:
        client.poser(NOM, *POSE_B)

        resultats = await resultats_apres_tick(banc, client)

        assert [r.acceptee for r in resultats] == [True]
        assert await jusqu_a(
            client, lambda: any(s.nom == NOM for s in client.vue().soldats)
        )
    finally:
        client.fermer()


async def test_une_pose_hors_zone_est_refusee_avec_un_message_lisible(banc):
    client, _alice, _session = await lancer(banc)
    try:
        client.poser(NOM, *POSE_A)  # zone du camp A : interdite à Bob

        resultats = await resultats_apres_tick(banc, client)

        assert resultats[0].acceptee is False
        assert resultats[0].code == "position_invalide"
        assert resultats[0].message == "Le placement est hors de votre zone."
    finally:
        client.fermer()


async def test_apres_une_coupure_cote_serveur_bob_reprend_sa_place(banc):
    client, alice, _session = await lancer(banc)
    try:
        await avancer(banc, client, 2)
        bob = next(j for j in banc.serveur.joueurs.values() if j.pseudo == "Bob")
        jeton_avant = bob.jeton

        await bob.websocket.close(1011)

        assert await jusqu_a(client, lambda: bob.jeton != jeton_avant)
        assert client.vue() is not None  # la vue n'a pas été vidée
        assert await jusqu_a(
            client, lambda: client.connexion.etat is EtatConnexion.CONNECTEE
        )
        await vider(alice.ws, 0.05)
        tick = client.dernier_tick
        await avancer(banc, client, 2)
        assert await jusqu_a(client, lambda: client.dernier_tick == tick + 2)
    finally:
        client.fermer()


async def test_la_fin_de_partie_donne_l_issue_et_refuse_les_poses(banc):
    client, _alice, session = await lancer(banc)
    try:
        for tour in session.partie.tours:
            if tour.camp is Camp.B:
                tour.pv = 0
        await avancer(banc, client, 2)

        assert await jusqu_a(client, lambda: client.vue().issue == "defaite")
        client.poser(NOM, *POSE_B)
        resultats = await resultats_apres_tick(banc, client, 100)

        assert resultats[0].acceptee is False
    finally:
        client.fermer()


async def test_l_arret_du_serveur_ferme_le_client_avec_un_message(banc):
    client, _alice, _session = await lancer(banc, delai_reprise=0.5)
    try:
        await banc.serveur.fermer()

        assert await jusqu_a(
            client, lambda: client.connexion.etat is EtatConnexion.FERMEE, delai=10
        )
        assert client.connexion.message
        assert client.vue() is not None
    finally:
        client.fermer()

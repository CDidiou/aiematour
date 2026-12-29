"""Parties de bout en bout : un vrai serveur et des clients de test.

Boucle locale seulement (127.0.0.1) : cela valide l'enchaînement logiciel, pas
le réseau d'un vrai LAN.
"""

import pytest
from tests.support.network.client_test import JoueurTest, lancer_duel
from tests.support.network.live_server import serveur_reel  # noqa: F401  (fixture)
from tests.support.network.serveur_processus import ServeurProcessus
from tests.support.network.ws_bench import POSE_A, POSE_B

from aiematour.common.camp import Camp


@pytest.fixture
def config(tmp_path):
    """Réglages par défaut : les tests ne dépendent pas de config/serveur.yaml."""
    chemin = tmp_path / "serveur.yaml"
    chemin.write_text("{}\n", encoding="utf-8")
    return chemin


@pytest.fixture
def port(config):
    """Serveur en sous-processus, lancé comme le fera l'utilisateur."""
    with ServeurProcessus(config=config) as serveur:
        yield serveur.adresse.port


async def test_un_duel_complet_puis_une_revanche_dans_le_meme_salon(port):
    alice = await JoueurTest.connecter(port, "Alice")
    bob = await JoueurTest.connecter(port, "Bob")
    code = (await alice.creer_salon())["salon_id"]
    assert len(code) == 5
    await bob.rejoindre(code)
    await lancer_duel(alice, bob)
    premiere = alice.partie_id

    await bob.poser("b1", POSE_B)
    resultat = await bob.attendre("action_result")
    assert resultat["payload"]["status"] == "accepted"
    vue = await alice.attendre("snapshot", lambda m: m["payload"]["soldats"])
    assert vue["payload"]["soldats"][0]["camp"] == "B"

    await bob.abandonner()
    for joueur in (alice, bob):
        fin = await joueur.attendre("partie_finished")
        assert (fin["payload"]["vainqueur"], fin["payload"]["raison"]) == (
            "A",
            "abandon",
        )
        salon = await joueur.salon(lambda s: s["statut"] == "attente")
        assert salon["salon_id"] == code and len(salon["participants"]) == 2

    await lancer_duel(alice, bob)
    assert alice.partie_id == bob.partie_id != premiere


async def test_un_serveur_heberge_plusieurs_salons_et_le_code_designe_le_bon(port):
    alice = await JoueurTest.connecter(port, "Alice")
    carol = await JoueurTest.connecter(port, "Carol")
    bob = await JoueurTest.connecter(port, "Bob")
    salon_alice = await alice.creer_salon()
    salon_carol = await carol.creer_salon()
    assert salon_alice["salon_id"] != salon_carol["salon_id"]

    await bob.envoyer("lister_salons")
    ouverts = (await bob.attendre("salons"))["payload"]["salons"]
    assert {s["salon_id"] for s in ouverts} == {
        salon_alice["salon_id"],
        salon_carol["salon_id"],
    }

    rejoint = await bob.rejoindre(salon_carol["salon_id"])
    assert [p["pseudo"] for p in rejoint["participants"]] == ["Carol", "Bob"]
    assert not [m for m in await alice.lire_pendant(0.3) if m["type"] == "salon"]


async def test_un_code_inconnu_est_refuse(port):
    bob = await JoueurTest.connecter(port, "Bob")

    await bob.envoyer("rejoindre_salon", {"salon_id": "ZZZZZ"})

    refus = await bob.attendre("refus")
    assert refus["payload"]["type_demande"] == "rejoindre_salon"


async def test_l_arret_du_serveur_ferme_les_liaisons(config):
    with ServeurProcessus(config=config) as serveur:
        alice = await JoueurTest.connecter(serveur.adresse.port, "Alice")
        await alice.creer_salon("solo")
        await alice.envoyer("pret")
        await alice.debut()

        serveur.arreter()

        await alice.attendre_fermeture()


async def test_solo_contre_l_ia_jusqu_a_la_victoire_puis_rejeu(
    serveur_reel,  # noqa: F811
):
    alice = await JoueurTest.connecter(serveur_reel.port, "Alice")
    await alice.creer_salon("solo", difficulte="normal")
    await alice.envoyer("pret")
    await alice.debut()
    premiere = alice.partie_id

    # Le camp B est piloté par l'IA : ses soldats arrivent sans action du joueur.
    await alice.attendre(
        "snapshot",
        lambda m: any(s["camp"] == "B" for s in m["payload"]["soldats"]),
        delai=20.0,
    )
    await alice.poser("a1", POSE_A)
    assert (await alice.attendre("action_result"))["payload"]["status"] == "accepted"

    # La fin est provoquée dans le moteur : seul le trajet du résultat est testé.
    session = serveur_reel.serveur.parties.obtenir(alice.partie_id)
    with session.verrou:
        for tour in session.partie.tours:
            if tour.camp is Camp.B:
                tour.blesser(tour.pv)
        session.partie.actualiser_etat()
    serveur_reel.serveur._verifier_parties()

    fin = await alice.attendre("partie_finished")
    assert fin["payload"]["vainqueur"] == "A"
    assert "ticks" in fin["payload"]["statistiques"]

    await alice.salon(lambda s: s["statut"] == "attente")
    await alice.envoyer("pret")
    await alice.debut()
    assert alice.partie_id != premiere

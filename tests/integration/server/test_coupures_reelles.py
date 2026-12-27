"""Coupures réseau pendant un duel réel : serveur en sous-processus, temps réel.

Bob passe par un relais TCP que le test coupe et rétablit : pour le serveur
comme pour le client, c'est un câble débranché, sans fermeture WebSocket propre.
La fenêtre de reprise du serveur est courte (quelques secondes au lieu de 60).

Boucle locale seulement : un scénario de coupure reste à rejouer lors d'un essai
sur deux machines.
"""

from dataclasses import dataclass

import pytest
from tests.support.network.client_test import JoueurTest, lancer_duel
from tests.support.network.serveur_processus import ServeurProcessus, port_joignable
from tests.support.network.tcp_proxy import RelaisTcp
from tests.support.network.ws_bench import POSE_B


@dataclass
class DuelCoupable:
    serveur: ServeurProcessus
    alice: JoueurTest
    bob: JoueurTest
    relais: RelaisTcp

    async def couper(self) -> None:
        self.relais.couper()
        await self.bob.attendre_fermeture()

    async def revenir(self) -> None:
        """Bob rouvre une liaison et reprend sa place avec son jeton."""
        ancien = self.bob
        self.relais.retablir()
        self.bob = await JoueurTest.connecter(self.relais.port, "Bob", ancien.jeton)
        assert self.bob.joueur_id == ancien.joueur_id
        assert self.bob.jeton != ancien.jeton
        self.bob.partie_id = ancien.partie_id
        self.bob.salon_id = ancien.salon_id

    async def avance(self) -> None:
        """Les deux joueurs reçoivent de nouveaux pas de simulation."""
        tick = (await self.bob.snapshot())["tick"]
        await self.alice.snapshot(tick + 3)
        await self.bob.snapshot(tick + 3)


@pytest.fixture
def lancer(tmp_path):
    """``await lancer(delai_serveur_s)`` : un duel en cours, Bob derrière le relais."""
    a_fermer: list = []

    async def fabriquer(delai_serveur_s: int = 8) -> DuelCoupable:
        config = tmp_path / "serveur.yaml"
        config.write_text(
            f"features:\n  reconnect_delay_s: {delai_serveur_s}\n", encoding="utf-8"
        )
        serveur = ServeurProcessus(config=config)
        port = serveur.demarrer().port
        a_fermer.append(serveur.arreter)
        relais = RelaisTcp(port)
        a_fermer.append(relais.fermer)
        alice = await JoueurTest.connecter(port, "Alice")
        bob = await JoueurTest.connecter(relais.port, "Bob")
        await bob.rejoindre((await alice.creer_salon())["salon_id"])
        await lancer_duel(alice, bob)
        return DuelCoupable(serveur, alice, bob, relais)

    yield fabriquer
    for fermer in reversed(a_fermer):
        fermer()


async def test_une_coupure_suspend_la_partie_puis_elle_reprend(lancer):
    duel = await lancer()

    await duel.couper()
    await duel.alice.lire_pendant(0.5)  # ce qui était déjà en route
    pendant = await duel.alice.lire_pendant(0.5)
    assert not [m for m in pendant if m["type"] in ("snapshot", "partie_finished")]

    await duel.revenir()
    await duel.avance()


async def test_une_coupure_juste_avant_le_delai_ne_fait_pas_abandonner(lancer):
    duel = await lancer(delai_serveur_s=4)

    await duel.couper()
    await duel.alice.lire_pendant(2.5)
    await duel.revenir()

    recus = await duel.alice.lire_pendant(2.5)  # au-delà du délai initial
    assert not [m for m in recus if m["type"] == "partie_finished"]
    await duel.avance()


async def test_des_coupures_repetees_ne_font_pas_abandonner(lancer):
    duel = await lancer()

    for _ in range(3):
        await duel.couper()
        await duel.revenir()
        await duel.avance()


async def test_une_coupure_plus_longue_que_le_delai_fait_perdre_l_absent(lancer):
    duel = await lancer(delai_serveur_s=2)

    await duel.couper()
    fin = await duel.alice.attendre("partie_finished")

    assert (fin["payload"]["vainqueur"], fin["payload"]["raison"]) == ("A", "abandon")
    salon = await duel.alice.salon(lambda s: len(s["participants"]) == 1)
    assert salon["statut"] == "attente"
    with pytest.raises(AssertionError, match="error|refus"):
        await duel.revenir()  # trop tard : la place n'est plus reprise


async def test_une_pose_renvoyee_apres_coupure_n_est_appliquee_qu_une_fois(lancer):
    duel = await lancer()
    await duel.bob.snapshot(100)  # de quoi payer deux poses

    await duel.bob.poser("b1", POSE_B)
    await duel.couper()  # la réponse peut s'être perdue
    await duel.revenir()
    await duel.bob.poser("b1", POSE_B)

    resultat = await duel.bob.attendre("action_result")
    assert resultat["payload"]["status"] == "accepted"
    tick = (await duel.bob.snapshot())["tick"]
    vue = await duel.bob.snapshot(tick + 3)
    assert len([s for s in vue["payload"]["soldats"] if s["camp"] == "B"]) == 1


async def test_la_fin_survenue_pendant_la_coupure_est_rejouee_au_retour(lancer):
    duel = await lancer()

    await duel.couper()
    await duel.alice.abandonner()
    await duel.alice.attendre("partie_finished")
    await duel.revenir()

    fin = await duel.bob.attendre("partie_finished")
    assert (fin["payload"]["vainqueur"], fin["payload"]["raison"]) == ("B", "abandon")
    await lancer_duel(duel.alice, duel.bob)


async def test_un_serveur_tue_ferme_les_deux_liaisons_sans_orphelin(lancer):
    duel = await lancer()
    processus = duel.serveur._processus

    processus.kill()

    await duel.alice.attendre_fermeture()
    await duel.bob.attendre_fermeture()
    assert processus.wait(timeout=5) is not None
    assert not duel.serveur.actif
    assert not port_joignable("127.0.0.1", duel.alice.port)

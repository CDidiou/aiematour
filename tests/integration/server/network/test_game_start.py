"""Du salon à la partie : démarrage automatique, ``debut_partie``, premier snapshot.

Quand le dernier joueur d'un salon se déclare prêt (le seul joueur d'un solo,
les deux d'un duel), le serveur crée la partie et envoie à chaque joueur :
``salon`` (désormais « en_cours »), ``debut_partie`` puis un snapshot complet
(specification.md §6.5 et §11.3).
"""

from tests.support.network.ws_bench import (
    lire_jusqu,
    msg,
    recevoir,
    rien_a_recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
)

from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES


def types(messages):
    return [m["type"] for m in messages]


async def solo_en_cours(banc, difficulte=None):
    alice = await banc.joueur("Alice")
    payload = {"mode": "solo"}
    if difficulte:
        payload["difficulte"] = difficulte
    await alice.ws.send(msg("creer_salon", payload))
    await recevoir(alice.ws)
    await alice.ws.send(msg("pret"))
    return alice, await lire_jusqu(alice.ws, "snapshot")


# ----------------------------------------------------------------------
# Duel
# ----------------------------------------------------------------------


async def test_un_duel_demarre_quand_les_deux_joueurs_sont_prets(banc):
    duel = await banc.lancer_duel()

    for recus in (duel.avant_alice, duel.avant_bob):
        assert types(recus)[-3:] == ["salon", "debut_partie", "snapshot"]
        assert recus[-3]["payload"]["salon"]["statut"] == "en_cours"
    assert banc.serveur.salons.obtenir(duel.salon_id).statut == "en_cours"
    assert banc.serveur.parties.nombre_parties() == 1


async def test_le_salon_n_est_pas_annonce_en_cours_tant_qu_un_joueur_n_est_pas_pret(
    banc,
):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)
    await recevoir(alice.ws)

    await alice.ws.send(msg("pret"))
    reponse = await recevoir(alice.ws)

    assert reponse["payload"]["salon"]["statut"] == "attente"
    await rien_a_recevoir(alice.ws)  # pas de debut_partie
    assert banc.serveur.parties.nombre_parties() == 0


async def test_les_camps_suivent_le_salon_et_la_partie_est_la_meme_pour_les_deux(banc):
    duel = await banc.lancer_duel()
    debut_a = duel.avant_alice[-2]
    debut_b = duel.avant_bob[-2]

    assert debut_a["payload"]["camp"] == "A" and debut_b["payload"]["camp"] == "B"
    assert debut_a["partie_id"] == debut_b["partie_id"] == duel.partie_id
    assert (
        debut_a["payload"]["salon_id"]
        == debut_b["payload"]["salon_id"]
        == duel.salon_id
    )
    assert (
        debut_a["payload"]["graine"]
        == debut_b["payload"]["graine"]
        == duel.partie().seed
    )
    assert debut_a["payload"]["difficulte"] == "duel"


async def test_debut_partie_porte_le_catalogue_des_six_personnages(banc):
    duel = await banc.lancer_duel()

    catalogue = duel.avant_alice[-2]["payload"]["catalogue"]

    assert [e["nom"] for e in catalogue] == [
        "Golem",
        "Ninja",
        "Archer",
        "Dragon",
        "Pirate",
        "Mage",
    ]
    ninja = next(e for e in catalogue if e["nom"] == "Ninja")
    assert ninja == {
        "nom": "Ninja", "cout": 3, "pv": 160, "attaque": 40, "vitesse": 90,
        "portee": 30, "fort_contre": "Archer", "faible_contre": "Golem",
        "vole": False,
    }  # fmt: skip


async def test_debut_partie_porte_la_portee_des_tours_et_les_couts_reels_du_camp(banc):
    duel = await banc.lancer_duel()
    partie = duel.partie()

    for debut, camp in ((duel.avant_alice[-2], Camp.A), (duel.avant_bob[-2], Camp.B)):
        payload = debut["payload"]
        assert payload["portee_tour"] == partie.regles.portee_tour
        couts = {e["nom"]: e["cout"] for e in payload["catalogue"]}
        assert couts == {p.nom: partie.cout_personnage(camp, p) for p in PERSONNAGES}


async def test_le_premier_snapshot_est_complet_et_du_point_de_vue_du_joueur(banc):
    duel = await banc.lancer_duel()
    snap_a, snap_b = duel.avant_alice[-1], duel.avant_bob[-1]

    assert (snap_a["payload"]["mon_camp"], snap_b["payload"]["mon_camp"]) == ("A", "B")
    for snap in (snap_a, snap_b):
        assert snap["partie_id"] == duel.partie_id
        assert snap["tick"] == 0
        assert snap["payload"]["etat"] == "en_cours"
        assert len(snap["payload"]["tours"]) == 6  # trois tours par camp


async def test_la_sequence_des_messages_est_continue_sur_chaque_connexion(banc):
    duel = await banc.lancer_duel()

    for client, recus in ((duel.alice, duel.avant_alice), (duel.bob, duel.avant_bob)):
        # welcome et connecte ont été consommés avant ; ensuite, aucun trou.
        seqs = [m["seq"] for m in recus]
        assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))


async def test_aucun_jeton_secret_ne_circule(banc):
    duel = await banc.lancer_duel()
    secrets = [p.token for p in duel.session.participants]
    jetons_reprise = [duel.alice.jeton, duel.bob.jeton]

    brut = str(duel.avant_alice + duel.avant_bob)

    for secret in secrets + jetons_reprise:
        assert secret not in brut


async def test_pendant_la_partie_le_salon_ne_se_quitte_pas_et_on_n_en_cree_pas_un_autre(
    banc,
):
    duel = await banc.lancer_duel()

    await duel.alice.ws.send(msg("quitter_salon"))
    refus = await recevoir(duel.alice.ws)
    await duel.alice.ws.send(msg("creer_salon", {"mode": "solo"}))
    refus_creation = await recevoir(duel.alice.ws)

    assert refus["type"] == "refus" and refus["payload"]["code"] == "partie_en_cours"
    assert refus_creation["payload"]["code"] == "deja_dans_un_salon"
    assert duel.partie().etat == "en_cours"  # quitter n'a pas abandonné pour Alice


async def test_une_partie_en_cours_n_apparait_plus_dans_la_liste_des_salons(banc):
    duel = await banc.lancer_duel()
    curieux = await banc.joueur("Chloé")

    await curieux.ws.send(msg("lister_salons"))

    assert (await recevoir(curieux.ws))["payload"]["salons"] == []
    assert duel.partie_id  # la partie existe bien


async def test_deux_duels_simultanes_restent_independants(banc):
    premier = await banc.lancer_duel()
    second = await banc.lancer_duel()
    assert premier.partie_id != second.partie_id

    banc.serveur.parties.obtenir(premier.partie_id).partie.tours[0].pv = 0
    await banc.avancer()
    snapshot = await recevoir(premier.alice.ws)

    assert snapshot["partie_id"] == premier.partie_id
    for client in (second.alice, second.bob):  # l'autre partie n'a rien vu passer
        await recevoir(client.ws)  # son propre premier pas
    assert second.session.tick == 1 and premier.session.tick == 1


# ----------------------------------------------------------------------
# Solo
# ----------------------------------------------------------------------


async def test_un_salon_solo_demarre_des_que_son_joueur_est_pret(banc):
    _, recus = await solo_en_cours(banc)

    assert types(recus) == ["salon", "debut_partie", "snapshot"]
    assert recus[0]["payload"]["salon"]["statut"] == "en_cours"
    assert recus[1]["payload"]["camp"] == "A"
    assert recus[2]["payload"]["mon_camp"] == "A"


async def test_le_solo_reprend_la_difficulte_du_salon(banc):
    _, recus = await solo_en_cours(banc, difficulte="difficile")

    assert recus[1]["payload"]["difficulte"] == "difficile"
    assert recus[2]["payload"]["difficulte"] == "difficile"


async def test_le_solo_sans_difficulte_est_normal(banc):
    _, recus = await solo_en_cours(banc)

    assert recus[1]["payload"]["difficulte"] == "normal"


async def test_le_solo_oppose_le_joueur_a_l_ia_du_camp_b(banc):
    _, recus = await solo_en_cours(banc)
    partie_id = recus[-1]["partie_id"]

    session = banc.serveur.parties.obtenir(partie_id)

    assert session.mode == "solo" and list(session.partie.ia) != []
    assert len(session.participants) == 1


async def test_le_mode_triche_est_refuse_si_le_serveur_ne_l_autorise_pas(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(msg("creer_salon", {"mode": "solo", "difficulte": "cheat"}))
    refus = await recevoir(alice.ws)

    assert refus["type"] == "refus" and refus["payload"]["code"] == "triche_interdite"
    assert banc.serveur.salons.lister() == []


async def test_le_mode_triche_est_accepte_si_le_serveur_l_autorise(banc):
    banc.serveur.triche_autorisee = True
    alice = await banc.joueur("Alice")

    await alice.ws.send(msg("creer_salon", {"mode": "solo", "difficulte": "cheat"}))

    assert (await recevoir(alice.ws))["type"] == "salon"

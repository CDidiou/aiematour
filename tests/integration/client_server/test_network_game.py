"""Tests de ``PartieReseau`` contre un serveur de scène.

La suite de contrat commune vaut pour l'adaptateur ; les scénarios couvrent ce
que seul le réseau produit : coupures, reprise, trous de séquence, silence,
refus de version, fin de partie.
"""

from __future__ import annotations

import time

import pytest
from tests.support.client.game_client_contract import ContratPartieClient
from tests.support.client.scene_server import (
    PARTIE_ID,
    ServeurDeScene,
    attendre,
    catalogue,
    etat_public,
    soldat,
)

from aiematour.client.game_client import (
    CODE_CONNEXION_INDISPONIBLE,
    EtatConnexion,
)
from aiematour.client.link import LiaisonServeur, ParametresLiaison
from aiematour.client.network_game import PartieReseau
from aiematour.common.timing import DT


def creer(
    serveur: ServeurDeScene, *, intervalle_resync=1.0, retard_ticks=2.0, **kw
) -> PartieReseau:
    base = {
        "hote": "127.0.0.1",
        "port": serveur.port,
        "pseudo": "Bob",
        "delai_reprise": 1.0,
        "delais_nouvel_essai": (0.02, 0.05),
        "delai_ouverture": 2.0,
    }
    liaison = LiaisonServeur(ParametresLiaison(**{**base, **kw}))
    return PartieReseau(
        liaison, intervalle_resync=intervalle_resync, retard_ticks=retard_ticks
    )


def jusqu_a(client, condition, delai=5.0) -> bool:
    """Fait tourner la boucle du client jusqu'à ce que ``condition()`` soit vraie."""

    def tour() -> bool:
        client.mettre_a_jour(DT)
        return condition()

    return attendre(tour, delai)


class TestContrat(ContratPartieClient):
    def creer_client(self):
        self.serveur = ServeurDeScene()
        return creer(self.serveur)

    def apres_test(self) -> None:
        self.serveur.arreter()


@pytest.fixture
def serveur():
    s = ServeurDeScene()
    yield s
    s.arreter()


@pytest.fixture
def client(serveur):
    c = creer(serveur)
    yield c
    c.fermer()


@pytest.fixture
def pret(client):
    assert jusqu_a(client, lambda: client.vue() is not None), client.connexion
    return client


# -- Établissement ---------------------------------------------------------------------


def test_avant_la_premiere_vue_le_statut_est_connexion(serveur):
    serveur.sans_debut_partie = True
    client = creer(serveur)
    try:
        assert jusqu_a(client, lambda: serveur.connexions == 1)
        client.mettre_a_jour(DT)

        assert client.vue() is None
        assert client.connexion.etat is EtatConnexion.CONNEXION
        assert client.connexion.message
    finally:
        client.fermer()


def test_la_vue_vient_du_snapshot_et_des_parametres_de_debut_partie(pret, serveur):
    serveur.snapshot(12)
    assert jusqu_a(pret, lambda: pret.vue().energie == 12.0)

    vue = pret.vue()

    assert vue.energie_max == 1000.0
    assert vue.portee_tour == 150.0
    assert set(vue.couts) == {e["nom"] for e in catalogue()}
    assert pret.dernier_tick == 12


def test_un_snapshot_inexploitable_est_ignore_et_la_derniere_vue_reste(pret, serveur):
    serveur.snapshot(5)
    assert jusqu_a(pret, lambda: pret.vue().energie == 5.0)
    mauvais = etat_public(6)
    mauvais["soldats"] = [
        {"id": 1, "camp": "A", "nom": "Inconnu", "x": 1.0, "y": 1.0, "pv": 1.0,
         "pv_max": 1.0, "rayon": 1.0}
    ]  # fmt: skip
    serveur.emettre("snapshot", mauvais, tick=6)
    serveur.snapshot(7)

    assert jusqu_a(pret, lambda: pret.vue().energie == 7.0)


def test_un_snapshot_du_mauvais_camp_est_ignore(pret, serveur):
    serveur.snapshot(5)
    assert jusqu_a(pret, lambda: pret.vue().energie == 5.0)

    serveur.snapshot(6, camp="B")
    serveur.snapshot(7)

    assert jusqu_a(pret, lambda: pret.vue().energie == 7.0)


def test_un_snapshot_d_une_autre_partie_est_ignore(pret, serveur):
    serveur.emettre("snapshot", etat_public(50), tick=50, partie=False)
    serveur.snapshot(8)

    assert jusqu_a(pret, lambda: pret.vue().energie == 8.0)


def test_un_nouveau_debut_de_partie_efface_la_vue_jusqu_au_snapshot(pret, serveur):
    payload = {
        "salon_id": "salon-2",
        "camp": "A",
        "catalogue": catalogue(),
        "portee_tour": 99.0,
        "graine": 2,
    }
    serveur.emettre("debut_partie", payload)
    assert jusqu_a(pret, lambda: pret.vue() is None)
    assert pret.connexion.etat is EtatConnexion.CONNEXION

    serveur.snapshot(3)

    assert jusqu_a(pret, lambda: pret.vue() is not None)
    assert pret.vue().portee_tour == 99.0


# -- Poses -------------------------------------------------------------------------------


def test_une_pose_acceptee_donne_un_resultat_avec_le_cout_du_catalogue(pret, serveur):
    nom = catalogue()[0]["nom"]
    cout = catalogue()[0]["cout"]

    pret.poser(nom, 100.0, 450.0)
    resultats = []
    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )

    assert resultats[0].acceptee is True
    assert resultats[0].cout == cout
    action = serveur.actions[0]
    assert action["personnage"] == nom
    assert (action["x"], action["y"]) == (100.0, 450.0)
    assert action["action_id"]


def test_chaque_pose_a_son_propre_action_id(pret, serveur):
    nom = catalogue()[0]["nom"]

    pret.poser(nom, 100.0, 450.0)
    pret.poser(nom, 100.0, 450.0)

    assert attendre(lambda: len(serveur.actions) == 2)
    assert serveur.actions[0]["action_id"] != serveur.actions[1]["action_id"]


def test_une_pose_refusee_donne_un_message_lisible(pret, serveur):
    serveur.refus_poses = "energie_insuffisante"
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    resultats = []

    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )

    assert resultats[0].acceptee is False
    assert resultats[0].code == "energie_insuffisante"
    assert resultats[0].message == "Énergie insuffisante."


def test_un_code_de_refus_inconnu_garde_un_message(pret, serveur):
    serveur.refus_poses = "code_du_futur"
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    resultats = []

    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )

    assert resultats[0].code == "code_du_futur"
    assert resultats[0].message


def test_une_pose_non_encodable_est_refusee_sans_exception(pret, serveur):
    pret.poser(catalogue()[0]["nom"], float("nan"), 450.0)

    resultats = pret.retirer_resultats()

    assert [r.code for r in resultats] == [CODE_CONNEXION_INDISPONIBLE]
    assert serveur.actions == []


def test_un_action_result_inconnu_ou_en_double_est_ignore(pret, serveur):
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    assert attendre(lambda: len(serveur.actions) == 1)
    action_id = serveur.actions[0]["action_id"]
    serveur.emettre(
        "action_result", {"action_id": "inconnu", "status": "accepted"}, partie=True
    )
    serveur.emettre(
        "action_result", {"action_id": action_id, "status": "accepted"}, partie=True
    )
    resultats = []
    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )
    time.sleep(0.1)
    pret.mettre_a_jour(DT)
    resultats += pret.retirer_resultats()

    assert len(resultats) == 1  # le serveur a répondu deux fois, le client une


def test_un_refus_d_action_sans_identifiant_vise_la_plus_ancienne_pose(pret, serveur):
    serveur.muet_aux_poses = True
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    assert attendre(lambda: len(serveur.actions) == 1)

    serveur.emettre(
        "refus",
        {
            "code": "partie_non_demarree",
            "message": "Pas démarrée.",
            "type_demande": "action",
        },
        partie=False,
    )
    resultats = []

    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )
    assert resultats[0].code == "partie_non_demarree"


def test_la_fin_de_partie_refuse_les_poses_en_attente(pret, serveur):
    serveur.muet_aux_poses = True
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    assert attendre(lambda: len(serveur.actions) == 1)

    serveur.emettre("partie_finished", {"vainqueur": "A"}, tick=9)
    resultats = []

    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )
    assert resultats[0].acceptee is False
    assert resultats[0].code == "partie_terminee"


# -- Trous de séquence ---------------------------------------------------------------


def test_un_trou_de_sequence_provoque_un_seul_resync_et_la_vue_se_remet_a_jour(
    pret, serveur
):
    serveur.snapshot(20, decalage=1)  # un message perdu
    serveur.snapshot(21, decalage=3)  # puis trois autres, avant le retour du resync
    time.sleep(0.2)  # les deux trous sont là avant que le client réagisse

    assert jusqu_a(pret, lambda: len(serveur.resyncs) >= 1)
    assert jusqu_a(pret, lambda: pret.vue().energie == float(serveur.tick))
    time.sleep(0.1)
    pret.mettre_a_jour(DT)

    assert len(serveur.resyncs) == 1
    assert serveur.resyncs[0]["derniere_seq_recue"] >= 1
    assert "dernier_tick_recu" in serveur.resyncs[0]


def test_un_nouveau_trou_apres_l_intervalle_provoque_un_autre_resync(serveur):
    client = creer(serveur, intervalle_resync=0.0)
    try:
        assert jusqu_a(client, lambda: client.vue() is not None)
        serveur.snapshot(20, decalage=1)
        assert jusqu_a(client, lambda: len(serveur.resyncs) == 1)
        serveur.snapshot(30, decalage=2)

        assert jusqu_a(client, lambda: len(serveur.resyncs) == 2)
    finally:
        client.fermer()


def test_un_doublon_ne_change_pas_la_vue(pret, serveur):
    serveur.snapshot(7)
    assert jusqu_a(pret, lambda: pret.vue().energie == 7.0)

    serveur.snapshot(99, decalage=-1)
    serveur.snapshot(8)

    assert jusqu_a(pret, lambda: pret.vue().energie == 8.0)
    assert serveur.resyncs == []


# -- Coupures ---------------------------------------------------------------------------


def test_apres_une_coupure_courte_la_partie_reprend_sans_perdre_la_vue(pret, serveur):
    serveur.snapshot(10)
    assert jusqu_a(pret, lambda: pret.vue().energie == 10.0)

    serveur.couper()
    assert jusqu_a(pret, lambda: serveur.connexions == 2)
    assert pret.vue() is not None  # jamais vidée

    assert jusqu_a(pret, lambda: pret.connexion.etat is EtatConnexion.CONNECTEE)
    serveur.snapshot(11)
    assert jusqu_a(pret, lambda: pret.vue().energie == 11.0)
    assert serveur.jetons_recus == [None, "jeton-1"]


def test_une_pose_sans_reponse_est_renvoyee_apres_la_reprise_avec_le_meme_identifiant(
    pret, serveur
):
    serveur.muet_aux_poses = True
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    assert attendre(lambda: len(serveur.actions) == 1)

    serveur.muet_aux_poses = False
    serveur.couper()
    resultats = []
    assert jusqu_a(
        pret, lambda: resultats.extend(pret.retirer_resultats()) or resultats
    )

    assert len(serveur.actions) == 2
    assert serveur.actions[0]["action_id"] == serveur.actions[1]["action_id"]
    assert resultats[0].acceptee is True


def test_pendant_une_coupure_longue_la_vue_reste_et_les_poses_sont_refusees(
    pret, serveur
):
    serveur.snapshot(10)
    assert jusqu_a(pret, lambda: pret.vue().energie == 10.0)

    serveur.arreter()
    assert jusqu_a(pret, lambda: pret.connexion.etat is EtatConnexion.RECONNEXION)
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    resultats = pret.retirer_resultats()

    assert pret.vue().energie == 10.0
    assert [r.code for r in resultats] == [CODE_CONNEXION_INDISPONIBLE]
    assert (
        "Connexion perdue" in resultats[0].message
        or "reconnexion" in resultats[0].message
    )


def test_la_coupure_trop_longue_ferme_avec_un_message_et_refuse_les_poses_en_attente(
    pret, serveur
):
    serveur.muet_aux_poses = True
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)
    assert attendre(lambda: len(serveur.actions) == 1)

    serveur.arreter()
    assert jusqu_a(
        pret, lambda: pret.connexion.etat is EtatConnexion.FERMEE, delai=10.0
    )
    resultats = pret.retirer_resultats()

    assert "délai de reprise" in pret.connexion.message
    assert pret.vue() is not None
    assert [r.code for r in resultats] == [CODE_CONNEXION_INDISPONIBLE]


def test_un_jeton_de_reprise_refuse_ferme_avec_un_message(pret, serveur):
    serveur.jeton_invalide = True

    serveur.couper()

    assert jusqu_a(pret, lambda: pret.connexion.etat is EtatConnexion.FERMEE)
    assert "expirée" in pret.connexion.message


def test_une_connexion_remplacee_ferme_sans_se_reconnecter(pret, serveur):
    serveur.fermer_avec(4001, "Connexion remplacée")

    assert jusqu_a(pret, lambda: pret.connexion.etat is EtatConnexion.FERMEE)
    time.sleep(0.3)
    pret.mettre_a_jour(DT)

    assert "remplacée" in pret.connexion.message
    assert serveur.connexions == 1


# -- Échecs de connexion ----------------------------------------------------------------


def test_une_version_refusee_ferme_avec_un_message():
    serveur = ServeurDeScene(version_acceptee=False)
    client = creer(serveur)
    try:
        assert jusqu_a(client, lambda: client.connexion.etat is EtatConnexion.FERMEE)

        assert "incompatible" in client.connexion.message
        assert serveur.connexions == 0
    finally:
        client.fermer()
        serveur.arreter()


def test_un_serveur_injoignable_ferme_avec_un_message():
    serveur = ServeurDeScene()
    port = serveur.port
    serveur.arreter()
    client = PartieReseau(
        LiaisonServeur(ParametresLiaison(hote="127.0.0.1", port=port, pseudo="Bob"))
    )
    try:
        assert jusqu_a(client, lambda: client.connexion.etat is EtatConnexion.FERMEE)

        assert "Impossible de joindre" in client.connexion.message
        assert client.vue() is None
    finally:
        client.fermer()


# -- Non-blocage ---------------------------------------------------------------------------


def test_mettre_a_jour_ne_bloque_jamais_meme_face_a_un_serveur_muet(serveur):
    serveur.sans_debut_partie = True  # connecté, mais plus un mot
    client = creer(serveur)
    try:
        assert jusqu_a(client, lambda: serveur.connexions == 1)
        pire = 0.0
        for _ in range(100):
            debut = time.perf_counter()
            client.mettre_a_jour(DT)
            client.poser(catalogue()[0]["nom"], 100.0, 450.0)
            client.vue()
            client.retirer_resultats()
            pire = max(pire, time.perf_counter() - debut)
            time.sleep(0.002)

        assert pire < 0.05
    finally:
        client.fermer()


def test_fermer_est_rapide_meme_en_pleine_reconnexion(pret, serveur):
    serveur.arreter()
    assert jusqu_a(pret, lambda: pret.connexion.etat is EtatConnexion.RECONNEXION)

    debut = time.monotonic()
    pret.fermer()

    assert time.monotonic() - debut < 2.5


def test_le_partie_id_est_celui_du_debut_de_partie(pret, serveur):
    pret.poser(catalogue()[0]["nom"], 100.0, 450.0)

    assert attendre(
        lambda: (
            serveur.messages_recus
            and any(
                m["type"] == "action" and m["partie_id"] == PARTIE_ID
                for m in serveur.messages_recus
            )
        )
    )


# -- Tampon temporel ----------------------------------------------------------------------


def recevoir_sans_avancer(client, condition, delai=5.0) -> bool:
    """Absorbe les messages sans faire avancer l'horloge de présentation."""

    def tour() -> bool:
        client.mettre_a_jour(0.0)
        return condition()

    return attendre(tour, delai)


@pytest.fixture
def client_exact(serveur):
    """Retard d'un tick : l'horloge avance à vitesse 1 entre deux snapshots voisins."""
    c = creer(serveur, retard_ticks=1.0)
    assert recevoir_sans_avancer(c, lambda: c.vue() is not None)
    yield c
    c.fermer()


def x_du_soldat(client) -> float:
    return client.vue().soldats[0].x


def test_la_vue_est_interpolee_entre_deux_snapshots(client_exact, serveur):
    serveur.snapshot(10, soldats=[soldat(0.0)])
    serveur.snapshot(11, soldats=[soldat(100.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 11)

    client_exact.mettre_a_jour(DT / 2)

    assert x_du_soldat(client_exact) == pytest.approx(50.0)


def test_l_affichage_est_en_retard_sur_le_dernier_snapshot(client_exact, serveur):
    serveur.snapshot(10, soldats=[soldat(0.0)])
    serveur.snapshot(11, soldats=[soldat(100.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 11)

    assert (
        x_du_soldat(client_exact) == 0.0
    )  # le snapshot 11 est reçu, pas encore montré


def test_l_image_se_fige_sur_le_dernier_snapshot_sans_extrapoler(client_exact, serveur):
    serveur.snapshot(10, soldats=[soldat(0.0)])
    serveur.snapshot(11, soldats=[soldat(100.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 11)

    for _ in range(100):  # le serveur se tait pendant 5 secondes de temps simulé
        client_exact.mettre_a_jour(DT)
    client_exact.mettre_a_jour(600.0)  # veille de la machine

    assert x_du_soldat(client_exact) == 100.0


def test_un_trou_de_snapshots_saute_sans_faire_glisser_les_entites(
    client_exact, serveur
):
    serveur.snapshot(10, soldats=[soldat(0.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 10)
    serveur.snapshot(50, soldats=[soldat(900.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 50)

    assert x_du_soldat(client_exact) == 900.0


def test_un_nouveau_debut_de_partie_vide_aussi_le_tampon(client_exact, serveur):
    serveur.snapshot(10, soldats=[soldat(0.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 10)
    serveur.emettre(
        "debut_partie",
        {
            "salon_id": "salon-2",
            "camp": "A",
            "catalogue": catalogue(),
            "portee_tour": 150.0,
            "graine": 2,
        },
    )
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.vue() is None)

    serveur.snapshot(2, soldats=[soldat(7.0)])  # le tick repart de zéro

    assert recevoir_sans_avancer(client_exact, lambda: client_exact.vue() is not None)
    assert x_du_soldat(client_exact) == 7.0


def test_la_vue_reste_une_lecture_pure_entre_deux_mises_a_jour(client_exact, serveur):
    serveur.snapshot(10, soldats=[soldat(0.0)])
    serveur.snapshot(11, soldats=[soldat(100.0)])
    assert recevoir_sans_avancer(client_exact, lambda: client_exact.dernier_tick == 11)
    client_exact.mettre_a_jour(DT / 4)

    assert client_exact.vue() == client_exact.vue()


# -- Snapshots anciens / tick vs seq ----------------------------------------------------


def test_un_snapshot_dont_le_tick_recule_remplace_la_vue(pret, serveur):
    """Un tick plus ancien avec un seq croissant est accepté (comportement tampon)."""
    serveur.snapshot(10, soldats=[soldat(100.0)])
    assert jusqu_a(pret, lambda: pret.dernier_tick == 10)
    assert pret.vue().soldats[0].x == pytest.approx(100.0)

    serveur.snapshot(3, soldats=[soldat(30.0)])  # seq avance, tick recule
    assert jusqu_a(pret, lambda: pret.dernier_tick == 3)

    assert pret.vue().soldats[0].x == pytest.approx(30.0)
    assert serveur.resyncs == []  # pas un trou de seq


def test_apres_un_tick_ancien_un_tick_plus_recent_reprend_normalement(pret, serveur):
    serveur.snapshot(10)
    assert jusqu_a(pret, lambda: pret.dernier_tick == 10)
    serveur.snapshot(4)  # régression de tick
    assert jusqu_a(pret, lambda: pret.dernier_tick == 4)

    serveur.snapshot(12, soldats=[soldat(1200.0)])
    assert jusqu_a(pret, lambda: pret.dernier_tick == 12)

    assert pret.vue().energie == 12.0
    assert pret.vue().soldats[0].x == pytest.approx(1200.0)


def test_un_trou_de_seq_avec_tick_deja_connu_provoque_resync_puis_accepte_letat(
    pret, serveur
):
    """Trou de séquence même si le tick du snapshot révélé est déjà vu."""
    serveur.snapshot(5)
    assert jusqu_a(pret, lambda: pret.dernier_tick == 5)

    # seq saute, mais tick reste 5 : le client demande quand même une resync
    serveur.snapshot(5, decalage=2, soldats=[soldat(50.0)])
    assert jusqu_a(pret, lambda: len(serveur.resyncs) >= 1)
    assert jusqu_a(pret, lambda: pret.dernier_tick == 5)

    assert serveur.resyncs[0]["derniere_seq_recue"] >= 1
    assert pret.vue() is not None

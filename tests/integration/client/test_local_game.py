"""Adaptateur local de ``PartieClient`` : contrat et comportement avec le vrai moteur."""

from dataclasses import replace

import pytest
from tests.support.client.game_client_contract import ContratPartieClient

from aiematour.client.game_client import (
    CODE_CONNEXION_INDISPONIBLE,
    EtatConnexion,
    PartieClient,
)
from aiematour.client.local_game import PartieLocale
from aiematour.common.camp import Camp
from aiematour.common.timing import DT, MAX_RATTRAPAGE
from aiematour.server.engine.parameters import ParametresCamp
from aiematour.server.engine.rules import REGLES_NORMAL

# Énergie de départ confortable : un Golem coûte 5.
REGLES_RICHES = replace(
    REGLES_NORMAL, camp_a=ParametresCamp(energie_initiale=10, energie_max=10)
)
REGLES_PAUVRES = replace(
    REGLES_NORMAL,
    camp_a=ParametresCamp(energie_initiale=0, energie_max=10, energie_par_seconde=0),
)
POSE_VALIDE = (100.0, 450.0)  # moitié du camp A
POSE_INVALIDE = (100.0, 300.0)  # hors de la moitié du camp A


class TestContratPartieLocale(ContratPartieClient):
    def creer_client(self):
        return PartieLocale("normal", REGLES_RICHES, seed=1)


@pytest.fixture
def locale():
    client = PartieLocale("normal", REGLES_RICHES, seed=1)
    yield client
    client.fermer()


def avancer(client, ticks):
    for _ in range(ticks):
        client.mettre_a_jour(DT)


def tick(client):
    return client._session.tick


# ----------------------------------------------------------------------
# Disponibilité et temps
# ----------------------------------------------------------------------


def test_la_vue_et_la_connexion_sont_disponibles_des_la_creation(locale):
    assert isinstance(locale, PartieClient)
    assert locale.vue().mon_camp is Camp.A
    assert locale.vue().issue == "en_cours"
    assert locale.connexion.etat is EtatConnexion.CONNECTEE


def test_la_simulation_avance_par_pas_fixes_du_temps_ecoule(locale):
    locale.mettre_a_jour(DT * 3)
    assert tick(locale) == 3

    locale.mettre_a_jour(DT / 2)  # moins d'un pas : rien, mais le reste est gardé
    assert tick(locale) == 3
    locale.mettre_a_jour(DT / 2)
    assert tick(locale) == 4


def test_un_long_blocage_est_plafonne_au_lieu_d_un_rattrapage_massif(locale):
    locale.mettre_a_jour(600.0)

    assert tick(locale) == round(MAX_RATTRAPAGE / DT)


@pytest.mark.parametrize("ecoule", [0.0, -1.0, float("nan")])
def test_un_temps_nul_negatif_ou_invalide_est_ignore(locale, ecoule):
    locale.mettre_a_jour(ecoule)

    assert tick(locale) == 0


def test_la_vue_n_est_recalculee_que_lorsque_la_simulation_avance(locale):
    premiere = locale.vue()

    locale.mettre_a_jour(DT / 3)  # pas de nouveau tick
    assert locale.vue() is premiere

    locale.mettre_a_jour(DT)
    assert locale.vue() is not premiere


def test_la_vue_donne_les_couts_et_la_portee_de_la_partie(locale):
    vue = locale.vue()

    assert vue.portee_tour == REGLES_RICHES.portee_tour
    assert set(vue.couts) == {"Golem", "Ninja", "Archer", "Dragon", "Pirate", "Mage"}


# ----------------------------------------------------------------------
# Poses : jugées au tick, avec les codes du moteur
# ----------------------------------------------------------------------


def test_une_pose_est_jugee_au_tick_et_pas_a_l_envoi(locale):
    locale.poser("Golem", *POSE_VALIDE)

    assert locale.retirer_resultats() == []  # pas encore jugée
    assert locale.vue().soldats == ()

    locale.mettre_a_jour(DT)
    (resultat,) = locale.retirer_resultats()

    assert resultat.acceptee is True and resultat.code == "ok"
    assert [s.nom for s in locale.vue().soldats if s.camp is Camp.A] == ["Golem"]


def test_une_pose_refusee_par_le_moteur_remonte_son_code(locale):
    locale.poser("Golem", *POSE_INVALIDE)
    locale.poser("Inconnu", *POSE_VALIDE)
    locale.mettre_a_jour(DT)

    codes = [r.code for r in locale.retirer_resultats()]

    assert codes == ["position_invalide", "personnage_inconnu"]


def test_une_pose_sans_energie_est_refusee():
    client = PartieLocale("normal", REGLES_PAUVRES, seed=1)
    try:
        client.poser("Golem", *POSE_VALIDE)
        client.mettre_a_jour(DT)
        (resultat,) = client.retirer_resultats()
    finally:
        client.fermer()

    assert resultat.acceptee is False
    assert resultat.code == "energie_insuffisante"


def test_les_resultats_suivent_l_ordre_des_poses(locale):
    locale.poser("Golem", *POSE_VALIDE)
    locale.poser("Golem", *POSE_INVALIDE)
    locale.poser("Archer", *POSE_VALIDE)
    locale.mettre_a_jour(DT)

    assert [r.acceptee for r in locale.retirer_resultats()] == [True, False, True]


# ----------------------------------------------------------------------
# Fin de partie
# ----------------------------------------------------------------------


def detruire_les_tours_ennemies(client):
    for tour in client._session.partie.tours:
        if tour.camp is Camp.B:
            tour.pv = 0


def test_la_victoire_est_dans_la_vue_et_la_simulation_s_arrete(locale):
    detruire_les_tours_ennemies(locale)
    locale.mettre_a_jour(DT)
    assert locale.vue().issue == "victoire"
    figee = tick(locale)

    avancer(locale, 10)

    assert tick(locale) == figee
    assert locale.connexion.etat is EtatConnexion.CONNECTEE  # la liaison reste ouverte


def test_une_pose_apres_la_fin_est_refusee_tout_de_suite_et_pas_perdue(locale):
    detruire_les_tours_ennemies(locale)
    locale.mettre_a_jour(DT)

    locale.poser("Golem", *POSE_VALIDE)
    (resultat,) = locale.retirer_resultats()  # aucun tick à attendre

    assert resultat.acceptee is False
    assert resultat.code == "partie_terminee"


# ----------------------------------------------------------------------
# Fermeture et isolation
# ----------------------------------------------------------------------


def test_fermer_detruit_la_session_du_gestionnaire():
    client = PartieLocale("normal", REGLES_RICHES)
    assert client._gestionnaire.nombre_parties() == 1

    client.fermer()
    client.fermer()

    assert client._gestionnaire.nombre_parties() == 0


def test_apres_fermeture_la_derniere_vue_reste_affichable_et_les_poses_sont_refusees(
    locale,
):
    avancer(locale, 3)
    derniere = locale.vue()
    locale.fermer()

    locale.poser("Golem", *POSE_VALIDE)
    locale.mettre_a_jour(DT)
    (refus,) = locale.retirer_resultats()

    assert locale.vue() is derniere
    assert refus.code == CODE_CONNEXION_INDISPONIBLE
    assert tick(locale) == 3  # la simulation ne bouge plus


def test_deux_parties_locales_sont_independantes():
    a = PartieLocale("normal", REGLES_RICHES, seed=1)
    b = PartieLocale("normal", REGLES_RICHES, seed=1)
    try:
        a.poser("Golem", *POSE_VALIDE)
        avancer(a, 2)
        avancer(b, 2)

        assert len(a.vue().soldats) > len(b.vue().soldats)
        assert b.retirer_resultats() == []
    finally:
        a.fermer()
        b.fermer()


def test_la_meme_graine_donne_la_meme_partie():
    vues = []
    for _ in range(2):
        client = PartieLocale("normal", REGLES_RICHES, seed=7)
        try:
            avancer(client, 200)
            vues.append(client.vue())
        finally:
            client.fermer()

    assert vues[0] == vues[1]

"""Tests de la boucle serveur : pas fixes de 20 Hz alimentés par une horloge."""

import time

import pytest

from aiematour.commun.timing import DT, MAX_RATTRAPAGE
from aiematour.server.game_loop import BoucleServeur
from aiematour.server.game_manager import GestionnaireParties


def test_tick_une_fois_execute_exactement_un_pas():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    energie_avant = session.partie.energie[session.camp]
    regen = session.partie.regles.pour(session.camp).energie_par_seconde

    boucle = BoucleServeur(gm)
    boucle.tick_une_fois()

    assert session.partie.energie[session.camp] == pytest.approx(
        energie_avant + regen * DT
    )
    assert boucle.ticks == 1


def test_une_seconde_de_temps_reel_vaut_vingt_pas():
    gm = GestionnaireParties()
    boucle = BoucleServeur(gm)

    # 60 images par seconde pendant 1 s : le nombre de pas doit être exact.
    pas = sum(boucle.avancer_du_temps(1 / 60) for _ in range(60))

    assert pas == 20
    assert boucle.ticks == 20


def test_le_rattrapage_est_plafonne():
    """Après un long blocage, la simulation ralentit au lieu de tout rattraper."""
    gm = GestionnaireParties()
    boucle = BoucleServeur(gm)

    pas = boucle.avancer_du_temps(30.0)  # 30 s de blocage

    assert pas == round(MAX_RATTRAPAGE / DT)
    assert boucle.ticks == pas


def test_max_rattrapage_personnalise():
    boucle = BoucleServeur(GestionnaireParties(), max_rattrapage=0.1)

    assert boucle.avancer_du_temps(5.0) == 2


def test_max_rattrapage_inferieur_a_un_pas_est_refuse():
    with pytest.raises(ValueError):
        BoucleServeur(GestionnaireParties(), max_rattrapage=DT / 2)


def test_un_temps_trop_court_n_execute_aucun_pas():
    gm = GestionnaireParties()
    boucle = BoucleServeur(gm)

    assert boucle.avancer_du_temps(DT / 2) == 0
    assert boucle.ticks == 0
    # Le reste est conservé : la moitié suivante complète le pas.
    assert boucle.avancer_du_temps(DT / 2) == 1


def test_callback_sur_tick_est_appele_a_chaque_pas():
    gm = GestionnaireParties()
    gm.creer("normal")
    appels = []

    boucle = BoucleServeur(
        gm, sur_tick=lambda gestionnaire: appels.append(gestionnaire.nombre_parties())
    )
    boucle.avancer_du_temps(0.15)

    assert appels == [1, 1, 1]


def test_tick_suspendu_des_la_deconnexion_puis_repris_a_la_reconnexion():
    gm = GestionnaireParties(horloge=lambda: 0.0)
    session = gm.creer("normal")
    gm.marquer_connecte(session.partie_id, session.owner_token, connecte=False)
    energie_avant = session.partie.energie[session.camp]
    boucle = BoucleServeur(gm)

    boucle.tick_une_fois()

    assert session.tick == 0
    assert session.partie.energie[session.camp] == energie_avant

    gm.marquer_connecte(session.partie_id, session.owner_token, connecte=True)
    boucle.tick_une_fois()

    assert session.tick == 1
    assert session.partie.energie[session.camp] > energie_avant


def test_la_boucle_declenche_l_abandon_apres_le_delai_de_reprise():
    temps = [0.0]
    gm = GestionnaireParties(
        delai_reconnexion_secondes=60.0, horloge=lambda: temps[0]
    )
    session = gm.creer_duel("alice", "bob")
    gm.marquer_connecte(
        session.partie_id, session.participants[1].token, connecte=False
    )
    boucle = BoucleServeur(gm)

    temps[0] = 59.0
    boucle.tick_une_fois()
    assert session.partie.etat == "en_cours"

    temps[0] = 60.0
    boucle.tick_une_fois()
    assert session.partie.etat == "terminee"
    assert session.raison_fin == "abandon"


def test_demarrer_et_arreter():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    energie_avant = session.partie.energie[session.camp]

    boucle = BoucleServeur(gm)
    boucle.demarrer()
    assert boucle.active is True

    time.sleep(0.3)
    boucle.arreter(timeout=1.0)

    assert boucle.active is False
    assert boucle.ticks >= 1
    assert session.partie.energie[session.camp] > energie_avant


def test_la_boucle_reelle_suit_l_horloge():
    """Sur 0,5 s réelles, le thread exécute environ 10 pas (20 Hz)."""
    gm = GestionnaireParties()
    boucle = BoucleServeur(gm)
    boucle.demarrer()
    time.sleep(0.5)
    boucle.arreter(timeout=1.0)

    assert 6 <= boucle.ticks <= 11


def test_demarrer_deux_fois_est_inoffensif():
    gm = GestionnaireParties()
    boucle = BoucleServeur(gm)
    boucle.demarrer()
    premier = boucle._thread
    boucle.demarrer()
    assert boucle._thread is premier
    boucle.arreter(timeout=1.0)


def test_purge_declenchee_par_le_tick():
    temps = [0.0]

    def horloge():
        return temps[0]

    gm = GestionnaireParties(ttl_abandon_secondes=10.0, horloge=horloge)
    gm.creer("normal")
    assert gm.nombre_parties() == 1

    temps[0] = 30.0
    BoucleServeur(gm).tick_une_fois()

    assert gm.nombre_parties() == 0

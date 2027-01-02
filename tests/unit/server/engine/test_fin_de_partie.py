"""Limite de temps et tour centrale."""

import pytest

from aiematour.common.camp import Camp
from aiematour.server.engine.rules import Partie, Regles


def _partie(**regles):
    return Partie(Regles(**regles), seed=1, camps_ia=())


def _tours(partie, camp):
    return [t for t in partie.tours if t.camp is camp]


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
def test_la_tour_centrale_est_plus_forte_et_porte_plus_loin(camp):
    gauche, centre, droite = _tours(_partie(), camp)

    assert [t.centrale for t in (gauche, centre, droite)] == [False, True, False]
    assert centre.portee > gauche.portee == droite.portee
    assert centre.degats > gauche.degats == droite.degats


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
def test_prendre_la_tour_centrale_donne_la_victoire(camp):
    partie = _partie()
    _tours(partie, camp)[1].pv = 0

    partie.avancer()

    assert partie.vainqueur is camp.adverse
    assert partie.raison_fin == "tour_centrale"


def test_une_tour_laterale_ne_suffit_pas():
    partie = _partie()
    _tours(partie, Camp.B)[0].pv = 0

    partie.avancer()

    assert partie.etat == "en_cours"


def test_les_deux_centrales_au_meme_pas_font_egalite():
    partie = _partie()
    for camp in Camp:
        _tours(partie, camp)[1].pv = 0

    partie.avancer()

    assert partie.etat == "terminee"
    assert partie.vainqueur is None


@pytest.mark.parametrize("perdant", [Camp.A, Camp.B, None])
def test_au_temps_ecoule_les_pv_de_tours_departagent(perdant):
    partie = _partie(duree_max=1.0, duree_prolongation=0)
    if perdant is not None:
        _tours(partie, perdant)[0].blesser(10)

    for _ in range(19):
        partie.avancer()
    assert partie.etat == "en_cours"
    partie.avancer()

    assert partie.raison_fin == "temps_ecoule"
    assert partie.temps_restant == 0
    assert partie.vainqueur is (None if perdant is None else perdant.adverse)


def test_la_limite_par_defaut_est_de_trois_minutes():
    assert _partie().temps_restant == 180


def test_sans_limite_la_partie_continue():
    partie = _partie(duree_max=None)
    partie.pas = 10**6

    partie.avancer()

    assert partie.temps_restant is None
    assert partie.etat == "en_cours"


def _avancer(partie, pas):
    for _ in range(pas):
        partie.avancer()


def test_une_egalite_au_temps_prolonge_la_partie():
    partie = _partie(duree_max=1.0, duree_prolongation=2.0)

    _avancer(partie, 20)

    assert partie.prolongation
    assert partie.etat == "en_cours"
    assert partie.temps_restant == 2.0


@pytest.mark.parametrize("perdant", [Camp.A, Camp.B, None])
def test_les_pv_departagent_a_la_fin_de_la_prolongation(perdant):
    partie = _partie(duree_max=1.0, duree_prolongation=2.0)
    _avancer(partie, 20)
    if perdant is not None:
        _tours(partie, perdant)[0].blesser(10)

    _avancer(partie, 39)
    assert partie.etat == "en_cours"  # la prolongation va à son terme
    partie.avancer()

    assert partie.etat == "terminee"
    assert partie.raison_fin == "temps_ecoule"
    assert partie.vainqueur is (None if perdant is None else perdant.adverse)


def test_sans_egalite_pas_de_prolongation():
    partie = _partie(duree_max=1.0)
    _tours(partie, Camp.B)[0].blesser(10)

    _avancer(partie, 20)

    assert not partie.prolongation
    assert partie.vainqueur is Camp.A

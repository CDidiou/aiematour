"""Le moteur avance par pas fixes : il ne reçoit plus de durée."""

from itertools import pairwise

import pytest

from aiematour.common.camp import Camp
from aiematour.common.timing import DT, FREQUENCE_SIMULATION
from aiematour.server.engine.rules import REGLES_NORMAL, Partie, Regles


def test_avancer_n_accepte_plus_de_duree():
    partie = Partie(REGLES_NORMAL, seed=1)

    with pytest.raises(TypeError):
        partie.avancer(0.1)


def test_vingt_pas_regenerent_une_seconde_d_energie(avancer_secondes):
    partie = Partie(REGLES_NORMAL, seed=1, camps_ia=())
    avant = partie.energie[Camp.A]

    pas = avancer_secondes(partie, 1)

    assert pas == FREQUENCE_SIMULATION
    regen = REGLES_NORMAL.camp_a.energie_par_seconde
    assert partie.energie[Camp.A] == pytest.approx(avant + regen)


def test_la_premiere_vague_arrive_apres_exactement_pause_secondes():
    regles = Regles()  # IA à vagues : l'IA stratégique varie ses délais
    partie = Partie(regles, seed=1)
    pas = 0
    while not partie.soldats:
        partie.avancer()
        pas += 1
        assert pas < 1000

    assert pas * DT == pytest.approx(regles.ia.pause)


def _pas_des_coups(partie, cible, pas_max):
    """Numéros des pas pendant lesquels ``cible`` perd des PV."""
    coups = []
    for pas in range(1, pas_max + 1):
        avant = cible.pv
        partie.avancer()
        if cible.pv < avant:
            coups.append(pas)
    return coups


def test_un_soldat_attaque_toutes_les_20_pas():
    """Recharge de 1,0 s = exactement 20 pas entre deux attaques."""
    partie = Partie(REGLES_NORMAL, seed=1, camps_ia=())
    partie.energie[Camp.A] = partie.energie[Camp.B] = 10
    partie.poser_avec_resultat(Camp.A, "Golem", 240, 350)
    partie.poser_avec_resultat(Camp.B, "Golem", 240, 250)
    a, b = partie.soldats
    a.x, a.y, b.x, b.y = 240, 300, 240, 290  # à portée l'un de l'autre

    coups = _pas_des_coups(partie, b, 100)

    assert len(coups) >= 4
    assert {y - x for x, y in pairwise(coups)} == {20}


def test_une_tour_tire_toutes_les_24_pas():
    """Recharge de 1,2 s = exactement 24 pas entre deux tirs."""
    partie = Partie(REGLES_NORMAL, seed=1, camps_ia=())
    partie.energie[Camp.B] = 10
    tour = next(t for t in partie.tours if t.camp is Camp.A)
    partie.poser_avec_resultat(Camp.B, "Golem", tour.x, 250)
    cible = partie.soldats[0]
    cible.x, cible.y = tour.x, tour.y - 60  # à portée de la tour
    cible.pv = cible.pv_max = 10**6
    cible.attaque = 0  # seule la tour agit

    coups = _pas_des_coups(partie, cible, 150)

    assert len(coups) >= 4
    assert {y - x for x, y in pairwise(coups)} == {24}

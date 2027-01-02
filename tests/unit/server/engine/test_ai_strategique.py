"""Comportement de l'IA qui observe le terrain."""

import random

import pytest

from aiematour.common.camp import Camp
from aiematour.common.terrain import en_zone_de_pose
from aiematour.server.ai import IAStrategique, Vu
from aiematour.server.engine.parameters import ParametresIA


def COUT(personnage):
    return personnage.cout


def _ia(camp=Camp.B, **params):
    reglages = {
        "reaction": 0.0,
        "reflexion": 0.1,
        "justesse": 1.0,
        "imprecision": 0,
        **params,
    }
    return IAStrategique(ParametresIA(**reglages), camp, rng=random.Random(0))


def _intrus(nom="Golem", camp=Camp.A, y=250):
    return Vu(1, camp, nom, 100, y, 400)


@pytest.mark.parametrize(
    "menace, contre",
    [("Golem", "Mage"), ("Ninja", "Golem"), ("Archer", "Ninja")],
)
def test_elle_pose_le_contre_pres_de_la_menace(menace, contre):
    actions = _ia().decider(1, 10, COUT, [_intrus(menace)])

    assert [(a.personnage, a.x) for a in actions] == [(contre, 100)]
    assert en_zone_de_pose(Camp.B, actions[0].x, actions[0].y)


def test_elle_defend_aussi_le_camp_a():
    vue = [_intrus(camp=Camp.B, y=330)]

    (action,) = _ia(camp=Camp.A).decider(1, 10, COUT, vue)

    assert en_zone_de_pose(Camp.A, action.x, action.y)


def test_elle_ne_reagit_pas_avant_son_delai():
    ia = _ia(reaction=2.0)
    vue = [_intrus()]

    assert ia.decider(1, 7, COUT, vue) == []
    assert ia.decider(1, 7, COUT, vue) == []
    assert ia.decider(1, 7, COUT, vue) != []


def test_elle_economise_pour_le_bon_contre():
    assert _ia().decider(1, 3, COUT, [_intrus("Golem")]) == []  # Mage : 4


def test_elle_ne_surdefend_pas():
    defenseur = Vu(2, Camp.B, "Mage", 100, 200, 150)
    menace = _intrus("Ninja")

    assert _ia().decider(1, 7, COUT, [menace, defenseur]) == []


def test_sans_menace_elle_attend_le_seuil_puis_vise_la_tour_la_plus_faible():
    tours = [
        Vu(-1, Camp.A, "", 81, 470, 900),
        Vu(-2, Camp.A, "", 351, 470, 100),
    ]
    ia = _ia(seuil_attaque=8)

    assert ia.decider(1, 7, COUT, tours) == []
    (attaque,) = ia.decider(1, 8, COUT, tours)
    assert attaque.x == 351

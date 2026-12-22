"""Tests des conversions de coordonnées du terrain orienté."""

import pytest

from aiematour.client.rendering.champ import (
    position_camp_vers_terrain,
    position_terrain_vers_camp,
)
from aiematour.common.camp import Camp
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
@pytest.mark.parametrize(
    "position",
    [
        (0, 0),
        (LARGEUR_TERRAIN - 1, HAUTEUR_TERRAIN - 1),
        (LARGEUR_TERRAIN // 2, HAUTEUR_TERRAIN // 2),
        (73, 421),
    ],
)
def test_rotation_et_inverse_restaurent_le_point(camp, position):
    position_affichee = position_terrain_vers_camp(position, camp)

    assert position_camp_vers_terrain(position_affichee, camp) == position


def test_rotation_du_camp_b_inverse_les_deux_axes():
    assert position_terrain_vers_camp((0, 0), Camp.B) == (
        LARGEUR_TERRAIN - 1,
        HAUTEUR_TERRAIN - 1,
    )
    dernier_pixel = (LARGEUR_TERRAIN - 1, HAUTEUR_TERRAIN - 1)
    assert position_terrain_vers_camp(dernier_pixel, Camp.B) == (0, 0)


def test_camp_a_ne_modifie_pas_les_coordonnees():
    position = (73, 421)

    assert position_terrain_vers_camp(position, Camp.A) == position
    assert position_camp_vers_terrain(position, Camp.A) == position

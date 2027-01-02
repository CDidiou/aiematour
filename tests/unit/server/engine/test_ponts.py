"""Rivière, ponts et personnages volants."""

import pytest

from aiematour.common.camp import Camp
from aiematour.common.characters import PAR_NOM, PERSONNAGES
from aiematour.common.terrain import (
    PONTS_X,
    RIVIERE_Y_MAX,
    RIVIERE_Y_MIN,
    chemin_a_pied,
    eau_entre,
    en_zone_de_pose,
    rive,
    sur_un_pont,
)
from aiematour.server.engine.rules import Partie, Regles

MARCHEURS = [p.nom for p in PERSONNAGES if not p.vole]


def _partie():
    return Partie(Regles(), seed=1, camps_ia=())


def _traversee(nom, camp, x):
    """Positions d'un soldat seul, du bord de la rivière jusqu'à l'arrêt."""
    partie = _partie()
    y = RIVIERE_Y_MAX + 5 if camp is Camp.A else RIVIERE_Y_MIN - 5
    soldat = partie._ajouter_soldat(PAR_NOM[nom], x, y, camp)
    positions = []
    for _ in range(600):
        partie._agir(soldat, 0.05)
        positions.append((soldat.x, soldat.y))
    return positions


@pytest.mark.parametrize("nom", MARCHEURS)
@pytest.mark.parametrize("camp", list(Camp))
@pytest.mark.parametrize("x", [5, 81, 150, 216, 300, 425])
def test_a_pied_on_ne_marche_jamais_dans_l_eau(nom, camp, x):
    positions = _traversee(nom, camp, x)

    assert all(sur_un_pont(px) for px, py in positions if rive(py) == 0)


@pytest.mark.parametrize("nom", ["Golem", "Ninja", "Pirate"])
@pytest.mark.parametrize("x", [5, 216, 425])
def test_un_combattant_au_contact_traverse_par_un_pont(nom, x):
    _, y = _traversee(nom, Camp.A, x)[-1]

    assert y < RIVIERE_Y_MIN


def test_le_dragon_survole_la_riviere():
    positions = _traversee("Dragon", Camp.A, 216)

    assert any(rive(y) == 0 and not sur_un_pont(x) for x, y in positions)


def test_le_chemin_passe_par_le_pont_le_plus_court():
    entree, sortie, cible = chemin_a_pied(150, 320, 150, 200)

    assert entree[0] == sortie[0] < PONTS_X[1]
    assert cible == (150, 200)


def test_sur_la_meme_rive_on_va_droit():
    assert chemin_a_pied(10, 400, 400, 320) == ((400, 320),)


def test_le_corps_a_corps_ne_traverse_pas_l_eau():
    assert eau_entre(216, 297, 216, 279)
    assert not eau_entre(81, 297, 81, 279)


@pytest.mark.parametrize("nom, tire", [("Golem", False), ("Archer", True)])
def test_seuls_les_tirs_passent_au_dessus_de_l_eau(nom, tire):
    partie = _partie()
    soldat = partie._ajouter_soldat(PAR_NOM[nom], 216, RIVIERE_Y_MAX + 1, Camp.A)
    cible = partie._ajouter_soldat(PAR_NOM["Golem"], 216, RIVIERE_Y_MIN - 1, Camp.B)

    assert partie._peut_frapper(soldat, cible) is tire


@pytest.mark.parametrize("camp", list(Camp))
def test_rien_ne_se_pose_dans_l_eau(camp):
    assert not any(
        en_zone_de_pose(camp, 100, y) for y in range(RIVIERE_Y_MIN, RIVIERE_Y_MAX + 1)
    )

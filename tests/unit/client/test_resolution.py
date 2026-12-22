"""Conversion de la souris : arrondi vers le bas, jamais hors de l'écran logique."""

import pygame
import pytest

from aiematour.client.layout import GameLayout
from aiematour.client.resolution import Resolution


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.display.init()
    yield


def resolution_pour(largeur, hauteur, debug=False):
    resolution = Resolution.depuis_layout(GameLayout.creer(debug=debug))
    resolution.actualiser(pygame.Surface((largeur, hauteur)))
    return resolution


def test_la_resolution_reprend_les_dimensions_du_layout():
    for debug in (False, True):
        disposition = GameLayout.creer(debug=debug)
        resolution = Resolution.depuis_layout(disposition)

        assert (resolution.LARGEUR_LOGIQUE, resolution.HAUTEUR_LOGIQUE) == (
            disposition.largeur,
            disposition.hauteur,
        )
        assert resolution.zone.size == (disposition.largeur, disposition.hauteur)


def test_a_l_echelle_un_la_souris_est_inchangee():
    disposition = GameLayout.creer()
    resolution = resolution_pour(disposition.largeur, disposition.hauteur)

    assert resolution.souris((0, 0)) == (0, 0)
    assert resolution.souris((123, 456)) == (123, 456)


@pytest.mark.parametrize("debug", [False, True])
@pytest.mark.parametrize(
    "fenetre",
    [(480, 798), (481, 799), (700, 1000), (960, 1596), (1280, 720), (333, 777)],
)
def test_la_souris_ne_sort_jamais_de_l_ecran_logique(fenetre, debug):
    resolution = resolution_pour(*fenetre, debug=debug)
    zone = resolution.zone
    ecran = pygame.Rect(0, 0, resolution.LARGEUR_LOGIQUE, resolution.HAUTEUR_LOGIQUE)

    for x in range(zone.left, zone.right):
        for y in (zone.top, zone.centery, zone.bottom - 1):
            position = resolution.souris((x, y))
            assert position is not None
            assert ecran.collidepoint(position)


def test_hors_de_la_zone_de_jeu_la_souris_est_ignoree():
    resolution = resolution_pour(1280, 720)

    assert resolution.souris((0, 0)) is None  # bande noire à gauche
    assert resolution.souris((1279, 719)) is None  # bande noire à droite


def test_l_arrondi_se_fait_vers_le_bas():
    disposition = GameLayout.creer()
    largeur, hauteur = disposition.largeur, disposition.hauteur
    resolution = resolution_pour(2 * largeur, 2 * hauteur)  # échelle 2

    assert resolution.souris((1, 1)) == (0, 0)
    assert resolution.souris((2 * largeur - 1, 2 * hauteur - 1)) == (
        largeur - 1,
        hauteur - 1,
    )


def test_l_arrondi_ne_deborde_pas_sur_une_echelle_non_entiere():
    disposition = GameLayout.creer()
    resolution = resolution_pour(disposition.largeur + 1, disposition.hauteur + 1)
    dernier = (resolution.zone.right - 1, resolution.zone.bottom - 1)

    assert resolution.souris(dernier) == (
        disposition.largeur - 1,
        disposition.hauteur - 1,
    )

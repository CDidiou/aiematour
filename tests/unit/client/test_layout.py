"""Disposition de l'écran logique : zones jointives, aucune hauteur dupliquée."""

import pygame
import pytest

from aiematour.client.game import HAUTEUR_FENETRE_BASE
from aiematour.client.layout import (
    HAUTEUR_CARTES,
    HAUTEUR_ENERGIE,
    HAUTEUR_PANNEAU,
    HAUTEUR_ZONE_DEBUG,
    HAUTEUR_ZONE_IDENTITE,
    LARGEUR_LOGIQUE,
    GameLayout,
    position_locale,
)
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN


@pytest.fixture(params=[False, True], ids=["sans_debug", "avec_debug"])
def disposition(request):
    return GameLayout.creer(debug=request.param)


def test_les_zones_se_suivent_sans_trou_ni_chevauchement(disposition):
    y = 0
    for zone in disposition.zones:
        assert zone.top == y
        assert (zone.left, zone.width) == (0, LARGEUR_LOGIQUE)
        y = zone.bottom

    assert y == disposition.hauteur


def test_les_zones_couvrent_exactement_l_ecran_logique(disposition):
    ecran = pygame.Rect(0, 0, disposition.largeur, disposition.hauteur)

    assert (
        pygame.Rect.unionall(disposition.zones[0], list(disposition.zones[1:])) == ecran
    )
    assert sum(zone.height for zone in disposition.zones) == ecran.height


def test_chaque_zone_tient_dans_l_ecran_logique(disposition):
    ecran = pygame.Rect(0, 0, disposition.largeur, disposition.hauteur)

    assert all(ecran.contains(zone) for zone in disposition.zones)


def test_les_hauteurs_viennent_du_monde_et_des_constantes_du_layout():
    disposition = GameLayout.creer()

    assert disposition.terrain.size == (LARGEUR_TERRAIN, HAUTEUR_TERRAIN)
    assert disposition.energie.height == HAUTEUR_ENERGIE
    assert disposition.cartes.height == HAUTEUR_CARTES
    assert HAUTEUR_PANNEAU == HAUTEUR_ENERGIE + HAUTEUR_CARTES
    assert disposition.identite_haute.height == HAUTEUR_ZONE_IDENTITE
    assert disposition.identite_basse.height == HAUTEUR_ZONE_IDENTITE
    assert (
        disposition.hauteur
        == 2 * HAUTEUR_ZONE_IDENTITE + HAUTEUR_TERRAIN + HAUTEUR_PANNEAU
    )


def test_la_zone_de_debug_n_existe_que_si_on_la_demande():
    sans, avec = GameLayout.creer(), GameLayout.creer(debug=True)

    assert sans.debug is None
    assert avec.debug is not None
    assert avec.debug.top == sans.hauteur
    assert avec.hauteur == sans.hauteur + HAUTEUR_ZONE_DEBUG
    assert avec.zones[:-1] == sans.zones  # le reste ne bouge pas


def test_l_energie_et_les_cartes_sont_deux_zones_distinctes_sous_le_terrain(
    disposition,
):
    assert disposition.energie.top == disposition.terrain.bottom
    assert disposition.cartes.top == disposition.energie.bottom
    assert disposition.identite_basse.top == disposition.cartes.bottom
    assert not disposition.energie.colliderect(disposition.cartes)


def test_le_panneau_bas_est_la_reunion_de_l_energie_et_des_cartes(disposition):
    panneau = disposition.panneau_bas

    assert panneau == disposition.energie.union(disposition.cartes)
    assert panneau.height == HAUTEUR_PANNEAU
    assert panneau not in disposition.zones  # ce n'est pas une zone de dessin


def test_le_contenu_de_la_partie_est_le_terrain_et_le_panneau(disposition):
    contenu = disposition.contenu_partie

    assert contenu.top == disposition.terrain.top
    assert contenu.bottom == disposition.cartes.bottom
    assert contenu.height == HAUTEUR_TERRAIN + HAUTEUR_PANNEAU


def test_la_fenetre_de_base_est_la_hauteur_du_layout_sans_debug():
    assert HAUTEUR_FENETRE_BASE == GameLayout.creer().hauteur


def test_les_zones_se_decoupent_dans_une_surface_de_la_taille_du_layout(disposition):
    surface = pygame.Surface((disposition.largeur, disposition.hauteur))

    for zone in disposition.zones:
        assert surface.subsurface(zone).get_size() == zone.size


# -- position_locale ------------------------------------------------------------


def test_une_position_dans_la_zone_devient_locale(disposition):
    zone = disposition.terrain

    assert position_locale(zone, zone.topleft) == (0, 0)
    assert position_locale(zone, (10, zone.top + 7)) == (10, 7)
    assert position_locale(zone, (zone.right - 1, zone.bottom - 1)) == (
        zone.width - 1,
        zone.height - 1,
    )


def test_une_position_hors_de_la_zone_n_a_pas_de_repere_local(disposition):
    zone = disposition.terrain

    assert position_locale(zone, (10, zone.top - 1)) is None
    assert position_locale(zone, (10, zone.bottom)) is None
    assert position_locale(zone, (zone.right, zone.top)) is None
    assert position_locale(zone, (-1, zone.top)) is None


def test_un_pixel_appartient_a_une_seule_zone(disposition):
    for y in range(disposition.hauteur):
        trouvees = [z for z in disposition.zones if position_locale(z, (5, y))]
        assert len(trouvees) == 1

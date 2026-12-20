"""Rendu : il ne lit que ``VueJeu`` et ne touche ni au moteur ni au gestionnaire."""

import os
from dataclasses import replace

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from tests.support.client.fake_game import vue_minimale

from aiematour.client.display import dessiner
from aiematour.client.view import SoldatVue, TourVue
from aiematour.common.actions import ResultatAction
from aiematour.common.camp import Camp
from aiematour.common.terrain import HAUTEUR_PANNEAU, HAUTEUR_TERRAIN, LARGEUR_TERRAIN


@pytest.fixture
def surface():
    pygame.init()
    pygame.font.init()
    yield pygame.Surface((LARGEUR_TERRAIN, HAUTEUR_TERRAIN + HAUTEUR_PANNEAU))
    pygame.quit()


@pytest.fixture
def polices():
    pygame.font.init()
    return pygame.font.Font(None, 16), pygame.font.Font(None, 36)


def vue_en_cours():
    """Une vue de partie en cours, avec deux soldats posés."""
    soldats = tuple(
        SoldatVue(i, Camp.A, nom, x, 450.0, 100.0, 100.0, 12.0, 40.0)
        for i, (nom, x) in enumerate((("Golem", 100.0), ("Archer", 200.0)), start=1)
    )
    tours = (
        TourVue(1, Camp.A, 240.0, 600.0, 500.0, 500.0, True, 30.0),
        TourVue(2, Camp.B, 240.0, 100.0, 500.0, 500.0, True, 30.0),
    )
    return replace(vue_minimale(energie=10.0), soldats=soldats, tours=tours)


def test_le_rendu_dessine_une_vue_sans_toucher_au_moteur(surface, polices):
    vue = vue_en_cours()
    assert len(vue.soldats) == 2
    surface.fill((0, 0, 0))

    # Aucune image : tous les chemins de repli du rendu sont exercés.
    dessiner(
        surface,
        polices,
        vue,
        0,
        {},
        ResultatAction(False, "energie_insuffisante", "Pas assez d'énergie"),
    )

    couleurs = {
        surface.get_at((x, y))[:3]
        for x in range(0, LARGEUR_TERRAIN, 40)
        for y in range(0, HAUTEUR_TERRAIN, 40)
    }
    assert (
        len(couleurs) > 3
    )  # terrain, rivière, tours, soldats : l'écran n'est pas vide


@pytest.mark.parametrize("issue", ["en_cours", "victoire", "defaite", "egalite"])
def test_le_rendu_affiche_chaque_issue(surface, polices, issue):
    vue = replace(vue_en_cours(), issue=issue)

    dessiner(surface, polices, vue, 0, {})  # ne lève pas


def test_le_camp_b_voit_le_terrain_retourne_sans_retourner_le_panneau(surface, polices):
    vue_a = vue_en_cours()
    vue_b = replace(vue_a, mon_camp=Camp.B)
    surface_a = surface.copy()
    surface_b = surface.copy()

    dessiner(surface_a, polices, vue_a, 0, {})
    dessiner(surface_b, polices, vue_b, 0, {})

    terrain_a = surface_a.subsurface((0, 0, LARGEUR_TERRAIN, HAUTEUR_TERRAIN)).copy()
    terrain_b = surface_b.subsurface((0, 0, LARGEUR_TERRAIN, HAUTEUR_TERRAIN)).copy()
    attendu = pygame.transform.rotate(terrain_a, 180)
    assert pygame.image.tobytes(terrain_b, "RGBA") == pygame.image.tobytes(
        attendu, "RGBA"
    )
    panneau_a = surface_a.subsurface(
        (0, HAUTEUR_TERRAIN, LARGEUR_TERRAIN, HAUTEUR_PANNEAU)
    )
    panneau_b = surface_b.subsurface(
        (0, HAUTEUR_TERRAIN, LARGEUR_TERRAIN, HAUTEUR_PANNEAU)
    )
    assert pygame.image.tobytes(panneau_b, "RGBA") == pygame.image.tobytes(
        panneau_a, "RGBA"
    )

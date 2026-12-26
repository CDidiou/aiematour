"""Rendu : il ne lit que ``VueJeu`` et ne touche ni au moteur ni au gestionnaire."""

import os
from dataclasses import replace

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from tests.support.client.fake_game import vue_minimale

from aiematour.client.display import dessiner
from aiematour.client.effets import Effet, Origine
from aiematour.client.game import HAUTEUR_FENETRE_BASE
from aiematour.client.layout import GameLayout
from aiematour.client.rendering.champ import position_effet
from aiematour.client.rendering.emoji import RenduEmoji
from aiematour.client.view import SoldatVue, TourVue
from aiematour.common.actions import ResultatAction
from aiematour.common.camp import Camp
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN


@pytest.fixture
def surface():
    pygame.init()
    pygame.font.init()
    yield pygame.Surface((LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE))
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

    terrain = GameLayout.creer().terrain
    couleurs = {
        surface.get_at((terrain.x + x, terrain.y + y))[:3]
        for x in range(0, terrain.width, 40)
        for y in range(0, terrain.height, 40)
    }
    assert (
        len(couleurs) > 3
    )  # terrain, rivière, tours, soldats : l'écran n'est pas vide


@pytest.mark.parametrize("issue", ["en_cours", "victoire", "defaite", "egalite"])
def test_le_rendu_affiche_chaque_issue(surface, polices, issue):
    vue = replace(vue_en_cours(), issue=issue)

    dessiner(surface, polices, vue, 0, {})  # ne lève pas


def test_le_camp_b_voit_les_positions_retournees_et_les_sprites_a_l_endroit(
    surface, polices
):
    sprite = pygame.Surface((40, 40))
    sprite.fill((255, 0, 255), (0, 0, 40, 20))  # haut magenta
    sprite.fill((0, 255, 255), (0, 20, 40, 20))  # bas cyan
    soldat = SoldatVue(1, Camp.B, "Golem", 100, 150, 1, 1, 20, 0)
    vue_a = replace(vue_en_cours(), tours=(), soldats=(soldat,), tirs=())
    vue_b = replace(vue_a, mon_camp=Camp.B)
    surface_a = surface.copy()
    surface_b = surface.copy()

    dessiner(surface_a, polices, vue_a, 0, {"Golem": sprite}, afficher_portee=False)
    dessiner(surface_b, polices, vue_b, 0, {"Golem": sprite}, afficher_portee=False)

    layout = GameLayout.creer()
    terrain_b = surface_b.subsurface(layout.terrain)
    x, y = 432 - 100, 576 - 150
    assert terrain_b.get_at((x, y - 10))[:3] == (255, 0, 255)
    assert terrain_b.get_at((x, y + 10))[:3] == (0, 255, 255)

    for zone in (layout.energie, layout.cartes):
        zone_a = surface_a.subsurface(zone)
        zone_b = surface_b.subsurface(zone)
        assert pygame.image.tobytes(zone_b, "RGBA") == pygame.image.tobytes(
            zone_a, "RGBA"
        )


def test_chaque_zone_se_dessine_dans_son_propre_rectangle(surface, polices):
    layout = GameLayout.creer()
    vue = vue_en_cours()
    surface.fill((255, 0, 255))  # couleur qu'aucune zone n'utilise

    dessiner(surface, polices, vue, 0, {})

    # Tout l'écran logique est couvert par les zones : le fond magenta a disparu.
    reste = pygame.mask.from_threshold(surface, (255, 0, 255), (1, 1, 1, 255))
    assert reste.count() == 0
    # Le bas de la barre d'énergie et le haut des cartes appartiennent à des zones
    # distinctes : le rectangle de l'énergie ne déborde pas sur les cartes.
    assert layout.energie.bottom == layout.cartes.top


# -- Effets d'emoji -------------------------------------------------------------


def rendu_emoji(polices):
    return RenduEmoji(polices[0], polices[0])


def effet(origine, age=0.5, colonne=1):
    return Effet("😂", origine, age=age, colonne=colonne)


def terrain_dessine(surface, polices, camp, effets):
    layout = GameLayout.creer()
    vue = replace(vue_en_cours(), mon_camp=camp)
    surface.fill((0, 0, 0))
    dessiner(
        surface,
        polices,
        vue,
        0,
        {},
        effets=effets,
        rendu_emoji=rendu_emoji(polices),
    )
    return surface.subsurface(layout.terrain).copy()


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
@pytest.mark.parametrize("origine", [Origine.MOI, Origine.ADVERSAIRE])
def test_un_effet_change_le_terrain_a_sa_position_locale(
    surface, polices, camp, origine
):
    sans = terrain_dessine(surface, polices, camp, ())
    avec = terrain_dessine(surface, polices, camp, (effet(origine),))

    x, y = position_effet(effet(origine))
    voisinage = pygame.Rect(0, 0, 60, 60)
    voisinage.center = (x, y)
    assert pygame.image.tobytes(avec.subsurface(voisinage), "RGBA") != (
        pygame.image.tobytes(sans.subsurface(voisinage), "RGBA")
    )


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
def test_mon_effet_part_du_bas_et_celui_de_l_adversaire_du_haut_pour_les_deux_camps(
    camp,
):
    moi = position_effet(effet(Origine.MOI, age=0.0))
    adverse = position_effet(effet(Origine.ADVERSAIRE, age=0.0))

    assert moi[1] > HAUTEUR_TERRAIN // 2 > adverse[1]  # pas de rotation inverse
    assert 0 <= moi[0] < LARGEUR_TERRAIN and 0 <= adverse[0] < LARGEUR_TERRAIN


def test_un_effet_dessine_ne_deborde_pas_sur_les_autres_zones(surface, polices):
    layout = GameLayout.creer()
    dessiner(surface, polices, vue_en_cours(), 0, {})
    base = surface.copy()

    dessiner(
        surface,
        polices,
        vue_en_cours(),
        0,
        {},
        effets=(effet(Origine.MOI), effet(Origine.ADVERSAIRE, colonne=0)),
        rendu_emoji=rendu_emoji(polices),
    )

    for nom in ("identite_haute", "energie", "cartes"):
        zone = getattr(layout, nom)
        assert pygame.image.tobytes(
            surface.subsurface(zone), "RGBA"
        ) == pygame.image.tobytes(base.subsurface(zone), "RGBA")

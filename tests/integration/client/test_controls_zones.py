"""Clics de jeu : seuls le terrain et les cartes en reçoivent, en repère local."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from tests.support.client.fake_game import PartieClientFactice

from aiematour.client.controls import traiter_evenements
from aiematour.client.layout import HAUTEUR_CARTES, GameLayout
from aiematour.client.rendering.panel import rectangle_carte, rectangle_energie
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN

RESOLUTION = SimpleNamespace(
    souris=lambda position: position, actualiser=lambda ecran: None
)
DISPOSITION = GameLayout.creer()


def clic(position):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


def jouer(position, *, camp=Camp.A, choisi=0):
    client = PartieClientFactice()
    client.mettre_a_jour(0.05)
    _, selection, _ = traiter_evenements(
        [clic(position)], client, RESOLUTION, choisi, None, mon_camp=camp
    )
    return client, selection


def sur_ecran(zone, local):
    """Position de l'écran logique qui correspond à ``local`` dans ``zone``."""
    return (zone.x + local[0], zone.y + local[1])


@pytest.mark.parametrize("zone", ["identite_haute", "identite_basse"])
@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
def test_un_clic_dans_une_bande_d_identite_ne_fait_rien(zone, camp):
    rectangle = getattr(DISPOSITION, zone)

    for local in ((0, 0), (240, rectangle.height // 2), (479, rectangle.height - 1)):
        client, selection = jouer(sur_ecran(rectangle, local), camp=camp, choisi=2)

        assert client.poses_envoyees == []
        assert selection == 2


COINS = [(100, 50), (0, 0), (LARGEUR_TERRAIN - 1, HAUTEUR_TERRAIN - 1)]


@pytest.mark.parametrize("local", COINS)
def test_la_pose_du_camp_a_est_en_repere_du_terrain(local):
    client, _ = jouer(sur_ecran(DISPOSITION.terrain, local))

    assert client.poses_envoyees == [(PERSONNAGES[0].nom, *local)]


@pytest.mark.parametrize("local", COINS)
def test_la_pose_du_camp_b_est_retournee(local):
    client, _ = jouer(sur_ecran(DISPOSITION.terrain, local), camp=Camp.B)

    x, y = local
    assert client.poses_envoyees == [
        (PERSONNAGES[0].nom, LARGEUR_TERRAIN - 1 - x, HAUTEUR_TERRAIN - 1 - y)
    ]


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
def test_un_clic_sur_l_energie_ne_fait_rien(camp):
    zone = rectangle_energie()
    for local in (zone.topleft, zone.center, (LARGEUR_TERRAIN - 1, 0)):
        client, selection = jouer(sur_ecran(DISPOSITION.energie, local), camp=camp)

        assert client.poses_envoyees == []
        assert selection == 0


def test_les_rectangles_des_cartes_sont_dans_le_repere_local_de_leur_zone():
    assert all(rectangle_carte(i).y == 0 for i in range(len(PERSONNAGES)))
    assert all(
        rectangle_carte(i).bottom <= HAUTEUR_CARTES == DISPOSITION.cartes.height
        for i in range(len(PERSONNAGES))
    )
    assert all(
        DISPOSITION.cartes.width >= rectangle_carte(i).right
        for i in range(len(PERSONNAGES))
    )


def test_la_barre_d_energie_est_dans_son_repere_local():
    zone = rectangle_energie()

    assert pygame.Rect(0, 0, *DISPOSITION.energie.size).contains(zone)


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
@pytest.mark.parametrize("index", range(len(PERSONNAGES)))
def test_une_carte_se_clique_dans_sa_zone_sans_retournement(camp, index):
    carte = rectangle_carte(index)
    position = sur_ecran(DISPOSITION.cartes, carte.center)

    client, selection = jouer(position, camp=camp)

    assert selection == index
    assert client.poses_envoyees == []
    assert DISPOSITION.cartes.collidepoint(position)

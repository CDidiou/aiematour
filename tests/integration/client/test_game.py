"""Contrôles Pygame et son de fin : ils ne parlent qu'à un ``PartieClient``."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from tests.support.client.fake_game import PartieClientFactice

from aiematour.client.controls import traiter_evenements
from aiematour.client.game import son_de_fin
from aiematour.client.layout import GameLayout
from aiematour.client.rendering.panel import rectangle_carte
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN

LAYOUT = GameLayout.creer()


def clic(x, y):
    """Clic à la position (x, y) de l'écran logique."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y))


def clic_dans(zone, x, y):
    """Clic au point (x, y) du repère local de ``zone``, en coordonnées logiques."""
    return clic(zone.x + x, zone.y + y)


def touche(cle, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=cle, mod=mod)


# Un contrôleur sans fenêtre : la souris est déjà en coordonnées logiques
# (``Resolution.souris`` est testée à part) ; l'écran réel ne sert qu'au
# redimensionnement.
RESOLUTION = SimpleNamespace(
    souris=lambda position: position, actualiser=lambda ecran: None
)


def client_connecte():
    client = PartieClientFactice()
    client.mettre_a_jour(0.05)  # connexion établie : les poses partent
    return client


def traiter(evenements, client=None, choisi=0, **options):
    client = client or client_connecte()
    return client, traiter_evenements(
        evenements, client, RESOLUTION, choisi, None, **options
    )


def test_touche_numerique_change_le_personnage_selectionne():
    client, (en_cours, choisi, _) = traiter([touche(pygame.K_2)])

    assert en_cours is True
    assert choisi == 1
    assert client.poses_envoyees == []


def test_echap_et_fermeture_de_la_fenetre_demandent_la_sortie():
    for evenement in (touche(pygame.K_ESCAPE), pygame.event.Event(pygame.QUIT)):
        _, (en_cours, choisi, _) = traiter([evenement])

        assert en_cours is False
        assert choisi == 0


def test_un_clic_sur_le_terrain_envoie_la_pose_du_personnage_choisi():
    # Le clic est en coordonnées logiques : le terrain commence sous l'identité
    # de l'adversaire, la pose part dans le repère du terrain.
    client, (en_cours, choisi, _) = traiter(
        [touche(pygame.K_3), clic_dans(LAYOUT.terrain, 100, 450)]
    )

    assert en_cours is True
    assert client.poses_envoyees == [(PERSONNAGES[2].nom, 100, 450)]
    assert choisi == 2


def test_un_clic_sur_une_carte_selectionne_sans_poser():
    client, (_, choisi, _) = traiter(
        [clic_dans(LAYOUT.cartes, *rectangle_carte(4).center)]
    )

    assert choisi == 4
    assert client.poses_envoyees == []


def test_un_clic_hors_de_la_zone_de_jeu_ne_pose_rien():
    client = client_connecte()
    hors_zone = SimpleNamespace(souris=lambda position: None)

    traiter_evenements([clic_dans(LAYOUT.terrain, 5, 5)], client, hors_zone, 0, None)

    assert client.poses_envoyees == []


@pytest.mark.parametrize(
    "zone", ["identite_haute", "energie", "identite_basse"], ids=str
)
def test_un_clic_hors_du_terrain_et_des_cartes_ne_pose_rien(zone):
    rectangle = getattr(LAYOUT, zone)

    client, (_, choisi, _) = traiter([clic_dans(rectangle, 100, rectangle.height // 2)])

    assert client.poses_envoyees == []
    assert choisi == 0


def test_la_pose_est_en_repere_du_terrain_et_non_de_l_ecran():
    # Même abscisse et ordonnée locale, mais à la frontière de deux zones :
    # la dernière ligne du terrain pose, la première de la barre d'énergie ne pose pas.
    derniere = LAYOUT.terrain.bottom - 1
    client, _ = traiter([clic(10, derniere), clic(10, derniere + 1)])

    assert client.poses_envoyees == [(PERSONNAGES[0].nom, 10, HAUTEUR_TERRAIN - 1)]


def test_la_validite_du_placement_n_est_pas_jugee_par_le_controleur():
    # Position absurde : c'est au jeu de la refuser, le contrôleur la transmet.
    client, _ = traiter([clic_dans(LAYOUT.terrain, 100, 300)])

    assert client.poses_envoyees == [(PERSONNAGES[0].nom, 100, 300)]


def test_la_touche_p_bascule_l_affichage_des_portees():
    _, (_, _, afficher) = traiter([touche(pygame.K_p)], afficher_portee=True)

    assert afficher is False


# Pas de pause ni de relance dans le solo : ces touches ne font rien.


@pytest.mark.parametrize(
    "evenement",
    [touche(pygame.K_SPACE), touche(pygame.K_p, pygame.KMOD_CTRL)],
    ids=["espace", "ctrl+p"],
)
def test_espace_ne_relance_rien_et_ctrl_p_ne_met_pas_en_pause(evenement):
    client, (en_cours, choisi, _) = traiter([evenement], afficher_portee=False)

    assert (en_cours, choisi) == (True, 0)
    assert client.poses_envoyees == []


# ----------------------------------------------------------------------
# Son de fin de partie : une seule fois, au changement d'issue
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("avant", "apres", "attendu"),
    [
        (None, "en_cours", None),
        ("en_cours", "victoire", "victoire"),
        ("en_cours", "defaite", "defaite"),
        ("en_cours", "egalite", None),
        ("victoire", "victoire", None),  # déjà joué : pas de répétition à 60 fps
        (None, "victoire", "victoire"),
    ],
)
def test_son_de_fin(avant, apres, attendu):
    assert son_de_fin(avant, apres) == attendu


def test_un_clic_du_camp_b_est_converti_dans_le_repere_absolu():
    client = client_connecte()
    traiter_evenements(
        [clic_dans(LAYOUT.terrain, 100, 150)],
        client,
        RESOLUTION,
        0,
        None,
        mon_camp=Camp.B,
    )
    assert client.poses_envoyees == [
        (PERSONNAGES[0].nom, LARGEUR_TERRAIN - 1 - 100, HAUTEUR_TERRAIN - 1 - 150)
    ]

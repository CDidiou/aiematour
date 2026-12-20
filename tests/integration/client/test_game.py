"""Contrôles Pygame et son de fin : ils ne parlent qu'à un ``PartieClient``."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from tests.support.client.fake_game import PartieClientFactice

from aiematour.client.controls import traiter_evenements
from aiematour.client.display import rectangle_carte
from aiematour.client.game import son_de_fin
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES


def clic(x, y):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y))


def touche(cle, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=cle, mod=mod)


# Un contrôleur sans fenêtre : l'écran réel ne sert qu'au redimensionnement.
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
    client, (en_cours, choisi, _) = traiter([touche(pygame.K_3), clic(100, 450)])

    assert en_cours is True
    assert client.poses_envoyees == [(PERSONNAGES[2].nom, 100, 450)]
    assert choisi == 2


def test_un_clic_sur_une_carte_selectionne_sans_poser():
    centre = rectangle_carte(4).center
    client, (_, choisi, _) = traiter([clic(*centre)])

    assert choisi == 4
    assert client.poses_envoyees == []


def test_un_clic_hors_de_la_zone_de_jeu_ne_pose_rien():
    client = client_connecte()
    hors_zone = SimpleNamespace(souris=lambda position: None)

    traiter_evenements([clic(5, 5)], client, hors_zone, 0, None)

    assert client.poses_envoyees == []


def test_la_validite_du_placement_n_est_pas_jugee_par_le_controleur():
    # Position absurde : c'est au jeu de la refuser, le contrôleur la transmet.
    client, _ = traiter([clic(100, 300)])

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
    traiter_evenements([clic(100, 150)], client, RESOLUTION, 0, None, mon_camp=Camp.B)
    assert client.poses_envoyees == [(PERSONNAGES[0].nom, 379, 449)]

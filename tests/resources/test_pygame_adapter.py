"""Tests de l'adaptateur Pygame avec un module pygame simulé."""

import sys
from types import ModuleType, SimpleNamespace

import pytest

from aiematour.resources.adaptateurs.pygame import AdaptateurPygame


class FausseSurface:
    def __init__(self, taille, *, flags):
        self.taille = taille
        self.flags = flags
        self.remplissage = None

    def fill(self, couleur):
        self.remplissage = couleur


@pytest.fixture
def module_pygame(monkeypatch):
    pygame = ModuleType("pygame")
    pygame.SRCALPHA = 1
    pygame.Surface = FausseSurface

    images = SimpleNamespace(load=lambda chemin: SimpleNamespace(chemin=chemin))
    lignes = []
    dessin = SimpleNamespace(line=lambda *args, **kwargs: lignes.append((args, kwargs)))

    etat_font = {"initialise": False, "initialisations": 0}
    polices = SimpleNamespace(
        get_init=lambda: etat_font["initialise"],
        init=lambda: (
            etat_font.update(initialise=True),
            etat_font.update(initialisations=etat_font["initialisations"] + 1),
        ),
        Font=lambda chemin, taille: SimpleNamespace(chemin=chemin, taille=taille),
        SysFont=lambda famille, taille, *, bold: SimpleNamespace(
            famille=famille, taille=taille, gras=bold
        ),
    )
    pygame.image = images
    pygame.draw = dessin
    pygame.font = polices
    pygame._lignes = lignes
    pygame._etat_font = etat_font
    monkeypatch.setitem(sys.modules, "pygame", pygame)
    return pygame


def creer_adaptateur():
    return AdaptateurPygame()


def test_charger_image_utilise_image_load(module_pygame, tmp_path):
    adaptateur = creer_adaptateur()
    chemin = tmp_path / "image.png"

    image = adaptateur.charger_image(chemin)

    assert image.chemin == str(chemin)


def test_image_remplacement_cree_surface_et_deux_diagonales(module_pygame):
    adaptateur = AdaptateurPygame(
        taille_image_remplacement=(80, 60),
        couleur_remplacement=(12, 34, 56, 255),
    )

    image = adaptateur.image_remplacement("golem")

    assert image.taille == (80, 60)
    assert image.flags == module_pygame.SRCALPHA
    assert image.remplissage == (12, 34, 56, 255)
    assert len(module_pygame._lignes) == 2


def test_charger_police_initialise_font_et_charge_le_fichier(module_pygame, tmp_path):
    adaptateur = creer_adaptateur()
    chemin = tmp_path / "police.ttf"

    police = adaptateur.charger_police(chemin, 18)

    assert police.chemin == str(chemin)
    assert police.taille == 18
    assert module_pygame._etat_font["initialisations"] == 1


def test_police_systeme_transmet_le_style_gras(module_pygame):
    adaptateur = creer_adaptateur()

    police = adaptateur.police_systeme(22, gras=True)

    assert police.famille is None
    assert police.taille == 22
    assert police.gras is True


def test_font_deja_initialise_n_est_pas_reinitialise(module_pygame):
    module_pygame._etat_font["initialise"] = True
    adaptateur = creer_adaptateur()

    adaptateur.police_systeme(16)

    assert module_pygame._etat_font["initialisations"] == 0


@pytest.mark.parametrize("taille", [0, -1, True, 1.5, "18"])
def test_taille_police_invalide_est_refusee(module_pygame, taille):
    adaptateur = creer_adaptateur()

    with pytest.raises(ValueError, match="entier positif"):
        adaptateur.police_systeme(taille)


@pytest.mark.parametrize("taille", [(0, 10), (10, -1), (True, 10), (1.5, 2)])
def test_dimensions_remplacement_invalides_sont_refusees(module_pygame, taille):
    with pytest.raises(ValueError, match="positive"):
        AdaptateurPygame(taille_image_remplacement=taille)


@pytest.mark.parametrize(
    "couleur",
    [(256, 0, 0), (-1, 0, 0), (1, 2), (1, 2, 3, 4, 5), (True, 0, 0), "#FFFFFF"],
)
def test_couleur_remplacement_invalide_est_refusee(module_pygame, couleur):
    with pytest.raises(ValueError, match="RGB ou RGBA"):
        AdaptateurPygame(couleur_remplacement=couleur)


def test_fermer_est_idempotent_et_ne_quitte_pas_pygame(module_pygame):
    adaptateur = creer_adaptateur()

    adaptateur.fermer()
    adaptateur.fermer()

    assert not hasattr(module_pygame, "quit")
    with pytest.raises(RuntimeError, match="fermé"):
        adaptateur.image_remplacement("golem")

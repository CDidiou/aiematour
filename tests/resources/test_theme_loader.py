"""Tests d'intégration du chargement des thèmes TOML."""

import json
import logging
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from aiematour.resources.chargeur_theme import charger_theme

# ---------------------------------------------------------------------------
# Données de référence
# ---------------------------------------------------------------------------

PERSONNAGES_OBLIGATOIRES = (
    "golem",
    "ninja",
    "archer",
    "dragon",
    "pirate",
    "mage",
)


@pytest.fixture
def donnees_ressources(tmp_path):
    """Crée une arborescence temporaire de ressources."""
    racine = tmp_path / "resources"

    (racine / "themes").mkdir(parents=True)
    (racine / "images" / "personnages").mkdir(parents=True)
    (racine / "images" / "interface").mkdir(parents=True)
    (racine / "polices").mkdir()
    (racine / "sounds" / "musics").mkdir(parents=True)
    (racine / "sounds" / "effects").mkdir(parents=True)

    # Création des six images obligatoires.
    for personnage in PERSONNAGES_OBLIGATOIRES:
        chemin = racine / "images" / "personnages" / f"{personnage}.png"
        chemin.write_bytes(b"image de test")

    # Ressources facultatives présentes.
    (racine / "polices" / "normale.ttf").write_bytes(b"police")
    (racine / "polices" / "titre.ttf").write_bytes(b"police")
    (racine / "sounds" / "effects" / "clic.wav").write_bytes(b"son")
    (racine / "images" / "interface" / "bouton.png").write_bytes(b"image")

    return racine


@pytest.fixture
def contenu_theme_valide():
    """Retourne le contenu TOML d'un thème complet et valide."""
    return """
[nom]
valeur = "Thème de test"
description = "Thème utilisé pour les tests du chargeur"

[general]
fond = "#FFFFFF"
texte = "#141414"
texte_secondaire = "#505050"

[menu]
fond = "#5AA050"
surface = "#282837"
accent = "#C846D2"
primaire = "#DC3C3C"
secondaire = "#326EE6"
texte = "#FFFFFF"
afficher_image = true
taille_titre = 26

[game]
selection = "#FFE600"

[game.terrain]
terrain = "#5AA050"
riviere = "#4696D2"
camp_a = "#326EE6"
camp_b = "#DC3C3C"
neutre = "#505050"

[game.hud]
surface = "#282837"
energie = "#C846D2"
texte = "#FFFFFF"
taille_police = 12

[game.resultats]
victoire = "#64EB82"
defaite = "#FF7373"
egalite = "#DCDCDC"

[game.effets]
portee_alpha = 45
contour_portee_alpha = 120

[polices]
normale = "polices/normale.ttf"
titre = "polices/titre.ttf"

[images]
golem = "images/personnages/golem.png"
ninja = "images/personnages/ninja.png"
archer = "images/personnages/archer.png"
dragon = "images/personnages/dragon.png"
pirate = "images/personnages/pirate.png"
mage = "images/personnages/mage.png"

[sons]
clic = "sounds/effects/clic.wav"
"""


def ecrire_theme(
    racine: Path,
    contenu: str,
    nom: str = "classic",
) -> Path:
    """Écrit un fichier TOML dans le répertoire des thèmes."""
    chemin = racine / "themes" / f"{nom}.toml"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


# ---------------------------------------------------------------------------
# Chargement nominal
# ---------------------------------------------------------------------------


def test_charger_theme_valide(
    donnees_ressources,
    contenu_theme_valide,
):
    ecrire_theme(donnees_ressources, contenu_theme_valide)

    theme = charger_theme(donnees_ressources, "classic")

    assert theme.nom.valeur == "Thème de test"
    assert theme.nom.description == ("Thème utilisé pour les tests du chargeur")
    assert theme.general.fond == "#FFFFFF"
    assert theme.menu.fond == "#5AA050"
    assert theme.game.terrain.terrain == "#5AA050"
    assert theme.game.terrain.camp_a == "#326EE6"


def test_charger_theme_retourne_un_objet_theme(
    donnees_ressources,
    contenu_theme_valide,
):
    from aiematour.resources.theme import Theme

    ecrire_theme(donnees_ressources, contenu_theme_valide)

    theme = charger_theme(donnees_ressources, "classic")

    assert isinstance(theme, Theme)


def test_chargement_invalide_ne_retourne_aucun_theme(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = contenu_theme_valide.replace(
        'fond = "#FFFFFF"',
        'fond = "couleur-invalide"',
        1,
    )
    ecrire_theme(donnees_ressources, contenu)
    theme_retourne = None

    with pytest.raises(ValidationError):
        theme_retourne = charger_theme(donnees_ressources, "classic")

    assert theme_retourne is None


def test_charger_theme_conserve_les_references(
    donnees_ressources,
    contenu_theme_valide,
):
    ecrire_theme(donnees_ressources, contenu_theme_valide)

    theme = charger_theme(donnees_ressources, "classic")

    assert theme.images["golem"] == ("images/personnages/golem.png")
    assert theme.polices["normale"] == "polices/normale.ttf"
    assert theme.sons["clic"] == "sounds/effects/clic.wav"


# ---------------------------------------------------------------------------
# Vérification du nom du thème
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "nom",
    [
        "",
        "../classic",
        "../../secret",
        "classic.toml",
        "theme/subtheme",
        "theme dark",
        "thème",
        "theme!",
        r"theme\subtheme",
    ],
)
def test_nom_theme_invalide_refuse(
    donnees_ressources,
    nom,
):
    with pytest.raises(ValueError):
        charger_theme(donnees_ressources, nom)


@pytest.mark.parametrize(
    "nom",
    [
        "classic",
        "theme_1",
        "theme-dark",
        "CLASSIC",
    ],
)
def test_nom_theme_valide_accepte(
    donnees_ressources,
    contenu_theme_valide,
    nom,
):
    ecrire_theme(donnees_ressources, contenu_theme_valide, nom)

    theme = charger_theme(donnees_ressources, nom)

    assert theme.nom.valeur == "Thème de test"


def test_theme_inexistant_provoque_file_not_found(
    donnees_ressources,
):
    with pytest.raises(FileNotFoundError):
        charger_theme(donnees_ressources, "inexistant")


# ---------------------------------------------------------------------------
# Lecture et décodage TOML
# ---------------------------------------------------------------------------


def test_fichier_toml_vide_est_refuse(donnees_ressources):
    ecrire_theme(donnees_ressources, "")

    with pytest.raises(ValidationError):
        charger_theme(donnees_ressources, "classic")


def test_syntaxe_toml_invalide_est_refusee(donnees_ressources):
    contenu = """
[nom
valeur = "Test"
"""

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(tomllib.TOMLDecodeError):
        charger_theme(donnees_ressources, "classic")


def test_valeur_toml_mal_formee_est_refusee(donnees_ressources):
    contenu = """
[nom]
valeur = "Test
"""
    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(tomllib.TOMLDecodeError):
        charger_theme(donnees_ressources, "classic")


def test_cle_toml_dupliquee_est_refusee(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = (
        contenu_theme_valide
        + """
[general]
fond = "#000000"
"""
    )

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValueError):
        charger_theme(donnees_ressources, "classic")


def test_cle_dupliquee_dans_une_table_toml_est_refusee(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = contenu_theme_valide.replace(
        'fond = "#FFFFFF"',
        'fond = "#FFFFFF"\n fond = "#000000"',
        1,
    )
    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(tomllib.TOMLDecodeError):
        charger_theme(donnees_ressources, "classic")


# ---------------------------------------------------------------------------
# Validation Pydantic
# ---------------------------------------------------------------------------


def test_couleur_invalide_bloque_le_chargement(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = contenu_theme_valide.replace(
        'fond = "#FFFFFF"',
        'fond = "rouge"',
        1,
    )

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValidationError):
        charger_theme(donnees_ressources, "classic")


def test_section_obligatoire_absente_bloque_le_chargement(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = contenu_theme_valide.replace(
        """
[game.terrain]
terrain = "#5AA050"
riviere = "#4696D2"
camp_a = "#326EE6"
camp_b = "#DC3C3C"
neutre = "#505050"
""",
        "",
    )

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValidationError):
        charger_theme(donnees_ressources, "classic")


def test_champ_inconnu_bloque_le_chargement(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = contenu_theme_valide.replace(
        "[general]\n",
        '[general]\ncouleur_inconnue = "#123456"\n',
    )

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValidationError):
        charger_theme(donnees_ressources, "classic")


@pytest.mark.parametrize(
    "personnage",
    PERSONNAGES_OBLIGATOIRES,
)
def test_image_personnage_obligatoire(
    donnees_ressources,
    contenu_theme_valide,
    personnage,
):
    ligne = f'{personnage} = "images/personnages/{personnage}.png"\n'

    contenu = contenu_theme_valide.replace(ligne, "")

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValidationError):
        charger_theme(donnees_ressources, "classic")


# ---------------------------------------------------------------------------
# Vérification des chemins des ressources
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "chemin",
    [
        "../secret.txt",
        "../../config/config_app.yaml",
        "images/../../secret.txt",
        "   ",
        "/etc/passwd",
        r"C:\Windows\system.ini",
        "C:/Windows/system.ini",
    ],
)
def test_chemin_ressource_interdit_bloque_le_chargement(
    donnees_ressources,
    contenu_theme_valide,
    chemin,
):
    contenu = contenu_theme_valide.replace(
        '"images/personnages/golem.png"',
        json.dumps(chemin),
    )

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValidationError):
        charger_theme(donnees_ressources, "classic")


def test_lien_symbolique_externe_bloque_le_chargement(
    donnees_ressources,
    contenu_theme_valide,
    tmp_path,
):
    fichier_externe = tmp_path / "fichier_externe.png"
    fichier_externe.write_bytes(b"fichier externe")

    lien = donnees_ressources / "images" / "personnages" / "golem_externe.png"

    try:
        lien.symlink_to(fichier_externe)
    except (OSError, NotImplementedError) as erreur:
        pytest.skip(f"Création de lien symbolique impossible : {erreur}")

    contenu = contenu_theme_valide.replace(
        "images/personnages/golem.png",
        "images/personnages/golem_externe.png",
    )

    ecrire_theme(donnees_ressources, contenu)

    with pytest.raises(ValueError):
        charger_theme(donnees_ressources, "classic")


# ---------------------------------------------------------------------------
# Présence des ressources obligatoires
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "personnage",
    PERSONNAGES_OBLIGATOIRES,
)
def test_fichier_personnage_absent_bloque_le_chargement(
    donnees_ressources,
    contenu_theme_valide,
    personnage,
):
    chemin = donnees_ressources / "images" / "personnages" / f"{personnage}.png"
    chemin.unlink()

    ecrire_theme(donnees_ressources, contenu_theme_valide)

    with pytest.raises(FileNotFoundError):
        charger_theme(donnees_ressources, "classic")


# ---------------------------------------------------------------------------
# Ressources facultatives
# ---------------------------------------------------------------------------


def test_ressource_facultative_absente_produit_un_avertissement(
    donnees_ressources,
    contenu_theme_valide,
    caplog,
):
    contenu = contenu_theme_valide.replace(
        "[sons]",
        '[sons]\ndefaite = "sounds/effects/defaite.wav"\n',
    )

    ecrire_theme(donnees_ressources, contenu)

    with caplog.at_level(logging.WARNING):
        theme = charger_theme(donnees_ressources, "classic")

    assert "defaite" in theme.sons
    assert "Ressource absente" in caplog.text
    assert "defaite" in caplog.text


def test_ressource_facultative_existante_ne_produit_pas_avertissement(
    donnees_ressources,
    contenu_theme_valide,
    caplog,
):
    ecrire_theme(donnees_ressources, contenu_theme_valide)

    with caplog.at_level(logging.WARNING):
        charger_theme(donnees_ressources, "classic")

    assert "Ressource absente" not in caplog.text


def test_image_decorative_facultative_absente_produit_un_avertissement(
    donnees_ressources,
    contenu_theme_valide,
    caplog,
):
    contenu = contenu_theme_valide.replace(
        "[images]",
        '[images]\ndecor_fond = "images/decors/fond.png"',
    )
    ecrire_theme(donnees_ressources, contenu)

    with caplog.at_level(logging.WARNING):
        theme = charger_theme(donnees_ressources, "classic")

    assert "decor_fond" in theme.images
    assert "Ressource absente" in caplog.text
    assert "decor_fond" in caplog.text


def test_image_decorative_facultative_presente_est_acceptee_sans_avertissement(
    donnees_ressources,
    contenu_theme_valide,
    caplog,
):
    decor = donnees_ressources / "images" / "interface" / "fond.png"
    decor.write_bytes(b"image decorative")
    contenu = contenu_theme_valide.replace(
        "[images]",
        '[images]\ndecor_fond = "images/interface/fond.png"',
    )
    ecrire_theme(donnees_ressources, contenu)

    with caplog.at_level(logging.WARNING):
        theme = charger_theme(donnees_ressources, "classic")

    assert theme.images["decor_fond"] == "images/interface/fond.png"
    assert "Ressource absente" not in caplog.text


def test_ressource_non_declaree_ne_produit_pas_avertissement(
    donnees_ressources,
    contenu_theme_valide,
    caplog,
):
    ecrire_theme(donnees_ressources, contenu_theme_valide)

    with caplog.at_level(logging.WARNING):
        theme = charger_theme(donnees_ressources, "classic")

    assert "musique_menu" not in theme.sons
    assert "Ressource absente" not in caplog.text


def test_sections_facultatives_absentes_acceptees(
    donnees_ressources,
    contenu_theme_valide,
):
    contenu = contenu_theme_valide.replace(
        """
[polices]
normale = "polices/normale.ttf"
titre = "polices/titre.ttf"
""",
        "",
    ).replace(
        """
[sons]
clic = "sounds/effects/clic.wav"
""",
        "",
    )

    ecrire_theme(donnees_ressources, contenu)

    theme = charger_theme(donnees_ressources, "classic")

    assert theme.polices == {}
    assert theme.sons == {}


# ---------------------------------------------------------------------------
# Protection du fichier TOML
# ---------------------------------------------------------------------------


def test_fichier_theme_symbolique_vers_exterieur_refuse(
    donnees_ressources,
    contenu_theme_valide,
    tmp_path,
):
    fichier_externe = tmp_path / "theme_externe.toml"
    fichier_externe.write_text(
        contenu_theme_valide,
        encoding="utf-8",
    )

    chemin_theme = donnees_ressources / "themes" / "classic.toml"

    try:
        chemin_theme.symlink_to(fichier_externe)
    except (OSError, NotImplementedError) as erreur:
        pytest.skip(f"Création de lien symbolique impossible : {erreur}")

    with pytest.raises(ValueError):
        charger_theme(donnees_ressources, "classic")


# ---------------------------------------------------------------------------
# Thème réellement livré
# ---------------------------------------------------------------------------


def test_theme_classic_livre_avec_le_projet_se_charge():
    """Garde-fou : le fichier classic.toml du dépôt suit le schéma du modèle.

    Les autres tests utilisent des thèmes synthétiques ; sans celui-ci, une
    évolution du schéma peut laisser le vrai thème invalide sans qu'aucun test
    ne le signale.
    """
    dossier = Path(__file__).resolve().parents[2] / "resources"

    theme = charger_theme(dossier, "classic")

    assert theme.nom.valeur == "Classique"
    assert set(PERSONNAGES_OBLIGATOIRES) <= set(theme.images)
    assert theme.game.terrain.camp_a.rgb == (50, 110, 230)

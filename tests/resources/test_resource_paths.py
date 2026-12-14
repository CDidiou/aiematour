"""Tests de sécurité des chemins des ressources des thèmes."""

from pathlib import Path

import pytest

from aiematour.resources.chargeur_theme import (
    charger_theme,
    verifier_chemin_ressource,
)

# ---------------------------------------------------------------------------
# Données de test
# ---------------------------------------------------------------------------


@pytest.fixture
def arborescence(tmp_path):
    """Crée une arborescence temporaire de ressources."""
    racine = tmp_path / "resources"

    (racine / "themes").mkdir(parents=True)
    (racine / "images" / "personnages").mkdir(parents=True)
    (racine / "polices").mkdir()
    (racine / "sounds" / "effects").mkdir(parents=True)

    # Fichiers internes
    (racine / "images" / "personnages" / "golem.png").write_bytes(b"image")
    (racine / "polices" / "normale.ttf").write_bytes(b"police")
    (racine / "sounds" / "effects" / "clic.wav").write_bytes(b"son")

    # Fichier situé hors du répertoire resources
    fichier_externe = tmp_path / "secret.txt"
    fichier_externe.write_text("contenu confidentiel", encoding="utf-8")

    return {
        "racine": racine,
        "externe": fichier_externe,
        "tmp": tmp_path,
    }


@pytest.fixture
def theme_toml_valide():
    """Retourne le contenu minimal d'un thème TOML valide."""
    return """
[nom]
valeur = "Test"
description = "Thème de test"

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

[images]
golem = "images/personnages/golem.png"
ninja = "images/personnages/golem.png"
archer = "images/personnages/golem.png"
dragon = "images/personnages/golem.png"
pirate = "images/personnages/golem.png"
mage = "images/personnages/golem.png"
"""


def creer_theme(racine: Path, contenu: str) -> Path:
    """Écrit le thème classic.toml dans l'arborescence temporaire."""
    chemin = racine / "themes" / "classic.toml"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


# ---------------------------------------------------------------------------
# Résolution des chemins valides
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "chemin",
    [
        "images/personnages/golem.png",
        "polices/normale.ttf",
        "sounds/effects/clic.wav",
    ],
)
def test_chemin_relatif_valide_reste_dans_racine(arborescence, chemin):
    racine = arborescence["racine"]

    resultat = verifier_chemin_ressource(racine, chemin)

    assert resultat.is_relative_to(racine.resolve())


def test_chemin_valide_est_resolu_absolument(arborescence):
    racine = arborescence["racine"]

    resultat = verifier_chemin_ressource(
        racine,
        "images/personnages/golem.png",
    )

    assert resultat.is_absolute()
    assert resultat == (racine / "images" / "personnages" / "golem.png").resolve()


def test_chemin_avec_sous_repertoires_est_accepte(arborescence):
    racine = arborescence["racine"]

    resultat = verifier_chemin_ressource(
        racine,
        "sounds/effects/clic.wav",
    )

    assert resultat.is_file()


# ---------------------------------------------------------------------------
# Refus des chemins absolus et des traversées de répertoire
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "chemin",
    [
        "/etc/passwd",
        "/tmp/secret.txt",
        "../secret.txt",
        "../../secret.txt",
        "images/../../secret.txt",
        "images/personnages/../../../secret.txt",
        "sounds/../../secret.txt",
        "images/./personnages/golem.png",
        "images//personnages/golem.png",
        "images/personnages/",
    ],
)
def test_chemin_exterieur_est_refuse(arborescence, chemin):
    racine = arborescence["racine"]

    with pytest.raises(ValueError):
        verifier_chemin_ressource(racine, chemin)


def test_chemin_absolu_externe_est_refuse(arborescence):
    racine = arborescence["racine"]
    chemin_externe = arborescence["externe"]

    with pytest.raises(ValueError):
        verifier_chemin_ressource(racine, str(chemin_externe))


def test_traversee_repertoire_ne_permet_pas_de_lire_fichier_externe(
    arborescence,
):
    racine = arborescence["racine"]

    chemin = "../secret.txt"

    with pytest.raises(ValueError):
        verifier_chemin_ressource(racine, chemin)


# ---------------------------------------------------------------------------
# Protection contre les liens symboliques
# ---------------------------------------------------------------------------


def creer_lien_symbolique(
    cible: Path,
    lien: Path,
    *,
    est_un_repertoire: bool = False,
):
    """Crée un lien symbolique ou ignore le test si le système l'interdit."""
    try:
        lien.symlink_to(cible, target_is_directory=est_un_repertoire)
    except (OSError, NotImplementedError) as erreur:
        pytest.skip(f"Création de lien symbolique impossible : {erreur}")


def test_lien_symbolique_vers_fichier_externe_est_refuse(arborescence):
    racine = arborescence["racine"]
    fichier_externe = arborescence["externe"]

    lien = racine / "images" / "personnages" / "fichier.png"
    creer_lien_symbolique(fichier_externe, lien)

    with pytest.raises(ValueError):
        verifier_chemin_ressource(
            racine,
            "images/personnages/fichier.png",
        )


def test_lien_symbolique_vers_repertoire_externe_est_refuse(arborescence):
    racine = arborescence["racine"]
    repertoire_externe = arborescence["tmp"] / "repertoire_externe"
    repertoire_externe.mkdir()
    (repertoire_externe / "secret.txt").write_text(
        "secret",
        encoding="utf-8",
    )

    lien = racine / "images" / "externe"
    creer_lien_symbolique(
        repertoire_externe,
        lien,
        est_un_repertoire=True,
    )

    with pytest.raises(ValueError):
        verifier_chemin_ressource(
            racine,
            "images/externe/secret.txt",
        )


def test_lien_symbolique_interne_reste_autorise(arborescence):
    racine = arborescence["racine"]

    fichier_source = racine / "images" / "personnages" / "golem.png"
    lien = racine / "images" / "personnages" / "golem_alias.png"

    creer_lien_symbolique(fichier_source, lien)

    resultat = verifier_chemin_ressource(
        racine,
        "images/personnages/golem_alias.png",
    )

    assert resultat == fichier_source.resolve()
    assert resultat.is_relative_to(racine.resolve())


# ---------------------------------------------------------------------------
# Protection du fichier TOML du thème
# ---------------------------------------------------------------------------


def test_charger_theme_depuis_fichier_interne(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]
    creer_theme(racine, theme_toml_valide)

    theme = charger_theme(racine, "classic")

    assert theme.nom.valeur == "Test"


def test_charger_theme_refuse_un_fichier_toml_externe(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]

    fichier_externe = arborescence["tmp"] / "theme_externe.toml"
    fichier_externe.write_text(theme_toml_valide, encoding="utf-8")

    lien = racine / "themes" / "classic.toml"
    creer_lien_symbolique(fichier_externe, lien)

    with pytest.raises(ValueError):
        charger_theme(racine, "classic")


def test_charger_theme_refuse_un_nom_avec_traversee(arborescence):
    racine = arborescence["racine"]

    with pytest.raises(ValueError):
        charger_theme(racine, "../classic")


@pytest.mark.parametrize(
    "nom",
    [
        "",
        "../secret",
        "../../config",
        "theme/subtheme",
        "theme.toml",
        "theme dark",
    ],
)
def test_nom_theme_invalide_est_refuse(arborescence, nom):
    with pytest.raises(ValueError):
        charger_theme(arborescence["racine"], nom)


# ---------------------------------------------------------------------------
# Vérification de l'absence de régression
# ---------------------------------------------------------------------------


def test_une_ressource_absente_ne_provoque_pas_de_sortie_de_racine(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]

    contenu = (
        theme_toml_valide
        + """
[polices]
police_test = "polices/inexistante.ttf"
"""
    )

    creer_theme(racine, contenu)

    # L'absence d'une ressource est un avertissement dans cette version.
    theme = charger_theme(racine, "classic")

    assert theme.polices["police_test"] == "polices/inexistante.ttf"


def test_lien_symbolique_interne_vers_repertoire_reste_autorise(arborescence):
    racine = arborescence["racine"]
    dossier_source = racine / "images" / "personnages"
    lien = racine / "images" / "personnages_alias"
    creer_lien_symbolique(dossier_source, lien, est_un_repertoire=True)

    resultat = verifier_chemin_ressource(
        racine,
        "images/personnages_alias/golem.png",
    )

    assert resultat == (dossier_source / "golem.png").resolve()
    assert resultat.is_relative_to(racine.resolve())


def test_charger_theme_refuse_un_dossier_themes_symbolique_externe(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]
    dossier_externe = arborescence["tmp"] / "themes_externes"
    dossier_externe.mkdir()
    (dossier_externe / "classic.toml").write_text(
        theme_toml_valide,
        encoding="utf-8",
    )
    (racine / "themes").rmdir()
    creer_lien_symbolique(
        dossier_externe,
        racine / "themes",
        est_un_repertoire=True,
    )

    with pytest.raises(ValueError):
        charger_theme(racine, "classic")


def test_charger_theme_refuse_un_lien_toml_interne_mais_hors_themes(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]
    fichier_interne = racine / "theme_deplace.toml"
    fichier_interne.write_text(theme_toml_valide, encoding="utf-8")
    lien = racine / "themes" / "classic.toml"
    creer_lien_symbolique(fichier_interne, lien)

    with pytest.raises(ValueError):
        charger_theme(racine, "classic")


def test_nom_theme_unicode_est_refuse(arborescence):
    with pytest.raises(ValueError):
        charger_theme(arborescence["racine"], "thème")


def test_charger_theme_refuse_une_image_obligatoire_absente(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]
    contenu = theme_toml_valide.replace(
        'archer = "images/personnages/golem.png"',
        'archer = "images/personnages/absent.png"',
    )
    creer_theme(racine, contenu)

    with pytest.raises(FileNotFoundError, match="archer"):
        charger_theme(racine, "classic")


def test_charger_theme_accepte_un_lien_toml_interne_a_themes(
    arborescence,
    theme_toml_valide,
):
    racine = arborescence["racine"]
    source = racine / "themes" / "theme_source.toml"
    source.write_text(theme_toml_valide, encoding="utf-8")
    lien = racine / "themes" / "classic.toml"
    creer_lien_symbolique(source, lien)

    theme = charger_theme(racine, "classic")

    assert theme.nom.valeur == "Test"

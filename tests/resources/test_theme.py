"""Tests de validation des modèles de thèmes graphiques."""

import pytest
from pydantic import ValidationError

from aiematour.resources.theme import Theme

# ---------------------------------------------------------------------------
# Données de référence
# ---------------------------------------------------------------------------


@pytest.fixture
def donnees_theme():
    """Retourne un thème complet et valide, modifiable par les tests."""
    return {
        "nom": {
            "valeur": "Classique",
            "description": "Thème original AieMaTour",
        },
        "general": {
            "fond": "#FFFFFF",
            "texte": "#141414",
            "texte_secondaire": "#505050",
        },
        "menu": {
            "fond": "#5AA050",
            "surface": "#282837",
            "accent": "#C846D2",
            "primaire": "#DC3C3C",
            "secondaire": "#326EE6",
            "texte": "#FFFFFF",
            "afficher_image": True,
            "taille_titre": 26,
        },
        "game": {
            "selection": "#FFE600",
            "terrain": {
                "terrain": "#5AA050",
                "riviere": "#4696D2",
                "camp_a": "#326EE6",
                "camp_b": "#DC3C3C",
                "neutre": "#505050",
            },
            "hud": {
                "surface": "#282837",
                "energie": "#C846D2",
                "texte": "#FFFFFF",
                "taille_police": 12,
            },
            "resultats": {
                "victoire": "#64EB82",
                "defaite": "#FF7373",
                "egalite": "#DCDCDC",
            },
            "effets": {
                "portee_alpha": 45,
                "contour_portee_alpha": 120,
            },
        },
        "polices": {
            "normale": "polices/arial.ttf",
            "titre": "polices/calibri.ttf",
        },
        "images": {
            "golem": "images/personnages/golem.png",
            "ninja": "images/personnages/ninja.png",
            "archer": "images/personnages/archer.png",
            "dragon": "images/personnages/dragon.png",
            "pirate": "images/personnages/pirate.png",
            "mage": "images/personnages/mage.png",
        },
        "sons": {
            "musique_jeu": "sounds/musics/aiematour.ogg",
            "victoire": "sounds/effects/victory.wav",
        },
    }


def _section(donnees, chemin):
    """Retourne la section imbriquée désignée par ``"game.terrain"``."""
    for cle in chemin.split("."):
        donnees = donnees[cle]
    return donnees


# ---------------------------------------------------------------------------
# Validation générale
# ---------------------------------------------------------------------------


def test_theme_valide_accepte(donnees_theme):
    """Un thème complet et conforme doit être accepté."""
    theme = Theme.model_validate(donnees_theme)

    assert theme.nom.valeur == "Classique"
    assert theme.general.fond == "#FFFFFF"
    assert theme.menu.fond == "#5AA050"
    assert theme.menu.taille_titre == 26
    assert theme.game.terrain.terrain == "#5AA050"
    assert theme.game.terrain.camp_a == "#326EE6"
    assert theme.game.terrain.camp_b == "#DC3C3C"
    assert theme.game.hud.energie == "#C846D2"
    assert theme.game.effets.portee_alpha == 45


def test_theme_conserve_les_references_des_ressources(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    assert theme.images["golem"] == "images/personnages/golem.png"
    assert theme.polices["normale"] == "polices/arial.ttf"
    assert theme.sons["victoire"] == "sounds/effects/victory.wav"


@pytest.mark.parametrize(
    "section",
    [
        "nom",
        "general",
        "menu",
        "game",
        "game.terrain",
        "game.hud",
        "game.resultats",
        "game.effets",
    ],
)
def test_section_obligatoire_absente_refusee(donnees_theme, section):
    parent, _, cle = section.rpartition(".")
    del (_section(donnees_theme, parent) if parent else donnees_theme)[cle]

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


def test_theme_refuse_un_nom_vide(donnees_theme):
    donnees_theme["nom"]["valeur"] = ""

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


def test_theme_refuse_une_description_vide(donnees_theme):
    donnees_theme["nom"]["description"] = ""

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


@pytest.mark.parametrize(
    "section, champ",
    [
        ("nom", "valeur"),
        ("nom", "description"),
        ("general", "fond"),
        ("general", "texte"),
        ("general", "texte_secondaire"),
        ("menu", "fond"),
        ("menu", "surface"),
        ("menu", "accent"),
        ("menu", "primaire"),
        ("menu", "secondaire"),
        ("menu", "texte"),
        ("menu", "afficher_image"),
        ("menu", "taille_titre"),
        ("game", "selection"),
        ("game.terrain", "terrain"),
        ("game.terrain", "riviere"),
        ("game.terrain", "camp_a"),
        ("game.terrain", "camp_b"),
        ("game.terrain", "neutre"),
        ("game.hud", "surface"),
        ("game.hud", "energie"),
        ("game.hud", "texte"),
        ("game.resultats", "victoire"),
        ("game.resultats", "defaite"),
        ("game.resultats", "egalite"),
        ("game.effets", "portee_alpha"),
        ("game.effets", "contour_portee_alpha"),
    ],
)
def test_champ_obligatoire_manquant_est_refuse(donnees_theme, section, champ):
    del _section(donnees_theme, section)[champ]

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Validation des couleurs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "couleur",
    [
        "#FFFFFF",
        "#000000",
        "#5AA050",
        "#abcdef",
        "#AbCdEf",
    ],
)
def test_couleur_hexadecimale_valide_acceptee(donnees_theme, couleur):
    donnees_theme["general"]["fond"] = couleur

    theme = Theme.model_validate(donnees_theme)

    assert theme.general.fond == couleur


@pytest.mark.parametrize(
    "couleur",
    [
        "",
        "FFFFFF",
        "#FFF",
        "#12345",
        "#1234567",
        "#GGGGGG",
        "rouge",
        123456,
        None,
    ],
)
def test_couleur_invalide_refusee(donnees_theme, couleur):
    donnees_theme["general"]["fond"] = couleur

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


@pytest.mark.parametrize(
    "hexadecimal, attendu",
    [
        ("#FFFFFF", (255, 255, 255)),
        ("#000000", (0, 0, 0)),
        ("#5AA050", (90, 160, 80)),
        ("#abcdef", (171, 205, 239)),
        ("#AbCdEf", (171, 205, 239)),
        ("#010203", (1, 2, 3)),
    ],
)
def test_couleur_expose_sa_conversion_rgb(donnees_theme, hexadecimal, attendu):
    donnees_theme["general"]["fond"] = hexadecimal

    theme = Theme.model_validate(donnees_theme)

    assert theme.general.fond == hexadecimal
    assert theme.general.fond.rgb == attendu
    assert isinstance(theme.general.fond, str)


def test_conversion_rgb_est_disponible_sur_toutes_les_sections(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    couleurs = (
        theme.general.fond,
        theme.general.texte,
        theme.general.texte_secondaire,
        theme.menu.fond,
        theme.menu.surface,
        theme.menu.accent,
        theme.menu.primaire,
        theme.menu.secondaire,
        theme.menu.texte,
        theme.game.selection,
        theme.game.terrain.terrain,
        theme.game.terrain.riviere,
        theme.game.terrain.camp_a,
        theme.game.terrain.camp_b,
        theme.game.terrain.neutre,
        theme.game.hud.surface,
        theme.game.hud.energie,
        theme.game.hud.texte,
        theme.game.resultats.victoire,
        theme.game.resultats.defaite,
        theme.game.resultats.egalite,
    )

    assert all(
        isinstance(couleur.rgb, tuple)
        and len(couleur.rgb) == 3
        and all(
            type(composante) is int and 0 <= composante <= 255
            for composante in couleur.rgb
        )
        for couleur in couleurs
    )


def test_serialisation_conserve_les_couleurs_hexadecimales(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    serialise = theme.model_dump()

    assert serialise["general"]["fond"] == "#FFFFFF"
    assert theme.general.fond.rgb == (255, 255, 255)


def test_serialisation_json_conserve_les_couleurs_hexadecimales(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    serialise = theme.model_dump_json()

    assert '"fond":"#FFFFFF"' in serialise


def test_constructeur_couleur_hex_refuse_une_valeur_invalide():
    from aiematour.resources.theme import CouleurHex

    with pytest.raises(ValueError):
        CouleurHex("rouge")


@pytest.mark.parametrize(
    "section, champ",
    [
        ("general", "fond"),
        ("general", "texte"),
        ("general", "texte_secondaire"),
        ("menu", "fond"),
        ("menu", "surface"),
        ("menu", "accent"),
        ("menu", "primaire"),
        ("menu", "secondaire"),
        ("menu", "texte"),
        ("game", "selection"),
        ("game.terrain", "terrain"),
        ("game.terrain", "riviere"),
        ("game.terrain", "camp_a"),
        ("game.terrain", "camp_b"),
        ("game.terrain", "neutre"),
        ("game.hud", "surface"),
        ("game.hud", "energie"),
        ("game.hud", "texte"),
        ("game.resultats", "victoire"),
        ("game.resultats", "defaite"),
        ("game.resultats", "egalite"),
    ],
)
def test_toutes_les_couleurs_sont_validees(donnees_theme, section, champ):
    _section(donnees_theme, section)[champ] = "rouge"

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Validation des effets
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valeur", [0, 1, 128, 255])
def test_alpha_valide_accepte(donnees_theme, valeur):
    donnees_theme["game"]["effets"]["portee_alpha"] = valeur

    theme = Theme.model_validate(donnees_theme)

    assert theme.game.effets.portee_alpha == valeur


@pytest.mark.parametrize("valeur", [-1, 256, 1.5, "invalide", None])
def test_alpha_invalide_refuse(donnees_theme, valeur):
    donnees_theme["game"]["effets"]["portee_alpha"] = valeur

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


@pytest.mark.parametrize(
    "champ",
    ["portee_alpha", "contour_portee_alpha"],
)
@pytest.mark.parametrize("valeur", [-1, 256])
def test_limites_alpha_respectees(donnees_theme, champ, valeur):
    donnees_theme["game"]["effets"][champ] = valeur

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Sections et ressources facultatives
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("section", ["polices", "sons"])
def test_section_ressources_facultative_absente_acceptee(donnees_theme, section):
    del donnees_theme[section]

    theme = Theme.model_validate(donnees_theme)

    assert getattr(theme, section) == {}


@pytest.mark.parametrize("section", ["polices", "sons"])
def test_section_ressources_facultative_vide_acceptee(donnees_theme, section):
    donnees_theme[section] = {}

    theme = Theme.model_validate(donnees_theme)

    assert getattr(theme, section) == {}


def test_section_images_obligatoire(donnees_theme):
    del donnees_theme["images"]

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Ressources obligatoires
# ---------------------------------------------------------------------------

PERSONNAGES_OBLIGATOIRES = [
    "golem",
    "ninja",
    "archer",
    "dragon",
    "pirate",
    "mage",
]


@pytest.mark.parametrize("personnage", PERSONNAGES_OBLIGATOIRES)
def test_image_personnage_obligatoire(donnees_theme, personnage):
    """Chaque personnage doit être déclaré dans les images du thème."""
    del donnees_theme["images"][personnage]

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Validation des chemins de ressources
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "chemin",
    [
        "../secret.txt",
        "../../config/config_app.yaml",
        "images/../../secret.png",
        "/etc/passwd",
        r"C:\Windows\system.ini",
        "C:/Windows/system.ini",
        "",
        "   ",
        ".",
        "images/./golem.png",
        "images//golem.png",
        "images/golem.png/",
        "images\\golem.png",
        "images:golem.png",
        "images/\x00golem.png",
    ],
)
def test_chemin_ressource_invalide_refuse(donnees_theme, chemin):
    donnees_theme["images"]["golem"] = chemin

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


@pytest.mark.parametrize(
    "chemin",
    [
        "images/personnages/golem.png",
        "polices/normale.ttf",
        "sounds/effects/clic.wav",
        "images/interface/bouton.png",
    ],
)
def test_chemin_ressource_relatif_valide_accepte(donnees_theme, chemin):
    donnees_theme["images"]["golem"] = chemin

    theme = Theme.model_validate(donnees_theme)

    assert theme.images["golem"] == chemin


@pytest.mark.parametrize(
    "nom",
    [
        "",
        "../golem",
        "personnage/golem",
        "golem.png",
        "golem mage",
        "golem!",
    ],
)
def test_nom_ressource_invalide_refuse(donnees_theme, nom):
    donnees_theme["images"] = {nom: "images/personnages/golem.png"}

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Refus des champs inconnus
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "section",
    [
        "nom",
        "general",
        "menu",
        "game",
        "game.terrain",
        "game.hud",
        "game.resultats",
        "game.effets",
    ],
)
def test_champ_inconnu_refuse(donnees_theme, section):
    _section(donnees_theme, section)["champ_inconnu"] = "valeur"

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


def test_section_inconnue_refusee(donnees_theme):
    donnees_theme["section_inconnue"] = {"champ": "valeur"}

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


# ---------------------------------------------------------------------------
# Immutabilité des modèles
# ---------------------------------------------------------------------------


def test_theme_est_immutable(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    with pytest.raises(ValidationError):
        theme.nom = theme.nom


def test_section_theme_est_immutable(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    with pytest.raises(ValidationError):
        theme.general.fond = "#000000"


@pytest.mark.parametrize(
    "section,cle",
    [
        ("polices", "normale"),
        ("images", "golem"),
        ("sons", "victoire"),
    ],
)
def test_references_ressources_sont_immutables(donnees_theme, section, cle):
    """Les dictionnaires internes ne doivent pas contourner frozen=True."""
    theme = Theme.model_validate(donnees_theme)

    with pytest.raises(TypeError):
        getattr(theme, section)[cle] = "images/modifiee.png"


def test_theme_copie_les_references_ressources_a_la_validation(donnees_theme):
    theme = Theme.model_validate(donnees_theme)
    donnees_theme["images"]["golem"] = "images/modifiee.png"

    assert theme.images["golem"] == "images/personnages/golem.png"


def test_serialisation_theme_expose_des_dictionnaires_independants(donnees_theme):
    theme = Theme.model_validate(donnees_theme)

    donnees_serialisees = theme.model_dump()
    donnees_serialisees["images"]["golem"] = "images/modifiee.png"

    assert theme.images["golem"] == "images/personnages/golem.png"


@pytest.mark.parametrize(
    "champ",
    ["portee_alpha", "contour_portee_alpha"],
)
@pytest.mark.parametrize("valeur", ["0", "128", "255", True, False])
def test_alpha_refuse_les_valeurs_non_entieres_strictes(donnees_theme, champ, valeur):
    donnees_theme["game"]["effets"][champ] = valeur

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


def test_reference_ressource_refuse_une_valeur_non_textuelle(donnees_theme):
    donnees_theme["images"]["golem"] = 123

    with pytest.raises(ValidationError):
        Theme.model_validate(donnees_theme)


def test_copie_profonde_du_theme_conserve_immutabilite(donnees_theme):
    theme = Theme.model_validate(donnees_theme)
    copie = theme.model_copy(deep=True)

    assert copie.images == theme.images
    with pytest.raises(TypeError):
        copie.images["golem"] = "images/modifiee.png"

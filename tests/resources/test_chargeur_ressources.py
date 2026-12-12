"""Tests unitaires du chargement physique des ressources."""

from pathlib import Path

import pytest

from aiematour.resources.chargeur import ChargeurRessources
from aiematour.resources.exceptions import (
    RessourceChargementError,
    RessourceInconnueError,
    RessourceObligatoireError,
)
from aiematour.resources.theme import Theme


class FauxAdaptateurGraphique:
    def __init__(self):
        self.images_chargees = []
        self.polices_chargees = []
        self.remplacements_image = []
        self.polices_systeme = []
        self.echec_image = False
        self.echec_police = False

    def charger_image(self, chemin: Path):
        if self.echec_image:
            raise ValueError("image illisible")
        self.images_chargees.append(chemin)
        return ("image", chemin.name)

    def image_remplacement(self, nom: str):
        self.remplacements_image.append(nom)
        return ("image_remplacement", nom)

    def charger_police(self, chemin: Path, taille: int):
        if self.echec_police:
            raise ValueError("police illisible")
        self.polices_chargees.append((chemin, taille))
        return ("police", chemin.name, taille)

    def police_systeme(self, taille: int, gras: bool = False):
        self.polices_systeme.append((taille, gras))
        return ("police_systeme", taille, gras)

    def fermer(self):
        pass


class FauxAdaptateurAudio:
    def __init__(self):
        self.sons_charges = []
        self.echec_son = False

    def charger_son(self, chemin: Path):
        if self.echec_son:
            raise ValueError("son illisible")
        self.sons_charges.append(chemin)
        return ("son", chemin.name)

    def son_silencieux(self):
        return ("son_silencieux",)

    def arreter_tous(self):
        pass

    def fermer(self):
        pass


@pytest.fixture
def environnement(tmp_path):
    racine = tmp_path / "resources"
    (racine / "images").mkdir(parents=True)
    (racine / "polices").mkdir()
    (racine / "sounds").mkdir()

    images = {
        nom: f"images/{nom}.png"
        for nom in ("golem", "ninja", "archer", "dragon", "pirate", "mage")
    }
    images["bouton"] = "images/bouton.png"
    polices = {"normale": "polices/normale.ttf", "titre": "polices/titre.ttf"}
    sons = {"clic": "sounds/clic.wav"}

    for chemin in [*images.values(), *polices.values(), *sons.values()]:
        fichier = racine / chemin
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(b"contenu de test")

    donnees = {
        "nom": {"valeur": "Test", "description": "Thème de test"},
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
            "effets": {"portee_alpha": 45, "contour_portee_alpha": 120},
        },
        "images": images,
        "polices": polices,
        "sons": sons,
    }
    theme = Theme.model_validate(donnees)
    graphique = FauxAdaptateurGraphique()
    audio = FauxAdaptateurAudio()
    return ChargeurRessources(racine, theme, graphique, audio), graphique, audio, racine


def test_charge_image_declared(environnement):
    chargeur, graphique, _, _ = environnement

    assert chargeur.charger_image("golem") == ("image", "golem.png")
    assert len(graphique.images_chargees) == 1


def test_image_personnage_obligatoire_absente_est_bloquante(environnement):
    chargeur, _, _, racine = environnement
    (racine / "images/golem.png").unlink()

    with pytest.raises(RessourceObligatoireError):
        chargeur.charger_image("golem")


def test_image_facultative_absente_utilise_remplacement(environnement):
    chargeur, graphique, _, racine = environnement
    (racine / "images/bouton.png").unlink()

    assert chargeur.charger_image("bouton") == ("image_remplacement", "bouton")
    assert graphique.remplacements_image == ["bouton"]


def test_image_facultative_illisible_utilise_remplacement(environnement):
    chargeur, graphique, _, _ = environnement
    graphique.echec_image = True

    assert chargeur.charger_image("bouton") == ("image_remplacement", "bouton")


def test_police_chargee_avec_taille(environnement):
    chargeur, _, _, _ = environnement

    assert chargeur.charger_police("normale", 18) == ("police", "normale.ttf", 18)


def test_police_absente_utilise_police_systeme(environnement):
    chargeur, graphique, _, racine = environnement
    (racine / "polices/titre.ttf").unlink()

    assert chargeur.charger_police("titre", 24) == ("police_systeme", 24, True)
    assert graphique.polices_systeme == [(24, True)]


def test_son_charge_et_son_manquant_devient_silencieux(environnement):
    chargeur, _, audio, racine = environnement
    assert chargeur.charger_son("clic") == ("son", "clic.wav")

    (racine / "sounds/clic.wav").unlink()
    assert chargeur.charger_son("clic") == ("son_silencieux",)
    assert len(audio.sons_charges) == 1


def test_ressource_non_declaree_est_refusee(environnement):
    chargeur, _, _, _ = environnement

    with pytest.raises(RessourceInconnueError):
        chargeur.charger_image("inconnue")


def test_taille_police_invalide_est_refusee(environnement):
    chargeur, _, _, _ = environnement

    with pytest.raises(ValueError):
        chargeur.charger_police("normale", 0)


def test_echec_du_fallback_est_converti(environnement):
    chargeur, graphique, _, racine = environnement
    (racine / "images/bouton.png").unlink()

    def echec(_nom):
        raise RuntimeError("fallback indisponible")

    graphique.image_remplacement = echec
    with pytest.raises(RessourceChargementError):
        chargeur.charger_image("bouton")


def test_image_personnage_illisible_est_bloquante(environnement):
    chargeur, graphique, _, _ = environnement
    graphique.echec_image = True

    with pytest.raises(RessourceObligatoireError):
        chargeur.charger_image("golem")

    # Une image obligatoire ne doit jamais être remplacée silencieusement.
    assert graphique.remplacements_image == []


def test_police_illisible_utilise_police_systeme(environnement):
    chargeur, graphique, _, _ = environnement
    graphique.echec_police = True

    assert chargeur.charger_police("normale", 16) == (
        "police_systeme",
        16,
        False,
    )
    assert graphique.polices_systeme == [(16, False)]


def test_son_illisible_utilise_son_silencieux(environnement):
    chargeur, _, audio, _ = environnement
    audio.echec_son = True

    assert chargeur.charger_son("clic") == ("son_silencieux",)
    assert audio.sons_charges == []


def test_echec_du_fallback_police_est_converti(environnement):
    chargeur, graphique, _, _ = environnement
    graphique.echec_police = True

    def echec(_taille, gras=False):
        raise RuntimeError("police système indisponible")

    graphique.police_systeme = echec
    with pytest.raises(RessourceChargementError):
        chargeur.charger_police("normale", 18)


def test_echec_du_fallback_son_est_converti(environnement):
    chargeur, _, audio, racine = environnement
    (racine / "sounds/clic.wav").unlink()

    def echec():
        raise RuntimeError("son silencieux indisponible")

    audio.son_silencieux = echec
    with pytest.raises(RessourceChargementError):
        chargeur.charger_son("clic")


def test_chemin_symbolique_vers_exterieur_est_refuse(environnement, tmp_path):
    chargeur, graphique, _, racine = environnement
    fichier_externe = tmp_path / "secret.png"
    fichier_externe.write_bytes(b"hors racine")
    lien = racine / "images" / "externe.png"
    try:
        lien.symlink_to(fichier_externe)
    except (OSError, NotImplementedError):
        pytest.skip("Création de liens symboliques non autorisée sur cette machine")

    # Le thème est immuable ; model_copy permet de simuler une configuration
    # reçue d'une source non validée sans modifier le modèle original.
    theme = chargeur.theme.model_copy(
        update={"images": {**chargeur.theme.images, "externe": "images/externe.png"}}
    )
    chargeur.theme = theme

    with pytest.raises(RessourceChargementError):
        chargeur.charger_image("externe")

    assert graphique.images_chargees == []


def test_chargeur_ne_definit_pas_de_methode_de_fermeture(environnement):
    chargeur, _, _, _ = environnement

    # Le cycle de vie des adaptateurs appartient au gestionnaire central.
    assert not hasattr(chargeur, "fermer")


def test_nom_vide_est_refuse(environnement):
    chargeur, _, _, _ = environnement

    with pytest.raises(RessourceInconnueError):
        chargeur.charger_image("")

"""Tests de contrat de la façade GestionnaireRessources, sans backend graphique."""

from pathlib import Path

import pytest

from aiematour.resources.exceptions import GestionnaireFermeError
from aiematour.resources.manager import GestionnaireRessources


class FauxChargeur:
    def __init__(self):
        self.appels = []
        self.echec = False

    def _charger(self, categorie, *args):
        self.appels.append((categorie, *args))
        if self.echec:
            raise RuntimeError("échec simulé")
        return (categorie, *args)

    def charger_image(self, nom):
        return self._charger("image", nom)

    def charger_police(self, nom, taille):
        return self._charger("police", nom, taille)

    def charger_son(self, nom):
        return self._charger("son", nom)


class FauxAdaptateur:
    def __init__(self):
        self.arrets = 0
        self.fermetures = 0

    def arreter_tous(self):
        self.arrets += 1

    def fermer(self):
        self.fermetures += 1


def creer_gestionnaire():
    gestionnaire = object.__new__(GestionnaireRessources)
    gestionnaire.dossier = Path(".")
    gestionnaire.theme = None
    gestionnaire.adaptateur_graphique = FauxAdaptateur()
    gestionnaire.adaptateur_audio = FauxAdaptateur()
    gestionnaire.chargeur = FauxChargeur()
    gestionnaire.images = {}
    gestionnaire.polices = {}
    gestionnaire.sons = {}
    gestionnaire._ferme = False
    return gestionnaire


def test_cache_images_polices_et_sons():
    gestionnaire = creer_gestionnaire()
    image = gestionnaire.image("golem")
    assert gestionnaire.image("golem") is image
    police = gestionnaire.police("ui", 16)
    assert gestionnaire.police("ui", 16) is police
    son = gestionnaire.son("clic")
    assert gestionnaire.son("clic") is son
    assert len(gestionnaire.chargeur.appels) == 3


def test_prechargement_alimente_les_caches_et_accepte_un_nom_unique():
    gestionnaire = creer_gestionnaire()
    gestionnaire.precharger("images", ["golem", "mage"])
    gestionnaire.precharger("polices", "ui", taille_police=20)
    gestionnaire.precharger("sons", ["clic"])
    assert set(gestionnaire.images) == {"golem", "mage"}
    assert ("ui", 20) in gestionnaire.polices
    assert "clic" in gestionnaire.sons


@pytest.mark.parametrize("categorie", ["image", "audio", "textures"])
def test_prechargement_refuse_categorie_inconnue(categorie):
    with pytest.raises(ValueError, match="Catégorie"):
        creer_gestionnaire().precharger(categorie, [])


def test_echec_de_chargement_est_propage_et_n_est_pas_mis_en_cache():
    gestionnaire = creer_gestionnaire()
    gestionnaire.chargeur.echec = True
    with pytest.raises(RuntimeError, match="simulé"):
        gestionnaire.image("golem")
    assert "golem" not in gestionnaire.images


def test_fermeture_est_idempotente_vide_caches_et_ferme_adaptateurs():
    gestionnaire = creer_gestionnaire()
    gestionnaire.image("golem")
    gestionnaire.police("ui", 16)
    gestionnaire.son("clic")
    gestionnaire.fermer()
    gestionnaire.fermer()
    assert gestionnaire.est_ferme
    assert (
        not gestionnaire.images and not gestionnaire.polices and not gestionnaire.sons
    )
    assert gestionnaire.adaptateur_audio.arrets == 1
    assert gestionnaire.adaptateur_audio.fermetures == 1
    assert gestionnaire.adaptateur_graphique.fermetures == 1


def test_tout_acces_apres_fermeture_est_refuse():
    gestionnaire = creer_gestionnaire()
    gestionnaire.fermer()
    with pytest.raises(GestionnaireFermeError):
        gestionnaire.image("golem")
    with pytest.raises(GestionnaireFermeError):
        gestionnaire.police("ui", 16)
    with pytest.raises(GestionnaireFermeError):
        gestionnaire.son("clic")
    with pytest.raises(GestionnaireFermeError):
        gestionnaire.precharger("images", ["golem"])

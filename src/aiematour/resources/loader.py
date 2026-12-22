"""Chargement physique des ressources d'un thème.

La lecture et la validation du thème restent du ressort de
:mod:`theme_loader`. Ce module résout les références déclarées, vérifie
les fichiers et délègue la création des objets aux adaptateurs injectés.
Il ne possède aucun cache : cette responsabilité appartient au
``GestionnaireRessources``.

Les deux fonctions historiques ``charger_theme`` et
``verifier_chemin_ressource`` restent réexportées pour préserver les
anciens points d'entrée.
"""

from __future__ import annotations

import logging
from pathlib import Path

from aiematour.resources.adapters.protocol import (
    AdaptateurAudio,
    AdaptateurGraphique,
    SonRessource,
)
from aiematour.resources.exceptions import (
    RessourceChargementError,
    RessourceInconnueError,
    RessourceObligatoireError,
)
from aiematour.resources.theme import PERSONNAGES_OBLIGATOIRES, Theme
from aiematour.resources.theme_loader import (
    charger_theme,
    verifier_chemin_ressource,
)

log = logging.getLogger(__name__)


class ChargeurRessources:
    """Charge les images, polices et sons référencés par un thème.

    Args:
        dossier: Répertoire racine ``resources/`` du projet.
        theme: Thème déjà validé par ``charger_theme``.
        adaptateur_graphique: Adaptateur chargé de créer les images et
            polices propres au backend graphique actif.
        adaptateur_audio: Adaptateur indépendant du contexte graphique,
            chargé de créer les objets sonores.

    Le chargeur n'est pas propriétaire des adaptateurs et ne les ferme
    pas. Leur cycle de vie est géré par ``GestionnaireRessources``.
    """

    def __init__(
        self,
        dossier: Path,
        theme: Theme,
        adaptateur_graphique: AdaptateurGraphique,
        adaptateur_audio: AdaptateurAudio,
    ) -> None:
        self.dossier = Path(dossier).resolve()
        self.theme = theme
        self.adaptateur_graphique = adaptateur_graphique
        self.adaptateur_audio = adaptateur_audio

    def charger_image(self, nom: str) -> object:
        """Charge une image déclarée ou retourne son image de remplacement.

        Les six images de personnages sont obligatoires. Toute absence ou
        erreur de décodage les concernant est bloquante. Les autres images
        déclarées sont facultatives et utilisent l'image de remplacement.
        """
        chemin = self._chemin_declare("images", nom)
        obligatoire = nom in PERSONNAGES_OBLIGATOIRES

        try:
            if not chemin.is_file():
                raise FileNotFoundError(chemin)
            return self.adaptateur_graphique.charger_image(chemin)
        except Exception as erreur:
            if obligatoire:
                raise RessourceObligatoireError(
                    f"Image obligatoire indisponible : {nom} ({chemin})"
                ) from erreur
            log.warning(
                "Image facultative indisponible ; utilisation du remplacement : %s (%s)",
                nom,
                chemin,
                exc_info=True,
            )
            try:
                return self.adaptateur_graphique.image_remplacement(nom)
            except Exception as erreur_remplacement:
                raise RessourceChargementError(
                    f"Impossible de fournir une image de remplacement pour : {nom}"
                ) from erreur_remplacement

    def charger_police(self, nom: str, taille: int) -> object:
        """Charge une police ou utilise la police système si elle est facultative."""
        if isinstance(taille, bool) or not isinstance(taille, int) or taille <= 0:
            raise ValueError("La taille d'une police doit être un entier positif")
        try:
            chemin = self._chemin_declare("polices", nom)            
        except RessourceInconnueError:
            log.debug("Police facultative non déclarée : %s", nom)
            return self._police_systeme(nom, taille)

        try:
            if not chemin.is_file():
                raise FileNotFoundError(chemin)
            return self.adaptateur_graphique.charger_police(chemin, taille)
        except Exception:
            log.warning(
                "Police facultative indisponible ; utilisation de la police système : %s (%s)",
                nom,
                chemin,
                exc_info=True,
            )
            return self._police_systeme(nom, taille)

    def _police_systeme(self, nom: str, taille: int) -> object:
        try:
            return self.adaptateur_graphique.police_systeme(
                taille,
                gras=(nom == "titre"),
            )
        except Exception as erreur_remplacement:
            raise RessourceChargementError(
                f"Impossible de fournir une police système de remplacement : {nom}"
            ) from erreur_remplacement

    def charger_son(self, nom: str) -> SonRessource:
        """Charge un son déclaré ou retourne un objet sonore silencieux."""
        try:
            chemin = self._chemin_declare("sons", nom)
        except RessourceInconnueError:
            log.debug("Son facultatif non déclaré : %s", nom)
            return self._son_silencieux(nom)

        try:
            if not chemin.is_file():
                raise FileNotFoundError(chemin)
            return self.adaptateur_audio.charger_son(chemin)
        except Exception:
            log.warning(
                "Son facultatif indisponible ; utilisation du son silencieux : %s (%s)",
                nom,
                chemin,
                exc_info=True,
            )
            return self._son_silencieux(nom)

    def _son_silencieux(self, nom: str) -> SonRessource:
        try:
            return self.adaptateur_audio.son_silencieux()
        except Exception as erreur_remplacement:
            raise RessourceChargementError(
                f"Impossible de fournir un son silencieux : {nom}"
            ) from erreur_remplacement

    def _chemin_declare(self, categorie: str, nom: str) -> Path:
        """Retourne le chemin sécurisé d'une ressource déclarée."""
        if not isinstance(nom, str) or not nom:
            raise RessourceInconnueError(
                f"Nom de ressource invalide dans la catégorie {categorie!r}"
            )

        ressources = getattr(self.theme, categorie)
        try:
            chemin_relatif = ressources[nom]
        except KeyError as erreur:
            raise RessourceInconnueError(
                f"Ressource {categorie.removesuffix('s')} "
                f"non déclarée dans le thème : {nom}"
            ) from erreur

        try:
            return verifier_chemin_ressource(self.dossier, chemin_relatif)
        except (OSError, ValueError) as erreur:
            # Un chemin qui sort de la racine ou devient ambigu est une
            # violation de configuration, pas une ressource facultative.
            raise RessourceChargementError(
                f"Chemin invalide pour la ressource {nom!r} ({categorie})"
            ) from erreur


__all__ = [
    "ChargeurRessources",
    "charger_theme",
    "verifier_chemin_ressource",
]

"""Lecture TOML, validation et résolution sécurisée des ressources d'un thème."""

from __future__ import annotations

import logging
import re
import tomllib
from pathlib import Path

from aiematour.resources.theme import PERSONNAGES_OBLIGATOIRES, Theme

log = logging.getLogger(__name__)
_MOTIF_NOM_THEME = re.compile(r"[a-zA-Z0-9_-]+\Z", re.ASCII)


def _est_dans_racine(chemin: Path, racine: Path) -> bool:
    """Indique si un chemin déjà résolu reste dans la racine autorisée."""
    try:
        chemin.relative_to(racine)
    except ValueError:
        return False
    return True


def _resoudre_dans_racine(chemin: Path, racine: Path, description: str) -> Path:
    """Résout les liens symboliques et refuse toute sortie de la racine."""
    try:
        resolu = chemin.resolve()
    except (OSError, RuntimeError) as erreur:
        raise ValueError(f"Impossible de résoudre {description} : {chemin}") from erreur

    if not _est_dans_racine(resolu, racine):
        raise ValueError(f"Chemin de {description} interdit : {chemin}")
    return resolu


def charger_theme(dossier_ressources: Path, nom: str) -> Theme:
    """Charge un thème dont le TOML reste dans ``resources/themes``.

    Les chemins et les liens symboliques sont résolus avant toute lecture.
    Les liens internes sont permis ; toute cible située hors du répertoire
    autorisé est refusée. Les six images de personnages sont obligatoires ;
    les autres ressources absentes restent des avertissements.
    """
    if not isinstance(nom, str) or not _MOTIF_NOM_THEME.fullmatch(nom):
        raise ValueError(f"Nom de thème invalide : {nom}")

    racine = Path(dossier_ressources).resolve()
    chemin_dossier_themes = racine / "themes"
    if chemin_dossier_themes.is_symlink():
        raise ValueError(
            "Le répertoire resources/themes ne doit pas être un lien symbolique"
        )
    dossier_themes = _resoudre_dans_racine(
        chemin_dossier_themes, racine, "répertoire des thèmes"
    )
    if not dossier_themes.is_dir():
        raise FileNotFoundError(f"Répertoire des thèmes introuvable : {dossier_themes}")

    chemin_theme = _resoudre_dans_racine(
        dossier_themes / f"{nom}.toml", dossier_themes, "fichier TOML du thème"
    )
    if not chemin_theme.is_file():
        raise FileNotFoundError(f"Thème introuvable : {chemin_theme}")

    with chemin_theme.open("rb") as fichier:
        donnees = tomllib.load(fichier)

    theme = Theme.model_validate(donnees)

    for categorie in ("images", "polices", "sons"):
        chemins = getattr(theme, categorie)
        for nom_ressource, chemin_relatif in chemins.items():
            chemin_complet = verifier_chemin_ressource(racine, chemin_relatif)
            if not chemin_complet.is_file():
                if categorie == "images" and nom_ressource in PERSONNAGES_OBLIGATOIRES:
                    raise FileNotFoundError(
                        "Image obligatoire de personnage absente : "
                        f"{nom_ressource} ({chemin_complet})"
                    )
                log.warning(
                    "Ressource absente : %s (%s)",
                    nom_ressource,
                    chemin_complet,
                )

    log.info("Thème chargé : %s", theme.nom.valeur)
    return theme


def verifier_chemin_ressource(
    dossier_ressources: Path,
    chemin_relatif: str,
) -> Path:
    """Résout une ressource en interdisant les chemins ambigus ou externes.

    Les chemins sont des chemins POSIX relatifs, quel que soit le système
    d'exploitation. Les liens symboliques internes sont acceptés si leur cible
    résolue reste dans ``resources/``.
    """
    if not isinstance(chemin_relatif, str) or not chemin_relatif:
        raise ValueError("Chemin de ressource invalide : chemin vide ou non textuel")

    # Vérifier la chaîne originale : PurePath normalise notamment certains
    # segments '.' et masquerait donc une entrée explicitement interdite.
    segments = chemin_relatif.split("/")
    if (
        chemin_relatif.startswith("/")
        or "\\" in chemin_relatif
        or ":" in chemin_relatif
        or "\x00" in chemin_relatif
        or any(segment in {"", ".", ".."} for segment in segments)
    ):
        raise ValueError(f"Chemin de ressource invalide : {chemin_relatif}")

    racine = Path(dossier_ressources).resolve()
    return _resoudre_dans_racine(
        racine / chemin_relatif,
        racine,
        "ressource",
    )

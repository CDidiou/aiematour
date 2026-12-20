"""Chargement et persistance des configurations applicative et utilisateur."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from platformdirs import user_config_path

from aiematour.config.config_models import AppConfig, UserConfig

logger = logging.getLogger(__name__)


def get_application_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def get_user_config_dir() -> Path:
    """Retourne le répertoire de configuration propre à l'utilisateur."""
    return Path(user_config_path("AieMaTour", appauthor=False))


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fichier:
        donnees = yaml.safe_load(fichier) or {}
    if not isinstance(donnees, dict):
        raise TypeError(f"La configuration {path} doit contenir un objet YAML.")
    return donnees


def _config_dir(path: str | Path | None) -> Path:
    if path is None:
        return get_application_dir() / "config"
    p = Path(path).resolve()
    return p if p.is_dir() else p.parent


VARIABLE_TRICHE = "AIEMATOUR_CHEAT"
_VALEURS_VRAIES = {"1", "true", "yes", "on", "oui"}


def _appliquer_variable_triche(config: UserConfig) -> UserConfig:
    if os.getenv("CHEAT_KEY") is not None:
        logger.warning(
            "CHEAT_KEY est ignorée ; utilisez %s=1 pour le mode triche solo.",
            VARIABLE_TRICHE,
        )
    valeur = os.getenv(VARIABLE_TRICHE)
    if valeur is None:
        return config
    game = config.game.model_copy(
        update={"cheat": valeur.strip().lower() in _VALEURS_VRAIES}
    )
    return config.model_copy(update={"game": game})


def load_config(path: str | Path | None = None) -> AppConfig:
    """Charge uniquement ``config_app.yaml`` ; aucune écriture n'est effectuée."""
    app_root = get_application_dir()
    app_config_path = _config_dir(path) / "config_app.yaml"
    data = _load_yaml(app_config_path)
    data.setdefault("app", {})["root_dir"] = str(app_root)
    load_dotenv(app_root / ".env")
    return AppConfig.model_validate(data)


def load_user_config(path: str | Path | None = None) -> UserConfig:
    """Charge les préférences utilisateur sans créer de fichier ni de dossier.

    ``path`` permet de fournir un dossier de configuration de test. Sans
    argument, le fichier utilisateur est recherché dans le dossier système
    dédié ; le fichier livré dans ``config/`` sert de repli historique.
    """
    if path is None:
        user_path = get_user_config_dir() / "config_user.yaml"
        if (
            not user_path.exists()
        ):  # solution de repli si platformdirs n'a pas le fichier
            user_path = get_application_dir() / "config" / "config_user.yaml"
    else:
        p = Path(path).resolve()
        user_path = p / "config_user.yaml" if p.is_dir() else p
    config = UserConfig.model_validate(_load_yaml(user_path))
    return _appliquer_variable_triche(config)


def save_user_config(
    *,
    path: str | Path | None = None,
    theme: str | None = None,
    difficulty: str | None = None,
    server: str | None = None,
    pseudo: str | None = None,
    address: str | None = None,
    port: int | None = None,
    solo_address: str | None = None,
    solo_port: int | None = None,
) -> UserConfig:
    """Met à jour les seules préférences fournies et les enregistre atomiquement."""
    destination = (
        Path(path).resolve() / "config_user.yaml"
        if path is not None and Path(path).is_dir()
        else Path(path).resolve()
        if path is not None
        else get_user_config_dir() / "config_user.yaml"
    )
    # Préserver le fichier historique livré dans config/ lors de la première
    # sauvegarde dans le répertoire utilisateur. Cette reprise n'a lieu qu'à
    # l'occasion d'une écriture explicite, jamais pendant un chargement.
    source = destination
    if not source.exists() and path is None:
        source = get_application_dir() / "config" / "config_user.yaml"
    current = UserConfig.model_validate(_load_yaml(source))
    data = current.model_dump()
    if theme is not None:
        data["display"]["theme"] = theme
    if difficulty is not None:
        data["game"]["difficulty"] = difficulty
    if server is not None:
        data["network"]["server"] = server
    if pseudo is not None:
        data["pseudo"]["name"] = pseudo
    if address is not None:
        data["network"]["address"] = address
    if port is not None:
        data["network"]["port"] = port
    if solo_address is not None:
        data["network"]["solo_address"] = solo_address
    if solo_port is not None:
        data["network"]["solo_port"] = solo_port
    updated = UserConfig.model_validate(data)

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    try:
        temporary.write_text(
            yaml.safe_dump(
                updated.model_dump(mode="json"),
                allow_unicode=True,
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    return updated

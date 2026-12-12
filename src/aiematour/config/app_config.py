import logging
import os
import sys
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from aiematour.config.config_models import AppConfig

logger = logging.getLogger(__name__)


def get_application_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _deep_merge(base: dict, override: dict) -> dict:
    """Fusion récursive : override gagne."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _ensure_user_config(path: Path) -> None:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "display:\n  theme: classic\n",
            encoding="utf-8",
        )


VARIABLE_TRICHE = "AIEMATOUR_CHEAT"
_VALEURS_VRAIES = {"1", "true", "yes", "on", "oui"}


def _appliquer_variable_triche(data: dict[str, Any]) -> None:
    """Applique ``AIEMATOUR_CHEAT`` (prioritaire sur le YAML) à ``game.cheat``.

    L'ancienne variable ``CHEAT_KEY`` (clé secrète comparée dans le client)
    n'a plus d'effet : un secret embarqué dans un client est extractible.
    """
    if os.getenv("CHEAT_KEY") is not None:
        logger.warning(
            "CHEAT_KEY est ignorée ; utilisez %s=1 pour le mode triche solo.",
            VARIABLE_TRICHE,
        )
    valeur = os.getenv(VARIABLE_TRICHE)
    if valeur is not None:
        data.setdefault("game", {})["cheat"] = valeur.strip().lower() in _VALEURS_VRAIES


def load_config(path: str | Path | None = None) -> AppConfig:
    """
    Charge la configuration.

    - path=None  → config/config_app.yaml + config/config_user.yaml
                   dans le répertoire de l'application.
    - path=...   → on charge config_app.yaml et config_user.yaml
                   depuis le dossier fourni (ou le fichier fourni).
    """
    app_root = get_application_dir()

    if path is None:
        config_dir = app_root / "config"
    else:
        p = Path(path).resolve()
        # On accepte soit un dossier, soit un fichier config_app.yaml
        config_dir = p if p.is_dir() else p.parent

    app_config_path = config_dir / "config_app.yaml"
    user_config_path = config_dir / "config_user.yaml"

    _ensure_user_config(user_config_path)

    # Chargement + fusion
    data = _load_yaml(app_config_path)
    user_data = _load_yaml(user_config_path)
    data = _deep_merge(data, user_data)

    # .env toujours chargé depuis la racine de l'application
    load_dotenv(app_root / ".env")
    _appliquer_variable_triche(data)

    # Injection de base_dir (chemin absolu de l'application)
    # → utilisé pour résoudre resources, logs, etc.
    data.setdefault("app", {})
    data["app"]["root_dir"] = str(app_root)

    return AppConfig.model_validate(data)

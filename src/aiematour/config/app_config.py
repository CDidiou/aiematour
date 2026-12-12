from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import cast

import yaml
from dotenv import load_dotenv

from aiematour.commun.json_types import JSONObject
from aiematour.config.config_models import AppConfig


def get_application_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def _load_yaml(path: Path) -> JSONObject:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        donnees = yaml.safe_load(f)
    if donnees is None:
        return {}
    if not isinstance(donnees, dict) or not all(
        isinstance(cle, str) for cle in donnees
    ):
        raise ValueError(f"La configuration YAML doit contenir un objet : {path}")
    return cast(JSONObject, donnees)


def _deep_merge(base: JSONObject, override: JSONObject) -> JSONObject:
    """Fusion récursive : override gagne."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(
                cast(JSONObject, result[key]), cast(JSONObject, value)
            )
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
    data["cheat_keys"] = {"cheatkey": os.getenv("CHEAT_KEY")}

    # Injection de base_dir (chemin absolu de l'application)
    # → utilisé pour résoudre resources, logs, etc.
    app_settings = data.setdefault("app", {})
    if not isinstance(app_settings, dict):
        raise TypeError("La section 'app' de la configuration doit être un objet.")
    cast(JSONObject, app_settings)["root_dir"] = str(app_root)

    return AppConfig.model_validate(data)

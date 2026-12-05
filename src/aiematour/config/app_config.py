from pathlib import Path
from typing import Any
import os
import sys

import yaml
from dotenv import load_dotenv

from aiematour.config.config_models import AppConfig


def get_application_dir() -> Path:
    """Retourne le répertoire racine de l'application."""

    if getattr(sys, "frozen", False):
        # Exécutable PyInstaller : répertoire contenant le .exe
        return Path(sys.executable).resolve().parent

    # Développement : racine du projet
    return Path(__file__).resolve().parents[3]


def load_config(
    path: str | Path | None = None,
) -> AppConfig:

    base_dir = get_application_dir()

    if path is None:
        config_path = base_dir / "config" / "config_app.yaml"
    else:
        config_path = Path(path).resolve()

    with config_path.open(encoding="utf-8") as file:
        data: dict[str, Any] = yaml.safe_load(file) or {}

    load_dotenv(base_dir / ".env")

    data["cheat_keys"] = {"cheatkey": os.getenv("CHEAT_KEY")}

    # Le chemin absolu est injecté avant la validation Pydantic.
    data.setdefault("app", {})
    data["app"]["base_dir"] = str(base_dir)

    return AppConfig.model_validate(data)

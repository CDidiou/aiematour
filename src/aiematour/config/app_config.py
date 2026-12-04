import os
from pathlib import Path
from typing import Literal, Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Modèles Pydantic
# ---------------------------------------------------------------------------


class ConfigModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class AppSettings(ConfigModel):
    name: Literal["aiematour"]
    version: str
    base_dir: Path = Path(".")


class LoggingSettings(ConfigModel):
    enabled: bool = True
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    format: Literal["simple", "standard", "detailed"] = "standard"
    output: Literal["console", "file"] = "console"
    file: Path = Path("logs/app.log")


class CheatKeys(ConfigModel):
    cheatkey: str | None = Field(default=None, repr=False)


class Resources(ConfigModel):
    resource_dir: Path = Path("resources")


class AppConfig(ConfigModel):
    app: AppSettings
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    cheat_keys: CheatKeys = Field(default_factory=CheatKeys)
    resource: Resources = Field(default_factory=Resources)


# ---------------------------------------------------------------------------
# Chargement de la configuration
# ---------------------------------------------------------------------------

DEFAULT_CONFIG_PATH = Path("config/config_app.yaml")


def load_config(
    path: str | Path = DEFAULT_CONFIG_PATH,
) -> AppConfig:

    config_path = Path(path).resolve()

    # Lecture YAML
    with config_path.open(encoding="utf-8") as file:
        data: dict[str, Any] = yaml.safe_load(file) or {}

    # Variables d'environnement
    load_dotenv()
    data["cheat_keys"] = {"cheatkey": os.getenv("CHEAT_KEY")}

    # Résolution des chemins
    base_dir = Path(data.get("app", {}).get("base_dir", "."))
    if not base_dir.is_absolute():
        base_dir = (config_path.parent / base_dir).resolve()

    data.setdefault("app", {})["base_dir"] = base_dir

    # Validation et construction
    return AppConfig.model_validate(data)

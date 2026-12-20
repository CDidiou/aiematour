from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ConfigModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class AppSettings(ConfigModel):
    name: Literal["aiematour"]
    version: str
    root_dir: Path


class LoggingSettings(ConfigModel):
    enabled: bool = True
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    format: Literal["simple", "standard", "detailed"] = "standard"
    output: Literal["console", "file"] = "console"
    file: Path = Path("logs/app.log")


class Resources(ConfigModel):
    subdir: Path = Path("resources")


class WindowSettings(ConfigModel):
    mode: Literal["windowed", "fullscreen", "borderless"] = "windowed"
    width: int = Field(default=500, gt=0)
    height: int = Field(default=900, gt=0)
    resizable: bool = True


class DisplaySettings(ConfigModel):
    theme: str = "classic"
    window: WindowSettings = Field(default_factory=WindowSettings)


class GameSettings(ConfigModel):
    difficulty: Literal["decouverte", "facile", "normal", "difficile", "expert"] = (
        "normal"
    )
    # Demande de règles triche en solo ; le serveur doit explicitement l'autoriser.
    cheat: bool = False


class NetworkSettings(ConfigModel):
    # Seul le mode local est actuellement disponible.
    server: Literal["local"] = "local"
    address: str = "127.0.0.1"
    port: int = Field(default=8765, gt=0, le=65535)
    solo_address: str = "127.0.0.1"
    solo_port: int = Field(default=8766, gt=0, le=65535)


class PseudoSettings(ConfigModel):
    name: str = ""


class UserConfig(ConfigModel):
    pseudo: PseudoSettings = Field(default_factory=PseudoSettings)
    network: NetworkSettings = Field(default_factory=NetworkSettings)
    display: DisplaySettings = Field(default_factory=DisplaySettings)
    game: GameSettings = Field(default_factory=GameSettings)


class AppConfig(ConfigModel):
    app: AppSettings
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    resources: Resources = Field(default_factory=Resources)

    @model_validator(mode="after")
    def resolve_paths(self) -> Self:
        root_dir = self.app.root_dir

        if not root_dir.is_absolute():
            raise ValueError("app.root_dir doit être un chemin absolu.")

        root_dir = root_dir.resolve()

        def absolute_path(path: Path) -> Path:
            if not path.is_absolute():
                path = root_dir / path
            return path.resolve()

        object.__setattr__(
            self,
            "app",
            self.app.model_copy(update={"root_dir": root_dir}),
        )

        object.__setattr__(
            self,
            "resources",
            self.resources.model_copy(
                update={"subdir": absolute_path(self.resources.subdir)}
            ),
        )

        object.__setattr__(
            self,
            "logging",
            self.logging.model_copy(update={"file": absolute_path(self.logging.file)}),
        )

        return self

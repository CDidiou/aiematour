from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ConfigModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class AppSettings(ConfigModel):
    name: Literal["aiematour"]
    version: str
    base_dir: Path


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

    @model_validator(mode="after")
    def resolve_paths(self):
        base_dir = self.app.base_dir

        if not base_dir.is_absolute():
            raise ValueError("app.base_dir doit être un chemin absolu.")

        base_dir = base_dir.resolve()

        def absolute_path(path: Path) -> Path:
            if not path.is_absolute():
                path = base_dir / path
            return path.resolve()

        object.__setattr__(
            self,
            "app",
            self.app.model_copy(update={"base_dir": base_dir}),
        )

        object.__setattr__(
            self,
            "resource",
            self.resource.model_copy(
                update={"resource_dir": absolute_path(self.resource.resource_dir)}
            ),
        )

        object.__setattr__(
            self,
            "logging",
            self.logging.model_copy(update={"file": absolute_path(self.logging.file)}),
        )

        return self

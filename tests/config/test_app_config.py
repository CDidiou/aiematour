from pathlib import Path

import pytest
from pydantic import ValidationError

from aiematour.config.app_config import load_config
from aiematour.config.config_models import AppConfig, DisplaySettings


def test_configuration_application_chargee():
    config = load_config()

    assert config.resources.subdir == (config.app.root_dir / "resources").resolve()
    assert config.display.theme == "classic"
    assert config.display.window.mode == "windowed"
    assert config.display.window.width == 500
    assert config.display.window.height == 900
    assert config.display.window.resizable is True


def test_nom_theme_invalide_refuse():
    with pytest.raises(ValidationError):
        DisplaySettings(theme2="../theme")


def test_configuration_refuse_ancienne_cle_resource():
    with pytest.raises(ValidationError):
        AppConfig.model_validate(
            {
                "app": {
                    "name": "aiematour",
                    "version": "1.0.0",
                    "root_dir": Path.cwd(),
                },
                "resource": {"subdir": "resources"},
            }
        )

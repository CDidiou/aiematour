import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import ValidationError

from aiematour.config import app_config
from aiematour.config.app_config import load_config
from aiematour.config.config_models import AppConfig


@pytest.fixture(autouse=True)
def isoler_environnement(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(app_config, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv(app_config.VARIABLE_TRICHE, raising=False)
    monkeypatch.delenv("CHEAT_KEY", raising=False)
    yield


@pytest.fixture
def dossier_config(tmp_path: Path) -> Path:
    source = app_config.get_application_dir() / "config" / "config_app.yaml"
    shutil.copy(source, tmp_path / "config_app.yaml")
    return tmp_path


def test_configuration_application_chargee():
    config = load_config()
    assert config.resources.subdir == (config.app.root_dir / "resources").resolve()
    assert config.logging.level == "INFO"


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


def test_chargement_application_ne_cree_pas_de_fichier(dossier_config):
    load_config(dossier_config)
    assert sorted(p.name for p in dossier_config.iterdir()) == ["config_app.yaml"]

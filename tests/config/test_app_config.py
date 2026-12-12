import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import ValidationError

from aiematour.config import app_config
from aiematour.config.app_config import load_config
from aiematour.config.config_models import AppConfig, DisplaySettings


@pytest.fixture(autouse=True)
def isoler_environnement(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Le ``.env`` et les variables de triche locales ne doivent pas influencer les tests.

    ``load_config`` appelle ``load_dotenv`` : sans cette fixture, un ``.env``
    contenant ``AIEMATOUR_CHEAT=1`` réinjecte la variable après le ``delenv``
    d'un test et le fait échouer.
    """
    monkeypatch.setattr(app_config, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv(app_config.VARIABLE_TRICHE, raising=False)
    monkeypatch.delenv("CHEAT_KEY", raising=False)
    yield


@pytest.fixture
def dossier_config(tmp_path: Path) -> Path:
    """Dossier de configuration neutre : ``config_app.yaml`` réel, préférences vides.

    Évite de lire le ``config_user.yaml`` du développeur (par exemple
    ``game.cheat: true``).
    """
    source = app_config.get_application_dir() / "config" / "config_app.yaml"
    shutil.copy(source, tmp_path / "config_app.yaml")
    (tmp_path / "config_user.yaml").write_text("", encoding="utf-8")
    return tmp_path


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


def test_triche_desactivee_par_defaut(dossier_config):
    assert load_config(dossier_config).game.cheat is False


@pytest.mark.parametrize("valeur", ["1", "true", "TRUE", " yes ", "on"])
def test_variable_aiematour_cheat_active_la_triche(monkeypatch, dossier_config, valeur):
    monkeypatch.setenv("AIEMATOUR_CHEAT", valeur)

    assert load_config(dossier_config).game.cheat is True


@pytest.mark.parametrize("valeur", ["0", "false", "non", ""])
def test_variable_aiematour_cheat_valeur_fausse_desactive(
    monkeypatch, dossier_config, valeur
):
    monkeypatch.setenv("AIEMATOUR_CHEAT", valeur)

    assert load_config(dossier_config).game.cheat is False


def test_ancienne_cle_secrete_n_active_plus_rien(monkeypatch, caplog, dossier_config):
    monkeypatch.setenv("CHEAT_KEY", "Domi")

    config = load_config(dossier_config)

    assert config.game.cheat is False
    assert any("CHEAT_KEY" in m for m in caplog.messages)

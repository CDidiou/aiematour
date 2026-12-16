from pathlib import Path

import pytest
from pydantic import ValidationError

from aiematour.config import app_config
from aiematour.config.app_config import load_user_config, save_user_config
from aiematour.config.config_models import UserConfig


@pytest.fixture(autouse=True)
def isoler_environnement(monkeypatch):
    monkeypatch.setattr(app_config, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv(app_config.VARIABLE_TRICHE, raising=False)
    monkeypatch.delenv("CHEAT_KEY", raising=False)


def test_valeurs_par_defaut_neutres():
    config = UserConfig()
    assert config.pseudo.name == ""
    assert config.network.server == "local"
    assert config.network.address == "127.0.0.1"
    assert config.network.port == 8765
    assert config.display.window.mode == "windowed"
    assert config.display.window.resizable is True
    assert config.game.cheat is False


@pytest.mark.parametrize("donnees", [
    {"logging": {"level": "DEBUG"}},
    {"app": {"name": "aiematour"}},
    {"cle_inconnue": True},
])
def test_configuration_utilisateur_refuse_cles_non_autorisees(donnees):
    with pytest.raises(ValidationError):
        UserConfig.model_validate(donnees)


def test_fichier_livre_est_valide():
    chemin = app_config.get_application_dir() / "config" / "config_user.yaml"
    assert load_user_config(chemin).network.server == "local"


def test_chargement_sans_fichier_ne_cree_rien(tmp_path: Path):
    assert load_user_config(tmp_path).pseudo.name == ""
    assert list(tmp_path.iterdir()) == []


def test_sauvegarde_preserve_les_autres_preferences(tmp_path: Path):
    chemin = tmp_path / "config_user.yaml"
    chemin.write_text("pseudo:\n  name: Alice\n", encoding="utf-8")
    config = save_user_config(path=chemin, theme="classic", difficulty="expert")
    assert config.pseudo.name == "Alice"
    assert config.game.difficulty == "expert"
    assert load_user_config(chemin).display.theme == "classic"


def test_sauvegarde_cree_le_dossier_utilisateur(tmp_path: Path):
    dossier = tmp_path / "preferences"
    save_user_config(path=dossier / "config_user.yaml", server="local")
    assert (dossier / "config_user.yaml").is_file()


@pytest.mark.parametrize("valeur", ["1", "true", "TRUE", " yes ", "on"])
def test_variable_triche_active(monkeypatch, tmp_path, valeur):
    monkeypatch.setenv("AIEMATOUR_CHEAT", valeur)
    assert load_user_config(tmp_path).game.cheat is True


@pytest.mark.parametrize("valeur", ["0", "false", "non", ""])
def test_variable_triche_desactive(monkeypatch, tmp_path, valeur):
    monkeypatch.setenv("AIEMATOUR_CHEAT", valeur)
    assert load_user_config(tmp_path).game.cheat is False

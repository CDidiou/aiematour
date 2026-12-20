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
    assert config.network.solo_address == "127.0.0.1"
    assert config.network.solo_port == 8766
    assert config.display.window.mode == "windowed"
    assert config.display.window.resizable is True
    assert config.game.cheat is False


@pytest.mark.parametrize(
    "donnees",
    [
        {"logging": {"level": "DEBUG"}},
        {"app": {"name": "aiematour"}},
        {"cle_inconnue": True},
    ],
)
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


def test_load_user_config_priorise_le_fichier_platformdirs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Le fichier utilisateur est prioritaire sur le fichier distribué."""
    user_dir = tmp_path / "user"
    app_dir = tmp_path / "application"
    user_dir.mkdir()
    config_dir = app_dir / "config"
    config_dir.mkdir(parents=True)

    (user_dir / "config_user.yaml").write_text(
        "pseudo:\n  name: Alice\n",
        encoding="utf-8",
    )
    (config_dir / "config_user.yaml").write_text(
        "pseudo:\n  name: Bob\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(app_config, "get_user_config_dir", lambda: user_dir)
    monkeypatch.setattr(app_config, "get_application_dir", lambda: app_dir)

    config = load_user_config()

    assert config.pseudo.name == "Alice"


def test_load_user_config_utilise_le_fichier_livre_en_repli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Le fichier distribué est utilisé en l'absence de fichier utilisateur."""
    user_dir = tmp_path / "user"
    app_dir = tmp_path / "application"
    config_dir = app_dir / "config"
    config_dir.mkdir(parents=True)

    (config_dir / "config_user.yaml").write_text(
        "pseudo:\n  name: Historique\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(app_config, "get_user_config_dir", lambda: user_dir)
    monkeypatch.setattr(app_config, "get_application_dir", lambda: app_dir)

    config = load_user_config()

    assert config.pseudo.name == "Historique"
    assert not user_dir.exists()


def test_load_user_config_ne_cree_pas_le_repertoire_utilisateur(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Un chargement sans fichier ne crée aucun répertoire utilisateur."""
    user_dir = tmp_path / "user"
    app_dir = tmp_path / "application"

    monkeypatch.setattr(app_config, "get_user_config_dir", lambda: user_dir)
    monkeypatch.setattr(app_config, "get_application_dir", lambda: app_dir)

    config = load_user_config()

    assert config == UserConfig()
    assert not user_dir.exists()
    assert not app_dir.exists()


def test_save_user_config_migre_le_fichier_livre(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """La première sauvegarde reprend les préférences historiques."""
    user_dir = tmp_path / "user"
    app_dir = tmp_path / "application"
    config_dir = app_dir / "config"
    config_dir.mkdir(parents=True)

    fichier_livre = config_dir / "config_user.yaml"
    contenu_initial = (
        "pseudo:\n"
        "  name: Alice\n"
        "display:\n"
        "  theme: classic\n"
        "game:\n"
        "  difficulty: expert\n"
    )
    fichier_livre.write_text(contenu_initial, encoding="utf-8")

    monkeypatch.setattr(app_config, "get_user_config_dir", lambda: user_dir)
    monkeypatch.setattr(app_config, "get_application_dir", lambda: app_dir)

    config = save_user_config(theme="dark")

    fichier_utilisateur = user_dir / "config_user.yaml"

    assert fichier_utilisateur.is_file()
    assert config.pseudo.name == "Alice"
    assert config.game.difficulty == "expert"
    assert config.display.theme == "dark"
    assert fichier_livre.read_text(encoding="utf-8") == contenu_initial


def test_save_user_config_ecrit_uniquement_dans_platformdirs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """La sauvegarde utilise platformdirs, jamais le répertoire applicatif."""
    user_dir = tmp_path / "user"
    app_dir = tmp_path / "application"

    monkeypatch.setattr(app_config, "get_user_config_dir", lambda: user_dir)
    monkeypatch.setattr(app_config, "get_application_dir", lambda: app_dir)

    save_user_config(theme="dark", difficulty="expert")

    assert (user_dir / "config_user.yaml").is_file()
    assert not (app_dir / "config_user.yaml").exists()
    assert not (app_dir / "config" / "config_user.yaml").exists()


def test_save_user_config_est_atomique(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Un échec du remplacement préserve le fichier existant."""
    fichier = tmp_path / "config_user.yaml"
    contenu_initial = "pseudo:\n  name: Alice\n"
    fichier.write_text(contenu_initial, encoding="utf-8")

    def echec_remplacement(self: Path, target: Path) -> Path:
        raise OSError("Échec simulé du remplacement atomique.")

    monkeypatch.setattr(Path, "replace", echec_remplacement)

    with pytest.raises(OSError, match="Échec simulé"):
        save_user_config(path=fichier, theme="dark")

    assert fichier.read_text(encoding="utf-8") == contenu_initial
    assert not fichier.with_name("config_user.yaml.tmp").exists()


def test_load_user_config_apres_sauvegarde(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Les préférences enregistrées sont correctement relues."""
    user_dir = tmp_path / "user"
    app_dir = tmp_path / "application"

    monkeypatch.setattr(app_config, "get_user_config_dir", lambda: user_dir)
    monkeypatch.setattr(app_config, "get_application_dir", lambda: app_dir)

    sauvegardee = save_user_config(
        theme="dark",
        difficulty="expert",
        server="local",
    )

    rechargee = load_user_config()

    assert rechargee == sauvegardee
    assert rechargee.display.theme == "dark"
    assert rechargee.game.difficulty == "expert"
    assert rechargee.network.server == "local"


def test_save_user_config_memorise_pseudo_adresse_et_port_du_duel(tmp_path: Path):
    chemin = tmp_path / "config_user.yaml"

    config = save_user_config(
        path=chemin, pseudo="Alice", address="192.168.1.20", port=9000
    )

    assert (config.pseudo.name, config.network.address, config.network.port) == (
        "Alice",
        "192.168.1.20",
        9000,
    )
    relue = load_user_config(chemin)
    assert (relue.pseudo.name, relue.network.address, relue.network.port) == (
        "Alice",
        "192.168.1.20",
        9000,
    )
    assert relue.display.theme == config.display.theme  # le reste est préservé


def test_save_user_config_refuse_un_port_invalide(tmp_path: Path):
    with pytest.raises(ValidationError):
        save_user_config(path=tmp_path / "config_user.yaml", port=70000)


def test_sauvegarde_des_parametres_serveur_solo_sans_modifier_ceux_du_duel(tmp_path):
    chemin = tmp_path / "config_user.yaml"
    config = save_user_config(
        path=chemin, pseudo="Alice", solo_address="127.0.0.1", solo_port=9001
    )
    assert config.network.solo_address == "127.0.0.1"
    assert config.network.solo_port == 9001
    assert config.network.port == 8765

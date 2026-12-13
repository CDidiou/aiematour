import pytest

from aiematour.server.config_server import ConfigServeur, charger_config_serveur


def test_configuration_par_defaut():
    config = ConfigServeur()
    assert config.network.address == "0.0.0.0"
    assert config.network.port == 8765
    assert config.identity.name == "AieMaTour"
    assert config.features.min_client_protocol_version == 1
    assert config.features.max_sessions == 4
    assert config.features.max_messages_per_second == 20
    assert config.features.reconnect_delay_s == 60
    assert config.features.cheat_mode is False


def test_charge_configuration_hierarchique(tmp_path):
    fichier = tmp_path / "serveur.yaml"
    fichier.write_text(
        "network:\n  address: 192.168.1.132\n  port: 8765\n"
        "identity:\n  name: nickname_server\n"
        "features:\n  min_client_protocol_version: 1\n  max_sessions: 4\n"
        "  max_messages_per_second: 20\n  reconnect_delay_s: 60\n  cheat_mode: false\n",
        encoding="utf-8",
    )
    config = charger_config_serveur(fichier)
    assert config.network.address == "192.168.1.132"
    assert config.identity.name == "nickname_server"
    assert config.features.max_sessions == 4
    assert config.features.cheat_mode is False


def test_port_invalide_refuse():
    with pytest.raises(ValueError):
        ConfigServeur.model_validate({"network": {"port": 70000}})


def test_valeur_feature_invalide_refuse():
    with pytest.raises(ValueError):
        ConfigServeur.model_validate({"features": {"max_sessions": 0}})


def test_cle_inconnue_refuse():
    with pytest.raises(ValueError):
        ConfigServeur.model_validate({"host": "127.0.0.1"})


def test_fichier_absent_signale(tmp_path):
    with pytest.raises(FileNotFoundError):
        charger_config_serveur(tmp_path / "absent.yaml")

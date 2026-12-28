"""Tests du point d’entrée CLI sans ouvrir de socket réseau."""

import os
import importlib
import runpy
import sys
from pathlib import Path

import pytest

from aiematour.server import cli


def test_config_par_defaut_suit_la_convention_du_projet():
    assert cli.lire_arguments([]).config == Path("config/serveur.yaml")


def test_option_config_remplace_le_chemin_par_defaut():
    assert cli.lire_arguments(["--config", "autre.yaml"]).config == Path("autre.yaml")


def test_aide_quitte_avec_le_code_zero(capsys):
    with pytest.raises(SystemExit) as sortie:
        cli.main(["--help"])

    assert sortie.value.code == 0
    assert "aiematour-serveur" in capsys.readouterr().out


def test_main_demarre_le_service_et_se_termine_si_le_service_s_arrete(monkeypatch):
    appels = []

    async def servir_simule(config_path):
        appels.append(config_path)

    monkeypatch.setattr(cli, "servir", servir_simule)

    assert cli.main(["--config", "test.yaml"]) == 0
    assert appels == [Path("test.yaml")]


def test_main_retourne_un_code_non_nul_si_la_configuration_est_invalide(
    monkeypatch, caplog
):
    async def servir_simule(_config_path):
        raise ValueError("configuration invalide")

    monkeypatch.setattr(cli, "servir", servir_simule)

    assert cli.main([]) == cli.CODE_SORTIE_CONFIGURATION
    assert "configuration invalide" in caplog.text


def test_le_script_declare_dans_pyproject_est_importable():
    # `aiematour-serveur = "aiematour.server.__main__:main"`
    module = importlib.import_module("aiematour.server.__main__")

    assert module.main is cli.main


def test_python_dash_m_propage_le_code_de_main(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["aiematour.server"])
    monkeypatch.delitem(sys.modules, "aiematour.server.__main__", raising=False)

    async def servir_simule(_config_path):
        return None

    monkeypatch.setattr(cli, "servir", servir_simule)

    with pytest.raises(SystemExit) as sortie:
        runpy.run_module("aiematour.server", run_name="__main__")

    assert sortie.value.code == 0


def test_host_et_port_sont_lus_en_options():
    args = cli.lire_arguments(["--host", "127.0.0.1", "--port", "9000"])

    assert (args.host, args.port) == ("127.0.0.1", 9000)
    assert cli.lire_arguments([]).host is None


def test_main_transmet_les_surcharges_au_service(monkeypatch):
    appels = []

    async def servir_simule(config_path, **surcharges):
        appels.append((config_path, surcharges))

    monkeypatch.setattr(cli, "servir", servir_simule)

    assert cli.main(["--port", "9000"]) == 0
    assert appels == [(Path("config/serveur.yaml"), {"port": 9000})]


def test_les_surcharges_remplacent_la_configuration(tmp_path):
    fichier = tmp_path / "s.yaml"
    fichier.write_text(
        "network:\n  address: 0.0.0.0\n  port: 8765\nidentity:\n  name: Salle\n"
    )

    config = cli._config_effective(fichier, "127.0.0.1", 9000)

    assert (config.network.address, config.network.port) == ("127.0.0.1", 9000)
    assert config.identity.name == "Salle"


def test_sans_surcharge_la_configuration_est_inchangee(tmp_path):
    fichier = tmp_path / "s.yaml"
    fichier.write_text("network:\n  port: 9999\n")

    assert cli._config_effective(fichier, None, None).network.port == 9999


def test_le_code_acces_est_lu_depuis_lenvironnement(tmp_path, monkeypatch):
    fichier = tmp_path / "s.yaml"
    fichier.write_text("security:\n  lan_without_code: true\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AIEMATOUR_ACCESS_CODE", "code-secret-test")

    config = cli._config_effective(fichier, None, None)

    assert config.security.access_code == "code-secret-test"


def test_le_code_acces_absent_reste_non_configure(tmp_path, monkeypatch):
    fichier = tmp_path / "s.yaml"
    fichier.write_text("security:\n  lan_without_code: true\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AIEMATOUR_ACCESS_CODE", raising=False)

    config = cli._config_effective(fichier, None, None)

    assert config.security.access_code is None


def test_le_code_acces_est_charge_depuis_le_fichier_env(tmp_path, monkeypatch):
    fichier = tmp_path / "s.yaml"
    fichier.write_text("security:\n  lan_without_code: true\n", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "AIEMATOUR_ACCESS_CODE=code-secret-fichier\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    # setenv puis delenv : monkeypatch retirera aussi la variable que .env ajoute.
    monkeypatch.setenv("AIEMATOUR_ACCESS_CODE", "")
    monkeypatch.delenv("AIEMATOUR_ACCESS_CODE")

    config = cli._config_effective(fichier, None, None)

    assert config.security.access_code == "code-secret-fichier"


def test_un_code_d_acces_dans_le_yaml_est_refuse(tmp_path):
    fichier = tmp_path / "s.yaml"
    fichier.write_text(
        "security:\n  access_code: code-secret-yaml\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="AIEMATOUR_ACCESS_CODE") as erreur:
        cli._config_effective(fichier, None, None)

    assert "code-secret-yaml" not in str(erreur.value)


def test_un_port_invalide_est_une_erreur_de_configuration(tmp_path):
    fichier = tmp_path / "s.yaml"
    fichier.write_text("identity:\n  name: X\n")

    with pytest.raises(ValueError):
        cli._config_effective(fichier, None, 70000)


def test_le_fichier_par_defaut_absent_donne_les_valeurs_par_defaut(
    monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)

    assert cli._config_effective(cli.CONFIG_PAR_DEFAUT, None, 9000).network.port == 9000


def test_un_fichier_explicite_absent_reste_une_erreur(tmp_path):
    with pytest.raises(FileNotFoundError):
        cli._config_effective(tmp_path / "absent.yaml", None, None)

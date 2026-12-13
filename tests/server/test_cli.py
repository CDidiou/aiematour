"""Tests du point d’entrée CLI sans ouvrir de socket réseau."""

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


def test_main_retourne_un_code_non_nul_si_la_configuration_est_invalide(monkeypatch, caplog):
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

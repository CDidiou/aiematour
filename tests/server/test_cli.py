"""Point d'entrée du serveur : `aiematour-serveur` et `python -m aiematour.server`."""

import importlib
import runpy
import sys
from pathlib import Path

import pytest

from aiematour.server import cli


def test_config_par_defaut_suit_la_convention_du_projet():
    assert cli.lire_arguments([]).config == Path("config/config_server.yaml")


def test_option_config_remplace_le_chemin_par_defaut():
    assert cli.lire_arguments(["--config", "autre.yaml"]).config == Path("autre.yaml")


def test_aide_quitte_avec_le_code_zero(capsys):
    with pytest.raises(SystemExit) as sortie:
        cli.main(["--help"])

    assert sortie.value.code == 0
    assert "aiematour-serveur" in capsys.readouterr().out


def test_serveur_non_implemente_renvoie_un_code_non_nul_sans_trace(caplog):
    code = cli.main([])

    assert code == cli.CODE_SORTIE_NON_IMPLEMENTE
    assert code != 0
    assert caplog.messages, "l'erreur doit être journalisée, pas affichée en trace"


def test_le_script_declare_dans_pyproject_est_importable():
    # `aiematour-serveur = "aiematour.server.__main__:main"`
    module = importlib.import_module("aiematour.server.__main__")

    assert module.main is cli.main


def test_python_dash_m_quitte_avec_le_code_de_main(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["aiematour.server"])
    monkeypatch.delitem(sys.modules, "aiematour.server.__main__", raising=False)

    with pytest.raises(SystemExit) as sortie:
        runpy.run_module("aiematour.server", run_name="__main__")

    assert sortie.value.code == cli.CODE_SORTIE_NON_IMPLEMENTE

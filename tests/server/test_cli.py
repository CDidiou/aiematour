"""Tests du point d'entrée en ligne de commande du serveur."""

import importlib
from pathlib import Path

import pytest

from aiematour.server import cli


def test_module_main_expose_la_fonction_declaree_dans_pyproject():
    """`aiematour-serveur = "aiematour.server.__main__:main"` doit se résoudre."""
    module = importlib.import_module("aiematour.server.__main__")

    assert module.main is cli.main


def test_configuration_par_defaut():
    assert cli.lire_arguments([]).config == Path("config/serveur.yaml")


def test_configuration_personnalisee():
    assert cli.lire_arguments(["--config", "autre.yaml"]).config == Path("autre.yaml")


def test_demarrage_non_implemente_est_explicite():
    """Tant que l'étape 4 n'est pas faite, le serveur le dit clairement."""
    with pytest.raises(NotImplementedError):
        cli.main([])

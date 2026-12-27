"""Réglage du journal du serveur (section ``logging``)."""

import logging
from pathlib import Path

import pytest

from aiematour.server.config_server import ConfigurationJournal, charger_config_serveur
from aiematour.server.logging_setup import configurer_journal


@pytest.fixture(autouse=True)
def journal_restaure():
    niveau = logging.getLogger().level
    yield
    configurer_journal(ConfigurationJournal())
    logging.getLogger().setLevel(niveau)


def test_le_journal_peut_aller_dans_un_fichier(tmp_path):
    fichier = tmp_path / "logs" / "serveur.log"
    configurer_journal(ConfigurationJournal(output="file", file=str(fichier)))

    logging.getLogger("essai").info("bonjour")

    assert "INFO - essai - bonjour" in fichier.read_text(encoding="utf-8")


def test_le_niveau_est_respecte(tmp_path):
    fichier = tmp_path / "s.log"
    configurer_journal(
        ConfigurationJournal(level="WARNING", output="file", file=str(fichier))
    )

    logging.getLogger("essai").info("ignoré")
    logging.getLogger("essai").warning("gardé")

    contenu = fichier.read_text(encoding="utf-8")
    assert "gardé" in contenu and "ignoré" not in contenu


def test_le_journal_peut_etre_desactive(tmp_path):
    fichier = tmp_path / "s.log"
    configurer_journal(
        ConfigurationJournal(enabled=False, output="file", file=str(fichier))
    )

    logging.getLogger("essai").critical("rien")

    assert not fichier.exists()


def test_un_fichier_inutilisable_est_une_erreur_de_configuration(tmp_path):
    with pytest.raises(ValueError, match="journal"):
        configurer_journal(ConfigurationJournal(output="file", file=str(tmp_path)))


def test_la_section_logging_est_lue_du_yaml(tmp_path):
    fichier = tmp_path / "s.yaml"
    fichier.write_text("logging:\n  level: DEBUG\n  output: file\n", encoding="utf-8")

    journal = charger_config_serveur(fichier).logging

    assert (journal.level, journal.output) == ("DEBUG", "file")


def test_le_fichier_livre_est_valide():
    config = charger_config_serveur(Path("config/serveur.yaml"))

    assert config.logging == ConfigurationJournal()

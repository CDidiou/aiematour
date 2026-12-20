"""Aiguillage du processus de jeu : solo ou duel selon les arguments."""

import pytest

pytest.importorskip("pygame")

from aiematour.client import __main__ as cli


@pytest.fixture
def appels(monkeypatch):
    journal = []
    monkeypatch.setattr(
        "aiematour.client.game.main", lambda **kw: journal.append(("solo", kw))
    )
    monkeypatch.setattr(
        "aiematour.client.duel_app.main_duel",
        lambda mode, pseudo, **kw: journal.append((mode, pseudo, kw)),
    )
    return journal


def test_sans_mode_le_jeu_reste_solo(appels):
    cli.main(["--aiematour-jeu", "--difficulty", "facile"])

    assert appels == [("solo", {"difficulte": "facile"})]


def test_heberger_transmet_pseudo_et_port(appels):
    cli.main(
        ["--aiematour-jeu", "--mode", "heberger", "--pseudo", "Alice", "--port", "0"]
    )

    assert appels == [
        ("heberger", "Alice", {"hote": None, "port": 0, "difficulte": "normal"})
    ]


def test_rejoindre_transmet_l_adresse(appels):
    cli.main(
        ["--aiematour-jeu", "--mode", "rejoindre", "--pseudo", "Bob",
         "--hote", "192.168.1.20", "--port", "8765"]
    )  # fmt: skip

    assert appels == [
        (
            "rejoindre",
            "Bob",
            {"hote": "192.168.1.20", "port": 8765, "difficulte": "normal"},
        )
    ]


def test_rejoindre_sans_hote_est_refuse(appels):
    with pytest.raises(SystemExit):
        cli.main(["--aiematour-jeu", "--mode", "rejoindre"])

    assert appels == []


def test_pseudo_par_defaut(appels):
    cli.main(["--aiematour-jeu", "--mode", "heberger"])

    assert appels[0][1] == "Hôte"

"""Saisies du duel : validation lisible et arguments du processus de jeu."""

import pytest

from aiematour.client.parametres_duel import (
    ParametresInvalides,
    arguments_duel,
    lire_adresse,
    valider_port,
    valider_pseudo,
)


def test_le_pseudo_est_nettoye_et_borne():
    assert valider_pseudo("  Alice ") == "Alice"
    assert valider_pseudo("é" * 32) == "é" * 32
    for mauvais in ("", "   ", "x" * 33, "a\x00b", "a\tb"):
        with pytest.raises(ParametresInvalides, match="pseudo"):
            valider_pseudo(mauvais)


def test_le_port_est_un_entier_de_1_a_65535():
    assert valider_port(" 8765 ") == 8765
    assert valider_port("65535") == 65535
    for mauvais in ("", "abc", "-1", "1.5", "0", "65536"):
        with pytest.raises(ParametresInvalides, match="port"):
            valider_port(mauvais)


def test_zero_n_est_un_port_que_pour_l_hebergement():
    assert valider_port("0", automatique_autorise=True) == 0
    with pytest.raises(ParametresInvalides):
        valider_port("0")


@pytest.mark.parametrize(
    ("hote", "port", "attendu"),
    [
        ("192.168.1.20", "8765", ("192.168.1.20", 8765)),
        ("  pc-de-bob ", "9000", ("pc-de-bob", 9000)),
        ("mon.pc.local", "8765", ("mon.pc.local", 8765)),
        ("192.168.1.20:9100", "8765", ("192.168.1.20", 9100)),  # port collé à l'adresse
        ("ws://192.168.1.20:9100/", "1", ("192.168.1.20", 9100)),
        ("WS://Hote", "7", ("Hote", 7)),
    ],
)
def test_adresse_saisie_ou_collee(hote, port, attendu):
    assert lire_adresse(hote, port) == attendu


@pytest.mark.parametrize(
    ("hote", "port", "message"),
    [
        ("", "8765", "adresse de l'ordinateur"),
        ("   ", "8765", "adresse de l'ordinateur"),
        ("a b", "8765", "invalide"),
        ("-x", "8765", "invalide"),
        ("x;rm", "8765", "invalide"),
        ("::1", "8765", "IPv6"),
        ("192.168.1.20", "zéro", "port"),
        ("192.168.1.20:99999", "8765", "port"),
    ],
)
def test_adresse_refusee_avec_un_message(hote, port, message):
    with pytest.raises(ParametresInvalides, match=message):
        lire_adresse(hote, port)


def test_arguments_pour_heberger_avec_ou_sans_port():
    assert arguments_duel("heberger", "Alice", port=9000) == [
        "--mode", "heberger", "--pseudo", "Alice", "--port", "9000",
    ]  # fmt: skip
    assert arguments_duel("heberger", "Alice") == [
        "--mode", "heberger", "--pseudo", "Alice",
    ]  # fmt: skip


def test_arguments_pour_rejoindre_exigent_adresse_et_port():
    assert arguments_duel("rejoindre", "Bob", hote="192.168.1.20", port=8765) == [
        "--mode", "rejoindre", "--pseudo", "Bob", "--hote", "192.168.1.20", "--port", "8765",
    ]  # fmt: skip
    with pytest.raises(ValueError):
        arguments_duel("rejoindre", "Bob", port=8765)


def test_valider_saisie_hote_accepte_le_port_automatique():
    from aiematour.client.parametres_duel import valider_saisie

    saisie = valider_saisie("heberger", " Alice ", "", "0")

    assert (saisie.pseudo, saisie.hote, saisie.port) == ("Alice", None, 0)


def test_valider_saisie_invite_lit_l_adresse_et_refuse_le_port_zero():
    import pytest

    from aiematour.client.parametres_duel import ParametresInvalides, valider_saisie

    saisie = valider_saisie("rejoindre", "Bob", "192.168.1.20:9000", "8765")
    assert (saisie.hote, saisie.port) == ("192.168.1.20", 9000)
    with pytest.raises(ParametresInvalides):
        valider_saisie("rejoindre", "Bob", "192.168.1.20", "0")
    with pytest.raises(ParametresInvalides):
        valider_saisie("rejoindre", "", "192.168.1.20", "8765")


def test_commande_jeu_ajoute_les_arguments_apres_le_marqueur():
    from aiematour.client.parametres_duel import arguments_duel, commande_jeu

    commande = commande_jeu(arguments_duel("rejoindre", "Bob", hote="h", port=1))

    assert commande[-8:] == [
        "--mode",
        "rejoindre",
        "--pseudo",
        "Bob",
        "--hote",
        "h",
        "--port",
        "1",
    ]
    assert "--aiematour-jeu" in commande


def test_arguments_pour_solo_exigent_adresse_et_port():
    from aiematour.client.parametres_duel import MODE_SOLO, valider_saisie

    assert arguments_duel(MODE_SOLO, "Alice", hote="127.0.0.1", port=8766) == [
        "--mode",
        "solo",
        "--pseudo",
        "Alice",
        "--hote",
        "127.0.0.1",
        "--port",
        "8766",
    ]
    saisie = valider_saisie(MODE_SOLO, "Alice", "127.0.0.1", "8766")
    assert (saisie.mode, saisie.hote, saisie.port) == (MODE_SOLO, "127.0.0.1", 8766)

"""Saisies du duel : validation lisible."""

import pytest

from aiematour.client.parametres_duel import (
    ParametresInvalides,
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
        ("", "8765", "adresse du serveur"),
        ("   ", "8765", "adresse du serveur"),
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


def test_valider_saisie_creer_lit_l_adresse_et_refuse_le_port_zero():
    from aiematour.client.parametres_duel import MODE_CREER, valider_saisie

    saisie = valider_saisie(MODE_CREER, " Bob ", "192.168.1.20:9000", "8765")
    assert (saisie.mode, saisie.pseudo) == (MODE_CREER, "Bob")
    assert (saisie.hote, saisie.port, saisie.salon) == ("192.168.1.20", 9000, None)
    with pytest.raises(ParametresInvalides):
        valider_saisie(MODE_CREER, "Bob", "192.168.1.20", "0")
    with pytest.raises(ParametresInvalides):
        valider_saisie(MODE_CREER, "", "192.168.1.20", "8765")
    with pytest.raises(ParametresInvalides):
        valider_saisie(MODE_CREER, "Bob", "", "8765")


def test_le_code_du_salon_est_normalise_et_facultatif():
    from aiematour.client.parametres_duel import (
        MODE_REJOINDRE,
        valider_saisie,
        valider_salon,
    )

    assert valider_salon("") is None and valider_salon("   ") is None
    assert valider_salon(" k7m2p ") == "K7M2P"
    for mauvais in ("AB CD", "A!B", "é" * 3, "x" * 65):
        with pytest.raises(ParametresInvalides, match="code"):
            valider_salon(mauvais)

    saisie = valider_saisie(MODE_REJOINDRE, "Bob", "10.0.0.2", "8765", "k7m2p")
    assert saisie.salon == "K7M2P"
    assert valider_saisie(MODE_REJOINDRE, "Bob", "10.0.0.2", "8765").salon is None


def test_le_code_n_est_lu_que_pour_rejoindre():
    from aiematour.client.parametres_duel import MODE_CREER, valider_saisie

    assert valider_saisie(MODE_CREER, "Bob", "10.0.0.2", "8765", "K7M2P").salon is None


def test_valider_saisie_solo_exige_adresse_et_port():
    from aiematour.client.parametres_duel import MODE_SOLO, valider_saisie

    saisie = valider_saisie(MODE_SOLO, "Alice", "127.0.0.1", "8766")
    assert (saisie.mode, saisie.hote, saisie.port) == (MODE_SOLO, "127.0.0.1", 8766)
    with pytest.raises(ParametresInvalides):
        valider_saisie(MODE_SOLO, "Alice", "", "8766")

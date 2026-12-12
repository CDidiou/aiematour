import json

import pytest

from aiematour.commun.protocole import (
    TAILLE_MAX_MESSAGE,
    ErreurProtocole,
    decoder_message,
    encoder_message,
)

PING = {
    "version_protocole": "1.0",
    "type": "ping",
    "payload": {"horodatage_client": 1.5},
}


def test_decoder_ping_client():
    assert decoder_message(json.dumps(PING), direction="client") == PING


def test_direction_obligatoire():
    with pytest.raises(TypeError):
        decoder_message(json.dumps(PING))  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        encoder_message(PING)  # type: ignore[call-arg]


def test_direction_invalide():
    with pytest.raises(ValueError):
        decoder_message(json.dumps(PING), direction="autre")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "texte",
    ['{"type":"bonjour"}', '{"type":"ping","payload":{}}', "[]", "{", "NaN"],
)
def test_historique_et_invalides_refuses(texte):
    with pytest.raises(ErreurProtocole):
        decoder_message(texte, direction="client")


def test_constantes_non_standard_refusees():
    texte = json.dumps(PING).replace("1.5", "NaN")
    with pytest.raises(ErreurProtocole):
        decoder_message(texte, direction="client")


def test_seq_interdit_cote_client_et_obligatoire_cote_serveur():
    with pytest.raises(ErreurProtocole):
        decoder_message(json.dumps({**PING, "seq": 1}), direction="client")
    with pytest.raises(ErreurProtocole):
        encoder_message({**PING, "type": "pong"}, direction="serveur")
    texte = encoder_message({**PING, "type": "pong", "seq": 1}, direction="serveur")
    assert json.loads(texte)["seq"] == 1


def test_type_interdit_dans_ce_sens():
    with pytest.raises(ErreurProtocole):
        decoder_message(
            json.dumps({**PING, "type": "pong", "seq": 1}), direction="client"
        )


def test_taille_en_octets_utf8():
    gros = {"version_protocole": "1.0", "type": "x", "payload": {}}
    with pytest.raises(ErreurProtocole, match="limite"):
        decoder_message("é" * (TAILLE_MAX_MESSAGE // 2 + 1), direction="client")
    assert gros

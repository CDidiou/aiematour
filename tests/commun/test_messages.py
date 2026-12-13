"""Tests de contrat des modèles de messages V1.0."""

import pytest

from aiematour.commun.messages import (
    Action,
    ActionResult,
    Connexion,
    CreerSalon,
    Hello,
    MessageInvalide,
    Ping,
    valider_message,
)


def enveloppe(type_message: str, payload: dict, **contexte) -> dict:
    return {
        "version_protocole": "1.0",
        "type": type_message,
        "payload": payload,
        **contexte,
    }


def test_hello_client_valide():
    message = enveloppe("hello", {"version_client": "1.0"})
    assert isinstance(valider_message(message, direction="client"), Hello)


def test_ping_accepte_entier_ou_flottant_fini():
    for horodatage in (0, 1.25, -2.0):
        message = enveloppe("ping", {"horodatage_client": horodatage})
        assert isinstance(valider_message(message, direction="client"), Ping)


@pytest.mark.parametrize("payload", [{}, {"pseudo": "Joueur", "extra": 1}, {"pseudo": " "}])
def test_connexion_refuse_payload_incomplet_ou_inconnu(payload):
    with pytest.raises(MessageInvalide):
        valider_message(enveloppe("connexion", payload), direction="client")


def test_connexion_accepte_jeton_de_reprise_optionnel():
    message = enveloppe("connexion", {"pseudo": "Joueur", "jeton_reprise": "opaque"})
    assert isinstance(valider_message(message, direction="client"), Connexion)


@pytest.mark.parametrize("capacite", [0, 17, True, 2.0])
def test_capacite_salon_est_un_entier_strict_borne(capacite):
    message = enveloppe("creer_salon", {"mode": "normal", "capacite_max": capacite})
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")


def test_capacite_salon_par_defaut_vaut_deux():
    modele = valider_message(
        enveloppe("creer_salon", {"mode": "normal"}), direction="client"
    )
    assert isinstance(modele, CreerSalon)
    assert modele.payload.capacite_max == 2


def test_action_exige_partie_id_et_payload_discrimine():
    base = enveloppe(
        "action",
        {
            "action_id": "a-1",
            "action_type": "poser_personnage",
            "personnage": "Golem",
            "x": 100,
            "y": 450,
        },
    )
    with pytest.raises(MessageInvalide):
        valider_message(base, direction="client")
    base["partie_id"] = "p-1"
    assert isinstance(valider_message(base, direction="client"), Action)


def test_action_result_serveur_exige_seq_et_statut_connu():
    message = enveloppe(
        "action_result", {"action_id": "a-1", "status": "accepted"},
        partie_id="p-1", seq=1,
    )
    assert isinstance(valider_message(message, direction="serveur"), ActionResult)
    message["payload"]["status"] = "maybe"
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="serveur")


def test_champs_inconnus_interdits_a_tous_les_niveaux():
    message = enveloppe("ping", {"horodatage_client": 1.0, "surprise": True})
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")
    message = enveloppe("ping", {"horodatage_client": 1.0}, champ_racine="non")
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")


def test_version_protocole_et_sequence_client_strictes():
    message = enveloppe("ping", {"horodatage_client": 1.0})
    message["version_protocole"] = "2.0"
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")
    message["version_protocole"] = "1.0"
    message["seq"] = None
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")

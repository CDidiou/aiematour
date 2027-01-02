"""Tests de contrat des modèles de messages V1.0."""

import pytest

from aiematour.common.messages import (
    Action,
    ActionResult,
    Connexion,
    CreerSalon,
    DebutPartie,
    Hello,
    MessageInvalide,
    Ping,
    valider_message,
)


def enveloppe(type_message: str, payload: dict, **contexte) -> dict:
    return {
        "version_protocole": "2.0",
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


@pytest.mark.parametrize(
    "payload",
    [{}, {"pseudo": "Joueur"}, {"ticket": "x", "jeton_reprise": "y"}, {"ticket": ""}],
)
def test_connexion_refuse_payload_incomplet_ou_inconnu(payload):
    with pytest.raises(MessageInvalide):
        valider_message(enveloppe("connexion", payload), direction="client")


def test_connexion_accepte_jeton_de_reprise_optionnel():
    message = enveloppe("connexion", {"jeton_reprise": "opaque"})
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
        "action_result",
        {"action_id": "a-1", "status": "accepted"},
        partie_id="p-1",
        seq=1,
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
    message["version_protocole"] = "1.0"
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")
    message["version_protocole"] = "2.0"
    message["seq"] = None
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")


# ----------------------------------------------------------------------
# debut_partie : données statiques de la partie (catalogue, portée des tours)
# ----------------------------------------------------------------------


def entree(**champs):
    return {
        "nom": "Ninja", "cout": 3, "pv": 160, "attaque": 40, "vitesse": 90,
        "portee": 30, "fort_contre": "Archer", "faible_contre": "Golem",
        "vole": False,
    } | champs  # fmt: skip


def debut_partie(**payload):
    base = {
        "salon_id": "s1", "camp": "A", "catalogue": [entree()],
        "portee_tour": 130, "graine": 1, "difficulte": "normal",
    } | payload  # fmt: skip
    return enveloppe("debut_partie", base, partie_id="p1", seq=1)


def test_debut_partie_valide_porte_le_catalogue_et_la_portee_des_tours():
    message = valider_message(debut_partie(), direction="serveur")

    assert isinstance(message, DebutPartie)
    assert message.payload.portee_tour == 130
    assert message.payload.catalogue[0].cout == 3


@pytest.mark.parametrize("cout", [0, 2, 2.4, 4.5])
def test_le_cout_d_un_personnage_peut_etre_fractionnaire(cout):
    message = valider_message(
        debut_partie(catalogue=[entree(cout=cout)]), direction="serveur"
    )

    assert message.payload.catalogue[0].cout == cout


@pytest.mark.parametrize(
    "cout", [-1, -0.1, float("inf"), float("nan"), True, "3", None]
)
def test_un_cout_invalide_est_refuse(cout):
    with pytest.raises(MessageInvalide):
        valider_message(
            debut_partie(catalogue=[entree(cout=cout)]), direction="serveur"
        )


@pytest.mark.parametrize("portee", [-1, float("inf"), True, "130", None])
def test_une_portee_de_tour_invalide_est_refusee(portee):
    with pytest.raises(MessageInvalide):
        valider_message(debut_partie(portee_tour=portee), direction="serveur")


def test_la_portee_des_tours_est_obligatoire():
    message = debut_partie()
    del message["payload"]["portee_tour"]

    with pytest.raises(MessageInvalide):
        valider_message(message, direction="serveur")

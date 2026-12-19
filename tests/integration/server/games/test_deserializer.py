"""Tests de la désérialisation des messages entrants client → serveur V1.0.

Seul le format d'enveloppe V1.0 est accepté. Les messages historiques plats
(type=poser_personnage à la racine, etc.) sont refusés.
"""

import json

import pytest

from aiematour.server.deserializer import (
    LONGUEUR_MAX_IDENTIFIANT,
    LONGUEUR_MAX_NOM,
    TAILLE_MAX_MESSAGE,
    ActionPoser,
    MessageInvalide,
    action_depuis_dict,
    action_depuis_json,
    message_depuis_dict,
    message_depuis_json,
)
from aiematour.server.game_manager import GestionnaireParties


def _action_message(**surcharges_payload):
    """Construit une enveloppe action V1.0 minimale et valide."""
    payload = {
        "action_id": "a-1",
        "action_type": "poser_personnage",
        "personnage": "Golem",
        "x": 240,
        "y": 470,
    }
    payload.update(surcharges_payload)
    return {
        "version_protocole": "1.0",
        "type": "action",
        "partie_id": "p" * 32,
        "payload": payload,
    }


def _sans_enveloppe(champ):
    message = _action_message()
    del message[champ]
    return message


def _sans_payload(champ):
    message = _action_message()
    del message["payload"][champ]
    return message


def _code(message_ou_texte, fonction=action_depuis_dict):
    with pytest.raises(MessageInvalide) as info:
        fonction(message_ou_texte)
    return info.value.code


# ----------------------------------------------------------------------
# Cas valides
# ----------------------------------------------------------------------


def test_message_minimal_valide():
    action = action_depuis_dict(_action_message())

    assert isinstance(action, ActionPoser)
    assert action.personnage == "Golem"
    assert action.x == 240
    assert action.y == 470
    assert action.client_action_id == "a-1"
    assert action.partie_id == "p" * 32


def test_message_complet_valide():
    action = action_depuis_dict(
        _action_message(x=12.5, y=480.25, action_id="action-xyz")
    )

    assert action.x == 12.5
    assert action.y == 480.25
    assert action.client_action_id == "action-xyz"


def test_exemple_enveloppe_v1():
    texte = json.dumps(
        {
            "version_protocole": "1.0",
            "type": "action",
            "partie_id": "identifiant-de-partie",
            "payload": {
                "action_id": "action-000042",
                "action_type": "poser_personnage",
                "personnage": "Golem",
                "x": 240,
                "y": 470,
            },
        }
    )

    action = action_depuis_json(texte)

    assert isinstance(action, ActionPoser)
    assert action.personnage == "Golem"
    assert action.client_action_id == "action-000042"
    assert action.partie_id == "identifiant-de-partie"


def test_accepte_les_octets_utf8():
    action = action_depuis_json(json.dumps(_action_message()).encode("utf-8"))

    assert action.personnage == "Golem"


def test_la_forme_valide_ne_prejuge_pas_des_regles():
    """Personnage inconnu et position hors zone passent : c'est au moteur de décider."""
    action = action_depuis_dict(_action_message(personnage="Licorne", x=-5000, y=99999))

    assert action.personnage == "Licorne"


def test_action_utilisable_par_le_gestionnaire(poser_et_appliquer):
    gm = GestionnaireParties()
    session = gm.creer("normal")
    session.partie.energie[session.camp] = 100
    action = action_depuis_dict(
        _action_message(
            x=100,
            y=450,
            action_id="a-1",
        )
        | {"partie_id": session.partie_id}
    )

    resultat = poser_et_appliquer(
        gm,
        session,
        action.personnage,
        action.x,
        action.y,
        client_action_id=action.client_action_id,
    )

    assert resultat.acceptee is True


def test_seq_client_interdit():
    """Le client ne doit jamais fournir seq (réservé aux messages serveur)."""
    message = _action_message()
    message["seq"] = 1
    assert _code(message) in {"champ_invalide", "message_invalide", "champ_inconnu"}


# ----------------------------------------------------------------------
# Structure de l'enveloppe
# ----------------------------------------------------------------------


@pytest.mark.parametrize("donnees", [None, [], "texte", 42, True, [_action_message()]])
def test_refuse_un_message_qui_n_est_pas_un_objet(donnees):
    assert _code(donnees) == "message_invalide"


def test_type_absent():
    assert _code(_sans_enveloppe("type")) == "champ_manquant"


def test_version_protocole_absente():
    assert _code(_sans_enveloppe("version_protocole")) in {
        "champ_manquant",
        "message_invalide",
        "version_incompatible",
    }


def test_payload_absent():
    assert _code(_sans_enveloppe("payload")) in {"champ_manquant", "message_invalide"}


def test_partie_id_absent_sur_action():
    assert _code(_sans_enveloppe("partie_id")) in {"champ_manquant", "message_invalide"}


@pytest.mark.parametrize("valeur", [None, 1, ["action"], {"a": 1}])
def test_type_non_texte(valeur):
    assert _code(_action_message() | {"type": valeur}) == "champ_invalide"


@pytest.mark.parametrize(
    "valeur", ["", "POSER_PERSONNAGE", "supprimer_partie", "poser", "poser_personnage"]
)
def test_type_inconnu_ou_historique(valeur):
    """Les types historiques plats (poser, poser_personnage) sont refusés."""
    message = _action_message()
    message["type"] = valeur
    assert _code(message) in {"type_inconnu", "champ_invalide", "message_invalide"}


def test_refuse_format_historique_plat():
    """Ancien format sans enveloppe V1.0."""
    historique = {
        "type": "poser_personnage",
        "personnage": "Golem",
        "x": 240,
        "y": 470,
    }
    assert _code(historique) in {
        "type_inconnu",
        "champ_manquant",
        "message_invalide",
        "version_incompatible",
    }


# ----------------------------------------------------------------------
# Champs du payload action
# ----------------------------------------------------------------------


@pytest.mark.parametrize("champ", ["action_id", "action_type", "personnage", "x", "y"])
def test_champ_payload_obligatoire_absent(champ):
    assert _code(_sans_payload(champ)) == "champ_manquant"


@pytest.mark.parametrize("champ", ["x", "y"])
@pytest.mark.parametrize(
    "valeur",
    [
        True,
        False,
        None,
        "240",
        "",
        [240],
        {"v": 240},
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_coordonnee_invalide(champ, valeur):
    assert _code(_action_message(**{champ: valeur})) == "champ_invalide"


@pytest.mark.parametrize(
    "valeur", [None, 3, True, ["Golem"], "", "G" * (LONGUEUR_MAX_NOM + 1)]
)
def test_personnage_invalide(valeur):
    assert _code(_action_message(personnage=valeur)) == "champ_invalide"


@pytest.mark.parametrize(
    "valeur", [None, 7, True, "", "a" * (LONGUEUR_MAX_IDENTIFIANT + 1)]
)
def test_action_id_invalide(valeur):
    assert _code(_action_message(action_id=valeur)) == "champ_invalide"


@pytest.mark.parametrize(
    "valeur", [None, 7, True, "", "p" * (LONGUEUR_MAX_IDENTIFIANT + 1)]
)
def test_partie_id_invalide(valeur):
    message = _action_message()
    message["partie_id"] = valeur
    assert _code(message) in {"champ_invalide", "champ_manquant", "message_invalide"}


def test_longueurs_maximales_acceptees():
    action = action_depuis_dict(
        _action_message(
            personnage="G" * LONGUEUR_MAX_NOM,
            action_id="a" * LONGUEUR_MAX_IDENTIFIANT,
        )
    )

    assert len(action.personnage) == LONGUEUR_MAX_NOM
    assert len(action.client_action_id) == LONGUEUR_MAX_IDENTIFIANT


def test_entier_enorme_ne_plante_pas():
    """Un entier géant reste un nombre valide en forme ; le moteur le refusera."""
    action = action_depuis_dict(_action_message(x=10**400))

    assert action.x == 10**400


# ----------------------------------------------------------------------
# JSON brut
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "texte", ["", "{", "pas du json", "{'type': 'x'}", '{"a": }', "\x00"]
)
def test_json_invalide(texte):
    assert _code(texte, action_depuis_json) == "json_invalide"


@pytest.mark.parametrize("litteral", ["NaN", "Infinity", "-Infinity"])
def test_litteraux_non_finis_refuses_par_le_decodeur(litteral):
    base = _action_message()
    base["payload"]["x"] = None  # placeholder
    texte = json.dumps(base).replace("null", litteral)

    assert _code(texte, action_depuis_json) == "json_invalide"


def test_exposant_geant_refuse():
    """1e999 est décodé en inf par json.loads : la validation des nombres le rattrape."""
    base = _action_message()
    texte = json.dumps(base).replace("240", "1e999", 1)

    assert _code(texte, action_depuis_json) in {"champ_invalide", "json_invalide"}


def test_message_trop_gros():
    message = _action_message(action_id="a" * TAILLE_MAX_MESSAGE)
    texte = json.dumps(message)

    assert _code(texte, action_depuis_json) == "message_trop_gros"


def test_taille_comptee_en_octets_et_non_en_caracteres():
    # Construit un payload assez gros en caractères multi-octets.
    gros = "é" * (TAILLE_MAX_MESSAGE // 2 + 1)
    texte = json.dumps({"x": gros}, ensure_ascii=False)

    assert len(texte) < TAILLE_MAX_MESSAGE
    assert _code(texte, action_depuis_json) == "message_trop_gros"


def test_imbrication_profonde_refusee_sans_crash():
    texte = "[" * 2000 + "]" * 2000
    assert len(texte) < TAILLE_MAX_MESSAGE
    assert _code(texte, action_depuis_json) in {"json_invalide", "message_invalide"}


def test_json_valide_mais_pas_un_objet():
    assert _code("[1, 2]", action_depuis_json) == "message_invalide"


@pytest.mark.parametrize("entree", [None, 42, ["x"]])
def test_json_refuse_une_entree_qui_n_est_pas_du_texte(entree):
    assert _code(entree, action_depuis_json) == "message_invalide"


# ----------------------------------------------------------------------
# Erreurs
# ----------------------------------------------------------------------


def test_erreur_serialisable_pour_le_client():
    with pytest.raises(MessageInvalide) as info:
        action_depuis_dict(_action_message(x="oups"))

    d = info.value.vers_dict()
    assert d["code"] == "champ_invalide"
    assert "message" in d
    champ = d.get("champ") or ""
    assert champ == "x" or champ.startswith("payload.x")
    json.dumps(d)


def test_erreur_sans_champ_n_expose_pas_de_cle_champ():
    with pytest.raises(MessageInvalide) as info:
        action_depuis_dict([])

    assert "champ" not in info.value.vers_dict()


# ----------------------------------------------------------------------
# Messages de contrôle V1.0
# ----------------------------------------------------------------------


def test_deserialise_hello_v1():
    message = message_depuis_dict(
        {
            "version_protocole": "1.0",
            "type": "hello",
            "payload": {"version_client": "0.1.0"},
        }
    )

    assert message.type == "hello"
    assert message.payload.version_client == "0.1.0"


def test_deserialise_ping_v1():
    message = message_depuis_dict(
        {
            "version_protocole": "1.0",
            "type": "ping",
            "payload": {"horodatage_client": 12.5},
        }
    )

    assert message.type == "ping"
    assert message.payload.horodatage_client == 12.5


def test_deserialise_un_message_json_du_protocole():
    message = message_depuis_json(
        json.dumps(
            {
                "version_protocole": "1.0",
                "type": "ping",
                "payload": {"horodatage_client": 12.5},
            }
        )
    )

    assert message.type == "ping"


def test_refuse_un_message_serveur_a_l_entree_client():
    assert (
        _code(
            {
                "version_protocole": "1.0",
                "type": "snapshot",
                "partie_id": "p1",
                "tick": 1,
                "seq": 1,
                "payload": {},
            },
            message_depuis_dict,
        )
        == "type_inconnu"
    )


def test_action_non_action_refusee_par_action_depuis_dict():
    """hello est valide comme message, mais pas comme action de jeu."""
    with pytest.raises(MessageInvalide) as info:
        action_depuis_dict(
            {
                "version_protocole": "1.0",
                "type": "hello",
                "payload": {"version_client": "0.1.0"},
            }
        )
    assert info.value.code == "action_non_supportee"

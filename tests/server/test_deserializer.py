"""Tests de la désérialisation des messages entrants."""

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
)
from aiematour.server.game_manager import GestionnaireParties


def _message(**surcharges):
    base = {"type": "poser_personnage", "personnage": "Golem", "x": 240, "y": 470}
    base.update(surcharges)
    return base


def _sans(champ):
    message = _message()
    del message[champ]
    return message


def _code(message_ou_texte, fonction=action_depuis_dict):
    with pytest.raises(MessageInvalide) as info:
        fonction(message_ou_texte)
    return info.value.code


# ----------------------------------------------------------------------
# Cas valides
# ----------------------------------------------------------------------


def test_message_minimal_valide():
    action = action_depuis_dict(_message())

    assert action == ActionPoser("Golem", 240, 470)
    assert action.client_action_id is None
    assert action.partie_id is None


def test_message_complet_valide():
    action = action_depuis_dict(
        _message(x=12.5, y=480.25, client_action_id="a-1", partie_id="p" * 32)
    )

    assert action.x == 12.5
    assert action.y == 480.25
    assert action.client_action_id == "a-1"
    assert action.partie_id == "p" * 32


def test_exemple_du_document_de_portage():
    texte = json.dumps(
        {
            "type": "poser_personnage",
            "partie_id": "identifiant-de-partie",
            "personnage": "Golem",
            "x": 240,
            "y": 470,
        }
    )

    action = action_depuis_json(texte)

    assert isinstance(action, ActionPoser)
    assert action.personnage == "Golem"


def test_accepte_les_octets_utf8():
    action = action_depuis_json(json.dumps(_message()).encode("utf-8"))

    assert action.personnage == "Golem"


def test_la_forme_valide_ne_prejuge_pas_des_regles():
    """Personnage inconnu et position hors zone passent : c'est au moteur de décider."""
    action = action_depuis_dict(_message(personnage="Licorne", x=-5000, y=99999))

    assert action.personnage == "Licorne"


def test_action_utilisable_par_le_gestionnaire():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    session.partie.energie[session.camp] = 100
    action = action_depuis_dict(_message(x=100, y=450, client_action_id="a-1"))

    resultat = gm.poser(
        session.partie_id,
        session.owner_token,
        action.personnage,
        action.x,
        action.y,
        client_action_id=action.client_action_id,
    )

    assert resultat.acceptee is True


# ----------------------------------------------------------------------
# Structure du message
# ----------------------------------------------------------------------


@pytest.mark.parametrize("donnees", [None, [], "texte", 42, True, [_message()]])
def test_refuse_un_message_qui_n_est_pas_un_objet(donnees):
    assert _code(donnees) == "message_invalide"


def test_type_absent():
    assert _code(_sans("type")) == "champ_manquant"


@pytest.mark.parametrize("valeur", [None, 1, ["poser_personnage"], {"a": 1}])
def test_type_non_texte(valeur):
    assert _code(_message(type=valeur)) == "champ_invalide"


@pytest.mark.parametrize(
    "valeur", ["", "POSER_PERSONNAGE", "supprimer_partie", "poser"]
)
def test_type_inconnu(valeur):
    assert _code(_message(type=valeur)) == "type_inconnu"


def test_champ_inconnu_refuse():
    assert _code(_message(owner_token="secret")) == "champ_inconnu"


def test_champ_inconnu_nomme_dans_l_erreur():
    with pytest.raises(MessageInvalide) as info:
        action_depuis_dict(_message(energie=999))

    assert info.value.champ == "energie"


# ----------------------------------------------------------------------
# Champs
# ----------------------------------------------------------------------


@pytest.mark.parametrize("champ", ["personnage", "x", "y"])
def test_champ_obligatoire_absent(champ):
    assert _code(_sans(champ)) == "champ_manquant"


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
    assert _code(_message(**{champ: valeur})) == "champ_invalide"


@pytest.mark.parametrize(
    "valeur", [None, 3, True, ["Golem"], "", "G" * (LONGUEUR_MAX_NOM + 1)]
)
def test_personnage_invalide(valeur):
    assert _code(_message(personnage=valeur)) == "champ_invalide"


@pytest.mark.parametrize("champ", ["client_action_id", "partie_id"])
@pytest.mark.parametrize(
    "valeur", [None, 7, True, "", "a" * (LONGUEUR_MAX_IDENTIFIANT + 1)]
)
def test_identifiants_facultatifs_invalides(champ, valeur):
    assert _code(_message(**{champ: valeur})) == "champ_invalide"


def test_longueurs_maximales_acceptees():
    action = action_depuis_dict(
        _message(
            personnage="G" * LONGUEUR_MAX_NOM,
            client_action_id="a" * LONGUEUR_MAX_IDENTIFIANT,
        )
    )

    assert len(action.personnage) == LONGUEUR_MAX_NOM


def test_entier_enorme_ne_plante_pas():
    """Un entier géant reste un nombre valide en forme ; le moteur le refusera."""
    action = action_depuis_dict(_message(x=10**400))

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
    texte = (
        '{"type": "poser_personnage", "personnage": "Golem", "x": %s, "y": 470}'
        % litteral
    )

    assert _code(texte, action_depuis_json) == "json_invalide"


def test_exposant_geant_refuse():
    """1e999 est décodé en inf par json.loads : la validation des nombres le rattrape."""
    texte = '{"type": "poser_personnage", "personnage": "Golem", "x": 1e999, "y": 470}'

    assert _code(texte, action_depuis_json) == "champ_invalide"


def test_message_trop_gros():
    texte = json.dumps(_message(client_action_id="a" * TAILLE_MAX_MESSAGE))

    assert _code(texte, action_depuis_json) == "message_trop_gros"


def test_taille_comptee_en_octets_et_non_en_caracteres():
    texte = json.dumps({"x": "é" * (TAILLE_MAX_MESSAGE // 2 + 1)}, ensure_ascii=False)

    assert len(texte) < TAILLE_MAX_MESSAGE
    assert _code(texte, action_depuis_json) == "message_trop_gros"


def test_imbrication_profonde_refusee_sans_crash():
    # Reste sous la limite de taille pour atteindre réellement le décodeur.
    texte = "[" * 2000 + "]" * 2000
    assert len(texte) < TAILLE_MAX_MESSAGE

    # Selon la version de Python, soit le décodeur échoue (RecursionError),
    # soit il renvoie une liste ; dans les deux cas le message est refusé.
    assert _code(texte, action_depuis_json) in {"json_invalide", "message_invalide"}


def test_json_valide_mais_pas_un_objet():
    assert _code("[1, 2]", action_depuis_json) == "message_invalide"


@pytest.mark.parametrize("entree", [None, 42, ["x"], {"type": "x"}])
def test_json_refuse_une_entree_qui_n_est_pas_du_texte(entree):
    assert _code(entree, action_depuis_json) == "message_invalide"


# ----------------------------------------------------------------------
# Erreurs
# ----------------------------------------------------------------------


def test_erreur_serialisable_pour_le_client():
    with pytest.raises(MessageInvalide) as info:
        action_depuis_dict(_message(x="oups"))

    assert info.value.vers_dict() == {
        "type": "erreur",
        "code": "champ_invalide",
        "message": "x doit être un nombre.",
        "champ": "x",
    }
    json.dumps(info.value.vers_dict())


def test_erreur_sans_champ_n_expose_pas_de_cle_champ():
    with pytest.raises(MessageInvalide) as info:
        action_depuis_dict([])

    assert "champ" not in info.value.vers_dict()

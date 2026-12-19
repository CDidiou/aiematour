"""Tests de la sérialisation du moteur vers les enveloppes réseau V1.0.

``seq`` est toujours fourni par la connexion destinataire (jamais calculé
par la session de partie ni par le moteur).
"""

import json

import pytest

from aiematour.common.camp import Camp
from aiematour.common.protocol import VERSION_PROTOCOLE
from aiematour.server.engine.rules import REGLES_NORMAL, Partie
from aiematour.server.game_manager import GestionnaireParties
from aiematour.server.serializer import (
    partie_vers_json,
    serialiser_partie,
    serialiser_snapshot,
    session_vers_json,
    snapshot_vers_dict,
)

SEQ_TEST = 1
PARTIE_ID_TEST = "partie-test-0001"


@pytest.fixture
def partie():
    p = Partie(REGLES_NORMAL)
    p.energie[Camp.A] = p.energie[Camp.B] = 100
    return p


@pytest.fixture
def session():
    gm = GestionnaireParties()
    return gm.creer("normal")


# ----------------------------------------------------------------------
# Enveloppe V1.0
# ----------------------------------------------------------------------


def test_snapshot_enveloppe_v1(partie):
    donnees = snapshot_vers_dict(
        partie,
        tick=0,
        seq=SEQ_TEST,
        partie_id=PARTIE_ID_TEST,
        pour_camp=Camp.A,
    )

    assert donnees["version_protocole"] == VERSION_PROTOCOLE
    assert donnees["type"] == "snapshot"
    assert donnees["partie_id"] == PARTIE_ID_TEST
    assert donnees["tick"] == 0
    assert donnees["seq"] == SEQ_TEST
    assert isinstance(donnees["payload"], dict)


def test_snapshot_expose_l_energie_du_camp_demande(partie):
    partie.energie[Camp.A] = 3
    partie.energie[Camp.B] = 7

    donnees_a = snapshot_vers_dict(
        partie, tick=0, seq=1, partie_id=PARTIE_ID_TEST, pour_camp=Camp.A
    )
    donnees_b = snapshot_vers_dict(
        partie, tick=0, seq=1, partie_id=PARTIE_ID_TEST, pour_camp=Camp.B
    )

    assert donnees_a["payload"]["energie"] == 3
    assert donnees_a["payload"]["mon_camp"] == "A"
    assert donnees_b["payload"]["energie"] == 7
    assert donnees_b["payload"]["mon_camp"] == "B"


def test_snapshot_ne_contient_qu_une_energie(partie):
    partie.energie[Camp.A] = 3
    partie.energie[Camp.B] = 7

    payload = snapshot_vers_dict(
        partie, tick=0, seq=1, partie_id=PARTIE_ID_TEST, pour_camp=Camp.A
    )["payload"]

    cles_energie = [cle for cle in payload if cle.startswith("energie")]
    assert sorted(cles_energie) == ["energie", "energie_max"]
    assert payload["energie"] == 3


def test_etat_initial_contient_les_tours_avec_leur_id(partie):
    payload = snapshot_vers_dict(
        partie, tick=0, seq=1, partie_id=PARTIE_ID_TEST, pour_camp=Camp.A
    )["payload"]

    assert [t["id"] for t in payload["tours"]] == [t.id for t in partie.tours]
    assert len({t["id"] for t in payload["tours"]}) == len(partie.tours)


def test_il_n_existe_pas_de_type_resync(partie):
    """Une resynchronisation est servie par un snapshot ordinaire."""
    donnees = snapshot_vers_dict(
        partie,
        tick=5,
        seq=3,
        partie_id=PARTIE_ID_TEST,
        pour_camp=Camp.A,
    )
    assert donnees["type"] == "snapshot"
    assert donnees["tick"] == 5
    assert donnees["seq"] == 3


# ----------------------------------------------------------------------
# Session / API de haut niveau
# ----------------------------------------------------------------------


def test_serialiser_snapshot_session(session):
    donnees = serialiser_snapshot(session, seq=7)

    assert donnees["version_protocole"] == VERSION_PROTOCOLE
    assert donnees["type"] == "snapshot"
    assert donnees["partie_id"] == session.partie_id
    assert donnees["tick"] == session.tick
    assert donnees["seq"] == 7
    assert "payload" in donnees


def test_serialiser_partie_alias_v1(session):
    """Alias historique : produit désormais un snapshot V1.0 avec seq fourni."""
    donnees = serialiser_partie(session, seq=4)
    assert donnees["type"] == "snapshot"
    assert donnees["seq"] == 4


def test_owner_token_jamais_serialise(session):
    texte = session_vers_json(session, seq=1)

    assert session.owner_token not in texte
    assert "owner_token" not in serialiser_snapshot(session, seq=1)


def test_session_vers_json_encode_une_enveloppe_valide(session):
    texte = session_vers_json(session, seq=2)
    donnees = json.loads(texte)

    assert donnees["seq"] == 2
    assert donnees["type"] == "snapshot"
    assert donnees["version_protocole"] == VERSION_PROTOCOLE


def test_partie_vers_json_direct(partie):
    texte = partie_vers_json(
        partie,
        tick=0,
        seq=9,
        partie_id=PARTIE_ID_TEST,
        pour_camp=Camp.A,
    )
    donnees = json.loads(texte)
    assert donnees["seq"] == 9
    assert donnees["partie_id"] == PARTIE_ID_TEST


# ----------------------------------------------------------------------
# Validations strictes
# ----------------------------------------------------------------------


def test_refuse_un_objet_qui_n_est_pas_une_partie():
    with pytest.raises(TypeError):
        snapshot_vers_dict(
            object(),  # type: ignore[arg-type]
            tick=0,
            seq=1,
            partie_id=PARTIE_ID_TEST,
        )


@pytest.mark.parametrize("seq", [-1, 0, True, 1.5, "2"])
def test_seq_invalide_refuse(partie, seq):
    with pytest.raises(ValueError, match="seq"):
        snapshot_vers_dict(
            partie,
            tick=0,
            seq=seq,
            partie_id=PARTIE_ID_TEST,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("tick", [-1, True, 1.5, "0"])
def test_tick_invalide_refuse(partie, tick):
    with pytest.raises(ValueError, match="tick"):
        snapshot_vers_dict(
            partie,
            tick=tick,
            seq=1,
            partie_id=PARTIE_ID_TEST,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("partie_id", ["", "   ", None, 42])
def test_partie_id_invalide_refuse(partie, partie_id):
    with pytest.raises(ValueError, match="partie_id"):
        snapshot_vers_dict(
            partie,
            tick=0,
            seq=1,
            partie_id=partie_id,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("valeur", [float("nan"), float("inf")])
def test_valeurs_non_finies_refusees(partie, valeur):
    partie.energie[Camp.A] = valeur

    with pytest.raises(ValueError):
        snapshot_vers_dict(
            partie, tick=0, seq=1, partie_id=PARTIE_ID_TEST, pour_camp=Camp.A
        )


def test_seq_obligatoire_sur_serialiser_snapshot(session):
    """L'API ne fournit plus de valeur par défaut : la connexion doit passer seq."""
    with pytest.raises(TypeError):
        serialiser_snapshot(session)  # type: ignore[call-arg]


# ----------------------------------------------------------------------
# Données statiques de partie (debut_partie)
# ----------------------------------------------------------------------


def test_les_parametres_de_partie_portent_les_couts_reels_du_camp_sans_arrondi():
    from dataclasses import replace

    from aiematour.common.camp import Camp
    from aiematour.common.characters import PERSONNAGES
    from aiematour.common.messages import EntreeCatalogue
    from aiematour.server.engine.parameters import ParametresCamp
    from aiematour.server.engine.rules import Partie, Regles
    from aiematour.server.serializer import parametres_partie_vers_dict

    regles = replace(
        Regles(), camp_a=ParametresCamp(cout_personnages=0.8), portee_tour=140
    )
    partie = Partie(regles=regles)

    parametres = parametres_partie_vers_dict(partie, Camp.A)

    assert parametres["portee_tour"] == 140
    entrees = [EntreeCatalogue.model_validate(e) for e in parametres["catalogue"]]
    assert [e.cout for e in entrees] == [
        partie.cout_personnage(Camp.A, p) for p in PERSONNAGES
    ]
    assert any(e.cout != round(e.cout) for e in entrees)  # un coût fractionnaire survit
    # L'autre camp a ses propres coûts.
    autre = parametres_partie_vers_dict(partie, Camp.B)["catalogue"]
    assert [e["cout"] for e in autre] == [
        partie.cout_personnage(Camp.B, p) for p in PERSONNAGES
    ]


def test_snapshot_serialize_identifiant_des_tirs(partie):
    premier = partie._creer_tir((1, 2), (3, 4), 0.15, Camp.A)
    partie._creer_tir((5, 6), (7, 8), 0.15, Camp.B)

    payload = snapshot_vers_dict(
        partie, tick=1, seq=2, partie_id=PARTIE_ID_TEST, pour_camp=Camp.A
    )["payload"]

    assert [tir["id"] for tir in payload["tirs"]] == [premier.id, 1]
    assert payload["tirs"][0] == {
        "id": 0,
        "depart": [1, 2],
        "arrivee": [3, 4],
        "duree": 0.15,
        "camp": "A",
    }


def test_identifiant_tir_stable_dans_snapshots_successifs(partie, monkeypatch):
    tir = partie._creer_tir((10, 20), (100, 200), 0.15, Camp.A)

    monkeypatch.setattr(partie, "_agir", lambda soldat, dt: None)
    monkeypatch.setattr(partie, "_tirer", lambda tour, dt: None)

    snapshot_a = snapshot_vers_dict(
        partie,
        tick=10,
        seq=1,
        partie_id=PARTIE_ID_TEST,
    )

    partie.avancer()

    snapshot_b = snapshot_vers_dict(
        partie,
        tick=11,
        seq=2,
        partie_id=PARTIE_ID_TEST,
    )

    tirs_a = snapshot_a["payload"]["tirs"]
    tirs_b = snapshot_b["payload"]["tirs"]

    assert len(tirs_a) == 1
    assert len(tirs_b) == 1

    assert tirs_a[0]["id"] == tir.id
    assert tirs_b[0]["id"] == tir.id

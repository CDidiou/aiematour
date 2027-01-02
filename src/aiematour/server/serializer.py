"""Sérialisation du moteur AieMaTour vers les enveloppes réseau V1.0.

Le moteur ne connaît ni le transport ni le compteur de séquence. ``seq``
est fourni par la connexion destinataire et ne doit pas être tiré de la
session de partie.
"""

from __future__ import annotations

import json
import math
from typing import TYPE_CHECKING

from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.json_types import JSONObject, JSONValue
from aiematour.common.messages import (
    VERSION_PROTOCOLE,
    EtatPublic,
    Snapshot,
)
from aiematour.common.protocol import encoder_message
from aiematour.server.engine.rules import Partie

if TYPE_CHECKING:
    from aiematour.server.game_manager import SessionPartie


def _nombre_json(valeur: object) -> int | float:
    """Retourne un nombre JSON fini et refuse bool, NaN et infini."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise TypeError(f"Valeur numérique attendue, reçu : {type(valeur).__name__}")
    if isinstance(valeur, float) and not math.isfinite(valeur):
        raise ValueError("NaN et les valeurs infinies ne sont pas valides en JSON")
    return valeur


def parametres_partie_vers_dict(partie: Partie, camp: Camp) -> JSONObject:
    """Données statiques d'une partie pour ``camp`` : catalogue et portée des tours.

    Elles ne changent pas pendant la partie : elles partent une seule fois dans
    ``debut_partie`` (et servent au client local), pas dans chaque snapshot. Les
    coûts sont ceux réellement débités au camp, sans arrondi.
    """
    catalogue: list[JSONValue] = [
        {
            "nom": p.nom,
            "cout": _nombre_json(partie.cout_personnage(camp, p)),
            "pv": p.pv,
            "attaque": p.attaque,
            "vitesse": p.vitesse,
            "portee": p.portee,
            "fort_contre": p.fort_contre,
            "faible_contre": p.faible_contre,
            "vole": p.vole,
        }
        for p in PERSONNAGES
    ]
    donnees: JSONObject = {
        "catalogue": catalogue,
        "portee_tour": _nombre_json(partie.regles.portee_tour),
    }
    if partie.regles.duree_max is not None:
        donnees["duree_max_s"] = _nombre_json(partie.regles.duree_max)
    return donnees


def _valider_seq(seq: int) -> int:
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise ValueError("seq doit être fourni par la connexion et être un entier >= 1")
    return seq


def _etat_public_brut(
    partie: Partie,
    *,
    pour_camp: Camp,
    difficulte: str | None = None,
    raison_fin: str | None = None,
) -> JSONObject:
    """Construit l'état public, sans métadonnées de transport ni secret."""
    if not isinstance(partie, Partie):
        raise TypeError("partie doit être une instance de moteur.rules.Partie")

    resultat: JSONObject = {
        "etat": partie.issue_pour(pour_camp),
        "mon_camp": pour_camp.value,
        "energie": _nombre_json(partie.energie[pour_camp]),
        "energie_max": _nombre_json(partie.regles.pour(pour_camp).energie_max),
        "tours": [
            {
                "id": tour.id,
                "camp": tour.camp.value,
                "x": _nombre_json(tour.x),
                "y": _nombre_json(tour.y),
                "pv": _nombre_json(tour.pv),
                "pv_max": _nombre_json(tour.pv_max),
                "vivant": bool(tour.vivant),
                "rayon": _nombre_json(tour.rayon),
                "portee": _nombre_json(tour.portee),
                "centrale": tour.centrale,
            }
            for tour in partie.tours
        ],
        "soldats": [
            {
                "id": soldat.id,
                "camp": soldat.camp.value,
                "nom": soldat.perso.nom,
                "x": _nombre_json(soldat.x),
                "y": _nombre_json(soldat.y),
                "pv": _nombre_json(soldat.pv),
                "pv_max": _nombre_json(soldat.pv_max),
                "rayon": _nombre_json(soldat.rayon),
            }
            for soldat in partie.soldats
        ],
        "tirs": [
            {
                "id": tir.id,
                "depart": [_nombre_json(tir.depart[0]), _nombre_json(tir.depart[1])],
                "arrivee": [_nombre_json(tir.arrivee[0]), _nombre_json(tir.arrivee[1])],
                "duree": _nombre_json(tir.duree),
                "camp": tir.camp.value,
            }
            for tir in partie.tirs
        ],
    }
    if partie.temps_restant is not None:
        resultat["temps_restant"] = _nombre_json(partie.temps_restant)
    if partie.prolongation:
        resultat["prolongation"] = True
    if difficulte is not None:
        resultat["difficulte"] = str(difficulte)
    if raison_fin is not None:
        resultat["raison_fin"] = str(raison_fin)
    return EtatPublic.model_validate(resultat).model_dump(
        mode="json", exclude_none=True
    )


def snapshot_vers_dict(
    partie: Partie,
    *,
    tick: int,
    seq: int,
    partie_id: str,
    pour_camp: Camp = Camp.A,
    difficulte: str | None = None,
    raison_fin: str | None = None,
) -> JSONObject:
    """Construit une enveloppe ``snapshot`` strictement V1.0.

    Il n'existe pas de message ``resync`` : une resynchronisation (demandée par
    ``resync_request``) est servie par un ``snapshot`` ordinaire.
    """
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
        raise ValueError("tick doit être un entier positif ou nul")
    seq = _valider_seq(seq)
    if not isinstance(partie_id, str) or not partie_id.strip():
        raise ValueError("partie_id doit être une chaîne non vide")

    enveloppe = {
        "version_protocole": VERSION_PROTOCOLE,
        "type": "snapshot",
        "partie_id": partie_id,
        "tick": tick,
        "seq": seq,
        "payload": _etat_public_brut(
            partie,
            pour_camp=pour_camp,
            difficulte=difficulte,
            raison_fin=raison_fin,
        ),
    }
    return Snapshot.model_validate(enveloppe).model_dump(mode="json", exclude_none=True)


def serialiser_snapshot(
    session: SessionPartie,
    seq: int,
    *,
    pour_camp: Camp | None = None,
) -> JSONObject:
    """Sérialise une session en snapshot V1.0.

    ``seq`` est obligatoire et doit être attribué par la connexion qui
    recevra le message ; le compteur de la session de partie n'est pas utilisé.
    """
    if not hasattr(session, "partie") or not hasattr(session, "partie_id"):
        raise TypeError("session doit contenir partie et partie_id")
    return snapshot_vers_dict(
        session.partie,
        tick=getattr(session, "tick", 0),
        seq=seq,
        partie_id=session.partie_id,
        pour_camp=pour_camp
        if pour_camp is not None
        else getattr(session, "camp", Camp.A),
        difficulte=getattr(session, "difficulte", None),
        raison_fin=getattr(session, "raison_fin", None),
    )


def serialiser_snapshot_spectateur(session: SessionPartie, seq: int) -> JSONObject:
    """Snapshot vu du camp A, complété par l'énergie du camp B."""
    donnees = serialiser_snapshot(session, seq=seq, pour_camp=Camp.A)
    etat = donnees["payload"]
    assert isinstance(etat, dict)
    partie = session.partie
    etat["energie_adverse"] = _nombre_json(partie.energie[Camp.B])
    etat["energie_max_adverse"] = _nombre_json(partie.regles.pour(Camp.B).energie_max)
    return Snapshot.model_validate(donnees).model_dump(mode="json", exclude_none=True)


def serialiser_partie(
    session: SessionPartie,
    seq: int,
    *,
    pour_camp: Camp | None = None,
) -> JSONObject:
    """Alias historique d'API conservé, mais produisant désormais un snapshot V1.0."""
    return serialiser_snapshot(session, seq, pour_camp=pour_camp)


def snapshot_vers_json(
    session: SessionPartie,
    seq: int,
    *,
    pour_camp: Camp | None = None,
    indent: int | None = None,
) -> str:
    """Sérialise une session en JSON V1.0 validé."""
    donnees = serialiser_snapshot(session, seq=seq, pour_camp=pour_camp)
    if indent is not None:
        texte = json.dumps(donnees, ensure_ascii=False, allow_nan=False, indent=indent)
        encoder_message(donnees, direction="serveur")
        return texte
    return encoder_message(donnees, direction="serveur")


def session_vers_json(
    session: SessionPartie,
    seq: int,
    *,
    pour_camp: Camp | None = None,
    indent: int | None = None,
) -> str:
    """Alias d'API : encode un snapshot V1.0, avec seq fourni par la connexion."""
    donnees = serialiser_snapshot(session, seq=seq, pour_camp=pour_camp)
    if indent is not None:
        encoder_message(donnees, direction="serveur")
        return json.dumps(donnees, ensure_ascii=False, allow_nan=False, indent=indent)
    return encoder_message(donnees, direction="serveur")


def partie_vers_json(
    partie: Partie,
    *,
    tick: int,
    seq: int,
    partie_id: str,
    pour_camp: Camp = Camp.A,
    difficulte: str | None = None,
    indent: int | None = None,
) -> str:
    """Encode directement une partie sous forme d'enveloppe snapshot V1.0."""
    donnees = snapshot_vers_dict(
        partie,
        tick=tick,
        seq=seq,
        partie_id=partie_id,
        pour_camp=pour_camp,
        difficulte=difficulte,
    )
    if indent is not None:
        encoder_message(donnees, direction="serveur")
        return json.dumps(donnees, ensure_ascii=False, allow_nan=False, indent=indent)
    return encoder_message(donnees, direction="serveur")


__all__ = [
    "parametres_partie_vers_dict",
    "partie_vers_json",
    "serialiser_partie",
    "serialiser_snapshot",
    "session_vers_json",
    "snapshot_vers_dict",
    "snapshot_vers_json",
]

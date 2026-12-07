"""Sérialisation du moteur AieMaTour vers des structures JSON.

Ce module est la frontière entre le moteur Python et les consommateurs
externes (desktop, API HTTP, WebSocket, sauvegarde...). Il ne dépend ni de
Pygame ni d'un framework web.

Le format produit est volontairement composé de types JSON natifs : dict,
list, str, int, float, bool et None.
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, Optional

from aiematour.commun.camp import Camp
from aiematour.server.moteur.regles import Partie


def _nombre_json(valeur: Any) -> int | float:
    """Retourne un nombre JSON fini et refuse NaN/infini."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise TypeError(f"Valeur numérique attendue, reçu : {type(valeur).__name__}")
    if isinstance(valeur, float) and not math.isfinite(valeur):
        raise ValueError("NaN et les valeurs infinies ne sont pas valides en JSON")
    return valeur


def partie_vers_dict(
    partie: Partie,
    *,
    pour_camp: Camp = Camp.A,
    partie_id: Optional[str] = None,
    seq: Optional[int] = None,
    difficulte: Optional[str] = None,
) -> Dict[str, Any]:
    """Convertit l'état courant du moteur en dictionnaire JSON-compatible.

    ``partie_id``, ``seq`` et ``difficulte`` sont des métadonnées facultatives
    fournies par le gestionnaire central. Aucun objet moteur (Tour, Soldat,
    Personnage, Regles...) n'est exposé directement.

    Les ``id`` des tours et des soldats sont les identifiants entiers stables
    attribués par le moteur : un même soldat garde son id d'un snapshot à
    l'autre, même si d'autres soldats disparaissent.
    """
    if not isinstance(partie, Partie):
        raise TypeError("partie doit être une instance de moteur.regles.Partie")

    resultat: Dict[str, Any] = {
        "type": "etat_partie",
        "etat": partie.issue_pour(
            pour_camp
        ),  # "en_cours", "victoire", "defaite", "egalite"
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
                "depart": [
                    _nombre_json(depart[0]),
                    _nombre_json(depart[1]),
                ],
                "arrivee": [
                    _nombre_json(arrivee[0]),
                    _nombre_json(arrivee[1]),
                ],
                "duree": _nombre_json(duree),
                "camp": camp.value,
            }
            for depart, arrivee, duree, camp in partie.tirs
        ],
    }

    # Métadonnées de session : le jeton propriétaire n'est jamais sérialisé.
    if partie_id is not None:
        resultat["partie_id"] = str(partie_id)
    if seq is not None:
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("seq doit être un entier positif ou nul")
        resultat["seq"] = seq
    if difficulte is not None:
        resultat["difficulte"] = str(difficulte)

    return resultat


def serialiser_partie(session: Any, seq: Optional[int] = None) -> Dict[str, Any]:
    """Sérialise une ``SessionPartie`` du gestionnaire central.

    L'import de SessionPartie est volontairement évité pour ne pas créer de
    dépendance circulaire entre le sérialiseur et game_manager.py.
    """
    if not hasattr(session, "partie") or not hasattr(session, "partie_id"):
        raise TypeError("session doit contenir partie et partie_id")

    if seq is None:
        seq = getattr(session, "seq", None)

    return partie_vers_dict(
        session.partie,
        pour_camp=getattr(session, "camp", Camp.A),
        partie_id=session.partie_id,
        seq=seq,
        difficulte=getattr(session, "difficulte", None),
    )


def partie_vers_json(
    partie: Partie,
    *,
    partie_id: Optional[str] = None,
    seq: Optional[int] = None,
    difficulte: Optional[str] = None,
    indent: Optional[int] = None,
) -> str:
    """Convertit directement une partie moteur en chaîne JSON UTF-8."""
    donnees = partie_vers_dict(
        partie,
        partie_id=partie_id,
        seq=seq,
        difficulte=difficulte,
    )
    return json.dumps(donnees, ensure_ascii=False, allow_nan=False, indent=indent)


def session_vers_json(
    session: Any, seq: Optional[int] = None, *, indent: Optional[int] = None
) -> str:
    """Convertit une session du gestionnaire central en chaîne JSON."""
    return json.dumps(
        serialiser_partie(session, seq=seq),
        ensure_ascii=False,
        allow_nan=False,
        indent=indent,
    )

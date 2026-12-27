"""Contrat publié pour les clients tiers (Godot, web...) : dossier ``contracts/``.

Ce module génère, à partir du code (source de vérité), les fichiers que lit un
développeur de client qui ne connaît pas Python :

- ``schemas/client/<type>.json`` et ``schemas/serveur/<type>.json`` : un schéma
  JSON par message du protocole VP1.0 ;
- ``schemas/decouverte/<type>.json`` : les deux datagrammes de la recherche
  de serveur sur le réseau local ;
- ``constantes.json`` : le terrain, le temps de simulation, les camps, les
  limites réseau et les réactions, que le protocole ne transmet pas ;
- ``catalogue.json`` : les personnages (informatif : le catalogue de jeu
  fait foi dans ``debut_partie``).

Les exemples (``examples/``) sont écrits à la main : ce sont les messages de
référence, validés par les tests avec ``valider_message``.

- ``ressources.json`` : la table de correspondance entre ce que dit le protocole
  (nom de personnage, emoji) et l'identifiant logique de l'image que le client
  embarque ; le serveur ne transmet jamais d'image ni de chemin.

Usage : ``python -m aiematour.common.contrats`` (régénère) ou avec
``--verifier`` (échoue si les fichiers publiés diffèrent du code).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.decouverte import (
    PORT_DECOUVERTE,
    SERVICE,
    TAILLE_MAX_DATAGRAMME,
    AnnonceServeur,
    DemandeDecouverte,
)
from aiematour.common.identifiants import (
    IDENTIFIANT_TOUR,
    IDENTIFIANTS_REACTIONS,
    identifiants_personnages,
)
from aiematour.common.messages import (
    MESSAGES_CLIENT,
    MESSAGES_SERVEUR,
    VERSION_CONTRAT,
    VERSION_PROTOCOLE,
)
from aiematour.common.protocol import TAILLE_MAX_MESSAGE
from aiematour.common.reactions import REACTIONS
from aiematour.common.terrain import (
    CENTRE_X,
    HAUTEUR_TERRAIN,
    LARGEUR_TERRAIN,
    MILIEU,
    RIVIERE_Y_MAX,
    RIVIERE_Y_MIN,
    positions_tours,
    zone_de_pose,
)
from aiematour.common.timing import DT, FREQUENCE_SIMULATION

# Valeurs par défaut du serveur, publiées pour information. Un test vérifie
# qu'elles restent égales aux défauts de ``ConfigurationReseau``.
PORT_PAR_DEFAUT = 8765
DELAI_REPRISE_S = 60
DELAI_REACTION_S = 1.0

# Codes de fermeture WebSocket émis par le serveur.
CODES_FERMETURE = {
    "1002": "message invalide ou version de protocole incompatible",
    "1008": "jeton de reprise invalide",
    "4001": "connexion remplacée par une reprise de la session",
}


def schemas() -> dict[str, dict[str, Any]]:
    """Un schéma JSON par message, indexé par chemin relatif (``client/ping``)."""
    resultat: dict[str, dict[str, Any]] = {}
    for direction, modeles in (
        ("client", MESSAGES_CLIENT),
        ("serveur", MESSAGES_SERVEUR),
    ):
        for type_message, modele in sorted(modeles.items()):
            schema = modele.model_json_schema()
            schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
            schema["title"] = f"{direction}:{type_message}"
            resultat[f"schemas/{direction}/{type_message}.json"] = schema
    for nom, datagramme in (
        ("annonce", AnnonceServeur),
        ("recherche", DemandeDecouverte),
    ):
        schema = datagramme.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        schema["title"] = f"decouverte:{nom}"
        resultat[f"schemas/decouverte/{nom}.json"] = schema
    return resultat


def constantes() -> dict[str, Any]:
    """Constantes que le protocole ne transmet pas."""
    return {
        "version_contrat": VERSION_CONTRAT,
        "protocole": {
            "version": VERSION_PROTOCOLE,
            "taille_max_message_octets": TAILLE_MAX_MESSAGE,
            "port_par_defaut": PORT_PAR_DEFAUT,
            "delai_reprise_s": DELAI_REPRISE_S,
            "codes_fermeture": CODES_FERMETURE,
        },
        "decouverte": {
            "transport": "UDP",
            "port": PORT_DECOUVERTE,
            "service": SERVICE,
            "taille_max_datagramme_octets": TAILLE_MAX_DATAGRAMME,
        },
        "simulation": {
            "frequence_hz": FREQUENCE_SIMULATION,
            "dt_s": DT,
            "snapshots_par_seconde": FREQUENCE_SIMULATION,
            "retard_interpolation_ticks": 2,
        },
        "terrain": {
            "largeur": LARGEUR_TERRAIN,
            "hauteur": HAUTEUR_TERRAIN,
            "milieu_y": MILIEU,
            "centre_x": CENTRE_X,
            "origine": "haut-gauche",
            "axe_x": "vers la droite",
            "axe_y": "vers le bas",
            "riviere": {
                "x_min": 0,
                "x_max": LARGEUR_TERRAIN,
                "y_min": RIVIERE_Y_MIN,
                "y_max": RIVIERE_Y_MAX,
                "role": "décor : aucune règle de jeu n'en dépend",
            },
        },
        "camps": {
            camp.value: {
                "position": "bas" if camp is Camp.A else "haut",
                "zone_de_pose_y": list(zone_de_pose(camp)),
                "tours": [list(p) for p in positions_tours(camp)],
            }
            for camp in (Camp.A, Camp.B)
        },
        "reactions": {"emojis": list(REACTIONS), "delai_minimal_s": DELAI_REACTION_S},
    }


def catalogue() -> list[dict[str, Any]]:
    """Personnages de référence (le catalogue de la partie vient de ``debut_partie``)."""
    return [
        {
            "nom": p.nom,
            "couleur": list(p.couleur),
            "pv": p.pv,
            "attaque": p.attaque,
            "vitesse": p.vitesse,
            "portee": p.portee,
            "cout": p.cout,
            "fort_contre": p.fort_contre,
            "faible_contre": p.faible_contre,
        }
        for p in PERSONNAGES
    ]


def ressources() -> dict[str, Any]:
    """Correspondance protocole -> identifiant logique d'image.

    Les images elles-mêmes sont embarquées dans chaque client.
    """
    return {
        "version_contrat": VERSION_CONTRAT,
        "personnages": identifiants_personnages(),
        "reactions": dict(IDENTIFIANTS_REACTIONS),
        "tour": IDENTIFIANT_TOUR,
    }


def fichiers() -> dict[str, str]:
    """Contenu texte (fins de ligne LF) de tous les fichiers générés."""
    contenus = {chemin: _json(s) for chemin, s in schemas().items()}
    contenus["constantes.json"] = _json(constantes())
    contenus["catalogue.json"] = _json(catalogue())
    contenus["ressources.json"] = _json(ressources())
    return contenus


def _json(valeur: Any) -> str:
    return json.dumps(valeur, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def _normaliser(texte: str) -> str:
    """Rend la comparaison indifférente aux fins de ligne (dépôt en CRLF)."""
    return texte.replace("\r\n", "\n")


def ecrire(dossier: Path) -> list[str]:
    """Écrit les fichiers générés ; retourne les chemins relatifs écrits."""
    ecrits = []
    for chemin, contenu in sorted(fichiers().items()):
        cible = dossier / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu.encode("utf-8"))
        ecrits.append(chemin)
    return ecrits


def ecarts(dossier: Path) -> list[str]:
    """Chemins dont le fichier publié manque ou diffère du code."""
    resultat = []
    for chemin, contenu in sorted(fichiers().items()):
        cible = dossier / chemin
        if (
            not cible.is_file()
            or _normaliser(cible.read_text(encoding="utf-8")) != contenu
        ):
            resultat.append(chemin)
    return resultat


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    dossier = Path("contracts")
    if "--verifier" in arguments:
        differents = ecarts(dossier)
        for chemin in differents:
            print(f"écart : {dossier / chemin}")
        if differents:
            print("Régénérez avec : python -m aiematour.common.contrats")
            return 1
        print("contracts/ est à jour.")
        return 0
    ecrits = ecrire(dossier)
    print(f"{len(ecrits)} fichiers écrits dans {dossier}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

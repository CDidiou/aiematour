"""Serveur solo : ``aiematour-serveur-solo`` ou ``python -m aiematour.server.solo``.

Petit programme à lancer à la main avant le client. Il démarre le serveur de
parties en écoute sur la boucle locale (``127.0.0.1``), ou sur le réseau local
avec ``--reseau`` (client sur un autre appareil, un téléphone par exemple). Il
affiche l'adresse et le port à saisir dans le client, puis garde sa fenêtre de
console ouverte : la fermer (ou Ctrl+C) arrête le serveur.

Le serveur s'arrête aussi de lui-même après une période sans aucune connexion
(60 minutes par défaut) : un serveur oublié ne reste pas actif indéfiniment.
"""

from __future__ import annotations

import argparse
import asyncio
import errno
import logging
import socket
import sys
from collections.abc import Sequence
from pathlib import Path

from aiematour.server.cli import servir_config
from aiematour.server.config_server import (
    ConfigServeur,
    ConfigurationFonctionnalites,
    ConfigurationReseau,
    charger_config_serveur,
)
from aiematour.server.websocket_server import RAISON_DUREE_MAX, RAISON_INACTIVITE

HOTE_SOLO = "127.0.0.1"
HOTE_RESEAU = "0.0.0.0"
PORT_SOLO_PAR_DEFAUT = 8766  # distinct du port LAN (8765) : voir decisions.md
INACTIVITE_SOLO_MIN = 60
CODE_SORTIE_CONFIGURATION = 2
CODE_SORTIE_ERREUR = 1


def _minutes(texte: str) -> int:
    valeur = int(texte)
    if valeur < 1:
        raise argparse.ArgumentTypeError("doit être d'au moins 1 minute")
    return valeur


def lire_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="aiematour-serveur-solo",
        description="Serveur de parties pour jouer seul contre l'IA.",
    )
    parser.add_argument(
        "--reseau",
        action="store_true",
        help=(
            "accepter les connexions du réseau local (téléphone, autre PC) ; "
            "par défaut, cette machine seulement"
        ),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help=(
            f"port d'écoute (défaut {PORT_SOLO_PAR_DEFAUT}, ou un port libre s'il est "
            "occupé) ; 0 : port libre choisi par le système"
        ),
    )
    parser.add_argument(
        "--inactivite-min",
        type=_minutes,
        default=None,
        help=f"arrêt après N minutes sans connexion (défaut {INACTIVITE_SOLO_MIN})",
    )
    parser.add_argument(
        "--duree-max-min",
        type=_minutes,
        default=None,
        help="durée de vie maximale en minutes (défaut : aucune limite)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="fichier de configuration du serveur (YAML), facultatif",
    )
    parser.add_argument(
        "--sans-pause",
        action="store_true",
        help="ne pas attendre une touche avant de fermer la fenêtre après un arrêt",
    )
    return parser.parse_args(argv)


def configuration_solo(
    *,
    port: int,
    inactivite_min: int | None = None,
    duree_max_min: int | None = None,
    config_path: Path | None = None,
    reseau_local: bool = False,
) -> ConfigServeur:
    """Configuration du serveur solo : écoute, arrêt sur inactivité.

    L'adresse d'écoute est la boucle locale, sauf demande explicite
    (``reseau_local``) ; le fichier de configuration ne la change pas. Une limite donnée par le fichier est conservée
    sauf si la ligne de commande en donne une autre.
    """
    base = charger_config_serveur(config_path) if config_path else ConfigServeur()
    reseau = ConfigurationReseau.model_validate(
        {
            **base.network.model_dump(),
            "address": HOTE_RESEAU if reseau_local else HOTE_SOLO,
            "port": port,
        }
    )
    limites = {
        "idle_shutdown_min": inactivite_min
        or base.features.idle_shutdown_min
        or INACTIVITE_SOLO_MIN,
        "max_lifetime_min": duree_max_min or base.features.max_lifetime_min,
    }
    fonctionnalites = ConfigurationFonctionnalites.model_validate(
        {**base.features.model_dump(), **limites}
    )
    return ConfigServeur.model_validate(
        {
            **base.model_dump(),
            "network": reseau.model_dump(),
            "features": fonctionnalites.model_dump(),
        }
    )


def _duree(minutes: int | None) -> str:
    return f"{minutes} minute{'s' if minutes != 1 else ''}"


def adresse_reseau_local() -> str | None:
    """Adresse IPv4 de cette machine sur le réseau local, ``None`` si inconnue."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonde:
            # En UDP, ``connect`` n'émet rien : il choisit seulement l'interface.
            sonde.connect(("192.0.2.1", 9))
            adresse = str(sonde.getsockname()[0])
    except OSError:
        return None
    return None if adresse.startswith(("0.", "127.")) else adresse


def bandeau(
    adresse: str,
    port: int,
    *,
    inactivite_min: int | None,
    port_habituel_occupe: bool = False,
) -> str:
    """Texte affiché une fois le serveur prêt : ce que le joueur doit saisir."""
    lignes = ["", "La Bataille des Tours - serveur solo", ""]
    if port_habituel_occupe:
        lignes += [
            (
                f"Le port habituel {PORT_SOLO_PAR_DEFAUT} est déjà utilisé : "
                "un autre port libre a été choisi."
            ),
            "",
        ]
    lignes += [
        f"  Adresse : {adresse}",
        f"  Port    : {port}",
        "",
        "Saisissez ces informations dans le client, puis choisissez le solo.",
        "Fermez cette fenêtre ou appuyez sur Ctrl+C pour arrêter le serveur.",
    ]
    if inactivite_min is not None:
        lignes.append(
            f"(Arrêt automatique après {_duree(inactivite_min)} sans connexion.)"
        )
    lignes.append("")
    return "\n".join(lignes)


def message_arret(raison: str | None, config: ConfigServeur) -> str:
    if raison == RAISON_INACTIVITE:
        minutes = config.features.idle_shutdown_min
        return f"Le serveur s'est arrêté : aucune connexion depuis {_duree(minutes)}."
    if raison == RAISON_DUREE_MAX:
        minutes = config.features.max_lifetime_min
        return f"Le serveur s'est arrêté : durée de vie maximale atteinte ({_duree(minutes)})."
    return "Serveur arrêté."


def _est_port_occupe(erreur: OSError) -> bool:
    return erreur.errno == errno.EADDRINUSE


def main(argv: Sequence[str] | None = None) -> int:
    args = lire_arguments(argv)
    logging.basicConfig(level=logging.WARNING)
    port = PORT_SOLO_PAR_DEFAUT if args.port is None else args.port
    port_habituel_occupe = False
    try:
        while True:
            config = configuration_solo(
                port=port,
                inactivite_min=args.inactivite_min,
                duree_max_min=args.duree_max_min,
                config_path=args.config,
                reseau_local=args.reseau,
            )

            def afficher(
                adresse: str,
                port_reel: int,
                config: ConfigServeur = config,
                occupe: bool = port_habituel_occupe,
            ) -> None:
                if adresse == HOTE_RESEAU:
                    adresse = adresse_reseau_local() or (
                        "adresse IP de ce PC (voir ipconfig ou ip addr)"
                    )
                print(
                    bandeau(
                        adresse,
                        port_reel,
                        inactivite_min=config.features.idle_shutdown_min,
                        port_habituel_occupe=occupe,
                    ),
                    flush=True,
                )

            try:
                raison = asyncio.run(servir_config(config, pret=afficher))
                break
            except OSError as erreur:
                # Seul le port par défaut est remplacé : un port demandé
                # explicitement et occupé reste une erreur.
                if _est_port_occupe(erreur) and args.port is None and port != 0:
                    port, port_habituel_occupe = 0, True
                    continue
                raise
    except KeyboardInterrupt:
        print("\nServeur arrêté.", flush=True)
        return 0
    except (FileNotFoundError, ValueError, TypeError) as erreur:
        print(f"Configuration du serveur invalide : {erreur}", file=sys.stderr)
        return CODE_SORTIE_CONFIGURATION
    except OSError as erreur:
        print(
            f"Impossible de démarrer le serveur sur le port {port} : {erreur}",
            file=sys.stderr,
        )
        return CODE_SORTIE_ERREUR

    print(message_arret(raison, config), flush=True)
    if raison is not None and not args.sans_pause and sys.stdin.isatty():
        input("Appuyez sur Entrée pour fermer cette fenêtre.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

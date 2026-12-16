"""Point d'entrée du serveur : ``aiematour-serveur`` ou ``python -m aiematour.server``."""

from __future__ import annotations

import argparse
import asyncio
import logging
from collections.abc import Sequence
from pathlib import Path

from aiematour.server.config_server import (
    ConfigServeur,
    ConfigurationReseau,
    charger_config_serveur,
)
from aiematour.server.websocket_server import ServeurWebSocket

logger = logging.getLogger(__name__)
CONFIG_PAR_DEFAUT = Path("config/serveur.yaml")
CODE_SORTIE_CONFIGURATION = 2


def lire_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="aiematour-serveur")
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PAR_DEFAUT,
        help="fichier de configuration du serveur (YAML)",
    )
    parser.add_argument(
        "--host", default=None, help="adresse d'écoute (remplace network.address)"
    )
    parser.add_argument(
        "--port", type=int, default=None, help="port d'écoute (remplace network.port)"
    )
    return parser.parse_args(argv)


def _config_effective(
    config_path: Path, host: str | None, port: int | None
) -> ConfigServeur:
    """Charge la configuration puis applique les surcharges de la ligne de commande.

    Le fichier par défaut peut manquer (exécutable installé, serveur local lancé
    par le client) : les valeurs par défaut s'appliquent alors, avec un avertissement.
    Un fichier demandé explicitement et absent reste une erreur.
    """
    if config_path == CONFIG_PAR_DEFAUT and not config_path.is_file():
        logger.warning("%s introuvable : valeurs par défaut.", config_path)
        config = ConfigServeur()
    else:
        config = charger_config_serveur(config_path)
    surcharges: dict[str, str | int] = {}
    if host is not None:
        surcharges["address"] = host
    if port is not None:
        surcharges["port"] = port
    if not surcharges:
        return config
    reseau = ConfigurationReseau.model_validate(
        {**config.network.model_dump(), **surcharges}
    )
    return ConfigServeur.model_validate(
        {**config.model_dump(), "network": reseau.model_dump()}
    )


async def servir(
    config_path: Path, host: str | None = None, port: int | None = None
) -> None:
    """Démarre le transport WebSocket LAN et attend son arrêt."""
    config = _config_effective(config_path, host, port)
    serveur = ServeurWebSocket(
        host=config.network.address,
        port=config.network.port,
        triche_autorisee=config.features.cheat_mode,
        delai_reconnexion_s=config.features.reconnect_delay_s,
        nom_serveur=config.identity.name,
    )
    await serveur.demarrer()


def main(argv: Sequence[str] | None = None) -> int:
    args = lire_arguments(argv)
    logging.basicConfig(level=logging.INFO)
    try:
        surcharges = {
            nom: valeur
            for nom, valeur in (("host", args.host), ("port", args.port))
            if valeur is not None
        }
        asyncio.run(servir(args.config, **surcharges))
    except KeyboardInterrupt:
        logger.info("Arrêt demandé.")
    except (FileNotFoundError, ValueError) as erreur:
        logger.error("Configuration serveur invalide : %s", erreur)
        return CODE_SORTIE_CONFIGURATION
    return 0

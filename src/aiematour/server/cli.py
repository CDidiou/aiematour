"""Point d'entrée du serveur : ``aiematour-serveur`` ou ``python -m aiematour.server``."""
from __future__ import annotations

import argparse
import asyncio
import logging
from collections.abc import Sequence
from pathlib import Path

from aiematour.server.config_server import charger_config_serveur
from aiematour.server.serveur_websocket import ServeurWebSocket

logger = logging.getLogger(__name__)
CONFIG_PAR_DEFAUT = Path("config/serveur.yaml")
CODE_SORTIE_CONFIGURATION = 2


def lire_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="aiematour-serveur")
    parser.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT,
                        help="fichier de configuration du serveur (YAML)")
    return parser.parse_args(argv)


async def servir(config_path: Path) -> None:
    """Démarre le transport WebSocket LAN et attend son arrêt."""
    config = charger_config_serveur(config_path)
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
        asyncio.run(servir(args.config))
    except KeyboardInterrupt:
        logger.info("Arrêt demandé.")
    except (FileNotFoundError, ValueError) as erreur:
        logger.error("Configuration serveur invalide : %s", erreur)
        return CODE_SORTIE_CONFIGURATION
    return 0

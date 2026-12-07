# aiematour/server/cli.py
"""Point d'entrée du serveur : `aiematour-serveur` ou `python -m aiematour.server`."""

import argparse
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

CONFIG_PAR_DEFAUT = Path("config/serveur.yaml")


def lire_arguments(argv=None):
    parser = argparse.ArgumentParser(prog="aiematour-serveur")
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PAR_DEFAUT,
        help="fichier de configuration du serveur (YAML)",
    )
    return parser.parse_args(argv)


async def servir(config_path):
    """Démarre le serveur et tourne jusqu'à l'arrêt (étape 4)."""
    raise NotImplementedError("Serveur réseau : étape 4 du plan de migration.")


def main(argv=None):
    args = lire_arguments(argv)
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(
            servir(args.config)
        )  # servir: crée le GameManager, lance le GameLoop à 20Hz (tache asyncio), demarre server WebSocket
    except KeyboardInterrupt:
        logger.info("Arrêt demandé.")

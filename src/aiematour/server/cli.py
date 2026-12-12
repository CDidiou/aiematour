# aiematour/server/cli.py
"""Point d'entrée du serveur : `aiematour-serveur` ou `python -m aiematour.server`."""

import argparse
import asyncio
import logging
from collections.abc import Sequence
from pathlib import Path

logger = logging.getLogger(__name__)

CONFIG_PAR_DEFAUT = Path("config/config_server.yaml")

# Code de sortie lorsque la fonctionnalité demandée n'existe pas encore.
CODE_SORTIE_NON_IMPLEMENTE = 2


def lire_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="aiematour-serveur")
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PAR_DEFAUT,
        help="fichier de configuration du serveur (YAML)",
    )
    return parser.parse_args(argv)


async def servir(config_path: Path) -> None:
    """Démarre le serveur et tourne jusqu'à l'arrêt (étape 3 de docs/development/roadmap.md)."""
    raise NotImplementedError(
        "Serveur réseau : pas encore implémenté (étape 3 de docs/development/roadmap.md)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Lance le serveur et renvoie le code de sortie du processus."""
    args = lire_arguments(argv)
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(
            servir(args.config)
        )  # servir: crée le GameManager, lance le GameLoop à 20Hz (tache asyncio), demarre server WebSocket
    except NotImplementedError as erreur:
        logger.error("%s", erreur)
        return CODE_SORTIE_NON_IMPLEMENTE
    except KeyboardInterrupt:
        logger.info("Arrêt demandé.")
    return 0

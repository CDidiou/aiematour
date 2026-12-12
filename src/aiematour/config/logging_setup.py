from __future__ import annotations

import logging
import sys

from aiematour.config.config_models import LoggingSettings

FORMATS = {
    "simple": "%(levelname)s: %(message)s",
    "standard": ("%(asctime)s - %(levelname)s - %(name)s - %(message)s"),
    "detailed": (
        "%(asctime)s - %(levelname)s [%(name)s] %(filename)s:%(lineno)d - %(message)s"
    ),
}


def configure_logging(config: LoggingSettings) -> None:
    """Configure le système de journalisation."""

    root_logger = logging.getLogger()

    # Nettoyage des handlers existants.
    # Cette fonction suppose que l'application possède le logger racine.
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()

    # Désactivation du logging.
    if not config.enabled:
        root_logger.setLevel(logging.CRITICAL + 1)
        return

    # Niveau de journalisation.
    level = getattr(logging, config.level)

    # Formatter.
    formatter = logging.Formatter(FORMATS[config.format])

    # Création du handler.
    if config.output == "console":
        handler = logging.StreamHandler(sys.stderr)

    elif config.output == "file":
        config.file.parent.mkdir(parents=True, exist_ok=True)

        handler = logging.FileHandler(
            config.file,
            encoding="utf-8",
        )

    else:
        raise ValueError(f"Destination de logging invalide : {config.output}")

    handler.setLevel(level)
    handler.setFormatter(formatter)

    # Configuration du logger racine.
    root_logger.setLevel(level)
    root_logger.addHandler(handler)

"""Journalisation du serveur, réglée par la section ``logging`` de ``serveur.yaml``."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from aiematour.server.config_server import ConfigurationJournal

FORMATS = {
    "simple": "%(levelname)s: %(message)s",
    "standard": "%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    "detailed": (
        "%(asctime)s - %(levelname)s [%(name)s] %(filename)s:%(lineno)d - %(message)s"
    ),
}

# Seul le gestionnaire posé ici est remplacé : ceux d'un hôte (pytest) restent.
_handler: logging.Handler | None = None


def configurer_journal(config: ConfigurationJournal) -> None:
    """Applique la configuration au journal racine ; peut être rappelée."""
    global _handler

    handler: logging.Handler
    if not config.enabled:
        handler = logging.NullHandler()
    elif config.output == "console":
        handler = logging.StreamHandler(sys.stderr)
    else:
        chemin = Path(config.file)
        try:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(chemin, encoding="utf-8")
        except OSError as erreur:
            raise ValueError(f"Fichier journal inutilisable : {erreur}") from erreur
    handler.setFormatter(logging.Formatter(FORMATS[config.format]))

    racine = logging.getLogger()
    if _handler is not None:
        racine.removeHandler(_handler)
        _handler.close()
    _handler = handler
    racine.addHandler(handler)
    racine.setLevel(config.level if config.enabled else logging.CRITICAL + 1)
    # En DEBUG, websockets recopie chaque message reçu, code d'accès compris.
    logging.getLogger("websockets").setLevel(
        max(logging.INFO, racine.getEffectiveLevel())
    )

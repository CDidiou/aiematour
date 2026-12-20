"""Point d'entrée du client : l'application Pygame (menu, salon, partie).

Une seule fenêtre et un seul processus portent tout le parcours du joueur.
Dans l'exécutable PyInstaller, ``--aiematour-serveur`` lance le serveur de
parties (voir ``client/local_server.py``) : les autres arguments sont ceux de
``aiematour-serveur``. Ce chemin disparaît avec le retrait de l'hébergement par
le client (étape 3).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

MARQUEUR_SERVEUR = "--aiematour-serveur"  # identique à client/local_server.py


def _lancer_serveur(arguments: Sequence[str]) -> int:
    from aiematour.server.cli import main as lancer_serveur

    return lancer_serveur(arguments)


def main(argv: Sequence[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv

    if MARQUEUR_SERVEUR in argv:
        raise SystemExit(_lancer_serveur([a for a in argv if a != MARQUEUR_SERVEUR]))
    from aiematour.client.application import main as lancer_application

    lancer_application()


if __name__ == "__main__":
    main()

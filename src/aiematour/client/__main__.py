"""Point d'entrée du client : menu, ou jeu seul si ``--aiematour-jeu``.

Dans l'exécutable PyInstaller, le menu relance ce même exécutable avec
``--aiematour-jeu`` pour lancer la partie dans un processus séparé. Sans cet
aiguillage, le programme rouvrirait un menu à la place du jeu.

De même, ``--aiematour-serveur`` lance le serveur de parties (voir
``client/serveur_local.py``) : les autres arguments sont ceux de
``aiematour-serveur``.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

MARQUEUR_JEU = "--aiematour-jeu"
MARQUEUR_SERVEUR = "--aiematour-serveur"  # identique à client/serveur_local.py


def _lancer_serveur(arguments: Sequence[str]) -> int:
    from aiematour.server.cli import main as lancer_serveur

    return lancer_serveur(arguments)


def _lancer_jeu(arguments: Sequence[str]) -> None:
    from aiematour.client.game import main as lancer_partie
    from aiematour.server.moteur.rules import NIVEAUX

    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", choices=NIVEAUX.keys(), default="normal")
    options = parser.parse_args(arguments)
    lancer_partie(difficulte=options.difficulty)


def main(argv: Sequence[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv

    if MARQUEUR_SERVEUR in argv:
        raise SystemExit(_lancer_serveur([a for a in argv if a != MARQUEUR_SERVEUR]))
    if MARQUEUR_JEU in argv:
        _lancer_jeu([a for a in argv if a != MARQUEUR_JEU])
    else:
        from aiematour.client.menu.menu import main as lancer_menu

        lancer_menu()


if __name__ == "__main__":
    main()

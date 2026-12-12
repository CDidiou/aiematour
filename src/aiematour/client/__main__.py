"""Point d'entrée du client : menu, ou jeu seul si ``--aiematour-jeu``.

Dans l'exécutable PyInstaller, le menu relance ce même exécutable avec
``--aiematour-jeu`` pour lancer la partie dans un processus séparé. Sans cet
aiguillage, le programme rouvrirait un menu à la place du jeu.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

MARQUEUR_JEU = "--aiematour-jeu"


def _lancer_jeu(arguments: Sequence[str]) -> None:
    import importlib.util

    print("SPEC JEU =", importlib.util.find_spec("aiematour.client.jeu"), flush=True)
    from aiematour.client.jeu import main as lancer_partie
    from aiematour.server.moteur.regles import NIVEAUX

    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", choices=NIVEAUX.keys(), default="normal")
    options = parser.parse_args(arguments)
    lancer_partie(difficulte=options.difficulty)


def main(argv: Sequence[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv

    if MARQUEUR_JEU in argv:
        _lancer_jeu([a for a in argv if a != MARQUEUR_JEU])
    else:
        from aiematour.client.menu.menu import main as lancer_menu

        lancer_menu()


if __name__ == "__main__":
    main()

"""Point d'entrée du client : menu, ou jeu seul si ``--aiematour-jeu``.

Dans l'exécutable PyInstaller, le menu relance ce même exécutable avec
``--aiematour-jeu`` pour lancer la partie dans un processus séparé. Sans cet
aiguillage, le programme rouvrirait un menu à la place du jeu.

De même, ``--aiematour-serveur`` lance le serveur de parties (voir
``client/local_server.py``) : les autres arguments sont ceux de
``aiematour-serveur``.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

MARQUEUR_JEU = "--aiematour-jeu"
MARQUEUR_SERVEUR = "--aiematour-serveur"  # identique à client/local_server.py


def _lancer_serveur(arguments: Sequence[str]) -> int:
    from aiematour.server.cli import main as lancer_serveur

    return lancer_serveur(arguments)


def _lancer_jeu(arguments: Sequence[str]) -> None:
    from aiematour.client.game import main as lancer_partie
    from aiematour.server.engine.rules import NIVEAUX

    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", choices=NIVEAUX.keys(), default="normal")
    parser.add_argument(
        "--mode", choices=("solo", "heberger", "rejoindre"), default="solo"
    )
    parser.add_argument("--pseudo", help="pseudo du joueur (duel)")
    parser.add_argument("--hote", help="adresse de l'hôte à rejoindre (duel)")
    parser.add_argument("--port", type=int, help="port du serveur (duel)")
    options = parser.parse_args(arguments)
    if options.mode == "solo" and not options.hote:
        # Compatibilité historique : appel direct sans serveur réseau.
        lancer_partie(difficulte=options.difficulty)
        return
    if options.mode == "rejoindre" and not options.hote:
        parser.error("--mode rejoindre demande --hote")
    from aiematour.client.duel_app import main_duel

    pseudo = options.pseudo or ("Hôte" if options.mode == "heberger" else "Invité")
    main_duel(
        options.mode,
        pseudo,
        hote=options.hote,
        port=options.port,
        difficulte=options.difficulty,
    )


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

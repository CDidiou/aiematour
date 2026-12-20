"""Point d'entrée du client : l'application Pygame (menu, salon, partie).

Une seule fenêtre et un seul processus portent tout le parcours du joueur. Le
client ne lance aucun serveur : il se connecte à l'adresse et au port saisis
(``aiematour-serveur-solo`` pour le solo, ``aiematour-serveur`` pour le duel).
"""

from __future__ import annotations


def main() -> None:
    from aiematour.client.application import main as lancer_application

    lancer_application()


if __name__ == "__main__":
    main()

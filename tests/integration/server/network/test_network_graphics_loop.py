"""La vraie boucle graphique (contrôles, mise à jour, rendu) jouant un duel par le réseau.

Critère de sortie de l'étape 1 : le duel utilise l'adaptateur réseau, avec les
mêmes contrôles et le même rendu que le solo. Ici une boucle graphique minimale
(contrôles, mise à jour du client, rendu : celle d'``EcranSession``) tourne sans
fenêtre réelle (pilotes SDL factices), dans un fil, sur un ``PartieReseau``
branché au vrai serveur ; le test, dans la boucle d'événements, joue le rôle du
serveur (``banc.avancer``) et de la souris du joueur.
"""

import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from test_network_game_live import lancer
from tests.support.network.ws_bench import (  # noqa: F401  (fixture « banc »)
    POSE_A,
    serveur_banc,
)

from aiematour.client.controls import traiter_evenements
from aiematour.client.display import dessiner
from aiematour.client.game_client import EtatConnexion
from aiematour.client.layout import GameLayout
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN

LAYOUT = GameLayout.creer()

# Un contrôleur sans fenêtre : la souris est déjà en coordonnées logiques
# (``Resolution.souris`` a ses propres tests) ; l'écran réel ne sert qu'au
# redimensionnement.
RESOLUTION = SimpleNamespace(
    souris=lambda position: position, actualiser=lambda ecran: None
)


def boucle(ecran, surface, polices, client) -> None:
    """Contrôles, mise à jour du client puis rendu, jusqu'à la demande de sortie."""
    choisi, en_cours = 0, True
    while en_cours:
        vue = client.vue()
        en_cours, choisi, _ = traiter_evenements(
            pygame.event.get(),
            client,
            RESOLUTION,
            choisi,
            ecran,
            mon_camp=vue.mon_camp if vue is not None else Camp.A,
        )
        client.mettre_a_jour(1 / 60)
        vue = client.vue()
        if vue is not None:
            dessiner(surface, polices, vue, choisi, {})
        pygame.time.wait(16)


def jouer(client, resultat: dict) -> None:
    """Corps du fil graphique : fenêtre factice, boucle, puis capture du rendu."""
    pygame.init()
    pygame.font.init()
    ecran = pygame.display.set_mode((LAYOUT.largeur, LAYOUT.hauteur))
    surface = pygame.Surface((LAYOUT.largeur, LAYOUT.hauteur))
    polices = (pygame.font.Font(None, 16), pygame.font.Font(None, 36))
    pygame.time.set_timer(pygame.QUIT, 15000, loops=1)  # garde-fou
    try:
        resultat["demarre"] = True
        boucle(ecran, surface, polices, client)
        couleurs = {
            surface.get_at((x, y))[:3]
            for x in range(0, LAYOUT.largeur, 40)
            for y in range(0, LAYOUT.hauteur, 40)
        }
        resultat["couleurs"] = len(couleurs)
    finally:
        pygame.quit()


async def test_un_clic_dans_la_boucle_pose_un_soldat_sur_le_serveur_et_l_ecran_se_dessine(
    banc,
):
    client, _alice, session = await lancer(banc)
    resultat: dict = {}
    fil = asyncio.create_task(asyncio.to_thread(jouer, client, resultat))
    try:
        for _ in range(500):  # la boucle graphique a démarré
            if resultat.get("demarre"):
                break
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.2)
        # Bob joue le camp B : il voit le terrain retourné, son côté est en bas.
        # Le clic est en coordonnées logiques de l'écran : POSE_A est un point du
        # terrain tel que Bob le voit, donc dans le repère local du terrain.
        clic_logique = (LAYOUT.terrain.x + POSE_A[0], LAYOUT.terrain.y + POSE_A[1])
        pygame.event.post(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=clic_logique)
        )
        for _ in range(300):  # le serveur juge la pose au tick suivant
            await banc.avancer()
            await asyncio.sleep(0.01)
            if any(s.camp is Camp.B for s in session.partie.soldats):
                break
        await asyncio.sleep(0.3)  # le snapshot revient, le tampon l'affiche
    finally:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        await asyncio.wait_for(fil, timeout=10)
        client.fermer()

    posés = [s for s in session.partie.soldats if s.camp is Camp.B]
    assert [s.perso.nom for s in posés] == [
        PERSONNAGES[0].nom
    ]  # une seule pose, côté serveur
    # Bob voit le terrain retourné : le point cliqué est tourné de 180° dans le monde.
    # (le soldat avance dès qu'il est posé : seule l'ordonnée de départ est approchée)
    assert posés[0].x == pytest.approx(LARGEUR_TERRAIN - 1 - POSE_A[0], abs=1)
    assert posés[0].y == pytest.approx(HAUTEUR_TERRAIN - 1 - POSE_A[1], abs=40)
    assert resultat["couleurs"] > 3  # le terrain, le panneau et le soldat sont dessinés
    assert client.connexion.etat is EtatConnexion.FERMEE

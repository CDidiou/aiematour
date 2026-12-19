"""La vraie boucle graphique (contrôles, mise à jour, rendu) jouant un duel par le réseau.

Critère de sortie de l'étape 1 : le duel utilise l'adaptateur réseau, avec les
mêmes contrôles et le même rendu que le solo. Ici ``executer_boucle`` tourne
sans fenêtre réelle (pilotes SDL factices), dans un fil, sur un ``PartieReseau``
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
from tests.support.network.ws_bench import POSE_B, serveur_banc  # noqa: F401  (fixture « banc »)

from aiematour.client.game import executer_boucle
from aiematour.client.game_client import EtatConnexion
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.terrain import HAUTEUR_PANNEAU, HAUTEUR_TERRAIN, LARGEUR_TERRAIN

RESSOURCES = SimpleNamespace(theme=SimpleNamespace(sons={}))


def jouer(client, resultat: dict) -> None:
    """Corps du fil graphique : fenêtre factice, boucle, puis capture du rendu."""
    pygame.init()
    pygame.font.init()
    hauteur = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU
    ecran = pygame.display.set_mode((LARGEUR_TERRAIN, hauteur))
    surface = pygame.Surface((LARGEUR_TERRAIN, hauteur))
    polices = (pygame.font.Font(None, 16), pygame.font.Font(None, 36))
    pygame.time.set_timer(pygame.QUIT, 15000, loops=1)  # garde-fou
    try:
        resultat["demarre"] = True
        executer_boucle(ecran, surface, polices, {}, client, RESSOURCES)
        couleurs = {
            surface.get_at((x, y))[:3]
            for x in range(0, LARGEUR_TERRAIN, 40)
            for y in range(0, hauteur, 40)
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
        pygame.event.post(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=POSE_B)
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
    assert resultat["couleurs"] > 3  # le terrain, le panneau et le soldat sont dessinés
    assert client.connexion.etat is EtatConnexion.FERMEE

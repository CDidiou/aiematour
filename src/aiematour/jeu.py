"""La fenêtre pygame : dessin et clics."""

import os
import pygame

import argparse
import logging
from aiematour import resolution
from pathlib import Path

import ctypes
from ctypes import wintypes

from aiematour.config import app_config, logging_setup
from aiematour.personnages import PERSONNAGES
from aiematour.regles import (
    LARGEUR_MIN,
    HAUTEUR_MIN,
    LARGEUR_BASE,
    HAUTEUR_BASE,
    HAUTEUR_TERRAIN,
    MILIEU,
    CENTRE_X,
    HAUTEUR_PANNEAU,
    REGLES_DECOUVERTE,
    REGLES_FACILE,
    REGLES_NORMAL,
    REGLES_DIFFICILE,
    REGLES_EXPERT,
    REGLES_CHEAT,
    NIVEAUX,
    Partie,
)

from aiematour.resolution import Resolution


log = logging.getLogger(__name__)

BLANC, NOIR = (255, 255, 255), (20, 20, 20)
BLEU, ROUGE = (50, 110, 230), (220, 60, 60)


def trouver_grand_ecran():
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG),
            ("top", wintypes.LONG),
            ("right", wintypes.LONG),
            ("bottom", wintypes.LONG),
        ]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", RECT),
            ("rcWork", RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    moniteurs = []

    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(RECT),
        wintypes.LPARAM,
    )

    def callback(hmonitor, hdc, rect, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)

        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcWork

            largeur = r.right - r.left
            hauteur = r.bottom - r.top

            moniteurs.append(
                {
                    "x": r.left,
                    "y": r.top,
                    "largeur": largeur,
                    "hauteur": hauteur,
                    "surface": largeur * hauteur,
                }
            )

        return True

    user32.GetMonitorInfoW.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(MONITORINFO),
    ]
    user32.GetMonitorInfoW.restype = wintypes.BOOL

    user32.EnumDisplayMonitors.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        callback_type,
        wintypes.LPARAM,
    ]
    user32.EnumDisplayMonitors.restype = wintypes.BOOL

    callback_ref = callback_type(callback)

    if not user32.EnumDisplayMonitors(None, None, callback_ref, 0):
        raise ctypes.WinError(ctypes.get_last_error())

    if not moniteurs:
        raise RuntimeError("Aucun écran détecté")

    return max(moniteurs, key=lambda m: m["surface"])


# Évite un positionnement initial incorrect de la fenêtre SDL sous Windows
# os.environ["SDL_VIDEO_WINDOW_POS"] = "100,100"

# Position initiale fiable pour SDL
os.environ["SDL_VIDEO_WINDOW_POS"] = "100,100"

pygame.init()

# Détecter le plus grand écran
ecran_cible = trouver_grand_ecran()

print("Grand écran détecté :", ecran_cible)

# Dimensions disponibles
largeur = max(LARGEUR_BASE, LARGEUR_MIN)
hauteur = max(HAUTEUR_BASE, HAUTEUR_MIN)

# Garder une marge pour les bordures et la barre de titre
largeur = min(largeur, ecran_cible["largeur"] - 40)
hauteur = min(hauteur, ecran_cible["hauteur"] - 80)

# Créer la fenêtre
ecran = pygame.display.set_mode((largeur, hauteur), pygame.RESIZABLE)

pygame.display.set_caption("La Bataille des Tours")

# Centrer la fenêtre sur le grand écran
x = ecran_cible["x"] + (ecran_cible["largeur"] - largeur) // 2

y = ecran_cible["y"] + (ecran_cible["hauteur"] - hauteur) // 2

# Déplacer la fenêtre Windows
user32 = ctypes.WinDLL("user32", use_last_error=True)

user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL

hwnd = pygame.display.get_wm_info()["window"]

SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

if not user32.SetWindowPos(
    hwnd, None, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
):
    raise ctypes.WinError(ctypes.get_last_error())


def rectangle_carte(index):
    marge = 3
    nombre = len(PERSONNAGES)

    largeur_carte = (LARGEUR_BASE - 2 * marge) // nombre

    return pygame.Rect(
        marge + index * largeur_carte,
        HAUTEUR_TERRAIN + 32,
        largeur_carte - 6,
        70,
    )


def rectangle_energie():
    marge = 10
    return pygame.Rect(
        marge,
        HAUTEUR_TERRAIN + 8,
        LARGEUR_BASE - 2 * marge,
        18,
    )


def dessiner_victoire(ecran, polices):
    petite, grande = polices

    centre_x = LARGEUR_BASE // 2
    centre_y = HAUTEUR_TERRAIN // 2

    largeur = min(400, LARGEUR_BASE - 40)
    hauteur = 140

    zone = pygame.Rect(
        centre_x - largeur // 2,
        centre_y - hauteur // 2,
        largeur,
        hauteur,
    )

    pygame.draw.rect(ecran, NOIR, zone, border_radius=12)

    texte(
        ecran,
        grande,
        "VICTOIRE !",
        centre_x,
        centre_y - 25,
        (255, 220, 0),
    )

    texte(
        ecran,
        petite,
        "Espace : rejouer    Échap : quitter",
        centre_x,
        centre_y + 30,
    )


def dessiner_portee(ecran, x, y, rayon, couleur):
    surface = pygame.Surface((rayon * 2, rayon * 2), pygame.SRCALPHA)

    pygame.draw.circle(surface, (*couleur, 45), (rayon, rayon), rayon)

    pygame.draw.circle(surface, (*couleur, 120), (rayon, rayon), rayon, 2)

    ecran.blit(surface, (int(x - rayon), int(y - rayon)))


def charger_images(dossier):
    """Charge les PNG présents. Un personnage sans image garde sa couleur."""
    images = {}
    for p in PERSONNAGES:
        chemin = dossier / p.image
        if not chemin.is_file():
            log.warning("Image absente : %s", chemin)
            continue
        try:
            images[p.nom] = pygame.image.load(str(chemin)).convert_alpha()
        except pygame.error as erreur:
            log.error("Image illisible %s : %s", chemin, erreur)
        else:
            log.debug("Image chargée : %s", chemin)
    return images


def afficher_image(ecran, image, centre, taille):
    """Dessine l'image dans un carré de côté `taille`, sans la déformer."""
    echelle = taille / max(image.get_size())
    dimensions = [max(1, round(c * echelle)) for c in image.get_size()]
    reduite = pygame.transform.smoothscale(image, dimensions)
    ecran.blit(reduite, reduite.get_rect(center=centre))


def texte(ecran, police, contenu, x, y, couleur=BLANC):
    image = police.render(contenu, True, couleur)
    ecran.blit(image, image.get_rect(center=(x, y)))


def barre_vie(ecran, objet, largeur, y):
    x = objet.x - largeur / 2

    pygame.draw.rect(ecran, NOIR, (x, y, largeur, 6))

    ratio = 0
    if objet.pv_max > 0:
        ratio = max(0, min(1, objet.pv / objet.pv_max))

    couleur = BLEU if objet.camp == "joueur" else ROUGE

    pygame.draw.rect(
        ecran,
        couleur,
        (x, y, largeur * ratio, 6),
    )


def dessiner(ecran, polices, partie, choisi, images):
    petite, grande = polices
    ecran.fill((90, 160, 80))
    pygame.draw.rect(ecran, (70, 150, 210), (0, MILIEU - 8, LARGEUR_BASE, 16))

    for tour in partie.tours:
        couleur = BLEU if tour.camp == "joueur" else ROUGE
        if not tour.vivant:
            couleur = (80, 80, 80)

        if tour.vivant:
            dessiner_portee(
                ecran,
                tour.x,
                tour.y,
                partie.regles.portee_tour,
                couleur,
            )

        pygame.draw.rect(
            ecran,
            couleur,
            (tour.x - tour.rayon, tour.y - tour.rayon, 2 * tour.rayon, 2 * tour.rayon),
            border_radius=8,
        )
        # créneaux
        rayon = tour.rayon
        for dx in (-rayon, -rayon // 3, rayon // 3):
            pygame.draw.rect(
                ecran,
                couleur,
                (tour.x + dx, tour.y - rayon - 12, rayon * 2 // 3, 14),
            )
        if tour.vivant:
            barre_vie(ecran, tour, rayon * 2, tour.y + rayon + 5)

    for s in partie.soldats:
        centre = (int(s.x), int(s.y))
        dessiner_portee(
            ecran,
            s.x,
            s.y,
            s.perso.portee,
            BLEU if s.camp == "joueur" else ROUGE,
        )
        pygame.draw.circle(
            ecran, BLEU if s.camp == "joueur" else ROUGE, centre, s.rayon + 3
        )
        if s.perso.nom in images:
            # Le cercle bleu ou rouge indique le camp.
            afficher_image(ecran, images[s.perso.nom], centre, s.rayon * 2 + 4)
            pygame.draw.circle(
                ecran, BLEU if s.camp == "joueur" else ROUGE, centre, s.rayon + 4, 3
            )
        else:
            pygame.draw.circle(ecran, s.perso.couleur, centre, s.rayon)
            texte(ecran, grande, s.perso.nom[0], *centre)
        barre_vie(ecran, s, 34, s.y - 28)

    for depart, arrivee, _, camp in partie.tirs:
        couleur = BLEU if camp == "joueur" else ROUGE
        pygame.draw.line(ecran, couleur, depart, arrivee, 3)

    # Panneau du bas : énergie et cartes
    pygame.draw.rect(
        ecran, (40, 40, 55), (0, HAUTEUR_TERRAIN, LARGEUR_BASE, HAUTEUR_PANNEAU)
    )
    zone_energie = rectangle_energie()
    pygame.draw.rect(
        ecran,
        (200, 70, 210),
        (
            zone_energie.x,
            zone_energie.y,
            zone_energie.width * partie.energie / partie.regles.energie_max,
            zone_energie.height,
        ),
    )
    texte(
        ecran,
        petite,
        f"Énergie {int(partie.energie)}/{partie.regles.energie_max}",
        CENTRE_X,
        HAUTEUR_TERRAIN + 17,
    )

    for i, p in enumerate(PERSONNAGES):
        carte = rectangle_carte(i)
        pygame.draw.rect(ecran, p.couleur, carte, border_radius=6)

        if i == choisi:
            pygame.draw.rect(ecran, (255, 230, 0), carte, 4, border_radius=6)
        cout = partie.cout_personnage(p)
        if p.nom in images:
            texte(ecran, petite, p.nom, carte.centerx, carte.y + 10)
            afficher_image(ecran, images[p.nom], (carte.centerx, carte.y + 37), 38)
            texte(
                ecran, petite, f"{i + 1} - Coût {cout:g}", carte.centerx, carte.y + 61
            )
        else:
            texte(ecran, petite, p.nom, carte.centerx, carte.y + 18)
            texte(ecran, petite, f"Coût {cout:g}", carte.centerx, carte.y + 40)
            texte(ecran, petite, f"Touche {i + 1}", carte.centerx, carte.y + 58)

    p = PERSONNAGES[choisi]
    texte(
        ecran,
        petite,
        f"{p.nom} : fort contre {p.fort_contre}, faible contre {p.faible_contre}",
        CENTRE_X,
        HAUTEUR_TERRAIN + 117,
    )

    if partie.victoire:
        dessiner_victoire(ecran, polices)


def main(difficulte="normal"):
    log.info("Difficulté reçue : %s", difficulte)
    config = app_config.load_config()
    logging_setup.configure_logging(config.logging)

    # Vérification de la clé
    cheat_actif = (
        config.cheat_keys.cheatkey is not None and config.cheat_keys.cheatkey == "Domi"
    )

    if cheat_actif:
        log.warning("Mode triche activé")
        regles = REGLES_CHEAT
    else:
        log.info("Mode normal activé")
        regles = NIVEAUX.get(
            difficulte, REGLES_NORMAL
        )  # REGLES_DECOUVERTE, REGLES_FACILE, REGLES_NORMAL, REGLES_DIFFICILE, REGLES_EXPERT

    try:
        pygame.init()

        largeur = max(LARGEUR_BASE, LARGEUR_MIN)
        hauteur = max(HAUTEUR_BASE, HAUTEUR_MIN)

        ecran = pygame.display.set_mode(
            (largeur, hauteur),
            pygame.RESIZABLE | pygame.SHOWN,
        )

        pygame.display.set_caption("La Bataille des Tours")

        # Surface de dessin aux dimensions logiques
        surface_jeu = pygame.Surface((LARGEUR_BASE, HAUTEUR_BASE))

        resolution = Resolution(LARGEUR_BASE, HAUTEUR_BASE)

        polices = (
            pygame.font.Font(None, 20),
            pygame.font.Font(None, 36),
        )

        log.info(
            "base_dir: %s - resource_dir: %s",
            config.app.base_dir,
            config.resource.resource_dir,
        )

        images = charger_images(config.resource.resource_dir)
        horloge = pygame.time.Clock()

        partie = Partie(regles=regles)
        choisi = 0
        en_cours = True

        resolution.actualiser(ecran)
        # Premier dessin
        dessiner(surface_jeu, polices, partie, choisi, images)
        resolution.afficher(ecran, surface_jeu)
        pygame.display.flip()

        log.info("Début de la partie")

        while en_cours:
            dt = min(
                horloge.tick(60) / 1000, 0.05
            )  # tick(60) = 60 FPS = 16.67 ms par frame, dt = 0.01667 s

            for evenement in pygame.event.get():
                if evenement.type == pygame.QUIT:
                    en_cours = False

                elif evenement.type == pygame.KEYDOWN:
                    if evenement.key == pygame.K_ESCAPE:
                        en_cours = False

                    elif evenement.key == pygame.K_SPACE and partie.victoire:
                        partie = Partie(regles=regles)
                        log.info("Nouvelle partie")

                    elif pygame.K_1 <= evenement.key <= pygame.K_6:
                        index = evenement.key - pygame.K_1
                        if index < len(PERSONNAGES):
                            choisi = index

                elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
                    position = resolution.souris(evenement.pos)

                    # Le clic est en dehors de la zone de jeu
                    if position is None:
                        continue

                    x, y = position

                    # Sélection d'une carte
                    for i in range(len(PERSONNAGES)):
                        if rectangle_carte(i).collidepoint(position):
                            choisi = i
                            break

                    # Placement uniquement sur le terrain
                    else:
                        if 0 <= x < LARGEUR_BASE and 0 <= y < HAUTEUR_TERRAIN:
                            partie.poser(PERSONNAGES[choisi].nom, x, y)

                elif evenement.type == pygame.VIDEORESIZE:
                    resolution.actualiser(ecran)
                    # largeur = max(evenement.w, LARGEUR_MIN)
                    # hauteur = max(evenement.h, HAUTEUR_MIN)

                    # ecran = pygame.display.set_mode(
                    #    (largeur, hauteur),
                    #    pygame.RESIZABLE,
                    # )

            partie.avancer(dt)

            # Dessin dans les dimensions logiques
            dessiner(surface_jeu, polices, partie, choisi, images)

            # Calcul de l'échelle et affichage dans la fenêtre
            resolution.actualiser(ecran)
            resolution.afficher(ecran, surface_jeu)

            pygame.display.flip()

        log.info("Fin du jeu")

    except Exception:
        log.exception("Erreur pendant l'exécution du jeu")
        raise

    finally:
        log.info("Fermeture de Pygame")
        pygame.display.quit()
        pygame.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--difficulty",
        choices=NIVEAUX.keys(),
        default="normal",
    )

    args = parser.parse_args()

    main(difficulte=args.difficulty)

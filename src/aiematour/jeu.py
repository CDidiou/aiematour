"""La fenêtre pygame : dessin et clics."""

import logging
import pygame
from pathlib import Path

from aiematour.config import app_config
from aiematour.personnages import PERSONNAGES
from aiematour.regles import (
    ENERGIE_MAX,
    HAUTEUR_TERRAIN,
    LARGEUR,
    MILIEU,
    TAILLE_MIN,
    Partie,
)

HAUTEUR = HAUTEUR_TERRAIN + 130
BLANC, NOIR = (255, 255, 255), (20, 20, 20)
BLEU, ROUGE = (50, 110, 230), (220, 60, 60)


log = logging.getLogger("bataille.jeu")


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
    couleur = BLEU if objet.camp == "joueur" else ROUGE
    pygame.draw.rect(
        ecran, couleur, (x, y, largeur * max(0, objet.pv) / objet.pv_max, 6)
    )


def dessiner(ecran, polices, partie, choisi, images):
    petite, grande = polices
    ecran.fill((90, 160, 80))
    pygame.draw.rect(ecran, (70, 150, 210), (0, MILIEU - 8, LARGEUR, 16))

    for tour in partie.tours:
        couleur = BLEU if tour.camp == "joueur" else ROUGE
        if not tour.vivant:
            couleur = (80, 80, 80)
        pygame.draw.rect(
            ecran, couleur, (tour.x - 28, tour.y - 28, 56, 56), border_radius=8
        )
        for dx in (-28, -8, 12):  # créneaux
            pygame.draw.rect(ecran, couleur, (tour.x + dx, tour.y - 40, 16, 14))
        if tour.vivant:
            barre_vie(ecran, tour, 56, tour.y + 33)

    for s in partie.soldats:
        centre = (int(s.x), int(s.y))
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

    for depart, arrivee, _ in partie.tirs:
        pygame.draw.line(ecran, (255, 240, 80), depart, arrivee, 3)

    # Panneau du bas : énergie et cartes
    pygame.draw.rect(ecran, (40, 40, 55), (0, HAUTEUR_TERRAIN, LARGEUR, 130))
    pygame.draw.rect(
        ecran,
        (200, 70, 210),
        (10, HAUTEUR_TERRAIN + 8, 460 * partie.energie / ENERGIE_MAX, 18),
    )
    texte(
        ecran,
        petite,
        f"Énergie {int(partie.energie)}/{ENERGIE_MAX}",
        240,
        HAUTEUR_TERRAIN + 17,
    )

    for i, p in enumerate(PERSONNAGES):
        carte = pygame.Rect(i * 80 + 3, HAUTEUR_TERRAIN + 32, 74, 70)
        pygame.draw.rect(ecran, p.couleur, carte, border_radius=6)
        if i == choisi:
            pygame.draw.rect(ecran, (255, 230, 0), carte, 4, border_radius=6)
        if p.nom in images:
            texte(ecran, petite, p.nom, carte.centerx, carte.y + 10)
            afficher_image(ecran, images[p.nom], (carte.centerx, carte.y + 37), 38)
            texte(
                ecran, petite, f"{i + 1} - Coût {p.cout}", carte.centerx, carte.y + 61
            )
        else:
            texte(ecran, petite, p.nom, carte.centerx, carte.y + 18)
            texte(ecran, petite, f"Coût {p.cout}", carte.centerx, carte.y + 40)
            texte(ecran, petite, f"Touche {i + 1}", carte.centerx, carte.y + 58)

    p = PERSONNAGES[choisi]
    texte(
        ecran,
        petite,
        f"{p.nom} : fort contre {p.fort_contre}, faible contre {p.faible_contre}",
        240,
        HAUTEUR_TERRAIN + 117,
    )

    if partie.victoire:
        pygame.draw.rect(ecran, NOIR, (40, 230, 400, 140), border_radius=12)
        texte(ecran, grande, "VICTOIRE !", 240, 275, (255, 220, 0))
        texte(ecran, petite, "Espace : rejouer    Échap : quitter", 240, 330)


def main():
    config = app_config.load_app_config()
    app_config.configure_logging(config.logging)
    pygame.init()
    ecran = pygame.display.set_mode((LARGEUR, HAUTEUR), pygame.RESIZABLE)
    pygame.display.set_caption("La Bataille des Tours")
    polices = (pygame.font.Font(None, 20), pygame.font.Font(None, 36))
    log.info(
        f"base_dir: {config.app.base_dir} - resource_dir: {config.resource.resource_dir}"
    )
    images = charger_images(
        Path(config.app.base_dir / "../" / config.resource.resource_dir)
    )
    horloge = pygame.time.Clock()
    log.info("Début de la partie")
    partie, choisi, en_cours = Partie(), 0, True

    while en_cours:
        dt = min(horloge.tick(60) / 1000, 0.05)
        for evenement in pygame.event.get():
            if evenement.type == pygame.QUIT:
                en_cours = False
            elif evenement.type == pygame.KEYDOWN:
                if evenement.key == pygame.K_ESCAPE:
                    en_cours = False
                elif evenement.key == pygame.K_SPACE and partie.victoire:
                    partie = Partie()
                    log.info("Nouvelle partie")
                elif pygame.K_1 <= evenement.key <= pygame.K_6:
                    choisi = evenement.key - pygame.K_1
            elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
                x, y = evenement.pos
                if HAUTEUR_TERRAIN + 32 <= y <= HAUTEUR_TERRAIN + 102:
                    choisi = min(x // 80, 5)
                else:
                    partie.poser(PERSONNAGES[choisi].nom, x, y)
            elif evenement.type == pygame.VIDEORESIZE:
                largeur = max(evenement.w, TAILLE_MIN[0])
                hauteur = max(evenement.h, TAILLE_MIN[1])

                ecran = pygame.display.set_mode((largeur, hauteur), pygame.RESIZABLE)

        partie.avancer(dt)
        dessiner(ecran, polices, partie, choisi, images)
        pygame.display.flip()

    log.info("Fin du jeu")
    pygame.quit()


if __name__ == "__main__":
    main()

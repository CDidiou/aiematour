"""Rendu graphique Pygame : dessin du terrain et de ses éléments."""

import logging
import pygame

from aiematour.commun.camp import Camp
from aiematour.commun.personnages import PERSONNAGES
from aiematour.commun.terrain import (
    HAUTEUR_TERRAIN,
    LARGEUR_TERRAIN,
    MILIEU,
    CENTRE_X,
    HAUTEUR_PANNEAU,
)


log = logging.getLogger(__name__)

BLANC, NOIR = (255, 255, 255), (20, 20, 20)
BLEU, ROUGE = (50, 110, 230), (220, 60, 60)


def couleur_camp(camp, mon_camp):
    """Bleu pour le camp du spectateur, rouge pour l'adversaire."""
    return BLEU if camp is mon_camp else ROUGE


def rectangle_carte(index):
    marge = 3
    nombre = len(PERSONNAGES)

    largeur_carte = (LARGEUR_TERRAIN - 2 * marge) // nombre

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
        LARGEUR_TERRAIN - 2 * marge,
        18,
    )


def _dessiner_fin_partie(ecran, polices, titre, couleur_titre):
    """Affiche le panneau central de fin de partie (victoire ou défaite)."""
    petite, grande = polices

    centre_x = LARGEUR_TERRAIN // 2
    centre_y = HAUTEUR_TERRAIN // 2

    largeur = min(400, LARGEUR_TERRAIN - 40)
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
        titre,
        centre_x,
        centre_y - 25,
        couleur_titre,
    )

    texte(
        ecran,
        petite,
        "Espace : rejouer    Échap : quitter",
        centre_x,
        centre_y + 30,
    )


def dessiner_victoire(ecran, polices):
    _dessiner_fin_partie(ecran, polices, "VICTOIRE !", (255, 220, 0))


def dessiner_defaite(ecran, polices):
    _dessiner_fin_partie(ecran, polices, "DÉFAITE !", (220, 80, 80))


def dessiner_egalite(ecran, polices):
    _dessiner_fin_partie(ecran, polices, "ÉGALITÉ", (220, 220, 220))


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


def barre_vie(ecran, objet, largeur, y, mon_camp=Camp.A):
    x = objet.x - largeur / 2

    pygame.draw.rect(ecran, NOIR, (x, y, largeur, 6))

    ratio = 0
    if objet.pv_max > 0:
        ratio = max(0, min(1, objet.pv / objet.pv_max))

    couleur = couleur_camp(objet.camp, mon_camp)

    pygame.draw.rect(
        ecran,
        couleur,
        (x, y, largeur * ratio, 6),
    )


def dessiner(
    ecran, polices, partie, choisi, images, resultat_action=None, camp=Camp.A
):
    """Dessine la partie du point de vue de ``camp`` (bleu = ce camp)."""
    petite, grande = polices
    ecran.fill((90, 160, 80))
    pygame.draw.rect(ecran, (70, 150, 210), (0, MILIEU - 8, LARGEUR_TERRAIN, 16))

    for tour in partie.tours:
        couleur = couleur_camp(tour.camp, camp)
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
            barre_vie(ecran, tour, rayon * 2, tour.y + rayon + 5, camp)

    for s in partie.soldats:
        centre = (int(s.x), int(s.y))
        dessiner_portee(
            ecran,
            s.x,
            s.y,
            s.perso.portee,
            couleur_camp(s.camp, camp),
        )
        pygame.draw.circle(
            ecran, couleur_camp(s.camp, camp), centre, s.rayon + 3
        )
        if s.perso.nom in images:
            # Le cercle bleu ou rouge indique le camp.
            afficher_image(ecran, images[s.perso.nom], centre, s.rayon * 2 + 4)
            pygame.draw.circle(
                ecran, couleur_camp(s.camp, camp), centre, s.rayon + 4, 3
            )
        else:
            pygame.draw.circle(ecran, s.perso.couleur, centre, s.rayon)
            texte(ecran, grande, s.perso.nom[0], *centre)
        barre_vie(ecran, s, 34, s.y - 28, camp)

    for depart, arrivee, _, camp_tireur in partie.tirs:
        couleur = couleur_camp(camp_tireur, camp)
        pygame.draw.line(ecran, couleur, depart, arrivee, 3)

    # Panneau du bas : énergie et cartes
    pygame.draw.rect(
        ecran, (40, 40, 55), (0, HAUTEUR_TERRAIN, LARGEUR_TERRAIN, HAUTEUR_PANNEAU)
    )  # color: 40, 40, 55 - rect: 0, 600, 480, 130 = left, top, width, height
    energie_max = partie.regles.pour(camp).energie_max
    zone_energie = rectangle_energie()
    pygame.draw.rect(
        ecran,
        (200, 70, 210),
        (
            zone_energie.x,
            zone_energie.y,
            zone_energie.width * partie.energie[camp] / energie_max,
            zone_energie.height,
        ),
    )
    texte(
        ecran,
        petite,
        f"Énergie {int(partie.energie[camp])}/{energie_max:g}",
        CENTRE_X,
        HAUTEUR_TERRAIN + 17,
    )

    for i, p in enumerate(PERSONNAGES):
        carte = rectangle_carte(i)
        pygame.draw.rect(ecran, p.couleur, carte, border_radius=6)

        if i == choisi:
            pygame.draw.rect(ecran, (255, 230, 0), carte, 4, border_radius=6)
        cout = partie.cout_personnage(camp, p)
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

    if resultat_action is not None:
        couleur_resultat = (
            (100, 235, 130) if resultat_action.acceptee else (255, 115, 115)
        )
        texte(
            ecran,
            petite,
            resultat_action.message,
            CENTRE_X,
            22,
            couleur_resultat,
        )

    issue = partie.issue_pour(camp)
    if issue == "victoire":
        dessiner_victoire(ecran, polices)
    elif issue == "defaite":
        dessiner_defaite(ecran, polices)
    elif issue == "egalite":
        dessiner_egalite(ecran, polices)

"""Composants Pygame des écrans de menu : bouton et champ de texte.

Aucun état de jeu ni de réseau : un composant dessine, reçoit des événements déjà
traduits dans l'espace logique de la fenêtre (voir ``Resolution.souris``) et
appelle une fonction. Les couleurs sont celles de la palette sobre des écrans de
session (fond sombre, un seul accent bleu) : la section ``[menu]`` du thème
n'est pas reprise ici.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from aiematour.client.display import texte
from aiematour.client.ecrans_duel import (
    ACCENT,
    BOUTON_INACTIF,
    PANNEAU,
    TEXTE,
    TEXTE_DISCRET,
)
from aiematour.resources.theme import Theme

log = logging.getLogger(__name__)

Couleur = tuple[int, int, int]

BOUTON_SECONDAIRE: Couleur = (62, 66, 92)  # bouton courant, plus discret que l'accent


def eclaircir(couleur: Couleur, delta: int = 25) -> Couleur:
    r, g, b = couleur
    return (min(r + delta, 255), min(g + delta, 255), min(b + delta, 255))


@dataclass(slots=True)
class BoutonMenu:
    libelle: str
    zone: pygame.Rect
    action: Callable[[], None]
    actif: bool = True
    principal: bool = False  # bouton d'appel à l'action (couleur « primaire »)


def dessiner_bouton_menu(
    ecran: pygame.Surface,
    police: pygame.font.Font,
    bouton: BoutonMenu,
    *,
    survol: tuple[int, int] | None,
    selectionne: bool,
    theme: Theme | None,
) -> None:
    base = ACCENT if bouton.principal else BOUTON_SECONDAIRE
    if not bouton.actif:
        couleur = BOUTON_INACTIF
    elif selectionne or (survol is not None and bouton.zone.collidepoint(survol)):
        couleur = eclaircir(base)
    else:
        couleur = base
    pygame.draw.rect(ecran, couleur, bouton.zone, border_radius=10)
    if selectionne and bouton.actif:
        pygame.draw.rect(ecran, TEXTE, bouton.zone, width=2, border_radius=10)
    texte(
        ecran,
        police,
        bouton.libelle,
        bouton.zone.centerx,
        bouton.zone.centery,
        TEXTE if bouton.actif else TEXTE_DISCRET,
        theme,
    )


def bouton_sous_la_souris(
    boutons: list[BoutonMenu], position: tuple[int, int]
) -> BoutonMenu | None:
    return next(
        (b for b in boutons if b.actif and b.zone.collidepoint(position)),
        None,
    )


def lire_presse_papiers() -> str:
    """Texte du presse-papiers, ou chaîne vide si le système ne le permet pas."""
    try:
        from pygame import scrap

        if not scrap.get_init():
            scrap.init()
        return str(scrap.get_text() or "")
    except Exception:
        log.debug("Presse-papiers indisponible", exc_info=True)
        return ""


class ChampTexte:
    """Champ de saisie d'une ligne : texte, curseur, édition au clavier."""

    def __init__(
        self,
        libelle: str,
        valeur: str,
        zone: pygame.Rect,
        *,
        longueur_max: int = 64,
        masque_chiffres: bool = False,
    ) -> None:
        self.libelle = libelle
        self.valeur = valeur[:longueur_max]
        self.zone = zone
        self.longueur_max = longueur_max
        self.masque_chiffres = masque_chiffres  # n'accepte que des chiffres (port)
        self.curseur = len(self.valeur)

    def _accepte(self, caractere: str) -> bool:
        if not caractere or not caractere.isprintable():
            return False
        return caractere.isdigit() if self.masque_chiffres else True

    def inserer(self, contenu: str) -> None:
        filtre = "".join(c for c in contenu if self._accepte(c))
        place = self.longueur_max - len(self.valeur)
        filtre = filtre[: max(place, 0)]
        if not filtre:
            return
        self.valeur = self.valeur[: self.curseur] + filtre + self.valeur[self.curseur :]
        self.curseur += len(filtre)

    def traiter_touche(self, evenement: pygame.event.Event) -> None:
        cle = evenement.key
        controle = bool(getattr(evenement, "mod", 0) & pygame.KMOD_CTRL)
        if cle == pygame.K_BACKSPACE:
            if self.curseur > 0:
                self.valeur = (
                    self.valeur[: self.curseur - 1] + self.valeur[self.curseur :]
                )
                self.curseur -= 1
        elif cle == pygame.K_DELETE:
            self.valeur = self.valeur[: self.curseur] + self.valeur[self.curseur + 1 :]
        elif cle == pygame.K_LEFT:
            self.curseur = max(self.curseur - 1, 0)
        elif cle == pygame.K_RIGHT:
            self.curseur = min(self.curseur + 1, len(self.valeur))
        elif cle == pygame.K_HOME:
            self.curseur = 0
        elif cle == pygame.K_END:
            self.curseur = len(self.valeur)
        elif controle and cle == pygame.K_v:
            lignes = lire_presse_papiers().strip().splitlines()
            self.inserer(lignes[0] if lignes else "")
        elif not controle:
            self.inserer(getattr(evenement, "unicode", ""))

    def dessiner(
        self,
        ecran: pygame.Surface,
        police: pygame.font.Font,
        *,
        actif: bool,
        theme: Theme | None,
        temps: float,
    ) -> None:
        texte(
            ecran,
            police,
            self.libelle,
            self.zone.centerx,
            self.zone.y - 12,
            TEXTE_DISCRET,
            theme,
        )
        pygame.draw.rect(ecran, PANNEAU, self.zone, border_radius=8)
        if actif:
            pygame.draw.rect(ecran, ACCENT, self.zone, width=2, border_radius=8)
        image = police.render(self.valeur, True, TEXTE)
        position = image.get_rect(midleft=(self.zone.x + 12, self.zone.centery))
        ecran.blit(image, position)
        if actif and int(temps * 2) % 2 == 0:
            avant = police.size(self.valeur[: self.curseur])[0]
            x = self.zone.x + 12 + avant
            pygame.draw.line(
                ecran, TEXTE, (x, self.zone.y + 8), (x, self.zone.bottom - 8), 2
            )


__all__ = [
    "BoutonMenu",
    "ChampTexte",
    "bouton_sous_la_souris",
    "dessiner_bouton_menu",
    "eclaircir",
    "lire_presse_papiers",
]

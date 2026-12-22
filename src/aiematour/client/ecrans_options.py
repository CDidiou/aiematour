"""Écrans du menu Pygame : catalogue des personnages et réglages.

Ces écrans ne parlent pas au réseau. Le catalogue est en lecture seule ; les
réglages enregistrent thème et difficulté dans les préférences de l'utilisateur
(le thème n'est chargé qu'au lancement suivant).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pygame

from aiematour.client.application import Application
from aiematour.client.composants import (
    BoutonMenu,
    bouton_sous_la_souris,
    dessiner_bouton_menu,
)
from aiematour.client.display import texte
from aiematour.client.ecrans_duel import (
    ACCENT,
    CENTRE_X,
    FOND,
    HAUTEUR,
    PANNEAU,
    ROUGE,
    TEXTE,
    TEXTE_DISCRET,
    VERT,
)
from aiematour.common.characters import PERSONNAGES, Personnage
from aiematour.config import app_config

log = logging.getLogger(__name__)

# (libellé affiché, code de configuration), du plus facile au plus difficile.
DIFFICULTES: tuple[tuple[str, str], ...] = (
    ("Découverte", "decouverte"),
    ("Facile", "facile"),
    ("Normal", "normal"),
    ("Difficile", "difficile"),
    ("Expert", "expert"),
)

COULEUR_FORT = (70, 180, 110)
COULEUR_FAIBLE = (210, 70, 70)
LARGEUR_CARTE = 130
HAUTEUR_CARTE = 270
ECART_CARTE = 10
HAUT_GRILLE = 92
COTE_PORTRAIT = 76


def themes_disponibles(dossier_ressources: Path | None, actuel: str) -> list[str]:
    """Noms des thèmes installés (``themes/*.toml``), le thème actuel inclus."""
    noms: set[str] = {actuel}
    if dossier_ressources is not None:
        dossier = Path(dossier_ressources) / "themes"
        noms.update(f.stem for f in dossier.glob("*.toml") if f.is_file())
    return sorted(noms)


class _EcranSimple:
    """Cycle de vie vide et gestion commune des boutons d'un écran de menu."""

    boutons: list[BoutonMenu]

    def __init__(self, app: Application) -> None:
        self._app = app
        self.boutons = []

    def entrer(self) -> None:
        pass

    def quitter(self) -> None:
        pass

    def mettre_a_jour(self, ecoule: float) -> None:
        pass

    def _clic(self, evenement: pygame.event.Event) -> bool:
        """Applique un clic gauche sur un bouton ; vrai si une action a eu lieu."""
        position = self._app.resolution.souris(evenement.pos)
        bouton = (
            bouton_sous_la_souris(self.boutons, position)
            if position is not None
            else None
        )
        if bouton is None:
            return False
        bouton.action()
        return True

    def _dessiner_boutons(self, surface: pygame.Surface) -> None:
        petite = self._app.polices[0]
        souris = self._app.resolution.souris(pygame.mouse.get_pos())
        for bouton in self.boutons:
            dessiner_bouton_menu(
                surface,
                petite,
                bouton,
                survol=souris,
                selectionne=False,
                theme=self._app.ressources.theme,
            )


class EcranCartes(_EcranSimple):
    """Catalogue des six personnages : portrait, statistiques, forces et faiblesses."""

    def __init__(self, app: Application) -> None:
        super().__init__(app)
        self.boutons = [
            BoutonMenu(
                "FERMER",
                pygame.Rect(CENTRE_X - 100, HAUTEUR - 74, 200, 48),
                app.retour_accueil,
            )
        ]
        largeur = 3 * LARGEUR_CARTE + 2 * ECART_CARTE
        self._x0 = (2 * CENTRE_X - largeur) // 2
        self._portraits: dict[str, pygame.Surface] = {}

    def zone_carte(self, rang: int) -> pygame.Rect:
        colonne, ligne = rang % 3, rang // 3
        return pygame.Rect(
            self._x0 + colonne * (LARGEUR_CARTE + ECART_CARTE),
            HAUT_GRILLE + ligne * (HAUTEUR_CARTE + ECART_CARTE),
            LARGEUR_CARTE,
            HAUTEUR_CARTE,
        )

    def entrer(self) -> None:
        """Prépare les portraits à la taille des cartes (une seule fois)."""
        for personnage in PERSONNAGES:
            image = self._app.images.get(personnage.nom.capitalize())
            if image is None:
                continue
            largeur, hauteur = image.get_size()
            facteur = COTE_PORTRAIT / max(largeur, hauteur, 1)
            taille = (
                max(1, round(largeur * facteur)),
                max(1, round(hauteur * facteur)),
            )
            self._portraits[personnage.nom] = pygame.transform.smoothscale(
                image, taille
            )

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None:
        for evenement in evenements:
            if evenement.type == pygame.QUIT:
                self._app.quitter()
            elif evenement.type == pygame.KEYDOWN and evenement.key in (
                pygame.K_ESCAPE,
                pygame.K_RETURN,
                pygame.K_KP_ENTER,
            ):
                self._app.retour_accueil()
                return
            elif (
                evenement.type == pygame.MOUSEBUTTONDOWN
                and evenement.button == 1
                and self._clic(evenement)
            ):
                return

    def _dessiner_carte(
        self, surface: pygame.Surface, personnage: Personnage, zone: pygame.Rect
    ) -> None:
        theme = self._app.ressources.theme
        petite = self._app.polices[0]
        pygame.draw.rect(surface, PANNEAU, zone, border_radius=10)
        pygame.draw.rect(surface, ACCENT, zone, width=2, border_radius=10)
        cadre = pygame.Rect(0, 0, COTE_PORTRAIT + 12, COTE_PORTRAIT + 12)
        cadre.midtop = (zone.centerx, zone.y + 10)
        pygame.draw.rect(surface, FOND, cadre, border_radius=8)
        portrait = self._portraits.get(personnage.nom)
        if portrait is not None:
            surface.blit(portrait, portrait.get_rect(center=cadre.center))
        else:  # image absente : pastille de la couleur du personnage
            pygame.draw.circle(surface, personnage.couleur, cadre.center, 30)
        texte(
            surface,
            petite,
            personnage.nom.upper(),
            zone.centerx,
            cadre.bottom + 18,
            TEXTE,
            theme,
        )
        y = cadre.bottom + 38
        lignes = (
            ("PV", personnage.pv),
            ("ATK", personnage.attaque),
            ("VIT", personnage.vitesse),
            ("POR", personnage.portee),
            ("NRJ", personnage.cout),
        )
        for libelle, valeur in lignes:
            gauche = petite.render(libelle, True, TEXTE_DISCRET)
            droite = petite.render(str(valeur), True, TEXTE)
            surface.blit(gauche, gauche.get_rect(midleft=(zone.x + 14, y)))
            surface.blit(droite, droite.get_rect(midright=(zone.right - 14, y)))
            y += 18
        texte(
            surface,
            petite,
            f"Fort : {personnage.fort_contre}",
            zone.centerx,
            zone.bottom - 38,
            COULEUR_FORT,
            theme,
        )
        texte(
            surface,
            petite,
            f"Faible : {personnage.faible_contre}",
            zone.centerx,
            zone.bottom - 18,
            COULEUR_FAIBLE,
            theme,
        )

    def dessiner(self, surface: pygame.Surface) -> None:
        theme = self._app.ressources.theme
        _, grande = self._app.polices
        surface.fill(FOND)
        texte(surface, grande, "Les personnages", CENTRE_X, 50, TEXTE, theme)
        for rang, personnage in enumerate(PERSONNAGES):
            self._dessiner_carte(surface, personnage, self.zone_carte(rang))
        self._dessiner_boutons(surface)


class EcranReglages(_EcranSimple):
    """Réglages : thème et difficulté, enregistrés dans les préférences."""

    def __init__(self, app: Application) -> None:
        super().__init__(app)
        preferences = app.preferences
        dossier = app.config.resources.subdir if app.config is not None else None
        self._themes = themes_disponibles(dossier, preferences.display.theme)
        self._theme = self._themes.index(preferences.display.theme)
        codes = [code for _, code in DIFFICULTES]
        self._difficulte = (
            codes.index(preferences.game.difficulty)
            if preferences.game.difficulty in codes
            else 2
        )
        self.message: str | None = None
        self.erreur = False

        self._bouton_theme = BoutonMenu(
            "",
            pygame.Rect(CENTRE_X - 150, 200, 300, 48),
            self._changer_theme,
            actif=len(self._themes) > 1,
        )
        self._bouton_difficulte = BoutonMenu(
            "", pygame.Rect(CENTRE_X - 150, 340, 300, 48), self._changer_difficulte
        )
        self._bouton_fermer = BoutonMenu(
            "ANNULER",
            pygame.Rect(CENTRE_X - 150, HAUTEUR - 130, 300, 52),
            app.retour_accueil,
        )
        self.boutons = [
            self._bouton_theme,
            self._bouton_difficulte,
            BoutonMenu(
                "ENREGISTRER",
                pygame.Rect(CENTRE_X - 150, HAUTEUR - 200, 300, 52),
                self.enregistrer,
                principal=True,
            ),
            self._bouton_fermer,
        ]
        self._majorer_libelles()

    @property
    def theme(self) -> str:
        return self._themes[self._theme]

    @property
    def code_difficulte(self) -> str:
        return DIFFICULTES[self._difficulte][1]

    def _majorer_libelles(self) -> None:
        self._bouton_theme.libelle = f"Thème : {self.theme}"
        self._bouton_difficulte.libelle = (
            f"Difficulté : {DIFFICULTES[self._difficulte][0]}"
        )

    def _changer_theme(self) -> None:
        self._theme = (self._theme + 1) % len(self._themes)
        self.message = None
        self._majorer_libelles()

    def _changer_difficulte(self) -> None:
        self._difficulte = (self._difficulte + 1) % len(DIFFICULTES)
        self.message = None
        self._majorer_libelles()

    def enregistrer(self) -> None:
        try:
            app_config.save_user_config(
                theme=self.theme, difficulty=self.code_difficulte, server="local"
            )
        except (OSError, ValueError) as erreur:
            log.warning("Préférences non enregistrées", exc_info=True)
            self.message, self.erreur = f"Enregistrement impossible : {erreur}", True
            return
        self.message, self.erreur = (
            "Préférences enregistrées. Le thème sera chargé au prochain lancement.",
            False,
        )
        self._bouton_fermer.libelle = "RETOUR"

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None:
        for evenement in evenements:
            if evenement.type == pygame.QUIT:
                self._app.quitter()
            elif evenement.type == pygame.KEYDOWN:
                if evenement.key == pygame.K_ESCAPE:
                    self._app.retour_accueil()
                    return
                if evenement.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.enregistrer()
            elif (
                evenement.type == pygame.MOUSEBUTTONDOWN
                and evenement.button == 1
                and self._clic(evenement)
            ):
                return

    def dessiner(self, surface: pygame.Surface) -> None:
        theme = self._app.ressources.theme
        petite, grande = self._app.polices
        surface.fill(FOND)
        texte(surface, grande, "Réglages", CENTRE_X, 70, TEXTE, theme)
        texte(surface, petite, "Thème", CENTRE_X, 170, TEXTE_DISCRET, theme)
        aide_theme = (
            "Un seul thème est installé."
            if len(self._themes) <= 1
            else "Appliqué au prochain lancement."
        )
        texte(surface, petite, aide_theme, CENTRE_X, 270, TEXTE_DISCRET, theme)
        texte(
            surface, petite, "Difficulté du solo", CENTRE_X, 310, TEXTE_DISCRET, theme
        )
        texte(surface, petite, "Serveur", CENTRE_X, 440, TEXTE_DISCRET, theme)
        texte(
            surface,
            petite,
            "Solo : lancez aiematour-serveur-solo",
            CENTRE_X,
            468,
            TEXTE,
            theme,
        )
        texte(
            surface,
            petite,
            "(127.0.0.1:8766). Duel : serveur réseau.",
            CENTRE_X,
            490,
            TEXTE,
            theme,
        )
        if self.message:
            texte(
                surface,
                petite,
                self.message,
                CENTRE_X,
                HAUTEUR - 240,
                ROUGE if self.erreur else VERT,
                theme,
            )
        self._dessiner_boutons(surface)


__all__ = [
    "DIFFICULTES",
    "EcranCartes",
    "EcranReglages",
    "themes_disponibles",
]

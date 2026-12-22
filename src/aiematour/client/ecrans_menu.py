"""Écrans du menu Pygame : accueil, accueil des salons et saisie des coordonnées.

Ces écrans ne parlent pas au réseau : l'accueil choisit un parcours, l'accueil des
salons propose de créer ou de rejoindre un duel, la saisie valide pseudo, adresse,
port (et code de salon) puis demande à l'application d'ouvrir la session
correspondante (solo, créer ou rejoindre).
"""

from __future__ import annotations

import logging
from collections.abc import Callable

import pygame

from aiematour.client.application import Application
from aiematour.client.composants import (
    BoutonMenu,
    ChampTexte,
    bouton_sous_la_souris,
    dessiner_bouton_menu,
)
from aiematour.client.display import texte
from aiematour.client.duel_app import creer_session
from aiematour.client.ecrans_duel import (
    ACCENT,
    CENTRE_X,
    FOND,
    HAUTEUR,
    ROUGE,
    TEXTE,
    TEXTE_DISCRET,
)
from aiematour.client.ecrans_options import DIFFICULTES, EcranCartes, EcranReglages
from aiematour.client.parametres_duel import (
    MODE_CREER,
    MODE_REJOINDRE,
    MODE_SOLO,
    ModeDuel,
    ParametresInvalides,
    SaisieDuel,
    valider_saisie,
)
from aiematour.client.session_duel import SessionDuel
from aiematour.config import app_config

log = logging.getLogger(__name__)

LARGEUR_BOUTON = 300
HAUTEUR_BOUTON = 52
ECART = 14


def _zone_bouton(rang: int, y0: int) -> pygame.Rect:
    return pygame.Rect(
        CENTRE_X - LARGEUR_BOUTON // 2,
        y0 + rang * (HAUTEUR_BOUTON + ECART),
        LARGEUR_BOUTON,
        HAUTEUR_BOUTON,
    )


def _fond(surface: pygame.Surface) -> None:
    surface.fill(FOND)


class EcranAccueil:
    """Accueil : choix du parcours (solo, duel) ou sortie."""

    def __init__(self, app: Application) -> None:
        self._app = app
        self._selection = 0
        self.boutons: list[BoutonMenu] = [
            BoutonMenu(
                "JOUER",
                _zone_bouton(0, 250),
                lambda: self._ouvrir(MODE_SOLO),
                principal=True,
            ),
            BoutonMenu(
                "DUEL EN RÉSEAU LOCAL",
                _zone_bouton(1, 250),
                lambda: app.aller_a(EcranSalons(app)),
            ),
            BoutonMenu(
                "CARTES",
                _zone_bouton(2, 250),
                lambda: app.aller_a(EcranCartes(app)),
            ),
            BoutonMenu(
                "RÉGLAGES",
                _zone_bouton(3, 250),
                lambda: app.aller_a(EcranReglages(app)),
            ),
            BoutonMenu("QUITTER", _zone_bouton(4, 250), app.quitter),
        ]

    def _ouvrir(self, mode: ModeDuel) -> None:
        self._app.aller_a(EcranSaisie(self._app, mode))

    def entrer(self) -> None:
        pass

    def quitter(self) -> None:
        pass

    def mettre_a_jour(self, ecoule: float) -> None:
        pass

    def _deplacer(self, sens: int) -> None:
        for _ in self.boutons:
            self._selection = (self._selection + sens) % len(self.boutons)
            if self.boutons[self._selection].actif:
                return

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None:
        for evenement in evenements:
            if evenement.type == pygame.QUIT:
                self._app.quitter()
            elif evenement.type == pygame.KEYDOWN:
                if evenement.key == pygame.K_DOWN:
                    self._deplacer(1)
                elif evenement.key == pygame.K_UP:
                    self._deplacer(-1)
                elif evenement.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.boutons[self._selection].action()
            elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
                position = self._app.resolution.souris(evenement.pos)
                bouton = (
                    bouton_sous_la_souris(self.boutons, position)
                    if position is not None
                    else None
                )
                if bouton is not None:
                    bouton.action()
                    return  # l'action a pu changer d'écran

    def dessiner(self, surface: pygame.Surface) -> None:
        theme = self._app.ressources.theme
        petite, grande = self._app.polices
        _fond(surface)
        couleur_titre = TEXTE
        texte(surface, grande, "La Bataille", CENTRE_X, 110, couleur_titre, theme)
        texte(surface, grande, "des Tours", CENTRE_X, 154, couleur_titre, theme)
        pygame.draw.rect(
            surface,
            ACCENT,
            (CENTRE_X - 120, 190, 240, 3),
        )
        souris = self._app.resolution.souris(pygame.mouse.get_pos())
        for rang, bouton in enumerate(self.boutons):
            dessiner_bouton_menu(
                surface,
                petite,
                bouton,
                survol=souris,
                selectionne=rang == self._selection,
                theme=theme,
            )


class EcranSalons:
    """Accueil des salons du duel : créer un salon, ou en rejoindre un."""

    def __init__(self, app: Application) -> None:
        self._app = app
        self._selection = 0
        self.boutons: list[BoutonMenu] = [
            BoutonMenu(
                "CRÉER UN SALON",
                _zone_bouton(0, 250),
                lambda: app.aller_a(EcranSaisie(app, MODE_CREER)),
                principal=True,
            ),
            BoutonMenu(
                "REJOINDRE UN SALON",
                _zone_bouton(1, 250),
                lambda: app.aller_a(EcranSaisie(app, MODE_REJOINDRE)),
            ),
            BoutonMenu("RETOUR", _zone_bouton(2, 250), app.retour_accueil),
        ]

    def entrer(self) -> None:
        pass

    def quitter(self) -> None:
        pass

    def mettre_a_jour(self, ecoule: float) -> None:
        pass

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None:
        for evenement in evenements:
            if evenement.type == pygame.QUIT:
                self._app.quitter()
            elif evenement.type == pygame.KEYDOWN:
                if evenement.key == pygame.K_ESCAPE:
                    self._app.retour_accueil()
                    return
                if evenement.key == pygame.K_DOWN:
                    self._selection = (self._selection + 1) % len(self.boutons)
                elif evenement.key == pygame.K_UP:
                    self._selection = (self._selection - 1) % len(self.boutons)
                elif evenement.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.boutons[self._selection].action()
                    return
            elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
                position = self._app.resolution.souris(evenement.pos)
                bouton = (
                    bouton_sous_la_souris(self.boutons, position)
                    if position is not None
                    else None
                )
                if bouton is not None:
                    bouton.action()
                    return

    def dessiner(self, surface: pygame.Surface) -> None:
        theme = self._app.ressources.theme
        petite, grande = self._app.polices
        _fond(surface)
        texte(surface, grande, "Duel en réseau local", CENTRE_X, 110, TEXTE, theme)
        pygame.draw.rect(surface, ACCENT, (CENTRE_X - 120, 150, 240, 3))
        texte(
            surface,
            petite,
            "Le serveur est lancé à part (aiematour-serveur).",
            CENTRE_X,
            200,
            TEXTE_DISCRET,
            theme,
        )
        souris = self._app.resolution.souris(pygame.mouse.get_pos())
        for rang, bouton in enumerate(self.boutons):
            dessiner_bouton_menu(
                surface,
                petite,
                bouton,
                survol=souris,
                selectionne=rang == self._selection,
                theme=theme,
            )


class EcranSaisie:
    """Formulaire de connexion : pseudo, adresse, port (et difficulté en solo)."""

    def __init__(
        self,
        app: Application,
        mode: ModeDuel,
        *,
        fabrique_session: Callable[..., SessionDuel] = creer_session,
    ) -> None:
        self._app = app
        self.mode = mode
        self._fabrique_session = fabrique_session
        self._temps = 0.0
        self.erreur: str | None = None

        reseau = app.preferences.network
        if mode == MODE_SOLO:
            adresse, port = reseau.solo_address, reseau.solo_port
        else:
            adresse, port = reseau.address, reseau.port
        codes = [code for _, code in DIFFICULTES]
        difficulte = app.preferences.game.difficulty
        self._difficulte = codes.index(difficulte) if difficulte in codes else 2

        self.champs: list[ChampTexte] = []
        y = 190
        self.pseudo = self._ajouter("Pseudo", app.preferences.pseudo.name, y, 32)
        y += 80
        self.hote = self._ajouter("Adresse du serveur", adresse, y, 253)
        y += 80
        self.port = self._ajouter("Port", str(port), y, 5, chiffres=True)
        y += 80
        self.salon: ChampTexte | None = None
        if mode == MODE_REJOINDRE:
            self.salon = self._ajouter("Code du salon (facultatif)", "", y, 64)
            y += 56
        else:
            y -= 24
        self._focus = 0

        self.boutons: list[BoutonMenu] = []
        if mode == MODE_SOLO:
            self._bouton_difficulte = BoutonMenu(
                "", pygame.Rect(CENTRE_X - 150, y, 300, 44), self._changer_difficulte
            )
            self._majorer_libelle_difficulte()
            self.boutons.append(self._bouton_difficulte)
        libelle_valider = {
            MODE_SOLO: "JOUER",
            MODE_CREER: "CRÉER LE SALON",
            MODE_REJOINDRE: "REJOINDRE",
        }[mode]
        self.boutons.append(
            BoutonMenu(
                libelle_valider,
                pygame.Rect(CENTRE_X - 150, HAUTEUR - 200, 300, HAUTEUR_BOUTON),
                self.valider,
                principal=True,
            )
        )
        self.boutons.append(
            BoutonMenu(
                "ANNULER",
                pygame.Rect(CENTRE_X - 150, HAUTEUR - 130, 300, HAUTEUR_BOUTON),
                app.retour_accueil,
            )
        )

    def _ajouter(
        self, libelle: str, valeur: str, y: int, longueur: int, chiffres: bool = False
    ) -> ChampTexte:
        champ = ChampTexte(
            libelle,
            valeur,
            pygame.Rect(CENTRE_X - 190, y, 380, 40),
            longueur_max=longueur,
            masque_chiffres=chiffres,
        )
        self.champs.append(champ)
        return champ

    # -- Difficulté (solo) ----------------------------------------------------------

    def _majorer_libelle_difficulte(self) -> None:
        self._bouton_difficulte.libelle = (
            f"Difficulté : {DIFFICULTES[self._difficulte][0]}"
        )

    def _changer_difficulte(self) -> None:
        self._difficulte = (self._difficulte + 1) % len(DIFFICULTES)
        self._majorer_libelle_difficulte()

    @property
    def code_difficulte(self) -> str:
        return DIFFICULTES[self._difficulte][1]

    # -- Validation -----------------------------------------------------------------

    def _memoriser(self, saisie: SaisieDuel) -> None:
        """Retient pseudo, coordonnées du serveur et difficulté choisis."""
        try:
            difficulte = self.code_difficulte if self.mode == MODE_SOLO else None
            if saisie.mode == MODE_SOLO:
                app_config.save_user_config(
                    pseudo=saisie.pseudo,
                    solo_address=saisie.hote,
                    solo_port=saisie.port,
                    difficulty=difficulte,
                )
            else:
                app_config.save_user_config(
                    pseudo=saisie.pseudo, address=saisie.hote, port=saisie.port
                )
        except (OSError, ValueError):
            log.warning("Préférences non enregistrées", exc_info=True)

    def valider(self) -> None:
        try:
            saisie = valider_saisie(
                self.mode,
                self.pseudo.valeur,
                self.hote.valeur,
                self.port.valeur,
                self.salon.valeur if self.salon is not None else "",
            )
        except ParametresInvalides as erreur:
            self.erreur = str(erreur)
            return
        self.erreur = None
        self._memoriser(saisie)
        session = self._fabrique_session(
            saisie.mode,
            saisie.pseudo,
            saisie.hote,
            saisie.port,
            self.code_difficulte,
            self._app.preferences,
            salon=saisie.salon,
        )
        self._app.ouvrir_session(session)

    # -- Cycle de vie ---------------------------------------------------------------

    def entrer(self) -> None:
        pass

    def quitter(self) -> None:
        pass

    def mettre_a_jour(self, ecoule: float) -> None:
        self._temps += ecoule

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None:
        for evenement in evenements:
            if evenement.type == pygame.QUIT:
                self._app.quitter()
            elif evenement.type == pygame.KEYDOWN:
                if evenement.key == pygame.K_ESCAPE:
                    self._app.retour_accueil()
                    return
                if evenement.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.valider()
                    return
                if evenement.key == pygame.K_TAB:
                    sens = -1 if evenement.mod & pygame.KMOD_SHIFT else 1
                    self._focus = (self._focus + sens) % len(self.champs)
                else:
                    self.champs[self._focus].traiter_touche(evenement)
            elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
                position = self._app.resolution.souris(evenement.pos)
                if position is None:
                    continue
                for rang, champ in enumerate(self.champs):
                    if champ.zone.collidepoint(position):
                        self._focus = rang
                bouton = bouton_sous_la_souris(self.boutons, position)
                if bouton is not None:
                    bouton.action()
                    return

    def dessiner(self, surface: pygame.Surface) -> None:
        theme = self._app.ressources.theme
        petite, grande = self._app.polices
        _fond(surface)
        titre = {
            MODE_SOLO: "Connexion au serveur solo",
            MODE_CREER: "Créer un salon",
            MODE_REJOINDRE: "Rejoindre un salon",
        }[self.mode]
        texte(
            surface,
            grande,
            titre,
            CENTRE_X,
            90,
            TEXTE,
            theme,
        )
        for rang, champ in enumerate(self.champs):
            champ.dessiner(
                surface,
                petite,
                actif=rang == self._focus,
                theme=theme,
                temps=self._temps,
            )
        aide = {
            MODE_SOLO: "Lancez d'abord aiematour-serveur-solo (127.0.0.1:8766).",
            MODE_CREER: "Serveur lancé avec aiematour-serveur ; le code du salon vous sera donné.",
            MODE_REJOINDRE: "Sans code, vous choisirez dans les salons ouverts.",
        }[self.mode]
        if self.erreur:
            texte(surface, petite, self.erreur, CENTRE_X, HAUTEUR - 240, ROUGE, theme)
        else:
            texte(surface, petite, aide, CENTRE_X, HAUTEUR - 240, TEXTE_DISCRET, theme)
        souris = self._app.resolution.souris(pygame.mouse.get_pos())
        for bouton in self.boutons:
            dessiner_bouton_menu(
                surface, petite, bouton, survol=souris, selectionne=False, theme=theme
            )


__all__ = ["DIFFICULTES", "EcranAccueil", "EcranSaisie", "EcranSalons"]

"""Écrans Pygame d'une session de duel : connexion, salon, fin de session, bandeaux.

Fonctions de dessin et de traduction des événements, sans état propre : tout ce
qui s'affiche se lit sur la ``SessionDuel``. Les écrans ne parlent jamais au
réseau ; un clic appelle une action de la session (``pret``, ``quitter_salon``).
En partie, c'est le terrain (``display.dessiner``) qui occupe l'écran ; ce module
n'y ajoute que des bandeaux (connexion, suspension) et la confirmation d'abandon.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from dataclasses import dataclass

import pygame

from aiematour.client.display import couleur_theme, texte
from aiematour.client.game_client import EtatConnexion
from aiematour.client.layout import HAUTEUR_CONTENU_PARTIE
from aiematour.client.resolution import Resolution
from aiematour.client.session_duel import JoueurSalon, Phase, SessionDuel
from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN
from aiematour.resources.theme import Theme

LARGEUR = LARGEUR_TERRAIN
HAUTEUR = HAUTEUR_CONTENU_PARTIE
CENTRE_X = LARGEUR // 2

FOND = (28, 30, 42)
PANNEAU = (44, 47, 66)
TEXTE = (235, 235, 240)
TEXTE_DISCRET = (150, 154, 175)
ACCENT = (70, 140, 230)
VERT = (70, 180, 110)
ORANGE = (235, 150, 50)
ROUGE = (210, 70, 70)
BOUTON_INACTIF = (70, 72, 90)

AIDE_SORTIE_DUEL = "Échap : retour au salon"
TEXTE_ABANDON = "Quitter la partie ? Elle sera perdue."


class Action(enum.Enum):
    PRET = "pret"
    QUITTER_SALON = "quitter_salon"
    ANNULER = "annuler"
    CHOISIR = "choisir"
    RETOUR_MENU = "retour_menu"


@dataclass(frozen=True, slots=True)
class Bouton:
    action: Action
    libelle: str
    zone: pygame.Rect
    actif: bool = True
    salon_id: str = ""  # pour ``CHOISIR`` : le code du salon visé


def _bouton(action: Action, libelle: str, y: int, actif: bool = True) -> Bouton:
    return Bouton(action, libelle, pygame.Rect(CENTRE_X - 150, y, 300, 52), actif)


def boutons_session(session: SessionDuel) -> list[Bouton]:
    """Boutons de l'écran courant (hors partie)."""
    if session.phase is Phase.PARTIE:
        return []  # le terrain n'a pas de bouton : touches seulement
    if session.phase is Phase.FERMEE:
        return [_bouton(Action.RETOUR_MENU, "Retour au menu", HAUTEUR - 130)]
    if session.phase is Phase.SALON and session.salon is not None:
        libelle_pret = "Jouer" if session.salon.mode == "solo" else "Prêt"
        return [
            _bouton(
                Action.PRET,
                libelle_pret,
                HAUTEUR - 200,
                session.salon.peut_se_declarer_pret,
            ),
            _bouton(Action.QUITTER_SALON, "Quitter le salon", HAUTEUR - 130),
        ]
    if session.phase is Phase.CHOIX:
        choix = [
            Bouton(
                Action.CHOISIR,
                f"{ouvert.salon_id}  —  {ouvert.createur}",
                pygame.Rect(CENTRE_X - 150, 150 + rang * 62, 300, 52),
                salon_id=ouvert.salon_id,
            )
            for rang, ouvert in enumerate(session.salons_ouverts[:5])
        ]
        return [*choix, _bouton(Action.ANNULER, "Annuler", HAUTEUR - 130)]
    return [_bouton(Action.ANNULER, "Annuler", HAUTEUR - 130)]


def _lignes(police: pygame.font.Font, contenu: str, largeur: int) -> list[str]:
    """Découpe ``contenu`` en lignes qui tiennent dans ``largeur`` pixels."""
    lignes: list[str] = []
    courante = ""
    for mot in contenu.split():
        essai = f"{courante} {mot}".strip()
        if courante and police.size(essai)[0] > largeur:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    if courante:
        lignes.append(courante)
    return lignes


def _paragraphe(
    ecran: pygame.Surface,
    police: pygame.font.Font,
    contenu: str,
    y: int,
    couleur: tuple[int, int, int],
    theme: Theme | None,
    interligne: int = 22,
) -> int:
    for ligne in _lignes(police, contenu, LARGEUR - 60):
        texte(ecran, police, ligne, CENTRE_X, y, couleur, theme)
        y += interligne
    return y


def _dessiner_bouton(
    ecran: pygame.Surface,
    police: pygame.font.Font,
    bouton: Bouton,
    survol: tuple[int, int] | None,
    theme: Theme | None,
) -> None:
    accent = couleur_theme(theme, ("interface", "accent"), defaut=ACCENT)
    if not bouton.actif:
        couleur = BOUTON_INACTIF
    elif survol is not None and bouton.zone.collidepoint(survol):
        couleur = (
            min(accent[0] + 25, 255),
            min(accent[1] + 25, 255),
            min(accent[2] + 25, 255),
        )
    else:
        couleur = accent
    pygame.draw.rect(ecran, couleur, bouton.zone, border_radius=10)
    texte(
        ecran,
        police,
        bouton.libelle,
        bouton.zone.centerx,
        bouton.zone.centery,
        TEXTE if bouton.actif else TEXTE_DISCRET,
        theme,
    )


def _ligne_joueur(
    ecran: pygame.Surface,
    police: pygame.font.Font,
    joueur: JoueurSalon | None,
    y: int,
    theme: Theme | None,
) -> None:
    zone = pygame.Rect(30, y, LARGEUR - 60, 54)
    pygame.draw.rect(ecran, PANNEAU, zone, border_radius=10)
    if joueur is None:
        texte(
            ecran,
            police,
            "En attente d'un joueur…",
            CENTRE_X,
            zone.centery,
            TEXTE_DISCRET,
            theme,
        )
        return
    nom = f"{joueur.pseudo} (vous)" if joueur.moi else joueur.pseudo
    image = police.render(nom, True, TEXTE)
    ecran.blit(image, image.get_rect(midleft=(zone.x + 16, zone.centery)))
    etat, couleur = ("Prêt", VERT) if joueur.pret else ("Pas prêt", TEXTE_DISCRET)
    image = police.render(etat, True, couleur)
    ecran.blit(image, image.get_rect(midright=(zone.right - 16, zone.centery)))


def dessiner_bandeau(
    ecran: pygame.Surface,
    police: pygame.font.Font,
    session: SessionDuel,
    theme: Theme | None = None,
) -> None:
    """Bandeau en haut de l'écran : connexion perdue, reprise réussie, information."""
    statut = session.connexion
    if statut.etat is EtatConnexion.RECONNEXION:
        message, couleur = "Connexion perdue : reconnexion en cours…", ORANGE
    elif session.notice:
        message, couleur = session.notice, ACCENT
    else:
        return
    pygame.draw.rect(ecran, couleur, (0, 0, LARGEUR, 30))
    texte(ecran, police, message, CENTRE_X, 15, TEXTE, theme)


def dessiner_session(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    session: SessionDuel,
    theme: Theme | None = None,
    survol: tuple[int, int] | None = None,
) -> list[Bouton]:
    """Dessine l'écran de la session (hors partie) et rend ses boutons."""
    petite, grande = polices
    ecran.fill(couleur_theme(theme, ("interface", "fond"), defaut=FOND))
    titre = "Solo contre l'IA" if session.mode_solo else "Duel en réseau local"
    texte(ecran, grande, titre, CENTRE_X, 70, TEXTE, theme)

    if session.phase is Phase.SALON and session.salon is not None:
        salon = session.salon
        joueurs: list[JoueurSalon | None] = list(salon.joueurs)
        if salon.mode != "solo":
            joueurs += [None] * (2 - len(joueurs))
        texte(
            ecran,
            petite,
            "Salon solo" if salon.mode == "solo" else "Salon",
            CENTRE_X,
            130,
            TEXTE_DISCRET,
            theme,
        )
        for rang, joueur in enumerate(joueurs[:2]):
            _ligne_joueur(ecran, petite, joueur, 160 + rang * 66, theme)
        y = 240 if salon.mode == "solo" else 320
        _paragraphe(ecran, petite, salon.consigne, y, TEXTE, theme)
        if salon.mode != "solo" and salon.salon_id:
            texte(ecran, petite, "Code du salon", CENTRE_X, 392, TEXTE_DISCRET, theme)
            texte(ecran, grande, salon.salon_id, CENTRE_X, 428, ACCENT, theme)
            texte(
                ecran,
                petite,
                f"Serveur : {session.adresse}",
                CENTRE_X,
                470,
                TEXTE,
                theme,
            )
            if not salon.complet:
                _paragraphe(
                    ecran,
                    petite,
                    "Communiquez le serveur et le code à votre adversaire.",
                    500,
                    TEXTE_DISCRET,
                    theme,
                )
    elif session.phase is Phase.FERMEE:
        couleur = ROUGE if session.erreur else TEXTE
        titre = "Impossible de continuer" if session.erreur else "Session terminée"
        texte(ecran, grande, titre, CENTRE_X, 190, couleur, theme)
        _paragraphe(ecran, petite, session.message or "", 250, TEXTE, theme)
    elif session.phase is Phase.PARTIE:
        texte(ecran, petite, "Préparation de la partie…", CENTRE_X, 240, TEXTE, theme)
    elif session.phase is Phase.CHOIX:
        texte(ecran, petite, "Salons ouverts", CENTRE_X, 120, TEXTE_DISCRET, theme)
        if not session.salons_ouverts:
            _paragraphe(
                ecran,
                petite,
                f"Aucun salon ouvert sur {session.adresse}. La liste se met à jour "
                "toute seule : demandez à votre adversaire de créer le sien.",
                240,
                TEXTE,
                theme,
            )
    elif session.attend_serveur:
        texte(ecran, grande, "En attente du serveur", CENTRE_X, 170, ORANGE, theme)
        _paragraphe(ecran, petite, session.message or "", 230, TEXTE, theme)
    else:
        _paragraphe(ecran, petite, session.message or "Connexion…", 240, TEXTE, theme)

    boutons = boutons_session(session)
    for bouton in boutons:
        _dessiner_bouton(ecran, petite, bouton, survol, theme)
    dessiner_bandeau(ecran, petite, session, theme)
    return boutons


def traiter_evenements_session(
    evenements: Iterable[pygame.event.Event],
    session: SessionDuel,
    resolution: Resolution,
    boutons: list[Bouton],
) -> bool:
    """Applique clics et touches de l'écran de session ; ``False`` pour quitter."""
    continuer = True

    def appliquer(action: Action, choix: str = "") -> None:
        nonlocal continuer
        if action is Action.PRET:
            session.pret()
        elif action is Action.CHOISIR:
            session.choisir_salon(choix)
        elif action in (Action.QUITTER_SALON, Action.ANNULER):
            session.quitter_salon()
        elif action is Action.RETOUR_MENU:
            continuer = False

    for evenement in evenements:
        if evenement.type == pygame.QUIT:
            continuer = False
        elif evenement.type == pygame.KEYDOWN:
            if (
                evenement.key in (pygame.K_RETURN, pygame.K_SPACE)
                and session.phase is Phase.SALON
            ):
                appliquer(Action.PRET)
            elif evenement.key == pygame.K_ESCAPE:
                appliquer(
                    Action.RETOUR_MENU
                    if session.phase is Phase.FERMEE
                    else Action.QUITTER_SALON
                )
        elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
            position = resolution.souris(evenement.pos)
            if position is None:
                continue
            for bouton in boutons:
                if bouton.actif and bouton.zone.collidepoint(position):
                    appliquer(bouton.action, bouton.salon_id)
                    break
    return continuer


def dessiner_surcouche_partie(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    session: SessionDuel,
    *,
    confirmation_abandon: bool,
    theme: Theme | None = None,
) -> None:
    """Ajoute au terrain : bandeau de connexion, partie suspendue, aide, confirmation."""
    petite, grande = polices
    if session.partie_terminee:
        if session.raison_fin == "abandon":
            texte(
                ecran,
                petite,
                "(par abandon)",
                CENTRE_X,
                HAUTEUR_TERRAIN // 2 + 62,
                TEXTE_DISCRET,
                theme,
            )
    else:
        texte(
            ecran,
            petite,
            "Échap : quitter la partie",
            LARGEUR - 90,
            HAUTEUR_TERRAIN - 12,
            TEXTE_DISCRET,
            theme,
        )
    if session.partie_suspendue:
        pygame.draw.rect(ecran, ORANGE, (0, 36, LARGEUR, 26))
        texte(
            ecran,
            petite,
            "Partie suspendue : l'adversaire est injoignable…",
            CENTRE_X,
            49,
            TEXTE,
            theme,
        )
    dessiner_bandeau(ecran, petite, session, theme)
    if confirmation_abandon:
        voile = pygame.Surface((LARGEUR, HAUTEUR), pygame.SRCALPHA)
        voile.fill((0, 0, 0, 170))
        ecran.blit(voile, (0, 0))
        zone = pygame.Rect(30, HAUTEUR_TERRAIN // 2 - 70, LARGEUR - 60, 140)
        pygame.draw.rect(ecran, PANNEAU, zone, border_radius=12)
        texte(ecran, grande, "Abandonner ?", CENTRE_X, zone.y + 36, TEXTE, theme)
        texte(ecran, petite, TEXTE_ABANDON, CENTRE_X, zone.y + 76, TEXTE, theme)
        texte(
            ecran,
            petite,
            "Entrée : quitter    Échap : continuer",
            CENTRE_X,
            zone.y + 108,
            TEXTE_DISCRET,
            theme,
        )


__all__ = [
    "AIDE_SORTIE_DUEL",
    "Action",
    "Bouton",
    "boutons_session",
    "dessiner_bandeau",
    "dessiner_session",
    "dessiner_surcouche_partie",
    "traiter_evenements_session",
]

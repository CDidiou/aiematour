"""Écran d'une session réseau (solo ou duel) : salon, partie et retour au salon.

L'écran porte une ``SessionDuel`` et, selon sa phase, affiche les écrans de salon
(``ecrans_duel``) ou le terrain (``display``). Il vit dans la fenêtre unique de
l'application ; il en sort par deux demandes : « retour au menu » (la session est
terminée) ou « fermer l'application » (fermeture de la fenêtre).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Mapping
from typing import cast

import pygame

from aiematour.client.controls import traiter_evenements
from aiematour.client.display import dessiner
from aiematour.client.ecrans_duel import (
    AIDE_SORTIE_DUEL,
    Bouton,
    dessiner_session,
    dessiner_surcouche_partie,
    traiter_evenements_session,
)
from aiematour.client.effets import Effets, Origine
from aiematour.client.game import jouer_musique, son_de_fin
from aiematour.client.layout import GameLayout, position_locale
from aiematour.client.rendering.champ import couleur_theme
from aiematour.client.rendering.emoji import NOMS_IMAGES_REACTIONS, RenduEmoji
from aiematour.client.rendering.identity import (
    LIBELLES_REACTIONS,
    GeometrieReactions,
)
from aiematour.client.resolution import Resolution
from aiematour.client.session_duel import Phase, SessionDuel
from aiematour.client.view import Issue, VueJeu
from aiematour.common.actions import ResultatAction
from aiematour.common.reactions import REACTIONS
from aiematour.resources.manager import GestionnaireRessources

log = logging.getLogger(__name__)

# Une réaction par seconde au plus ; l'animation (2,5 s) est dans ``effets``.
DELAI_ENTRE_REACTIONS_S = 1.0
# Police d'emoji : déclarée par le thème (clé ``emoji`` de ``[polices]``).
NOM_POLICE_EMOJI = "emoji"
# 109 px est la taille native des polices d'emoji en bitmaps (Noto Color Emoji) ;
# l'emoji est ensuite réduit à la hauteur voulue, par ``RenduEmoji``.
TAILLE_POLICE_EMOJI = 109


def evenements_de_partie(
    evenements: Iterable[pygame.event.Event],
    session: SessionDuel,
    confirmation: bool,
) -> tuple[list[pygame.event.Event], bool]:
    """Réserve Échap et Entrée à la sortie de partie ; rend le reste au terrain.

    Échap sur une partie finie revient au salon ; sur une partie en cours il
    demande confirmation (abandonner, c'est perdre). Pendant la confirmation,
    seule la fermeture de la fenêtre atteint encore le terrain.
    """
    restants: list[pygame.event.Event] = []
    for evenement in evenements:
        if session.phase is not Phase.PARTIE:
            break  # on vient de quitter la partie : le reste n'est plus pour elle
        touche = evenement.key if evenement.type == pygame.KEYDOWN else None
        if touche == pygame.K_ESCAPE:
            if session.partie_terminee:
                session.quitter_partie()
            else:
                confirmation = not confirmation
        elif touche in (pygame.K_RETURN, pygame.K_KP_ENTER) and confirmation:
            session.quitter_partie()
            confirmation = False
        elif not confirmation or evenement.type == pygame.QUIT:
            restants.append(evenement)
    return restants, confirmation


class EcranSession:
    """Salon et partie d'une ``SessionDuel``, dans la fenêtre de l'application."""

    def __init__(
        self,
        session: SessionDuel,
        *,
        ecran_fenetre: pygame.Surface,
        polices: tuple[pygame.font.Font, pygame.font.Font],
        images: Mapping[str, pygame.Surface],
        ressources: GestionnaireRessources,
        resolution: Resolution,
        retour_menu: Callable[[], None],
        fermer_application: Callable[[], None],
    ) -> None:
        self.session = session
        self._fenetre = ecran_fenetre
        self._polices = polices
        self._images = images
        self._ressources = ressources
        self._resolution = resolution
        self._retour_menu = retour_menu
        self._fermer_application = fermer_application

        self._boutons: list[Bouton] = []
        self._choisi = 0
        self._afficher_portee = True
        self._confirmation = False
        self._resultat_action: ResultatAction | None = None
        self._issue_precedente: Issue | None = None
        self._musique = False
        self._vue: VueJeu | None = None
        self._effets = Effets()
        self._rendu_emoji: RenduEmoji | None = None
        self._dernier_envoi_reaction = -10.0
        self._temps_session = 0.0

    # -- Cycle de vie ---------------------------------------------------------------

    def entrer(self) -> None:
        log.info("Début de la session %s", "solo" if self.session.mode_solo else "duel")

    def quitter(self) -> None:
        if self._musique:
            self._musique = False
            jouer_musique(self._ressources, active=False)
        self.session.fermer()  # idempotent ; aucun serveur à arrêter côté client
        log.info("Fin de la session %s", "solo" if self.session.mode_solo else "duel")

    # -- Boucle ---------------------------------------------------------------------

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None:
        session = self.session
        if any(e.type == pygame.QUIT for e in evenements):
            self._fermer_application()
            return
        partie = session.partie if session.phase is Phase.PARTIE else None
        if partie is not None:
            restants, self._confirmation = evenements_de_partie(
                evenements, session, self._confirmation
            )
            vue = partie.vue() if session.partie is not None else None
            if session.partie is not None and vue is not None:
                restants = self._traiter_reactions(restants)
                continuer, self._choisi, self._afficher_portee = traiter_evenements(
                    restants,
                    session.partie,
                    self._resolution,
                    self._choisi,
                    self._fenetre,
                    ressources=self._ressources,
                    afficher_portee=self._afficher_portee,
                    mon_camp=vue.mon_camp,
                )
                if not continuer:
                    self._fermer_application()
        else:
            self._confirmation = False
            if not traiter_evenements_session(
                evenements, session, self._resolution, self._boutons
            ):
                self._retour_menu()  # « Retour au menu » (la fermeture est traitée plus haut)

    def mettre_a_jour(self, ecoule: float) -> None:
        session = self.session
        session.mettre_a_jour(ecoule)
        self._temps_session += max(0.0, ecoule)
        self._effets.mettre_a_jour(ecoule)
        reaction = session.reaction_adverse
        if reaction is not None:
            emoji = reaction.get("reaction")
            if isinstance(emoji, str):
                self._effets.ajouter(emoji, Origine.ADVERSAIRE)
            session.reaction_adverse = None
        partie = session.partie if session.phase is Phase.PARTIE else None
        if (partie is not None) != self._musique:
            self._musique = partie is not None
            jouer_musique(self._ressources, active=self._musique)
        self._vue = partie.vue() if partie is not None else None
        if partie is None or self._vue is None:
            return
        resultats = partie.retirer_resultats()
        if resultats:
            self._resultat_action = resultats[-1]
        nom_son = son_de_fin(self._issue_precedente, self._vue.issue)
        if nom_son is not None and nom_son in self._ressources.theme.sons:
            try:
                self._ressources.son(nom_son).play()
            except Exception:
                log.debug("Effet sonore %s indisponible", nom_son, exc_info=True)
        self._issue_precedente = self._vue.issue

    def dessiner(self, surface: pygame.Surface) -> None:
        session, theme = self.session, self._ressources.theme
        vue = self._vue
        if session.phase is Phase.PARTIE and vue is not None:
            salon = session.salon
            joueur = salon.moi.pseudo if salon and salon.moi else session.pseudo
            if session.mode_solo:
                adversaire = f"IA ({session.difficulte.upper()})"
            else:
                adversaire = (
                    salon.adversaire.pseudo
                    if salon and salon.adversaire
                    else "Adversaire"
                )
            dessiner(
                surface,
                self._polices,
                vue,
                self._choisi,
                self._images,
                self._resultat_action,
                theme,
                afficher_portee=self._afficher_portee,
                aide_sortie=AIDE_SORTIE_DUEL,
                nom_joueur=joueur,
                nom_adversaire=adversaire,
                effets=self._effets.actifs,
                rendu_emoji=self._emoji(),
            )
            surface_contenu = surface.subsurface(GameLayout.creer().contenu_partie)
            dessiner_surcouche_partie(
                surface_contenu,
                self._polices,
                session,
                confirmation_abandon=self._confirmation,
                theme=theme,
            )
        else:
            self._resultat_action, self._issue_precedente = None, None
            souris = self._resolution.souris(pygame.mouse.get_pos())
            self._boutons = dessiner_session(
                surface, self._polices, session, theme, souris
            )

    def _traiter_reactions(
        self, evenements: list[pygame.event.Event]
    ) -> list[pygame.event.Event]:
        """Envoie la réaction correspondant à une des deux cases fixes."""
        restants = []
        layout = GameLayout.creer()
        geometrie = GeometrieReactions(layout.identite_basse.width)
        for evenement in evenements:
            if evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
                position = self._resolution.souris(evenement.pos)
                if position is None:
                    continue
                locale = position_locale(layout.identite_basse, position)
                if locale is not None:
                    index = geometrie.index_a(locale)
                    if index is not None:
                        self._envoyer_reaction(REACTIONS[index])
                        continue
            restants.append(evenement)
        return restants

    def _envoyer_reaction(self, reaction: str) -> None:
        """Envoie la réaction choisie, au plus une par ``DELAI_ENTRE_REACTIONS_S``."""
        if self._temps_session - self._dernier_envoi_reaction < DELAI_ENTRE_REACTIONS_S:
            return
        self._effets.ajouter(reaction, Origine.MOI)
        self._dernier_envoi_reaction = self._temps_session
        self.session.envoyer_reaction(reaction)

    def _emoji(self) -> RenduEmoji:
        """Rendu des emoji, créé au premier besoin avec les ressources du thème.

        Les images d'emoji du thème passent avant la police d'emoji, qui n'est
        chargée que s'il manque l'image d'un emoji.
        """
        if self._rendu_emoji is None:
            declarees = getattr(self._ressources.theme, "images", {})
            images = {
                emoji: self._image_theme(nom)
                for emoji, nom in NOMS_IMAGES_REACTIONS.items()
                if nom in declarees
            }
            police = None
            if len(images) < len(NOMS_IMAGES_REACTIONS):
                police = cast(
                    pygame.font.Font,
                    self._ressources.police(NOM_POLICE_EMOJI, TAILLE_POLICE_EMOJI),
                )
            couleur = couleur_theme(
                self._ressources.theme,
                ("game", "hud", "texte"),
                ("general", "texte"),
                defaut=(255, 255, 255),
            )
            self._rendu_emoji = RenduEmoji(police, self._polices[0], couleur, images)
        return self._rendu_emoji

    def _image_theme(self, nom: str) -> pygame.Surface:
        image = cast(pygame.Surface, self._ressources.image(nom))
        # Le format d'affichage accélère les blits ; sans fenêtre (tests), on garde l'original.
        if pygame.display.get_init() and pygame.display.get_surface():
            return image.convert_alpha()
        return image


__all__ = [
    "LIBELLES_REACTIONS",
    "EcranSession",
    "GeometrieReactions",
    "evenements_de_partie",
]

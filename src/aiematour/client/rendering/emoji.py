"""Rendu des emoji de réaction, avec repli ASCII et cache.

Un emoji vient du thème, dans cet ordre : son image (clés de
``NOMS_IMAGES_REACTIONS`` dans ``[images]``), puis la police d'emoji (clé ``emoji``
de ``[polices]``), puis son libellé ASCII. Ce module ne cherche aucune police sur
le système.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

import pygame

from aiematour.common.identifiants import IDENTIFIANTS_REACTIONS

log = logging.getLogger(__name__)

BLANC = (255, 255, 255)
# Dernier point de code des usages privés : aucune police n'y dessine de glyphe.
CARACTERE_ABSENT = "\U0010fffd"
LIBELLES_REACTIONS: dict[str, str] = {"😂": "RIRE", "😡": "GRR"}
# Noms des images d'emoji dans la section ``[images]`` du thème : ce sont les
# identifiants logiques partagés avec les autres clients.
NOMS_IMAGES_REACTIONS: dict[str, str] = IDENTIFIANTS_REACTIONS


def _sait_dessiner(police: pygame.font.Font, reaction: str) -> bool:
    """Vrai si la police a un glyphe pour ``reaction``.

    ``Font.metrics`` ne le dit pas : une police sans le glyphe répond avec celui
    du caractère manquant (le petit carré). On compare donc le rendu de l'emoji
    à celui d'un point de code qu'aucune police ne possède.
    """
    try:
        rendu = police.render(reaction, True, BLANC)
    except (UnicodeError, ValueError, pygame.error) as erreur:
        log.warning("Emoji %r : rendu impossible avec la police (%s)", reaction, erreur)
        return False
    if rendu.get_width() == 0 or rendu.get_height() == 0:
        return False
    try:
        absent = police.render(CARACTERE_ABSENT, True, BLANC)
    except (UnicodeError, ValueError, pygame.error):
        # Le caractère manquant est vide dans cette police (largeur nulle, que
        # Pygame refuse de rendre) : l'emoji, lui, a bien été dessiné.
        return True
    return rendu.get_size() != absent.get_size() or (
        pygame.image.tobytes(rendu, "RGBA") != pygame.image.tobytes(absent, "RGBA")
    )


def rendre_reaction(
    reaction: str,
    police_emoji: pygame.font.Font,
    police_repli: pygame.font.Font,
    couleur: tuple[int, int, int] = BLANC,
) -> pygame.Surface:
    """Rend un emoji, ou son libellé ASCII si la police ne le prend pas en charge."""
    if _sait_dessiner(police_emoji, reaction):
        return police_emoji.render(reaction, True, couleur)
    libelle = LIBELLES_REACTIONS.get(reaction, "REACTION")
    return police_repli.render(libelle, True, couleur)


class RenduEmoji:
    """Emoji rendus une seule fois, puis servis depuis un cache.

    ``surface(reaction)`` prend l'image du thème si elle existe, sinon la police
    d'emoji, sinon le libellé ASCII. Avec ``hauteur``, une image ou un vrai emoji
    est réduit à cette hauteur ; un libellé de repli garde sa taille.
    """

    def __init__(
        self,
        police_emoji: pygame.font.Font | None,
        police_repli: pygame.font.Font,
        couleur: tuple[int, int, int] = BLANC,
        images: Mapping[str, pygame.Surface] | None = None,
    ) -> None:
        self._images = dict(images or {})
        self._police_emoji = police_emoji
        self._police_repli = police_repli
        self._couleur = couleur
        self._cache: dict[tuple[str, int | None], pygame.Surface] = {}

    def surface(self, reaction: str, hauteur: int | None = None) -> pygame.Surface:
        cle = (reaction, hauteur)
        rendu = self._cache.get(cle)
        if rendu is None:
            dessinable = True
            if reaction in self._images:
                rendu = self._images[reaction]
            elif self._police_emoji is not None and _sait_dessiner(
                self._police_emoji, reaction
            ):
                rendu = self._police_emoji.render(reaction, True, self._couleur)
            else:
                dessinable = False
                log.warning(
                    "Emoji %r sans image (%s) ni glyphe dans la police du thème "
                    "(clé « emoji » de [polices]) : libellé ASCII affiché à la place",
                    reaction,
                    NOMS_IMAGES_REACTIONS.get(reaction, "?"),
                )
                libelle = LIBELLES_REACTIONS.get(reaction, "REACTION")
                rendu = self._police_repli.render(libelle, True, self._couleur)
            if hauteur is not None and dessinable:
                echelle = hauteur / rendu.get_height()
                rendu = pygame.transform.smoothscale(
                    rendu, (max(1, round(rendu.get_width() * echelle)), hauteur)
                )
            self._cache[cle] = rendu
        return rendu


__all__ = [
    "LIBELLES_REACTIONS",
    "NOMS_IMAGES_REACTIONS",
    "RenduEmoji",
    "rendre_reaction",
]

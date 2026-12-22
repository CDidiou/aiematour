"""Adaptateur graphique utilisant les objets natifs de Pygame.

Cet adaptateur implémente uniquement le protocole graphique. Le chargement et
le contrôle des sons relèvent d'un adaptateur audio séparé.

Le module ``pygame`` est importé à la construction de l'adaptateur, et non à
l'import du package ``resources`` : le serveur peut ainsi importer les
contrats communs sans installer la dépendance client ``pygame-ce``.
L'adaptateur ne crée ni ne détruit la fenêtre ou le contexte d'affichage de
l'application et n'appelle jamais ``pygame.quit()``.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pygame


logger = logging.getLogger(__name__)


class AdaptateurPygame:
    """Charge des images ``Surface`` et des polices ``pygame.font.Font``.

    Args:
        taille_image_remplacement: Dimensions en pixels de l'image neutre.
        couleur_remplacement: Couleur RGB ou RGBA de son fond.

    L'adaptateur ne possède pas le contexte d'affichage Pygame. Il conserve
    seulement les références nécessaires à la création des ressources.
    """

    def __init__(
        self,
        *,
        taille_image_remplacement: tuple[int, int] = (64, 64),
        couleur_remplacement: tuple[int, ...] = (128, 128, 128),
    ) -> None:
        largeur, hauteur = taille_image_remplacement
        if (
            isinstance(largeur, bool)
            or isinstance(hauteur, bool)
            or not isinstance(largeur, int)
            or not isinstance(hauteur, int)
            or largeur <= 0
            or hauteur <= 0
        ):
            raise ValueError("La taille de l'image de remplacement doit être positive")
        if (
            not isinstance(couleur_remplacement, tuple)
            or len(couleur_remplacement) not in (3, 4)
            or any(
                isinstance(composante, bool)
                or not isinstance(composante, int)
                or not 0 <= composante <= 255
                for composante in couleur_remplacement
            )
        ):
            raise ValueError(
                "La couleur de remplacement doit être un tuple RGB ou RGBA"
            )

        # Import différé : pygame-ce reste une dépendance facultative du client.
        import pygame

        self._pygame = pygame
        self._taille_remplacement = taille_image_remplacement
        self._couleur_remplacement = couleur_remplacement
        self._ferme = False

    def charger_image(self, chemin: Path) -> pygame.Surface:
        """Charge une image et retourne la Surface produite par Pygame.

        La Surface est conservée dans son format d'origine afin que le
        chargement fonctionne également avant la création de la fenêtre
        d'affichage (cas des tests et du préchargement anticipé).
        """
        self._verifier_ouvert()
        surface: pygame.Surface = self._pygame.image.load(str(Path(chemin)))
        return surface

    def image_remplacement(self, nom: str) -> pygame.Surface:
        """Crée une Surface neutre avec une croix claire au centre.

        ``nom`` n'est pas utilisé : il est exigé par le protocole
        ``AdaptateurGraphique``, d'autres adaptateurs pouvant s'en servir.
        """
        self._verifier_ouvert()
        moteur = self._pygame
        largeur, hauteur = self._taille_remplacement
        surface: pygame.Surface = moteur.Surface(
            (largeur, hauteur), flags=moteur.SRCALPHA
        )
        surface.fill(self._couleur_remplacement)

        longueur = min(largeur, hauteur) // 2
        centre_x, centre_y = largeur // 2, hauteur // 2
        couleur_croix = (255, 255, 255)
        moteur.draw.line(
            surface,
            couleur_croix,
            (centre_x - longueur, centre_y - longueur),
            (centre_x + longueur, centre_y + longueur),
            width=max(1, min(3, longueur // 8)),
        )
        moteur.draw.line(
            surface,
            couleur_croix,
            (centre_x - longueur, centre_y + longueur),
            (centre_x + longueur, centre_y - longueur),
            width=max(1, min(3, longueur // 8)),
        )
        return surface

    def charger_police(self, chemin: Path, taille: int) -> pygame.font.Font:
        """Charge un fichier de police avec ``pygame.font.Font``."""
        self._verifier_ouvert()
        self._verifier_taille_police(taille)
        self._initialiser_polices_si_necessaire()
        # logger.info(f"Tentative chargement police : {chemin} (taille={taille})")
        return self._pygame.font.Font(str(Path(chemin)), taille)

    def police_systeme(self, taille: int, gras: bool = False) -> pygame.font.Font:
        """Crée une police système Pygame de la taille et du style demandés."""
        self._verifier_ouvert()
        self._verifier_taille_police(taille)
        self._initialiser_polices_si_necessaire()
        return self._pygame.font.SysFont(None, taille, bold=gras)

    def fermer(self) -> None:
        """Interdit les nouveaux chargements sans arrêter Pygame globalement.

        Le sous-système font et l'affichage peuvent être partagés avec le
        reste du client. Leur arrêt appartient donc à l'application, pas à
        cet adaptateur.
        """
        self._ferme = True

    def _initialiser_polices_si_necessaire(self) -> None:
        font = self._pygame.font
        if not font.get_init():
            font.init()

    @staticmethod
    def _verifier_taille_police(taille: int) -> None:
        if isinstance(taille, bool) or not isinstance(taille, int) or taille <= 0:
            raise ValueError("La taille d'une police doit être un entier positif")

    def _verifier_ouvert(self) -> None:
        if self._ferme:
            raise RuntimeError("L'adaptateur Pygame est fermé")


__all__ = ["AdaptateurPygame"]

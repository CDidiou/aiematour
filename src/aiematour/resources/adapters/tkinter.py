"""Adaptateur graphique utilisant les objets natifs de Tkinter.

L'adaptateur doit être construit après la création de la fenêtre Tk (ou du
widget maître). Il ne crée ni ne détruit la fenêtre : son cycle de vie reste
celui de l'application.

Les images PNG sont chargées avec ``tkinter.PhotoImage``. Pour les polices,
Tkinter ne sait pas charger directement un fichier TTF à partir d'un chemin
sur toutes les plateformes. Le nom de famille est donc déduit du nom du
fichier (par exemple ``arial.ttf`` -> ``Arial``) et doit être installé dans
le système. Si cette famille n'est pas disponible, le chargeur peut utiliser
la police système de remplacement.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import tkinter as tk
    from tkinter import font as tkfont


class AdaptateurTkinter:
    """Crée des images ``PhotoImage`` et des polices ``tkinter.font.Font``.

    Args:
        maitre: Fenêtre ou widget Tkinter existant. Il sert de maître aux
            images et aux polices créées.
        taille_image_remplacement: Dimensions en pixels de l'image de
            remplacement, par défaut ``(64, 64)``.
        couleur_remplacement: Couleur de fond de l'image de remplacement.

    L'adaptateur ne possède pas ``maitre`` et ne le détruit jamais.
    """

    def __init__(
        self,
        maitre: tk.Misc,
        *,
        taille_image_remplacement: tuple[int, int] = (64, 64),
        couleur_remplacement: str = "#808080",
    ) -> None:
        if maitre is None:
            raise TypeError("Un widget maître Tkinter doit être fourni")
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

        # Import différé : les modules serveur peuvent importer le package
        # resources sans initialiser Tkinter ni nécessiter un affichage.
        import tkinter as tk
        from tkinter import font as tkfont

        self._tk = tk
        self._tkfont = tkfont
        self._maitre = maitre
        self._taille_remplacement = taille_image_remplacement
        self._couleur_remplacement = couleur_remplacement
        self._ferme = False
        self._polices_creees: list[tkfont.Font] = []

    def charger_image(self, chemin: Path) -> tk.PhotoImage:
        """Charge une image depuis un fichier pris en charge par Tkinter."""
        self._verifier_ouvert()
        return self._tk.PhotoImage(master=self._maitre, file=str(chemin))

    def image_remplacement(self, nom: str) -> tk.PhotoImage:
        """Crée une image neutre avec une croix pour signaler l'absence."""
        self._verifier_ouvert()
        largeur, hauteur = self._taille_remplacement
        image = self._tk.PhotoImage(
            master=self._maitre,
            width=largeur,
            height=hauteur,
        )
        image.put(self._couleur_remplacement, to=(0, 0, largeur, hauteur))

        # Croix claire au centre : le dessin reste volontairement simple et
        # ne dépend d'aucune bibliothèque d'imagerie supplémentaire.
        couleur_croix = "#FFFFFF"
        longueur = min(largeur, hauteur) // 2
        centre_x, centre_y = largeur // 2, hauteur // 2
        for decalage in range(-longueur, longueur + 1):
            x1, y1 = centre_x + decalage, centre_y + decalage
            x2, y2 = centre_x + decalage, centre_y - decalage
            if 0 <= x1 < largeur and 0 <= y1 < hauteur:
                image.put(couleur_croix, to=(x1, y1, x1 + 1, y1 + 1))
            if 0 <= x2 < largeur and 0 <= y2 < hauteur:
                image.put(couleur_croix, to=(x2, y2, x2 + 1, y2 + 1))
        return image

    def charger_police(self, chemin: Path, taille: int) -> tkfont.Font:
        """Crée une police Tk à partir du nom de famille déduit du fichier.

        Tkinter ne charge pas le fichier TTF lui-même : la famille
        correspondante doit être installée sur le système. Une famille
        absente provoque une erreur afin que ``ChargeurRessources`` puisse
        sélectionner sa police système de remplacement.
        """
        self._verifier_ouvert()
        chemin = Path(chemin)
        famille_demandee = chemin.stem.replace("_", " ").replace("-", " ")
        familles = self._familles_polices()
        famille = next(
            (
                candidate
                for candidate in familles
                if candidate.casefold() == famille_demandee.casefold()
            ),
            None,
        )
        if famille is None:
            raise RuntimeError(
                f"La famille de police {famille_demandee!r} n'est pas installée"
            )
        return self._creer_police(famille, taille, gras=False)

    def police_systeme(self, taille: int, gras: bool = False) -> tkfont.Font:
        """Crée une police basée sur la police Tk par défaut."""
        self._verifier_ouvert()
        police_defaut = self._tkfont.nametofont("TkDefaultFont", root=self._maitre)
        famille = police_defaut.actual("family")
        return self._creer_police(famille, taille, gras=gras)

    def fermer(self) -> None:
        """Libère les références aux polices créées sans détruire la fenêtre."""
        if self._ferme:
            return
        self._ferme = True
        self._polices_creees.clear()

    def _familles_polices(self) -> tuple[str, ...]:
        """Retourne les familles connues de Tk pour le maître courant."""
        return tuple(self._tkfont.families(root=self._maitre))

    def _creer_police(self, famille: str, taille: int, *, gras: bool) -> tkfont.Font:
        police = self._tkfont.Font(
            root=self._maitre,
            family=famille,
            size=taille,
            weight="bold" if gras else "normal",
        )
        self._polices_creees.append(police)
        return police

    def _verifier_ouvert(self) -> None:
        if self._ferme:
            raise RuntimeError("L'adaptateur Tkinter est fermé")


__all__ = ["AdaptateurTkinter"]

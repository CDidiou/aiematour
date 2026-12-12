"""Carte de personnage pour le catalogue du menu."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Mapping

from aiematour.commun.personnages import Personnage

# Couleurs de repli si aucune palette dérivée n'est fournie.
_OR_BORDURE = "#C9A227"
_OR_CLAIR = "#E8D48B"
_FOND_PORTRAIT = "#121610"
_BADGE_FORT_BG = "#1B5E20"
_BADGE_FAIBLE_BG = "#8B1A1A"
_TEXTE_STATS = "#C5CDB8"
_TEXTE_VALEUR = "#FFFFFF"


def creer_carte_personnage(
    parent: tk.Misc,
    personnage: Personnage,
    image_vignette: tk.PhotoImage,
    *,
    couleurs: dict[str, str],
    polices: Mapping[str, tkfont.Font],
) -> tk.Frame:
    """Construit une carte avec portrait, titre, statistiques et badges.

    La hiérarchie visuelle est :
    1. cadre extérieur de bordure
    2. portrait agrandi dans un cadre intérieur
    3. nom en typographie de titre
    4. statistiques
    5. badges d'affinité Fort / Faible
    """
    fond_carte = couleurs.get(
        "surface", couleurs.get("surface_foncee", couleurs.get("carte", "#1E2A1C"))
    )
    fond_portrait = couleurs.get("surface_foncee", _FOND_PORTRAIT)
    bordure = couleurs.get(
        "bordure", couleurs.get("bordure_carte", couleurs.get("accent", _OR_BORDURE))
    )
    couleur_titre = couleurs.get("accent", _OR_CLAIR)
    couleur_libelles = couleurs.get("secondaire", _TEXTE_STATS)
    couleur_valeurs = couleurs.get("texte", _TEXTE_VALEUR)

    # Cadre extérieur
    cadre = tk.Frame(parent, bg=bordure, highlightthickness=0, padx=3, pady=3)
    interieur = tk.Frame(cadre, bg=fond_carte, padx=10, pady=8)
    interieur.pack(fill="both", expand=True)

    # Portrait dans un cadre intérieur
    cadre_portrait = tk.Frame(interieur, bg=bordure, padx=2, pady=2)
    cadre_portrait.pack(pady=(2, 6))
    zone_portrait = tk.Frame(cadre_portrait, bg=fond_portrait, padx=6, pady=6)
    zone_portrait.pack()
    tk.Label(
        zone_portrait,
        image=image_vignette,
        bg=fond_portrait,
        borderwidth=0,
    ).pack()

    # Nom en titre
    tk.Label(
        interieur,
        text=personnage.nom.upper(),
        bg=fond_carte,
        fg=couleur_titre,
        font=polices["titre_carte"],
    ).pack(pady=(0, 4))

    # Ligne de séparation discrète
    tk.Frame(interieur, bg=bordure, height=1).pack(fill="x", pady=(0, 6))

    # Statistiques (libellés ASCII pour compatibilité polices Windows)
    stats = tk.Frame(interieur, bg=fond_carte)
    stats.pack(fill="x", padx=2)

    lignes = [
        ("PV", str(personnage.pv)),
        ("ATK", str(personnage.attaque)),
        ("VIT", str(personnage.vitesse)),
        ("POR", str(personnage.portee)),
        ("NRJ", str(personnage.cout)),
    ]
    for libelle, valeur in lignes:
        ligne = tk.Frame(stats, bg=fond_carte)
        ligne.pack(fill="x", pady=1)
        tk.Label(
            ligne,
            text=libelle,
            bg=fond_carte,
            fg=couleur_libelles,
            font=polices["stats"],
            anchor="w",
            width=5,
        ).pack(side="left")
        tk.Label(
            ligne,
            text=valeur,
            bg=fond_carte,
            fg=couleur_valeurs,
            font=polices["stats_valeur"],
            anchor="e",
        ).pack(side="right")

    # Badges Fort / Faible
    badges = tk.Frame(interieur, bg=fond_carte)
    badges.pack(fill="x", pady=(8, 2))

    _badge(
        badges, "FORT", personnage.fort_contre, _BADGE_FORT_BG, polices["badge"]
    ).pack(side="left", padx=(0, 5))
    _badge(
        badges, "FAIBLE", personnage.faible_contre, _BADGE_FAIBLE_BG, polices["badge"]
    ).pack(side="left")

    return cadre


def _badge(
    parent: tk.Misc, titre: str, cible: str, couleur: str, police: tkfont.Font
) -> tk.Frame:
    """Petit badge pour Fort / Faible."""
    cadre = tk.Frame(parent, bg=couleur, padx=1, pady=1)
    interieur = tk.Frame(cadre, bg=couleur, padx=7, pady=3)
    interieur.pack()
    tk.Label(interieur, text=titre, bg=couleur, fg="#FFFFFF", font=police).pack()
    tk.Label(interieur, text=cible, bg=couleur, fg="#E8E8E8", font=police).pack()
    return cadre

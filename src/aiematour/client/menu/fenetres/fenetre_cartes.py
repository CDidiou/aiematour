"""Fenêtre catalogue des personnages."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Mapping
from typing import cast

from aiematour.client.menu.composants.bouton import creer_bouton
from aiematour.client.menu.composants.carte_personnage import creer_carte_personnage
from aiematour.commun.personnages import PERSONNAGES
from aiematour.resources.gestionnaire import GestionnaireRessources

_ATTRIBUT_IMAGES = "_images_personnages"


def _couleurs_pour_carte(couleurs: dict[str, str]) -> dict[str, str]:
    """Prépare les clés de palette attendues par les cartes de personnages."""
    surface = couleurs.get("surface", couleurs.get("panneau", "#282837"))
    return {
        **couleurs,
        "surface": surface,
        "surface_foncee": couleurs.get(
            "surface_foncee", couleurs.get("carte", surface)
        ),
        "bordure": couleurs.get(
            "bordure", couleurs.get("bordure_carte", couleurs.get("accent", "#C9A227"))
        ),
        "accent": couleurs.get("accent", "#C846D2"),
        "texte": couleurs.get("texte", "#FFFFFF"),
        "secondaire": couleurs.get("secondaire", couleurs.get("texte", "#CCCCCC")),
    }


def ouvrir_cartes(
    parent: tk.Tk | tk.Toplevel,
    ressources: GestionnaireRessources,
    couleurs: dict[str, str],
    polices: Mapping[str, tkfont.Font],
) -> tk.Toplevel:
    """Affiche la grille 3x2 des cartes de personnages."""
    fond = couleurs["fond"]
    texte = couleurs["texte"]
    couleur_bouton = couleurs.get("bouton", couleurs.get("panneau", "#3A3A4A"))
    couleur_bouton_survol = couleurs.get("bouton_survol")

    fenetre = tk.Toplevel(parent)
    fenetre.title("Cartes des personnages")
    fenetre.configure(bg=fond)
    fenetre.resizable(False, False)
    fenetre.transient(parent)

    tk.Label(
        fenetre,
        text="Les personnages",
        bg=fond,
        fg=texte,
        font=polices["titre"],
    ).pack(pady=(16, 10))

    grille = tk.Frame(fenetre, bg=fond)
    grille.pack(padx=16, pady=(0, 14))

    # Polices spécifiques aux cartes (titre fantasy vs stats sobres).
    polices_carte = {
        "titre_carte": cast(tkfont.Font, ressources.police("titre", 13)),
        "stats": cast(tkfont.Font, ressources.police("normale", 10)),
        "stats_valeur": cast(tkfont.Font, ressources.police("normale", 10)),
        "badge": cast(tkfont.Font, ressources.police("normale", 8)),
    }
    couleurs_carte = _couleurs_pour_carte(couleurs)

    images = []
    for index, personnage in enumerate(PERSONNAGES):
        image_source = cast(tk.PhotoImage, ressources.image(personnage.nom.lower()))
        # Portrait cible ~120 px sur le plus grand côté.
        cote_max = max(image_source.width(), image_source.height())
        facteur = max(1, (cote_max + 119) // 120)
        vignette = image_source.subsample(facteur, facteur)
        images.append(vignette)

        carte = creer_carte_personnage(
            grille,
            personnage,
            vignette,
            couleurs=couleurs_carte,
            polices=polices_carte,
        )
        carte.grid(row=index // 3, column=index % 3, padx=8, pady=8, sticky="nsew")

    for col in range(3):
        grille.columnconfigure(col, weight=1)

    # Référence pour empêcher le garbage-collector de Tkinter.
    setattr(fenetre, _ATTRIBUT_IMAGES, images)

    creer_bouton(
        fenetre,
        "FERMER",
        couleur_bouton,
        polices["normale"],
        fenetre.destroy,
        largeur=14,
        couleur_survol=couleur_bouton_survol,
    ).pack(pady=(0, 14))

    fenetre.update_idletasks()
    fenetre.geometry(f"{fenetre.winfo_reqwidth()}x{fenetre.winfo_reqheight()}")
    return fenetre

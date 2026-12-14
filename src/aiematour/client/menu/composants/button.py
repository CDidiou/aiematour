"""Boutons du menu Tkinter."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable


def creer_bouton(
    parent: tk.Misc,
    texte: str,
    couleur: str,
    police: tkfont.Font,
    commande: Callable[[], None],
    *,
    largeur: int = 22,
    couleur_texte: str = "#FFFFFF",
    couleur_survol: str | None = None,
) -> tk.Button:
    """Crée un bouton plat aux couleurs d'équipe ou de thème."""
    survol = couleur_survol or couleur
    bouton = tk.Button(
        parent,
        text=texte,
        command=commande,
        bg=couleur,
        fg=couleur_texte,
        activebackground=survol,
        activeforeground=couleur_texte,
        relief="flat",
        bd=0,
        padx=18,
        pady=10,
        width=largeur,
        font=police,
        cursor="hand2",
        highlightthickness=0,
    )

    if survol != couleur:

        def _au_survol(_event: tk.Event[tk.Misc]) -> None:
            try:
                if bouton.winfo_exists():
                    bouton.configure(bg=survol)
            except tk.TclError:
                pass

        def _fin_survol(_event: tk.Event[tk.Misc]) -> None:
            try:
                if bouton.winfo_exists():
                    bouton.configure(bg=couleur)
            except tk.TclError:
                pass

        bouton.bind("<Enter>", _au_survol, add="+")
        bouton.bind("<Leave>", _fin_survol, add="+")

    return bouton

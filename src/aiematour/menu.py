"""Le menu d'accueil en Tkinter."""

import logging
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from aiematour.config import app_config, logging_setup
from aiematour.moteur.personnages import PERSONNAGES

logger = logging.getLogger(__name__)


def lancer_jeu(fenetre, difficulte):
    logger.info("Lancement du jeu - difficulté : %s", difficulte)

    if getattr(sys, "frozen", False):
        commande = [
            sys.executable,
            "--aiematour-jeu",
            "--difficulty",
            difficulte,
        ]
    else:
        commande = [
            sys.executable,
            "-m",
            "aiematour.desktop.jeu",
            "--difficulty",
            difficulte,
        ]

    fenetre.withdraw()

    try:
        resultat = subprocess.run(
            commande,
            check=False,
        )

        if resultat.returncode != 0:
            messagebox.showerror(
                "Erreur",
                "Le jeu s'est terminé avec une erreur.",
                parent=fenetre,
            )

    except OSError as erreur:
        logger.exception("Impossible de lancer le jeu")
        messagebox.showerror(
            "Erreur de lancement",
            str(erreur),
            parent=fenetre,
        )

    finally:
        fenetre.deiconify()


def main():
    config = app_config.load_config()
    logging_setup.configure_logging(config.logging)
    logger.info("Ouverture du menu")

    fenetre_menu = tk.Tk()
    fenetre_menu.title("La Bataille des Tours")
    fenetre_menu.resizable(False, False)

    tk.Label(
        fenetre_menu,
        text="La Bataille des Tours",
        font=("Arial", 22, "bold"),
    ).pack(pady=12)

    # Tableau explicatif des personnages
    colonnes = (
        "Nom",
        "Vie",
        "Attaque",
        "Vitesse",
        "Coût",
        "Fort contre",
        "Faible contre",
    )

    tableau = ttk.Treeview(
        fenetre_menu,
        columns=colonnes,
        show="headings",
        height=len(PERSONNAGES),
    )

    for colonne in colonnes:
        tableau.heading(colonne, text=colonne)
        tableau.column(colonne, width=95, anchor="center")

    for p in PERSONNAGES:
        tableau.insert(
            "",
            "end",
            values=(
                p.nom,
                p.pv,
                p.attaque,
                p.vitesse,
                p.cout,
                p.fort_contre,
                p.faible_contre,
            ),
        )

    tableau.pack(padx=12)

    # Choix de la difficulté
    tk.Label(
        fenetre_menu,
        text="Niveau de difficulté :",
        font=("Arial", 11, "bold"),
    ).pack(pady=(15, 5))

    difficultes = {
        "Découverte": "decouverte",
        "Facile": "facile",
        "Normal": "normal",
        "Difficile": "difficile",
        "Expert": "expert",
    }

    choix_difficulte = tk.StringVar(value="Normal")

    select_difficulte = ttk.Combobox(
        fenetre_menu,
        textvariable=choix_difficulte,
        values=list(difficultes.keys()),
        state="readonly",
        width=20,
    )
    select_difficulte.pack(pady=5)

    # Lancement du jeu avec la difficulté sélectionnée
    tk.Button(
        fenetre_menu,
        text="JOUER",
        font=("Arial", 16, "bold"),
        width=14,
        command=lambda: lancer_jeu(
            fenetre_menu,
            difficultes[choix_difficulte.get()],
        ),
    ).pack(pady=12)

    tk.Button(
        fenetre_menu,
        text="Quitter",
        command=fenetre_menu.destroy,
    ).pack(pady=(0, 12))

    fenetre_menu.mainloop()

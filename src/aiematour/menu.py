"""Le menu d'accueil en Tkinter."""

import logging
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from aiematour.config import app_config
from aiematour.personnages import PERSONNAGES

logger = logging.getLogger(__name__)


def lancer_jeu(fenetre):
    config = app_config.load_app_config()
    app_config.configure_logging(config.logging)

    logger.info("Lancement du jeu...")

    # Le jeu tourne dans un processus séparé.
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    fenetre.withdraw()
    try:
        resultat = subprocess.run(
            [sys.executable, "-m", "aiematour.jeu"],
            env=env,
            check=False,
        )
        if resultat.returncode != 0:
            messagebox.showerror(
                "Oups",
                f"Le jeu s'est terminé avec une erreur (code {resultat.returncode}).",
                parent=fenetre,
            )

    except OSError as erreur:
        messagebox.showerror(
            "Erreur de lancement",
            f"Impossible de démarrer le jeu :\n{erreur}",
            parent=fenetre,
        )

    finally:
        fenetre.deiconify()


def main():
    logger.info("Ouverture du menu")
    fenetre = tk.Tk()
    fenetre.title("La Bataille des Tours")
    fenetre.resizable(False, False)

    tk.Label(fenetre, text="La Bataille des Tours", font=("Arial", 22, "bold")).pack(
        pady=12
    )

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
        fenetre, columns=colonnes, show="headings", height=len(PERSONNAGES)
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

    tk.Button(
        fenetre,
        text="JOUER",
        font=("Arial", 16, "bold"),
        width=14,
        command=lambda: lancer_jeu(fenetre),
    ).pack(pady=12)
    tk.Button(fenetre, text="Quitter", command=fenetre.destroy).pack(pady=(0, 12))
    fenetre.mainloop()

"""Fenêtre des paramètres du menu."""

from __future__ import annotations

import logging
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable, Mapping
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

import yaml

from aiematour.client.menu.composants.bouton import creer_bouton
from aiematour.config.config_models import AppConfig

logger = logging.getLogger(__name__)

DIFFICULTES = {
    "Decouverte": "decouverte",
    "Facile": "facile",
    "Normal": "normal",
    "Difficile": "difficile",
    "Expert": "expert",
}


def _themes_disponibles(dossier_ressources: Path) -> list[str]:
    dossier = Path(dossier_ressources) / "themes"
    return sorted(f.stem for f in dossier.glob("*.toml") if f.is_file())


def _sauver_preferences(
    config: AppConfig,
    *,
    theme: str | None = None,
    difficulte: str | None = None,
    serveur: str | None = None,
) -> None:
    """Enregistre uniquement les préférences utilisateur modifiées."""
    chemin = config.app.root_dir / "config" / "config_user.yaml"
    donnees: dict[str, Any] = {}
    if chemin.exists():
        with chemin.open("r", encoding="utf-8") as fichier:
            donnees = yaml.safe_load(fichier) or {}
    if theme is not None:
        donnees.setdefault("display", {})["theme"] = theme
    if difficulte is not None:
        donnees.setdefault("game", {})["difficulty"] = difficulte
    if serveur is not None:
        donnees.setdefault("network", {})["server"] = serveur
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(".yaml.tmp")
    temporaire.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    temporaire.replace(chemin)


def ouvrir_settings(
    parent: tk.Tk | tk.Toplevel,
    config: AppConfig,
    difficulte_actuelle: str,
    theme_actuel: str,
    couleurs: dict[str, str],
    polices: Mapping[str, tkfont.Font],
    on_save: Callable[[str], None],
) -> tk.Toplevel:
    """Ouvre la fenêtre de paramètres (thème, difficulté, serveur)."""
    fond = couleurs["fond"]
    surface = couleurs.get("surface", couleurs.get("panneau", "#282837"))
    bordure = couleurs.get("bordure", surface)
    texte = couleurs["texte"]
    texte_secondaire = couleurs.get("secondaire", texte)
    accent = couleurs["accent"]
    accent_survol = couleurs.get("accent_survol")
    bouton = couleurs.get("bouton", couleurs.get("panneau", "#3A3A4A"))
    bouton_survol = couleurs.get("bouton_survol")

    fenetre = tk.Toplevel(parent)
    fenetre.title("Paramètres")
    fenetre.configure(bg=fond)
    fenetre.resizable(False, False)
    fenetre.transient(parent)
    fenetre.grab_set()

    style = ttk.Style(fenetre)
    style.configure(
        "AieMaTour.TLabelframe",
        background=surface,
        bordercolor=bordure,
    )
    style.configure(
        "AieMaTour.TLabelframe.Label",
        background=surface,
        foreground=texte,
        font=polices["gras"],
    )

    tk.Label(
        fenetre,
        text="Paramètres",
        bg=fond,
        fg=texte,
        font=polices["titre"],
    ).pack(pady=(16, 12))
    contenu = tk.Frame(fenetre, bg=fond)
    contenu.pack(fill="both", padx=22, pady=4)

    # Le client réseau n'est pas encore implémenté.
    bloc_serveur = ttk.LabelFrame(
        contenu, text="Serveur", style="AieMaTour.TLabelframe"
    )
    bloc_serveur.pack(fill="x", pady=6)
    tk.Label(
        bloc_serveur,
        text="Mode disponible : Solo (partie locale)",
        bg=surface,
        fg=texte,
        font=polices["normale"],
    ).pack(anchor="w", padx=10, pady=(8, 2))
    tk.Label(
        bloc_serveur,
        text="Le choix d'un serveur réseau sera disponible lorsqu'il sera opérationnel.",
        bg=surface,
        fg=texte_secondaire,
        font=polices["normale"],
        wraplength=330,
        justify="left",
    ).pack(anchor="w", padx=10, pady=(0, 8))

    bloc_theme = ttk.LabelFrame(contenu, text="Thème", style="AieMaTour.TLabelframe")
    bloc_theme.pack(fill="x", pady=6)
    themes = _themes_disponibles(config.resources.subdir)
    choix_theme = tk.StringVar(value=theme_actuel)
    select_theme = ttk.Combobox(
        bloc_theme,
        textvariable=choix_theme,
        values=themes,
        state="readonly" if len(themes) > 1 else "disabled",
        width=28,
        style="AieMaTour.TCombobox",
    )
    select_theme.pack(fill="x", padx=10, pady=(8, 4))
    tk.Label(
        bloc_theme,
        text=(
            "Un seul thème est actuellement installé."
            if len(themes) <= 1
            else "Le nouveau thème sera appliqué au prochain lancement."
        ),
        bg=surface,
        fg=texte_secondaire,
        font=polices["normale"],
    ).pack(anchor="w", padx=10, pady=(0, 8))

    bloc_difficulte = ttk.LabelFrame(
        contenu, text="Difficulté", style="AieMaTour.TLabelframe"
    )
    bloc_difficulte.pack(fill="x", pady=6)
    choix_difficulte = tk.StringVar(value=difficulte_actuelle)
    ttk.Combobox(
        bloc_difficulte,
        textvariable=choix_difficulte,
        values=list(DIFFICULTES),
        state="readonly",
        width=28,
        style="AieMaTour.TCombobox",
    ).pack(fill="x", padx=10, pady=8)

    def enregistrer() -> None:
        if choix_difficulte.get() not in DIFFICULTES:
            messagebox.showwarning(
                "Paramètres", "Choisis une difficulté valide.", parent=fenetre
            )
            return
        try:
            _sauver_preferences(
                config,
                theme=choix_theme.get(),
                difficulte=DIFFICULTES[choix_difficulte.get()],
                serveur="local",
            )
        except (OSError, yaml.YAMLError) as erreur:
            messagebox.showerror(
                "Enregistrement impossible", str(erreur), parent=fenetre
            )
            return
        on_save(choix_difficulte.get())
        fenetre.destroy()
        messagebox.showinfo(
            "Paramètres enregistrés",
            "Les préférences sont enregistrées. Le thème sera chargé au prochain lancement.",
            parent=parent,
        )

    barre = tk.Frame(fenetre, bg=fond)
    barre.pack(pady=14)
    creer_bouton(
        barre,
        "ENREGISTRER",
        accent,
        polices["normale"],
        enregistrer,
        largeur=14,
        couleur_survol=accent_survol,
    ).pack(side="left", padx=5)
    creer_bouton(
        barre,
        "ANNULER",
        bouton,
        polices["normale"],
        fenetre.destroy,
        largeur=12,
        couleur_survol=bouton_survol,
    ).pack(side="left", padx=5)

    fenetre.update_idletasks()
    fenetre.geometry(f"{fenetre.winfo_reqwidth()}x{fenetre.winfo_reqheight()}")
    return fenetre

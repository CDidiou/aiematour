"""Fenêtre de saisie d'un duel LAN : héberger ou rejoindre."""

from __future__ import annotations

import logging
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable, Mapping
from tkinter import messagebox

from aiematour.client.menu.components.button import creer_bouton
from aiematour.client.parametres_duel import (
    MODE_HEBERGER,
    MODE_REJOINDRE,
    MODE_SOLO,
    ModeDuel,
    ParametresInvalides,
    SaisieDuel,
    valider_saisie,
)
from aiematour.config import app_config

logger = logging.getLogger(__name__)


def _memoriser(saisie: SaisieDuel) -> None:
    """Retient le pseudo et les coordonnées du serveur choisi."""
    try:
        if saisie.mode == MODE_SOLO:
            app_config.save_user_config(
                pseudo=saisie.pseudo,
                solo_address=saisie.hote,
                solo_port=saisie.port,
            )
        elif saisie.mode == MODE_REJOINDRE:
            app_config.save_user_config(
                pseudo=saisie.pseudo, address=saisie.hote, port=saisie.port
            )
        else:
            app_config.save_user_config(pseudo=saisie.pseudo)
    except (OSError, ValueError):
        logger.warning("Préférences de duel non enregistrées", exc_info=True)


def ouvrir_duel(
    parent: tk.Tk | tk.Toplevel,
    mode: ModeDuel,
    pseudo_initial: str,
    adresse_initiale: str,
    port_initial: int,
    couleurs: dict[str, str],
    polices: Mapping[str, tkfont.Font],
    on_valide: Callable[[SaisieDuel], None],
) -> tk.Toplevel:
    """Formulaire de connexion ou d'hébergement ; `on_valide` reçoit la saisie."""
    fond = couleurs["fond"]
    surface = couleurs.get("surface", fond)
    texte = couleurs["texte"]
    texte_secondaire = couleurs.get("secondaire_texte", texte)
    heberger = mode == MODE_HEBERGER
    solo = mode == MODE_SOLO
    titre = (
        "Connexion au serveur solo"
        if solo
        else "Héberger un duel"
        if heberger
        else "Rejoindre un duel"
    )

    fenetre = tk.Toplevel(parent)
    fenetre.title(titre)
    fenetre.configure(bg=fond)
    fenetre.resizable(False, False)
    fenetre.transient(parent)
    fenetre.grab_set()

    tk.Label(
        fenetre,
        text=titre,
        bg=fond,
        fg=texte,
        font=polices["titre"],
    ).pack(pady=(16, 10), padx=22)

    formulaire = tk.Frame(fenetre, bg=surface, padx=14, pady=12)
    formulaire.pack(fill="x", padx=22)

    pseudo = tk.StringVar(value=pseudo_initial)
    hote = tk.StringVar(value=adresse_initiale)
    port = tk.StringVar(value=str(port_initial))

    def champ(rang: int, libelle: str, variable: tk.StringVar) -> tk.Entry:
        tk.Label(
            formulaire,
            text=libelle,
            bg=surface,
            fg=texte,
            font=polices["normale"],
        ).grid(row=rang, column=0, sticky="w", pady=4, padx=(0, 10))
        entree = tk.Entry(
            formulaire,
            textvariable=variable,
            width=24,
            font=polices["normale"],
            bg=couleurs.get("surface_foncee", surface),
            fg=texte,
            insertbackground=texte,
            relief="flat",
        )
        entree.grid(row=rang, column=1, pady=4)
        return entree

    premier = champ(0, "Pseudo", pseudo)
    if not heberger:
        champ(1, "Adresse du serveur" if solo else "Adresse de l'hôte", hote)
    champ(2, "Port (0 = automatique)" if heberger else "Port", port)

    aide = (
        "Lancez d'abord aiematour-serveur-solo. Par défaut : 127.0.0.1:8766."
        if solo
        else (
            "Votre adresse sur le réseau local s'affichera dans le salon : "
            "communiquez-la à l'autre joueur."
            if heberger
            else "Demandez à l'hôte l'adresse affichée dans son salon."
        )
    )
    tk.Label(
        fenetre,
        text=aide,
        bg=fond,
        fg=texte_secondaire,
        font=polices["normale"],
        wraplength=330,
        justify="left",
    ).pack(padx=22, pady=(8, 0), anchor="w")

    def valider() -> None:
        try:
            saisie = valider_saisie(mode, pseudo.get(), hote.get(), port.get())
        except ParametresInvalides as erreur:
            messagebox.showwarning("Saisie invalide", str(erreur), parent=fenetre)
            return
        _memoriser(saisie)
        fenetre.destroy()
        on_valide(saisie)

    barre = tk.Frame(fenetre, bg=fond)
    barre.pack(pady=14)
    creer_bouton(
        barre,
        "HÉBERGER" if heberger else ("JOUER" if solo else "REJOINDRE"),
        couleurs["primaire"],
        polices["normale"],
        valider,
        largeur=14,
        couleur_survol=couleurs.get("primaire_survol"),
    ).pack(side="left", padx=5)
    creer_bouton(
        barre,
        "ANNULER",
        couleurs.get("bouton", surface),
        polices["normale"],
        fenetre.destroy,
        largeur=12,
        couleur_survol=couleurs.get("bouton_survol"),
    ).pack(side="left", padx=5)

    fenetre.bind("<Return>", lambda _e: valider())
    fenetre.bind("<Escape>", lambda _e: fenetre.destroy())
    premier.focus_set()
    fenetre.update_idletasks()
    fenetre.geometry(f"{fenetre.winfo_reqwidth()}x{fenetre.winfo_reqheight()}")
    return fenetre


__all__ = ["ouvrir_duel"]

"""Menu d'accueil Tkinter et orchestration des fenêtres secondaires."""

from __future__ import annotations

import logging
import subprocess
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Mapping
from pathlib import Path
from tkinter import messagebox, ttk
from typing import cast

from aiematour.client.menu.components.button import creer_bouton
from aiematour.client.menu.windows.cards_window import ouvrir_cartes
from aiematour.client.menu.windows.duel_window import ouvrir_duel
from aiematour.client.menu.windows.settings_window import (
    DIFFICULTES,
    ouvrir_settings,
)
from aiematour.client.parametres_duel import (
    MODE_HEBERGER,
    MODE_REJOINDRE,
    MODE_SOLO,
    PORT_PAR_DEFAUT,
    ModeDuel,
    SaisieDuel,
    arguments_duel,
    commande_jeu,
)
from aiematour.config import app_config, logging_setup
from aiematour.config.config_models import AppConfig
from aiematour.resources.adapters.audio_tkinter import AdaptateurAudioTkinter
from aiematour.resources.adapters.protocol import SonRessource
from aiematour.resources.adapters.tkinter import AdaptateurTkinter
from aiematour.resources.manager import GestionnaireRessources

logger = logging.getLogger(__name__)

LARGEUR_MENU = 480
HAUTEUR_MENU = 700


class _AdaptateurAudioInactif:
    """Adaptateur de repli si le mixer audio n'est pas disponible."""

    def charger_son(self, chemin: Path) -> SonRessource:
        raise RuntimeError("Le système audio n'est pas disponible")

    def son_silencieux(self) -> SonRessource:
        class SonSilencieux:
            def play(self, *_args: object, **_kwargs: object) -> None:
                return None

            def stop(self) -> None:
                return None

        return SonSilencieux()

    def arreter_tous(self) -> None:
        return None

    def fermer(self) -> None:
        return None


def _ajuster_luminosite(hex_couleur: str, delta: int) -> str:
    """Décale chaque composante RGB de `delta` (-255 à +255) en bornant sur [0, 255]."""
    hex_propre = hex_couleur.lstrip("#")
    if len(hex_propre) != 6:
        return hex_couleur
    r = max(0, min(255, int(hex_propre[0:2], 16) + delta))
    g = max(0, min(255, int(hex_propre[2:4], 16) + delta))
    b = max(0, min(255, int(hex_propre[4:6], 16) + delta))
    return f"#{r:02X}{g:02X}{b:02X}"


def _creer_gestionnaire(
    fenetre: tk.Tk, config: AppConfig, nom_theme: str | None = None
) -> GestionnaireRessources:
    adaptateur_graphique = AdaptateurTkinter(fenetre)
    adaptateur_audio: AdaptateurAudioTkinter | _AdaptateurAudioInactif
    try:
        adaptateur_audio = AdaptateurAudioTkinter()
    except Exception:
        logger.warning("Initialisation audio impossible ; menu sans son", exc_info=True)
        adaptateur_audio = _AdaptateurAudioInactif()
    try:
        return GestionnaireRessources(
            config.resources.subdir,
            nom_theme or "classic",
            adaptateur_graphique,
            adaptateur_audio,
        )
    except Exception:
        adaptateur_graphique.fermer()
        adaptateur_audio.fermer()
        raise


def lancer_jeu(
    fenetre: tk.Tk, difficulte: str, arguments: list[str] | None = None
) -> None:
    """Lance le processus de jeu : solo, ou duel si `arguments_duel` est fourni."""
    if arguments is None:
        logger.info("Lancement du jeu - difficulté : %s", difficulte)
        commande = commande_jeu(["--difficulty", difficulte])
    else:
        logger.info("Lancement d'une session réseau (%s)", arguments[1])
        commande = commande_jeu(arguments)

    fenetre.withdraw()
    try:
        resultat = subprocess.run(commande, check=False)
        if resultat.returncode != 0:
            messagebox.showerror(
                "Erreur", "Le jeu s'est terminé avec une erreur.", parent=fenetre
            )
    except OSError as erreur:
        logger.exception("Impossible de lancer le jeu")
        messagebox.showerror("Erreur de lancement", str(erreur), parent=fenetre)
    finally:
        try:
            if fenetre.winfo_exists():
                fenetre.deiconify()
        except tk.TclError:
            pass


def _palette_menu(ressources: GestionnaireRessources) -> dict[str, str]:
    """Construit la palette dérivée du thème pour le menu et ses fenêtres."""
    theme = ressources.theme
    menu_cfg = theme.menu
    surface = str(menu_cfg.surface)
    accent = str(menu_cfg.accent)
    primaire = str(menu_cfg.primaire)
    secondaire = str(menu_cfg.secondaire)

    return {
        "fond": str(menu_cfg.fond),
        "surface": surface,
        "surface_foncee": _ajuster_luminosite(surface, -12),
        "bordure": _ajuster_luminosite(surface, 35),
        "accent": accent,
        "accent_survol": _ajuster_luminosite(accent, 24),
        "primaire": primaire,
        "primaire_survol": _ajuster_luminosite(primaire, 24),
        "secondaire_survol": _ajuster_luminosite(secondaire, 24),
        "bouton": _ajuster_luminosite(surface, 18),
        "bouton_survol": _ajuster_luminosite(surface, 36),
        "texte": str(menu_cfg.texte),
        "secondaire_texte": str(theme.general.texte_secondaire),
        "secondaire": str(theme.general.texte_secondaire),
        "selection": str(theme.game.selection),
    }


def _appliquer_styles(
    fenetre: tk.Tk, ressources: GestionnaireRessources, couleurs: Mapping[str, str]
) -> dict[str, tkfont.Font]:
    taille_titre = ressources.theme.menu.taille_titre
    police_normale = cast(tkfont.Font, ressources.police("normale", 11))
    police_titre = cast(tkfont.Font, ressources.police("titre", taille_titre))
    police_gras = cast(tkfont.Font, ressources.police("titre", 12))
    fenetre.configure(bg=couleurs["fond"])
    style = ttk.Style(fenetre)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(
        "AieMaTour.TCombobox",
        fieldbackground=couleurs["surface_foncee"],
        background=couleurs["surface"],
        foreground=couleurs["texte"],
        font=police_normale,
    )
    style.configure(
        "AieMaTour.TLabel",
        background=couleurs["fond"],
        foreground=couleurs["texte"],
        font=police_normale,
    )
    style.configure(
        "AieMaTour.TLabelframe",
        background=couleurs["surface"],
        bordercolor=couleurs["bordure"],
    )
    style.configure(
        "AieMaTour.TLabelframe.Label",
        background=couleurs["surface"],
        foreground=couleurs["texte"],
        font=police_gras,
    )
    return {"normale": police_normale, "titre": police_titre, "gras": police_gras}


def _placer_fond(
    fenetre: tk.Tk, ressources: GestionnaireRessources, largeur: int, hauteur: int
) -> tk.Label | None:
    """Affiche l'image ``menu`` déclarée dans `[images]` si activée par le thème."""
    theme = ressources.theme
    if not getattr(theme.menu, "afficher_image", False):
        return None
    if "menu" not in getattr(theme, "images", {}):
        logger.debug("Aucune image 'menu' déclarée dans le thème")
        return None

    try:
        image = cast(tk.PhotoImage, ressources.image("menu"))
    except Exception:
        logger.warning("Image de fond 'menu' indisponible", exc_info=True)
        return None

    try:
        iw, ih = int(image.width()), int(image.height())
    except Exception:
        logger.warning("Dimensions de l'image de fond illisibles", exc_info=True)
        return None

    if iw <= 0 or ih <= 0:
        return None

    if iw > largeur or ih > hauteur:
        facteur_x = max(1, (iw + largeur - 1) // largeur)
        facteur_y = max(1, (ih + hauteur - 1) // hauteur)
        facteur = max(facteur_x, facteur_y)
        if facteur > 1:
            try:
                image = image.subsample(facteur, facteur)
            except Exception:
                logger.warning(
                    "Redimensionnement de l'image de fond impossible", exc_info=True
                )

    try:
        bg_fenetre = fenetre.cget("bg")
        label = tk.Label(
            fenetre, image=image, borderwidth=0, highlightthickness=0, bg=bg_fenetre
        )
        label.place(relx=0.5, rely=0.5, anchor="center")
        # Références conservées pour empêcher le garbage-collector de Tkinter.
        setattr(fenetre, "_image_fond", image)  # noqa: B010
        setattr(fenetre, "_label_fond", label)  # noqa: B010
        return label
    except Exception:
        logger.warning("Impossible d'afficher l'image de fond", exc_info=True)
        return None


def main() -> None:
    config = app_config.load_config()
    preferences = app_config.load_user_config()
    logging_setup.configure_logging(config.logging)
    logger.info("Ouverture du menu")

    fenetre_menu = tk.Tk()
    gestionnaire = None
    try:
        gestionnaire = _creer_gestionnaire(
            fenetre_menu, config, preferences.display.theme
        )
        couleurs = _palette_menu(gestionnaire)
        polices = _appliquer_styles(fenetre_menu, gestionnaire, couleurs)
        fenetre_menu.title("La Bataille des Tours")
        fenetre_menu.geometry(f"{LARGEUR_MENU}x{HAUTEUR_MENU}")
        fenetre_menu.resizable(False, False)

        _placer_fond(fenetre_menu, gestionnaire, LARGEUR_MENU, HAUTEUR_MENU)

        # Panneau central type HUD
        conteneur = tk.Frame(
            fenetre_menu,
            bg=couleurs["surface"],
            highlightbackground=couleurs["bordure"],
            highlightthickness=2,
            padx=16,
            pady=18,
        )
        conteneur.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            conteneur,
            text="La Bataille\ndes Tours",
            bg=couleurs["surface"],
            fg=couleurs["texte"],
            font=polices["titre"],
            justify="center",
        ).pack(pady=(8, 22), padx=24)

        # Liseré accent du menu
        tk.Frame(conteneur, bg=couleurs["accent"], height=3).pack(
            fill="x", padx=8, pady=(0, 18)
        )

        difficulte_initiale = next(
            (
                nom
                for nom, code in DIFFICULTES.items()
                if code == preferences.game.difficulty
            ),
            "Normal",
        )

        def ouvrir_catalogue() -> None:
            ouvrir_cartes(fenetre_menu, gestionnaire, couleurs, polices)

        etat = {"difficulte": difficulte_initiale}

        def mettre_a_jour_difficulte(nom: str) -> None:
            etat["difficulte"] = nom

        def ouvrir_parametres() -> None:
            ouvrir_settings(
                fenetre_menu,
                config,
                etat["difficulte"],
                preferences.display.theme,
                couleurs,
                polices,
                mettre_a_jour_difficulte,
            )

        def jouer() -> None:
            reseau = preferences.network

            def lancer(saisie: SaisieDuel) -> None:
                lancer_jeu(
                    fenetre_menu,
                    DIFFICULTES[etat["difficulte"]],
                    arguments_duel(
                        MODE_SOLO, saisie.pseudo, hote=saisie.hote, port=saisie.port
                    ),
                )

            ouvrir_duel(
                fenetre_menu,
                MODE_SOLO,
                preferences.pseudo.name,
                reseau.solo_address,
                reseau.solo_port,
                couleurs,
                polices,
                lancer,
            )

        def ouvrir_duel_lan(mode: ModeDuel) -> None:
            reseau = preferences.network
            port = reseau.port if mode == MODE_REJOINDRE else PORT_PAR_DEFAUT
            adresse = reseau.address if mode == MODE_REJOINDRE else ""

            def lancer(saisie: SaisieDuel) -> None:
                lancer_jeu(
                    fenetre_menu,
                    DIFFICULTES[etat["difficulte"]],
                    arguments_duel(
                        saisie.mode, saisie.pseudo, hote=saisie.hote, port=saisie.port
                    ),
                )

            ouvrir_duel(
                fenetre_menu,
                mode,
                preferences.pseudo.name,
                adresse,
                port,
                couleurs,
                polices,
                lancer,
            )

        def fermer_menu() -> None:
            try:
                fenetre_menu.destroy()
            finally:
                gestionnaire.fermer()

        creer_bouton(
            conteneur,
            "CARTES",
            couleurs["bouton"],
            polices["gras"],
            ouvrir_catalogue,
            couleur_survol=couleurs["bouton_survol"],
        ).pack(pady=6, padx=28)

        creer_bouton(
            conteneur,
            "SETTINGS",
            couleurs["bouton"],
            polices["gras"],
            ouvrir_parametres,
            couleur_survol=couleurs["bouton_survol"],
        ).pack(pady=6, padx=28)

        creer_bouton(
            conteneur,
            "JOUER",
            couleurs["primaire"],
            polices["gras"],
            jouer,
            couleur_survol=couleurs["primaire_survol"],
        ).pack(pady=(14, 6), padx=28)

        creer_bouton(
            conteneur,
            "HÉBERGER UN DUEL",
            couleurs["bouton"],
            polices["gras"],
            lambda: ouvrir_duel_lan(MODE_HEBERGER),
            couleur_survol=couleurs["bouton_survol"],
        ).pack(pady=6, padx=28)

        creer_bouton(
            conteneur,
            "REJOINDRE UN DUEL",
            couleurs["bouton"],
            polices["gras"],
            lambda: ouvrir_duel_lan(MODE_REJOINDRE),
            couleur_survol=couleurs["bouton_survol"],
        ).pack(pady=6, padx=28)

        creer_bouton(
            conteneur,
            "QUITTER",
            couleurs["secondaire"],
            polices["normale"],
            fermer_menu,
            largeur=18,
            couleur_survol=couleurs["secondaire_survol"],
        ).pack(pady=(6, 8), padx=28)

        fenetre_menu.protocol("WM_DELETE_WINDOW", fermer_menu)
        fenetre_menu.mainloop()
    except Exception:
        if gestionnaire is not None:
            gestionnaire.fermer()
        try:
            fenetre_menu.destroy()
        except tk.TclError:
            pass
        raise


if __name__ == "__main__":
    main()

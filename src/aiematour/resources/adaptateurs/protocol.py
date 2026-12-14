"""Contrats des adaptateurs graphiques et audio.

Les protocoles isolent le gestionnaire de ressources des bibliothèques
concrètes (Tkinter, Pygame ou autre). Les objets retournés restent propres
à l'adaptateur injecté : le gestionnaire les stocke sans les manipuler.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class CanalAudio(Protocol):
    """Canal de lecture audio retourné par le mixer."""

    def stop(self) -> None: ...


class SonRessource(Protocol):
    """Interface minimale commune aux sons Pygame et aux sons silencieux."""

    def play(self, *args: int, **kwargs: int) -> CanalAudio | None: ...

    def stop(self) -> None: ...


class AdaptateurGraphique(Protocol):
    """Interface de chargement des ressources visuelles."""

    def charger_image(self, chemin: Path) -> object:
        """Charge une image depuis son chemin physique."""

    def image_remplacement(self, nom: str) -> object:
        """Fournit l'image de remplacement correspondant à un nom logique."""

    def charger_police(self, chemin: Path, taille: int) -> object:
        """Charge une police personnalisée à la taille demandée."""

    def police_systeme(self, taille: int, gras: bool = False) -> object:
        """Fournit une police système de remplacement."""

    def fermer(self) -> None:
        """Libère les ressources détenues par l'adaptateur graphique."""


class AdaptateurAudio(Protocol):
    """Interface de chargement et de contrôle des ressources sonores."""

    def charger_son(self, chemin: Path) -> SonRessource:
        """Charge un son depuis son chemin physique."""

    def son_silencieux(self) -> SonRessource:
        """Fournit un objet son sans effet sonore (opération neutre)."""

    def arreter_tous(self) -> None:
        """Arrête toutes les lectures sonores en cours."""

    def fermer(self) -> None:
        """Libère les ressources détenues par l'adaptateur audio."""

"""Adaptateur audio Pygame indépendant de l'adaptateur graphique.

Il implémente le protocole audio du gestionnaire. Il ne crée ni fenêtre ni
surface et ne ferme jamais Pygame globalement.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import cast

from aiematour.resources.adaptateurs.audio_types import ModulePygame, SonBackend
from aiematour.resources.adaptateurs.protocole import CanalAudio, SonRessource

log = logging.getLogger(__name__)


class _SonSilencieux:
    def play(self, *_args: int, **_kwargs: int) -> None:
        return None

    def stop(self) -> None:
        return None

    def fadeout(self, _millisecondes: int) -> None:
        return None

    def set_volume(self, *_args: int, **_kwargs: int) -> None:
        return None


class _SonSuivi:
    def __init__(self, son: SonBackend, adaptateur: AdaptateurAudioPygame) -> None:
        self._son = son
        self._adaptateur = adaptateur
        self._canaux: list[CanalAudio] = []

    def play(self, *args: int, **kwargs: int) -> CanalAudio | None:
        self._adaptateur._verifier_ouvert()
        canal = self._son.play(*args, **kwargs)
        if canal is not None:
            self._canaux.append(canal)
            self._adaptateur._enregistrer_canal(canal)
        return canal

    def stop(self) -> None:
        self._son.stop()
        for canal in tuple(self._canaux):
            self._adaptateur._oublier_canal(canal)
        self._canaux.clear()

    def __getattr__(self, nom: str) -> object:
        return getattr(self._son, nom)


class AdaptateurAudioPygame:
    """Charge les sons et suit uniquement les canaux qu'il a démarrés."""

    def __init__(self, *, pygame_module: ModulePygame | None = None) -> None:
        if pygame_module is None:
            import pygame

            pygame_module = cast(ModulePygame, pygame)
        self._pygame = pygame_module
        self._mixer = pygame_module.mixer
        self._ferme = False
        self._possede_mixer = False
        self._mixer_disponible = False
        self._canaux_actifs: list[CanalAudio] = []
        try:
            if not self._mixer.get_init():
                self._mixer.init()
                self._possede_mixer = True
            self._mixer_disponible = True
        except Exception:
            # L'absence de périphérique audio ne doit pas empêcher le jeu.
            log.warning("Initialisation du mixer Pygame impossible", exc_info=True)

    def charger_son(self, chemin: Path) -> SonRessource:
        self._verifier_ouvert()
        if not self._mixer_disponible:
            raise RuntimeError("Le mixer Pygame n'est pas disponible")
        return _SonSuivi(self._mixer.Sound(str(Path(chemin))), self)

    def son_silencieux(self) -> SonRessource:
        self._verifier_ouvert()
        return _SonSilencieux()

    def arreter_tous(self) -> None:
        if self._ferme:
            return
        for canal in tuple(self._canaux_actifs):
            try:
                canal.stop()
            except Exception:
                log.exception("Impossible d'arrêter un canal audio Pygame")
            finally:
                self._oublier_canal(canal)

    def fermer(self) -> None:
        if self._ferme:
            return
        self.arreter_tous()
        self._ferme = True
        if self._possede_mixer and self._mixer.get_init():
            self._mixer.quit()

    def _enregistrer_canal(self, canal: CanalAudio) -> None:
        if canal not in self._canaux_actifs:
            self._canaux_actifs.append(canal)

    def _oublier_canal(self, canal: CanalAudio) -> None:
        try:
            self._canaux_actifs.remove(canal)
        except ValueError:
            pass

    def _verifier_ouvert(self) -> None:
        if self._ferme:
            raise RuntimeError("L'adaptateur audio Pygame est fermé")


__all__ = ["AdaptateurAudioPygame"]

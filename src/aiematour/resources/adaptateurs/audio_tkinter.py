"""Adaptateur audio destiné à l'interface Tkinter.

La lecture audio est assurée par le mixer de Pygame, indépendamment de la
boucle d'événements et des widgets Tkinter. Le module ``pygame`` est importé
uniquement à la construction : importer les contrats ou le package de
ressources ne déclenche donc aucune initialisation audio.

L'adaptateur suit le protocole :class:`AdaptateurAudio`. Il suit les canaux
créés par ses propres appels à ``play`` afin que ``arreter_tous`` n'arrête pas
les sons éventuellement utilisés par une autre partie de l'application.
Il ne ferme le mixer que s'il l'a lui-même initialisé.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import cast

from aiematour.resources.adaptateurs.audio_types import ModulePygame, SonBackend
from aiematour.resources.adaptateurs.protocole import CanalAudio, SonRessource

log = logging.getLogger(__name__)


class _SonSilencieux:
    """Objet de remplacement compatible avec les opérations audio usuelles."""

    def play(self, *_args: int, **_kwargs: int) -> None:
        """Ne produit aucun son et ne démarre aucun canal."""
        return

    def stop(self) -> None:
        """Opération neutre."""
        return

    def fadeout(self, _millisecondes: int) -> None:
        """Opération neutre."""
        return

    def set_volume(self, *_args: int, **_kwargs: int) -> None:
        """Opération neutre."""
        return

    def get_volume(self) -> float:
        """Retourne un volume nul."""
        return 0.0

    def get_length(self) -> float:
        """Un son silencieux a une durée nulle."""
        return 0.0


class _SonSuivi:
    """Enveloppe un son Pygame pour suivre les canaux lancés par l'adaptateur."""

    def __init__(self, son: SonBackend, adaptateur: AdaptateurAudioTkinter) -> None:
        self._son = son
        self._adaptateur = adaptateur
        self._canaux: list[CanalAudio] = []

    def play(self, *args: int, **kwargs: int) -> CanalAudio | None:
        """Joue le son et enregistre le canal retourné par le mixer."""
        self._adaptateur._verifier_ouvert()
        canal = self._son.play(*args, **kwargs)
        if canal is not None:
            self._canaux.append(canal)
            self._adaptateur._enregistrer_canal(canal)
        return canal

    def stop(self) -> None:
        """Arrête les lectures de cette ressource."""
        self._son.stop()
        for canal in tuple(self._canaux):
            self._adaptateur._oublier_canal(canal)
        self._canaux.clear()

    def __getattr__(self, nom: str) -> object:
        """Expose les autres méthodes et propriétés de ``pygame.mixer.Sound``."""
        return getattr(self._son, nom)


class AdaptateurAudioTkinter:
    """Charge et joue des sons pour le menu Tkinter via ``pygame.mixer``.

    Args:
        frequence: Fréquence audio utilisée lors de l'initialisation du mixer.
        taille: Taille d'échantillon (par exemple ``-16`` pour du 16 bits).
        canaux: Nombre de canaux audio du mixer.
        buffer: Taille du tampon audio.
        pygame_module: Module Pygame de substitution, principalement utile
            aux tests. En utilisation normale, Pygame est importé à la demande.

    Le mixer existant est réutilisé s'il est déjà initialisé. Dans ce cas,
    l'adaptateur ne le ferme pas, car il peut être partagé avec le jeu.
    """

    def __init__(
        self,
        *,
        frequence: int = 44100,
        taille: int = -16,
        canaux: int = 2,
        buffer: int = 512,
        pygame_module: ModulePygame | None = None,
    ) -> None:
        self._valider_configuration(frequence, taille, canaux, buffer)
        if pygame_module is None:
            import pygame

            pygame_module = cast(ModulePygame, pygame)

        self._pygame = pygame_module
        self._mixer = pygame_module.mixer
        self._ferme = False
        self._canaux_actifs: list[CanalAudio] = []
        self._possede_mixer = False

        if not self._mixer.get_init():
            self._mixer.init(
                frequency=frequence,
                size=taille,
                channels=canaux,
                buffer=buffer,
            )
            self._possede_mixer = True

    def charger_son(self, chemin: Path) -> SonRessource:
        """Charge un fichier audio (WAV ou OGG selon les codecs du mixer)."""
        self._verifier_ouvert()
        son = self._mixer.Sound(str(Path(chemin)))
        return _SonSuivi(son, self)

    def son_silencieux(self) -> SonRessource:
        """Retourne un objet dont les opérations de lecture sont neutres."""
        self._verifier_ouvert()
        return _SonSilencieux()

    def arreter_tous(self) -> None:
        """Arrête les canaux lancés par les sons de cet adaptateur uniquement."""
        if self._ferme:
            return
        for canal in tuple(self._canaux_actifs):
            try:
                canal.stop()
            except Exception:
                log.exception("Impossible d'arrêter un canal audio")
            finally:
                self._oublier_canal(canal)

    def fermer(self) -> None:
        """Arrête les lectures et ferme uniquement un mixer possédé ici.

        La méthode est idempotente. Un mixer initialisé par l'application
        avant la création de l'adaptateur reste sous la responsabilité de
        cette application.
        """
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
            raise RuntimeError("L'adaptateur audio Tkinter est fermé")

    @staticmethod
    def _valider_configuration(
        frequence: int,
        taille: int,
        canaux: int,
        buffer: int,
    ) -> None:
        if (
            isinstance(frequence, bool)
            or not isinstance(frequence, int)
            or frequence <= 0
        ):
            raise ValueError("La fréquence audio doit être un entier positif")
        if isinstance(taille, bool) or not isinstance(taille, int) or taille == 0:
            raise ValueError("La taille audio doit être un entier non nul")
        if isinstance(canaux, bool) or not isinstance(canaux, int) or canaux <= 0:
            raise ValueError("Le nombre de canaux audio doit être un entier positif")
        if isinstance(buffer, bool) or not isinstance(buffer, int) or buffer <= 0:
            raise ValueError("La taille du tampon audio doit être un entier positif")


__all__ = ["AdaptateurAudioTkinter"]

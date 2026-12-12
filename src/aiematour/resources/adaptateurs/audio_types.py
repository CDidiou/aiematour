from __future__ import annotations

from typing import Protocol

from aiematour.resources.adaptateurs.protocole import CanalAudio


class SonBackend(Protocol):
    """Partie du contrat de ``pygame.mixer.Sound`` utilisée par les adaptateurs."""

    def play(self, *args: int, **kwargs: int) -> CanalAudio | None: ...

    def stop(self) -> None: ...


class MixerBackend(Protocol):
    """API du mixer utilisée sans dépendre du module Pygame à l'import."""

    def get_init(self) -> object: ...

    def init(self, **options: int) -> None: ...

    def quit(self) -> None: ...

    def Sound(self, chemin: str) -> SonBackend: ...


class ModulePygame(Protocol):
    mixer: MixerBackend

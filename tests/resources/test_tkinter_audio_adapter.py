"""Tests de l'adaptateur audio Tkinter avec un mixer Pygame simulé."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from aiematour.resources.adaptateurs.audio_tkinter import (
    AdaptateurAudioTkinter,
)


class FauxCanal:
    def __init__(self) -> None:
        self.arrets = 0

    def stop(self) -> None:
        self.arrets += 1


class FauxSon:
    def __init__(self, chemin: str) -> None:
        self.chemin = chemin
        self.canaux: list[FauxCanal] = []
        self.arrets = 0

    def play(self, *_args, **_kwargs):
        canal = FauxCanal()
        self.canaux.append(canal)
        return canal

    def stop(self):
        self.arrets += 1
        for canal in self.canaux:
            canal.stop()

    def get_length(self):
        return 2.5


class FauxMixer:
    def __init__(self, initialise: bool = False) -> None:
        self.initialise = initialise
        self.initialisations = []
        self.fermetures = 0
        self.sons = []

    def get_init(self):
        return self.initialise

    def init(self, **kwargs):
        self.initialisations.append(kwargs)
        self.initialise = True

    def quit(self):
        self.fermetures += 1
        self.initialise = False

    def Sound(self, chemin):
        son = FauxSon(chemin)
        self.sons.append(son)
        return son


@pytest.fixture
def mixer():
    return FauxMixer()


@pytest.fixture
def adaptateur(mixer):
    return AdaptateurAudioTkinter(pygame_module=SimpleNamespace(mixer=mixer))


def test_initialise_le_mixer_s_il_ne_l_est_pas(mixer):
    AdaptateurAudioTkinter(pygame_module=SimpleNamespace(mixer=mixer))

    assert mixer.initialisations == [
        {"frequency": 44100, "size": -16, "channels": 2, "buffer": 512}
    ]


def test_reutilise_un_mixer_deja_initialise(mixer):
    mixer.initialise = True
    AdaptateurAudioTkinter(pygame_module=SimpleNamespace(mixer=mixer))

    assert mixer.initialisations == []


def test_charge_un_son_depuis_le_chemin(adaptateur, mixer, tmp_path):
    chemin = tmp_path / "clic.wav"
    son = adaptateur.charger_son(chemin)

    assert mixer.sons[0].chemin == str(chemin)
    assert son.get_length() == 2.5


def test_play_enregistre_le_canal_et_arreter_tous_l_arrete(adaptateur):
    son = adaptateur.charger_son(Path("clic.wav"))
    canal = son.play()

    adaptateur.arreter_tous()

    assert canal.arrets == 1
    assert adaptateur._canaux_actifs == []


def test_arreter_tous_ne_touche_pas_aux_canaux_externes(adaptateur):
    son = adaptateur.charger_son(Path("clic.wav"))
    canal_adaptateur = son.play()
    canal_externe = FauxCanal()

    adaptateur.arreter_tous()

    assert canal_adaptateur.arrets == 1
    assert canal_externe.arrets == 0


def test_son_silencieux_est_neutre(adaptateur):
    son = adaptateur.son_silencieux()

    assert son.play() is None
    assert son.get_volume() == 0.0
    assert son.get_length() == 0.0
    son.stop()
    son.fadeout(100)
    son.set_volume(0.5)


def test_fermer_quitte_uniquement_le_mixer_qu_il_a_initialise(mixer):
    adaptateur = AdaptateurAudioTkinter(pygame_module=SimpleNamespace(mixer=mixer))

    adaptateur.fermer()
    adaptateur.fermer()

    assert mixer.fermetures == 1


def test_fermer_ne_quitte_pas_un_mixer_externe(mixer):
    mixer.initialise = True
    adaptateur = AdaptateurAudioTkinter(pygame_module=SimpleNamespace(mixer=mixer))

    adaptateur.fermer()

    assert mixer.fermetures == 0
    assert mixer.initialise is True


def test_chargement_apres_fermeture_est_refuse(adaptateur):
    adaptateur.fermer()

    with pytest.raises(RuntimeError, match="fermé"):
        adaptateur.charger_son(Path("clic.wav"))


def test_configuration_invalide_est_refusee():
    with pytest.raises(ValueError):
        AdaptateurAudioTkinter(
            frequence=0, pygame_module=SimpleNamespace(mixer=FauxMixer())
        )

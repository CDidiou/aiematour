"""Code d'accès, origine réelle d'une connexion et limite de débit."""

import pytest

from aiematour.server.protection import ControleAcces, Limiteur, origine

CODE = "tour-secrete"


class Horloge:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


@pytest.mark.parametrize(
    ("pair", "transferes", "attendu"),
    [
        ("192.168.1.5", [], ("192.168.1.5", False)),
        ("127.0.0.1", ["8.8.8.8"], ("8.8.8.8", True)),
        # Ce que le client annonce lui-même est avant ce que le proxy ajoute.
        ("127.0.0.1", ["192.168.1.2, 8.8.8.8"], ("8.8.8.8", True)),
        # En-tête venant d'ailleurs que de cette machine : non cru.
        ("8.8.4.4", ["192.168.1.2"], ("8.8.4.4", True)),
    ],
)
def test_origine_d_une_connexion(pair, transferes, attendu):
    assert origine(pair, transferes) == attendu


@pytest.mark.parametrize("configure", [None, CODE])
def test_le_reseau_local_joue_sans_code(configure):
    acces = ControleAcces(configure)
    assert acces.autoriser("192.168.1.5", relaye=False, code=None)


def test_sans_code_configure_l_exterieur_est_refuse():
    acces = ControleAcces()
    assert not acces.autoriser("8.8.8.8", relaye=True, code=None)
    assert not acces.autoriser("8.8.8.8", relaye=False, code="au-hasard")
    assert not acces.autoriser("192.168.1.5", relaye=True, code="au-hasard")


def test_l_exterieur_doit_donner_le_bon_code():
    acces = ControleAcces(CODE)
    assert not acces.autoriser("8.8.8.8", relaye=True, code=None)
    assert not acces.autoriser("8.8.8.8", relaye=True, code="faux")
    assert acces.autoriser("8.8.8.8", relaye=True, code=CODE)


def test_le_code_peut_etre_exige_aussi_sur_le_reseau_local():
    acces = ControleAcces(CODE, local_sans_code=False)
    assert not acces.autoriser("192.168.1.5", relaye=False, code=None)
    assert acces.autoriser("192.168.1.5", relaye=False, code=CODE)


def test_les_essais_repetes_bloquent_une_minute_la_seule_adresse_fautive():
    horloge = Horloge()
    acces = ControleAcces(CODE, horloge=horloge)
    for _ in range(5):
        acces.autoriser("8.8.8.8", relaye=True, code="faux")

    assert not acces.autoriser("8.8.8.8", relaye=True, code=CODE)
    assert acces.autoriser("9.9.9.9", relaye=True, code=CODE)
    horloge.t = 61
    assert acces.autoriser("8.8.8.8", relaye=True, code=CODE)


def test_le_limiteur_tolere_une_rafale_puis_suit_le_debit():
    horloge = Horloge()
    limiteur = Limiteur(10, horloge)

    assert all(limiteur.autoriser() for _ in range(20))
    assert not limiteur.autoriser()
    horloge.t = 0.5
    assert sum(limiteur.autoriser() for _ in range(10)) == 5

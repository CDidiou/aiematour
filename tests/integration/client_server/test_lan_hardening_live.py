"""Durcissement V2 (roadmap, étape 3) : duels réels hors du cas nominal.

Deux ``SessionDuel`` réelles (Alice, qui crée le salon, puis Bob), un vrai
serveur indépendant en sous-processus, le temps réel. Bob passe par un relais
TCP que le test coupe et rétablit : pour le serveur et le client, c'est un câble
débranché, sans fermeture WebSocket propre.
Le serveur est configuré avec une fenêtre de reprise courte (quelques secondes
au lieu de 60) ; les liaisons réessaient plus vite que par défaut.

Boucle locale seulement (127.0.0.1) : cela valide l'enchaînement logiciel et le
comportement du processus serveur, pas le réseau d'un vrai LAN. Un scénario hors
cas nominal (coupure puis reprise, serveur arrêté) reste à rejouer lors de
l'essai sur deux machines.
"""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

pytest.importorskip("pygame")

from tests.support.client.scene_server import catalogue
from tests.support.network.serveur_processus import ServeurProcessus, port_joignable
from tests.support.network.tcp_proxy import RelaisTcp

from aiematour.client.game_client import EtatConnexion
from aiematour.client.link import LiaisonServeur, ParametresLiaison
from aiematour.client.session_duel import Phase, SessionDuel

# ----------------------------------------------------------------------
# Outils
# ----------------------------------------------------------------------


def attendre(condition, *sessions, delai=15.0, pas=0.02):
    """Fait vivre les sessions jusqu'à ce que ``condition()`` soit vraie."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        for session in sessions:
            session.mettre_a_jour(pas)
        if condition():
            return
        time.sleep(pas)
    raise AssertionError(
        "condition non atteinte : "
        + ", ".join(
            f"{s.phase} {s.connexion.etat} {s.message!r} {s.notice!r}" for s in sessions
        )
    )


def laisser_passer(secondes, *sessions, pas=0.02):
    """Fait vivre les sessions pendant ``secondes``, quoi qu'il arrive."""
    fin = time.monotonic() + secondes
    while time.monotonic() < fin:
        for session in sessions:
            session.mettre_a_jour(pas)
        time.sleep(pas)


def liaison_rapide(delai_reprise):
    """Fabrique de liaison qui réessaie vite et abandonne après ``delai_reprise`` s."""

    def fabriquer(parametres: ParametresLiaison) -> LiaisonServeur:
        return LiaisonServeur(
            replace(parametres, delais_nouvel_essai=(0.1,), delai_reprise=delai_reprise)
        )

    return fabriquer


def ecrire_config(chemin: Path, delai_reconnexion_s: int) -> Path:
    chemin.write_text(
        f"features:\n  reconnect_delay_s: {delai_reconnexion_s}\n", encoding="utf-8"
    )
    return chemin


@dataclass
class DuelReel:
    serveur: ServeurProcessus
    alice: SessionDuel
    bob: SessionDuel
    relais: RelaisTcp

    @property
    def port(self) -> int:
        assert self.serveur.adresse is not None
        return self.serveur.adresse.port

    def tick(self, session: SessionDuel) -> int:
        tick = getattr(session.partie, "dernier_tick", None)
        return -1 if tick is None else tick


@pytest.fixture
def lancer_duel(tmp_path):
    """Fabrique : ``lancer_duel(delai_serveur_s, delai_reprise_invite_s)``.

    Renvoie un duel en cours (les deux sessions en ``Phase.PARTIE``, des
    snapshots reçus de part et d'autre). Tout est fermé en fin de test.
    """
    a_fermer: list = []

    def lancer(delai_serveur_s: int = 2, delai_reprise_s: float = 15.0) -> DuelReel:
        config = ecrire_config(tmp_path / "serveur.yaml", delai_serveur_s)
        serveur = ServeurProcessus(ouvert_au_lan=False, config=config)
        adresse = serveur.demarrer()
        a_fermer.append(serveur.arreter)
        alice = SessionDuel.creer(
            "Alice",
            adresse.hote,
            adresse.port,
            fabrique_liaison=liaison_rapide(delai_reprise_s),
        )
        a_fermer.append(alice.fermer)
        attendre(lambda: alice.phase is Phase.SALON, alice)  # Alice crée le salon
        relais = RelaisTcp(adresse.port)
        a_fermer.append(relais.fermer)
        bob = SessionDuel.rejoindre(
            "Bob",
            "127.0.0.1",
            relais.port,
            alice.salon.salon_id,
            fabrique_liaison=liaison_rapide(delai_reprise_s),
        )
        a_fermer.append(bob.fermer)
        attendre(lambda: bob.phase is Phase.SALON and alice.salon.complet, alice, bob)
        alice.pret()
        bob.pret()
        attendre(
            lambda: alice.phase is Phase.PARTIE and bob.phase is Phase.PARTIE,
            alice,
            bob,
        )
        duel = DuelReel(serveur, alice, bob, relais)
        attendre(lambda: duel.tick(alice) > 3 and duel.tick(bob) > 3, alice, bob)
        return duel

    yield lancer
    for fermer in reversed(a_fermer):
        fermer()


# ----------------------------------------------------------------------
# Coupure réseau de Bob (derrière le relais)
# ----------------------------------------------------------------------


def test_une_coupure_courte_suspend_la_partie_puis_elle_reprend(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    alice, bob = duel.alice, duel.bob

    duel.relais.couper()
    attendre(lambda: bob.connexion.etat is EtatConnexion.RECONNEXION, alice, bob)
    attendre(lambda: alice.partie_suspendue, alice, bob)  # silence du serveur
    gele = duel.tick(alice)
    laisser_passer(0.5, alice, bob)
    assert duel.tick(alice) == gele  # rien n'avance tant que Bob est absent
    assert alice.phase is Phase.PARTIE and not alice.partie_terminee

    duel.relais.retablir()
    attendre(lambda: bob.connexion.etat is EtatConnexion.CONNECTEE, alice, bob)
    assert bob.notice == "Connexion rétablie."
    attendre(
        lambda: duel.tick(alice) > gele + 2 and duel.tick(bob) > gele + 2,
        alice,
        bob,
    )
    assert not alice.partie_suspendue and not bob.partie_suspendue
    assert not alice.partie_terminee and not bob.partie_terminee


def test_apres_une_coupure_courte_la_partie_va_jusqu_a_son_terme(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    alice, bob = duel.alice, duel.bob
    duel.relais.couper()
    attendre(lambda: alice.partie_suspendue, alice, bob)
    duel.relais.retablir()
    attendre(lambda: bob.connexion.etat is EtatConnexion.CONNECTEE, alice, bob)
    attendre(lambda: duel.tick(bob) > duel.tick(alice) - 5 > 0, alice, bob)

    bob.quitter_partie()  # abandon explicite de Bob

    # attendre(lambda: alice.partie_terminee and bob.phase is Phase.SALON, alice, bob)
    attendre(
        lambda: (
            alice.partie_terminee
            and alice.raison_fin == "abandon"
            and bob.phase is Phase.SALON
        ),
        alice,
        bob,
    )
    assert alice.raison_fin == "abandon"
    alice.quitter_partie()
    attendre(lambda: alice.phase is Phase.SALON and alice.salon.complet, alice, bob)


def test_une_coupure_plus_longue_que_le_delai_fait_perdre_l_invite(lancer_duel):
    duel = lancer_duel(delai_serveur_s=2)
    alice, bob = duel.alice, duel.bob

    duel.relais.couper()
    attendre(lambda: alice.partie_terminee, alice, bob, delai=10.0)

    assert alice.raison_fin == "abandon"  # Alice l'emporte
    assert alice.phase is Phase.PARTIE  # il lit le résultat avant de quitter
    # Bob revient trop tard : sa session est refusée et il en est informé.
    duel.relais.retablir()
    attendre(lambda: bob.phase is Phase.FERMEE, alice, bob, delai=15.0)
    assert bob.erreur
    assert "abandonnée" in (bob.message or "")
    assert bob.partie is None
    # Alice garde son salon, qui perd bientôt Bob absent.
    alice.quitter_partie()
    attendre(lambda: alice.phase is Phase.SALON and not alice.salon.complet, alice)
    assert alice.salon.consigne == "En attente d'un second joueur…"
    assert port_joignable("127.0.0.1", duel.port)  # le serveur, lui, continue


def test_une_coupure_juste_avant_le_delai_ne_fait_pas_abandonner(lancer_duel):
    duel = lancer_duel(delai_serveur_s=4)
    alice, bob = duel.alice, duel.bob

    duel.relais.couper()
    laisser_passer(2.5, alice, bob)  # bien dans la fenêtre de 4 s
    duel.relais.retablir()

    attendre(lambda: bob.connexion.etat is EtatConnexion.CONNECTEE, alice, bob)
    laisser_passer(1.0, alice, bob)
    assert not alice.partie_terminee and not bob.partie_terminee
    assert alice.phase is bob.phase is Phase.PARTIE


# ----------------------------------------------------------------------
# Perte du serveur : la partie s'interrompt pour tous, sans reprise possible
# ----------------------------------------------------------------------


def test_un_processus_serveur_tue_ferme_les_deux_sessions_sans_orphelin(lancer_duel):
    duel = lancer_duel(delai_serveur_s=2, delai_reprise_s=1.5)
    alice, bob = duel.alice, duel.bob
    processus = duel.serveur._processus
    assert processus is not None
    pid = processus.pid

    # Popen.kill() → SIGKILL (POSIX) / TerminateProcess (Windows)
    processus.kill()

    attendre(
        lambda: alice.phase is Phase.FERMEE and bob.phase is Phase.FERMEE,
        alice,
        bob,
        delai=15.0,
    )
    assert alice.erreur and bob.erreur
    assert alice.message and bob.message
    assert not duel.serveur.actif
    assert not port_joignable("127.0.0.1", duel.port, 0.1)
    assert not _existe(pid)  # le processus est parti : aucun orphelin, aucun zombie


def _existe(pid: int) -> bool:
    """Vrai si le processus ``pid`` est encore vivant (pas un zombie)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )

        kernel32.GetExitCodeProcess.argtypes = (
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.DWORD),
        )
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL

        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel32.CloseHandle.restype = wintypes.BOOL

        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False

        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def test_une_pose_en_vol_survit_a_une_coupure_puis_reprise(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    alice, bob = duel.alice, duel.bob
    partie = bob.partie
    assert partie is not None

    # La demande part par le relais ; la coupure peut interrompre son aller,
    # son retour, ou les deux. Le client doit renvoyer la même action_id.
    bob.partie.poser(catalogue()[0]["nom"], 100.0, 250.0)
    duel.relais.couper()
    attendre(lambda: bob.connexion.etat is EtatConnexion.RECONNEXION, alice, bob)
    attendre(lambda: alice.partie_suspendue, alice, bob)
    duel.relais.retablir()
    attendre(lambda: bob.connexion.etat is EtatConnexion.CONNECTEE, alice, bob)

    resultats = []
    attendre(
        lambda: resultats.extend(partie.retirer_resultats()) or len(resultats) == 1,
        alice,
        bob,
    )
    # Un second passage de la boucle ne doit pas livrer une seconde réponse.
    laisser_passer(0.5, alice, bob)
    resultats.extend(partie.retirer_resultats())
    assert len(resultats) == 1
    assert resultats[0].acceptee


def test_des_coupures_rapides_repetees_ne_font_pas_abandonner(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    alice, bob = duel.alice, duel.bob

    for _ in range(3):
        duel.relais.couper()
        attendre(lambda: bob.connexion.etat is EtatConnexion.RECONNEXION, alice, bob)
        duel.relais.retablir()
        attendre(lambda: bob.connexion.etat is EtatConnexion.CONNECTEE, alice, bob)

    attendre(lambda: duel.tick(alice) > 3 and duel.tick(bob) > 3, alice, bob)
    assert alice.phase is bob.phase is Phase.PARTIE
    assert not alice.partie_terminee and not bob.partie_terminee
    assert not alice.partie_suspendue and not bob.partie_suspendue


def test_une_coupure_pendant_la_fin_de_partie_laisse_rejouer(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    alice, bob = duel.alice, duel.bob

    duel.relais.couper()
    attendre(lambda: bob.connexion.etat is EtatConnexion.RECONNEXION, alice, bob)
    attendre(lambda: alice.partie_suspendue, alice, bob)

    # Alice abandonne pendant que Bob est isolé par le relais.
    alice.quitter_partie()
    attendre(lambda: alice.phase is Phase.SALON, alice, bob)
    duel.relais.retablir()

    attendre(lambda: bob.connexion.etat is EtatConnexion.CONNECTEE, alice, bob)
    attendre(
        lambda: (
            bob.partie_terminee
            and bob.raison_fin == "abandon"
            and bob.phase is Phase.PARTIE
        ),
        alice,
        bob,
    )
    bob.quitter_partie()
    attendre(lambda: bob.phase is Phase.SALON, alice, bob)
    attendre(lambda: alice.salon.complet and bob.salon.complet, alice, bob)

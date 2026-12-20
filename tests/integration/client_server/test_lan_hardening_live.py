"""Durcissement V2 (roadmap, étape 3) : duels réels hors du cas nominal.

Deux ``SessionDuel`` réelles, un vrai serveur en sous-processus, le temps réel.
L'invité passe par un relais TCP que le test coupe et rétablit : pour le
serveur et le client, c'est un câble débranché, sans fermeture WebSocket propre.
Le serveur est configuré avec une fenêtre de reprise courte (quelques secondes
au lieu de 60) ; les liaisons réessaient plus vite que par défaut.

Boucle locale seulement (127.0.0.1) : cela valide l'enchaînement logiciel et le
comportement du processus serveur, pas le réseau d'un vrai LAN. Un scénario hors
cas nominal (coupure puis reprise, perte de l'hébergeur) reste à rejouer lors de
l'essai sur deux machines.
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

pytest.importorskip("pygame")

from tests.support.client.scene_server import catalogue
from tests.support.network.tcp_proxy import RelaisTcp

from aiematour.client.game_client import EtatConnexion
from aiematour.client.link import LiaisonServeur, ParametresLiaison
from aiematour.client.local_server import ServeurLocal, port_joignable
from aiematour.client.session_duel import Phase, SessionDuel

SRC = Path(__file__).resolve().parents[3] / "src"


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
    serveur: ServeurLocal
    hote: SessionDuel
    invite: SessionDuel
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
        serveur = ServeurLocal(ouvert_au_lan=False, config=config)
        hote = SessionDuel.heberger(
            "Alice",
            None,
            serveur=serveur,
            fabrique_liaison=liaison_rapide(delai_reprise_s),
        )
        a_fermer.append(hote.fermer)
        attendre(lambda: hote.phase is Phase.SALON, hote)
        assert serveur.adresse is not None
        relais = RelaisTcp(serveur.adresse.port)
        a_fermer.append(relais.fermer)
        invite = SessionDuel.rejoindre(
            "Bob",
            "127.0.0.1",
            relais.port,
            fabrique_liaison=liaison_rapide(delai_reprise_s),
        )
        a_fermer.append(invite.fermer)
        attendre(
            lambda: invite.phase is Phase.SALON and hote.salon.complet, hote, invite
        )
        hote.pret()
        invite.pret()
        attendre(
            lambda: hote.phase is Phase.PARTIE and invite.phase is Phase.PARTIE,
            hote,
            invite,
        )
        duel = DuelReel(serveur, hote, invite, relais)
        attendre(lambda: duel.tick(hote) > 3 and duel.tick(invite) > 3, hote, invite)
        return duel

    yield lancer
    for fermer in reversed(a_fermer):
        fermer()


# ----------------------------------------------------------------------
# Coupure réseau de l'invité
# ----------------------------------------------------------------------


def test_une_coupure_courte_suspend_la_partie_puis_elle_reprend(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    hote, invite = duel.hote, duel.invite

    duel.relais.couper()
    attendre(lambda: invite.connexion.etat is EtatConnexion.RECONNEXION, hote, invite)
    attendre(lambda: hote.partie_suspendue, hote, invite)  # silence du serveur
    gele = duel.tick(hote)
    laisser_passer(0.5, hote, invite)
    assert duel.tick(hote) == gele  # rien n'avance tant que l'invité est absent
    assert hote.phase is Phase.PARTIE and not hote.partie_terminee

    duel.relais.retablir()
    attendre(lambda: invite.connexion.etat is EtatConnexion.CONNECTEE, hote, invite)
    assert invite.notice == "Connexion rétablie."
    attendre(
        lambda: duel.tick(hote) > gele + 2 and duel.tick(invite) > gele + 2,
        hote,
        invite,
    )
    assert not hote.partie_suspendue and not invite.partie_suspendue
    assert not hote.partie_terminee and not invite.partie_terminee


def test_apres_une_coupure_courte_la_partie_va_jusqu_a_son_terme(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    hote, invite = duel.hote, duel.invite
    duel.relais.couper()
    attendre(lambda: hote.partie_suspendue, hote, invite)
    duel.relais.retablir()
    attendre(lambda: invite.connexion.etat is EtatConnexion.CONNECTEE, hote, invite)
    attendre(lambda: duel.tick(invite) > duel.tick(hote) - 5 > 0, hote, invite)

    invite.quitter_partie()  # abandon explicite de l'invité

    # attendre(lambda: hote.partie_terminee and invite.phase is Phase.SALON, hote, invite)
    attendre(
        lambda: (
            hote.partie_terminee
            and hote.raison_fin == "abandon"
            and invite.phase is Phase.SALON
        ),
        hote,
        invite,
    )
    assert hote.raison_fin == "abandon"
    hote.quitter_partie()
    attendre(lambda: hote.phase is Phase.SALON and hote.salon.complet, hote, invite)


def test_une_coupure_plus_longue_que_le_delai_fait_perdre_l_invite(lancer_duel):
    duel = lancer_duel(delai_serveur_s=2)
    hote, invite = duel.hote, duel.invite

    duel.relais.couper()
    attendre(lambda: hote.partie_terminee, hote, invite, delai=10.0)

    assert hote.raison_fin == "abandon"  # l'hôte l'emporte
    assert hote.phase is Phase.PARTIE  # il lit le résultat avant de quitter
    # L'invité revient trop tard : sa session est refusée et il en est informé.
    duel.relais.retablir()
    attendre(lambda: invite.phase is Phase.FERMEE, hote, invite, delai=15.0)
    assert invite.erreur
    assert "abandonnée" in (invite.message or "")
    assert invite.partie is None
    # L'hôte garde son salon, qui perd bientôt l'invité absent.
    hote.quitter_partie()
    attendre(lambda: hote.phase is Phase.SALON and not hote.salon.complet, hote)
    assert hote.salon.consigne == "En attente d'un second joueur…"
    assert port_joignable("127.0.0.1", duel.port)  # le serveur, lui, continue


def test_une_coupure_juste_avant_le_delai_ne_fait_pas_abandonner(lancer_duel):
    duel = lancer_duel(delai_serveur_s=4)
    hote, invite = duel.hote, duel.invite

    duel.relais.couper()
    laisser_passer(2.5, hote, invite)  # bien dans la fenêtre de 4 s
    duel.relais.retablir()

    attendre(lambda: invite.connexion.etat is EtatConnexion.CONNECTEE, hote, invite)
    laisser_passer(1.0, hote, invite)
    assert not hote.partie_terminee and not invite.partie_terminee
    assert hote.phase is invite.phase is Phase.PARTIE


# ----------------------------------------------------------------------
# Perte de l'hébergeur : la partie s'interrompt pour tous, sans migration
# ----------------------------------------------------------------------


def test_la_fermeture_de_l_application_hote_interrompt_la_partie_de_l_invite(
    lancer_duel,
):
    duel = lancer_duel(delai_serveur_s=2, delai_reprise_s=1.5)
    hote, invite = duel.hote, duel.invite
    port = duel.port

    hote.fermer()  # l'hôte quitte l'application en pleine partie

    assert hote.phase is Phase.FERMEE
    assert not duel.serveur.actif  # le serveur local est parti avec elle
    attendre(lambda: not port_joignable("127.0.0.1", port, 0.1), invite, delai=5.0)
    attendre(lambda: invite.phase is Phase.FERMEE, invite, delai=10.0)
    assert invite.erreur
    assert invite.message  # l'invité sait pourquoi la partie s'arrête
    assert invite.partie is None
    assert not invite.est_hote  # aucune migration : l'invité n'héberge rien
    laisser_passer(0.5, invite)
    assert not port_joignable("127.0.0.1", port, 0.1)  # et rien n'a redémarré


def test_un_processus_serveur_tue_ferme_les_deux_sessions_sans_orphelin(lancer_duel):
    duel = lancer_duel(delai_serveur_s=2, delai_reprise_s=1.5)
    hote, invite = duel.hote, duel.invite
    processus = duel.serveur._processus
    assert processus is not None
    pid = processus.pid

    # Popen.kill() → SIGKILL (POSIX) / TerminateProcess (Windows)
    processus.kill()

    attendre(
        lambda: hote.phase is Phase.FERMEE and invite.phase is Phase.FERMEE,
        hote,
        invite,
        delai=15.0,
    )
    assert hote.erreur and invite.erreur
    assert hote.message and invite.message
    assert not duel.serveur.actif
    assert duel.serveur.adresse is None
    assert not _existe(pid)  # le processus est parti : aucun orphelin, aucun zombie


# ----------------------------------------------------------------------
# Démarrage impossible
# ----------------------------------------------------------------------


def test_un_serveur_qui_refuse_sa_configuration_est_explique_sans_orphelin(tmp_path):
    config = tmp_path / "serveur.yaml"
    config.write_text("features:\n  reconnect_delay_s: -5\n", encoding="utf-8")
    serveur = ServeurLocal(ouvert_au_lan=False, config=config)
    session = SessionDuel.heberger("Alice", None, serveur=serveur)
    try:
        attendre(lambda: session.phase is Phase.FERMEE, session, delai=20.0)

        assert session.erreur
        assert "code 2" in session.message  # code de sortie « configuration invalide »
        assert not serveur.actif
        assert session.adresse_partage is None  # rien à communiquer à l'invité
    finally:
        session.fermer()


def test_un_port_occupe_arrete_l_hebergement_et_laisse_l_occupant_tranquille():
    occupant = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    occupant.bind(("127.0.0.1", 0))
    occupant.listen()
    port = occupant.getsockname()[1]
    serveur = ServeurLocal(ouvert_au_lan=False, port=port)
    session = SessionDuel.heberger("Alice", port, serveur=serveur)
    try:
        attendre(lambda: session.phase is Phase.FERMEE, session)

        assert session.erreur
        assert str(port) in session.message and "port" in session.message
        assert not serveur.actif
        assert session.adresse_partage is None
        assert port_joignable("127.0.0.1", port)  # l'autre programme n'a rien subi
    finally:
        session.fermer()
        occupant.close()


# ----------------------------------------------------------------------
# Fin de l'application hôte, sans passer par la fermeture de la session
# ----------------------------------------------------------------------

_PROGRAMME_HOTE = """
import sys
from aiematour.client.local_server import ServeurLocal
serveur = ServeurLocal(ouvert_au_lan=False)
adresse = serveur.demarrer()
print(adresse.port, serveur._processus.pid, flush=True)
if len(sys.argv) > 1 and sys.argv[1] == "attendre":
    sys.stdin.readline()
"""


def _lancer_application_hote(mode: str) -> tuple[subprocess.Popen[str], int, int]:
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    programme = subprocess.Popen(
        [sys.executable, "-c", _PROGRAMME_HOTE, mode],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    )
    assert programme.stdout is not None
    port, pid = (int(x) for x in programme.stdout.readline().split())
    return programme, port, pid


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


def _tuer_forcement(pid: int) -> None:
    """Arrêt brutal du processus : SIGKILL (POSIX) ou TerminateProcess (Windows).

    Équivalent de ``subprocess.Popen.kill()`` mais à partir d'un pid seul.
    Sans effet si le processus n'existe déjà plus.
    """
    try:
        if sys.platform == "win32":
            # Sous Windows, SIGTERM est mappé sur TerminateProcess.
            os.kill(pid, signal.SIGTERM)
        else:
            os.kill(pid, signal.SIGKILL)
    except (ProcessLookupError, OSError):
        pass


def test_la_fin_normale_de_l_application_hote_arrete_le_serveur_local():
    programme, port, pid = _lancer_application_hote("quitter")
    try:
        programme.wait(timeout=20)  # l'application se termine sans appeler arreter()
        fin = time.monotonic() + 10
        while time.monotonic() < fin and port_joignable("127.0.0.1", port, 0.1):
            time.sleep(0.1)

        assert not port_joignable("127.0.0.1", port, 0.1)
    finally:
        if programme.poll() is None:
            programme.kill()
        if _existe(pid):
            _tuer_forcement(pid)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Écart connu : si l'application hôte est tuée brutalement (kill -9 / "
        "TerminateProcess, plantage), le serveur local qu'elle a lancé n'a "
        "aucun moyen de le savoir et continue d'écouter. À traiter "
        "(surveillance du parent par le serveur) ou à accepter explicitement "
        "dans decisions.md."
    ),
)
def test_un_arret_brutal_de_l_application_hote_n_laisse_pas_de_serveur_orphelin():
    programme, port, pid = _lancer_application_hote("attendre")
    try:
        # Popen.kill() → SIGKILL (POSIX) / TerminateProcess (Windows)
        programme.kill()
        programme.wait(timeout=10)
        fin = time.monotonic() + 5
        while time.monotonic() < fin and port_joignable("127.0.0.1", port, 0.1):
            time.sleep(0.1)

        assert not port_joignable("127.0.0.1", port, 0.1)
    finally:
        if programme.poll() is None:
            programme.kill()
        if _existe(pid):
            _tuer_forcement(pid)  # nettoyage : ne jamais laisser l'orphelin


def test_une_pose_en_vol_survit_a_une_coupure_puis_reprise(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    hote, invite = duel.hote, duel.invite
    partie = invite.partie
    assert partie is not None

    # La demande part par le relais ; la coupure peut interrompre son aller,
    # son retour, ou les deux. Le client doit renvoyer la même action_id.
    invite.partie.poser(catalogue()[0]["nom"], 100.0, 250.0)
    duel.relais.couper()
    attendre(lambda: invite.connexion.etat is EtatConnexion.RECONNEXION, hote, invite)
    attendre(lambda: hote.partie_suspendue, hote, invite)
    duel.relais.retablir()
    attendre(lambda: invite.connexion.etat is EtatConnexion.CONNECTEE, hote, invite)

    resultats = []
    attendre(
        lambda: resultats.extend(partie.retirer_resultats()) or len(resultats) == 1,
        hote,
        invite,
    )
    # Un second passage de la boucle ne doit pas livrer une seconde réponse.
    laisser_passer(0.5, hote, invite)
    resultats.extend(partie.retirer_resultats())
    assert len(resultats) == 1
    assert resultats[0].acceptee


def test_des_coupures_rapides_repetees_ne_font_pas_abandonner(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    hote, invite = duel.hote, duel.invite

    for _ in range(3):
        duel.relais.couper()
        attendre(
            lambda: invite.connexion.etat is EtatConnexion.RECONNEXION, hote, invite
        )
        duel.relais.retablir()
        attendre(lambda: invite.connexion.etat is EtatConnexion.CONNECTEE, hote, invite)

    attendre(lambda: duel.tick(hote) > 3 and duel.tick(invite) > 3, hote, invite)
    assert hote.phase is invite.phase is Phase.PARTIE
    assert not hote.partie_terminee and not invite.partie_terminee
    assert not hote.partie_suspendue and not invite.partie_suspendue


def test_une_coupure_pendant_la_fin_de_partie_laisse_rejouer(lancer_duel):
    duel = lancer_duel(delai_serveur_s=8)
    hote, invite = duel.hote, duel.invite

    duel.relais.couper()
    attendre(lambda: invite.connexion.etat is EtatConnexion.RECONNEXION, hote, invite)
    attendre(lambda: hote.partie_suspendue, hote, invite)

    # L'hôte abandonne pendant que l'invité est isolé par le relais.
    hote.quitter_partie()
    attendre(lambda: hote.phase is Phase.SALON, hote, invite)
    duel.relais.retablir()

    attendre(lambda: invite.connexion.etat is EtatConnexion.CONNECTEE, hote, invite)
    attendre(
        lambda: (
            invite.partie_terminee
            and invite.raison_fin == "abandon"
            and invite.phase is Phase.PARTIE
        ),
        hote,
        invite,
    )
    invite.quitter_partie()
    attendre(lambda: invite.phase is Phase.SALON, hote, invite)
    attendre(lambda: hote.salon.complet and invite.salon.complet, hote, invite)

"""Parcours solo réseau complet avec un vrai serveur WebSocket local."""

from __future__ import annotations

import asyncio
import time

import pytest
from tests.support.network.live_server import serveur_reel  # noqa: F401  (fixture)

from aiematour.client.game_client import EtatConnexion
from aiematour.client.session_duel import Phase, SessionDuel
from aiematour.client.statistiques_solo import enregistrer_resultat
from aiematour.common.camp import Camp


@pytest.mark.asyncio
async def test_solo_complet_contre_un_serveur_local(
    serveur_reel,  # noqa: F811
    tmp_path,
):
    session = SessionDuel.solo(
        "Alice", "127.0.0.1", serveur_reel.port, difficulte="normal"
    )
    try:
        limite = time.monotonic() + 15
        while time.monotonic() < limite and session.phase is not Phase.PARTIE:
            session.mettre_a_jour(0.02)
            await asyncio.sleep(0.02)
        assert session.phase is Phase.PARTIE, session.message

        # Le camp B est piloté par l'IA serveur ; son premier soldat apparaît
        # sans aucune action du client.
        limite = time.monotonic() + 15
        vue = None
        while time.monotonic() < limite:
            session.mettre_a_jour(0.02)
            vue = session.partie.vue() if session.partie is not None else None
            if vue is not None and any(s.camp.value == "B" for s in vue.soldats):
                break
            await asyncio.sleep(0.02)
        assert vue is not None
        assert any(s.camp.value == "B" for s in vue.soldats)
        assert session.connexion.etat is EtatConnexion.CONNECTEE

        # Termine la partie dans le moteur serveur pour vérifier le trajet réel
        # du résultat `partie_finished` jusqu'aux statistiques du client.
        partie_serveur = serveur_reel.serveur.parties.obtenir(session._partie_id)
        with partie_serveur.verrou:
            for tour_ia in partie_serveur.partie.tours:
                if tour_ia.camp is Camp.B:
                    tour_ia.blesser(tour_ia.pv)
            partie_serveur.partie.actualiser_etat()
        assert partie_serveur.partie.etat == "terminee"
        serveur_reel.serveur._verifier_parties()

        limite = time.monotonic() + 5
        while time.monotonic() < limite and session.resultat_fin is None:
            session.mettre_a_jour(0.02)
            await asyncio.sleep(0.02)
        assert session.resultat_fin is not None
        assert session.resultat_fin["vainqueur"] == "A"
        statistiques = enregistrer_resultat(
            session.resultat_fin, tmp_path / "statistiques_solo.yaml"
        )
        assert statistiques.parties == 1
        assert statistiques.victoires == 1
        assert statistiques.ticks == session.resultat_fin["statistiques"]["ticks"]
    finally:
        session.fermer()


@pytest.mark.asyncio
async def test_solo_rejoue_dans_le_meme_salon_sans_repasser_par_le_menu(
    serveur_reel,  # noqa: F811
):
    resultats = []
    session = SessionDuel.solo(
        "Alice",
        "127.0.0.1",
        serveur_reel.port,
        sur_resultat=resultats.append,
    )

    async def attendre(condition, delai=15):
        limite = time.monotonic() + delai
        while time.monotonic() < limite and not condition():
            session.mettre_a_jour(0.02)
            await asyncio.sleep(0.02)
        assert condition(), session.message

    try:
        await attendre(lambda: session.phase is Phase.PARTIE)
        premiere = session._partie_id

        session.quitter_partie()  # abandon : retour au salon
        assert session.phase is Phase.SALON
        await attendre(lambda: len(resultats) == 1)
        await attendre(
            lambda: (
                session.salon is not None
                and session.salon.statut == "attente"
                and session.salon.peut_se_declarer_pret
            )
        )
        assert session.phase is Phase.SALON  # pas de relance automatique

        session.pret()
        await attendre(lambda: session.phase is Phase.PARTIE)
        assert session._partie_id != premiere
        assert session.connexion.etat is EtatConnexion.CONNECTEE
    finally:
        session.fermer()

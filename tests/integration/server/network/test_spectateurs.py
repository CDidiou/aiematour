"""Spectateurs d'un duel, sur de vraies sockets."""

import asyncio
import json

from websockets.asyncio.client import connect

from aiematour.common.messages import valider_message
from aiematour.common.reactions import REACTIONS
from aiematour.server.websocket_server import ServeurWebSocket


class Client:
    def __init__(self, ws):
        self.ws = ws
        self.jeton = ""

    async def envoyer(self, type_, partie_id=None, **payload):
        message = {"version_protocole": "1.0", "type": type_, "payload": payload}
        if partie_id is not None:
            message["partie_id"] = partie_id
        await self.ws.send(json.dumps(message))

    async def attendre(self, type_):
        """Le prochain message de ce type ; chacun est validé au passage."""
        while True:
            message = json.loads(await asyncio.wait_for(self.ws.recv(), 3))
            valider_message(message, direction="serveur")
            if message["type"] == type_:
                return message


async def _demarrer(**options):
    serveur = ServeurWebSocket(host="127.0.0.1", port=0, **options)
    pret = asyncio.Event()
    tache = asyncio.create_task(serveur.demarrer(pret=lambda *_: pret.set()))
    await asyncio.wait_for(pret.wait(), 5)
    return serveur, tache


async def _arreter(serveur, tache):
    serveur.demander_arret("test")
    await asyncio.wait_for(tache, 5)


async def _client(serveur, pseudo, jeton=None):
    client = Client(await connect(f"ws://127.0.0.1:{serveur.port_effectif}"))
    await client.envoyer("hello", version_client="test")
    await client.attendre("welcome")
    reprise = {} if jeton is None else {"jeton_reprise": jeton}
    await client.envoyer("connexion", pseudo=pseudo, **reprise)
    client.jeton = (await client.attendre("connecte"))["payload"]["jeton_reprise"]
    return client


async def _salon_de_duel(serveur):
    """Deux joueurs dans un salon, pas encore prêts."""
    ana = await _client(serveur, "Ana")
    bob = await _client(serveur, "Bob")
    await ana.envoyer("creer_salon", mode="duel")
    salon_id = (await ana.attendre("salon"))["payload"]["salon"]["salon_id"]
    await bob.envoyer("rejoindre_salon", salon_id=salon_id)
    await bob.attendre("salon")
    await ana.attendre("salon")
    return ana, bob, salon_id


async def _lancer(ana, bob):
    await ana.envoyer("pret")
    await bob.envoyer("pret")
    return (await ana.attendre("debut_partie"))["partie_id"]


async def test_un_spectateur_suit_le_duel_jusqu_au_resultat_et_a_la_revanche():
    serveur, tache = await _demarrer()
    try:
        ana, bob, salon_id = await _salon_de_duel(serveur)
        eve = await _client(serveur, "Eve")
        await eve.envoyer("regarder_salon", salon_id=salon_id)
        salon = (await eve.attendre("salon"))["payload"]["salon"]
        assert salon["spectateurs"] == 1
        assert [p["pseudo"] for p in salon["participants"]] == ["Ana", "Bob"]
        assert (await ana.attendre("salon"))["payload"]["salon"]["spectateurs"] == 1

        partie_id = await _lancer(ana, bob)
        debut = await eve.attendre("debut_partie")
        assert debut["partie_id"] == partie_id
        assert debut["payload"]["spectateur"] is True
        etat = (await eve.attendre("snapshot"))["payload"]
        assert etat["mon_camp"] == "A"
        assert etat["energie_adverse"] >= 0 and etat["energie_max_adverse"] > 0
        assert "energie_adverse" not in (await ana.attendre("snapshot"))["payload"]

        # La pose d'un joueur apparaît chez le spectateur.
        await bob.envoyer(
            "action",
            partie_id,
            action_id="1",
            action_type="poser_personnage",
            personnage="Ninja",
            x=200,
            y=100,
        )
        while not (await eve.attendre("snapshot"))["payload"]["soldats"]:
            pass

        await ana.envoyer("abandonner", partie_id)
        fin = await eve.attendre("partie_finished")
        assert fin["payload"]["vainqueur"] == "B"
        salon = (await eve.attendre("salon"))["payload"]["salon"]
        assert salon["statut"] == "attente"

        await bob.attendre("partie_finished")
        seconde = await _lancer(ana, bob)
        assert (await eve.attendre("debut_partie"))["partie_id"] == seconde
    finally:
        await _arreter(serveur, tache)


async def test_on_arrive_en_cours_de_partie_sans_pouvoir_y_toucher():
    serveur, tache = await _demarrer()
    try:
        ana, bob, salon_id = await _salon_de_duel(serveur)
        partie_id = await _lancer(ana, bob)
        eve = await _client(serveur, "Eve")
        await eve.envoyer("lister_salons")
        assert (await eve.attendre("salons"))["payload"]["salons"] == []
        await eve.envoyer("lister_salons", avec_regardables=True)
        liste = (await eve.attendre("salons"))["payload"]["salons"]
        assert [s["salon_id"] for s in liste] == [salon_id]

        await eve.envoyer("regarder_salon", salon_id=salon_id)
        assert (await eve.attendre("debut_partie"))["partie_id"] == partie_id
        await eve.attendre("snapshot")
        for type_, payload in (
            ("abandonner", {}),
            ("reaction", {"reaction": REACTIONS[0]}),
        ):
            await eve.envoyer(type_, partie_id, **payload)
            refus = (await eve.attendre("refus"))["payload"]
            assert refus["code"] == "partie_non_demarree"
        await eve.envoyer("pret")
        assert (await eve.attendre("refus"))["payload"]["code"] == "pas_dans_un_salon"

        await eve.envoyer("quitter_salon")
        assert (await eve.attendre("salon"))["payload"]["salon"]["spectateurs"] == 0
        await eve.envoyer("lister_salons")  # libre : le serveur répond toujours
        await eve.attendre("salons")
    finally:
        await _arreter(serveur, tache)


async def test_la_reprise_rend_le_spectacle():
    serveur, tache = await _demarrer()
    try:
        ana, bob, salon_id = await _salon_de_duel(serveur)
        partie_id = await _lancer(ana, bob)
        eve = await _client(serveur, "Eve")
        await eve.envoyer("regarder_salon", salon_id=salon_id)
        await eve.attendre("snapshot")
        await eve.ws.close()

        retour = await _client(serveur, "Eve", eve.jeton)
        assert (await retour.attendre("debut_partie"))["partie_id"] == partie_id
        await retour.attendre("snapshot")
    finally:
        await _arreter(serveur, tache)


async def test_refus_et_fermeture_du_salon():
    serveur, tache = await _demarrer(spectateurs_max=1)
    try:
        ana, bob, salon_id = await _salon_de_duel(serveur)
        eve = await _client(serveur, "Eve")
        await eve.envoyer("regarder_salon", salon_id=salon_id)
        await eve.attendre("salon")
        zoe = await _client(serveur, "Zoe")
        await zoe.envoyer("regarder_salon", salon_id=salon_id)
        refus = (await zoe.attendre("refus"))["payload"]
        assert refus["code"] == "spectateurs_complet"
        await zoe.envoyer("creer_salon", mode="solo")
        solo = (await zoe.attendre("salon"))["payload"]["salon"]["salon_id"]
        await eve.envoyer("quitter_salon")
        await eve.attendre("salon")
        await eve.envoyer("regarder_salon", salon_id=solo)
        assert (await eve.attendre("refus"))["payload"]["code"] == "salon_solo_prive"

        await eve.envoyer("regarder_salon", salon_id=salon_id)
        await eve.attendre("salon")
        await ana.envoyer("quitter_salon")
        await bob.envoyer("quitter_salon")
        while (await eve.attendre("salon"))["payload"]["salon"]["statut"] != "ferme":
            pass
        await eve.envoyer("creer_salon", mode="duel")  # libéré par la fermeture
        await eve.attendre("salon")
    finally:
        await _arreter(serveur, tache)

"""Vérification des tickets, d'abord contre les exemples du contrat."""

import json
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from tests.support.tickets import ecrire_cle_publique, ticket, verificateur

from aiematour.server.reseau.tickets import (
    TicketRefuse,
    VerificateurTickets,
    charger_cles,
)

EXEMPLES = Path(__file__).parents[3] / "contracts" / "joueurs" / "exemples"
CONTRAT = json.loads((EXEMPLES / "tickets.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("cas", CONTRAT["cas"], ids=lambda cas: cas["nom"])
def test_les_exemples_du_contrat(cas):
    cle = load_pem_public_key((EXEMPLES / "cle_publique.pem").read_bytes())
    controle = VerificateurTickets(
        CONTRAT["instance"],
        {CONTRAT["kid"]: cle},
        horloge=lambda: cas["horloge"],
        demarre_a=0,
    )
    if cas["erreur"] is None:
        controle.verifier(cas["ticket"])
    else:
        with pytest.raises(TicketRefuse, match=cas["erreur"]):
            controle.verifier(cas["ticket"])


def test_un_ticket_consomme_est_refuse_mais_pas_un_ticket_seulement_verifie():
    controle = verificateur()
    jeton = ticket("Alice")
    controle.verifier(jeton)
    controle.consommer(controle.verifier(jeton))
    with pytest.raises(TicketRefuse, match="ticket_deja_utilise"):
        controle.verifier(jeton)


def test_un_ticket_emis_avant_le_demarrage_est_refuse():
    ancien = ticket("Alice", iat=1000, exp=1120)
    controle = verificateur(horloge=lambda: 1050, demarre_a=1010)
    with pytest.raises(TicketRefuse, match="ticket_expire"):
        controle.verifier(ancien)


@pytest.mark.parametrize(
    "jeton",
    [
        "n-importe-quoi",
        jwt.encode({"a": 1}, "cle-partagee-" * 4, "HS256", headers={"kid": "test"}),
        jwt.encode({"a": 1}, Ed25519PrivateKey.generate(), "EdDSA"),
        ticket("Alice", role="admin"),
        ticket("Alice", iat="hier"),
        ticket("Alice", type="invite"),
    ],
)
def test_un_ticket_mal_forme_est_invalide(jeton):
    with pytest.raises(TicketRefuse, match="ticket_invalide"):
        verificateur().verifier(jeton)


def test_les_cles_sont_lues_dans_le_dossier(tmp_path):
    assert charger_cles(tmp_path) == {}
    ecrire_cle_publique(tmp_path)
    assert list(charger_cles(tmp_path)) == ["test"]

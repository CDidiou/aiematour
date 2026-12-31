"""File d'attente des résultats et contenu déposé à la fin d'un duel."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from aiematour.server.config_server import ConfigurationResultats
from aiematour.server.game_manager import GestionnaireParties
from aiematour.server.reseau.parties import DiffusionParties, PartieReseau
from aiematour.server.resultats import (
    EnvoiResultats,
    charger_cle,
    generer_cle,
    url_acceptable,
)

SCHEMA = json.loads(
    (Path(__file__).parents[3] / "contracts/joueurs/resultat.schema.json").read_text(
        "utf-8"
    )
)
CLE = Ed25519PrivateKey.generate()
A, B = "a" * 32, "b" * 32


def _envoi(dossier, reponses, recus=None):
    def poster(url, jeton):
        if recus is not None:
            recus.append((url, jeton))
        return reponses.pop(0)

    return EnvoiResultats(
        instance_id="maison",
        cle=CLE,
        url_joueurs="http://127.0.0.1:8780/",
        dossier=dossier,
        poster=poster,
    )


def _deposer(envoi, n=1):
    envoi.deposer(
        partie_id=f"{n:032x}",
        termine_a=1_800_000_000,
        duree_ticks=10,
        fin="tours_detruites",
        joueurs=(A, B),
        vainqueur=A,
        interrompu=None,
    )


def test_le_resultat_est_ecrit_signe_et_conforme(tmp_path):
    _deposer(_envoi(tmp_path, []))
    jeton = (tmp_path / f"{1:032x}.jwt").read_text()
    assert jwt.get_unverified_header(jeton)["kid"] == "maison"
    contenu = jwt.decode(
        jeton, CLE.public_key(), algorithms=["EdDSA"], audience="aiematour-joueurs"
    )
    assert set(contenu) == set(SCHEMA["required"]) == set(SCHEMA["properties"])
    assert contenu["fin"] in SCHEMA["properties"]["fin"]["enum"]


@pytest.mark.parametrize(
    "reponse",
    [(0, ""), (500, ""), (401, "signature_invalide"), (429, ""), (400, ""), (404, "")],
)
def test_le_resultat_reste_tant_qu_il_n_est_pas_regle(tmp_path, reponse):
    envoi = _envoi(tmp_path, [reponse])
    _deposer(envoi)
    assert asyncio.run(envoi.vider()) is False
    assert len(envoi.en_attente()) == 1


def test_apres_un_redemarrage_la_file_est_reprise(tmp_path):
    _deposer(_envoi(tmp_path, []))
    recus = []
    relance = _envoi(tmp_path, [(200, "")], recus)
    assert asyncio.run(relance.vider()) is True
    assert relance.en_attente() == []
    assert recus[0][0] == "http://127.0.0.1:8780/v1/resultats"


@pytest.mark.parametrize(
    "reponse", [(400, "requete_invalide"), (422, "resultat_refuse")]
)
def test_un_refus_definitif_est_mis_de_cote(tmp_path, reponse):
    envoi = _envoi(tmp_path, [reponse, (200, "")])
    _deposer(envoi, 1)
    _deposer(envoi, 2)
    assert asyncio.run(envoi.vider()) is True
    assert envoi.en_attente() == []
    assert len(list((tmp_path / "refuses").iterdir())) == 1


def test_cle_de_l_instance(tmp_path):
    privee, publique = tmp_path / "s/instance.pem", tmp_path / "p/maison.pem"
    generer_cle(privee, publique)
    assert charger_cle(privee) is not None
    assert b"PUBLIC KEY" in publique.read_bytes()
    with pytest.raises(FileExistsError):
        generer_cle(privee, publique)


@pytest.mark.parametrize(
    ("url", "attendu"),
    [
        ("https://joueurs.example.org", True),
        ("http://192.168.1.20:8780", True),
        ("http://127.0.0.1:8780", True),
        ("http://yoga:8780", True),
        ("http://joueurs.example.org", False),
        ("http://8.8.8.8", False),
        ("ftp://yoga", False),
        ("192.168.1.20:8780", False),
    ],
)
def test_adresse_du_serveur_de_joueurs(url, attendu):
    assert url_acceptable(url) is attendu
    if attendu:
        ConfigurationResultats(players_url=url)
    else:
        with pytest.raises(ValueError):
            ConfigurationResultats(players_url=url)


# --- Ce qu'une fin de partie dépose ----------------------------------------


@pytest.mark.parametrize(
    ("issue", "attendu"),
    [
        ("abandon", ("abandon", B, None)),
        ("coupure", ("interruption", None, A)),
        ("invite", None),
        ("meme_compte", None),
        ("solo", None),
    ],
)
def test_resultat_depose_a_la_fin(issue, attendu):
    parties = GestionnaireParties(delai_reconnexion_secondes=0.0)
    comptes = {"j1": A, "j2": B}
    if issue == "invite":
        del comptes["j2"]
    if issue == "meme_compte":
        comptes["j2"] = A
    if issue == "solo":
        session = parties.creer("normal", joueur_id="j1")
    else:
        session = parties.creer_duel("j1", "j2")
    if issue == "coupure":
        parties.marquer_connecte(session.partie_id, session.owner_token, False)
        parties.avancer(session.partie_id)
    else:
        parties.abandonner(session.partie_id, session.owner_token)

    depots = []
    diffusion = DiffusionParties(
        parties=parties,
        salons=None,
        registre=None,
        diffuseur=None,
        lancer_en_fond=None,
        resultats=SimpleNamespace(deposer=lambda **r: depots.append(r)),
    )
    reseau = PartieReseau(session.partie_id, "s", list(comptes), {}, comptes=comptes)
    diffusion._deposer_resultat(reseau, session)

    obtenu = [(d["fin"], d["vainqueur"], d["interrompu"]) for d in depots]
    assert obtenu == ([] if attendu is None else [attendu])

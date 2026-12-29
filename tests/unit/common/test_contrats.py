"""Le dossier ``contracts/`` publie le contrat pour les clients non-Python.

Ces tests garantissent qu'il ne ment pas : exemples valides, cas invalides
rejetés, schémas et constantes identiques au code.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest

from aiematour.common import contrats
from aiematour.common.decouverte import AnnonceServeur, DemandeDecouverte
from aiematour.common.messages import (
    CODES_REFUS,
    MESSAGES_CLIENT,
    MESSAGES_SERVEUR,
    VERSION_CONTRAT,
    MessageInvalide,
    valider_message,
)
from aiematour.common.protocol import TAILLE_MAX_MESSAGE, encoder_message
from aiematour.server.config_server import ConfigServeur
from aiematour.server.websocket_server import CODE_CONNEXION_REMPLACEE

RACINE = Path(__file__).resolve().parents[3] / "contracts"


def _charger(dossier: Path) -> list[tuple[str, dict[str, Any]]]:
    return [
        (f.stem, json.loads(f.read_text(encoding="utf-8")))
        for f in sorted(dossier.glob("*.json"))
    ]


EXEMPLES_CLIENT = _charger(RACINE / "examples" / "client")
EXEMPLES_SERVEUR = _charger(RACINE / "examples" / "serveur")
EXEMPLES_INVALIDES = _charger(RACINE / "examples" / "invalides")


@pytest.mark.parametrize(("nom", "message"), EXEMPLES_CLIENT)
def test_exemple_client_est_valide(nom: str, message: dict[str, Any]) -> None:
    valider_message(message, direction="client")


@pytest.mark.parametrize(("nom", "message"), EXEMPLES_SERVEUR)
def test_exemple_serveur_est_valide(nom: str, message: dict[str, Any]) -> None:
    valider_message(message, direction="serveur")


@pytest.mark.parametrize(("nom", "message"), EXEMPLES_INVALIDES)
def test_exemple_invalide_est_rejete(nom: str, message: dict[str, Any]) -> None:
    with pytest.raises(MessageInvalide):
        valider_message(message, direction="client")


@pytest.mark.parametrize(
    ("direction", "exemples", "modeles"),
    [
        ("client", EXEMPLES_CLIENT, MESSAGES_CLIENT),
        ("serveur", EXEMPLES_SERVEUR, MESSAGES_SERVEUR),
    ],
)
def test_chaque_type_de_message_a_un_exemple(
    direction: str,
    exemples: list[tuple[str, dict[str, Any]]],
    modeles: dict[str, Any],
) -> None:
    types_exemples = {message["type"] for _, message in exemples}
    assert types_exemples == set(modeles), direction


@pytest.mark.parametrize(
    "message",
    [m for _, m in EXEMPLES_CLIENT + EXEMPLES_SERVEUR],
    ids=[n for n, _ in EXEMPLES_CLIENT + EXEMPLES_SERVEUR],
)
def test_exemples_respectent_la_taille_maximale(message: dict[str, Any]) -> None:
    direction = "serveur" if "seq" in message else "client"
    texte = encoder_message(message, direction=direction)
    assert len(texte.encode("utf-8")) <= TAILLE_MAX_MESSAGE


def test_les_fichiers_publies_sont_a_jour() -> None:
    assert contrats.ecarts(RACINE) == [], (
        "contracts/ diffère du code : python -m aiematour.common.contrats"
    )


def test_ecarts_detecte_un_fichier_modifie_ou_absent(tmp_path: Path) -> None:
    contrats.ecrire(tmp_path)
    assert contrats.ecarts(tmp_path) == []
    (tmp_path / "constantes.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "catalogue.json").unlink()
    assert contrats.ecarts(tmp_path) == ["catalogue.json", "constantes.json"]


def test_la_comparaison_ignore_les_fins_de_ligne(tmp_path: Path) -> None:
    contrats.ecrire(tmp_path)
    fichier = tmp_path / "constantes.json"
    fichier.write_bytes(fichier.read_bytes().replace(b"\n", b"\r\n"))
    assert contrats.ecarts(tmp_path) == []


def test_un_schema_par_message() -> None:
    chemins = set(contrats.schemas())
    attendus = {f"schemas/client/{t}.json" for t in MESSAGES_CLIENT} | {
        f"schemas/serveur/{t}.json" for t in MESSAGES_SERVEUR
    }
    attendus |= {f"schemas/decouverte/{t}.json" for t in ("annonce", "recherche")}
    assert chemins == attendus


def test_les_exemples_de_decouverte_sont_valides() -> None:
    dossier = RACINE / "examples" / "decouverte"
    DemandeDecouverte.model_validate_json((dossier / "recherche.json").read_bytes())
    AnnonceServeur.model_validate_json((dossier / "annonce.json").read_bytes())


def test_constantes_coherentes_avec_la_configuration_du_serveur() -> None:
    config = ConfigServeur()
    protocole = contrats.constantes()["protocole"]
    assert protocole["port_par_defaut"] == config.network.port
    assert protocole["delai_reprise_s"] == config.features.reconnect_delay_s
    assert protocole["taille_max_message_octets"] == TAILLE_MAX_MESSAGE


def test_le_code_de_connexion_remplacee_est_publie() -> None:
    codes = contrats.constantes()["protocole"]["codes_fermeture"]
    assert str(CODE_CONNEXION_REMPLACEE) in codes


def test_constantes_du_terrain_et_des_camps() -> None:
    constantes = contrats.constantes()
    terrain = constantes["terrain"]
    assert (terrain["largeur"], terrain["hauteur"]) == (432, 576)
    assert terrain["milieu_y"] == 288
    assert constantes["simulation"]["frequence_hz"] == 20
    assert constantes["camps"]["A"]["zone_de_pose_y"] == [288, 576]
    assert constantes["camps"]["B"]["zone_de_pose_y"] == [0, 288]
    assert len(constantes["camps"]["A"]["tours"]) == 3
    assert constantes["reactions"]["emojis"] == ["😂", "😡"]


def test_catalogue_publie_les_six_personnages() -> None:
    noms = [p["nom"] for p in contrats.catalogue()]
    assert noms == ["Golem", "Ninja", "Archer", "Dragon", "Pirate", "Mage"]


def test_la_version_du_protocole_des_exemples_est_celle_du_code() -> None:
    constantes = contrats.constantes()
    for _, message in EXEMPLES_CLIENT + EXEMPLES_SERVEUR:
        assert message["version_protocole"] == constantes["protocole"]["version"]


def test_la_riviere_est_publiee_au_milieu_du_terrain() -> None:
    terrain = contrats.constantes()["terrain"]
    riviere = terrain["riviere"]
    milieu = terrain["milieu_y"]
    assert riviere["y_min"] < milieu < riviere["y_max"]
    assert riviere["y_max"] - milieu == milieu - riviere["y_min"]
    assert (riviere["x_min"], riviere["x_max"]) == (0, terrain["largeur"])


def test_aucune_tour_n_est_dans_la_riviere() -> None:
    constantes = contrats.constantes()
    riviere = constantes["terrain"]["riviere"]
    for camp in constantes["camps"].values():
        for _, y in camp["tours"]:
            assert not riviere["y_min"] <= y <= riviere["y_max"]


def test_ressources_couvrent_personnages_et_reactions() -> None:
    from aiematour.common.reactions import REACTIONS

    ressources = contrats.ressources()
    noms = [p["nom"] for p in contrats.catalogue()]
    assert list(ressources["personnages"]) == noms
    assert tuple(ressources["reactions"]) == REACTIONS
    identifiants = [
        *ressources["personnages"].values(),
        *ressources["reactions"].values(),
        ressources["tour"],
    ]
    assert len(set(identifiants)) == len(identifiants)


def test_ressources_ne_contiennent_aucun_chemin_de_fichier() -> None:
    texte = json.dumps(contrats.ressources())
    assert "/" not in texte and ".png" not in texte


def test_les_deux_fichiers_statiques_portent_la_meme_version_de_contrat() -> None:
    assert (
        contrats.constantes()["version_contrat"]
        == contrats.ressources()["version_contrat"]
    )


# -- Codes de refus et version du contrat ----------------------------------------

SERVEUR = Path(__file__).resolve().parents[3] / "src" / "aiematour" / "server"


def _codes_emis_par_le_serveur() -> set[str]:
    """Codes littéraux passés à ``refuser(demande, code, ...)`` ou levés par un salon."""
    codes: set[str] = set()
    for fichier in SERVEUR.rglob("*.py"):
        for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            if not isinstance(noeud, ast.Call):
                continue
            nom = getattr(noeud.func, "attr", getattr(noeud.func, "id", ""))
            if nom == "refuser" and len(noeud.args) >= 2:
                argument = noeud.args[1]
            elif nom == "SalonErreur" and noeud.args:
                argument = noeud.args[0]
            else:
                continue
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                codes.add(argument.value)
    return codes


def test_le_serveur_n_emet_que_des_codes_de_refus_publies() -> None:
    assert _codes_emis_par_le_serveur() <= set(CODES_REFUS)


def test_chaque_code_de_refus_publie_est_emis_par_le_serveur() -> None:
    assert set(CODES_REFUS) <= _codes_emis_par_le_serveur()


def _refus(code: str) -> dict[str, Any]:
    return {
        "version_protocole": "1.0",
        "type": "refus",
        "seq": 1,
        "payload": {"code": code, "message": "x"},
    }


@pytest.mark.parametrize("code", CODES_REFUS)
def test_chaque_code_de_refus_est_accepte(code: str) -> None:
    valider_message(_refus(code), direction="serveur")


def test_un_code_de_refus_inconnu_est_rejete() -> None:
    with pytest.raises(MessageInvalide):
        valider_message(_refus("energie_insuffisante"), direction="serveur")


def test_le_schema_de_refus_liste_les_codes() -> None:
    schema = contrats.schemas()["schemas/serveur/refus.json"]
    assert schema["$defs"]["RefusPayload"]["properties"]["code"]["enum"] == list(
        CODES_REFUS
    )


def _welcome(**payload: Any) -> dict[str, Any]:
    return {
        "version_protocole": "1.0",
        "type": "welcome",
        "seq": 1,
        "payload": {"version_serveur": "1", "version_acceptee": True, **payload},
    }


def test_welcome_annonce_la_version_du_contrat() -> None:
    valider_message(_welcome(version_contrat=VERSION_CONTRAT), direction="serveur")
    exemple = dict(EXEMPLES_SERVEUR)["welcome"]
    assert exemple["payload"]["version_contrat"] == VERSION_CONTRAT


def test_la_version_du_contrat_reste_facultative_dans_welcome() -> None:
    valider_message(_welcome(), direction="serveur")


@pytest.mark.parametrize("valeur", [0, -1, "1", 1.5])
def test_version_du_contrat_invalide_dans_welcome(valeur: Any) -> None:
    with pytest.raises(MessageInvalide):
        valider_message(_welcome(version_contrat=valeur), direction="serveur")


def test_la_version_du_contrat_des_fichiers_statiques_est_celle_du_code() -> None:
    assert contrats.constantes()["version_contrat"] == VERSION_CONTRAT
    assert contrats.ressources()["version_contrat"] == VERSION_CONTRAT

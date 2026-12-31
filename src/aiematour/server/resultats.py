"""Résultats de duel : contenu signé, file d'attente sur disque et envoi.

Le format est décrit par ``contracts/joueurs/resultat.schema.json``. Un résultat
est écrit sur disque avant tout envoi et n'en est retiré qu'après la réponse du
serveur de joueurs : ni son arrêt ni celui de ce serveur ne le perdent.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

logger = logging.getLogger(__name__)

AUDIENCE = "aiematour-joueurs"
# Réponses qui règlent le sort d'un résultat ; toute autre se réessaie.
REFUS_DEFINITIFS = {(400, "requete_invalide"), (422, "resultat_refuse")}
DELAI_HTTP_S = 10.0
ATTENTE_MIN_S, ATTENTE_MAX_S = 5.0, 300.0


def url_acceptable(url: str) -> bool:
    """``https://`` partout ; ``http://`` vers le réseau local seulement."""
    morceaux = urlsplit(url)
    hote = morceaux.hostname
    if not hote or morceaux.query or morceaux.fragment or morceaux.username:
        return False
    if morceaux.scheme == "https":
        return True
    if morceaux.scheme != "http":
        return False
    try:
        adresse = ipaddress.ip_address(hote)
    except ValueError:
        return hote.endswith(".local") or ("." not in hote and not hote.isdigit())
    return adresse.is_private or adresse.is_loopback


def generer_cle(privee: Path, publique: Path) -> None:
    """Crée la paire de clés de l'instance ; n'écrase jamais une clé privée."""
    cle = Ed25519PrivateKey.generate()
    privee.parent.mkdir(parents=True, exist_ok=True)
    publique.parent.mkdir(parents=True, exist_ok=True)
    descripteur = os.open(privee, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descripteur, "wb") as fichier:
        fichier.write(
            cle.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    publique.write_bytes(
        cle.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )


def charger_cle(chemin: Path) -> Ed25519PrivateKey:
    cle = serialization.load_pem_private_key(chemin.read_bytes(), password=None)
    if not isinstance(cle, Ed25519PrivateKey):
        raise ValueError(f"{chemin} n'est pas une clé privée Ed25519.")  # noqa: TRY004
    return cle


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def poster(url: str, jeton: str) -> tuple[int, str]:
    """(statut, code d'erreur) ; statut 0 si le serveur est injoignable."""
    demande = urllib.request.Request(
        url,
        data=json.dumps({"resultat": jeton}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    ouvreur = urllib.request.build_opener(_SansRedirection)
    try:
        with ouvreur.open(demande, timeout=DELAI_HTTP_S) as reponse:
            corps = json.load(reponse)
            # Un 200 venu d'autre chose que le serveur de joueurs ne vaut rien.
            attendu = isinstance(corps, dict) and corps.get("etat") in (
                "enregistre",
                "deja_enregistre",
            )
            return (reponse.status, "") if attendu else (0, "")
    except urllib.error.HTTPError as erreur:
        try:
            corps = json.load(erreur)
        except (ValueError, OSError):
            corps = None
        code = corps.get("code") if isinstance(corps, dict) else None
        return erreur.code, code if isinstance(code, str) else ""
    except (OSError, ValueError):
        return 0, ""


class EnvoiResultats:
    """File d'attente (un fichier par partie) et son envoi en arrière-plan."""

    def __init__(
        self,
        *,
        instance_id: str,
        cle: Ed25519PrivateKey,
        url_joueurs: str,
        dossier: Path,
        poster: Callable[[str, str], tuple[int, str]] = poster,
    ) -> None:
        self.instance_id = instance_id
        self._cle = cle
        self.url = url_joueurs.rstrip("/") + "/v1/resultats"
        self.dossier = dossier
        self._poster = poster
        self._nouveau: asyncio.Event | None = None
        dossier.mkdir(parents=True, exist_ok=True)

    def en_attente(self) -> list[Path]:
        """Les plus anciens d'abord."""
        return sorted(
            self.dossier.glob("*.jwt"), key=lambda f: (f.stat().st_mtime, f.name)
        )

    def deposer(
        self,
        *,
        partie_id: str,
        termine_a: int,
        duree_ticks: int,
        fin: str,
        joueurs: tuple[str, str],
        vainqueur: str | None,
        interrompu: str | None,
    ) -> None:
        """Signe le résultat et l'écrit sur disque ; l'envoi suit."""
        jeton = jwt.encode(
            {
                "iss": self.instance_id,
                "aud": AUDIENCE,
                "partie_id": partie_id,
                "termine_a": termine_a,
                "duree_ticks": duree_ticks,
                "fin": fin,
                "joueurs": list(joueurs),
                "vainqueur": vainqueur,
                "interrompu": interrompu,
            },
            self._cle,
            algorithm="EdDSA",
            headers={"kid": self.instance_id},
        )
        cible = self.dossier / f"{partie_id}.jwt"
        provisoire = cible.with_suffix(".tmp")
        with provisoire.open("w", encoding="ascii") as fichier:
            fichier.write(jeton)
            fichier.flush()
            os.fsync(fichier.fileno())
        os.replace(provisoire, cible)
        if self._nouveau is not None:
            self._nouveau.set()

    async def vider(self) -> bool:
        """Un passage sur la file ; ``False`` s'il faut réessayer plus tard."""
        for fichier in self.en_attente():
            try:
                jeton = fichier.read_text(encoding="ascii")
            except (OSError, UnicodeDecodeError):
                logger.exception("Résultat illisible : %s", fichier)
                self._ecarter(fichier)
                continue
            statut, code = await asyncio.to_thread(self._poster, self.url, jeton)
            if statut == 200:
                fichier.unlink(missing_ok=True)
                logger.info("Résultat de la partie %s transmis", fichier.stem)
            elif (statut, code) in REFUS_DEFINITIFS:
                logger.error(
                    "Résultat de la partie %s refusé (%s) : mis de côté",
                    fichier.stem,
                    code,
                )
                self._ecarter(fichier)
            else:
                motif = f"{statut} {code}".strip() if statut else "injoignable"
                logger.warning(
                    "Serveur de joueurs : %s ; %d résultat(s) en attente",
                    motif,
                    len(self.en_attente()),
                )
                return False
        return True

    def _ecarter(self, fichier: Path) -> None:
        refuses = self.dossier / "refuses"
        refuses.mkdir(exist_ok=True)
        os.replace(fichier, refuses / fichier.name)

    async def envoyer_sans_fin(self) -> None:
        """Envoie dès le démarrage, puis à chaque dépôt ; espace les échecs."""
        self._nouveau = asyncio.Event()
        attente = ATTENTE_MIN_S
        while True:
            self._nouveau.clear()
            try:
                vide = await self.vider()
            except Exception:
                logger.exception("Échec de l'envoi des résultats")
                vide = False
            attente_max = None if vide else attente
            attente = ATTENTE_MIN_S if vide else min(attente * 2, ATTENTE_MAX_S)
            with suppress(TimeoutError):
                await asyncio.wait_for(self._nouveau.wait(), attente_max)

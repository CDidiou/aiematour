"""Chargement et validation de la configuration du serveur LAN."""

from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from aiematour.server.resultats import url_acceptable


class ModeleConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfigurationReseau(ModeleConfiguration):
    address: str = "0.0.0.0"
    # 0 : le système choisit un port libre (le serveur annonce alors le port réel).
    port: int = Field(default=8765, ge=0, le=65535)


class ConfigurationIdentite(ModeleConfiguration):
    name: str = Field(default="AieMaTour", min_length=1, max_length=64)
    # Identifiant de l'instance dans l'annuaire du serveur de joueurs.
    instance_id: str = Field(default="maison", pattern=r"^[a-z0-9-]{3,32}$")


class ConfigurationFonctionnalites(ModeleConfiguration):
    min_client_protocol_version: int = Field(default=1, ge=1)
    max_sessions: int = Field(default=4, ge=1)
    max_messages_per_second: int = Field(default=20, ge=1)
    max_connections: int = Field(default=32, ge=1)
    max_spectators: int = Field(default=8, ge=0)  # par salon ; 0 : aucun
    reconnect_delay_s: int = Field(default=60, ge=0)
    cheat_mode: bool = False
    # Arrêt automatique après N minutes sans aucune connexion (y compris si
    # personne ne s'est jamais connecté). Absent : le serveur ne s'arrête pas seul.
    idle_shutdown_min: int | None = Field(default=None, ge=1)
    # Durée de vie maximale du serveur, en minutes. Absent : aucune limite.
    max_lifetime_min: int | None = Field(default=None, ge=1)


class ConfigurationResultats(ModeleConfiguration):
    """Transmission des résultats de duel au serveur de joueurs."""

    players_url: str
    private_key: str = Field(default="secrets/instance.pem", min_length=1)
    # Relatif au dossier de lancement : résultats en attente d'envoi.
    outbox_dir: str = Field(default="donnees/resultats", min_length=1)

    @field_validator("players_url")
    @classmethod
    def adresse_sure(cls, url: str) -> str:
        if not url_acceptable(url):
            raise ValueError("https:// attendu (http:// sur le réseau local seulement)")
        return url


class ConfigurationJournal(ModeleConfiguration):
    enabled: bool = True
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    format: Literal["simple", "standard", "detailed"] = "standard"
    output: Literal["console", "file"] = "console"
    # Utilisé si output vaut "file" ; relatif au dossier de lancement.
    file: str = Field(default="logs/aiematour.log", min_length=1)


class ConfigurationSecurite(ModeleConfiguration):
    # Sans code, seul le réseau local peut jouer.
    access_code: str | None = Field(default=None, min_length=8, max_length=128)
    lan_without_code: bool = True
    # Règles des invités ; les comptes ne sont concernés par aucune des deux.
    accept_guests: bool = True
    guest_connections_per_ip: int = Field(default=4, ge=1)
    # Clés publiques du serveur de joueurs (<kid>.pem) ; relatif au dossier de lancement.
    player_keys_dir: str = Field(default="config/cles", min_length=1)


class ConfigServeur(ModeleConfiguration):
    network: ConfigurationReseau = Field(default_factory=ConfigurationReseau)
    identity: ConfigurationIdentite = Field(default_factory=ConfigurationIdentite)
    features: ConfigurationFonctionnalites = Field(
        default_factory=ConfigurationFonctionnalites
    )
    logging: ConfigurationJournal = Field(default_factory=ConfigurationJournal)
    security: ConfigurationSecurite = Field(default_factory=ConfigurationSecurite)
    # Absente : les résultats des duels ne sont pas transmis.
    results: ConfigurationResultats | None = None

    @model_validator(mode="after")
    def valider_configuration(self) -> Self:
        if not self.network.address.strip():
            raise ValueError("network.address ne peut pas être vide.")
        return self


def charger_config_serveur(path: Path) -> ConfigServeur:
    """Charge un YAML au format network / identity / features / logging."""
    if not path.is_file():
        raise FileNotFoundError(f"Configuration serveur introuvable : {path}")
    with path.open("r", encoding="utf-8") as fichier:
        donnees = yaml.safe_load(fichier)
    if not isinstance(donnees, dict):
        raise TypeError("La racine du fichier YAML doit être un objet.")
    securite = donnees.get("security")
    if isinstance(securite, dict) and "access_code" in securite:
        raise ValueError(
            "security.access_code n'est plus lu dans le YAML : retirez-le et "
            "définissez AIEMATOUR_ACCESS_CODE dans un fichier .env du dossier de "
            "lancement, ou dans l'environnement."
        )
    return ConfigServeur.model_validate(donnees)

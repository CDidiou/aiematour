"""Point d'entrée du serveur : ``aiematour-serveur`` ou ``python -m aiematour.server``."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
from collections.abc import Callable, Sequence
from pathlib import Path

from dotenv import load_dotenv

from aiematour.server.config_server import (
    ConfigServeur,
    ConfigurationFonctionnalites,
    ConfigurationJournal,
    ConfigurationReseau,
    ConfigurationResultats,
    charger_config_serveur,
)
from aiematour.server.logging_setup import configurer_journal
from aiematour.server.protection import ControleAcces
from aiematour.server.reseau.tickets import VerificateurTickets, charger_cles
from aiematour.server.resultats import EnvoiResultats, charger_cle, generer_cle
from aiematour.server.websocket_server import ServeurWebSocket

logger = logging.getLogger(__name__)
CONFIG_PAR_DEFAUT = Path("config/serveur.yaml")
CODE_SORTIE_CONFIGURATION = 2


def lire_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="aiematour-serveur")
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PAR_DEFAUT,
        help="fichier de configuration du serveur (YAML)",
    )
    parser.add_argument(
        "--host", default=None, help="adresse d'écoute (remplace network.address)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="port d'écoute (remplace network.port) ; 0 : port libre choisi par le système",
    )
    parser.add_argument(
        "--inactivite-min",
        type=int,
        default=None,
        help="arrêt après N minutes sans connexion (remplace features.idle_shutdown_min)",
    )
    parser.add_argument(
        "--duree-max-min",
        type=int,
        default=None,
        help="durée de vie maximale en minutes (remplace features.max_lifetime_min)",
    )
    parser.add_argument(
        "--generer-cle",
        action="store_true",
        help="créer la clé qui signe les résultats de duel, puis quitter",
    )
    return parser.parse_args(argv)


def _config_effective(
    config_path: Path,
    host: str | None,
    port: int | None,
    *,
    inactivite_min: int | None = None,
    duree_max_min: int | None = None,
) -> ConfigServeur:
    """Charge la configuration puis applique les surcharges de la ligne de commande.

    Le fichier par défaut peut manquer (exécutable installé sans fichier de
    configuration) : les valeurs par défaut s'appliquent alors, avec un avertissement.
    Un fichier demandé explicitement et absent reste une erreur.
    """
    # Les variables déjà définies dans l'environnement (service, conteneur,
    # etc.) restent prioritaires sur celles du fichier .env.
    # Le fichier est celui du dossier de lancement : sans chemin, python-dotenv
    # le chercherait à partir du dossier de ce module.
    load_dotenv(Path.cwd() / ".env", override=False)
    code_acces = os.environ.get("AIEMATOUR_ACCESS_CODE")
    if config_path == CONFIG_PAR_DEFAUT and not config_path.is_file():
        logger.warning("%s introuvable : valeurs par défaut.", config_path)
        config = ConfigServeur()
    else:
        config = charger_config_serveur(config_path)
    surcharges: dict[str, str | int] = {}
    if host is not None:
        surcharges["address"] = host
    if port is not None:
        surcharges["port"] = port
    limites: dict[str, int] = {}
    if inactivite_min is not None:
        limites["idle_shutdown_min"] = inactivite_min
    if duree_max_min is not None:
        limites["max_lifetime_min"] = duree_max_min
    securite = {
        **config.security.model_dump(),
        "access_code": code_acces,
    }
    dossier_cles = os.environ.get("AIEMATOUR_PLAYER_KEYS_DIR")
    if dossier_cles:
        securite["player_keys_dir"] = dossier_cles
    if not surcharges and not limites and securite == config.security.model_dump():
        return config
    reseau = ConfigurationReseau.model_validate(
        {**config.network.model_dump(), **surcharges}
    )
    fonctionnalites = ConfigurationFonctionnalites.model_validate(
        {**config.features.model_dump(), **limites}
    )
    return ConfigServeur.model_validate(
        {
            **config.model_dump(),
            "network": reseau.model_dump(),
            "features": fonctionnalites.model_dump(),
            "security": securite,
        }
    )


def _verificateur(config: ConfigServeur) -> VerificateurTickets:
    dossier = Path(config.security.player_keys_dir)
    cles = charger_cles(dossier)
    if not cles:
        logger.warning(
            "Aucune clé publique dans %s : aucun joueur ne pourra se connecter.",
            dossier.resolve(),
        )
    return VerificateurTickets(config.identity.instance_id, cles)


def _resultats(config: ConfigServeur) -> EnvoiResultats | None:
    reglages = config.results
    if reglages is None:
        logger.warning(
            "Section « results » absente : les résultats des duels ne sont pas transmis."
        )
        return None
    return EnvoiResultats(
        instance_id=config.identity.instance_id,
        cle=charger_cle(Path(reglages.private_key)),
        url_joueurs=reglages.players_url,
        dossier=Path(reglages.outbox_dir),
    )


def _generer_cle(config: ConfigServeur) -> None:
    defaut = ConfigurationResultats.model_fields["private_key"].default
    privee = Path(config.results.private_key if config.results else defaut)
    publique = Path("cles_publiques") / f"{config.identity.instance_id}.pem"
    try:
        generer_cle(privee, publique)
    except FileExistsError:
        raise ValueError(f"{privee} existe déjà : rien n'a été modifié.") from None
    print(f"Clé privée   : {privee} (à ne jamais partager)")
    print(f"Clé publique : {publique} (à copier sur le serveur de joueurs)")


def _minutes_en_secondes(minutes: int | None) -> float | None:
    return None if minutes is None else minutes * 60.0


async def servir_config(
    config: ConfigServeur, *, pret: Callable[[str, int], None] | None = None
) -> str | None:
    """Démarre le serveur pour cette configuration et attend son arrêt.

    Retourne la raison d'un arrêt automatique (``inactivite``, ``duree_max``),
    ou ``None`` si le serveur a été arrêté autrement.
    """
    serveur = ServeurWebSocket(
        host=config.network.address,
        port=config.network.port,
        triche_autorisee=config.features.cheat_mode,
        delai_reconnexion_s=config.features.reconnect_delay_s,
        nom_serveur=config.identity.name,
        inactivite_max_s=_minutes_en_secondes(config.features.idle_shutdown_min),
        duree_vie_max_s=_minutes_en_secondes(config.features.max_lifetime_min),
        tickets=_verificateur(config),
        acces=ControleAcces(
            config.security.access_code,
            local_sans_code=config.security.lan_without_code,
        ),
        messages_max_par_s=config.features.max_messages_per_second,
        parties_max=config.features.max_sessions,
        connexions_max=config.features.max_connections,
        spectateurs_max=config.features.max_spectators,
        invites_acceptes=config.security.accept_guests,
        connexions_invitees_max=config.security.guest_connections_per_ip,
        resultats=_resultats(config),
    )
    await serveur.demarrer(pret=pret)
    return serveur.raison_arret


async def servir(
    config_path: Path,
    host: str | None = None,
    port: int | None = None,
    *,
    inactivite_min: int | None = None,
    duree_max_min: int | None = None,
) -> str | None:
    """Charge la configuration, démarre le transport WebSocket et attend son arrêt."""
    config = _config_effective(
        config_path,
        host,
        port,
        inactivite_min=inactivite_min,
        duree_max_min=duree_max_min,
    )
    configurer_journal(config.logging)
    return await servir_config(config)


def main(argv: Sequence[str] | None = None) -> int:
    args = lire_arguments(argv)
    # Réglage par défaut jusqu'à la lecture de la configuration.
    configurer_journal(ConfigurationJournal())
    try:
        surcharges = {
            nom: valeur
            for nom, valeur in (
                ("host", args.host),
                ("port", args.port),
                ("inactivite_min", args.inactivite_min),
                ("duree_max_min", args.duree_max_min),
            )
            if valeur is not None
        }
        if args.generer_cle:
            _generer_cle(_config_effective(args.config, None, None))
            return 0
        raison = asyncio.run(servir(args.config, **surcharges))
        if raison is not None:
            logger.info("Serveur arrêté automatiquement : %s", raison)
    except KeyboardInterrupt:
        logger.info("Arrêt demandé.")
    except (FileNotFoundError, ValueError) as erreur:
        logger.error("Configuration serveur invalide : %s", erreur)
        return CODE_SORTIE_CONFIGURATION
    return 0

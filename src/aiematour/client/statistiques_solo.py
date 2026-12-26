"""Statistiques agrégées du solo réseau, conservées sur le poste client.

Le serveur reste sans stockage de statistiques : le client enregistre localement
le résultat reçu dans ``partie_finished`` après la fermeture de l'écran de partie.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from aiematour.config.app_config import get_user_config_dir


@dataclass(frozen=True, slots=True)
class StatistiquesSolo:
    parties: int = 0
    victoires: int = 0
    defaites: int = 0
    egalites: int = 0
    ticks: int = 0


def charger_statistiques(path: str | Path | None = None) -> StatistiquesSolo:
    fichier = (
        Path(path)
        if path is not None
        else get_user_config_dir() / "statistiques_solo.yaml"
    )
    if not fichier.is_file():
        return StatistiquesSolo()
    donnees = yaml.safe_load(fichier.read_text(encoding="utf-8")) or {}
    if not isinstance(donnees, dict):
        raise TypeError("Le fichier de statistiques solo doit contenir un objet YAML.")
    valeurs: dict[str, int] = {}
    for nom in StatistiquesSolo.__dataclass_fields__:
        valeur = donnees.get(nom, 0)
        if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 0:
            raise ValueError(f"Statistique solo invalide : {nom}.")
        valeurs[nom] = valeur
    return StatistiquesSolo(**valeurs)


def enregistrer_resultat(
    resultat: dict[str, Any], path: str | Path | None = None
) -> StatistiquesSolo:
    """Ajoute un résultat serveur valide et écrit les agrégats localement.

    ``A`` désigne le joueur humain du solo, ``B`` l'IA. Un résultat incomplet
    n'est pas comptabilisé.
    """
    vainqueur = resultat.get("vainqueur")
    egalite = resultat.get("egalite") is True
    if vainqueur not in ("A", "B", None) or (vainqueur is None and not egalite):
        raise ValueError("Résultat de partie solo incomplet ou invalide.")
    brut_stats = resultat.get("statistiques") or {}
    nb_ticks = brut_stats.get("ticks", 0) if isinstance(brut_stats, dict) else 0
    if isinstance(nb_ticks, bool) or not isinstance(nb_ticks, int) or nb_ticks < 0:
        nb_ticks = 0

    avant = charger_statistiques(path)
    apres = StatistiquesSolo(
        parties=avant.parties + 1,
        victoires=avant.victoires + int(vainqueur == "A"),
        defaites=avant.defaites + int(vainqueur == "B"),
        egalites=avant.egalites + int(egalite),
        ticks=avant.ticks + nb_ticks,
    )
    fichier = (
        Path(path)
        if path is not None
        else get_user_config_dir() / "statistiques_solo.yaml"
    )
    fichier.parent.mkdir(parents=True, exist_ok=True)
    temporaire = fichier.with_name(fichier.name + ".tmp")
    try:
        temporaire.write_text(
            yaml.safe_dump(asdict(apres), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        temporaire.replace(fichier)
    finally:
        if temporaire.exists():
            temporaire.unlink()
    return apres

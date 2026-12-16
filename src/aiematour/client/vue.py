"""Vue du jeu : tout ce que le rendu lit, rien d'autre.

``VueJeu`` est un état d'affichage immuable, indépendant du moteur, du serveur
et du format de transport. Le rendu (``display.py``) ne lit que cette vue.

Une vue se construit toujours de la même façon, en solo comme en duel : un
snapshot absolu (``EtatPublic``) plus les paramètres statiques de la partie
(``ParametresVue``, issus de ``debut_partie``). Quand le protocole évoluera
(transmission relative, autre transport), seul ce module de conversion change :
le rendu et la vue restent les mêmes.

Aucune dépendance au serveur : ce module n'importe que ``commun``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal

from aiematour.commun.camp import Camp
from aiematour.commun.messages import DebutPartiePayload, EntreeCatalogue, EtatPublic

Issue = Literal["en_cours", "victoire", "defaite", "egalite"]


@dataclass(frozen=True, slots=True)
class TourVue:
    id: int
    camp: Camp
    x: float
    y: float
    pv: float
    pv_max: float
    vivant: bool
    rayon: float


@dataclass(frozen=True, slots=True)
class SoldatVue:
    id: int
    camp: Camp
    nom: str
    x: float
    y: float
    pv: float
    pv_max: float
    rayon: float
    portee: float


@dataclass(frozen=True, slots=True)
class TirVue:
    id: int
    depart: tuple[float, float]
    arrivee: tuple[float, float]
    duree: float
    camp: Camp


@dataclass(frozen=True, slots=True)
class ParametresVue:
    """Données statiques d'une partie, connues dès ``debut_partie``."""

    mon_camp: Camp
    portee_tour: float
    couts: Mapping[str, float]  # coût réel par personnage, pour mon camp
    portees: Mapping[str, float]  # portée de tir par personnage


@dataclass(frozen=True, slots=True)
class VueJeu:
    """État d'affichage d'une partie, du point de vue de ``mon_camp``."""

    mon_camp: Camp
    issue: Issue
    energie: float
    energie_max: float
    portee_tour: float
    couts: Mapping[str, float]
    tours: tuple[TourVue, ...]
    soldats: tuple[SoldatVue, ...]
    tirs: tuple[TirVue, ...]


def _parametres(
    mon_camp: Camp, catalogue: Sequence[EntreeCatalogue], portee_tour: float
) -> ParametresVue:
    return ParametresVue(
        mon_camp=mon_camp,
        portee_tour=portee_tour,
        couts=MappingProxyType({e.nom: e.cout for e in catalogue}),
        portees=MappingProxyType({e.nom: e.portee for e in catalogue}),
    )


def parametres_depuis_debut(debut: DebutPartiePayload) -> ParametresVue:
    """Paramètres statiques tirés du payload de ``debut_partie`` (chemin réseau)."""
    return _parametres(Camp(debut.camp), debut.catalogue, debut.portee_tour)


def parametres_depuis_dict(mon_camp: Camp, donnees: Mapping[str, Any]) -> ParametresVue:
    """Paramètres statiques depuis ``catalogue`` et ``portee_tour`` (déjà sérialisés).

    Même validation que le protocole : le chemin local n'a pas de règle propre.
    """
    catalogue = [EntreeCatalogue.model_validate(e) for e in donnees["catalogue"]]
    return _parametres(mon_camp, catalogue, donnees["portee_tour"])


def construire_vue(parametres: ParametresVue, etat: EtatPublic) -> VueJeu:
    """Convertit un snapshot absolu validé en vue d'affichage."""
    if Camp(etat.mon_camp) is not parametres.mon_camp:
        raise ValueError(
            f"snapshot du camp {etat.mon_camp} pour des paramètres du camp {parametres.mon_camp.value}"
        )
    soldats: list[SoldatVue] = []
    for s in etat.soldats:
        if s.nom not in parametres.portees:
            raise ValueError(f"personnage inconnu du catalogue de la partie : {s.nom!r}")
        soldats.append(
            SoldatVue(
                id=s.id,
                camp=Camp(s.camp),
                nom=s.nom,
                x=s.x,
                y=s.y,
                pv=s.pv,
                pv_max=s.pv_max,
                rayon=s.rayon,
                portee=parametres.portees[s.nom],
            )
        )
    return VueJeu(
        mon_camp=parametres.mon_camp,
        issue=etat.etat,
        energie=etat.energie,
        energie_max=etat.energie_max,
        portee_tour=parametres.portee_tour,
        couts=parametres.couts,
        tours=tuple(
            TourVue(
                id=t.id,
                camp=Camp(t.camp),
                x=t.x,
                y=t.y,
                pv=t.pv,
                pv_max=t.pv_max,
                vivant=t.vivant,
                rayon=t.rayon,
            )
            for t in etat.tours
        ),
        soldats=tuple(soldats),
        tirs=tuple(
            TirVue(
                id=t.id,
                depart=(t.depart[0], t.depart[1]),
                arrivee=(t.arrivee[0], t.arrivee[1]),
                duree=t.duree,
                camp=Camp(t.camp),
            )
            for t in etat.tirs
        ),
    )


def vue_depuis_snapshot(parametres: ParametresVue, snapshot: Mapping[str, Any]) -> VueJeu:
    """Vue d'un message ``snapshot`` (enveloppe décodée) : chemin unique solo et duel."""
    return construire_vue(parametres, EtatPublic.model_validate(snapshot["payload"]))

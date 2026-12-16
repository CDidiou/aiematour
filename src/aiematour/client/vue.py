"""Vue du jeu : tout ce que le rendu lit, rien d'autre.

``VueJeu`` est un état d'affichage immuable, indépendant du moteur, du serveur
et du format de transport. Le rendu (``display.py``) ne lit que cette vue.

Une vue se construit toujours de la même façon, en solo comme en duel : un
snapshot absolu (``EtatPublic``) plus les paramètres statiques de la partie
(``ParametresVue``, issus de ``debut_partie``). Quand le protocole évoluera
(transmission relative, autre transport), seul ce module de conversion change :
le rendu et la vue restent les mêmes.

``interpoler`` fabrique une vue intermédiaire entre deux vues consécutives pour
afficher à 60 fps une simulation à 20 Hz. Elle ne connaît ni les ticks ni
l'horloge : le coefficient ``alpha`` lui est fourni.

Aucune dépendance au serveur : ce module n'importe que ``commun``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Literal, TypeVar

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
            raise ValueError(
                f"personnage inconnu du catalogue de la partie : {s.nom!r}"
            )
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


def vue_depuis_snapshot(
    parametres: ParametresVue, snapshot: Mapping[str, Any]
) -> VueJeu:
    """Vue d'un message ``snapshot`` (enveloppe décodée) : chemin unique solo et duel."""
    return construire_vue(parametres, EtatPublic.model_validate(snapshot["payload"]))


# ----------------------------------------------------------------------
# Interpolation
# ----------------------------------------------------------------------

_E = TypeVar("_E", TourVue, SoldatVue)


def _melanger(a: float, b: float, alpha: float) -> float:
    # Forme exacte aux bornes : alpha = 0 donne a, alpha = 1 donne b.
    return a * (1.0 - alpha) + b * alpha


def _interpoler_entites(
    avant: tuple[_E, ...], apres: tuple[_E, ...], alpha: float
) -> tuple[_E, ...]:
    """Apparie par identifiant ; l'ordre est celui de ``apres``, puis les absents de ``apres``.

    Une entité dont le camp (ou le nom, pour un soldat) diffère entre les deux
    vues n'est pas la même : on ne mélange rien et on prend ``apres``.
    """
    anciennes = {e.id: e for e in avant}
    resultat: list[_E] = []
    for nouvelle in apres:
        ancienne = anciennes.pop(nouvelle.id, None)
        if ancienne is None or _identite(ancienne) != _identite(nouvelle):
            resultat.append(nouvelle)
        else:
            resultat.append(
                replace(
                    nouvelle,
                    x=_melanger(ancienne.x, nouvelle.x, alpha),
                    y=_melanger(ancienne.y, nouvelle.y, alpha),
                )
            )
    # Présentes seulement avant : conservées telles quelles.
    resultat.extend(anciennes.values())
    return tuple(resultat)


def _identite(entite: TourVue | SoldatVue) -> tuple[object, ...]:
    nom = entite.nom if isinstance(entite, SoldatVue) else None
    return (entite.camp, nom)


def interpoler(vue_a: VueJeu, vue_b: VueJeu, alpha: float) -> VueJeu:
    """Vue intermédiaire entre ``vue_a`` (alpha = 0) et ``vue_b`` (alpha = 1).

    Fonction pure, sans extrapolation : ``alpha`` doit être dans [0, 1], sinon
    ``ValueError`` (NaN compris). Borner le coefficient est l'affaire de
    l'appelant, qui connaît les ticks et décide quoi afficher quand les
    snapshots n'encadrent pas l'instant voulu.

    - Seules les positions (x, y) des tours et des soldats présents dans les
      deux vues (même identifiant, même camp, même nom) sont interpolées.
    - Tout le reste vient de ``vue_b`` : points de vie, énergie, issue, coûts,
      statut ``vivant``. Donc ``interpoler(a, b, 0)`` n'est pas ``a``.
    - Une tour ou un soldat présent d'un seul côté est conservé tel quel.
    - Les tirs sont des événements ponctuels, jamais interpolés : on affiche
      exactement ceux de ``vue_b``, sans doublon ni fantôme.
    - Ordre : celui de ``vue_b``, puis les entités présentes seulement dans ``vue_a``.
    """
    if not 0.0 <= alpha <= 1.0:  # fausse aussi pour NaN
        raise ValueError(f"alpha doit être dans [0, 1] : {alpha!r}")
    if vue_a.mon_camp is not vue_b.mon_camp:
        raise ValueError(
            f"vues de camps différents : {vue_a.mon_camp.value} et {vue_b.mon_camp.value}"
        )
    return replace(
        vue_b,
        tours=_interpoler_entites(vue_a.tours, vue_b.tours, alpha),
        soldats=_interpoler_entites(vue_a.soldats, vue_b.soldats, alpha),
    )

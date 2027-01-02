"""La logique du jeu (aucun dessin ici)."""

from __future__ import annotations

import logging
import math
import random
import secrets
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import partial
from typing import Literal, Protocol

from aiematour.common.actions import ResultatAction
from aiematour.common.camp import Camp
from aiematour.common.characters import PAR_NOM, Personnage
from aiematour.common.terrain import (
    chemin_a_pied,
    eau_entre,
    en_zone_de_pose,
    longueur,
    positions_tours,
)
from aiematour.common.timing import DT
from aiematour.server.ai import IAStrategique, IntelligenceArtificielle, Vu
from aiematour.server.engine.parameters import ParametresCamp, ParametresIA


class Positionnable(Protocol):
    """Objet du moteur possédant une position dans le plan."""

    x: float
    y: float


logger = logging.getLogger(__name__)


# ============================================================
# RÈGLES ET DIFFICULTÉ
# ============================================================
Position2D = tuple[float, float]


@dataclass(slots=True)
class Tir:
    """Événement de tir éphémère, identifié de façon stable dans une partie."""

    id: int
    depart: Position2D
    arrivee: Position2D
    duree: float
    camp: Camp


@dataclass(frozen=True)
class Regles:
    camp_a: ParametresCamp = field(default_factory=ParametresCamp)
    camp_b: ParametresCamp = field(
        default_factory=lambda: ParametresCamp(
            pv_tour=1500,
            degats_tour=8,
        )
    )
    ia: ParametresIA = field(default_factory=ParametresIA)

    # Communs aux deux camps
    portee_tour: int = 170
    recharge_tour: float = 1.2
    nombre_tours: int = 3
    # La tour centrale frappe plus fort et plus loin ; la perdre, c'est perdre.
    portee_tour_centrale: int = 210
    multiplicateur_degats_centrale: float = 1.5
    # Au-delà, le camp qui a gardé le plus de PV de tours gagne. None : sans limite.
    duree_max: float | None = 180.0
    # Ajoutée une seule fois si les camps sont à égalité à ``duree_max``.
    duree_prolongation: float = 60.0
    rayon_tour: int = 28
    rayon_detection: int = 160
    recharge_attaque: float = 1.0
    multiplicateur_force: float = 1.5
    multiplicateur_faiblesse: float = 0.6

    def pour(self, camp: Camp) -> ParametresCamp:
        return self.camp_a if camp is Camp.A else self.camp_b


# ============================================================
# PROFILS DE DIFFICULTÉ
# ============================================================
REGLES_DUEL = Regles(camp_b=ParametresCamp())  # deux camps identiques


def _solo(energie_ia: float, ia: ParametresIA) -> Regles:
    """Niveau solo : camps identiques, sauf la régénération d'énergie de l'IA."""
    return Regles(camp_b=ParametresCamp(energie_par_seconde=energie_ia), ia=ia)


REGLES_DECOUVERTE = _solo(
    0.55,
    ParametresIA(
        observe=True,
        reaction=4.0,
        reflexion=3.0,
        justesse=0.15,
        seuil_attaque=9,
        imprecision=60,
    ),
)
REGLES_FACILE = _solo(
    0.68,
    ParametresIA(
        observe=True,
        reaction=2.8,
        reflexion=2.0,
        justesse=0.4,
        seuil_attaque=9,
        imprecision=45,
    ),
)
REGLES_NORMAL = _solo(
    0.76, ParametresIA(observe=True, reaction=1.8, reflexion=1.3, justesse=0.65)
)
REGLES_DIFFICILE = _solo(
    1.05,
    ParametresIA(
        observe=True, reaction=1.0, reflexion=0.8, justesse=0.85, imprecision=15
    ),
)
REGLES_EXPERT = _solo(
    1.2,
    ParametresIA(
        observe=True, reaction=0.6, reflexion=0.5, justesse=0.95, imprecision=8
    ),
)

REGLES_CHEAT = Regles(
    camp_a=ParametresCamp(energie_initiale=8, energie_par_seconde=3.7),
    camp_b=ParametresCamp(
        pv_tour=2000,
        degats_tour=18,
        multiplicateur_pv=0.1,
        multiplicateur_attaque=0.1,
    ),
    ia=ParametresIA(pause=9),
    recharge_tour=0.9,
    multiplicateur_force=2.8,
    multiplicateur_faiblesse=1.5,
)

NIVEAUX = {
    "decouverte": REGLES_DECOUVERTE,
    "facile": REGLES_FACILE,
    "normal": REGLES_NORMAL,
    "difficile": REGLES_DIFFICILE,
    "expert": REGLES_EXPERT,
    "cheat": REGLES_CHEAT,
    "duel": REGLES_DUEL,
}


# Rang de la tour centrale dans ``positions_tours``.
INDICE_TOUR_CENTRALE = 1

RaisonFin = Literal["tours_detruites", "tour_centrale", "temps_ecoule"]


# Au-delà de cette portée, un personnage frappe à distance.
PORTEE_CORPS_A_CORPS = 40

# ---------------------------------------------------------------------------
# Tour
# ---------------------------------------------------------------------------


class Tour:
    def __init__(
        self,
        x: float,
        y: float,
        camp: Camp,
        pv: float,
        regles: Regles,
        *,
        id: int = 0,
        centrale: bool = False,
    ) -> None:
        self.regles = regles
        # Identifiant entier unique dans la partie, attribué par `Partie`.
        self.id = id

        self.x, self.y, self.camp = x, y, camp
        self.pv = self.pv_max = pv
        self.rayon = regles.rayon_tour
        self.centrale = centrale
        self.portee = regles.portee_tour
        self.degats: float = regles.pour(camp).degats_tour
        if centrale:
            self.portee = regles.portee_tour_centrale
            self.degats *= regles.multiplicateur_degats_centrale
        self.recharge = 0.0

    @property
    def vivant(self) -> bool:
        return self.pv > 0

    def blesser(self, degats: float) -> None:
        """Applique les dégâts sans permettre aux PV de devenir négatifs."""
        self.pv = max(0, self.pv - degats)


# ---------------------------------------------------------------------------
# Soldat
# ---------------------------------------------------------------------------


class Soldat:
    def __init__(
        self,
        perso: Personnage,
        x: float,
        y: float,
        camp: Camp,
        regles: Regles,
        *,
        id: int = 0,
    ) -> None:
        p = regles.pour(camp)
        # Identifiant entier unique dans la partie, attribué par `Partie`.
        # Il n'est jamais réutilisé, même après la mort du soldat.
        self.id = id

        self.perso = perso
        self.x, self.y, self.camp = x, y, camp

        self.pv = self.pv_max = perso.pv * p.multiplicateur_pv
        self.attaque = perso.attaque * p.multiplicateur_attaque
        self.vitesse = perso.vitesse * p.multiplicateur_vitesse

        self.rayon = 16
        self.recharge = 0.0

    @property
    def vivant(self) -> bool:
        return self.pv > 0

    def blesser(self, degats: float) -> None:
        self.pv -= degats


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------


def distance(a: Positionnable, b: Positionnable) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


# ---------------------------------------------------------------------------
# Partie
# ---------------------------------------------------------------------------


class Partie:
    soldats: list[Soldat]
    tirs: list[Tir]
    tours: list[Tour]
    _prochain_id_soldat: int
    _prochain_id_tir: int

    def __init__(
        self,
        regles: Regles = REGLES_NORMAL,
        *,
        seed: int | None = None,
        camps_ia: Iterable[Camp] = (Camp.B,),
    ) -> None:
        """Crée une partie.

        ``seed`` initialise le générateur aléatoire propre à la partie (celui
        de l'IA). Deux parties créées avec la même graine et les mêmes
        actions évoluent à l'identique. Sans graine, une graine est tirée
        au hasard ; elle reste lisible dans ``self.seed`` et dans les logs
        pour rejouer une partie observée.
        """
        self.regles = regles

        self.seed = seed if seed is not None else secrets.randbits(32)
        # Générateur dédié : n'utilise ni ne modifie l'état global de `random`.
        self._rng = random.Random(self.seed)
        logger.info("Partie créée (graine %s)", self.seed)

        self.energie = {c: regles.pour(c).energie_initiale for c in Camp}
        self.ia = {
            c: (IAStrategique if regles.ia.observe else IntelligenceArtificielle)(
                regles.ia, c, rng=self._rng
            )
            for c in camps_ia
        }

        self.soldats = []
        self.tirs = []
        self._prochain_id_soldat = 0
        self._prochain_id_tir = 0
        self.tours = []

        for camp in (Camp.B, Camp.A):  # même ordre qu'avant : ids des tours inchangés
            positions = positions_tours(camp)[: regles.nombre_tours]
            for rang, (x, y) in enumerate(positions):
                self.tours.append(
                    Tour(
                        x,
                        y,
                        camp,
                        regles.pour(camp).pv_tour,
                        regles,
                        id=len(self.tours),
                        centrale=rang == INDICE_TOUR_CENTRALE,
                    )
                )

        self.vainqueur: Camp | None = None
        self.raison_fin: RaisonFin | None = None
        self.pas = 0  # pas de simulation joués
        self.prolongation = False
        self.etat: Literal["en_cours", "terminee"] = "en_cours"
        self.actualiser_etat()

    def issue_pour(
        self, camp: Camp
    ) -> Literal["en_cours", "victoire", "defaite", "egalite"]:
        """'en_cours', 'victoire', 'defaite' ou 'egalite' selon le camp."""
        if self.etat == "en_cours":
            return "en_cours"
        if self.vainqueur is None:
            return "egalite"
        return "victoire" if self.vainqueur is camp else "defaite"

    @property
    def temps_restant(self) -> float | None:
        """Secondes de jeu avant la limite, ou None s'il n'y en a pas."""
        if self.regles.duree_max is None:
            return None
        duree = self.regles.duree_max
        if self.prolongation:
            duree += self.regles.duree_prolongation
        pas_max = round(duree / DT)
        return max(0, pas_max - self.pas) / round(1 / DT)

    def part_pv_tours(self, camp: Camp) -> float:
        """Part des PV de tours conservés par ``camp``, entre 0 et 1.

        Une proportion, et non un total : elle reste juste quand les deux camps
        n'ont pas les mêmes PV de départ (mode cheat).
        """
        tours = [t for t in self.tours if t.camp is camp]
        total = sum(t.pv_max for t in tours)
        return sum(t.pv for t in tours) / total if total else 0.0

    def actualiser_etat(self) -> Literal["en_cours", "terminee"]:
        if self.etat != "en_cours":
            return self.etat

        centrales_prises = {t.camp for t in self.tours if t.centrale and not t.vivant}
        debout = {
            c: c not in centrales_prises
            and any(t.vivant for t in self.tours if t.camp is c)
            for c in Camp
        }
        if not all(debout.values()):
            self.raison_fin = "tour_centrale" if centrales_prises else "tours_detruites"
            # None = égalité
            self.vainqueur = next((c for c in Camp if debout[c]), None)
        elif self.temps_restant == 0:
            a, b = (self.part_pv_tours(c) for c in (Camp.A, Camp.B))
            egalite = math.isclose(a, b)
            if egalite and not self.prolongation and self.regles.duree_prolongation > 0:
                self.prolongation = True
                return self.etat
            self.raison_fin = "temps_ecoule"
            if not egalite:
                self.vainqueur = Camp.A if a > b else Camp.B
        else:
            return self.etat

        self.etat = "terminee"
        return self.etat

    def terminer_par_abandon(self, camp: Camp) -> None:
        """Termine la partie : ``camp`` abandonne, son adversaire l'emporte.

        Sans effet si la partie est déjà terminée.
        """
        if self.etat != "en_cours":
            return
        self.etat = "terminee"
        self.vainqueur = camp.adverse

    def valider_placement(
        self, camp: Camp, nom: str, x: float, y: float
    ) -> ResultatAction:
        """Valide un placement sans modifier l'état de la partie.

        Cette méthode est l'unique endroit où sont décidées les conditions
        métier autorisant le placement d'un personnage.
        """
        if self.etat != "en_cours":
            return ResultatAction(False, "partie_terminee", "La partie est terminée.")

        perso = PAR_NOM.get(nom) if isinstance(nom, str) else None
        if perso is None:
            return ResultatAction(False, "personnage_inconnu", "Personnage inconnu.")

        try:
            dans_zone = en_zone_de_pose(camp, x, y)
        except TypeError:
            dans_zone = False

        if not dans_zone:
            return ResultatAction(
                False, "position_invalide", "Le placement est hors de votre zone."
            )

        cout = self.cout_personnage(camp, perso)
        if self.energie[camp] < cout:
            return ResultatAction(
                False, "energie_insuffisante", "Énergie insuffisante.", cout
            )

        return ResultatAction(True, "ok", "Placement autorisé.", cout)

    def poser_avec_resultat(
        self, camp: Camp, nom: str, x: float, y: float
    ) -> ResultatAction:
        """Tente un placement et renvoie son résultat métier détaillé.

        Le résultat est identique à celui de la validation en cas de refus.
        En cas d'acceptation, l'action est appliquée avant le retour.
        """
        resultat = self.valider_placement(camp, nom, x, y)
        if not resultat.acceptee:
            return resultat

        perso = PAR_NOM[nom]
        self.energie[camp] -= resultat.cout
        # logger.info("Vous posez un %s", nom)
        self._ajouter_soldat(perso, x, y, camp)
        return resultat

    def cout_personnage(self, camp: Camp, perso: Personnage) -> float:
        return perso.cout * self.regles.pour(camp).cout_personnages

    def _ajouter_soldat(
        self, perso: Personnage, x: float, y: float, camp: Camp
    ) -> Soldat:
        """Crée un soldat avec un identifiant unique et l'ajoute à la partie."""
        soldat = Soldat(perso, x, y, camp, self.regles, id=self._prochain_id_soldat)
        self._prochain_id_soldat += 1
        self.soldats.append(soldat)
        return soldat

    def avancer(self) -> None:
        """Fait avancer le jeu d'un pas de simulation, soit ``DT`` secondes.

        Le pas est constant (20 Hz) : le moteur ne connaît pas l'horloge.
        C'est à l'appelant (boucle serveur, client local) de convertir le
        temps réel en un nombre entier de pas.
        """

        if self.etat != "en_cours":
            return

        self.pas += 1
        for camp in Camp:
            params = self.regles.pour(camp)
            self.energie[camp] = min(
                params.energie_max,
                self.energie[camp] + params.energie_par_seconde * DT,
            )

        # Chaque IA propose des poses pour son camp ; elles passent par la même
        # validation (énergie, zone) que celles d'un humain.
        for camp, ia in self.ia.items():
            vue = (self._vue(),) if isinstance(ia, IAStrategique) else ()
            actions = ia.decider(
                DT,
                self.energie[camp],
                partial(self.cout_personnage, camp),
                *vue,
            )
            for action in actions:
                resultat = self.poser_avec_resultat(
                    camp, action.personnage, action.x, action.y
                )
                if not resultat.acceptee:
                    logger.warning("Pose de l'IA %s refusée : %s", camp, resultat.code)

        # Actions des soldats
        for soldat in self.soldats:
            if soldat.vivant:
                self._agir(soldat, DT)

        # Actions des tours
        for tour in self.tours:
            if tour.vivant:
                self._tirer(tour, DT)

        # Nettoyage des éléments détruits
        self.soldats = [soldat for soldat in self.soldats if soldat.vivant]

        tirs_actifs: list[Tir] = []
        for tir in self.tirs:
            tir.duree -= DT
            if tir.duree > 0:
                tirs_actifs.append(tir)
        self.tirs = tirs_actifs

        # La fin de partie est déterminée une fois le cycle entièrement résolu.
        self.actualiser_etat()

    def _vue(self) -> list[Vu]:
        """Le terrain visible. Les tours ont des ids négatifs, sans collision."""
        return [Vu(s.id, s.camp, s.perso.nom, s.x, s.y, s.pv) for s in self.soldats] + [
            Vu(-1 - t.id, t.camp, "", t.x, t.y, t.pv) for t in self.tours
        ]

    def _agir(self, soldat: Soldat, dt: float) -> None:
        soldat.recharge -= dt

        ennemis: list[Soldat | Tour] = [
            e for e in self.soldats if e.camp != soldat.camp and e.vivant
        ]

        # Détection à la distance à parcourir : elle ne fait que diminuer quand
        # on avance, ce qui évite d'hésiter entre deux cibles devant la rivière.
        proches: list[Soldat | Tour] = [
            e
            for e in ennemis
            if self._peut_frapper(soldat, e)
            or self._trajet(soldat, e) < self.regles.rayon_detection
        ]

        tours: list[Soldat | Tour] = [
            t for t in self.tours if t.camp != soldat.camp and t.vivant
        ]

        choix = proches or tours

        if not choix:
            return

        cible = min(choix, key=lambda c: self._trajet(soldat, c))

        if not self._peut_frapper(soldat, cible):
            self._marcher(soldat, cible, soldat.vitesse * dt)

        elif soldat.recharge <= 0:
            degats = soldat.attaque

            if isinstance(cible, Soldat):
                if cible.perso.nom == soldat.perso.fort_contre:
                    degats *= self.regles.multiplicateur_force

                elif cible.perso.nom == soldat.perso.faible_contre:
                    degats *= self.regles.multiplicateur_faiblesse

            cible.blesser(degats)

            soldat.recharge = self.regles.recharge_attaque

            self._creer_tir((soldat.x, soldat.y), (cible.x, cible.y), 0.15, soldat.camp)

    def _chemin(self, soldat: Soldat, cible: Soldat | Tour) -> tuple[Position2D, ...]:
        if soldat.perso.vole:
            return ((cible.x, cible.y),)
        return chemin_a_pied(soldat.x, soldat.y, cible.x, cible.y)

    def _trajet(self, soldat: Soldat, cible: Soldat | Tour) -> float:
        return longueur((soldat.x, soldat.y), self._chemin(soldat, cible))

    def _peut_frapper(self, soldat: Soldat, cible: Soldat | Tour) -> bool:
        if distance(soldat, cible) > soldat.perso.portee + cible.rayon:
            return False
        # Un tir passe au-dessus de l'eau, pas un coup au corps à corps.
        if soldat.perso.vole or soldat.perso.portee > PORTEE_CORPS_A_CORPS:
            return True
        if isinstance(cible, Soldat) and cible.perso.vole:
            return True
        return not eau_entre(soldat.x, soldat.y, cible.x, cible.y)

    def _marcher(self, soldat: Soldat, cible: Soldat | Tour, pas: float) -> None:
        """Avance de ``pas`` pixels au plus le long du chemin vers la cible."""
        for x, y in self._chemin(soldat, cible):
            reste = math.hypot(x - soldat.x, y - soldat.y)
            if reste < 1e-9:
                continue
            if pas < reste:
                soldat.x += (x - soldat.x) * pas / reste
                soldat.y += (y - soldat.y) * pas / reste
            else:
                soldat.x, soldat.y = x, y
            return

    def _tirer(self, tour: Tour, dt: float) -> None:
        tour.recharge -= dt

        if tour.recharge > 0:
            return

        a_portee = [
            soldat
            for soldat in self.soldats
            if soldat.camp is not tour.camp
            and soldat.vivant
            and distance(tour, soldat) < tour.portee
        ]

        if a_portee:
            cible = min(
                a_portee,
                key=lambda soldat: distance(tour, soldat),
            )

            cible.blesser(tour.degats)

            tour.recharge = self.regles.recharge_tour

            self._creer_tir((tour.x, tour.y), (cible.x, cible.y), 0.15, tour.camp)

    def _creer_tir(
        self, depart: Position2D, arrivee: Position2D, duree: float, camp: Camp
    ) -> Tir:
        """Crée un tir avec un identifiant unique, jamais réutilisé dans la partie."""
        tir = Tir(
            id=self._prochain_id_tir,
            depart=depart,
            arrivee=arrivee,
            duree=duree,
            camp=camp,
        )
        self._prochain_id_tir += 1
        self.tirs.append(tir)
        return tir

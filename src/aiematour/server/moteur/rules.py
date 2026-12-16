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

from aiematour.commun.actions import ResultatAction
from aiematour.commun.camp import Camp
from aiematour.commun.characters import PAR_NOM, Personnage
from aiematour.commun.timing import DT
from aiematour.commun.terrain import en_zone_de_pose, positions_tours
from aiematour.server.ai import IntelligenceArtificielle
from aiematour.server.moteur.parameters import ParametresCamp, ParametresIA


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
    portee_tour: int = 130
    recharge_tour: float = 1.2
    nombre_tours: int = 3
    rayon_tour: int = 28
    rayon_detection: int = 120
    recharge_attaque: float = 1.0
    multiplicateur_force: float = 1.5
    multiplicateur_faiblesse: float = 0.6

    def pour(self, camp: Camp) -> ParametresCamp:
        return self.camp_a if camp is Camp.A else self.camp_b


# ============================================================
# PROFILS DE DIFFICULTÉ
# ============================================================
REGLES_DUEL = Regles(camp_b=ParametresCamp())  # deux camps identiques

REGLES_DECOUVERTE = Regles(
    camp_a=ParametresCamp(energie_initiale=10, energie_par_seconde=1.5),
    camp_b=ParametresCamp(
        pv_tour=1200,
        degats_tour=4,
        multiplicateur_pv=0.25,
        multiplicateur_attaque=0.25,
    ),
    ia=ParametresIA(pause=9),
    recharge_tour=1.5,
    multiplicateur_force=1.8,
    multiplicateur_faiblesse=0.8,
)

REGLES_FACILE = Regles(
    camp_a=ParametresCamp(energie_initiale=8, energie_par_seconde=1.2),
    camp_b=ParametresCamp(
        pv_tour=1400,
        degats_tour=6,
        multiplicateur_pv=0.4,
        multiplicateur_attaque=0.4,
    ),
    ia=ParametresIA(pause=9),
    recharge_tour=1.4,
    multiplicateur_force=1.6,
    multiplicateur_faiblesse=0.7,
)
# REGLES_FACILE = Regles(
#     energie_max=10,
#     energie_initiale=8,
#     energie_par_seconde=1.2,
#     pause_ennemi=9,
#     multiplicateur_pv_ennemi=0.4,
#     multiplicateur_attaque_ennemi=0.4,
#     pv_tour_ennemie=1400,
#     degats_tour_ennemie=6,
#     recharge_tour=1.4,
#     multiplicateur_force=1.6,
#     multiplicateur_faiblesse=0.7,
# )

REGLES_NORMAL = Regles()

REGLES_DIFFICILE = Regles(
    camp_a=ParametresCamp(energie_initiale=5, energie_par_seconde=0.8),
    camp_b=ParametresCamp(
        pv_tour=1800,
        degats_tour=14,
        multiplicateur_pv=1.0,
        multiplicateur_attaque=1.0,
    ),
    ia=ParametresIA(pause=9),
    recharge_tour=1.0,
    multiplicateur_force=1.4,
    multiplicateur_faiblesse=0.5,
)

REGLES_EXPERT = Regles(
    camp_a=ParametresCamp(energie_initiale=3, energie_par_seconde=0.7),
    camp_b=ParametresCamp(
        pv_tour=2000,
        degats_tour=18,
        multiplicateur_pv=1.2,
        multiplicateur_attaque=1.1,
    ),
    ia=ParametresIA(pause=9),
    recharge_tour=0.9,
    multiplicateur_force=1.3,
    multiplicateur_faiblesse=0.4,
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


# ---------------------------------------------------------------------------
# Tour
# ---------------------------------------------------------------------------


class Tour:
    def __init__(
        self, x: float, y: float, camp: Camp, pv: float, regles: Regles, *, id: int = 0
    ) -> None:
        self.regles = regles
        # Identifiant entier unique dans la partie, attribué par `Partie`.
        self.id = id

        self.x, self.y, self.camp = x, y, camp
        self.pv = self.pv_max = pv
        self.rayon = regles.rayon_tour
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
            c: IntelligenceArtificielle(regles.ia, c, rng=self._rng) for c in camps_ia
        }

        self.soldats = []
        self.tirs = []
        self._prochain_id_soldat = 0
        self._prochain_id_tir = 0
        self.tours = []

        for camp in (Camp.B, Camp.A):  # même ordre qu'avant : ids des tours inchangés
            for x, y in positions_tours(camp)[: regles.nombre_tours]:
                self.tours.append(
                    Tour(
                        x,
                        y,
                        camp,
                        regles.pour(camp).pv_tour,
                        regles,
                        id=len(self.tours),
                    )
                )

        self.vainqueur: Camp | None = None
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

    def actualiser_etat(self) -> Literal["en_cours", "terminee"]:
        if self.etat != "en_cours":
            return self.etat
        vivants = {c: any(t.vivant for t in self.tours if t.camp is c) for c in Camp}
        if all(vivants.values()):
            return self.etat
        self.etat = "terminee"
        self.vainqueur = next((c for c in Camp if vivants[c]), None)  # None = égalité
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

        for camp in Camp:
            params = self.regles.pour(camp)
            self.energie[camp] = min(
                params.energie_max,
                self.energie[camp] + params.energie_par_seconde * DT,
            )

        # Chaque IA propose des poses pour son camp ; elles passent par la même
        # validation (énergie, zone) que celles d'un humain.
        for camp, ia in self.ia.items():
            actions = ia.decider(
                DT,
                self.energie[camp],
                partial(self.cout_personnage, camp),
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

    def _agir(self, soldat: Soldat, dt: float) -> None:
        soldat.recharge -= dt

        ennemis: list[Soldat | Tour] = [
            e for e in self.soldats if e.camp != soldat.camp and e.vivant
        ]

        proches: list[Soldat | Tour] = [
            e for e in ennemis if distance(soldat, e) < self.regles.rayon_detection
        ]

        tours: list[Soldat | Tour] = [
            t for t in self.tours if t.camp != soldat.camp and t.vivant
        ]

        choix = proches or tours

        if not choix:
            return

        cible = min(choix, key=lambda c: distance(soldat, c))
        ecart = distance(soldat, cible)

        if ecart > soldat.perso.portee + cible.rayon:
            pas = soldat.vitesse * dt / ecart

            soldat.x += (cible.x - soldat.x) * pas
            soldat.y += (cible.y - soldat.y) * pas

        elif soldat.recharge <= 0:
            degats = soldat.attaque

            if isinstance(cible, Soldat):
                if cible.perso.nom == soldat.perso.fort_contre:
                    degats *= self.regles.multiplicateur_force

                elif cible.perso.nom == soldat.perso.faible_contre:
                    degats *= self.regles.multiplicateur_faiblesse

            cible.blesser(degats)

            soldat.recharge = self.regles.recharge_attaque

            self._creer_tir(
                (soldat.x, soldat.y), (cible.x, cible.y), 0.15, soldat.camp
            )

    def _tirer(self, tour: Tour, dt: float) -> None:
        tour.recharge -= dt

        if tour.recharge > 0:
            return

        a_portee = [
            soldat
            for soldat in self.soldats
            if soldat.camp is not tour.camp
            and soldat.vivant
            and distance(tour, soldat) < self.regles.portee_tour
        ]

        if a_portee:
            cible = min(
                a_portee,
                key=lambda soldat: distance(tour, soldat),
            )

            cible.blesser(self.regles.pour(tour.camp).degats_tour)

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

"""La logique du jeu (aucun dessin ici)."""

import math
import random
import logging

from aiematour.personnages import PAR_NOM, PERSONNAGES

logger = logging.getLogger(__name__)

# ----- Réglages -----
LARGEUR, HAUTEUR_TERRAIN = 480, 600
MILIEU = HAUTEUR_TERRAIN // 2
ENERGIE_MAX = 10
ENERGIE_PAR_SECONDE = 1.0
PAUSE_ENNEMI = 7.0  # secondes entre deux ennemis
FORCE_ENNEMI = 0.5  # 1.0 = aussi fort que vous
PV_MINI_MES_TOURS = 0.15  # secret : vos tours ne tombent jamais sous 15 %
TAILLE_MIN = (480, 600)


class Tour:
    def __init__(self, x, y, camp, pv):
        self.x, self.y, self.camp = x, y, camp
        self.pv = self.pv_max = pv
        self.rayon = 28
        self.recharge = 0.0

    @property
    def vivant(self):
        return self.pv > 0

    def blesser(self, degats):
        plancher = self.pv_max * PV_MINI_MES_TOURS if self.camp == "joueur" else 0
        self.pv = max(plancher, self.pv - degats)


class Soldat:
    def __init__(self, perso, x, y, camp):
        force = 1.0 if camp == "joueur" else FORCE_ENNEMI
        self.perso, self.x, self.y, self.camp = perso, x, y, camp
        self.pv = self.pv_max = perso.pv * force
        self.attaque = perso.attaque * force
        self.rayon = 16
        self.recharge = 0.0

    @property
    def vivant(self):
        return self.pv > 0

    def blesser(self, degats):
        self.pv -= degats


def distance(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


class Partie:
    def __init__(self):
        self.energie = 5.0
        self.attente_ennemi = PAUSE_ENNEMI
        self.soldats = []
        self.tirs = []  # (départ, arrivée, temps restant)
        self.tours = [
            Tour(x, y, "ennemi", 1500) for x, y in ((90, 110), (240, 55), (390, 110))
        ]
        self.tours += [
            Tour(x, y, "joueur", 900) for x, y in ((90, 490), (240, 545), (390, 490))
        ]
        self.victoire = False

    def poser(self, nom, x, y):
        """Pose un soldat dans votre zone. Renvoie True si c'est possible."""
        perso = PAR_NOM[nom]
        dans_zone = 0 <= x <= LARGEUR and MILIEU < y <= HAUTEUR_TERRAIN
        if self.victoire or not dans_zone or self.energie < perso.cout:
            return False
        self.energie -= perso.cout
        logger.info("Vous posez un %s", nom)
        self.soldats.append(Soldat(perso, x, y, "joueur"))
        return True

    def avancer(self, dt):
        """Fait avancer le jeu de dt secondes."""
        if self.victoire:
            return
        self.energie = min(ENERGIE_MAX, self.energie + ENERGIE_PAR_SECONDE * dt)

        self.attente_ennemi -= dt
        if self.attente_ennemi <= 0:
            self.attente_ennemi = PAUSE_ENNEMI
            self.soldats.append(
                Soldat(
                    random.choice(PERSONNAGES), random.randint(60, 420), 180, "ennemi"
                )
            )

        for soldat in self.soldats:
            if soldat.vivant:
                self._agir(soldat, dt)
        for tour in self.tours:
            if tour.vivant:
                self._tirer(tour, dt)

        self.soldats = [s for s in self.soldats if s.vivant]
        self.tirs = [(a, b, t - dt) for a, b, t in self.tirs if t > dt]
        self.victoire = not any(t.vivant for t in self.tours if t.camp == "ennemi")
        if self.victoire:
            logger.info("Victoire !")

    def _agir(self, s, dt):
        s.recharge -= dt
        ennemis = [e for e in self.soldats if e.camp != s.camp and e.vivant]
        proches = [e for e in ennemis if distance(s, e) < 120]
        tours = [t for t in self.tours if t.camp != s.camp and t.vivant]
        choix = proches or tours
        if not choix:
            return
        cible = min(choix, key=lambda c: distance(s, c))
        ecart = distance(s, cible)

        if ecart > s.perso.portee + cible.rayon:
            pas = s.perso.vitesse * dt / ecart
            s.x += (cible.x - s.x) * pas
            s.y += (cible.y - s.y) * pas
        elif s.recharge <= 0:
            degats = s.attaque
            if isinstance(cible, Soldat):
                if cible.perso.nom == s.perso.fort_contre:
                    degats *= 1.5
                elif cible.perso.nom == s.perso.faible_contre:
                    degats *= 0.6
            cible.blesser(degats)
            s.recharge = 1.0
            self.tirs.append(((s.x, s.y), (cible.x, cible.y), 0.15))

    def _tirer(self, tour, dt):
        tour.recharge -= dt
        if tour.recharge > 0:
            return
        a_portee = [
            s
            for s in self.soldats
            if s.camp != tour.camp and s.vivant and distance(tour, s) < 130
        ]
        if a_portee:
            cible = min(a_portee, key=lambda s: distance(tour, s))
            # Les tours ennemies sont volontairement très maladroites.
            cible.blesser(25 if tour.camp == "joueur" else 8)
            tour.recharge = 1.2
            self.tirs.append(((tour.x, tour.y), (cible.x, cible.y), 0.15))

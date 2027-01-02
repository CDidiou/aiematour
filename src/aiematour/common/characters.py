"""Les 6 personnages. Modifiez les chiffres pour les rendre plus ou moins forts."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Personnage:
    nom: str
    couleur: tuple[int, int, int]
    pv: int  # points de vie
    attaque: int  # dégâts par coup
    vitesse: int  # pixels par seconde
    portee: int  # distance d'attaque
    cout: int  # énergie nécessaire
    fort_contre: str
    faible_contre: str
    vole: bool = False  # franchit la rivière sans pont

    @property
    def image(self) -> str:
        """Nom du fichier PNG, par exemple golem.png."""
        return f"personnages/{self.nom.lower()}.png"


PERSONNAGES = [
    #          nom        couleur          pv  att vit portée coût fort contre  faible contre
    Personnage("Golem", (140, 140, 150), 420, 30, 35, 30, 5, "Ninja", "Mage"),
    Personnage("Ninja", (60, 60, 80), 160, 40, 90, 30, 3, "Archer", "Golem"),
    Personnage("Archer", (60, 170, 90), 130, 28, 55, 130, 3, "Dragon", "Ninja"),
    Personnage(
        "Dragon", (240, 140, 40), 260, 45, 60, 70, 5, "Pirate", "Archer", vole=True
    ),
    Personnage("Pirate", (150, 90, 50), 230, 34, 60, 30, 4, "Mage", "Dragon"),
    Personnage("Mage", (150, 80, 200), 150, 42, 45, 110, 4, "Golem", "Pirate"),
]

PAR_NOM = {p.nom: p for p in PERSONNAGES}

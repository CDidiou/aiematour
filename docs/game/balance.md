# Personnages et équilibrage

## Personnages

Le jeu propose six personnages. Les valeurs ci-dessous sont leurs caractéristiques de base ; les paramètres du camp peuvent modifier les points de vie, l'attaque, la vitesse et le coût effectifs.

| Personnage | PV | Attaque | Vitesse (unités/s) | Portée | Coût |
|---|---:|---:|---:|---:|---:|
| Golem | 420 | 30 | 35 | 30 | 5 |
| Ninja | 160 | 40 | 90 | 30 | 3 |
| Archer | 130 | 28 | 55 | 130 | 3 |
| Dragon | 260 | 45 | 60 | 70 | 5 |
| Pirate | 230 | 34 | 60 | 30 | 4 |
| Mage | 150 | 42 | 45 | 110 | 4 |

La portée d'attaque tient compte du rayon de la cible. Les coûts sont multipliés par le coefficient de coût du camp.

## Relations de force

| Attaquant | Avantagé contre | Désavantagé contre |
|---|---|---|
| Golem | Ninja | Mage |
| Ninja | Archer | Golem |
| Archer | Dragon | Ninja |
| Dragon | Pirate | Archer |
| Pirate | Mage | Dragon |
| Mage | Golem | Pirate |

L'avantage et la faiblesse modifient les dégâts entre soldats selon les coefficients du profil de partie. Ils ne modifient pas les dégâts infligés aux tours.

## Profils de partie

Les profils actuels sont `decouverte`, `facile`, `normal`, `difficile`, `expert`, `cheat` et `duel`. Un profil rassemble les paramètres des deux camps, les paramètres de l'IA et les coefficients communs de combat. Il s'agit d'une configuration de règles, et non d'une variante du moteur.

Les paramètres d'équilibrage couvrent notamment :

- l'énergie initiale, son maximum et sa régénération ;
- le coût des personnages et les multiplicateurs de leurs caractéristiques ;
- les points de vie et les dégâts des tours ;
- la portée et la recharge des tours ;
- les délais de renforts de l'IA ;
- les coefficients d'avantage et de faiblesse.

Les valeurs des profils sont des réglages de jeu susceptibles d'évoluer. Elles ne constituent pas une garantie d'équilibre définitif. Les ajustements doivent être évalués sur des combats et des parties représentatives.

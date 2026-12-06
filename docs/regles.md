# Règles du jeu – La Bataille des Tours

## 1. Présentation du jeu

**La Bataille des Tours** est un jeu de stratégie en temps réel dans lequel le joueur doit déployer des personnages pour détruire les tours adverses.

Le joueur dispose de six personnages différents, chacun possédant ses propres caractéristiques : points de vie, attaque, vitesse, portée et coût en énergie.

L'objectif est de choisir les bonnes unités, de gérer son énergie et de profiter des avantages et des faiblesses des personnages pour remporter la bataille.

## 2. Objectif de la partie

Le terrain est divisé en deux camps :

- Le camp ennemi, situé dans la partie supérieure du terrain.
- Le camp du joueur, situé dans la partie inférieure.

Chaque camp possède trois tours.

L'objectif du joueur est de détruire les trois tours ennemies.

La partie est remportée lorsque toutes les tours ennemies ont perdu leurs points de vie.

La partie est perdue lorsque toutes les tours du joueur ont perdu leurs points de vie.

## 3. Déroulement d'une partie

Au lancement d'une partie :

- Le joueur commence avec 5 points d'énergie.
- Son énergie peut atteindre un maximum de 10 points.
- Trois tours alliées et trois tours ennemies sont présentes sur le terrain.
- Les premiers ennemis apparaissent automatiquement après un délai de 7 secondes.

La partie se déroule en temps réel.

Le joueur doit régulièrement déployer des personnages pour défendre son camp et attaquer les tours adverses.

## 4. Sélection des personnages

Le joueur dispose de six personnages :

- Golem
- Ninja
- Archer
- Dragon
- Pirate
- Mage

Chaque personnage possède un coût en énergie.

Pour sélectionner un personnage, deux possibilités existent :

- Cliquer sur sa carte dans le panneau inférieur.
- Utiliser les touches numériques de 1 à 6.

Le personnage sélectionné est encadré en jaune.

Sa sélection détermine quelle unité sera déployée lors du prochain clic sur le terrain.

## 5. Placement des personnages

Pour déployer un personnage, le joueur doit :

1. Sélectionner une carte de personnage.
2. Cliquer sur une position située dans sa zone de terrain.
3. Disposer d'une quantité d'énergie suffisante.

Les personnages peuvent être placés dans la moitié inférieure du terrain, au-delà de la ligne médiane.

Un placement est refusé si :

- La position se trouve dans le camp ennemi.
- La position se trouve hors de la zone autorisée.
- L'énergie disponible est insuffisante.
- La partie est déjà terminée.

Lorsque le placement est accepté, le coût du personnage est déduit de l'énergie disponible.

Le personnage rejoint alors le champ de bataille.

## 6. Gestion de l'énergie

L'énergie est nécessaire pour déployer des personnages.

Les règles sont les suivantes :

| Paramètre | Valeur |
|---|---:|
| Énergie initiale | 5 |
| Énergie maximale | 10 |
| Régénération | 1 point par seconde |

Chaque personnage possède un coût différent :

| Personnage | Coût |
|---|---:|
| Golem | 5 |
| Ninja | 3 |
| Archer | 3 |
| Dragon | 5 |
| Pirate | 4 |
| Mage | 4 |

L'énergie se régénère automatiquement pendant la partie.

Le joueur doit donc gérer ses ressources afin de choisir le bon moment pour déployer ses unités.

## 7. Déplacements et combats

Une fois déployés, les personnages agissent automatiquement.

Ils recherchent les adversaires et les tours ennemies.

### 7.1. Recherche des adversaires

Chaque personnage recherche en priorité les soldats ennemis situés à moins de 120 pixels.

S'il ne trouve aucun soldat ennemi dans cette zone, il recherche une tour adverse encore vivante.

Parmi les cibles disponibles, il choisit la plus proche.

### 7.2. Déplacement

Si la cible est trop éloignée, le personnage se déplace automatiquement dans sa direction.

La vitesse de déplacement dépend de ses caractéristiques.

Chaque personnage possède également une portée d'attaque qui détermine la distance à partir de laquelle il peut frapper sa cible.

### 7.3. Attaque

Lorsque la cible se trouve à portée, le personnage attaque automatiquement.

Chaque attaque inflige des dégâts en fonction de sa puissance d'attaque.

Une attaque ne peut être effectuée qu'une fois par seconde au maximum pour un même personnage.

Les avantages et les faiblesses modifient les dégâts infligés.

## 8. Forces et faiblesses

Chaque personnage possède un avantage contre un autre personnage et une faiblesse face à un autre.

| Personnage | Fort contre | Faible contre |
|---|---|---|
| Golem | Ninja | Mage |
| Ninja | Archer | Golem |
| Archer | Dragon | Ninja |
| Dragon | Pirate | Archer |
| Pirate | Mage | Dragon |
| Mage | Golem | Pirate |

Les dégâts sont modifiés selon les relations entre personnages.

- Avantage : les dégâts sont multipliés par 1,5.
- Faiblesse : les dégâts sont multipliés par 0,6.
- Aucun avantage particulier : les dégâts restent normaux.

Il est donc important de choisir ses personnages en fonction des unités adverses.

## 9. Les tours

Chaque camp possède trois tours.

Les tours sont des éléments défensifs capables d'attaquer automatiquement les soldats ennemis à proximité.

### 9.1. Tours du joueur

Les tours du joueur possèdent chacune 900 points de vie.

Elles attaquent les soldats ennemis situés à moins de 130 pixels.

Chaque tir inflige 25 dégâts.

Les tours du joueur peuvent être entièrement détruites lorsqu'elles atteignent zéro point de vie.

### 9.2. Tours ennemies

Les tours ennemies possèdent chacune 1 500 points de vie.

Elles attaquent les soldats du joueur situés à moins de 130 pixels.

Chaque tir inflige 8 dégâts.

Les tours ennemies peuvent également être entièrement détruites.

### 9.3. Cadence de tir

Les tours disposent d'un délai de recharge de 1,2 seconde entre deux tirs.

Elles sélectionnent automatiquement le soldat adverse le plus proche lorsqu'il se trouve à portée.

## 10. Apparition des ennemis

Les ennemis apparaissent automatiquement pendant la partie.

Le délai entre deux apparitions est de 7 secondes.

À chaque apparition :
- Un personnage est choisi aléatoirement parmi les six personnages disponibles.
- Il apparaît dans le camp ennemi.
- Sa position horizontale est choisie aléatoirement entre 60 et 420 pixels.
- Sa position verticale est fixée à 180 pixels.

La puissance des soldats ennemis est réglée par les multiplicateurs du profil de difficulté :

- `multiplicateur_pv_ennemi`
- `multiplicateur_attaque_ennemi`
- `multiplicateur_vitesse_ennemi`

Sur le profil Normal, ces coefficients valent 1,0 (mêmes caractéristiques de base que les personnages du joueur). Les profils plus faciles les abaissent ; Expert les augmente.

## 11. Destruction des unités

Lorsqu'un personnage perd tous ses points de vie, il est considéré comme détruit.

Il ne participe plus aux combats et est retiré de la liste des soldats actifs.

Les tours, qu'elles soient alliées ou ennemies, sont détruites lorsqu'elles atteignent zéro point de vie.

## 12. Conditions de fin de partie

### 12.1. Victoire

Le joueur remporte la partie lorsque les trois tours ennemies sont détruites.

### 12.2. Défaite

Le joueur perd la partie lorsque les trois tours alliées sont détruites.

### 12.3. Priorité en cas de destruction simultanée

Si les dernières tours des deux camps sont détruites au cours du même cycle de simulation, la partie est considérée comme une **victoire**.

### 12.4. Conséquences

Dans les deux cas, la partie cesse d'évoluer. Un message de victoire ou de défaite apparaît au centre du terrain.

Les commandes suivantes sont alors disponibles :

- **Espace** : recommencer une nouvelle partie.
- **Échap** : quitter le jeu.

## 13. Commandes du jeu

| Commande | Action |
|---|---|
| Souris, clic sur une carte | Sélectionner un personnage |
| Souris, clic sur le terrain | Déployer le personnage sélectionné |
| Touche 1 | Sélectionner le Golem |
| Touche 2 | Sélectionner le Ninja |
| Touche 3 | Sélectionner l'Archer |
| Touche 4 | Sélectionner le Dragon |
| Touche 5 | Sélectionner le Pirate |
| Touche 6 | Sélectionner le Mage |
| Espace | Recommencer après une victoire ou une défaite |
| Échap | Quitter le jeu |

## 14. Conseils stratégiques

Pour remporter une partie, il est conseillé de :

- Surveiller régulièrement son énergie.
- Choisir ses personnages en fonction des adversaires.
- Utiliser le Golem pour sa résistance.
- Utiliser le Ninja pour sa vitesse.
- Profiter de la portée de l'Archer et du Mage.
- Utiliser le Dragon pour sa puissance d'attaque.
- Adapter ses choix aux unités ennemies présentes sur le terrain.

La victoire ou la défaite repose sur une bonne gestion des ressources et une utilisation intelligente des caractéristiques des personnages.

## 15. Conclusion

La Bataille des Tours est un jeu de stratégie en temps réel fondé sur le déploiement d'unités, la gestion de l'énergie et les affrontements automatiques.

Chaque personnage possède des caractéristiques et des relations de force différentes.

Le joueur doit exploiter ces différences pour progresser sur le terrain, détruire les trois tours ennemies et protéger les siennes.

La fin de partie récompense ainsi la capacité à choisir les bonnes unités et à gérer efficacement les ressources disponibles.
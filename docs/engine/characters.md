# Équilibrage des personnages – La Bataille des Tours

- **Statut :** Référence (équilibrage)
- **Domaine :** Moteur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `engine/rules.md`, `engine/levels.md`

## 1. Objectif de l'équilibrage

Le jeu propose six personnages possédant des caractéristiques différentes.

L'objectif de l'équilibrage est de donner à chaque personnage un rôle particulier, avec des avantages et des inconvénients.

Aucun personnage ne doit être systématiquement supérieur aux autres. Le choix d'une unité doit dépendre de la situation, de la stratégie du joueur et des unités adverses.

L'équilibrage repose sur six caractéristiques :

- Les points de vie (PV).
- Les dégâts d'attaque.
- La vitesse de déplacement.
- La portée d'attaque.
- Le coût en énergie.
- Les avantages et les faiblesses face aux autres personnages.

## 2. Caractéristiques des personnages

Les valeurs utilisées dans le jeu sont les suivantes :

| Personnage | PV | Attaque | Vitesse | Portée | Coût |
|---|---:|---:|---:|---:|---:|
| Golem | 420 | 30 | 35 | 30 | 5 |
| Ninja | 160 | 40 | 90 | 30 | 3 |
| Archer | 130 | 28 | 55 | 130 | 3 |
| Dragon | 260 | 45 | 60 | 70 | 5 |
| Pirate | 230 | 34 | 60 | 30 | 4 |
| Mage | 150 | 42 | 45 | 110 | 4 |

Ces caractéristiques permettent de différencier les unités et de créer plusieurs stratégies.

## 3. Rôle de chaque personnage

### 3.1. Le Golem : le personnage défensif

Le Golem possède 420 points de vie, ce qui en fait le personnage le plus résistant.

Ses caractéristiques :

- Points de vie élevés.
- Attaque modérée.
- Déplacement lent.
- Portée courte.
- Coût élevé.

Son rôle est d'encaisser les dégâts et de servir de première ligne pendant les combats.

Sa faiblesse face au Mage permet de limiter sa domination grâce aux unités spécialisées contre lui.

### 3.2. Le Ninja : le personnage rapide

Le Ninja possède la meilleure vitesse de déplacement du jeu avec 90 pixels par seconde.

Ses caractéristiques :

- Déplacement très rapide.
- Attaque élevée.
- Points de vie faibles.
- Portée courte.
- Coût relativement faible.

Il permet de rejoindre rapidement les adversaires et de provoquer des dégâts importants.

En contrepartie, sa faible résistance le rend vulnérable, notamment face au Golem.

### 3.3. L'Archer : le personnage à longue portée

L'Archer possède la plus grande portée d'attaque avec 130 pixels.

Ses caractéristiques :

- Portée très élevée.
- Attaque modérée.
- Points de vie faibles.
- Vitesse moyenne.
- Coût faible.

Son rôle est d'attaquer les adversaires à distance, tout en évitant les combats rapprochés.

Il est particulièrement efficace contre le Dragon, mais reste vulnérable au Ninja.

### 3.4. Le Dragon : le personnage offensif polyvalent

Le Dragon possède la meilleure attaque de base avec 45 dégâts par coup.

Ses caractéristiques :

- Attaque très élevée.
- Bonne résistance.
- Vitesse correcte.
- Portée intermédiaire.
- Coût élevé.

Il constitue une unité offensive puissante, capable d'infliger rapidement des dégâts.

Sa faiblesse face à l'Archer permet de le contrer à distance.

### 3.5. Le Pirate : le personnage polyvalent

Le Pirate possède des caractéristiques relativement équilibrées.

Ses caractéristiques :

- Bonne résistance.
- Attaque intermédiaire.
- Vitesse correcte.
- Portée courte.
- Coût intermédiaire.

Il constitue une unité polyvalente, sans spécialisation extrême.

Il est fort contre le Mage et faible contre le Dragon.

### 3.6. Le Mage : le personnage spécialisé à distance

Le Mage possède une attaque élevée et une portée importante de 110 pixels.

Ses caractéristiques :

- Attaque élevée.
- Portée longue.
- Résistance faible.
- Vitesse relativement lente.
- Coût intermédiaire.

Il est particulièrement intéressant contre le Golem, grâce à son avantage de type.

Sa faiblesse face au Pirate permet de limiter son efficacité.

## 4. Système de forces et de faiblesses

Le jeu utilise un système circulaire de contre entre les six personnages.

Chaque personnage possède :

- un adversaire contre lequel il inflige davantage de dégâts ;
- un adversaire contre lequel il inflige moins de dégâts.

Le système est organisé de la manière suivante :

| Personnage | Fort contre | Faible contre |
|---|---|---|
| Golem | Ninja | Mage |
| Ninja | Archer | Golem |
| Archer | Dragon | Ninja |
| Dragon | Pirate | Archer |
| Pirate | Mage | Dragon |
| Mage | Golem | Pirate |

Ce système forme un cycle complet dans lequel chaque personnage possède une réponse stratégique.

## 5. Modificateurs de dégâts

Les avantages et les faiblesses modifient les dégâts infligés pendant les combats.

Le calcul est effectué dans le moteur de jeu.

### Avantage

Lorsqu'un personnage attaque son adversaire privilégié, les dégâts sont multipliés par 1,5.

Exemple :

Une attaque normale de 40 dégâts devient :

40 × 1,5 = 60 dégâts.

### Faiblesse

Lorsqu'un personnage attaque son adversaire défavorable, les dégâts sont multipliés par 0,6.

Exemple :

Une attaque normale de 40 dégâts devient :

40 × 0,6 = 24 dégâts.

### Combat sans avantage particulier

Lorsque les personnages ne présentent aucun avantage ou aucune faiblesse l'un contre l'autre, les dégâts restent inchangés.

## 6. Influence du coût en énergie

Chaque personnage nécessite une quantité d'énergie pour être placé sur le terrain.

| Personnage | Coût en énergie |
|---|---:|
| Golem | 5 |
| Ninja | 3 |
| Archer | 3 |
| Dragon | 5 |
| Pirate | 4 |
| Mage | 4 |

Le coût permet de limiter le nombre d'unités pouvant être déployées.

L'énergie commence à 5 points et peut atteindre un maximum de 10 points.

Elle se régénère à raison de 1 point par seconde.

Le joueur doit donc choisir entre :

- déployer rapidement plusieurs unités peu coûteuses ;
- économiser son énergie pour placer des personnages plus puissants ;
- adapter ses dépenses aux unités adverses.

## 7. Équilibrage des ennemis

Les unités ennemies utilisent les mêmes caractéristiques de base que les personnages du joueur.

Leur puissance réelle est ensuite modulée par les multiplicateurs du profil de difficulté :

- `multiplicateur_pv_ennemi`
- `multiplicateur_attaque_ennemi`
- `multiplicateur_vitesse_ennemi`

Sur le profil Normal, ces coefficients valent 1,0. Les profils plus faciles les abaissent (par exemple 0,25 en Découverte). Le profil Expert applique un multiplicateur de PV de 1,2 et un multiplicateur d’attaque de 1,1. Ces valeurs sont celles de `REGLES_EXPERT` dans `server/moteur/regles.py`.

Cela permet de différencier les deux camps tout en conservant les mêmes profils de personnages.

Les apparitions sont pilotées par `Regles.ia.pause` (7 secondes par défaut en Normal).

## 8. Destruction des tours et fin de partie

Les tours du joueur et les tours ennemies peuvent être entièrement détruites lorsqu'elles atteignent zéro point de vie. Il n'existe plus de plancher de protection (anciennement 15 % des PV maximum pour les tours alliées).

- **Victoire** : toutes les tours ennemies sont détruites.
- **Défaite** : toutes les tours du joueur sont détruites.
- **Destruction simultanée** : si les dernières tours des deux camps sont détruites, la partie se termine sur une **égalité**. Le moteur laisse `vainqueur` à `None` lorsque aucun camp ne possède encore de tour vivante ; `Partie.issue_pour()` renvoie alors `egalite` pour les deux camps.

## 9. Philosophie générale de l'équilibrage

L'équilibrage repose sur la complémentarité des personnages.

Chaque unité possède une spécialisation :

- Le Golem privilégie la résistance.
- Le Ninja privilégie la vitesse.
- L'Archer privilégie la portée.
- Le Dragon privilégie les dégâts.
- Le Pirate privilégie la polyvalence.
- Le Mage privilégie les attaques à distance contre les unités résistantes.

Les avantages et les faiblesses empêchent une stratégie unique de dominer toutes les autres.

Le coût en énergie oblige également le joueur à réfléchir à la composition de son armée.

## 10. Conclusion et évolutions possibles

Le système actuel constitue une première base d'équilibrage.

Les six personnages disposent de caractéristiques distinctes et d'un système de contre circulaire.

L'équilibrage pourra être amélioré à partir de tests de jeu et de simulations de combats.

Plusieurs pistes pourront être étudiées :

- Ajuster les points de vie et les dégâts.
- Modifier les coûts en énergie.
- Rééquilibrer les vitesses et les portées.
- Analyser les résultats des confrontations entre personnages.
- Adapter la puissance des ennemis à la progression de la partie.

L'objectif final est de garantir que chaque personnage conserve une utilité stratégique et qu'aucune unité ne devienne indispensable dans toutes les situations.
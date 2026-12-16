# Règles du jeu – La Bataille des Tours

- **Statut :** Référence
- **Domaine :** Moteur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `engine/characters.md`, `engine/levels.md`, `engine/ai.md`

## 1. Présentation du jeu

**La Bataille des Tours** est un jeu de stratégie en temps réel dans lequel deux camps déploient des personnages pour détruire les tours adverses.

Chaque camp dispose des six mêmes personnages, chacun avec ses propres caractéristiques : points de vie, attaque, vitesse, portée et coût en énergie.

L'objectif est de choisir les bonnes unités, de gérer son énergie et de profiter des avantages et des faiblesses des personnages pour remporter la bataille.

## 2. Les deux camps

Le terrain est divisé en deux moitiés, chacune appartenant à un camp :

| Camp | Position | Ordonnées (y) |
|---|---|---|
| **A** | moitié basse | de 300 à 600 |
| **B** | moitié haute | de 0 à 300 |

Les règles du jeu sont **identiques et symétriques** pour les deux camps. Un camp n'est ni « le joueur » ni « l'ennemi » : ce sont des rôles que prend celui qui le pilote.

En partie solo, l'humain pilote le camp A et l'intelligence artificielle (voir `ai.md`) pilote le camp B. Dans la suite de ce document, « le joueur » désigne ce cas habituel (camp A) et « l'adversaire » le camp B.

Ce qui peut différer d'un camp à l'autre n'est pas une règle mais une **valeur de paramètre** : énergie, PV et dégâts des tours, multiplicateurs de puissance des soldats. Ces valeurs sont décrites dans `levels.md`. Le mode `duel` donne exactement les mêmes valeurs aux deux camps.

## 3. Objectif de la partie

Chaque camp possède trois tours. Un camp gagne en détruisant toutes les tours de l'autre.

La partie se termine dès qu'un camp n'a plus aucune tour vivante. Elle a alors trois issues possibles, vues depuis un camp donné :

| Issue | Condition |
|---|---|
| **Victoire** | Les tours de l'autre camp sont toutes détruites, et au moins une des siennes est encore debout. |
| **Défaite** | Toutes ses tours sont détruites, et au moins une tour de l'autre camp est encore debout. |
| **Égalité** | Les dernières tours des deux camps sont détruites au cours du même pas de simulation. |

## 4. Déroulement d'une partie

Au lancement d'une partie (profil Normal) :

- Chaque camp commence avec 5 points d'énergie, jusqu'à un maximum de 10.
- Trois tours sont présentes dans chaque camp.
- Le camp B, piloté par l'IA, reçoit sa première vague de renforts après 7 secondes.

La partie se déroule en temps réel. Les deux camps doivent régulièrement déployer des personnages pour défendre leurs tours et attaquer celles de l'adversaire.

### Le pas de simulation

Le jeu avance par **pas fixes de 20 Hz** : chaque appel à `Partie.avancer()` fait progresser la partie d'exactement 1/20 s (`DT = 0,05 s`). Le moteur n'a pas d'horloge et ne reçoit aucune durée : ce sont les boucles (serveur, client local) qui convertissent le temps réel en un nombre entier de pas. Une seconde de jeu vaut toujours 20 pas, sur n'importe quelle machine, ce qui rend les parties reproductibles.

Toutes les durées de ce document (régénération d'énergie, recharge des attaques et des tours, pause de l'IA) sont des secondes de jeu, converties en pas de 0,05 s. Par exemple, une recharge de 1,2 s des tours vaut 24 pas, et la première vague de l'IA arrive au 140e pas (7 s).

Si la machine est très ralentie, le jeu ralentit au lieu de rattraper plus de 0,25 s (5 pas) d'un coup.

Un pas se déroule toujours dans cet ordre :

1. régénération de l'énergie de chaque camp ;
2. décisions des contrôleurs IA, dont les poses passent par la validation commune (§ 6) ;
3. action de chaque soldat vivant (déplacement ou attaque) ;
4. tir de chaque tour vivante ;
5. retrait des soldats détruits ;
6. détermination de la fin de partie.

Si la partie est déjà terminée, `avancer` ne fait rien.

## 5. Sélection des personnages

Chaque camp dispose de six personnages :

- Golem
- Ninja
- Archer
- Dragon
- Pirate
- Mage

Chaque personnage possède un coût en énergie.

Pour le joueur humain, la sélection se fait de deux façons :

- cliquer sur sa carte dans le panneau inférieur ;
- utiliser les touches numériques de 1 à 6.

Le personnage sélectionné est encadré en jaune. Il sera déployé au prochain clic sur le terrain.

## 6. Placement des personnages

Pour déployer un personnage, un camp doit :

1. que la partie soit en cours ;
2. choisir un personnage connu ;
3. désigner une position située dans **sa** zone de terrain ;
4. disposer d'assez d'énergie.

La zone de pose est la moitié du terrain du camp, ligne médiane exclue : `300 < y < 600` pour le camp A, `0 < y < 300` pour le camp B, et `0 ≤ x < 480` pour les deux.

La validation est faite par une **seule** méthode du moteur (`Partie.valider_placement`), que le placement vienne d'un humain ou de l'IA. Elle renvoie un résultat explicite :

| Code | Signification |
|---|---|
| `ok` | Placement autorisé. |
| `partie_terminee` | La partie est déjà terminée. |
| `personnage_inconnu` | Le nom du personnage n'existe pas. |
| `position_invalide` | La position est hors de la zone du camp. |
| `energie_insuffisante` | L'énergie du camp est inférieure au coût du personnage. |

Les contrôles sont faits dans cet ordre : le premier qui échoue donne le code renvoyé.

Lorsque le placement est accepté, le coût est déduit de l'énergie **du camp** et le personnage rejoint immédiatement le champ de bataille.

## 7. Gestion de l'énergie

L'énergie est nécessaire pour déployer des personnages. **Chaque camp a sa propre réserve.**

Valeurs du profil Normal, identiques pour les deux camps :

| Paramètre | Valeur |
|---|---:|
| Énergie initiale | 5 |
| Énergie maximale | 10 |
| Régénération | 1 point par seconde |

Chaque personnage possède un coût :

| Personnage | Coût |
|---|---:|
| Golem | 5 |
| Ninja | 3 |
| Archer | 3 |
| Dragon | 5 |
| Pirate | 4 |
| Mage | 4 |

Le coût effectivement payé est le coût du personnage multiplié par `cout_personnages` du camp (1,0 sur tous les profils actuels).

L'énergie se régénère automatiquement, sans jamais dépasser le maximum : une énergie pleine qui n'est pas dépensée est perdue.

## 8. Déplacements et combats

Une fois déployés, les personnages agissent automatiquement, de la même façon dans les deux camps.

### 8.1. Recherche des adversaires

Chaque personnage recherche en priorité les soldats adverses situés à moins de 120 pixels.

S'il n'en trouve aucun, il recherche une tour adverse encore vivante.

Parmi les cibles disponibles, il choisit la plus proche.

### 8.2. Déplacement

Si la cible est trop éloignée, le personnage se déplace en ligne droite vers elle, à une vitesse qui dépend de ses caractéristiques et du multiplicateur de vitesse de son camp.

Chaque personnage possède une portée d'attaque qui détermine la distance à partir de laquelle il peut frapper (portée du personnage + rayon de la cible).

### 8.3. Attaque

Lorsque la cible est à portée, le personnage attaque automatiquement. Une attaque inflige des dégâts selon sa puissance d'attaque, au plus une fois par seconde pour un même personnage.

Les avantages et les faiblesses modifient les dégâts infligés à un autre soldat (pas à une tour).

## 9. Forces et faiblesses

Chaque personnage a un avantage contre un autre personnage et une faiblesse face à un autre.

| Personnage | Fort contre | Faible contre |
|---|---|---|
| Golem | Ninja | Mage |
| Ninja | Archer | Golem |
| Archer | Dragon | Ninja |
| Dragon | Pirate | Archer |
| Pirate | Mage | Dragon |
| Mage | Golem | Pirate |

- Avantage : les dégâts sont multipliés par 1,5.
- Faiblesse : les dégâts sont multipliés par 0,6.
- Aucune relation : les dégâts restent normaux.

Ces deux coefficients dépendent du profil de difficulté (voir `levels.md`) ; les valeurs ci-dessus sont celles du profil Normal.

## 10. Les tours

Chaque camp possède trois tours. Les tours sont des éléments défensifs qui attaquent automatiquement les soldats adverses à proximité.

| | Camp A | Camp B |
|---|---:|---:|
| Points de vie par tour | 900 | 1 500 |
| Dégâts par tir | 25 | 8 |

(Valeurs du profil Normal. Le profil `duel` donne 900 PV et 25 dégâts aux deux camps.)

Caractéristiques communes aux deux camps :

- portée : 130 pixels ;
- délai de recharge entre deux tirs : 1,2 seconde ;
- cible : le soldat adverse le plus proche à portée.

Une tour est détruite lorsqu'elle atteint zéro point de vie, sans aucun plancher de protection. Une tour détruite ne tire plus et ne peut plus être ciblée.

## 11. Renforts de l'intelligence artificielle

Un camp piloté par l'IA envoie des renforts en vagues. Son comportement détaillé est décrit dans `ai.md`. En résumé :

- une vague est tentée toutes les 7 secondes (profil Normal) ;
- chaque vague contient un personnage (profil Normal) tiré au hasard parmi ceux que le camp peut payer ;
- la position horizontale est tirée au hasard entre 60 et 420 pixels ;
- la position verticale est à 180 pixels du bord arrière du camp (y = 180 pour le camp B, y = 420 pour le camp A) ;
- **l'IA paie l'énergie de son camp et subit la même validation qu'un humain** : si elle n'a pas assez d'énergie, elle n'envoie rien et réessaie dès qu'elle le peut.

La puissance de ses soldats est réglée par les multiplicateurs de son camp (PV, attaque, vitesse), voir `levels.md`.

## 12. Destruction des unités

Lorsqu'un personnage perd tous ses points de vie, il est détruit : il ne participe plus aux combats et est retiré de la liste des soldats actifs à la fin du pas.

Les tours sont détruites lorsqu'elles atteignent zéro point de vie (voir § 10).

## 13. Fin de partie

### 13.1. Détermination

À la fin de chaque pas, le moteur regarde quels camps ont encore au moins une tour vivante :

- les deux camps en ont : la partie continue ;
- un seul en a : la partie est terminée et ce camp est le **vainqueur** ;
- aucun n'en a : la partie est terminée sans vainqueur, c'est une **égalité**.

L'état de la partie passe alors de `en_cours` à `terminee` et ne change plus. Chaque camp lit son résultat avec `issue_pour(camp)` : `victoire`, `defaite`, `egalite` (ou `en_cours` tant que la partie n'est pas finie).

### 13.2. Destruction simultanée

Si les dernières tours des deux camps sont détruites au cours du même pas de simulation, la partie est une **égalité**. Il n'y a pas de priorité accordée à un camp.

### 13.3. Conséquences

Une fois la partie terminée :

- plus rien n'évolue : ni énergie, ni soldats, ni tours, ni décisions de l'IA ;
- tout placement est refusé (`partie_terminee`) ;
- un message **VICTOIRE !**, **DÉFAITE !** ou **ÉGALITÉ** apparaît au centre du terrain, du point de vue du camp qui regarde.

La seule commande utile est alors **Échap**, qui quitte la partie et ramène au menu. Pour rejouer, on lance une nouvelle partie depuis le menu : il n'y a pas de relance à la touche.

## 14. Commandes du jeu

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
| P | Afficher ou masquer les portées |
| Échap | Quitter la partie et revenir au menu |

## 15. Conseils stratégiques

Pour remporter une partie, il est conseillé de :

- surveiller régulièrement son énergie, et ne pas la laisser pleine : elle ne dépasse pas 10 ;
- choisir ses personnages en fonction des adversaires ;
- utiliser le Golem pour sa résistance ;
- utiliser le Ninja pour sa vitesse ;
- profiter de la portée de l'Archer et du Mage ;
- utiliser le Dragon pour sa puissance d'attaque ;
- adapter ses choix aux unités présentes sur le terrain.

## 16. Conclusion

La Bataille des Tours est un jeu de stratégie en temps réel fondé sur le déploiement d'unités, la gestion de l'énergie et les affrontements automatiques.

Les deux camps obéissent aux mêmes règles : seules des valeurs de paramètres, réglées par le profil de difficulté, peuvent les différencier. Le vainqueur est celui qui détruit toutes les tours adverses en gérant le mieux ses ressources.

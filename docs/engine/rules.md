# Règles du jeu

- **Statut :** Référence
- **Domaine :** Moteur
- **Dernière vérification :** 2026-12-17 (lecture du code ; tests non exécutés)
- **Documents associés :** [`characters.md`](characters.md), [`levels.md`](levels.md), [`ai.md`](ai.md)

## 1. Objectif et terrain

**La Bataille des Tours** est un jeu de stratégie en temps réel. Deux camps déploient des personnages pour détruire les trois tours de l'adversaire.

Le terrain mesure 480 × 600 pixels. Il est partagé en deux zones :

| Camp | Zone | Conditions de placement |
|---|---|---|
| A | Moitié basse | `0 ≤ x < 480` et `300 < y < 600` |
| B | Moitié haute | `0 ≤ x < 480` et `0 < y < 300` |

La ligne médiane et les bords horizontaux sont exclus des zones de pose. Les dimensions, positions des tours et fonctions géométriques sont définies dans `commun/terrain.py`.

Les deux camps suivent les mêmes règles. Le profil de partie peut leur attribuer des paramètres différents ; voir [`levels.md`](levels.md).

## 2. État initial et objectif

Par défaut, chaque camp commence avec trois tours. Dans le profil Normal, chaque camp commence avec 5 points d'énergie, dispose d'un maximum de 10 et régénère 1 point par seconde.

Les caractéristiques des six personnages, leurs coûts et leurs relations de force/faiblesse sont décrits dans [`characters.md`](characters.md). Les valeurs de départ et les profils de difficulté sont détaillés dans [`levels.md`](levels.md).

Un camp gagne lorsqu'il détruit toutes les tours adverses.

## 3. Temps et ordre de simulation

Le moteur fonctionne à pas fixe de 20 Hz. Un appel à `Partie.avancer()` représente exactement `DT = 0,05 s` de temps de jeu. Le moteur ne lit pas l'horloge : la boucle qui l'héberge convertit le temps réel en un nombre entier de pas.

Chaque pas suit cet ordre :

1. régénération de l'énergie de chaque camp, sans dépasser son maximum ;
2. décisions des IA et application de leurs poses via la validation commune ;
3. déplacement ou attaque de chaque soldat vivant ;
4. tir de chaque tour vivante ;
5. retrait des soldats détruits et mise à jour des tirs temporaires ;
6. détermination de l'état de la partie.

Si la partie est déjà terminée, `avancer()` ne fait rien. Les durées de recharge et de régénération sont exprimées en secondes de simulation, indépendamment de la fréquence de rendu graphique.

## 4. Placement des personnages

Un placement est accepté uniquement si :

1. la partie est en cours ;
2. le nom du personnage est connu ;
3. la position appartient à la zone du camp ;
4. le camp dispose de l'énergie nécessaire.

`Partie.valider_placement()` applique ces contrôles dans cet ordre et renvoie le premier résultat d'échec rencontré.

| Code | Signification |
|---|---|
| `ok` | Placement autorisé |
| `partie_terminee` | La partie est terminée |
| `personnage_inconnu` | Le personnage n'existe pas |
| `position_invalide` | La position est hors de la zone du camp |
| `energie_insuffisante` | L'énergie disponible ne couvre pas le coût |

`Partie.poser_avec_resultat()` applique le placement accepté : le coût est déduit de l'énergie du camp et un soldat est créé. Un refus ne modifie pas l'état de la partie.

Le coût est le coût de base du personnage multiplié par `camp.cout_personnages`. L'IA et les commandes humaines passent par cette même validation.

## 5. Énergie

Chaque camp possède sa propre réserve. À chaque pas, le moteur ajoute `energie_par_seconde × DT`, sans dépasser `energie_max`.

Un placement accepté déduit immédiatement son coût. Une réserve pleine ne génère pas d'énergie supplémentaire : la régénération excédentaire est perdue.

Les valeurs d'énergie ne sont pas nécessairement identiques entre les camps ; elles dépendent du profil et des paramètres de camp.

## 6. Déplacements et combats des soldats

Les soldats des deux camps utilisent le même comportement.

### Ciblage

Un soldat recherche d'abord les soldats adverses vivants situés à une distance strictement inférieure à `rayon_detection` (120 pixels par défaut). S'il en trouve, il choisit le plus proche.

S'il n'en trouve aucun, il choisit la tour adverse vivante la plus proche. Il n'existe pas de recherche de tour si au moins un soldat adverse est dans le rayon de détection.

### Déplacement et attaque

Si la cible est à une distance supérieure à la portée du personnage augmentée du rayon de la cible, le soldat se déplace en ligne droite vers elle, à sa vitesse effective.

Sinon, si son délai de recharge est écoulé, il attaque. Les dégâts de base sont ceux du personnage, après application du multiplicateur d'attaque du camp. Le délai entre deux attaques est défini par `recharge_attaque`.

Les avantages et faiblesses entre personnages modifient les dégâts selon les coefficients du profil. Ils ne s'appliquent pas aux tours. Les valeurs et relations sont documentées dans [`characters.md`](characters.md) et [`levels.md`](levels.md).

## 7. Tours

Chaque camp possède trois tours par défaut. Une tour vivante tire automatiquement sur le soldat adverse vivant le plus proche situé strictement à moins de `portee_tour` (130 pixels par défaut).

Une tour ne tire que lorsque son délai de recharge est écoulé. Les dégâts dépendent du paramètre `degats_tour` de son camp ; le délai est `recharge_tour`.

Une tour atteint sa destruction à zéro PV. Il n'existe pas de plancher de protection. Une tour détruite ne tire plus et n'est plus une cible valide.

Les PV et dégâts des tours peuvent différer entre les camps selon le profil de difficulté.

## 8. Renforts de l'IA

Un camp déclaré dans `camps_ia` reçoit un contrôleur IA. Par défaut, le camp B est piloté par l'IA.

L'IA propose des placements par vagues selon `ParametresIA`. Elle choisit parmi les personnages que son budget d'énergie permet de payer et propose des positions dans les limites configurées. Le moteur valide ensuite chaque pose comme une commande humaine.

Le détail du délai, du tirage aléatoire et du comportement en cas d'énergie insuffisante est décrit dans [`ai.md`](ai.md).

## 9. Destruction et fin de partie

Un soldat dont les PV atteignent zéro est considéré comme détruit. Il ne participe plus aux actions et est retiré de la liste des soldats actifs à la fin du pas de simulation.

À la fin de chaque pas, le moteur vérifie la présence d'au moins une tour vivante dans chaque camp :

- les deux camps ont encore une tour : la partie continue ;
- seul A ou B a encore une tour : ce camp gagne ;
- aucun camp n'a de tour vivante : la partie se termine sur une égalité.

L'état passe de `en_cours` à `terminee`. `Partie.issue_pour(camp)` renvoie `en_cours`, `victoire`, `defaite` ou `egalite`.

Une fois la partie terminée, la simulation ne progresse plus et les placements sont refusés avec le code `partie_terminee`. L'abandon est également pris en charge par `Partie.terminer_par_abandon(camp)` : le camp qui abandonne perd, sauf si la partie est déjà terminée.

## 10. Périmètre de ce document

Ce document décrit les règles de simulation et les contrats métier du moteur. Les commandes clavier/souris, l'affichage des portées, les messages de fin de partie et la navigation vers le menu relèvent du client graphique ; ils ne sont pas des règles du moteur.

Les valeurs numériques configurables ne sont pas toutes répétées ici : leur source de référence est [`levels.md`](levels.md). Les caractéristiques et contres des personnages sont définis dans [`characters.md`](characters.md).

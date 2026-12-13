# Architecture du moteur de jeu

- **Statut :** Référence
- **Domaine :** Moteur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `architecture/overview.md`, `engine/rules.md`, `server/simulation_loop.md`

## 1. Objet du document

Ce document décrit l'architecture du moteur de **La Bataille des Tours** à partir de l'implémentation présente dans `src/aiematour/` et des documents de conception associés.

Le moteur porte les règles et l'évolution d'une partie. Il ne dessine rien, ne lit pas les entrées clavier et ne gère pas directement les connexions réseau. Il doit pouvoir être appelé par une boucle locale ou par le serveur sans dépendre de l'interface graphique.

Les principaux fichiers concernés sont :

```text
src/aiematour/
├── commun/
│   ├── camp.py
│   ├── personnages.py
│   ├── terrain.py
│   └── temps.py
└── server/
    ├── ai.py
    └── moteur/
        ├── __init__.py
        ├── parametres.py
        └── regles.py
```

> **Périmètre.** Le cœur de la simulation est actuellement concentré dans `server/moteur/regles.py`. Le répertoire est nommé `server/moteur`, mais la classe `Partie` reste un moteur de simulation indépendant du transport réseau et de l'affichage.

## 2. Principes d'architecture

Le moteur suit plusieurs principes structurants :

1. **Séparation simulation / présentation** : les règles manipulent des coordonnées, des états et des valeurs numériques ; elles ne dessinent pas les unités.
2. **Pas de dépendance à l'horloge** : une avancée du moteur correspond toujours à un pas fixe de 0,05 seconde.
3. **Règles communes aux camps** : les camps A et B suivent les mêmes mécanismes. Les différences de puissance et d'économie sont des paramètres.
4. **Validation centralisée des actions** : les placements humains et ceux de l'IA passent par la même validation métier.
5. **État isolé par partie** : énergie, unités, tours, IA, identifiants et générateur aléatoire appartiennent à une instance de `Partie`.
6. **Reproductibilité** : une graine donnée, les mêmes règles et les mêmes actions permettent de reproduire l'évolution aléatoire de la partie.
7. **Décision séparée de l'exécution** : l'IA propose des placements ; le moteur reste seul responsable de les accepter et de les appliquer.

## 3. Vue d'ensemble des responsabilités

| Élément | Responsabilité |
|---|---|
| `commun/camp.py` — `Camp` | Identifie les deux camps et permet d'obtenir le camp adverse. |
| `commun/terrain.py` | Définit les dimensions du terrain, les zones de pose et les positions initiales des tours. |
| `commun/personnages.py` | Décrit les six personnages et leurs caractéristiques de base. |
| `commun/temps.py` | Définit le pas fixe et l'accumulateur qui convertit le temps réel en pas de simulation. |
| `moteur/parametres.py` | Regroupe les paramètres propres à chaque camp et ceux de l'IA. |
| `moteur/regles.py` — `Regles` | Porte les paramètres communs et les profils de difficulté. |
| `moteur/regles.py` — `Partie` | Détient l'état d'une partie, valide les placements et orchestre chaque pas. |
| `moteur/regles.py` — `Soldat`, `Tour` | Représentent les unités combattantes et les tours. |
| `server/ai.py` | Décide des placements proposés par un camp contrôlé par l'IA. |

### Dépendances principales

```text
commun/
  camp.py ───────────────┐
  terrain.py ────────────┤
  personnages.py ────────┤
  temps.py ──────────────┤
                         ▼
server/ai.py ◄── moteur/parametres.py
      ▲                  ▲
      └──── moteur/regles.py
```

`regles.py` utilise l'IA et les paramètres du moteur. `ai.py` dépend des paramètres et des types communs, mais ne dépend pas de `Partie` : cela évite une dépendance circulaire et maintient l'IA dans un rôle de contrôleur.

## 4. Modèle de données d'une partie

### 4.1. Camps

`Camp` est une énumération à deux valeurs : `Camp.A` et `Camp.B`. La logique ne suppose pas qu'un camp est toujours humain ou toujours contrôlé par l'ordinateur.

En mode solo habituel, le camp A est contrôlé par le joueur et le camp B par l'IA. Cette attribution relève de la configuration de la partie, pas de la définition des règles.

### 4.2. Terrain

Le terrain logique mesure **480 × 600** unités de jeu.

- Le camp B occupe la moitié supérieure : `0 < y < 300`.
- Le camp A occupe la moitié inférieure : `300 < y < 600`.
- Pour les deux camps, l'abscisse doit vérifier `0 ≤ x < 480`.
- La ligne médiane n'appartient à aucune zone de pose.

Les fonctions de `commun/terrain.py` centralisent ces conventions :

- `zone_de_pose(camp)` renvoie les bornes verticales ;
- `en_zone_de_pose(camp, x, y)` vérifie un placement ;
- `y_depuis_le_fond(camp, distance)` calcule une ordonnée à partir du bord arrière ;
- `positions_tours(camp)` fournit les positions initiales des tours.

Le moteur et le client partagent ces coordonnées : le client peut donc représenter le même terrain sans redéfinir sa géométrie.

### 4.3. Personnages

`commun/personnages.py` définit les six personnages sous forme d'instances immuables de `Personnage` :

- Golem
- Ninja
- Archer
- Dragon
- Pirate
- Mage

Chaque fiche contient les points de vie, l'attaque, la vitesse, la portée, le coût en énergie, un avantage et une faiblesse. `PAR_NOM` permet de retrouver une fiche à partir de son nom.

Ces valeurs sont les caractéristiques de base. À la création d'un soldat, le moteur applique les multiplicateurs du camp pour calculer ses PV, son attaque et sa vitesse effectifs.

### 4.4. Entités dynamiques

Une instance de `Partie` maintient notamment :

| Attribut | Contenu |
|---|---|
| `regles` | Configuration de règles utilisée pendant toute la partie. |
| `seed`, `_rng` | Graine et générateur pseudo-aléatoire propres à la partie. |
| `energie` | Réserve d'énergie de chaque camp. |
| `ia` | Dictionnaire des contrôleurs IA présents, indexé par camp. |
| `soldats` | Soldats actuellement actifs. |
| `tours` | Tours des deux camps, y compris celles qui ont été détruites. |
| `tirs` | Effets temporaires de tir destinés à la représentation visuelle. |
| `_prochain_id_soldat` | Prochain identifiant à attribuer à un soldat. |
| `etat`, `vainqueur` | État terminal et camp vainqueur éventuel. |

Les identifiants des soldats sont uniques dans la partie et ne sont pas réutilisés après la destruction d'une unité. Les tours reçoivent également un identifiant à leur création.

`Soldat` et `Tour` portent leurs coordonnées, leur camp, leurs points de vie et leur temporisation de recharge. Leur propriété `vivant` indique si leurs PV sont strictement positifs.

## 5. Paramétrage des règles

### 5.1. Paramètres par camp

`ParametresCamp` est une dataclass immuable. Elle regroupe les valeurs susceptibles de différer entre les camps :

- énergie maximale, énergie initiale et régénération par seconde ;
- coefficient de coût des personnages ;
- points de vie et dégâts des tours ;
- multiplicateurs de PV, d'attaque et de vitesse des soldats.

`Regles.pour(camp)` renvoie les paramètres du camp demandé.

### 5.2. Paramètres communs

`Regles` contient également les valeurs communes aux deux camps :

- portée des tours ;
- délai de recharge des tours ;
- nombre de tours ;
- rayon des tours ;
- rayon de détection des soldats ;
- délai de recharge des attaques ;
- multiplicateurs d'avantage et de faiblesse.

Le fait de séparer paramètres par camp et paramètres communs évite de dupliquer l'algorithme de simulation pour les deux côtés.

### 5.3. Profils de difficulté

Les profils sont définis dans `regles.py` et rassemblés dans le dictionnaire `NIVEAUX` :

- `decouverte`
- `facile`
- `normal`
- `difficile`
- `expert`
- `cheat`
- `duel`

Un profil est un objet `Regles` : il ajuste des valeurs, sans introduire une variante de l'algorithme de combat. Le profil `duel` configure notamment les deux camps de façon identique.

## 6. Cycle de vie d'une partie

### 6.1. Création

`Partie(regles=REGLES_NORMAL, seed=None, camps_ia=(Camp.B,))` initialise une nouvelle simulation.

À la création :

1. le profil de règles est conservé ;
2. une graine est fournie ou générée ;
3. un `random.Random` privé est initialisé avec cette graine ;
4. l'énergie initiale de chaque camp est chargée ;
5. une IA est créée pour chaque camp mentionné dans `camps_ia` ;
6. les soldats et les effets temporaires sont initialisés à vide ;
7. les tours sont créées à leurs positions fixes, dans l'ordre B puis A ;
8. l'état de la partie est vérifié.

Le paramètre `camps_ia` permet donc de configurer une partie avec une IA sur un seul camp, sur les deux camps, ou sans IA.

### 6.2. Avancement à pas fixe

`Partie.avancer()` fait progresser la simulation d'un seul pas, soit `DT = 0,05 s`. La méthode ne reçoit ni durée ni heure courante.

La constante est définie dans `commun/temps.py` :

- fréquence : 20 pas par seconde ;
- durée d'un pas : 0,05 seconde ;
- toutes les temporisations du moteur sont exprimées en secondes de simulation.

C'est l'appelant — boucle de jeu locale ou boucle serveur — qui mesure le temps réel et détermine combien de fois appeler `avancer()`.

`AccumulateurDePas` sert à convertir un temps écoulé en nombre entier de pas. Il conserve le reliquat inférieur à un pas et plafonne le rattrapage à `MAX_RATTRAPAGE` (0,25 s) pour éviter une longue simulation de rattrapage après un blocage.

### 6.3. Ordre d'exécution d'un pas

Lorsque la partie est encore en cours, `Partie.avancer()` exécute les opérations dans cet ordre :

1. **Régénération de l'énergie** : chaque réserve augmente selon le taux de son camp, sans dépasser le maximum.
2. **Décisions des IA** : chaque IA appelée propose zéro ou plusieurs placements pour son camp.
3. **Application des placements** : chaque proposition passe par `poser_avec_resultat`, donc par la validation métier commune.
4. **Actions des soldats** : chaque soldat vivant recherche une cible, se déplace ou attaque.
5. **Actions des tours** : chaque tour vivante recherche le soldat adverse le plus proche à portée et peut tirer.
6. **Nettoyage** : les soldats détruits sont retirés de la liste active et les effets de tir temporaires sont décrémentés.
7. **Vérification de fin** : le moteur détermine si la destruction des tours a terminé la partie.

Si la partie est déjà terminée au début de l'appel, `avancer()` retourne immédiatement sans modifier la simulation.

## 7. Validation et application des placements

### 7.1. Point d'entrée métier unique

La validation est centralisée dans `Partie.valider_placement(camp, nom, x, y)`. Cette méthode ne modifie pas l'état de la partie. Elle renvoie un `ResultatAction` immuable contenant :

- `acceptee` : booléen ;
- `code` : code stable du résultat ;
- `message` : explication ;
- `cout` : coût calculé.

Les contrôles sont réalisés dans cet ordre :

1. la partie est-elle encore en cours ?
2. le personnage est-il connu ?
3. la position appartient-elle à la zone du camp ?
4. le camp dispose-t-il de l'énergie nécessaire ?

Les codes de refus sont `partie_terminee`, `personnage_inconnu`, `position_invalide` et `energie_insuffisante`. Un placement accepté renvoie le code `ok`.

### 7.2. Application

`Partie.poser_avec_resultat(camp, nom, x, y)` appelle la validation. En cas de refus, il renvoie le résultat sans modifier la partie.

En cas d'acceptation, il :

1. déduit le coût de l'énergie du camp ;
2. crée un `Soldat` avec les caractéristiques ajustées par les paramètres du camp ;
3. attribue un identifiant unique ;
4. ajoute le soldat à la liste active.

Cette séparation permet au client, à l'IA et au futur serveur de soumettre des actions à la même règle métier.

## 8. Déplacements et combats

### 8.1. Choix de la cible

Pour chaque soldat vivant, `Partie._agir(soldat, dt)` :

1. recherche les soldats adverses vivants ;
2. retient ceux situés à moins de `rayon_detection` ;
3. si au moins un soldat adverse est proche, choisit parmi eux ; sinon, considère les tours adverses encore vivantes ;
4. sélectionne la cible la plus proche.

Les soldats adverses proches sont donc prioritaires sur les tours, même si une tour est plus proche.

### 8.2. Déplacement

Si la cible est au-delà de la portée d'attaque du soldat (portée du personnage augmentée du rayon de la cible), le soldat se déplace en ligne droite vers elle.

Le déplacement dépend de sa vitesse effective et de la durée du pas :

`distance_parcourue = vitesse × dt`

Le code ramène cette distance à un déplacement proportionnel à l'écart entre le soldat et sa cible.

### 8.3. Attaque des soldats

Lorsque la cible est à portée et que la recharge du soldat est terminée, le soldat inflige ses dégâts d'attaque.

Contre un autre soldat, les dégâts sont ajustés selon les relations `fort_contre` et `faible_contre` du personnage attaquant et les multiplicateurs du profil. Ces coefficients ne s'appliquent pas aux tours.

Après une attaque, la recharge du soldat est réinitialisée à `recharge_attaque`. Les PV d'une cible ne sont pas protégés contre une valeur négative par `Soldat.blesser` ; le nettoyage se base sur `vivant` (PV strictement positifs).

### 8.4. Attaque des tours

`Partie._tirer(tour, dt)` décrémente la recharge de la tour. Lorsqu'elle est prête, elle recherche les soldats adverses vivants situés à moins de `portee_tour`.

La cible est le soldat le plus proche. La tour lui inflige les dégâts définis pour son camp et recharge son délai. Une tour détruite ne tire plus.

### 8.5. Effets de tir

Le moteur ajoute à `partie.tirs` des informations de départ, d'arrivée, de durée et de camp lorsqu'un soldat ou une tour attaque. Ces éléments sont des données temporaires destinées à l'affichage ; ils ne constituent pas des projectiles simulés avec une trajectoire ou une collision indépendante.

## 9. Économie d'énergie

Chaque camp possède une réserve indépendante.

À chaque pas, le moteur ajoute :

`energie_par_seconde × DT`

La réserve est plafonnée à `energie_max`. Le coût d'un personnage est :

`personnage.cout × ParametresCamp.cout_personnages`

Le moteur prélève ce coût uniquement lorsqu'un placement est accepté. Le système de validation garantit ainsi qu'un camp ne peut pas déployer un personnage qu'il ne peut pas payer.

L'IA reçoit l'énergie disponible et une fonction de calcul des coûts. Elle prépare son budget de vague, mais le moteur demeure responsable du prélèvement effectif.

## 10. Intelligence artificielle

L'IA est définie dans `server/ai.py` par `IntelligenceArtificielle` et `ActionPose`.

`decider(dt, energie, cout_de)` retourne une liste de propositions de placement. L'IA :

- gère le délai entre deux vagues ;
- choisit des personnages qu'elle peut payer avec son budget courant ;
- choisit une abscisse dans l'intervalle configuré ;
- calcule l'ordonnée en fonction du camp et de la distance au fond ;
- ne crée pas directement de soldat et ne modifie pas l'énergie.

Le moteur applique chaque `ActionPose` en appelant `poser_avec_resultat`. L'IA ne bénéficie donc d'aucune règle privilégiée.

Chaque partie possède son propre générateur aléatoire. Celui-ci est transmis à ses instances d'IA : les décisions aléatoires d'une partie ne dépendent pas de l'état global du module `random`.

## 11. Fin de partie

`Partie.actualiser_etat()` vérifie si chaque camp possède encore au moins une tour vivante.

- Si les deux camps ont encore une tour vivante, la partie reste `en_cours`.
- Si un seul camp conserve une tour vivante, la partie devient `terminee` et ce camp est vainqueur.
- Si aucun camp ne conserve de tour vivante, la partie devient `terminee` avec `vainqueur = None`, ce qui représente une égalité.

`Partie.issue_pour(camp)` traduit cet état en `en_cours`, `victoire`, `defaite` ou `egalite` du point de vue du camp demandé.

La vérification finale est effectuée après la résolution complète du pas : les destructions survenues pendant le même pas peuvent donc conduire à une égalité.

## 12. Reproductibilité et isolation

La reproductibilité repose sur plusieurs choix :

- pas de simulation constant ;
- temporisations exprimées en temps de simulation ;
- générateur pseudo-aléatoire propre à chaque partie ;
- ordre d'exécution déterministe des phases du pas ;
- identifiants attribués par la partie ;
- absence de dépendance à l'horloge ou à Pygame dans `Partie`.

Deux parties initialisées avec la même graine, les mêmes règles et les mêmes actions doivent suivre la même évolution, sous réserve d'un ordre identique des actions reçues.

L'isolation est également importante pour héberger plusieurs parties dans un même processus : les listes d'entités, réserves, IA, compteurs d'identifiants et générateurs aléatoires ne sont pas partagés entre instances de `Partie`.

## 13. Interfaces avec le reste de l'application

### 13.1. Avec le client

Le client peut afficher l'état du moteur et soumettre des placements. Il ne doit pas réimplémenter les règles de coût, de zone ou de combat : les décisions métier appartiennent à `Partie`.

Le moteur ne dépend pas de Pygame ou de Tkinter. Les coordonnées logiques et les données de partie peuvent ainsi être présentées par différentes interfaces.

### 13.2. Avec la boucle de simulation

La boucle appelante utilise `AccumulateurDePas` pour transformer le temps réel en appels à `Partie.avancer()`. Le moteur ne décide ni de la fréquence de rendu ni du rythme d'envoi des messages réseau.

### 13.3. Avec le serveur et le protocole réseau

Le moteur constitue le cœur autoritaire de la simulation côté serveur : les actions reçues d'un client doivent être validées et appliquées par ses méthodes métier. Le transport WebSocket, les connexions, les files d'actions et la sérialisation sont des responsabilités des couches serveur/protocole, pas de `Partie`.

La présence de ces interfaces dans l'architecture ne signifie pas que tous les parcours réseau sont déjà intégrés au moteur. Le moteur décrit ici expose les primitives de simulation et de placement ; l'orchestration réseau relève des modules dédiés.

## 14. Tests associés

Les tests présents dans l'archive `tests.zip` couvrent plusieurs propriétés importantes du moteur :

| Domaine | Fichiers de tests concernés | Vérifications principales |
|---|---|---|
| Règles et état terminal | `test_etats_partie.py` | Victoire, défaite, égalité et arrêt après fin de partie. |
| Pas fixe | `test_pas_fixe.py`, `tests/commun/test_temps.py` | Un appel à `avancer()` correspond à un pas ; temporisations et accumulateur. |
| IA et intégration | `test_ai.py`, `test_regles_ai.py`, `test_reference_ia.py` | Décisions, coûts, zones, graine et traces de référence. |
| Identifiants | `test_ids_entites.py` | Attribution et unicité des identifiants. |
| Gestion de parties | `test_game_manager.py`, `test_game_loop.py` | Isolation et orchestration autour des parties. |
| Sérialisation | `test_serializer.py`, `test_deserializer.py` | Conversion des données de partie et des actions. |

Cette liste décrit les tests identifiés dans l'archive fournie ; elle ne constitue pas une affirmation que toute la suite a été exécutée ou qu'elle passe dans l'environnement courant.

## 15. Limites et points d'attention de l'implémentation actuelle

Les points suivants décrivent l'état du code inspecté, et non des fonctionnalités supposées :

- **Simulation centralisée** : la majorité des règles et du cycle de vie sont regroupés dans `regles.py`. Une extraction ultérieure en modules plus spécialisés pourrait réduire la taille de ce fichier, mais n'est pas nécessaire pour comprendre le fonctionnement actuel.
- **IA intégrée à `Partie`** : `Partie.avancer()` appelle directement les IA configurées. Les actions humaines ou réseau doivent être injectées par la couche d'orchestration et passer par la même méthode de placement.
- **Cibles et déplacements simples** : la recherche de cible et le mouvement sont calculés directement à chaque pas ; il n'y a pas de système de navigation ou de trajectoire complexe décrit dans le code examiné.
- **Tirs non physiques** : `tirs` contient des effets temporaires d'affichage, pas des entités de projectile avec une simulation autonome.
- **Gestion des soldats détruits** : les soldats morts sont retirés à la fin du pas ; les tours détruites restent dans la collection des tours avec `vivant == False`.
- **Pas de sauvegarde complète décrite ici** : le document ne spécifie pas de format de sauvegarde/restauration de l'état interne complet d'une partie.

## 16. Évolutions architecturales possibles

Les pistes suivantes sont cohérentes avec la séparation actuelle, mais ne doivent pas être considérées comme déjà implémentées :

1. **Formaliser un contrôleur commun** pour les humains et les IA : chacun produirait des actions, tandis que `Partie` conserverait la validation et l'application.
2. **Exposer une vue en lecture seule à l'IA** si des stratégies nécessitent de connaître les unités et les tours, sans lui donner le droit de modifier l'état.
3. **Découper `regles.py`** lorsque le volume le justifiera : entités, validation, combat, économie et cycle de partie pourraient devenir des modules distincts.
4. **Renforcer les tests d'intégration** entre actions réseau, validation métier et progression déterministe de la partie.
5. **Définir explicitement la frontière de sérialisation** entre état interne du moteur et représentation échangée avec les clients.

Le principe à préserver lors de ces évolutions est simple : **une seule implémentation des règles métier**, indépendante de l'interface et du transport, qui reste l'autorité pour valider les actions et faire évoluer la partie.

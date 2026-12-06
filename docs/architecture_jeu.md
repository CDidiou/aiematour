# Séparation des responsabilités de `jeu.py`

## Objectif

`jeu.py` était à la fois le point d'entrée de l'application, le module de rendu,
le contrôleur clavier/souris, le gestionnaire de fenêtre et la boucle de jeu.
Cette organisation rendait les évolutions difficiles et liait trop fortement
le moteur à Pygame.

La refactorisation conserve le comportement de la version Pygame, mais répartit
les responsabilités dans des modules spécialisés.

## Nouvelle répartition

| Module | Responsabilité |
| --- | --- |
| `jeu.py` | Point d'entrée et orchestration générale : configuration, choix des règles, initialisation, boucle et fermeture de Pygame. |
| `affichage.py` | Rendu : dessin du terrain, des tours, soldats, tirs, panneaux, barres de vie, textes, écrans de fin de partie et chargement des images. |
| `controles.py` | Traduction des événements Pygame en actions : quitter, recommencer (victoire ou défaite), sélectionner un personnage et demander une pose. |
| `resolution.py` | Conversion entre coordonnées de la fenêtre et coordonnées logiques du jeu, redimensionnement et affichage de la surface. |
| `regles.py` | État (`en_cours`, `victoire`, `defaite`), simulation et validation métier des actions. Il ne doit pas dépendre de Pygame. |
| `ai.py` | Décisions d'apparition des ennemis (non sollicité une fois la partie terminée). |

## Flux principal

1. `jeu.main()` charge la configuration et sélectionne le profil de règles.
2. `creer_fenetre()` initialise la fenêtre Pygame.
3. `charger_images()` prépare les ressources graphiques.
4. `executer_boucle()` orchestre le temps, les événements, la simulation et l'affichage.
5. `controles.traiter_evenements()` convertit les événements en actions sur `Partie`.
6. `Partie.valider_placement()` décide si l'action est autorisée ; `Partie.poser()` applique uniquement une action valide.
7. `Partie.avancer(dt)` fait progresser le moteur.
8. `affichage.dessiner()` dessine l'état courant.
9. `Resolution` adapte la surface logique à la fenêtre.

## Contrats entre modules

### `affichage.py`

Le module reçoit l'état du moteur et les ressources nécessaires au rendu. Il
ne modifie pas la partie. Il ne crée pas de fenêtre et ne démarre pas Pygame.

### `controles.py`

`traiter_evenements(evenements, partie, resolution, choisi, regles, ecran)`
retourne `(en_cours, partie, choisi, resultat_action)`. Il peut remplacer la
partie lorsque le joueur appuie sur Espace après une **victoire** ou une
**défaite**. Il ne fait pas avancer la simulation et ne dessine rien.

### `jeu.py`

Le module coordonne les autres, mais ne contient plus les détails de dessin ni
les conditions détaillées de traitement des touches et clics. L'import de
`jeu.py` ne déclenche plus l'initialisation de Pygame, la détection d'écran ou
la création d'une fenêtre.

## Nettoyage effectué

L'ancien code contenait une détection Windows du plus grand moniteur et un
positionnement forcé de la fenêtre exécutés au chargement du module. Cette
logique n'était pas utilisée par `main()`, qui créait une fenêtre Pygame
redimensionnable standard. Elle a été retirée plutôt que déplacée : conserver
un bloc mort spécifique à Windows n'aurait pas aidé le portage web.

## Tests

Les tests de `tests/test_jeu.py` vérifient le choix des profils de règles, les
traductions clavier/fermeture et le redémarrage après victoire ou défaite.

`tests/test_etats_partie.py` couvre les trois états de partie, les PV à zéro
sans plancher de protection, la priorité à la victoire en cas de destruction
simultanée, et l'arrêt de la simulation et de l'IA une fois la partie terminée.



## Limites et prochaine étape

Le module `controles.py` utilise encore les événements Pygame et appelle
`Partie.poser()` : c'est normal pour le client desktop actuel. Pour le portage
web, il faudra remplacer cette couche par un adaptateur HTTP/Socket.IO qui
transformera les intentions du navigateur en appels au moteur. `affichage.py`
sera remplacé par le rendu Canvas côté navigateur. `regles.py` et `ai.py`
resteront les briques réutilisables côté serveur.

## Validation des actions du joueur

La validation d'un placement est une règle métier du moteur et non une règle
Pygame. `Partie.valider_placement(nom, x, y)` vérifie, sans modifier la partie :

- que la partie est encore `"en_cours"` (refus si `"victoire"` ou `"defaite"`) ;
- que le personnage demandé existe ;
- que les coordonnées sont dans la zone du joueur ;
- que l'énergie disponible couvre le coût du personnage.

La méthode renvoie un `ResultatAction` immuable avec `acceptee`, `code`,
`message` et `cout`. Les codes actuels sont `ok`, `partie_terminee`,
`personnage_inconnu`, `position_invalide` et `energie_insuffisante`.

`Partie.poser()` appelle cette validation puis effectue les modifications
(énergie et création du soldat) uniquement si elle est acceptée. Son retour
booléen est conservé pour la compatibilité avec les clients existants.
Le contrôleur Pygame ne filtre donc plus les coordonnées du terrain : il
transmet la demande au moteur. La sélection visuelle des cartes reste, elle,
une responsabilité de l'interface.

Cette séparation permet à un futur contrôleur web d'appeler exactement la même
validation sans réimplémenter les règles. Les tests correspondants se trouvent
dans `tests/test_actions_joueur.py`.


## Remontée du résultat d'une action jusqu'à l'interface

Le moteur expose `Partie.poser_avec_resultat(nom, x, y)`. Cette méthode
valide puis applique le placement et renvoie un `ResultatAction` dans tous
les cas. En cas de refus, elle renvoie le résultat de validation sans
modifier l'état de la partie. En cas d'acceptation, elle renvoie le résultat
`ok` après avoir consommé l'énergie et créé le soldat.

Le contrôleur `traiter_evenements()` renvoie maintenant quatre valeurs :
`(en_cours, partie, choisi, resultat_action)`. Le résultat est `None` lorsqu'un
événement ne correspond pas à une tentative de placement. L'orchestrateur
`jeu.py` conserve le dernier résultat non nul et le transmet au rendu.

`affichage.dessiner()` affiche le message correspondant : vert pour une action
acceptée, rouge pour un refus. Le message reste visible jusqu'à la prochaine
tentative de placement.

Pour préserver la compatibilité des appels existants du moteur,
`Partie.poser()` reste disponible et renvoie toujours un booléen. Il délègue
à `poser_avec_resultat()` et renvoie `resultat.acceptee`. Les nouveaux
contrôleurs devraient préférer la méthode détaillée.


## Gestion centralisée des sessions

Le mode desktop utilise lui aussi `GestionnaireParties` (`aiematour.game_manager`)
comme point d'entrée unique pour le cycle de vie d'une partie :

- `desktop/jeu.py` crée le gestionnaire et une session au démarrage ;
- `desktop/controles.py` transmet les placements au gestionnaire et lui demande
  de recommencer la session après une victoire ou une défaite ;
- la boucle Pygame fait avancer la simulation via `GestionnaireParties.avancer` ;
- la session est détruite à la fermeture du jeu.

Le menu Tkinter reste volontairement indépendant : il lance le processus desktop
et lui transmet la difficulté. Le gestionnaire est instancié dans le processus qui
possède réellement la partie. Le moteur `Partie` reste responsable des règles et
de la simulation, mais le desktop ne le pilote plus directement.

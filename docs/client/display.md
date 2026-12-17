# Affichage du jeu --- La Bataille des Tours

- **Statut :** Référence
- **Domaine :** Client
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `resources/architecture.md`, `architecture/overview.md`

## 1. Rôle du client graphique

Le client graphique est réalisé avec **Pygame-ce**. Il présente l'état
d'une partie, traduit les événements clavier/souris en demandes d'action
et orchestre la simulation locale.

Les principaux modules sont :

| Module | Responsabilité |
|---|---|
| `client/game.py` | Point d'entrée de la partie Pygame : initialisation, fenêtre et boucle principale (événements, mise à jour du client, rendu) |
| `client/partie_client.py` | Contrat `PartieClient` : ce que la boucle et les contrôles demandent à une partie, locale ou réseau |
| `client/partie_locale.py` | Adaptateur local du contrat pour le solo : gestionnaire de parties, pas fixes de 20 Hz, vue par le chemin du protocole |
| `client/vue.py` | Vue d'affichage immuable (`VueJeu`) et convertisseur unique depuis un snapshot absolu (`construire_vue`) ; n'importe que `commun` |
| `client/display.py` | Dessin du terrain, des tours, des soldats, des portées, des tirs, du panneau inférieur et des écrans de fin, à partir d'une `VueJeu` |
| `client/controls.py` | Traduction des événements Pygame en sélection ou envoi d'une pose au `PartieClient` |
| `client/resolution.py` | Adaptation de la surface logique à la fenêtre et conversion des coordonnées de souris |
| `client/menu.py` | Menu d'accueil Tkinter : présentation des personnages, choix de difficulté et lancement du jeu |

Le rendu (`display.py`) est découplé du moteur : il ne lit qu'une `VueJeu`
(voir §5.1), et la boucle et les contrôles ne parlent qu'à un
`PartieClient` : ils ne connaissent ni le moteur ni le gestionnaire de
parties. Seul l'adaptateur local (`partie_locale.py`) les importe, avec la
sélection des règles du solo (`game.py`) et l'aiguillage du lancement
(`__main__.py`) ; ces écarts sont listés dans `EXCEPTIONS_CLIENT`
(`tests/architecture/test_dependances.py`).

## 2. Repère logique et dimensions

Le jeu est dessiné dans un repère logique fixe de **480 × 730 pixels** :

| Zone | Dimensions | Coordonnées verticales |
|---|---|---|
| Terrain | 480 × 600 | `y = 0` à `599` |
| Panneau inférieur | 480 × 130 | `y = 600` à `729` |
| Surface complète | 480 × 730 | `y = 0` à `729` |

Les dimensions du terrain et du panneau sont définies dans
`commun/terrain.py` :

-   `LARGEUR_TERRAIN = 480`
-   `HAUTEUR_TERRAIN = 600`
-   `HAUTEUR_PANNEAU = 130`
-   `MILIEU = HAUTEUR_TERRAIN // 2`
-   `CENTRE_X = LARGEUR_TERRAIN // 2`

La surface logique créée par `game.py` conserve ces dimensions quelle que
soit la taille de la fenêtre. Les coordonnées de dessin et de placement
restent donc exprimées dans ce repère.

## 3. Organisation de l'écran

### 3.1. Terrain

Le terrain occupe les 600 premiers pixels de hauteur.
`affichage.dessiner()` y représente :

-   le fond vert ;
-   une bande horizontale bleue au milieu du terrain ;
-   les tours des deux camps ;
-   les soldats présents ;
-   les cercles de portée des tours et des soldats ;
-   les barres de points de vie ;
-   les tirs, dessinés sous forme de segments.

Les tours sont dessinées sous forme de rectangles avec des créneaux. Les
soldats sont représentés par un cercle portant l'image du personnage
lorsqu'elle est disponible. À défaut d'image, le rendu utilise la
couleur du personnage et l'initiale de son nom.

`couleur_camp(camp, mon_camp, theme)` reçoit le camp de l'entité et le camp
du joueur affiché. Dans l'implémentation actuelle, la couleur effective est
sélectionnée par l'identité du camp (`Camp.A` ou `Camp.B`) : le thème consulte
`game.terrain.camp_a` ou `game.terrain.camp_b`, puis les clés de repli
`camps.bleu` ou `camps.rouge` et enfin les couleurs par défaut. Le paramètre
`mon_camp` est transmis par `dessiner(..., camp=...)`, mais ne provoque pas
actuellement d'inversion des couleurs : Camp.A reste associé à la couleur A
et Camp.B à la couleur B quel que soit le point de vue. Les tours détruites
sont dessinées en gris.

### 3.2. Panneau inférieur

Le panneau inférieur occupe les 130 derniers pixels de la surface
logique. Il contient :

-   la barre et la valeur d'énergie du camp affiché ;
-   les six cartes de personnages ;
-   le nom de chaque personnage ;
-   son image si elle a été chargée ;
-   son coût en énergie pour le camp affiché ;
-   la mise en évidence de la carte sélectionnée ;
-   les indications de force et de faiblesse du personnage sélectionné.

La carte sélectionnée est encadrée en jaune. Les rectangles des cartes
et de la barre d'énergie sont calculés par `rectangle_carte()` et
`rectangle_energie()` dans `display.py`.

## 4. Images et ressources graphiques

Les images des personnages sont chargées au démarrage de la partie par
`charger_images(dossier)` dans `display.py`.

Pour chaque personnage de `commun/characters.py`, le client recherche
le fichier indiqué par son attribut `image` dans le répertoire de
ressources fourni par la configuration de l'application.

Comportement en cas de problème :

-   si le fichier est absent, un avertissement est écrit dans les
    journaux ;
-   si le chargement échoue avec une erreur Pygame, une erreur est
    journalisée ;
-   dans les deux cas, le jeu continue avec le rendu de remplacement.

`afficher_image()` redimensionne l'image en conservant ses proportions
et la centre dans la zone demandée.

## 5. Barres de vie, portées et tirs

### Barres de vie

La fonction `barre_vie()` dessine une barre dont la longueur dépend du
rapport entre les points de vie courants et les points de vie maximum
(`pv / pv_max`). Le rapport est borné entre 0 et 1.

La couleur de la barre dépend du camp, selon le point de vue courant :
bleu pour le camp affiché, rouge pour l'adversaire. Les barres sont
dessinées pour les soldats et pour les tours vivantes.

### Portées

`dessiner_portee()` dessine un disque translucide et son contour. Le
rayon utilisé provient de la portée de l'entité ou, pour une tour, des
vue (`vue.portee_tour`, fournie par `debut_partie`). Les soldats portent leur propre `portee`.

### Tirs

Les tirs présents dans `vue.tirs` sont représentés par des segments
entre leur position de départ et leur position d'arrivée. Leur couleur
suit celle du camp du tireur, relativement au camp affiché.

### 5.1. Vue d'affichage (`client/vue.py`)

`VueJeu` est un ensemble de dataclasses `frozen=True, slots=True`
(`TourVue`, `SoldatVue`, `TirVue`, `Issue`), avec tuples et
`MappingProxyType`. Elle contient le camp affiché, l'issue, l'énergie, la
portée des tours, les coûts, les tours, les soldats et les tirs.

- `ParametresVue` regroupe les données statiques issues de `debut_partie`
  (`portee_tour`, coûts et portées par personnage).
- `construire_vue(parametres, etat_public)` convertit un snapshot absolu ;
  il lève `ValueError` si le camp ne correspond pas ou si un personnage est
  absent du catalogue.
- Le rendu n'a aucune dépendance vers `server` ni Pydantic.

## 6. Redimensionnement de la fenêtre

La classe `Resolution` gère le passage entre le repère logique de 480 ×
730 et la taille réelle de la fenêtre.

`actualiser(ecran)` :

1.  lit la taille courante de la fenêtre ;
2.  évite de recalculer la géométrie si cette taille n'a pas changé ;
3.  calcule le facteur d'échelle comme le minimum des rapports largeur
    disponible / largeur logique et hauteur disponible / hauteur logique
    ;
4.  calcule la taille affichée de la surface logique ;
5.  centre cette surface dans la fenêtre.

Le facteur minimal conserve les proportions du jeu. Lorsque les
proportions de la fenêtre diffèrent de celles de la surface logique, des
bandes de fond sombre restent visibles autour de la zone de jeu.

`afficher(ecran, surface_jeu)` remplit la fenêtre avec la couleur de
fond, redimensionne la surface logique avec
`pygame.transform.smoothscale()` puis la dessine dans la zone calculée.

La fenêtre est créée avec le drapeau `pygame.RESIZABLE`. Sa taille
initiale est au moins de 480 pixels de largeur et 600 pixels de hauteur
; la surface de jeu, elle, reste de 480 × 730.

## 7. Conversion des coordonnées de souris

Les événements souris sont reçus dans les coordonnées de la fenêtre
réelle. `Resolution.souris(position)` les convertit vers le repère
logique :

-   si le clic se trouve en dehors de la zone de jeu (dans une bande),
    la méthode renvoie `None` ;
-   sinon, elle retire le décalage de centrage et divise par le facteur
    d'échelle.

`controles.traiter_evenements()` ignore les clics dont la conversion
renvoie `None`. Dans la zone logique, un clic sur une carte sélectionne
le personnage correspondant. Un clic ailleurs est interprété comme une
demande de placement du personnage sélectionné ; le moteur reste
responsable de valider ou de refuser cette demande.

## 8. Contrôles clavier et souris

| Entrée | Action |
|---|---|
| Clic gauche sur une carte | Sélectionner le personnage de cette carte |
| Touches `1` à `6` | Sélectionner le personnage correspondant |
| Clic gauche sur le terrain | Demander le placement du personnage sélectionné |
| `P` | Afficher ou masquer les portées |
| `Échap` | Quitter la partie (retour au menu) |
| Fermeture de la fenêtre | Quitter la partie |

Le solo n'a ni pause ni relance par touche : pour rejouer, on revient au
menu, qui lance une nouvelle partie dans un nouveau processus.

Le contrôleur ne dessine aucun élément et ne fait pas progresser la
simulation. Il renvoie l'état de continuation, l'index sélectionné et l'état
de l'affichage des portées.

Un clic de placement appelle `PartieClient.poser(nom, x, y)`, sans attendre
de verdict. Le jeu juge la pose plus tard : en solo, `PartieLocale` la met en
file dans le gestionnaire, qui l'applique au début du tick suivant ; en
réseau, le serveur répond par `action_result`. Dans les deux cas, le
`ResultatAction` (accepté ou refusé, avec un code stable) revient par
`PartieClient.retirer_resultats()`, que la boucle lit à chaque image et dont
elle affiche le dernier résultat. La validité de la position et les règles de
placement restent celles du jeu, jamais celles du contrôleur : il n'y a plus
de chemin direct vers `Partie`.

## 9. Boucle principale et cadence

`jeu.main()` charge la configuration, configure les journaux, initialise
Pygame, crée la fenêtre et la surface logique, prépare les polices et
charge les images. Il crée ensuite une `PartieLocale` (solo), qu'il ferme à
la fin quoi qu'il arrive.

`executer_boucle()` orchestre ensuite le déroulement :

1.  `pygame.time.Clock.tick(60)` limite la boucle de rendu à environ 60
    itérations par seconde et fournit le temps réel écoulé ;
2.  les événements Pygame sont traités ; les commandes partent vers
    `PartieClient.poser()` ;
3.  `PartieClient.mettre_a_jour(ecoule)` fait vivre la partie sans bloquer :
    `PartieLocale` y convertit le temps en pas fixes
    (`AccumulateurDePas.pas_dus()`) et les exécute ;
4.  `PartieClient.retirer_resultats()` livre les résultats des poses jugées ;
5.  `PartieClient.vue()` donne la vue à afficher. Sans vue, la boucle ne
    redessine pas mais continue de traiter les événements : elle n'attend
    jamais la partie ;
6.  `dessiner()` met à jour la surface logique, et le son de fin est joué
    une seule fois, au changement d'issue (`son_de_fin()`) ;
7.  `Resolution.actualiser()` et `Resolution.afficher()` adaptent cette
    surface à la fenêtre ;
8.  `pygame.display.flip()` présente l'image.

La simulation utilise un pas fixe défini dans `commun/timing.py` :

-   fréquence : **20 Hz** ;
-   durée d'un pas : `DT = 0,05` seconde ;
-   temps réel maximal ajouté à l'accumulateur par appel :
    `MAX_RATTRAPAGE = 0,25` seconde.

La cadence de simulation est donc indépendante de la cadence de rendu :
une image peut être dessinée sans qu'un pas de simulation soit exécuté,
ou plusieurs pas peuvent être exécutés avant le dessin suivant.

Le plafond de rattrapage évite de tenter de simuler une longue période
d'un seul coup après un blocage ou une suspension. En contrepartie, le
jeu peut ralentir par rapport au temps réel si la machine ne parvient
pas à suivre.

Le moteur ne reçoit pas de `dt` variable depuis cette boucle : il avance
par appels successifs à `gestionnaire.avancer()`.

## 10. États de fin de partie

Le rendu consulte `vue.issue` (calculée pour le camp affiché par
`construire_vue`) pour déterminer l'issue. Trois écrans sont prévus :

| Issue | Fonction de dessin | Titre |
|---|---|---|
| Victoire | `dessiner_victoire()` | « VICTOIRE ! » |
| Défaite | `dessiner_defaite()` | « DÉFAITE ! » |
| Égalité | `dessiner_egalite()` | « ÉGALITÉ » |

Les trois fonctions utilisent la mise en page commune
`_dessiner_fin_partie()`. Le panneau central indique `Échap : retour au
menu`.

Une fois la partie terminée, la session reste en l'état jusqu'à la sortie.
Il n'existe pas de relance directe : la partie d'une session n'est jamais
remplacée, et `PartieLocale` se contente du tick pour savoir si sa vue est à
jour. Pour rejouer, le joueur revient au menu et lance une nouvelle partie.

## 11. Menu d'accueil

Le menu d'accueil est réalisé avec **Tkinter**, dans `client/menu.py`.
Il présente un tableau récapitulatif des personnages (nom, vie, attaque,
vitesse, coût, force et faiblesse), permet de choisir une difficulté et
lance le jeu dans un processus séparé.

Les niveaux proposés par le menu sont :

-   Découverte ;
-   Facile ;
-   Normal ;
-   Difficile ;
-   Expert.

Le lancement standard utilise le module `aiematour.client.game` avec
l'option `--difficulty`. Le menu masque sa fenêtre pendant l'exécution
du jeu, puis la réaffiche à la fin du processus.

## 12. Fermeture et gestion des erreurs

`jeu.main()` encadre l'exécution par un bloc `try / except / finally` :

-   une exception est enregistrée avec `log.exception()` puis propagée ;
-   si une session a été créée, sa partie est détruite via
    `GestionnaireParties.detruire()` ;
-   `pygame.display.quit()` et `pygame.quit()` sont appelés dans le bloc
    `finally`.

Cette organisation assure le nettoyage des ressources Pygame même en cas
d'erreur.

## 13. Limites actuelles et évolution client/serveur

L'affichage est séparé du dessin du moteur, mais le client n'est pas
encore un client réseau autonome.

À ce stade :

-   `game.py` et `controls.py` ne parlent qu'à un `PartieClient` ;
-   le solo passe par `PartieLocale`, qui garde le gestionnaire de parties
    local (le solo n'est pas converti en client-serveur) ;
-   `display.py` ne lit plus le moteur : il reçoit une `VueJeu` immuable,
    que `PartieLocale` produit en passant par `serialiser_snapshot` puis
    `vue_depuis_snapshot`, c'est-à-dire par le même convertisseur que celui
    du futur client réseau ;
-   il n'existe pas encore d'adaptateur réseau : le duel ne peut pas être
    joué depuis ce client (points 3 et 5 de l'étape 1) ;
-   le client importe encore des modules de `server` : l'adaptateur local, la
    sélection des règles et l'aiguillage du lancement (exceptions suivies par
    le test d'architecture).

Le client réseau devra recevoir des états sérialisés et envoyer des
intentions au serveur, derrière le même contrat `PartieClient`, sans que
la boucle ni les contrôles aient à changer.

Le rendu est déjà alimenté par un modèle d'état propre au client
(`VueJeu`), construit à partir de `debut_partie` (coûts, portées) et d'un
snapshot absolu. Si le protocole passe à des deltas, seul le convertisseur
change. Les règles de placement, les coûts, les combats et les conditions de victoire
resteront sous l'autorité du serveur.

Cette séparation est un objectif de migration et non une fonctionnalité
déjà achevée. Le suivi des étapes est décrit dans
`architecture/client_server.md`.

## 14. Synthèse

Le client graphique repose sur une surface logique fixe de 480 × 730
pixels, redimensionnée pour s'adapter à la fenêtre. `display.py`
dessine l'état de la partie, `controls.py` traduit les entrées,
`resolution.py` gère l'échelle et les coordonnées, `game.py` orchestre la
boucle et `menu.py` fournit le menu d'accueil.

Le rendu est limité à environ 60 FPS tandis que la simulation avance par
pas fixes de 20 Hz. Cette séparation constitue une base adaptée à
l'évolution vers un client/serveur, à condition de remplacer
progressivement les accès directs du client au moteur par des échanges
de messages et des modèles d'état dédiés.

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

  -----------------------------------------------------------------------
  Module                              Responsabilité
  ----------------------------------- -----------------------------------
  `client/jeu.py`                     Point d'entrée de la partie Pygame
                                      : initialisation, fenêtre, boucle
                                      principale, cadence de rendu et
                                      progression de la simulation

  `client/affichage.py`               Dessin du terrain, des tours, des
                                      soldats, des portées, des tirs, du
                                      panneau inférieur et des écrans de
                                      fin

  `client/controles.py`               Traduction des événements Pygame en
                                      sélection ou demande de placement

  `client/resolution.py`              Adaptation de la surface logique à
                                      la fenêtre et conversion des
                                      coordonnées de souris

  `client/menu.py`                    Menu d'accueil Tkinter :
                                      présentation des personnages, choix
                                      de difficulté et lancement du jeu
  -----------------------------------------------------------------------

Le client n'est pas encore découplé du moteur serveur : `jeu.py` et
`controles.py` importent actuellement `GestionnaireParties`,
`SessionPartie` et/ou `Partie`. Cette dépendance est connue et devra
disparaître lorsque le client communiquera avec le serveur par le
protocole réseau.

## 2. Repère logique et dimensions

Le jeu est dessiné dans un repère logique fixe de **480 × 730 pixels** :

  Zone                  Dimensions   Coordonnées verticales
  ------------------- ------------ ------------------------
  Terrain                480 × 600          `y = 0` à `599`
  Panneau inférieur      480 × 130        `y = 600` à `729`
  Surface complète       480 × 730          `y = 0` à `729`

Les dimensions du terrain et du panneau sont définies dans
`commun/terrain.py` :

-   `LARGEUR_TERRAIN = 480`
-   `HAUTEUR_TERRAIN = 600`
-   `HAUTEUR_PANNEAU = 130`
-   `MILIEU = HAUTEUR_TERRAIN // 2`
-   `CENTRE_X = LARGEUR_TERRAIN // 2`

La surface logique créée par `jeu.py` conserve ces dimensions quelle que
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

Les couleurs des camps sont relatives au camp affiché :

-   bleu pour le camp local (`mon_camp`) ;
-   rouge pour l'autre camp.

Le rendu ne suppose donc pas que le camp A est toujours bleu :
`dessiner(..., camp=...)` permet de choisir le point de vue. Les tours
détruites sont dessinées en gris.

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
`rectangle_energie()` dans `affichage.py`.

## 4. Images et ressources graphiques

Les images des personnages sont chargées au démarrage de la partie par
`charger_images(dossier)` dans `affichage.py`.

Pour chaque personnage de `commun/personnages.py`, le client recherche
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
règles de la partie (`partie.regles.portee_tour`).

### Tirs

Les tirs présents dans `partie.tirs` sont représentés par des segments
entre leur position de départ et leur position d'arrivée. Leur couleur
suit celle du camp du tireur, relativement au camp affiché.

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

  -----------------------------------------------------------------------
  Entrée                              Action
  ----------------------------------- -----------------------------------
  Clic gauche sur une carte           Sélectionner le personnage de cette
                                      carte

  Touches `1` à `6`                   Sélectionner le personnage
                                      correspondant

  Clic gauche sur le terrain          Demander le placement du personnage
                                      sélectionné

  `Espace` après la fin de partie     Recommencer la partie

  `Échap`                             Quitter la partie

  Fermeture de la fenêtre             Quitter la partie
  -----------------------------------------------------------------------

Le contrôleur ne dessine aucun élément et ne fait pas progresser la
simulation. Il renvoie l'état de continuation, la partie, l'index
sélectionné et l'éventuel résultat de la dernière demande d'action.

Le placement passe actuellement par `GestionnaireParties.poser()`
lorsque le gestionnaire et la session sont fournis. Le moteur décide de
l'acceptation et retourne un résultat affiché ensuite par le client. Un
chemin direct vers `Partie.poser_avec_resultat()` existe également dans
le contrôleur lorsque le gestionnaire/session ne sont pas fournis.

## 9. Boucle principale et cadence

`jeu.main()` charge la configuration, configure les journaux, initialise
Pygame, crée la fenêtre et la surface logique, prépare les polices et
charge les images. Il crée ensuite un `GestionnaireParties` et une
session de partie.

`executer_boucle()` orchestre ensuite le déroulement :

1.  `pygame.time.Clock.tick(60)` limite la boucle de rendu à environ 60
    itérations par seconde et fournit le temps réel écoulé ;
2.  `AccumulateurDePas.pas_dus()` convertit ce temps écoulé en un nombre
    entier de pas de simulation ;
3.  les événements Pygame sont traités ;
4.  chaque pas dû est exécuté par
    `gestionnaire.avancer(session.partie_id)` ;
5.  la partie courante est récupérée depuis la session ;
6.  `dessiner()` met à jour la surface logique ;
7.  `Resolution.actualiser()` et `Resolution.afficher()` adaptent cette
    surface à la fenêtre ;
8.  `pygame.display.flip()` présente l'image.

La simulation utilise un pas fixe défini dans `commun/temps.py` :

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

## 10. États de fin de partie et redémarrage

Le rendu consulte `partie.issue_pour(camp)` pour déterminer l'issue du
point de vue du camp affiché. Trois écrans sont prévus :

  Issue      Fonction de dessin      Titre
  ---------- ----------------------- ----------------
  Victoire   `dessiner_victoire()`   « VICTOIRE ! »
  Défaite    `dessiner_defaite()`    « DÉFAITE ! »
  Égalité    `dessiner_egalite()`    « ÉGALITÉ »

Les trois fonctions utilisent la mise en page commune
`_dessiner_fin_partie()`. Le panneau central indique les commandes
`Espace : rejouer` et `Échap : quitter`.

Lorsque la partie est terminée, la touche Espace demande au gestionnaire
de recommencer la partie avec `GestionnaireParties.recommencer()`. La
session est remplacée et la boucle récupère la nouvelle instance de
partie depuis cette session.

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

Le lancement standard utilise le module `aiematour.client.jeu` avec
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

-   `jeu.py` crée et pilote directement un `GestionnaireParties` local ;
-   `controles.py` appelle directement le gestionnaire pour demander un
    placement ;
-   `affichage.py` reçoit les objets de partie et les entités du moteur
    et lit leurs attributs pour les dessiner ;
-   le client importe donc encore des modules de `server`.

Dans l'architecture cible, le client devra recevoir des états sérialisés
et envoyer des intentions au serveur. Il ne devra plus importer
`Partie`, `GestionnaireParties` ni accéder directement aux objets
internes du moteur.

Le rendu devra alors être alimenté par un modèle d'état adapté au
client, construit à partir des messages du protocole. Les règles de
placement, les coûts, les combats et les conditions de victoire
resteront sous l'autorité du serveur.

Cette séparation est un objectif de migration et non une fonctionnalité
déjà achevée. Le suivi des étapes est décrit dans
`architecture/client_server.md`.

## 14. Synthèse

Le client graphique repose sur une surface logique fixe de 480 × 730
pixels, redimensionnée pour s'adapter à la fenêtre. `affichage.py`
dessine l'état de la partie, `controles.py` traduit les entrées,
`resolution.py` gère l'échelle et les coordonnées, `jeu.py` orchestre la
boucle et `menu.py` fournit le menu d'accueil.

Le rendu est limité à environ 60 FPS tandis que la simulation avance par
pas fixes de 20 Hz. Cette séparation constitue une base adaptée à
l'évolution vers un client/serveur, à condition de remplacer
progressivement les accès directs du client au moteur par des échanges
de messages et des modèles d'état dédiés.

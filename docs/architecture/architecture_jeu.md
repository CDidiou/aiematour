# Architecture du jeu

-   **Statut :** Référence -- vérifiée à partir des sources fournies
-   **Domaine :** Architecture applicative, client, moteur et
    hébergement des parties
-   **Périmètre :** Paquet `src/aiematour/`
-   **Dernière vérification :** 2026-12-10

## 1. Objectif

Ce document décrit l'organisation actuelle du code de La Bataille des
Tours à partir des sources Python fournies.

L'application est organisée autour de quatre ensembles :

-   `client/` : interfaces Tkinter et Pygame, contrôles et rendu ;
-   `commun/` : modèles et fonctions partagés par les différentes
    couches ;
-   `server/` : moteur de jeu, intelligence artificielle, gestion des
    parties, boucle de simulation et adaptation des messages ;
-   `resources/` : chargement, validation, mise en cache et adaptation
    des ressources graphiques et audio.

Le moteur de jeu est indépendant de Pygame. Le client desktop utilise
toutefois le gestionnaire de parties pour piloter une session locale.
Les modules réseau définissent déjà une partie du contrat d'échange,
mais le serveur WebSocket opérationnel n'est pas présent dans les
sources examinées.

## 2. Vue d'ensemble

``` text
src/aiematour/
├── client/
│   ├── menu/
│   │   ├── composants/
│   │   └── fenetres/
│   ├── affichage.py
│   ├── controles.py
│   ├── jeu.py
│   └── resolution.py
│
├── commun/
│   ├── camp.py
│   ├── messages.py
│   ├── personnages.py
│   ├── protocole.py
│   ├── temps.py
│   └── terrain.py
│
├── config/
│   ├── app_config.py
│   ├── config_models.py
│   └── logging_setup.py
│
├── resources/
│   ├── adaptateurs/
│   ├── chargeur.py
│   ├── chargeur_theme.py
│   ├── exceptions.py
│   ├── gestionnaire.py
│   └── theme.py
│
└── server/
    ├── moteur/
    │   ├── parametres.py
    │   └── regles.py
    ├── ai.py
    ├── cli.py
    ├── deserializer.py
    ├── game_loop.py
    ├── game_manager.py
    ├── gestionnaire_connexions.py
    └── serializer.py
```

Cette arborescence décrit les modules présents dans l'archive de sources
analysée. Elle ne prétend pas décrire les fichiers de configuration, les
ressources externes, les tests ou les points d'entrée déclarés dans
`pyproject.toml`, qui ne faisaient pas partie de cette archive.

## 3. Responsabilités par domaine

### 3.1 `client/` -- Interfaces et interaction

Le paquet `client` contient deux interfaces distinctes.

#### Menu Tkinter

`client/menu/menu.py` est le point d'entrée du menu d'accueil. Il :

-   charge la configuration de l'application ;
-   configure les journaux ;
-   initialise la fenêtre Tkinter ;
-   construit le gestionnaire de ressources avec les adaptateurs Tkinter
    ;
-   applique le thème et les styles ;
-   ouvre les fenêtres secondaires ;
-   lance le jeu Pygame dans un processus séparé en lui transmettant la
    difficulté.

Les fenêtres et composants du menu sont répartis dans :

-   `menu/composants/bouton.py` ;
-   `menu/composants/carte_personnage.py` ;
-   `menu/fenetres/fenetre_cartes.py` ;
-   `menu/fenetres/fenetre_settings.py`.

Le menu et le jeu Pygame sont donc deux contextes d'interface distincts.
Le lancement du jeu utilise un sous-processus ; le menu ne possède pas
directement l'instance de partie.

#### Client Pygame

`client/jeu.py` orchestre l'exécution du jeu desktop :

-   chargement de la configuration et des journaux ;
-   sélection du profil de règles ;
-   initialisation de Pygame et de la fenêtre ;
-   création de la surface logique ;
-   initialisation des adaptateurs et du gestionnaire de ressources ;
-   création du `GestionnaireParties` et de la session ;
-   exécution de la boucle interactive ;
-   destruction de la session et fermeture des ressources à l'arrêt.

`client/affichage.py` dessine l'état du jeu : terrain, tours, soldats,
tirs, panneaux, barres de vie, textes, portée et écrans de fin de
partie. Le rendu reçoit l'état courant ; il ne constitue pas le moteur
de simulation.

`client/controles.py` traduit les événements Pygame en interactions de
jeu. Il gère notamment la sélection d'un personnage, les clics de
placement, les options d'affichage et les événements de fenêtre. Pour
les placements, il transmet la demande au gestionnaire de parties
lorsque celui-ci est fourni.

`client/resolution.py` gère la correspondance entre le repère logique du
jeu et la fenêtre redimensionnable : échelle, zone d'affichage,
conversion des coordonnées de souris et affichage de la surface
redimensionnée.

#### Flux du client desktop

1.  Le menu Tkinter lance `aiematour.client.jeu` dans un processus
    séparé et transmet la difficulté.
2.  `client.jeu.main()` charge la configuration, initialise Pygame et
    les ressources.
3.  Le client crée un `GestionnaireParties`, puis une `SessionPartie`.
4.  `executer_boucle()` collecte les événements, demande les placements,
    fait avancer la session et appelle le rendu.
5.  `affichage.dessiner()` représente l'état de la partie sur la surface
    logique.
6.  `Resolution` adapte cette surface à la taille de la fenêtre.
7.  À la fermeture, la session est détruite, le gestionnaire de
    ressources est fermé et Pygame est arrêté.

Le client desktop n'instancie donc pas directement `Partie` pour gérer
le cycle de vie normal de la session : il passe par
`GestionnaireParties`.

### 3.2 `commun/` -- Contrats et éléments partagés

Ce paquet regroupe les éléments utilisés par plusieurs couches. Il ne
dépend pas de Pygame.

  -----------------------------------------------------------------------
  Module                              Responsabilité
  ----------------------------------- -----------------------------------
  `camp.py`                           Définit `Camp.A` et `Camp.B`, ainsi
                                      que la propriété `adverse`. Les
                                      camps sont symétriques ; le rôle
                                      humain ou IA n'est pas porté par
                                      l'énumération.

  `personnages.py`                    Définit le modèle `Personnage` et
                                      les données des personnages.

  `terrain.py`                        Définit les dimensions logiques du
                                      terrain, les zones de pose, les
                                      positions des tours et les
                                      conversions de position depuis le
                                      fond du camp.

  `temps.py`                          Définit le pas fixe, les limites de
                                      rattrapage et `AccumulateurDePas`.

  `messages.py`                       Définit les modèles Pydantic
                                      stricts des enveloppes et des
                                      messages du protocole V1.0, dans
                                      les deux sens.

  `protocole.py`                      Définit les constantes, le codec
                                      JSON, les contrôles d'enveloppe et
                                      la limite de taille des messages.
  -----------------------------------------------------------------------

#### Terrain et camps

Le terrain logique mesure `480 × 600` unités. `Camp.A` occupe la moitié
basse et `Camp.B` la moitié haute. Les fonctions de `terrain.py` sont
partagées entre le moteur et le client.

La notion de camp reste indépendante du rôle réseau ou humain. Le moteur
peut associer une IA à un camp donné, mais `Camp.A` et `Camp.B` ne
codent pas intrinsèquement « joueur » et « adversaire ».

#### Temps de simulation

`commun/temps.py` fixe la fréquence de simulation à 20 Hz :

-   `DT = 0,05` seconde ;
-   `MAX_RATTRAPAGE = 0,25` seconde.

`AccumulateurDePas` convertit le temps réel écoulé en un nombre entier
de pas. Le reliquat inférieur à un pas est conservé. Le rattrapage est
plafonné afin qu'un blocage prolongé ne provoque pas une longue
succession de mises à jour.

Le moteur ne lit pas l'horloge système : il avance d'un pas lorsqu'un
appelant lui demande d'exécuter un tick.

#### Messages et codec

`messages.py` contient les modèles stricts du protocole applicatif V1.0
: enveloppes, profils, salons, actions, snapshots, resynchronisation et
événements.

`protocole.py` encode et décode les objets JSON, vérifie la structure
générale, refuse les valeurs JSON non valides et limite la taille d'un
message à 4096 octets. La validation détaillée des messages V1.0 est
déléguée aux modèles de `messages.py`.

### 3.3 `server/moteur/` -- Règles et simulation

Le moteur est séparé des interfaces graphiques et du transport réseau.

`server/moteur/parametres.py` définit les paramètres immuables des camps
(`ParametresCamp`) et de l'IA (`ParametresIA`).

`server/moteur/regles.py` contient notamment :

-   `Regles` et les profils de difficulté ;
-   les classes `Tour` et `Soldat` ;
-   `ResultatAction`, résultat métier d'une tentative de placement ;
-   `Partie`, qui porte l'état et fait évoluer une partie ;
-   les fonctions de déplacement, de combat et de tir des tours.

La classe `Partie` est responsable de l'état d'une partie : énergie des
camps, tours, soldats, tirs, IA associées, graine aléatoire,
identifiants des soldats, état terminal et vainqueur.

La validation d'un placement est centralisée dans
`Partie.valider_placement()`. Elle vérifie notamment :

-   que la partie est encore en cours ;
-   que le personnage existe ;
-   que la position appartient à la zone de pose du camp ;
-   que l'énergie disponible couvre le coût du personnage.

`Partie.poser_avec_resultat()` applique le placement si la validation
réussit et retourne un `ResultatAction`, accepté ou refusé. Le coût en
énergie et la création du soldat sont donc appliqués par le moteur, et
non par le contrôleur graphique.

`Partie.avancer()` exécute un pas de simulation. Il recharge l'énergie,
demande leurs décisions aux IA associées, fait agir les soldats, fait
tirer les tours, nettoie les éléments détruits et actualise l'état
terminal.

Les règles sont paramétrées par camp, ce qui permet des réglages
différents sans modifier le modèle commun des deux camps. La graine
aléatoire propre à la partie est utilisée par le générateur de l'IA afin
de rendre les décisions reproductibles à graine et actions identiques.

### 3.4 `server/ai.py` -- Intelligence artificielle

`IntelligenceArtificielle` est un contrôleur de décisions associé à un
camp.

L'IA :

-   reçoit ses paramètres et un générateur aléatoire ;
-   décide à quel moment proposer une vague ;
-   choisit des personnages dont le coût est couvert par le budget
    disponible ;
-   choisit les positions de déploiement selon ses paramètres ;
-   retourne des objets `ActionPose`.

Elle ne crée pas elle-même les soldats et ne modifie pas directement la
partie. Les actions proposées sont soumises par le moteur à la
validation normale des placements. L'IA n'a donc pas de privilège sur
les règles métier.

Le moteur reçoit les IA à la création de `Partie` via `camps_ia`, dont
la valeur par défaut est `(Camp.B,)`.

### 3.5 `server/game_manager.py` -- Gestion du cycle de vie des parties

`GestionnaireParties` est une couche d'hébergement au-dessus de
`Partie`. Elle ne dépend ni de Pygame ni d'un framework réseau.

Il prend en charge :

-   la création, la recherche et la destruction des sessions ;
-   l'association d'un identifiant de partie et d'un jeton propriétaire
    ;
-   le redémarrage d'une partie ;
-   l'autorisation des opérations sur une session ;
-   la réception et l'application des placements ;
-   la mémorisation limitée des identifiants d'actions pour éviter de
    traiter deux fois une même action ;
-   la mise en pause et la décision de faire avancer une session ;
-   le compteur de ticks de chaque session ;
-   la production d'un snapshot ;
-   la purge des parties abandonnées.

`SessionPartie` regroupe l'instance `Partie` et les métadonnées
nécessaires à son hébergement : identifiants, jeton propriétaire,
difficulté, camp, état de connexion, activité, tick, file d'actions et
verrou propre à la session.

Le gestionnaire maintient un registre en mémoire de plusieurs sessions
indépendantes. Les accès concurrents à une session sont protégés par son
verrou.

Le compteur `tick` appartient à la session de partie. Le compteur réseau
`seq` n'y appartient pas : il est attribué par la couche de connexion.

### 3.6 `server/game_loop.py` -- Boucle de simulation hébergée

`BoucleServeur` fait progresser les parties enregistrées dans
`GestionnaireParties`.

Elle :

-   utilise une horloge monotone ;
-   accumule le temps réel ;
-   exécute les ticks fixes dus ;
-   avance les parties éligibles ;
-   purge les parties abandonnées ;
-   peut appeler `sur_tick` après chaque tick.

La boucle s'exécute dans un thread dédié lorsqu'on appelle `demarrer()`.
Elle est indépendante du transport : le callback peut servir à
déclencher une diffusion d'état, mais ce module n'implémente pas
lui-même l'envoi WebSocket.

### 3.7 Connexions, désérialisation et sérialisation

`server/gestionnaire_connexions.py` fournit les objets `Connexion` et
`GestionnaireConnexions`.

Une connexion possède son propre cycle de vie et son compteur de
séquence sortant. Le premier message serveur de cette connexion reçoit
`seq = 1`. Une nouvelle connexion ouvre un nouveau flux de séquence. Le
gestionnaire de connexions ne dépend pas d'un transport WebSocket
concret.

`server/deserializer.py` :

-   décode et valide les messages entrants ;
-   transforme une enveloppe d'action V1.0 en commande `ActionPoser` ;
-   vérifie que l'action de jeu est prise en charge ;
-   fournit des erreurs applicatives structurées.

`server/serializer.py` construit les états publics et les enveloppes
`snapshot` V1.0. Il valide les données avant leur encodage.
Le numéro `seq` est fourni par la connexion destinataire ; le tick
provient de la session.

Ces modules constituent les adaptateurs entre les modèles internes du
jeu et le contrat de messages. Ils ne constituent pas à eux seuls un
serveur réseau.

### 3.8 `server/cli.py` -- Point d'entrée serveur déclaré

Le module définit le point d'entrée `aiematour-serveur` et une fonction
asynchrone `servir(config_path)`. Dans les sources examinées, cette
fonction lève actuellement `NotImplementedError`.

Le serveur réseau complet n'est donc pas opérationnel dans cette version
des sources. La présence du gestionnaire de parties, de la boucle de
simulation, du registre de connexions et des modules de
sérialisation/désérialisation ne signifie pas que le transport WebSocket
et le cycle de connexion sont déjà assemblés.

### 3.9 `config/` -- Configuration applicative

`config/app_config.py` charge la configuration YAML et prépare la
configuration utilisateur.

`config/config_models.py` définit les modèles Pydantic immuables de
configuration : application, journaux, raccourci de triche, ressources,
affichage, jeu et réseau.

Dans les modèles fournis, le paramètre réseau est limité à
`server: "local"` et le commentaire précise que le mode réseau n'est pas
encore implémenté. Le modèle de difficulté applicative énumère
`decouverte`, `facile`, `normal`, `difficile` et `expert`.

`config/logging_setup.py` configure les journaux à partir des paramètres
chargés.

### 3.10 `resources/` -- Ressources et thèmes

Le paquet `resources` fournit une façade indépendante des bibliothèques
graphiques concrètes.

`GestionnaireRessources` charge un thème, possède les adaptateurs
injectés, met en cache les images, polices et sons, permet le
préchargement et ferme proprement les adaptateurs.

`ChargeurRessources` effectue le chargement effectif des ressources.
`chargeur_theme.py` charge et vérifie le thème et ses chemins.
`theme.py` définit les modèles de thème et leurs validations.

Les interfaces concrètes sont fournies par les adaptateurs :

-   `adaptateurs/pygame.py` et `adaptateurs/audio_pygame.py` ;
-   `adaptateurs/tkinter.py` et `adaptateurs/audio_tkinter.py`.

`adaptateurs/protocole.py` définit les interfaces attendues des
adaptateurs graphiques et audio. Le gestionnaire de ressources ne dépend
donc pas directement des détails de Pygame ou de Tkinter.

## 4. Flux d'exécution et responsabilités

### 4.1 Une action de placement en mode desktop

1.  Le joueur sélectionne un personnage dans l'interface Pygame.
2.  `controles.py` convertit le clic en coordonnées logiques via
    `Resolution`.
3.  Le contrôleur transmet le placement à `GestionnaireParties` (via sa
    file d'actions dans le flux normal du client).
4.  Le gestionnaire retrouve la session et vérifie le jeton
    propriétaire.
5.  L'action est appliquée par le moteur au moyen de
    `Partie.poser_avec_resultat()` après validation.
6.  Le client récupère l'état de la session et le transmet au module
    d'affichage.

La validation métier reste dans le moteur. Le client ne doit pas
réimplémenter les règles de zone ou de coût énergétique.

### 4.2 Un tick de simulation

1.  La boucle appelante mesure le temps réel écoulé.
2.  `AccumulateurDePas` calcule le nombre entier de pas de 0,05 seconde
    à exécuter.
3.  Le gestionnaire fait avancer chaque session éligible.
4.  Les actions en attente de la session sont appliquées.
5.  `Partie.avancer()` exécute la simulation d'un pas.
6.  Le compteur `tick` de la session est incrémenté.
7.  Un callback éventuel est appelé après le tick.

Le client desktop utilise son accumulateur dans `client/jeu.py`.
`BoucleServeur` utilise le même mécanisme pour les parties hébergées.

### 4.3 Rendu

Le rendu est séparé de la simulation. La boucle Pygame dessine l'état
courant sur une surface logique, puis `Resolution` met cette surface à
l'échelle de la fenêtre. La fréquence de rendu n'est donc pas la
définition du pas de simulation.

## 5. Invariants et contrats architecturaux

Les sources établissent les invariants suivants :

-   Le moteur (`server/moteur`) ne dépend pas de Pygame.
-   Les règles de placement sont validées dans `Partie`, pas dans
    l'interface.
-   Les camps A et B suivent le même modèle ; les paramètres peuvent
    différer par camp.
-   Une partie possède son propre générateur aléatoire et sa propre
    graine.
-   Le moteur avance par pas fixes de 0,05 seconde et ne lit pas
    l'horloge.
-   Plusieurs parties peuvent être hébergées dans un même
    `GestionnaireParties`.
-   Les données d'une session sont protégées par un verrou propre à
    cette session.
-   Le tick de simulation est associé à la session ; le numéro de
    séquence réseau est associé à la connexion.
-   Les snapshots exposent un état public validé ; le jeton propriétaire
    n'est pas inclus dans cet état.
-   L'IA propose des actions, mais le moteur applique les règles de
    validation communes.
-   Le gestionnaire de ressources masque les détails des adaptateurs
    graphiques et audio.

## 6. État de l'architecture dans les sources fournies

  -----------------------------------------------------------------------
  Élément                             État constaté dans les sources
  ----------------------------------- -----------------------------------
  Menu Tkinter                        Présent

  Client graphique Pygame             Présent

  Rendu séparé des contrôles          Présent

  Gestionnaire de résolution          Présent

  Moteur indépendant de Pygame        Présent

  Camps symétriques                   Présent

  IA proposée comme contrôleur        Présent
  d'actions                           

  Simulation fixe à 20 Hz             Présente

  Gestion de plusieurs sessions en    Présente
  mémoire                             

  File d'actions et idempotence des   Présentes dans le gestionnaire
  placements                          

  Codec JSON et modèles de messages   Présents
  V1.0                                

  Sérialisation des snapshots et      Présente
  resynchronisation                   

  Registre de connexions et séquence  Présent
  sortante par connexion              

  Boucle de simulation hébergée       Présente

  Serveur WebSocket opérationnel      Non implémenté dans `server/cli.py`

  Configuration réseau autre que      Non disponible dans les modèles
  local                               fournis
  -----------------------------------------------------------------------

## 7. Limites du périmètre et évolutions

Cette architecture décrit les sources examinées, pas une architecture
réseau entièrement déployée.

Les modules `messages.py`, `protocole.py`, `deserializer.py`,
`serializer.py` et `gestionnaire_connexions.py` fournissent des briques
de protocole et de gestion de connexion. Il reste à les intégrer dans un
serveur de transport concret : acceptation des connexions, orchestration
du handshake, association des joueurs et salons, routage des actions,
émission des snapshots et gestion des déconnexions/reconnexions.

Les modèles de messages prévoient déjà des opérations de salons et de
parties, mais la présence de ces modèles ne prouve pas que le service
correspondant est implémenté.

Le mode desktop actuel est local : le client Pygame crée son
gestionnaire de parties dans son propre processus. Le point d'entrée
serveur réseau reste une coquille non implémentée.

## 8. Documents associés

À maintenir en cohérence avec ce document :

-   `architecture_client_serveur.md` : architecture cible et répartition
    des responsabilités client/serveur ;
-   `moteur_jeu/regles.md` (ou son futur emplacement) : règles métier ;
-   `moteur_jeu/personnages.md` : caractéristiques des personnages ;
-   `moteur_jeu/niveaux.md` : profils de difficulté ;
-   `moteur_jeu/role_ai.md` : comportement de l'intelligence
    artificielle ;
-   `protocole/protocole_communication.md` : contrat des messages ;
-   `protocole/protocole_reseau.md` : mécanismes réseau et transport ;
-   `tests_unitaires.md` : stratégie et organisation des tests.

Les chemins de cette liste sont ceux de la documentation antérieure et
devront être adaptés si l'arborescence documentaire est réorganisée.

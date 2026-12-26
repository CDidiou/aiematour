# Le menu

Le menu exprime une intention :
- jouer en solo via un serveur indépendant (adresse et port, préremplis à `127.0.0.1:8765`) ;
- jouer un duel en réseau local, via l'accueil des salons : créer un salon, ou en rejoindre un (pseudo, adresse et port du serveur préremplis avec les dernières valeurs saisies, et code du salon pour rejoindre) ;
- afficher les personnages ;
- modifier les paramètres.
Un orchestrateur décide ensuite quel client créer et quel écran afficher.

Il possède déjà plusieurs responsabilités :

| Fonction	                    | Implémentation actuelle       |
| ---                           | ---                           |
| Accueil	                    | Écran Pygame (`EcranAccueil`) |
| Choix de difficulté	        | Écrans Pygame (`EcranSaisie` en solo, `EcranReglages`) |
| Paramètres	                | Écran Pygame (`EcranReglages`) |
| Choix du thème	            | Écran Pygame (`EcranReglages`) |
| Présentation des personnages	| Écran Pygame (`EcranCartes`)  |
| Lancement de la partie	    | Écran Pygame de la même fenêtre (`EcranSession`), sans sous-processus |
| Chargement des ressources	    | GestionnaireRessources        |
| Audio	                        | AdaptateurAudioPygame         |

## Architecture par écrans
Objectif:
La navigation graphique est organisée autour d'écrans interchangeables. Chaque écran possède son propre cycle de vie, mais ne possède pas la responsabilité de la simulation ni du transport réseau.
L'application conserve les services transversaux et orchestre les transitions entre écrans.


Avec pygame-ce unifié, on peut passer à une seule application et une seule boucle principale, au lieu d'un subprocess.run().

Les écrans deviennent des états de l'application, pas des processus distincts:
- menu
- paramètres
- partie

On donne à chaque écran un cycle de vie simple :
- entrer() : initialisation ;
- traiter_evenements() : gestion des interactions ;
- mettre_a_jour() : actualisation ;
- dessiner() : rendu ;
- quitter() : nettoyage.
La boucle principale se contente alors de déléguer au bon écran.
Le menu, les paramètres, les cartes des personnages et le jeu partagent le même environnement graphique.

while application.en_cours:
    ecoule = horloge.tick(60) / 1000

    evenements = pygame.event.get()

    ecran = navigation.ecran_courant

    ecran.traiter_evenements(evenements)
    ecran.mettre_a_jour(ecoule)
    ecran.dessiner(surface)

    pygame.display.flip()


Organisation:

client/
├── application.py
├── boucle.py
├── navigation.py
│
├── ecrans/
│   ├── base.py
│   ├── accueil.py
│   ├── parametres.py
│   ├── personnages.py
│   ├── connexion.py
│   ├── salon.py
│   └── jeu.py
│
├── menu/
│   └── ...
│
├── controls.py
├── display.py
├── partie_client.py
├── partie_locale.py
├── partie_reseau.py
└── vue.py

## Evolution vers Godot

Godot repose sur une organisation en scènes composées de nœuds. Une scène peut représenter un menu, un niveau complet ou un composant d'interface réutilisable.

| Architecture pygame-ce	| Équivalent Godot |
| --- | --- |
| Application	| Scène principale |
| Navigation	| SceneTree / gestionnaire de navigation |
| Écran d'accueil	| Accueil.tscn |
| Écran paramètres	| Parametres.tscn |
| Écran personnages	| Personnages.tscn |
| Écran de jeu	| Jeu.tscn |
| Écran de jeu	| Jeu.tscn |
| Composants graphiques	| Nodes 
| Communication entre écrans	| Signals 
| Écran de jeu	| Jeu.tscn |
| Cycle de vie des écrans	| _ready(), _process(), _exit_tree() 

On conserve une scène principale persistante : Application.tscn

Elle contiendra notamment :
- le gestionnaire de navigation ;
- le gestionnaire des ressources ;
- le gestionnaire audio ;
- l'orchestrateur de connexion ;
- éventuellement le gestionnaire des paramètres.
Seul le contenu central changera selon l'écran actif.

Ainsi, lorsque le joueur quitte une partie pour revenir au menu, on ne détruit pas toute l'application.
On détruit uniquement la scène de jeu et on libère son PartieClient.

C'est une utilisation naturelle du SceneTree, qui permet de charger, remplacer et retirer des scènes.

Les écrans sont des scènes graphiques.
La partie est un service métier utilisé par ces scènes.

Par exemple, Jeu.tscn ne devrait pas contenir les règles de jeu, le protocole réseau ou la gestion des sessions.
Il devrait consommer le contrat PartieClient, exactement comme le futur écran de jeu Pygame.

## Client Godot : une connexion, puis le choix (V5, étape 1)

Le menu principal propose **Jouer**, **Cartes**, **Réglages** et **Quitter**. **Jouer** ouvre la connexion : pseudo, adresse et port, saisis une fois et mémorisés. Une fois connecté, le joueur choisit **Solo** (la partie démarre, à la difficulté choisie sur cet écran) ou **Duel** (liste des salons). « Retour », « Quitter le salon » et « Menu » après une partie ramènent sans reconnexion ; seul « Se déconnecter » (ou le bouton retour d'Android sur l'écran du choix) ferme la liaison et revient au menu principal.

Les sections suivantes décrivent le client Pygame-ce, retiré à l'étape 2 de la V5.

## Parcours solo réseau (V3, étape 1)

Le bouton `JOUER` demande l'adresse et le port du serveur, préremplis avec `127.0.0.1` et `8765`. Le joueur démarre au préalable le serveur avec la commande `aiematour-serveur`. Le client crée ensuite un salon solo. Le salon s'affiche dès son entrée, puis le joueur est déclaré prêt automatiquement et la partie démarre si le serveur est bien lancé. À la fin d'une partie (ou en la quittant), le client revient au salon, qui reste ouvert : le bouton `Jouer` relance une partie sans repasser par le menu ; `Quitter le salon` ferme la session. Si la connexion échoue, il indique de lancer le serveur et de vérifier les coordonnées affichées dans sa console.

Les paramètres d'adresse et de port du solo sont mémorisés séparément de ceux du duel. Le résultat reçu dans `partie_finished` de chaque partie alimente les agrégats locaux `statistiques_solo.yaml` (parties, victoires, défaites, égalités et ticks), dans le répertoire de configuration utilisateur.

## Menu Pygame (V3, étape 2)

Le lancement du client (`aiematour`, ou `python -m aiematour.client`) ouvre une fenêtre Pygame unique et une boucle unique (`client/application.py`). Les écrans suivent le cycle `entrer`, `traiter_evenements`, `mettre_a_jour`, `dessiner`, `quitter` ; l'application applique les transitions entre deux images.

| Écran | Rôle |
|---|---|
| `EcranAccueil` | Choix du parcours : `JOUER` (solo), `DUEL EN RÉSEAU LOCAL` (accueil des salons), `CARTES`, `RÉGLAGES`, `QUITTER`. |
| `EcranSalons` | Accueil des salons du duel : `CRÉER UN SALON`, `REJOINDRE UN SALON`, `RETOUR`. |
| `EcranSaisie` | Pseudo, adresse, port (et difficulté en solo) ; validation par `parametres_duel`, mémorisation des préférences, ouverture de la session. |
| `EcranCartes` | Catalogue des six personnages : portrait, statistiques, forces et faiblesses. |
| `EcranReglages` | Thème (si plusieurs sont installés) et difficulté du solo, enregistrés dans les préférences ; le thème n'est chargé qu'au lancement suivant. |
| `EcranSession` | Salon et partie d'une `SessionDuel` dans la même fenêtre ; « Retour au menu » revient à l'accueil sans relancer de processus. |

Le serveur peut héberger plusieurs salons : le duel passe par l'accueil des salons, et la saisie demande toujours pseudo, adresse et port. **Créer** (`SessionDuel.creer`) demande au serveur un salon et affiche, au salon, l'adresse du serveur et le code du salon à communiquer à l'adversaire. **Rejoindre** (`SessionDuel.rejoindre`) entre dans le salon dont on donne le code ; sans code, la liste des salons ouverts du serveur est proposée et se met à jour toutes les 2 secondes. Pour le solo et la création, un serveur absent n'est pas une erreur : une fenêtre explique comment le lancer (`aiematour-serveur`), le client réessaie seul et enchaîne dès qu'il répond. Le serveur est lancé à part ; le client n'en démarre ni n'en arrête aucun.

Les composants (`composants.py`) fournissent le bouton et le champ de texte (curseur, suppression, flèches, Ctrl+V). Le menu Tkinter, le sous-processus `--aiematour-jeu` et les adaptateurs Tkinter sont retirés (lot 3) ; l'hébergement par le client (`ServeurLocal`, `--aiematour-serveur`) et le solo local (`PartieLocale`, `game.main`) le sont à l'étape 3.

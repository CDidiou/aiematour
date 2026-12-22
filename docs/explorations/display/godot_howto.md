# Passage du client en Godot

1. Situation courante
- Le serveur Python est indépendant de Pygame.
- Le protocole VP1.0 est versionné.
- Le serveur est autoritaire : le client ne décide pas des règles.
- La reprise de connexion et la déduplication des actions existent déjà.
- Les objets métier sont séparés des DTO réseau.
- Les ressources graphiques peuvent être embarquées dans Godot.
C'est une bonne situation pour changer de client sans réécrire le serveur.

La migration doit donc être envisagée comme un remplacement de la couche de présentation et de communication cliente, pas comme une migration du jeu lui-même.

2. Le problème du terrain et des ressources
Trois catégories de données.

A. Les règles et paramètres statiques

Ils doivent être disponibles au client au démarrage de la partie :
- dimensions logiques du terrain : 432 × 576 ;
- position des tours ;
- géométrie de la rivière ;
- zones autorisées pour poser les personnages ;
- paramètres de rotation du camp B ;
- éventuelles autres données géométriques nécessaires au rendu.
B. Les données dynamiques

Elles sont déjà principalement couvertes par snapshot :
- positions ;
- points de vie ;
- énergie ;
- soldats ;
- tours ;
- projectiles ;
- état de la partie.
C. Les ressources graphiques

Elles n'ont pas besoin de transiter par le réseau.

Je recommande de les embarquer dans le projet Godot :
- image du terrain ;
- six images de personnages ;
- deux PNG de réactions ;
- polices ;
- éléments graphiques et effets.
Le serveur n'a pas à connaître les images utilisées par les clients.


3. contracts
Un contrat indépendant du langage.

G1.1 — Un contrat de géométrie du terrain

Créer un modèle de données indépendant, par exemple :
contracts/terrain_v1.json

Il contiendrait notamment :
{
  "version": 1,
  "width": 432,
  "height": 576,
  "river": {},
  "towers": [],
  "deployment_zones": {
    "A": {},
    "B": {}
  },
  "coordinates": {
    "origin": "top_left",
    "x_direction": "right",
    "y_direction": "down"
  }
}


Le serveur et Godot devront interpréter les mêmes données.
Transmettre un identifiant de version et embarquer les définitions statiques dans le client si le terrain ne change pas pendant une partie. Cela évite de répéter des données inutiles.

En revanche, le serveur doit vérifier que le client utilise une version compatible.


G1.2 — Un catalogue de ressources
Créer un manifeste côté Godot, par exemple :

assets/manifest.json

Il associerait les identifiants fonctionnels aux fichiers graphiques :
{
  "characters": {
    "personnage_1": "res://assets/characters/personnage_1.png",
    "personnage_2": "res://assets/characters/personnage_2.png"
  },
  "reactions": {
    "rire": "res://assets/emojis/emoji_rire.png",
    "grr": "res://assets/emojis/emoji_grr.png"
  }
}

L'important est d'avoir une correspondance stable entre les noms du catalogue réseau et les ressources graphiques.
Vérification automatique : chaque personnage du catalogue doit avoir une image correspondante.

4. Comment commencer concrètement avec Godot
Ne pas refaire le menu. Ce serait tentant, mais ce n'est pas le meilleur premier exercice.

Il faut commencer par prouver que Godot peut jouer le rôle d'un client réseau indépendant.

PHASE G0 — Préparer le terrain
1. Terminer les essais V3 encore en attente.
2. Corriger les tests connus en échec.
3. Vérifier que le client Pygame reste fonctionnel.
4. Figer les responsabilités du serveur et du client.
5. Conserver Pygame comme référence pendant le portage.

PHASE G1 — Documenter le contrat
1. Compléter protocol.md.
2. Documenter précisément le contenu de debut_partie.
3. Documenter chaque champ de snapshot.
4. Ajouter la géométrie du terrain et sa version.
5. Définir les correspondances entre noms de personnages et ressources.
6. Générer les schémas JSON depuis Pydantic.
7. Créer des exemples JSON de référence (golden files).
À ce stade, quelqu'un qui ne connaît pas Python doit pouvoir écrire un client Godot à partir de la documentation seule.

PHASE G2 — Installer Godot et réaliser un prototype

Étape 1 — Installer Godot
- Installer Godot 4.x, de préférence la version stable retenue pour le projet.
- Utiliser la version standard avec GDScript.
- Créer un nouveau projet, par exemple AieMaTour-Godot.
- Choisir le rendu 2D.
- Versionner le projet avec Git.
Je commencerais par un projet séparé, sans déplacer le code Python.

Étape 2 — Comprendre les trois notions fondamentales

Dans Godot, on manipule :

| Notion	| Rôle dans le jeu |
| ---       | --- |
| Scene	    | Un écran ou un élément réutilisable |
| Node	    | Un composant de la scène |
| Script	| La logique associée à un nœud |

Par exemple, le terrain pourra être une scène GameBoard.tscn avec plusieurs nœuds enfants :
GameBoard
├── Background
├── River
├── Towers
├── Soldiers
├── Projectiles
└── Effects


Les personnages pourront être des scènes réutilisables, instanciées autant de fois que nécessaire.

Étape 3 — Créer le premier écran

Créer une scène Main.tscn :
Main (Control)
├── ConnectionPanel
│   ├── AddressInput
│   ├── PortInput
│   └── ConnectButton
└── StatusLabel


Pour l'instant, aucun menu sophistiqué. Il suffit de pouvoir saisir l'adresse du serveur et de lancer une connexion.

Étape 4 — Faire fonctionner WebSocket

C'est le premier véritable test technique.

Godot possède WebSocketPeer, qui permet de communiquer directement avec le serveur Python.

Créer :
network/api_client.gd

Il devra gérer :
- La connexion au serveur.
- L'envoi de hello.
- La réception de welcome.
- L'envoi de connexion.
- La réception de connecte.
- La lecture des messages JSON.
- La gestion des erreurs et de la déconnexion.
Attention : WebSocketPeer fonctionne avec une boucle de polling. Il faut donc appeler régulièrement poll() et traiter les messages disponibles, sans bloquer l'interface.

Étape 5 — Recevoir une vraie partie

À ce stade, ne cherche pas encore à afficher le jeu.

Afficher simplement dans un panneau de debug :
- La version du protocole.
- L'identifiant de la partie.
- Le camp attribué.
- Le tick.
- Le nombre de tours.
- Le nombre de soldats.
- Le nombre de projectiles.
Si on arrive à recevoir et décoder ces informations depuis le serveur Python, on a validé une première brique essentielle.

Étape 6 — Afficher le terrain

Importer les ressources graphiques dans Godot.

Créer GameBoard.tscn, puis afficher :
- le fond ;
- la rivière ;
- les tours ;
- les soldats ;
- les projectiles.
Respecter les coordonnées logiques 432 × 576.

Ne pas reproduire mécaniquement Resolution et GameLayout de Pygame : les conteneurs, ancres et mises à l'échelle de Godot sont justement là pour simplifier cette partie.

Étape 7 — Gérer les deux camps

C'est un test particulièrement important.

Le terrain doit être correctement orienté pour le camp A et pour le camp B.

Il faut conserver une convention unique dans les données reçues et une fonction de transformation dans Godot pour :
- transformer les coordonnées à l'affichage ;
- transformer les coordonnées des clics en coordonnées du jeu.
Test systématique de l'aller-retour des transformations.

Étape 8 — Tester une action complète

Sur le terrain, sélectionner un personnage et le poser.

Godot envoie une action VP1.0, reçoit action_result, puis attend la confirmation de l'état réel par le serveur.

Ne pas faire confiance à l'affichage local pour décider si l'action est acceptée.

Étape 9 — Tester la reprise

Couper le Wi-Fi quelques secondes, puis rétablir la connexion.

Le client doit retrouver la même partie grâce au jeton de reprise et reconstruire son affichage depuis le snapshot.

PHASE G3 — Décider si la migration est validée

Ne pas passer à la réécriture des écrans tant que le prototype n'a pas passé les tests réseau et graphiques.

5. Organisation du projet Godot

AieMaTour-Godot/
├── project.godot
├── scenes/
│   ├── main/
│   │   └── Main.tscn
│   ├── menus/
│   │   ├── Home.tscn
│   │   ├── Lobby.tscn
│   │   └── CharacterSelection.tscn
│   └── game/
│       ├── GameBoard.tscn
│       ├── Tower.tscn
│       └── Soldier.tscn
├── scripts/
│   ├── managers/
│   │   ├── game_manager.gd
│   │   ├── session_manager.gd
│   │   ├── navigation_manager.gd
│   │   └── theme_manager.gd
│   ├── network/
│   │   └── api_client.gd
│   └── game/
│       ├── board_controller.gd
│       └── interpolation.gd
├── assets/
│   ├── terrain/
│   ├── characters/
│   ├── emojis/
│   ├── fonts/
│   └── themes/
└── tests/


Quelques principes :
- ApiClient ne connaît pas les règles du jeu.
- SessionManager gère les connexions et les phases de partie.
- GameManager conserve l'état du jeu reçu du serveur.
- BoardController s'occupe du rendu et des interactions.
- Les scènes graphiques ne communiquent pas directement avec le serveur.
Cette séparation évitera de reproduire les couplages qui peuvent apparaître dans un client graphique développé progressivement.
6. Après le prototype : G4, G5 et G6

1. G4 — Porter les écrans
   1. Accueil et connexion.
   2. Salons.
   3. Catalogue des six personnages.
   4. Partie complète.
   5. Résultats et réglages.
   Objectif : parité fonctionnelle avec Pygame sur PC.
2. G5 — Adapter au mobile
   - Interface tactile.
   - Orientation de l'écran.
   - Gestion de la mise en arrière-plan.
   - Reconnexion.
   - Saisie de l'adresse du serveur, éventuellement par QR code.
   Objectif : duel Android contre PC.
3. G6 — Packaging et bascule
   - Export Windows et Android.
   - Tests de bout en bout.
   - Documentation d'installation.
   - Décision sur le maintien ou non de Pygame.
   - Décision sur les dépôts Git.

7. Les tests obligatoires avant la bascule
Compléter les critères de réussite de G2 avec cette matrice :
| Test	                            | Camp A	| Camp B |
| ---                               | ---       | ---    |
| Affichage du terrain	            | Oui	    | Oui    |
| Positionnement des tours	        | Oui	    | Oui    |
| Affichage des soldats	            | Oui	    | Oui    |
| Rotation du terrain	            | Oui	    | Oui    |
| Clic et pose d'un personnage	    | Oui	    | Oui    |
| Réception des réactions	        | Oui	    | Oui    |
| Reconnexion et resynchronisation	| Oui	    | Oui    |

Ajouter également :
- Un snapshot reçu au milieu d'une partie doit permettre de reconstruire intégralement le terrain dynamique.
- Une perte de messages ne doit pas laisser le client dans un état incohérent.
- Un client Godot doit fonctionner sans aucun module Python importé.
- Les exemples JSON de référence doivent être acceptés par les deux implémentations.

8. Recommandation finale : trois modifications au plan initial

| Modification	                                            | Pourquoi                                               |
| ---                                                       | ---                                                    |
| Ajouter G1.1 : contrat de géométrie du terrain	        | Godot ne partage pas common.terrain.py                 |
| Ajouter G1.2 : manifeste des ressources	                | Garantir la correspondance entre catalogue et images   |
| Renforcer G2 : reconstruction depuis un snapshot isolé	| Prouver l'indépendance réelle du client                |

Et conserver impérativement la règle suivante :

Le serveur Python reste l'unique autorité. Godot ne fait que représenter le jeu, envoyer des intentions et afficher les résultats validés.


9. Par quoi commencer dès maintenant ?

1. Modifier godot_portage.md pour intégrer les compléments à G1.
2. Examiner précisément common/terrain.py et identifier toutes les données statiques nécessaires à Godot.
3. Définir le contrat JSON du terrain.
4. Créer les fichiers de référence et les tests Python.
5. Installer Godot et créer un projet minimal.
6. Réaliser le prototype WebSocket.
Ne pas commencer par apprendre Godot en réalisant un jeu d'exemple sans rapport avec AieMaTour. Apprends directement avec ton vrai projet, mais sur un prototype jetable et très limité.


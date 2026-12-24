# AieMaTour : passage à Godot

- **La V3 est close** (essais manuels concluants, voir `status.md`). Godot devient le client (G3, 24 décembre 2026, voir `decisions.md`) ; le client Pygame-ce, figé, reste la référence fonctionnelle jusqu'à la parité.
- **Évaluer maintenant est pertinent.** Le serveur est déjà indépendant du client (aucun import de Pygame dans `server/` ni `common/`, aucun import du serveur dans le client, vérifiés par `tests/architecture`). Le protocole VP1.0 est versionné, avec reprise de connexion et déduplication des actions. 
- **Objectif :** seulement Android. Sur PC seul, Godot remplacera un client qui marche, pour un gain surtout esthétique. Pour le mobile, Pygame-ce n'a pas de solution sérieuse et Godot est un bon choix.


## 1. Ce qu'apporte et coûte un client Godot

Le client Godot est une **application** (PC et APK Android). Il n'y a ni client web, ni export web.

**Apporte**

- Export Windows, Linux, macOS, Android et iOS depuis un seul projet.
- Mise à l'échelle, ancrages et conteneurs : la couche `Resolution` et le calcul de zones logiques de `terrain.md` n'ont plus lieu d'être.
- Tactile, animations, particules, audio, polices et images gérés par le moteur (plus de problème de police d'emoji).

**Coûte**

- Réécriture complète du client (environ 5 800 lignes de Python aujourd'hui : menu, écrans, rendu, session, tampon). Le serveur et le protocole restent.
- Perte de la suite de tests Python du client : à remplacer (GUT et tests de bout en bout, section 8).
- Chaîne d'outils : Godot et modèles d'export ; Android SDK et JDK ; **iOS exige un Mac et un compte Apple Developer payant**.
- Deux clients à maintenir tant que Pygame-ce reste le client PC de référence.

## 2. Contrats : correspondance avec le protocole existant

Le client Godot dialogue avec le serveur actuel, sans couche REST intermédiaire.

| Contrat | Messages VP1.0 existants |
|---|---|
| `StartSession` | `creer_salon` / `rejoindre_salon`, `pret`, puis `debut_partie` et premier `snapshot` ; en solo, salon solo démarré par le serveur |
| `EndSession` | `abandonner` (en cours de partie), `quitter_salon` ; fin de partie signalée par le serveur (`partie_finished`, résultat) |
| `PlayTurn` | **N'existe pas.** Équivalent : message `action` (`action_type: "poser_personnage"`, avec `action_id`), résultat par `action_result` |
| `GetSessionState` | `snapshot` (au démarrage, à la reprise, ou sur `resync_request`) |
| `SelectCharacter` | Pas un message : choix purement local au client (la sélection n'est transmise qu'avec l'action de pose) |
| `SubmitReaction` | `reaction`, relayée en `game_event` (`event_type: "reaction"`), liste fermée de deux emoji |

Le répertoire `contracts/` fournit, sans changer le protocole, les **schémas JSON générés depuis les modèles** (`common/messages.py`) et des **exemples de messages** (fichiers dorés) que les tests Python et les tests Godot rejouent à l'identique.

Les DTO sont déjà séparés des objets métier : le serveur sérialise via `serializer.py` et valide via `deserializer.py`. La règle « ne pas transmettre les classes Python à Godot » est donc déjà respectée.

## 3. Catégorie de données

Il y a 3 catégories.

A. Les règles et paramètres statiques

Ils doivent être disponibles au client au démarrage de la partie :
- dimensions logiques du terrain : 432 × 576 ;
- position des tours ;
- géométrie de la rivière ;
- zones autorisées pour poser les personnages ;
- paramètres de rotation du camp B ;
- éventuelles autres données géométriques nécessaires au rendu.

A regrouper dans une configuration structurée.
- Les coordonnées sont exprimées dans le repère logique 432 × 576, indépendamment de la résolution de l'écran.
- Les rotations des camps sont définies dans la configuration, plutôt que dispersées dans le code d'affichage.
- Les identifiants des éléments (tours, zones, etc.) sont stables et indépendants de leur représentation graphique.
Point architectural important : les règles qui déterminent si une action est autorisée doivent également être connues du serveur de partie. Le client les utilise pour l'affichage et les contrôles anticipés, mais le serveur reste l'autorité.

Par exemple, la zone de déploiement est utilisée par le client pour afficher les emplacements possibles, mais le serveur vérifie lui-même qu'un déploiement est légal.


B. Les données dynamiques

Elles sont déjà principalement couvertes par snapshot :
- positions ;
- points de vie ;
- énergie ;
- soldats ;
- tours ;
- projectiles ;
- état de la partie.

Il faut vérifier que le snapshot contient bien tout ce dont Godot a besoin pour reconstruire l'affichage à partir de zéro.

Par exemple :
- identifiant de chaque entité ;
- type de personnage ;
- position ;
- orientation éventuelle ;
- état d'animation ou état métier nécessaire ;
- points de vie ;
- données propres aux projectiles.
Le snapshot doit être une représentation de l'état réel du jeu, pas une description de la façon dont il faut le dessiner.

Il ne faut pas ajouter les coordonnées du terrain, les images ou la géométrie des zones dans chaque snapshot. Ce serait mélanger les données statiques et dynamiques.

C. Les ressources graphiques

Elles n'ont pas besoin de transiter par le réseau.

Elles sont embarquées dans le projet Godot :
- image du terrain ;
- six images de personnages ;
- deux PNG de réactions ;
- polices ;
- éléments graphiques et effets.
Le serveur n'a pas à connaître les images utilisées par les clients. Les ressources ne transitent ni par le protocole WebSocket de partie ni par un autre service.

Les ressources sont rangées par identifiant logique, celui de `contracts/ressources.json` :
assets/
├── terrain/
├── characters/
│   ├── golem.png
│   ├── ninja.png
│   ├── archer.png
│   ├── dragon.png
│   ├── pirate.png
│   ├── mage.png
│   └── tour.png
├── emojis/
│   ├── emoji_rire.png
│   └── emoji_grr.png
├── fonts/
└── effects/

Par exemple, le snapshot indique le nom `Golem`, la table de correspondance donne `golem`, et Godot charge l'image embarquée associée. Le serveur de partie ne transmet jamais de chemin de fichier graphique.

### Un seul serveur

Le client Godot ne parle qu'au serveur de partie Python, en WebSocket : salons, snapshots, événements, validation des actions et résultats. La configuration statique est lue dans la copie embarquée de `contracts/constantes.json`.

**Reporté à la V7**, avec les comptes : serveur de joueurs et API REST (authentification, configuration statique distante, manifeste, téléchargement des images avec empreintes et cache local).

### Règles vs Affichage

Toutes les données statiques ne sont pas forcément des données graphiques.

Exemple d'une tour :
- Sa position logique est une donnée statique.
- Son image est une ressource graphique.
- Ses points de vie sont une donnée dynamique.
- Sa zone de collision ou les règles qui déterminent ses interactions sont des données de simulation.
Ces éléments peuvent concerner le même objet, mais ils n'ont pas la même responsabilité ni la même durée de vie.

Cette séparation rendra le client Godot plus simple à maintenir.

## 4. Organisation du code Godot

Il ne faut pas organiser le projet uniquement par écrans ou par types de données. Il faut surtout séparer les responsabilités.

Proposition :
scripts/
├── config/
│   └── game_config.gd
│
├── resources/
│   └── resource_manager.gd
│
├── network/
│   ├── game_server_client.gd
│   └── game_protocol.gd
│
├── game/
│   ├── game_state.gd
│   ├── snapshot_handler.gd
│   └── event_handler.gd
│
└── managers/
    └── game_manager.gd


Le rôle de chaque ensemble est simple :
- config : lire les paramètres statiques embarqués.
- resources : charger les images embarquées.
- network : communiquer avec le serveur de partie.
- game : interpréter les snapshots et événements.
- managers : coordonner les différentes étapes.

## 5. Décisions à consigner avant de planifier

Dans `decisions.md`, section « Portage mobile et Godot ».

| # | Décision | Position proposée |
|---|---|---|
| D1 | Quelles plateformes visées ? PC seul, Android, iOS | Android d'abord (outillage gratuit), iOS ensuite si le coût (Mac, compte) est accepté |
| D2 | Langage du client | GDScript (simple, support complet sur toutes les plateformes) |
| D3 | Solo | Le serveur Python est requis. Sur PC, `localhost` ; sur téléphone, pas de solo autonome : il se connecte à un serveur sur le PC, par son adresse sur le réseau local |
| D4 | Un dépôt ou deux | Reste à arbitrer au moment de G4 ; `decisions.md` préfère deux dépôts. Dans les deux cas : ne pas déplacer `src/` |
| D5 | Réseau local sans TLS | Le protocole reste en `ws://`, sans proxy ni `wss://`. La restriction Android sur le trafic en clair vise les piles HTTP de la plateforme, pas les sockets : **à confirmer dans le prototype**, avec la permission `INTERNET` à l'export (et `ACCESS_LOCAL_NETWORK` si l'application cible Android 17, API 37, ou plus) |
| D6 | Thèmes | Porter le chargement des ressources par thèmes (parité, section 7) ; format à arrêter |

## 6. Plan

**G0. Clore la V3 et figer le client Pygame** *(faite)*

- Essais manuels de la V3 faits.
- Pygame-ce reste le client PC de référence jusqu'à la parité de Godot. Ne plus y investir que dans les corrections ; la surimpression limitée au terrain et la zone de debug de `terrain.md` peuvent attendre : Godot les rend gratuites.

**G1. Figer et publier le contrat** *(faite)*

- `network/protocol.md` complété : champs de `snapshot`, repères (terrain 432 x 576, camps A et B, rotation du camp B), rythme d'envoi des snapshots, fenêtre de reprise, ordre du handshake.
- Génération des schémas JSON depuis `common/messages.py` et fichiers dorés dans `contracts/`, avec un test Python qui valide les exemples.
- *Sortie :* un développeur qui ne connaît pas le code Python peut écrire un client à partir de ces seuls documents.

1. Inventorier les données actuelles
   Identifier dans le code Python les constantes de terrain, les paramètres de règles, les données des snapshots et les références aux images.

2. Extraire la configuration statique
   Regrouper les dimensions, positions, géométries, zones et paramètres de camps dans un fichier de configuration versionné.

3. Séparer les ressources graphiques
   Définir les identifiants logiques et le manifeste des images, polices et effets.

4. Porter le protocole dynamique
   Reprendre les structures actuelles de snapshots et d'événements dans Godot, sans modifier inutilement VP1.0.



**G2. Prototype jetable**

- Projet Godot 4.x séparé, en GDScript, un seul écran, `WebSocketPeer`, aucune interface soignée.
- Scénario de réussite, sur PC (serveur en `localhost`) puis avec l'APK sur un téléphone Android du même Wi-Fi : handshake, salon solo, snapshots reçus, terrain et soldats interpolés sans saccade, pose d'un personnage par clic ou tap avec `action_result`, réaction avec les deux PNG, **pour les deux camps** (terrain tourné, donc en duel pour le camp B), coupure du Wi-Fi quelques secondes puis reprise de la même partie.
- *Sortie :* liste chiffrée de ce qui a marché, de ce qui a posé problème (trafic en clair, tactile, mise en arrière-plan) et une estimation du reste à faire.

**G3. Décision de migration** *(à consigner dans `decisions.md`)*

- Si G2 est concluant et D1 confirme le mobile : engager G4. Sinon : rester sur Pygame-ce (PC) et archiver le prototype.

**G4. Porter les écrans, dans l'ordre de ton texte**

1. Accueil et saisie adresse/port. 2. Salons (créer, rejoindre, liste). 3. Catalogue des six personnages. 4. Session de jeu. 5. Résultats et réglages.
- Architecture proposée dans ton texte conservée : `ApiClient` (WebSocket), `SessionManager` (phases, reprise), `GameManager`, `ThemeManager`, `NavigationManager`. `CharacterCard.tscn` réutilisée six fois, trois colonnes sur ordinateur, deux sur mobile.
- *Sortie :* partie solo puis duel complets jouables depuis Godot sur PC, sans Pygame.

**G5. Adapter au mobile**

- Interface tactile, orientations, mise en arrière-plan (la reprise doit couvrir la durée d'une interruption courte), saisie de l'adresse du serveur (clavier mobile, éventuellement code QR).
- *Sortie :* duel Android et PC sur le même réseau local.

**G6. Packaging et bascule**

- Exports, documentation, tests de bout en bout. Décider du sort du client Pygame-ce (conservé pour PC ou retiré), et du découpage en dépôts (D4).

## 7. Thèmes, emoji, ressources

- **Emoji :** PNG 128 x 128 transparents, déclarés comme ressources (`resources/emojis/emoji_rire.png`, `emoji_grr.png`). Aucune dépendance à une police d'emoji. La liste fermée de deux emoji vient du protocole.
- **Thèmes :** le client Godot charge ses couleurs, images, polices et sons d'après un thème, comme le client Pygame-ce. Piste à confirmer : les TOML restent la source, un script les convertit en JSON embarqué, avec les mêmes contrôles (six images de personnages obligatoires, autres absences tolérées).
- **Personnages :** les six images actuelles sont réutilisées telles quelles.

## 8. Tests

Quatre niveaux :

1. **Python** : règles et protocole (suite actuelle du serveur, inchangée).
2. **Contrat** : mêmes fichiers dorés rejoués côté Python et côté Godot.
3. **Godot** : GUT pour la logique des managers (reprise, interpolation, conversion de coordonnées des deux camps).
4. **Bout en bout** : un vrai serveur Python lancé par un utilitaire de test (comme `tests/support/network/serveur_processus.py`) et Godot en mode sans fenêtre (`--headless`) qui joue un scénario court.

## 9. Points de vigilance

| Sujet | État / recommandation |
|---|---|
| Réseau mobile | Reprise par jeton déjà en place ; vérifier la durée de la fenêtre de reprise face à une mise en arrière-plan |
| Sécurité | Validation côté serveur déjà en place ; limite de 4 096 octets par message ; pas de TLS sur le LAN (voir D5) |
| Synchronisation | Le serveur fait autorité ; le client interpole ; le tick est indépendant de `seq` |
| Versions | `hello`/`welcome` refusent une version incompatible ; Godot doit annoncer la sienne |
| Ressources | Embarquées dans le client Godot ; PNG d'emoji partagés avec le client Pygame |
| Découverte du serveur | Non décidée (`decisions.md`) ; sur mobile, l'adresse se saisit à la main au début |
| Deux clients | Tant que Pygame-ce reste de référence, toute évolution de règle ou de protocole doit être testée avec les deux |

## 10. Premier objectif technique

Une partie complète, deux joueurs, depuis Godot, **sans Pygame** : accueil, catalogue des personnages, salon, session, pose d'une action, résultat. Le critère de réussite est le même ; il vient simplement après G1 et G2 plutôt qu'avant le contrat.

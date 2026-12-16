# Architecture du serveur

- **Statut :** Référence (état d'implémentation du §15 à tenir à jour)
- **Domaine :** Serveur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `development/decisions.md`, `server/game_manager.md`, `server/lobby_manager.md`, `server/simulation_loop.md`

## 1. Objet et périmètre

Ce document décrit l'architecture du sous-système serveur de **La Bataille des Tours**, en distinguant :

- les composants effectivement présents dans le code source fourni ;
- les responsabilités prévues par l'architecture client/serveur ;
- les éléments qui restent à implémenter avant de disposer d'un serveur réseau opérationnel.

Le serveur a pour vocation d'héberger les parties, de faire autorité sur les règles, de valider les actions des joueurs et de fournir aux clients une représentation publique de l'état du jeu.

Le code serveur examiné se trouve principalement dans :

```text
src/aiematour/
├── commun/
│   ├── messages.py
│   └── protocol.py
└── server/
    ├── ai.py
    ├── cli.py
    ├── deserializer.py
    ├── game_loop.py
    ├── game_manager.py
    ├── connection_manager.py
    ├── serializer.py
    └── moteur/
        ├── parameters.py
        └── rules.py
```

**État important :** les briques de gestion des parties, de simulation, de sérialisation, de désérialisation et de suivi des connexions existent. En revanche, le point d'entrée serveur réseau n'est pas terminé : `server/cli.py::servir()` lève actuellement `NotImplementedError`. Le transport WebSocket et l'orchestration complète des échanges ne sont donc pas opérationnels dans le code fourni.

## 2. Principes d'architecture

L'architecture repose sur les principes suivants :

1. **Serveur autoritaire** : le client transmet des intentions ; le serveur valide et applique les actions.
2. **Moteur indépendant** : les règles de jeu ne dépendent ni de Pygame, ni du transport réseau, ni du stockage.
3. **Séparation des responsabilités** : simulation, hébergement des parties, connexions, protocole et transport sont des couches distinctes.
4. **Isolation des parties** : chaque session possède son moteur, son compteur de tick, ses files d'actions et ses données d'idempotence.
5. **Synchronisation explicite** : les accès concurrents à une partie sont protégés par un verrou propre à cette session.
6. **Temps de simulation fixe** : la boucle fait avancer les parties à 20 Hz, indépendamment du rythme d'arrivée des messages réseau.
7. **Séparation des compteurs** : `tick` appartient à la partie ; `seq` appartient à la connexion destinataire.
8. **Contrat réseau versionné** : les enveloppes et payloads sont définis dans les modules communs et validés avant leur adaptation en commandes moteur.

## 3. Vue d'ensemble

### 3.1. Architecture des composants présents

```text
                  CLIENT
                    |
          messages client -> serveur
                    |
          [Contrat commun V1.0]
       commun/messages.py + protocol.py
                    |
           [Désérialisation]
             server/deserializer.py
                    |
          commande métier / action
                    |
          [Gestionnaire de parties]
             server/game_manager.py
                    |
        +-----------+-----------+
        |                       |
 [Boucle de simulation]   [Snapshots]
 server/game_loop.py      server/serializer.py
        |                       |
        v                       |
 [Moteur de jeu]                |
 server/moteur/rules.py        |
        |                       |
        +-----------------------+
                    |
          [Gestion des connexions]
       server/connection_manager.py
                    |
          enveloppe serveur avec seq
                    |
        server/websocket_server.py
        (transport WebSocket asyncio)
                    |
                  CLIENT
```

Ce schéma décrit les briques et leurs rôles logiques. Elles sont assemblées dans `ServeurWebSocket` (§13) : le serveur est exécutable et héberge des duels sur réseau local.

### 3.2. Responsabilités

| Module | Responsabilité |
|---|---|
| `server/moteur/rules.py` | Simulation, règles métier, validation des placements, combats et état terminal. |
| `server/ai.py` | Production d'intentions de placement pour un camp IA. |
| `server/game_manager.py` | Registre des sessions, contrôle d'accès, actions, pause, ticks, snapshots et purge des parties inactives. |
| `server/game_loop.py` | Boucle périodique qui fait avancer les parties éligibles. |
| `server/connection_manager.py` | Cycle de vie des connexions abstraites et attribution de `seq` par connexion. |
| `server/deserializer.py` | Décodage/validation des messages entrants et conversion de l'action de pose en commande moteur. |
| `server/serializer.py` | Construction d'un état public et d'enveloppes `snapshot` V1.0 (une resynchronisation est servie par un `snapshot`). |
| `commun/messages.py` | Modèles et validation des enveloppes et payloads du protocole. |
| `commun/protocol.py` | Encodage et décodage JSON, validation des enveloppes et limites de taille. |
| `server/cli.py` | Point d'entrée en ligne de commande (`--config`, `--host`, `--port`) ; lancé aussi par le client pour un serveur local (`client/serveur_local.py`). |

## 4. Gestion des parties

### 4.1. `GestionnaireParties`

`GestionnaireParties` est la couche d'hébergement au-dessus du moteur `Partie`. Il maintient en mémoire un dictionnaire de sessions indexées par `partie_id`.

Ses responsabilités sont :

- créer et détruire une partie ;
- retrouver une session ;
- vérifier le jeton propriétaire ;
- recommencer une partie ;
- marquer la session connectée ou déconnectée ;
- accepter une action de pose ;
- programmer une action pour le prochain tick ;
- faire avancer une partie ou toutes les parties ;
- produire un snapshot ;
- purger les parties devenues inactives.

Il ne dépend ni de Pygame ni d'un transport réseau.

### 4.2. `SessionPartie`

`SessionPartie` regroupe les métadonnées d'hébergement et l'instance du moteur.

| Champ | Rôle |
|---|---|
| `partie_id` | Identifiant opaque de la partie, généré avec UUID. |
| `owner_token` | Jeton secret nécessaire aux opérations protégées. |
| `partie` | Instance du moteur `Partie`. |
| `difficulte` | Nom du profil associé à la session. |
| `camp` | Camp associé au propriétaire de cette session ; valeur par défaut `Camp.A`. |
| `connecte` | Indique si le propriétaire est considéré connecté. |
| `cree_a` | Date monotone de création. |
| `derniere_activite` | Date monotone de la dernière activité. |
| `_actions_vues` | Résultats mémorisés des actions déjà traitées. |
| `_actions_ordre` | Ordre de mémorisation permettant de borner l'historique. |
| `en_pause` | Suspend l'avancement automatique. |
| `verrou` | Verrou réentrant protégeant l'état de cette session. |
| `tick` | Compteur de pas de simulation propre à la partie. |
| `file_actions` | File FIFO des actions à appliquer au prochain tick. |
| `_actions_en_attente` | Identifiants d'actions déjà présentes dans la file. |

Le jeton propriétaire ne doit pas être diffusé dans les snapshots.

### 4.3. Identifiants et jetons

Deux valeurs distinctes sont générées à la création :

- `partie_id` : UUID hexadécimal, utilisé pour retrouver la session ;
- `owner_token` : jeton aléatoire créé par `secrets.token_urlsafe(32)`, utilisé pour autoriser les opérations.

La comparaison du jeton utilise `secrets.compare_digest`. Les erreurs d'accès et les parties inconnues sont représentées par `AccesRefuse` et `PartieInconnue`.

Chaque participant d'une session (`ParticipantPartie`) possède son propre jeton secret, son camp et sa présence. `owner_token` est celui du premier participant (le seul en solo). Ces jetons restent internes au serveur : ils ne sont jamais envoyés aux clients, qui n'ont que leur jeton de reprise réseau (`development/decisions.md` §5), distinct.

### 4.4. Création et redémarrage

`creer()` sélectionne un profil dans `NIVEAUX` (ou `REGLES_NORMAL` par défaut), construit un moteur `Partie`, crée une session et l'enregistre.

Une graine facultative peut être fournie pour rendre les décisions aléatoires reproductibles. Sans graine explicite, le moteur crée sa propre graine.

`recommencer()` conserve le même identifiant de partie et le même jeton propriétaire, mais remplace le moteur par une nouvelle instance. Le compteur `tick`, la file d'actions et l'historique d'idempotence sont réinitialisés.

### 4.5. Modèle de partie actuellement géré

`GestionnaireParties` gère deux modes (`SessionPartie.mode`) :

- **solo** (`creer()`) : un participant au camp A, l'IA au camp B ;
- **duel** (`creer_duel(a, b)`) : deux humains, camps A et B, aucune IA, profil `REGLES_DUEL`, mode triche interdit.

La présence est suivie par participant. Dès qu'un humain est déconnecté, la simulation de toute la partie est suspendue ; passé `delai_reconnexion_secondes` (60 s), il abandonne et son adversaire l'emporte (`raison_fin = "abandon"`). Pour le réseau, trois opérations s'ajoutent : `programmer_poser()` (voie unique de pose : mise en file, rejeu fidèle, détection d'un `action_id` réutilisé), `abandonner()` et `reconnecter()` (présence et snapshot dans une même section critique). Voir `server/game_manager.md`.

### 4.6. Mode triche et configuration

Le mode triche est porté par `SessionPartie.cheat_mode`, fixé à la création
par `GestionnaireParties.creer()`. Il autorise les commandes privilégiées
comme `definir_pause()` ; hors mode triche, cette commande lève
`PrivilegeRefuse`. Le profil de règles `cheat` (`REGLES_CHEAT`) et le droit
d’utiliser les commandes privilégiées sont deux notions explicites :
`cheat_mode` peut être fourni à la création et, s’il est omis, est activé
uniquement lorsque le profil transmis est `REGLES_CHEAT`.

Pour le solo local, l’interrupteur est `game.cheat` dans
`config/config_user.yaml`, ou la variable `AIEMATOUR_CHEAT` qui est prioritaire.
La configuration du serveur est distincte : le point d’entrée
`server/cli.py` lit par défaut `config/serveur.yaml`, modifiable avec
`--config`. L'option `features.cheat_mode` de ce fichier devient
`triche_autorisee` du serveur : elle est annoncée dans `welcome`, et un salon
solo de difficulté `cheat` est refusé (`triche_interdite`) si elle est fausse.
Le duel ignore le mode triche. Le client distant ne peut jamais s’accorder
lui-même ce droit. Les commandes privilégiées (pause) n'ont pas encore de
message réseau.

## 5. Traitement des actions

Deux chemins sont présents dans `GestionnaireParties`.

### 5.1. Application immédiate : `poser()`

`poser(partie_id, owner_token, nom, x, y, client_action_id=None)` :

1. retrouve la session et vérifie le jeton ;
2. prend le verrou de la session ;
3. met à jour l'activité ;
4. vérifie si l'identifiant d'action a déjà été traité ;
5. appelle `Partie.poser_avec_resultat()` pour valider et appliquer le placement ;
6. mémorise le résultat si `client_action_id` est fourni ;
7. retourne le `ResultatAction`.

La vérification, l'application et la mémorisation se déroulent dans la même section critique. Cela évite qu'une même action reçue simultanément deux fois soit appliquée deux fois.

L'historique est borné à 64 identifiants par défaut.

### 5.2. Application au prochain tick : `programmer_poser()`

`programmer_poser()` ajoute une intention à `file_actions` et retourne le numéro du tick auquel elle doit être traitée, soit `session.tick + 1`.

Si un `client_action_id` est déjà traité ou déjà en attente, l'action n'est pas ajoutée une seconde fois.

Au début du tick, `appliquer_actions()` vide la file dans l'ordre d'arrivée et appelle pour chaque action `Partie.poser_avec_resultat()`. Les résultats sont mémorisés pour l'idempotence.

Ce chemin permet de synchroniser l'application des commandes avec les pas de simulation plutôt que de modifier le moteur au moment arbitraire de la réception réseau.

### 5.3. Autorité métier

Le gestionnaire ne réimplémente pas les règles de placement. Il délègue au moteur, qui contrôle notamment :

- l'état de la partie ;
- le nom du personnage ;
- la zone de pose du camp ;
- l'énergie disponible.

Une action réseau ne doit donc jamais créer directement une entité dans le moteur.

## 6. Boucle de simulation

### 6.1. `BoucleServeur`

`server/game_loop.py` fournit `BoucleServeur`. Cette classe est indépendante du transport et du framework web.

Elle utilise :

- `DT` : durée d'un pas, soit 0,05 seconde ;
- `MAX_RATTRAPAGE` : limite de temps réel rattrapable ;
- `AccumulateurDePas` : conversion du temps écoulé en nombre entier de pas ;
- `time.monotonic` : horloge monotone pour mesurer les intervalles.

La fréquence nominale est donc de 20 ticks par seconde.

### 6.2. Déroulement d'un tick

`tick_une_fois()` exécute, dans l'ordre :

1. `gestionnaire.avancer_toutes()` ;
2. `gestionnaire.purger_abandonnees()` ;
3. incrément du compteur de ticks de la boucle ;
4. appel synchrone du callback optionnel `sur_tick`.

Pour chaque partie, `GestionnaireParties.avancer()` vérifie si elle doit avancer. Si c'est le cas, il applique la file d'actions, fait avancer le moteur et incrémente le `tick` de la session.

### 6.3. Pause et déconnexion

`doit_avancer(session)` retourne faux lorsque :

- la session est en pause ;
- la partie est terminée ;
- le propriétaire est déconnecté depuis au moins `pause_sans_connexion_secondes`.

Une session connectée et non terminée avance normalement. Par défaut, la pause après déconnexion est de 10 secondes.

La purge des parties inactives est distincte de cette pause : `ttl_abandon_secondes` vaut 300 secondes par défaut. La boucle peut donc arrêter temporairement la simulation d'une session déconnectée, puis la supprimer après une durée d'inactivité plus longue.

### 6.4. Thread de simulation

`demarrer()` lance `_run()` dans un thread daemon nommé `aiematour-game-loop`. `arreter()` signale l'arrêt et attend la fin du thread avec un délai maximal.

`avancer_du_temps()` et `tick_une_fois()` sont aussi exposées pour permettre des tests déterministes sans démarrer le thread.

## 7. Concurrence et synchronisation

La boucle de simulation et les futurs handlers réseau peuvent s'exécuter dans des threads différents. L'état du moteur ne doit pas être lu ou modifié simultanément sans protection.

Le code définit deux niveaux de verrou :

- le verrou du `GestionnaireParties`, qui protège le registre `_parties` ;
- le verrou réentrant de chaque `SessionPartie`, qui protège le moteur et les métadonnées modifiées concurremment.

Les opérations sur une partie — progression, pose, redémarrage et sérialisation — prennent le verrou de session.

La règle de verrouillage documentée est : **verrou du gestionnaire puis verrou de session**, ou un seul des deux ; ne jamais prendre le verrou du gestionnaire depuis une section qui détient déjà un verrou de session.

Le verrou de session est réentrant (`threading.RLock`) afin de permettre des appels imbriqués dans une même section protégée.

### 7.1. Frontière avec `asyncio`

La documentation d'architecture prévoit un transport WebSocket piloté par `asyncio`, alors que `BoucleServeur` fonctionne dans un thread Python dédié.

Le callback `sur_tick` est appelé de manière synchrone dans le thread de simulation. Il ne faut donc pas y appeler directement `await websocket.send(...)`, ni manipuler librement les objets WebSocket depuis ce thread.

La frontière recommandée est de transmettre à la boucle `asyncio` des données indépendantes et déjà préparées, par exemple un snapshot. `loop.call_soon_threadsafe(...)` peut programmer le traitement dans le thread de la boucle réseau. Une `asyncio.Queue` peut également être alimentée via `call_soon_threadsafe`.

Il faut éviter de transmettre à la boucle réseau un objet `GestionnaireParties` mutable que la simulation continuerait à modifier. Le snapshot constitue une frontière plus sûre entre les deux environnements d'exécution.

**État actuel :** le callback existe, mais son raccordement à une boucle `asyncio` et à un serveur WebSocket n'est pas implémenté dans les fichiers fournis.

## 8. Gestion des connexions

### 8.1. `GestionnaireConnexions`

`server/connection_manager.py` fournit un registre en mémoire de connexions abstraites.

Il sait :

- créer une connexion ;
- retrouver une connexion par identifiant ;
- exiger son existence ;
- attribuer le prochain numéro de séquence ;
- fermer et retirer une connexion ;
- lister et compter les connexions présentes.

Il ne dépend pas d'une bibliothèque WebSocket concrète et ne gère pas les sockets elles-mêmes.

### 8.2. États de connexion

`EtatConnexion` définit quatre états :

| État | Signification |
|---|---|
| `EN_ATTENTE` | Canal ouvert, en attente du message `hello` / bonjour. |
| `PROTOCOLE_ACCEPTE` | Protocole accepté ; le message de bienvenue a été envoyé et l'identification reste à faire. |
| `IDENTIFIEE` | Joueur associé à la connexion après identification. |
| `FERMEE` | Connexion fermée. |

`accepter_protocole()` n'autorise la transition que depuis `EN_ATTENTE`. `associer_joueur()` associe le joueur et passe à `IDENTIFIEE`, sauf si la connexion est déjà fermée. `fermer()` efface l'association au joueur.

Ces états fournissent les primitives du cycle de vie ; `ServeurWebSocket` les pilote (§13).

### 8.3. Identifiant de connexion

Chaque connexion reçoit un identifiant opaque généré avec `secrets.token_urlsafe(16)`. Il est distinct de l'identifiant de partie et des jetons d'autorisation de session.

## 9. Compteurs `tick` et `seq`

Les deux compteurs ont des périmètres différents.

| Compteur | Portée | Rôle |
|---|---|---|
| `tick` | Session de partie | Numéro du pas de simulation de cette partie. |
| `seq` | Connexion destinataire | Ordre des messages sortants sur ce flux de connexion. |

Le compteur `tick` est stocké dans `SessionPartie` et incrémenté après chaque avancement effectif de la partie.

Le compteur `seq` est stocké dans `Connexion`. Il commence en interne à zéro ; le premier appel à `prochain_seq()` renvoie 1. Chaque message serveur suivant attribue la valeur suivante. Une nouvelle connexion ouvre un nouveau flux et repart à 1.

`GestionnaireParties.snapshot()` reçoit `seq` en argument : le gestionnaire de parties ne le calcule pas. La couche d'émission doit demander le numéro à la connexion destinataire puis le fournir au sérialiseur.

`preparer_enveloppe_serveur()` fournit également un utilitaire pour construire une enveloppe serveur en attribuant un `seq` frais.

## 10. Désérialisation des messages entrants

`server/deserializer.py` adapte le contrat commun aux commandes attendues par le serveur.

### 10.1. Validation de l'enveloppe

`message_depuis_json()` :

1. décode le JSON au moyen de `commun.protocol.decoder_message()` ;
2. transforme les erreurs de décodage en erreurs applicatives stables ;
3. vérifie que la racine est un objet ;
4. vérifie la présence et le type du champ `type` ;
5. appelle `valider_message(..., direction="client")` pour valider l'enveloppe et le modèle correspondant.

Le module ne dépend ni de Pygame ni du transport WebSocket.

### 10.2. Erreurs applicatives

`MessageInvalide` transporte :

- un code stable ;
- un message explicatif ;
- éventuellement le nom du champ concerné.

Les codes produits incluent notamment `champ_manquant`, `champ_inconnu`, `champ_invalide`, `version_incompatible`, `type_inconnu`, `message_invalide`, `message_trop_gros` et `json_invalide`.

### 10.3. Adaptation en action moteur

Le type `ActionPoser` représente une commande de pose et contient le nom du personnage, les coordonnées, l'identifiant d'action client et l'identifiant de partie.

`action_depuis_dict()` et `action_depuis_json()` adaptent un message réseau à cette commande. Dans le code fourni, l'action de jeu prise en charge par cet adaptateur est `poser_personnage`. Les autres types de messages qui ne représentent pas cette action sont refusés avec `action_non_supportee`.

La désérialisation ne réalise pas elle-même le placement : elle produit une commande à transmettre à la couche de gestion, qui vérifiera les droits et demandera au moteur de valider l'action.

## 11. Sérialisation des états

### 11.1. État public

`server/serializer.py` construit une représentation publique du moteur, destinée au client. Elle comprend :

- l'état de la partie vu du camp destinataire ;
- le camp du destinataire ;
- son énergie et son énergie maximale ;
- les tours : identifiant, camp, coordonnées, PV, PV max, état vivant et rayon ;
- les soldats : identifiant, camp, nom, coordonnées, PV, PV max et rayon ;
- les effets de tir temporaires.

Le sérialiseur peut également inclure la difficulté et une raison de fin si elles sont fournies.

Les nombres sont contrôlés : les booléens ne sont pas acceptés comme nombres et les valeurs flottantes NaN ou infinies sont refusées.

### 11.2. Enveloppe V1.0

`snapshot_vers_dict()` construit une enveloppe `snapshot` avec :

- `version_protocole` ;
- `type` ;
- `partie_id` ;
- `tick` ;
- `seq` ;
- `payload` contenant l'état public.

Le modèle Pydantic correspondant (`Snapshot`) valide l'enveloppe finale avant sa conversion en dictionnaire JSON.

Le `tick` doit être un entier positif ou nul. Le `seq` doit être un entier supérieur ou égal à 1. L'identifiant de partie doit être une chaîne non vide.

### 11.3. Sérialisation JSON

Les fonctions `snapshot_vers_json()`, `session_vers_json()` et `partie_vers_json()` encodent les données validées en JSON via `commun.protocol.encoder_message()`.

`serialiser_partie()` et `session_vers_json()` sont conservées comme alias d'API historiques, mais produisent désormais un snapshot V1.0.

### 11.4. Pas de secrets dans les snapshots

Le sérialiseur construit un état public à partir du moteur. Il n'inclut ni `owner_token`, ni les données internes d'accès à la session. Le snapshot est une vue de jeu, pas une sérialisation complète de l'objet `SessionPartie`.

## 12. Cycle d'un échange réseau

1. Le transport accepte une connexion ; un `CanalClient` et une `Connexion` (état `EN_ATTENTE`) sont créés.
2. Le premier message doit être `hello`. Version acceptée : `welcome`, `PROTOCOLE_ACCEPTE`. Sinon `welcome` avec `version_acceptee: false` et fermeture (1002).
3. `connexion` identifie le joueur (`connecte`, jeton de reprise) ou reprend sa session avec son jeton.
4. Les opérations de salon (`lister_salons`, `creer_salon`, `rejoindre_salon`, `pret`, `quitter_salon`) répondent au demandeur et notifient l'autre participant par un message `salon`.
5. Quand le dernier joueur est prêt, `GestionnaireParties` crée la partie ; chaque joueur reçoit `salon` (`en_cours`), `debut_partie`, puis un `snapshot` complet.
6. Le thread de simulation (`BoucleServeur`, 20 Hz) fait avancer les parties. Après chaque pas, `sur_tick` prévient la boucle asyncio par `call_soon_threadsafe` ; le thread ne touche jamais une socket.
7. La boucle asyncio envoie à chaque joueur son snapshot, construit au moment de l'envoi, du point de vue de son camp. Un client lent reçoit l'état le plus récent, pas une file de snapshots.
8. `action` est mise en file (`programmer_poser`) puis jugée et appliquée au début du tick suivant ; après le pas, la boucle asyncio envoie l'`action_result` (accepté avec `applied_tick`, ou refusé avec un motif), puis le snapshot qui montre la pose. Seuls un rejeu, un conflit ou un refus `partie_suspendue` reçoivent une réponse immédiate. Rejouer un `action_id` renvoie le résultat d'origine ; le réutiliser pour une autre action est un `refus` `action_id_reutilise`.
9. `resync_request` est servi par un snapshot ordinaire. `abandonner` termine la partie aussitôt.
10. En fin de partie : snapshot final puis `partie_finished` pour chaque joueur, et le salon est fermé.

## 13. Point d'entrée et démarrage

`server/cli.py` définit :

- `lire_arguments()` : lecture de `--config`, par défaut `config/serveur.yaml` ;
- `servir(config_path)` : charge la configuration, crée un `ServeurWebSocket` et l'exécute ;
- `main()` : configuration des logs et `asyncio.run(servir())` ; configuration absente ou invalide : code de sortie 2.

### 13.1. `ServeurWebSocket`

`server/websocket_server.py` assemble les briques :

| Élément | Rôle |
|---|---|
| `GestionnaireConnexions` | Une `Connexion` par socket, avec son compteur `seq`. |
| `GestionnaireSalons` | Salons à deux joueurs (`server/lobby_manager.md`). |
| `GestionnaireParties` + `BoucleServeur` | Parties et simulation à 20 Hz dans un thread. |
| `Joueur` | Identité qui survit à ses connexions pendant le délai de reprise. |
| `PartieReseau` | Qui joue quelle partie, jetons internes, fin restant à livrer. |
| `CanalClient` | Point unique d'émission d'une connexion (voir ci-dessous). |

Paramètres du constructeur : `host`, `port`, `triche_autorisee`, `delai_reconnexion_s` (60), `nom_serveur`, `horloge` (injectable : les tests simulent les 60 s), `intervalle_expiration_s` (période de la purge des joueurs expirés), `parties` (gestionnaire injectable).

**`CanalClient` et l'ordre des messages.** Tout message passe par une file unique par connexion. `envoyer()` attend l'écriture ; `envoyer_en_fond()` rend la main aussitôt (notification à l'autre joueur). L'ordre d'arrivée est l'ordre des demandes, et le `seq` est attribué à l'écriture : un client ne voit jamais une notification périmée après un état plus récent, ni de trou de `seq`. `envoyer_snapshot()` construit le message au moment de son tour.

**Reprise.** Une connexion avec un jeton valide remplace l'ancienne, qui est fermée avec le code 4001 (le client ne doit pas se reconnecter en boucle). Un joueur en partie reçoit un snapshot complet avant la reprise de la simulation. Un joueur qui revient après la fin de sa partie reçoit le snapshot final et `partie_finished`. Au-delà de 60 s : `jeton_invalide`.

**Codes de refus propres à la partie** : `partie_non_demarree` (aucune partie en cours), `partie_inconnue` (`partie_id` qui n'est pas la vôtre), `partie_en_cours` (`quitter_salon` : utiliser `abandonner`), `action_id_reutilise`, `capacite_non_supportee` (`capacite_max` ≠ 2), `triche_interdite`.

## 14. Architecture cible plus large

Les documents d'architecture décrivent une séparation entre deux services à terme :

### 14.1. Serveur de parties

Responsable du temps réel :

- connexions et joueurs ;
- salons ;
- sessions de parties ;
- validation des commandes ;
- simulation autoritaire ;
- snapshots ;
- déconnexions, reconnexions et abandons.

Le LAN est le premier objectif de mise en service. Le même programme serveur doit pouvoir être utilisé en mode solo local, en hébergement par un joueur ou sur un serveur dédié, avec une configuration différente.

### 14.2. Serveur de comptes

Responsable des données persistantes et des fonctions qui ne doivent pas se trouver dans la boucle de simulation :

- comptes et identités ;
- profils ;
- statistiques et historique ;
- classement et matchmaking dans une version ultérieure.

Les documents de conception précisent que le serveur de parties doit pouvoir fonctionner sans serveur de comptes, notamment pour le mode invité et le duel LAN initial.

### 14.3. Salons

Un salon et une partie sont deux objets différents :

- le salon organise les joueurs, leur présence, leur disponibilité et le lancement ;
- la partie porte l'état du jeu et sa simulation.

`GestionnaireSalons` (`server/lobby_manager.py`) gère création, liste, entrée, sortie, prêt, démarrage et clôture. Les salons sont à deux joueurs au plus, sans spectateur.

### 14.4. Transport WebSocket

Le transport WebSocket (`server/websocket_server.py`) apporte une communication bidirectionnelle, une connexion persistante, des messages JSON simples à transporter et une gestion des déconnexions relativement simple. Il convient à un serveur Python hébergé par un joueur sur son PC (cas de la V1) comme à un serveur dédié.

La couche `transport` ne connaît pas les règles du jeu. Elle :

- accepte les connexions ;
- reçoit les trames et décode les messages ;
- transmet les messages validés au gestionnaire de connexions ;
- envoie les réponses.

WebSocket maintient une connexion persistante mais ne garantit pas que le client soit toujours connecté : coupures réseau et reconnexions sont gérées explicitement (règles : `development/decisions.md`).

À faire (non appliqué aujourd'hui, malgré les clés `max_sessions` et `max_messages_per_second` de la configuration) :

- limiter le nombre de connexions simultanées ;
- limiter la fréquence des messages (la taille est limitée à 4096 octets par message) ;
- valider les actions côté serveur ;
- utiliser `wss://` ou un réseau de confiance dès que le serveur est accessible hors du réseau local.

### 14.5. Modules cibles

```text
src/aiematour/server/
    websocket_server.py
    connection_manager.py
    lobby_manager.py
    game_manager.py
    game_loop.py
```

| Module | Responsabilité |
|---|---|
| `websocket_server.py` | WebSocket, handshake, joueurs, jetons de reprise, aiguillage des messages, diffusion |
| `connection_manager.py` | Connexions et compteur `seq` |
| `lobby_manager.py` | Salons, participants, disponibilité (voir `server/lobby_manager.md`) |
| `game_manager.py` | Parties, actions, présence, abandon, snapshots |
| `game_loop.py` | Simulation à 20 Hz dans un thread |

Les modèles et le codec restent dans `commun` (`commun/messages.py`, `commun/protocol.py`). Le sérialiseur distinct `server/serializer.py` construit les snapshots publics. Le gestionnaire de connexions orchestre les interactions entre les autres modules. Le moteur de jeu reste indépendant du transport.

## 15. État d'implémentation

| Fonctionnalité | État dans le code |
|---|---|
| Moteur de jeu indépendant | Présent dans `server/moteur/`. |
| IA produisant des intentions | Présente dans `server/ai.py`. |
| Gestionnaire de sessions de parties | Présent : solo et duel à deux joueurs, jeton et présence par participant. |
| File d'actions appliquée au prochain tick | Présente dans `game_manager.py` ; voie unique (`programmer_poser`) en solo et en réseau, résultat livré après l'exécution. |
| Idempotence des actions par `(joueur_id, action_id)` | Présente, avec détection d'un identifiant réutilisé pour une autre action. |
| Boucle à pas fixe de 20 Hz | Présente dans `game_loop.py`. |
| Pause et expiration des parties inactives | Présentes dans `game_manager.py`. |
| Registre de connexions et états de connexion | Présent dans `connection_manager.py`. |
| Compteur `seq` par connexion | Présent ; attribué à l'écriture par `CanalClient`. |
| Validation des messages client V1.0 | Présente dans `deserializer.py` et les modules communs. |
| Snapshots et resynchronisation V1.0 | Présents : snapshot à chaque pas, `resync_request`, snapshot de reprise. |
| Serveur WebSocket concret | Présent : `websocket_server.py`. |
| Handshake, identification, jetons de reprise | Présents, avec remplacement de connexion (code 4001) et expiration. |
| Démarrage effectif via CLI | Opérationnel (`aiematour-serveur`). |
| Gestionnaire de salons | Présent : `lobby_manager.py`. |
| Duel réseau à deux joueurs | Présent : démarrage automatique, camps A et B, fin et abandon. |
| Reconnexion d'un joueur en partie | Présente : suspension immédiate, snapshot avant reprise, abandon à 60 s. |
| Limites de connexions et de fréquence de messages | Non appliquées. |
| Notification à l'adversaire d'une déconnexion | Non prévue par le protocole actuel. |
| Serveur de comptes | Hors du périmètre du code serveur fourni. |

## 16. Reste à faire

La couche serveur du duel LAN est complète (`development/roadmap.md`, étape 3). Restent :

1. **Client multijoueur** : connexion, salons, affichage des snapshots, envoi des actions, suivi de `seq` et resynchronisation (`specification.md` §8.4).
2. **Limites** : nombre de connexions, fréquence des messages.
3. **Notifications de présence** : prévenir l'adversaire d'une déconnexion ou d'une reprise (`game_event`).
4. **Statistiques et classement** : serveur de comptes, hors périmètre actuel.
5. **Nettoyage des salons fermés**, conservés en mémoire.

## 17. Tests associés

Les tests du serveur sont rangés par thème sous `tests/server/` :

| Dossier | Contenu |
|---|---|
| `engine/` | IA, règles, états de partie, pas fixe, graine, identifiants d'entités |
| `games/` | `GestionnaireParties` (solo, duel, actions de transport), boucle de simulation, sérialisation et désérialisation |
| `network/` | Serveur WebSocket sur vrais sockets locaux et horloge simulée : salons, démarrage de partie, échanges de jeu, reprise, canal d'émission, et `test_acceptance_lan.py` (critères d'acceptation de `development/decisions.md` §9) |

Le banc d'essai partagé est `tests/server/network/ws_bench.py` (fixture `banc`, `Banc.lancer_duel()`, `Banc.avancer()`). Les tests de partie font avancer la simulation pas à pas ; un seul test lance le vrai thread de simulation pour vérifier le pont avec la boucle asyncio.

## 18. Règles à préserver lors des évolutions

- Le transport ne doit pas contenir de règles métier.
- Le moteur ne doit pas dépendre de WebSocket ou d'`asyncio`.
- Toutes les actions doivent être validées par le moteur.
- Les commandes doivent être appliquées selon une politique de synchronisation définie, idéalement au début d'un tick pour le chemin réseau.
- Les données partagées entre threads doivent être protégées ; les snapshots transmis au réseau doivent être indépendants de l'état mutable.
- `tick` et `seq` doivent rester distincts.
- Les jetons et données privées ne doivent jamais être inclus dans les états publics.
- Les salons ne doivent pas être confondus avec les parties.
- Le serveur doit rester autoritaire, y compris lorsque l'hôte est également joueur.

L'objectif est de compléter progressivement la couche réseau autour des composants existants, sans déplacer les règles du jeu dans le transport et sans réécrire le moteur.

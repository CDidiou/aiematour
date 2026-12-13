# Architecture du serveur

- **Statut :** Référence (état d'implémentation du §15 à tenir à jour)
- **Domaine :** Serveur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `protocol/decisions.md`, `server/game_manager.md`, `server/lobby_manager.md`, `server/simulation_loop.md`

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
│   └── protocole.py
└── server/
    ├── ai.py
    ├── cli.py
    ├── deserializer.py
    ├── game_loop.py
    ├── game_manager.py
    ├── gestionnaire_connexions.py
    ├── serializer.py
    └── moteur/
        ├── parametres.py
        └── regles.py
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
       commun/messages.py + protocole.py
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
 server/moteur/regles.py        |
        |                       |
        +-----------------------+
                    |
          [Gestion des connexions]
       server/gestionnaire_connexions.py
                    |
          enveloppe serveur avec seq
                    |
           transport à intégrer
             (WebSocket prévu)
                    |
                  CLIENT
```

Ce schéma décrit les briques disponibles et leurs rôles logiques. Il ne signifie pas que tous les liens sont déjà assemblés dans une application serveur exécutable.

### 3.2. Responsabilités

| Module | Responsabilité |
|---|---|
| `server/moteur/regles.py` | Simulation, règles métier, validation des placements, combats et état terminal. |
| `server/ai.py` | Production d'intentions de placement pour un camp IA. |
| `server/game_manager.py` | Registre des sessions, contrôle d'accès, actions, pause, ticks, snapshots et purge des parties inactives. |
| `server/game_loop.py` | Boucle périodique qui fait avancer les parties éligibles. |
| `server/gestionnaire_connexions.py` | Cycle de vie des connexions abstraites et attribution de `seq` par connexion. |
| `server/deserializer.py` | Décodage/validation des messages entrants et conversion de l'action de pose en commande moteur. |
| `server/serializer.py` | Construction d'un état public et d'enveloppes `snapshot` V1.0 (une resynchronisation est servie par un `snapshot`). |
| `commun/messages.py` | Modèles et validation des enveloppes et payloads du protocole. |
| `commun/protocole.py` | Encodage et décodage JSON, validation des enveloppes et limites de taille. |
| `server/cli.py` | Point d'entrée en ligne de commande ; démarrage serveur à compléter. |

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

Le code actuel prévoit un jeton propriétaire de session. Il ne constitue pas encore le système complet de jetons par joueur/camp décrit dans l'architecture cible de reconnexion multijoueur.

### 4.4. Création et redémarrage

`creer()` sélectionne un profil dans `NIVEAUX` (ou `REGLES_NORMAL` par défaut), construit un moteur `Partie`, crée une session et l'enregistre.

Une graine facultative peut être fournie pour rendre les décisions aléatoires reproductibles. Sans graine explicite, le moteur crée sa propre graine.

`recommencer()` conserve le même identifiant de partie et le même jeton propriétaire, mais remplace le moteur par une nouvelle instance. Le compteur `tick`, la file d'actions et l'historique d'idempotence sont réinitialisés.

### 4.5. Modèle de partie actuellement géré

Le code de `GestionnaireParties` représente principalement une session solo : un propriétaire associé à `Camp.A`, avec le moteur créé selon sa configuration par défaut, qui inclut l'IA sur `Camp.B`.

La gestion d'un duel à deux joueurs, de deux jetons de joueur et de l'attribution dynamique des camps n'est pas implémentée dans ce gestionnaire actuel.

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
La configuration du futur serveur est distincte : le point d’entrée
`server/cli.py` utilise par défaut le chemin `config/config_server.yaml`,
modifiable avec `--config`. **Le chargement de ce fichier et la lecture d’une
option `triche_autorisee` ne sont pas encore implémentés** ; cette autorisation
serveur reste à réaliser avant l’exposition du mode triche sur le réseau.
Le client distant ne doit jamais pouvoir s’accorder lui-même ce droit.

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

`server/gestionnaire_connexions.py` fournit un registre en mémoire de connexions abstraites.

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

Ces états fournissent les primitives du cycle de vie, mais le handler réseau qui reçoit les messages et orchestre le handshake reste à écrire.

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

1. décode le JSON au moyen de `commun.protocole.decoder_message()` ;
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

Les fonctions `snapshot_vers_json()`, `session_vers_json()` et `partie_vers_json()` encodent les données validées en JSON via `commun.protocole.encoder_message()`.

`serialiser_partie()` et `session_vers_json()` sont conservées comme alias d'API historiques, mais produisent désormais un snapshot V1.0.

### 11.4. Pas de secrets dans les snapshots

Le sérialiseur construit un état public à partir du moteur. Il n'inclut ni `owner_token`, ni les données internes d'accès à la session. Le snapshot est une vue de jeu, pas une sérialisation complète de l'objet `SessionPartie`.

## 12. Cycle d'un échange réseau cible

Le parcours visé, lorsque le transport sera intégré, est le suivant :

1. Le transport accepte une nouvelle connexion.
2. `GestionnaireConnexions.creer()` crée une connexion en état `EN_ATTENTE`.
3. Le message initial du client est décodé et validé par le protocole commun.
4. Après un bonjour valide, la connexion passe à `PROTOCOLE_ACCEPTE` et le serveur émet son message de bienvenue.
5. Le client s'identifie ; la connexion passe à `IDENTIFIEE`.
6. Le handler autorise les commandes selon l'état de connexion et les droits sur la partie.
7. Une commande de pose est désérialisée en `ActionPoser`.
8. Le gestionnaire de parties programme ou applique l'action.
9. La boucle fait progresser la partie à 20 Hz.
10. Un snapshot est construit pour le destinataire, avec son `tick` de partie et un `seq` attribué par sa connexion.
11. Le transport envoie l'enveloppe au client.

Ce déroulement est une description d'intégration cible fondée sur les briques existantes et les documents de protocole. Le handler WebSocket qui exécute ces étapes n'est pas présent dans le code fourni.

## 13. Point d'entrée et démarrage

`server/cli.py` définit :

- `lire_arguments()` : lecture de l'argument `--config`, dont la valeur par défaut est `config/config_server.yaml` ;
- `servir(config_path)` : coroutine destinée à démarrer le serveur ;
- `main()` : configuration des logs et lancement de `servir()` avec `asyncio.run()`.

À ce stade, `servir()` lève `NotImplementedError("Serveur réseau : pas encore implémenté (étape 3 de docs/development/roadmap.md).")`.

Le commentaire de `main()` décrit l'intention de créer le `GestionnaireParties`, de lancer la `BoucleServeur` et de démarrer le serveur WebSocket. Cette orchestration reste à implémenter.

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

Un `GestionnaireSalons` est prévu dans l'architecture cible, avec des opérations telles que création, liste, entrée, sortie, prêt et démarrage. Aucun module `gestionnaire_salons.py` n'apparaît dans le code source fourni.

### 14.4. Transport WebSocket

Le transport WebSocket est le premier élément réseau à implémenter. Il apporte une communication bidirectionnelle, une connexion persistante, des messages JSON simples à transporter et une gestion des déconnexions relativement simple. Il convient à un serveur Python hébergé par un joueur sur son PC (cas de la V1) comme à un serveur dédié.

La couche `transport` ne connaît pas les règles du jeu. Elle :

- accepte les connexions ;
- reçoit les trames et décode les messages ;
- transmet les messages validés au gestionnaire de connexions ;
- envoie les réponses.

WebSocket maintient une connexion persistante mais ne garantit pas que le client soit toujours connecté : coupures réseau et reconnexions sont gérées explicitement (règles : `protocol/decisions.md`).

Dès le départ :

- limiter le nombre de connexions simultanées ;
- limiter la taille et la fréquence des messages ;
- valider les actions côté serveur ;
- utiliser `wss://` ou un réseau de confiance dès que le serveur est accessible hors du réseau local.

### 14.5. Modules cibles

```text
src/aiematour/server/
    transport_websocket.py
    gestionnaire_connexions.py
    gestionnaire_salons.py
    game_manager.py
```

| Module | Responsabilité |
|---|---|
| `transport_websocket.py` | WebSocket, réception et émission (à créer) |
| `gestionnaire_connexions.py` | Handshake, joueurs, jetons, présence (présent, incomplet) |
| `gestionnaire_salons.py` | Salons, participants, disponibilité (à créer, voir `server/lobby_manager.md`) |
| `game_manager.py` | Parties, actions, ticks, snapshots (présent) |

Les modèles et le codec restent dans `commun` (`commun/messages.py`, `commun/protocole.py`). Le sérialiseur distinct `server/serializer.py` construit les snapshots publics. Le gestionnaire de connexions orchestre les interactions entre les autres modules. Le moteur de jeu reste indépendant du transport.

## 15. État d'implémentation

| Fonctionnalité | État dans les sources examinées |
|---|---|
| Moteur de jeu indépendant | Présent dans `server/moteur/`. |
| IA produisant des intentions | Présente dans `server/ai.py`. |
| Gestionnaire de sessions de parties | Présent, principalement orienté partie solo avec propriétaire. |
| Actions immédiates et file d'actions au prochain tick | Présentes dans `game_manager.py`. |
| Idempotence des actions par `client_action_id` | Présente avec historique borné et suivi des actions en attente. |
| Boucle à pas fixe de 20 Hz | Présente dans `game_loop.py`. |
| Pause et expiration des parties inactives | Présentes dans `game_manager.py`. |
| Registre de connexions et états de connexion | Présent dans `gestionnaire_connexions.py`. |
| Compteur `seq` par connexion | Présent. |
| Validation des messages client V1.0 | Présente dans `deserializer.py` et les modules communs. |
| Adaptation de l'action de pose | Présente ; les autres actions de jeu ne sont pas adaptées par ce module. |
| Snapshots et resynchronisation V1.0 | Sérialisation présente dans `server/serializer.py` ; diffusion réseau non intégrée. |
| Serveur WebSocket concret | Non présent dans les fichiers fournis. |
| Handler réseau / orchestration du handshake | Non présent dans les fichiers fournis. |
| Démarrage effectif via CLI | Non opérationnel : `servir()` lève `NotImplementedError`. |
| Gestionnaire de salons | Prévu dans la conception, non présent dans les sources examinées. |
| Duel réseau à deux joueurs | Non implémenté dans le gestionnaire actuel. |
| Reconnexion complète d'un joueur | Primitives de connexion et session présentes, parcours complet non implémenté. |
| Serveur de comptes | Hors du périmètre du code serveur fourni. |

## 16. Étapes de réalisation restantes

Les documents de conception proposent une progression incrémentale (planning et tags : `development/roadmap.md`, étape 3). Au regard des sources examinées, les étapes structurantes sont :

1. **Transport WebSocket minimal** : accepter une connexion et répondre à un échange simple de test.
2. **Handshake** : valider la version du protocole, imposer l'ordre des messages et gérer les états de connexion.
3. **Association joueur/partie** : relier une identité de joueur à une partie, un camp et un jeton d'accès approprié.
4. **Salons** : créer, lister, rejoindre, quitter et démarrer un salon.
5. **Orchestration des commandes** : connecter le handler réseau au désérialiseur, au gestionnaire et à la file d'actions.
6. **Diffusion des snapshots** : relier le callback de tick à la boucle `asyncio` sans partager d'état mutable non protégé.
7. **Duel autoritaire** : attribuer un camp à chaque joueur et valider les actions des deux côtés.
8. **Déconnexion et reconnexion** : gérer présence par joueur, délai de reprise, expiration et resynchronisation.
9. **Tests d'intégration réseau** : vérifier les échanges réels entre deux clients et le comportement lors des pertes de connexion.

La priorité de la première version est le duel fonctionnel sur réseau local. Le serveur de comptes, les statistiques officielles et les fonctions en ligne avancées peuvent être ajoutés ensuite.

## 17. Tests associés

L'archive de tests fournie contient des tests couvrant plusieurs composants du serveur :

| Domaine | Fichiers |
|---|---|
| Décisions de l'IA et règles associées | `test_ai.py`, `test_regles_ai.py`, `test_reference_ia.py` |
| Désérialisation des actions | `test_deserializer.py` |
| États de partie | `test_etats_partie.py` |
| Boucle de simulation | `test_game_loop.py`, `test_pas_fixe.py` |
| Gestionnaire de parties | `test_game_manager.py` |
| Connexions et séquences | `test_gestionnaire_connexions.py` |
| Graine et reproductibilité | `test_graine.py` |
| Identifiants d'entités | `test_ids_entites.py` |
| Sérialisation | `test_serializer.py` |

Ces tests vérifient les briques unitaires et certaines interactions internes. L'archive ne fournit pas de preuve de tests bout en bout avec un vrai transport WebSocket et deux clients connectés. Ce manque est cohérent avec l'absence actuelle de transport et de handler réseau dans les sources.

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

# Protocole : implémentation Python

- **Version du protocole :** VP1.0.
- **Statut :** référence technique du code ; distinguer modèles présents, transport intégré et client de jeu.
- **Rôle :** décrire la réalisation Python du contrat défini dans [specification.md](specification.md).
- **Limite du codec JSON :** 4 096 octets.
- **Sources examinées :** `src/aiematour/commun/` et `src/aiematour/server/`, dans l'archive projet fournie.
- **Documents associés :** [specification.md](specification.md), `docs/development/decisions.md`, `docs/development/status.md`.

Ce document décrit les mécanismes Python et les limites observées dans les sources. Il ne redéfinit ni l'enveloppe, ni les noms de messages, ni leur sémantique. Ces éléments sont définis dans `specification.md`.

Trois niveaux doivent rester distincts :
- **Contrat** : ce que les modèles VP1.0 autorisent.
- **Code présent** : ce que les modules réalisent.
- **Intégration et validation** : les parcours couverts par les tests et ceux qui restent à vérifier.

La présence d'un modèle ne prouve pas à elle seule qu'un parcours complet est couvert par un test d'intégration.

## 1. Architecture des modules

| Couche | Module | Responsabilité |
|---|---|---|
| Modèles | `commun/messages.py` | Enveloppes strictes, payloads, registres client/serveur et validation par direction |
| Codec JSON | `commun/protocol.py` | Encodage/décodage, taille, syntaxe JSON et validation complète |
| Adaptateur entrant | `server/deserializer.py` | Validation des messages client, conversion de l'action de pose en commande moteur et erreurs applicatives |
| Connexions | `server/connection_manager.py` | État des connexions, registre en mémoire et compteur `seq` sortant |
| Sérialisation | `server/serializer.py` | Construction de l'état public et des snapshots |
| Parties | `server/game_manager.py` | Sessions, commandes, déduplication, résultats et snapshots |
| Salons | `server/lobby_manager.py` | Participants, capacité, disponibilité et transitions des salons |
| Simulation | `server/game_loop.py`, `server/moteur/` | Boucle de simulation et règles métier |
| Transport | `server/websocket_server.py` | Serveur WebSocket asyncio, handshake, identification, salons, parties, reprise et diffusion |
| Démarrage | `server/cli.py` | Chargement de configuration et lancement du serveur |

Le moteur ne dépend pas de WebSocket. Les adaptateurs convertissent les messages en commandes internes et les états de simulation en structures publiques.

## 2. Modèles et registres de messages

`commun/messages.py` définit `VERSION_PROTOCOLE = "1.0"` et les registres :
- `MESSAGES_CLIENT` : types acceptés dans le sens client vers serveur ;
- `MESSAGES_SERVEUR` : types autorisés dans le sens serveur vers client ;
- `MESSAGES` : registre combiné.

Tous les modèles héritent de `ModeleStrict`, configuré avec `extra="forbid"` et `str_strip_whitespace=True`. Les enveloppes spécialisées sont :
- `EnveloppeClient` : interdit `seq`, y compris si le champ vaut `null` ;
- `EnveloppeServeur` : exige un `seq` strictement positif.

### 2.1. Champs et alias communs

| Type | Contrainte |
|---|---|
| `Identifiant` | Chaîne non vide, 64 caractères maximum |
| `Pseudo` | Chaîne non vide, 32 caractères maximum |
| `NomPersonnage` | Chaîne non vide, 32 caractères maximum |
| `TexteCourt` | Chaîne non vide, 128 caractères maximum |
| `NombreFini` | Entier strict ou flottant strict fini |
| `Tick` | Entier strict supérieur ou égal à zéro |
| `Seq` | Entier strict supérieur ou égal à un |

Les booléens ne sont pas acceptés comme entiers ou flottants. Les champs optionnels peuvent être omis ; `null` n'est accepté que si le modèle déclare explicitement `None`. Les payloads vides utilisent `Vide`.

### 2.2. Modèles client

| Type | Modèle | Données principales |
|---|---|---|
| `hello` | `Hello` | `version_client` |
| `connexion` | `Connexion` | `pseudo`, `jeton_reprise` facultatif |
| `lister_salons` | `ListerSalons` | `Vide` |
| `creer_salon` | `CreerSalon` | `mode`, `difficulte` facultative, `capacite_max` (défaut 2, bornes du modèle 1–16) |
| `rejoindre_salon` | `RejoindreSalon` | `salon_id` |
| `quitter_salon` | `QuitterSalon` | `Vide` |
| `pret` | `Pret` | `Vide` |
| `action` | `Action` | `partie_id`, payload discriminé par `action_type` |
| `resync_request` | `ResyncRequest` | `partie_id`, tick et seq reçus facultatifs |
| `ping` | `Ping` | `horodatage_client` |
| `abandonner` | `Abandonner` | `partie_id`, `Vide` |

Le seul modèle d'action déclaré est `ActionPoserPersonnage`, avec `action_id`, `action_type="poser_personnage"`, `personnage`, `x` et `y`. `ActionPayload` utilise un discriminateur Pydantic sur `action_type`.

**Écart à suivre :** la décision produit prévoit que la demande de mode triche soit exprimée à la création du salon et figée pour la partie. Le modèle `CreerSalonPayload` présent dans les sources examinées ne contient pas encore de champ `cheat_mode`. Le modèle doit être aligné sur la décision avant de considérer ce paramètre comme un champ contractuel implémenté.

### 2.3. Modèles serveur

| Type | Modèle | Données principales |
|---|---|---|
| `welcome` | `Welcome` | `version_serveur`, `version_acceptee`, `triche_autorisee` |
| `refus` | `Refus` | `code`, `message`, `type_demande` facultatif |
| `error` | `Error` | `code`, `message`, `champ`, `type_demande` facultatifs |
| `connecte` | `Connecte` | `profil` (`pseudo`, `joueur_id`), `jeton_reprise` |
| `salons` | `Salons` | Liste de `SalonPublic` |
| `salon` | `Salon` | Un `SalonPublic` |
| `debut_partie` | `DebutPartie` | `partie_id`, salon, camp, catalogue, portée de tour, graine, difficulté |
| `action_result` | `ActionResult` | `partie_id`, `action_id`, statut, tick appliqué, motif |
| `snapshot` | `Snapshot` | `partie_id`, `tick`, `EtatPublic` |
| `game_event` | `GameEvent` | `partie_id`, `tick`, type et données d'événement |
| `partie_finished` | `PartieFinished` | `partie_id`, `tick`, vainqueur, égalité, statistiques, raison |
| `pong` | `Pong` | Même payload que `ping` |

### 2.4. Structures publiques

`SalonPublic` contient `salon_id`, `mode`, `statut`, `participants`, `capacite_max` et `difficulte`. Un participant contient `pseudo`, `pret` et un `camp` facultatif.

`EtatPublic`, directement utilisé comme payload de `Snapshot`, contient :
- `etat`, `mon_camp`, `energie`, `energie_max` ;
- listes `tours`, `soldats` et `tirs` ;
- `difficulte` et `raison_fin` facultatives.

Les structures de `game_event.data` et `partie_finished.statistiques` sont encore des `dict[str, Any]`. `mode`, `difficulte` et `reason` sont également moins contraints que la cible de typage décrite dans les décisions. Ce sont des limites des modèles actuels, pas des champs à documenter comme déjà strictement typés.

## 3. Validation et codec JSON

`commun/protocol.py` définit :
- `VERSION_PROTOCOLE = "1.0"` ;
- `TAILLE_MAX_MESSAGE = 4096` ;
- `decoder_json(texte)` ;
- `decoder_message(texte, direction=...)` ;
- `encoder_message(donnees, direction=...)`.

La direction (`"client"` ou `"serveur"`) est obligatoire pour l'encodage et la validation complète.

### 3.1. `decoder_json`

Cette fonction effectue le premier niveau de contrôle :
- mesure de la taille en octets UTF-8 ;
- validation de la syntaxe JSON ;
- refus de `NaN`, `Infinity` et `-Infinity` ;
- exigence d'une racine objet.

Elle ne valide pas à elle seule le schéma du message.

### 3.2. `decoder_message`

Cette fonction appelle `decoder_json`, puis `valider_message(..., direction=...)`. Elle refuse les types inconnus et les types déclarés dans le sens opposé.

### 3.3. `encoder_message`

Cette fonction valide le dictionnaire selon le registre de la direction, produit un JSON compact avec `ensure_ascii=False` et `allow_nan=False`, puis vérifie la taille UTF-8 maximale de 4 096 octets.

Les erreurs de codec sont représentées par `ErreurProtocole`. L'ancien mode de compatibilité avec les messages historiques sans enveloppe VP1.0 a été supprimé.

## 4. Désérialisation des messages entrants

`server/deserializer.py` expose notamment :
- `message_depuis_dict()` et `message_depuis_json()` ;
- `action_depuis_dict()` et `action_depuis_json()` ;
- `ActionPoser` et `MessageInvalide`.

`message_depuis_dict()` exige un dictionnaire, vérifie le champ `type`, puis appelle la validation du registre client. Les erreurs Pydantic sont converties en erreurs applicatives avec un code et, si possible, un champ concerné.

`action_depuis_dict()` et `action_depuis_json()` acceptent une enveloppe client de type `Action`, puis convertissent le seul type d'action pris en charge (`poser_personnage`) en `ActionPoser`, avec le personnage, les coordonnées, le `client_action_id` et le `partie_id`.

Les messages de connexion, salon, synchronisation ou contrôle ne sont pas des commandes moteur et ne sont pas convertis en `ActionPoser`.

### 4.1. Codes de validation

Les codes applicatifs du désérialiseur comprennent :

| Code | Signification |
|---|---|
| `message_invalide` | Entrée ou racine inexploitable |
| `message_trop_gros` | Limite de 4 096 octets dépassée |
| `json_invalide` | Syntaxe JSON invalide |
| `type_inconnu` | Type inconnu ou interdit dans le sens client |
| `champ_manquant` | Champ obligatoire absent |
| `champ_inconnu` | Champ supplémentaire interdit |
| `champ_invalide` | Type ou contrainte non respecté |
| `version_incompatible` | Version non acceptée |
| `action_non_supportee` | Type d'action non convertissable en commande moteur |

Cette liste décrit les erreurs de l'adaptateur entrant ; elle n'est pas à elle seule le catalogue exhaustif des refus et erreurs du serveur.

## 5. Sérialisation des états serveur

`server/serializer.py` construit l'état public à partir de la partie et du camp destinataire. Il expose notamment :
- `snapshot_vers_dict()` ;
- `serialiser_snapshot()` ;
- `serialiser_partie()` (alias historique) ;
- `snapshot_vers_json()` ;
- `session_vers_json()` ;
- `partie_vers_json()`.

Le sérialiseur extrait les informations nécessaires à l'affichage : résultat de partie vu par le camp destinataire, camp, énergie, tours, soldats, tirs et informations facultatives de difficulté ou de fin. Il valide la structure finale avec `EtatPublic` et n'expose pas les objets Python internes ni les jetons.

`Snapshot` porte directement `EtatPublic` dans `payload`. Il n'existe pas de sous-champ supplémentaire `etat` contenant l'état complet.

### 5.1. Attribution de `seq`

Le sérialiseur ne possède pas le compteur. `snapshot_vers_dict()` reçoit un `seq` obligatoire ; celui-ci doit provenir de la connexion destinataire. `Connexion.prochain_seq()` et `preparer_enveloppe_serveur()` sont les mécanismes d'attribution.

Chaque destinataire reçoit son propre compteur. Deux joueurs peuvent recevoir le même snapshot logique avec des numéros `seq` différents.

## 6. Connexions et transport WebSocket

### 6.1. Gestionnaire de connexions

`server/connection_manager.py` définit :
- `EtatConnexion` (`EN_ATTENTE`, `PROTOCOLE_ACCEPTE`, `IDENTIFIEE`, `FERMEE`) ;
- `Connexion` ;
- `GestionnaireConnexions` ;
- `preparer_enveloppe_serveur()`.

`Connexion.prochain_seq()` incrémente un compteur protégé par verrou. Le premier appel renvoie 1 ; une nouvelle connexion repart d'un compteur neuf. Le gestionnaire maintient un registre en mémoire. Il ne représente pas à lui seul les joueurs persistants ni leur cycle de reprise.

### 6.2. Serveur WebSocket

`server/websocket_server.py` contient `ServeurWebSocket` et le canal d'émission par connexion (`CanalClient`). Le serveur utilise `asyncio` et `websockets`.

Le code du serveur prend en charge les responsabilités suivantes :
- ouverture et fermeture du serveur WebSocket ;
- handshake `hello` / `welcome` ;
- identification `connexion` / `connecte` ;
- création et gestion des joueurs et jetons de reprise ;
- remplacement d'une connexion lors d'une reprise ;
- création, consultation et transitions des salons ;
- lancement et association des parties ;
- réception et validation des commandes ;
- demande de resynchronisation et envoi de snapshots ;
- diffusion des résultats d'actions et de la fin de partie ;
- gestion des déconnexions et de la fenêtre de reprise.

`CanalClient` sérialise les écritures vers une socket au moyen d'une file unique afin de préserver l'ordre effectif des messages et l'ordre des `seq`. Les envois asynchrones vers un autre participant ne doivent pas bloquer l'appelant.

La présence de ces responsabilités dans le module ne signifie pas que le client graphique multijoueur est terminé : l'intégration de `PartieReseau` au parcours graphique est suivie séparément dans la roadmap.

### 6.3. Démarrage du serveur

`server/cli.py` expose :
- `lire_arguments()` pour `--config`, `--host` et `--port` ;
- `_config_effective()` pour charger la configuration et appliquer les surcharges ;
- `servir()` qui construit `ServeurWebSocket` puis attend `demarrer()` ;
- `main()` qui lance la coroutine avec `asyncio.run()`.

Le point d'entrée serveur n'est donc pas un simple stub `NotImplementedError` dans les sources examinées. La disponibilité du serveur dépend de la configuration et des dépendances d'exécution.

## 7. Séparation simulation et réseau

Le moteur et les objets de partie n'effectuent aucune opération WebSocket. La simulation avance dans la boucle serveur à son pas fixe. Le gestionnaire de parties expose les états et résultats ; la couche réseau les transforme en messages publics, attribue un `seq` propre à chaque destinataire et effectue les écritures WebSocket.

Le transfert entre le thread de simulation et la boucle `asyncio` est un sujet technique distinct. Les règles à préserver sont :
- ne pas effectuer d'écriture WebSocket depuis le thread de simulation ;
- transmettre un état indépendant et stable, plutôt que partager des objets mutables du moteur ;
- effectuer les opérations socket dans la boucle réseau ;
- ne pas laisser un client lent bloquer la simulation ou les autres clients.

Les détails pédagogiques des mécanismes de threads, files et `loop.call_soon_threadsafe` doivent rester dans le document d'exploration technologique déplacé hors de `docs/protocol/`.

## 8. État de l'implémentation et écarts connus

Le tableau distingue la présence du code, l'intégration et les travaux de complétion. Il ne remplace pas le suivi détaillé de `docs/development/status.md`.

| Élément | État constaté dans les sources |
|---|---|
| Enveloppes, modèles client/serveur et registres VP1.0 | Présents |
| Validation stricte Pydantic et validation par direction | Présentes |
| Codec JSON, limite 4 096 octets, rejet des constantes non finies | Présents |
| Désérialisation des messages client et conversion de `poser_personnage` | Présentes |
| Construction et validation des snapshots | Présentes |
| Compteur `seq` par connexion | Présent |
| Gestionnaire de parties et boucle de simulation | Présents |
| Gestionnaire de salons | Présent |
| Transport WebSocket, handshake, salons, identification et reprise | Présents dans `server/websocket_server.py` |
| Point d'entrée `aiematour-serveur` | Présent ; `servir()` démarre `ServeurWebSocket` |
| Client graphique multijoueur complet | Non intégré à ce stade dans le périmètre documenté |

### 8.1. Écarts entre décisions et modèles

1. La décision prévoit un choix de mode triche à la création du salon ; `CreerSalonPayload` ne contient pas encore `cheat_mode`.
2. `WelcomePayload` expose `triche_autorisee`, mais les capacités annoncées et les droits effectifs doivent rester cohérents avec la configuration serveur.
3. `mode` et `difficulte` sont des chaînes contraintes en longueur, pas des énumérations fermées.
4. `GameEventPayload.data` et `PartieFinishedPayload.statistiques` sont des dictionnaires génériques (`dict[str, Any]`).
5. `ActionResultPayload.reason` est un `TexteCourt` facultatif, pas encore un type énuméré de codes stables.
6. `CreerSalonPayload.capacite_max` accepte structurellement 1 à 16, alors que la politique VP1/V2 limite un salon à deux joueurs ; le serveur doit faire respecter la politique.
7. La politique de découverte publique des salons doit rester conforme aux décisions V2, même si les modèles `lister_salons` et `salons` existent.

### 8.2. Couverture des tests

Les sources fournies contiennent notamment les suites suivantes :
- `tests/commun/test_messages.py` ;
- `tests/commun/test_protocol.py` ;
- `tests/server/games/test_deserializer.py` ;
- `tests/server/games/test_serializer.py` ;
- `tests/server/network/test_connection_manager.py` ;
- `tests/server/network/test_websocket_server.py` ;
- `tests/server/test_cli.py` ;
- tests de gestionnaire de parties et de salons ;
- `tests/server/network/test_acceptance_lan.py` pour les critères d'acceptation réseau décrits dans `development/decisions.md`.

La présence de ces fichiers ne garantit pas à elle seule que tous les critères soient couverts ou que tous les tests passent dans l'environnement courant. Les résultats d'exécution doivent être consignés dans `development/status.md`.

## 9. Travaux de complétion

Les travaux suivants sont des écarts de réalisation ou de validation, pas des redéfinitions du contrat :

1. Ajouter le champ de demande `cheat_mode` au modèle de création de salon et couvrir ses règles de refus et de figement.
2. Remplacer progressivement les dictionnaires génériques d'événements et de statistiques par des modèles typés, une fois les structures stabilisées.
3. Définir les ensembles fermés de `mode`, `difficulte` et `reason`, puis mettre à jour modèles, exemples et tests ensemble.
4. Aligner la validation structurelle de capacité avec la politique de deux joueurs, ou documenter clairement la distinction entre plage de modèle et capacité autorisée par le serveur.
5. Vérifier les règles de découverte des salons et les parcours exposés par le serveur au regard du périmètre V2.
6. Intégrer le client réseau au contrat `PartieClient` et couvrir le parcours graphique à deux clients.
7. Compléter la détection des trous de `seq` dans le véritable client réseau et la resynchronisation associée.
8. Maintenir les tests de contrat indépendants du moteur et les tests d'acceptation LAN.

## 10. Références du code

| Élément | Source |
|---|---|
| Enveloppes, payloads, registres | `src/aiematour/commun/messages.py` |
| Codec JSON | `src/aiematour/commun/protocol.py` |
| Gestion des connexions et séquences | `src/aiematour/server/connection_manager.py` |
| Validation entrante et conversion des actions | `src/aiematour/server/deserializer.py` |
| Sérialisation des snapshots | `src/aiematour/server/serializer.py` |
| Gestion des parties | `src/aiematour/server/game_manager.py` |
| Gestion des salons | `src/aiematour/server/lobby_manager.py` |
| Boucle de simulation | `src/aiematour/server/game_loop.py` |
| Transport WebSocket | `src/aiematour/server/websocket_server.py` |
| Démarrage du serveur | `src/aiematour/server/cli.py` |
| Décisions normatives | `docs/development/decisions.md` |
| État de réalisation et validation | `docs/development/status.md` |

En cas de divergence, consigner l'écart, arbitrer le contrat dans le document de décisions si nécessaire, puis mettre à jour la spécification, le code et les tests de manière coordonnée.

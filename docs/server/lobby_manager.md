# Gestionnaire de salons

- **Statut :** Première implémentation disponible dans `src/aiematour/server/lobby_manager.py` ; démarrage de partie encore à réaliser
- **Domaine :** Serveur
- **Dernière vérification :** 2026-12-13
- **Documents associés :** `development/decisions.md`, `protocol/specification.md` §6, `server/game_manager.md`

## 1. Rôle et périmètre

Le `GestionnaireSalons` (`src/aiematour/server/lobby_manager.py`) est le composant de l'architecture du serveur de parties de **La Bataille des Tours**. Il organise les joueurs avant le démarrage d'une partie et suit le cycle de vie du salon.

Sa responsabilité est distincte de celle de `GestionnaireParties` :

- le **salon** rassemble les joueurs, organise leur présence, leur disponibilité et le lancement ;
- la **partie** contient l'état du jeu et sa simulation.

Un salon n'est donc pas une partie. Il peut exister avant qu'une partie soit créée et conserve son propre statut après le lancement.

**État après l’étape 3 (tranche initiale) :** `GestionnaireSalons` existe. Il prend en charge création, liste, entrée, sortie, prêt, capacité de deux joueurs, salon unique par joueur, transfert du propriétaire et fermeture du salon vide. Le lancement effectif d’une partie et les transitions réseau associées restent à implémenter. Voir `docs/server/lan_server.md`.

## 2. Position dans l'architecture serveur

Le gestionnaire de salons se situe entre la gestion des connexions/joueurs et la gestion des parties.

```text
                    Clients
                       |
                Transport WebSocket
                       |
                Protocole / Handshake
                       |
             Gestionnaire de connexions
               Joueurs · Jetons · Présence
                       |
                       v
               Gestionnaire de salons
             Création · Rejoindre · Prêt
                       |
                 démarrage validé
                       |
                       v
               Gestionnaire de parties
             Sessions · Actions · Snapshots
                       |
                       v
                  Moteur de jeu
               Règles · Terrain · IA
```

Le gestionnaire de salons ne doit pas devenir une classe serveur qui traite elle-même les trames WebSocket, exécute les règles du jeu ou fait avancer la simulation.

Il reçoit des opérations métier provenant de la couche réseau et coopère avec les gestionnaires de connexions et de parties.

## 3. Responsabilités

Les responsabilités envisagées sont :

- créer un salon ;
- lister les salons accessibles ;
- permettre à un joueur de rejoindre un salon ;
- permettre à un joueur de quitter un salon ;
- enregistrer l'état « prêt » d'un joueur ;
- déterminer si les conditions de démarrage sont réunies ;
- demander la création d'une partie au `GestionnaireParties` ;
- associer le salon à la `partie_id` créée ;
- faire évoluer le statut du salon jusqu'à sa fermeture ou sa fin.

Les opérations identifiées dans `development/decisions.md` sont :

```python
creer_salon(...)
lister_salons(...)
rejoindre_salon(...)
quitter_salon(...)
pret(...)
demarrer_partie(...)
```

Les signatures détaillées, les types de retour et les exceptions restent à définir lors de l'implémentation.

## 4. Modèle métier proposé

Le document `docs/development/decisions.md` propose le modèle conceptuel suivant :

```python
@dataclass
class Salon:
    salon_id: str
    mode: ModePartie
    joueurs: dict[Camp, JoueurConnecte | None]
    partie_id: str | None
    statut: StatutSalon
```

Ce modèle est une proposition d'architecture, pas une classe présente dans le code source actuel.

### 4.1. `salon_id`

Identifiant du salon. Il sert à le retrouver dans le registre du gestionnaire et à le référencer dans les messages du protocole.

Le format exact, la méthode de génération et les contraintes de validation restent à choisir. Il doit être distinct de `partie_id` : un salon et la partie qu'il lance sont deux objets différents.

### 4.2. `mode`

Le mode détermine le type de rencontre organisée par le salon.

Les deux modes documentés sont :

| Mode | Joueurs humains | Adversaire |
|---|---:|---|
| Solo | 1 | IA |
| Duel | 2 | Humain |

Le mode est une donnée du salon et doit être pris en compte lors de la vérification des conditions de démarrage et de la création de la partie.

Les valeurs exactes de l'énumération `ModePartie` ne sont pas encore définies dans le code fourni.

### 4.3. `joueurs`

Le modèle proposé associe les joueurs aux camps :

```python
joueurs: dict[Camp, JoueurConnecte | None]
```

Cette représentation permet de savoir quel joueur occupe chaque camp et de représenter une place encore libre avec `None`.

Elle suppose que les camps disponibles sont ceux du jeu (`Camp.A` et `Camp.B`). Les règles précises d'affectation selon le mode doivent être fixées :

- en solo, un joueur humain affronte l'IA ;
- en duel, deux joueurs humains sont associés aux deux camps.

La structure `JoueurConnecte` n'est pas définie dans le code fourni. Son identité, son pseudo, sa connexion active et les informations de reconnexion devront être déterminés avec le gestionnaire de connexions.

### 4.4. `partie_id`

`partie_id` vaut `None` tant qu'aucune partie n'a été créée pour le salon.

Lors du démarrage, le gestionnaire de salons demande au `GestionnaireParties` de créer la partie, puis conserve l'identifiant retourné.

Le salon ne doit pas recopier l'état du moteur. Il conserve uniquement la référence qui permet de retrouver la partie associée.

### 4.5. `statut`

Les statuts sont ceux du protocole (`SalonPublic.statut`, voir `development/decisions.md` §2) :

```text
attente → en_cours → ferme
```

| Statut | Signification |
|---|---|
| `attente` | Le salon accueille des joueurs ; chacun a son booléen `pret`. |
| `en_cours` | Une partie a été démarrée à partir du salon. |
| `ferme` | Le cycle de vie du salon est terminé. |

Il n'y a pas d'état intermédiaire `PRET` : le démarrage est une transition déclenchée lorsque les conditions de disponibilité des joueurs sont réunies. Les règles de transition restent à préciser : joueur qui quitte avant le lancement, connexion qui tombe, fin de partie.

## 5. Modes de jeu et conditions de démarrage

### 5.1. Mode solo

Le mode solo organise un joueur humain contre l'IA.

Dans l'architecture décrite, le serveur de parties peut exécuter l'IA dans le contexte de la partie. Le salon doit permettre d'identifier le joueur humain et le camp qui lui est associé, puis de demander la création d'une partie configurée avec l'IA comme adversaire.

Le scénario solo local peut également utiliser le même cœur de gestion sans ouvrir de port réseau : le client peut créer un `GestionnaireParties` en mémoire et appeler directement ses opérations.

Le document d'architecture ne précise pas si le mode solo doit obligatoirement passer par un objet `Salon` dans toutes les configurations. Ce point devra être tranché lors de l'intégration.

### 5.2. Mode duel

Le mode duel organise deux joueurs humains.

Le salon doit permettre :

- à un premier joueur de créer le salon ;
- à un second joueur de le rejoindre ;
- d'associer les deux joueurs à des camps ;
- à chaque joueur de signaler qu'il est prêt ;
- de démarrer la partie lorsque les conditions prévues sont satisfaites.

Le serveur reste autoritaire : les deux clients transmettent des intentions et le serveur valide les actions. Le client de l'hôte ne doit pas modifier directement l'état du moteur en contournant le serveur.

### 5.3. Capacité et règles de disponibilité

Les documents indiquent les nombres de joueurs attendus pour les modes solo et duel, mais ne définissent pas une politique générale de capacité.

Les règles suivantes restent donc à spécifier explicitement :

- nombre maximal de joueurs et de spectateurs ;
- possibilité ou non de rejoindre un salon déjà prêt ;
- comportement d'un salon complet ;
- caractère public, privé ou accessible par code ;
- conditions de visibilité dans la liste des salons ;
- règles de réattribution d'un camp après le départ d'un joueur.

Il ne faut pas déduire ces règles uniquement de la structure `dict[Camp, JoueurConnecte | None]`.

## 6. Cycle de vie d'un salon

Le cycle retenu est :

```text
attente
    |
    | conditions de démarrage réunies (joueurs présents et prêts)
    v
en_cours
    |
    | partie terminée / salon clôturé
    v
ferme
```

Cette représentation donne les états prévus, mais pas toutes les transitions exceptionnelles.

### 6.1. Création

`creer_salon()` doit créer un identifiant, définir le mode, initialiser les emplacements de joueurs et placer le salon dans son état initial.

Le créateur doit être associé à un emplacement de joueur et être reconnu comme participant du salon.

Le document `development/decisions.md` ne précise pas :

- si le créateur devient automatiquement prêt ;
- si le salon est public par défaut ;
- si un code d'accès est généré systématiquement ;
- si la création d'un salon solo est différente de celle d'un salon duel.

### 6.2. Liste des salons

`lister_salons()` doit fournir les salons que le client est autorisé à voir et à rejoindre.

La réponse réseau prévue dans le protocole comporte un message de liste des salons (`salons`) et un message de détail (`salon`). Les champs exacts de présentation et les règles de filtrage doivent être stabilisés dans le contrat de protocole.

La liste ne doit pas exposer les jetons privés des joueurs ou les secrets de reconnexion.

### 6.3. Rejoindre un salon

`rejoindre_salon()` associe un joueur à une place disponible si le salon accepte encore des participants.

Le gestionnaire doit vérifier au minimum :

- l'existence du salon ;
- l'état courant du salon ;
- la disponibilité d'une place compatible avec le mode ;
- le droit du joueur à rejoindre ce salon ;
- l'absence d'une association incompatible du même joueur.

Les règles détaillées d'accès (salon public, code d'accès, invitation) sont évoquées dans l'architecture générale, mais ne sont pas encore formalisées.

### 6.4. Quitter un salon

`quitter_salon()` retire le joueur de la composition du salon.

Le comportement dépend du statut :

- avant le lancement, le départ peut libérer une place et modifier l'état de préparation ;
- après le lancement, quitter le salon ne doit pas être confondu avec l'abandon de la partie.

Politique réalisée :

- en `attente`, le joueur est retiré et son état prêt disparaît ; si le salon se vide, il est fermé ;
- le serveur réseau refuse `quitter_salon` pour un salon `en_cours` (`partie_en_cours`) : le joueur doit utiliser `abandonner` ;
- à la fin de la partie, `terminer()` ferme le salon et libère ses joueurs.

### 6.5. Déclarer un joueur prêt

`pret()` enregistre la disponibilité d'un joueur pour le lancement.

Le protocole place `pret` sur chaque participant (`ParticipantSalon.pret`) : le booléen appartient exclusivement au participant (`development/decisions.md` §2). Il est stocké sur le participant (`Participant.pret`).

Règles réalisées :

- un joueur peut retirer son état prêt (`annuler_pret()`) tant que le salon est en `attente` ;
- tous les joueurs humains attendus doivent être prêts : un joueur en solo, deux en duel (`peut_demarrer()`) ;
- le départ d'un joueur retire son état prêt, et une déconnexion de joueur l'annule ;
- le créateur n'a aucun droit de lancement distinct.

### 6.6. Démarrer la partie

`demarrer_partie()` est le point de passage entre le salon et le gestionnaire de parties.

Le gestionnaire de salons ne crée pas la partie lui-même : `ServeurWebSocket` constate que `peut_demarrer()` est vrai, crée la partie dans `GestionnaireParties` (solo ou duel), puis appelle `demarrer(salon_id, partie_id)`, qui lie le salon à sa partie et le passe à `en_cours`. Les camps d'un duel sont attribués dans l'ordre des participants, en évitant le camp déjà pris. Le déroulement est :

1. retrouver le salon ;
2. vérifier que son statut autorise le démarrage ;
3. vérifier les joueurs et les conditions de préparation selon le mode ;
4. déterminer les camps ;
5. construire la configuration adaptée au mode ;
6. demander au `GestionnaireParties` de créer la partie ;
7. enregistrer le `partie_id` retourné dans le salon ;
8. faire passer le salon à `en_cours` ;
9. informer les joueurs du démarrage et des informations nécessaires à leur client.

Le serveur envoie un message `debut_partie` pour annoncer la partie issue d'un salon. Son payload devra notamment contenir le `salon_id` d'origine, le camp attribué au destinataire, le catalogue des personnages, la graine et la difficulté éventuelle (le terrain est partagé via `commun/terrain.py` et n'est pas transmis ; voir `protocol/specification.md` §6.5).

### 6.7. Terminer le salon

Le statut `ferme` représente la fin du cycle de vie du salon. Il ne remplace pas l'état de fin de la partie.

La partie conserve son propre état terminal et son résultat. Le salon peut ensuite être conservé un temps pour permettre aux joueurs de consulter le résultat, ou être supprimé selon une politique de durée de vie à définir.

## 7. Relations avec les autres composants

### 7.1. Gestionnaire de connexions

Le gestionnaire de connexions suit les connexions réseau, les joueurs identifiés et les jetons de reconnexion.

Le gestionnaire de salons s'appuie sur ces informations pour déterminer quels joueurs peuvent créer, rejoindre ou quitter un salon.

La présence doit être suivie par joueur ou par camp, et non uniquement à partir de l'activité globale d'une session de partie : un joueur peut être déconnecté alors que l'autre continue à jouer.

Le jeton de reconnexion doit être associé à un joueur et à une partie, permettre de retrouver son camp, ne jamais être envoyé dans un snapshot et être renouvelé ou invalidé selon la politique de reconnexion.

### 7.2. Gestionnaire de parties

Le gestionnaire de salons ne simule pas la partie.

Il demande au `GestionnaireParties` de créer une session lorsque le salon est prêt à démarrer, puis conserve le `partie_id` associé.

La gestion des actions, des ticks, des snapshots, de la fin de partie et de la reconnexion appartient à la gestion des parties.

### 7.3. Protocole réseau

Les messages clients déjà identifiés dans le protocole comprennent notamment :

- `lister_salons` ;
- `creer_salon` ;
- `rejoindre_salon` ;
- `quitter_salon` ;
- `pret`.

Les messages serveur associés comprennent notamment :

- `salons` ;
- `salon` ;
- `debut_partie`.

Le protocole réseau V1.0 cible une enveloppe commune et distingue les messages de contrôle des actions du moteur. Les commandes de salon ne doivent donc pas être converties en actions de jeu.

Le code actuel de `commun/messages.py` contient les modèles V1.0 de ces messages, mais la présence de ces modèles ne signifie pas que le gestionnaire de salons ou le traitement réseau correspondant existent.

## 8. Sécurité et validation

Le gestionnaire de salons se trouve à une frontière d'accès entre plusieurs joueurs. Les opérations doivent être autorisées et validées côté serveur.

Les principes à appliquer sont :

- un client ne peut agir que sur un salon auquel il a le droit d'accéder ;
- les identifiants de salon sont validés avant toute recherche ;
- les opérations doivent être cohérentes avec le statut courant ;
- un joueur ne doit pas occuper plusieurs places incompatibles ;
- un client ne peut pas déclarer prêt ou lancer une partie au nom d'un autre joueur ;
- les secrets de reconnexion ne doivent jamais être exposés dans les réponses de liste ou de détail ;
- les commandes de salon sont refusées avant la fin du handshake ;
- la taille et la fréquence des messages doivent être limitées au niveau transport/protocole.

La validation de la structure du message ne suffit pas : le serveur doit aussi vérifier le contexte de connexion, l'identité du joueur, son appartenance au salon et la cohérence de l'opération avec le cycle de vie.

Les règles exactes de propriété du salon et de contrôle du lancement restent à définir.

## 9. Concurrence et cohérence

Plusieurs joueurs peuvent rejoindre, quitter ou déclarer leur disponibilité presque simultanément. Les opérations qui modifient un même salon devront donc être atomiques du point de vue du gestionnaire.

L'implémentation devra définir une stratégie de synchronisation, par exemple un verrou par salon ou une section critique protégée dans le gestionnaire. Le choix technique n'est pas imposé par les documents disponibles.

Les invariants à préserver sont :

- un joueur n'occupe pas deux places dans le même salon ;
- une place ne contient pas deux joueurs ;
- un salon ne démarre qu'une fois ;
- un salon `en_cours` référence une seule partie ;
- une partie ne peut pas être lancée si les conditions du mode ne sont pas satisfaites ;
- le statut et la composition sont mis à jour ensemble.

Si le lancement déclenche une création de partie, il faut éviter qu'une double requête concurrente crée deux parties pour le même salon.

## 10. Messages et informations échangées

Les documents de protocole citent les types de messages liés aux salons, mais les payloads détaillés ne sont pas tous figés.

Les informations métier nécessaires sont au minimum :

| Opération | Informations nécessaires |
|---|---|
| Créer | Mode souhaité et paramètres de salon définis par le contrat. |
| Lister | Éventuels filtres et pagination, si retenus. |
| Rejoindre | Identifiant du salon et éventuel code ou invitation. |
| Quitter | Identifiant du salon. |
| Prêt | Identifiant du salon et état de disponibilité demandé. |
| Démarrer | Identifiant du salon ; l'autorisation et les conditions sont vérifiées côté serveur. |
| Annoncer le démarrage | Identifiant du salon, identifiant de partie, camp du destinataire et données initiales requises par le client. |

Cette table décrit les besoins fonctionnels, pas un schéma JSON définitif. Les champs exacts, leurs noms et leurs contraintes doivent être définis dans `commun/messages.py` et dans la documentation du protocole avant l'implémentation finale.

## 11. État d'implémentation

| Élément | État dans le code |
|---|---|
| Distinction conceptuelle salon / partie | Documentée dans l'architecture. |
| Modes solo et duel | Décrits dans les documents de conception. |
| Modèle `Salon` | `SalonInterne` et `Participant`, avec `partie_id` une fois lancé. |
| Énumération `StatutSalon` | Décidée (`attente`, `en_cours`, `ferme`) ; côté protocole, `SalonPublic.statut` est un `Literal` ; pas d'énumération côté serveur. |
| Structure `JoueurConnecte` | Évoquée, non définie dans les sources Python. |
| `GestionnaireSalons` | Présent : `src/aiematour/server/lobby_manager.py`. |
| Création / liste / entrée / sortie | Implémentées (`creer`, `lister`, `rejoindre`, `quitter`). |
| Déclaration « prêt » | Implémentée (`definir_pret`, `annuler_pret`). |
| Démarrage depuis un salon | Implémenté : `peut_demarrer`, `demarrer`, `terminer`, déclenché par `ServeurWebSocket`. |
| Association salon / `partie_id` | Réalisée au démarrage. |
| Messages de salon | Modèles V1.0 présents dans `commun/messages.py` (`CreerSalon`, `Salon`, `SalonPublic`, `ParticipantSalon`…), intégrés dans `websocket_server.py`. |
| Tests dédiés au gestionnaire | `tests/server/network/test_lobby_manager.py`, `test_lobby_manager_start.py` ; scénarios réseau dans `test_lobby_*.py` et `test_acceptance_lan.py`. |
| Transport WebSocket et handshake complet | Opérationnels (`websocket_server.py`). |

`GestionnaireParties` gère les parties solo et duel mais ne remplace pas le gestionnaire de salons : celui-ci ne s'occupe que de l'avant-partie.

## 12. Tests à prévoir

Chaque étape de la roadmap est couverte par des tests unitaires et d'intégration. Le sous-tag `feat_lobbies` doit valider la création, la liste, l'entrée, la sortie et les états du salon.

Une suite dédiée devrait couvrir au minimum :

### 12.1. Création et liste

- création d'un salon avec un identifiant unique ;
- initialisation du statut ;
- association du créateur ;
- création selon les modes pris en charge ;
- présence dans la liste ;
- exclusion des salons terminés ou non accessibles selon la politique choisie.

### 12.2. Entrée et sortie

- entrée dans un salon existant et accessible ;
- refus d'un salon inexistant ;
- refus d'un salon qui n'accepte plus de joueurs ;
- refus d'une capacité atteinte ;
- prévention des doubles inscriptions ;
- libération de la place après départ ;
- mise à jour du statut de préparation après un départ.

Les cas dépendant de règles encore non définies devront être ajoutés une fois ces règles décidées.

### 12.3. Préparation et transitions

- déclaration prêt d'un joueur autorisé ;
- refus d'une déclaration venant d'un joueur extérieur ;
- passage à `en_cours` lorsque les conditions de démarrage sont réunies ;
- retour à l'état approprié si un joueur se retire ou quitte le salon ;
- impossibilité de démarrer deux fois ;
- impossibilité de démarrer un salon incomplet ou non prêt.

### 12.4. Démarrage et intégration

- création d'une seule partie pour un salon ;
- association du `partie_id` au salon ;
- attribution cohérente des camps ;
- configuration correcte de l'IA en solo ;
- association des deux joueurs en duel ;
- émission des informations `debut_partie` adaptées à chaque joueur ;
- séparation entre état du salon et état de la partie.

### 12.5. Concurrence et sécurité

- deux joueurs ne peuvent pas prendre simultanément la même place ;
- deux demandes de démarrage concurrentes ne créent pas deux parties ;
- un joueur ne peut pas modifier le salon d'un autre sans autorisation ;
- les jetons privés ne sont jamais présents dans les messages publics ;
- les commandes de salon sont refusées avant la fin du handshake.

### 12.6. Scénarios réseau

Une fois le transport WebSocket disponible, des tests d'intégration devront utiliser deux clients réels ou simulés pour vérifier la création, l'entrée, le prêt, le démarrage et les notifications correspondantes.

## 13. Étapes de réalisation

Les salons relèvent de l'étape 3 de `development/roadmap.md` (`feat_lan_server`), après le transport WebSocket (`feat_ws_transport`) et la gestion des joueurs et des jetons. Ils correspondent au sous-tag `feat_lobbies` ; la reconnexion, la synchronisation et l'abandon suivent avec `feat_reconnection`.

Le salon dépend donc de l'identité et de la présence des joueurs. Le démarrage dépend ensuite du gestionnaire de parties et du moteur autoritaire.

La priorité de la V1 est un duel fonctionnel sur réseau local. Le serveur de comptes et les fonctions en ligne avancées sont reportés à une étape ultérieure.

## 14. Décisions restant à prendre

Avant de figer l'API et les modèles, les points suivants doivent être arbitrés :

1. **Capacité** : nombre de places par mode et présence éventuelle de spectateurs.
2. **Propriété** : rôle du créateur et droits de lancement.
3. **Prêt** : stockage, révocation et conditions exactes de préparation.
4. **Accès** : salons publics, privés, codes d'accès ou invitations.
5. **Départ** : dissolution d'un salon vide, transfert de propriété et comportement après lancement.
6. **Statuts** : transitions autorisées et cas d'erreur.
7. **Durée de vie** : nettoyage des salons vides, terminés ou abandonnés.
8. **Solo local** : passage ou non par le même gestionnaire de salons.
9. **Synchronisation** : stratégie de verrouillage et gestion des opérations simultanées.
10. **Contrat réseau** : schémas définitifs des payloads de création, liste, entrée, sortie, prêt et démarrage.

Ces décisions doivent être prises avant de considérer le modèle conceptuel comme un contrat stable.

## 15. Références

Documents de conception utilisés :

- `docs/development/decisions.md` — objets joueur, connexion, salon, partie ; règles du salon (ancien `mise_en_place_serveur.md`, fusionné).
- `docs/evolution/server_evolution.md` — séparation serveur de parties / serveur de comptes, distinction salons / parties, scénarios solo et duel, priorités V1 et critères de test.
- `docs/architecture/client_server.md` — séparation des responsabilités client, serveur et moteur.
- `docs/protocol/specification.md` §6 et `docs/protocol/implementation.md` §3 — messages de salon et modèles.

Sources de code vérifiées :

- `src/aiematour/server/game_manager.py` — gestionnaire de parties existant, distinct du gestionnaire de salons.
- `src/aiematour/server/connection_manager.py` — primitives de suivi des connexions.
- `src/aiematour/commun/messages.py` — modèles V1.0 des messages de salon.
- `src/aiematour/server/cli.py` — point d'entrée serveur, qui lance `ServeurWebSocket`.


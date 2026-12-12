# Décisions d'architecture --- Protocole réseau V1.0

**Projet :** AieMaTour\
**Statut :** décisions validées pour la préparation de la spécification
V1.0\
**Version du document :** 1.0\
**Date :** 9 décembre 2026

## 1. Objectif

Ce document consigne les décisions d'architecture retenues pour
stabiliser le protocole de communication entre le client et le serveur
avant le démarrage du développement serveur (étape 3 de `docs/development/roadmap.md`, ancienne « étape 4 »).

Il sert de base à la rédaction de la spécification détaillée du
protocole V1.0. Il ne constitue pas encore la définition exhaustive de
tous les messages, champs, erreurs et règles métier.

## 2. Principes d'architecture retenus

### 2.1. Une enveloppe JSON commune

Tous les messages échangés entre le client et le serveur utilisent une
enveloppe JSON commune, inspirée de
`docs/protocol/specification.md`.

Structure de référence :

``` json
{
  "version_protocole": "1.0",
  "type": "action",
  "partie_id": "partie-123",
  "seq": 105,
  "payload": {}
}
```

Règles retenues :

-   `version_protocole` identifie la version du protocole.
-   `type` identifie la nature du message.
-   `payload` contient les données propres au message.
-   `partie_id` est présent lorsque le message concerne une partie.
-   `seq` est utilisé pour numéroter les messages émis par le serveur
    sur une connexion.
-   Les champs optionnels et les champs obligatoires propres à chaque
    type de message seront définis dans la spécification détaillée.

Le champ `type` est porté par l'enveloppe. Il ne doit pas être dupliqué
dans `payload`. Les données métier spécifiques au message sont placées
dans `payload`.

Cette enveloppe s'applique à toutes les familles de messages, y compris
les messages de connexion, de gestion des salons, de jeu, de
synchronisation et d'erreur.

Tous les messages serveur portent seq, sans exception.
Y compris :
- welcome.
- connecte.
- salons.
- action_result.
- game_event.
- snapshot.
- error.
- pong.
Le premier message serveur d'une connexion porte seq = 1.
Cela évite de devoir maintenir une liste de messages exclus du compteur.


### 2.2. Séparation des responsabilités

L'architecture distingue trois niveaux :

1.  **Connexion** : le canal de transport réseau entre le client et le
    serveur, établi notamment au moyen de WebSocket.
2.  **Session joueur** : l'identité et le contexte logique du joueur,
    indépendants du canal réseau qui les transporte.
3.  **Salon** : l'espace dans lequel les joueurs se retrouvent et
    organisent une partie.

La **partie** est créée à partir d'un salon et représente l'exécution de
la simulation.

Ces notions ne doivent pas être confondues :

-   une connexion peut être interrompue sans que la session joueur soit
    nécessairement détruite ;
-   une session joueur peut être reprise au moyen d'un mécanisme de
    reconnexion qui sera spécifié ;
-   un salon peut exister avant le démarrage d'une partie ;
-   une partie est distincte du salon qui a permis de réunir ses
    participants.

Le cycle de vie détaillé et les règles de cardinalité entre ces objets
restent à préciser dans la spécification V1.0.

## 3. Numérotation des messages et identifiants

### 3.1. `seq` : compteur par connexion, serveur vers client

`seq` est un compteur attribué par le serveur pour les messages qu'il
envoie à un client donné sur une connexion donnée.

Décisions :

-   le compteur est propre à chaque connexion ;
-   il est incrémenté pour chaque message serveur numéroté envoyé sur
    cette connexion ;
-   il repart à `1` lors de l'établissement d'une nouvelle connexion
    WebSocket ;
-   une reconnexion ouvre donc un nouveau flux de séquence, même si elle
    permet de reprendre une session joueur ou une partie ;
-   `seq` ne représente pas l'ordre global des événements d'une partie.

Il n'est pas prévu, dans la V1.0 initiale, de numéroter les messages
envoyés par le client. Si un besoin apparaît ultérieurement, un champ
distinct tel que `client_seq` pourra être introduit sans modifier le
sens de `seq`.

### 3.2. Identifiants ayant des portées différentes

  -----------------------------------------------------------------------
  Élément                 Portée                  Attribution / rôle
  ----------------------- ----------------------- -----------------------
  `seq`                   Connexion               Attribué par le serveur
                                                  ; ordonne les messages
                                                  serveur sur cette
                                                  connexion.

  `tick`                  Partie                  Repère l'avancement de
                                                  la simulation ; sa
                                                  sémantique précise sera
                                                  spécifiée.

  `action_id`             Action                  Identifie une action
                                                  initiée par le client ;
                                                  permet notamment son
                                                  suivi et sa
                                                  déduplication.

  `partie_id`             Partie                  Identifie la partie ;
                                                  attribué par le
                                                  serveur.
  -----------------------------------------------------------------------

Ces identifiants répondent à des besoins différents et ne doivent pas
être utilisés les uns à la place des autres.

## 4. Modèle connexion, session, salon et partie

- SessionJoueur : objet logique persistant pendant la période de validité de la session.
- joueur_id : identifiant stable de cette session.
- Connexion : WebSocket temporaire.
- Salon : regroupement de joueurs.
- Partie : simulation.

SessionJoueur
    joueur_id
    pseudo
    jeton_reprise
    connexion_id | None
    salon_id | None
    etat_presence
    pret # Le booléen pret appartient bien à la session joueur lorsqu'elle participe à un salon.

Connexion
    connexion_id
    websocket
    etat_handshake
    seq_sortant
    joueur_id | None

Salon
    salon_id
    statut
    participants

Partie
    partie_id
    tick
    etat_moteur
    resultats_actions

### 4.1. Connexion

La connexion représente le transport réseau actif entre un client et le
serveur.

La V1.0 s'appuiera sur WebSocket pour ce transport. La connexion possède
son propre compteur `seq` côté serveur.

La fermeture d'une connexion ne signifie pas automatiquement la
suppression de la session, du salon ou de la partie associés.

### 4.2. Session joueur

La session représente le contexte logique d'un joueur et son
identification auprès du serveur.

Elle est distincte de la connexion réseau : une session peut survivre à
une déconnexion et être reprise lors d'une reconnexion, selon les règles
qui seront définies dans la spécification détaillée.

Les mécanismes d'authentification, les jetons, leur durée de validité et
leur révocation restent à spécifier.

### 4.3. Salon

Le salon organise les participants avant et autour du démarrage d'une
partie.

Décisions de principe :

-   un salon peut exister sans partie démarrée ;
-   les joueurs se retrouvent dans le salon avant le lancement de la
    partie ;
-   le salon est distinct de la simulation ;
-   le mode duel prévoit notamment un salon permettant de réunir les
    deux joueurs avant le démarrage.

La règle proposée est qu'un joueur ne puisse appartenir qu'à un seul
salon à la fois. Cette règle est retenue comme orientation à confirmer
et à formaliser avec les règles de capacité et de statut des salons.

### 4.4. Partie

La partie représente l'exécution de la simulation et la gestion de son
état.

Elle est créée à partir d'un salon. Elle possède son propre `partie_id`
et son propre temps de simulation (`tick`).

Le moteur de jeu doit rester indépendant du transport WebSocket. La
couche réseau transmet les commandes au moteur et diffuse les résultats
ou états aux clients, sans faire du transport une responsabilité du
moteur.

## 5. Conventions de messages retenues

### 5.1. Actions

Les actions de jeu utilisent un message générique `action`.

Le type précis d'action est indiqué dans `payload.action_type`. Les
anciens messages réseau spécifiques tels que `poser` ou
`poser_personnage` ne constituent pas des types de messages de premier
niveau dans la convention cible.

Exemple de forme :

``` json
{
  "version_protocole": "1.0",
  "type": "action",
  "partie_id": "partie-123",
  "payload": {
    "action_id": "action-123",
    "action_type": "poser_personnage"
  }
}
```

Le résultat associé utilise `action_result` et référence l'`action_id`
concerné. Les champs exacts des actions et de leurs résultats seront
définis dans la spécification détaillée.

### 5.2. Snapshots

`snapshot` est le format officiel de transmission d'un état complet de
partie.

Un snapshot est associé à une `partie_id` et à un `tick`. Il est
également transporté dans l'enveloppe commune et possède donc le `seq`
correspondant à la connexion destinataire.

Il n'y aura pas de message réseau autonome concurrent nommé
`etat_partie` dans la convention V1.0.

Les règles de resynchronisation, le contenu exact du snapshot et les
éventuelles évolutions incrémentales seront définis ultérieurement.

### 5.3. Connexion et identification

Deux étapes logiques sont distinguées :

-   `hello` / `welcome` : négociation de la version du protocole et
    établissement initial de la communication ;
-   `connexion` / `connecte` : identification du joueur et ouverture ou
    reprise de sa session.

Cette séparation distingue l'établissement du canal de communication de
l'identification du joueur.

Les champs exacts, les erreurs possibles et le comportement en cas de
version incompatible restent à définir.

## 6. Familles fonctionnelles de messages

Les familles suivantes constituent le périmètre fonctionnel envisagé
pour la V1.0. Cette liste est un regroupement de travail ; les noms
définitifs, les sens client/serveur et les schémas de payload devront
être arrêtés dans la spécification détaillée.

  -----------------------------------------------------------------------
  Famille                             Messages envisagés
  ----------------------------------- -----------------------------------
  Connexion et négociation            `hello`, `welcome`

  Identification et session           `connexion`, `connecte`

  Gestion des salons                  `lister_salons`, `salons`,
                                      `creer_salon`, `rejoindre_salon`,
                                      `quitter_salon`, `salon`

  Préparation et lancement            `pret`, `debut_partie`

  Jeu                                 `action`, `action_result`,
                                      `snapshot`

  Synchronisation                     `resync_request` (réponse : `snapshot`)

  Événements de partie                `game_event`, `partie_finished`

  Contrôle de connexion               `ping`, `pong`, `error`

  Session et présence                 messages de déconnexion,
                                      reconnexion et abandon à préciser
  -----------------------------------------------------------------------

La liste ne vaut pas encore validation définitive de chaque nom de
message. En particulier, les conventions de langue et la distinction
entre commandes client et notifications serveur devront être
harmonisées.

## 7. Principes de synchronisation

Les concepts suivants sont retenus, avec des portées distinctes :

-   `seq` ordonne les messages serveur sur une connexion ;
-   `tick` situe un état ou une action dans le temps de simulation d'une
    partie ;
-   `action_id` identifie une action initiée par un client ;
-   `partie_id` identifie la simulation concernée.

Le protocole devra préciser à quel tick une action reçue devient
éligible à l'application, comment le serveur confirme son résultat et
comment un client détecte qu'il doit demander une resynchronisation.

La règle :
- Le serveur reçoit une action.
- Il la valide.
- Le moteur l'applique au prochain point de traitement disponible.
- Le résultat indique le tick auquel l'action a été appliquée.
- Un snapshot représente un état cohérent à un tick donné.
Le snapshot et les événements doivent être émis dans l'ordre sur chaque connexion.

Pour cela, toutes les émissions passent par une file d'envoi unique par connexion.




Le moteur de simulation reste responsable de son avancement. La
communication entre un éventuel thread de simulation et la boucle réseau
asynchrone devra passer par un mécanisme de transfert adapté ; le thread
de simulation ne devra pas écrire directement sur les connexions
WebSocket.

## 8. Principes de compatibilité et de validation

-   Les messages sont validés à partir de schémas explicites, notamment
    au moyen des modèles Pydantic du projet.
-   Les structures de payload doivent être documentées et typées ; les
    objets JSON génériques ne doivent pas remplacer durablement des
    modèles métier définis.
-   Les messages entrants invalides, les versions incompatibles et les
    actions refusées doivent produire des réponses d'erreur définies par
    le protocole.
-   La documentation, les modèles Python et les tests de contrat doivent
    décrire le même protocole.
-   Les noms et formats historiques qui ne font pas partie de la
    convention retenue ne doivent pas subsister comme formats
    concurrents non documentés.

## 9. Points restant à spécifier avant de figer la V1.0

Les décisions d'architecture ci-dessus sont retenues. Les éléments
suivants nécessitent encore une définition détaillée :

1.  Le cycle de vie complet d'une connexion, d'une session, d'un salon
    et d'une partie.
2.  Les cardinalités : nombre de salons par joueur, nombre de joueurs
    par salon, capacité selon le mode et règles de spectateur
    éventuelles.
3.  Les statuts possibles d'un salon et les transitions autorisées.
4.  Le contenu exact des messages `hello`, `welcome`, `connexion` et
    `connecte`.
5.  Le format des jetons, leur portée, leur durée de vie et les règles
    de reprise de session.
6.  Les payloads de chaque commande et notification, avec les champs
    obligatoires, facultatifs et les énumérations autorisées.
7.  La politique de séquencement : quels messages serveur portent `seq`,
    et comment le client détecte les trous ou doublons.
8.  La sémantique de `tick` et les règles d'application des actions.
9.  Le contenu canonique d'un snapshot et le fonctionnement précis de la
    resynchronisation.
10. Le catalogue des erreurs, leurs codes et les conséquences sur la
    connexion ou la session.
11. Les délais d'attente, heartbeat, déconnexions, reconnexions et
    abandons.
12. La stratégie de compatibilité entre versions du protocole.
13. Les tests de contrat couvrant les messages valides, invalides et les
    transitions de cycle de vie.

## 10. Conséquences sur les documents et le développement

La spécification détaillée devra être consolidée dans les documents du
projet en suivant cette ligne :

-   `docs/protocol/specification.md` devient la référence
    pour l'enveloppe commune, les conventions des messages et les règles
    de communication.
-   `docs/protocol/implementation.md` est aligné sur cette référence
    et décrit les connexions, sessions, salons, participants et parties.
-   `docs/protocol/decisions.md` fixe ensuite les règles du serveur (ancien `mise_en_place_serveur.md`, fusionné).

Avant de développer l'ensemble du serveur WebSocket, il est recommandé
de mettre à jour les modèles communs, puis d'écrire des tests de contrat
pour vérifier que les deux extrémités peuvent échanger les mêmes
structures sans ambiguïté.

------------------------------------------------------------------------

**Décision de synthèse :** la V1.0 repose sur une enveloppe JSON commune
`type` / `payload`, une numérotation `seq` par connexion dans le sens
serveur vers client, une séparation nette entre connexion, session
joueur et salon, et une partie créée à partir d'un salon. Le moteur de
simulation reste indépendant du transport réseau.

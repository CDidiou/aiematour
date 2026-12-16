# Protocole de communication — AieMaTour

- **Statut :** Référence (spécification des messages ; points ouverts au §15)
- **Domaine :** Protocole
- **Dernière vérification :** 2026-12-13
- **Version du protocole décrite :** 1.0 (transport prévu : WebSocket ; autorité de l'état de jeu : serveur)
- **Documents associés :** `development/decisions.md`, `protocol/implementation.md`, `development/status.md`

Ce document définit le contrat applicatif JSON entre le client AieMaTour et le serveur. Il décrit l'enveloppe des messages, les identifiants, les grandes familles d'échanges et les règles de synchronisation.

Répartition des documents du protocole :

- **ce document** : enveloppe, messages et sémantique des échanges ;
- `development/decisions.md` : règles de cycle de vie (handshake, jetons, reconnexion, séquences, déduplication, synchronisation) ;
- `protocol/implementation.md` : modèles Pydantic, codec, désérialiseur, sérialiseur et état du code.

Les exemples de ce document suivent les modèles de `commun/messages.py`. Les points non encore tranchés sont signalés comme tels (§15).

---

## 1. Principes généraux

1. Les échanges applicatifs utilisent des messages JSON encodés en UTF-8.
2. Chaque message est un objet JSON utilisant l'enveloppe commune définie à la section 2.
3. Le champ `type` identifie le message. Il n'est pas répété dans `payload`.
4. `payload` contient les données propres au type de message.
5. Le champ `partie_id` est présent lorsque le message concerne une partie.
6. Le serveur est autoritaire : il valide les demandes, applique les règles du jeu, fait avancer la simulation et détermine l'état officiel.
7. Une action envoyée par le client est une demande. Elle n'est considérée comme acceptée qu'après validation par le serveur.
8. Le serveur attribue un `seq` à chaque message qu'il envoie sur une connexion donnée.
9. `tick`, `seq`, `action_id` et `partie_id` ont des portées différentes et ne sont pas interchangeables.
10. Le protocole est versionné. La version V1.0 est annoncée avec `version_protocole: "1.0"`.

Le moteur de simulation reste indépendant du transport WebSocket. La couche réseau transmet les demandes au moteur et diffuse les réponses et états, sans faire du transport une responsabilité du moteur.

---

## 2. Enveloppe JSON commune

### 2.1. Structure

Tous les messages applicatifs utilisent la même enveloppe (ici un message client : il ne porte jamais `seq`) :

```json
{
  "version_protocole": "1.0",
  "type": "action",
  "partie_id": "partie-123",
  "payload": {
    "action_id": "action-000042",
    "action_type": "poser_personnage",
    "personnage": "Golem",
    "x": 240,
    "y": 470
  }
}
```

Les champs qui ne s'appliquent pas à un message donné sont omis. En particulier, un message échangé avant l'entrée dans une partie n'a pas nécessairement de `partie_id` ou de `tick`.

### 2.2. Définition des champs

| Champ | Description | Présence |
|---|---|---|
| `version_protocole` | Version du protocole, sous forme de chaîne. | Tous les messages |
| `type` | Type stable du message. | Tous les messages |
| `payload` | Objet contenant les données propres au message. | Tous les messages |
| `partie_id` | Identifiant de la partie concernée. | Messages liés à une partie |
| `tick` | Position dans la simulation de la partie concernée. | Messages décrivant ou concernant un état/tick de jeu |
| `seq` | Numéro de séquence attribué par le serveur sur la connexion destinataire. | Tous les messages serveur vers client |

`payload` est toujours un objet JSON, y compris lorsqu'un message ne transporte aucune donnée métier particulière : dans ce cas, utiliser `{}`.

Le champ `action_id` n'est pas un champ de l'enveloppe. Il figure dans le `payload` des messages d'action et des réponses qui s'y rapportent.

### 2.3. Sens des échanges

**Client vers serveur :**

- le client fournit `version_protocole`, `type` et `payload` ;
- il fournit `partie_id` et `tick` lorsque le message le nécessite ;
- il ne fournit pas le `seq` serveur ;
- pour une action de jeu, il fournit un `action_id` dans `payload`.

**Serveur vers client :**

- le serveur fournit `version_protocole`, `type`, `payload` et un `seq` ;
- il fournit `partie_id` et `tick` lorsque le message le nécessite ;
- le client ne choisit jamais le tick officiel auquel une action est appliquée.

### 2.4. Exemple minimal

Demande de liste des salons :

```json
{
  "version_protocole": "1.0",
  "type": "lister_salons",
  "payload": {}
}
```

Réponse du serveur :

```json
{
  "version_protocole": "1.0",
  "type": "salons",
  "seq": 12,
  "payload": {
    "salons": []
  }
}
```

---

## 3. Modèle conceptuel : connexion, joueur, salon et partie

Quatre objets indépendants, définis dans `development/decisions.md` §2 :

- la **connexion** : un WebSocket ouvert, détruit à sa fermeture, avec son propre compteur `seq` ;
- le **joueur** : l'identité logique (`joueur_id`), qui survit à la connexion pendant le délai de reprise ;
- le **salon** (`salon_id`) : l'espace où les joueurs se retrouvent avant la partie ; un joueur n'appartient qu'à un seul salon à la fois ;
- la **partie** (`partie_id`) : la simulation et son état officiel, avec son propre `tick`, créée à partir d'un salon.

```text
Connexion WebSocket  --transporte-->  Joueur  --participe à-->  Salon  --crée-->  Partie
```

La fermeture d'une connexion n'entraîne pas la suppression du joueur, de son salon ou de sa partie. Quitter un salon et terminer une partie sont deux opérations distinctes.

---

## 4. Identifiants et séquencement

### 4.1. `seq` : compteur par connexion, serveur vers client

`seq` numérote les messages envoyés par le serveur à un client donné sur une connexion donnée.

Décisions V1.0 :

- `seq` est propre à chaque connexion ;
- il est attribué par le serveur ;
- il augmente pour chaque message serveur envoyé sur cette connexion ;
- il repart à `1` à l'établissement d'une nouvelle connexion WebSocket ;
- une reconnexion ouvre donc un nouveau flux de séquence, même si elle reprend un joueur ou une partie ;
- `seq` ne représente pas l'ordre global des événements d'une partie.

Chaque client possède ainsi son propre flux `seq`. Deux clients peuvent recevoir des valeurs différentes pour un même événement.

Il n'est pas prévu de numéroter les messages client vers serveur dans la V1.0 initiale. Si un besoin apparaît, un champ distinct `client_seq` pourra être ajouté ultérieurement sans modifier le sens de `seq`.

Exemple :

| Message envoyé à un client | `tick` | `seq` |
|---|---:|---:|
| `snapshot` | 40 | 101 |
| `snapshot` | 41 | 102 |
| `action_result` | 41 | 103 |
| `game_event` | 41 | 104 |
| `snapshot` | 42 | 105 |

Plusieurs messages peuvent partager le même `tick`, mais leurs `seq` sont distincts.

### 4.2. `tick` : position dans la simulation

Un `tick` représente un pas de simulation du jeu. Il est associé à une partie, et non à une connexion.

Avec une simulation à 20 Hz :

- un tick dure 50 ms ;
- 20 ticks correspondent à une seconde de simulation ;
- le tick augmente lorsque la simulation de la partie avance.

Convention retenue : un snapshot étiqueté `tick: 42` représente l'état obtenu **après l'application du tick 42**.

Deux parties différentes peuvent être à des ticks différents. Le `tick` ne repart pas à zéro lors d'une simple reconnexion à une partie existante.

### 4.3. `action_id` : identification d'une action

Chaque action client qui doit être suivie reçoit un identifiant unique `action_id`, placé dans le `payload` du message `action`.

Il permet au serveur :

- de relier une réponse à la demande correspondante ;
- de reconnaître une retransmission ;
- d'éviter d'exécuter deux fois une même action en cas de répétition de la demande.

Règles de déduplication (clé `(joueur_id, action_id)`, résultat initial renvoyé, erreur `action_id_reutilise`) : `development/decisions.md` §7.

### 4.4. `partie_id` et `salon_id`

- `partie_id` identifie une partie créée par le serveur.
- `salon_id` identifie un salon créé ou géré par le serveur.

Ils ne sont pas interchangeables. Les messages de gestion des salons utilisent `salon_id` dans leur `payload`. Les messages liés à la simulation utilisent `partie_id` dans l'enveloppe.

### 4.5. Récapitulatif

| Identifiant | Portée | Attribution / fonction |
|---|---|---|
| `seq` | Connexion | Serveur ; ordre des messages serveur sur cette connexion |
| `tick` | Partie | Serveur ; position de simulation |
| `action_id` | Action | Client ; suivi et déduplication d'une demande |
| `partie_id` | Partie | Serveur ; identifie la simulation |
| `salon_id` | Salon | Serveur ; identifie l'espace de préparation |

---

## 5. Connexion et identification du joueur

L'établissement du transport et l'identification du joueur sont deux étapes logiques distinctes.

### 5.1. Négociation du protocole : `hello` / `welcome`

| Type | Sens | Rôle |
|---|---|---|
| `hello` | Client → serveur | Annonce la version du protocole et la version du client |
| `welcome` | Serveur → client | Confirme l'établissement de la communication et le résultat de la négociation |

Exemple client :

```json
{
  "version_protocole": "1.0",
  "type": "hello",
  "payload": {
    "version_client": "0.1.0"
  }
}
```

Exemple serveur :

```json
{
  "version_protocole": "1.0",
  "type": "welcome",
  "seq": 1,
  "payload": {
    "version_serveur": "0.1.0",
    "version_acceptee": true
  }
}
```

`welcome` signifie seulement que les deux extrémités parlent le même protocole, pas que le joueur est identifié. En cas de version refusée (`version_acceptee: false`), le serveur ferme la connexion. Aucun autre message client n'est traité avant `hello` (`development/decisions.md` §3 et §4).

### 5.2. Identification : `connexion` / `connecte`

| Type | Sens | Rôle |
|---|---|---|
| `connexion` | Client → serveur | Demande la création d'un joueur ou la reprise d'un joueur existant |
| `connecte` | Serveur → client | Confirme l'identification et communique le profil et le jeton de reprise |

Exemple client :

```json
{
  "version_protocole": "1.0",
  "type": "connexion",
  "payload": {
    "pseudo": "Joueur",
    "jeton_reprise": null
  }
}
```

Exemple serveur :

```json
{
  "version_protocole": "1.0",
  "type": "connecte",
  "seq": 2,
  "payload": {
    "profil": {
      "pseudo": "Joueur",
      "joueur_id": "joueur-1"
    },
    "jeton_reprise": "jeton-fourni-par-le-serveur"
  }
}
```

Le `jeton_reprise` identifie un joueur, pas une connexion ni une partie. Il est renouvelé à chaque `connecte`, et un jeton invalide ou expiré provoque un `refus` suivi de la fermeture (`development/decisions.md` §4 et §5).

### 5.3. Contrôle de connexion : `ping` / `pong`

| Type | Sens | Rôle |
|---|---|---|
| `ping` | Client → serveur | Vérifie que la connexion répond |
| `pong` | Serveur → client | Répond au ping |

Le payload `ping` porte `horodatage_client` (nombre fini), renvoyé tel quel dans `pong` pour mesurer le temps aller-retour.

---

## 6. Gestion des salons

La gestion des salons intervient après l'établissement de la connexion et l'identification du joueur.

### 6.1. Messages

| Type | Sens | Rôle |
|---|---|---|
| `lister_salons` | Client → serveur | Demande la liste des salons accessibles |
| `salons` | Serveur → client | Retourne la liste des salons |
| `creer_salon` | Client → serveur | Demande la création d'un salon |
| `rejoindre_salon` | Client → serveur | Demande à rejoindre un salon identifié par `salon_id` |
| `quitter_salon` | Client → serveur | Demande à quitter le salon courant |
| `salon` | Serveur → client | Communique l'état ou les informations d'un salon |
| `pret` | Client → serveur | Indique que le joueur est prêt (payload vide) |

### 6.2. Exemple de liste

Requête :

```json
{
  "version_protocole": "1.0",
  "type": "lister_salons",
  "payload": {}
}
```

Réponse :

```json
{
  "version_protocole": "1.0",
  "type": "salons",
  "seq": 3,
  "payload": {
    "salons": []
  }
}
```

### 6.3. Exemple de création

Requête :

```json
{
  "version_protocole": "1.0",
  "type": "creer_salon",
  "payload": {
    "mode": "duel",
    "capacite_max": 2
  }
}
```

Le serveur répondra par un message `salon` décrivant le salon créé ou par une erreur/refus. Le payload de `salon` contient un `SalonPublic` : `salon_id`, `mode`, `statut` (`attente`, `en_cours` ou `ferme`), `participants` (`pseudo`, `pret`, `camp`), `capacite_max` et `difficulte` facultative. Les valeurs autorisées de `mode` et de `difficulte` restent à définir.

### 6.4. Exemple pour rejoindre un salon

```json
{
  "version_protocole": "1.0",
  "type": "rejoindre_salon",
  "payload": {
    "salon_id": "salon-123"
  }
}
```

La réponse est un message `salon` (état actualisé) ou un `refus`.

### 6.5. Salon et lancement de partie

Un salon accueille ses participants et collecte leur état `pret` avant la création de la partie.

Le lancement d'une partie est signalé par `debut_partie`, envoyé par le serveur. Ce message fournit les informations nécessaires au client pour initialiser l'affichage et la synchronisation de la simulation.

Exemple de forme indicative :

```json
{
  "version_protocole": "1.0",
  "type": "debut_partie",
  "partie_id": "partie-123",
  "seq": 10,
  "payload": {
    "salon_id": "salon-123",
    "camp": "A",
    "catalogue": [],
    "portee_tour": 145,
    "graine": 12345,
    "difficulte": null
  }
}
```

Le client connaît déjà le terrain (`commun/terrain.py`, partagé avec le serveur) : il n'est pas transmis. `catalogue` est une liste d'entrées `nom`, `cout`, `pv`, `attaque`, `vitesse`, `portee`, `fort_contre`, `faible_contre`. `cout` est le coût réel (entier ou décimal positif ou nul, jamais arrondi). `portee_tour` (obligatoire, nombre positif ou nul) est la portée des tours. Ces données statiques sont transmises une fois ici ; les snapshots ne les répètent pas. `graine` initialise le hasard déterministe.

Les conditions exactes de lancement et l'attribution des camps restent à définir (§15). Le message `debut_partie` marque le passage du salon à une partie créée ; il ne signifie pas que salon et partie sont un même objet.

---

## 7. Actions du joueur

### 7.1. Message générique `action`

Les actions de jeu utilisent un message générique `action`. Le type précis d'action est indiqué par `payload.action_type`.

Les anciens messages réseau spécifiques tels que `poser` ou `poser_personnage` ne sont pas des types de premier niveau dans la convention cible V1.0. Une pose de personnage est représentée par `type: "action"` et `payload.action_type: "poser_personnage"`.

Exemple :

```json
{
  "version_protocole": "1.0",
  "type": "action",
  "partie_id": "partie-123",
  "payload": {
    "action_id": "action-000042",
    "action_type": "poser_personnage",
    "personnage": "Golem",
    "x": 240,
    "y": 470
  }
}
```

Seule l'action `poser_personnage` est déclarée aujourd'hui (champs : `implementation.md` §3.1). Il ne faut déclarer que les actions effectivement prises en charge par les règles du jeu.

### 7.2. Résultat : `action_result`

| Type | Sens | Rôle |
|---|---|---|
| `action_result` | Serveur → client | Confirme l'acceptation ou le refus d'une action |

Réponse positive :

```json
{
  "version_protocole": "1.0",
  "type": "action_result",
  "partie_id": "partie-123",
  "tick": 42,
  "seq": 11,
  "payload": {
    "action_id": "action-000042",
    "status": "accepted",
    "applied_tick": 42
  }
}
```

Réponse négative :

```json
{
  "version_protocole": "1.0",
  "type": "action_result",
  "partie_id": "partie-123",
  "seq": 12,
  "payload": {
    "action_id": "action-000043",
    "status": "rejected",
    "reason": "ressources_insuffisantes"
  }
}
```

`applied_tick` indique le tick auquel l'action a effectivement été appliquée. Il est absent lorsque l'action est rejetée.

L'`action_result` est envoyé après l'exécution de l'action au tick, et avant le `snapshot` de ce tick : il n'y a pas de réponse immédiate à la réception, sauf pour le rejeu d'une action déjà exécutée et pour le refus `partie_suspendue`. Le client doit donc s'attendre à recevoir le résultat environ un tick (50 ms) après l'envoi.

`status` vaut `accepted` ou `rejected`. Le catalogue des motifs `reason` reste à définir.

### 7.3. Cycle de vie d'une action

1. Le joueur effectue une commande dans le client.
2. Le client construit un message `action` avec un `action_id` unique.
3. Le serveur valide la structure du message.
4. Le serveur vérifie l'identité du joueur, l'appartenance à la partie et les autorisations du joueur.
5. Le serveur vérifie les paramètres et les règles du jeu.
6. L'action est mise en file, puis appliquée au début du tick suivant : c'est là que les règles du jeu (énergie, position) la valident ou la rejettent.
7. Le serveur renvoie un `action_result` avec l'issue réelle, accompagnée de l'`applied_tick` si elle est acceptée.
8. Le serveur diffuse l'état officiel au moyen d'un `snapshot`.

Une réponse `accepted` confirme l'acceptation par le serveur. `applied_tick` indique quand l'action a effectivement pris effet dans la simulation.

### 7.4. Validation serveur

Le client peut effectuer des contrôles préalables pour améliorer l'expérience utilisateur, mais ils ne constituent pas une garantie de sécurité.

Le serveur doit notamment vérifier :

- que le joueur est autorisé à agir dans la partie ;
- que le joueur appartient au camp concerné ;
- que l'action est connue et autorisée à ce stade de la partie ;
- que les paramètres respectent les types et limites attendus ;
- que les ressources et conditions de jeu sont suffisantes ;
- que les entités référencées existent ;
- que l'action n'a pas déjà été exécutée.

Le serveur ne fait jamais confiance à une position, un coût, un résultat ou un état calculé par le client.

---

## 8. État de partie, snapshots et synchronisation

### 8.1. `snapshot` : format officiel d'état complet

`snapshot` est le format officiel de transmission d'un état complet de partie.

Il utilise :

- `partie_id` dans l'enveloppe ;
- `tick` dans l'enveloppe ;
- `seq` attribué par le serveur dans l'enveloppe ;
- `payload` pour l'état public de la partie.

Exemple indicatif :

```json
{
  "version_protocole": "1.0",
  "type": "snapshot",
  "partie_id": "partie-123",
  "tick": 42,
  "seq": 13,
  "payload": {
    "etat": "en_cours",
    "mon_camp": "A",
    "energie": 75,
    "energie_max": 100,
    "tours": [],
    "soldats": [],
    "tirs": [
      {
        "id": 0,
        "depart": [120, 240],
        "arrivee": [180, 260],
        "duree": 0.1,
        "camp": "A"
      }
    ]
  }
}
```

Le contenu exact de `payload` doit correspondre au modèle de données public du jeu. Il contient les informations nécessaires au rendu et aux décisions du client, sans exposer les objets Python internes ni les données privées du serveur (jetons, camp adverse).

Chaque élément de `tirs` contient un `id` entier, unique et croissant à l'échelle d'une partie, ainsi que `depart`, `arrivee`, `duree` et `camp`. Le même tir conserve son identifiant dans tous les snapshots où il est présent. Les identifiants ne sont pas réutilisés après expiration d'un tir.

Le format historique `etat_partie` ne doit pas subsister comme message réseau concurrent dans la convention V1.0. Les données qu'il contient peuvent être reprises dans le payload du snapshot après définition du schéma canonique.

### 8.2. Fréquence des snapshots

Pour une première version, privilégier les snapshots complets. Ils sont plus simples à développer, à tester et à déboguer que des mises à jour différentielles.

La fréquence d'envoi réseau est distincte de la fréquence de simulation. Une première implémentation peut envoyer un snapshot après chaque tick, mais cette politique doit être confirmée et pourra évoluer.

Les messages `state_delta` ne font pas partie du contrat initial obligatoire V1.0. Ils pourront être étudiés ultérieurement si le volume de données le justifie.

### 8.3. Resynchronisation : `resync_request`

| Type | Sens | Rôle |
|---|---|---|
| `resync_request` | Client → serveur | Demande un état complet de référence |
| `snapshot` | Serveur → client | Réponse : fournit l'état complet demandé |

Exemple de demande :

```json
{
  "version_protocole": "1.0",
  "type": "resync_request",
  "partie_id": "partie-123",
  "payload": {
    "dernier_tick_recu": 42,
    "derniere_seq_recue": 18
  }
}
```

La réponse est un `snapshot` ordinaire (il n'existe pas de message `resync` dédié). Il contient un état complet de référence, associé à la partie et au tick correspondants. Son payload suit le schéma d'état public habituel.

Les deux champs du payload sont facultatifs et purement informatifs. Le client remplace son état local par cet état de référence, puis reprend la réception normale (`development/decisions.md` §8).

### 8.4. Détection des trous de séquence

Le client conserve le dernier `seq` reçu sur la connexion courante.

- Si le nouveau `seq` vaut le précédent + 1, le flux est continu.
- Si le nouveau `seq` est supérieur de plus de 1, le client détecte un trou potentiel.
- Si le `seq` est inférieur ou égal au dernier reçu, le message peut être ancien ou dupliqué et doit être traité selon les règles définies.

Un trou ne signifie pas nécessairement que WebSocket a perdu un message. Il peut révéler un redémarrage, une reconnexion ou une erreur de traitement applicatif. La stratégie de récupération de référence est de demander un état complet.

À chaque nouvelle connexion, le client initialise son suivi de `seq` pour le nouveau flux. Le `tick` de la partie, lui, conserve sa continuité.

---

## 9. Événements et fin de partie

### 9.1. `game_event`

`game_event` est un message serveur destiné à signaler un événement ponctuel de jeu qui ne nécessite pas, à lui seul, de transmettre un état complet.

Il est associé à `partie_id` et, lorsqu'il concerne un tick précis, à `tick`. Son payload doit comporter un identifiant d'événement ou un type d'événement et les données associées, selon un schéma à définir.

Les snapshots restent la référence pour l'état complet. Un événement ne doit pas obliger le client à reconstruire seul un état officiel qui ne lui aurait pas été transmis.

### 9.2. `partie_finished`

`partie_finished` signale la fin de la partie.

Le payload pourra notamment contenir :

- le vainqueur, si applicable ;
- l'indication d'une égalité ;
- la raison de fin ;
- les statistiques finales destinées au client.

Le schéma exact de ces données et les valeurs autorisées restent à spécifier.

---

## 10. Erreurs et refus

La V1.0 distingue :

- une erreur de protocole ou de format ;
- un refus métier d'une demande ;
- un résultat négatif d'une action.

Les messages `error` et `refus` sont des réponses serveur génériques. Un `action_result` avec `status: "rejected"` reste la réponse associée à une action de jeu.

Exemple :

```json
{
  "version_protocole": "1.0",
  "type": "error",
  "seq": 20,
  "payload": {
    "code": "unknown_message_type",
    "message": "Type de message inconnu"
  }
}
```

Ne jamais transmettre de trace d'exception Python ni d'informations internes sensibles au client. Les détails techniques restent dans les journaux du serveur.

Le catalogue des codes d'erreur, les conditions de fermeture de connexion et la distinction exhaustive entre `error` et `refus` restent à figer.

---

## 11. Déroulement général des échanges

### 11.1. Connexion et identification

```text
Client                                      Serveur
  |                                            |
  | --------------- hello -------------------> |
  |                                            |
  | <-------------- welcome ------------------ |
  |                                            |
  | ------------- connexion ----------------> |
  |                                            |
  | <------------- connecte ----------------- |
  |                                            |
```

La négociation du protocole précède l'identification du joueur.

### 11.2. Découverte et entrée dans un salon

```text
Client                                      Serveur
  |                                            |
  | ----------- lister_salons --------------> |
  |                                            |
  | <-------------- salons ------------------ |
  |                                            |
  | ----------- rejoindre_salon ------------> |
  |                                            |
  | <---------------- salon ----------------- |
  |                                            |
  | ---------------- pret -------------------> |
  |                                            |
```

La création d'un salon suit le même principe au moyen de `creer_salon`, suivi d'une réponse décrivant le salon.

### 11.3. Démarrage et synchronisation initiale

```text
Client                                      Serveur
  |                                            |
  | <------------- debut_partie ------------- |
  |                                            |
  | <--------------- snapshot -------------- |
  |                                            |
```

Le client reçoit les informations initiales de la partie puis un état complet. Il ne considère la partie comme synchronisée qu'après réception et prise en compte de l'état de référence.

### 11.4. Boucle de jeu

```text
Client                                      Serveur
  |                                            |
  | ---------------- action ----------------> |
  |                                            | validation
  |                                            | mise en file / application
  | <------------ action_result ------------ |
  | <--------------- snapshot -------------- |
  |                                            |
  | <--------------- snapshot -------------- |
  |                                            |
```

Le serveur fait avancer la simulation à son rythme fixe. Il transmet les états aux clients selon une fréquence réseau définie. Cette fréquence peut être égale à la fréquence des ticks au début, sans que cela soit une obligation structurelle.

### 11.5. Reconnexion et reprise

Une reconnexion établit une nouvelle connexion et donc un nouveau flux `seq`. Le joueur peut ensuite demander la reprise de son identité au moyen du mécanisme prévu par `connexion` et `jeton_reprise`.

Si le joueur reprend une partie existante, le serveur doit fournir un état complet de référence avant que le client reprenne une synchronisation normale. Les règles détaillées sont dans `development/decisions.md` §5.

---

## 12. Séparation simulation et réseau

Il faut distinguer trois fréquences :

- **Rendu client** : par exemple 60 images par seconde.
- **Simulation serveur** : par exemple 20 ticks par seconde.
- **Envoi réseau** : fréquence à laquelle le serveur transmet snapshots et événements.

Le réseau ne doit pas bloquer la simulation.

Dans une architecture où la simulation s'exécute dans un thread et le serveur WebSocket dans une boucle `asyncio`, le thread de simulation ne doit pas envoyer directement sur les WebSockets. Il transmet des snapshots indépendants à la boucle réseau au moyen d'un mécanisme sûr de passage entre threads. L'envoi WebSocket est ensuite effectué par la boucle `asyncio`.

Il est préférable de transmettre une copie/snapshot sérialisable des données plutôt que de donner à la couche réseau un accès direct aux objets mutables du gestionnaire de parties.

---

## 13. Règles de validation et contraintes de transport

Le détail des contraintes (types, limites, codec, taille maximale de 4 096 octets, constantes JSON interdites, `extra="forbid"`) est dans `protocol/implementation.md` §4 et §5. Règles de principe :

- JSON UTF-8, racine objet, `version_protocole`, `type` et `payload` obligatoires ;
- champs non déclarés refusés ; `null` accepté seulement si le schéma le prévoit ;
- les limites sont centralisées dans les modèles communs, jamais dupliquées dans une autre convention.

### 13.1. Validation en plusieurs niveaux

1. **Décodage** : taille, syntaxe JSON, racine objet.
2. **Validation du message** : `type` autorisé dans le sens de communication, payload validé par un modèle dédié.
3. **Validation de contexte** : connexion, joueur, droits, appartenance au salon ou à la partie.
4. **Validation métier** : règles du jeu, avant toute modification de l'état.

Une validation structurelle réussie ne signifie pas qu'une action est autorisée par les règles du jeu.

### 13.2. Codes d'erreur

Les codes produits par le désérialiseur sont listés dans `protocol/implementation.md` §6.3. Codes applicatifs complémentaires prévus : `non_autorise`, `salon_introuvable`, `partie_introuvable`, `action_id_reutilise`. Ce catalogue n'est pas encore exhaustif.

---

## 14. Principes de mise en œuvre

Pour la V1.0 :

1. Utiliser exclusivement l'enveloppe JSON commune `version_protocole` / `type` / `payload`, avec les champs contextuels prévus.
2. Ne pas dupliquer `type` à l'intérieur de `payload`.
3. Utiliser `seq` comme compteur serveur par connexion, dans le sens serveur vers client.
4. Ne pas introduire `client_seq` dans la première version.
5. Utiliser `tick` pour la position de simulation d'une partie.
6. Utiliser `action_id` dans le payload des actions et de leurs réponses.
7. Distinguer connexion, joueur, salon et partie.
8. Créer une partie à partir d'un salon ; ne pas confondre l'objet salon et l'objet partie.
9. Utiliser `action` avec `payload.action_type` pour les actions de jeu.
10. Utiliser `snapshot` comme format officiel d'état complet.
11. Ne pas maintenir `etat_partie` comme message réseau concurrent dans la convention cible.
12. Faire valider toutes les actions par le serveur.
13. Garder le moteur de simulation indépendant du transport réseau.
14. Écrire des tests de contrat couvrant les messages et les transitions de cycle de vie.

---

## 15. Points restant à spécifier

Les règles de cycle de vie (connexion, jetons, reconnexion, séquences, déduplication, resynchronisation) sont tranchées dans `development/decisions.md`. Restent à préciser :

1. Valeurs autorisées de `mode` et de `difficulte`.
2. Règles de création, de lancement, de fermeture et d'abandon d'un salon ; attribution des camps ; comportement exact de `abandonner`.
3. Structure de `game_event.data` et de `partie_finished.statistiques`, catalogue des événements.
4. Motifs (`reason`) de `action_result` ; schéma des futurs `action_type`.
5. Ordre stable entre `action_result`, `game_event` et `snapshot` pour un même tick.
6. Fréquence des snapshots (un par tick au départ).
7. Catalogue exhaustif des erreurs ; distinction entre `error` et `refus` ; conditions de fermeture de connexion.
8. Intervalle du heartbeat et délais d'attente.
9. Compatibilité entre versions du protocole.
10. Tests de contrat pour les messages valides et invalides.

Suivi : `development/status.md`.

---

## 16. Références

- `development/decisions.md` : règles de cycle de vie.
- `protocol/implementation.md` : modèles, codec, état du code. Il ne doit pas définir d'enveloppe ni de noms de messages concurrents.
- `protocol/websocket_asyncio.md` : passage entre le thread de simulation et la boucle `asyncio`.

---

## 17. Synthèse des décisions V1.0

- **Enveloppe :** un objet JSON commun avec `version_protocole`, `type`, `payload` et les champs contextuels nécessaires.
- **Structure métier :** `type` dans l'enveloppe ; données spécifiques dans `payload` ; aucun `type` dupliqué dans le payload.
- **Séquence :** `seq` est attribué par le serveur, par connexion, pour les messages serveur vers client ; il repart à 1 sur une nouvelle connexion.
- **Simulation :** `tick` est propre à une partie ; un snapshot au tick N représente l'état après le tick N.
- **Action :** `action_id` est placé dans le payload de `action` et de `action_result`.
- **Architecture :** séparation entre connexion, joueur, salon et partie.
- **Salon :** les joueurs se retrouvent dans un salon ; une partie est créée à partir de ce salon.
- **Jeu :** les actions utilisent le message générique `action` et un `action_type`.
- **État :** `snapshot` est le format officiel d'état complet.
- **Simulation et transport :** le moteur reste indépendant de WebSocket et de la boucle réseau asynchrone.

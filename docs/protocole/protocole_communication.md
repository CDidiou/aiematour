# Protocole de communication — AieMaTour

**Version du protocole décrite :** 1.0  
**Statut :** spécification de référence en cours de consolidation  
**Transport prévu :** WebSocket  
**Autorité de l'état de jeu :** serveur

Ce document définit le contrat applicatif JSON entre le client AieMaTour et le serveur. Il décrit l'enveloppe des messages, les identifiants, les grandes familles d'échanges et les règles de synchronisation.

Le protocole distingue clairement le transport réseau, la session du joueur, le salon et la partie. Il reprend la structure JSON `type` / `payload` de la présente documentation et intègre la notion de salon décrite dans `docs/protocole/protocole_reseau.md`.

Les schémas détaillés de certains payloads et plusieurs règles de cycle de vie restent à préciser. Les points non encore tranchés sont signalés comme tels plutôt que supposés.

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

Tous les messages applicatifs utilisent la même enveloppe :

```json
{
  "version_protocole": "1.0",
  "type": "action",
  "partie_id": "partie-123",
  "tick": 42,
  "seq": 105,
  "payload": {
    "action_id": "action-000042",
    "action_type": "poser_personnage"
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

## 3. Modèle conceptuel : connexion, session, salon et partie

Ces quatre notions correspondent à des responsabilités distinctes.

### 3.1. Connexion

La connexion est le canal de transport actif entre un client et le serveur. La V1.0 prévoit WebSocket.

Chaque connexion possède son propre flux de messages serveur et son propre compteur `seq`.

La fermeture d'une connexion ne signifie pas automatiquement que la session du joueur, son salon ou sa partie doivent être supprimés.

### 3.2. Session joueur

La session représente l'identité et le contexte logique du joueur auprès du serveur. Elle est distincte de la connexion qui la transporte.

Une session peut survivre à une déconnexion et être reprise lors d'une reconnexion, selon les règles de jeton et de durée de validité qui seront définies dans la spécification complète.

La session n'est pas le salon et n'est pas la partie.

### 3.3. Salon

Le salon est l'espace dans lequel les joueurs se retrouvent et organisent une partie.

Un salon :
- peut exister avant le démarrage d'une partie ;
- possède un identifiant propre (`salon_id`) ;
- organise ses participants et les paramètres de préparation ;
- permet notamment de réunir les deux joueurs d'un duel avant le lancement.

La règle d'architecture retenue est qu'un joueur appartient à un seul salon à la fois. Les capacités, statuts, transitions et exceptions éventuelles restent à détailler.

### 3.4. Partie

La partie représente l'exécution de la simulation et la gestion de son état officiel.

Une partie est créée à partir d'un salon. Elle possède un `partie_id` propre et son propre compteur de simulation `tick`.

Le salon et la partie restent deux objets distincts : quitter ou fermer un salon et terminer une partie sont des opérations différentes dont les effets précis seront spécifiés.

### 3.5. Relations entre les objets

```text
Connexion WebSocket
        |
        | transporte
        v
Session joueur
        |
        | peut participer à
        v
      Salon
        |
        | permet de créer
        v
      Partie
        |
        | contient
        v
 Simulation et état officiel
```

Cette représentation décrit les responsabilités logiques. Elle ne préjuge pas de l'implémentation interne ni du nombre exact de connexions simultanées autorisées pour une session.

---

## 4. Identifiants et séquencement

### 4.1. `seq` : compteur par connexion, serveur vers client

`seq` numérote les messages envoyés par le serveur à un client donné sur une connexion donnée.

Décisions V1.0 :

- `seq` est propre à chaque connexion ;
- il est attribué par le serveur ;
- il augmente pour chaque message serveur envoyé sur cette connexion ;
- il repart à `1` à l'établissement d'une nouvelle connexion WebSocket ;
- une reconnexion ouvre donc un nouveau flux de séquence, même si elle reprend une session ou une partie ;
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

Le serveur doit conserver les identifiants déjà traités pendant une durée adaptée au cycle de vie de la partie. La durée exacte et la politique de conservation restent à spécifier.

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
    "connection_id": "connexion-abc",
    "version_acceptee": true
  }
}
```

La politique de compatibilité et le comportement en cas de version refusée doivent être définis dans les règles de négociation. Aucun message applicatif nécessitant une session ne doit être traité avant que la négociation soit acceptée.

### 5.2. Identification : `connexion` / `connecte`

| Type | Sens | Rôle |
|---|---|---|
| `connexion` | Client → serveur | Demande l'ouverture ou la reprise d'une session joueur |
| `connecte` | Serveur → client | Confirme l'identification et communique les informations de session |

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
      "pseudo": "Joueur"
    },
    "jeton_reprise": "jeton-fourni-par-le-serveur"
  }
}
```

Le `jeton_reprise` est un mécanisme de session, pas un identifiant de connexion ni un identifiant de partie. Sa génération, sa portée, sa durée de validité, sa rotation et sa révocation doivent être précisées. Les exemples ci-dessus illustrent la forme générale ; les champs définitifs du profil restent à spécifier.

### 5.3. Contrôle de connexion : `ping` / `pong`

| Type | Sens | Rôle |
|---|---|---|
| `ping` | Client → serveur | Vérifie que la connexion répond |
| `pong` | Serveur → client | Répond au ping |

Le payload pourra transporter un horodatage client afin de mesurer le temps aller-retour. Le format exact de cet horodatage reste à figer.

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
| `pret` | Client → serveur | Indique que le joueur est prêt pour le lancement, si cette étape s'applique |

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
    "difficulte": null
  }
}
```

Le serveur répondra par un message `salon` décrivant le salon créé ou par une erreur/refus. La forme exacte de l'objet salon, les valeurs autorisées de `mode`, les règles de difficulté et les statuts possibles restent à définir.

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

La réponse doit permettre au client de connaître le résultat de sa demande et l'état actualisé du salon. Le format exact de cette réponse sera figé dans le schéma détaillé des messages.

### 6.5. Salon et lancement de partie

Un salon peut accueillir ses participants et collecter leur état de préparation avant la création de la partie.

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
    "terrain": {},
    "catalogue": {},
    "graine": 12345
  }
}
```

Le schéma de `terrain`, `catalogue`, l'attribution des camps et les conditions exactes de lancement sont à définir. Le message `debut_partie` marque le passage du salon à une partie créée ; il ne signifie pas que salon et partie sont un même objet.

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

Les champs propres à chaque `action_type` doivent être décrits par des schémas dédiés. Il ne faut déclarer que les actions effectivement prises en charge par les règles du jeu.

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

`applied_tick` indique le tick auquel l'action a effectivement été appliquée. Il peut être absent lorsque l'action est rejetée avant son application.

La liste des statuts, les codes de refus et la politique de déduplication doivent être définis dans le schéma détaillé.

### 7.3. Cycle de vie d'une action

1. Le joueur effectue une commande dans le client.
2. Le client construit un message `action` avec un `action_id` unique.
3. Le serveur valide la structure du message.
4. Le serveur vérifie la session, l'appartenance à la partie et les autorisations du joueur.
5. Le serveur vérifie les paramètres et les règles du jeu.
6. Si la demande est acceptée, l'action est mise en œuvre selon la politique de simulation et associée à un `applied_tick`.
7. Le serveur renvoie un `action_result`.
8. Le serveur diffuse l'état officiel au moyen d'un `snapshot`.

Une réponse `accepted` confirme l'acceptation par le serveur. `applied_tick` indique quand l'action a effectivement pris effet dans la simulation.

### 7.4. Validation serveur

Le client peut effectuer des contrôles préalables pour améliorer l'expérience utilisateur, mais ils ne constituent pas une garantie de sécurité.

Le serveur doit notamment vérifier :
- que la session est autorisée à agir dans la partie ;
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
    "tirs": []
  }
}
```

Le contenu exact de `payload` doit correspondre au modèle de données public du jeu. Il contient les informations nécessaires au rendu et aux décisions du client, sans exposer les objets Python internes ni les données privées de session du serveur.

Le format historique `etat_partie` ne doit pas subsister comme message réseau concurrent dans la convention V1.0. Les données qu'il contient peuvent être reprises dans le payload du snapshot après définition du schéma canonique.

### 8.2. Fréquence des snapshots

Pour une première version, privilégier les snapshots complets. Ils sont plus simples à développer, à tester et à déboguer que des mises à jour différentielles.

La fréquence d'envoi réseau est distincte de la fréquence de simulation. Une première implémentation peut envoyer un snapshot après chaque tick, mais cette politique doit être confirmée et pourra évoluer.

Les messages `state_delta` ne font pas partie du contrat initial obligatoire V1.0. Ils pourront être étudiés ultérieurement si le volume de données le justifie.

### 8.3. Resynchronisation : `resync_request` / `resync`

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
    "last_seq": 18,
    "last_tick": 42
  }
}
```

La réponse est un `snapshot` ordinaire (il n'existe pas de message `resync` dédié). Il contient un état complet de référence, associé à la partie et au tick correspondants. Son payload suit le schéma d'état public habituel.

Le client remplace alors son état local par cet état de référence. Le format exact de la réponse et la manière de reprendre le flux normal après resynchronisation restent à préciser.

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

Une reconnexion établit une nouvelle connexion et donc un nouveau flux `seq`. Le joueur peut ensuite demander la reprise de sa session au moyen du mécanisme prévu par `connexion` et `jeton_reprise`.

Si la session reprend une partie existante, le serveur doit fournir un état complet de référence avant que le client reprenne une synchronisation normale. Les règles détaillées de reprise, de présence dans un salon et de reprise d'une partie seront définies dans la spécification de cycle de vie.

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

Les règles ci-dessous reprennent les contraintes de codec et de validation décrites dans `docs/protocole/protocole_reseau.md`. Elles devront être conservées dans les implémentations du client et du serveur.

- Encodage JSON UTF-8.
- La racine JSON est un objet, jamais un tableau ou une valeur isolée.
- `version_protocole`, `type` et `payload` sont obligatoires.
- `type` est une chaîne non vide connue dans le sens de communication utilisé.
- `payload` est un objet JSON.
- Taille maximale actuelle proposée : **4 096 octets**, après encodage UTF-8.
- Les constantes non standard `NaN`, `Infinity` et `-Infinity` sont interdites.
- Les nombres flottants doivent être finis.
- Les champs supplémentaires non déclarés sont refusés (`extra="forbid"`).
- Les champs facultatifs peuvent être omis ; les valeurs `null` ne sont admises que si le schéma du champ les autorise.

Les limites de taille, les conventions de chaînes et les règles de validation doivent être centralisées dans les modèles communs. Les modèles Pydantic doivent refléter les schémas documentés, et non une convention concurrente.

### 13.1. Validation en plusieurs niveaux

1. **Décodage** : vérifier le type d'entrée, la taille, la syntaxe JSON, la racine objet et les champs communs.
2. **Validation du message** : vérifier que le `type` est autorisé dans le sens de communication et valider son payload avec un modèle dédié.
3. **Validation de session et de contexte** : vérifier la connexion, la session joueur, les droits et l'appartenance au salon ou à la partie.
4. **Validation métier** : vérifier les règles du jeu avant toute modification de l'état.

Une validation structurelle réussie ne signifie pas qu'une action est autorisée par les règles du jeu.

### 13.2. Erreurs de validation

Les codes historiques suivants peuvent servir de base au catalogue V1.0, après harmonisation :

| Code | Signification |
|---|---|
| `message_invalide` | Entrée non exploitable ou racine incorrecte |
| `message_trop_gros` | Message dépassant la limite autorisée |
| `json_invalide` | Syntaxe JSON invalide ou constante numérique interdite |
| `version_incompatible` | Version de protocole non acceptée |
| `type_inconnu` | Type absent, inconnu ou interdit dans le sens utilisé |
| `champ_manquant` | Champ obligatoire absent |
| `champ_inconnu` | Champ non déclaré présent |
| `champ_invalide` | Champ ne respectant pas son schéma |
| `non_autorise` | Session non autorisée à effectuer la demande |
| `salon_introuvable` | Salon demandé inexistant ou inaccessible |
| `partie_introuvable` | Partie demandée inexistante ou inaccessible |

Cette table est une base de travail et non encore le catalogue exhaustif des erreurs.

---

## 14. Principes de mise en œuvre

Pour la V1.0 :

1. Utiliser exclusivement l'enveloppe JSON commune `version_protocole` / `type` / `payload`, avec les champs contextuels prévus.
2. Ne pas dupliquer `type` à l'intérieur de `payload`.
3. Utiliser `seq` comme compteur serveur par connexion, dans le sens serveur vers client.
4. Ne pas introduire `client_seq` dans la première version.
5. Utiliser `tick` pour la position de simulation d'une partie.
6. Utiliser `action_id` dans le payload des actions et de leurs réponses.
7. Distinguer connexion, session joueur, salon et partie.
8. Créer une partie à partir d'un salon ; ne pas confondre l'objet salon et l'objet partie.
9. Utiliser `action` avec `payload.action_type` pour les actions de jeu.
10. Utiliser `snapshot` comme format officiel d'état complet.
11. Ne pas maintenir `etat_partie` comme message réseau concurrent dans la convention cible.
12. Faire valider toutes les actions par le serveur.
13. Garder le moteur de simulation indépendant du transport réseau.
14. Écrire des tests de contrat couvrant les messages et les transitions de cycle de vie.

---

## 15. Points restant à spécifier pour figer la V1.0

Les décisions d'architecture principales sont retenues, mais les éléments suivants doivent encore être précisés dans les schémas et règles détaillés :

1. Cycle de vie exact d'une connexion et conditions de fermeture.
2. Cycle de vie d'une session, format et durée de validité des jetons, rotation et révocation.
3. Nombre de connexions simultanées autorisées pour une même session.
4. Schéma du profil joueur.
5. Schéma complet d'un salon, statuts et transitions autorisées.
6. Capacité d'un salon selon le mode, cardinalités et règle d'un seul salon par joueur.
7. Règles de création, de lancement, de fermeture et d'abandon d'un salon.
8. Conditions exactes de lancement d'une partie et attribution des camps.
9. Schéma de `terrain`, `catalogue` et des données initiales de partie.
10. Schéma de chaque `action_type` réellement supporté.
11. Statuts et motifs de `action_result`, ainsi que la durée de conservation des `action_id`.
12. Tick d'application des actions et ordre stable entre `action_result`, `game_event` et `snapshot`.
13. Schéma canonique du payload de `snapshot`.
14. Fréquence initiale des snapshots et éventuelles évolutions.
15. Format de `resync` et reprise du flux après resynchronisation.
16. Catalogue complet des événements et du message `partie_finished`.
17. Catalogue exhaustif des erreurs et distinction entre erreur de protocole et refus métier.
18. Heartbeat, délais d'attente, déconnexion, reconnexion et abandon.
19. Compatibilité entre versions du protocole.
20. Tests de contrat pour les messages valides/invalides et les transitions de cycle de vie.

---

## 16. Références et cohérence documentaire

Ce document est la référence pour :
- l'enveloppe JSON commune ;
- les conventions des messages ;
- les identifiants et le séquencement ;
- les échanges de jeu et la synchronisation.

`docs/protocole/protocole_reseau.md` doit être aligné sur cette spécification pour les aspects de validation, modèles et implémentation. Il peut détailler les contraintes du codec et les modèles Python, mais ne doit pas définir une enveloppe ou des noms de messages concurrents.

`docs/serveur/mise_en_place_serveur.md` doit être adapté après stabilisation des schémas détaillés et des règles de cycle de vie.

Les exemples de ce document illustrent les conventions retenues. Lorsqu'un schéma de payload est encore indiqué comme « à spécifier », l'exemple ne doit pas être interprété comme un contrat complet.

---

## 17. Synthèse des décisions V1.0

- **Enveloppe :** un objet JSON commun avec `version_protocole`, `type`, `payload` et les champs contextuels nécessaires.
- **Structure métier :** `type` dans l'enveloppe ; données spécifiques dans `payload` ; aucun `type` dupliqué dans le payload.
- **Séquence :** `seq` est attribué par le serveur, par connexion, pour les messages serveur vers client ; il repart à 1 sur une nouvelle connexion.
- **Simulation :** `tick` est propre à une partie ; un snapshot au tick N représente l'état après le tick N.
- **Action :** `action_id` est placé dans le payload de `action` et de `action_result`.
- **Architecture :** séparation entre connexion, session joueur, salon et partie.
- **Salon :** les joueurs se retrouvent dans un salon ; une partie est créée à partir de ce salon.
- **Jeu :** les actions utilisent le message générique `action` et un `action_type`.
- **État :** `snapshot` est le format officiel d'état complet.
- **Simulation et transport :** le moteur reste indépendant de WebSocket et de la boucle réseau asynchrone.

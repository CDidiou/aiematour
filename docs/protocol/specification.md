# Protocole de communication — AieMaTour

- **Version du protocole :** VP1.0
- **Statut :** contrat de référence client/serveur.
- **Transport :** WebSocket.
- **Format :** JSON UTF-8.
- **Autorité :** le serveur décide de l'état des salons, des parties et des résultats.
- **Documents associés :** [implementation.md](implementation.md), `docs/development/decisions.md`, `docs/development/status.md`.

Ce document définit ce que les messages signifient et les règles que les deux extrémités doivent respecter. Il ne décrit pas les classes Python, le codec ni l'organisation des threads. Ces aspects sont documentés dans [implementation.md](implementation.md) et dans les explorations technologiques séparées.

En cas de divergence, ce document définit le contrat attendu. L'écart entre le contrat et le code doit être consigné dans `implementation.md` et suivi dans `development/status.md`.

## 1. Principes

1. Le serveur est l'autorité de toute partie réseau. Le client transmet des commandes et présente les états reçus ; il ne valide pas officiellement une action et ne calcule pas le résultat final.
2. Le moteur de simulation reste indépendant du transport réseau et de l'interface graphique.
3. Le solo et le réseau utilisent les mêmes règles métier. Le contrat réseau ne transforme pas le solo en dépendance à un serveur distant.
4. Une connexion, un joueur, un participant, un salon et une partie sont des notions distinctes.
5. Les messages sont validés strictement selon leur sens de communication.
6. La simulation, les séquences de messages et le rendu ont des horloges distinctes.
7. Les snapshots complets sont la référence pour reconstruire l'état d'une partie.
8. Une action identifiée ne doit jamais être exécutée deux fois.

La VP1.0 est un protocole JSON versionné. Les anciens formats sans `version_protocole` et sans enveloppe commune ne sont pas compatibles.

## 2. Enveloppe commune

Chaque message est un objet JSON de la forme suivante :

```json
{
  "version_protocole": "1.0",
  "type": "nom_du_message",
  "partie_id": "partie-123",
  "tick": 42,
  "seq": 13,
  "payload": {}
}
```

Les champs contextuels `partie_id`, `tick` et `seq` ne sont présents que lorsque le type de message les prévoit.

| Champ | Sens | Règle |
|---|---|---|
| `version_protocole` | Version du contrat | Obligatoire, valeur `"1.0"` en VP1.0. |
| `type` | Nature du message | Obligatoire ; nom déclaré dans le registre du sens concerné. |
| `payload` | Données propres au message | Obligatoire, objet validé par le schéma du type. |
| `partie_id` | Partie concernée | Présent pour les messages relatifs à une partie. |
| `tick` | Position dans la simulation | Présent pour les états et événements liés à un tick. |
| `seq` | Ordre des messages serveur | Obligatoire sur tous les messages serveur ; interdit sur les messages client. |

`type` est porté uniquement par l'enveloppe. Il ne doit pas être dupliqué dans `payload`. Les champs inconnus sont refusés. Un champ optionnel peut être omis ; `null` n'est accepté que lorsque le schéma le permet explicitement.

### Sens des échanges

- Un message client ne porte jamais `seq`, même avec la valeur `null`.
- Tout message serveur porte un `seq` strictement positif.
- Un message de partie porte `partie_id`.
- `tick` est un entier supérieur ou égal à zéro.
- `hello` est le premier message applicatif du client après ouverture du WebSocket.

## 3. Identités et objets du système

| Objet | Rôle | Durée de vie |
|---|---|---|
| Connexion | Canal WebSocket éphémère, état du handshake et compteur `seq` sortant | Durée de la socket |
| Joueur | Identité logique d'un participant, indépendante de la connexion | Session de jeu et fenêtre de reprise |
| Participant | Présence d'un joueur dans un salon, avec rôle, disponibilité et autorisations | Durée de son appartenance au salon |
| Salon | Organise les participants et référence une partie associée | De sa création à sa fermeture |
| Partie | Porte l'état du moteur, les camps, les ticks et les résultats | Jusqu'à sa fin et son nettoyage |
| Compte | Identité persistante d'un utilisateur | Hors périmètre de la VP1/V2 |

En VP1/V2, seuls les participants ayant le rôle de joueur sont admis. Les spectateurs ne sont pas pris en charge. Un joueur invité ne nécessite pas de compte. Le pseudo est une donnée de présentation, jamais un identifiant.

Un salon accueille au maximum deux joueurs, sans spectateur. Un joueur ne peut appartenir qu'à un seul salon actif à la fois. Un salon référence une seule partie et une partie n'est associée qu'à un seul salon. Les deux objets gardent des cycles de vie distincts : le salon organise les participants ; la partie exécute la simulation.

## 4. Identifiants, séquences et ticks

### 4.1. `seq` : ordre des messages serveur

- Chaque connexion possède son propre compteur.
- Le premier message serveur porte `seq = 1`.
- Chaque message serveur suivant incrémente le compteur de 1, sans trou volontaire.
- Le compteur repart à 1 à chaque nouvelle connexion.
- Les messages client ne portent jamais `seq`.

Exemple :

```text
Connexion initiale : welcome seq=1, connecte seq=2, salon seq=3
Déconnexion
Nouvelle connexion : welcome seq=1, connecte seq=2, snapshot seq=3
```

Le compteur est propre à la connexion, pas au joueur ni à la partie. Le numéro est attribué dans l'ordre effectif d'émission vers le destinataire.

Le client conserve le dernier `seq` traité. Un numéro inférieur ou égal au dernier traité est ancien ou dupliqué et ne doit pas faire régresser l'état. Un saut supérieur à un indique une rupture du flux applicatif ; le client demande alors un snapshot complet.

### 4.2. `tick` : temps logique de simulation

- Le tick appartient à la partie et augmente avec la simulation.
- Il est indépendant des connexions et de `seq`.
- Il n'est pas réinitialisé lors d'une reconnexion.
- Un snapshot au tick N représente l'état après l'exécution du tick N.
- Les messages sans lien avec l'état de simulation, comme `ping` et `pong`, n'ont pas besoin de `tick`.

La simulation serveur est cadencée à 20 Hz (un tick de 0,05 seconde). La fréquence de rendu client et la fréquence d'envoi réseau sont indépendantes.

### 4.3. `action_id` : identité d'une commande

Chaque action possède un identifiant non vide, unique dans le contexte du joueur et de la partie. La clé de déduplication logique est `(joueur_id, action_id)`.

- Le rejeu d'une action déjà reçue ne provoque pas une seconde exécution.
- Si l'action a déjà un résultat, le serveur renvoie ce résultat.
- Si elle est encore en file, le serveur ne la met pas une seconde fois en file.
- Si le même identifiant est réutilisé avec un contenu différent, le serveur refuse la nouvelle commande avec `action_id_reutilise`.
- Le registre reste en mémoire pendant la vie de la partie et est supprimé au nettoyage de celle-ci.

### 4.4. `partie_id` et `salon_id`

`salon_id` identifie le salon ; `partie_id` identifie l'exécution de la simulation. Ils ne sont pas interchangeables. Les messages de partie doivent toujours préciser `partie_id`, même si le client connaît aussi le salon associé.

## 5. Connexion et identification

### 5.1. Handshake

L'ordre est obligatoire :

```text
Client                         Serveur
  |                                |
  | -------- hello --------------> |
  | <------- welcome ------------- |
  |                                |
  | ------ connexion ------------> |
  | <------- connecte -------------|
```

Aucun message applicatif autre que `hello` n'est accepté avant la négociation du protocole.

**`hello` — client vers serveur**

Payload :
- `version_client` : chaîne non vide, 32 caractères maximum.

La version du protocole est portée par `version_protocole` dans l'enveloppe. `hello` ne transmet pas de capacités négociées en VP1.0.

**`welcome` — serveur vers client**

Payload :
- `version_serveur` : version du serveur ;
- `version_acceptee` : booléen ;
- `triche_autorisee` : booléen indiquant si la configuration serveur autorise le mode triche.

Si la version du protocole n'est pas acceptée, le serveur envoie `welcome` avec `version_acceptee: false`, puis ferme la connexion. `welcome` confirme uniquement la compatibilité du protocole ; il ne signifie pas que le joueur est identifié.

### 5.2. Identification : `connexion` et `connecte`

**`connexion` — client vers serveur**

Payload :
- `pseudo` : chaîne non vide, 32 caractères maximum ;
- `jeton_reprise` : facultatif ; jeton opaque reçu lors d'une identification antérieure.

Sans jeton, le serveur crée un nouveau joueur invité. Avec un jeton valide, il retrouve le joueur existant. Un jeton invalide ou expiré entraîne un `refus` et la fermeture de la connexion : le serveur ne crée pas silencieusement un nouveau joueur.

**`connecte` — serveur vers client**

Payload :
- `profil` : `pseudo` et `joueur_id` ;
- `jeton_reprise` : nouveau jeton opaque.

Le jeton de reprise précédent est invalidé après une reprise réussie et remplacé par un nouveau jeton. L'identité du joueur ne dépend ni du pseudo ni du WebSocket.

### 5.3. Jetons, reconnexion et suspension

Les jetons sont générés côté serveur de manière cryptographiquement sûre. Chaque joueur possède un jeton de session opaque ; le propriétaire d'un salon dispose en plus d'un jeton propriétaire distinct, qui n'est pas exposé comme champ de message client. Un jeton de reprise n'est jamais inclus dans un snapshot.

La fenêtre de reprise est de 60 secondes. Le jeton est renouvelé après une reprise réussie et l'ancien jeton ne peut pas être réutilisé. Si deux connexions présentent simultanément le même jeton, une seule peut réussir ; une nouvelle connexion authentifiée remplace l'ancienne.

À la déconnexion :
1. la connexion est détruite ;
2. le joueur et son participant sont conservés pendant la fenêtre de reprise ;
3. la simulation de la partie est suspendue immédiatement ;
4. les commandes reçues pendant la suspension sont refusées ;
5. les commandes déjà mises en file restent en attente jusqu'à la reprise.

En cas de reconnexion dans les 60 secondes, le serveur réassocie le joueur à la nouvelle connexion, envoie `connecte`, puis un snapshot complet avant la reprise de la simulation. La reprise ne crée ni nouveau joueur, ni nouveau salon, ni nouvelle partie.

À expiration :
- dans un salon en attente, le joueur est retiré ;
- dans une partie solo, la partie est abandonnée ;
- dans un duel, le joueur déconnecté perd par abandon ;
- une partie déjà terminée suit son nettoyage normal.

La simulation est suspendue dès la déconnexion, sans temporisation préalable. Le heartbeat ne prolonge pas à lui seul la fenêtre de reprise. Le délai de conservation d'une partie déjà abandonnée avant nettoyage est distinct de la fenêtre de reconnexion.

### 5.4. Heartbeat : `ping` et `pong`

Le client envoie `ping` avec `horodatage_client`, nombre fini. Le serveur répond `pong` avec le même champ. Ces messages servent à mesurer la latence et à détecter une connexion morte. Ils ne font pas progresser la simulation et ne prolongent pas la fenêtre de reprise.

## 6. Salons

### 6.1. Messages

| Type | Sens | Payload |
|---|---|---|
| `lister_salons` | Client → serveur | Objet vide |
| `salons` | Serveur → client | `salons`, liste de `SalonPublic` |
| `creer_salon` | Client → serveur | `mode`, `capacite_max`, `difficulte` facultative ; demande de mode triche selon le contrat cible |
| `rejoindre_salon` | Client → serveur | `salon_id` |
| `quitter_salon` | Client → serveur | Objet vide |
| `pret` | Client → serveur | Objet vide |
| `salon` | Serveur → client | `salon`, état public actualisé |
| `debut_partie` | Serveur → client | Informations initiales de la partie |

`SalonPublic` contient :
- `salon_id` ;
- `mode` ;
- `statut` : `attente`, `en_cours` ou `ferme` ;
- `participants` : pseudo, disponibilité `pret`, camp facultatif (`A` ou `B`) ;
- `capacite_max` ;
- `difficulte` facultative.

La VP1/V2 autorise deux joueurs maximum, aucun spectateur et un seul salon actif par joueur. Même si le modèle de transport accepte une plage numérique plus large pour `capacite_max`, la politique du serveur limite la capacité effective à deux ; les capacités supérieures sont refusées.

Les valeurs de `mode` et `difficulte` sont des chaînes contraintes en longueur dans les modèles actuels. Leur catalogue fermé reste un travail de typage.

### 6.2. Cycle de vie

Un salon organise les participants et référence une partie associée. La création du salon crée ou réserve immédiatement sa partie ; celle-ci peut rester non démarrée pendant l'attente du second joueur.

- Un joueur n'appartient qu'à un seul salon à la fois.
- Le booléen `pret` appartient au participant.
- Un joueur prêt qui se déconnecte perd son état prêt.
- Si le propriétaire quitte un salon en attente et qu'un joueur reste, la propriété est transférée.
- Si les deux participants quittent le salon, celui-ci est fermé.
- Les salons publics, les invitations avancées et les spectateurs ne font pas partie de la cible V2.

Les opérations et transitions détaillées sont régies par `docs/development/decisions.md`. La spécification ne doit pas laisser entendre qu'un salon et une partie sont le même objet.

### 6.3. Création et lancement

Le créateur demande `creer_salon`. Le serveur vérifie la capacité, le mode, la difficulté et les autorisations. Le second joueur rejoint le salon. Le lancement est décidé par le serveur lorsque les conditions prévues sont réunies ; le client ne peut pas déclarer lui-même la partie démarrée.

Le mode triche, lorsqu'il est autorisé par la configuration serveur, est demandé à la création du salon et figé pour toute la partie. Le serveur le refuse pour un salon accueillant deux joueurs humains. Une partie triche est irréversiblement non classée.

### 6.4. `debut_partie`

Le serveur envoie `debut_partie` à chaque joueur lorsque la partie démarre. L'enveloppe porte `partie_id`. Le payload contient :
- `salon_id` ;
- `camp` du destinataire (`A` ou `B`) ;
- `catalogue` des personnages disponibles ;
- `portee_tour` ;
- `graine` de la simulation ;
- `difficulte` facultative.

Chaque entrée de catalogue contient `nom`, `cout`, `pv`, `attaque`, `vitesse`, `portee`, `fort_contre` et `faible_contre`. `cout` est un nombre fini positif ou nul et peut être décimal : il ne doit pas être arrondi. `portee_tour` est un nombre fini positif ou nul.

Le terrain est connu des deux extrémités via le module commun ; il n'est pas transmis dans `debut_partie`. Les données statiques sont envoyées une fois et ne sont pas répétées dans les snapshots.

## 7. Actions du joueur

### 7.1. Message `action`

Les actions utilisent un seul type de premier niveau : `action`. Le type précis est porté par `payload.action_type`.

La VP1.0 prend en charge `poser_personnage` :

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

Le payload contient :
- `action_id` : identifiant non vide, 64 caractères maximum ;
- `action_type` : littéral `poser_personnage` ;
- `personnage` : nom non vide, 32 caractères maximum ;
- `x`, `y` : nombres finis, entiers ou flottants stricts.

Les anciens types réseau spécifiques tels que `poser` ou `poser_personnage` au niveau de l'enveloppe ne font pas partie de la VP1.0. Ne déclarer de nouveaux `action_type` que lorsqu'ils sont réellement pris en charge.

### 7.2. Validation et application

Le serveur procède dans cet ordre :
1. validation de l'enveloppe et du payload ;
2. contrôle de l'état de connexion et de l'identité ;
3. contrôle de l'appartenance à la partie, du camp et des autorisations ;
4. contrôle de la déduplication `(joueur_id, action_id)` ;
5. mise en file de la commande ;
6. validation métier et application au début du tick suivant ;
7. mémorisation du résultat et émission de `action_result`.

L'acceptation de la mise en file ne vaut pas acceptation métier. L'énergie, la position, le personnage et les autres règles sont vérifiés au moment d'exécuter la commande, car l'état peut changer entre la réception et le tick d'application.

Les commandes d'un même tick sont appliquées dans leur ordre d'arrivée. Une commande déjà en file au moment d'une déconnexion reste en file et attend la reprise. Une commande reçue pendant la suspension est refusée.

Le client peut effectuer des contrôles préalables pour améliorer l'expérience, mais le serveur ne fait confiance à aucune position, aucun coût et aucun résultat calculé par le client.

### 7.3. `action_result`

Le serveur répond par `action_result` :

| Champ | Sens |
|---|---|
| `action_id` | Identifiant de la commande |
| `status` | `accepted` ou `rejected` |
| `applied_tick` | Tick d'application, présent si accepté |
| `reason` | Code de refus, présent si rejeté |

Pour une commande nouvelle, le résultat métier est envoyé après son exécution au tick, avant le snapshot de ce même tick. Le serveur peut répondre immédiatement lorsqu'il rejoue un résultat déjà connu, détecte un conflit d'identifiant ou refuse une commande parce que la partie est suspendue.

Le catalogue exhaustif des codes `reason` est maintenu avec les décisions et les modèles ; les codes doivent être stables. Le texte explicatif destiné à l'utilisateur ne remplace pas le code.

## 8. État de partie et synchronisation

### 8.1. `snapshot` : état complet

`snapshot` est l'unique format officiel d'état complet. L'enveloppe porte `partie_id`, `tick` et `seq`. Son `payload` est directement l'état public, sans sous-champ `etat` englobant un second objet.

Le payload contient :
- `etat` : `en_cours`, `victoire`, `defaite` ou `egalite` ;
- `mon_camp` : `A` ou `B` ;
- `energie` et `energie_max` ;
- `tours` : identifiant, camp, coordonnées, points de vie, état vivant et rayon ;
- `soldats` : identifiant, camp, nom, coordonnées, points de vie et rayon ;
- `tirs` : identifiant, départ, arrivée, durée et camp ;
- `difficulte` et `raison_fin`, facultatifs.

Les identifiants de tirs sont entiers, uniques et croissants à l'échelle d'une partie ; un tir conserve son identifiant dans les snapshots où il est présent. Les identifiants ne sont pas réutilisés après expiration.

Le snapshot contient uniquement les informations publiques nécessaires au destinataire. Il n'expose ni objets Python internes, ni jetons, ni données privées de l'autre joueur.

### 8.2. Envoi des snapshots

Un snapshot complet est envoyé :
1. au démarrage de la partie ;
2. à la reconnexion d'un joueur ;
3. en réponse à `resync_request` ;
4. après détection d'une rupture de séquence par le client.

La stratégie VP1 repose sur les snapshots complets. Il n'y a pas de journal d'événements à rejouer ni de synchronisation différentielle obligatoire. L'envoi d'un snapshot après chaque tick peut être utilisé initialement, mais la fréquence réseau reste distincte des 20 ticks par seconde de la simulation.

### 8.3. `resync_request`

Le client demande un état complet :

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

Les deux champs sont facultatifs et informatifs. Le serveur ne reconstruit pas l'état à partir d'eux ; il capture l'état courant et répond par un `snapshot` ordinaire avec un nouveau `seq`. Il n'existe pas de message serveur `resync` dédié.

Le client remplace intégralement son état local par le snapshot reçu, puis reprend la réception normale.

## 9. Événements et fin de partie

### 9.1. `game_event`

`game_event` est un message serveur associé à `partie_id` et `tick`. Son payload contient :
- `event_type` ;
- `data`, objet contenant les données de l'événement.

Les événements signalent des changements ponctuels destinés à la présentation. Ils sont traités dans l'ordre des séquences. Ils ne remplacent pas un snapshot et ne servent pas à rejouer les événements manquants après une rupture. En l'état VP1.0, `data` est un dictionnaire générique ; le typage par événement est un travail d'implémentation à compléter.

### 9.2. `partie_finished`

`partie_finished` signale la fin de la partie. L'enveloppe porte `partie_id` et le tick final. Le payload contient :
- `vainqueur` (`A`, `B` ou absent) ;
- `egalite` ;
- `statistiques` ;
- `raison`.

Les structures détaillées de statistiques et le catalogue des raisons doivent être stabilisés. Le résultat officiel est décidé par le serveur qui a exécuté la simulation, jamais par le client.

## 10. Erreurs, refus et conséquences

Trois catégories doivent être distinguées :

| Catégorie | Définition | Conséquence |
|---|---|---|
| Erreur de protocole | Message impossible à interpréter ou violation du contrat | Peut entraîner la fermeture si la violation est grave |
| Refus métier | Message valide, mais demande non autorisée ou impossible | Ne ferme pas automatiquement la connexion |
| Erreur serveur | Incident interne pendant le traitement | Traitement contrôlé et journalisation côté serveur |

`error` et `refus` sont des réponses génériques serveur. `action_result` avec `status: "rejected"` est la réponse associée à une action de jeu.

Le payload de `error` contient `code`, `message`, et éventuellement `champ` et `type_demande`. Celui de `refus` contient `code`, `message` et éventuellement `type_demande`. Les messages destinés au client ne doivent jamais contenir de trace Python, de secret ou de détail interne sensible.

Les codes de validation du désérialiseur comprennent notamment : `message_invalide`, `message_trop_gros`, `json_invalide`, `type_inconnu`, `champ_manquant`, `champ_inconnu`, `champ_invalide`, `version_incompatible` et `action_non_supportee`. Le catalogue métier comprend notamment `action_id_reutilise`, `partie_suspendue`, `salon_complet`, `capacite_non_supportee` et `triche_interdite`. La liste exhaustive et les conséquences de chaque code sont suivies dans les décisions et l'implémentation.

## 11. Sécurité et validation

La validation est effectuée à plusieurs niveaux :

1. **Transport et décodage** : taille maximale, UTF-8 et syntaxe JSON.
2. **Structure du message** : type autorisé dans le sens de communication, enveloppe et payload conformes au modèle.
3. **Contexte** : état du handshake, identité, appartenance au salon ou à la partie et autorisations.
4. **Métier** : règles du jeu, ressources, coordonnées, état de la simulation et existence des entités.

Règles minimales :
- JSON UTF-8, racine objet ;
- enveloppe `version_protocole` / `type` / `payload` obligatoire ;
- champs inconnus refusés ;
- valeurs numériques strictes et finies ;
- `NaN`, `Infinity` et `-Infinity` refusés ;
- taille maximale d'un message : 4 096 octets ;
- aucune désérialisation d'objets Python ni usage de `pickle` ;
- aucun jeton dans les snapshots ou journaux ;
- limites de débit et de connexions appliquées côté serveur ;
- les actions sont toujours validées par le serveur.

Les contraintes de validation concrètes et les fonctions de codec sont décrites dans [implementation.md](implementation.md).

## 12. Catalogue des messages VP1.0

| Sens | Types |
|---|---|
| Client → serveur | `hello`, `connexion`, `lister_salons`, `creer_salon`, `rejoindre_salon`, `quitter_salon`, `pret`, `action`, `resync_request`, `ping`, `abandonner` |
| Serveur → client | `welcome`, `refus`, `error`, `connecte`, `salons`, `salon`, `debut_partie`, `action_result`, `snapshot`, `game_event`, `partie_finished`, `pong` |

Ce catalogue est celui des registres de modèles VP1.0. La présence d'un type dans le registre ne signifie pas que tous les parcours produit qui pourraient l'utiliser sont ouverts : les règles d'accès, notamment la découverte des salons, restent limitées par les décisions V2.

## 13. Décisions et sujets à suivre

Les décisions de cycle de vie, de reprise, de déduplication, de salons, de résultats et de mode triche sont consignées dans `docs/development/decisions.md`. Leur réalisation et leur couverture de tests sont suivies dans `docs/development/status.md`.

Les points de typage à compléter comprennent :
- valeurs fermées de `mode` et `difficulte` ;
- modèles spécifiques pour `game_event.data` ;
- structure de `partie_finished.statistiques` ;
- catalogue stable de `reason` ;
- éventuel champ de demande du mode triche dans `creer_salon`, aligné avec la décision d'autorisation serveur.

Les détails de synchronisation entre le thread de simulation et la boucle `asyncio` relèvent d'une exploration technologique séparée et ne font pas partie du contrat des messages.

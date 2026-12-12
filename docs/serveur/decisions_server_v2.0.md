Architecture volontairement minimaliste : **un serveur autoritaire, des connexions éphémères, des joueurs persistants pendant leur délai de reprise, et un état de partie qui survit aux connexions.**



# **1. Les décisions d'architecture du serveur**


| Sujet           | Décision                            |
| --------------- | ----------------------------------- |
| Protocole       | V1.0 exclusivement                  |
| Transport       | WebSocket                           |
| Format          | JSON                                |
| Validation      | Pydantic strict                     |
| Identité        | Identifiant stable de joueur        |
| Connexion       | Objet éphémère lié à un WebSocket   |
| Reconnexion     | Jeton de reprise                    |
| Présence        | Par joueur                          |
| Salon           | Indépendant de la partie            |
| Disponibilité   | Booléen `pret` par joueur           |
| Séquences       | Compteur serveur par connexion      |
| Simulation      | Tick indépendant des séquences      |
| Actions         | Identifiant unique et déduplication |
| Synchronisation | Snapshot complet                    |
| Stockage        | Mémoire du processus serveur        |

Pas de Redis, pas de base de données, pas de broker, pas de protocole supplémentaire.
Le serveur est le seul à décider de l'état réel du jeu.

# **2. Cycle de vie des joueurs et des connexions**

Il faut distinguer quatre notions.

## **Joueur**

Le joueur est l'identité logique.

Il possède :
- `joueur_id` : identifiant stable.
- `pseudo`.
- `jeton_reprise`.
- `connexion_id` : connexion actuellement associée, éventuellement absente.
- `salon_id` : salon auquel il appartient, éventuellement absent.
- `etat_presence` : connecté ou déconnecté.

Le joueur existe indépendamment de sa connexion.

## **Connexion**

Une connexion représente un WebSocket ouvert.

Elle possède :
- `connexion_id`.
- La socket WebSocket.
- L'état du handshake.
- Le compteur `seq_sortant`.
- Le joueur associé, une fois identifié.

Elle est détruite à la fermeture de la socket.

## **Salon**

Le salon organise les participants avant le démarrage de la partie.
Chaque participant possède son propre booléen `pret`.

Les états du salon deviennent :

```
class StatutSalon(StrEnum):    ATTENTE = "attente"    EN_COURS = "en_cours"    FERME = "ferme"
```

Il n'y a plus d'état `PRET` ou `EN_PREPARATION`.
Le démarrage est une transition déclenchée par les conditions de disponibilité des joueurs.

## **Partie**

La partie possède son propre cycle de vie et survit à la fermeture d'une connexion.

Elle conserve :
- L'état du moteur de jeu.
- Les joueurs et leurs camps.
- Le tick courant.
- Les résultats des actions déjà traitées.
- L'état de présence de chaque joueur.

**Les quatre objets sont indépendants**

**Joueur**

Identité et jeton de reprise

**Connexion**
WebSocket temporaire, éventuellement absent

**Salon**
Organisation des joueurs

**Partie**
État du jeu indépendant

Une même identité joueur peut donc traverser plusieurs connexions sans changer d'identité.

# **3. Cycle de vie d'une connexion**

Quatre états :

```
EN_ATTENTE
    |
    | hello valide
    v
PROTOCOLE_ACCEPTE
    |
    | connexion valide
    v
IDENTIFIEE
    |
    | fermeture WebSocket
    v
FERMEE
```

Les règles sont les suivantes :

1. À l'ouverture du WebSocket, le serveur attend `hello`.
2. Aucun autre message client n'est accepté avant `hello`.
3. Le serveur compare la version du protocole à `1.0`.
4. Il répond `welcome` avec `version_acceptee = true` ou `false`.
5. En cas de refus, il ferme la connexion.
6. Après acceptation, le client envoie `connexion`.
7. Le serveur crée ou retrouve le joueur.
8. Le serveur envoie `connecte`.
9. Les commandes applicatives deviennent autorisées.

Le message `welcome` ne signifie donc pas que le joueur est connecté. Il signifie uniquement que les deux extrémités parlent le même protocole.

**Règle importante :** le serveur ne doit jamais déduire l'identité du joueur du WebSocket ou du pseudo. L'identité provient exclusivement de la création du joueur ou du jeton de reprise valide.

# **4. Handshake : contrat définitif**

Je conserverais les quatre messages déjà prévus :

```
Client                         Serveur

hello             ----------->
                  <----------- welcome

connexion         ----------->
                  <----------- connecte
```

### `hello`

Le client envoie :

- `version_protocole` dans l'enveloppe.
- `version_client` dans le payload.

Le serveur vérifie la version du protocole.

### `welcome`

Le serveur renvoie :

- `version_serveur`.
- `version_acceptee`.

En cas de version incompatible, `version_acceptee = false`, puis fermeture.

### `connexion`

Le client envoie :

- `pseudo`.
- `jeton_reprise`, éventuellement absent.

Deux cas :

- Sans jeton : création d'un nouveau joueur.
- Avec jeton valide : reprise du joueur correspondant.

### `connecte`

Le serveur renvoie :

- Le profil du joueur.
- Un nouveau jeton de reprise.

Le jeton précédent est immédiatement invalidé.

En cas de jeton invalide ou expiré, le serveur renvoie un `refus` et ferme la connexion. Il ne crée surtout pas un nouveau joueur silencieusement : cela éviterait qu'une tentative de reconnexion ratée fasse perdre au client son identité précédente.

# **5. Reconnexion : règles définitives**

Délai initial de **60 secondes**, configurable côté serveur.
C'est une valeur de départ raisonnable, pas une contrainte du protocole.

## **À la déconnexion**

Quand le WebSocket disparaît :

1. La connexion est fermée et détruite.
2. Le joueur passe à `DECONNECTE`.
3. Son jeton reste valide pendant 60 secondes.
4. Son emplacement dans le salon ou la partie est conservé.
5. Le serveur démarre le délai de reprise.

Une déconnexion n'est donc jamais assimilée immédiatement à un abandon.

## **Si le joueur revient dans les 60 secondes**

1. Il ouvre un nouveau WebSocket.
2. Il effectue le handshake.
3. Il présente son jeton de reprise.
4. Le serveur retrouve son joueur.
5. Le serveur invalide l'ancien jeton et en génère un nouveau.
6. Il associe le joueur à la nouvelle connexion.
7. Il envoie `connecte`.
8. Il envoie un snapshot complet si le joueur est dans une partie.

La reprise ne crée ni nouveau joueur, ni nouveau salon, ni nouvelle partie.

## **Si deux connexions utilisent le même jeton**

Règle simple :

**La dernière connexion authentifiée remplace la précédente.**

Le serveur ferme l'ancien WebSocket avant de poursuivre la nouvelle connexion.
Le jeton étant renouvelé immédiatement, une seconde tentative avec l'ancien jeton échoue.

L'atomicité est assurée par :
1. Le serveur vérifie le jeton.
2. Il invalide atomiquement le jeton présenté.
3. Il génère un nouveau jeton.
4. Il ferme l'ancienne connexion éventuellement active.
5. Il associe la nouvelle connexion à la session.
6. Il confirme avec connecte.
En cas de deux tentatives simultanées avec le même jeton, une seule peut réussir. L'autre reçoit un refus.

Cela empêche deux connexions de prendre possession simultanément de la même session.

## **Si le délai expire**

Le serveur applique les règles suivantes :

| Situation                       | Comportement        |
| ------------------------------- | ------------------- |
| Joueur dans un salon en attente | Retrait du salon    |
| Joueur dans une partie solo     | Partie abandonnée   |
| Joueur dans une partie duel     | Défaite par abandon |
| Partie déjà terminée            | Nettoyage normal    |

Le délai `ttl_abandon_secondes` reste distinct du délai de reconnexion.

On garde 300 secondes de conservation d'une partie abandonnée avant nettoyage, avec une valeur configurable.

## **Déconnexion pendant une partie : faut-il suspendre le jeu ?**

On suspend la simulation dès qu'un joueur humain est déconnecté.

- Le tick de jeu est suspendu.
- Aucune action de joueur n'est traitée.
- L'état de la partie est conservé.
- À la reconnexion, un snapshot est envoyé et la simulation reprend.
- À l'expiration des 60 secondes, la partie est terminée par abandon.

Cela évite qu'un joueur soit pénalisé par une coupure réseau.

Pour une partie solo, le même principe s'applique : l'IA et la simulation sont suspendues.

# **6. Séquences : règles définitives**


## seq: ordre des messages serveur**

- Chaque connexion possède son propre compteur.
- Le premier message serveur porte `seq = 1`.
- Chaque message serveur suivant incrémente le compteur de 1.
- Le compteur est réinitialisé à 0 à chaque nouvelle connexion.
- Les messages client ne portent jamais `seq`.

Exemple :

```
Connexion 1 :
welcome       seq=1
connecte      seq=2
salons        seq=3
snapshot      seq=4

Déconnexion

Connexion 2 :
welcome       seq=1
connecte      seq=2
snapshot      seq=3   (resynchronisation)
```

Le compteur est strictement local à la connexion.

Il n'a pas besoin d'être conservé dans le joueur ou dans la partie.

## tick: temps logique du jeu**

- Le tick appartient à la partie.
- Il augmente selon la simulation.
- Il est indépendant des connexions.
- Il n'est jamais réinitialisé lors d'une reconnexion.
- Les messages relatifs à l'état du jeu portent le tick correspondant.

Un message `ping` ou `pong`, par exemple, n'a pas besoin de tick.

## **Détection d'une perte de message**

Le client conserve la dernière séquence reçue.

Si le prochain message attendu est `seq=15` et qu'il reçoit `seq=17`, il détecte une rupture.

Il ignore les messages dont la séquence est inférieure ou égale à la dernière séquence traitée.

Il demande alors une resynchronisation.

# **7. Actions : déduplication définitive**

On mémorise les identifiants d'actions traités et retourner le résultat initial en cas de répétition.

Chaque action comporte :

```
{
  "action_id": "identifiant-unique",
  "action_type": "poser_personnage",
  "personnage": "soldat",
  "x": 120,
  "y": 240
}
```

Le serveur maintient un registre par partie :

```
resultats_actions: dict[str, ActionResult]
```

En pratique, il est préférable de le rattacher à l'identité du joueur, pour éviter qu'un même identifiant utilisé par deux joueurs ne crée une collision.

La clé logique sera donc :

```
(joueur_id, action_id)
```

Le traitement suit cette logique :

1. L'action arrive.
2. Le serveur cherche `(joueur_id, action_id)`.
3. Si l'identifiant existe, il renvoie le résultat initial.
4. Sinon, il valide l'action.
5. Il l'exécute ou la rejette.
6. Il mémorise le résultat.
7. Il envoie `action_result`.

Le résultat est mémorisé même en cas de rejet.

**Une même action ne doit jamais être exécutée deux fois.**

Si un identifiant déjà utilisé arrive avec un contenu différent, le serveur renvoie une erreur `action_id_reutilise` sans exécuter la nouvelle action.
Le registre reste en mémoire pendant toute la durée de vie de la partie. Il est supprimé au nettoyage de celle-ci.
Il n'est pas nécessaire de conserver indéfiniment tous les résultats dans une base de données.

# **8. Synchronisation : règles définitives**

Synchronisation par snapshot complet, sans historique complexe des événements.

## **Quand envoyer un snapshot ?**

Dans quatre situations :

1. Au démarrage d'une partie.
2. À la reconnexion d'un joueur.
3. À la demande explicite du client (`resync_request`).
4. Lorsqu'une rupture de séquence est détectée.

Le snapshot contient l'état complet nécessaire pour reconstruire l'affichage du jeu.

Il ne contient jamais :

- Les jetons de reprise.
- Les informations privées d'un autre joueur.
- Les données internes du serveur qui ne concernent pas le client.

## **Quand envoyer un événement ?**

Lorsqu'un changement de jeu intervient normalement, le serveur peut envoyer un `game_event`.
Le client applique les événements dans l'ordre des séquences.
Les événements ne sont pas un mécanisme de rattrapage : ils servent à actualiser normalement l'affichage.

## **Comment demander une resynchronisation ?**

Le client envoie :

```
{
  "version_protocole": "1.0",
  "type": "resync_request",
  "partie_id": "partie-123",
  "payload": {
    "dernier_tick_recu": 125,
    "derniere_seq_recue": 42
  }
}
```

Le serveur ignore ces valeurs pour reconstruire l'état : elles sont uniquement informatives.

Il ne répond pas avec :

```
resync
```

En effet, le serveur n'a pas besoin d'un message resync supplémentaire pour transporter l'état.
Il utilise snapshop !

Les règles sont :
- snapshot : transmission d'un état complet, quelle que soit la raison.
- resync_request : demande client d'un nouvel état complet.
- game_event : notification d'un changement normal.
- Aucun rejeu des événements manquants.
On utilise ainsi un seul format de données pour tous les snapshots.

## **Règle importante concernant les séquences**

Le serveur attribue au `snapshot` de resynchronisation une nouvelle séquence normale dans la connexion courante.

Le client remplace son état local, puis reprend le traitement des messages suivants.

Il ne faut pas chercher à rejouer tous les événements perdus.

**Cette approche évite de développer un système de journalisation et de rejeu des événements.**

**Stratégie de synchronisation**

1. Le client détecte une rupture ou reprend une connexion.
2. Il demande une resynchronisation si nécessaire.
3. Le serveur prend une photographie de l'état courant.
4. Il transmet un `snapshot` avec le tick courant.
5. Le client remplace intégralement son état local.
6. La réception normale des événements reprend.

# **9. Modifications à apporter aux modèles V1.0**

Ajustements nécessaires pour rendre le contrat cohérent avec ces décisions.

| Élément existant           | Modification                                 |
| -------------------------- | -------------------------------------------- |
| `HelloPayload`           | Conserver `version_client`, sans capacités   |
| `WelcomePayload`         | Conserver les deux champs actuels            |
| `ProfilJoueur`           | Utiliser `joueur_id` plutôt que `session_id` |
| `ParticipantSalon`       | Conserver `pret`                             |
| `SalonPublic.statut`     | Supprimer `en_preparation`                   |
| `Pret`                   | Conserver                                    |
| `Action`                 | Conserver `action_id` obligatoire            |
| `ActionResult`           | Conserver, résultat mémorisé                 |
| `Snapshot` et `Resync` | Conserver                                    |
| `ResyncRequest`          | Conserver les deux informations indicatives  |
| `EnveloppeServeur.seq`   | Conserver l'obligation                       |
| Messages historiques       | Supprimer les anciens modèles et adaptateurs |

Deux précisions supplémentaires :

**1. Identifiant de joueur**

`session_id` dans `ProfilJoueur` est ambigu : il peut être compris comme l'identifiant d'une connexion ou d'une session temporaire.

A remplacer par `joueur_id`, stable entre les reconnexions.

**2. Statuts du salon**

```
Literal["attente", "en_cours", "ferme"]
```

Le booléen `pret` appartient exclusivement au participant.
Le salon passe à `en_cours` quand les conditions de démarrage sont remplies.

## **10. Architecture serveur résultante**

```
src/aiematour/server/
    transport_websocket.py
    gestionnaire_connexions.py
    gestionnaire_salons.py
    game_manager.py
```

Le codec et les modèles restent dans `commun`.

Pas besoin de créer séparément un `serializer.py` et un `deserializer.py` : `commun/protocole.py` remplit déjà cette fonction.

Les responsabilités :

| Module                       | Responsabilité                       |
| ---------------------------- | ------------------------------------ |
| `transport_websocket.py`     | WebSocket, réception et émission     |
| `gestionnaire_connexions.py` | Handshake, joueurs, jetons, présence |
| `gestionnaire_salons.py`     | Salons, participants, disponibilité  |
| `game_manager.py`    | Parties, actions, ticks, snapshots   |

Le gestionnaire de connexions orchestre les interactions entre les trois autres gestionnaires.

Le moteur de jeu reste indépendant.

# **11. Ordre d'implémentation révisé**

En six sous-étapes :

1. **4.0 — Gel du protocole V1.0**
   - Supprimer le protocole historique.
   - Harmoniser les modèles.
   - Ajouter les tests du contrat.
   - Définir les états et les transitions.
2. **4.1 — Transport WebSocket**
   - Serveur minimal.
   - Plusieurs connexions simultanées.
   - Encodage et décodage JSON.
   - Limites de taille et de connexions.
3. **4.2 — Handshake et identité**
   - `hello` / `welcome`.
   - `connexion` / `connecte`.
   - Création des joueurs.
   - Gestion des jetons.
4. **4.3 — Présence et reconnexion**
   - Déconnexion.
   - Expiration.
   - Reprise.
   - Remplacement d'une ancienne connexion.
   - Tests de reconnexion.
5. **4.4 — Salons**
   - Création.
   - Liste.
   - Rejoindre.
   - Quitter.
   - Disponibilité individuelle.
6. **4.5 — Parties**
   - Démarrage solo et duel.
   - Actions.
   - Déduplication.
   - Tick.
   - Événements.
   - Snapshots.
7. **4.6 — Résilience et synchronisation**
   - Resynchronisation.
   - Reconnexion en cours de partie.
   - Suspension.
   - Abandon.
   - Nettoyage.

# **12. Les tests qui devront valider ces choix**

On fixe les tests d'intégration comme critères d'acceptation :

**Critères d'acceptation**

0/14

Deux clients peuvent effectuer le handshake et recevoir deux identités distinctes.

Un client avec une version incompatible est refusé.

Un joueur peut se déconnecter et reprendre son identité avec son jeton.

Un ancien jeton ne peut plus être utilisé après renouvellement.

Une nouvelle connexion remplace l'ancienne connexion du même joueur.

Un joueur déconnecté conserve temporairement sa place dans son salon.

Un joueur déconnecté pendant une partie provoque sa suspension.

La reconnexion reprend la partie au même tick logique.

Une action répétée renvoie le résultat initial sans être exécutée deux fois.

Un action_id réutilisé avec un contenu différent est rejeté.

Une rupture de seq déclenche une resynchronisation.

Un snapshot permet de reconstruire intégralement l'état de la partie.

L'expiration du délai de reprise provoque le traitement prévu pour le salon ou la partie.

Le serveur ne transmet jamais un jeton de reprise dans un snapshot.


Le protocole présente plusieurs avantages :

- Pas de journal d'événements à conserver.
- Pas de rejeu complexe après reconnexion.
- Pas de synchronisation différentielle.
- Pas de session réseau persistante.
- Pas de dépendance à une infrastructure externe.
- Pas de confusion entre identité, connexion, salon et partie.

Il reste une seule précaution technique importante : le codec actuel accepte encore les messages historiques sans enveloppe V1. Il faudra supprimer explicitement cette possibilité, et faire en sorte que tous les chemins de réception et d'émission utilisent la validation V1.0 avec une direction obligatoire.


Il faut injecter ces choix dans `docs/serveur/mise_en_place_serveur.md`, puis aligner `messages.py` et `protocole.py` sur ce document, sans laisser subsister de compatibilité historique.
# Décisions de protocole et d'architecture du serveur (V2.0)

- **Statut :** Référence (règles définitives ; le code V1.0 de `messages.py` et `protocole.py` les applique, le serveur réseau reste à construire)
- **Domaine :** Protocole
- **Dernière vérification :** 2026-12-12
- **Documents associés :** `protocol/specification.md` (enveloppe et messages), `protocol/implementation.md` (modèles et codec), `server/architecture.md` (composants), `server/lobby_manager.md` (salons), `development/status.md` (sujets encore ouverts), `archive/protocol_decisions_v1.0.md` (principes de départ)
- **Remplace :** l'ancien `mise_en_place_serveur.md` (fusionné ici en D4)

Architecture volontairement minimaliste : **un serveur autoritaire, des connexions éphémères, des joueurs persistants pendant leur délai de reprise, et un état de partie qui survit aux connexions.**

Pas de Redis, pas de base de données, pas de broker, pas de protocole supplémentaire. Le serveur est le seul à décider de l'état réel du jeu. Tout est en mémoire du processus.

## 1. Décisions d'architecture

| Sujet | Décision |
|---|---|
| Protocole | V1.0 exclusivement |
| Transport | WebSocket |
| Format | JSON |
| Validation | Pydantic strict |
| Identité | Identifiant stable de joueur |
| Connexion | Objet éphémère lié à un WebSocket |
| Reconnexion | Jeton de reprise |
| Présence | Par joueur |
| Salon | Indépendant de la partie |
| Disponibilité | Booléen `pret` par joueur |
| Séquences | Compteur serveur par connexion |
| Simulation | Tick indépendant des séquences |
| Actions | Identifiant unique et déduplication |
| Synchronisation | Snapshot complet |
| Stockage | Mémoire du processus serveur |

## 2. Les quatre objets indépendants

Il faut distinguer strictement quatre notions, qui ne doivent jamais être confondues.

### Joueur

L'identité logique. Il existe indépendamment de sa connexion.

- `joueur_id` : identifiant stable
- `pseudo`
- `jeton_reprise`
- `connexion_id` : connexion actuellement associée (éventuellement absente)
- `salon_id` : salon auquel il appartient (éventuellement absent)
- `etat_presence` : connecté ou déconnecté

### Connexion

Un WebSocket ouvert. Elle est détruite à la fermeture de la socket.

- `connexion_id`
- la socket WebSocket
- l'état du handshake
- le compteur `seq_sortant`
- le joueur associé, une fois identifié

### Salon

Il organise les participants avant le démarrage de la partie. Chaque participant possède son propre booléen `pret`.

États du salon :

```python
class StatutSalon(StrEnum):
    ATTENTE = "attente"
    EN_COURS = "en_cours"
    FERME = "ferme"
```

Opérations : `creer_salon`, `lister_salons`, `rejoindre_salon`, `quitter_salon`, `pret`, démarrage automatique lorsque les conditions sont réunies.

Règles :

- le gestionnaire de salons est indépendant du gestionnaire de parties ; le salon organise les joueurs, la partie porte l'état du jeu ;
- un joueur n'appartient qu'à un seul salon à la fois ;
- le booléen `pret` appartient exclusivement au participant ;
- le salon passe à `en_cours` quand les conditions de démarrage sont remplies ;
- un salon peut exister sans partie démarrée.

Il n'y a plus d'état `PRET` ou `EN_PREPARATION`. Le démarrage est une transition déclenchée par les conditions de disponibilité des joueurs. Détail des opérations : `server/lobby_manager.md`.

### Partie

L'exécution de la simulation. Elle possède son propre cycle de vie et survit à la fermeture d'une connexion.

Elle conserve :

- l'état du moteur de jeu ;
- les joueurs et leurs camps ;
- le tick courant ;
- les résultats des actions déjà traitées ;
- l'état de présence de chaque joueur.

Une même identité joueur peut donc traverser plusieurs connexions sans changer d'identité.

## 3. Cycle de vie d'une connexion

```text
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

Règles :

1. À l'ouverture du WebSocket, le serveur attend `hello`.
2. Aucun autre message client n'est accepté avant `hello`.
3. Le serveur compare la version du protocole à `1.0`.
4. Il répond `welcome` avec `version_acceptee = true` ou `false`.
5. En cas de refus, il ferme la connexion.
6. Après acceptation, le client envoie `connexion`.
7. Le serveur crée ou retrouve le joueur.
8. Le serveur envoie `connecte`.
9. Les commandes applicatives deviennent autorisées.

Le message `welcome` ne signifie **pas** que le joueur est connecté. Il signifie uniquement que les deux extrémités parlent le même protocole.

**Règle importante :** le serveur ne doit jamais déduire l'identité du joueur du WebSocket ou du pseudo. L'identité provient exclusivement de la création du joueur ou d'un jeton de reprise valide.

## 4. Handshake : contrat définitif

```text
Client                         Serveur

hello             ----------->
                  <----------- welcome

connexion         ----------->
                  <----------- connecte
```

### `hello`

Le client envoie :

- `version_protocole` dans l'enveloppe ;
- `version_client` dans le payload (pas de capacités).

Le serveur vérifie la version du protocole.

### `welcome`

Le serveur renvoie :

- `version_serveur` ;
- `version_acceptee`.

En cas de version incompatible : `version_acceptee = false`, puis fermeture.

### `connexion`

Le client envoie :

- `pseudo` ;
- `jeton_reprise` (éventuellement absent).

Deux cas :

- sans jeton : création d'un nouveau joueur ;
- avec jeton valide : reprise du joueur correspondant.

### `connecte`

Le serveur renvoie :

- le profil du joueur ;
- un **nouveau** jeton de reprise.

Le jeton précédent est immédiatement invalidé.

En cas de jeton invalide ou expiré, le serveur renvoie un `refus` et ferme la connexion. Il ne crée **surtout pas** un nouveau joueur silencieusement : cela ferait perdre au client son identité précédente après une tentative de reconnexion ratée.

## 5. Jetons, délais et reconnexion

### Jeton de reprise

- Généré par le serveur de façon cryptographiquement sûre.
- Associé à un joueur.
- Jamais envoyé dans un snapshot.
- Renouvelé après chaque reconnexion réussie.
- Invalidé immédiatement après usage réussi, à la fin de la partie ou après expiration.

Propriétés complémentaires proposées, non tranchées (`development/status.md` n° 5) : le jeton serait aussi associé à une partie et à un camp précis, limité aux opérations nécessaires à cette partie, et stocké côté serveur sous une forme permettant de le vérifier et de le révoquer.

### Délais

| Délai | Valeur initiale | Fonction |
|---|---|---|
| `delai_reconnexion` | 60 secondes | Temps laissé au joueur pour revenir |
| `ttl_abandon_secondes` | 300 secondes | Durée de conservation d'une partie abandonnée avant nettoyage |

Ces deux mécanismes n'ont pas la même finalité : le premier concerne la présence d'un joueur, le second le nettoyage des ressources d'une partie. Les valeurs sont des valeurs de départ configurables côté serveur, pas des contraintes du protocole.

### À la déconnexion

Quand le WebSocket disparaît :

1. La connexion est fermée et détruite.
2. Le joueur passe à `DECONNECTE`.
3. Son jeton reste valide pendant le délai de reconnexion.
4. Son emplacement dans le salon ou la partie est conservé.
5. Le serveur démarre le délai de reprise.

Une déconnexion n'est **jamais** assimilée immédiatement à un abandon.

### Si le joueur revient dans le délai

1. Il ouvre un nouveau WebSocket.
2. Il effectue le handshake.
3. Il présente son jeton de reprise.
4. Le serveur retrouve son joueur.
5. Le serveur invalide l'ancien jeton et en génère un nouveau.
6. Il associe le joueur à la nouvelle connexion.
7. Il envoie `connecte`.
8. Il envoie un snapshot complet si le joueur est dans une partie.

La reprise ne crée ni nouveau joueur, ni nouveau salon, ni nouvelle partie.

### Si deux connexions utilisent le même jeton

**La dernière connexion authentifiée remplace la précédente.**

Séquence atomique :

1. Le serveur vérifie le jeton.
2. Il invalide atomiquement le jeton présenté.
3. Il génère un nouveau jeton.
4. Il ferme l'ancienne connexion éventuellement active.
5. Il associe la nouvelle connexion à la session.
6. Il confirme avec `connecte`.

En cas de deux tentatives simultanées avec le même jeton, une seule peut réussir. L'autre reçoit un refus. Cela empêche deux connexions de prendre possession simultanément de la même session.

### Si le délai expire

| Situation | Comportement |
|---|---|
| Joueur dans un salon en attente | Retrait du salon |
| Joueur dans une partie solo | Partie abandonnée |
| Joueur dans une partie duel | Défaite par abandon |
| Partie déjà terminée | Nettoyage normal |

### Suspension de la simulation

On suspend la simulation dès qu'un joueur humain est déconnecté :

- le tick de jeu est suspendu ;
- aucune action de joueur n'est traitée ;
- l'état de la partie est conservé ;
- à la reconnexion, un snapshot est envoyé et la simulation reprend ;
- à l'expiration du délai, la partie est terminée par abandon.

Cela évite qu'un joueur soit pénalisé par une coupure réseau. Pour une partie solo, le même principe s'applique : l'IA et la simulation sont suspendues.

Le suivi de présence est **par joueur**, jamais uniquement à partir d'une activité de session globale.

> **Écart à résoudre.** `GestionnaireParties` laisse tourner la simulation 10 secondes après la déconnexion (`pause_sans_connexion_secondes`) au lieu de la suspendre immédiatement (`development/status.md` n° 11).

## 6. Séquences et ticks

### `seq` : ordre des messages serveur

- Chaque connexion possède son propre compteur.
- Le premier message serveur porte `seq = 1`.
- Chaque message serveur suivant incrémente le compteur de 1.
- Le compteur est réinitialisé à chaque nouvelle connexion.
- Les messages client ne portent jamais `seq`.
- Tous les messages serveur portent `seq`, sans exception.

Exemple :

```text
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

Le compteur est strictement local à la connexion : il n'a pas besoin d'être conservé dans le joueur ou dans la partie.

### `tick` : temps logique du jeu

- Le tick appartient à la partie.
- Il augmente selon la simulation.
- Il est indépendant des connexions.
- Il n'est jamais réinitialisé lors d'une reconnexion.
- Les messages relatifs à l'état du jeu portent le tick correspondant. Un `ping` ou un `pong`, par exemple, n'en a pas besoin.

### Détection d'une perte de message

Le client conserve la dernière séquence reçue. Si le prochain message attendu est `seq=15` et qu'il reçoit `seq=17`, il détecte une rupture, ignore les messages dont la séquence est inférieure ou égale à la dernière séquence traitée, et demande une resynchronisation.

## 7. Actions : déduplication

On mémorise les identifiants d'actions traités et on retourne le résultat initial en cas de répétition.

Chaque action comporte :

```json
{
  "action_id": "identifiant-unique",
  "action_type": "poser_personnage",
  "personnage": "soldat",
  "x": 120,
  "y": 240
}
```

Le serveur maintient un registre par partie. Pour éviter qu'un même identifiant utilisé par deux joueurs ne crée une collision, il est rattaché à l'identité du joueur : la clé logique est `(joueur_id, action_id)`.

Traitement :

1. L'action arrive.
2. Le serveur cherche `(joueur_id, action_id)`.
3. Si l'identifiant existe, il renvoie le résultat initial, sans réexécution.
4. Sinon, il valide l'action.
5. Il l'exécute ou la rejette.
6. Il mémorise le résultat, même en cas de rejet.
7. Il envoie `action_result`.

**Une même action ne doit jamais être exécutée deux fois.** Si un identifiant déjà utilisé arrive avec un contenu différent, le serveur renvoie une erreur `action_id_reutilise` sans exécuter la nouvelle action.

Le registre reste en mémoire pendant toute la durée de vie de la partie et est supprimé à son nettoyage. Il n'est pas nécessaire de conserver indéfiniment les résultats dans une base de données.

## 8. Synchronisation

Stratégie : snapshot complet uniquement. Pas de journal d'événements, pas de rejeu, pas de synchronisation différentielle.

### Quand envoyer un snapshot

1. Au démarrage d'une partie.
2. À la reconnexion d'un joueur.
3. À la demande explicite du client (`resync_request`).
4. Lorsqu'une rupture de séquence est détectée.

Le snapshot contient l'état complet nécessaire pour reconstruire l'affichage. Il ne contient jamais :

- les jetons de reprise ;
- les informations privées d'un autre joueur ;
- les données internes du serveur qui ne concernent pas le client.

### Quand envoyer un événement

Lorsqu'un changement de jeu intervient normalement, le serveur peut envoyer un `game_event`. Le client applique les événements dans l'ordre des séquences. Les événements ne sont pas un mécanisme de rattrapage : ils servent à actualiser normalement l'affichage.

### Demande de resynchronisation

Le client envoie :

```json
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

Le serveur ignore ces valeurs pour reconstruire l'état : elles sont uniquement informatives. Il répond par un `snapshot`. **Il n'existe pas de message `resync`** : un seul format de données sert pour tous les snapshots.

Les rôles des messages :

- `snapshot` : transmission d'un état complet, quelle que soit la raison ;
- `resync_request` : demande du client d'un nouvel état complet ;
- `game_event` : notification d'un changement normal ;
- aucun rejeu des événements manquants.

Le serveur attribue au `snapshot` de resynchronisation une nouvelle séquence normale dans la connexion courante.

Déroulement :

1. Le client détecte une rupture ou reprend une connexion.
2. Il demande une resynchronisation si nécessaire.
3. Le serveur prend une photographie de l'état courant.
4. Il transmet un `snapshot` avec le tick courant.
5. Le client remplace intégralement son état local.
6. La réception normale des événements reprend.

## 9. Critères d'acceptation

Ces tests d'intégration valident les décisions ci-dessus. Aucun n'est écrit à ce jour, faute de transport réseau (`server/architecture.md` §17).

1. Deux clients peuvent effectuer le handshake et recevoir deux identités distinctes.
2. Un client avec une version incompatible est refusé.
3. Un joueur peut se déconnecter et reprendre son identité avec son jeton.
4. Un ancien jeton ne peut plus être utilisé après renouvellement.
5. Une nouvelle connexion remplace l'ancienne connexion du même joueur.
6. Un joueur déconnecté conserve temporairement sa place dans son salon.
7. Un joueur déconnecté pendant une partie provoque sa suspension.
8. La reconnexion reprend la partie au même tick logique.
9. Une action répétée renvoie le résultat initial sans être exécutée deux fois.
10. Un `action_id` réutilisé avec un contenu différent est rejeté.
11. Une rupture de `seq` déclenche une resynchronisation.
12. Un snapshot permet de reconstruire intégralement l'état de la partie.
13. L'expiration du délai de reprise provoque le traitement prévu pour le salon ou la partie.
14. Le serveur ne transmet jamais un jeton de reprise dans un snapshot.

## 10. Précautions

- Limiter le nombre de connexions, la taille et la fréquence des messages dès le départ.
- Valider strictement toutes les actions côté serveur.
- Utiliser `wss://` ou un réseau de confiance hors du réseau local.
- Aucune compatibilité avec les messages historiques sans enveloppe V1.0.
- Tous les chemins de réception et d'émission utilisent la validation V1.0 avec direction obligatoire.

## 11. État par rapport au code

Les décisions sur les modèles V1.0 sont appliquées dans `commun/messages.py` et `commun/protocole.py` :

| Décision | État |
|---|---|
| `ProfilJoueur` utilise `joueur_id` (et non `session_id`) | Fait |
| `SalonPublic.statut` limité à `attente`, `en_cours`, `ferme` | Fait |
| `Hello` : `version_client` seul, sans capacités ; `Welcome` : `version_serveur`, `version_acceptee` | Fait |
| `ParticipantSalon.pret` ; message `Pret` | Fait |
| `Action.action_id` obligatoire ; `ActionResult` | Fait |
| `ResyncRequest` avec `dernier_tick_recu` et `derniere_seq_recue` indicatifs ; pas de message `Resync` | Fait |
| `EnveloppeServeur.seq` obligatoire, `seq` interdit côté client | Fait |
| Messages historiques supprimés, direction obligatoire du codec | Fait |
| Transport WebSocket, handshake, jetons, salons, reconnexion | À construire (étape 3 de `development/roadmap.md`) |

Ordre d'implémentation : voir `development/roadmap.md`. L'ancienne sous-étape 4.0 (gel du protocole) correspond à l'étape 2 et les sous-étapes 4.1 à 4.6 à l'étape 3.

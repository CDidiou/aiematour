# Étape 4 : mise en place du serveur

**L'étape 4 est la plus importante du point de vue architectural.** Elle transforme le protocole JSON, déjà capable de décrire et valider des messages, en un véritable serveur multijoueur autoritaire.

L'architecture retenue est volontairement minimaliste :

> Un serveur autoritaire, des connexions éphémères, des joueurs persistants pendant leur délai de reprise, et un état de partie qui survit aux connexions.

Pas de Redis, pas de base de données, pas de broker, pas de protocole supplémentaire. Le serveur est le seul à décider de l'état réel du jeu. Tout est en mémoire du processus.

---

## 1. Décisions d'architecture

| Sujet           | Décision                            |
|-----------------|-------------------------------------|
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

---

## 2. Les quatre objets indépendants

Il faut distinguer strictement quatre notions. Elles ne doivent jamais être confondues.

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
- La socket WebSocket
- L'état du handshake
- Le compteur `seq_sortant`
- Le joueur associé, une fois identifié

### Salon

Organise les participants avant le démarrage de la partie. Chaque participant possède son propre booléen `pret`.

États du salon :

```python
class StatutSalon(StrEnum):
    ATTENTE = "attente"
    EN_COURS = "en_cours"
    FERME = "ferme"
```

Il n'y a plus d'état `PRET` ou `EN_PREPARATION`. Le démarrage est une transition déclenchée par les conditions de disponibilité des joueurs.

### Partie

Exécution de la simulation. Elle survit à la fermeture d'une connexion.

Elle conserve :

- L'état du moteur de jeu
- Les joueurs et leurs camps
- Le tick courant
- Les résultats des actions déjà traitées
- L'état de présence de chaque joueur

Une même identité joueur peut traverser plusieurs connexions sans changer d'identité.

---

## 3. Transport WebSocket

À implémenter en premier.

Avantages :

- Communication bidirectionnelle
- Connexion persistante
- Messages JSON faciles à transporter
- Gestion relativement simple des déconnexions
- Adapté à un serveur Python hébergé sur un Raspberry Pi

Rôle de la couche `transport` (elle ne connaît pas les règles du jeu) :

- Accepter les connexions
- Recevoir les trames
- Décoder les messages
- Transmettre les messages validés au gestionnaire de connexions
- Envoyer les réponses

**Important :** WebSocket conserve une connexion persistante, mais ne garantit pas que le client soit toujours connecté. Les coupures réseau et les reconnexions doivent être gérées explicitement.

Dès le départ :

- Limiter le nombre de connexions simultanées
- Limiter la taille et la fréquence des messages
- Valider les actions côté serveur
- Utiliser WebSocket Secure (`wss://`) ou un réseau de confiance lorsque le serveur est accessible hors du réseau local

---

## 4. Cycle de vie d'une connexion et handshake

### États de la connexion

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

### Contrat de handshake

```
Client                         Serveur

hello             ----------->
                  <----------- welcome

connexion         ----------->
                  <----------- connecte
```

#### `hello`

Le client envoie :

- `version_protocole` dans l'enveloppe
- `version_client` dans le payload

#### `welcome`

Le serveur renvoie :

- `version_serveur`
- `version_acceptee`

En cas de version incompatible : `version_acceptee = false`, puis fermeture.

#### `connexion`

Le client envoie :

- `pseudo`
- `jeton_reprise` (éventuellement absent)

Deux cas :

- Sans jeton : création d'un nouveau joueur
- Avec jeton valide : reprise du joueur correspondant

#### `connecte`

Le serveur renvoie :

- Le profil du joueur
- Un **nouveau** jeton de reprise

Le jeton précédent est immédiatement invalidé.

En cas de jeton invalide ou expiré, le serveur renvoie un refus et ferme la connexion. Il ne crée **surtout pas** un nouveau joueur silencieusement.

---

## 5. Jetons, présence et reconnexion

### Jeton de reprise

- Généré par le serveur de façon cryptographiquement sûre
- Associé à un joueur
- Ne jamais être envoyé dans un snapshot
- Renouvelé après chaque reconnexion réussie
- Invalidé immédiatement après usage réussi, à la fin de la partie ou après expiration

### Délais

| Délai                  | Valeur initiale | Fonction                                                      |
|------------------------|-----------------|---------------------------------------------------------------|
| `delai_reconnexion`    | 60 secondes     | Temps laissé au joueur pour revenir                           |
| `ttl_abandon_secondes` | 300 secondes    | Durée de conservation d'une partie abandonnée avant nettoyage |

Ces deux mécanismes n'ont pas la même finalité. Les valeurs sont configurables côté serveur.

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

En cas de deux tentatives simultanées avec le même jeton, une seule peut réussir. L'autre reçoit un refus.

### Si le délai expire

| Situation                       | Comportement        |
|---------------------------------|---------------------|
| Joueur dans un salon en attente | Retrait du salon    |
| Joueur dans une partie solo     | Partie abandonnée   |
| Joueur dans une partie duel     | Défaite par abandon |
| Partie déjà terminée            | Nettoyage normal    |

### Suspension de la simulation

On suspend la simulation dès qu'un joueur humain est déconnecté :

- Le tick de jeu est suspendu.
- Aucune action de joueur n'est traitée.
- L'état de la partie est conservé.
- À la reconnexion, un snapshot est envoyé et la simulation reprend.
- À l'expiration du délai, la partie est terminée par abandon.

Pour une partie solo, le même principe s'applique : l'IA et la simulation sont suspendues.

Le suivi de présence est **par joueur**, jamais uniquement à partir d'une activité de session globale.

---

## 6. Salons

Le gestionnaire de salons est indépendant du gestionnaire de parties.

Le salon organise les joueurs. La partie porte l'état du jeu.

### Opérations

- `creer_salon`
- `lister_salons`
- `rejoindre_salon`
- `quitter_salon`
- `pret`
- démarrage automatique lorsque les conditions sont réunies

### Règles

- Un joueur n'appartient qu'à un seul salon à la fois.
- Le booléen `pret` appartient exclusivement au participant.
- Le salon passe à `en_cours` quand les conditions de démarrage sont remplies.
- Un salon peut exister sans partie démarrée.

---

## 7. Modes et parties

| Mode | Joueurs humains | Adversaire |
|------|-----------------|------------|
| Solo | 1               | IA         |
| Duel | 2               | Humain     |

Le serveur reste autoritaire dans les deux cas.

- En solo, le serveur peut exécuter l'IA.
- En duel, le serveur héberge la partie et arbitre les actions des deux clients.

Les règles du jeu ne dépendent pas du transport. Le moteur de jeu ne doit pas savoir si les commandes viennent d'un WebSocket, d'un client local ou d'une IA.

### Actions et déduplication

Chaque action porte un `action_id` unique côté client.

Le serveur maintient un registre par partie, indexé par `(joueur_id, action_id)`.

Traitement :

1. L'action arrive.
2. Le serveur cherche `(joueur_id, action_id)`.
3. Si l'identifiant existe, il renvoie le résultat initial (sans réexécution).
4. Sinon, il valide l'action.
5. Il l'exécute ou la rejette.
6. Il mémorise le résultat (même en cas de rejet).
7. Il envoie `action_result`.

Si un identifiant déjà utilisé arrive avec un contenu différent → erreur `action_id_reutilise`, sans exécution.

Le registre vit pendant toute la durée de vie de la partie et est supprimé au nettoyage.

### Séquences et ticks

**`seq`** (ordre des messages serveur) :

- Compteur propre à chaque connexion
- Premier message serveur : `seq = 1`
- Incrémenté de 1 à chaque message serveur suivant
- Réinitialisé à chaque nouvelle connexion
- Les messages client ne portent jamais `seq`
- Tous les messages serveur portent `seq`, sans exception

**`tick`** (temps logique du jeu) :

- Appartient à la partie
- Indépendant des connexions
- Jamais réinitialisé lors d'une reconnexion
- Les messages relatifs à l'état du jeu portent le tick correspondant

Le client détecte une rupture de séquence et demande alors une resynchronisation.

---

## 8. Synchronisation

Stratégie : snapshot complet uniquement. Pas de journal d'événements, pas de rejeu.

### Quand envoyer un snapshot

1. Au démarrage d'une partie
2. À la reconnexion d'un joueur
3. À la demande explicite du client (`resync_request`)
4. Lorsqu'une rupture de séquence est détectée

Le snapshot contient l'état complet nécessaire pour reconstruire l'affichage. Il ne contient jamais :

- Les jetons de reprise
- Les informations privées d'un autre joueur
- Les données internes du serveur

### Demande de resynchronisation

Le client envoie `resync_request` (avec éventuellement `dernier_tick_recu` et `derniere_seq_recue` à titre informatif).

Le serveur répond par un `snapshot` (pas de message `resync` dédié).

Le client remplace intégralement son état local, puis reprend le traitement des messages suivants.

Les `game_event` servent uniquement à actualiser normalement l'affichage ; ils ne constituent pas un mécanisme de rattrapage.

---

## 9. Architecture des modules

```
src/aiematour/server/
    transport_websocket.py
    gestionnaire_connexions.py
    gestionnaire_salons.py
    game_manager.py
```

Les modèles et le codec restent dans `commun` (`commun/messages.py`, `commun/protocole.py`).

Il n'est pas nécessaire de créer séparément un `serializer.py` et un `deserializer.py`.

| Module                       | Responsabilité                       |
|------------------------------|--------------------------------------|
| `transport_websocket.py`     | WebSocket, réception et émission     |
| `gestionnaire_connexions.py` | Handshake, joueurs, jetons, présence |
| `gestionnaire_salons.py`     | Salons, participants, disponibilité  |
| `game_manager.py`            | Parties, actions, ticks, snapshots   |

Le gestionnaire de connexions orchestre les interactions entre les autres modules.

Le moteur de jeu reste indépendant du transport.

---

## 10. Ordre d'implémentation

| Sous-étape | Objectif                                                                 |
|------------|--------------------------------------------------------------------------|
| **4.0**    | Gel du protocole V1.0 : supprimer l'historique, harmoniser les modèles, tests de contrat, définir états et transitions |
| **4.1**    | Transport WebSocket : serveur minimal, connexions simultanées, JSON, limites |
| **4.2**    | Handshake et identité : `hello`/`welcome`, `connexion`/`connecte`, création des joueurs, jetons |
| **4.3**    | Présence et reconnexion : déconnexion, expiration, reprise, remplacement de connexion |
| **4.4**    | Salons : création, liste, rejoindre, quitter, disponibilité individuelle |
| **4.5**    | Parties : démarrage solo et duel, actions, déduplication, tick, événements, snapshots |
| **4.6**    | Résilience et synchronisation : resynchronisation par `snapshot`, reconnexion en partie, suspension, abandon, nettoyage |

Chaque sous-étape doit avoir ses tests unitaires et ses tests d'intégration.

---

## 11. Critères d'acceptation (tests d'intégration)

Ces tests valident les choix d'architecture :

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

---

## 12. Précautions

- Limiter le nombre de connexions, la taille et la fréquence des messages dès le départ.
- Valider strictement toutes les actions côté serveur.
- Utiliser `wss://` ou un réseau de confiance hors réseau local.
- Supprimer explicitement toute compatibilité avec les messages historiques sans enveloppe V1.0.
- Tous les chemins de réception et d'émission doivent utiliser la validation V1.0 avec direction obligatoire.

---

**Référence :** ce document est aligné sur les décisions d'architecture serveur V2.0 et sur le protocole réseau V1.0. Les modèles communs (`commun/messages.py`, `commun/protocole.py`) doivent être mis à jour en conséquence avant ou pendant la sous-étape 4.0.

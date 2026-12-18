# Décisions produit, architecture et protocole

- **Statut :** Référence des décisions VP1 actées ; l'implémentation et les tests sont suivis séparément dans `development/status.md`
- **Domaine :** Produit, architecture, serveur et protocole
- **Dernière vérification :** 2026-12-15
- **Documents associés :** `protocol/specification.md` (enveloppe et messages), `protocol/implementation.md` (modèles et codec), `server/architecture.md` (composants), `server/lobby_manager.md` (salons), `development/status.md` (état d’implémentation et tests), `archive/protocol_decisions_v1.0.md` (principes de départ)
- **Remplace :** l'ancien `mise_en_place_serveur.md` (fusionné ici en D4)

On distingue Vx.x la version du jeu, de VPx.x la version du protocole qu'utilise le jeu pour communiquer entre son client et son serveur.

Architecture volontairement minimaliste : **un serveur autoritaire, des connexions éphémères, des joueurs persistants pendant leur délai de reprise, et un état de partie qui survit aux connexions.**

Pas de Redis, pas de base de données, pas de broker, pas de protocole supplémentaire. Le serveur est le seul à décider de l'état réel du jeu. Tout est en mémoire du processus.

## 1. Décisions d'architecture

| Sujet | Décision |
|---|---|
| Protocole | VP1.0 exclusivement |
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


Le compte n'est pas un parent du joueur.
Un joueur invité existe sans compte. Un joueur authentifié dispose simplement d'une association vers une identité de compte.

Gestion des identités d'un joueur :
| Notion	            | Fonction                                                      |
| ---                   | ---                                                           |
| Identité de connexion	| Identifier une connexion réseau                               |
| Identité de joueur	| Identifier un participant dans une partie                     |
| Identité de compte	| Identifier durablement un utilisateur (n'existe pas en V2)    |

- joueur invité : identité temporaire (cas de la V2)
- joueur authentifié : identité persistante

| Type de joueur	| Identité                          |
| ---             | ---                               |
| Invité	        | joueur_id temporaire              |
| Authentifié	    | joueur_id associé à un compte_id  |

Il ne faut pas utiliser le pseudo comme identifiant, ni déduire une identité persistante d'une connexion.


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

Décision VP1 : chaque joueur dispose d'un jeton de session opaque ; le propriétaire dispose en outre d'un jeton propriétaire distinct. Les jetons sont générés avec `secrets.token_urlsafe(32)`, ont une durée de validité explicite, sont révoqués à la fermeture de session et renouvelés après une reconnexion réussie. Un jeton révoqué n'est jamais réutilisé. Le jeton de reprise est valable pendant la fenêtre de reconnexion de 60 secondes.

### Délais

| Délai | Valeur initiale | Fonction |
|---|---|---|
| `delai_reconnexion` | 60 secondes | Temps laissé au joueur pour revenir |
| `ttl_abandon_secondes` | 300 secondes | Durée de conservation d'une partie abandonnée avant nettoyage |

Ces deux mécanismes n'ont pas la même finalité : `delai_reconnexion` détermine la fenêtre pendant laquelle le joueur peut reprendre sa session ; `ttl_abandon_secondes` détermine la durée de conservation d'une partie déjà abandonnée avant nettoyage. La suspension intervient dès la déconnexion, sans temporisation de 10 secondes.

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

> **Écart d'implémentation connu, et non décision ouverte.** Le code de `GestionnaireParties` doit être aligné sur cette règle : supprimer le délai de progression de 10 secondes (`pause_sans_connexion_secondes`) et suspendre immédiatement la simulation à la déconnexion.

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

Le serveur maintient un registre par partie. Pour éviter qu'un même identifiant utilisé par deux joueurs ne crée une collision, il est rattaché à l'identité du joueur : la clé logique est `(joueur_id, action_id)`. Rejouer la même action renvoie le résultat d'origine ; réutiliser l'identifiant pour une action différente est un `refus` de code `action_id_reutilise` (et non une `erreur`).

Traitement :

1. L'action arrive.
2. Le serveur cherche `(joueur_id, action_id)`.
3. Si l'identifiant existe, il renvoie le résultat initial, sans réexécution. Si l'action est encore en file, elle n'est pas dupliquée ; si le contenu diffère, c'est un conflit.
4. Sinon, il contrôle ce qui relève du protocole (partie suspendue, identifiant) et met l'action en file.
5. Au début du tick suivant, il valide l'action selon les règles du jeu (énergie, position, personnage) et l'exécute ou la rejette.
6. Il mémorise le résultat, même en cas de rejet.
7. Il envoie `action_result`, après l'exécution et avant le snapshot du même tick.

**Contrat de la pose (acté le 2026-12-15).** Il n'existe qu'une seule voie de commande, en solo comme en duel : la commande est mise en file et appliquée au début du prochain tick, par le seul thread qui fait avancer la partie. Conséquences :

- l'acceptation de la mise en file ne vaut pas acceptation métier ; l'issue (acceptée ou refusée, avec son motif) n'est connue qu'après l'exécution et est livrée au client sous forme de `action_result` ;
- la validation métier se fait à l'exécution, jamais à la réception : l'énergie et la position peuvent changer entre les deux ;
- à la réception, le serveur ne répond immédiatement que pour ce qu'il sait déjà : rejeu d'une action exécutée, conflit d'identifiant, refus `partie_suspendue` (non mémorisé : l'identifiant pourra être renvoyé après la reprise) ;
- les commandes d'un même tick sont appliquées dans leur ordre d'arrivée ;
- une commande déjà en file lorsqu'un joueur se déconnecte reste en file et n'est traitée qu'à la reprise ; une commande reçue pendant la suspension est refusée ;
- un joueur déconnecté ne reçoit pas les résultats émis en son absence : à son retour, renvoyer le même `action_id` redonne le résultat mémorisé.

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

## 9. Critères d’acceptation

Ces tests d'intégration valident les décisions ci-dessus. Ils sont écrits dans `tests/server/network/test_acceptance_lan.py`, un test par critère. Le critère 11 (détection d'un trou de `seq` par le client) n'est couvert que côté serveur : un client simulé constate un trou dans les `seq` reçus, envoie `resync_request` et reconstruit son état depuis le snapshot complet reçu en réponse ; la détection par le vrai client sera testée avec le client réseau.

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
- Aucune compatibilité avec les messages historiques sans enveloppe VP1.0.
- Tous les chemins de réception et d'émission utilisent la validation VP1.0 avec direction obligatoire.

## 11. Décisions complémentaires actées pour le protocole en VP1

Les décisions ci-dessous complètent les règles précédentes. Elles sont actées pour la VP1 (VP: Version du Protocole) ; leur implémentation et leurs tests restent suivis dans `development/status.md`.

### 11.1. Cardinalités et transitions des salons

Pour la VP1 : deux joueurs maximum par salon, un seul salon actif par joueur, aucun spectateur et aucun troisième joueur dans un salon complet. Les états restent `attente`, `en_cours` et `ferme`.

Si un joueur quitte un salon en attente et que l'autre reste, le salon est conservé. Si le propriétaire quitte un salon en attente, la propriété est transférée au joueur restant. Si un joueur prêt se déconnecte, son état prêt est annulé. Une déconnexion pendant une partie applique le §11.2. Lorsque les deux participants ont quitté le salon, celui-ci est fermé.

### 11.2. Reconnexion, suspension et abandon

- La simulation est suspendue **immédiatement** dès qu'un joueur humain se déconnecte.
- La suspension s'applique à toute la partie, même si l'autre joueur reste connecté.
- La partie est conservée pendant 60 secondes pour permettre la reconnexion.
- Une reconnexion réussie avant expiration rétablit la partie ; le serveur transmet un snapshot complet avant la reprise.
- À l'expiration des 60 secondes sans reprise, la partie est abandonnée : défaite par abandon en duel, abandon de la partie solo.
- Si les deux joueurs sont déconnectés, la partie reste suspendue. La fenêtre de reprise est suivie par joueur ; aucune activité de heartbeat ne doit prolonger indéfiniment l'existence de la partie.
- Le heartbeat sert à détecter une connexion morte. Il ne constitue pas une activité de jeu et ne prolonge pas à lui seul la fenêtre d'abandon.
- La fenêtre de reconnexion et la validité du jeton de reprise sont de 60 secondes.

`pause_sans_connexion_secondes = 10.0` ne fait pas partie du comportement cible et doit être supprimé comme temporisation avant suspension. `ttl_abandon_secondes`, qui nettoie une partie déjà abandonnée, reste un mécanisme distinct.

### 11.3. Typage des payloads

Compléter les modèles Pydantic dans l'ordre suivant : `game_event.data`, `statistiques`, `mode`, `difficulte`, `reason`. `game_event.data` utilise des modèles spécifiques à chaque type d'événement plutôt qu'un dictionnaire libre. `reason` utilise des codes stables ; le texte explicatif reste destiné à l'affichage.

### 11.4. Catégories d'erreurs et conséquences

| Catégorie | Définition | Exemple |
|---|---|---|
| Erreur de protocole | Message impossible à interpréter ou violation du contrat | JSON invalide |
| Refus métier | Message valide, mais action non autorisée ou impossible | Placement hors zone |
| Erreur serveur | Incident interne pendant le traitement | Exception inattendue |

Un refus métier ne ferme pas automatiquement la connexion. Un message malformé ou une violation grave du protocole peut entraîner sa fermeture. Le catalogue détaillé fixe les codes, conséquences et éventuelles tentatives autorisées.

### 11.5. Tests de contrat

Les tests indépendants de la logique métier couvrent les messages valides et invalides, les champs obligatoires/inconnus, les types incorrects, les limites, les versions incompatibles, les séquences, les transitions de connexion et la sérialisation/désérialisation.

Fichiers prévus : `tests/commun/test_messages.py` et `tests/commun/test_protocol.py`. Ils précèdent l'intégration du transport WebSocket.

### 11.6. Résultats classés, invités et solo

- Solo : statistiques locales.
- Duel entre deux joueurs identifiés : statistiques conservées côté serveur.
- Duel avec invité : partie non classée, sans statistiques officielles.
- Partie en mode triche : jamais classée.
- Des statistiques locales d'invité peuvent être conservées, mais elles ne sont pas des résultats authentifiés.

Statistiques locales, résultats officiels et historique des parties restent distincts.

### 11.7. Autorisation du mode triche

- L'autorisation globale est définie par `features.cheat_mode` de `config/serveur.yaml` (exposée sous le nom `triche_autorisee`) et annoncée dans `welcome`.
- Le mode triche est demandé à la création du salon et le choix est figé pour toute la partie.
- Le serveur refuse le mode triche dès qu'un salon compte deux joueurs humains.
- ~~La pause volontaire liée au mode triche est réservée au propriétaire.~~ *Amendement du 2026-12-18 : retirée, voir ci-dessous.*
- Le serveur vérifie chaque opération privilégiée ; le client ne peut pas s'accorder lui-même une autorisation.
- Une partie démarrée en mode triche reste non classée de manière irréversible.

**Amendement du 2026-12-18 — pause volontaire et redémarrage retirés.** Avec le recentrage du solo V1 (`vision.md` §4) et le passage au client-serveur, ni la pause volontaire (Ctrl+P) ni le redémarrage par touche (Espace) n'existent plus côté client, et aucun message du protocole ne les porte. Le code serveur correspondant (`recommencer()`, `definir_pause()`, `SessionPartie.en_pause`, `PrivilegeRefuse`, `ModeIncompatible`) est supprimé. La seule cause de suspension de la simulation est la déconnexion d'un joueur (§5). Pour rejouer, on crée une nouvelle partie. Le reste du mode triche (autorisation annoncée dans `welcome`, choix figé à la création du salon, refus avec deux joueurs humains, partie non classée) est inchangé. Si une pause de triche revient un jour, elle sera redéfinie avec son message de protocole ; l'historique du dépôt garde l'ancienne implémentation.

### 11.8. Bibliothèques WebSocket côté serveur et client

- Le serveur utilise Python `asyncio` avec `websockets`.
- Le client peut utiliser une bibliothèque différente ; les deux extrémités ne partagent pas nécessairement la même API.
- Un client synchrone tel que `websocket-client` est acceptable si ses opérations sont isolées dans un thread et ne bloquent jamais la boucle graphique Pygame. Un client asynchrone compatible peut également être choisi.
- `websocket-client` n'est pas une dépendance obligatoire du moteur ni du mode solo.
- `BoucleServeur` reste dans son thread à 20 Hz. Les échanges avec `asyncio` utilisent des snapshots indépendants et un transfert thread-safe, notamment `loop.call_soon_threadsafe`.
- La bibliothèque cliente Android sera validée lors du portage, dans le respect de ces contraintes.

## 11.9. Modèle de participant et rôles

**Décision actée pour la V2.**

Le salon organise des participants. Un participant représente une présence logique dans un salon, indépendamment de sa connexion réseau.

Le modèle distingue :

- **Participant** : identité dans le contexte du salon, rôle, présence et autorisations.
- **Joueur** : participant disposant du droit de participer à la simulation.
- **Spectateur** : rôle futur, non admis en V2.
- **Connexion** : canal réseau éphémère associé à un participant.
- **Compte** : identité utilisateur persistante, hors périmètre V2.

En V2 :

- Seuls les participants de rôle `joueur` sont admis.
- Deux joueurs maximum sont autorisés par salon.
- Aucun spectateur n'est accepté.
- Les autorisations sont vérifiées côté serveur.
- Une déconnexion ne détruit pas immédiatement le participant.
- La reconnexion rattache une nouvelle connexion au participant existant.

Le modèle ne doit pas imposer une hiérarchie complexe de classes. Une structure de participant associée à un rôle et à une politique d'autorisation suffit.

L'ajout futur de spectateurs doit pouvoir s'effectuer sans modifier les règles de simulation des joueurs ni confondre connexion, participant et identité de joueur.

La notion de rôle ne donne pas automatiquement accès à la simulation : les droits d'accès à la partie et les droits d'émission des commandes sont distincts.

L'implémentation V2 ne doit comporter ni admission de spectateurs, ni diffusion spécifique à leur intention, ni interface spectateur.

### 11.10. Identités de connexion, joueur et compte

**Décision actée pour la V2.**

Trois identités sont distinctes :

| Identité | Fonction | Durée de vie |
|---|---|---|
| Connexion | Identifier un WebSocket | Durée de la connexion |
| Joueur | Identifier un participant à une partie | Session de jeu et délai de reprise |
| Compte | Identifier durablement un utilisateur | Persistante |

En V2 :

- Chaque joueur possède un `joueur_id` indépendant de son WebSocket.
- Un joueur invité ne nécessite aucun compte.
- Le jeton de reprise permet de retrouver le joueur après une déconnexion.
- Le pseudo est une donnée de présentation, pas un identifiant.
- La fermeture d'une connexion ne détruit pas automatiquement le joueur ni son état de partie.

Dans la future V7, un compte pourra être associé à un joueur authentifié.

Cette association ne doit pas rendre le compte obligatoire pour créer un joueur invité ou rejoindre une partie LAN.

Le moteur et le gestionnaire de parties ne doivent pas dépendre du service de comptes.

Aucun service d'authentification, stockage de comptes ou mécanisme de profil persistant n'est implémenté au titre de cette décision V2.

## 11.11. Association et cycles de vie du salon et de la partie

**Décision actée pour la V2.**

La relation est de type :

**Un salon = une partie associée.**

La création d'un salon entraîne la création ou la réservation immédiate de sa partie associée.

Les deux objets restent indépendants et possèdent chacun leur propre cycle de vie.

### Responsabilités

Le salon :

- organise les participants ;
- conserve leurs rôles et leur présence ;
- contrôle les accès ;
- gère les disponibilités ;
- autorise ou refuse les opérations d'entrée et de sortie ;
- référence la partie associée.

La partie :

- porte l'état de la simulation ;
- conserve les camps et les joueurs ;
- gère le tick ;
- traite les commandes ;
- produit les résultats ;
- conserve son état indépendamment des connexions.

Le salon ne recopie pas l'état du moteur. La partie ne gère pas les règles d'admission dans le salon.

### Cycle de vie

| Événement | Salon | Partie |
|---|---|---|
| Création | Créé | Réservée |
| Attente adversaire | En attente | Non démarrée |
| Arrivée adversaire | En attente de démarrage | Prête |
| Démarrage | En cours | Active |
| Fin du jeu | Terminé | Terminée |
| Nettoyage | Fermé | Ressources libérées |

Ces états décrivent les deux cycles conceptuels. Ils ne nécessitent pas que toutes les transitions soient exposées comme des états publics du protocole.

### Règles

- Un salon référence une seule partie.
- Une partie ne peut être associée qu'à un seul salon.
- Un salon peut être en attente alors que sa partie est déjà réservée.
- Une partie peut être terminée alors que le salon existe encore.
- La fin de la simulation ne provoque pas nécessairement la fermeture immédiate du salon.
- La fermeture du salon entraîne le nettoyage de ses ressources et de celles de la partie lorsque leur conservation n'est plus nécessaire.
- Une connexion peut disparaître sans entraîner immédiatement la suppression du participant.
- La reconnexion rattache le joueur à son participant et à sa partie existante.

La V2 conserve le scénario simple : création d'un salon, communication de son identifiant, entrée du second joueur et démarrage du duel.

Les salons publics, la découverte, les invitations avancées et les spectateurs restent exclus.

## 11.12. Vue d'affichage du client (acté le 2026-12-16)

**Décision.** Le rendu lit une `VueJeu`, dataclass immuable définie dans `client/vue.py`, et non `EtatPublic` ni les objets du moteur.

**Règles.**
- Un seul convertisseur, `construire_vue(ParametresVue, EtatPublic)`, part d'un snapshot absolu.
- En solo, la vue passe par `serialiser_snapshot` puis `vue_depuis_snapshot`, comme le futur client réseau. La parité solo/duel est testée (`tests/client/test_vue.py`).
- Les données statiques (coûts réels, portées, `portee_tour`) sont transmises dans `debut_partie` ; les snapshots ne les répètent pas.
- `client/vue.py` n'importe que `commun`.

**Raisons.** Le contrat partagé entre clients est le format de fil, pas la structure Python : un client Godot aura son propre équivalent de `VueJeu`. Si le protocole passe à des deltas, seul le convertisseur change et le rendu reste intact. Le coût est un modèle supplémentaire à maintenir, accepté pour ce découplage.


## 11.13. Héberger et serveur local (acté le 2026-12-16)

**Décision.** Le client parle toujours à un serveur, par le protocole, à une adresse. Un fournisseur d'adresse distinct décide d'où elle vient :

| Fournisseur | Usage | Écoute |
|---|---|---|
| Serveur local à la demande | Solo par serveur local (V3, non arbitré) | `127.0.0.1`, port libre |
| Serveur local ouvert au LAN | Héberger un duel | `0.0.0.0`, port de la configuration (8765) |
| Serveur distant ou dédié | Rejoindre, Raspberry Pi, Internet | Adresse saisie |

**Règles.**
- Le serveur local est le même programme qu'un serveur dédié, lancé en **sous-processus** par le client (`client/serveur_local.py`, `ServeurLocal`). Il n'est pas exécuté dans un thread du client, pour isoler le rendu à 60 fps et garder un seul chemin de code testé.
- Cycle de vie : refus d'un port déjà utilisé avant tout lancement ; attente que le port réponde (10 s au plus) ; détection d'un arrêt prématuré avec la fin du journal du serveur ; arrêt par `terminate` puis `kill` après 5 s ; arrêt aussi à la sortie du client (`atexit`).
- Exécutable gelé : le client se relance avec `--aiematour-serveur`. Ce marqueur impose un import `client/__main__.py` → `server.cli`, inscrit dans `EXCEPTIONS_CLIENT` ; à supprimer si le packaging livre un exécutable serveur distinct.
- « Héberger » est, du point de vue du joueur, « Créer une partie » sur le serveur courant. Sans serveur local ni distant, un client Android ne peut ni jouer en solo ni créer de partie ; il peut seulement rejoindre.
- L'adaptateur local en processus de `PartieClient` (étape 1) est **conservé** jusqu'à l'arbitrage du solo par serveur local (V3), après mesure du temps de démarrage et essai sous PyInstaller. Le test de parité local/réseau (`tests/client/test_vue.py`) limite le coût de ces deux chemins.

**À vérifier avant la V3.** Le salon doit pouvoir demander une partie contre l'IA (difficulté) par le protocole seul.

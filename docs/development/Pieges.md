# Pièges à éviter

## Couche de persistance

SQLite au départ - Interface Repository

Pour le serveur de joueurs, il faut introduire une vraie couche de persistance avant de développer les comptes.

| Composant	| Données |
| --- | --- |
| AccountRepository	| Comptes, identifiants, mots de passe hachés |
| SessionRepository	| Sessions, expiration, révocation |
| ServerRepository	| Annuaire des instances |
| TicketRepository	| Émission et traçabilité des tickets |
| MatchRepository	| Résultats des parties |
| StatisticsRepository	| Statistiques calculées |

SQLite pour commencer.
- Pas de service supplémentaire à administrer.
- Transactions ACID.
- Contraintes d'unicité.
- Sauvegardes simples.
- Migration possible vers PostgreSQL si le projet prend de l'ampleur.

Il faudra simplement isoler l'accès à la base derrière des repositories pour ne pas rendre cette migration douloureuse.


## Outbox persistante des résultats

Transmission asynchrone - Réessais - Idempotence
La disponibilité du serveur de jeu est critique.

Un résultat doit être enregistré durablement dans une file locale avant d'être transmis. Il reste en attente jusqu'à confirmation du serveur central.
Cela évite de perdre un résultat si le serveur central est indisponible au mauvais moment.

1. File d'attente persistante des résultats côté serveur de jeu.
2. Reprise automatique des transmissions après redémarrage du serveur de jeu.

Attention à l'idempotence : une même partie peut être retransmise plusieurs fois si le serveur central ne répond pas. Le serveur central doit garantir qu'elle ne sera comptabilisée qu'une seule fois.


## Gestion des versions

Il y a 3 axes:
- version_protocole
- version_contrat
- la version logicielle du serveur et du client

| Version	| Responsabilité |
| --- | --- |
| Version du logiciel	| Identifier une livraison |
| Version du protocole	| Compatibilité des échanges réseau |
| Version du contrat	| Compatibilité des structures et constantes |

Le client Godot compare actuellement la version du contrat et affiche un avertissement en cas de divergence. Il ne refuse pas systématiquement la connexion.
C'est acceptable si les divergences sont rétrocompatibles, mais potentiellement dangereux si une structure indispensable a changé.

Il faut une notion de compatibilité explicite :
- version minimale acceptée ;
- version maximale acceptée ;
- fonctionnalités optionnelles ;
- incompatibilités bloquantes.

Il faut éviter que le client interprète silencieusement des champs qu'il ne comprend pas.

## Le jeton de reprise: ok

Les tickets sont signés en Ed25519, limités à 120 secondes, destinés à une seule instance et consommés une seule fois.

Le jeton de reprise (bearer token) permet de reprendre une session.
Il est généré avec secrets.token_urlsafe(32), consommé puis renouvelé lors d'une reprise. La prise de possession est correctement protégée contre deux tentatives simultanées dans le processus.

Mais il y a un problème de transport potentiel.
L'architecture accepte ws:// sur le réseau local. Cela signifie que les communications WebSocket ne sont pas chiffrées.
Le jeton de reprise est particulièrement sensible, car son exposition peut permettre de prendre le contrôle d'une session encore active.
Cela reste un bon compromis.


## Étape 6 — Comptes et annuaire

Il ne faut pas construire les statistiques sur une base de données provisoire ou sur des compteurs dont la logique de persistance n'est pas encore stabilisée.

1. Base de données
   Introduire SQLite et les repositories. Migrer l'annuaire YAML vers la base sans supprimer immédiatement la possibilité de configuration initiale.

2. Authentification
   Création administrative des comptes, stockage des mots de passe avec Argon2id, sessions opaques aléatoires et révocables.

3. Gestion des sessions
   Stocker les empreintes des jetons de session plutôt que les jetons eux-mêmes. Prévoir expiration, révocation et renouvellement.

4. Annuaire
   Gérer les instances publiques et privées, les droits d'accès et les clés associées.

5. Client Godot
   Ajouter la connexion avec compte, la conservation sécurisée de la session et la déconnexion.


## Étape 7 — Résultats et statistiques

1. Authentification serveur à serveur
   Chaque serveur de jeu dispose de sa propre clé privée et signe ses résultats.

2. Journal des résultats
   Chaque partie possède un identifiant unique. Le serveur central garantit l'unicité de l'enregistrement.

3. Transmission fiable
   Outbox persistante côté serveur de jeu, avec réessais et accusé de réception.

4. Calcul des statistiques
   Calcul à partir du journal des résultats, et non par incrémentation directe de compteurs.

5. Réparation
   Vérifier l'annulation des résultats d'une instance et le recalcul complet des statistiques.


## Tables sqlite

Table accounts de type :
| Champ	| Rôle |
| --- | --- |
| id	| Identifiant unique interne |
| username	| Pseudo unique |
| email	| Adresse e-mail, éventuellement nullable au début |
| password_hash	| Empreinte Argon2id |
| created_at	| Date de création |
| is_active	| Compte actif ou désactivé |
| must_change_password	| Changement obligatoire |


Une table sessions de type :
| Champ	| Rôle |
| --- | --- |
| id	| Identifiant de session |
| account_id	| Compte associé |
| token_hash	| Empreinte du jeton de session |
| created_at	| Date de création |
| expires_at	| Date d'expiration |
| revoked_at	| Date de révocation éventuelle |

Le jeton de session lui-même est généré aléatoirement et communiqué au client une seule fois. La base conserve son empreinte, pas sa valeur brute.

- Mode bêta : seul l'administrateur peut créer des comptes.
- Mode public : l'inscription est ouverte via l'API.

On pilote les phases avec une configuration côté serveur :
inscription:
  autorisee: false
  
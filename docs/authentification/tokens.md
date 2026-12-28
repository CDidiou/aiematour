# Architecture des communications AIEMATOUR

## 1. Présentation générale

AIEMATOUR repose sur deux types de serveurs ayant des responsabilités distinctes :

- **Serveur de joueurs** : gestion centralisée des comptes, des profils et des données persistantes.
- **Serveurs de jeu** : gestion des parties en temps réel.

Plusieurs serveurs de jeu peuvent fonctionner simultanément. Le joueur choisit dans les paramètres de son client Godot le serveur auquel il souhaite se connecter.

Le serveur de joueurs constitue l'autorité centrale pour l'identité des joueurs et leurs autorisations d'accès.

Le serveur de joueurs a son propre dépôt git, **AieMaTour-Players**, distinct de ceux du serveur de jeu et du client. Ils ne partagent aucun code, seulement un contrat publié : le format des tickets et l'API.

## 2. Serveur de joueurs

Le serveur de joueurs assure la gestion des comptes et des données personnelles.

Ses responsabilités sont :

- Gestion des comptes, créés uniquement par l'administrateur.
- Authentification des joueurs.
- Accueil des invités.
- Gestion des profils et des statistiques.
- Conservation de l'historique des parties.
- Gestion des autorisations d'accès aux serveurs de jeu.
- Délivrance des tickets d'accès aux serveurs de jeu.

Les nouvelles cartes de personnages et les bonus sont prévus à partir de la V9. Les replays sont écartés pour l'instant.

Le client Godot se connecte au serveur de joueurs en HTTPS pour s'authentifier et récupérer ses données.

### 2.1. Premier écran du client

Le premier écran propose **Connexion** ou **Mode invité**.

- Après une première connexion, le client conserve la session de compte et passe directement cet écran. Il ne conserve jamais le mot de passe.
- « Se déconnecter » efface la session et ramène au premier écran.
- La session de compte est de longue durée et révocable par le serveur de joueurs.

### 2.2. Mode invité

Le mode invité est ouvert à tous, sans mot de passe ni code d'accès.

Le serveur de joueurs délivre à l'invité un ticket signé portant la mention « invité ». Un invité n'a ni profil ni statistiques.

Le nombre de tickets invités délivrés à une même adresse est limité, pour freiner les abus.

## 3. Serveurs de jeu

Chaque serveur de jeu fonctionne de manière autonome.

Ses responsabilités sont :

- Gestion des connexions des joueurs.
- Gestion des salons et du matchmaking.
- Vérification de l'identité et du profil des joueurs.
- Déroulement des parties.
- Communication temps réel avec les clients.
- Production des snapshots destinés aux clients et des résultats des parties.

Un serveur de jeu ne gère pas les comptes et ne conserve pas les données persistantes des joueurs.

Il peut également appliquer des règles d'accès spécifiques, notamment un code d'accès pour les instances privées. Ce code, facultatif, s'ajoute au ticket et ne le remplace pas.

Aucune instance n'accepte un joueur sans ticket, y compris sur le réseau local.

## 4. Connexion d'un joueur à un serveur de jeu

La connexion s'effectue en plusieurs étapes.

1. Le client Godot se connecte au serveur de joueurs avec les identifiants du compte, avec sa session de compte conservée, ou en mode invité.
2. Le serveur de joueurs authentifie le joueur, ou l'accueille comme invité.
3. Pour un compte, le client récupère les informations de son profil et ses statistiques.
4. Le joueur choisit un serveur de jeu, qui annonce son identifiant d'instance.
5. Le serveur de joueurs vérifie que le joueur est autorisé à rejoindre cette instance.
6. Le serveur de joueurs délivre un ticket d'accès individuel destiné à cette instance.
7. Le client Godot se connecte au serveur de jeu et lui présente le ticket.
8. Le serveur de jeu vérifie la signature du ticket et ses informations de validité.
9. Si la vérification réussit, le serveur accepte la connexion et crée une session de jeu.

### 4.1. Ticket d'accès

Le ticket est délivré par le serveur de joueurs et signé cryptographiquement (Ed25519).

Il contient notamment :

- L'identifiant du joueur.
- Le type d'identité : compte ou invité.
- L'identifiant du serveur de jeu destinataire.
- Les informations de profil nécessaires.
- Une date d'expiration.
- Un identifiant unique du ticket.

Le serveur de joueurs possède la clé privée de signature.

Les serveurs de jeu possèdent uniquement la clé publique permettant de vérifier les tickets.

Un ticket est valable quelques minutes, pour une instance précise, et ne sert qu'une fois. Son identifiant unique permet de détecter les tentatives de réutilisation.

Le ticket constitue une preuve d'identité et d'autorisation. Il ne remplace pas la session WebSocket créée ensuite par le serveur de jeu.

### 4.2. Ticket de secours

Une commande exécutée sur la machine du serveur de joueurs permet à l'administrateur de signer un ticket, même si le service est arrêté.

- Il est réutilisable, pour une instance précise et une durée choisie (un jour par défaut).
- Seule la ligne de commande peut le créer, jamais l'API.
- La clé privée ne quitte pas la machine : seul le ticket est copié dans le client.

Les autres joueurs, invités compris, ne peuvent pas obtenir de ticket tant que le serveur de joueurs est arrêté.

## 5. Communication entre les serveurs

Les communications entre les deux types de serveurs sont indépendantes des échanges temps réel avec les clients.

### 5.1. Serveur de joueurs vers serveur de jeu

Le serveur de joueurs transmet indirectement ses autorisations par l'intermédiaire du ticket présenté par le client.

Le serveur de jeu vérifie ce ticket localement grâce à la clé publique.

Il n'a donc pas besoin de contacter le serveur de joueurs à chaque connexion ni pendant le déroulement des parties.

### 5.2. Serveur de jeu vers serveur de joueurs

À la fin des duels, le serveur de jeu transmet au serveur de joueurs les informations nécessaires à l'historique et aux statistiques :

- Identifiant de la partie.
- Identifiants des joueurs participants.
- Résultat de la partie.
- Informations complémentaires utiles à l'historique.

Seuls les duels sont enregistrés.

Chaque instance de jeu signe ses résultats avec sa propre clé privée. Le serveur de joueurs connaît la clé publique de chaque instance.

Le serveur de joueurs vérifie cette signature, et n'accepte un résultat que pour des joueurs auxquels il a délivré un ticket pour cette instance. Un même résultat reçu deux fois n'est compté qu'une fois.

L'envoi est asynchrone. Si le serveur de joueurs est injoignable, l'instance garde les résultats en attente et les renvoie plus tard.

## 6. Gestion des sessions

Trois jetons ont des fonctions différentes :

| Jeton | Entre qui | Durée | Rôle |
|---|---|---|---|
| Session de compte | Client et serveur de joueurs | Longue, révocable | Ne pas ressaisir le mot de passe |
| Ticket d'accès | Présenté au serveur de jeu | Quelques minutes, un seul usage | Prouver son identité et son autorisation |
| `jeton_reprise` | Client et serveur de jeu | La session de jeu | Revenir après une coupure |

Une fois le ticket vérifié, le serveur de jeu gère librement la session WebSocket : déconnexion, reconnexion, expiration et présence dans les salons.

Le `jeton_reprise`, déjà en place, sert de jeton de session de jeu : tiré au hasard, rattaché à l'identité du ticket et remplacé à chaque reprise. Il n'est pas nécessaire de créer un second jeton.

## 7. Sécurité et réseau

Les communications publiques utilisent HTTPS et WSS.

Caddy assure la terminaison TLS et le reverse proxy vers les applications.

Les serveurs de jeu sont derrière Caddy et ne sont donc pas exposés directement sur Internet. Sur le réseau local, les clients peuvent les joindre directement.

Les clés privées de signature restent exclusivement sur le serveur de joueurs.

Les secrets propres aux instances de jeu sont conservés dans leur configuration sécurisée et ne sont jamais distribués aux clients.

Les tickets ne doivent pas être considérés comme permanents : leur durée de validité est limitée et leur utilisation doit être contrôlée.

## 8. Synthèse des responsabilités

| Fonctionnalité | Responsable |
|---|---|
| Comptes et authentification | Serveur de joueurs |
| Invités | Serveur de joueurs |
| Profils et statistiques | Serveur de joueurs |
| Historique des duels | Serveur de joueurs |
| Autorisations d'accès | Serveur de joueurs |
| Signature des tickets | Serveur de joueurs |
| Vérification des tickets | Serveur de jeu |
| Salons et matchmaking | Serveur de jeu |
| Sessions et connexions | Serveur de jeu |
| Déroulement des parties | Serveur de jeu |
| Production des résultats | Serveur de jeu |
| Transmission des résultats | Serveur de jeu vers serveur de joueurs |

**Principe architectural :** le serveur de joueurs connaît les joueurs et leurs droits. Les serveurs de jeu connaissent les parties et leurs participants. Le ticket signé permet de faire le lien entre ces deux responsabilités sans imposer une dépendance permanente entre les serveurs.

## 9. Étapes prévues

1. Dépôt AieMaTour-Players : comptes, invités, connexion, tickets signés et ticket de secours.
2. Serveur de jeu : vérification des tickets.
3. Résultats, historique et statistiques.
4. Client Godot : premier écran, session conservée, saisie du ticket de secours.

Plus tard : replays, puis cartes et bonus (V9).

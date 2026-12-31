# Comptes, invités et communications (V7)

Ce document décrit la cible de la V7. L'état constaté est dans `development/status.md`.

## 1. Vue d'ensemble

AIEMATOUR repose sur deux types de serveurs :

- **Serveur de joueurs** : comptes, invités, annuaire des serveurs de jeu, tickets et données persistantes.
- **Serveurs de jeu** : salons et parties en temps réel. Plusieurs instances peuvent fonctionner, chez différents fournisseurs.

Que le joueur ait un **compte** ou soit **invité**, le chemin est le même : le client passe par le serveur de joueurs, en reçoit un ticket et une ou plusieurs adresses, puis se connecte au serveur de jeu. Il ne découvre jamais un serveur de jeu par lui-même et aucune instance n'accepte un joueur sans ticket. Le solo suit ce chemin aussi.

Le serveur de joueurs a son propre dépôt git, **AieMaTour-Players**, distinct de ceux du serveur de jeu et du client. Ils ne partagent aucun code, seulement un contrat publié : le format des tickets et l'API.

## 2. Premier écran du client

Le premier écran propose **Connexion** ou **Mode invité** ; le menu du jeu vient ensuite.

| | Compte | Invité |
|---|---|---|
| Identification au serveur de joueurs | Identifiants ou session conservée | Aucune |
| Choix du serveur de jeu | Annuaire | Annuaire (instances acceptant les invités) |
| Autorisation | Ticket « compte » | Ticket « invité » et règles de l'instance (§4) |
| Pseudo | Contenu dans le ticket | Imposé par le serveur de jeu |
| Statistiques | Oui, en duel (§7) | Non |

Après une première connexion, le client conserve la session de compte et passe directement cet écran. Il ne conserve jamais le mot de passe. « Se déconnecter » efface la session et ramène au premier écran. La session est de longue durée et révocable par le serveur de joueurs.

## 3. Serveur de joueurs

- Gestion des comptes et authentification (§3.0).
- Accueil des invités, avec un nombre de tickets limité par adresse IP.
- Profils, statistiques et historique des duels.
- Annuaire des serveurs de jeu.
- Autorisations d'accès et délivrance des tickets.

Les nouvelles cartes de personnages et les bonus sont prévus à partir de la V9. Les replays sont écartés pour l'instant.

### 3.0. Comptes

Un compte est créé par l'administrateur, ou par le joueur depuis le client quand l'inscription est autorisée.

- **Inscription** : un code d'invitation unique et partagé, que l'administrateur change à volonté, est exigé (un compte dispense du code d'accès). Il n'est gardé que haché, dans la base. 5 essais par minute et par adresse.
- **Mot de passe** : 8 à 128 caractères. Le joueur le change avec l'ancien ; ses autres sessions sont fermées.
- **Adresse e-mail** : facultative, retirable, montrée à aucun autre joueur. Elle sert à annoncer les nouvelles versions ; le serveur n'envoie rien lui-même et ne la vérifie pas.
- **Oubli du mot de passe** : l'administrateur en redéfinit un.

### 3.1. Annuaire

Une API fournit aux clients la liste des serveurs de jeu auxquels le joueur a accès. L'inscription d'une instance est faite par l'administrateur.

| Information | Contenu | Origine |
|---|---|---|
| Fixe | Identifiant, nom, adresses, clé publique, invités acceptés, code demandé aux invités, comptes autorisés (instance privée) | Déclarée par l'administrateur |
| Variable (plus tard) | En ligne, nombre de joueurs, version | Signal périodique signé par l'instance |

Une instance peut avoir plusieurs adresses, essayées dans l'ordre : par exemple `ws://192.168…` pour le réseau local, puis `wss://` pour l'extérieur. Une adresse locale suppose une IP fixe, réservée sur la box.

### 3.2. Disponibilité et hébergement

Sans serveur de joueurs, aucune **nouvelle** connexion n'est possible. Les parties en cours et les reprises continuent, et les résultats attendent. Sa disponibilité est donc une exigence de production.

En développement, il tourne sur un PC du réseau local derrière Caddy (pas sur le Raspberry). La solution de production sera choisie plus tard ; l'architecture n'en dépend pas. Deux règles gardent le choix ouvert : l'accès à la base passe par une interface isolée, et la configuration et les clés restent hors du code, différentes en développement et en production.

## 4. Accès à un serveur de jeu

### 4.1. Réglages d'une instance

| Réglage | Valeur par défaut |
|---|---|
| Clé publique du serveur de joueurs | obligatoire |
| Invités acceptés | oui |
| Code d'accès des invités | aucun |
| Réseau local sans code (`lan_without_code`) | oui |
| Connexions invitées simultanées par adresse IP | 4 |

Le code d'accès se configure dans un fichier `.env` du dossier de lancement, ou dans l'environnement. Un `access_code` écrit dans le YAML est refusé avec un message explicite.

### 4.2. Qui est accepté

Un ticket valide pour cette instance est toujours exigé. S'y ajoute :

| Joueur | Condition supplémentaire |
|---|---|
| Compte, de n'importe où | Aucune, pas de code |
| Invité depuis Internet | Invités acceptés **et** code exact. Sans code configuré, refus. |
| Invité du réseau local | Invités acceptés. Code exigé seulement s'il est configuré et que `lan_without_code` vaut non. |

Une instance privée limite les comptes autorisés dans l'annuaire : le serveur de joueurs ne délivre de ticket de compte qu'à eux.

### 4.3. Protection des places

- La limite par adresse IP porte sur les connexions invitées **simultanées**. Une place est libérée à la déconnexion, sans bannissement. Derrière le proxy, c'est l'adresse réelle du client qui compte.
- Une reprise avec `jeton_reprise` n'est pas bloquée par cette limite.
- Un délai court sépare au plus `hello` de `connexion` ; au-delà, la connexion est fermée.

### 4.4. Pseudo des invités

Le serveur de jeu l'impose (par exemple `Invité-4821`), unique dans l'instance. Le client ne propose pas de saisie en mode invité.

## 5. Parcours de connexion

1. Le client s'identifie auprès du serveur de joueurs (compte) ou se présente en invité.
2. Il reçoit l'annuaire ; pour un compte, aussi le profil et les statistiques.
3. Le joueur choisit une instance.
4. Le serveur de joueurs vérifie son autorisation et délivre un ticket pour cette instance.
5. Le client essaie les adresses de l'instance et présente le ticket.
6. Le serveur de jeu vérifie le ticket localement et crée la session de jeu.

Le client demande un ticket pour **la fiche d'annuaire choisie**, jamais pour un identifiant annoncé par un serveur de jeu. Avec `wss://`, le certificat prouve le nom du serveur, ce qui écarte un faux serveur.

### 5.1. Ticket d'accès

Signé par le serveur de joueurs (Ed25519), il contient le minimum :

- type : compte ou invité ;
- identifiant du joueur (tiré au hasard pour un invité) et pseudo d'un compte ;
- identifiant de l'instance destinataire ;
- dates d'émission et d'expiration ;
- identifiant unique du ticket ;
- identifiant de la clé de signature, pour pouvoir en changer.

Seul le serveur de joueurs possède la clé privée ; les instances n'ont que la clé publique. Elles n'ont donc pas à le contacter pour vérifier un ticket.

Un ticket est valable quelques minutes, pour une instance, et ne sert qu'une fois. L'instance retient les identifiants déjà utilisés et refuse les tickets émis avant son démarrage, dont elle a perdu la trace. Les horloges des machines doivent être à l'heure.

### 5.2. Jetons

| Jeton | Entre qui | Durée | Rôle |
|---|---|---|---|
| Session de compte | Client et serveur de joueurs | Longue, révocable | Ne pas ressaisir le mot de passe |
| Ticket d'accès | Présenté au serveur de jeu | Quelques minutes, un usage | Prouver identité et autorisation |
| `jeton_reprise` | Client et serveur de jeu | La session de jeu | Revenir après une coupure |

Le `jeton_reprise`, déjà en place, est rattaché à l'identité du ticket et remplacé à chaque reprise. Une reprise ne demande pas de nouveau ticket.

## 6. Duels entre comptes et invités

Un compte peut jouer contre un invité. Le salon l'indique avant le début et précise que le duel ne compte pas dans les statistiques.

## 7. Résultats et statistiques

### 7.1. Ce qui compte

| Situation | Effet |
|---|---|
| Duel terminé entre deux comptes différents | Victoire, défaite ou égalité |
| Abandon volontaire (bouton « Abandonner ») | Défaite |
| Coupure sans reprise dans le délai | Duel « interrompu » : ni victoire ni défaite ; compteur d'interruptions du compte coupé |
| Duel avec un invité, solo, même compte des deux côtés | Rien n'est transmis |

### 7.2. Transmission

L'instance appelle le serveur de joueurs en HTTPS (jamais l'inverse) et envoie : identifiant de la partie, comptes participants, résultat et informations utiles à l'historique. Elle signe avec sa propre clé.

Le serveur de joueurs vérifie la signature, n'accepte un résultat que pour des joueurs auxquels il a délivré un ticket pour cette instance, et ne compte qu'une fois un même résultat. L'envoi est asynchrone : les résultats attendent si le serveur de joueurs est injoignable.

### 7.3. Journal et recalcul

Chaque résultat est conservé avec son instance d'origine et sa date. Les statistiques sont calculées à partir de ce journal. Pour réparer un abus, on annule les résultats d'une instance depuis une date, puis on recalcule : les duels joués ailleurs sont préservés.

## 8. Fournisseurs de serveurs de jeu

Une instance ne voit ni le mot de passe ni la session de compte, et ne peut pas réutiliser un ticket ailleurs. Elle peut en revanche déclarer de faux résultats entre les joueurs venus chez elle.

En cas d'abus, l'administrateur suspend l'instance : retrait de l'annuaire, plus de tickets, résultats refusés, annulation et recalcul si nécessaire.

L'accord à accepter pour entrer dans l'annuaire et le signalement par les joueurs seront mis en place avec le premier fournisseur tiers.

## 9. Sécurité et réseau

- Les communications publiques utilisent HTTPS et WSS ; Caddy termine TLS.
- Sur le réseau local, les clients peuvent joindre une instance en `ws://`. Un ticket y circule en clair : ce risque est accepté.
- Les clés privées des tickets restent sur le serveur de joueurs. Les secrets d'une instance restent dans sa configuration.

## 10. Valeurs et points ouverts

| Valeur | Choix |
|---|---|
| Durée d'un ticket | 2 minutes |
| Tolérance d'horloge | 30 s (proposition) |
| Délai entre `welcome` et `connexion` | 10 s (proposition) |
| Durée d'une session de compte | 90 jours (proposition) |
| Tickets invités par adresse | 20 par tranche de 10 minutes (proposition) |

Le format du ticket et l'API sont dans `contracts/joueurs/` ; l'évolution du protocole de jeu dans `authentification/protocole-2.md`. Reste ouvert : l'hébergement de production du serveur de joueurs.

Les étapes de réalisation sont dans `development/roadmap.md`.

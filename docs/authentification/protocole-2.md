# Protocole de jeu 2.0 : écarts avec la 1.0

Le protocole 2.0 est décrit en entier dans `network/protocol.md`. Réalisé à l'étape 4 ; restent pour l'étape 5 le refus des invités par une instance (`invites_refuses`), la limite de connexions invitées (`trop_de_connexions_invitees`) et l'affichage « le duel ne compte pas ». Le ticket et ses codes d'erreur sont décrits dans `contracts/joueurs/`.

## Messages

| Message | 1.0 | 2.0 |
| --- | --- | --- |
| `hello` | `version_client`, `code_acces` | `version_client` |
| `connexion` (arrivée) | `pseudo` | `ticket`, et `code_acces` pour un invité qui en a un |
| `connexion` (reprise) | `pseudo`, `jeton_reprise` | `jeton_reprise` seul |
| `connecte.profil` | `pseudo`, `joueur_id` | ajoute `compte` (booléen) |
| `salon.participants[]` | `pseudo`, `pret`, `camp`, `joueur_id` | ajoute `compte` (booléen) |

`version_protocole` vaut `2.0` : un client 1.0 est refusé. `version_contrat` passe à 2.

## Règles

- Le code d'accès passe de `hello` à `connexion`, car le serveur ne sait qu'alors si le joueur est un invité. Les essais faux restent limités par adresse.
- Une reprise ne demande ni ticket ni code : le `jeton_reprise` suffit.
- Le client obtient son ticket **avant** d'ouvrir la connexion. `connexion` doit suivre `welcome` en 10 s au plus.
- `joueur_id` reste tiré par le serveur de jeu pour chaque session. L'identifiant du compte (`sub`) reste côté serveur.
- Le pseudo d'un invité est `Invité-` suivi de 4 chiffres, unique dans l'instance.
- Quand un participant d'un duel a `compte` à faux, le salon affiche que le duel ne compte pas.

## Refus à la connexion

Message `error`, puis fermeture 1008 ; le client ne tente pas de reprise.

`ticket_invalide`, `ticket_autre_instance`, `ticket_expire`, `ticket_deja_utilise`, `invites_refuses`, `acces_refuse` (code absent ou faux), `trop_de_connexions_invitees`, `delai_connexion_depasse`, `serveur_complet`.

## Configuration d'une instance

Elle reçoit son identifiant (`identity.instance_id`, celui de l'annuaire) et les clés publiques du serveur de joueurs, chacune sous son `kid`.

## Découverte

La découverte sur le réseau local et la saisie d'adresse sont retirées.

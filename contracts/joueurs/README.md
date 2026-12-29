# Contrat du serveur de joueurs (1.0)

Ce dossier est le seul lien entre AieMaTour-Players, le serveur de jeu et le client. Il est **écrit à la main** (contrairement au reste de `contracts/`). La référence est dans le dépôt AieMaTour-Players (`contrat/`) ; ceci en est une copie, pour les tests du serveur de jeu.

| Fichier | Contenu |
| --- | --- |
| `api.yaml` | API HTTPS du serveur de joueurs (OpenAPI 3.1) |
| `ticket.schema.json` | contenu d'un ticket |
| `exemples/` | clé publique d'exemple et tickets signés, valides et refusés |

## Ticket

Un JWT compact signé en Ed25519 : en-tête `{"alg": "EdDSA", "typ": "JWT", "kid": "..."}`. Le client le transmet sans le lire. Durée : 120 s.

## Vérification par le serveur de jeu

Dans cet ordre, la première règle non respectée donne le code d'erreur.

| Règle | Code |
| --- | --- |
| Format JWT, `alg` égal à `EdDSA` (aucun autre), `kid` connu, signature exacte, `iss` et contenu conformes au schéma | `ticket_invalide` |
| `aud` égal à l'identifiant de l'instance | `ticket_autre_instance` |
| `exp` non dépassé et `iat` pas dans le futur, avec 30 s de tolérance ; `iat` non antérieur au démarrage de l'instance | `ticket_expire` |
| `jti` jamais utilisé | `ticket_deja_utilise` |

Un ticket n'est consommé que si la connexion est acceptée : après un code d'accès faux, le même ticket resert.

## Exemples

Dans `exemples/tickets.json`, chaque cas donne l'heure à simuler (`horloge`, secondes Unix) et l'erreur attendue (`null` : accepté). La clé privée des exemples n'a pas été conservée ; les tests qui signent des tickets créent leur propre clé.

## Résultats de duel

Leur envoi sera ajouté à `api.yaml` à l'étape 7.

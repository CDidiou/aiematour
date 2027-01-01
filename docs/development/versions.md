# Versions et compatibilité

## Versions compatibles

| Composant | Version | Où elle est écrite | Minimum imposé |
|---|---|---|---|
| Client Godot | 1.12.0 | `project.godot`, `application/config/version` | 1.6.0 |
| Serveur de jeu | 7.1.0 | `pyproject.toml` (dépôt `aiematour`) | 7.1.0 |
| Serveur de joueurs | 0.7.0 | `pyproject.toml` (dépôt `AieMaTour-Players`) | aucun : il fait référence |
| Protocole de jeu | 2.0 | `contracts/constantes.json` | égalité, refus au `hello` |
| Contrat du jeu | 2 | `contracts/constantes.json` | aucun : le client avertit |
| Contrat du serveur de joueurs | 1.5 | `contrat/api.yaml` (dépôt `AieMaTour-Players`) | aucun |

L'inscription et la gestion du compte demandent le client 1.7.0 et le serveur de joueurs 0.3.0 ; un client 1.6.0 continue de jouer. Les thèmes publiés demandent le client 1.9.0 et le serveur de joueurs 0.4.0 ; un client plus ancien garde ses thèmes embarqués. Le choix depuis le salon et l'aperçu demandent le client 1.10.0, le retour arrière le serveur de joueurs 0.5.0 ; un client 1.9.0 reste compatible. Le Mode amusant demande le client 1.11.0 et le serveur de joueurs 0.6.0 ; un client plus ancien continue de jouer, sans lui. L'envoi des selfies demande le client 1.12.0 et le serveur de joueurs 0.7.0 : **mettre à jour le serveur d'abord**, car un serveur 0.6.0 refuse l'inscription d'un client 1.12.0.

## Qui contrôle quoi

- Les minimums sont réglés sur le serveur de joueurs (`versions.client_min`, `versions.serveur_jeu_min` de `config/joueurs.yaml`).
- **Client** : il annonce sa version à chaque demande ; trop ancien, il reçoit un message de mise à jour.
- **Serveur de jeu** : le serveur de joueurs donne le minimum avec le ticket ; le client refuse un serveur plus ancien, avant de s'y identifier.
- Seuls les nombres `majeure.mineure.correctif` sont comparés ; un suffixe (`b0`) est ignoré.

## À la publication d'une version

1. Augmenter la version à son unique emplacement (pour Android, augmenter aussi `version/code` dans `export_presets.cfg`).
2. Relever un minimum **seulement** si l'ancienne version ne fonctionne plus correctement avec les autres composants ; pour le client, publier d'abord le nouvel export.
3. Mettre à jour ce tableau.

Les thèmes ont leur propre numéro de publication, sans rapport avec les versions des composants.

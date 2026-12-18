# Plan de correction documentaire de la V2

## Objectif

Corriger les insuffisances documentaires identifiées pendant
l'audit de la V2, en particulier celles qui peuvent gêner le
développement de l'étape 2 de la roadmap.

Les corrections doivent préserver les décisions existantes,
ne pas anticiper l'étape 3 et ne pas introduire de périmètre
fonctionnel non arbitré.

Chaque étape donne lieu à un patch Git indépendant.

## Étape 1 — Parcours utilisateur

Fichier principal : `docs/client/interaction.md`.

- Décrire le parcours de l'hébergeur.
- Décrire le parcours de l'invité.
- Préciser les informations nécessaires à la jonction.
- Décrire l'attente, la disponibilité et le démarrage.
- Décrire la présentation des résultats et les erreurs.
- Distinguer les comportements attendus des décisions non
  encore arbitrées.

Livrable : `patch-01-parcours-utilisateur.patch`.

## Étape 2 — Cycle de vie du serveur

Fichier principal : `docs/development/decisions.md`.

Arbitrer et documenter :

- la propriété du processus serveur ;
- les conditions et le moment du démarrage ;
- la confirmation de disponibilité ;
- le traitement des erreurs de démarrage ;
- les conséquences de la fermeture du client hébergeur ;
- le comportement du serveur après une fin de partie ;
- la distinction entre salon, partie, connexion et serveur.

Ne pas inscrire une règle comme décision actée avant validation.

Livrable : `patch-02-cycle-vie-serveur.patch`.

## Étape 3 — Architecture et déploiement LAN

Fichiers :
- `docs/network/architecture.md`
- `docs/deployment/deployment.md`

- Décrire les responsabilités du serveur local et autonome.
- Documenter l'adresse d'écoute et le port.
- Préciser les conditions d'accessibilité sur le LAN.
- Décrire les erreurs et l'arrêt du processus.
- Distinguer architecture logique et exploitation.

Ne pas rendre obligatoires la découverte automatique,
l'accès Internet ou une infrastructure externe.

Livrable : `patch-03-hebergement-lan.patch`.

## Étape 4 — Frontière entre étapes 2 et 3

Fichier : `docs/development/roadmap.md`.

- Préciser les attentes de reconnexion de l'étape 2.
- Réserver à l'étape 3 la validation approfondie des cas limites.
- Distinguer intégration fonctionnelle et durcissement.
- Conserver des critères de sortie observables.

Livrable : `patch-04-frontiere-etapes.patch`.

## Étape 5 — Stratégie de validation

Fichiers :
- `docs/testing/testing.md`
- `tests/server/network/test_acceptance_lan.py`

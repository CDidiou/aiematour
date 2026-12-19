# Essai de duel sur deux machines (étape 2.6)

Critère de sortie de l'étape 2 : une partie complète entre deux machines du même réseau local. Les tests automatisés (boucle locale) ne le remplacent pas. **À ce jour, cet essai n'a pas été exécuté.**

## Prérequis

- Deux machines sur le même réseau local, avec le jeu installé (mêmes versions).
- Sur la machine hôte : autoriser les connexions entrantes vers le port choisi (8765 par défaut) dans le pare-feu, ou l'application Python/AieMaTour lors de l'invite du système.
- Noter l'adresse IP de l'hôte (elle s'affiche aussi dans le salon).

## Déroulé

1. **Hôte** : menu → HÉBERGER UN DUEL, pseudo, port (8765 ou 0), valider. Le salon s'affiche avec « Adresse à communiquer ». Noter l'adresse:port.
2. **Invité** : menu → REJOINDRE UN DUEL, pseudo, adresse et port de l'hôte. Il entre dans le salon ; les deux voient deux joueurs.
3. Chacun clique « Prêt » ; la partie démarre. Jouer jusqu'à la fin (tours détruites).
4. Vérifier : résultat affiché des deux côtés, puis Échap → retour au salon avec les deux joueurs ; rejouer une seconde partie.
5. Reconnexion nominale : pendant une partie, couper le Wi‑Fi de l'invité quelques secondes puis le rétablir ; le bandeau « Reconnexion… » apparaît puis disparaît, la partie reprend.
6. Sortie : l'invité quitte le salon ; l'hôte quitte le salon. Vérifier que le processus serveur de l'hôte s'arrête et que le port est libéré (relancer un hébergement sur le même port).
7. Cas d'erreur : rejoindre avec une mauvaise adresse ou un pare-feu fermé → message clair ; héberger sur un port déjà occupé → message clair, aucun processus orphelin.

## À consigner

Systèmes et versions, réseau utilisé, résultat de chaque étape, anomalies observées. Le critère 2.6 n'est validé que si les étapes 1 à 4 et 6 réussissent.

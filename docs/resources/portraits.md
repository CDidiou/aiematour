# Mode amusant et portraits

Le Mode amusant remplace l'image des personnages par des portraits tirés des joueurs. Ce n'est pas un thème : il s'ajoute à n'importe lequel. Intention d'ensemble : `../explorations/display/theme_communautaire.md`.

## Références

Les six images de référence sont dans `portraits/references/` du serveur de joueurs : un buste de face par rôle, visage dégagé et au même endroit, costume distinct, fond transparent, 256 × 256. Elles servent de base pour fabriquer les portraits à partir des selfies.

## Qui voit, qui envoie

| Joueur | Voit les portraits | Envoie un selfie |
|---|---|---|
| Invité | non | non |
| Compte mineur, ou sans date de naissance | oui | non |
| Compte majeur | oui | oui |

La date de naissance est demandée à l'inscription. Elle est déclarative, saisie une seule fois par le joueur ; l'administrateur la corrige. Un compte créé avant cette demande est traité comme mineur jusqu'à ce qu'il la déclare.

Le serveur de jeu doit être autorisé (`mode_amusant: true` dans sa fiche). Le joueur coche alors « Mode amusant », sur l'écran Solo / Duel ou dans le salon ; le choix est mémorisé par serveur. Le portrait remplace l'image partout : cartes, terrain, aperçu et catalogue. Rien ne change en cours de partie.

## Du selfie au terrain

1. Le joueur majeur ouvre « Mon compte », « Mon selfie », accepte le texte affiché (conservation 90 jours, envoi par l'administrateur à un service d'IA extérieur) et choisit une photo. Le serveur la redresse, la réduit et retire ses métadonnées.
2. L'administrateur la récupère, fabrique les portraits hors du jeu et les **propose** au joueur.
3. Le joueur accepte ou refuse chaque portrait ; il peut envoyer une autre photo.
4. Le joueur autorise ses portraits, **serveur de jeu par serveur de jeu**.
5. L'administrateur choisit qui **représente** chaque personnage d'un serveur. Un joueur peut en représenter plusieurs.

Un portrait n'est montré que si les trois conditions tiennent à l'instant de la demande (accepté, autorisé, désigné) et si le compte est actif, majeur et admis sur ce serveur. Retirer son accord retire la représentation ; le redonner ne la rétablit pas sans un nouveau choix.

L'administrateur peut aussi publier des portraits à la main (`portraits publier`), pour un personnage sans représentant. Aucun droit n'est vérifié pour ces images : il ne publie que des visages de personnes d'accord.

## Conservation et effacement

- La photo est effacée au bout de 90 jours. Les portraits acceptés restent.
- « Effacer mon selfie et mes portraits » supprime la photo, les portraits proposés et acceptés, les accords et les représentations.
- Un compte reconnu mineur après correction perd ses selfie et portraits.
- Le client efface les portraits de l'appareil à la déconnexion, à l'effacement, et dès qu'il apprend qu'ils ne sont plus publiés.

## Ce que le jeu ne peut pas garantir

- Les sauvegardes du serveur et les copies exportées par l'administrateur ou envoyées au service d'IA sont à effacer à part.
- Un appareil resté hors ligne garde ses copies.
- Un client antérieur à 1.12.0 connecté à un compte reçoit les portraits mais ne les efface pas à la déconnexion.

## Pas encore fait

Le blocage entre joueurs, et la génération des portraits par un service intégré.

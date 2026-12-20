# Feuille de route

La V2 (démonstrateur de duel LAN à deux joueurs invités) est close, avec des écarts acceptés consignés dans `decisions.md`.
Le développement se concentre désormais sur la V3 : un client pur qui rejoint un serveur indépendant, pour le solo comme pour le duel. Les versions ultérieures restent des intentions jusqu'à arbitrage. Le portage mobile est hors périmètre (voir `decisions.md`).

## V3 — Client pur et serveur indépendant

**Objectif :** le client ne lance plus de serveur ; solo et duel suivent le même chemin (rejoindre un serveur désigné par une adresse et un port), avec un menu en écrans Pygame-ce. Voir `decisions.md` pour la décision et ses conséquences.

### Étape 0 — État des lieux

**Objectif :** établir la base de départ avant de modifier le client.

**Critères de sortie :** suite de tests exécutée sur le dépôt complet, écarts connus listés ; solo côté serveur vérifié (salon solo, IA, difficulté, mode triche) ; points ouverts tranchés.

### Étape 1 — Solo via le serveur

**Objectif :** le solo passe par le serveur, avec le même écran de connexion que le duel.

Travaux attendus :
- serveur : annonce de l'adresse et du port réellement utilisés, arrêt sur inactivité, point d'entrée solo avec console ouverte ;
- client : une session réseau valable pour le solo (création du salon solo et démarrage automatiques), écran adresse et port commun au solo et au duel, message clair si le serveur est injoignable, enregistrement local des statistiques du solo à partir du résultat serveur ; scripts simples de lancement du serveur solo.

**Critères de sortie :** une partie solo complète jouable contre un serveur en écoute locale ; règles et IA équivalentes au solo V1 ; arrêt du serveur sur inactivité constaté ; tests de non-régression du moteur confirmés.

### Étape 2 — Menu en écrans Pygame-ce

**Objectif :** remplacer le menu Tkinter par des écrans Pygame-ce, dans un seul processus et une seule fenêtre.

**Critères de sortie :** parcours complet (serveur, accueil, solo, duel, salon, cartes, réglages, résultat) sans Tkinter ; essai sur deux machines du même réseau local.

### Étape 3 — Retrait de l'hébergement par le client

**Objectif :** supprimer le lancement du serveur par le client et le chemin local historique du solo.

**Critères de sortie :** plus aucun lancement de sous-processus serveur côté client ; chemin local retiré seulement après non-régression du solo vérifiée ; packaging et documentation (`network/architecture.md`, `deployment.md`, `architecture/target.md`, `client/menu.md`) cohérents avec la V3.

Ces étapes sont des propositions : elles ne sont engagées qu'après arbitrage de leur découpage (voir Gouvernance).

## Versions ultérieures — non planifiées

| Version | Intention | Condition préalable à la planification |
|---|---|---|
| V4 | Client Godot pour PC et mobile (serveur Python et protocole inchangés) | Évaluer coûts, plateformes et bénéfices ; choisir le langage du client ; reprise complète, décision distincte |
| V5 | Gestion unifiée des connexions et salons | Capitaliser sur les retours des versions précédentes ; arbitrer séparément l'accès Internet |
| V6 | Spectateurs | Définir rôles, autorisations et données diffusées |
| V7 | Comptes et statistiques persistantes | Définir l'identité persistante et le service associé sans rendre le compte obligatoire |
| V8 | IA moins aléatoire | Définir le comportement attendu et ses critères d'évaluation |
| V9 | Plusieurs cartes | Définir le contenu, la sélection et la compatibilité des cartes |

## Gouvernance

- Une étape n'est engagée que si son objectif, ses dépendances et ses critères de sortie sont compréhensibles.
- Les critères décrivent des résultats observables, pas des classes, fichiers ou méthodes à créer.
- Les changements de périmètre et les arbitrages structurants sont consignés dans `decisions.md`.
- L'état constaté, les validations et les écarts sont consignés uniquement dans `status.md`.
- Une étape n'est pas déclarée terminée sur la seule base de l'existence de code : les critères de sortie doivent être vérifiés.

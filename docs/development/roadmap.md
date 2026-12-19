# Feuille de route

La V2 (démonstrateur de duel LAN à deux joueurs invités) est close depuis le 19 décembre 2026, avec des écarts acceptés consignés dans `decisions.md`. La priorité est désormais la V3 : un client pur qui rejoint un serveur indépendant, pour le solo comme pour le duel. Les versions ultérieures restent des intentions jusqu'à arbitrage. Le portage mobile est hors périmètre (voir `decisions.md`).

## V3 — Client pur et serveur indépendant

**Objectif :** le client ne lance plus de serveur ; solo et duel suivent le même chemin (rejoindre un serveur désigné par une adresse et un port), avec un menu en écrans Pygame-ce. Voir `decisions.md` pour la décision et ses conséquences.

### Étape 0 — État des lieux

**Objectif :** établir la base de départ avant de modifier le client.

**Critères de sortie :** suite de tests exécutée sur le dépôt complet, écarts connus listés ; solo côté serveur vérifié (salon solo, IA, difficulté, mode triche) ; points ouverts tranchés.

### Étape 1 — Solo via le serveur

**Objectif :** le solo passe par le serveur, avec le même écran de connexion que le duel.

Travaux attendus :
- serveur : annonce de l'adresse et du port réellement utilisés, arrêt sur inactivité, point d'entrée solo avec console ouverte ;
- client : une session réseau valable pour le solo (création du salon solo et démarrage automatiques), écran adresse et port commun au solo et au duel, message clair si le serveur est injoignable.

**Critères de sortie :** une partie solo complète jouable contre un serveur en écoute locale ; règles et IA équivalentes au solo V1 ; arrêt du serveur sur inactivité constaté ; tests de non-régression du moteur confirmés.

### Étape 2 — Menu en écrans Pygame-ce

**Objectif :** remplacer le menu Tkinter par des écrans Pygame-ce, dans un seul processus et une seule fenêtre.

**Critères de sortie :** parcours complet (serveur, accueil, solo, duel, salon, cartes, réglages, résultat) sans Tkinter ; essai sur deux machines du même réseau local.

### Étape 3 — Retrait de l'hébergement par le client

**Objectif :** supprimer le lancement du serveur par le client et le chemin local historique du solo.

**Critères de sortie :** plus aucun lancement de sous-processus serveur côté client ; chemin local retiré seulement après non-régression du solo vérifiée ; packaging et documentation (`network/architecture.md`, `deployment.md`, `architecture/target.md`, `client/menu.md`) cohérents avec la V3.

Ces étapes sont des propositions : elles ne sont engagées qu'après arbitrage de leur découpage (voir Gouvernance).

## V2 — Démonstrateur du duel LAN (close)

### Étape 0 — Préparation des contrats

**Objectif :** stabiliser les contrats indispensables au parcours duel avant l'intégration complète du client.

Travaux attendus :
- définir la stratégie de synchronisation et d'interpolation à partir des ticks ;
- clarifier la séparation entre configuration applicative, préférences utilisateur et configuration serveur ;
- garantir l'identification des entités nécessaires à la synchronisation, notamment les tirs ;
- vérifier la cohérence des contrats client/serveur nécessaires au duel ;
- affecter les sujets non bloquants à une étape ultérieure.

**Critères de sortie :** contrats cohérents et vérifiés ; stratégie temporelle définie ; préférences utilisateur persistantes sans écriture implicite au chargement ; entités synchronisées identifiables ; écarts bloquants corrigés ou restant explicitement planifiés.

### Étape 1 — Abstraction de partie et intégration réseau

**Objectif :** permettre au client actuel d'utiliser un chemin local pour le solo et un chemin réseau pour le duel, derrière un contrat commun.

Travaux attendus :
- conserver le chemin local du solo ;
- intégrer le chemin réseau du duel ;
- séparer l'envoi des commandes de la réception des états ;
- présenter les refus métier et les résultats d'action ;
- traiter les états de connexion sans bloquer l'interface ;
- adapter l'affichage aux états reçus du serveur.

**Critères de sortie :** solo préservé ; duel utilisant le chemin réseau ; autorité serveur respectée ; affichage et contrôles découplés des mécanismes internes du serveur ; résultats et refus présentés ; deux parcours couverts par des tests.

### Étape 2 — Parcours complet du duel LAN (intégration fonctionnelle)

**Objectif :** rendre le démonstrateur utilisable de bout en bout par deux joueurs invités sur le même réseau local. Cette étape livre l'intégration fonctionnelle du parcours ; le durcissement des cas limites est réservé à l'étape 3.

Travaux attendus :
- permettre à un joueur d'héberger et de créer un salon ;
- permettre au second de rejoindre le salon avec les informations communiquées ;
- gérer l'attente, la disponibilité des joueurs, le démarrage et la fin de partie ;
- démarrer et arrêter le serveur local selon le cycle de vie décidé (fin de partie conserve salon et serveur ; « quitter la partie » ramène au salon ; « quitter le salon » ferme le salon et arrête le serveur côté hébergeur) ;
- présenter les erreurs de connexion et les états de reconnexion dans le cas nominal (un joueur se reconnecte pendant la fenêtre prévue) ;
- réaliser un essai sur deux machines physiques.

**Attentes de reconnexion (étape 2) :** le client affiche des états compréhensibles (déconnecté, reconnexion en cours, reprise réussie ou échec simple) et une reprise nominale d'un joueur est possible. La validation approfondie des cas limites (expiration exacte de la fenêtre, multi-déconnexions, courses à l'arrêt, perte d'hébergeur) relève de l'étape 3.

**Critères de sortie :**
- création et jonction d'un salon observables ;
- partie complète jouable à deux, résultat affiché ;
- fin de partie sans fermer le salon ni le serveur ;
- « quitter la partie » ramène au salon ; « quitter le salon » arrête le serveur local côté hébergeur ;
- autorité serveur respectée ; solo toujours disponible ;
- états de reconnexion présentés dans le cas nominal ;
- essai concluant sur deux machines du même LAN.

### Étape 3 — Durcissement et validation de la V2

**Objectif :** valider la fiabilité au-delà du parcours nominal et clôturer les exigences obligatoires du démonstrateur. Cette étape porte le durcissement ; elle ne refait pas l'intégration fonctionnelle déjà livrée en étape 2.

Travaux attendus :
- vérifier déconnexion, suspension, reprise et expiration de la fenêtre de reconnexion ;
- vérifier la perte de l'hébergeur : interruption de la partie pour tous, sans migration d'hôte ;
- vérifier séquences, snapshots, resynchronisation et actions non autorisées ;
- vérifier les arrêts et erreurs serveur (démarrage impossible, processus mort, fermeture de l'application hébergeuse) ;
- exécuter les tests de non-régression du moteur et du solo ;
- réaliser un test complet à deux clients puis sur deux machines, en incluant les cas limites retenus ;
- mettre à jour l'état du projet et les journaux utiles au diagnostic.

**Critères de sortie :**
- cas limites de reconnexion et de perte d'hébergeur vérifiés de façon observable ;
- arrêts et erreurs serveur traités sans laisser de processus orphelin côté client local ;
- tests nécessaires passants, non-régression solo et moteur confirmée ;
- essai LAN concluant incluant au moins un scénario hors cas nominal ;
- critères obligatoires de la V2 satisfaits et consignés dans `status.md`.

### Compléments facultatifs de fin V2

Ces travaux ne doivent pas retarder la livraison du démonstrateur :

- découverte automatique des serveurs sur le LAN, avec maintien du parcours manuel ;
- préparation de données de synchronisation pouvant différencier plusieurs catégories de destinataires, sans introduire de spectateurs en V2.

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

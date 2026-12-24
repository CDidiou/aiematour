# Feuille de route

La V2 (démonstrateur de duel LAN à deux joueurs invités) et la V3 (client pur et serveur indépendant) sont closes, avec des écarts acceptés consignés dans `decisions.md` et `status.md`.
Le développement se concentre désormais sur la V4 : faire du client Godot le client du jeu, sur Android et PC, sans modifier le serveur ni le protocole. Les versions suivantes restent des intentions jusqu'à arbitrage.

## V3 — Client pur et serveur indépendant (close)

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

**Critères de sortie :** plus aucun lancement de sous-processus serveur côté client ; chemin local retiré après non-régression du solo vérifiée (faite) ; packaging et documentation (`network/architecture.md`, `deployment.md`, `architecture/target.md`, `client/menu.md`) cohérents avec la V3.

## V4 — Client Godot

**Objectif :** un client Godot (GDScript) à parité avec le client Pygame-ce, sur PC et sur Android, après validation sur prototype. Le serveur Python et le protocole VP1.0 ne changent pas ; le solo continue d'exiger un serveur qui tourne.

### G0 — Clore la V3 et figer le client Pygame-ce

**Critères de sortie :** essais manuels de la V3 faits (duel sur deux PC, solo sous Windows) ; `status.md` à jour ; décisions Godot consignées dans `decisions.md` ; Pygame-ce reste le client PC de référence, modifié uniquement pour des corrections.

### G1 — Figer et publier le contrat

**Critères de sortie :** `network/protocol.md` complet (catégories de données, champs du snapshot, repères, cadence, fenêtre de reprise, ordre du handshake, codes d'erreur) ; dossier `contracts/` avec schémas JSON, constantes du terrain (rivière comprise), table des identifiants logiques de ressources, exemples valides et invalides ; tests qui échouent si `contracts/` diverge du code ; un développeur qui ne connaît pas Python peut écrire un client à partir de ces seuls documents.

### G2 — Prototype (close)

**Objectif :** un projet Godot 4.x séparé, en GDScript, un seul écran, `WebSocketPeer`, sans interface soignée.

**Critères de sortie :** sur PC (serveur en `localhost`) et sur Android (APK, même Wi-Fi) : handshake, salon solo, snapshots interpolés sans saccade, pose d'un personnage avec `action_result`, réaction avec les deux images, les deux camps (terrain tourné), coupure réseau de quelques secondes puis reprise de la partie. Un relevé chiffré de ce qui marche et de ce qui pose problème (trafic `ws://` en clair, tactile, mise en arrière-plan, permissions réseau) et une estimation du reste à faire.

### G3 — Décision de migration

**Critères de sortie :** décision consignée dans `decisions.md` : engager G4 ou rester sur Pygame-ce et archiver le prototype.

### G4 à G6 — Engagées par la décision G3

- **G4 :** parité avec le client Pygame-ce, dans l'ordre proposé :
    1. thèmes : images, couleurs, polices et sons désignés par le thème, choix du thème dans des réglages (réalisé, à valider sur Android et PC) ;
    2. écrans manquants : catalogue des six personnages, réglages (thème, difficulté), rejoindre un salon par son code ;
    3. partie : zones d'identité des deux joueurs, caractéristiques de la carte choisie, musique et sons de fin ;
    4. enregistrement local des statistiques du solo.

    Critère : chaque point est observable sur PC et sur Android, sans Pygame.
- **G5 :** adapter au mobile (tactile, orientations, mise en arrière-plan, saisie de l'adresse du serveur) ; critère : duel Android contre PC sur le même réseau local.
- **G6 :** exports, documentation, tests de bout en bout ; décider du sort du client Pygame-ce et du découpage en dépôts.

L'ordre interne de G4 et le découpage de G5 et G6 restent ajustables (voir Gouvernance).

## Versions ultérieures — non planifiées

| Version | Intention | Condition préalable à la planification |
|---|---|---|
| V5 | Gestion unifiée des connexions et salons | Capitaliser sur les retours des versions précédentes ; arbitrer séparément l'accès Internet |
| V6 | Spectateurs | Définir rôles, autorisations et données diffusées |
| V7 | Comptes, statistiques persistantes et serveur de joueurs (identité, API REST, ressources distantes éventuelles) | Définir l'identité persistante et le service associé sans rendre le compte obligatoire |
| V8 | IA moins aléatoire | Définir le comportement attendu et ses critères d'évaluation |
| V9 | Plusieurs cartes | Définir le contenu, la sélection et la compatibilité des cartes |

## Gouvernance

- Une étape n'est engagée que si son objectif, ses dépendances et ses critères de sortie sont compréhensibles.
- Les critères décrivent des résultats observables, pas des classes, fichiers ou méthodes à créer.
- Les changements de périmètre et les arbitrages structurants sont consignés dans `decisions.md`.
- L'état constaté, les validations et les écarts sont consignés uniquement dans `status.md`.
- Une étape n'est pas déclarée terminée sur la seule base de l'existence de code : les critères de sortie doivent être vérifiés.

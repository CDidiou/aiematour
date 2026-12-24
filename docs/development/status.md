# État du projet

Ce document est l'unique référence de l'état constaté du projet, au 24 décembre 2026. Il décrit l'état présent, pas l'historique : une information périmée est remplacée, non ajoutée à la suite. Il distingue ce qui est décidé, ce qui est réalisé dans le code et ce qui est validé. Une fonctionnalité implémentée n'est pas considérée comme validée tant que les tests ou essais prévus n'ont pas été exécutés. Les objectifs et leurs critères sont dans `roadmap.md`, les arbitrages dans `decisions.md`.

## Synthèse

| Élément | État | Commentaire |
|---|---|---|
| V1 — jeu solo contre l'IA | Réalisée | Le solo passe désormais par le serveur (voir V3). |
| V2 — démonstrateur de duel LAN | Close | Écarts acceptés consignés dans `decisions.md`. |
| V3 — client pur et serveur indépendant | Close | Essais manuels du porteur concluants : duel sur deux PC du même réseau local, solo sous Windows. Tag `V3`. |
| V4 — client Godot | En cours | G0 à G3 faites : Godot devient le client (PC et Android). G4, parité avec Pygame-ce, à réaliser. |
| V5 à V9 | Non commencées | Intentions seulement (`roadmap.md`). |

## Ce qui existe

**Serveur** (Python, WebSocket, protocole VP1.0, autorité sur la partie, simulation à 20 Hz) :

- salons à code court de 5 caractères, plusieurs salons par serveur, duel et solo ; en fin de partie le salon repasse à `attente` ;
- solo : le client crée un salon solo, l'IA joue le camp B ; difficultés dont `cheat`, refusée sauf autorisation du serveur ;
- reprise de connexion par jeton (60 s par défaut), déduplication des actions, resynchronisation ;
- port 0 accepté et port réel annoncé ; arrêt automatique sur inactivité ou durée maximale, désactivé par défaut ; commande `aiematour-serveur-solo` (boucle locale, ou réseau local avec `--reseau` ; port 8766 puis repli) ;
- `welcome` annonce la version du contrat statique (`version_contrat`) ; `refus.code` est une énumération fermée de 18 valeurs, dont le serveur n'émet aucune autre (test).

**Client Pygame-ce**, référence fonctionnelle jusqu'à la parité de Godot, modifié uniquement pour des corrections :

- client pur : plus d'hébergement de serveur ni de solo local, aucun import du serveur (test d'architecture) ;
- menu en écrans Pygame-ce (accueil, solo, créer ou rejoindre un salon, cartes, réglages, résultat) dans une seule fenêtre, sans Tkinter ;
- jeu en coordonnées logiques 432 × layout, zones distinctes pour l'énergie et les cartes ; terrain du camp B retourné de 180° côté client ;
- réactions 😂 et 😡 avec effets, plusieurs à la fois ; images PNG du thème en priorité, police et libellé en repli ;
- interpolation des snapshots à 2 ticks de retard, sans extrapolation.

**Client Godot** (GDScript, dépôt séparé ; tag `v1.0` au premier démonstrateur, tag `v1.1` à la clôture de G2), exporté pour Android et Windows :

- menu (adresse, port, pseudo, difficulté), solo et duel via un serveur désigné ; salons de duel : créer, rejoindre depuis la liste, se déclarer prêt ;
- partie : terrain (retourné pour le camp B), tours, soldats et tirs interpolés, énergie, six cartes, abandon, résultat, rejouer ;
- reprise de partie par jeton après une coupure ; bouton retour d'Android ; orientation portrait ;
- réactions animées comme dans Pygame-ce, visibles aussi par l'émetteur ;
- ressources embarquées et chargées par **thème** (`resources/themes/<nom>.json`) : images, désignées par les identifiants logiques de `ressources.json`, couleurs de la partie, polices et sons ; repli dessiné ou silencieux si une ressource manque ;
- réglages : choix du thème, appliqué aussitôt, et difficulté du solo.

**Contrat publié** (dossier `contracts/`, `network/protocol.md`) :

- 24 schémas JSON générés depuis le code, `constantes.json` (terrain, rivière, camps, tours, simulation, limites), `ressources.json` (identifiants logiques d'images), `catalogue.json`, 35 exemples de messages (27 valides, 8 invalides) ;
- les tests échouent si ces fichiers divergent du code ; `python -m aiematour.common.contrats --verifier` fait le même contrôle à la main.

## Validation

| Point | État |
|---|---|
| Suite automatisée | 1 580 réussis dans l'environnement de revue ; mypy et ruff sans erreur ; `mkdocs build --strict` sans erreur |
| Poste du porteur (Windows) | 1 547 réussis, 0 échec, 11 ignorés, après G0 et G1 ; non réexécuté depuis les derniers correctifs de G1 |
| Duel sur deux PC du même réseau local | Constaté par le porteur |
| Solo sous Windows | Constaté par le porteur |
| Suspension, reprise, expiration après déconnexion | Tests automatisés en boucle locale ; non essayé sur deux PC |
| Client Godot, exports Android et Windows | Constaté par le porteur : fonctionnement identique |
| Client Godot, duel entre un PC et un téléphone Android | Constaté par le porteur ; terrain tourné et réactions vus |
| Client Godot, reprise après coupure | Essayée en simulation sous Linux seulement ; pas sur téléphone |
| Client Godot, mise en arrière-plan sur Android | Non essayée |
| Client Godot, thèmes et réglages | Essayés sous Linux (projet et paquet exporté) ; pas encore sur Android ni Windows |
| Client Godot, tests automatisés | Aucun dans le dépôt |
| Essai du duel hors cas nominal (coupure Wi-Fi, etc.) | Non fait |

## Écarts et points ouverts

- **Grille des cartes.** `EcranCartes` aligne trois cartes de 148 px et deux écarts de 10 px, soit 464 px, pour une largeur logique de 432 : les cartes extérieures sortent de 16 px. Le test `test_le_catalogue_affiche_les_six_personnages_sans_image` l'établit dans l'environnement de revue ; il passe sur le poste du porteur, sans doute après un correctif local non communiqué.
- **Thème réel.** Le thème `classic` et le dossier `resources/` ne sont pas dans l'archive de revue, d'où l'échec de `test_theme_classic_livre_avec_le_projet_se_charge` (garde-fou volontaire sur le vrai thème, sans objet en dehors du dépôt complet). Les deux PNG d'emoji sont dans le thème du porteur.
- **Surimpression de fin de partie** non limitée au terrain, et zone de debug vide (`client/terrain.md`) : reportées, Godot les rendrait inutiles.
- **Scripts de lancement.** La documentation cite `scripts/lancer_serveur_solo.sh` et `.bat`, absents de l'archive de revue.
- **Limite de débit.** `max_messages_per_second` figure dans la configuration du serveur ; aucune application n'a été constatée dans le code. À vérifier avant d'ouvrir le serveur à d'autres clients.
- **Critère de sortie de G1** (un développeur extérieur écrit un client à partir des seuls documents) non éprouvé au sens strict : le prototype Godot a été écrit avec le code du serveur sous les yeux.
- **Thèmes.** La section `[menu]` et l'image `menu` sont conservées dans le JSON mais aucun client ne les utilise. Le thème `classic` ne déclare aucun son.
- **Licence des polices.** `classic` embarque Arial et Calibri, polices Microsoft dont la redistribution dans une application n'est en principe pas autorisée : à remplacer avant toute diffusion.
- **Message « Adresse invalide ».** Le client Godot l'affiche pour tout échec d'ouverture de la connexion, y compris une permission manquante.

## V4 — client Godot

| Étape | État |
|---|---|
| G0 — clore la V3, figer Pygame-ce, consigner les décisions | Faite |
| G1 — figer et publier le contrat | Faite, critère de sortie non éprouvé (ci-dessus) |
| G2 — prototype (PC, APK Android) | Faite, close le 24 décembre 2026 |
| G3 — décision de migration | Faite : Godot devient le client |
| G4 — parité avec le client Pygame-ce | À réaliser |
| G5 — adaptation mobile | Commencée par le prototype (tactile, portrait, saisie de l'adresse) |
| G6 — exports, documentation, tests | Exports Android et Windows essayés ; le reste à réaliser |

Relevé du prototype :

- `ws://` en clair fonctionne sur Android vers un serveur du réseau local ; l'export doit déclarer la permission `INTERNET`, sans quoi la connexion échoue ;
- l'orientation portrait se règle dans les paramètres du projet Godot (`Display / Window / Handheld / Orientation`) ;
- un téléphone géré par une entreprise peut refuser l'installation d'un APK ;
- fluidité et latence n'ont pas été mesurées ; le reste à faire n'est pas chiffré.

Décisions : Android prioritaire, GDScript, pas de client web (ni export web de Godot), ressources embarquées, serveur de joueurs et REST reportés à la V7, solo inchangé (serveur requis). Les ponts de la rivière sont une évolution de règles non décidée. Détails dans `decisions.md`.

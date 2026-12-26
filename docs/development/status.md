# État du projet

Ce document est l'unique référence de l'état constaté du projet, au 26 décembre 2026. Il décrit l'état présent, pas l'historique : une information périmée est remplacée, non ajoutée à la suite. Il distingue ce qui est décidé, ce qui est réalisé dans le code et ce qui est validé. Une fonctionnalité implémentée n'est pas considérée comme validée tant que les tests ou essais prévus n'ont pas été exécutés. Les objectifs et leurs critères sont dans `roadmap.md`, les arbitrages dans `decisions.md`.

## Synthèse

| Élément | État | Commentaire |
|---|---|---|
| V1 — jeu solo contre l'IA | Réalisée | Le solo passe désormais par le serveur (voir V3). |
| V2 — démonstrateur de duel LAN | Close | Écarts acceptés consignés dans `decisions.md`. |
| V3 — client pur et serveur indépendant | Close | Essais manuels du porteur concluants : duel sur deux PC du même réseau local, solo sous Windows. Tag `V3`. |
| V4 — client Godot | Close | Godot est le client (PC et Android). Limitations acceptées : pas d'entrée dans un salon par son code, pas de statistiques du solo. |
| V5 — connexion et salons | Engagée | Étape 1 réalisée, à valider sur PC et téléphone ; étapes 2 à 4 non commencées (`roadmap.md`). |
| V6 à V9 | Non commencées | Intentions seulement (`roadmap.md`). |

## Ce qui existe

**Serveur** (Python, WebSocket, protocole VP1.0, autorité sur la partie, simulation à 20 Hz) :

- salons à code court de 5 caractères, plusieurs salons par serveur, duel et solo ; en fin de partie le salon repasse à `attente` ;
- solo : le client crée un salon solo, l'IA joue le camp B ; difficultés dont `cheat`, refusée sauf autorisation du serveur ;
- reprise de connexion par jeton (60 s par défaut), déduplication des actions, resynchronisation ;
- port 0 accepté et port réel annoncé ; arrêt automatique sur inactivité ou durée maximale, désactivé par défaut ; une seule commande, `aiematour-serveur`, pour le solo et le duel ;
- `welcome` annonce la version du contrat statique (`version_contrat`) ; `refus.code` est une énumération fermée de 18 valeurs, dont le serveur n'émet aucune autre (test).

**Client Pygame-ce**, abandonné ; son code reste dans le dépôt jusqu'à son retrait (V5, étape 2) :

- client pur : plus d'hébergement de serveur ni de solo local, aucun import du serveur (test d'architecture) ;
- menu en écrans Pygame-ce (accueil, solo, créer ou rejoindre un salon, cartes, réglages, résultat) dans une seule fenêtre, sans Tkinter ;
- jeu en coordonnées logiques 432 × layout, zones distinctes pour l'énergie et les cartes ; terrain du camp B retourné de 180° côté client ;
- réactions 😂 et 😡 avec effets, plusieurs à la fois ; images PNG du thème en priorité, police et libellé en repli ;
- interpolation des snapshots à 2 ticks de retard, sans extrapolation.

**Client Godot** (GDScript, dépôt séparé ; tag `v1.0` au premier démonstrateur, tag `v1.1` à la clôture de G2), exporté pour Android et Windows :

- une connexion (pseudo, adresse et port mémorisés), puis le choix solo (avec difficulté) ou duel ; retour à ce choix sans reconnexion ; salons de duel : créer, rejoindre depuis la liste, se déclarer prêt ;
- partie : terrain (retourné pour le camp B), tours, soldats et tirs interpolés, énergie, six cartes, abandon, résultat, rejouer ;
- reprise de partie par jeton après une coupure ; bouton retour d'Android ; orientation portrait ;
- réactions animées comme dans Pygame-ce, visibles aussi par l'émetteur ;
- ressources embarquées et chargées par **thème** (`resources/themes/<nom>.json`) : images, désignées par les identifiants logiques de `ressources.json`, couleurs de la partie, polices et sons ; repli dessiné ou silencieux si une ressource manque ;
- réglages : choix du thème, appliqué aussitôt, et difficulté du solo ; catalogue des six personnages ;
- en partie, comme dans Pygame-ce : noms de l'adversaire et du joueur, six cartes sur une ligne en portrait, forces et faiblesses de la carte choisie, portées affichées ou masquées (bouton, ou touche P), touches 1 à 6.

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
| Client Godot, thèmes et sons | Constaté par le porteur (polices Arimo et Carlito, sons activés dans `classic`) |
| Client Godot, catalogue, noms, cartes, portées | Essayés sous Linux ; pas encore par le porteur |
| Client Godot, tests automatisés | Scripts dans `tests/` du dépôt Godot, lancés à la main |
| V5 étape 1, parcours connexion, solo, duel, solo | Essayé sous Linux (Godot 4.8 sans affichage, `tests/integration/connexion_unique.gd`) ; pas sur PC Windows ni téléphone |
| Essai du duel hors cas nominal (coupure Wi-Fi, etc.) | Non fait |

## Écarts et points ouverts

- **Pygame-ce.** Ses écarts connus (grille des cartes, surimpression de fin de partie, thème `classic` absent de l'archive de revue) ne seront pas corrigés : le client est abandonné.
- **Limite de débit.** `max_messages_per_second` figure dans la configuration du serveur ; aucune application n'a été constatée dans le code. À vérifier avant d'ouvrir le serveur à d'autres clients.
- **Critère de sortie de G1** (un développeur extérieur écrit un client à partir des seuls documents) non éprouvé au sens strict : le prototype Godot a été écrit avec le code du serveur sous les yeux.
- **Thèmes.** La section `[menu]` et l'image `menu` sont conservées dans le JSON mais le client ne les utilise pas.
- **Catalogue embarqué sans version.** `catalogue.json` sert à la page « Cartes » et ne porte pas de version propre ; en partie, le catalogue vient de `debut_partie`.
- **Petits écrans.** Partie, salons, catalogue et réglages du client Godot vérifiés sous Linux en 360 × 640, 480 × 800, 800 × 360 et 1152 × 648 ; pas sur un petit téléphone réel. Le menu principal et le formulaire de connexion ne sont pas vérifiés en paysage bas.
- **Message « Adresse invalide ».** Le client Godot l'affiche pour tout échec d'ouverture de la connexion, y compris une permission manquante.

## Limitations acceptées à la clôture de la V4

- Rejoindre un salon de duel se fait depuis la liste seulement, pas par son code.
- Le client Godot n'enregistre pas les statistiques du solo.
- Aucun test automatisé dans le dépôt Godot (à la clôture de la V4).
- La reprise après coupure et la mise en arrière-plan n'ont pas été constatées sur téléphone.
- Fluidité et latence n'ont pas été mesurées.
- Sur Android, l'export doit déclarer la permission `INTERNET` et imposer le portrait ; un téléphone géré par une entreprise peut refuser l'installation d'un APK.

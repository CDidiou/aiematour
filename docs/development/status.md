# État du projet

Ce document est l'unique référence de l'état constaté du projet, au 31 décembre 2026. Il décrit l'état présent, pas l'historique : une information périmée est remplacée, non ajoutée à la suite. Il distingue ce qui est décidé, ce qui est réalisé dans le code et ce qui est validé. Une fonctionnalité implémentée n'est pas considérée comme validée tant que les tests ou essais prévus n'ont pas été exécutés. Les objectifs et leurs critères sont dans `roadmap.md`, les arbitrages dans `decisions.md`.

## Synthèse

| Élément | État | Commentaire |
|---|---|---|
| V1 — jeu solo contre l'IA | Réalisée | Le solo passe désormais par le serveur (voir V3). |
| V2 — démonstrateur de duel LAN | Close | Écarts acceptés consignés dans `decisions.md`. |
| V3 — client pur et serveur indépendant | Close | Essais manuels du porteur concluants : duel sur deux PC du même réseau local, solo sous Windows. Tag `V3`. |
| V4 — client Godot | Close | Godot est le client (PC et Android). Limitations acceptées : pas d'entrée dans un salon par son code, pas de statistiques du solo. |
| V5 — connexion et salons | Engagée | Étape 1 réalisée, à valider sur PC et téléphone. Étape 2 réalisée ; exécutable à valider sous Windows. Étape 3 réalisée, à essayer sur téléphone. Étape 4 réalisée ; **critères de sortie non constatés** : aucun essai depuis un réseau extérieur (`roadmap.md`). |
| V6 — spectateurs | Engagée | Étapes 1 (serveur) et 2 (client Godot) réalisées ; à essayer sur PC et téléphone. |
| V7 — comptes et invités | Engagée | Étape 1 (remise à niveau) réalisée : code d'accès lu dans le `.env` du dossier de lancement et refusé dans le YAML, version annoncée tirée d'une source unique, CI du client dirigée vers le serveur courant . Étape 2 (refactorisation) réalisée : le serveur réseau est découpé en composants, protocole et comportement inchangés. Étape 3 (contrat des comptes) rédigée : `contracts/joueurs/` et `authentification/protocole-2.md`. Étape 4 (tranche invité) réalisée : protocole 2.0, vérification des tickets, serveur de joueurs en mode invité, client Godot adapté, découverte et saisie d'adresse retirées. Étape 5 (règles des invités) réalisée : refus par instance, limite de connexions invitées par adresse, mention des duels qui ne comptent pas. Étape 6 (comptes et annuaire) réalisée : comptes créés par l'administrateur, premier écran du client, session conservée et révocable, serveurs de jeu à plusieurs adresses, instance privée. Étape 7 (résultats et statistiques) réalisée : résultats signés par l'instance, file d'attente sur disque, statistiques et annulation sur le serveur de joueurs, affichage dans le client ; critères de sortie vérifiés sous Linux sur une seule machine, **pas sur téléphone ni sous Windows**. Étape 8 (versions) réalisée : versions minimales réglées sur le serveur de joueurs, client trop ancien invité à se mettre à jour, serveur de jeu trop ancien refusé par le client, `versions.md` publié. Étape 9 (inscription et gestion du compte) réalisée : inscription par code d'invitation, changement de mot de passe, adresse e-mail facultative, mot de passe de 8 caractères au moins ; critères de sortie vérifiés sous Linux, **pas sur téléphone**. Le signal de vie des serveurs de jeu est écarté. Phase A du socle graphique réalisée : thèmes publiés par serveur de jeu, téléchargés, vérifiés et mis en cache par le client, `medieval` retiré de l'export ; critères de sortie vérifiés sous Linux, **ni sur PC Windows ni sur Android**. Phase B réalisée : choix du thème depuis le salon, aperçu dans le client, historique, retour arrière et thème par défaut en ligne de commande ; vérifiée sous Linux seulement. Mode amusant, tranche 1 réalisée (`resources/portraits.md`) : essayée avec les images de référence. Tranche 2 réalisée (échange des selfies) : essayée avec des images fabriquées, **sans vrai selfie, ni sur PC Windows ni sur Android**. |
| V8 et V9 | Non commencées | Intentions seulement (`roadmap.md`). |

## Ce qui existe

**Serveur** (Python, WebSocket, protocole VP1.0, autorité sur la partie, simulation à 20 Hz) :

- connexion par ticket du serveur de joueurs (signature Ed25519, usage unique, 120 s), pseudo imposé aux invités ;
- spectateurs des duels : liste, admission, diffusion des états avec les deux énergies, résultat et revanche ;
- accès Internet derrière un proxy inverse : code d'accès pour l'extérieur, limites de débit, de joueurs et de parties ;
- salons à code court de 5 caractères, plusieurs salons par serveur, duel et solo ; en fin de partie le salon repasse à `attente` ;
- solo : le client crée un salon solo, l'IA joue le camp B ; difficultés dont `cheat`, refusée sauf autorisation du serveur ;
- reprise de connexion par jeton (60 s par défaut), déduplication des actions, resynchronisation ;
- port 0 accepté et port réel annoncé ; arrêt automatique sur inactivité ou durée maximale, désactivé par défaut ; une seule commande, `aiematour-serveur`, pour le solo et le duel ;
- `welcome` annonce la version du contrat statique (`version_contrat`) ; `refus.code` est une énumération fermée de 20 valeurs, dont le serveur n'émet aucune autre (test).

**Client Godot** (GDScript, dépôt séparé ; tag `v1.0` au premier démonstrateur, tag `v1.1` à la clôture de G2), exporté pour Android et Windows :

- une connexion (pseudo, adresse et port mémorisés), puis le choix solo (avec difficulté) ou duel ; retour à ce choix sans reconnexion ; salons de duel : créer, rejoindre depuis la liste, se déclarer prêt ;
- partie : terrain (retourné pour le camp B), tours, soldats et tirs interpolés, énergie, six cartes, abandon, résultat, rejouer ;
- reprise de partie par jeton après une coupure ; bouton retour d'Android ; orientation portrait ;
- réactions 😂 et 😡 animées, visibles aussi par l'émetteur ;
- ressources chargées par **thème** : `classic` embarqué, les autres téléchargés du serveur de joueurs (`resources/themes.md`) ; images désignées par les identifiants logiques de `ressources.json`, couleurs de la partie, polices et sons ; repli dessiné ou silencieux si une ressource manque ;
- choix du thème sur l'écran Solo / Duel et dans le salon, avec aperçu, mémorisé par serveur de jeu ; réglages : difficulté du solo ; catalogue des six personnages ;
- en partie : noms de l'adversaire et du joueur, six cartes sur une ligne en portrait, forces et faiblesses de la carte choisie, portées affichées ou masquées (bouton, ou touche P), touches 1 à 6.

**Contrat publié** (dossier `contracts/`, `network/protocol.md`) :

- 24 schémas JSON générés depuis le code, `constantes.json` (terrain, rivière, camps, tours, simulation, limites), `ressources.json` (identifiants logiques d'images), `catalogue.json`, 35 exemples de messages (27 valides, 8 invalides) ;
- les tests échouent si ces fichiers divergent du code ; `python -m aiematour.common.contrats --verifier` fait le même contrôle à la main.

## Validation

| Point | État |
|---|---|
| Suite automatisée | Serveur de jeu : 886 réussis (Linux) ; serveur de joueurs : 143 réussis ; mypy sans erreur |
| Poste du porteur (Windows) | 1 547 réussis, 0 échec, 11 ignorés, après G0 et G1 ; non réexécuté depuis |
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
| V5 étape 4, `wss://` à travers Caddy : refus sans code, partie solo, coupure du proxy et reprise | Essayé sous Linux sur une seule machine, avec un certificat local (`tests/integration/internet.gd`) |
| V6, duel avec un spectateur : attente, partie, coupure, résultat, revanche, fermeture | Essayé sous Linux sur une seule machine (`tests/integration/spectateur.gd`) ; **pas sur téléphone** |
| V7 étape 4, ticket puis solo, duel et spectateur, code d'accès à travers un relais simulé | Essayé sous Linux sur une seule machine (Godot 4.8 sans affichage) ; **pas sur téléphone, ni sous Windows, ni à travers Caddy** |
| V5 étape 4, solo et duel depuis un réseau extérieur, certificat public | **Non fait** |
| V7 étape 7, deux serveurs réels : serveur de joueurs arrêté, serveur de jeu tué puis relancé, retransmission, interruption, duel avec invité, annulation | Essayé sous Linux sur une seule machine, avec des clients de test |
| V7 étape 7, statistiques dans le client Godot | Valeurs nulles vérifiées sans affichage (Godot 4.8) ; mise en page non vue, **pas sur téléphone** |
| V7 étape 8 : ancien client (1.5.0) face au nouveau serveur de joueurs ; serveur de jeu trop ancien simulé par un minimum élevé | Essayé sous Linux sans affichage ; **pas sur téléphone** |
| V7 étape 9 : inscription, partie, adresse et mot de passe dans le client Godot | Essayé sous Linux sans affichage ; écrans vus au format 480 × 800 ; remontée du formulaire au-dessus du clavier **non essayée** |
| Phase A : liste, téléchargement, application, cache, fichier corrompu, serveur sans le thème, partie solo en `medieval` | Essayé sous Linux (`tests/integration/themes.gd`, écrans vus au format 480 × 800) ; **pas sur PC Windows ni Android** |
| Phase B : choix dans le salon, verrouillage après « Prêt », aperçu | Essayé sous Linux (`tests/integration/themes.gd`, écrans vus en 480 × 800 et 800 × 360) ; **pas sur PC Windows ni Android**, ni avec deux joueurs |
| Mode amusant : case grisée ou proposée, téléchargement, cache, retrait, partie | Essayé sous Linux (`tests/integration/amusant.gd`, écrans vus en 480 × 800) ; **pas sur PC Windows ni Android** |
| Selfies : âge, consentement, propositions, accord par serveur, effacement | Essayé sous Linux (`tests/test_selfies.py`, `tests/integration/selfie.gd`) ; le sélecteur de photos n'est **essayé sur aucun appareil** |
| Essai du duel hors cas nominal (coupure Wi-Fi, etc.) | Non fait |

## Écarts et points ouverts

- **Exécutable.** `launcher.py` ne lance plus que le serveur ; construit avec PyInstaller sous Linux, pas encore sous Windows. Les fichiers `.bat` et `scripts/`, absents de l'archive de revue, restent à vérifier.
- **Exposition à Internet.** Le code d'accès est partagé et circule en clair sur le réseau local. Les connexions qui n'ont pas encore envoyé `hello` ne sont pas plafonnées ; le délai du handshake les borne dans le temps.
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

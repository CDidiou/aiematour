# Vision produit AieMaTour

- **Statut :** Référence stratégique
- **Domaine :** Produit
- **Dernière vérification :** 2026-12-15
- **Documents associés :** `development/roadmap.md`, `development/decisions.md`, `development/status.md`, `engine/rules.md`, `evolution/evolution_salons_duel_spectateurs.md`

## 1. Finalité

AieMaTour (« La Bataille des Tours ») est un jeu de stratégie **en temps réel**. Deux camps déploient des personnages, gèrent leur énergie et composent avec les forces et faiblesses de chacun pour détruire les tours adverses. Les règles sont décrites dans `engine/rules.md`.

Ce jeu est un projet personnel, non commercial, qui a pour finalité l'apprentissage du codage.

Le produit permet de jouer seul contre l'IA et, à terme, à deux via un serveur de parties. Il doit rester jouable sans compte, sans Internet et sans service externe.

La priorité actuelle est de consolider le jeu solo existant et d'achever un duel LAN fiable.

## 2. Expérience recherchée

- Une partie solo complète et agréable, qui ne se dégrade pas lorsque le réseau évolue.
- Un duel entre deux joueurs sur un réseau local : l'un crée un salon et communique son identifiant, l'autre le rejoint.
- Des coupures réseau compréhensibles et récupérables dans la fenêtre de reconnexion.
- Une expérience identique en solo et en duel du point de vue du joueur : seuls l'adversaire et le lieu d'exécution changent.


## 3. Principes directeurs

1. **Autorité serveur :** pour une partie réseau, le serveur est la source de vérité de l'état du jeu et des autorisations. Masquer une commande dans le client ne suffit pas.
2. **Séparation des responsabilités :** le salon organise les participants et les accès ; la partie porte la simulation ; la connexion est éphémère ; l'identité du joueur lui survit pendant la reprise.
3. **Client découplé :** le client consomme une interface de partie et un état d'affichage, sans dépendre du moteur ni des mécanismes internes du serveur.
4. **Contrats explicites :** les composants communiquent par des interfaces et des messages documentés et validés. Les versions client, serveur et protocole sont explicitement compatibles.
5. **Mode solo et invités préservés :** aucune évolution réseau, graphique ou de comptes ne doit rendre le solo ou le jeu en invité dépendant d'un service externe.
6. **Évolutivité sans sur-ingénierie :** on prépare les responsabilités et les contrats nécessaires aux évolutions plausibles, sans implémenter leurs fonctionnalités ni multiplier les abstractions.
7. **Règles stables :** une évolution technique ne modifie pas les règles du jeu sans décision explicite.

## 4. Périmètre actuel (V2)

La V2 vise un **démonstrateur jouable du duel LAN entre deux joueurs invités**, en conservant le client graphique actuel fondé sur Tkinter pour le menu et Pygame pour la partie. Le serveur est autoritaire pour toute partie réseau.

Le parcours de référence est volontairement simple : un joueur héberge/crée un salon et communique son identifiant ; le second joueur rejoint ce salon. Le démonstrateur doit fonctionner sur deux machines physiques du même réseau local.

Le mode solo V1 est préservé : il ne passe pas par un serveur et ne doit pas être refondu pour livrer V2.

**Référence du solo V1 (2026-12-17).** Le solo V1 est une partie contre l'IA lancée depuis le menu, jouée à la souris et au clavier (sélection, placement, affichage des portées, sortie avec `Échap`). Il n'a ni pause ni relance par touche : pour rejouer, le joueur revient au menu. Cet état, aligné sur le parcours du duel (une nouvelle partie est une nouvelle création), est le point de départ pour V2 et V3.

La découverte automatique LAN et la préparation d'une structure de snapshot pouvant représenter plusieurs catégories de participants peuvent être réalisées en fin de V2 comme fonctionnalités complémentaires. Elles ne conditionnent pas la livraison du démonstrateur de duel.

Sont hors V2 : migration du client vers Pygame unifié ou Godot, généralisation du mode solo en client-serveur, spectateurs effectivement admis dans un salon ou une partie, comptes et profils, matchmaking, serveurs publics et Internet, client Android, nouvelle IA et nouvelles cartes.

Le détail du périmètre, les critères de sortie et l'ordre des travaux sont dans `roadmap.md`. Les règles de cycle de vie, de reconnexion et de participants sont dans `decisions.md`.

## 5. Trajectoire

Ces versions sont des **intentions**, non des engagements. Chacune doit être arbitrée (périmètre, critères d'acceptation) avant d'être planifiée dans la roadmap.

| Version | Contenu | Nature | Statut |
|---|---|---|---|
| V1 | Solo contre l'IA | Fonctionnelle | Terminée |
| V2 | Solo préservé + démonstrateur du duel LAN | Fonctionnelle | En cours |
| V3 | Évolution du mode solo : passage à une exécution client-serveur locale | Architecture / fonctionnelle | Piste |
| V4 | Évolution technologique du client : Pygame unifié, puis étude et éventuel portage Godot | Technique / expérience client | Piste |
| V5 | Gestion unifiée des connexions aux serveurs et des salons côté client | Technique / fonctionnelle | Piste |
| V6 | Spectateurs | Multijoueur | Piste |
| V7 | Comptes, profils et statistiques persistantes | Infrastructure / fonctionnelle | Piste |
| V8 | IA moins aléatoire | Gameplay | Piste |
| V9 | Plusieurs cartes | Gameplay | Piste |

### 5.1. V3 — Généralisation client-serveur du mode solo

Le mode solo évolue pour utiliser lui aussi un serveur de parties local. Le client communique alors avec le serveur par le protocole, comme en duel, et le serveur exécute la simulation contre l'IA.

Cette évolution ne doit pas rendre le solo dépendant d'Internet, d'un compte ou d'un serveur distant. Le serveur local est lancé et géré sur la machine du joueur. Les modalités précises (démarrage, arrêt, choix du serveur et parcours utilisateur) sont à arbitrer et à planifier avant réalisation.

### 5.2. V4 — Évolution technologique du client

La première évolution envisagée est l'unification de l'interface graphique sous Pygame, en remplaçant le menu Tkinter. Dans un second temps, Godot pourra être étudié puis éventuellement adopté.

Le portage Godot n'est pas acquis par la seule inscription de cette piste dans la vision. Il devra faire l'objet d'une évaluation et d'une décision distinctes, notamment au regard des coûts de portage, des besoins du jeu et des plateformes visées.

Le passage du solo en client-serveur (V3) et la migration du client (V4) sont deux évolutions indépendantes : le changement de moteur graphique ne doit pas être un prérequis à la généralisation client-serveur du solo.

### 5.3. V5 — Gestion des connexions aux serveurs

Le client doit pouvoir gérer de manière cohérente les différents modes de connexion : serveur local, serveur hébergé par un joueur ou serveur distant/dédié. La création d'un salon est indépendante du mode de déploiement du serveur.

L'ouverture Internet, les serveurs publics, le matchmaking, la traversée NAT et les relais restent des sujets à arbitrer séparément.

### 5.4. V6 à V9 — Évolutions fonctionnelles

- **V6 — Spectateurs :** permettre à des participants de suivre une partie sans prendre part à la simulation. Les autorisations et les données diffusées doivent être adaptées à leur rôle.
- **V7 — Comptes :** introduire une identité persistante, des profils et des statistiques, sans rendre le compte obligatoire pour le solo ou les parties invitées.
- **V8 — IA moins aléatoire :** améliorer le comportement de l'adversaire sans coupler l'IA au transport réseau ou à l'interface.
- **V9 — Plusieurs cartes :** étendre le contenu jouable sans modifier implicitement les règles existantes.

## 6. Trajectoire des dépôts

Le découpage actuel est un seul dépôt. Une séparation en dépôts distincts (serveur, client, comptes, protocole) n'est envisagée que si elle devient nécessaire, par exemple pour un second client dans une autre technologie. Elle sera alors planifiée dans la roadmap.

## 7. Ce qui relève des autres documents

- `roadmap.md` : ordre des travaux, dépendances, critères de sortie, tags Git.
- `decisions.md` : arbitrages actés et invariants.
- `evolution_*.md` : études et propositions non arbitrées.
- `status.md` : état constaté du code et des tests.
- `architecture/`, `protocol/`, `server/`, `client/`, `engine/` : contrats et conceptions techniques.

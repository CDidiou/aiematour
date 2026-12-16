# Vision produit AieMaTour

- **Statut :** Référence stratégique
- **Domaine :** Produit
- **Dernière vérification :** 2026-12-15
- **Documents associés :** `development/roadmap.md`, `development/decisions.md`, `development/status.md`, `engine/rules.md`, `evolution/evolution_salons_duel_spectateurs.md`

## 1. Finalité

AieMaTour (« La Bataille des Tours ») est un jeu de stratégie **en temps réel**. Deux camps déploient des personnages, gèrent leur énergie et composent avec les forces et faiblesses de chacun pour détruire les tours adverses. Les règles sont décrites dans `engine/rules.md`.

Le produit permet de jouer seul contre l’IA et, à terme, à deux via un serveur de parties. Il doit rester jouable sans compte, sans Internet et sans service externe.

La priorité actuelle est de consolider le jeu solo existant et d’achever un duel LAN fiable.

## 2. Expérience recherchée

- Une partie solo complète et agréable, qui ne se dégrade pas lorsque le réseau évolue.
- Un duel entre deux joueurs sur un réseau local : l’un crée un salon et communique son identifiant, l’autre le rejoint.
- Des coupures réseau compréhensibles et récupérables dans la fenêtre de reconnexion.
- Une expérience identique en solo et en duel du point de vue du joueur : seuls l’adversaire et le lieu d’exécution changent.

## 3. Principes directeurs

1. **Autorité serveur :** pour une partie réseau, le serveur est la source de vérité de l’état du jeu et des autorisations. Masquer une commande dans le client ne suffit pas.
2. **Séparation des responsabilités :** le salon organise les participants et les accès ; la partie porte la simulation ; la connexion est éphémère ; l’identité du joueur lui survit pendant la reprise.
3. **Client découplé :** le client consomme une interface de partie et un état d’affichage, sans dépendre du moteur ni des mécanismes internes du serveur.
4. **Contrats explicites :** les composants communiquent par des interfaces et des messages documentés et validés. Les versions client, serveur et protocole sont explicitement compatibles.
5. **Mode solo et invités préservés :** aucune évolution réseau, graphique ou de comptes ne doit rendre le solo ou le jeu en invité dépendant d’un service externe.
6. **Évolutivité sans sur-ingénierie :** on prépare les responsabilités et les contrats nécessaires aux évolutions plausibles, sans implémenter leurs fonctionnalités ni multiplier les abstractions.
7. **Règles stables :** une évolution technique ne modifie pas les règles du jeu sans décision explicite.

## 4. Périmètre actuel (V2)

La V2 livre le **solo contre l’IA** et le **duel LAN entre deux joueurs invités**, avec un client Pygame unique et un serveur autoritaire.

Sont explicitement hors V2 : spectateurs, comptes et profils, matchmaking, découverte publique, serveurs publics et Internet, client Android, migration de client, nouvelle IA, nouvelles cartes.

Le détail du périmètre, les critères de sortie et l’ordre des travaux sont dans `roadmap.md` (§1.1 et §6). Les règles de cycle de vie, de reconnexion et de participants sont dans `decisions.md`.

## 5. Trajectoire

Ces versions sont des **intentions**, non des engagements. Chacune doit être arbitrée (périmètre, critères d’acceptation) avant d’être planifiée dans la roadmap.

| Version | Contenu | Nature | Statut |
|---|---|---|---|
| V1 | Solo uniquement | Fonctionnelle | Terminée |
| V2 | Solo + duel LAN | Fonctionnelle | En cours |
| V3 | Évolution du client et du mode solo | Technique | Piste |
| V4 | Spectateurs | Multijoueur | Piste |
| V5 | Comptes | Infrastructure | Piste |
| V6 | IA moins aléatoire | Gameplay | Piste |
| V7 | Plusieurs cartes | Gameplay | Piste |

Points ouverts, à trancher avant de planifier la V3 :

- **Technologie du client :** une migration vers Godot est envisagée mais n’est pas décidée. Elle dépend du prototype Android (`roadmap.md`, étape 4).
- **Architecture du solo :** l’idée d’héberger aussi les parties solo par un serveur local, de sorte que le client ne parle plus qu’au protocole réseau, n’est pas arbitrée. Elle doit être étudiée dans un document `evolution_*.md`, en particulier au regard d’Android, puis, si elle est retenue, inscrite dans `decisions.md`.
- **Numérotation des comptes :** leur rattachement à une version fonctionnelle a varié ; la roadmap en fixe seulement la dépendance technique.

## 6. Trajectoire des dépôts

Le découpage actuel est un seul dépôt. Une séparation en dépôts distincts (serveur, client, comptes, protocole) n’est envisagée que si elle devient nécessaire, par exemple pour un second client dans une autre technologie. Elle sera alors planifiée dans la roadmap.

## 7. Ce qui relève des autres documents

- `roadmap.md` : ordre des travaux, dépendances, critères de sortie, tags Git.
- `decisions.md` : arbitrages actés et invariants.
- `evolution_*.md` : études et propositions non arbitrées.
- `status.md` : état constaté du code et des tests.
- `architecture/`, `protocol/`, `server/`, `client/`, `engine/` : contrats et conceptions techniques.

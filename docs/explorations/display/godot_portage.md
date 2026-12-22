# AieMaTour : passage à Godot

- **Migrer à la fin de la V3.** La V3 n'est pas close : l'essai manuel du duel sur deux PC et celui du solo sous Windows restent « non vérifiés » dans `status.md`. Le client Pygame-ce vient juste d'être stabilisé (coordonnées logiques, zones, effets d'emoji) et il est la référence pour le PC.
- **Évaluer maintenant est pertinent.** Le serveur est déjà indépendant du client (aucun import de Pygame dans `server/` ni `common/`, aucun import du serveur dans le client, vérifiés par `tests/architecture`). Le protocole VP1.0 est versionné, avec reprise de connexion et déduplication des actions. 
- **Objectif :** seulement Android. Sur PC seul, Godot remplacera un client qui marche, pour un gain surtout esthétique. Pour le mobile, Pygame-ce n'a pas de solution sérieuse et Godot est un bon choix.


## 1. Godot ou client web ?

**Apporte**

- Export Windows, Linux, macOS, Android et iOS depuis un seul projet.
- Mise à l'échelle, ancrages et conteneurs : la couche `Resolution` et le calcul de zones logiques de `terrain.md` n'ont plus lieu d'être.
- Tactile, animations, particules, audio, polices et images gérés par le moteur (plus de problème de police d'emoji).

**Coûte**

- Réécriture complète du client (environ 5 800 lignes de Python aujourd'hui : menu, écrans, rendu, session, tampon). Le serveur et le protocole restent.
- Perte de la suite de tests Python du client : à remplacer (GUT et tests de bout en bout, section 8).
- Chaîne d'outils : Godot et modèles d'export ; Android SDK et JDK ; **iOS exige un Mac et un compte Apple Developer payant**.
- Deux clients à maintenir tant que Pygame-ce reste le client PC de référence.

Le client web mérite une évaluation si le mobile est surtout un confort.

## 2. Contrats : correspondance avec le protocole existant

Le client Godot dialogue avec le serveur actuel, sans couche REST intermédiaire.

| Contrat | Messages VP1.0 existants |
|---|---|
| `StartSession` | `creer_salon` / `rejoindre_salon`, `pret`, puis `debut_partie` et premier `snapshot` ; en solo, salon solo démarré par le serveur |
| `EndSession` | `abandonner` (en cours de partie), `quitter_salon` ; fin de partie signalée par le serveur (`partie_finished`, résultat) |
| `PlayTurn` | **N'existe pas.** Équivalent : message `action` (`action_type: "poser_personnage"`, avec `action_id`), résultat par `action_result` |
| `GetSessionState` | `snapshot` (au démarrage, à la reprise, ou sur `resync_request`) |
| `SelectCharacter` | Pas un message : choix purement local au client (la sélection n'est transmise qu'avec l'action de pose) |
| `SubmitReaction` | `reaction`, relayée en `game_event` (`event_type: "reaction"`), liste fermée de deux emoji |

À ajouter côté contrat, sans changer le protocole : un répertoire `contracts/` avec les **schémas JSON générés depuis les modèles** (`common/messages.py`) et des **exemples de messages** (fichiers dorés) que les tests Python et les tests Godot rejouent à l'identique.

Les DTO sont déjà séparés des objets métier : le serveur sérialise via `serializer.py` et valide via `deserializer.py`. La règle « ne pas transmettre les classes Python à Godot » est donc déjà respectée.

## 3. Décisions à consigner avant de planifier

Dans `decisions.md`, section « Portage mobile et Godot ».

| # | Décision | Position proposée |
|---|---|---|
| D1 | Quelles plateformes visées ? PC seul, Android, iOS | Android d'abord (outillage gratuit), iOS ensuite si le coût (Mac, compte) est accepté |
| D2 | Langage du client | GDScript (simple, support complet sur toutes les plateformes) |
| D3 | Solo sur téléphone | Pas de solo autonome comme sur la V2 : le téléphone se connecte à un serveur sur le PC ou le réseau local. |
| D4 | Un dépôt ou deux | Reste à arbitrer au moment de G4 ; `decisions.md` préfère deux dépôts. Dans les deux cas : ne pas déplacer `src/` |
| D5 | Réseau local sans TLS | Le protocole actuel est en `ws://` sur le LAN. Android et iOS limitent par défaut le trafic non chiffré : **à vérifier dans le prototype** (autorisation du trafic en clair ou réseau local, selon la plateforme) avant de promettre quoi que ce soit |
| D6 | Thèmes | Ne pas porter le TOML ; un `Theme` Godot suffit (section 7) |

## 4. Plan

**G0. Clore la V3 et figer le client Pygame** *(prérequis)*

- Faire les essais manuels restants (duel sur deux PC, solo sous Windows) et corriger les deux tests en échec déjà connus (thème `classic` absent de l'archive, catalogue de cartes).
- Pygame-ce reste le client PC de référence jusqu'à la parité de Godot. Ne plus y investir que dans les corrections ; la surimpression limitée au terrain et la zone de debug de `terrain.md` peuvent attendre : Godot les rend gratuites.
- *Sortie :* `status.md` à jour, suite verte hors les écarts connus.

**G1. Figer et publier le contrat**

- `network/protocol.md` complété : champs de `snapshot`, repères (terrain 432 x 576, camps A et B, rotation du camp B), rythme d'envoi des snapshots, fenêtre de reprise, ordre du handshake.
- Génération des schémas JSON depuis `common/messages.py` et fichiers dorés dans `contracts/`, avec un test Python qui valide les exemples.
- *Sortie :* un développeur qui ne connaît pas le code Python peut écrire un client à partir de ces seuls documents.

**G2. Prototype jetable**

- Projet Godot 4.x, un seul écran, `WebSocketPeer`, aucune interface soignée.
- Scénario de réussite, sur PC puis sur un téléphone Android du même Wi-Fi : handshake, salon solo, snapshots reçus, terrain et soldats interpolés sans saccade, pose d'un personnage par clic ou tap avec `action_result`, réaction avec les deux PNG, **pour les deux camps** (terrain tourné), coupure du Wi-Fi quelques secondes puis reprise de la même partie.
- *Sortie :* liste chiffrée de ce qui a marché, de ce qui a posé problème (trafic en clair, tactile, mise en arrière-plan) et une estimation du reste à faire.

**G3. Décision de migration** *(à consigner dans `decisions.md`)*

- Si G2 est concluant et D1 confirme le mobile : engager G4. Sinon : rester sur Pygame-ce (PC) et archiver le prototype.

**G4. Porter les écrans, dans l'ordre de ton texte**

1. Accueil et saisie adresse/port. 2. Salons (créer, rejoindre, liste). 3. Catalogue des six personnages. 4. Session de jeu. 5. Résultats et réglages.
- Architecture proposée dans ton texte conservée : `ApiClient` (WebSocket), `SessionManager` (phases, reprise), `GameManager`, `ThemeManager`, `NavigationManager`. `CharacterCard.tscn` réutilisée six fois, trois colonnes sur ordinateur, deux sur mobile.
- *Sortie :* partie solo puis duel complets jouables depuis Godot sur PC, sans Pygame.

**G5. Adapter au mobile**

- Interface tactile, orientations, mise en arrière-plan (la reprise doit couvrir la durée d'une interruption courte), saisie de l'adresse du serveur (clavier mobile, éventuellement code QR).
- *Sortie :* duel Android et PC sur le même réseau local.

**G6. Packaging et bascule**

- Exports, documentation, tests de bout en bout. Décider du sort du client Pygame-ce (conservé pour PC ou retiré), et du découpage en dépôts (D4).

## 5. Thèmes, emoji, ressources

- **Emoji :** PNG 128 x 128 transparents, déclarés comme ressources (`resources/emojis/emoji_rire.png`, `emoji_grr.png`). Aucune dépendance à une police d'emoji. La liste fermée de deux emoji vient du protocole.
- **Thèmes :** ne pas porter le chargeur TOML. Un `Theme` Godot (polices, `StyleBox`) suffit ; les couleurs de jeu (camps, énergie, résultats) tiennent dans un seul fichier de ressources. On perd les tests du chargeur, qui n'ont plus d'objet.
- **Personnages :** les six images actuelles sont réutilisées telles quelles.

## 6. Tests

Quatre niveaux :

1. **Python** : règles et protocole (suite actuelle du serveur, inchangée).
2. **Contrat** : mêmes fichiers dorés rejoués côté Python et côté Godot.
3. **Godot** : GUT pour la logique des managers (reprise, interpolation, conversion de coordonnées des deux camps).
4. **Bout en bout** : un vrai serveur Python lancé par un utilitaire de test (comme `tests/support/network/serveur_processus.py`) et Godot en mode sans fenêtre (`--headless`) qui joue un scénario court.

## 7. Points de vigilance

| Sujet | État / recommandation |
|---|---|
| Réseau mobile | Reprise par jeton déjà en place ; vérifier la durée de la fenêtre de reprise face à une mise en arrière-plan |
| Sécurité | Validation côté serveur déjà en place ; limite de 4 096 octets par message ; pas de TLS sur le LAN (voir D5) |
| Synchronisation | Le serveur fait autorité ; le client interpole ; le tick est indépendant de `seq` |
| Versions | `hello`/`welcome` refusent une version incompatible ; Godot doit annoncer la sienne |
| Ressources | Embarquées dans le client Godot ; PNG d'emoji partagés avec le client Pygame |
| Découverte du serveur | Non décidée (`decisions.md`) ; sur mobile, l'adresse se saisit à la main au début |
| Deux clients | Tant que Pygame-ce reste de référence, toute évolution de règle ou de protocole doit être testée avec les deux |

## 8. Premier objectif technique

Une partie complète, deux joueurs, depuis Godot, **sans Pygame** : accueil, catalogue des personnages, salon, session, pose d'une action, résultat. Le critère de réussite est le même ; il vient simplement après G1 et G2 plutôt qu'avant le contrat.

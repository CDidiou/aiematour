# Suivi de l’implémentation et des tests

- **Statut :** Référence opérationnelle — état constaté dans les documents et le code décrit
- **Domaine :** Développement, serveur, protocole et client
- **Dernière vérification documentaire :** 2026-12-17
- **Documents associés :** `development/decisions.md`, `protocol/specification.md`, `protocol/implementation.md`, `protocol/websocket_asyncio.md`, `development/roadmap.md`, `resources/architecture.md`

## 1. Objet et règle de lecture

Ce document décrit l’état d’implémentation et de validation tel qu’il ressort de l’audit consigné dans les sources. Les décisions normatives sont dans `development/decisions.md`.

Trois états doivent être distingués :

- **Décision actée** : le choix fonctionnel ou technique est fixé dans un document de référence.
- **Implémenté** : le code réalise ce comportement.
- **Testé** : des tests automatisés couvrent le comportement attendu.

Une décision actée n'implique donc pas que le code soit déjà aligné ni que les tests existent. Les éventuels écarts entre la décision et le code sont des travaux de réalisation, pas des décisions encore ouvertes.

Toute modification ultérieure d’une décision actée doit être arbitrée dans `development/decisions.md`, puis répercutée dans la spécification, l’implémentation et les tests concernés.

## 2. Suivi des quinze sujets de décision

| # | Sujet | Règle actée | Référence principale | Réalisation / validation restante |
|---|---|---|---|---|
| 1 | Cycle de vie connexion, session, salon et partie | Actée | `development/decisions.md` §2 à §5 | Fait : `test_acceptance_lan.py` et tests de salons |
| 2 | Cardinalités des salons | Deux joueurs maximum par salon ; un seul salon actif par joueur ; aucun spectateur ; aucun troisième joueur | `development/decisions.md` §2 et §11.1 | Fait : `capacite_non_supportee`, troisième joueur refusé (`salon_complet`) |
| 3 | États et transitions des salons | États `attente`, `en_cours`, `ferme` ; transfert de propriété au joueur restant si le propriétaire quitte un salon en attente ; annulation du prêt à la déconnexion ; fermeture lorsque les deux joueurs ont quitté | `development/decisions.md` §2 et §11.1 | Fait : `test_lobby_manager.py` et tests réseau de salons |
| 4 | Handshake `hello`, `welcome`, `connexion`, `connecte` | Actée : version vérifiée au handshake ; refus et fermeture si incompatible ; connexion par création ou reprise ; nouveau jeton remis après reprise | `development/decisions.md` §4 | Fait |
| 5 | Jetons | Jetons opaques générés par `secrets.token_urlsafe(32)` ; un jeton de session par joueur ; jeton propriétaire distinct ; durée explicite ; révocation à la fermeture de session ; rotation après reconnexion réussie ; aucun jeton révoqué réutilisé ; reprise valable 60 s | `development/decisions.md` §5 et §11.2 | Fait côté serveur (rotation, expiration à 60 s, remplacement de connexion code 4001) ; jeton propriétaire distinct sans message réseau |
| 6 | Typage des payloads | Compléter les modèles Pydantic pour `game_event.data`, `statistiques`, `mode`, `difficulte` et `reason` ; modèles spécifiques par type d'événement ; codes `reason` stables | `development/decisions.md` §11.3 | Compléter les modèles et les tests |
| 7 | Séquencement et doublons | Actée | `development/decisions.md` §6 et §7 | Doublons et trous de `seq` testés côté serveur et côté client (`LiaisonServeur` jette les doublons et signale les trous ; `PartieReseau` envoie un `resync_request`) |
| 8 | Tick et application des actions | Actée : simulation et séquencement des messages restent distincts ; application des commandes au tick défini | `development/decisions.md` §6 et §7 ; `server/simulation_loop.md` | Fait (2026-12-15) : voie de pose unique (`programmer_poser`), appliquée au début du tick, `action_result` livré après l'exécution |
| 9 | Snapshots et resynchronisation | Actée : snapshot complet ; `resync_request` côté client, réponse par `snapshot`, sans message serveur `Resync` dédié | `development/decisions.md` §8 | Fait côté serveur ; critère 11 : moitié serveur seulement, la détection de trou de `seq` revient au client |
| 10 | Catalogue des erreurs | Trois catégories : erreur de protocole, refus métier, erreur serveur ; un refus métier ne ferme pas automatiquement la connexion ; une violation grave peut entraîner sa fermeture | `development/decisions.md` §11.4 | Catalogue des refus au §4.5 ; conséquences testées |
| 11 | Heartbeat, déconnexion, reconnexion et abandon | Suspension immédiate de la simulation dès la déconnexion ; partie conservée 60 s ; reprise avant expiration ; abandon à 60 s ; heartbeat distinct de l'activité métier et ne prolongeant pas seul le délai | `development/decisions.md` §5 et §11.2 | Fait : suspension immédiate, reprise, abandon à 60 s, déconnexion des deux joueurs |
| 12 | Compatibilité des versions | Pour la V1, version incompatible : `version_acceptee = false`, puis fermeture ; évolution postérieure à la 1.0 hors périmètre | `development/decisions.md` §4 | Fait |
| 13 | Tests de contrat | Tests indépendants du moteur pour messages valides/invalides, champs obligatoires/inconnus, types, limites, versions, séquences, transitions et sérialisation | `development/decisions.md` §11.5 | Fait |
| 14 | Résultats classés, invités et solo | Solo : statistiques locales ; duel entre joueurs identifiés : statistiques serveur ; duel invité : non classé, sans statistiques officielles ; triche : jamais classée | `development/decisions.md` §11.6 | Implémenter et tester la séparation des statistiques |
| 15 | Autorisation du mode triche | `features.cheat_mode` dans `config/serveur.yaml` (exposé sous le nom `triche_autorisee`), annoncé dans `welcome` ; choix à la création du salon, figé pour la partie ; refus avec deux joueurs humains ; serveur seul autorisateur ; partie non classée irréversiblement | `development/decisions.md` §11.7 | Fait : `triche_interdite`, annonce dans `welcome` ; pause volontaire retirée (2026-12-18) |

## 3. Architecture de transport retenue

Le choix d'architecture est acté :

- **Serveur :** Python `asyncio` avec `websockets`.
- **Client :** `websockets.sync` (déjà dépendance du projet, version ≥ 17.4), dans un fil dédié de `client/liaison.py` ; la boucle Pygame ne touche jamais la socket (voir §8). `websocket-client` n'est pas retenu.
- Le moteur et le mode solo n'importent pas `websockets` : seul `client/liaison.py` le fait.
- `BoucleServeur` conserve son thread à 20 Hz ; les échanges avec la boucle `asyncio` passent par des snapshots indépendants et un transfert thread-safe, notamment `loop.call_soon_threadsafe`.

Référence : `development/decisions.md` §11.8 et `protocol/websocket_asyncio.md`.

## 4. Travaux de validation restants

Les points ci-dessous ne sont pas des arbitrages supplémentaires. Ils indiquent ce qui doit être fait pour rendre les décisions effectives.

### 4.1. Tests de contrat et de protocole

Les tests de contrat indépendants du moteur sont indiqués comme réalisés dans le tableau des décisions.

Le suivi doit distinguer :

- Les tests déjà implémentés.
- Les tests effectivement exécutés et passants.
- Les couvertures manquantes.
- Les tests d'intégration restant à réaliser.

La validation de la V2 doit notamment confirmer la couverture des messages valides et invalides, des séquences, des transitions de connexion, du handshake, des snapshots et de la resynchronisation.

La détection des trous de séquence par le client reste un travail distinct de la validation des doublons côté serveur.

### 4.2. Déconnexion et reconnexion

À couvrir :

- suspension immédiate ;
- absence de progression du tick pendant la suspension ;
- reconnexion avant 60 secondes ;
- expiration et abandon à 60 secondes ;
- déconnexion des deux joueurs ;
- refus d'un ancien jeton révoqué ;
- heartbeat qui ne repousse pas indéfiniment l'échéance.

### 4.3. Placement différé

Le client programme une commande ; l'accusé de mise en file ne vaut pas acceptation du placement. Le résultat métier est communiqué après l'exécution effective de la commande, qu'elle soit acceptée ou refusée (contrat : `development/decisions.md` §7).

**État (2026-12-15) :** réalisé et testé côté serveur (`test_game_manager_actions.py`, `test_game_exchanges.py`, `test_acceptance_lan.py`) et dans le client local (`PartieLocale.retirer_resultats`, `tests/client/test_partie_locale.py`). Le chemin de repli de `client/controls.py` qui posait directement sur `Partie` a disparu avec `PartieClient` (2026-12-17) : les contrôles envoient `PartieClient.poser()` et la boucle lit `retirer_resultats()`.

### 4.4. Codes de refus du serveur

Un `refus` ne ferme pas la connexion. Codes émis :

- identification : `non_identifie`, `deja_identifie`, `jeton_invalide` ;
- salons : `mode_invalide`, `deja_dans_un_salon`, `salon_introuvable`, `salon_complet`, `salon_solo_prive`, `pas_dans_un_salon`, `salon_non_disponible`, `capacite_non_supportee`, `triche_interdite`, `partie_en_cours` ;
- parties : `partie_non_demarree`, `partie_inconnue`, `action_id_reutilise` ;
- divers : `operation_non_supportee`.

## 5. Ressources et thèmes du client

Conception : `resources/architecture.md`. Ce tableau remplace l'ancien suivi des ressources (étapes 1 à 6, dernier test daté du 08/12/2026) ; l'état ci-dessous a été relevé dans le code, pas repris des anciennes cases.

| Étape d'origine | État | Constat dans le code | Reste à faire |
|---|---|---|---|
| 1. Socle des thèmes | Fait | `theme.py`, `theme_loader.py`, tests dans `tests/resources/` (chemins, liens symboliques, six images obligatoires) | Exécuter Ruff sur le paquet ; évaluer la course entre validation et ouverture d'un fichier (faible priorité) |
| 2. Gestionnaire central | Fait | `GestionnaireRessources` (`image`, `police`, `son`, `precharger`, `fermer`), `ChargeurRessources`, adaptateurs Pygame et Tkinter ; `tests/resources/test_gestionnaire_ressources.py` couvre caches, préchargement, fermeture idempotente et refus après fermeture | Couvrir le critère du §9.9 de `resources/architecture.md` encore absent : l'isolation d'une erreur de nettoyage |
| 3. Intégration du menu Tkinter | Partielle | `client/menu/menu.py` construit le gestionnaire et dérive sa palette du thème (`_palette_menu`) | Vérifier les styles encore codés en dur. Le menu sera remplacé par un menu Pygame à la version V4 de la roadmap |
| 4. Intégration du jeu Pygame | Partielle | `client/game.py` crée le gestionnaire ; `client/display.py` lit le thème mais garde des couleurs de repli (`defaut=`) | Retirer ou justifier les couleurs de repli ; intégrer les sons du jeu |
| 5. Thèmes multiples | Non commencé | Un seul thème (`resources/themes/classic.toml`) ; sélection par `display.theme` | Deuxième thème (idées de palettes : `archive/ui_notes.md`), test de changement au redémarrage |
| 6. Packaging | Non vérifié | Aiguillage `--aiematour-jeu` dans `client/__main__.py` pour l'exécutable | Inclusion de `resources/`, chemins sous PyInstaller, lancement depuis un autre répertoire (`evolution/deployment.md`) |
| (hors étapes) | À faire | `client/resolution.py` : résolution logique du terrain | Revoir le nom des constantes (taille physique ou logique) |

**Serveur local (2026-12-16) :** `client/serveur_local.py` (`ServeurLocal`) et options `--host`/`--port` du serveur ; tests `tests/client/test_serveur_local.py` et `tests/server/test_cli.py`. L'écran « Héberger » n'existe pas encore.

**Vue d'affichage (2026-12-16) :** `client/vue.py` (`VueJeu`) alimente le rendu ; coûts et `portee_tour` sont dans `debut_partie`. Tests : `tests/client/test_vue.py`, `tests/client/test_display.py`, contrat dans `tests/commun/test_messages.py`.


## 6. Point de contrôle — étape 0 (2026-12-16)

### 6.1. Configuration utilisateur

`UserConfig` est chargée et sauvegardée par `config/app_config.py`.

- Sans chemin explicite, le chargement cherche d'abord
  `config_user.yaml` dans `get_user_config_dir()` (répertoire fourni par
  `platformdirs`), puis utilise `config/config_user.yaml` livré avec
  l'application comme repli historique.
- Le chargement ne crée ni répertoire ni fichier.
- La sauvegarde sans chemin explicite écrit dans le répertoire
  `platformdirs`, crée le répertoire si nécessaire et utilise un fichier
  temporaire suivi d'un remplacement.
- Lors de la première sauvegarde, si aucun fichier utilisateur n'existe,
  les valeurs du fichier historique livré sont reprises avant application
  des modifications demandées. Le fichier livré n'est pas la destination
  de la sauvegarde.

Les tests de priorité, de repli, d'absence d'effet de bord au chargement,
de migration, de destination, d'atomicité et de relecture constituent la
couverture cible de persistance. Ne marquer cette couverture comme
« testée » qu'après ajout et exécution effective des tests correspondants
dans `tests/config/test_user_config.py`.

### 6.2. Identifiants des tirs

Le contrat à vérifier avant la clôture de l'étape 0 est le suivant :

- l'identifiant d'un tir reste inchangé pendant toute sa présence dans les
  snapshots ;
- deux tirs distincts d'une même partie ont des identifiants distincts ;
- un identifiant n'est pas réutilisé après la disparition du tir ;
- le compteur est propre à chaque instance de partie : l'unicité est
  définie dans le périmètre d'une partie, pas globalement entre parties ;
- le sérialiseur et `TirVue` transmettent l'identifiant attribué par le
  moteur, sans en générer un nouveau.

Les tests correspondants doivent être distingués des tests déjà présents
de projection vers `TirVue` et des tests de sérialisation des snapshots.

### 6.3. Serveur local et qualité statique

Le test d'intégration
`tests/client/test_serveur_local.py::test_vrai_serveur_demarre_repond_puis_s_arrete`
a été ajusté pour tolérer le délai de fermeture observable du port après
la sortie du contexte `ServeurLocal` : l'attente est bornée, utilise
`time.monotonic()` et interroge périodiquement `port_joignable()`, avant
de conserver une assertion finale stricte sur la fermeture du port.

Ce test doit être considéré comme validé uniquement après son exécution
effective. Les résultats globaux de pytest et de mypy doivent être
actualisés à partir d'une exécution complète ; les résultats partiels
obtenus pendant le diagnostic ne constituent pas un bilan final.

### 6.4. Critère de clôture

La clôture de l'étape 0 reste conditionnée à la vérification des critères
de sortie de `development/roadmap.md`, notamment l'interpolation pure,
les contrats des identifiants de tirs, la persistance de `UserConfig`,
les tests d'architecture, le cycle de vie du serveur local et une
exécution finale de la suite de tests et de mypy.

Les dépendances directes restantes du client envers les composants
serveur qui sont explicitement affectées à l'étape 1 ne doivent pas être
traitées comme un refactoring à terminer en avance. Les exceptions
d'architecture doivent toutefois correspondre exactement aux imports
réellement présents et documentés.

## 7. Recentrage du solo V1 (2026-12-17)

Le solo V1 sert de référence propre avant l'étape 1 (voir `development/vision.md` §4) : une partie contre l'IA lancée depuis le menu, sans pause ni relance par touche. Pour rejouer, on revient au menu.

| Élément | État |
|---|---|
| Touche `Espace` (relance) et `Ctrl+P` (pause) | Retirées du client (`client/controls.py`) |
| `traiter_evenements` | Ne reçoit plus `regles` et ne renvoie plus la partie |
| `executer_boucle`, vue locale | La partie d'une session n'est jamais remplacée ; la vue se met à jour sur le tick |
| Texte de l'écran de fin | « Échap : retour au menu » |
| README, `client/display.md`, `engine/rules.md`, `architecture/cheat_mode.md`, `tests/strategy.md` | Alignés |
| Tests | `test_game.py` : `Espace` et `Ctrl+P` sans effet, y compris en mode triche ; `test_display.py` : suivi d'un redémarrage retiré |

**Retiré côté serveur (2026-12-18) :** `GestionnaireParties.recommencer()` et `definir_pause()`, `SessionPartie.en_pause`, `PrivilegeRefuse`, `ModeIncompatible` et 11 tests associés (`test_seed.py`, `test_game_manager.py`, `test_game_manager_actions.py`, `test_duel_session.py`). `development/decisions.md` §11.7 porte un amendement daté ; `server/game_manager.md`, `server/architecture.md`, `server/simulation_loop.md`, `architecture/cheat_mode.md` et `architecture/overview.md` sont alignés. La seule cause de suspension de la simulation est la déconnexion d'un joueur.

## 8. Étape 1 — contrat `PartieClient` (2026-12-17)

| Élément | État |
|---|---|
| Contrat `PartieClient`, `EtatConnexion`, `StatutConnexion`, refus `connexion_indisponible` | Décidé, implémenté (`client/partie_client.py`), utilisé par la boucle et les contrôles |
| Suite de tests de contrat réutilisable | Implémentée (`tests/client/contrat_partie_client.py`), exécutée sur un faux client (`tests/client/partie_factice.py`) |
| Adaptateur local `PartieLocale` | Implémenté (`client/partie_locale.py`), testé avec la suite de contrat et le vrai moteur (`tests/client/test_partie_locale.py`) ; branché sur `game.py` (point 4) |
| Contrôles et boucle sur `PartieClient` | Implémenté (point 4) : `controls.traiter_evenements(evenements, client, ...)` ne renvoie plus de résultat ; `executer_boucle` appelle `mettre_a_jour`, `retirer_resultats` et `vue`. `VueLocale` et `dernier_resultat_de_pose` supprimés. Testé avec un faux client (`test_game.py`), y compris la boucle sans fenêtre réelle ni moteur |
| Test d'architecture | Exceptions de `controls.py` retirées ; il reste `partie_locale.py` (3), `game.py` (règles du solo) et `__main__.py` (2) |
| Son de fin de partie | Corrigé au passage : l'ancienne condition `issue_precedente is None` ne jouait jamais le son (voir `son_de_fin`) ; il se joue maintenant une fois au changement d'issue, testé. Non vérifié à l'oreille |
| Affichage sans vue disponible | La boucle ne redessine pas ; l'écran « connexion en cours / reconnexion / erreur » reste à faire (étapes 1-3 réseau, puis étape 2 des parcours) |
| Adaptateur réseau `PartieReseau` + `LiaisonServeur` | Implémenté (point 3) : `client/liaison.py` (fil unique, `hello`/`connexion`, suivi des `seq`, reprise avec jeton jusqu'à 60 s, fins définitives avec message) et `client/partie_reseau.py` (vue depuis `debut_partie` + `snapshot`, poses en attente renvoyées après reprise ou trou avec le même `action_id`, textes français des codes de refus). Testé avec la suite de contrat sur un serveur de scène (`tests/client/serveur_de_scene.py`), des scénarios de coupure, trou, silence, refus, et contre le vrai serveur (`tests/server/network/test_partie_reseau_reel.py`) |
| Tampon temporel et `interpoler` dans `PartieReseau` | Implémenté (point 5) : `client/tampon.py` (`TamponTemporel`, pur, sans réseau) garde les derniers snapshots et affiche l'état à un instant en retard de 2 ticks à l'arrivée d'un snapshot (50 à 100 ms), interpolé par `interpoler`. Horloge en ticks, jamais au-delà du dernier snapshot (pas d'extrapolation : l'image se fige si le serveur se tait), corrigée d'au plus 10 % pour revenir au retard visé, saut si l'écart dépasse 3 ticks ; trou de plus de 4 ticks ou tick qui recule : tampon vidé (pas de glissement). `alpha` est borné dans le tampon, `interpoler` reste strict. Réglage : `PartieReseau(..., retard_ticks=)`. Tests : `tests/client/test_tampon.py` (dont régularité du pas de rendu à 60 images/s sur 20 Hz et gigue), scénarios dans `test_partie_reseau.py` |
| Parcours salon côté client | Hors point 3 : `PartieReseau` ignore les messages de salon ; créer, rejoindre et « prêt » relèvent de l'étape 2 (les tests passent par `LiaisonServeur.envoyer`) |
| Limites connues | Un `refus` de type `action` ne porte pas d'`action_id` : il est attribué à la plus ancienne pose en attente. Une première connexion échouée n'est pas retentée (adresse probablement fausse). Pas de `ping` applicatif : le ping WebSocket de la bibliothèque suffit à détecter une liaison morte |

### 8.1. Point de contrôle — clôture de l'étape 1 (2026-12-17)

| Critère de sortie (`roadmap.md` §4) | Preuve |
|---|---|
| Le solo V1 utilise son chemin local et reste fonctionnel | `PartieLocale` passe la suite de contrat ; `test_game.py::test_le_solo_v1_joue_par_la_vraie_boucle_sur_le_chemin_local` fait tourner la vraie boucle (clic, pose, ticks du moteur local, rendu) |
| Le duel utilise l'adaptateur réseau | `tests/server/network/test_boucle_graphique_reseau.py` : la vraie boucle graphique, sans fenêtre réelle, joue sur `PartieReseau` contre le vrai serveur ; un clic pose un soldat côté serveur et l'écran se dessine |
| Le serveur reste l'unique autorité | Le client n'envoie que des demandes (`poser`) ; verdicts, énergie et positions viennent du serveur (`test_partie_reseau_reel.py`) |
| Contrôles et rendu réseau indépendants de `GestionnaireParties`, `SessionPartie`, `Partie` | `tests/architecture/test_dependances.py::test_le_chemin_reseau_n_importe_rien_du_serveur` (contrôles, rendu, liaison, adaptateur, tampon, vue) ; `liaison`, `partie_reseau` et `tampon` n'importent pas pygame |
| Refus métier et résultats correctement présentés | Codes du serveur traduits en français (`MESSAGES_REFUS`), résultat de la dernière pose dessiné par la boucle ; tests de refus avec faux et vrai serveur |
| Les deux chemins sont couverts par des tests | Même suite de contrat pour `PartieLocale` et `PartieReseau` ; tests de bout en bout des deux chemins |
| Pas de migration du menu | Tkinter inchangé |

**Bilan de non-régression.** Suite complète : 1181 réussis, 1 échec connu (`test_theme_classic_livre_avec_le_projet_se_charge` : le dossier `resources/themes` n'est pas dans l'archive analysée, sans rapport avec le code). `mypy src` : aucune erreur, avant comme après. `ruff` : 1 erreur de tri d'imports et 5 fichiers non formatés, **identiques avant et après** (`tests/server/engine/test_tirs.py`, `tests/client/test_serveur_local.py`, etc.) : non traités ici pour ne pas mêler du bruit au diff.

**Reste hors étape 1 :** écran « connexion / reconnexion / erreur » et parcours salon (étape 2) ; validation sur deux machines physiques et réglage de `retard_ticks` sur un vrai réseau (étape 2) ; écoute du son de fin.

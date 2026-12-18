# Feuille de route

- **Statut :** Référence de planification
- **Domaine :** Développement
- **Dernière révision :** 2026-12-18
- **Documents associés :** `development/vision.md`, `development/decisions.md`, `development/status.md`, `architecture/client_server.md`

`development/vision.md` est la référence unique pour la trajectoire fonctionnelle V1 à V9. La présente roadmap traduit cette trajectoire en étapes de réalisation. Chaque étape indique la version fonctionnelle à laquelle elle contribue. Les versions futures restent des intentions tant que leur périmètre et leurs critères ne sont pas arbitrés.

La priorité de réalisation est la livraison de la V2 : un démonstrateur jouable du duel LAN, en conservant le client actuel Tkinter/Pygame. La roadmap ne doit pas anticiper les chantiers de V3 et suivantes au point de retarder cette livraison.

## 1. Cible fonctionnelle et périmètre

### 1.1. Référence des versions

| Version | Objectif défini dans `vision.md` | État |
|---|---|---|
| V1 | Solo contre l'IA | Terminée |
| V2 | Solo préservé + démonstrateur du duel LAN | En cours |
| V3 | Passage du mode solo à une exécution client-serveur locale | Piste |
| V4 | Client Pygame unifié, puis étude et éventuel portage Godot | Piste |
| V5 | Gestion unifiée des connexions aux serveurs et des salons | Piste |
| V6 | Spectateurs | Piste |
| V7 | Comptes, profils et statistiques | Piste |
| V8 | IA moins aléatoire | Piste |
| V9 | Plusieurs cartes | Piste |

Les numéros de version sont ceux de la vision. Les numéros d'étape ci-dessous indiquent l'ordre des travaux et ne sont pas des versions.

### 1.2. Périmètre de sortie de la V2

La V2 est considérée comme livrée lorsque les conditions obligatoires suivantes sont réunies :

- Le jeu solo V1 (tel que défini dans `vision.md` §4 : sans pause ni relance par touche) reste entièrement fonctionnel et n'est pas converti en client-serveur.
- Le client graphique actuel est conservé : menu Tkinter et partie Pygame.
- Un joueur peut héberger/créer un salon et obtenir son identifiant.
- Un second joueur peut rejoindre ce salon à partir de cet identifiant.
- Deux joueurs peuvent jouer une partie complète sur deux machines physiques du même réseau local.
- Le serveur est l'autorité de la simulation réseau, des autorisations et du résultat.
- Les commandes, refus métier, résultats d'action et snapshots sont correctement traités.
- La reconnexion fonctionne dans la fenêtre prévue et les déconnexions sont gérées conformément aux décisions actées.
- Les erreurs réseau sont compréhensibles et ne bloquent pas la boucle graphique.
- Les tests de non-régression, de contrat et d'intégration nécessaires sont passants.
- La documentation décrit le comportement réellement livré.

La V2 n'inclut pas la migration du menu vers Pygame, le portage Godot, la généralisation client-serveur du solo, l'admission de spectateurs, les comptes, le matchmaking, les serveurs publics ou Internet, ni le portage Android.

### 1.3. Fonctionnalités complémentaires possibles en fin de V2

Ces fonctionnalités peuvent être développées après que le démonstrateur obligatoire est jouable et fiable. Elles ne doivent pas retarder la validation du jalon V2.

- **Découverte automatique LAN :** amélioration facultative du parcours de connexion. Le parcours de référence reste la saisie ou la communication de l'adresse et de l'identifiant du salon.
- **Structure de snapshot multi-catégories :** faire évoluer, si le besoin est confirmé, la représentation et la sélection des données de snapshot pour plusieurs catégories de participants (par exemple joueurs et futurs spectateurs), sans admettre de spectateurs en V2 et sans construire d'interface spectateur.

Pour ces deux fonctionnalités, la roadmap doit distinguer l'étude, l'implémentation et la validation. Leur réalisation ne doit pas introduire une hiérarchie complexe de classes ni des mécanismes non nécessaires au duel actuel.

### 1.4. Hors périmètre V2

- Solo exécuté par un serveur local (V3).
- Migration du menu Tkinter vers Pygame unifié et éventuel portage Godot (V4).
- Gestion unifiée et enrichie des connexions aux différents types de serveurs (V5).
- Admission et expérience spectateur (V6).
- Comptes et statistiques persistantes (V7).
- Nouvelle IA (V8) et nouvelles cartes (V9).
- Matchmaking, visibilité publique, invitations avancées, traversée NAT et ouverture Internet, à arbitrer séparément.
- Pause volontaire et redémarrage par touche : retirés du solo V1 et du serveur (2026-12-17 et 2026-12-18, `decisions.md` §11.7). Pour rejouer, on crée une nouvelle partie.

## 2. Conventions de réalisation et de tags

- Une branche de travail `wip/feat_xxx` est créée pour chaque étape significative.
- Le tag indiqué est posé après merge et validation des critères de sortie.
- Un tag n'est pas posé sur la seule base de l'achèvement du code : les tests et la documentation associés doivent être vérifiés.
- Les tags ci-dessous sont des propositions reprises ou adaptées des documents sources ; leur existence dans Git n'a pas été vérifiée.
- Une étape peut être subdivisée en tâches plus petites sans changer le périmètre ni le critère de sortie.

| Étape | Version | Chantier | Tag proposé | Dépendances | État (2026-12-18) |
|---|---|---|---|---|---|
| 0 | V2 | Préparation ciblée : interpolation, configuration utilisateur, identifiants des tirs et vérification des contrats | — | Audit du code et des décisions | Réalisée |
| 1 | V2 | Abstraction `PartieClient` et intégration du client réseau Tkinter/Pygame existant | `feat_game_client` | Étape 0 et contrats réseau | Réalisée (code, tests, documentation) ; tag à poser après validation |
| 2 | V2 | Parcours héberger/créer, rejoindre et jouer une partie complète | `feat_lan_duel` | Étape 1 | Non commencée |
| 3 | V2 | Durcissement, validation sur deux machines et clôture du démonstrateur | `feat_lan_duel_hardening` | Étape 2 | Non commencée |
| 3-f | V2 (facultatif) | Découverte LAN et structure de snapshot multi-catégories | `feat_lan_optional_features` | Démonstrateur V2 validé | Non engagée |

Le détail de ce qui est réalisé et testé est dans `development/status.md` (§8 et §8.1 pour l'étape 1).

Les étapes futures V3 à V9 sont présentées au §7 comme jalons de trajectoire. Elles ne sont pas engagées par ce tableau.

## 3. Étape 0 — Préparation ciblée de la réalisation V2

**Version fonctionnelle : V2**

**Objectif :** lever uniquement les ambiguïtés et risques qui pourraient conduire à construire le client réseau V2 sur de mauvais contrats. L'étape 0 ne prépare pas l'architecture complète de V3 et ne doit pas devenir un chantier de conception permanent.


### 3.1. Interpolation basique des snapshots

**Objectif :** préparer un rendu fluide à 60 FPS à partir d'une simulation serveur à 20 Hz, sans introduire de prédiction ni de synchronisation complexe des horloges.

#### Principes

- Le temps d'affichage est exprimé en ticks de simulation. Le tick serveur constitue la référence temporelle ; aucune synchronisation précise des horloges client/serveur n'est nécessaire.
- Le client conserve un tampon de snapshots complets, ordonnés par tick. Sa taille est variable : les snapshots ne sont pas nécessairement reçus à chaque tick, car le serveur peut ne transmettre que l'état le plus récent à un client lent.
- Le client affiche un état correspondant à un instant légèrement antérieur au dernier tick reçu. Le retard de présentation initial est fixé à 2 ou 3 ticks (100 à 150 ms à 20 Hz). *Réalisé à l'étape 1 : 2 ticks mesurés à l'arrivée d'un snapshot (l'état affiché a 50 à 100 ms de retard), réglable par `retard_ticks` ; à valider sur un essai LAN (étape 2).*
- À chaque image, le client recherche les deux snapshots qui encadrent l'instant d'affichage. Le coefficient d'interpolation est calculé à partir de leurs ticks respectifs, indépendamment de leur écart.
- Une fonction pure `interpoler(vue_a, vue_b, alpha)` est implémentée dans `vue.py`. Elle apparie les entités persistantes par leur identifiant stable et interpole linéairement leurs positions (x, y).
- Une entité persistante (tour, soldat) présente dans un seul des deux snapshots est conservée telle quelle, sans interpolation. Les tirs sont des événements ponctuels : la vue interpolée affiche exactement ceux du snapshot le plus récent des deux, sans conserver ceux de l'ancien.
- `interpoler()` refuse (`ValueError`) un `alpha` hors de [0, 1]. Le calcul et le bornage de `alpha` à partir des ticks appartiennent au tampon temporel (étape 1). Hormis les positions, la vue interpolée reprend les données du snapshot le plus récent (`interpoler(a, b, 0)` n'est donc pas `a`).
- Les événements ponctuels et les changements discrets (apparition, disparition, tir, résultat d'action, changement de statut) ne sont pas interpolés. Ils sont reconnus et traités une seule fois à partir de leur identifiant ou de leur tick.
- Si les snapshots disponibles n'encadrent pas l'instant à afficher, le client conserve le dernier état exploitable ou attend le prochain snapshot. Aucune extrapolation ni prédiction n'est effectuée.
- Pendant une suspension de la simulation, si aucun nouveau tick n'est produit, le client conserve la dernière vue disponible.
- Un snapshot de resynchronisation ou un changement de partie entraîne la remise à zéro du tampon temporel.
- La boucle graphique reste indépendante de la réception réseau et ne doit jamais attendre un snapshot pour afficher une image.

#### Périmètre de réalisation

**Étape 0 :** définir la stratégie temporelle et implémenter uniquement la fonction pure `interpoler()` avec ses tests unitaires. Les tests couvrent notamment les ticks irréguliers, les entités absentes d'un état, les identifiants et les bornes du coefficient d'interpolation. La validation visuelle n'est pas un critère de sortie de cette étape, puisque le client réseau est développé à l'étape 1.

Le mode solo, qui produit des états à 20 Hz et les rend à 60 FPS, pourra également utiliser cette fonction pour vérifier son comportement visuel, sans dépendance au réseau.

**Étape 1 :** intégrer l'horloge de présentation et le tampon temporel dans le client réseau, avec sélection des deux snapshots encadrants et gestion des resynchronisations. *Réalisé : `client/tampon.py`, utilisé par `PartieReseau`.*

**Étape 2 :** valider visuellement le rendu lors d'un essai LAN à deux machines, notamment en présence de snapshots manquants ou regroupés. Si les essais révèlent une limite réelle, la documenter avant d'envisager une complexification.

#### Hors périmètre

Pas de prédiction client, réconciliation, extrapolation, interpolation adaptative, simulation locale parallèle ni synchronisation sophistiquée des horloges.

#### Critères de sortie de l'étape 0

- La stratégie temporelle est définie en ticks et ne suppose pas un snapshot par tick.
- La fonction pure `interpoler(vue_a, vue_b, alpha)` est implémentée et couverte par des tests unitaires.
- Le comportement avec des snapshots espacés irrégulièrement est vérifié.
- Les entités persistantes sont appariées par identifiant stable.
- Les événements ponctuels et changements discrets sont exclus de l'interpolation.
- Les données temporelles nécessaires sont présentes dans le contrat vérifié.

La fluidité visuelle lors d'un essai LAN est reportée à l'étape 2.


### 3.2. Configuration persistante du client

La configuration actuelle doit être clarifiée sans multiplier les fichiers ayant la même vocation.

Organisation cible :

```text
config/
    config_app.yaml
    config_user.yaml
    serveur.yaml
```

- `config_app.yaml` conserve les paramètres techniques propres à l'application (chemins, journalisation et paramètres applicatifs).
- `config_user.yaml` regroupe les paramètres persistants du client : préférences utilisateur, affichage, réglages et paramètres de connexion par défaut utiles au client.
- `serveur.yaml` conserve les paramètres propres au processus serveur.

Conserver le nom `config_user.yaml` : il est déjà utilisé par le code, les tests, le README et la fenêtre des paramètres. Ne pas créer de `config_client.yaml`. `config_app.yaml`, `config_user.yaml` et `serveur.yaml` ont des modèles et des responsabilités distincts.

`config_user.yaml` est validé par un modèle `UserConfig` indépendant (`pseudo`, `network`, `display`, `game`) avec `extra="forbid"`. Aucune fusion, notamment profonde, n’est effectuée : l’utilisateur ne peut pas écraser `app`, `logging` ou `resources`. `display.window` est une préférence utilisateur et réside donc dans `UserConfig`. Le chargement est sans effet de bord : il ne crée ni fichier ni dossier. La sauvegarde passe par le module `aiematour.config` et écrit dans le répertoire utilisateur fourni par `platformdirs`. Un ancien fichier situé dans `config/` est repris lors de la première sauvegarde explicite, jamais pendant la lecture. Les valeurs par défaut réseau sont neutres (`local`, `127.0.0.1`, port `8765`).

L'adresse du serveur par défaut est une préférence de connexion, pas une obligation. Une adresse ou un identifiant saisi pour une session ponctuelle ne doit pas nécessairement être persisté. Les secrets serveur ne sont jamais placés dans la configuration distribuée du client.

**Critère de sortie :** responsabilités des trois fichiers documentées ; un seul fichier porte les préférences persistantes du client ; chargement, valeurs par défaut et tests cohérents ; aucune régression des configurations existantes non migrées.

### 3.3. Identifiant des tirs

Dans le moteur, un tir est un simple tuple (départ, arrivée, durée restante, camp). rules.py le garde 0,15 s, soit environ 3 ticks, en décrémentant duree à chaque tick. Un même tir apparaît donc dans 3 snapshots consécutifs, et le client ne peut pas savoir que c'est le même.

Il faut un identifiant unique dans la partie, attribué par un compteur dédié du moteur et du même type que ceux des soldats. Le tuple devient une dataclass `Tir(id, depart, arrivee, duree, camp)`. L'identifiant reste stable pendant les snapshots successifs où le tir est présent et n'est jamais réutilisé dans la partie. Cela touche :
- le moteur et son compteur dédié aux tirs ;
- le sérialiseur et `TirEtat` ;
- `TirVue` et le rendu ;
- les tests de contrat et de stabilité des identifiants.

C'est une modification du format de snapshot du protocole VP1.0. Comme aucun client réseau n'existe encore, la version du protocole reste inchangée. Mettre à jour `specification.md` et `implementation.md`.

### 3.4. Vérification des contrats nécessaires au duel

Vérifier, sans redéfinir les décisions déjà actées, que les contrats utilisés par l'étape 1 sont cohérents entre spécification, modèles, serveur, client et tests :

- connexion et handshake/version ;
- identification du joueur et reprise ;
- création et entrée dans un salon ;
- commandes de placement et résultats métier ;
- snapshots complets, séquences et resynchronisation ;
- erreurs de protocole et refus métier ;
- fin de partie et résultat.

Les écarts constatés sont soit corrigés s'ils bloquent le parcours V2, soit consignés dans `status.md` et affectés à une étape ultérieure. Toute modification d'un arbitrage acté passe d'abord par `decisions.md`.

**Critère de sortie :** aucun contrat indispensable au parcours duel n'est ambigu entre client et serveur ; les écarts non bloquants sont explicitement suivis.

### 3.5. Hors étape 0

Ne pas inclure dans l'étape 0 :

- découverte automatique LAN (fonctionnalité facultative de fin V2) ;
- structure de snapshot multi-catégories (fonctionnalité facultative de fin V2) ;
- admission, diffusion ou interface de spectateurs ;
- généralisation client-serveur du solo ;
- migration Tkinter/Pygame ou Godot ;
- Android, comptes, Internet ou matchmaking.

### 3.6. Critères de sortie de l'étape 0

L'étape 0 est terminée lorsque :

1. La stratégie temporelle d'interpolation est définie en ticks et ne suppose pas un snapshot par tick.
2. La fonction pure interpoler() est implémentée et couverte par des tests unitaires.
3. Les identifiants et les données temporelles nécessaires sont présents dans les contrats.
4. Le comportement en cas de snapshots manquants est spécifié.
5. La stratégie d'interpolation basique est choisie et son contrat est vérifié.
6. Les responsabilités de `config_app.yaml`, `config_user.yaml` et `serveur.yaml` sont définies et validées par des modèles distincts.
7. `config_user.yaml` reste l’unique nom de fichier des préférences ; son emplacement utilisateur, ses valeurs par défaut et la reprise des anciens fichiers sont documentés. Le chargement ne provoque aucune écriture.
8. Les tirs sont des entités identifiées par un compteur dédié à la partie ; leur identifiant est conservé dans `TirEtat`, `TirVue` et les snapshots sérialisés.
9. Le contrat des tirs est documenté dans `specification.md` et `implementation.md`, sans changement de version du protocole 1.0.
10. Les contrats nécessaires au parcours duel sont vérifiés ; les blocages sont corrigés ou suivis.
11. Les sujets reportés sont affectés à une étape ou version ultérieure.
12. `status.md` distingue ce qui est décidé, implémenté et testé.

L'étape 0 peut produire des modifications de documentation, de configuration et des tests ciblés. Elle n'a pas pour objectif de construire une solution réseau générique.

## 4. Étape 1 — Abstraction client locale/réseau et intégration réseau

**Version fonctionnelle : V2**
**Tag Git proposé :** `feat_game_client`

**Objectif :** permettre au client existant d'utiliser le chemin réseau pour le duel sans entreprendre la migration graphique prévue en V4.

Travaux :

- introduire le contrat `PartieClient` ou une abstraction équivalente ;
- conserver l'adaptateur local utilisé par le solo V1 ;
- développer l'adaptateur réseau pour le duel ;
- séparer l'envoi des commandes et la réception des états ;
- adapter les contrôles pour gérer les refus et résultats du serveur ;
- adapter le rendu aux snapshots et à l'interpolation simple retenue à l'étape 0 ;
- supprimer progressivement les accès directs du client aux objets internes du serveur ou du moteur dans le chemin réseau ;
- gérer les états de connexion et les erreurs sans bloquer la boucle graphique ;
- *(reporté à l'étape 2)* préparer les écrans et parcours nécessaires à l'hébergement et à l'entrée dans un salon, en conservant Tkinter pour le menu actuel.

**État : réalisée (2026-12-17).** Le contrat `PartieClient`, l'adaptateur local `PartieLocale`, l'adaptateur réseau `PartieReseau` (avec `LiaisonServeur`) et le tampon temporel sont implémentés et testés, y compris par la vraie boucle graphique sur le vrai serveur. Le duel n'est pas encore jouable depuis le menu : le parcours de salon côté client et les écrans de connexion relèvent de l'étape 2. Preuves : `development/status.md` §8.1.

**Critères de sortie :**

- le mode solo V1 continue d'utiliser son chemin local et reste fonctionnel ;
- le duel utilise l'adaptateur réseau ;
- le serveur demeure l'unique autorité de la simulation réseau ;
- les contrôles et le rendu réseau ne dépendent pas directement de `GestionnaireParties`, `SessionPartie` ou `Partie` ;
- les refus métier et résultats d'action sont correctement présentés ;
- les deux chemins sont couverts par des tests ;
- aucune migration du menu vers Pygame n'est requise pour valider cette étape.

## 5. Étape 2 — Parcours complet du duel LAN

**Version fonctionnelle : V2**
**Tag Git proposé :** `feat_lan_duel`

**Objectif :** rendre le démonstrateur utilisable de bout en bout par deux joueurs invités sur le même réseau local.

Travaux :

- finaliser le parcours « Héberger / créer un salon » ;
- démarrer et arrêter le serveur local selon les décisions actées ;
- afficher les informations nécessaires pour communiquer l'identifiant du salon ;
- finaliser le parcours « Rejoindre » avec l'adresse du serveur et l'identifiant du salon ;
- gérer attente du second joueur, disponibilité, démarrage et fin de partie ;
- afficher les erreurs de connexion, refus métier, résultats et états de reconnexion ;
- vérifier le déroulement complet d'une partie sur deux machines physiques.

**Ordre de réalisation proposé** (une tranche testable à la fois) :

1. **Parcours de salon sans interface.** Un objet de salon côté client lit la liaison pendant la phase de salon (connexion, créer ou rejoindre, attente du second joueur, « prêt »), puis rend la liaison à `PartieReseau` avec les messages déjà reçus (`debut_partie`, premier snapshot), sans en perdre aucun. Test : deux clients sans fenêtre jouent un duel complet contre le vrai serveur.
2. **Écrans dans la boucle graphique.** Connexion en cours, reconnexion, erreur, fin de partie et retour au menu ; la boucle ne redessine pas aujourd'hui tant qu'il n'y a pas de vue.
3. **Menu Tkinter.** Fenêtres « Héberger » (lance le serveur local ouvert au LAN, crée le salon, affiche adresse et identifiant) et « Rejoindre » (adresse, identifiant, pseudo).
4. **Cycle de vie de l'hôte.** Arrêt du serveur local à la fin de la partie ou à la fermeture, messages d'erreur compréhensibles, journaux exploitables.
5. **Essai sur deux machines** (pare-feu, adresse affichée, fluidité, réglage de `retard_ticks`) : critère de sortie de l'étape 2, qui ouvre l'étape 3.

**Critères de sortie :**

- un joueur peut créer/héberger un salon ;
- le second peut le rejoindre avec les informations communiquées ;
- les deux joueurs peuvent jouer une partie complète ;
- le résultat est correctement affiché ;
- le serveur contrôle les autorisations et la simulation ;
- le mode solo V1 reste disponible et inchangé dans son architecture ;
- le parcours est testé sur deux machines physiques du même réseau local.
- le rendu interpolé est visuellement fluide lors d'un essai LAN sur deux machines ;
- les pertes ou regroupements de snapshots ne provoquent pas de téléportations injustifiées ;
- la boucle graphique reste indépendante de la réception réseau ;
- les événements de tir ne sont pas dupliqués lors de la réception de snapshots successifs.

## 6. Étape 3 — Durcissement et validation du démonstrateur V2

**Version fonctionnelle : V2**
**Tag Git proposé :** `feat_lan_duel_hardening`

**Objectif :** vérifier la fiabilité du duel et clôturer les travaux obligatoires de V2.

### 6.1. Fiabilité réseau

- suspension de la simulation à la déconnexion conformément aux décisions ;
- reprise dans la fenêtre de 60 secondes ;
- expiration et abandon après le délai prévu ;
- déconnexion simultanée des deux joueurs ;
- refus d'un ancien jeton révoqué ;
- snapshots, séquences et resynchronisation ;
- messages invalides et actions non autorisées ;
- gestion des erreurs et des arrêts serveur ;
- boucle graphique non bloquante.

### 6.2. Non-régression

- tests moteur et règles du jeu passants ;
- tests du mode solo passants ;
- aucune dépendance à un compte ;
- aucun spectateur admis en V2 ;
- aucune dépendance à Android, Godot ou un serveur public.

### 6.3. Validation finale

- tests automatisés nécessaires passants ;
- test de bout en bout avec deux clients ;
- essai sur deux machines physiques du même réseau local ;
- documentation et `status.md` actualisés ;
- journaux suffisamment exploitables pour diagnostiquer un incident.

**Critère de sortie :** tous les critères obligatoires du §1.2 sont satisfaits. La V2 est alors livrée comme démonstrateur du duel LAN.

## 6 bis. Fonctionnalités complémentaires de fin V2 (facultatives)

**Version fonctionnelle : V2 — après validation du démonstrateur obligatoire**

Ces fonctionnalités ne sont engagées que si le temps et les essais le permettent. Elles ne doivent pas retarder la livraison du duel.

### 6 bis.1. Découverte automatique LAN

- étudier un mécanisme simple de découverte adapté au réseau local ;
- conserver l'adresse et l'identifiant du salon comme parcours de repli et parcours de référence ;
- gérer proprement l'absence de découverte, les doublons et les serveurs indisponibles ;
- ne pas introduire de service central ni de dépendance Internet.

**Critère de sortie :** la découverte facilite le parcours sur le LAN ; le parcours manuel reste disponible et fiable.

### 6 bis.2. Structure de snapshot multi-catégories

- vérifier les besoins de représentation des données selon la catégorie ou le rôle du participant ;
- définir une structure et une sélection de snapshot qui puissent évoluer vers plusieurs catégories de destinataires ;
- conserver une représentation simple, sans hiérarchie de classes ni système de permissions générique prématuré ;
- tester les données reçues par les joueurs et l'absence de fuite de données qui ne leur sont pas destinées ;
- ne pas admettre de spectateurs, ne pas créer d'interface spectateur et ne pas diffuser de flux spécifique à des spectateurs en V2.

**Critère de sortie :** le contrat de snapshot peut distinguer les catégories de destinataires utiles à l'évolution future, tout en conservant strictement le comportement joueur-joueur de V2.

## 7. Trajectoire des versions futures — jalons non engagés

Les jalons ci-dessous assurent la cohérence entre roadmap et vision. Ils ne constituent pas des engagements de réalisation. Avant d'ouvrir une étape, son périmètre, ses dépendances et ses critères d'acceptation devront être précisés.

| Version | Jalon de réalisation envisagé | Dépendance / remarque |
|---|---|---|
| V3 | Généraliser le mode solo en client-serveur local | Duel LAN V2 stabilisé ; arbitrer le parcours solo, le démarrage du serveur local et le protocole de partie contre l'IA |
| V4 | Remplacer le menu Tkinter par un client Pygame unifié ; dans un second temps, étudier puis éventuellement porter le client vers Godot | V3 indépendante ; Godot soumis à une décision distincte et à une évaluation technique |
| V5 | Unifier la gestion des connexions aux serveurs locaux, hébergés et distants et la gestion des salons côté client | S'appuyer sur les retours de V2 à V4 ; Internet/public reste un arbitrage séparé |
| V6 | Introduire les spectateurs | Revoir rôles, autorisations, snapshots et diffusion ; la préparation facultative de fin V2 ne vaut pas implémentation |
| V7 | Introduire comptes, profils et statistiques persistantes | Service indépendant ; comptes facultatifs pour solo et invités ; résultats officiels émis par le serveur |
| V8 | Améliorer l'IA pour réduire son caractère aléatoire | Garder l'IA indépendante de l'interface et du transport |
| V9 | Ajouter plusieurs cartes | Définir contenu, compatibilité et critères de sélection |

### 7.1. V3 — Solo client-serveur local

Le client solo utilise un serveur de parties local et le protocole, tandis que le serveur exécute la simulation contre l'IA. Le jeu reste autonome, sans Internet, compte ni serveur distant obligatoire.

L'adaptateur local existant (`PartieLocale`, derrière le contrat `PartieClient`) peut être conservé pendant la transition. La décision de le retirer doit être fondée sur les essais de démarrage, d'arrêt, de packaging et de comportement. Ne pas supprimer un chemin local simplement pour uniformiser le code si le coût ou le risque n'est pas justifié.

### 7.2. V4 — Évolution graphique

La première phase est le portage du menu Tkinter vers Pygame et l'unification du client. La seconde phase est une étude de Godot, suivie d'un portage seulement si la décision est validée.

Ne pas coupler la migration graphique à la refonte du mode solo : les contrats client/serveur doivent permettre de faire évoluer l'interface indépendamment.

### 7.3. V5 à V9

Les détails seront ajoutés lorsque la version précédente aura fourni suffisamment de retours et que les arbitrages auront été pris. Les études peuvent être conservées dans `evolution/evolution_*.md`, mais ne deviennent des travaux engagés qu'après décision explicite et inscription dans cette roadmap.

## 8. Règles de gouvernance de la roadmap

- `vision.md` fait foi sur les objectifs et la numérotation V1 à V9.
- `roadmap.md` fait foi sur l'ordre des étapes de réalisation et leurs critères de sortie.
- `decisions.md` fait foi sur les arbitrages techniques et fonctionnels actés.
- `status.md` décrit l'état réellement implémenté et testé ; une décision ne vaut pas preuve d'implémentation.
- Toute modification d'un invariant acté doit être arbitrée dans `decisions.md`, puis répercutée dans les spécifications et les tests.
- Une fonctionnalité future ne doit pas être développée au titre de la préparation architecturale si un contrat simple suffit à préserver l'évolution.
- Une fonctionnalité facultative de fin V2 ne doit pas retarder le démonstrateur obligatoire.

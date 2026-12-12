# Architecture cible et feuille de route --- AieMaTour

-   **Statut :** cible validée ; décisions du chapitre « Décisions validées » approuvées
-   **Périmètre :** client, moteur, serveur de parties, salons, comptes, interface et déploiement
-   **Base documentaire :** sources du projet AieMaTour, documents d'architecture et d'évolution fournis, ainsi que la note d'évolution transmise séparément.
-   **Principe directeur :** faire évoluer l'existant sans réécrire le moteur ni dégrader le mode solo.
---

## 1. Synthèse de la cible

AieMaTour doit conserver un moteur de jeu indépendant de l'interface graphique et du transport réseau. Le même moteur doit pouvoir être utilisé en solo local, dans une partie hébergée par un joueur ou sur un serveur dédié.

La cible distingue quatre responsabilités :

1.  **Client de jeu** : interface, contrôles, rendu et présentation de l'état.
2.  **Moteur de simulation** : règles, état d'une partie et résolution des actions.
3.  **Serveur de parties** : connexions, salons, sessions, autorité de simulation et diffusion des états.
4.  **Serveur de comptes** : identité, authentification, profils et statistiques persistantes.

Le serveur de comptes est indépendant et facultatif pour les parties qui n'en ont pas besoin. Le mode solo doit continuer à fonctionner sans réseau et sans compte.

### 1.1 Schéma logique

``` text
                       +-------------------------+
                       |     Serveur de comptes  |
                       | Auth / profils / stats  |
                       +------------^------------+
                                    |
                       vérification | résultats validés
                                    |
+----------------+       +----------+-----------+       +----------------+
| Client A       |<----->| Serveur de parties   |<----->| Client B       |
| Pygame         |       | salons / sessions    |       | Pygame         |
| contrôles      |       | simulation autoritaire|      | contrôles      |
| rendu          |       | snapshots / réseau   |       | rendu          |
+----------------+       +----------------------+       +----------------+

Mode solo :
Client Pygame -> adaptateur local -> GestionnaireParties -> moteur
```

Le schéma représente les responsabilités logiques. En mode « hébergé par un joueur », le serveur de parties tourne sur la machine de l'hôte. En mode dédié, il tourne dans un processus indépendant.
---

## 2. Architecture cible détaillée

### 2.1 Client

Le client ne possède pas l'autorité sur une partie réseau. Il collecte les entrées, les transforme en commandes, les transmet au serveur et affiche l'état reçu.

Il conserve deux modes d'accès au jeu derrière une interface commune :

-   **Partie locale** : appels directs au gestionnaire local, pour le solo contre l'IA.
-   **Partie réseau** : échanges avec le serveur de parties via le protocole de communication.

Une abstraction de type `PartieClient` doit éviter que l'interface Pygame connaisse les détails du transport :

``` python
class PartieClient:
    def envoyer_action(self, action): ...

    def obtenir_etat(self): ...
```

Les implémentations locales et réseau doivent exposer un contrat cohérent. Le client ne doit pas appeler directement les méthodes internes du moteur lorsqu'il joue en réseau.

Le client reste responsable de l'affichage, des contrôles, de la résolution des coordonnées et des retours visuels. Il ne décide pas du résultat officiel d'une action ou d'un match réseau.

### 2.2 Moteur de simulation

Le moteur reste indépendant de Pygame, de Tkinter, du serveur de comptes et du transport réseau.

Il conserve notamment :

-   `Partie` et les règles métier ;
-   la validation et l'application des placements ;
-   les camps `Camp.A` et `Camp.B` ;
-   l'IA et ses paramètres ;
-   la simulation à pas fixe de 20 Hz ;
-   les états terminaux et le vainqueur ;
-   la graine aléatoire et les identifiants nécessaires à la simulation.

Le moteur ne doit pas connaître les sockets, les jetons d'authentification, les salons ou les widgets graphiques.

La simulation demeure pilotée par son appelant. Le serveur de parties est responsable de l'horloge de simulation dans les parties hébergées.

### 2.3 Serveur de parties

Le serveur de parties est l'autorité d'une partie réseau. Il regroupe deux domaines distincts :

**Gestion des salons** - création et fermeture des salons ; - entrée et sortie des joueurs ; - état du salon et transitions ; - présence, disponibilité et préparation des participants ; - lancement d'une partie lorsque les conditions sont réunies.

**Gestion des parties** - création et destruction des sessions ; - association des joueurs aux camps ; - réception et validation des commandes ; - exécution des ticks ; - production et diffusion des snapshots ; - gestion des déconnexions, reconnexions et abandons ; - détermination du résultat final.

Le salon et la partie ne sont pas le même objet et n'ont pas le même cycle de vie. Un salon peut exister avant la création de la partie. La partie est créée à partir d'un salon lorsque les conditions de démarrage sont remplies.

### 2.4 Modèle de joueurs et de sessions

Le modèle actuel de session, construit autour d'un propriétaire unique, doit évoluer pour le duel.

Cible conceptuelle :

``` python
@dataclass
class JoueurPartie:
    joueur_id: str | None
    camp: Camp
    token_reconnexion: str
    connecte: bool = True


@dataclass
class SessionPartie:
    partie_id: str
    partie: Partie
    joueurs: dict[Camp, JoueurPartie]
    cheat_mode: bool = False
```

Ce modèle est illustratif : il devra être adapté aux conventions et aux modèles déjà présents dans le dépôt.

Chaque joueur possède une identité de session distincte, un camp et un état de connexion indépendant. Le serveur vérifie à chaque commande que le jeton de session autorise bien l'action pour le camp concerné.

Il faut distinguer : - l'identité de compte, si le joueur est authentifié ; - le jeton de connexion ou de session ; - le jeton de reconnexion propre à une partie ; - le secret serveur utilisé pour les opérations de serveur à serveur.

Ces identifiants ont des usages et des durées de vie différents. Ils ne sont pas interchangeables.

### 2.5 Réseau et protocole

Le transport cible peut être un serveur WebSocket. Le protocole applicatif JSON versionné déjà présent doit être la référence des échanges.

Les principes à préserver sont : - enveloppe commune `type` / `payload` ; - validation stricte des messages avec les modèles Pydantic ; - numéro de séquence `seq` dans le sens serveur vers client, selon la décision de protocole ; - distinction entre connexion, session joueur, salon et partie ; - messages d'erreur définis pour les messages invalides et les actions refusées ; - snapshots et mécanisme de resynchronisation ; - compatibilité de version explicitement vérifiée.

La fréquence de simulation reste de 20 Hz (`DT = 0,05 s`). La fréquence d'émission des snapshots est un paramètre distinct à mesurer et à configurer ; elle n'est pas obligatoirement identique à la fréquence de simulation. Une première version peut tester une émission de 10 à 20 snapshots par seconde.

Les commandes reçues doivent être validées puis appliquées selon une règle de séquencement déterministe, au rythme de la simulation. Les clients ne font pas avancer la simulation réseau.

### 2.6 Modes d'hébergement

La même implémentation du serveur de parties doit pouvoir fonctionner selon plusieurs modes.

-----------------------------------------------------------------------
Mode                    Exécution de la         Compte requis simulation ----------------------- ----------------------- ----------------------- Solo contre IA          Dans le processus local Non du client

Duel LAN hébergé        Sur la machine du       Non, mode invité joueur hôte             possible

Serveur dédié ouvert    Sur le processus        Selon la politique du serveur                 serveur

Serveur dédié           Sur le processus        Oui, si le serveur authentifié / classé    serveur                 l'exige
-----------------------------------------------------------------------

La première cible multijoueur est le LAN. Elle ne nécessite ni VPS ni redirection de port sur la box lorsque les deux joueurs sont sur le même réseau local. Le pare-feu de la machine hôte doit néanmoins autoriser les connexions entrantes sur le port choisi.

L'hébergement Internet, la traversée NAT, les relais et le déploiement public sont hors périmètre de la première version LAN.

### 2.7 Serveur de comptes

Le serveur de comptes est un service indépendant, fondé sur des requêtes HTTP/REST et une base persistante (SQLite peut convenir au démarrage).

Responsabilités : - inscription et connexion ; - stockage des mots de passe sous forme de hash adapté ; - émission et validation des jetons de compte ; - consultation des profils ; - stockage des statistiques et de l'historique ; - mise à jour des résultats transmis par un serveur de parties autorisé.

Le serveur de comptes n'exécute pas la simulation. Le serveur de parties ne stocke pas la source de vérité des comptes.

Pour la V1 LAN, un jeton opaque aléatoire stocké côté serveur est suffisant. Un JWT n'est pas une exigence de la cible initiale.

Les routes et leur contrat précis restent à spécifier. Le minimum envisagé est : connexion/inscription, consultation du profil, vérification de jeton et transmission des résultats.

### 2.8 Résultats et statistiques

Un client ne peut jamais déclarer lui-même une victoire officielle.

Seul le serveur qui a exécuté la simulation peut transmettre le résultat du match au serveur de comptes, avec une authentification serveur à serveur.

Le rapport doit inclure un identifiant unique de match afin de rendre l'enregistrement idempotent et d'éviter les doubles comptages lors d'une nouvelle tentative d'envoi.

Politique cible : - solo local : résultat local, non vérifié par le service de comptes ; - duel invité ou serveur non classé : pas de statistiques officielles, sauf politique explicite ; - partie classée authentifiée : résultat transmis par le serveur de parties ; - partie en mode triche : jamais intégrée aux statistiques classées.

La politique de conservation éventuelle des statistiques personnelles de parties solo reste une décision produit à prendre ; elle ne doit pas être présentée comme un résultat vérifié par un serveur.

### 2.9 Mode triche

Le mode triche reste possible en solo. Pour une partie hébergée, le serveur de parties est l'autorité qui détermine si ce mode est autorisé.

Le client ne doit pas embarquer une clé secrète partagée qui serait considérée comme fiable : un secret intégré à un client distribué peut être extrait.

Règles cibles : - **Solo** : le client local peut sélectionner le profil de règles prévu pour le solo. - **Partie hébergée par un joueur** : l'hôte configure le serveur local et décide si le mode triche est autorisé. - **Serveur dédié** : l'administrateur configure les droits côté serveur. - **Client distant** : il ne peut pas s'accorder lui-même un privilège.

Le serveur vérifie les droits à chaque commande privilégiée, et pas uniquement au moment de l'activation initiale. La session est marquée non classée et aucun résultat classé n'est envoyé.

### 2.10 Interface graphique et portage Android

Le jeu utilise actuellement Tkinter pour le menu et Pygame pour la partie. La cible proposée est une interface Pygame unifiée, afin de réduire le nombre de technologies graphiques et de faciliter l'adaptation des interactions tactiles.

Cette évolution implique une réécriture des écrans et composants Tkinter ; elle ne se limite pas à changer le point d'entrée.

Il faut préserver autant que possible : - le gestionnaire de ressources ; - les adaptateurs de ressources lorsque leur abstraction reste utile ; - les thèmes et leurs rôles visuels ; - la séparation entre règles métier et présentation.

Le portage Android est un objectif à valider par un prototype technique. L'utilisation de Pygame ne garantit pas à elle seule la compatibilité Android. Il faudra vérifier la chaîne de compilation, les dépendances, les ressources, les événements tactiles, le cycle de vie de l'application et les contraintes réseau de la plateforme.

### 2.11 Configuration

Le projet utilise déjà des fichiers YAML. La cible est de conserver ce format plutôt que d'introduire TOML uniquement pour les nouvelles fonctionnalités.

Organisation indicative :

``` text
config/
    config_app.yaml
    config_user.yaml
    config_server.yaml
```

Les secrets ne doivent pas être placés dans une configuration distribuée avec le client. Ils doivent être fournis au processus serveur par un mécanisme local adapté (variables d'environnement ou fichier privé non versionné).
---

## 3. Rationnels des décisions

-----------------------------------------------------------------------
Décision cible                      Rationnel ----------------------------------- ----------------------------------- Conserver le moteur indépendant de  Permet de réutiliser les règles en l'UI                                solo, en réseau et sur serveur dédié.

Conserver le mode solo local        Évite de rendre le jeu dépendant d'un réseau ou d'un compte.

Introduire un adaptateur client     Évite de dupliquer l'interface et local/réseau                        de mélanger rendu et transport.

Rendre le serveur autoritaire en    Empêche les clients de décider duel                                seuls des actions et du résultat.

Séparer salons et parties           Le salon gère l'attente et les participants ; la partie gère la simulation.

Associer un joueur à chaque camp    Permet l'identification et l'autorisation correctes des actions en 1v1.

Distinguer connexion et présence en Une déconnexion temporaire ne doit partie                              pas être confondue immédiatement avec un abandon.

Conserver le protocole JSON         Les deux extrémités partagent un versionné                           contrat explicite et testable.

Séparer fréquence de simulation et  Permet d'ajuster le trafic sans fréquence des snapshots             changer les règles du moteur.

Commencer par le LAN                Réduit les contraintes de déploiement, de sécurité Internet et de traversée NAT.

Reporter le serveur de comptes      Le duel LAN invité peut être validé sans construire immédiatement l'authentification.

Utiliser des jetons opaques en V1   Suffisant pour le périmètre initial et plus simple à révoquer côté serveur.

Réserver l'écriture des résultats   Évite qu'un client falsifie les au serveur de parties               statistiques.

Marquer les parties triche comme    Empêche de mélanger des résultats non classées                        obtenus avec des règles modifiées et les résultats officiels.

Remplacer progressivement Tkinter   Réduit la coexistence de deux par Pygame                          interfaces et prépare un prototype mobile.

Conserver YAML                      Évite d'ajouter un second format de configuration sans bénéfice fonctionnel.
-----------------------------------------------------------------------
---

## 4. Éléments à spécifier avant de figer la cible

Quinze sujets de protocole devaient être tranchés avant de considérer le contrat réseau comme figé. Beaucoup l'ont été depuis dans `docs/serveur/decisions_server_v2.0.md` ; la liste d'origine (`docs/protocole/decisions_protocole_v1.0.md` §9) n'en tient pas compte. Le tableau ci-dessous donne l'état.

Légende : **Décidé** = règle écrite dans un document de référence ; **Partiel** = une partie est décidée, le reste est nommé ; **Ouvert** = rien d'arrêté. « Code à aligner » signale une décision documentée dont `messages.py` ou `protocole.py` ne reflète pas encore le contenu.

| # | Sujet | Statut | Référence | Reste à faire |
|---|---|---|---|---|
| 1 | Cycle de vie d'une connexion, d'une session, d'un salon et d'une partie | Décidé | `decisions_server_v2.0.md` §2 et §3 | — |
| 2 | Cardinalités : salons par joueur, joueurs par salon, spectateurs | Ouvert | `gestionnaire_salons.md` §5.3 (« pas de politique générale de capacité ») | Proposition V1 : 2 places, un salon par joueur, pas de spectateur |
| 3 | États d'un salon et transitions | Partiel | `decisions_server_v2.0.md` §2 (`attente`, `en_cours`, `ferme`) | `gestionnaire_salons.md` décrit `PRET` et `TERMINE`, qui n'existent pas dans `messages.py` : aligner. Transitions exceptionnelles (départ d'un joueur « prêt », connexion perdue avant le lancement) à spécifier |
| 4 | Contenu de `hello`, `welcome`, `connexion`, `connecte` | Décidé, code à aligner | `decisions_server_v2.0.md` §4 et §9 | Mettre `messages.py` en conformité (étape 2) |
| 5 | Jetons : format, portée, durée de vie, révocation | Partiel | `decisions_server_v2.0.md` §5 (reprise sous 60 s, deux connexions sur un même jeton) ; `gestionnaire_parties.md` §5.1 (`secrets.token_urlsafe(32)` pour `owner_token`) | Format des jetons joueur, révocation explicite, durée au-delà du délai de reprise |
| 6 | Payloads de chaque commande et notification | Ouvert | `protocole_reseau.md` (état partiel) | Spécifier champ par champ (étape 2) |
| 7 | Séquencement, doublons, trous de séquence | Décidé | `decisions_server_v2.0.md` §6 et §7 | — |
| 8 | Sémantique du `tick` et moment d'application des actions | Décidé | `decisions_server_v2.0.md` §6 ; `boucle_simulation.md` | — |
| 9 | Contenu d'un snapshot et resynchronisation | Décidé, code à aligner | `decisions_server_v2.0.md` §8 (pas de type `resync`) | `messages.py` définit encore `resync_request` : retirer ou justifier |
| 10 | Catalogue des erreurs et conséquences sur la connexion | Ouvert | `protocole_communication.md` (« restent à figer »), `protocole_reseau.md` §8.3 (base de travail) | Catalogue complet, distinction `error` / `refus` |
| 11 | Heartbeat, délais, reconnexion, abandon | Partiel | `decisions_server_v2.0.md` §5 (60 s) ; types `ping` / `pong` existants | Intervalle et délai d'expiration du heartbeat. Écart à résoudre : la doc suspend la simulation dès la déconnexion et abandonne la partie après 60 s, alors que `GestionnaireParties` laisse tourner la simulation 10 s (`pause_sans_connexion_secondes`) |
| 12 | Compatibilité entre versions | Décidé pour la V1 | `decisions_server_v2.0.md` §4 (version incompatible : `version_acceptee = false`, puis fermeture) | Stratégie d'évolution après la 1.0, hors périmètre V1 |
| 13 | Tests de contrat | Ouvert | `decisions_protocole_v1.0.md` §9 | Livrable de l'étape 2 : messages valides, invalides, transitions |
| 14 | Résultats classés, invités, solo | Partiel | §2.8 et §8 du présent document | Statistiques d'un invité « sauf politique explicite » ; conservation des statistiques solo (décision produit) |
| 15 | Autorisation du mode triche | Partiel | §2.9 et §8 du présent document ; solo implémenté (`game.cheat`, contrôle dans `GestionnaireParties`) | Modalités réseau proposées, à valider : `triche_autorisee` dans `config_server.yaml` annoncé dans `welcome`, `cheat_mode` demandé à la création du salon et figé ensuite, pause réservée au propriétaire, option refusée dès qu'un salon compte deux humains |

Bilan : 6 sujets décidés, 5 partiels, 4 ouverts. Le travail restant se concentre sur les points 6, 10 et 13 (étape 2) et sur les arbitrages 2, 3, 5, 11, 14 et 15.

Ces décisions doivent être reportées dans les documents de référence du protocole (§7) et accompagnées de tests.
---

## 5. Périmètre recommandé par version

### V1 --- Solo consolidé et duel LAN

Inclus : - moteur existant conservé ; - modèle de session à deux joueurs ; - serveur de parties LAN ; - salons ; - duel hébergé ; - client local et client réseau ; - reconnexion de base ; - mode invité ; - protocole documenté et testé.

Exclus : - comptes obligatoires ; - classement public ; - déploiement Internet ; - traversée NAT ; - application Android finalisée.

### V1.x --- Comptes et statistiques locales au service

Inclus : - serveur de comptes ; - profils ; - authentification ; - statistiques de parties admissibles ; - authentification serveur à serveur ; - distinction classé / non classé.

### V2 --- Distribution et ouverture

Objectifs possibles : - serveurs dédiés publics ; - connexion Internet ; - déploiement Android ; - amélioration de l'exploitation et de la supervision ; - matchmaking et classement si ces fonctions sont retenues.
---

## 6. Risques et mesures de maîtrise

-----------------------------------------------------------------------
Risque                  Conséquence possible    Mesure ----------------------- ----------------------- ----------------------- Mélange client / moteur Clients capables de     Passer par l'adaptateur en réseau               contourner l'autorité   réseau et ne simuler serveur                 que côté serveur

Modèle de session à     Duel fragile ou droits  Modèle explicite de propriétaire unique     ambigus                 participants par camp

Protocole incomplet     Désaccord               Tests de contrat avant client/serveur et bugs  serveur complet difficiles à diagnostiquer

Reconnexion mal définie Perte de partie ou      Jeton de reconnexion reprise par le mauvais  distinct et cycle de joueur                  vie spécifié

Secret embarqué dans le Mode triche ou          Secrets uniquement côté client                  privilèges              serveur contournables

Résultats envoyés par   Statistiques            Résultats émis par le le client               falsifiables            serveur de simulation

Double enregistrement   Statistiques erronées   Identifiant unique et d'un match                                      traitement idempotent

Réécriture UI trop      Régression du jeu       Terminer et tester le précoce                 desktop                 duel LAN avant le chantier UI

Hypothèse de            Effort de portage       Prototype Android isolé compatibilité Android   sous-estimé             avant engagement non vérifiée                                    complet

Multiplication des      Maintenance et          Conserver YAML formats de              comportements configuration           divergents
-----------------------------------------------------------------------
---

## 7. Organisation documentaire cible

Chaque sujet a **un seul document de référence**. Les autres documents qui en parlent le résument ou le citent, et ne le contredisent pas.

| Sujet | Document de référence | Documents liés |
|---|---|---|
| Cible, périmètre, ordre des étapes, décisions validées | `docs/todo/todo.md` | — |
| Responsabilités client / serveur / moteur | `docs/architecture/architecture_client_serveur.md` | `architecture_jeu.md` (modules), `architecture_moteur.md` (contrat du moteur) |
| Règles du jeu, niveaux, personnages, IA | `docs/moteur_jeu/regles.md` | `niveaux.md`, `personnages.md`, `role_ai.md` |
| Enveloppe, messages, conventions applicatives | `docs/protocole/protocole_communication.md` | `protocole_reseau.md` (modèles, codec, état de l'implémentation) |
| Règles du protocole : cycle de vie, handshake, reconnexion, séquences, actions, synchronisation | `docs/serveur/decisions_server_v2.0.md` | `docs/protocole/decisions_protocole_v1.0.md` (principes de départ ; la v2.0 le complète et, en cas de recouvrement, le remplace) |
| Mise en place du serveur (découpage, transport, jetons, salons) | `docs/serveur/mise_en_place_serveur.md` | `architecture_serveur.md` (composants et état du code) |
| Salons | `docs/serveur/gestionnaire_salons.md` | — |
| Sessions et parties | `docs/serveur/gestionnaire_parties.md` | — |
| Horloge et ticks | `docs/serveur/boucle_simulation.md` | `docs/protocole/threads_asyncio_websocket.md` (modèle de threads : conclusion à rédiger) |
| Cible serveur et trajectoire | `docs/evolutions/evolution_serveurs.md` | `deploiement_android.md` (prototype et stratégie de portage) |
| Stratégie de tests | `docs/tests/vision_globale_tests.md` | `tests_unitaires.md` (commandes et état de référence) |
| Client et ressources | `docs/client/affichage_jeu.md` | `docs/resources/resource_architecture.md`, `resource_suivi.md` |

Documents historiques, à ne pas utiliser comme référence : `docs/resources/etape2.md`, `docs/client/tkinter.md`, `docs/client/note_ui.md`.

**Numérotation des étapes.** Seule celle du §10 de ce document fait foi. Les mentions « étape 4 » ou « sous-étape 4.x » dans `mise_en_place_serveur.md`, `gestionnaire_salons.md` et `evolution_serveurs.md` viennent d'un ancien plan de migration (voir la note en tête de `mise_en_place_serveur.md`).

**Règle de mise à jour.** Une décision est écrite d'abord dans son document de référence, puis reflétée dans les modèles et les tests. Un écart entre une décision et le code est un défaut à corriger, pas une règle à inventer. Éviter de maintenir plusieurs descriptions concurrentes d'une même règle.
---

## 8. Décisions validées

Les choix suivants sont validés et constituent les décisions de référence pour la suite du développement :

- [x] Le premier multijoueur livré est bien un duel 1 contre 1 sur LAN.
- [x] Le mode solo reste autonome et sans serveur.
- [x] Le serveur de parties est l'autorité de toute partie réseau.
- [x] Le salon est un objet distinct de la partie.
- [x] Chaque joueur possède son propre jeton de session/reconnexion.
- [x] Le protocole JSON V1.0 existant est la base à compléter, pas à remplacer sans décision.
- [x] Le serveur de comptes est reporté après validation du duel LAN.
- [x] Les parties triche sont non classées.
- [x] YAML reste le format de configuration.
- [x] Le remplacement de Tkinter par Pygame intervient après stabilisation du duel LAN.
- [x] Android commence par un prototype technique, sans présumer de la compatibilité complète.
---

## 9. Conclusion

La cible recommandée est une architecture dans laquelle le moteur reste indépendant, le client peut fonctionner en local ou à travers le réseau, et le serveur de parties devient l'autorité des duels. Les salons gèrent l'attente et les participants ; les sessions gèrent les joueurs et la simulation ; le serveur de comptes apporte ensuite l'identité et les statistiques sans intervenir dans le moteur.

La trajectoire la moins risquée consiste à consolider le modèle de session, figer le protocole, livrer le duel LAN, puis seulement unifier l'interface, ajouter les comptes et prototyper Android.

Les décisions structurantes de cette cible sont validées. Les détails de protocole et de cycle de vie encore ouverts doivent être spécifiés et testés avant de considérer la V1 réseau comme figée.

---

## 10. Étapes de développement

L'ordre ci-dessous vise à valider les risques techniques tôt, à conserver un mode solo fonctionnel et à éviter de développer les comptes ou Android avant que le duel LAN soit stable.

### Étape 0 --- Établir l'état de référence

**Objectif :** disposer d'une base vérifiable avant les changements.

Travaux :
- exécuter les tests existants
- vérifier le démarrage du mode solo
- vérifier la création, l'avancement et la terminaison d'une partie
- relever les points d'entrée et les modules effectivement utilisés
- identifier les écarts entre documentation et code
- définir les tests de non-régression à conserver.

**Critères de sortie :**
- mode solo reproductible
- - tests de référence exécutables
- - liste des écarts documentaires et techniques établie

### Étape 1 --- Stabiliser les contrats et le modèle de session

**Objectif :** rendre le modèle métier capable de représenter un duel sans introduire encore toute l'infrastructure réseau.

**Git :** feat_session_duel

Travaux :
- définir le modèle `JoueurPartie` ou son équivalent
- faire évoluer `SessionPartie` vers deux participants
- associer chaque participant à un camp
- séparer les états de connexion
- définir les jetons de session et de reconnexion
- définir les règles de propriété et d'autorisation des commandes
- spécifier les transitions de cycle de vie.

**Critères de sortie :**
- tests unitaires des deux camps
- - impossibilité pour un participant d'agir au nom de l'autre
- - tests de session à un et deux joueurs
- - mode solo toujours fonctionnel

### Étape 2 --- Finaliser le protocole réseau V1

**Objectif :** figer un contrat partagé par le client et le serveur.

**Git :** feat_protocole_v1

Travaux :
- compléter les modèles Pydantic
- définir les messages de handshake
- définir les messages de salon et de partie
- préciser séquences, ticks, snapshots et resynchronisation
- définir les erreurs et les règles de fermeture
- définir heartbeat, timeout et reconnexion
- écrire les tests de contrat.

**Critères de sortie :**
- chaque message est documenté et validé par un modèle
- - tests des messages valides et invalides
- - mêmes conventions dans documentation, modèles et tests
- - incompatibilité de version détectée explicitement

### Étape 3 --- Construire le serveur de parties LAN

**Objectif :** permettre à deux clients de rejoindre une partie simulée par un serveur autoritaire sur le réseau local.

**Git :** feat_serveur_lan (sous-tags possibles : feat_transport_ws, feat_salons, feat_reconnexion)

Travaux :
- implémenter le transport WebSocket
- gérer les connexions et leur cycle de vie
- implémenter `GestionnaireSalons`
- intégrer `GestionnaireParties`
- lancer la simulation à 20 Hz
- recevoir, valider et appliquer les commandes
- diffuser snapshots et événements
- traiter les déconnexions et reconnexions
- ajouter les journaux utiles au diagnostic.

**Critères de sortie :**
- deux machines du même LAN peuvent rejoindre un salon
- - le serveur est l'unique autorité de simulation
- - les deux clients observent un état cohérent
- - une déconnexion ne détruit pas immédiatement la partie
- - les tests de reconnexion et d'abandon passent

### Étape 4 --- Introduire l'abstraction client locale/réseau

**Objectif :** faire fonctionner le même client graphique en solo et en duel.

**Git :** feat_partie_client

Travaux :
- introduire le contrat `PartieClient` ou une abstraction équivalente
- adapter le mode local sans changer les règles
- développer l'adaptateur réseau
- séparer envoi des commandes et réception des états
- adapter les contrôles pour gérer les refus du serveur
- adapter le rendu aux snapshots reçus
- ajouter les écrans de connexion, hébergement et entrée dans un salon.

**Critères de sortie :**
- le mode solo utilise l'adaptateur local
- - le duel utilise l'adaptateur réseau
- - le rendu et les contrôles ne dépendent pas directement de `GestionnaireParties` en mode réseau
- - les deux modes sont couverts par des tests

### Étape 5 --- Valider le duel LAN et durcir le serveur

**Objectif :** rendre le multijoueur local fiable avant d'ajouter les comptes.

**Git :** feat_duel_lan_durci

Travaux :
- tester plusieurs sessions et salons
- tester les connexions interrompues
- tester les messages malformés et les actions non autorisées
- tester les délais et abandons
- vérifier les limites de taille des messages
- contrôler le comportement lorsque le serveur s'arrête
- vérifier la configuration du pare-feu et les erreurs réseau
- mesurer latence, fréquence des snapshots et charge.

**Critères de sortie :**
- scénario complet de duel LAN reproductible
- - aucune action d'un client ne peut modifier le camp adverse
- - comportement documenté en cas de perte de connexion
- - journaux permettant de diagnostiquer une partie

### Étape 6 --- Déplacer le menu vers Pygame

**Objectif :** unifier l'interface graphique et préparer l'étude Android.

**Git :** feat_menu_pygame

Travaux :
- inventorier les écrans et comportements Tkinter
- définir les écrans et composants Pygame
- réutiliser les thèmes et le gestionnaire de ressources lorsque possible
- reprendre les réglages et cartes de personnages
- intégrer les choix Solo / Héberger / Rejoindre
- traiter redimensionnement, clavier, souris et tactile
- supprimer Tkinter seulement lorsque la parité fonctionnelle est atteinte.

**Critères de sortie :**
- toutes les fonctions utiles du menu sont disponibles dans Pygame
- - le lancement du jeu et les réglages fonctionnent
- - les ressources sont chargées sans dépendance à Tkinter
- - le parcours desktop est couvert par des tests manuels documentés

### Étape 7 --- Ajouter les comptes et statistiques

**Objectif :** introduire l'identité persistante sans coupler le moteur au service de comptes.

**Git :** feat_comptes

Travaux :
- créer le service HTTP/REST
- définir le stockage des comptes
- implémenter inscription et connexion
- hacher les mots de passe
- émettre et vérifier des jetons opaques
- protéger les opérations serveur à serveur
- associer les comptes aux participants authentifiés
- transmettre les résultats de matchs avec un identifiant unique
- rendre l'enregistrement des résultats idempotent
- exclure les parties triche et non classées des statistiques officielles.

**Critères de sortie :**
- un joueur peut se connecter et consulter son profil
- - le serveur de parties peut vérifier une identité
- - un client ne peut pas écrire un résultat officiel
- - un même match ne peut pas être comptabilisé deux fois
- - les parties invitées et triche suivent la politique définie

### Étape 8 --- Prototype Android

**Objectif :** vérifier la faisabilité réelle du portage avant d'engager une adaptation complète.

**Git :** feat_android_proto

Travaux :
- choisir et valider la chaîne de compilation
- produire un APK minimal
- vérifier les dépendances Pygame
- tester chargement des ressources et audio
- adapter les contrôles tactiles
- tester suspension, reprise et fermeture de l'application
- tester la connexion à un serveur LAN
- vérifier les contraintes réseau propres à Android.

**Critères de sortie :**
- APK installable sur un appareil cible
- - menu et partie fonctionnels
- - commandes tactiles utilisables
- - connexion à un serveur LAN validée ou limites précisément documentées

### Étape 9 --- Ouverture Internet et serveurs dédiés publics

**Objectif :** étendre le service au-delà du LAN.

**Git :** feat_internet

Cette étape est volontairement postérieure à la V1 LAN.

Travaux possibles :
- déploiement sur VPS
- HTTPS et configuration du domaine
- reverse proxy
- supervision et sauvegardes
- gestion des secrets et rotation
- limitation de débit et protections réseau
- stratégie de traversée NAT ou relais si nécessaire
- politique de modération et d'administration des serveurs.

**Critères de sortie :**
- déploiement reproductible
- - service observable et sauvegardé
- - connexions publiques sécurisées
- - procédures d'exploitation et de mise à jour documentées

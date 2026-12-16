# Feuille de route

- **Statut :** Référence de planification
- **Domaine :** Développement
- **Dernière vérification :** 2026-12-15
- **Documents associés :** `development/vision.md`, `development/decisions.md`, `development/status.md`, `architecture/client_server.md`

La vision produit et les versions fonctionnelles sont définies dans `vision.md`. La présente roadmap fixe l’ordre de réalisation technique. Les étapes sont les seules références de planification ; les évolutions non engagées restent dans les études `evolution/evolution_*.md`.

## 1. Cible fonctionnelle

La trajectoire fonctionnelle (V1 à V7) est définie dans `development/vision.md`, qui en est la seule référence. Seules V1 et V2 sont engagées : V1 est terminée, V2 est en cours. Les versions V3 à V7 sont des pistes non arbitrées.

Les versions fonctionnelles ne sont pas des numéros d'étapes : les étapes ci-dessous (§2 à §9) décrivent les chantiers techniques.

### 1.1. Périmètre de la V2

La V2 est considérée comme terminée lorsque les conditions suivantes sont réunies :

- Le jeu solo reste entièrement fonctionnel.
- Le client graphique est entièrement sous Pygame.
- Deux joueurs peuvent jouer ensemble sur un réseau local.
- Un joueur peut créer un salon et communiquer son identifiant.
- Un second joueur peut rejoindre ce salon.
- Le serveur autoritaire gère les participants et la partie.
- Les permissions et les actions sont contrôlées côté serveur.
- La reconnexion fonctionne dans la fenêtre prévue.
- Les erreurs réseau et les refus métier sont correctement traités.
- Les tests de non-régression et d'intégration sont validés.

La V2 n'inclut ni spectateurs, ni comptes, ni matchmaking, ni serveur public, ni client Android, ni migration de client, ni évolution de l'IA ou des cartes.

### 1.2. Préparation des versions futures

La V2 doit préparer les évolutions suivantes :

- V3 : le client doit rester découplé du serveur et du moteur.
- V4 : les salons doivent organiser des participants selon leur rôle ; les permissions doivent être contrôlées côté serveur ; les snapshots doivent pouvoir être adaptés au rôle destinataire.
- V5 : le joueur doit pouvoir être associé facultativement à un compte persistant, sans rendre le compte obligatoire.
- V6 et V7 : les évolutions de l'IA et des cartes doivent rester indépendantes du transport réseau et de l'identité des joueurs.

Cette préparation concerne les contrats et les responsabilités. Elle ne justifie pas l'implémentation anticipée des fonctionnalités futures.

### 1.3. Évolutions hors V2

Les versions V3 à V7 sont des objectifs successifs. Elles ne constituent pas des dépendances de la V2.

L'ouverture Internet, les serveurs publics, le matchmaking, la visibilité publique et les invitations avancées restent des évolutions distinctes, à arbitrer ultérieurement.

## 2. Conventions de réalisation et de tags

- Une branche de travail `wip/feat_xxx` est créée pour chaque étape significative.
- Le tag indiqué est posé après merge et validation des critères de sortie.
- Un tag n’est pas posé sur la seule base de l’achèvement du code : les tests et la documentation associés doivent être vérifiés.
- Les tags ci-dessous sont les tags prévus dans les documents sources ; leur existence dans Git n’a pas été vérifiée.

| Ordre | Chantier | Tag prévu | Dépendances |
|---|---|---|---|
| 0 | Points bloquants et contrats à clarifier | — | Audit du code existant |
| 1 | Abstraction client locale/réseau et client réseau | `feat_game_client` | Décisions et protocole existants |
| 1bis | Menu Pygame et retrait de Tkinter | `feat_pygame_menu` | Contrats client suffisamment stables ; peut être conduit entre les phases de l’étape 1 sans retarder la validation LAN |
| 2 | Validation et durcissement du duel LAN | `feat_lan_duel_hardening` | Étape 1 et 1bis |
| 3 | Comptes et statistiques | `feat_accounts` | Duel LAN stabilisé ; périmètre et politique classé/invité précisés |
| 4 | Prototype Android / étude de portage | `feat_android_prototype` | Menu Pygame stabilisé ; choix technologique à confirmer (Godot n’est pas acté) |
| 5 | Ouverture Internet et serveurs dédiés | `feat_internet` | Duel LAN stabilisé ; sécurité, exploitation et stratégie réseau définies |

## 3. Étape 0 — Points à corriger et risques à lever

**Objectif :** traiter les défauts de contrat et les risques identifiés avant de considérer le client réseau et le duel LAN comme stabilisés.

Travaux recensés :

- Clarifier le parcours « Héberger » et son mode d’exécution ; éviter de reconduire un sous-processus si le menu Pygame doit l’éliminer.
- ~~Unifier les chemins de pose~~ **Fait (2026-12-15)** : `programmer_poser` est la seule voie (file, application au tick) ; `poser` et `poser_action` sont supprimés (`decisions.md` §7).
- ~~Faire remonter au client les résultats métier des placements~~ **Fait (2026-12-15)** : `action_result` après le tick en réseau ; `dernier_resultat_de_pose` en local.
- Définir un objet d’affichage commun alimenté par le moteur local ou par le snapshot réseau ; le rendu ne doit pas lire directement `Partie`.
- Transformer l’absence de dépendance du client envers `GestionnaireParties`, `SessionPartie` ou `Partie` en contrôle/test automatisé.
- Prévoir l’interpolation entre rendu à 60 fps et état réseau à 20 Hz, en tenant compte de la gigue Wi-Fi.
- Définir la configuration de l’adresse serveur et étudier la découverte LAN ; `client.yaml` était mentionné comme absent dans le plan source.
L'identifiant de salon est le parcours de référence (car c'est simple). La découverte automatique LAN est une amélioration facultative.
- Garder l’étude de la vue spectateur (notamment snapshot neutre) dans le périmètre de conception seulement, sans implémenter les spectateurs dans V2.

**Critères de sortie :** les contrats de commande, de résultat et d’affichage sont documentés ; les risques bloquants sont soit corrigés, soit transformés en tâches explicites des étapes suivantes. Les points non vérifiés dans le code restent signalés dans `status.md`.

## 4. Étape 1 — Introduire l’abstraction client locale/réseau

**Tag Git prévu :** `feat_game_client`  
**Objectif :** faire fonctionner le même client graphique en solo et en duel.

Travaux :

- introduire le contrat `PartieClient` ou une abstraction équivalente ;
- adapter le mode local sans changer les règles ;
- développer l’adaptateur réseau ;
- séparer l’envoi des commandes et la réception des états ;
- adapter les contrôles pour gérer les refus du serveur ;
- adapter le rendu aux snapshots reçus ;
- ajouter les écrans de connexion, hébergement et entrée dans un salon ;
- conserver les détails de jetons, sessions, files et ticks dans les adaptateurs, pas dans l’interface client.

**Critères de sortie :**

- le mode solo utilise l’adaptateur local ;
- le duel utilise l’adaptateur réseau ;
- le rendu et les contrôles ne dépendent pas directement de `GestionnaireParties` en mode réseau ;
- le client graphique n’a pas de dépendance directe envers `GestionnaireParties`, `SessionPartie` ou `Partie` là où l’abstraction l’interdit ;
- les deux modes sont couverts par des tests ;
- le mode solo reste fonctionnel.

## 5. Étape 1bis — Déplacer le menu vers Pygame

**Tag Git prévu :** `feat_pygame_menu`  
**Objectif :** unifier l’interface graphique et préparer l’étude du déploiement mobile.

Travaux :

- inventorier les écrans et comportements Tkinter ;
- définir les écrans et composants Pygame ;
- réutiliser les thèmes et le gestionnaire de ressources lorsque possible ;
- reprendre réglages et cartes de personnages ;
- intégrer les choix Solo / Héberger / Rejoindre ;
- supprimer le lancement en sous-processus depuis Tkinter ;
- traiter redimensionnement, clavier, souris et tactile ;
- tester les transformations entre coordonnées logiques et physiques ;
- supprimer Tkinter seulement lorsque la parité fonctionnelle est atteinte ;
- vérifier chargement et libération des ressources.

**Critères de sortie :** toutes les fonctions utiles du menu sont disponibles dans Pygame ; le lancement et les réglages fonctionnent ; les ressources ne dépendent plus de Tkinter ; parcours desktop complet vérifié ; aucun menu Tkinter ni sous-processus requis pour lancer le jeu.

## 6. Étape 2 — Valider et durcir le duel LAN

**Tag Git prévu :** `feat_lan_duel_hardening`

**Version fonctionnelle :** V2

**Objectif :** livrer un jeu solo et un duel LAN fiables avec un client Pygame et un serveur autoritaire.

### Critères de sortie

**Expérience utilisateur :**

- Le jeu solo fonctionne sans serveur réseau.
- Le client Pygame permet de lancer une partie solo.
- Un joueur peut héberger un salon et obtenir son identifiant.
- Un second joueur peut rejoindre ce salon à partir de cet identifiant.
- Les deux joueurs peuvent jouer une partie complète.
- Le résultat de la partie est correctement affiché.
- Le parcours fonctionne sur deux machines physiques du même réseau local.

**Architecture :**

- Le serveur est l'unique autorité sur la simulation.
- Le salon organise les participants et leurs accès.
- La partie porte la simulation.
- Les cycles de vie du salon et de la partie sont distincts.
- Les connexions sont indépendantes des identités de joueurs.
- La reconnexion retrouve le participant et la partie existants.
- Les autorisations sont vérifiées côté serveur.
- Le client ne dépend pas des objets internes du serveur ou du moteur.
- Le moteur reste indépendant du transport WebSocket.

**Fiabilité :**

- Suspension immédiate en cas de déconnexion.
- Reprise dans la fenêtre de 60 secondes.
- Abandon après expiration.
- Déconnexion simultanée des deux joueurs testée.
- Snapshots et resynchronisation testés.
- Séquences et doublons contrôlés.
- Messages invalides et actions non autorisées correctement traités.

**Non-régression :**

- Tests moteur et règles du jeu passants.
- Tests du mode solo passants.
- Aucun compte nécessaire.
- Aucun spectateur admis.
- Aucune dépendance à Android, Godot ou un serveur public.

**Validation finale :**

- Tests automatisés passants.
- Test de bout en bout avec deux clients.
- Essai sur deux machines physiques.
- Documentation actualisée.
- Journaux exploitables en cas d'incident.

Le jalon V2 est validé lorsque tous les critères obligatoires sont satisfaits.

Les préparations architecturales de V3 à V7 ne constituent pas des critères fonctionnels de livraison de V2.

## 7. Étape 3 — Comptes et statistiques

**Tag Git prévu :** `feat_accounts`  
**Dépendance :** étape 2 terminée.  
**Objectif :** introduire l’identité persistante sans coupler le moteur au service de comptes.

Travaux issus des plans précédents :

- créer un service HTTP/REST et définir son stockage ;
- implémenter inscription et connexion ;
- hacher les mots de passe ;
- émettre et vérifier des jetons opaques ;
- protéger les opérations serveur à serveur ;
- associer les comptes aux participants authentifiés ;
- transmettre les résultats avec un identifiant unique et rendre leur enregistrement idempotent ;
- exclure les parties triche et non classées des statistiques officielles.

**Critères de sortie :** connexion et consultation du profil possibles ; serveur de parties capable de vérifier une identité ; un client ne peut pas écrire un résultat officiel ; un match n’est comptabilisé qu’une fois ; politique invité/triche appliquée et testée ; mode invité toujours utilisable sans compte.

**Réserve :** l’affectation de ce chantier à une version V4/V5 a varié dans les documents antérieurs. Cette roadmap fixe sa dépendance technique, pas son numéro de version fonctionnelle.

## 8. Étape 4 — Prototype Android et validation de la stratégie client

**Tag Git prévu :** `feat_android_prototype`  
**Dépendance :** menu Pygame stabilisé.  
**Objectif :** vérifier la faisabilité réelle d’un client mobile avant d’engager une adaptation complète.

Travaux :

- réviser `evolution/android_deployment.md` selon l’architecture réelle ;
- inventorier et vérifier les dépendances (Pygame, Pydantic, PyYAML, TOML, YAML et ressources) ;
- vérifier le chargement des configurations et ressources dans le paquet ;
- choisir et valider la chaîne de compilation et le client WebSocket ;
- adapter les contrôles tactiles ;
- tester suspension, reprise et fermeture de l’application ;
- tester la connexion à un serveur LAN si le réseau fait partie du prototype ;
- évaluer explicitement la piste Godot et ses coûts avant toute décision de migration.

**Critères de sortie :** APK installable sur un appareil cible ; menu et partie fonctionnels ; commandes tactiles utilisables ; connexion LAN validée ou limites précisément documentées. Un prototype ne vaut pas décision de portage complet.

## 9. Étape 5 — Ouverture Internet et serveurs dédiés publics

**Tag Git prévu :** `feat_internet`  
**Dépendance :** duel LAN stabilisé et revue de sécurité dédiée.  
**Objectif :** étendre le service au-delà du réseau local.

Travaux possibles :

- déploiement sur VPS ;
- HTTPS et configuration du domaine ;
- reverse proxy ;
- supervision et sauvegardes ;
- gestion des secrets et rotation ;
- limitation de débit et protections réseau ;
- stratégie de traversée NAT ou relais si nécessaire ;
- politique de modération et d’administration des serveurs ;
- gestion explicite des versions et compatibilités.

**Critères de sortie :** déploiement reproductible ; service observable et sauvegardé ; connexions publiques sécurisées ; procédures d’exploitation et de mise à jour documentées ; tests de bout en bout réussis.

## 10. Évolutions hors séquencement engagé

Les sujets suivants ne sont pas intégrés à l’ordre ferme des étapes tant que leur périmètre et leur priorité ne sont pas arbitrés :

- salons enrichis et spectateurs : étude dans `evolution/evolution_salons_duel_spectateurs.md` ;
- amélioration de l’IA ;
- nouvelles cartes, personnages et modes ;
- matchmaking, visibilité publique et invitations avancées ;
- extraction éventuelle du protocole dans un dépôt autonome ;
- création effective des dépôts client et comptes, selon la trajectoire validée.

Une étude validée doit être arbitrée, inscrite dans `decisions.md` si elle crée des invariants, puis planifiée ici avant d’être considérée comme engagée.

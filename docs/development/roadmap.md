# Feuille de route

- **Statut :** Référence (la numérotation des étapes de ce document est la seule qui fait foi)
- **Domaine :** Développement
- **Dernière vérification :** 2026-12-12
- **Documents associés :** `architecture/client_server.md` (cible et décisions), `development/status.md` (sujets de protocole encore ouverts)

Convention git : une branche de travail `wip/feat_xxx` par étape, puis un tag `feat_xxx` posé après le merge.

## 1. Périmètre recommandé par version

### V1 : Solo consolidé et duel LAN

Inclus :

- moteur existant conservé
- modèle de session à deux joueurs
- serveur de parties LAN
- salons
- duel hébergé
- client local et client réseau
- reconnexion de base
- mode invité
- protocole documenté et testé.

Exclus :

- comptes obligatoires
- classement public
- déploiement Internet
- traversée NAT
- application Android finalisée.

### V1.x : Comptes et statistiques locales au service

Inclus :

- serveur de comptes
- profils
- authentification
- statistiques de parties admissibles
- authentification serveur à serveur
- distinction classé / non classé.

### V2 : Distribution et ouverture

Objectifs possibles :

- serveurs dédiés publics
- connexion Internet
- déploiement Android
- amélioration de l'exploitation et de la supervision
- matchmaking et classement si ces fonctions sont retenues.

## 2. Étapes de développement

L'ordre ci-dessous vise à valider les risques techniques tôt, à conserver un mode solo fonctionnel et à éviter de développer les comptes ou Android avant que le duel LAN soit stable.

### Étape 0 : Établir l'état de référence

**Tag git :** `feat_baseline_tests` et `feat_entrypoints`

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
- tests de référence exécutables
- liste des écarts documentaires et techniques établie

### Étape 1 : Stabiliser les contrats et le modèle de session

**Tag git :** `feat_duel_session`

**Objectif :** rendre le modèle métier capable de représenter un duel sans introduire encore toute l'infrastructure réseau.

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
- impossibilité pour un participant d'agir au nom de l'autre
- tests de session à un et deux joueurs
- mode solo toujours fonctionnel

### Étape 2 : Finaliser le protocole réseau V1

**Tag git :** `feat_protocol_v1`

**Objectif :** figer un contrat partagé par le client et le serveur.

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
- tests des messages valides et invalides
- mêmes conventions dans documentation, modèles et tests
- incompatibilité de version détectée explicitement

### Étape 3 : Construire le serveur de parties LAN

**Tag git :** `feat_lan_server` (sous-tags possibles : `feat_ws_transport`, `feat_lobbies`, `feat_reconnection)`

**Objectif :** permettre à deux clients de rejoindre une partie simulée par un serveur autoritaire sur le réseau local.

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
- le serveur est l'unique autorité de simulation
- les deux clients observent un état cohérent
- une déconnexion ne détruit pas immédiatement la partie
- les tests de reconnexion et d'abandon passent

### Étape 4 : Introduire l'abstraction client locale/réseau

**Tag git :** `feat_game_client`

**Objectif :** faire fonctionner le même client graphique en solo et en duel.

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
- le duel utilise l'adaptateur réseau
- le rendu et les contrôles ne dépendent pas directement de `GestionnaireParties` en mode réseau
- les deux modes sont couverts par des tests

### Étape 5 : Valider le duel LAN et durcir le serveur

**Tag git :** `feat_lan_duel_hardening`

**Objectif :** rendre le multijoueur local fiable avant d'ajouter les comptes.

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
- aucune action d'un client ne peut modifier le camp adverse
- comportement documenté en cas de perte de connexion
- journaux permettant de diagnostiquer une partie

### Étape 6 : Déplacer le menu vers Pygame

**Tag git :** `feat_pygame_menu`

**Objectif :** unifier l'interface graphique et préparer l'étude Android.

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
- le lancement du jeu et les réglages fonctionnent
- les ressources sont chargées sans dépendance à Tkinter
- le parcours desktop est couvert par des tests manuels documentés

### Étape 7 : Ajouter les comptes et statistiques

**Tag git :** `feat_accounts`

**Objectif :** introduire l'identité persistante sans coupler le moteur au service de comptes.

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
- le serveur de parties peut vérifier une identité
- un client ne peut pas écrire un résultat officiel
- un même match ne peut pas être comptabilisé deux fois
- les parties invitées et triche suivent la politique définie

### Étape 8 : Prototype Android

**Tag git :** `feat_android_prototype`

**Objectif :** vérifier la faisabilité réelle du portage avant d'engager une adaptation complète.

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
- menu et partie fonctionnels
- commandes tactiles utilisables
- connexion à un serveur LAN validée ou limites précisément documentées

### Étape 9 : Ouverture Internet et serveurs dédiés publics

**Tag git :** `feat_internet`

**Objectif :** étendre le service au-delà du LAN.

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
- service observable et sauvegardé
- connexions publiques sécurisées
- procédures d'exploitation et de mise à jour documentées

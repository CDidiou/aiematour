# AieMaTour --- Plan de réalisation

Une réflexion en parallèle a été menée dans docs/development/evolutions_salons_duel_spectateurs.md
Il faut mener une étude préalable sur la pertinence de ces propositions et reporter en conséquence l'impact dans le plan de réalisation ci-dessous, qui ne tient pour l'instant compte d'aucune de ces propositions.


## Étape 1 — Intégrer le client réseau

### Phase A — Découpler le client de l'hébergement local

**Travail**
- Définir une interface commune de partie, indépendante du mode d'hébergement.
- Implémenter un adaptateur local s'appuyant sur `GestionnaireParties`.
- Faire évoluer le client graphique pour utiliser exclusivement cette interface.
- Découpler le rendu de l'objet moteur `Partie` en utilisant un état destiné à l'affichage.
- Unifier les chemins de soumission des commandes.
- Préserver intégralement le fonctionnement du mode solo.

L'interface de partie doit représenter les besoins du client, pas les mécanismes internes du gestionnaire.
Par exemple, le client doit pouvoir demander un placement sans connaître :
- le jeton propriétaire ;
- l'identifiant interne de session ;
- le mécanisme de mise en file du gestionnaire ;
- le fonctionnement des ticks du moteur.
Ces détails appartiennent à l'adaptateur local ou réseau.

**Critère de sortie :** le mode solo fonctionne à travers la nouvelle interface, sans dépendance directe du client graphique envers `GestionnaireParties`, `SessionPartie` ou `Partie`.


Entre la phase A et la phase B, on réalise l'étape 1 bis: suppression de Tkinter, menu Pygame, tactile, redimensionnement et ressources. !
Ainsi:
- on stabilise l'environnement graphique
- on élimine le fonctionnement en sous-processus
- on règle les problématiques tactiles et de redimensionnement
- on peux concevoir le transport réseau directement pour l'architecture graphique définitive
- on évite de devoir adapter deux fois certaines parties du client

### Phase B — Implémenter l'adaptateur réseau

**Travail**
- Implémenter le client WebSocket.
- Créer l'adaptateur `PartieReseau`.
- Isoler les opérations réseau de la boucle graphique Pygame.
- Intégrer les snapshots et événements.
- Corréler les commandes avec leurs résultats définitifs.
- Gérer les pertes de connexion, les reconnexions et les erreurs métier.
- Tester le fonctionnement du client contre le serveur LAN.

**Critère de sortie :** le client rejoint un salon, joue, reçoit les résultats des commandes et se reconnecte conformément aux décisions.

**Tag :** `lan-client-v1`

## Étape 1bis --- Remplacer Tkinter par un menu entièrement Pygame

Cette étape peut être préparée en parallèle des étapes 3 à 5, dès que
les contrats client sont suffisamment stables. Elle ne doit pas retarder
la validation du duel LAN.

**Travail** - remplacer le menu Tkinter par un menu Pygame ; - reprendre
les fonctions du menu existant ; - supprimer le lancement du jeu en
sous-processus depuis Tkinter ; - intégrer contrôles tactiles et
redimensionnement ; - tester les transformations entre coordonnées
logiques et physiques ; - maintenir un parcours desktop complet pendant
la migration ; - tester chargement et libération des ressources.

**Critère de sortie :** jeu lançable et pilotable depuis une interface
Pygame complète, sans menu Tkinter ni sous-processus.

**Tag :** `pygame-menu-v1`

## Étape 2 --- Valider et durcir le duel LAN

**Travail** - essais de bout en bout sur deux machines ; - départs,
retours et déconnexions ; - suspension commune et abandon après 60
secondes ; - salons complets, départ du propriétaire et transfert de
propriété ; - erreurs de protocole et refus métier ; - snapshots,
séquences et resynchronisation ; - correction des problèmes de
concurrence et de stabilité.

**Critère de sortie :** duel LAN complet validé, y compris les scénarios
de déconnexion et reconnexion.

**Tag :** `lan-v1`

## Étape 3 --- Mettre en place les comptes

À détailler dans une roadmap dédiée après stabilisation du duel LAN. Les
comptes ne doivent pas être un prérequis au fonctionnement du duel
invité.

**Critère de sortie :** comptes et cycle de vie testés, sans régression
du solo ni du mode invité.

**Tag :** `accounts-v1`

## Étape 4 --- Refaire et valider le déploiement Android

À commencer après stabilisation du menu Pygame.

**Travail** - réécrire `android_deployment.md` selon l'architecture
réelle ; - décrire le parcours actuel : sélection d'une carte puis choix
d'un point du terrain ; - définir un point d'entrée mobile Pygame, sans
Tkinter ni sous-processus ; - inventorier et vérifier Pygame, Pydantic,
PyYAML, TOML, YAML et les ressources ; - vérifier le chargement des
configurations et ressources dans le paquet Android ; - choisir et
valider le client WebSocket compatible Android ; - vérifier le cycle de
vie et les reprises après interruption.

**Critère de sortie :** APK prototype démarrant, affichant le menu et
permettant de jouer ; réseau validé s'il fait partie du périmètre du
prototype.

**Tag :** `android-prototype-v1`

## Étape 5 --- Préparer l'ouverture Internet

Après validation du duel LAN, réaliser une revue spécifique de la
sécurité, de l'hébergement, de l'observabilité, de la protection contre
les abus et de la gestion des versions.

**Critère de sortie :** déploiement distant documenté, sécurisé,
supervisé et validé par des tests de bout en bout.

**Tag :** `internet-beta-v1`


## Tags Git


|    Ordre | Étape                       | Tag |
|  ------- | --------------------------- | ------------------------- |
|        1 | Client réseau               | `lan-client-v1` |
|     1bis | Menu entièrement Pygame     | `pygame-menu-v1` |
|        2 | Validation du duel LAN      | `lan-v1` |
|        3 | Comptes                     | `accounts-v1` |
|        4 | Prototype Android           | `android-prototype-v1` |
|        5 | Ouverture Internet          | `internet-beta-v1` |




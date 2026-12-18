# Interaction avec le client

Le client desktop présente une partie, recueille les commandes du joueur et restitue les résultats du jeu. Il sépare le menu d'accueil de l'écran de partie : le menu utilise Tkinter et la partie utilise Pygame.

## Parcours utilisateur

Le menu actuel permet de consulter les personnages, de choisir une difficulté et de lancer une partie locale. Le jeu s'ouvre dans une fenêtre distincte ; à sa fermeture, le menu redevient accessible.

Le duel LAN constitue le parcours cible de l'étape 2 de la V2. Les interactions décrites ci-dessous définissent le comportement attendu du client ; elles ne signifient pas que les écrans correspondants sont déjà intégrés à l'application.

### Héberger une partie

1. Le joueur choisit le parcours d'hébergement d'un duel LAN.
2. Le client demande le démarrage du serveur local configuré pour être accessible depuis le réseau local.
3. Le client indique si le serveur est disponible ou si son démarrage a échoué. La disponibilité du serveur ne signifie pas encore qu'un salon existe.
4. Le client demande la création d'un salon et présente le résultat communiqué par le serveur.
5. Lorsque le salon est créé, le client présente les informations de connexion nécessaires à l'invité, telles que l'adresse réseau et le port de l'hôte ainsi que l'identifiant du salon lorsque le parcours de jonction le requiert.
6. L'hébergeur attend l'arrivée de l'autre joueur et voit l'état du salon évoluer selon les informations reçues du serveur.
7. Lorsque les conditions de démarrage sont réunies, le client présente l'état de disponibilité et le démarrage décidé par le serveur.
8. Le client ouvre la partie réseau et présente l'état reçu du serveur, les résultats des actions et le résultat de la partie.

Le client distingue au minimum un échec de démarrage du serveur d'un échec de création du salon. Il ne présente pas un salon comme prêt à accueillir un invité tant que sa création n'a pas été confirmée.

### Rejoindre une partie

1. Le joueur choisit le parcours de jonction à un duel LAN.
2. Il renseigne les informations de connexion communiquées par l'hébergeur.
3. Le client tente d'établir la connexion au serveur et présente le résultat : connexion établie ou erreur de connexion.
4. Une fois connecté, le client demande à rejoindre le salon indiqué et présente l'acceptation ou le refus communiqué par le serveur.
5. Après avoir rejoint le salon, le joueur voit l'état du salon et la disponibilité des participants selon les informations reçues du serveur.
6. Le joueur peut signaler qu'il est prêt. Le client présente ensuite les transitions et le démarrage décidés par le serveur.
7. Lorsque la partie démarre, le client ouvre la partie réseau et présente l'état reçu du serveur, les résultats des actions et le résultat de la partie.

Une connexion au serveur ne signifie pas à elle seule que le joueur a rejoint un salon. De même, la présence de deux joueurs dans un salon ne signifie pas à elle seule que la partie a démarré.

### États, erreurs et retour au menu

Le client présente distinctement les étapes du parcours qui ont une signification différente : démarrage du serveur, disponibilité du serveur, création ou jonction du salon, attente d'un participant, disponibilité des joueurs, démarrage de la partie et fin de partie.

En cas d'erreur, le client indique l'opération qui a échoué et le résultat connu, sans exposer de détails internes du serveur. Il distingue notamment les erreurs de connexion des refus liés à une opération de salon. Il ne transforme pas un refus métier en fermeture automatique de la connexion.

Pendant une partie réseau, le client rend visible la perte de connexion et l'éventuelle tentative de reprise. Il indique si la connexion a été rétablie ou si la reprise a échoué ou expiré, selon l'état communiqué par la couche réseau. Les mécanismes détaillés de suspension, de reprise et d'expiration sont définis par les contrats réseau et leur validation approfondie relève de l'étape 3 de la roadmap.

Le retour au menu met fin à l'écran de partie. Les conséquences de ce retour sur le salon et sur le processus serveur dépendent du cycle de vie d'hébergement défini dans les décisions du projet ; cette interaction ne doit pas supposer à elle seule que le serveur est arrêté.

## Commandes de la partie

| Entrée | Comportement |
|---|---|
| Clic sur une carte | Sélectionner le personnage |
| Touches `1` à `6` | Sélectionner un personnage |
| Clic sur le terrain | Demander le placement du personnage sélectionné |
| `P` | Afficher ou masquer les portées |
| `Échap` ou fermeture de fenêtre | Quitter la partie et revenir au menu |

Le client affiche le terrain, les camps, les unités, les points de vie, les portées, les tirs, l'énergie et les résultats de partie. Les informations affichées proviennent d'une vue publique de la partie ; l'interface ne calcule pas les règles métier.

## Présentation et dimensions

La partie utilise un repère logique portrait de 480 × 730 pixels, composé du terrain et d'un panneau inférieur. La fenêtre peut être redimensionnée ; le contenu conserve ses proportions et reste centré, avec des bandes de fond si le ratio de la fenêtre diffère.

Les images de personnages sont utilisées lorsqu'elles sont disponibles. Le client prévoit un rendu de remplacement pour les ressources graphiques facultatives indisponibles. Les couleurs, polices et ressources visuelles sont définies par le thème actif.

## Responsabilités et limites

- L'interface transforme les entrées en demandes ; elle ne valide pas les placements.
- Le composant de partie masque au client les différences entre partie locale et partie réseau.
- Le rendu présente un état reçu ; il ne modifie pas directement le moteur.
- La simulation et le rendu ont des cadences distinctes : l'interface reste réactive pendant que la partie progresse.

Le client décrit ici est un client desktop Tkinter/Pygame. La prise en charge du tactile, d'Android ou d'un autre moteur graphique n'est pas établie par cette interface actuelle.

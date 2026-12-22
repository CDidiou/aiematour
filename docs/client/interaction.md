# Interaction avec le client

Le client desktop présente une partie, recueille les commandes du joueur et restitue les résultats du jeu. Menu, salon et partie sont des écrans Pygame d'une même fenêtre.

## Parcours utilisateur

Le menu permet de consulter les personnages, de régler thème et difficulté, de jouer en solo ou de jouer un duel en réseau local. Dans les deux cas le client se connecte à un serveur lancé séparément ; menu, salon et partie sont des écrans de la même fenêtre.

### Jouer un duel en réseau local

Un seul parcours pour les deux joueurs : aucun ne « héberge » depuis le client. Le serveur est lancé séparément (`aiematour-serveur`) sur l'un des PC ou sur une machine dédiée.

1. Le joueur choisit « Duel en réseau local » : l'accueil des salons propose **créer** ou **rejoindre**.
2. Il renseigne son pseudo, l'adresse du serveur et son port (et, pour rejoindre, le code du salon s'il le connaît).
3. Le client tente d'établir la connexion au serveur et présente le résultat. Pour créer, si aucun serveur ne répond encore, une fenêtre explique qu'il faut le lancer (`aiematour-serveur`) ; le client réessaie seul, avec un bouton « Annuler ». Pour rejoindre, une adresse injoignable est une erreur à corriger (adresse, port, serveur à lancer, pare-feu).
4. **Créer** : le serveur crée le salon et en donne le code. Le client l'affiche avec l'adresse et le port du serveur, à communiquer à l'adversaire, et le joueur attend.
5. **Rejoindre** : avec un code, le client entre dans ce salon ; un code inconnu ou un salon complet est refusé avec un message clair. Sans code, le client propose les salons ouverts du serveur, mis à jour régulièrement, et le joueur en choisit un.
6. Le joueur voit l'état du salon et la disponibilité des participants selon les informations reçues du serveur, puis signale qu'il est prêt. Le client présente ensuite les transitions et le démarrage décidés par le serveur.
7. Lorsque la partie démarre, le client ouvre la partie réseau et présente l'état reçu du serveur, les résultats des actions et le résultat de la partie. À la fin, on retourne au salon.

Le solo suit le même enchaînement sans accueil des salons : `JOUER` se connecte (en attendant le serveur solo s'il n'est pas lancé), crée le salon solo et démarre la partie ; la fin de partie ramène au salon, où `Jouer` relance.

Une connexion au serveur ne signifie pas à elle seule que le joueur est dans un salon. De même, la présence de deux joueurs dans un salon ne signifie pas à elle seule que la partie a démarré.

### États, erreurs et retour au menu

Le client présente distinctement les étapes du parcours qui ont une signification différente : connexion au serveur (ou attente du serveur), création ou jonction du salon, choix dans la liste, attente d'un participant, disponibilité des joueurs, démarrage de la partie et fin de partie.

En cas d'erreur, le client indique l'opération qui a échoué et le résultat connu, sans exposer de détails internes du serveur. Il distingue notamment les erreurs de connexion des refus liés à une opération de salon. Il ne transforme pas un refus métier en fermeture automatique de la connexion.

Pendant une partie réseau, le client rend visible la perte de connexion et l'éventuelle tentative de reprise. Il indique si la connexion a été rétablie ou si la reprise a échoué ou expiré, selon l'état communiqué par la couche réseau. Les mécanismes détaillés de suspension, de reprise et d'expiration sont définis par les contrats réseau et leur validation approfondie relève de l'étape 3 de la roadmap.

Le retour au menu met fin à l'écran de partie. Les conséquences de ce retour sur le salon et sur le processus serveur sont définies dans les décisions du projet ; le serveur, indépendant du client, n'est jamais arrêté par ce retour.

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

Le client décrit ici est un client desktop Pygame. La prise en charge du tactile, d'Android ou d'un autre moteur graphique n'est pas établie par cette interface actuelle.

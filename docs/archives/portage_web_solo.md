!! Document obsolète: le jeu passe sur architecture_client_serveur.md !!

# Portage de La Bataille des Tours vers une application web

## 1. Objectif

Faire évoluer **La Bataille des Tours**, actuellement développé avec Pygame, vers une application web accessible depuis un navigateur sur ordinateur.

La première version web sera **strictement solo** : un joueur humain affronte le bot. Le menu actuel n'est pas à reproduire ; il sera remplacé par un écran de démarrage simple permettant notamment de choisir la difficulté.

L'objectif est de conserver autant que possible le moteur et les règles Python, tout en remplaçant l'interface Pygame par une interface HTML/CSS/JavaScript.

Cette première étape ne vise pas à réaliser le multijoueur. Elle doit toutefois éviter les choix techniques qui rendraient son ajout inutilement difficile.

## 2. Principes d'architecture

La séparation fondamentale sera la suivante :

- **Python côté serveur** : état officiel de la partie, règles, simulation et décisions du bot.
- **JavaScript côté navigateur** : affichage, animations, interactions clavier/souris et interface utilisateur.
- **Communication temps réel** : échanges d'actions et de mises à jour entre le navigateur et le serveur.

Le navigateur ne sera pas responsable de faire appliquer les règles. Il transmettra les actions du joueur ; le serveur vérifiera ces actions et fera évoluer la partie.

## 3. Périmètre de la première version

La première version web doit permettre de :

1. Ouvrir l'application dans un navigateur sur ordinateur.
2. Choisir un niveau de difficulté avant de commencer.
3. Démarrer une nouvelle partie contre le bot.
4. Afficher le terrain, les tours, les soldats, les tirs et les informations utiles.
5. Sélectionner un personnage avec la souris ou les touches prévues.
6. Poser un personnage dans la zone du joueur.
7. Afficher l'énergie et son évolution.
8. Faire évoluer la simulation en continu.
9. Afficher correctement la victoire ou la défaite.
10. Recommencer une partie.

Le comportement du jeu, les caractéristiques des personnages et les paramètres des niveaux ne doivent pas être rééquilibrés dans le cadre du portage. La migration doit d'abord préserver le gameplay existant.

## 4. Architecture cible

Organisation indicative des fichiers :

```text
AieMaTour/
├── src/
│   └── a i e m a t o u r/
│       ├── regles.py
│       ├── ai.py
│       ├── personnages.py
│       └── ...
│
├── web/
│   ├── app.py
│   ├── game_manager.py
│   ├── game_loop.py
│   ├── serializer.py
│   ├── templates/
│   │   └── index.html
│   └── static/
│       ├── css/
│       │   └── game.css
│       ├── js/
│       │   ├── main.js
│       │   ├── game.js
│       │   ├── renderer.js
│       │   └── controls.js
│       └── images/
│
└── tests/
```

Cette organisation est une proposition de cible. Elle pourra être ajustée à la structure réelle du dépôt pendant l'implémentation. Les modules Python existants ne doivent pas être déplacés uniquement pour correspondre à cet exemple.

### 4.1 Moteur Python

Le moteur reste en Python et ne dépend pas de Flask, de Socket.IO, du navigateur ou de Pygame.

Il conserve notamment les responsabilités suivantes :

- création et initialisation d'une partie ;
- état des tours, soldats, tirs et énergie ;
- validation des actions du joueur ;
- déplacements et comportements automatiques des soldats ;
- attaques et tirs des tours ;
- gestion des dégâts et des destructions ;
- conditions de fin de partie ;
- progression de la simulation avec un delta de temps (`dt`).

La séparation préalable de l'intelligence artificielle dans `ai.py` doit être réalisée avant le portage web. `ai.py` prendra les décisions propres au bot, tandis que le moteur appliquera les règles et exécutera les actions.

### 4.2 Backend web

Flask fournira la page web et les ressources statiques.

Un gestionnaire de parties (`game_manager.py`) sera chargé de créer et de retrouver les parties actives. Dans la première version, chaque partie sera associée à une session de navigateur ou à un identifiant de partie non devinable.

Le backend sera responsable de :

- créer une partie avec le niveau choisi ;
- associer une connexion à sa partie ;
- recevoir les actions du joueur ;
- appeler les méthodes du moteur ;
- transmettre au navigateur une représentation de l'état de la partie ;
- terminer et nettoyer une partie.

Les objets Python du moteur ne seront pas envoyés directement au navigateur. Un module de sérialisation construira des messages contenant uniquement les données nécessaires à l'interface.

### 4.3 Communication temps réel

Le jeu évolue en continu. Une communication par requêtes HTTP répétées à chaque image serait inadaptée.

La solution envisagée est **Flask-SocketIO**, qui permet des échanges bidirectionnels en temps réel entre le navigateur et le serveur.

Les échanges seront limités aux informations utiles :

- le navigateur envoie une action du joueur, par exemple la pose d'un personnage ;
- le serveur valide l'action et met à jour la partie ;
- le serveur transmet périodiquement un état actualisé ou les changements nécessaires ;
- le navigateur anime et affiche cet état.

Il ne faut pas transmettre une image du jeu à chaque image par seconde. Le rendu reste effectué localement dans le navigateur.

### 4.4 Boucle de simulation

La boucle de jeu continue d'exister, mais elle n'est plus la boucle graphique de Pygame.

Le serveur fait avancer la simulation Python en utilisant une mesure du temps écoulé. Le principe actuel basé sur `dt` est conservé.

La boucle serveur devra :

- utiliser une horloge monotone ;
- calculer le temps écoulé entre deux mises à jour ;
- éviter qu'un arrêt prolongé provoque un `dt` excessif ;
- faire avancer uniquement les parties actives ;
- pouvoir s'arrêter proprement lorsqu'une partie se termine ou est abandonnée.

Pour la première version, la fréquence de simulation sera définie et mesurée pendant les essais. Elle ne doit pas être confondue avec la fréquence d'affichage du navigateur.

Une évolution vers un pas de simulation fixe pourra être étudiée si les tests montrent qu'elle améliore la stabilité ou la reproductibilité.

### 4.5 Interface navigateur

L'interface sera réalisée avec :

- HTML pour la structure ;
- CSS pour la présentation ;
- JavaScript pour les interactions et le rendu ;
- Canvas 2D pour dessiner le terrain et les éléments mobiles.

La cible prioritaire est l'ordinateur, avec clavier et souris. L'interface sera repensée plutôt que reproduite à l'identique.

La boucle d'affichage du navigateur utilisera `requestAnimationFrame()`. Elle sera indépendante de la boucle de simulation Python.

Le navigateur pourra interpoler les positions reçues pour obtenir un déplacement visuellement fluide entre deux mises à jour du serveur. Cette interpolation ne devra pas modifier l'état officiel du jeu.

## 5. Déroulement d'une partie

1. Le joueur ouvre la page d'accueil.
2. Il choisit un niveau de difficulté.
3. Le navigateur demande au serveur de créer une partie.
4. Le serveur instancie le moteur avec les règles correspondant au niveau.
5. Le serveur renvoie l'état initial de la partie.
6. Le navigateur affiche le terrain et démarre son rendu Canvas.
7. Le joueur sélectionne un personnage et demande à le poser.
8. Le navigateur transmet l'action au serveur.
9. Le serveur valide l'action, puis la simulation continue et le bot agit selon ses décisions.
10. Le serveur transmet les états actualisés.
11. Le navigateur affiche les évolutions et les animations.
12. À la fin de la partie, le serveur communique le résultat et le navigateur propose de recommencer.

## 6. Format des échanges

Les échanges utiliseront des messages JSON.

Exemple indicatif d'une action de pose :

```json
{
  "type": "poser_personnage",
  "partie_id": "identifiant-de-partie",
  "personnage": "Golem",
  "x": 240,
  "y": 470
}
```

Exemple indicatif d'un état envoyé au navigateur :

```json
{
  "type": "etat_partie",
  "energie": 6.5,
  "victoire": false,
  "tours": [],
  "soldats": [],
  "tirs": []
}
```

Ces exemples décrivent un format cible, pas le schéma définitif. Les noms et les champs seront établis à partir des classes et attributs réellement utilisés par le moteur.

Le serveur doit toujours vérifier les actions : zone de pose, énergie disponible, personnage autorisé, état de la partie et appartenance de la partie à la session concernée.

## 7. Gestion des parties et isolation

Même en mode solo, plusieurs joueurs pourront utiliser l'application simultanément. Chacun doit disposer de sa propre partie indépendante.

Le gestionnaire de parties devra donc garantir que :

- une partie ne partage pas ses soldats, ses tours, son énergie ou ses compteurs avec une autre ;
- les actions d'une session ne peuvent pas modifier une autre partie ;
- la boucle d'une partie ne bloque pas les autres parties ;
- une partie terminée ou abandonnée libère ses ressources.

Cette capacité à gérer plusieurs parties solo simultanées est distincte du multijoueur : chaque joueur affronte toujours son propre bot.

Pour le premier déploiement, un stockage en mémoire peut suffire pour les parties actives. Il faudra accepter qu'un redémarrage du serveur interrompe ces parties. La persistance des parties et des comptes n'est pas nécessaire au premier jalon.

## 8. Sécurité et autorité du serveur

Le serveur est l'autorité sur l'état du jeu.

Le navigateur ne doit pas pouvoir imposer directement :

- les points de vie ;
- l'énergie ;
- les positions officielles ;
- les dégâts ;
- le résultat de la partie ;
- les actions du bot.

Il transmet uniquement des intentions de jeu. Le moteur Python décide si elles sont valides et applique les conséquences.

Les identifiants de partie et les connexions devront être associés côté serveur afin d'empêcher un client de manipuler la partie d'un autre joueur.

## 9. Étapes de réalisation

### Étape préalable — Assainissement du moteur

Cette étape précède le portage web.

- Extraire dans `ai.py` les décisions propres au bot, notamment le choix et l'apparition des ennemis.
- Garder dans `regles.py` les règles communes et l'exécution des actions.
- Vérifier que le jeu Pygame fonctionne toujours.
- Ajouter ou compléter les tests du moteur.
- Vérifier que le comportement et l'équilibrage n'ont pas changé.

### Étape 1 — Premier backend web

- Créer l'application Flask.
- Ajouter la page d'accueil et le choix de difficulté.
- Créer une partie Python à la demande.
- Mettre en place le gestionnaire de parties.
- Définir les messages JSON et leur sérialisation.
- Ajouter la communication Socket.IO.
- Tester la création et l'isolation de plusieurs parties sans interface graphique.

**Résultat attendu :** le serveur peut faire tourner plusieurs parties solo indépendantes et échanger leur état avec des clients de test.

### Étape 2 — Interface graphique web

- Créer la nouvelle interface HTML/CSS.
- Dessiner le terrain avec Canvas 2D.
- Afficher les tours, soldats, tirs, points de vie et énergie.
- Gérer la sélection et la pose des personnages à la souris.
- Ajouter les commandes clavier utiles.
- Animer les déplacements à partir des états reçus.

**Résultat attendu :** une partie complète est jouable dans un navigateur sur ordinateur.

### Étape 3 — Validation fonctionnelle

- Comparer les règles et les résultats avec la version Pygame.
- Tester chaque niveau de difficulté.
- Vérifier les conditions de victoire et les cas limites.
- Tester plusieurs joueurs solo simultanés.
- Tester les déconnexions, les abandons et les redémarrages.
- Mesurer la charge serveur et la fluidité du rendu.

**Résultat attendu :** une première version web solo stable.

### Étape 4 — Déploiement

- Configurer Gunicorn et le mode de fonctionnement compatible avec Flask-SocketIO.
- Configurer Nginx comme serveur frontal.
- Configurer HTTPS.
- Prévoir les journaux et la surveillance des erreurs.
- Documenter l'installation et le lancement.

Le choix du mode de déploiement Socket.IO devra être validé avant la mise en production ; un serveur WSGI classique utilisé sans configuration adaptée ne suffit pas nécessairement aux communications WebSocket.

## 10. Hors périmètre de la première version

Les éléments suivants ne sont pas prévus pour le premier jalon :

- affrontement entre deux joueurs humains ;
- comptes utilisateurs ;
- classement en ligne ;
- sauvegarde et reprise d'une partie ;
- application mobile ;
- refonte de l'équilibrage ;
- modification des caractéristiques des personnages ;
- réécriture du moteur en JavaScript.

L'architecture devra simplement laisser la possibilité d'ajouter ultérieurement des joueurs humains et des salons de jeu.

## 11. Critères d'acceptation de la première version

La première version sera considérée comme fonctionnelle lorsque :

- une partie peut être lancée depuis un navigateur ;
- le niveau de difficulté choisi est appliqué ;
- le joueur peut sélectionner et poser ses personnages ;
- le bot agit automatiquement ;
- la simulation évolue en continu ;
- l'affichage reste fluide indépendamment du rythme des messages réseau ;
- les règles et les conditions de victoire sont conservées ;
- plusieurs parties solo peuvent fonctionner simultanément sans partager leur état ;
- une partie peut être terminée et recommencée proprement.

## 12. Décisions techniques à confirmer pendant l'implémentation

Les points suivants ne sont pas figés par ce document :

- fréquence exacte de simulation côté serveur ;
- fréquence d'envoi des états au navigateur ;
- format définitif des messages Socket.IO ;
- stratégie d'interpolation des déplacements ;
- mode de déploiement précis de Flask-SocketIO ;
- éventuelle persistance des parties.

Ces décisions seront prises à partir de mesures et de tests, sans complexifier prématurément la première version.

---

## Principe directeur

**Le moteur Python fait autorité sur le jeu ; le navigateur s'occupe de l'expérience visuelle et des commandes du joueur.**

La première livraison doit être un jeu solo jouable dans un navigateur, avec plusieurs parties solo indépendantes possibles côté serveur. Le multijoueur humain viendra dans une étape ultérieure, sans imposer de réécrire le moteur.

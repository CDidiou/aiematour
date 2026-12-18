# Construction et déploiement

Le projet est un paquet Python qui distingue les dépendances communes du serveur et les dépendances facultatives du client graphique.

## Environnements d'exécution

Le paquet requiert Python 3.11 ou ultérieur, dans la plage déclarée par le projet. Les dépendances communes couvrent notamment la configuration, la validation des données et le transport WebSocket. Pygame-ce est une dépendance facultative du client.

Les points d'entrée installés sont :

| Commande | Rôle |
|---|---|
| `aiematour` | Lance le menu du client desktop ; le jeu peut également être lancé par son aiguillage interne |
| `aiematour-serveur` | Lance le serveur WebSocket autonome |

Le client graphique nécessite les dépendances optionnelles du groupe `client`. Le serveur peut être exécuté sans installer Pygame.

## Configuration et données externes

La configuration applicative et celle du serveur sont fournies sous forme de fichiers YAML. Les préférences utilisateur sont distinctes de la configuration du paquet. Le répertoire de ressources doit être disponible à l'emplacement désigné par la configuration ; il contient notamment les thèmes TOML et leurs fichiers graphiques et sonores.

Le serveur accepte un fichier de configuration et des surcharges de ligne de commande pour l'adresse d'écoute et le port. Le port par défaut est **8765** ; l'adresse d'écoute typique pour le LAN est `0.0.0.0` (joignable depuis le réseau local) ou `127.0.0.1` (machine uniquement). Les paramètres effectifs doivent être adaptés à l'environnement d'hébergement et à son pare-feu.

## Modes d'exécution

Le projet distingue trois façons d'obtenir un serveur de parties :

| Mode | Qui démarre le processus | Usage |
|---|---|---|
| **Serveur local** | Le client desktop, en sous-processus, à la demande d'hébergement | Duel hébergé depuis le menu ; le client confirme la disponibilité avant de se connecter |
| **Serveur autonome** | L'opérateur, via `aiematour-serveur` | Machine dédiée ou session longue sur le LAN |
| **Client seul** | Aucun serveur | Solo local V1 (sans serveur) |

Le serveur local et le serveur autonome exposent la même responsabilité logique. Ni l'un ni l'autre ne rend obligatoire la découverte automatique de parties, l'accès Internet ou une infrastructure externe (relais, matchmaking, cloud).

Un serveur autonome peut être installé sur une autre machine du réseau local. L'hébergement sur Raspberry Pi, VPS ou Internet nécessite une configuration d'exploitation adaptée (pare-feu, adresse joignable, supervision) et n'est pas une procédure fournie ici.

## Adresse, port et accessibilité LAN

- **Port par défaut** : 8765 (surchargeable).
- **Adresse d'écoute** : `0.0.0.0` pour accepter des clients du réseau local ; `127.0.0.1` pour limiter à la machine.
- **Accessibilité** : les clients doivent pouvoir ouvrir une connexion TCP (puis WebSocket) vers l'IP de l'hébergeur et le port choisi. Cela suppose en pratique d'être sur le même LAN et que le pare-feu de l'hôte autorise le port. Aucun mécanisme de découverte, de NAT traversal ou de publication Internet n'est requis ni fourni pour le duel LAN initial.

## Erreurs de démarrage et arrêt du processus

**Démarrage (serveur local)** : le client lance le sous-processus, sonde l'acceptation TCP pendant un délai borné, puis se connecte. Échec (port occupé, processus mort, délai dépassé) → le client abandonne l'hébergement, arrête le sous-processus le cas échéant et informe l'utilisateur.

**Arrêt** :

- quitter le salon côté hébergeur arrête le serveur local associé ;
- la fermeture de l'application hébergeuse arrête le serveur local qu'elle a lancé ;
- un serveur autonome s'arrête sur signal d'interruption ou fin de processus ;
- la disparition du processus serveur interrompt les parties en cours ; il n'y a pas de migration d'hôte.

Les décisions de cycle de vie (fin de partie qui conserve salon et serveur, distinction « quitter la partie » / « quitter le salon ») sont formalisées dans `development/decisions.md`. L'architecture logique (responsabilités, distinctions salon / partie / connexion) est dans `network/architecture.md`.

## Distribution

PyInstaller figure parmi les dépendances de développement, mais la présence de cette dépendance ne constitue pas à elle seule une chaîne de packaging prête à distribuer. Un paquet exécutable doit inclure les données externes nécessaires, en particulier les fichiers de configuration et le répertoire `resources/`, et vérifier leur résolution depuis le répertoire de lancement. Dans un exécutable gelé, le serveur local est relancé via le même binaire avec un marqueur dédié.

Aucune procédure Android ou Buildozer n'est définie pour le client actuel. Le client décrit par le projet repose sur Tkinter pour le menu et Pygame pour la partie ; sa compatibilité mobile ne doit pas être présumée.

# Feuille de route : Déploiement du client Pygame vers Android

> **EN ATTENTE DE REFONTE — document obsolète.** Cette feuille de route décrit
> une architecture et un client Pygame qui ne correspondent plus à la cible
> actuelle. Ne pas l’utiliser comme procédure de déploiement ni corriger ses
> étapes isolément. Elle sera réécrite à l’étape Android, après la migration
> du client Pygame et la stabilisation de l’architecture réseau.

- **Statut :** En attente de refonte (contenu historique, non applicable en l’état)
- **Domaine :** Déploiement
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `evolution/deployment.md`, `architecture/client_server.md`

Ce document détaille les étapes nécessaires pour adapter et compiler le client **Pygame** (architecture client-serveur WebSocket sur LAN) vers un appareil **Android** (téléphone ou tablette), sans remettre en cause l'architecture existante.

---

## 1. Architecture cible et prérequis réseau

L'architecture actuelle reste inchangée :

* **Serveur (PC Windows sur le LAN) :** Héberge le moteur de jeu et le serveur WebSocket.
* **Clients (PC ou Android) :** Affichent l'état du jeu et envoient les commandes d'entrée au serveur.

### Points de vigilance réseau sur mobile

1. **Configuration dynamique de l'IP serveur :** Ne pas coder en dur `localhost` ou une IP fixe dans le client. Prévoir un écran de connexion permettant de saisir `ws://<IP_DU_PC>:<PORT>` (ou sauvegarder la dernière IP utilisée dans un fichier local).
2. **Pare-feu Windows :** Autoriser le port WebSocket entrant sur le profil de réseau **Privé** de Windows pour que les téléphones sur le même Wi-Fi puissent joindre le serveur.
3. **Isolation client Wi-Fi :** Vérifier que le routeur Wi-Fi (ou le point d'accès mobile) n'active pas l'*AP Isolation*, qui empêche les appareils d'un même réseau local de communiquer entre eux.
4. **Cycle de vie Android :** Lorsqu'une application Android passe en arrière-plan ou que l'écran se verrouille, le système peut couper la connexion socket. Le client doit détecter la perte de connexion et proposer une reconnexion propre au retour au premier plan.

---

## 2. Adaptation du client Pygame au mobile

Conservez les événements clavier pour le développement rapide sur PC, et ajoutez une couche tactile qui envoie les mêmes messages WebSocket au serveur :

* **Zones et boutons virtuels :** Définir des rectangles logiques (`pygame.Rect`) pour les actions du duel (déplacements, tir, compétence).
* **Support Multitouch :** Utiliser les événements `pygame.FINGERDOWN`, `pygame.FINGERUP` et `pygame.FINGERMOTION` plutôt que `MOUSEBUTTONDOWN` seul, afin de permettre au joueur de se déplacer et d'attaquer simultanément.
* **Ergonomie :** Dimensionner les zones tactiles pour le pouce ($\ge 48$ à $64\text{ px}$ logiques) et les éloigner des bords extrêmes de l'écran (gestes système Android, coins arrondis).

### B. Gestion du plein écran et des ratios (Téléphone vs Tablette)

Sur Android, le jeu s'exécute en plein écran sur des définitions très variées :

1. **Surface logique fixe :** Continuer à dessiner le jeu sur votre surface de référence (`GAME_WIDTH`, `GAME_HEIGHT` au ratio téléphone).
2. **Mise à l'échelle (Scaling) :** Redimensionner proportionnellement cette surface logique vers la résolution physique de l'écran Android et la centrer avec des bandes noires (*letterboxing* / *pillarboxing*) pour préserver l'équité du duel.
3. **Conversion des coordonnées tactiles :** Les événements `FINGER*` renvoient des coordonnées normalisées entre `0.0` et `1.0`. Convertir chaque toucher vers les coordonnées de la surface logique en tenant compte du décalage et du facteur d'échelle avant de tester les collisions avec les boutons.

---

## 3. Packaging Android avec Buildozer

Le passage d'un exécutable Windows (`.exe`) à un paquet Android (`.apk`) s'effectue avec **Buildozer** et **python-for-android**.

### Étape 1 : Préparer l'environnement de compilation

Buildozer nécessite un environnement **Linux** (nativement ou via **WSL2** sous Windows).

```bash
# Sous Ubuntu / WSL2 : installation des dépendances système
sudo apt update
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo6 cmake libffi-dev libssl-dev

# Installation de Buildozer et Cython
pip3 install --user --upgrade buildozer cython
```

### Étape 2 : Initialiser et configurer `buildozer.spec`

Dans le répertoire racine du client (contenant `main.py`) :

```bash
buildozer init
```

Éditer le fichier `buildozer.spec` généré avec les paramètres essentiels :

```ini
[app]
title = Mon Jeu Duel
package.name = monjeuduel
package.domain = org.exemple

source.dir = .
source.include_exts = py,png,jpg,wav,ogg,ttf,json

# Dépendances Python (adapter le nom de la lib websocket utilisée : websockets, websocket-client, etc.)
requirements = python3,pygame,websocket-client

# Affichage plein écran et orientation (portrait ou landscape selon votre ratio)
orientation = portrait
fullscreen = 1

# Permissions réseau indispensables pour le LAN
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE
```

> **Note technique :** Vérifiez que le point d'entrée de l'application se nomme bien `main.py` et qu'il utilise une boucle compatible avec le cycle de vie Android.

### Étape 3 : Compiler et déployer sur un téléphone

1. Activer les **Options pour les développeurs** et le **Débogage USB** sur le téléphone ou la tablette Android.
2. Connecter l'appareil en USB au PC.
3. Lancer la compilation, le déploiement et la lecture des logs :

```bash
buildozer -v android debug deploy run logcat
```

*(La première compilation télécharge automatiquement le SDK et le NDK Android ; elle peut durer plusieurs dizaines de minutes.)*

---

## 4. Plan de validation et tests

1. **Test de build minimal :** Valider d'abord la génération et le lancement de l'APK sur l'appareil cible avec un écran d'accueil simple avant d'activer toute la logique réseau.
2. **Test de connexion LAN :** Lancer le serveur WebSocket sur le PC, vérifier son IP locale (`ipconfig`), et connecter le client Android depuis le même réseau Wi-Fi.
3. **Test d'ergonomie tactile :** Vérifier la réactivité du multitouch (actions simultanées) et l'absence de conflit avec les gestes de navigation Android.
4. **Test de duel complet :** Lancer une partie entre deux appareils (ex. deux téléphones Android, ou un PC + un téléphone) et tester la résilience lors d'une mise en veille brève ou d'une perte de signal Wi-Fi.
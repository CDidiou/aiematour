# Construction et déploiement

Le projet est un paquet Python qui distingue les dépendances communes du serveur et les dépendances facultatives du client graphique.

## Environnements d'exécution

Le paquet requiert Python 3.11 ou ultérieur, dans la plage déclarée par le projet. Les dépendances communes couvrent notamment la configuration, la validation des données et le transport WebSocket. Pygame-ce est une dépendance facultative du client.

Les points d'entrée installés sont :

| Commande | Rôle |
|---|---|
| `aiematour` | Lance le client desktop (menu, salon et partie dans une seule fenêtre) ; il ne démarre aucun serveur |
| `aiematour-serveur` | Lance le serveur WebSocket autonome |
| `aiematour-serveur-solo` | Lance le serveur solo sur la boucle locale (`--reseau` : réseau local) |

Le client graphique nécessite les dépendances optionnelles du groupe `client`. Le serveur peut être exécuté sans installer Pygame.

## Configuration et données externes

La configuration applicative et celle du serveur sont fournies sous forme de fichiers YAML. Les préférences utilisateur sont distinctes de la configuration du paquet. Le répertoire de ressources doit être disponible à l'emplacement désigné par la configuration ; il contient notamment les thèmes TOML et leurs fichiers graphiques et sonores.

Le serveur accepte un fichier de configuration et des surcharges de ligne de commande pour l'adresse d'écoute et le port. Le port par défaut est **8765** ; l'adresse d'écoute typique pour le LAN est `0.0.0.0` (joignable depuis le réseau local) ou `127.0.0.1` (machine uniquement). Les paramètres effectifs doivent être adaptés à l'environnement d'hébergement et à son pare-feu.

## Modes d'exécution

Le client ne lance jamais de serveur. Le projet distingue deux façons de démarrer un serveur de parties, toujours indépendamment du client :

| Mode | Qui démarre le processus | Usage |
|---|---|---|
| **Serveur autonome** | L'opérateur ou l'un des joueurs, via `aiematour-serveur` | Duel sur le LAN : les joueurs saisissent l'adresse et le port de cette machine ; l'un crée un salon, l'autre le rejoint avec son code (menu « Duel en réseau local ») ; peut aussi tourner sur une machine dédiée |
| **Serveur solo** | Le joueur, via `aiematour-serveur-solo` | Écoute sur la boucle locale, ou sur le réseau local avec `--reseau` (client sur téléphone) ; affiche l'adresse et le port à saisir dans le client ; s'arrête après 60 minutes sans connexion. Utilisé par le bouton `JOUER` du client |


Le serveur autonome et le serveur solo exposent la même responsabilité logique. Ni l'un ni l'autre ne rend obligatoire la découverte automatique de parties, l'accès Internet ou une infrastructure externe (relais, matchmaking, cloud).

Pour lancer rapidement le serveur solo depuis une copie du dépôt : `scripts/lancer_serveur_solo.sh` sous Linux/macOS ou `scripts\lancer_serveur_solo.bat` sous Windows. Ces scripts utilisent `src/` sans installation préalable du paquet. Le point d'entrée `aiematour-serveur-solo` est également disponible après installation.

Un serveur autonome peut être installé sur une autre machine du réseau local. L'hébergement sur Raspberry Pi, VPS ou Internet nécessite une configuration d'exploitation adaptée (pare-feu, adresse joignable, supervision) et n'est pas une procédure fournie ici.

## Adresse, port et accessibilité LAN

- **Port par défaut duel/LAN** : 8765 (surchargeable ; `0` : le système choisit un port libre, annoncé au démarrage). Le serveur solo utilise 8766, ou un port libre si 8766 est occupé.
- **Adresse d'écoute** : `0.0.0.0` pour accepter des clients du réseau local ; `127.0.0.1` pour limiter à la machine.
- **Accessibilité** : les clients doivent pouvoir ouvrir une connexion TCP (puis WebSocket) vers l'IP de la machine du serveur et son port. Cela suppose en pratique d'être sur le même LAN et que le pare-feu de cette machine autorise le port. Aucun mécanisme de découverte, de NAT traversal ou de publication Internet n'est requis ni fourni pour le duel LAN initial.

## Erreurs de démarrage et arrêt du processus

**Démarrage** : le serveur est lancé par l'opérateur. Si le port est occupé ou si la configuration est invalide, la commande journalise l'erreur et se termine (code de sortie 2). Côté client, un serveur injoignable est expliqué à l'écran (adresse, port, serveur à lancer, pare-feu) sans qu'aucun processus ne soit lancé.

**Arrêt** :

- quitter le salon ou fermer l'application ne concerne que le client : le serveur continue d'écouter ;
- un serveur autonome s'arrête sur signal d'interruption ou fin de processus ;
- un serveur peut s'arrêter seul après N minutes sans aucune connexion (`features.idle_shutdown_min`, option `--inactivite-min`) ou au bout d'une durée de vie maximale (`features.max_lifetime_min`, option `--duree-max-min`). Ces limites sont désactivées par défaut ; le serveur solo applique 60 minutes d'inactivité ;
- la disparition du processus serveur interrompt les parties en cours ; il n'y a pas de migration d'hôte.

Les décisions de cycle de vie (fin de partie qui conserve salon et serveur, distinction « quitter la partie » / « quitter le salon ») sont formalisées dans `development/decisions.md`. L'architecture logique (responsabilités, distinctions salon / partie / connexion) est dans `network/architecture.md`.

## Distribution

PyInstaller figure dans le groupe packaging, mais sa seule présence ne suffit pas à fournir une chaîne de packaging prête à distribuer. Un exécutable doit embarquer les données externes nécessaires (configurations, répertoire resources/), vérifier leur résolution hors du répertoire courant et permettre le lancement du serveur local via le même binaire avec un marqueur dédié.

Android et Buildozer sont hors périmètre pour l'instant.

### Préparation de l'environnement

Installer les dépendances runtime, l'extra client et le groupe packaging (en excluant dev) :
> poetry install --extras client --with packaging --without dev

### Vérification du paquet Python

Construire l'archive et contrôler que dist/*.whl contient bien aiematour/ (et non src/aiematour/) :
> poetry build

### Compilation

Depuis la racine du projet (où se trouvent launcher.py et Aiematour.spec) :
> poetry run pyinstaller --clean --noconfirm Aiematour.spec
L'exécutable généré est produit dans dist/Aiematour.exe (sur Windows).

### Distribution du code du serveur

Un seul binaire contient le client et le serveur. `launcher.py` choisit le mode d'après un marqueur, qu'il retire avant de transmettre les autres arguments ; sans marqueur, il lance le client. Le `.spec` utilise `console=True` : les messages du serveur sont visibles.

| Fichier dans `dist` | Commande | Écoute par défaut | Usage |
|---|---|---|---|
| `serveur_duel_win.bat` | `Aiematour.exe --server` | `0.0.0.0:8765` | réseau local ; accepte les salons de duel **et** solo |
| `serveur_solo_win.bat` | `Aiematour.exe --server-solo` | `127.0.0.1:8766` | solo sur ce PC ; ajouter `--reseau` pour jouer depuis un téléphone |

La configuration du serveur n'est pas embarquée. Le serveur cherche `config/serveur.yaml` dans le dossier courant (les fichiers `.bat` se placent dans `dist`) et, à défaut, applique les valeurs par défaut avec un avertissement.

### Distribution des ressources

Adapter le chemin réel des ressources (src/aiematour/resources).
Les déclarer dans Analysis(..., datas=[('src/aiematour/resources', 'aiematour/resources')]) (en complétant datas=[] dans Aiematour.spec).
Les résoudre dans le code via sys._MEIPASS quand getattr(sys, "frozen", False), avec repli sur importlib.resources en exécution normale.

### Packaging final pour utilisateurs

Objectif court terme : Windows uniquement (pas de cross-compilation fiable avec PyInstaller ; un build par OS/architecture reste requis si le périmètre s'élargit).
Compresser dist/Aiematour.exe dans une archive .zip accompagnée d'un court README (version 2.1.0, consignes pare-feu / SmartScreen).
Garder en tête que le mode onefile actuel (sans bloc COLLECT) est pratique à diffuser, mais génère plus de faux positifs antivirus qu'un mode onedir.

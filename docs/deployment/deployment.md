# Construction et déploiement

Ce dépôt produit le serveur, un paquet Python. Le client Godot est construit et exporté depuis son propre dépôt.

## Environnements d'exécution

Le paquet requiert Python 3.11 ou ultérieur, dans la plage déclarée par le projet. Ses dépendances couvrent la configuration, la validation des données et le transport WebSocket ; aucune bibliothèque graphique n'est nécessaire.

Un seul point d'entrée est installé : `aiematour-serveur`, le serveur WebSocket autonome, pour le solo comme pour le duel. `python -m aiematour.server` est équivalent.

## Configuration

La configuration du serveur est un fichier YAML. Le serveur accepte un fichier de configuration et des surcharges de ligne de commande pour l'adresse d'écoute et le port. Le port par défaut est **8765** ; l'adresse d'écoute typique pour le LAN est `0.0.0.0` (joignable depuis le réseau local) ou `127.0.0.1` (machine uniquement). Les paramètres effectifs doivent être adaptés à l'environnement d'hébergement et à son pare-feu.

`network.discovery` (activé par défaut) fait répondre le serveur aux recherches des clients du réseau local, sur le port **UDP 8765**, quel que soit son port WebSocket. Un serveur limité à `127.0.0.1` ne répond qu'à sa propre machine. Si le port UDP est déjà pris (second serveur sur la même machine), le serveur démarre sans découverte et le signale dans le journal.

La section `logging` règle le journal : `enabled`, `level` (`DEBUG` à `CRITICAL`), `format` (`simple`, `standard`, `detailed`), `output` (`console` ou `file`) et `file`. Par défaut : console (flux d'erreur), niveau `INFO`, format `standard`. Avec `output: file`, les messages vont dans le fichier seulement ; son chemin est relatif au dossier de lancement.

## Modes d'exécution

Le client ne lance jamais de serveur. Un seul processus sert les deux modes et peut héberger plusieurs salons à la fois :

| Usage | Adresse à saisir dans le client |
|---|---|
| Solo sur le PC du serveur | `127.0.0.1` et le port du serveur (8765) |
| Solo ou duel depuis un autre appareil (téléphone, second PC) | Adresse IP locale de la machine du serveur et son port |

Il ne rend obligatoire ni la découverte du serveur, ni l'accès Internet, ni une infrastructure externe (relais, matchmaking, cloud).

Un serveur autonome peut être installé sur une autre machine du réseau local. L'hébergement sur Raspberry Pi, VPS ou Internet nécessite une configuration d'exploitation adaptée (pare-feu, adresse joignable, supervision) et n'est pas une procédure fournie ici.

## Adresse, port et accessibilité LAN

- **Port par défaut** : 8765 (surchargeable ; `0` : le système choisit un port libre, annoncé au démarrage).
- **Adresse d'écoute** : `0.0.0.0` pour accepter des clients du réseau local ; `127.0.0.1` pour limiter à la machine.
- **Accessibilité** : les clients doivent pouvoir ouvrir une connexion TCP (puis WebSocket) vers l'IP de la machine du serveur et son port. Cela suppose en pratique d'être sur le même LAN et que le pare-feu de cette machine autorise le port. La découverte évite de saisir l'adresse ; elle exige en plus que le pare-feu autorise le port UDP 8765 en entrée et que le réseau relaie la diffusion (un Wi-Fi invité ou à isolation des clients la bloque). Sous Windows, autoriser le programme sur les réseaux privés. Aucun mécanisme de NAT traversal ou de publication Internet n'est fourni.

## Erreurs de démarrage et arrêt du processus

**Démarrage** : le serveur est lancé par l'opérateur. Si le port est occupé ou si la configuration est invalide, la commande journalise l'erreur et se termine (code de sortie 2).

**Arrêt** :

- quitter le salon ou fermer l'application ne concerne que le client : le serveur continue d'écouter ;
- un serveur autonome s'arrête sur signal d'interruption ou fin de processus ;
- un serveur peut s'arrêter seul après N minutes sans aucune connexion (`features.idle_shutdown_min`, option `--inactivite-min`) ou au bout d'une durée de vie maximale (`features.max_lifetime_min`, option `--duree-max-min`). Ces limites sont désactivées par défaut ;
- la disparition du processus serveur interrompt les parties en cours ; il n'y a pas de migration d'hôte.

Les décisions de cycle de vie (fin de partie qui conserve salon et serveur, distinction « quitter la partie » / « quitter le salon ») sont formalisées dans `development/decisions.md`. L'architecture logique (responsabilités, distinctions salon / partie / connexion) est dans `network/architecture.md`.

## Distribution

PyInstaller figure dans le groupe packaging. L'exécutable ne contient que le serveur.

Android et Buildozer sont hors périmètre pour le serveur.

### Préparation de l'environnement

Installer les dépendances runtime et le groupe packaging (en excluant dev) :
> poetry install --with packaging --without dev

### Vérification du paquet Python

Construire l'archive et contrôler que dist/*.whl contient bien aiematour/ (et non src/aiematour/) :
> poetry build

### Compilation

Depuis la racine du projet (où se trouvent launcher.py et Aiematour.spec) :
> poetry run pyinstaller --clean --noconfirm Aiematour.spec

L'exécutable généré est produit dans dist/Aiematour.exe (sur Windows). `launcher.py` lance le serveur (le marqueur `--server` reste accepté) ; le `.spec` utilise `console=True` : les messages du serveur sont visibles.

La configuration du serveur n'est pas embarquée. Le serveur cherche `config/serveur.yaml` dans le dossier courant (les fichiers `.bat` se placent dans `dist`) et, à défaut, applique les valeurs par défaut avec un avertissement.

### Packaging final pour utilisateurs

Objectif court terme : Windows uniquement (pas de cross-compilation fiable avec PyInstaller ; un build par OS/architecture reste requis si le périmètre s'élargit).
Compresser dist/Aiematour.exe dans une archive .zip accompagnée d'un court README (version 2.1.0, consignes pare-feu / SmartScreen).
Garder en tête que le mode onefile actuel (sans bloc COLLECT) est pratique à diffuser, mais génère plus de faux positifs antivirus qu'un mode onedir.

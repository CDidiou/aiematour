# Construction et déploiement

Ce dépôt produit le serveur de jeu, un paquet Python. Le serveur de joueurs est dans le dépôt AieMaTour-Players. Le client Godot est construit et exporté depuis son propre dépôt.

## Environnements d'exécution

Le paquet requiert Python 3.11 ou ultérieur, dans la plage déclarée par le projet. Ses dépendances couvrent la configuration, la validation des données et le transport WebSocket ; aucune bibliothèque graphique n'est nécessaire.

Un seul point d'entrée est installé : `aiematour-serveur`, le serveur WebSocket autonome, pour le solo comme pour le duel. `python -m aiematour.server` est équivalent.

## Configuration

La configuration du serveur est un fichier YAML. Le serveur accepte un fichier de configuration et des surcharges de ligne de commande pour l'adresse d'écoute et le port. Le port par défaut est **8765** ; l'adresse d'écoute typique pour le LAN est `0.0.0.0` (joignable depuis le réseau local) ou `127.0.0.1` (machine uniquement). Les paramètres effectifs doivent être adaptés à l'environnement d'hébergement et à son pare-feu.

### Clés du serveur de joueurs

Le serveur de jeu refuse toute connexion tant qu'il n'a pas la clé publique du serveur de joueurs : copier le fichier `<kid>.pem` créé par `aiematour-joueurs generer-cle` dans `config/cles/` (réglage `security.player_keys_dir`, ou variable `AIEMATOUR_PLAYER_KEYS_DIR`), puis redémarrer. Ce dossier est ignoré par Git.

`identity.instance_id` (`maison` par défaut) doit être l'`instance_id` sous lequel l'annuaire présente ce serveur. Les horloges des deux machines doivent être à l'heure (30 secondes de tolérance).

Les anciens réglages `network.discovery` doivent être retirés du fichier de configuration : le serveur ne démarre plus avec.

### Autres réglages

`features.max_sessions` (4) limite les parties simultanées, `features.max_connections` (32) les joueurs connectés, `features.max_spectators` (8) les spectateurs de chaque duel, `features.max_messages_per_second` (20, rafales du double) les messages de chaque connexion. La section `security` porte `lan_without_code` (`true`) ; le code d'accès ne s'y écrit pas.

Le code d'accès (8 à 128 caractères) n'est pas stocké dans le YAML : un `access_code` qui y resterait empêche le démarrage. Il est lu depuis la variable d'environnement `AIEMATOUR_ACCESS_CODE`. Pour un lancement local, créer un fichier `.env` dans le dossier de lancement. Le fichier `.env` est ignoré par Git. Une variable définie directement dans l'environnement du processus est prioritaire sur celle du fichier `.env`. Si la variable est absente, aucun code d'accès n'est configuré.

La section `logging` règle le journal : `enabled`, `level` (`DEBUG` à `CRITICAL`), `format` (`simple`, `standard`, `detailed`), `output` (`console` ou `file`) et `file`. Par défaut : console (flux d'erreur), niveau `INFO`, format `standard`. Avec `output: file`, les messages vont dans le fichier seulement ; son chemin est relatif au dossier de lancement.

### Résultats des duels

Seuls les duels entre deux comptes différents sont transmis au serveur de joueurs.

1. Sur le serveur de jeu : `aiematour-serveur --generer-cle` crée `secrets/instance.pem` (à sauvegarder, à ne jamais partager) et `cles_publiques/<instance_id>.pem`.
2. Sur le serveur de joueurs : copier la clé publique dans `cles_instances/`, l'indiquer par `cle_publique` dans la fiche du serveur de `config/joueurs.yaml`, puis redémarrer.
3. Sur le serveur de jeu : décommenter la section `results` de `config/serveur.yaml` (`players_url` en `https://`, ou `http://` sur le réseau local), puis redémarrer. Sans cette section, rien n'est transmis.

Les résultats en attente sont dans `donnees/resultats/` (un fichier par partie) et partent dès que le serveur de joueurs répond. Un refus définitif range le fichier dans `donnees/resultats/refuses/` et l'écrit au journal.

### Versions

Le serveur de joueurs impose des versions minimales : mettre à jour les trois composants ensemble (voir `../development/versions.md`). Après une mise à jour du serveur de jeu, `uv sync` est nécessaire pour qu'il annonce sa nouvelle version (`uv run` le fait).

## Modes d'exécution

Le client ne lance jamais de serveur. Un seul processus sert les deux modes et peut héberger plusieurs salons à la fois :

| Usage | Adresse à saisir dans le client |
|---|---|
| Solo sur le PC du serveur | `127.0.0.1` et le port du serveur (8765) |
| Solo ou duel depuis un autre appareil (téléphone, second PC) | Adresse IP locale de la machine du serveur et son port |

Les adresses du tableau sont celles que le serveur de joueurs annonce (`serveurs[].adresses` dans sa configuration) : le joueur ne les saisit pas. Ni l'accès Internet ni une infrastructure externe (relais, matchmaking, cloud) ne sont obligatoires : le serveur de joueurs peut tourner sur le réseau local. L'accès Internet est facultatif (voir ci-dessous).

Un serveur autonome peut être installé sur une autre machine du réseau local. L'hébergement sur Raspberry Pi ou VPS nécessite une configuration d'exploitation adaptée (supervision, démarrage automatique) et n'est pas une procédure fournie ici.

## Adresse, port et accessibilité LAN

- **Port par défaut** : 8765 (surchargeable ; `0` : le système choisit un port libre, annoncé au démarrage).
- **Adresse d'écoute** : `0.0.0.0` pour accepter des clients du réseau local ; `127.0.0.1` pour limiter à la machine.
- **Accessibilité** : les clients doivent pouvoir ouvrir une connexion TCP (puis WebSocket) vers l'IP de la machine du serveur et son port. Cela suppose en pratique d'être sur le même LAN et que le pare-feu de cette machine autorise le port. Le serveur de joueurs doit être joignable de même (port 8780 par défaut). Sous Windows, autoriser le programme sur les réseaux privés. Aucun mécanisme de traversée NAT n'est fourni.

## Jouer par Internet (proxy inverse)

Le serveur ne chiffre rien lui-même. [Caddy](https://caddyserver.com/), sur la **même machine**, reçoit le `wss://` et relaie en `ws://` vers `127.0.0.1:8765`. Le réseau local continue en `ws://`, sans passer par lui.

1. **Vérifier la box** : son adresse IPv4 publique doit être propre à l'abonnement. Si l'adresse WAN qu'elle affiche diffère de celle vue par un site « quelle est mon IP », ou si l'IPv4 est partagée, la redirection de ports ne fonctionne pas : demander au fournisseur une IPv4 complète.
2. **Nom de domaine** : par exemple un sous-domaine gratuit [DuckDNS](https://www.duckdns.org/), pointé sur l'adresse publique. Si celle-ci change, installer le script de mise à jour proposé par le service.
3. **Box** : réserver une adresse locale fixe au PC, puis rediriger les ports TCP **80** et **443** vers lui. Ne jamais rediriger le port 8765.
4. **Code d'accès** : créer un fichier `.env` dans le dossier de lancement, y définir `AIEMATOUR_ACCESS_CODE` avec un code long et non devinable, puis relancer le serveur.
5. **Caddy** : copier `deploy/Caddyfile`, y mettre le nom de domaine, lancer `caddy run` dans son dossier. Autoriser Caddy dans le pare-feu de la machine. La première fois, il obtient le certificat.
6. **Serveur de joueurs** : ajouter `wss://mon-nom.duckdns.org` aux adresses de ce serveur, et le rendre lui-même joignable en HTTPS (voir son README).
7. **Client** : saisir l'adresse du serveur de joueurs et le code.

Essayer depuis un réseau extérieur (données mobiles) : depuis le Wi-Fi de la maison, beaucoup de box ne savent pas revenir sur leur propre adresse publique. Le serveur et Caddy doivent tous deux tourner ; arrêter Caddy suffit à fermer l'accès extérieur.

### Règles des invités

Dans la section `security` : `accept_guests` (`true`) accepte ou refuse les invités ; `guest_connections_per_ip` (4) limite les invités connectés en même temps depuis une même adresse. Un serveur qui refuse les invités doit aussi être déclaré avec `invites_acceptes: false` dans `joueurs.yaml`, pour ne pas leur être proposé. Avec `accept_guests: false`, seuls les joueurs ayant un compte entrent ; les comptes se créent sur le serveur de joueurs (voir son README).

Plusieurs joueurs d'une même maison venant d'Internet partagent une adresse : relever la limite au besoin.

### Qui doit donner le code

| Origine de la connexion | Code demandé |
|---|---|
| Par le proxy (en-tête `X-Forwarded-For` reçu de la machine elle-même) | Toujours |
| Adresse publique, ou en-tête `X-Forwarded-For` venu d'ailleurs | Toujours |
| Réseau local ou machine du serveur, en direct | Non, sauf `lan_without_code: false` et code configuré |

Le code est demandé aux invités seulement, à la connexion ; un ticket de compte suffit par lui-même.

Sans code configuré, aucune connexion extérieure n'est acceptée. Après 5 codes faux en une minute, l'adresse est refusée jusqu'à expiration de la minute. Sur le réseau local en `ws://`, un code saisi circule en clair. Le code protège l'accès des invités ; l'identité d'un joueur vient de son ticket.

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

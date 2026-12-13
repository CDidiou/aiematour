> **Document historique (D3, 2026-12-12).** Ancienne cible « client Pygame + serveur autoritaire sur Raspberry Pi, serveur embarqué pour le Solo ». Elle est remplacée par `architecture/client_server.md`. Décisions écartées : Solo via un serveur embarqué sur 127.0.0.1 (le Solo reste local, sans serveur) et Raspberry Pi comme hôte de la V1 (le premier duel est hébergé par le PC d'un joueur). Les noms de messages (`bonjour`, `bienvenue`…) et le plan de migration en étapes 0 à 6 (§13) ne font plus foi : voir `protocol/decisions.md` et `development/roadmap.md`. Les sections §10 et §12 ont été reprises dans `evolution/deployment.md`.

# Architecture cible : client Pygame + serveur autoritatif

> Statut : **architecture retenue**. Elle remplace `portage_web_solo.md`, devenu
> obsolète (choix d'architecture non retenu, conservé comme référence pour un futur
> jeu à tours en web).
>
> Périmètre de la **version 1** : jeu sur PC Windows, multijoueur **sur le réseau local
> de la maison**, serveur sur un Raspberry Pi. L'architecture est conçue pour qu'un
> passage ultérieur à un serveur distant (VPS) ne demande pas de refonte (§12).

## 1. Objectif et périmètre

La Bataille des Tours devient une **application Windows diffusée à des amis**, qui joue soit seule contre l'IA, soit à deux sur le réseau local.

- Le **serveur** fait autorité : il héberge le moteur, fait avancer les parties et valide chaque action.
- Le **client** (Pygame) affiche, capte les entrées et ne décide d'aucune règle.
- Une partie oppose **1 ou 2 joueurs humains**. Un joueur peut toujours jouer seul contre l'IA ; l'IA occupe alors le camp laissé libre.
- **Solo** : le client lance lui-même un serveur local, de façon invisible.
- **Multijoueur** : le client se connecte au serveur du Raspberry Pi sur le LAN.
- Le protocole ne dépend pas de Pygame : un autre client reste possible plus tard.

Hors périmètre de la v1 : accès depuis Internet, TLS, comptes et mots de passe, matchmaking public, classement, mobile, spectateurs.

## 2. Principes directeurs

1. **Le serveur fait autorité.** Le client envoie des *intentions* ; le moteur les valide.
2. **Un seul programme serveur**, utilisé partout : serveur embarqué du mode Solo, serveur du Pi, futur serveur distant. Seule change sa configuration.
3. **Le moteur est pur.** Aucune dépendance à Pygame, au réseau, au disque ou à l'horloge système. Il avance par pas fixes et reste reproductible avec une graine.
4. **Deux camps symétriques.** Le moteur ne connaît plus « joueur » et « ennemi », mais deux camps identiques. Qui les pilote (humain, IA) est extérieur au moteur.
5. **Le protocole est un contrat versionné.** Client et serveur négocient une version au handshake ; un client trop ancien est refusé avec un message clair.
6. **Le client ne voit que ce qui le concerne** (énergie, main), via une sérialisation par camp.
7. **Le serveur ne fait pas confiance au client**, même sur le LAN : forme des messages vérifiée, taille bornée, accès contrôlé par jeton. Cela garde le code correct le jour où le serveur sera exposé.
8. **Préparer sans construire.** Les points d'accroche des évolutions (TLS, comptes) sont dans le protocole et la configuration dès la v1 ; leur implémentation attend.

## 3. Modes d'utilisation

```text
                         ┌──────────────────────────────┐
 PC du joueur            │  Client Pygame               │
                         │                              │
 « Solo »  ─────────────►│  démarre un serveur embarqué │
                         │  127.0.0.1, sans réseau LAN  │
                         └──────────────────────────────┘

                         ┌──────────────────────────────┐        ┌─────────────────┐
 « Multijoueur » ───────►│  Client Pygame               │◄──────►│  Raspberry Pi   │
                         │  adresse du serveur (réglage)│  LAN   │  python -m      │
                         └──────────────────────────────┘        │  server         │
                                                                 └─────────────────┘
```

| Mode du menu | Serveur utilisé | Écoute sur | Identité |
| --- | --- | --- | --- |
| **Solo contre l'IA** | embarqué, lancé et arrêté par le client | `127.0.0.1` | pseudo local |
| **Multijoueur** | serveur du Raspberry Pi | réseau local | pseudo |

Les deux chemins sont indépendants : un joueur qui quitte une partie multijoueur peut immédiatement lancer une partie Solo, sans aucune manipulation (son serveur embarqué démarre à la demande).

Menu cible :

```text
Jouer
├── Solo contre l'IA            → serveur embarqué
└── Multijoueur                 → serveur du Raspberry Pi
    ├── Créer une partie        (contre un ami ou contre l'IA)
    ├── Rejoindre une partie    (liste des salons ouverts)
    └── Connexion : état et adresse du serveur
Réglages                        → adresse du serveur, pseudo, résolution, volume, touches
Quitter
```

## 4. Structure du dépôt

```text
AieMaTour/
├── src/
│   ├── commun/                  # partagé client + serveur
│   │   ├── protocole.py         # version, types de messages, constantes
│   │   ├── messages.py          # modèles pydantic des messages
│   │   └── donnees/             # personnages, niveaux (données pures)
│   │
│   ├── server/
│   │   ├── moteur/              # règles, camps, simulation (aucune dépendance réseau)
│   │   │   ├── regles.py
│   │   │   ├── partie.py
│   │   │   ├── camp.py
│   │   │   └── personnages.py
│   │   ├── ia.py                # contrôleur IA
│   │   ├── game_manager.py      # salons, parties, accès
│   │   ├── game_loop.py         # pas fixe 20 Hz
│   │   ├── serializer.py        # état -> message, par camp
│   │   ├── deserializer.py      # message -> action typée
│   │   ├── identite.py          # pseudo, jeton de session (comptes plus tard)
│   │   ├── reseau.py            # transport WebSocket, sessions, limites de débit
│   │   ├── config.py            # lecture de serveur.yaml
│   │   ├── embarque.py          # démarrer_local() / arreter_local() pour le client
│   │   └── __main__.py          # python -m server
│   │
│   └── client/
│       ├── menu.py              # menus, salons, choix du mode
│       ├── reglages.py          # configuration locale (adresse, pseudo, affichage)
│       ├── reseau.py            # connexion, reconnexion, files de messages
│       ├── etat_client.py       # derniers snapshots + interpolation
│       ├── affichage.py         # rendu Pygame
│       ├── controles.py         # entrées -> intentions
│       ├── resolution.py
│       └── __main__.py
│
├── config/
│   ├── serveur.yaml             # adresse d'écoute, port, limites
│   └── client.yaml              # adresse du serveur, pseudo, affichage
├── deploiement/
│   ├── aiematour-serveur.service  # unité systemd du Raspberry Pi
│   └── deployer.sh              # copie + redémarrage du serveur
├── resources/                   # images, sons (client)
├── tests/
│   ├── server/
│   ├── client/
│   └── commun/
└── docs/
```

Règles de dépendance, à faire respecter par un test d'import :

| Module | Peut importer | Ne doit jamais importer |
| --- | --- | --- |
| `commun` | bibliothèque standard, pydantic | `server`, `client`, pygame |
| `server.moteur` | `commun` | pygame, réseau, identité |
| `server` (reste) | `commun`, `server.moteur` | `client`, pygame |
| `client` | `commun`, **`server.embarque` uniquement** | le reste de `server`, `server.moteur` |

L'exception `server.embarque` est le seul pont du client vers le serveur : elle sert au mode Solo. Le client ne simule rien. Ce qui lui est utile (dimensions du terrain, catalogue des personnages) vit dans `commun` ou lui est envoyé au début de la partie.

## 5. Modèle de jeu : deux camps symétriques

### 5.1 Camps

Le moteur manipule deux camps identifiés par une énumération neutre (`Camp.A`, `Camp.B`), sans notion « joueur / ennemi ».

Chaque camp possède :

- ses tours, son énergie, sa zone de pose (moitié basse ou haute du terrain) ;
- ses paramètres d'équilibrage (`ParametresCamp`) : PV de tour, dégâts de tour, multiplicateurs de PV, d'attaque et de vitesse, énergie de départ et régénération.

Aujourd'hui `Regles` contient des champs suffixés `_joueur` / `_ennemi` (`pv_tour_joueur`, `multiplicateur_attaque_ennemi`, `pause_ennemi`, etc.). Ils sont remplacés par deux instances de `ParametresCamp`. Un niveau (profil de difficulté) devient : des paramètres **par camp**, plus des paramètres communs (terrain, matrice des forces et faiblesses).

La difficulté contre l'IA s'exprime en paramètres donnés au camp piloté par l'IA et en réglages du contrôleur IA, jamais par des règles spéciales dans le moteur.

### 5.2 Symétrie spatiale

Le terrain est exprimé dans un repère **absolu** (le camp A en bas, le camp B en haut).

- La validation d'une pose dépend du camp demandeur (zone basse pour A, haute pour B).
- Le **client du camp B affiche le terrain retourné** (rotation de 180°) pour que chaque joueur se voie en bas. Cette conversion appartient au client (`resolution.py`) : ni le   moteur ni le protocole ne la connaissent. Les coordonnées envoyées au serveur sont reconverties en repère absolu avant l'envoi.

### 5.3 Contrôleurs

Un **contrôleur** décide des actions d'un camp.

| Contrôleur | Source des actions |
| --- | --- |
| `Humain` | messages reçus d'un client connecté |
| `IA` | `ia.py`, appelée à chaque pas par la boucle |

Le moteur reçoit des actions `(camp, personnage, x, y)` et les valide. L'IA n'a aucun privilège : elle passe par la même validation (énergie, zone de pose) que l'humain.

### 5.4 Modes de partie

Une partie est décrite par une `ConfigurationPartie` :

| Mode | Camp A | Camp B | Cas d'usage |
| --- | --- | --- | --- |
| `SOLO_IA` | humain | IA | un joueur contre l'ordinateur (Solo, ou salon contre l'IA) |
| `DUEL` | humain | humain | deux joueurs sur le LAN |
| `IA_CONTRE_IA` | IA | IA | tests et simulations d'équilibrage (non exposé aux joueurs) |

Autres paramètres : niveau de difficulté (si une IA est présente), graine. Le créateur d'un salon `DUEL` attend qu'un second joueur le rejoigne ; il peut convertir son salon en `SOLO_IA` tant que la partie n'a pas démarré.

### 5.5 Cycle de vie d'une partie

```text
CREEE ──► EN_ATTENTE ──► EN_COURS ──► TERMINEE
              │              │
              └─ ANNULEE ◄───┘ (abandon, délai dépassé)
```

- `EN_ATTENTE` : un seul humain présent, partie non démarrée (mode `DUEL`).
- `EN_COURS` : la boucle fait avancer la partie.
- `TERMINEE` : victoire d'un camp, ou égalité (destruction simultanée des dernières   tours). Le résultat reste disponible quelques instants pour les clients, puis la   partie est nettoyée.
- Un joueur déconnecté pendant une partie en cours dispose d'un délai de grâce pour se reconnecter (§8.2). Passé ce délai, il perd par abandon.

## 6. Boucle de simulation : pas fixe à 20 Hz

- Durée d'un pas : `DT = 1/20 s = 0,05 s`, **constante du moteur**, et non plus un paramètre variable.
- La boucle utilise une horloge monotone et un **accumulateur** :

  ```text
  accumulateur += temps_ecoule (plafonné à MAX_RATTRAPAGE)
  tant que accumulateur >= DT :
      pour chaque partie active : appliquer les actions en attente, puis avancer(DT)
      accumulateur -= DT
  diffuser un snapshot (à chaque pas, ou un pas sur deux)
  ```

- `MAX_RATTRAPAGE` (par exemple 0,25 s) empêche la spirale de rattrapage après un blocage du serveur : on ralentit plutôt que de simuler plusieurs secondes d'un coup. Cela compte sur un Raspberry Pi, dont la charge peut varier.
- Les actions reçues entre deux pas sont mises en file par partie et appliquées **au début du pas suivant**, dans l'ordre d'arrivée.
- Un compteur de pas (`tick`) est incrémenté à chaque pas et inclus dans chaque snapshot.
  Les durées du moteur (énergie, attente d'IA, tirs) sont exprimées en pas ou en multiples de `DT`.
- **Reproductibilité** : à graine égale et suite d'actions `(tick, camp, action)` égale, la partie évolue de façon identique. Ce point est testé (§11).

Une tâche `asyncio` suffit pour cette charge ; la simulation reste dans la boucle principale, sans thread séparé, sauf si la mesure sur le Pi montre un besoin.

## 7. Réseau

### 7.1 Transport

- **WebSocket** (bibliothèque `websockets`, `asyncio`), sur TCP.
- En v1, connexion **non chiffrée** (`ws://`), acceptable sur le réseau domestique.
  Le client déduit le schéma de l'adresse saisie : `ws://…` ou `wss://…`. Le support de `wss://` est donc prévu dans le code client dès la v1, même s'il n'est pas utilisé.
- Messages **JSON** (lisibles, validés par pydantic). Un passage à MessagePack pourra se décider plus tard sans changer les modèles.
- Un client = une connexion. Le serveur associe la connexion à un pseudo, puis à un salon.

### 7.2 Messages

Chaque message porte un champ `type` et est validé par un modèle pydantic (`commun/messages.py`) avant tout traitement. Liste de travail :

Client → serveur :

| Type | Contenu | Rôle |
| --- | --- | --- |
| `bonjour` | version du protocole, version du client | handshake |
| `connexion` | pseudo, jeton de reprise (optionnel) | identification |
| `lister_salons` | | demande la liste des salons ouverts |
| `creer_salon` | mode, difficulté | crée un salon |
| `rejoindre_salon` | identifiant du salon | rejoint un salon `DUEL` |
| `quitter_salon` | | quitte avant le départ |
| `pret` | | prêt à démarrer |
| `poser` | personnage, x, y (repère absolu) | intention de poser un soldat |
| `abandonner` | | abandonne la partie en cours |
| `ping` | horodatage client | mesure de latence |

Serveur → client :

| Type | Contenu | Rôle |
| --- | --- | --- |
| `bienvenue` | version serveur, version acceptée | réponse au handshake |
| `refus` | code, message | version refusée, pseudo pris, salon plein... |
| `connecte` | profil, jeton de reprise | identification réussie |
| `salons` | liste des salons ouverts | réponse à `lister_salons` |
| `salon` | état du salon (mode, joueurs, prêts) | mise à jour de salon |
| `debut_partie` | camp attribué, terrain, catalogue, graine | départ de partie |
| `snapshot` | tick, état de la partie pour ce camp | état courant |
| `resultat_pose` | accepté ou refusé, motif | retour sur une intention |
| `fin_partie` | vainqueur ou égalité, statistiques | fin |
| `pong` | horodatage client | latence |

`resultat_pose` reprend `ResultatAction` du moteur : le client sait pourquoi une pose a
été refusée (énergie insuffisante, hors zone).

Le message `connexion` contient déjà un champ de jeton : en v1 il sert à reprendre une
partie après coupure ; avec des comptes, il portera l'authentification (§12).

### 7.3 Snapshots

- **Instantané complet**, 10 à 20 fois par seconde (à régler en essais sur le Pi). Les deltas ne seront étudiés que si la bande passante pose problème.
- La sérialisation prend un paramètre `pour_camp` : chaque joueur reçoit **son** énergie, pas celle de l'adversaire. Les positions et PV des soldats et des tours sont communs (pas de brouillard de guerre).
- Les entités ont des identifiants stables (déjà en place : `id` des tours et soldats) pour permettre l'interpolation côté client.
- Tout champ numérique envoyé est fini (le `deserializer` rejette déjà `NaN` et `inf` entrants ; le `serializer` doit offrir la même garantie en sortie).

### 7.4 Client : interpolation

Le client conserve les **deux derniers snapshots** et affiche l'état à un instant légèrement passé (par exemple un snapshot de retard), interpolé linéairement. Le rendu tourne à 60 fps indépendamment des 20 Hz du serveur. Un tir ou un événement ponctuel n'est affiché qu'une fois, grâce au numéro de pas.

## 8. Serveur

### 8.1 `game_manager`

Évolution du module actuel (déjà : plusieurs parties isolées, `owner_token`, idempotence) :

- gère des **salons** et des **parties** ;
- associe chaque camp à un contrôleur et, pour un humain, à un jeton de joueur ;
- vérifie qu'un client n'agit que sur **son** camp de **sa** partie ;
- nettoie les parties terminées, abandonnées ou inactives (délai d'inactivité) ;
- plafonne le nombre de parties simultanées.

- associer chaque camp à un contrôleur ;
- associer chaque joueur humain à son propre jeton ;
- suivre séparément la connexion et la dernière activité de chaque joueur ;
- gérer les reconnexions indépendamment ;
- déclarer forfait le camp humain dont le délai expire ;
- attribuer immédiatement la victoire au camp adverse en cas d'abandon volontaire.

### 8.2 Identité, déconnexion et reconnexion

**Identité (v1).**

- Le joueur choisit un **pseudo** (réglage du client). Le serveur refuse un pseudo déjà connecté.
- À la connexion, le serveur remet un **jeton de reprise** aléatoire. Il n'y a ni mot de passe ni stockage durable en v1.

**Reconnexion.**

- Une connexion perdue **ne détruit pas la partie** : le camp reste réservé pendant un délai de grâce (par exemple 60 s).
- À la reconnexion avec un jeton valide, le client reçoit `debut_partie`, puis le snapshot courant, et reprend la partie.
- Pendant l'absence, la partie continue (le camp ne pose rien). Une pause à deux joueurs pourra être étudiée plus tard.

### 8.3 Serveur embarqué (mode Solo)

`server.embarque` expose deux fonctions : démarrer un serveur sur `127.0.0.1` (port libre choisi par le système, ou transport en mémoire) et l'arrêter. Le client :

1. appelle `demarrer_local()` quand le joueur choisit Solo ;
2. se connecte à l'adresse obtenue, avec le même code réseau que pour le Pi ;
3. appelle `arreter_local()` au retour au menu ou à la fermeture.

Le serveur embarqué n'écoute **jamais** sur le réseau local : aucune boîte de dialogue du pare-feu Windows, aucun risque d'accès par un tiers. Il tourne dans un processus ou un thread séparé de la boucle Pygame, pour que la simulation ne ralentisse pas l'affichage.

### 8.4 Sécurité de base

- Taille maximale d'un message et limite de débit par connexion (par exemple 20 messages par seconde, déconnexion en cas d'abus répété).
- Aucune confiance dans les coordonnées ou les noms de personnage reçus : validation par le `deserializer`, puis par le moteur.
- Le serveur du Pi n'est **pas exposé à Internet** : aucune redirection de port sur la box. Il n'écoute que sur le réseau local.
- Journaux sans jeton.
- Le serveur ne charge ni ne désérialise jamais d'objets Python reçus (pas de `pickle`).

### 8.5 Configuration (`serveur.yaml`)

```yaml
ecoute:
  adresse: 0.0.0.0        # 127.0.0.1 pour le serveur embarqué
  port: 8765
limites:
  parties_max: 4
  messages_par_seconde: 20
  delai_reconnexion_s: 60
identite:
  mode: pseudo            # « comptes » plus tard
protocole:
  version_min_client: 1
```

## 9. Client Pygame

| Module | Responsabilité |
| --- | --- |
| `menu.py` | menus : Solo, Multijoueur, liste des salons, état de la connexion |
| `reglages.py` | adresse du serveur, pseudo, résolution, plein écran, volume, touches |
| `reseau.py` | connexion WebSocket dans un thread dédié, files de messages, reconnexion |
| `etat_client.py` | derniers snapshots, interpolation, temps de référence |
| `affichage.py` | rendu : terrain retourné pour le camp B, entités, panneau d'énergie, écran de fin |
| `controles.py` | entrées → intentions `poser` (le client ne décrémente jamais l'énergie lui-même) |
| `resolution.py` | conversion fenêtre ↔ repère logique, y compris l'inversion du camp B |

Points d'attention :

- La boucle Pygame ne doit **jamais bloquer** sur le réseau : le thread réseau échange avec la boucle par des files, consommées à chaque image.
- Le client affiche un état de connexion (connecté, reconnexion, serveur injoignable) et un message clair quand le Pi est éteint ou que la version est refusée.
- Une pose peut être refusée par le serveur : le client affiche le motif reçu dans `resultat_pose`. Un aperçu visuel de la pose reste possible sans prédiction d'état.
- Aucune règle n'est dupliquée dans le client. Le coût d'un personnage est affiché d'après le catalogue reçu du serveur.

## 10. Déploiement

### 10.1 Raspberry Pi (multijoueur sur le LAN)

- Raspberry Pi 4 ou 5, **en filaire**, avec SSD ou carte SD de qualité (les écritures de journaux usent les cartes). Adresse IP fixe (réservation DHCP dans la box) et nom réseau stable (par exemple `aiematour.local`).
- Python (version cible du projet) dans un environnement virtuel, le paquet installé.
- Service `systemd` dédié, avec un utilisateur sans droits particuliers :

  ```ini
  [Unit]
  Description=Serveur AieMaTour
  After=network-online.target

  [Service]
  User=aiematour
  WorkingDirectory=/opt/aiematour
  ExecStart=/opt/aiematour/venv/bin/python -m server --config /opt/aiematour/serveur.yaml
  Restart=always

  [Install]
  WantedBy=multi-user.target
  ```

- Un script `deploiement/deployer.sh` copie la nouvelle version, met à jour l'environnement et redémarre le service. Il est exécuté à chaque publication.
- Aucun port n'est ouvert sur la box : le serveur n'est joignable que depuis la maison.

### 10.2 Client Windows

- Empaquetage avec **PyInstaller** (`--onedir` d'abord, plus simple à diagnostiquer ;
  `--onefile` ensuite si souhaité). Le serveur embarqué est inclus dans le même exécutable.
- Les ressources (images, sons, `client.yaml` par défaut) sont retrouvées par un chemin résolu relativement à l'exécutable.
- **SmartScreen / antivirus** : un exécutable non signé déclenche l'avertissement « Windows a protégé votre ordinateur » et parfois des faux positifs. Pour des amis, la procédure  « Informations complémentaires » → « Exécuter quand même » suffit ; elle est décrite dans un petit guide d'installation. Aucune signature de code n'est nécessaire à ce stade.
- **Mises à jour** : le client envoie sa version au handshake. Si elle est trop ancienne, le serveur répond `refus` avec la version attendue. Les clients doivent être à jour quand le protocole change ; l'archive de la dernière version est donnée aux amis.

## 11. Stratégie de tests

Les tests existants sont conservés et déplacés avec leurs modules. Ajouts attendus :

| Domaine | Tests |
| --- | --- |
| Moteur | symétrie : à paramètres égaux, camps A et B donnent un résultat miroir ; pose refusée hors de sa zone ; victoire, défaite, égalité |
| Reproductibilité | même graine + mêmes actions `(tick, camp, action)` → même état final |
| Pas fixe | 1 seconde de temps réel équivaut à exactement 20 pas ; plafond de rattrapage |
| IA | l'IA agit via les mêmes validations que l'humain ; `IA_CONTRE_IA` termine |
| Messages | rejet des messages mal formés, hors limites, `NaN`, trop volumineux |
| Accès | un client ne peut pas agir sur le camp de l'autre ni sur une autre partie |
| Sérialisation | l'énergie de l'adversaire n'est jamais présente dans le snapshot d'un camp |
| Réseau | handshake, refus de version, pseudo déjà pris, reconnexion, abandon, débit excessif (serveur de test local) |
| Embarqué | `demarrer_local()` puis connexion puis `arreter_local()` ; deux démarrages successifs ; serveur injoignable depuis le LAN |
| Architecture | test d'import qui garantit le tableau de dépendances du §4 |
| Bout en bout | un client factice (sans Pygame) joue une partie complète contre le serveur |

## 12. Évolutions prévues (hors v1)

L'architecture est construite pour que ces évolutions ajoutent du code sans modifier le moteur ni les messages existants.

| Évolution | Ce qui est déjà prêt | Ce qu'il faudra ajouter |
| --- | --- | --- |
| **Serveur distant (VPS)** | même programme serveur ; adresse configurable côté client | installer sur le VPS, service `systemd` |
| **TLS (`wss://`)** | le client déduit le schéma de l'adresse | reverse proxy (Caddy) devant le serveur, nom de domaine |
| **Comptes** | message `connexion` et jeton de session ; module `identite.py` | mot de passe haché, stockage (SQLite), invitations, limitation des tentatives |
| **Hôte = PC d'un joueur** | le serveur est autonome et configurable | écoute sur `0.0.0.0` depuis le client, menu « Héberger » |
| **Découverte automatique sur le LAN** | liste de salons côté serveur | annonce UDP en broadcast du serveur du Pi ou d'un hôte |
| **Mise à jour automatique du client** | version au handshake | téléchargement et remplacement de l'exécutable |
| **Pause et spectateurs** | états de partie explicites | messages et règles dédiés |

Le passage au VPS ne change ni le moteur, ni le protocole, ni le client Pygame : il change l'adresse saisie dans les réglages et ajoute TLS et comptes côté serveur.

## 13. Plan de migration

Chaque étape laisse la suite de tests au vert. Le client Pygame actuel (mode local direct) reste utilisable jusqu'à l'étape 5.

Indication pour git dans l'avancement: 

- refactor: séparation client, serveur et commun
- feat: symétrisation des deux camps
- feat: simulation à pas fixe de 20 Hz
- feat: file d'actions et compteur de ticks
- test: couverture de la reproductibilité
- feat: protocole réseau JSON
- feat: serveur WebSocket

### Étape 0 : réorganisation des dossiers

- Créer `src/commun`, `src/server`, `src/client` et y déplacer les modules existants :
  - `moteur/*`, `game_manager`, `game_loop`, `serializer`, `deserializer` → `server`
  - `desktop/*`, `menu` → `client`
  - `config` : séparer la configuration serveur et la configuration client.
- Mettre à jour `pyproject.toml` (paquets, scripts `aiematour` pour le client et
  `aiematour-serveur` pour le serveur), les imports et la documentation.
- Ajouter le test d'architecture (§11).

### Étape 1 : deux camps symétriques

- Introduire `Camp`, `ParametresCamp` et la notion de contrôleur.
- Remplacer les champs `_joueur` / `_ennemi` de `Regles` et le test `camp == "joueur"` dans `Soldat`.
- Généraliser `valider_placement`, `poser` et l'énergie par camp.
- Réécrire les profils de niveaux (`docs/engine/levels.md`) en paramètres par camp.
- Déplacer la décision d'apparition de l'IA vers un contrôleur qui produit des actions pour un camp donné, soumises à la validation commune.
- Test de non-régression : une partie à graine fixe donne le même résultat avant et après.
- Mettre à jour `docs/engine/rules.md`, `docs/engine/levels.md`, `docs/engine/ai.md`.

### Étape 2 : pas fixe 20 Hz

- `DT` constant dans le moteur ; accumulateur et plafond de rattrapage dans `game_loop`.
- File d'actions par partie, appliquées au début du pas, avec compteur de `tick`.
- Compléter les tests de reproductibilité.

### Étape 3 : protocole réseau

- Écrire `commun/protocole.py` et `commun/messages.py` (version, types, modèles).
- Étendre `serializer` (`pour_camp`, `tick`) et `deserializer` (nouveaux messages).
- Documenter le protocole dans `docs/protocol/implementation.md`.

### Étape 4 : serveur

- `reseau.py` : WebSocket, handshake, pseudo et jeton, limites de débit.
- Salons, modes `SOLO_IA` et `DUEL`, reconnexion dans `game_manager`.
- `config.py` et `serveur.yaml` ; point d'entrée `python -m server`.
- `embarque.py` : démarrage et arrêt d'un serveur local.
- Client factice pour les tests de bout en bout.

### Étape 5 : client réseau

- `reseau.py` (thread, files, reconnexion) et `etat_client.py` (interpolation).
- Menus Solo, Multijoueur et liste des salons ; réglages (adresse du serveur, pseudo).
- Rendu du terrain retourné pour le camp B.
- Le mode Solo passe par le serveur embarqué ; retrait du mode local direct de
  `desktop/jeu.py`.

### Étape 6 : empaquetage et mise en service

- Spécification PyInstaller, tests sur une machine Windows « propre ».
- Installation du serveur sur le Raspberry Pi : environnement, `systemd`, IP fixe, `deployer.sh`.
- Guide d'installation pour les amis (SmartScreen, adresse du serveur, pseudo).
- Essais de charge et de latence sur le LAN (réglage de la fréquence des snapshots).

## 14. Décisions prises et points ouverts

| Sujet | Décision |
| --- | --- |
| Hébergement multijoueur v1 | **Raspberry Pi** sur le LAN |
| Mode Solo | **serveur embarqué** lancé par le client, sur `127.0.0.1` |
| Accès Internet, TLS, comptes | **hors v1** ; points d'accroche prévus (§12) |
| Identité | **pseudo** et jeton de reprise |
| Pas de simulation | **20 Hz fixe** |
| Transport | **WebSocket**, JSON |
| Fréquence des snapshots | à mesurer sur le Pi (10 à 20 par seconde) |
| Découverte du serveur | adresse saisie dans les réglages ; découverte automatique plus tard |
| Pause en partie | non en v1 |
| Spectateurs | non en v1 |

## 15. Risques

| Risque | Parade |
| --- | --- |
| La symétrie des camps casse l'équilibrage actuel | profils par camp conservés ; test de non-régression à graine fixe avant et après l'étape 1 |
| Désynchronisation d'affichage entre les deux joueurs | interpolation avec retard fixe ; aucun état simulé côté client |
| Latence perçue à la pose | aperçu visuel immédiat, confirmation par `resultat_pose` |
| Le Pi éteint, planté ou injoignable | message clair côté client ; Solo reste disponible ; `Restart=always` ; SSD plutôt que carte SD |
| Versions client et serveur désalignées | version de protocole au handshake et refus explicite |
| Serveur embarqué qui bloque l'affichage | processus ou thread séparé ; boucle réseau non bloquante |
| Pare-feu Windows qui bloque le client | le serveur embarqué n'écoute que sur `127.0.0.1` ; le client ne fait que des connexions sortantes |
| Exécutable non signé bloqué par Windows | guide d'installation pour les amis |
| Évolution vers un VPS plus coûteuse que prévu | point d'accroche déjà prévu pour TLS, comptes et adresse du serveur (§12) |

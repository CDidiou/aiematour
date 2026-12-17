# Architecture cible : client, moteur et serveurs

- **Statut :** Référence (cible validée ; les décisions du §5 sont approuvées)
- **Domaine :** Architecture
- **Dernière vérification :** 2026-12-12
- **Documents associés :** `architecture/overview.md` (organisation du code), `architecture/engine.md` (contrat du moteur), `architecture/cheat_mode.md`, `development/roadmap.md` (étapes et périmètre), `development/status.md` (sujets de protocole à trancher)
- **Principe directeur :** faire évoluer l'existant sans réécrire le moteur ni dégrader le mode solo.

Ce document est la référence unique pour la répartition des responsabilités entre client, moteur, serveur de parties et serveur de comptes. Il remplace l'ancienne cible « serveur embarqué + Raspberry Pi », conservée dans `archive/client_server_v1.md`.

## 1. Synthèse de la cible

AieMaTour doit conserver un moteur de jeu indépendant de l'interface graphique et du transport réseau. Le même moteur doit pouvoir être utilisé en solo local, dans une partie hébergée par un joueur ou sur un serveur dédié.

La cible distingue quatre responsabilités :

1. **Client de jeu** : interface, contrôles, rendu et présentation de l'état.
2. **Moteur de simulation** : règles, état d'une partie et résolution des actions.
3. **Serveur de parties** : connexions, salons, sessions, autorité de simulation et diffusion des états.
4. **Serveur de comptes** : identité, authentification, profils et statistiques persistantes.

Le serveur de comptes est indépendant et facultatif pour les parties qui n'en ont pas besoin. Le mode solo doit continuer à fonctionner sans réseau, sans serveur et sans compte.

### 1.1 Schéma logique

```text
                       +-------------------------+
                       |     Serveur de comptes  |
                       | Auth / profils / stats  |
                       +------------^------------+
                                    |
                       vérification | résultats validés
                                    |
+----------------+       +----------+-----------+       +----------------+
| Client A       |<----->| Serveur de parties   |<----->| Client B       |
| Pygame         |       | salons / sessions    |       | Pygame         |
| contrôles      |       | simulation autoritaire|      | contrôles      |
| rendu          |       | snapshots / réseau   |       | rendu          |
+----------------+       +----------------------+       +----------------+

Mode solo :
Client Pygame -> adaptateur local -> GestionnaireParties -> moteur
```

Le schéma représente les responsabilités logiques. En mode « hébergé par un joueur », le serveur de parties tourne sur la machine de l'hôte. En mode dédié, il tourne dans un processus indépendant.

## 2. Architecture cible détaillée

### 2.1 Client

Le client ne possède pas l'autorité sur une partie réseau. Il collecte les entrées, les transforme en commandes, les transmet au serveur et affiche l'état reçu.

Il conserve deux modes d'accès au jeu derrière une interface commune :

- **Partie locale** : appels directs au gestionnaire local, pour le solo contre l'IA.
- **Partie réseau** : échanges avec le serveur de parties via le protocole de communication.

Le contrat `PartieClient` (`client/partie_client.py`) évite que l'interface Pygame connaisse les détails du transport :

```python
class PartieClient(Protocol):
    def mettre_a_jour(self, ecoule: float) -> None: ...  # chaque image, sans bloquer
    def vue(self) -> VueJeu | None: ...  # lecture pure
    def poser(self, nom: str, x: float, y: float) -> None: ...
    def retirer_resultats(self) -> list[ResultatAction]: ...
    @property
    def connexion(self) -> StatutConnexion: ...
    def fermer(self) -> None: ...
```

- Le client **tire** : la boucle graphique appelle `mettre_a_jour`, puis lit la vue, la connexion et les résultats. Il n'y a pas de rappel.
- Le client **n'avance pas la simulation** : le solo le fait dans `mettre_a_jour` ; en réseau, c'est le serveur, et `mettre_a_jour` absorbe ce qui est arrivé.
- Une pose renvoie un résultat **plus tard**, jamais un verdict immédiat : accepté, refusé par le jeu (code métier), ou refusé faute de liaison (`connexion_indisponible`).
- La `VueJeu` renvoyée est déjà prête à dessiner : le tampon temporel et `interpoler()` vivent dans l'adaptateur réseau.
- Il n'y a ni pause ni relance dans le contrat : une nouvelle partie est une nouvelle création.

Les implémentations locales et réseau passent la même suite de tests de contrat (`tests/client/contrat_partie_client.py`). Le client ne doit pas appeler directement les méthodes internes du moteur lorsqu'il joue en réseau.

Le client reste responsable de l'affichage, des contrôles, de la résolution des coordonnées et des retours visuels. Il ne décide pas du résultat officiel d'une action ou d'un match réseau.

### 2.2 Moteur de simulation

Le moteur reste indépendant de Pygame, de Tkinter, du serveur de comptes et du transport réseau.

Il conserve notamment :

- `Partie` et les règles métier ;
- la validation et l'application des placements ;
- les camps `Camp.A` et `Camp.B` ;
- l'IA et ses paramètres ;
- la simulation à pas fixe de 20 Hz ;
- les états terminaux et le vainqueur ;
- la graine aléatoire et les identifiants nécessaires à la simulation.

Le moteur ne doit pas connaître les sockets, les jetons d'authentification, les salons ou les widgets graphiques.

La simulation demeure pilotée par son appelant. Le serveur de parties est responsable de l'horloge de simulation dans les parties hébergées (voir `server/simulation_loop.md`).

### 2.3 Serveur de parties

Le serveur de parties est l'autorité d'une partie réseau. Il regroupe deux domaines distincts.

**Gestion des salons** (`server/lobby_manager.md`) :

- création et fermeture des salons ;
- entrée et sortie des joueurs ;
- état du salon et transitions ;
- présence, disponibilité et préparation des participants ;
- lancement d'une partie lorsque les conditions sont réunies.

**Gestion des parties** (`server/game_manager.md`) :

- création et destruction des sessions ;
- association des joueurs aux camps ;
- réception et validation des commandes ;
- exécution des ticks ;
- production et diffusion des snapshots ;
- gestion des déconnexions, reconnexions et abandons ;
- détermination du résultat final.

Le salon et la partie ne sont pas le même objet et n'ont pas le même cycle de vie. Un salon peut exister avant la création de la partie. La partie est créée à partir d'un salon lorsque les conditions de démarrage sont remplies.

### 2.4 Modèle de joueurs et de sessions

Le modèle actuel de session, construit autour d'un propriétaire unique, doit évoluer pour le duel.

Cible conceptuelle :

```python
@dataclass
class JoueurPartie:
    joueur_id: str | None
    camp: Camp
    token_reconnexion: str
    connecte: bool = True


@dataclass
class SessionPartie:
    partie_id: str
    partie: Partie
    joueurs: dict[Camp, JoueurPartie]
    cheat_mode: bool = False
```

Ce modèle est illustratif : il devra être adapté aux conventions et aux modèles déjà présents dans le dépôt.

Chaque joueur possède une identité de session distincte, un camp et un état de connexion indépendant. Le serveur vérifie à chaque commande que le jeton de session autorise bien l'action pour le camp concerné.

Il faut distinguer :

- l'identité de compte, si le joueur est authentifié ;
- le jeton de connexion ou de session ;
- le jeton de reconnexion propre à une partie ;
- le secret serveur utilisé pour les opérations de serveur à serveur.

Ces identifiants ont des usages et des durées de vie différents. Ils ne sont pas interchangeables.

### 2.5 Réseau et protocole

Le transport cible peut être un serveur WebSocket. Le protocole applicatif JSON versionné déjà présent doit être la référence des échanges (`protocol/specification.md`, `development/decisions.md`).

Les principes à préserver sont :

- enveloppe commune `type` / `payload` ;
- validation stricte des messages avec les modèles Pydantic ;
- numéro de séquence `seq` dans le sens serveur vers client, selon la décision de protocole ;
- distinction entre connexion, session joueur, salon et partie ;
- messages d'erreur définis pour les messages invalides et les actions refusées ;
- snapshots et mécanisme de resynchronisation ;
- compatibilité de version explicitement vérifiée.

La fréquence de simulation reste de 20 Hz (`DT = 0,05 s`). La fréquence d'émission des snapshots est un paramètre distinct à mesurer et à configurer ; elle n'est pas obligatoirement identique à la fréquence de simulation. Une première version peut tester une émission de 10 à 20 snapshots par seconde.

Les commandes reçues doivent être validées puis appliquées selon une règle de séquencement déterministe, au rythme de la simulation. Les clients ne font pas avancer la simulation réseau.

### 2.6 Modes d'hébergement

La même implémentation du serveur de parties doit pouvoir fonctionner selon plusieurs modes.

| Mode | Exécution de la simulation | Compte requis |
|---|---|---|
| Solo contre IA | Dans le processus local du client | Non |
| Duel LAN hébergé | Sur la machine du joueur hôte | Non, mode invité possible |
| Serveur dédié ouvert | Sur le processus serveur | Selon la politique du serveur |
| Serveur dédié authentifié / classé | Sur le processus serveur | Oui, si le serveur l'exige |

La première cible multijoueur est le LAN, avec un duel hébergé par le PC d'un joueur. Elle ne nécessite ni VPS ni redirection de port sur la box lorsque les deux joueurs sont sur le même réseau local. Le pare-feu de la machine hôte doit néanmoins autoriser les connexions entrantes sur le port choisi.

Le serveur doit rester exécutable seul (`python -m aiematour.server`) : un serveur dédié, par exemple sur un Raspberry Pi (`evolution/deployment.md`), est alors un autre déploiement du même programme, sans changement d'architecture.

L'hébergement Internet, la traversée NAT, les relais et le déploiement public sont hors périmètre de la première version LAN.

### 2.7 Serveur de comptes

Le serveur de comptes est un service indépendant, fondé sur des requêtes HTTP/REST et une base persistante (SQLite peut convenir au démarrage).

Responsabilités :

- inscription et connexion ;
- stockage des mots de passe sous forme de hash adapté ;
- émission et validation des jetons de compte ;
- consultation des profils ;
- stockage des statistiques et de l'historique ;
- mise à jour des résultats transmis par un serveur de parties autorisé.

Le serveur de comptes n'exécute pas la simulation. Le serveur de parties ne stocke pas la source de vérité des comptes.

Pour la V1 LAN, un jeton opaque aléatoire stocké côté serveur est suffisant. Un JWT n'est pas une exigence de la cible initiale.

Les routes et leur contrat précis restent à spécifier. Le minimum envisagé est : connexion/inscription, consultation du profil, vérification de jeton et transmission des résultats.

### 2.8 Résultats et statistiques

Un client ne peut jamais déclarer lui-même une victoire officielle.

Seul le serveur qui a exécuté la simulation peut transmettre le résultat du match au serveur de comptes, avec une authentification serveur à serveur.

Le rapport doit inclure un identifiant unique de match afin de rendre l'enregistrement idempotent et d'éviter les doubles comptages lors d'une nouvelle tentative d'envoi.

Politique cible :

- solo local : résultat local, non vérifié par le service de comptes ;
- duel invité ou serveur non classé : pas de statistiques officielles, sauf politique explicite ;
- partie classée authentifiée : résultat transmis par le serveur de parties ;
- partie en mode triche : jamais intégrée aux statistiques classées.

La politique de conservation éventuelle des statistiques personnelles de parties solo reste une décision produit à prendre ; elle ne doit pas être présentée comme un résultat vérifié par un serveur.

### 2.9 Mode triche

Le mode triche est décrit dans `architecture/cheat_mode.md`. Principe : le serveur de parties est l'autorité qui décide si le mode est autorisé ; un client ne s'accorde jamais un privilège lui-même, et aucun secret partagé n'est embarqué dans le client.

### 2.10 Interface graphique et portage Android

Le jeu utilise actuellement Tkinter pour le menu et Pygame pour la partie. La cible proposée est une interface Pygame unifiée, afin de réduire le nombre de technologies graphiques et de faciliter l'adaptation des interactions tactiles.

Cette évolution implique une réécriture des écrans et composants Tkinter ; elle ne se limite pas à changer le point d'entrée.

Il faut préserver autant que possible :

- le gestionnaire de ressources ;
- les adaptateurs de ressources lorsque leur abstraction reste utile ;
- les thèmes et leurs rôles visuels ;
- la séparation entre règles métier et présentation.

Le portage Android est un objectif à valider par un prototype technique. L'utilisation de Pygame ne garantit pas à elle seule la compatibilité Android. Il faudra vérifier la chaîne de compilation, les dépendances, les ressources, les événements tactiles, le cycle de vie de l'application et les contraintes réseau de la plateforme (`evolution/android_deployment.md`).

### 2.11 Configuration

Le projet utilise déjà des fichiers YAML. La cible est de conserver ce format plutôt que d'introduire TOML uniquement pour les nouvelles fonctionnalités.

Organisation indicative :

```text
config/
    config_app.yaml
    config_user.yaml
    serveur.yaml
```

Les secrets ne doivent pas être placés dans une configuration distribuée avec le client. Ils doivent être fournis au processus serveur par un mécanisme local adapté (variables d'environnement ou fichier privé non versionné).

## 3. Rationnels des décisions

| Décision cible | Rationnel |
|---|---|
| Conserver le moteur indépendant de l'UI | Permet de réutiliser les règles en solo, en réseau et sur serveur dédié. |
| Conserver le mode solo local | Évite de rendre le jeu dépendant d'un réseau, d'un serveur ou d'un compte. |
| Introduire un adaptateur client local/réseau | Évite de dupliquer l'interface et de mélanger rendu et transport. |
| Rendre le serveur autoritaire en duel | Empêche les clients de décider seuls des actions et du résultat. |
| Séparer salons et parties | Le salon gère l'attente et les participants ; la partie gère la simulation. |
| Associer un joueur à chaque camp | Permet l'identification et l'autorisation correctes des actions en 1v1. |
| Distinguer connexion et présence en partie | Une déconnexion temporaire ne doit pas être confondue immédiatement avec un abandon. |
| Conserver le protocole JSON versionné | Les deux extrémités partagent un contrat explicite et testable. |
| Séparer fréquence de simulation et fréquence des snapshots | Permet d'ajuster le trafic sans changer les règles du moteur. |
| Commencer par le LAN | Réduit les contraintes de déploiement, de sécurité Internet et de traversée NAT. |
| Reporter le serveur de comptes | Le duel LAN invité peut être validé sans construire immédiatement l'authentification. |
| Utiliser des jetons opaques en V1 | Suffisant pour le périmètre initial et plus simple à révoquer côté serveur. |
| Réserver l'écriture des résultats au serveur de parties | Évite qu'un client falsifie les statistiques. |
| Marquer les parties triche comme non classées | Empêche de mélanger des résultats obtenus avec des règles modifiées et les résultats officiels. |
| Remplacer progressivement Tkinter par Pygame | Réduit la coexistence de deux interfaces et prépare un prototype mobile. |
| Conserver YAML | Évite d'ajouter un second format de configuration sans bénéfice fonctionnel. |

## 4. Risques et mesures de maîtrise

| Risque | Conséquence possible | Mesure |
|---|---|---|
| Mélange client / moteur | Clients capables de contourner l'autorité serveur | Passer par l'adaptateur réseau en réseau et ne simuler que côté serveur |
| Modèle de session à propriétaire unique | Duel fragile ou droits ambigus | Modèle explicite de participants par camp |
| Protocole incomplet | Désaccord client/serveur et bugs difficiles à diagnostiquer | Tests de contrat avant serveur complet |
| Reconnexion mal définie | Perte de partie ou reprise par le mauvais joueur | Jeton de reconnexion distinct et cycle de vie spécifié |
| Secret embarqué dans le client | Mode triche ou privilèges contournables | Secrets uniquement côté serveur |
| Résultats envoyés par le client | Statistiques falsifiables | Résultats émis par le serveur de simulation |
| Double enregistrement d'un match | Statistiques erronées | Identifiant unique et traitement idempotent |
| Réécriture UI trop précoce | Régression du jeu desktop | Terminer et tester le duel LAN avant le chantier UI |
| Hypothèse de compatibilité Android non vérifiée | Effort de portage sous-estimé | Prototype Android isolé avant engagement complet |
| Multiplication des formats de configuration | Maintenance et comportements divergents | Conserver YAML |

## 5. Décisions validées

Les choix suivants sont validés et constituent les décisions de référence pour la suite du développement :

- [x] Le premier multijoueur livré est bien un duel 1 contre 1 sur LAN, hébergé par le PC d'un joueur.
- [x] Le mode solo reste autonome et sans serveur.
- [x] Le serveur de parties est l'autorité de toute partie réseau.
- [x] Le salon est un objet distinct de la partie.
- [x] Chaque joueur possède son propre jeton de session/reconnexion.
- [x] Le protocole JSON V1.0 existant est la base à compléter, pas à remplacer sans décision.
- [x] Le serveur de comptes est reporté après validation du duel LAN.
- [x] Les parties triche sont non classées.
- [x] YAML reste le format de configuration.
- [x] Le remplacement de Tkinter par Pygame intervient après stabilisation du duel LAN.
- [x] Android commence par un prototype technique, sans présumer de la compatibilité complète.

## 6. Conclusion

La cible recommandée est une architecture dans laquelle le moteur reste indépendant, le client peut fonctionner en local ou à travers le réseau, et le serveur de parties devient l'autorité des duels. Les salons gèrent l'attente et les participants ; les sessions gèrent les joueurs et la simulation ; le serveur de comptes apporte ensuite l'identité et les statistiques sans intervenir dans le moteur.

La trajectoire la moins risquée consiste à consolider le modèle de session, figer le protocole, livrer le duel LAN, puis seulement unifier l'interface, ajouter les comptes et prototyper Android.

Les décisions structurantes de cette cible sont validées. Les détails de protocole et de cycle de vie encore ouverts (`development/status.md`) doivent être spécifiés et testés avant de considérer la V1 réseau comme figée.

## 7. Compléments pour le client et le serveur

Points repris de l'ancienne cible (`archive/client_server_v1.md` §7.4, §8.4 et §9) et compatibles avec la cible actuelle. Ils ne figurent dans aucun autre document de référence.

### 7.1 Client réseau : interpolation

Le client conserve les **derniers snapshots** (`client/tampon.py`) et affiche l'état à un instant légèrement passé (retard par défaut : 2 ticks, soit 50 à 100 ms), interpolé linéairement. Le rendu tourne à 60 fps indépendamment des 20 Hz du serveur. Un tir ou un événement ponctuel n'est affiché qu'une fois, grâce au numéro de pas (`tick`). Les entités ont des identifiants stables (déjà en place pour les tours et les soldats), nécessaires à l'interpolation.

### 7.2 Client réseau : ne jamais bloquer l'affichage

- La boucle Pygame ne doit **jamais bloquer** sur le réseau : un thread réseau échange avec la boucle par des files, consommées à chaque image.
- Le client affiche un état de connexion (connecté, reconnexion, serveur injoignable) et un message clair quand le serveur est injoignable ou que la version est refusée.
- Une pose peut être refusée par le serveur : le client affiche le motif reçu. Un aperçu visuel de la pose reste possible sans prédiction d'état.
- Aucune règle n'est dupliquée dans le client. Le coût d'un personnage est affiché d'après le catalogue reçu du serveur.

**Réalisation (2026-12-17).** `client/liaison.py` (`LiaisonServeur`) possède la socket et son fil ; `client/partie_reseau.py` (`PartieReseau`) implémente `PartieClient` par-dessus. Une pose non acquittée est conservée avec son `action_id` et renvoyée telle quelle après une reprise ou un trou de séquence : le serveur étant idempotent par `action_id`, elle ne peut pas être exécutée deux fois. Pendant une coupure, la dernière vue reste affichée et les nouvelles poses sont refusées (`connexion_indisponible`).

### 7.3 Sécurité de base du serveur

- Taille maximale d'un message et limite de débit par connexion (par exemple 20 messages par seconde, déconnexion en cas d'abus répété).
- Aucune confiance dans les coordonnées ou les noms de personnage reçus : validation par le `deserializer`, puis par le moteur.
- Un serveur LAN n'est pas exposé à Internet : aucune redirection de port sur la box.
- Journaux sans jeton.
- Le serveur ne charge ni ne désérialise jamais d'objets Python reçus (pas de `pickle`).
- Tout champ numérique envoyé est fini : le `deserializer` rejette déjà `NaN` et `inf` en entrée, et le `serializer` doit offrir la même garantie en sortie.
- Chaque joueur ne reçoit que ce qui le concerne (par exemple son énergie, pas celle de l'adversaire) : sérialisation par camp.

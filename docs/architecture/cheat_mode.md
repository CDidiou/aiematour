# Mode triche

- **Statut :** Référence (solo implémenté ; modalités réseau proposées, à valider)
- **Domaine :** Architecture
- **Dernière vérification :** 2026-12-17
- **Documents associés :** `architecture/client_server.md` §2.8 (statistiques), `development/decisions.md`, `server/game_manager.md`, `development/status.md` (sujet 15)

Ce document est la référence unique du mode triche. Il remplace les sections équivalentes de l'ancien `todo.md` (§2.9) et de `evolution/server_evolution.md` (§10), qui renvoient ici.

## 1. Principes

- Le mode triche est une propriété de la **session**, côté serveur. Ce n'est ni une propriété du joueur, ni de la connexion.
- Un client ne peut pas décider seul d'activer des règles spéciales ni de modifier les droits de la partie.
- **Aucun secret partagé n'est embarqué dans le client.** Une clé présente dans un `.env` livré avec le client n'est pas secrète : un utilisateur peut l'extraire. Une `CHEAT_API_KEY` distribuée à tous les clients ne doit donc pas servir de mécanisme de sécurité.
- Le serveur vérifie les droits à **chaque commande privilégiée**, pas seulement à l'activation.
- Une session en mode triche est marquée **non classée**.

## 2. Qui décide

| Contexte | Autorité |
|---|---|
| Solo | Le client local choisit le profil de règles prévu pour le solo (interrupteur de configuration). |
| Duel hébergé par un joueur | L'hôte configure le serveur local et décide si le mode triche est autorisé. |
| Serveur dédié | L'administrateur configure les droits côté serveur. |
| Client distant | Il ne peut pas s'accorder lui-même un privilège ni imposer l'activation. |

## 3. Mode solo

Tant que le serveur réseau n'existe pas (étape 3 de `development/roadmap.md`), le mode triche n'existe que pour le jeu local. Il s'active de l'une de ces deux façons :

- sans `.env` : ajouter `game: {cheat: true}` dans `config/config_user.yaml` ;
- avec `.env` (facultatif) : `AIEMATOUR_CHEAT=1`. Cette variable d'environnement est prioritaire sur le YAML.

Le client choisit alors le profil de règles `REGLES_CHEAT`, et la session est marquée en mode triche. Il n'y a plus de pause (retirée du solo V1 et du serveur le 2026-12-18, `development/decisions.md` §11.7) : le mode triche ne donne que le profil de règles `REGLES_CHEAT` et le marquage « non classée ».

L'ancienne variable `CHEAT_KEY` (clé comparée côté client) est ignorée et signalée par un avertissement.

## 4. Mode duel (proposé, à valider)

La triche n'est ni dans `hello` ni dans `connexion`, qui servent à identifier le joueur. Elle est fixée à la création du salon :

1. **Capacités annoncées.** Le serveur annonce ses capacités dans `welcome`, par exemple `capacites: {triche_autorisee: false}`. Cette valeur vient de sa configuration (`config_server.yaml` ou l'option `--cheat` au lancement). Le bouton « Héberger » passe simplement cette option au sous-processus.
2. **Demande à la création.** Le créateur demande le mode dans `creer_salon` (`options: {cheat_mode: true}`). Le serveur refuse si ce n'est pas autorisé. Le choix est figé au démarrage : pas d'activation en cours de partie.
3. **Visibilité.** Le mode est visible de tous : le salon et le snapshot portent `cheat_mode`, pour afficher un bandeau « partie non classée ».

Le serveur revérifie l'autorisation à la création du salon ; aucune commande privilégiée ne circule ensuite.

Conséquences :

- le mode est fixé à la création du salon et ne change plus ;
- il n'y a pas de pause en V2 : aucune touche ni aucun message ne la déclenche.

### Précision

- **Équité.** Le serveur refuse le mode triche dès qu'un salon compte deux humains (`decisions.md` §11.7). Il n'y a plus de pause de triche : la déconnexion reste la seule cause de suspension.

## 5. Effet sur les statistiques

À la fin de la partie, la décision est prise côté serveur, jamais sur la seule déclaration du client :

- `cheat_mode = false` : le serveur peut transmettre le résultat si toutes les autres conditions d'admissibilité sont réunies ;
- `cheat_mode = true` : le serveur n'envoie pas le résultat aux statistiques officielles.

## 6. État de l'implémentation

| Élément | État |
|---|---|
| Paramètre `cheat_mode` de `creer()` et champ de `SessionPartie` | Fait (`server/game_manager.py`) |
| `definir_pause`, `PrivilegeRefuse`, `en_pause`, `recommencer` | Supprimés (2026-12-18) |
| Interrupteur solo `game.cheat` et `AIEMATOUR_CHEAT` | Fait (`config/app_config.py`) |
| Clé `CHEAT_KEY` retirée du client | Fait (variable ignorée, avertissement) |
| Touche `Ctrl+P` du client | Retirée ; `test_ctrl_p_ne_met_pas_la_partie_en_pause` vérifie qu'elle n'a aucun effet |
| Capacités dans `welcome`, `cheat_mode` dans `creer_salon`, bandeau « non classée » | Réseau, étapes 2 et 3 |
| Politique d'équité en duel | À trancher |


## 7. Emplacement de `UserConfig`

Le fichier `config_user.yaml` modifiable par l'utilisateur est stocké
dans le répertoire retourné par `get_user_config_dir()` de
`config/app_config.py`, lequel s'appuie sur `platformdirs` :

- Windows : répertoire de configuration local de l'utilisateur ;
- Linux : répertoire de configuration de l'utilisateur ;
- macOS : répertoire Application Support de l'utilisateur.

Le chemin exact est déterminé par `platformdirs` et le nom d'application
`AieMaTour` (avec `appauthor=False`). Il ne faut donc pas présenter
`config/config_user.yaml` comme l'emplacement normal de persistance.

Comportement du chargement et de la sauvegarde :

1. `load_user_config()` cherche d'abord le fichier dans le répertoire
   `platformdirs` ; en son absence, il lit le fichier historique livré
   dans `config/`.
2. Le chargement est sans effet de bord : il ne crée ni répertoire ni
   fichier.
3. `save_user_config()` écrit dans le répertoire `platformdirs` lorsque
   aucun chemin explicite n'est fourni.
4. Si le fichier utilisateur n'existe pas encore, la première sauvegarde
   reprend les valeurs du fichier historique avant d'appliquer les
   modifications demandées.
5. La sauvegarde écrit dans un fichier temporaire puis le remplace afin
   de limiter le risque de laisser une configuration partiellement
   écrite.

Référence d'implémentation : `src/aiematour/config/app_config.py`.

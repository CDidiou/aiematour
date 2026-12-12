## Le cheat mode

### Mode solo

Il n'y a pas de client réseau ni de serveur qui tourne, donc le mode triche n'existe que pour le jeu local. Le mode est activé de l'une de ces deux façons :
- Sans .env : il faut ajouter game: {cheat: true} dans config/config_user.yaml.
- Avec .env (facultatif) : il faut mettre AIEMATOUR_CHEAT=1. Cette variable d'environnement est prioritaire sur le YAML.

Ctrl+P met alors en pause. Sans l'interrupteur, le gestionnaire refuse (PrivilegeRefuse). Vous n'avez donc pas besoin de .env.

### Mode duel

Pas dans hello ni connexion, qui servent à identifier le joueur. La triche est une propriété de la partie, pas du joueur ni de la connexion.

Le mode triche est fixé à la création du salon, avec trois éléments :
- Le serveur annonce ses capacités dans welcome, par exemple capacites: {triche_autorisee: false}. Cette valeur vient de sa config (config_server.yaml ou l'option --cheat au lancement). Le bouton « Héberger » passe simplement cette option au sous-processus. Un client distant ne peut rien s'accorder lui-même.
- Le créateur demande le mode dans creer_salon (options: {cheat_mode: true}). Le serveur refuse si ce n'est pas autorisé. Le choix est figé au démarrage, sans activation en cours de partie.
- Le mode est visible de tous : salon et snapshot portent cheat_mode, pour afficher un bandeau « partie non classée ». La session est marquée non classée.

Chaque commande privilégiée est ensuite revérifiée par le serveur : action avec action_type: "definir_pause" est refusée dans action_result (code privilege_refuse) si session.cheat_mode est faux. Cela est conforme à la convention : un seul message action, le type précis dans payload.action_type.

Donc la pause est réservée au salon concerné.
Le mode est fixé à la création du salon et ne change plus.
Ctrl+P ne marche que dans ce salon, par son propriétaire, grâce à son jeton.

Deux précisions
- Attention, en duel, une pause « triche » gèle l'adversaire, ce qui pose un problème d'équité à trancher. C'est délicieusement machiavélique !
- Distinguer deux pauses. La pause de triche (en_pause, voulue par le joueur) et la suspension automatique sur déconnexion (décidée par le serveur) ne doivent pas être le même état. Sinon on mélange leurs règles de durée et d'abus.


Les changements concrets pour la phase 2 :
- ajouter le paramètre cheat_mode à creer() et à SessionPartie ;
- le vérifier dans definir_pause (exception PrivilegeRefuse) ;
- supprimer la clé dans jeu.py et config_models.py ;
- ajouter les tests correspondants.
Corrections court terme.

## Phase 1 : filet de sécurité (petit)

Réparer le test de concurrence. Dans test_game_manager.py, ajouter seq=i à l'appel gm.snapshot(...). Faire collecter les exceptions des threads dans une liste et les asserter vides, pour que le test échoue vraiment quand un thread plante.
Empêcher la récidive. Ajouter dans pyproject filterwarnings = ["error::pytest.PytestUnhandledThreadExceptionWarning"].
Relire les 4 avertissements pytest (je n'en ai vu qu'un) et identifier le test ignoré.
Noter l'état de référence : commande de test et résultat attendu, dans docs/tests/.

Sortie : le test de concurrence exerce réellement poser et snapshot, et il n'y a aucun avertissement de thread.

## Phase 2 : défauts de code (petit à moyen)

Point d'entrée serveur. Créer server/__main__.py qui appelle cli.main, ce qui valide aussi python -m aiematour.server. Aligner le chemin par défaut sur config/config_server.yaml. Faire échouer servir() proprement : message clair et code de sortie non nul, au lieu d'une trace de NotImplementedError. Ajouter un test sur --help et sur le code de retour.
Clé de triche en dur. Retirer "Domi" de jeu.py. Le solo n'étant jamais classé, un simple interrupteur (variable d'environnement booléenne, ou la clé lue depuis la config sans valeur codée) suffit. Garantir par test qu'aucun message réseau ne transporte de drapeau de triche, puisque le serveur décidera seul. Décision à prendre : garde-t-on le principe d'une clé, ou un simple interrupteur ?
Références obsolètes. Corriger la référence à decisions_v2.0.md dans gestionnaire_connexions.py, qui doit pointer vers docs/serveur/decisions_server_v2.0.md et docs/protocole/decisions_protocole_v1.0.md. Remplacer les 6 mentions de Flask et Socket.IO par « serveur WebSocket ».

Sortie : grep ne trouve plus ces références, aiematour-serveur --help fonctionne, et les tests sont verts.

## Phase 3 : cohérence documentaire (moyen)

Numérotation. Renommer docs/serveur/etape4.md en nom neutre (par exemple specification_serveur_lan.md) et mettre à jour tous ses liens. Vérifier avec un petit script qui liste les liens .md cassés.
Liste « à spécifier » du todo (§4). La transformer en tableau : les 15 points, chacun marqué « décidé » (avec le document source) ou « ouvert ». Sont déjà décidés dans etape4.md : jetons, délais, reconnexion, handshake.
Organisation documentaire (§7). Ajouter les documents manquants (decisions_server_v2.0.md, architecture_serveur.md, etc.) et désigner un document de référence par sujet. Marquer les autres comme dérivés ou à supprimer.

Sortie : aucun lien cassé, et chaque règle a un seul document de référence.

## Phase 4 : décisions à trancher avant l'étape 1

Une note courte par décision (contexte, choix, conséquence), dans docs/ :

Modèle de threads. Je propose une boucle asyncio unique avec le tick en tâche, sans RLock.
Hébergement. « Héberger » lance aiematour-serveur en sous-processus.
Suspension. Aligner le code (10 s) et la doc (60 s) sur une seule valeur. Ajouter une limite de pauses par joueur contre l'abus par déconnexion volontaire.
Salon V1 minimal. 2 places, un seul mode.
Seuils de l'étape 5. Un budget de latence et une charge cible chiffrés.
Moment du spike Android. Avant l'étape 6, borné à quelques jours.
## Phase 5 : réviser todo.md

Résumé en étapes :

Étape 0 : phases 1 à 3 ci-dessus.
Étape 1 : modèle de session à deux joueurs et PartieClient local.
Étape 2 : protocole et tests de contrat.
Étape 3 : serveur LAN avec client de test headless.
Étape 4 : client réseau, avec options en ligne de commande ou 3 à 4 écrans Pygame minimaux.
Étape 5 : durcissement, avec seuils.
Étape 5 bis : spike Android.
Étapes 6 à 9 : inchangées.

## Le cheat mode

Où activer la fonctionnalité

Pas dans hello ni connexion, qui servent à identifier le joueur. La triche est une propriété de la partie, pas du joueur ni de la connexion. Je la fixerais à la création du salon, avec trois éléments :

- Le serveur annonce ses capacités dans welcome, par exemple capacites: {triche_autorisee: false}. Cette valeur vient de sa config (config_server.yaml ou l'option --cheat au lancement). Le bouton « Héberger » passe simplement cette option au sous-processus. Un client distant ne peut rien s'accorder lui-même.
- Le créateur demande le mode dans creer_salon (options: {cheat_mode: true}). Le serveur refuse si ce n'est pas autorisé. Le choix est figé au démarrage, sans activation en cours de partie.
- Le mode est visible de tous : salon et snapshot portent cheat_mode, pour afficher un bandeau « partie non classée ». La session est marquée non classée.

Chaque commande privilégiée est ensuite revérifiée par le serveur : action avec action_type: "definir_pause" est refusée dans action_result (code privilege_refuse) si session.cheat_mode est faux. Cela reprend la convention déjà retenue : un seul message action, le type précis dans payload.action_type.

Deux précisions
- Réserver la triche au solo en V1. En duel, une pause « triche » gèle l'adversaire, ce qui pose un problème d'équité à trancher. Le plus simple est que creer_salon refuse l'option dès qu'il y a deux humains, quitte à ouvrir plus tard une « partie amicale » déclarée à tous.
- Distinguer deux pauses. La pause de triche (en_pause, voulue par le joueur) et la suspension automatique sur déconnexion (décidée par le serveur) ne doivent pas être le même état. Sinon on mélange leurs règles de durée et d'abus.
En solo local

Il n'y a pas de serveur distant, et le joueur contrôle sa machine : une clé secrète ne protège donc rien. Je remplacerais "Domi" par un simple interrupteur de config (cheat: true ou variable d'environnement). Il serait lu uniquement à la création de la partie locale, via creer(..., cheat_mode=True). Le même garde-fou dans le gestionnaire s'applique alors en local et en réseau.

Les changements concrets pour la phase 2 :
- ajouter le paramètre cheat_mode à creer() et à SessionPartie ;
- le vérifier dans definir_pause (exception PrivilegeRefuse) ;
- supprimer la clé dans jeu.py et config_models.py ;
- ajouter les tests correspondants.
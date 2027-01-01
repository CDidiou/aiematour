# Interaction avec le client

Le client de jeu est le client Godot (PC et Android), développé dans un dépôt séparé. Ce document décrit son comportement visible ; les messages échangés sont définis par `network/protocol.md`.

## Parcours utilisateur

Au lancement, le joueur s'identifie auprès du serveur de joueurs, dont il saisit l'adresse une fois : **Connexion** (compte, ou **Créer un compte** avec un code d'invitation) ou **Mode invité**. Une session de compte conservée mène directement au menu.

Le menu propose **Jouer**, **Cartes** (les six personnages), **Réglages** (difficulté du solo), **Mon compte** (compte seulement : mot de passe et adresse e-mail), **Se déconnecter** (ou **Quitter le mode invité**) et **Quitter**. Un compte y voit son pseudo et ses statistiques de duel.

**Jouer** présente les serveurs de jeu donnés par le serveur de joueurs ; le client n'en démarre ni n'en arrête aucun. Un invité peut y saisir le code d'accès, demandé par Internet. Un refus est affiché avec son motif.

## Spectateurs

Dans la liste des salons d'un duel, un salon à deux joueurs propose **Regarder**. Le spectateur attend au salon, puis voit le terrain (camp A en bas), les noms et les deux énergies, sans cartes ni réactions. À la fin, le vainqueur est nommé ; il reste pour la revanche ou revient aux salons (**Quitter** pendant la partie, sans confirmation). Après une coupure, le client se réabonne seul. Les joueurs voient « Spectateurs : n » au salon et pendant la partie.

Une fois connecté, le joueur choisit :

- **Thème** : liste des thèmes du serveur choisi (`resources/themes.md`) ; aperçu des personnages ; Solo et Duel attendent la fin du téléchargement ;
- **Mode amusant** : les portraits des joueurs remplacent les personnages (`resources/portraits.md`) ; grisé pour un invité ou si le serveur de jeu ne le propose pas ; « Mon compte » mène à « Mon selfie » ;
- **Solo** : la partie démarre, à la difficulté choisie sur cet écran ;
- **Duel** : le joueur crée un salon ou en rejoint un depuis la liste, puis se déclare prêt. La partie démarre quand les deux joueurs sont prêts. Dans le salon, le thème peut encore changer tant qu'on n'est pas prêt.

« Retour », « Quitter le salon » et « Menu » après une partie ramènent sans reconnexion ; **Retour au menu** (ou le bouton retour d'Android sur l'écran du choix) quitte le serveur de jeu. Le joueur reste identifié.

Une connexion au serveur ne signifie pas à elle seule que le joueur est dans un salon, et la présence de deux joueurs dans un salon ne signifie pas à elle seule que la partie a démarré. Après une coupure en pleine partie, le client tente de reprendre la partie avec son jeton de reprise.

## La partie

Le terrain (retourné pour le camp B), les tours, les soldats et les tirs sont interpolés entre les états reçus. L'écran montre aussi l'énergie, les six cartes, les noms des deux joueurs, les forces et faiblesses de la carte choisie et les réactions. Le joueur peut abandonner, et rejouer à la fin.

| Entrée | Comportement |
|---|---|
| Toucher ou cliquer une carte | Sélectionner le personnage |
| Touches `1` à `6` | Sélectionner un personnage |
| Toucher ou cliquer le terrain | Demander le placement du personnage sélectionné |
| Bouton des portées, ou touche `P` | Afficher ou masquer les portées |

L'orientation est le portrait.

## Responsabilités et limites

- L'interface transforme les entrées en demandes ; le serveur valide les placements.
- Le client présente un état reçu ; il ne simule pas la partie et ne calcule pas les règles métier.
- Rejoindre un salon se fait depuis la liste seulement, pas par son code.
- Le client n'enregistre pas les statistiques du solo.

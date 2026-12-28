# Interaction avec le client

Le client de jeu est le client Godot (PC et Android), développé dans un dépôt séparé. Ce document décrit son comportement visible ; les messages échangés sont définis par `network/protocol.md`.

## Parcours utilisateur

Le menu principal propose **Jouer**, **Cartes**, **Réglages** et **Quitter**. Les réglages portent sur le thème, appliqué aussitôt, et la difficulté du solo ; **Cartes** présente les six personnages.

**Jouer** ouvre la connexion : pseudo, adresse et port, saisis une fois et mémorisés. Le serveur est lancé séparément (`aiematour-serveur`), sur le PC du joueur ou sur une autre machine du réseau local ; le client n'en démarre ni n'en arrête aucun. À l'ouverture de cet écran, puis sur **Actualiser**, le client cherche les serveurs du réseau local et les liste ; toucher une ligne remplit l'adresse et le port. Si un seul serveur répond et qu'aucune adresse n'est saisie, elle est remplie d'office. Sans réponse, l'adresse se saisit à la main.

Pour jouer par Internet, l'adresse est de la forme `wss://nom-de-domaine` (le champ du port est alors désactivé) et le champ **Code** reçoit le code d'accès du serveur, mémorisé avec le reste. Sur le réseau local, il reste vide. Un refus (code faux, serveur complet) est affiché avec son motif.

## Spectateurs

Dans la liste des salons d'un duel, un salon à deux joueurs propose **Regarder**. Le spectateur attend au salon, puis voit le terrain (camp A en bas), les noms et les deux énergies, sans cartes ni réactions. À la fin, le vainqueur est nommé ; il reste pour la revanche ou revient aux salons (**Quitter** pendant la partie, sans confirmation). Après une coupure, le client se réabonne seul. Les joueurs voient « Spectateurs : n » au salon et pendant la partie.

Une fois connecté, le joueur choisit :

- **Solo** : la partie démarre, à la difficulté choisie sur cet écran ;
- **Duel** : le joueur crée un salon ou en rejoint un depuis la liste, puis se déclare prêt. La partie démarre quand les deux joueurs sont prêts.

« Retour », « Quitter le salon » et « Menu » après une partie ramènent sans reconnexion ; seul « Se déconnecter » (ou le bouton retour d'Android sur l'écran du choix) ferme la liaison et revient au menu principal.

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

# Mode amusant et portraits

Le Mode amusant remplace l'image des personnages par des portraits tirés des joueurs. Ce n'est pas un thème : il s'ajoute à n'importe lequel. Intention d'ensemble : `../explorations/display/theme_communautaire.md`.

## Références

Les six images de référence sont dans `portraits/references/` du serveur de joueurs : un buste de face par rôle, visage dégagé et au même endroit, costume distinct, fond transparent, 256 × 256. Elles servent de base pour fabriquer les portraits à partir des selfies.

## Tranche 1 (réalisée)

1. L'administrateur fabrique les portraits à la main, dans un dossier hors de Git : `golem.png` ou `portrait_golem.png`, etc. Un personnage absent garde l'image du thème.
2. Il les publie pour un serveur de jeu (`portraits publier`). Le serveur de joueurs les convertit en WebP de 256 px et 30 Kio au plus, sans métadonnées.
3. Le serveur de jeu doit être autorisé (`mode_amusant: true` dans sa fiche).
4. Le joueur coche « Mode amusant », sur l'écran Solo / Duel ou dans le salon. La case est grisée si le serveur de jeu ne le propose pas. Le choix est mémorisé par serveur.

Le portrait remplace l'image partout : cartes, terrain, aperçu et catalogue. Rien ne change en cours de partie, ni pour les autres joueurs.

## Visages : ce qui est fait

- Seule la composition actuelle est conservée : publier remplace tout, et les fichiers retirés sont effacés du serveur.
- Le client ne télécharge les portraits que si la case est cochée, les garde à part des thèmes et efface ceux qui ne sont plus publiés dès qu'il joint le serveur de joueurs.
- Les portraits suivent les droits des tickets. **Un serveur de jeu qui accepte les invités les montre donc à quiconque atteint le serveur de joueurs.**

## Pas encore fait

L'envoi des selfies depuis le client, l'acceptation ou le refus des portraits, l'autorisation par serveur, la suppression à la demande du joueur et le blocage. D'ici là, l'administrateur ne publie que des visages de personnes qui ont donné leur accord (celui d'un parent pour un enfant), et les retire à leur demande (`portraits retirer`). Les copies gardées sur un appareil hors ligne ne peuvent pas être effacées à distance.

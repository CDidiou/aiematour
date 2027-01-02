# Contrat client/serveur AieMaTour (protocole 2.0)

Ce dossier permet d'écrire un client (Godot, web, autre) sans lire le code Python. Les règles du protocole sont dans `docs/network/protocol.md` ; ce dossier en donne la forme exacte.

| Chemin | Contenu |
| --- | --- |
| `schemas/client/<type>.json` | schéma JSON (draft 2020-12) de chaque message client → serveur |
| `schemas/serveur/<type>.json` | schéma JSON de chaque message serveur → client |
| `constantes.json` | ce que le protocole ne transmet pas : terrain 432 × 576, rivière, camps, zones de pose, positions des tours, 20 Hz, limites réseau, réactions |
| `ressources.json` | table de correspondance : nom de personnage ou emoji du protocole → identifiant logique de l'image que le client embarque |
| `catalogue.json` | les six personnages (informatif : le catalogue d'une partie vient de `debut_partie`) |
| `examples/client/`, `examples/serveur/` | un message valide de référence par type (certains types ont plusieurs variantes) |
| `examples/invalides/` | messages client que le serveur doit rejeter |

Le contrat du serveur de joueurs (tickets et API, V7) est à part, dans `joueurs/`.

## Contrat 3 : ce qu'un client doit mettre à jour

Protocole toujours 2.0. `version_contrat` passe de 2 à 3.

| Message | Champ | Changement | À faire dans le client |
| --- | --- | --- | --- |
| `snapshot` | `tours[].portee` | nouveau : portée de cette tour | dessiner la portée de chaque tour avec cette valeur |
| `snapshot` | `tours[].centrale` | nouveau : `true` pour la tour dont la perte fait perdre | la distinguer à l'écran |
| `snapshot` | `temps_restant` | nouveau : secondes de jeu, absent sans limite | afficher un chronomètre ; il se fige quand la partie est suspendue |
| `debut_partie` | `duree_max_s` | nouveau : durée d'une partie, absent sans limite | facultatif, `temps_restant` suffit au chronomètre |
| `debut_partie` | `portee_tour` | sens réduit aux tours latérales | ne plus l'utiliser pour la tour centrale |
| `partie_finished` | `raison` | liste fermée : `tours_detruites`, `tour_centrale`, `temps_ecoule`, `abandon` | expliquer la fin de partie |

## Contrat 4 : prolongation

`version_contrat` passe de 3 à 4. Le `snapshot` gagne `prolongation`, présent et égal à `true` quand les camps étaient à égalité à la fin du temps réglementaire. `temps_restant` repart alors de 60. La tour centrale et la victoire immédiate restent valables pendant la prolongation, qui va sinon à son terme.

## Contrat 5 : ponts

`version_contrat` passe de 4 à 5. La rivière devient un obstacle.

- `constantes.json` : `terrain.ponts` liste les deux ponts ; le client les dessine. Les zones de pose excluent désormais la rivière.
- `catalogue.json` et `debut_partie` : chaque personnage a `vole` (le Dragon seul aujourd'hui).
- Les déplacements restent calculés par le serveur.

## À savoir avant de coder

- Un message par trame WebSocket texte, JSON UTF-8, 4 096 octets au plus. Port par défaut 8765, en `ws://`.
- Ordre : ticket du serveur de joueurs, puis `hello` → `welcome` → `connexion` → `connecte`, puis salon, `pret`, `debut_partie`, `snapshot` à chaque tick (20 par seconde).
- Les positions sont dans le repère absolu du terrain pour les deux joueurs. Le camp B affiche le terrain tourné de 180° ; la conversion est locale au client.
- Le client n'envoie jamais `seq`. Les champs inconnus sont refusés.

Les images ne sont jamais transmises : chaque client embarque les siennes. `version_contrat` (dans `constantes.json` et `ressources.json`) est à incrémenter quand le sens ou la valeur d'une constante ou d'un identifiant change ; un client peut la comparer à la copie qu'il embarque.

## Fichiers générés, fichiers écrits à la main

`schemas/`, `constantes.json`, `ressources.json` et `catalogue.json` sont **générés** depuis le code : ne les modifiez pas à la main. Après un changement de `common/messages.py`, du terrain ou du catalogue :

```bash
python -m aiematour.common.contrats            # régénère
python -m aiematour.common.contrats --verifier # contrôle sans écrire
```

Les `examples/` sont écrits à la main. Les tests (`tests/unit/common/test_contrats.py`) valident chaque exemple avec le code du serveur, rejettent les exemples invalides et échouent si un fichier généré diverge du code. Un client tiers peut rejouer les mêmes exemples contre ses propres décodeurs.

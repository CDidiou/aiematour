# Contrat client/serveur AieMaTour (VP1.0)

Ce dossier permet d'écrire un client (Godot, web, autre) sans lire le code Python. Les règles du protocole sont dans `docs/network/protocol.md` ; ce dossier en donne la forme exacte.

| Chemin | Contenu |
| --- | --- |
| `schemas/client/<type>.json` | schéma JSON (draft 2020-12) de chaque message client → serveur |
| `schemas/serveur/<type>.json` | schéma JSON de chaque message serveur → client |
| `schemas/decouverte/<type>.json`, `examples/decouverte/` | les deux datagrammes UDP de la recherche de serveur sur le réseau local (`recherche`, `annonce`) ; port dans `constantes.json` |
| `constantes.json` | ce que le protocole ne transmet pas : terrain 432 × 576, rivière, camps, zones de pose, positions des tours, 20 Hz, limites réseau, réactions |
| `ressources.json` | table de correspondance : nom de personnage ou emoji du protocole → identifiant logique de l'image que le client embarque |
| `catalogue.json` | les six personnages (informatif : le catalogue d'une partie vient de `debut_partie`) |
| `examples/client/`, `examples/serveur/` | un message valide de référence par type (certains types ont plusieurs variantes) |
| `examples/invalides/` | messages client que le serveur doit rejeter |

Le contrat du serveur de joueurs (tickets et API, V7) est à part, dans `joueurs/`.

## À savoir avant de coder

- Un message par trame WebSocket texte, JSON UTF-8, 4 096 octets au plus. Port par défaut 8765, en `ws://`.
- Ordre : `hello` → `welcome` → `connexion` → `connecte`, puis salon, `pret`, `debut_partie`, `snapshot` à chaque tick (20 par seconde).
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

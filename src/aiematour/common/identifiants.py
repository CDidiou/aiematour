"""Identifiants logiques des ressources graphiques.

Le serveur ne transmet jamais de nom de fichier ni de chemin d'image. Un client
fait la correspondance entre ce que dit le protocole (nom de personnage, emoji
de réaction) et l'image qu'il embarque, au moyen d'un identifiant logique.

Ces identifiants sont ceux des clés de la section ``[images]`` du thème du
client Pygame-ce ; un client Godot les reprend comme noms de ressources.
Ils sont publiés dans ``contracts/ressources.json``.
"""

from __future__ import annotations

from aiematour.common.characters import PERSONNAGES

# Emoji de réaction (valeur du protocole) -> identifiant logique de son image.
IDENTIFIANTS_REACTIONS: dict[str, str] = {"😂": "emoji_rire", "😡": "emoji_grr"}

# Image des tours (identique pour les deux camps ; la couleur vient du camp).
IDENTIFIANT_TOUR = "tour"


def identifiant_personnage(nom: str) -> str:
    """Identifiant logique de l'image d'un personnage : son nom en minuscules."""
    return nom.lower()


def identifiants_personnages() -> dict[str, str]:
    """Nom de personnage (valeur du protocole) -> identifiant logique de l'image."""
    return {p.nom: identifiant_personnage(p.nom) for p in PERSONNAGES}

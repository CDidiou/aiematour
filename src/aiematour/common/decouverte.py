"""Découverte du serveur sur le réseau local (UDP).

Le client diffuse une ``DemandeDecouverte`` sur le port ``PORT_DECOUVERTE`` ;
chaque serveur répond au seul demandeur par une ``AnnonceServeur``. L'adresse
du serveur n'est pas dans le message : c'est la source du datagramme reçu.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

# Port UDP fixe, indépendant du port WebSocket choisi pour le serveur.
PORT_DECOUVERTE = 8765
SERVICE: Final = "aiematour"
TAILLE_MAX_DATAGRAMME = 512


class _Datagramme(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    service: Literal["aiematour"]


class DemandeDecouverte(_Datagramme):
    type: Literal["recherche"]


class AnnonceServeur(_Datagramme):
    type: Literal["annonce"]
    # Aléatoire à chaque démarrage : un serveur joint par deux adresses
    # (boucle locale et réseau) n'est listé qu'une fois.
    id: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    nom: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    port: Annotated[StrictInt, Field(ge=1, le=65535)]
    version_protocole: Annotated[str, StringConstraints(min_length=1, max_length=16)]

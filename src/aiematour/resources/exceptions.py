"""Exceptions du système centralisé de gestion des ressources."""

from __future__ import annotations


class RessourceError(Exception):
    """Erreur de base pour toute opération liée aux ressources."""


class RessourceInconnueError(RessourceError):
    """La ressource demandée n'est pas déclarée dans le thème."""


class RessourceObligatoireError(RessourceError):
    """Une ressource indispensable est absente ou inutilisable."""


class RessourceChargementError(RessourceError):
    """Une ressource déclarée n'a pas pu être chargée ou convertie."""


class GestionnaireFermeError(RessourceError):
    """Une opération est demandée sur un gestionnaire déjà fermé."""

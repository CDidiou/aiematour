"""Modèles immuables et validation des thèmes graphiques."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import NoReturn, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    GetCoreSchemaHandler,
    StrictBool,
    StrictInt,
    StrictStr,
    field_serializer,
    field_validator,
    model_validator,
)
from pydantic_core import CoreSchema, core_schema


class FrozenDict(dict[str, str]):
    """Dictionnaire de chaînes non modifiable, compatible avec Pydantic."""

    def __init__(self, valeurs: Mapping[str, str] | None = None) -> None:
        dict.__init__(self, valeurs or {})

    @staticmethod
    def _refuser_modification(*args: object, **kwargs: object) -> NoReturn:
        raise TypeError("Ce dictionnaire est immuable")

    __setitem__ = _refuser_modification
    __delitem__ = _refuser_modification
    clear = _refuser_modification
    pop = _refuser_modification
    popitem = _refuser_modification
    setdefault = _refuser_modification
    update = _refuser_modification
    __ior__ = _refuser_modification

    def __deepcopy__(self, memo: dict[int, object]) -> FrozenDict:
        # Les clés et valeurs sont des chaînes immuables :
        # partager l'objet est sûr.
        return self


class ThemeModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class CouleurHex(str):
    """Couleur hexadécimale stricte exposant sa conversion RGB centralisée.

    La représentation stockée et sérialisée reste ``#RRGGBB`` afin de garder
    le format TOML lisible et stable. Les moteurs graphiques consomment
    directement la propriété ``rgb`` sans réimplémenter la conversion.
    """

    _MOTIF = re.compile(r"^#[0-9A-Fa-f]{6}$", re.ASCII)

    def __new__(cls, valeur: str) -> Self:
        if not isinstance(valeur, str) or cls._MOTIF.fullmatch(valeur) is None:
            raise ValueError(f"Couleur hexadécimale invalide : {valeur!r}")
        return str.__new__(cls, valeur)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: object, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_after_validator_function(
            cls,
            core_schema.str_schema(strict=True, pattern=r"^#[0-9A-Fa-f]{6}$"),
        )

    @property
    def rgb(self) -> tuple[int, int, int]:
        """Retourne les composantes rouge, verte et bleue (0 à 255)."""
        valeur = self[1:]
        return (
            int(valeur[0:2], 16),
            int(valeur[2:4], 16),
            int(valeur[4:6], 16),
        )


class NomTheme(ThemeModel):
    valeur: StrictStr = Field(min_length=1)
    description: StrictStr = Field(min_length=1)


class CouleursGeneral(ThemeModel):
    fond: CouleurHex
    texte: CouleurHex
    texte_secondaire: CouleurHex


class MenuTheme(ThemeModel):
    fond: CouleurHex
    surface: CouleurHex
    accent: CouleurHex
    primaire: CouleurHex
    secondaire: CouleurHex
    texte: CouleurHex
    afficher_image: StrictBool
    taille_titre: StrictInt = Field(gt=0)


class TerrainGameTheme(ThemeModel):
    terrain: CouleurHex
    riviere: CouleurHex
    camp_a: CouleurHex
    camp_b: CouleurHex
    neutre: CouleurHex


class HudGameTheme(ThemeModel):
    surface: CouleurHex
    energie: CouleurHex
    texte: CouleurHex
    taille_police: StrictInt = Field(gt=0, default=16)


class ResultatsGameTheme(ThemeModel):
    victoire: CouleurHex
    defaite: CouleurHex
    egalite: CouleurHex


class EffetsGameTheme(ThemeModel):
    portee_alpha: StrictInt = Field(ge=0, le=255)
    contour_portee_alpha: StrictInt = Field(ge=0, le=255)


class GameTheme(ThemeModel):
    selection: CouleurHex
    terrain: TerrainGameTheme
    hud: HudGameTheme
    resultats: ResultatsGameTheme
    effets: EffetsGameTheme


PERSONNAGES_OBLIGATOIRES = ("golem", "ninja", "archer", "dragon", "pirate", "mage")


class RessourcesTheme(ThemeModel):
    """Références relatives aux fichiers déclarés dans un thème."""

    polices: Mapping[StrictStr, StrictStr] = Field(default_factory=dict)
    images: Mapping[StrictStr, StrictStr] = Field(default_factory=dict)
    sons: Mapping[StrictStr, StrictStr] = Field(default_factory=dict)

    @field_validator("polices", "images", "sons")
    @classmethod
    def verifier_chemins(cls, chemins: Mapping[str, str]) -> Mapping[str, str]:
        for nom, chemin in chemins.items():
            segments = chemin.split("/") if isinstance(chemin, str) else []
            if (
                not re.fullmatch(r"[a-zA-Z0-9_-]+", nom)
                or not chemin.strip()
                or "\\" in chemin
                or ":" in chemin
                or "\x00" in chemin
                or chemin.startswith("/")
                or any(part in {"", ".", ".."} for part in segments)
            ):
                raise ValueError(f"Chemin de ressource invalide : {nom}={chemin}")
        return FrozenDict(chemins)

    @field_serializer("polices", "images", "sons")
    def serialiser_chemins(self, chemins: Mapping[str, str]) -> dict[str, str]:
        return dict(chemins)


class Theme(ThemeModel):
    nom: NomTheme
    general: CouleursGeneral
    menu: MenuTheme
    game: GameTheme
    polices: Mapping[StrictStr, StrictStr] = Field(default_factory=dict)
    images: Mapping[StrictStr, StrictStr] = Field(default_factory=dict)
    sons: Mapping[StrictStr, StrictStr] = Field(default_factory=dict)

    @field_validator("polices", "images", "sons")
    @classmethod
    def rendre_chemins_immuables(cls, chemins: Mapping[str, str]) -> Mapping[str, str]:
        return FrozenDict(chemins)

    @field_serializer("polices", "images", "sons")
    def serialiser_chemins(self, chemins: Mapping[str, str]) -> dict[str, str]:
        return dict(chemins)

    @model_validator(mode="after")
    def valider_ressources(self) -> Theme:
        # Le TOML conserve ses sections [polices], [images] et [sons],
        # tandis que leur validation est centralisée dans RessourcesTheme.
        RessourcesTheme.model_validate(
            {
                "polices": self.polices,
                "images": self.images,
                "sons": self.sons,
            }
        )
        manquants = set(PERSONNAGES_OBLIGATOIRES) - self.images.keys()
        if manquants:
            liste = ", ".join(sorted(manquants))
            raise ValueError(f"Images obligatoires de personnages manquantes : {liste}")
        return self

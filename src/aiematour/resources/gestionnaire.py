"""Façade centrale d'accès aux ressources d'un thème.

Le gestionnaire possède les adaptateurs injectés, le chargeur physique et
les caches. Les consommateurs manipulent uniquement des noms logiques et
n'ont pas à connaître les chemins des fichiers.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path

from aiematour.resources.adaptateurs.protocole import (
    AdaptateurAudio,
    AdaptateurGraphique,
    SonRessource,
)
from aiematour.resources.chargeur import ChargeurRessources
from aiematour.resources.chargeur_theme import charger_theme
from aiematour.resources.exceptions import (
    GestionnaireFermeError,
    RessourceInconnueError,
)
from aiematour.resources.theme import Theme

log = logging.getLogger(__name__)
_CATEGORIES = ("images", "polices", "sons")
_TAILLE_POLICE_PRECHARGEMENT_DEFAUT = 16


class GestionnaireRessources:
    """Charge, met en cache et distribue les ressources d'un thème.

    Args:
        dossier: Répertoire racine ``resources/`` contenant ``themes/``.
        nom_theme: Nom du fichier TOML sans extension.
        adaptateur_graphique: Adaptateur graphique propre au contexte actif.
        adaptateur_audio: Adaptateur audio indépendant du contexte graphique.

    Le gestionnaire devient propriétaire des deux adaptateurs injectés. Une
    instance d'adaptateur ne doit donc pas être partagée entre gestionnaires.

    L'accès public se fait par ``image(nom)``, ``police(nom, taille)`` et
    ``son(nom)``. ``precharger`` permet de remplir les caches à l'avance.
    """

    def __init__(
        self,
        dossier: Path,
        nom_theme: str,
        adaptateur_graphique: AdaptateurGraphique,
        adaptateur_audio: AdaptateurAudio,
    ) -> None:
        if adaptateur_graphique is None or adaptateur_audio is None:
            raise TypeError("Les adaptateurs graphique et audio doivent être injectés")

        self.dossier = Path(dossier).resolve()
        self.theme: Theme = charger_theme(self.dossier, nom_theme)
        self.adaptateur_graphique = adaptateur_graphique
        self.adaptateur_audio = adaptateur_audio
        self.chargeur = ChargeurRessources(
            self.dossier,
            self.theme,
            adaptateur_graphique,
            adaptateur_audio,
        )

        # Les objets sont propres aux adaptateurs et restent opaques ici.
        self.images: dict[str, object] = {}
        self.polices: dict[tuple[str, int], object] = {}
        self.sons: dict[str, SonRessource] = {}
        self._ferme = False

    @property
    def est_ferme(self) -> bool:
        """Indique si le gestionnaire a déjà été fermé."""
        return self._ferme

    def image(self, nom: str) -> object:
        """Retourne l'image en cache ou la charge à la première demande."""
        self._verifier_ouvert()
        if nom not in self.images:
            self.images[nom] = self.chargeur.charger_image(nom)
        return self.images[nom]

    def police(self, nom: str, taille: int) -> object:
        """Retourne la police correspondant au couple nom/taille."""
        self._verifier_ouvert()
        cle = (nom, taille)
        if cle not in self.polices:
            self.polices[cle] = self.chargeur.charger_police(nom, taille)
        return self.polices[cle]

    def son(self, nom: str) -> SonRessource:
        """Retourne le son en cache ou le charge à la première demande."""
        self._verifier_ouvert()
        if nom not in self.sons:
            self.sons[nom] = self.chargeur.charger_son(nom)
        return self.sons[nom]

    def precharger(
        self,
        categorie: str,
        noms: Iterable[str] | str,
        *,
        taille_police: int = _TAILLE_POLICE_PRECHARGEMENT_DEFAUT,
    ) -> None:
        """Charge à l'avance une liste de ressources dans le cache demandé.

        ``categorie`` accepte ``images``, ``polices`` ou ``sons``. Pour les
        polices, ``taille_police`` détermine la taille utilisée (16 par défaut).
        Les noms non déclarés dans le thème sont ignorés ; les erreurs de
        chargement des ressources déclarées conservent leur comportement
        normal (remplacement ou exception pour une image obligatoire).
        """
        self._verifier_ouvert()
        if categorie not in _CATEGORIES:
            raise ValueError(
                f"Catégorie de préchargement inconnue : {categorie!r}. "
                f"Valeurs autorisées : {', '.join(_CATEGORIES)}"
            )
        if isinstance(noms, str):
            noms = (noms,)
        elif not isinstance(noms, Iterable):
            raise TypeError("noms doit être une chaîne ou un itérable de noms")

        for nom in noms:
            try:
                if categorie == "images":
                    self.image(nom)
                elif categorie == "polices":
                    self.police(nom, taille_police)
                else:
                    self.son(nom)
            except RessourceInconnueError:
                # Une ressource facultative peut ne pas être déclarée dans
                # un thème ; elle ne doit pas faire échouer le préchargement.
                log.debug(
                    "Ressource %s ignorée pendant le préchargement : %s",
                    categorie,
                    nom,
                )

    def fermer(self) -> None:
        """Ferme les adaptateurs et vide les caches ; opération idempotente.

        Chaque opération de nettoyage est indépendante : une erreur lors de
        l'arrêt audio ne doit pas empêcher la fermeture des adaptateurs ni le
        vidage des caches. Les erreurs sont journalisées et non propagées.
        """
        if self._ferme:
            return

        # Interdire immédiatement tout nouvel accès, même si le nettoyage
        # d'un adaptateur échoue.
        self._ferme = True
        operations = (
            ("arrêt des sons", self.adaptateur_audio.arreter_tous),
            ("fermeture de l'adaptateur audio", self.adaptateur_audio.fermer),
            ("fermeture de l'adaptateur graphique", self.adaptateur_graphique.fermer),
        )
        for description, operation in operations:
            try:
                operation()
            except Exception:
                log.exception("Erreur pendant %s", description)

        self.images.clear()
        self.polices.clear()
        self.sons.clear()

    def _verifier_ouvert(self) -> None:
        if self._ferme:
            raise GestionnaireFermeError(
                "Le gestionnaire de ressources est fermé ; aucun nouvel accès n'est autorisé"
            )


__all__ = ["GestionnaireRessources"]

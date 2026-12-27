"""Règles de dépendance entre les paquets de ``aiematour``.

Les imports sont lus dans l'arbre syntaxique des sources : le test ne charge
aucun module et ne dépend pas du réseau.

``common`` porte ce que le contrat publié décrit ; ``server`` en dépend, jamais
l'inverse. Le moteur ne connaît ni le transport ni une interface.
"""

import ast
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "src" / "aiematour"

# Paquets neutres : ils ne dépendent pas du serveur.
PAQUETS_NEUTRES = ("common",)

# Le moteur n'importe, côté serveur, que lui-même et l'IA (qui décide des
# poses sans toucher au transport).
PARTIES_DU_MOTEUR = ("server.engine", "server.ai")

# Bibliothèques que le moteur (``server/engine``) ne doit jamais importer.
BIBLIOTHEQUES_INTERDITES_AU_MOTEUR = ("pygame", "tkinter", "websockets")


def _modules_importes(fichier: Path) -> set[tuple[int, str]]:
    """Modules importés par ``fichier`` (y compris dans les fonctions), avec la ligne."""
    arbre = ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier))
    trouves: set[tuple[int, str]] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            trouves.update((noeud.lineno, alias.name) for alias in noeud.names)
        elif isinstance(noeud, ast.ImportFrom):
            assert noeud.level == 0, (
                f"{fichier}:{noeud.lineno} : import relatif ; utiliser un import absolu"
            )
            if noeud.module:
                trouves.add((noeud.lineno, noeud.module))
    return trouves


def _imports_par_fichier(paquet: str) -> dict[str, set[tuple[int, str]]]:
    return {
        # as_posix : les exceptions s'écrivent avec « / », aussi sous Windows.
        # str(f.relative_to(RACINE)): _modules_importes(f)
        f.relative_to(RACINE).as_posix(): _modules_importes(f)
        for f in sorted((RACINE / paquet).rglob("*.py"))
    }


def _depend_de(module: str, paquet: str) -> bool:
    prefixe = f"aiematour.{paquet}"
    return module == prefixe or module.startswith(prefixe + ".")


def _violations(source: str, interdits: tuple[str, ...]) -> set[tuple[str, str]]:
    return {
        (fichier, module)
        for fichier, imports in _imports_par_fichier(source).items()
        for _, module in imports
        if any(_depend_de(module, interdit) for interdit in interdits)
    }


# ----------------------------------------------------------------------
# Frontières
# ----------------------------------------------------------------------


def test_les_paquets_neutres_ne_dependent_pas_du_serveur() -> None:
    violations = {
        (paquet, *v)
        for paquet in PAQUETS_NEUTRES
        for v in _violations(paquet, ("server",))
    }

    assert violations == set()


def test_le_serveur_n_a_aucune_dependance_graphique() -> None:
    fautifs = {
        (fichier, module)
        for fichier, imports in _imports_par_fichier(".").items()
        for _, module in imports
        if module.split(".")[0] in ("pygame", "tkinter")
    }

    assert fautifs == set()


def test_le_moteur_est_independant_du_transport_et_de_l_interface() -> None:
    interdits = {
        (fichier, module)
        for fichier, imports in _imports_par_fichier("server/engine").items()
        for _, module in imports
        if module.split(".")[0] in BIBLIOTHEQUES_INTERDITES_AU_MOTEUR
        or (
            _depend_de(module, "server")
            and not any(_depend_de(module, ok) for ok in PARTIES_DU_MOTEUR)
        )
    }

    assert interdits == set()


def test_le_scanneur_voit_bien_les_imports_dans_les_fonctions(tmp_path: Path) -> None:
    """Garde-fou du test lui-même : un import tardif ne doit pas lui échapper."""
    source = tmp_path / "exemple.py"
    source.write_text(
        "import os\n\n\ndef f():\n    from aiematour.server.game_manager import GestionnaireParties\n",
        encoding="utf-8",
    )

    assert (5, "aiematour.server.game_manager") in _modules_importes(source)

"""Version du serveur, lue dans les métadonnées du paquet (source : pyproject.toml)."""

from importlib.metadata import PackageNotFoundError, version


def lire_version() -> str:
    try:
        return version("aiematour")
    except PackageNotFoundError:  # sources lancées sans installation
        return "inconnue"


VERSION_SERVEUR = lire_version()

"""Permet `python -m aiematour.server` ; expose aussi `main` pour le script
`aiematour-serveur` déclaré dans `pyproject.toml`."""

from aiematour.server.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

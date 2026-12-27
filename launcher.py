import sys

from aiematour.server.__main__ import main as server_main


def main() -> None:
    # "--server" n'est plus nécessaire ; il reste accepté pour les .bat existants.
    sys.exit(server_main([a for a in sys.argv[1:] if a != "--server"]))


if __name__ == "__main__":
    main()

import argparse
import sys


def main():
    if "--aiematour-jeu" in sys.argv:
        from aiematour.client.game import main as jeu_main

        parser = argparse.ArgumentParser()
        parser.add_argument("--aiematour-jeu", action="store_true")
        parser.add_argument(
            "--difficulty",
            choices=[
                "decouverte",
                "facile",
                "normal",
                "difficile",
                "expert",
                "cheat",
            ],
            default="normal",
        )

        args = parser.parse_args()
        jeu_main(difficulte=args.difficulty)

    else:
        from aiematour.menu import main as menu_main

        menu_main()


if __name__ == "__main__":
    main()

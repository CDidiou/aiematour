import sys


def main() -> None:
    args = sys.argv[1:]

    if "--server-solo" in args:
        sys.argv = [sys.argv[0], *[a for a in args if a != "--server-solo"]]
        from aiematour.server.solo import main as server_solo_main

        sys.exit(server_solo_main())

    if "--server" in args:
        sys.argv = [sys.argv[0], *[a for a in args if a != "--server"]]
        from aiematour.server.__main__ import main as server_main

        sys.exit(server_main())

    from aiematour.client.__main__ import main as client_main

    sys.exit(client_main())


if __name__ == "__main__":
    main()

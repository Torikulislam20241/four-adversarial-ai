"""Module entrypoint allowing ``python -m connect_four_ai``."""

import sys

from connect_four_ai.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

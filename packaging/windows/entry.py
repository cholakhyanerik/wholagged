"""The Windows build's entry point (WL-81, built by `wholagged.spec` next to it).

The build is one folder with two programs. wholagged.exe opens the window and has no console;
wholagged-cli.exe has one and runs the checks in the terminal, as `--cli` does.
"""

from __future__ import annotations

import sys
from pathlib import Path

import wholagged


def run() -> int:
    if Path(sys.executable).name.lower() == wholagged.CLI_PROGRAM.lower() and "--cli" not in sys.argv[1:]:
        sys.argv.insert(1, "--cli")
    return wholagged.main()


if __name__ == "__main__":
    sys.exit(run())

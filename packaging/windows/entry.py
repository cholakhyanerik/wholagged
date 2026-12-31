"""The Windows build's entry point (WL-81, built by `wholagged.spec` next to it).

The build is one folder with two programs. wholagged.exe opens the window and has no console;
wholagged-cli.exe has one and runs the checks in the terminal, as `--cli` does; opened by a double click, it waits for
Enter, or its window would close on the verdict.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

import wholagged
from wholagged.console import wait_for_enter


def run() -> int:
    if Path(sys.executable).name.lower() != wholagged.CLI_PROGRAM.lower():
        return wholagged.main()
    if "--cli" not in sys.argv[1:]:
        sys.argv.insert(1, "--cli")
    try:
        code = wholagged.main()
    except Exception:  # noqa: BLE001 - printed as Python would, but before the wait: a window that closes hides it
        traceback.print_exc()
        code = 1
    wait_for_enter()
    return code


if __name__ == "__main__":
    sys.exit(run())

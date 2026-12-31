"""What only the terminal needs: the `--help` text, and the pause of a console window that a double click opened."""

from __future__ import annotations

import contextlib
import sys

from . import APP_NAME, __version__, screen_names
from .games import GAMES
from .i18n import LANGUAGES, t

_LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800  # as in icmp.py; not imported, so `--help` loads no networking


def help_text(program: str, *, cli: bool, screen: bool) -> str:
    """`--help` in the current language: each option as it is typed, and below it what it does. One under the other, not in
    columns: the Windows build's window program shows this in a message box, whose letters differ in width.

    `cli` and `screen` say whether `--cli` and `--screen` do anything in this program."""
    options = [
        ("--cli", t("cli.help.cli")) if cli else None,
        (f"--game {'|'.join(GAMES)}", t("cli.help.game")),
        (f"--screen {'|'.join(screen_names())}", t("cli.help.screen")) if screen else None,
        (f"--lang {'|'.join(LANGUAGES)}", t("cli.help.lang")),
        ("-h, --help", t("cli.help.help")),
        ("--version", t("cli.help.version")),
    ]
    lines = [f"{APP_NAME} {__version__}", t("cli.help.about"), "", t("cli.help.usage", program=program)]
    for option, text in filter(None, options):
        lines += ["", f"  {option}", f"      {text}"]
    return "\n".join(lines)


def _own_console_window() -> bool:
    """Whether this process is alone in a console that has a window: Windows opened it for a double click, and it closes
    together with the program. In a terminal the shell that started the program is there too, and a program started without a
    window (CREATE_NO_WINDOW) has nobody to press a key."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", winmode=_LOAD_LIBRARY_SEARCH_SYSTEM32)
    get_processes = kernel32.GetConsoleProcessList
    get_processes.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD]
    get_processes.restype = wintypes.DWORD  # how many there are, also when more than fit; 0 is a failure
    kernel32.GetConsoleWindow.argtypes = []
    kernel32.GetConsoleWindow.restype = wintypes.HWND
    return get_processes((wintypes.DWORD * 2)(), 2) == 1 and bool(kernel32.GetConsoleWindow())


def _forget_typed() -> None:
    """Drops the keys pressed so far: an Enter during the checks would close the window on the verdict."""
    import msvcrt

    while msvcrt.kbhit():
        msvcrt.getwch()


def wait_for_enter() -> None:
    """Keeps a console window that closes with the program open until Enter, so the verdict can be read. Never in a terminal,
    nor when the output or the input goes elsewhere: a script would wait for ever. One that opens a new console window for the
    program and redirects nothing does wait: it looks the same as a double click."""
    if sys.platform != "win32" or not all(stream and stream.isatty() for stream in (sys.stdin, sys.stdout)):
        return
    try:
        own = _own_console_window()
    except (AttributeError, OSError):  # an old or stripped-down Windows: the window closes, as before
        return
    if own:
        _forget_typed()
        with contextlib.suppress(EOFError, KeyboardInterrupt):  # Ctrl+Z, Ctrl+C: closed on purpose
            input(f"\n{t('cli.press_enter')} ")

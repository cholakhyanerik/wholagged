"""wholagged: is it your internet, your provider or Valve's servers? (Dota 2 for now.)"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # models.py is imported only where it is used: the entry point stays light
    from .models import Screen

__version__ = "0.13.4"
APP_NAME = "wholagged"  # the product name shown in the window, the CLI and the report


def run_cli(screen: Screen | None = None) -> int:
    """The checks and the verdict in the terminal. `screen` is what the player says Dota shows (`--screen`, WL-157)."""
    from .checks import run_checks
    from .i18n import t
    from .report import MARKS, side_label
    from .verdict import decide

    print(f"{APP_NAME} {__version__} · Dota 2 — {t('cli.checking')}\n", flush=True)

    def on_result(res):
        print(f"{MARKS[res.status]} {res.title}: {res.summary}", flush=True)
        for line in res.details:
            print(f"       {line}", flush=True)

    verdict = decide(run_checks(on_result=on_result), screen)
    print("\n" + "=" * 60)
    # The headings are the report's own labels, so the terminal and the copied report read the same.
    print(f"{t('report.verdict')}: {verdict.headline}")
    print(f"{t('report.side')}: {side_label(verdict.side)}")
    print(verdict.explanation)
    print(f"\n{t('report.advice')}:")
    for i, tip in enumerate(verdict.advice, 1):
        print(f"  {i}. {tip}")
    return 0


def option_value(args: list[str], name: str) -> str | None:
    """The value of `NAME X` or `NAME=X` (the last one wins); "" when it has none; None without it."""
    value = None
    joined = f"{name}="
    rest = iter(args)
    for arg in rest:
        if arg == name:
            value = next(rest, "")
        elif arg.startswith(joined):
            value = arg.removeprefix(joined)
    return value


def lang_option(args: list[str]) -> str | None:
    """The value of `--lang X` or `--lang=X`, as `option_value()` reads it."""
    return option_value(args, "--lang")


def screen_option(args: list[str]) -> str | None:
    """The value of `--screen X` or `--screen=X`, as `option_value()` reads it (WL-157)."""
    return option_value(args, "--screen")


def screen_names() -> dict[str, Screen]:
    """What `--screen` accepts, for the screens `models.Screen` knows: its values, with a hyphen for the underscore."""
    from .models import Screen

    return {screen.value.replace("_", "-"): screen for screen in Screen}


def screen_from_name(value: str) -> Screen:
    """The `Screen` a `--screen` value names (case and surrounding spaces don't matter); ValueError for any other."""
    names = screen_names()
    name = value.strip()
    # ASCII is checked before lower(), as for a language code: the Kelvin sign U+212A would become "k" (no name has one
    # yet, so this only holds for the next one).
    if not name.isascii() or (name := name.lower()) not in names:
        raise ValueError(f"unknown screen {value!r}; use one of: {', '.join(names)}")
    return names[name]


CLI_PROGRAM = f"{APP_NAME}-cli.exe"  # the Windows build's terminal program, next to the windowed one (WL-81)


def usage_error(message: str) -> int:
    """Tells the user what was wrong with the command line, and returns 2, as argparse does.

    A windowed program (the Windows build's exe, or pythonw) has no console: `sys.stderr` is None and print()
    would show nothing, so the message goes into a message box instead.
    """
    if sys.stderr is not None:
        print(message, file=sys.stderr)
    else:
        try:
            from .gui import show_error
        except ImportError:  # no PySide6 (a --cli-only install): nowhere left to say it, but still a usage error
            return 2
        show_error(message)
    return 2


def windowed_build() -> bool:
    """The Windows build's windowed program (`wholagged.exe`), not its terminal one: `--cli` there would print
    into nothing. Only a frozen build has `CLI_PROGRAM` next to it to point at."""
    import os

    return bool(getattr(sys, "frozen", False)) and os.path.basename(sys.executable).lower() != CLI_PROGRAM.lower()


def main() -> int:
    from .i18n import LANGUAGES, set_language, system_language, t

    set_language(system_language())  # once, before any text is shown; --lang below wins over it
    if (lang := lang_option(sys.argv[1:])) is not None:
        try:
            set_language(lang)
        except ValueError:
            # In the computer's language, which is still set: the player may not read the one they mistyped.
            return usage_error(t("cli.lang_invalid", value=lang, languages=", ".join(LANGUAGES)))
    screen = None
    if (named := screen_option(sys.argv[1:])) is not None:  # checked for the window too: a wrong value is never ignored
        try:
            screen = screen_from_name(named)
        except ValueError:
            # In the chosen language, now set: unlike a wrong --lang, this one is read in it.
            return usage_error(t("cli.screen_invalid", value=named, screens=", ".join(screen_names())))
    if "--cli" in sys.argv[1:]:
        if sys.stdout is None and windowed_build():  # the checks would print into nothing
            return usage_error(t("cli.no_console", program=CLI_PROGRAM))
        return run_cli(screen)  # the window has its own menu for it (WL-148): `--screen` is for the terminal
    from .gui import run_gui

    return run_gui()

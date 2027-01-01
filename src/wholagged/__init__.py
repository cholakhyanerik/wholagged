"""wholagged: is it your internet, your provider or Valve's servers? For Dota 2, CS2 and Deadlock."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # imported only where they are used: the entry point stays light
    from collections.abc import Mapping

    from .games import Game
    from .models import Screen

__version__ = "0.18.2"
APP_NAME = "wholagged"  # the product name shown in the window, the CLI and the report


def run_cli(screen: Screen | None = None, game: Game | None = None) -> int:
    """The checks and the verdict in the terminal, about `game` (`--game`; Dota 2 by default). `screen` is what the
    player says the game shows (`--screen`, WL-157)."""
    from .checks import run_checks
    from .games import DOTA2
    from .i18n import t
    from .report import MARKS, side_label
    from .verdict import decide

    game = game or DOTA2
    print(f"{APP_NAME} {__version__} · {game.name} — {t('cli.checking')}\n", flush=True)

    def on_result(res):
        print(f"{MARKS[res.status]} {res.title}: {res.summary}", flush=True)
        for line in res.details:
            print(f"       {line}", flush=True)

    verdict = decide(run_checks(on_result=on_result, game=game), screen, game)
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


def game_option(args: list[str]) -> str | None:
    """The value of `--game X` or `--game=X`, as `option_value()` reads it."""
    return option_value(args, "--game")


def named[T](value: str, names: Mapping[str, T], what: str) -> T:
    """The `what` a typed name stands for (case and surrounding spaces don't matter); ValueError when it isn't in
    `names`."""
    name = value.strip()
    # ASCII is checked before lower(), as for a language code: the Kelvin sign U+212A would become the "k" of "deadlock".
    if not name.isascii() or (name := name.lower()) not in names:
        raise ValueError(f"unknown {what} {value!r}; use one of: {', '.join(names)}")
    return names[name]


def screen_names(game: Game | None = None) -> dict[str, Screen]:
    """What `--screen` accepts for a game (Dota 2 by default): the values of the `models.Screen`s it can show, with a
    hyphen for the underscore."""
    from .games import DOTA2

    return {screen.value.replace("_", "-"): screen for screen in (game or DOTA2).screens}


def screen_from_name(value: str, game: Game | None = None) -> Screen:
    """The `Screen` a `--screen` value names; ValueError for any other, and for one the game doesn't have."""
    return named(value, screen_names(game), "screen")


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


def say(message: str) -> int:
    """`--help` and `--version`: printed, or in a message box in a program without a console. Returns 0."""
    if sys.stdout is not None:
        print(message)
        return 0
    try:
        from .gui import show_message
    except ImportError:  # as in usage_error(): nowhere to show it
        return 0
    show_message(message)
    return 0


def frozen_program() -> str | None:
    """The file name of the Windows build's program that runs, in lower case; None outside that build."""
    import os

    return os.path.basename(sys.executable).lower() if getattr(sys, "frozen", False) else None


def windowed_build() -> bool:
    """The Windows build's windowed program (`wholagged.exe`), not its terminal one: `--cli` there would print
    into nothing. Only a frozen build has `CLI_PROGRAM` next to it to point at."""
    return frozen_program() not in (None, CLI_PROGRAM.lower())


def show_help() -> int:
    """`--help`: only the options that do something in the program that runs."""
    from .console import help_text

    terminal = frozen_program() == CLI_PROGRAM.lower()
    program = CLI_PROGRAM.removesuffix(".exe") if terminal else APP_NAME
    return say(help_text(program, cli=frozen_program() is None, screen=not windowed_build()))


def main() -> int:
    from .games import DOTA2, GAMES
    from .i18n import LANGUAGES, set_language, system_language, t

    set_language(system_language())  # once, before any text is shown; --lang below wins over it
    if (lang := lang_option(sys.argv[1:])) is not None:
        try:
            set_language(lang)
        except ValueError:
            # In the computer's language, which is still set: the player may not read the one they mistyped.
            return usage_error(t("cli.lang_invalid", value=lang, languages=", ".join(LANGUAGES)))
    if {"-h", "--help"} & set(sys.argv[1:]):  # before the rest: whoever asks for help may have mistyped it
        return show_help()
    if "--version" in sys.argv[1:]:
        return say(f"{APP_NAME} {__version__}")
    # Both are checked for the window too: a wrong value is never ignored. The message is in the chosen language, now
    # set: unlike a wrong --lang, these are read in it.
    game = None
    if (typed := game_option(sys.argv[1:])) is not None:
        try:
            game = named(typed, GAMES, "game")
        except ValueError:
            return usage_error(t("cli.game_invalid", value=typed, games=", ".join(GAMES)))
    screen = None
    if (typed := screen_option(sys.argv[1:])) is not None:
        try:
            screen = screen_from_name(typed, game)
        except ValueError:
            return usage_error(t("cli.screen_invalid", value=typed, screens=", ".join(screen_names(game))))
    if "--cli" in sys.argv[1:]:
        if sys.stdout is None and windowed_build():  # the checks would print into nothing
            return usage_error(t("cli.no_console", program=CLI_PROGRAM))
        return run_cli(screen, game or DOTA2)  # the window has its own menu for it (WL-148): `--screen` is for the terminal
    from .gui import run_gui

    return run_gui(game, lang)  # None: not typed, so the window opens with the player's last choice

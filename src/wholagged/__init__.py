"""wholagged: is it your internet, your provider or Valve's servers? (Dota 2 for now.)"""

from __future__ import annotations

import sys

__version__ = "0.9.13"
APP_NAME = "wholagged"  # the product name shown in the window, the CLI and the report


def run_cli() -> int:
    from .checks import run_checks
    from .i18n import t
    from .report import MARKS, side_label
    from .verdict import decide

    print(f"{APP_NAME} {__version__} · Dota 2 — {t('cli.checking')}\n", flush=True)

    def on_result(res):
        print(f"{MARKS[res.status]} {res.title}: {res.summary}", flush=True)
        for line in res.details:
            print(f"       {line}", flush=True)

    verdict = decide(run_checks(on_result=on_result))
    print("\n" + "=" * 60)
    # The headings are the report's own labels, so the terminal and the copied report read the same.
    print(f"{t('report.verdict')}: {verdict.headline}")
    print(f"{t('report.side')}: {side_label(verdict.side)}")
    print(verdict.explanation)
    print(f"\n{t('report.advice')}:")
    for i, tip in enumerate(verdict.advice, 1):
        print(f"  {i}. {tip}")
    return 0


def lang_option(args: list[str]) -> str | None:
    """The value of `--lang X` or `--lang=X` (the last one wins); "" when it has none; None without it."""
    value = None
    rest = iter(args)
    for arg in rest:
        if arg == "--lang":
            value = next(rest, "")
        elif arg.startswith("--lang="):
            value = arg.removeprefix("--lang=")
    return value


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
    if "--cli" in sys.argv[1:]:
        if sys.stdout is None and windowed_build():  # the checks would print into nothing
            return usage_error(t("cli.no_console", program=CLI_PROGRAM))
        return run_cli()
    from .gui import run_gui

    return run_gui()

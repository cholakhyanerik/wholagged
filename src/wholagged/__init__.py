"""wholagged: is it your internet, your provider or Valve's servers? (Dota 2 for now.)"""

from __future__ import annotations

import sys

__version__ = "0.5.0"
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


def main() -> int:
    from .i18n import LANGUAGES, set_language, system_language, t

    set_language(system_language())  # once, before any text is shown; --lang below wins over it
    if (lang := lang_option(sys.argv[1:])) is not None:
        try:
            set_language(lang)
        except ValueError:
            # In the computer's language, which is still set: the player may not read the one they mistyped.
            print(t("cli.lang_invalid", value=lang, languages=", ".join(LANGUAGES)), file=sys.stderr)
            return 2  # a usage error, as argparse reports one
    if "--cli" in sys.argv[1:]:
        return run_cli()
    from .gui import run_gui

    return run_gui()

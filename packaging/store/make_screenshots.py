"""Makes the Microsoft Store screenshots (WL-120) from the real window. Run it on Windows, from the repo root:

    uv run python packaging/store/make_screenshots.py

For each listing language (`packaging/store/<language>.md`) it writes `screenshots/<language>/<n>-<scenario>.png`:
the window after a finished run, one PNG per scenario. The runs are FakeNet's (`tests/fakes.py`), so no packet
leaves the PC, and every run gives the same results. The window is drawn on Qt's offscreen platform at twice its
size, 1520 × 1720 pixels: Partner Center takes desktop screenshots of 1366 × 768 or larger. The verdict sits at the
top of the window, in the top two thirds the Store asks for. Nothing is drawn on top of the window (no logo, no
marketing text: the Store's rules). The captions are the `## Screenshot captions` field of each listing, one line
per PNG in this order (`tests/test_store_listing.py`).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "packaging" / "store" / "screenshots"  # under ROOT also through a subst drive or a junction
if str(ROOT / "tests") not in sys.path:
    sys.path.append(str(ROOT / "tests"))  # FakeNet; last, so nothing there shadows the standard library

# No Qt at import: tests/test_store_listing.py reads SCENARIOS and LANGUAGES on the Linux runner too.
from wholagged import checks, i18n, verdict

from fakes import FakeNet

# The listing languages and the app's language for each (the manifest's <Resource Language> values).
LANGUAGES = {"en-us": "en", "hy-am": "hy", "ru-ru": "ru"}
SCALE = 2  # 760 × 860 → 1520 × 1720
# Qt settings from the developer's shell that would change the look or the size, and so the bytes.
QT_OVERRIDES = ("QT_STYLE_OVERRIDE", "QT_FONT_DPI", "QT_SCREEN_SCALE_FACTORS", "QT_ENABLE_HIGHDPI_SCALING",
                "QT_SCALE_FACTOR_ROUNDING_POLICY", "QT_QPA_PLATFORM", "QT_QPA_PLATFORMTHEME")


def _provider(net: FakeNet) -> None:
    net.loss_every = 3  # 30 % loss to the relays while the router answers every ping: past the home network


def _home_network(net: FakeNet) -> None:
    net.loss_every = 3
    net.router_loss_every = 4  # the router loses pings too: it starts at home


def _valve(net: FakeNet) -> None:
    net.http[checks.GC_VERSION_URL] = {"result": {"success": False}}  # Dota 2's Game Coordinator is down


def _all_fine(net: FakeNet) -> None:
    pass


# In the order of the listing: the three sides first, then a clean run.
SCENARIOS: dict[str, Callable[[FakeNet], None]] = {
    "provider": _provider,
    "home-network": _home_network,
    "valve": _valve,
    "all-fine": _all_fine,
}


def file_names() -> list[str]:
    return [f"{n}-{name}.png" for n, name in enumerate(SCENARIOS, 1)]


def _shot(app, language: str, breaks: Callable[[FakeNet], None], path: Path) -> None:
    from wholagged import gui
    with pytest.MonkeyPatch.context() as mp:
        net = FakeNet().install(mp)
        breaks(net)
        mp.setattr(gui.CheckWorker, "start", lambda self: None)  # start() sets the window up, runs nothing
        i18n.set_language(language)
        results = checks.run_checks()
        made = verdict.decide(results)
        win = gui.MainWindow()
        win.show()
        win.start()
        for spec in checks.CHECKS:  # what the worker's signals do for a whole run
            win._on_started(spec.key)
            win._on_done(results[spec.key])
        win._on_all_done(results, made)
        app.processEvents()
        image = win.grab().toImage()
        win.close()
        win.deleteLater()
    if not image.save(str(path), "PNG", 0):  # 0: the smallest file
        raise SystemExit(f"could not write {path}")


def main() -> int:
    if sys.platform != "win32":
        print("Run it on Windows: the screenshots use Windows' own fonts (Segoe UI).", file=sys.stderr)
        return 1
    for name in QT_OVERRIDES:
        os.environ.pop(name, None)
    os.environ["QT_SCALE_FACTOR"] = str(SCALE)
    os.environ["QT_QPA_FONTDIR"] = str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts")  # offscreen has none
    from PySide6.QtWidgets import QApplication

    from wholagged import gui

    app = gui.style_app(QApplication(["make_screenshots", "-platform", "offscreen"]))  # run_gui()'s font and style
    language_before = i18n.get_language()
    try:
        for listing, language in LANGUAGES.items():
            folder = OUT / listing
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob("*.png"):  # a renamed or removed scenario leaves no stale image
                old.unlink()
            for name, (_, breaks) in zip(file_names(), SCENARIOS.items(), strict=True):
                _shot(app, language, breaks, folder / name)
                print(folder.relative_to(ROOT) / name)
    finally:
        i18n.set_language(language_before)
    return 0


if __name__ == "__main__":
    sys.exit(main())

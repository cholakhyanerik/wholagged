"""Makes the Microsoft Store screenshots (WL-120) from the real window. Run it on Windows, from the repo root:

    uv run python packaging/store/make_screenshots.py

For each listing language (`packaging/store/<language>.md`) it writes `screenshots/<language>/<n>-<scenario>.png`:
the window after a finished run, one PNG per scenario. The runs are FakeNet's (`tests/fakes.py`), so no packet
leaves the PC, and every run gives the same results. The window is drawn on Qt's offscreen platform at twice its
size, 2400 × 1720 pixels: Partner Center takes desktop screenshots of 1366 × 768 or larger. The verdict sits beside
the checks, its answer in the top two thirds the Store asks for. Nothing is drawn on top of the window (no logo, no
marketing text: the Store's rules); only the version beside the name is left out, or each release would make every
image stale. The captions are the `## Screenshot captions` field of each listing, one line
per PNG in this order (`tests/test_store_listing.py`).

Next to each PNG it writes `<n>-<scenario>.txt`, the window's texts one per line (WL-130), after checking them
against the window's own labels and buttons. The test makes them again without Qt and fails when a verdict, advice,
summary or label changed since the screenshots were made.
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "packaging" / "store" / "screenshots"  # under ROOT also through a subst drive or a junction
if str(ROOT / "tests") not in sys.path:
    sys.path.append(str(ROOT / "tests"))  # FakeNet; last, so nothing there shadows the standard library

# No Qt at import: tests/test_store_listing.py reads SCENARIOS and LANGUAGES, and calls window_texts(), on the
# Linux runner too.
from wholagged import APP_NAME, __version__, checks, i18n, verdict
from wholagged.games import CS2, DEADLOCK, DOTA2, GAMES, Game
from wholagged.i18n import render, t
from wholagged.locales import LANGUAGE_LABELS
from wholagged.models import CheckResult, Status, Verdict

from fakes import FakeNet

# The listing languages and the app's language for each (the manifest's <Resource Language> values).
LANGUAGES = {"en-us": "en", "hy-am": "hy", "ru-ru": "ru"}
SCALE = 2  # 1200 × 860 → 2400 × 1720
# Qt settings from the developer's shell that would change the look or the size, and so the bytes.
QT_OVERRIDES = ("QT_STYLE_OVERRIDE", "QT_FONT_DPI", "QT_SCREEN_SCALE_FACTORS", "QT_ENABLE_HIGHDPI_SCALING",
                "QT_SCALE_FACTOR_ROUNDING_POLICY", "QT_QPA_PLATFORM", "QT_QPA_PLATFORMTHEME")


# Windows nearly always says whether the PC is on Wi-Fi or a cable (WL-170), so the images show what a player sees then.
def _provider(net: FakeNet) -> None:
    net.wifi = False
    net.loss_every = 3  # 30 % loss to the relays while the router answers every ping: past the home network


def _home_network(net: FakeNet) -> None:
    net.wifi = True
    net.loss_every = 3
    net.router_loss_every = 4  # the router loses pings too: it starts at home


def _valve(net: FakeNet) -> None:
    net.http[DOTA2.gc_version_url] = {"result": {"success": False}}  # Dota 2's Game Coordinator is down


def _all_fine(net: FakeNet) -> None:
    pass


class Scenario(NamedTuple):
    game: Game
    breaks: Callable[[FakeNet], None]


# In the order of the listing: the three sides first, then a clean run. Each game is chosen in one of them at least.
SCENARIOS: dict[str, Scenario] = {
    "provider": Scenario(DOTA2, _provider),
    "home-network": Scenario(CS2, _home_network),
    "valve": Scenario(DOTA2, _valve),
    "all-fine": Scenario(DEADLOCK, _all_fine),
}


def file_names() -> list[str]:
    return [f"{n}-{name}.png" for n, name in enumerate(SCENARIOS, 1)]


def texts_file(image: str) -> str:
    """The name of the file that lists an image's texts (WL-130): `1-provider.png` → `1-provider.txt`."""
    return image.removesuffix(".png") + ".txt"


def _run(mp: pytest.MonkeyPatch, scenario: Scenario) -> tuple[dict[str, CheckResult], Verdict]:
    """A finished run of one scenario on FakeNet, read as on Windows: the Store's screenshots are of the Windows app,
    so per-platform advice must come out the same on the Linux runner."""
    net = FakeNet().install(mp)
    scenario.breaks(net)
    mp.setattr(sys, "platform", "win32")
    results = checks.run_checks(game=scenario.game)
    return results, verdict.decide(results, game=scenario.game)


def _details_open(res: CheckResult) -> bool:
    return bool(res.details) and res.status in (Status.WARN, Status.FAIL)  # gui.CheckRow.set_result()


def _texts(game: Game, results: dict[str, CheckResult], made: Verdict) -> list[str]:
    """Every text of the finished window in the current language, one line each: the top bar, the left column from
    top to bottom (the last checks are scrolled out of view), then the verdict card. `_shot()` and `tests/test_gui.py`
    check it against the window's own widgets, so it can't miss a label the window gained. Never edit the `.txt` files by hand: the PNGs beside them would stay as they were."""
    texts = [APP_NAME, t("gui.about"), *(LANGUAGE_LABELS[code] for code in i18n.LANGUAGES)]  # the switcher, in gui's order
    total = len(checks.CHECKS)
    texts += [each.short for each in GAMES.values()]  # the game selector
    # The choice of what the game shows is unset (WL-148).
    texts += [t("app.subtitle", title=game.name), t("gui.screen.title", game=game.short), t("gui.screen.none"),
              t("gui.run_again"), t("gui.ready"), f"{total}/{total}", t("gui.ready")]
    relays, router_ms = results["relays"].data, results["gateway"].latency_ms or 0.0  # every scenario measures both
    for tile, value in (("router", checks.fmt_ms(router_ms)),
                        ("valve", checks.fmt_ms(relays["best_ms"])),
                        ("loss", f"{relays['loss']:.0f}%"),
                        ("jitter", checks.fmt_ms(relays["jitter"]))):
        texts += [t(f"gui.metric.{tile}"), value]
    chip = t(f"side.{made.side}.chip")
    texts += [t("gui.route_title"), chip, *(t(f"gui.zone.{zone}") for zone in ("pc", "home", "isp", "valve"))]
    texts += [t("gui.checks_title"), str(total)]
    for n, spec in enumerate(checks.checks_for(game), 1):
        res = results[spec.key]
        texts += [str(n), spec.title, render(res.summary), t(f"status.{res.status}")]
        if res.latency_ms is not None:
            texts.append(checks.fmt_ms(res.latency_ms))
        if res.details:
            texts.append(f"{t('gui.details')} {'▾' if _details_open(res) else '▸'}")  # gui._details_label()
        if _details_open(res):
            texts += [render(line) for line in res.details]
    texts += [t("report.verdict"), chip, render(made.headline), render(made.explanation), t("report.advice")]
    for n, advice in enumerate(made.advice, 1):
        texts += [str(n), render(advice)]
    texts += [t("gui.copy_report"), t("gui.save_report"), "steamstat.us", *([t("gui.outage_reports")] if game.outages_url else [])]
    return [line for text in texts for line in text.split("\n")]


def window_texts(language: str, scenario: Scenario) -> list[str]:
    """The texts of one scenario's screenshot, made now without Qt: tests/test_store_listing.py compares them with
    the file written next to the image, so a changed text without new screenshots fails there."""
    before = i18n.get_language()
    try:
        with pytest.MonkeyPatch.context() as mp:
            i18n.set_language(language)
            return _texts(scenario.game, *_run(mp, scenario))
    finally:
        i18n.set_language(before)


def _widget_texts(win) -> list[str]:
    """What the window's labels and buttons hold, one line each, and what the ring and the route paint themselves.
    No label holds rich text."""
    from PySide6.QtWidgets import QAbstractButton, QLabel

    lines = [*win.ring.texts(), *win.route.strip.texts()]
    for widget in [*win.findChildren(QLabel), *win.findChildren(QAbstractButton)]:
        text = widget.text()
        if not widget.isVisibleTo(win) or not text or text == f"v{__version__}":
            continue
        lines += text.split("\n")
    return lines


def _shot(app, language: str, scenario: Scenario, path: Path) -> None:
    from wholagged import gui
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(gui.CheckWorker, "start", lambda self: None)  # start() sets the window up, runs nothing
        i18n.set_language(language)
        results, made = _run(mp, scenario)
        win = gui.MainWindow()
        win.hero.choose_game(scenario.game)
        win.resize(gui.WINDOW)
        win.topbar.version.hide()  # every release changes it
        win.show()
        win.start()
        for spec in checks.CHECKS:  # what the worker's signals do for a whole run
            win._on_started(spec.key)
            win._on_done(results[spec.key])
        win._on_all_done(results, made)
        for _ in range(5):  # the heights of wrapped texts settle over a few passes
            app.processEvents()
        image = win.grab().toImage()
        texts, shown = _texts(scenario.game, results, made), _widget_texts(win)
        win.close()
        win.deleteLater()
    if sorted(shown) != sorted(texts):
        unknown, gone = Counter(shown) - Counter(texts), Counter(texts) - Counter(shown)
        raise SystemExit(f"{path.name}: update _texts(): the window holds {sorted(unknown)}, not {sorted(gone)}")
    # Quality 0 is the smallest file. PySide6's stub wants bytes for the format, Qt takes a str.
    if not image.save(str(path), "PNG", 0):  # ty: ignore[no-matching-overload]
        raise SystemExit(f"could not write {path}")
    path.with_name(texts_file(path.name)).write_text("\n".join(texts) + "\n", encoding="utf-8", newline="\n")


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
            for name, scenario in zip(file_names(), SCENARIOS.values(), strict=True):
                _shot(app, language, scenario, folder / name)
                print(folder.relative_to(ROOT) / name)
            # Only after every shot of the listing worked: a run stopped by _shot() leaves the old files in place.
            keep = {*file_names(), *map(texts_file, file_names())}
            for old in [*folder.glob("*.png"), *folder.glob("*.txt")]:  # a renamed or removed scenario's files
                if old.name not in keep:
                    old.unlink()
    finally:
        i18n.set_language(language_before)
    return 0


if __name__ == "__main__":
    sys.exit(main())

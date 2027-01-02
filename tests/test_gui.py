"""The window on Qt's offscreen platform: the language switcher (WL-32), the Dark Glass design (WL-142: the ring,
the metric tiles, the route, the verdict's placeholder, the two layouts, the focus, the title bar), and what WL-171 added:
the remembered choices, the shortcuts, the elapsed time, the saved report, the About window, a verdict that can't be made.

The checks run on FakeNet in the test's thread and their results are handed to the window's slots, as the
worker's signals would: no thread and no network. The app has its real style and fonts, so sizes mean something.
On Windows and Linux (WL-172): there the layout is checked with the system's font, and what Qt does in place of the
system, its own file window and a settings file.
"""

from __future__ import annotations

import ctypes
import importlib.util
import math
import os
import re
import sys
from collections import Counter
from ctypes import wintypes
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

import pytest

if "CI" not in os.environ:  # a Linux without Qt's system libraries (tests.md); CI installs them, so there it must fail
    pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from PySide6 import QtWidgets
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, QRectF, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QFontDatabase, QFontMetricsF, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtTest import QTest

from wholagged import APP_NAME, checks, gui, i18n, verdict
from wholagged.games import CS2, DEADLOCK, DOTA2, GAMES, Game
from wholagged.locales import LANGUAGE_LABELS, LANGUAGE_NAMES
from wholagged.locales.en import MESSAGES as EN
from wholagged.locales.hy import MESSAGES as HY
from wholagged.locales.ru import MESSAGES as RU
from wholagged.models import CheckResult, Screen, Side, Status, Verdict

from fakes import FakeNet

ARMENIAN = re.compile(r"[Ա-և]")
MESSAGES = {"hy": HY, "ru": RU, "en": EN}
KEYS = [spec.key for spec in checks.CHECKS]
FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
SEGOE_UI = (FONTS / "segoeui.ttf").is_file()
REAL_SETTINGS = gui._settings


@pytest.fixture(scope="module")
def qapp():
    # The platform as an argument, not QT_QPA_PLATFORM: the environment of the other tests stays as it was.
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["pytest", "-platform", "offscreen"])
    if sys.platform == "darwin":  # offscreen Qt counts 96 points to the inch on a Mac too, not its screen's 72
        gui.FONT_SCALE = 1.0
    font, style = app.font(), app.styleSheet()
    # On Windows the offscreen platform has no fonts. Only the window's own are loaded, not the whole folder
    # (QT_QPA_FONTDIR); one this Windows doesn't have is skipped. On Linux it uses the system's.
    for name in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf", "SegUIVar.ttf"):
        QFontDatabase.addApplicationFont(str(FONTS / name))
    yield gui.style_app(app)
    app.setStyleSheet(style)
    app.setFont(font)
    QFontDatabase.removeAllApplicationFonts()


def _delete(win: gui.MainWindow) -> None:
    win.close()
    win.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # no event loop runs here to do it


@pytest.fixture(autouse=True)
def _isolated_i18n_state(monkeypatch):
    """The language is a module global: each test starts in Armenian and gets the old one back afterwards."""
    monkeypatch.setattr(i18n, "_language", i18n.DEFAULT_LANGUAGE)


@pytest.fixture(autouse=True)
def settings(monkeypatch, tmp_path) -> QSettings:
    """The window's settings in a file of the test's own: no test reads or changes this computer's."""
    kept = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(gui, "_settings", lambda: kept)
    return kept


@pytest.fixture
def window(qapp, monkeypatch):
    monkeypatch.setattr(gui.CheckWorker, "start", lambda self: None)  # start() sets the window up, runs nothing
    win = gui.MainWindow()
    yield win
    _delete(win)


@pytest.fixture
def net(monkeypatch):
    return FakeNet().install(monkeypatch)


def _texts(win: gui.MainWindow) -> list[str]:
    """Every label's and button's text, shown or not, and what the ring and the route paint; not the switcher's:
    its names stay the same."""
    switcher = set(win.lang_buttons.values())
    labels = [label.text() for label in win.findChildren(QtWidgets.QLabel)]
    buttons = [button.text() for button in win.findChildren(QtWidgets.QPushButton) if button not in switcher]
    return [text for text in labels + buttons + win.ring.texts() + win.route.strip.texts() if text]


def _armenian(win: gui.MainWindow) -> list[str]:
    return [text for text in _texts(win) if ARMENIAN.search(text)]


def _finish(win: gui.MainWindow, results, made) -> None:
    """What the worker's signals do for a whole run: start, a row per result, then the verdict."""
    win.start()
    for spec in checks.CHECKS:
        win._on_started(spec.key)
        win._on_done(results[spec.key])
    win._on_all_done(results, made)


def _run(win: gui.MainWindow) -> Verdict:
    """A whole run on the `net` fixture's network for the game chosen in the window, shown there."""
    results = checks.run_checks(game=win.hero.game)
    made = verdict.decide(results, game=win.hero.game)
    _finish(win, results, made)
    return made


def _switch(win: gui.MainWindow, code: str) -> None:
    win.lang_buttons[code].click()  # through the button group, as a click does


def _show(win: gui.MainWindow, width: int = 1200, height: int = 860) -> None:
    win.resize(width, height)
    win.show()
    for _ in range(6):  # a wrapped label's height depends on its width: nested layouts need a few rounds
        QCoreApplication.processEvents()


def _color(label) -> str:
    """The text colour a label is drawn in, from the style sheets."""
    label.ensurePolished()
    return label.palette().windowText().color().name()


def test_switcher_names_each_language_in_itself_in_the_apps_order(window):
    assert list(window.lang_buttons) == list(i18n.LANGUAGES) == ["hy", "ru", "en"]
    assert [b.text() for b in window.lang_buttons.values()] == ["ՀԱՅ", "РУС", "ENG"]
    assert LANGUAGE_LABELS.keys() == LANGUAGE_NAMES.keys() == set(i18n.LANGUAGES)
    assert [b.accessibleName() for b in window.lang_buttons.values()] == ["Հայերեն", "Русский", "English"]
    assert [b.isChecked() for b in window.lang_buttons.values()] == [True, False, False]  # the language shown
    assert all(b.objectName() == "lang" and b.isCheckable() for b in window.lang_buttons.values())
    assert window.windowTitle() == window.findChild(QtWidgets.QLabel, "title").text() == APP_NAME


def test_window_starts_in_the_language_set_before_it(qapp, monkeypatch):
    monkeypatch.setattr(gui.CheckWorker, "start", lambda self: None)
    i18n.set_language("en")
    win = gui.MainWindow()
    assert [b.isChecked() for b in win.lang_buttons.values()] == [False, False, True]
    assert (win.run_btn.text(), win.status_lbl.text()) == (EN["gui.run"], EN["gui.duration"])
    assert _armenian(win) == []
    _delete(win)


def test_switching_before_a_run_changes_every_label(window):
    assert window.run_btn.text() == HY["gui.run"]
    _switch(window, "en")
    assert i18n.get_language() == "en"
    assert [b.isChecked() for b in window.lang_buttons.values()] == [False, False, True]
    assert window.subtitle.text() == EN["app.subtitle"].format(title="Dota 2")
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.run"], EN["gui.duration"])
    assert (window.copy_btn.text(), window.isdown_btn.text()) == (EN["gui.copy_report"], EN["gui.outage_reports"])
    assert window.verdict_card.advice_title.text() == EN["report.advice"]
    for i, spec in enumerate(checks.CHECKS, 1):
        row = window.rows[spec.key]
        assert (row.badge.text(), row.title.text()) == (str(i), EN[spec.title_key].format(title="Dota 2"))
        assert (row.summary.text(), row.state.text(), row.latency.text()) == (EN[spec.hint_key], "", "")
    assert _armenian(window) == []


def test_clicking_the_language_shown_changes_nothing(window, monkeypatch):
    calls = []
    monkeypatch.setattr(window, "retranslate", lambda: calls.append(1))
    _switch(window, "hy")
    assert calls == []
    assert window.lang_buttons["hy"].isChecked()


# Three runs: every row ok; lossy relays (rows that warn, with their details open); no internet (a failing row
# and skipped ones).
RUNS = {
    "all-ok": lambda net: None,
    "lossy-relays": lambda net: setattr(net, "loss_every", 3),
    "no-internet": lambda net: setattr(net, "internet", False),
    "router-warns": lambda net: setattr(net, "router_loss_every", 4),  # rule 11: its own side (WL-158)
}


@pytest.mark.parametrize("breaks", RUNS.values(), ids=RUNS.keys())
def test_finished_run_is_shown_again_in_the_new_language_and_back(window, net, breaks):
    breaks(net)
    results = checks.run_checks()  # made in Armenian
    made = verdict.decide(results)
    _finish(window, results, made)
    armenian = _texts(window)
    assert window.verdict_card.headline.text() == made.headline

    _switch(window, "en")
    assert _armenian(window) == []
    for spec in checks.CHECKS:
        res, row = results[spec.key], window.rows[spec.key]
        assert row.summary.text() == i18n.render(res.summary) != res.summary
        assert row.state.text() == EN[f"status.{res.status}"]
        assert row.latency.text() == ("" if res.latency_ms is None else checks.fmt_ms(res.latency_ms))
        if res.details:
            assert row.details.text() == "\n".join(i18n.render(line) for line in res.details)
            is_open = res.status in (Status.WARN, Status.FAIL)  # problems stay open, the rest stays closed
            assert row.details_open() is is_open
            assert row.toggle.text() == f"{EN['gui.details']} {'▾' if is_open else '▸'}"
    card = window.verdict_card
    assert card.chip.text() == EN[f"side.{made.side}.chip"]
    assert card.headline.text() == i18n.render(made.headline)
    assert card.explanation.text() == i18n.render(made.explanation)
    assert [(row.number.text(), row.text.text()) for row in card.advice if not row.isHidden()] == [
        (str(n), i18n.render(tip)) for n, tip in enumerate(made.advice, 1)
    ]
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.run_again"], EN["gui.ready"])

    _switch(window, "hy")
    assert _texts(window) == armenian  # word for word, as the run made it


def test_details_closed_by_hand_stay_closed_after_a_switch(window, net):
    net.internet = False
    results = checks.run_checks()
    _finish(window, results, verdict.decide(results))
    row = window.rows["internet"]
    assert results["internet"].status == Status.FAIL and row.details_open()  # opened by itself
    row.toggle.click()
    _switch(window, "ru")
    assert not row.details_open()
    assert row.toggle.text().endswith("▸")
    row.toggle.click()
    assert row.details_open() and row.toggle.text().endswith("▾")


def test_results_made_before_a_switch_mid_run_are_shown_in_the_new_language(window, net):
    net.internet = False
    results = checks.run_checks()  # the worker made them in Armenian, before the user switched
    made = verdict.decide(results)
    window.start()
    first, *rest = checks.CHECKS
    window._on_started(first.key)
    assert window.status_lbl.text() == f"{HY[first.hint_key]}…"

    _switch(window, "en")
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.running"], f"{EN[first.hint_key]}…")
    assert not window.run_btn.isEnabled()
    assert window.rows[first.key].state.text() == EN["status.running"]
    assert window.rows[first.key].summary.text() == f"{EN[first.hint_key]}…"
    window._on_done(results[first.key])
    for spec in rest:
        window._on_started(spec.key)
        window._on_done(results[spec.key])
    window._on_all_done(results, made)  # a verdict made in Armenian too
    assert _armenian(window) == []
    assert window.verdict_card.headline.text() == i18n.render(made.headline)
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.run_again"], EN["gui.ready"])


def test_copied_report_and_its_label_follow_the_switch(window, net):
    results = checks.run_checks()
    _finish(window, results, verdict.decide(results))
    _switch(window, "en")
    window.copy_btn.click()
    copied = QGuiApplication.clipboard().text()
    assert copied.startswith(f"{APP_NAME} ")
    assert not ARMENIAN.search(copied)  # a run made in Armenian, copied in English
    assert window.copy_btn.text() == f"{EN['gui.copied']} ✓"

    _switch(window, "hy")
    assert window.copy_btn.text() == f"{HY['gui.copied']} ✓"  # still within the 1.6 s
    window.copied.stop()
    window.copied.timeout.emit()  # the 1.6 s are over
    assert window.copy_btn.text() == HY["gui.copy_report"]


def test_a_new_run_starts_clean_in_the_language_shown(window, net):
    net.internet = False
    results = checks.run_checks()
    _finish(window, results, verdict.decide(results))
    _switch(window, "en")
    window.start()
    card = window.verdict_card
    assert card.verdict is None and not card.isHidden()
    assert card.answer.isHidden() and card.chip.isHidden() and not card.placeholder.isHidden()
    assert card.headline.text() == card.explanation.text() == card.chip.text() == ""  # nothing of the last run left
    assert all(row.isHidden() and row.text.text() == "" for row in card.advice)
    for spec in checks.CHECKS:
        row = window.rows[spec.key]
        assert (row.summary.text(), row.state.text(), row.details.text()) == (EN[spec.hint_key], "", "")
        assert row.latency.text() == ""
        assert row.toggle.isHidden()
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.running"], "")


# --- what Dota shows (WL-148) ---------------------------------------------------------------------

ANSWERS = (None, *Screen)


def _answer_text(catalogue: dict[str, str], screen: Screen | None) -> str:
    return catalogue[f"gui.screen.{screen or 'none'}"]


def _menu(window) -> dict[Screen | None, str]:
    return {screen: action.text() for screen, action in window.hero.screen_actions.items()}


def test_the_answer_is_optional_and_starts_unset(window):
    hero = window.hero
    assert hero.answer is None
    assert hero.screen_title.text() == HY["gui.screen.title"].format(game="Dota")
    assert hero.screen_btn.text() == HY["gui.screen.none"]
    assert hero.screen_actions[None].isChecked()
    assert hero.screen_btn.isEnabled() and not hero.screen_btn.menu()  # the menu opens by hand, with its own arrow


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_the_menu_lists_every_answer_in_the_current_language(window, language):
    _switch(window, language)
    assert _menu(window) == {screen: _answer_text(MESSAGES[language], screen) for screen in ANSWERS}
    assert list(_menu(window)) == list(ANSWERS)


def test_picking_an_answer_shows_it_and_tells_the_window_once(window):
    heard = []
    window.hero.screen_chosen.connect(heard.append)
    window.hero.screen_actions[Screen.LOGGING_IN].trigger()  # a click in the menu
    assert window.hero.answer is Screen.LOGGING_IN
    assert window.hero.screen_btn.text() == HY["gui.screen.logging_in"]
    assert window.hero.screen_actions[Screen.LOGGING_IN].isChecked()
    assert not window.hero.screen_actions[None].isChecked()
    window.hero.screen_actions[Screen.LOGGING_IN].trigger()  # the same again: nothing new to hear
    assert heard == [Screen.LOGGING_IN]
    title = HY["gui.screen.title"].format(game="Dota")
    assert window.hero.screen_btn.accessibleName() == f"{title} {HY['gui.screen.logging_in']}"


def test_the_menu_reads_left_to_right_though_the_buttons_arrow_comes_after_its_text(window):
    # `_set_button_icon(after=True)` makes the button right-to-left; a menu under it would put its check marks on the right.
    assert window.hero.screen_btn.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert window.hero.screen_menu.layoutDirection() is Qt.LayoutDirection.LeftToRight


def test_the_button_opens_the_menu_under_itself(window, monkeypatch):
    opened = []
    monkeypatch.setattr(window.hero.screen_menu, "popup", opened.append)
    _show(window)
    window.hero.screen_btn.click()
    below = window.hero.screen_btn.mapToGlobal(window.hero.screen_btn.rect().bottomLeft())
    assert len(opened) == 1 and opened[0].x() == below.x() and opened[0].y() > below.y()


def test_the_answer_survives_a_language_switch_and_a_new_run(window, net):
    window.hero.choose(Screen.LAG)
    for language in ("ru", "en", "hy"):
        _switch(window, language)
        assert window.hero.answer is Screen.LAG
        assert window.hero.screen_btn.text() == MESSAGES[language]["gui.screen.lag"]
        assert window.hero.screen_actions[Screen.LAG].isChecked()
    window.start()
    assert window.hero.answer is Screen.LAG  # kept in this window, never saved


def test_a_run_reads_the_answer_when_it_starts_and_locks_it_until_the_verdict(window, net):
    window.hero.choose(Screen.SEARCHING)
    window.start()
    assert window.worker.screen is Screen.SEARCHING
    assert not window.hero.screen_btn.isEnabled()  # the run's verdict is made for this answer
    results = checks.run_checks()
    window._on_all_done(results, verdict.decide(results, window.worker.screen))
    assert window.hero.screen_btn.isEnabled()
    assert window.verdict.explanation.key == "verdict.pc.explanation_searching"


def test_the_workers_verdict_is_made_for_the_answer_it_was_given(net, monkeypatch):
    made = []
    monkeypatch.setattr(gui, "decide", lambda results, screen, game: made.append((screen, game)) or "verdict")
    worker = gui.CheckWorker()
    got = []
    worker.all_done.connect(lambda results, answer: got.append(answer))
    for screen, game in ((None, DOTA2), (Screen.LAG, CS2)):
        worker.screen, worker.game = screen, game
        worker.run()
    assert made == [(None, DOTA2), (Screen.LAG, CS2)] and got == ["verdict", "verdict"]
    assert CS2.relays_url in net.requested  # the run asked about that game too, not only the verdict


def test_an_answer_after_a_run_makes_the_verdict_again_at_once(window, net):
    _run(window)
    assert window.verdict.explanation.key == "verdict.pc.explanation"
    window.hero.choose(Screen.LAG)
    assert window.verdict.explanation.key == "verdict.pc.explanation_lag"
    assert window.verdict_card.verdict is window.verdict
    assert window.verdict_card.explanation.text() == i18n.render(window.verdict.explanation)
    assert [row.text.text() for row in window.verdict_card.advice if not row.isHidden()] == [
        i18n.render(tip) for tip in window.verdict.advice
    ]
    window.copy_btn.click()
    assert i18n.render(window.verdict.explanation) in QGuiApplication.clipboard().text()  # the report follows it
    window.hero.choose(None)
    assert window.verdict.explanation.key == "verdict.pc.explanation"


def test_an_answer_changes_no_verdict_that_has_evidence_and_keeps_the_route_lit(window, net):
    net.http[DOTA2.gc_version_url] = {"result": {"success": False}}  # Valve's side
    made = _run(window)
    before = window.verdict
    window.hero.choose(Screen.SEARCHING)
    assert window.verdict.headline.key == made.headline.key == before.headline.key
    assert window.verdict.side is Side.VALVE
    assert window.route.strip.side is Side.VALVE


def test_an_answer_before_a_run_or_during_one_makes_no_verdict(window, net):
    window.hero.choose(Screen.LAG)
    assert window.verdict is None and window.verdict_card.verdict is None
    window.start()
    window._on_screen(Screen.SEARCHING)  # the button is locked, but a slot called anyway changes nothing
    assert window.verdict is None and window.verdict_card.verdict is None
    assert not window.hero.screen_btn.isEnabled()
    assert window.hero.screen() is not None  # Qt's own `QWidget.screen()` still works: the state isn't named `screen`


def test_every_answer_has_its_texts_in_every_language():
    for language, catalogue in MESSAGES.items():
        for screen in ANSWERS:
            assert _answer_text(catalogue, screen), (language, screen)
    assert _answer_text(HY, Screen.SEARCHING) == _answer_text(EN, Screen.SEARCHING)  # Dota's own words, in English
    assert _answer_text(HY, Screen.LOGGING_IN) == _answer_text(EN, Screen.LOGGING_IN)
    assert _answer_text(RU, Screen.SEARCHING) == _answer_text(EN, Screen.SEARCHING)
    assert _answer_text(RU, Screen.LOGGING_IN) == _answer_text(EN, Screen.LOGGING_IN)


# --- the game selector (WL-168) -------------------------------------------------------------------

EVERY_GAME = pytest.mark.parametrize("game", GAMES.values(), ids=GAMES)


def _pick(win: gui.MainWindow, game: Game) -> None:
    win.hero.games.buttons[game.id].click()  # through the button group, as a click does


def _chosen(win: gui.MainWindow) -> list[str]:
    return [key for key, button in win.hero.games.buttons.items() if button.isChecked()]


def _named(win: gui.MainWindow) -> tuple[str, str, str]:
    """The texts that name the game before a run: the question, the Game Coordinator's row, what the game shows."""
    return win.hero.question.text(), win.rows["dota_gc"].title.text(), win.hero.screen_title.text()


def _names_of(game: Game) -> tuple[str, str, str]:
    return (i18n.t("app.subtitle", title=game.name), i18n.t("check.dota_gc.title", title=game.name),
            i18n.t("gui.screen.title", game=game.short))


def test_the_selector_offers_every_game_in_order_and_starts_with_dota(window):
    assert type(window.hero.games) is gui.Segments
    buttons = window.hero.games.buttons
    assert list(buttons) == list(GAMES) == ["dota2", "cs2", "deadlock"]
    assert [button.text() for button in buttons.values()] == ["Dota", "CS2", "Deadlock"]
    names = ["Dota 2", "Counter-Strike 2", "Deadlock"]  # in full where the button is too small for it
    assert [button.toolTip() for button in buttons.values()] == names
    assert [button.accessibleName() for button in buttons.values()] == names
    assert (_chosen(window), window.hero.game) == (["dota2"], DOTA2)


def test_a_click_names_the_new_game_everywhere_and_tells_the_window_once(window):
    _switch(window, "en")
    heard = []
    window.hero.game_chosen.connect(heard.append)
    for game in (CS2, DEADLOCK, DOTA2):
        _pick(window, game)
        assert (_chosen(window), window.hero.game) == ([game.id], game)
        assert _named(window) == _names_of(game)
        assert all(name in text for name, text in zip((game.name, game.name, game.short), _named(window), strict=True))
        assert game is DOTA2 or [text for text in _texts(window) if "Dota" in text] == ["Dota"]  # its button alone
    assert heard == [CS2, DEADLOCK, DOTA2]


def test_another_game_leaves_nothing_of_a_finished_run(window, net):
    def in_sight() -> list[str]:  # the verdict's spare advice rows are made by the first run, and stay hidden
        return [widget.text() for kind in (QtWidgets.QLabel, QtWidgets.QPushButton) for widget in window.findChildren(kind)
                if widget.isVisibleTo(window) and widget.text()]

    _switch(window, "en")
    _pick(window, CS2)
    never_ran = in_sight()
    _pick(window, DOTA2)
    net.loss_every = 3  # warning rows with open details, a lit route, all four tiles
    _run(window)
    card, strip = window.verdict_card, window.route.strip
    assert window.copy_btn.isEnabled() and strip.lit_nodes() and card.verdict and window.rows["relays"].details_open()

    _pick(window, CS2)
    assert (window.results, window.verdict, card.verdict) == ({}, None, None)
    assert not window.copy_btn.isEnabled()  # no report of the other game under this one's name
    assert in_sight() == never_ran
    assert [tile.value.text() for tile in window.tiles.tiles.values()] == ["—"] * 4
    assert (window.ring.marks, set(strip.marks.values()), strip.lit_nodes()) == ([""] * 7, {""}, [])
    assert card.answer.isHidden() and not card.placeholder.isHidden()
    assert all(row.toggle.isHidden() and row.details.isHidden() for row in window.rows.values())


def test_clicking_the_chosen_game_again_keeps_the_finished_run(window, net):
    _pick(window, CS2)
    made = _run(window)
    shown, results, heard = _texts(window), window.results, []
    window.hero.game_chosen.connect(heard.append)
    _pick(window, CS2)
    assert heard == [] and _chosen(window) == ["cs2"]
    assert window.verdict is made and window.results is results and window.copy_btn.isEnabled()
    assert _texts(window) == shown


def test_the_game_is_read_when_a_run_starts_and_locked_until_the_verdict(window, net):
    buttons = window.hero.games.buttons.values()
    _pick(window, CS2)
    window.start()
    assert window.worker.game is CS2
    assert not any(button.isEnabled() for button in buttons)
    _pick(window, DEADLOCK)  # a click on a locked button
    assert (_chosen(window), window.hero.game) == (["cs2"], CS2)
    results = checks.run_checks(game=CS2)
    window._on_all_done(results, verdict.decide(results, game=CS2))
    assert all(button.isEnabled() for button in buttons)
    _pick(window, DEADLOCK)
    assert window.hero.game is DEADLOCK


def test_an_answer_the_new_game_doesnt_have_is_dropped_before_the_window_hears_of_the_game(window):
    hero, heard = window.hero, []
    hero.choose(Screen.LOGGING_IN)
    hero.game_chosen.connect(lambda game: heard.append((game, hero.answer)))
    _pick(window, CS2)  # its menu says the same words while it connects and while it logs in
    assert heard == [(CS2, None)]
    assert hero.screen_actions[None].isChecked()
    assert hero.screen_btn.text() == HY["gui.screen.none"]


@pytest.mark.parametrize(("screen", "game"), [(Screen.LAG, CS2), (Screen.SEARCHING, CS2), (Screen.LOGGING_IN, DEADLOCK)],
                         ids=lambda value: getattr(value, "id", value))
def test_an_answer_the_new_game_has_is_kept_in_its_own_words(window, screen, game):
    window.hero.choose(screen)
    _pick(window, game)
    assert window.hero.answer is screen and window.hero.screen_actions[screen].isChecked()
    key = f"gui.screen.{screen}"
    text = i18n.t(key if screen is Screen.LAG else game.own(key))  # a lag is the same in every game
    assert window.hero.screen_btn.text() == window.hero.screen_actions[screen].text() == text
    assert window.hero.screen_btn.accessibleName() == f"{window.hero.screen_title.text()} {text}"


def test_the_menu_offers_only_what_the_game_can_show(window):
    def offered() -> list[Screen | None]:
        return [screen for screen, action in window.hero.screen_actions.items() if action.isVisible()]

    for game in (CS2, DEADLOCK, CS2, DOTA2):  # hidden for CS2, and back for the next game
        _pick(window, game)
        assert offered() == [None, *game.screens]
        assert all(window.hero.screen_actions[screen].text() for screen in offered())


def test_an_answer_after_a_run_makes_the_chosen_games_verdict_again(window, net):
    _pick(window, CS2)
    _run(window)
    assert window.verdict.explanation.key == "verdict.pc.explanation.cs2"
    window.hero.choose(Screen.SEARCHING)
    assert window.verdict.explanation.key == "verdict.pc.explanation_searching.cs2"


def test_the_outage_button_opens_the_chosen_games_page_or_is_hidden(window, monkeypatch):
    opened = []
    monkeypatch.setattr(gui, "QDesktopServices", SimpleNamespace(openUrl=lambda url: opened.append(url.toString())))
    for game in (DOTA2, CS2, DEADLOCK, DOTA2):
        _pick(window, game)
        assert window.isdown_btn.isHidden() is (game is DEADLOCK)  # another game's page would mislead
        window.isdown_btn.click()  # a hidden button still answers: Deadlock's opens nothing
    dota = "https://isdown.app/status/dota-2"
    assert opened == [dota, "https://isdown.app/status/counter-strike-global-offensive", dota]


@EVERY_GAME
def test_the_copied_report_names_the_game(window, net, game):
    _switch(window, "en")
    _pick(window, game)
    _run(window)
    window.copy_btn.click()
    copied = QGuiApplication.clipboard().text()
    assert copied.splitlines()[0].endswith(f" · {game.name}")
    assert f"{game.name} Game Coordinator: " in copied
    assert game is DOTA2 or "Dota" not in copied


def test_a_language_switch_keeps_the_game_and_its_run(window, net):
    _pick(window, CS2)
    made = _run(window)
    for language in ("ru", "en", "hy"):
        _switch(window, language)
        assert (_chosen(window), window.hero.game) == (["cs2"], CS2)
        assert [button.text() for button in window.hero.games.buttons.values()] == ["Dota", "CS2", "Deadlock"]
        assert _named(window) == _names_of(CS2)
        assert window.verdict is made
        assert window.verdict_card.explanation.text() == i18n.render(made.explanation)


def _start_app(qapp, monkeypatch, player, *args) -> None:
    """`run_gui(*args)`, with `player(window)` in place of Qt's event loop, which would wait for a real one."""
    windows = []
    with monkeypatch.context() as mp:
        window_class = gui.MainWindow
        mp.setattr(gui, "MainWindow", lambda: windows.append(window_class()) or windows[0])
        mp.setattr(gui, "_application", lambda: qapp)
        mp.setattr(gui, "style_app", lambda app: SimpleNamespace(exec=lambda: player(windows[0]) or 7))
        mp.setattr(gui, "_dark_title_bar", lambda win: None)
        assert gui.run_gui(*args) == 7
    _delete(windows[0])


@pytest.mark.parametrize(("args", "game"), [((), DOTA2), *(((game,), game) for game in GAMES.values())],
                         ids=["without-a-game", *GAMES])
def test_the_window_opens_with_the_game_of_the_command_line(qapp, monkeypatch, args, game):
    seen = []

    def player(win: gui.MainWindow) -> None:
        seen.append((win.isVisible(), win.hero.game, _chosen(win), _named(win) == _names_of(game)))

    _start_app(qapp, monkeypatch, player, *args)
    assert seen == [(True, game, [game.id], True)]


# --- the language and the game are remembered (WL-171) --------------------------------------------


def _opened_with(qapp, monkeypatch, *args) -> tuple[str, str]:
    """The language and the game a new start shows."""
    i18n.set_language("hy")  # what main() set: the computer's language, or a typed one
    if len(args) > 1 and args[1]:
        i18n.set_language(args[1])
    seen = []
    _start_app(qapp, monkeypatch, lambda win: seen.append((i18n.get_language(), *_chosen(win))), *args)
    return seen[0]


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_the_next_start_opens_with_the_language_and_the_game_picked_last(qapp, monkeypatch, settings, language):
    assert _opened_with(qapp, monkeypatch) == ("hy", "dota2")
    assert settings.allKeys() == []  # nothing is kept before the player picks something

    def player(win: gui.MainWindow) -> None:
        _switch(win, "ru")
        _switch(win, language)
        _pick(win, DEADLOCK)
        _pick(win, CS2)

    _start_app(qapp, monkeypatch, player)
    assert {key: settings.value(key) for key in settings.allKeys()} == {"language": language, "game": "cs2"}
    assert _opened_with(qapp, monkeypatch) == (language, "cs2")


def test_the_command_line_wins_for_one_start_and_is_not_remembered(qapp, monkeypatch, settings):
    settings.setValue("language", "ru")
    settings.setValue("game", "cs2")
    assert _opened_with(qapp, monkeypatch, DOTA2, "en") == ("en", "dota2")
    assert _opened_with(qapp, monkeypatch, DEADLOCK) == ("ru", "deadlock")
    assert _opened_with(qapp, monkeypatch, None, "hy") == ("hy", "cs2")
    assert _opened_with(qapp, monkeypatch) == ("ru", "cs2")


@pytest.mark.parametrize("value", ["", "xx", "RU ", "dota-2", 7, ["ru", "cs2"], b"ru"], ids=repr)
def test_a_remembered_value_that_is_none_of_ours_is_ignored(qapp, monkeypatch, settings, value):
    settings.setValue("language", value)
    settings.setValue("game", value)
    assert _opened_with(qapp, monkeypatch) == ("hy", "dota2")


def test_the_settings_are_this_users_own_and_nobody_elses():
    kept = REAL_SETTINGS()  # opened, never written
    assert (kept.organizationName(), kept.applicationName()) == (APP_NAME, APP_NAME)
    assert (kept.format(), kept.scope()) == (QSettings.Format.NativeFormat, QSettings.Scope.UserScope)
    assert not kept.fallbacksEnabled()


on_linux = pytest.mark.skipif(sys.platform != "linux", reason="elsewhere Qt asks the system, which has one registry for all")


@pytest.fixture
def config(tmp_path):
    """Qt's settings files, the app's and its own, in a folder of the test's own in place of `~/.config`."""
    native, user = QSettings.Format.NativeFormat, QSettings.Scope.UserScope
    real = Path(QSettings(native, user, APP_NAME).fileName()).parent
    assert real == Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    QSettings.setPath(native, user, str(tmp_path / "config"))
    yield tmp_path / "config"
    # A file window writes its last folder when it is destroyed: now, not once the real folder is back.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QSettings.setPath(native, user, str(real))


@on_linux
def test_linux_keeps_the_choices_in_one_file_of_the_apps_own(qapp, monkeypatch, config):
    monkeypatch.setattr(gui, "_settings", REAL_SETTINGS)
    assert _opened_with(qapp, monkeypatch) == ("hy", "dota2")
    assert not config.exists()  # nothing is kept before the player picks something

    def player(win: gui.MainWindow) -> None:
        _switch(win, "ru")
        _pick(win, CS2)

    _start_app(qapp, monkeypatch, player)
    REAL_SETTINGS().sync()  # what Qt's event loop does soon after a change
    assert [file for file in config.rglob("*") if file.is_file()] == [config / APP_NAME / f"{APP_NAME}.conf"]
    kept = (config / APP_NAME / f"{APP_NAME}.conf").read_text(encoding="utf-8")
    assert sorted(kept.split()) == ["[General]", "game=cs2", "language=ru"]
    assert _opened_with(qapp, monkeypatch) == ("ru", "cs2")


# --- the keyboard and the screen reader (WL-171) --------------------------------------------------

COPY = ("C", Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)


@pytest.fixture
def started(monkeypatch) -> list[int]:
    """Counts the checks a window started."""
    runs, start = [], gui.MainWindow.start
    monkeypatch.setattr(gui.MainWindow, "start", lambda self: runs.append(1) or start(self))
    return runs


def _active(win: gui.MainWindow) -> None:
    _show(win)
    win.activateWindow()
    QCoreApplication.processEvents()


def _end_run(win: gui.MainWindow) -> None:
    results = checks.run_checks(game=win.hero.game)
    win._on_all_done(results, verdict.decide(results, game=win.hero.game))


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter], ids=["enter", "number-pad"])
def test_enter_starts_the_check_and_starts_it_again(started, window, net, key):
    _active(window)
    QTest.keyClick(window, key)
    assert len(started) == 1 and window.running
    QTest.keyClick(window, key)  # during the run
    assert len(started) == 1
    _end_run(window)
    QTest.keyClick(window, key)
    assert len(started) == 2 and window.running


def test_enter_presses_the_button_that_tab_led_to_and_keeps_the_results(started, window, net):
    _active(window)
    _run(window)
    started.clear()
    window.copy_btn.setFocus(Qt.FocusReason.TabFocusReason)
    QGuiApplication.clipboard().clear()
    QTest.keyClick(window.copy_btn, Qt.Key.Key_Return)
    assert window.verdict.headline in QGuiApplication.clipboard().text()
    assert started == [] and window.verdict is not None


CLICKED = {  # what a player may have clicked with the mouse before pressing Enter; most of it a run disables or hides
    "language": lambda win: win.lang_buttons["ru"],
    "game": lambda win: win.hero.games.buttons["cs2"],
    "answer": lambda win: win.hero.screen_btn,
    "details": lambda win: win.rows["gateway"].toggle,
    "copy": lambda win: win.copy_btn,
    "save": lambda win: win.save_btn,
    "main": lambda win: win.run_btn,
}


@pytest.mark.parametrize("key", [None, Qt.Key.Key_Alt, Qt.Key.Key_Control], ids=["", "after-alt-tab", "after-ctrl"])
@pytest.mark.parametrize("clicked", CLICKED.values(), ids=CLICKED)
def test_enter_after_a_click_elsewhere_starts_one_check_after_another(started, window, net, monkeypatch, clicked, key):
    opened = []
    monkeypatch.setattr(gui.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    monkeypatch.setattr(window.hero.screen_menu, "popup", lambda pos: None)
    monkeypatch.setattr(window, "_ask_for_file", lambda: None)
    _active(window)
    _run(window)
    button = clicked(window)
    if button is window.run_btn:
        window.isdown_btn.setFocus(Qt.FocusReason.MouseFocusReason)
        button.click()  # as on a Mac, where a click doesn't move the focus
        _end_run(window)
    else:
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        assert button.hasFocus()
    if key:
        QTest.keyClick(window.focusWidget(), key)
    started.clear()
    for runs in (1, 2, 3):
        QTest.keyClick(window.focusWidget(), Qt.Key.Key_Return)
        assert (len(started), window.running) == (runs, True)
        QTest.keyClick(window.focusWidget(), Qt.Key.Key_Return)  # during the run
        assert len(started) == runs and opened == []
        _end_run(window)
    assert not any(b.keyboard for b in window.findChildren(gui.Button) if b.hasFocus())  # and no ring anywhere


def test_the_focus_never_jumps_to_a_button_nobody_chose(window, net):
    _active(window)
    _run(window)
    window.isdown_btn.setFocus(Qt.FocusReason.MouseFocusReason)
    window.hero.choose_game(DEADLOCK)  # its outage button goes
    assert window.focusWidget() is window.centralWidget()
    _run(window)
    window.rows["gateway"].toggle.setFocus(Qt.FocusReason.MouseFocusReason)
    window.hero.choose_game(CS2)  # the rows' details go
    assert window.focusWidget() is window.centralWidget()


def test_enter_in_the_open_menu_picks_the_answer_and_starts_nothing(started, window):
    _active(window)
    window.hero.screen_btn.click()
    menu = window.hero.screen_menu
    menu.setActiveAction(window.hero.screen_actions[Screen.LAG])
    QTest.keyClick(menu, Qt.Key.Key_Return)
    assert window.hero.answer is Screen.LAG and started == []


def test_the_copy_keys_copy_the_report_and_do_nothing_before_there_is_one(window, net):
    _active(window)
    QGuiApplication.clipboard().setText("mine")
    QTest.keyClick(window, *COPY)
    assert QGuiApplication.clipboard().text() == "mine"
    _run(window)
    QTest.keyClick(window, *COPY)
    assert window.verdict.headline in QGuiApplication.clipboard().text()
    assert window.copied.isActive()


def test_a_key_held_down_starts_one_check_only(window):
    shortcuts = window.findChildren(QShortcut)
    assert {shortcut.key().toString() for shortcut in shortcuts} == {"Return", "Enter", "Ctrl+Shift+C"}
    assert not any(shortcut.autoRepeat() for shortcut in shortcuts)


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_the_tooltips_name_the_keys(window, net, language):
    _switch(window, language)
    texts = MESSAGES[language]
    keys = QKeySequence("Ctrl+Shift+C").toString(QKeySequence.SequenceFormat.NativeText)
    assert window.run_btn.toolTip() == f"{texts['gui.run']} (Enter)"
    assert window.copy_btn.toolTip() == f"{texts['gui.copy_report']} ({keys})"
    window.start()
    assert window.run_btn.toolTip() == ""  # Enter does nothing now
    _end_run(window)
    assert window.run_btn.toolTip() == f"{texts['gui.run_again']} (Enter)"


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_a_screen_reader_hears_each_check_and_each_number_as_one_line(window, net, language):
    texts = MESSAGES[language]
    net.loss_every = 3
    _switch(window, language)
    gateway, relays = window.rows["gateway"], window.rows["relays"]
    hint = texts["check.gateway.hint"]
    title = texts["check.gateway.title"]
    assert gateway.accessibleName() == f"{title}: {hint}"
    assert window.tiles.tiles["loss"].accessibleName() == texts["gui.metric.loss"]  # no "—" to read out
    window.start()
    window._on_started("gateway")
    assert gateway.accessibleName() == f"{title}: {texts['status.running']}, {hint}…"
    _run(window)
    assert relays.accessibleName() == ", ".join(
        [f"{relays.title.text()}: {texts['status.warn']}", relays.summary.text(), relays.latency.text()])
    assert window.tiles.tiles["loss"].accessibleName() == f"{texts['gui.metric.loss']}: 30%, {texts['status.warn']}"
    other = "ru" if language != "ru" else "en"
    _switch(window, other)
    assert window.tiles.tiles["loss"].accessibleName().endswith(MESSAGES[other]["status.warn"])
    assert relays.accessibleName().startswith(f"{relays.title.text()}: {MESSAGES[other]['status.warn']}, ")


# --- how long the check has been running (WL-171) -------------------------------------------------


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_the_seconds_go_by_during_a_run_only(window, net, monkeypatch, language):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(gui, "time", SimpleNamespace(monotonic=lambda: clock.now))
    _switch(window, language)
    assert not window.seconds.isActive()
    hint, elapsed = MESSAGES[language]["check.gateway.hint"], MESSAGES[language]["gui.elapsed"]
    for _ in range(2):  # a second run counts from zero again
        window.start()
        assert window.seconds.isActive() and window.seconds.interval() == 1000
        window._on_started("gateway")
        assert window.status_lbl.text() == f"{hint}…"  # no "0 s"
        for seconds in (1, 9, 61):
            clock.now += seconds - round(clock.now - window.started_at) + 0.02  # a tick is never early, often a bit late
            window.seconds.timeout.emit()
            assert window.status_lbl.text() == f"{hint}… {elapsed.format(seconds=seconds)}"
        _end_run(window)
        assert not window.seconds.isActive()
        assert window.status_lbl.text() == MESSAGES[language]["gui.ready"]


# --- "Save report" (WL-171) -----------------------------------------------------------------------


def _dialogs(win: gui.MainWindow) -> list[gui.Dialog]:
    return [dialog for dialog in win.findChildren(gui.Dialog) if dialog.isVisible()]


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_the_saved_file_holds_the_report_in_the_language_shown(window, net, monkeypatch, tmp_path, language):
    assert not window.save_btn.isEnabled()
    _run(window)
    _switch(window, language)
    file = tmp_path / "report.txt"
    monkeypatch.setattr(window, "_ask_for_file", lambda: file)
    monkeypatch.setattr(gui, "build_report", lambda results, made, game: f"{game.name}\n{i18n.render(made.headline)}")
    window.save_btn.click()
    text = f"Dota 2\n{i18n.render(window.verdict.headline)}"
    assert file.read_bytes() == b"\xef\xbb\xbf" + text.replace("\n", os.linesep).encode()  # Notepad reads it right
    assert window.save_btn.text() == f"{MESSAGES[language]['gui.saved']} ✓"
    assert window.copy_btn.text() == MESSAGES[language]["gui.copy_report"]  # its own label stays
    window.saved.stop()
    window.saved.timeout.emit()
    assert window.save_btn.text() == MESSAGES[language]["gui.save_report"]
    window.start()
    assert not window.save_btn.isEnabled()


def test_closing_the_file_window_saves_nothing(window, net, monkeypatch):
    _run(window)
    monkeypatch.setattr(window, "_ask_for_file", lambda: None)
    window.save_btn.click()
    assert window.save_btn.text() == HY["gui.save_report"] and _dialogs(window) == []


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_a_report_that_cant_be_saved_is_said_so(window, net, monkeypatch, tmp_path, language):
    _switch(window, language)
    _run(window)
    _show(window)
    monkeypatch.setattr(window, "_ask_for_file", lambda: tmp_path / "gone" / "report.txt")
    window.save_btn.click()
    (dialog,) = _dialogs(window)
    texts = [label.text() for label in dialog.findChildren(QtWidgets.QLabel)]
    assert texts == [MESSAGES[language]["gui.save_failed"]]
    assert dialog.close_btn.text() == MESSAGES[language]["gui.close"]
    assert window.save_btn.text() == MESSAGES[language]["gui.save_report"]  # no "Saved ✓"
    dialog.close_btn.click()
    assert _dialogs(window) == []


@pytest.mark.parametrize("answer", [QtWidgets.QDialog.DialogCode.Accepted, QtWidgets.QDialog.DialogCode.Rejected])
def test_the_file_window_offers_a_dated_text_file(window, monkeypatch, tmp_path, answer):
    made = []

    class FileDialog:
        """In place of Qt's, which writes the folder into this computer's settings when it is destroyed, shown or not."""

        AcceptMode = gui.QFileDialog.AcceptMode

        def __init__(self, parent, title, folder, filters) -> None:
            self.given, self.set, self.name, self.gone = (parent, title, folder, filters), {}, "", False
            made.append(self)

        def setAcceptMode(self, mode) -> None:
            self.set["mode"] = mode

        def setDefaultSuffix(self, suffix) -> None:
            self.set["suffix"] = suffix

        def selectFile(self, name) -> None:
            self.name = name

        def exec(self) -> int:
            return answer.value

        def selectedFiles(self) -> list[str]:
            return [str(tmp_path / self.name)]

        def deleteLater(self) -> None:
            self.gone = True

    monkeypatch.setattr(gui, "QFileDialog", FileDialog)
    monkeypatch.setattr(gui.QStandardPaths, "writableLocation", lambda where: str(tmp_path))
    chosen = window._ask_for_file()
    (dialog,) = made
    assert dialog.given == (window, HY["gui.save_report"], str(tmp_path), f"{HY['gui.text_files']} (*.txt)")
    assert dialog.set == {"mode": FileDialog.AcceptMode.AcceptSave, "suffix": "txt"} and dialog.gone
    assert re.fullmatch(rf"{APP_NAME}-\d{{4}}-\d\d-\d\d-\d{{4}}\.txt", dialog.name)
    assert chosen == (tmp_path / dialog.name if answer.value else None)


def _when_a_window_opens(act) -> list:
    """Calls `act(it)` once a modal window waits for the player, and closes one that is still open then: left open, it would
    never return. Gives the list its answer goes to."""
    seen = []

    def run() -> None:
        opened = QtWidgets.QApplication.activeModalWidget()
        try:
            seen.append(act(opened))
        finally:
            if opened.isVisible():
                opened.reject()

    QTimer.singleShot(0, run)
    return seen


@on_linux
def test_qts_own_file_window_saves_the_report_and_asks_before_it_replaces_one(window, net, config, monkeypatch, tmp_path):
    """Where the desktop has no file window of its own, Qt draws one, in our colours."""
    folder = tmp_path / "Documents"
    folder.mkdir()
    monkeypatch.setattr(gui.QStandardPaths, "writableLocation", lambda where: str(folder))
    _run(window)
    _switch(window, "en")
    file = folder / "report.txt"
    text = b"\xef\xbb\xbf" + window._report().encode()
    answers = []

    def save(dialog: QtWidgets.QFileDialog) -> tuple:
        name = dialog.findChild(QtWidgets.QLineEdit, "fileNameEdit")
        offered, dark = name.text(), dialog.grab().toImage().pixelColor(2, 2).lightness() < 60
        name.setText("report")  # without an ending: the window adds it, and only then looks for a file of that name
        question = _when_a_window_opens(answer) if file.exists() else []
        dialog.findChild(QtWidgets.QDialogButtonBox).button(QtWidgets.QDialogButtonBox.StandardButton.Save).click()
        answers.extend(question)
        return type(dialog), dialog.windowTitle(), dialog.directory().path(), offered, dark

    def answer(box: QtWidgets.QMessageBox) -> bool:
        box.button(box.StandardButton.No).click()
        return "report.txt" in box.text()

    seen = _when_a_window_opens(save)
    window.save_btn.click()
    ((kind, title, where, offered, dark),) = seen
    assert (kind, title, where, dark) == (QtWidgets.QFileDialog, EN["gui.save_report"], str(folder), True)
    assert re.fullmatch(rf"{APP_NAME}-\d{{4}}-\d\d-\d\d-\d{{4}}\.txt", offered)
    assert file.read_bytes() == text and answers == []
    assert window.save_btn.text() == f"{EN['gui.saved']} ✓"

    file.write_bytes(b"another")
    seen = _when_a_window_opens(save)
    window.save_btn.click()
    assert len(seen) == 1 and answers == [True]  # it asked about report.txt, and the player said no
    assert file.read_bytes() == b"another" and [each.name for each in folder.iterdir()] == ["report.txt"]


# --- the About window (WL-171) --------------------------------------------------------------------

_msix_spec = importlib.util.spec_from_file_location(
    "make_msix_for_about", Path(__file__).parents[1] / "packaging" / "windows" / "make_msix.py"
)
make_msix = importlib.util.module_from_spec(_msix_spec)
sys.modules[_msix_spec.name] = make_msix  # its dataclasses look themselves up there
_msix_spec.loader.exec_module(make_msix)


def _about(win: gui.MainWindow) -> gui.AboutDialog:
    _show(win)
    win.about_btn.click()
    QCoreApplication.processEvents()
    (dialog,) = _dialogs(win)
    return dialog


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_about_says_the_version_the_license_and_the_parts(window, language):
    _switch(window, language)
    assert window.about_btn.text() == MESSAGES[language]["gui.about"]
    dialog = _about(window)
    labels = [label for label in dialog.findChildren(QtWidgets.QLabel)]
    texts = [label.text() for label in labels]
    assert dialog.windowTitle() == MESSAGES[language]["gui.about"]
    assert texts[0] == f"{APP_NAME} {gui.__version__}"
    assert texts[1] == MESSAGES[language]["gui.about.license"] and "PolyForm Noncommercial License 1.0.0" in texts[1]
    assert texts[2] == MESSAGES[language]["gui.about.parts"]
    assert texts[3:] == [f"{part} · {license_name}" for part, license_name in gui.open_source_parts()]
    assert all(re.search(r" \d+\.\d+\.\d+ · ", text) for text in texts[3:])  # each says its version
    assert language == "hy" or not [text for text in texts if ARMENIAN.search(text)]
    assert {label.textFormat() for label in labels} == {Qt.TextFormat.PlainText}
    assert all(label.height() >= label.heightForWidth(label.width()) for label in labels if label.wordWrap())
    buttons = [button for button in dialog.findChildren(QtWidgets.QPushButton) if button.isVisible()]
    assert all(button.width() >= button.sizeHint().width() for button in buttons)
    assert [b.text() for b in (dialog.github_btn, dialog.sponsor_btn, dialog.close_btn)] == [
        "GitHub", MESSAGES[language]["gui.about.sponsor"], MESSAGES[language]["gui.close"]]
    assert not dialog.close_btn.keyboard  # opened with the mouse: no ring yet
    QTest.keyClick(dialog, Qt.Key.Key_Return)
    assert _dialogs(window) == [] and not window.running  # Enter closed it, and started nothing behind it


def test_about_opens_the_projects_pages(window, monkeypatch):
    opened = []
    monkeypatch.setattr(gui.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    dialog = _about(window)
    dialog.github_btn.click()
    dialog.sponsor_btn.click()
    assert opened == ["https://github.com/cholakhyanerik/wholagged", "https://github.com/sponsors/cholakhyanerik"]


def test_about_opens_the_license_texts_only_where_the_package_has_them(window, monkeypatch, tmp_path):
    assert _about(window).licenses_btn.isHidden()  # not the Windows build
    _dialogs(window)[0].accept()
    program = tmp_path / "a folder" / "wholagged.exe"
    program.parent.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(program))
    assert gui._licenses_folder() is None  # PyInstaller's folder before make_msix.py
    (program.parent / "licenses").mkdir()
    opened = []
    monkeypatch.setattr(gui.QDesktopServices, "openUrl", lambda url: opened.append(Path(url.toLocalFile())))
    button = _about(window).licenses_btn
    assert button.isVisible() and button.text() == HY["gui.about.license_texts"]
    button.click()
    assert opened == [program.parent / "licenses"]


def test_about_names_every_open_source_part_the_windows_build_carries(monkeypatch):
    own_or_not_open = {APP_NAME, "Microsoft Visual C++ Runtime"}
    inside_another = {"Shiboken"}  # Qt for Python's own generator, under the same license
    carried = {part.name for part in make_msix.COMPONENTS.values()} - own_or_not_open - inside_another

    def named() -> set[str]:
        return {re.sub(r" \d[\w.]*$", "", part) for part, _ in gui.open_source_parts()}

    assert named() == carried - {"libffi", "PyInstaller"}  # installed with uv: Python brings what it needs
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert named() == carried


# --- a verdict that can't be made (WL-171) --------------------------------------------------------


@pytest.fixture
def broken_rule(monkeypatch) -> None:
    def decide(results, screen, game):
        raise KeyError("a bug in a rule")

    monkeypatch.setattr(gui, "decide", decide)


def test_the_worker_ends_the_run_when_no_verdict_can_be_made(net, broken_rule, capsys):
    worker, got = gui.CheckWorker(), []
    worker.all_done.connect(lambda results, made: got.append((list(results), made)))
    worker.run()
    assert got == [(KEYS, None)]
    assert "a bug in a rule" in capsys.readouterr().err  # not dropped silently


def test_the_worker_ends_the_run_in_a_program_without_a_console_too(net, broken_rule, monkeypatch):
    worker, got = gui.CheckWorker(), []
    worker.all_done.connect(lambda results, made: got.append(made))
    monkeypatch.setattr(sys, "stderr", None)
    monkeypatch.setattr(sys, "stdout", None)
    worker.run()
    assert got == [None]


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_without_a_verdict_the_results_the_report_and_the_button_stay(window, net, language):
    net.loss_every = 3
    results = checks.run_checks()
    _finish(window, results, None)
    _switch(window, language)
    texts, card = MESSAGES[language], window.verdict_card
    assert not window.running and window.run_btn.isEnabled() and window.run_btn.text() == texts["gui.run_again"]
    assert window.status_lbl.text() == texts["gui.ready"] and window.ring.texts() == ["7/7", texts["gui.ready"]]
    assert [window.rows[key].summary.text() for key in KEYS] == [i18n.render(results[key].summary) for key in KEYS]
    assert card.hint.text() == texts["gui.verdict_failed"].format(about=texts["gui.about"])
    assert texts["gui.about"] in card.hint.text()  # it names the button as the window shows it
    assert card.outcomes.isHidden() and all(chip.isHidden() for chip in card.outcome_chips.values())
    assert card.answer.isHidden() and window.route.strip.side is None
    window.copy_btn.click()
    copied = QGuiApplication.clipboard().text()
    assert all(i18n.render(result.summary) in copied for result in results.values())
    assert texts["report.verdict"] not in copied
    for size in ((1200, 860), (760, 640)):
        _show(window, *size)
        assert _cut_off(window) == [], size

    window.start()  # a new run says nothing of the old failure
    assert card.hint.text() == texts["gui.verdict_placeholder"]
    assert not card.outcomes.isHidden() and not any(chip.isHidden() for chip in card.outcome_chips.values())
    _end_run(window)
    assert window.verdict is not None and not card.answer.isHidden()


def test_a_run_that_breaks_off_ends_with_the_results_so_far(window, net, monkeypatch):
    results = checks.run_checks()
    window.start()
    with monkeypatch.context() as mp:
        mp.setattr(window.worker, "isRunning", lambda: True, raising=False)
        window._on_thread_end()  # a late signal of the run before: this one's thread goes on
        assert window.running
    first, second, *_ = checks.CHECKS
    window._on_started(first.key)
    window._on_done(results[first.key])
    window._on_started(second.key)
    window._on_thread_end()  # no `all_done` came
    assert not window.running and window.finished and window.run_btn.isEnabled() and not window.seconds.isActive()
    assert window.results == {first.key: results[first.key]} and window.rows[first.key].mark == Status.OK
    assert window.rows[second.key].mark == "" and window.verdict_card.failed
    assert window.hero.screen_btn.isEnabled() and window.copy_btn.isEnabled()


def test_a_card_that_cant_be_drawn_leaves_every_button_working(window, net, monkeypatch):
    window.start()
    results = checks.run_checks()
    monkeypatch.setattr(window.verdict_card, "show_verdict", lambda made: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        window._on_all_done(results, verdict.decide(results))
    assert not window.running and window.run_btn.isEnabled() and window.run_btn.text() == HY["gui.run_again"]
    assert window.copy_btn.isEnabled() and all(button.isEnabled() for button in window.hero.games.buttons.values())


def test_a_new_answer_tries_the_verdict_again(window, net, monkeypatch):
    _finish(window, checks.run_checks(), None)
    window.hero.choose(Screen.LAG)
    assert window.verdict.explanation.key == "verdict.pc.explanation_lag"
    with monkeypatch.context() as mp:
        mp.setattr(gui, "decide", lambda *args: 1 / 0)
        window.hero.choose(None)  # and a rule that breaks now doesn't leave the old answer's verdict
    assert window.verdict is None and window.verdict_card.failed and window.copy_btn.isEnabled()


# The Store screenshots' texts (WL-130): make_screenshots._texts() lists this window's texts by hand, and the committed
# .txt files are checked against it on every runner (test_store_listing.py). Here it is checked against the window.
_shots_spec = importlib.util.spec_from_file_location(
    "make_screenshots", Path(__file__).parents[1] / "packaging" / "store" / "make_screenshots.py"
)
shots = importlib.util.module_from_spec(_shots_spec)
_shots_spec.loader.exec_module(shots)


@pytest.mark.parametrize("language", i18n.LANGUAGES)
@pytest.mark.parametrize("scenario", shots.SCENARIOS)
def test_the_store_screenshot_texts_are_what_the_window_shows(window, monkeypatch, language, scenario):
    """A label the window gained, lost or took from another key fails here, not only when the script runs."""
    _switch(window, language)
    game = shots.SCENARIOS[scenario].game
    window.hero.choose_game(game)
    results, made = shots._run(monkeypatch, shots.SCENARIOS[scenario])
    _finish(window, results, made)
    assert Counter(shots._widget_texts(window)) == Counter(shots._texts(game, results, made))


# --- the Dark Glass design (WL-142) ---------------------------------------------------------------


def test_no_label_reads_markup_and_spare_advice_is_hidden_and_empty(window):
    tips = [f"<b>{n}</b>" for n in range(1, 8)]  # as Valve's answer could put into a text
    window._on_all_done({}, Verdict(Side.ISP, "<h1>h</h1>", "<i>e</i>", tips))
    assert [row.text.text() for row in window.verdict_card.advice] == tips
    window._on_all_done({}, Verdict(Side.PC, "h", "e", tips[:2]))
    rows = window.verdict_card.advice
    assert [row.number.text() for row in rows] == list("1234567")
    assert [(row.isHidden(), row.text.text()) for row in rows] == [(False, tips[0]), (False, tips[1])] + [(True, "")] * 5
    formats = {label.textFormat() for label in window.findChildren(QtWidgets.QLabel)}
    assert formats == {Qt.TextFormat.PlainText}


# The ring


def test_ring_counts_the_finished_checks_and_marks_the_running_one(window, net):
    net.internet = False  # ok, fail, then skipped checks
    results = checks.run_checks()
    ring = window.ring
    assert (ring.marks, ring.texts()) == ([""] * 7, ["0/7"])  # before the first run: no caption

    window.start()
    for key in KEYS[:3]:
        window._on_started(key)
        window._on_done(results[key])
    assert ring.texts() == ["3/7", HY["status.running"]]
    window._on_started(KEYS[3])
    marks = [*(results[key].status for key in KEYS[:3]), "running", "", "", ""]
    assert (ring.marks, ring.texts()) == (marks, ["3/7", HY["status.running"]])  # the running one doesn't count
    assert marks[:3] == [Status.OK, Status.FAIL, Status.SKIP]
    assert window.route.strip.marks == dict(zip(KEYS, marks, strict=True))  # the route shows the same
    assert "3/7" in ring.accessibleName() and HY["gui.checks_title"] in ring.accessibleName()

    _finish(window, results, verdict.decide(results))
    assert (ring.marks, ring.texts()) == ([results[key].status for key in KEYS], ["7/7", HY["gui.ready"]])
    window.start()
    assert (ring.marks, ring.texts()) == ([""] * 7, ["0/7", HY["status.running"]])


@pytest.mark.parametrize("status", Status)
def test_row_mark_is_its_status(window, status):
    row = window.rows["dns"]
    assert row.mark == ""
    row.set_running()
    assert row.mark == "running"
    row.set_result(CheckResult("dns", status, "done"))
    assert row.mark == status and gui.MARK_COLORS[row.mark] == gui.STATUS_COLORS[status]
    assert _color(row.badge) == _color(row.state) == gui.STATUS_COLORS[status]


def test_each_ring_arc_is_painted_in_the_colour_of_its_check(window):
    marks = [Status.OK, Status.WARN, Status.FAIL, Status.SKIP, "running", "", Status.OK]
    window.ring.show_marks(marks, "")
    image = window.ring.grab().toImage()
    for i, mark in enumerate(marks):
        angle = math.radians((i + 0.5) * 360 / 7)  # the arc's middle, clockwise from 12 o'clock
        painted = image.pixelColor(int(64 + 52 * math.sin(angle)), int(64 - 52 * math.cos(angle))).name()
        if mark:
            assert painted == (gui.RUNNING if mark == "running" else gui.STATUS_COLORS[mark]), (i, mark)
        else:
            assert painted not in gui.MARK_COLORS.values(), i


# The metric tiles: what a run breaks → the tiles that aren't a plain OK, with their status
OK, WARN, SKIP = Status.OK, Status.WARN, Status.SKIP
RELAY_TILES = {"valve": "best_ms", "loss": "loss", "jitter": "jitter"}
TILE_RUNS = {
    "all-ok": ({}, {}),
    "lossy": ({"loss_every": 3}, {"loss": WARN}),
    "high-ping": ({"relay_extra_ms": 140.0}, {"valve": WARN}),
    "jittery": ({"relay_jitter_ms": 40.0}, {"jitter": WARN}),
    # The check flags the loss alone, its first problem: the ping and the jitter are bad all the same.
    "lossy-slow-jittery": ({"loss_every": 3, "relay_extra_ms": 140.0, "relay_jitter_ms": 80.0},
                           dict.fromkeys(RELAY_TILES, WARN)),
    "router-lossy": ({"router_loss_every": 4}, {"router": WARN}),
    "router-slow": ({"router_extra_ms": 60.0}, {"router": WARN}),
    "router-silent": ({"router_ok": False}, {"router": SKIP}),
    "no-router": ({"gateway": None}, {"router": SKIP}),
    "icmp-blocked": ({"relays_ok": False, "control_ok": False}, dict.fromkeys(RELAY_TILES, SKIP)),
    "no-route-to-relays": ({"relays_ok": False}, dict.fromkeys(RELAY_TILES, WARN)),  # a warning without numbers
    "no-internet": ({"internet": False}, dict.fromkeys(RELAY_TILES, SKIP)),
}
NO_NUMBERS = {"router-silent", "no-router", "icmp-blocked", "no-route-to-relays", "no-internet"}


@pytest.mark.parametrize("run", TILE_RUNS)
def test_tiles_show_what_the_checks_measured(window, net, run):
    knobs, odd = TILE_RUNS[run]
    for knob, value in knobs.items():
        setattr(net, knob, value)
    results = checks.run_checks()
    relays = results["relays"].data
    expected = {"router": (gui.NO_VALUE, OK), **dict.fromkeys(RELAY_TILES, (gui.NO_VALUE, OK))}
    if results["gateway"].latency_ms is not None:
        expected["router"] = (checks.fmt_ms(results["gateway"].latency_ms), OK)
    if "best_ms" in relays:
        expected |= {"valve": (checks.fmt_ms(relays["best_ms"]), OK), "loss": (f"{relays['loss']:.0f}%", OK),
                     "jitter": (checks.fmt_ms(relays["jitter"]), OK)}
    expected |= {tile: (expected[tile][0], status) for tile, status in odd.items()}
    assert gui.metrics(results) == expected
    empty = {tile for tile, (value, _) in expected.items() if value == "—"}
    assert empty == (set(odd) if run in NO_NUMBERS else set())

    _finish(window, results, verdict.decide(results))
    for name, (value, status) in expected.items():
        tile = window.tiles.tiles[name]
        assert (tile.value.text(), tile.status) == (value, status)
        color = gui.TEXT3 if value == "—" else gui.STATUS_COLORS[WARN] if status is WARN else gui.TEXT
        assert _color(tile.value) == color, name


def test_tiles_fill_in_as_results_arrive_and_a_new_run_empties_them(window, net):
    def shown() -> list[str]:
        return [tile.value.text() for tile in window.tiles.tiles.values()]

    results = checks.run_checks()
    assert shown() == ["—"] * 4
    window.start()
    window._on_done(results["gateway"])
    assert shown() == ["2 ms", "—", "—", "—"]
    for key in KEYS[1:]:
        window._on_done(results[key])
    assert shown() == ["2 ms", "47 ms", "0%", "<1 ms"]
    window.start()
    assert shown() == ["—"] * 4
    assert all(tile.status is None for tile in window.tiles.tiles.values())


def test_catalogues_name_exactly_the_windows_zones_and_tiles():
    # The other half, without Qt, is in test_i18n.py: these keys are built at run time.
    for prefix, names in (("gui.zone.", gui.ZONES), ("gui.metric.", gui.metrics({}))):
        assert {key.removeprefix(prefix) for key in HY if key.startswith(prefix)} == set(names)


# The route
LIT = {
    Side.PC: [],  # nothing was found at fault, and a stuck login is most often Valve's GC: no zone (WL-149)
    Side.CLIENT: ["pc"],  # an outdated Dota is a cause on the PC
    Side.ROUTER: ["home"],  # only the router warns: where the first check sits, not the PC and not the rest (WL-158)
    Side.YOU: ["pc", "home"],
    Side.ISP: ["isp"],
    Side.VALVE: ["valve"],
    Side.UNCLEAR: ["isp", "valve"],
}


def test_route_has_every_check_once_in_order_and_a_highlight_for_every_side():
    assert [key for segment in gui.SEGMENTS for key in segment] == KEYS
    assert len(gui.SEGMENTS) == len(gui.ZONES) - 1
    assert LIT.keys() == gui.SIDE_COLORS.keys() == set(Side)
    assert gui.HIGHLIGHTS.keys() == set(Side) - {Side.PC}  # every side but "network fine" points somewhere


@pytest.mark.parametrize("language", MESSAGES)
def test_only_the_router_warning_is_not_called_a_fine_network_and_lights_the_home_network(window, net, language):
    # Rule 11 used to give Side.PC: the chip said "network is fine" beside a yellow row, and the route stayed dark (WL-158).
    net.router_loss_every = 4
    results = checks.run_checks()
    made = verdict.decide(results)
    assert made.side == Side.ROUTER
    _finish(window, results, made)
    _switch(window, language)
    messages = MESSAGES[language]
    assert window.verdict_card.chip.text() == window.route.chip.text() == messages["side.router.chip"]
    assert messages["side.router.chip"] != messages["side.pc.chip"]
    assert window.route.strip.lit_nodes() == ["home"]
    assert window.route.strip.accessibleName() == f"{messages['gui.route_title']}: {messages['side.router.chip']}"
    assert gui.SIDE_COLORS[Side.ROUTER] == gui.STATUS_COLORS[Status.WARN]  # the colour of the row that warns


@pytest.mark.parametrize("side", Side)
def test_route_lights_up_the_verdicts_side_only(window, side):
    strip, chip = window.route.strip, window.route.chip

    def dark() -> bool:
        return (strip.lit_nodes(), strip.lit_zone(), chip.isHidden(), chip.text()) == ([], None, True, "")

    assert dark()
    window._on_all_done({}, Verdict(side, "h", "e", ["a"]))
    assert strip.lit_nodes() == LIT[side]
    for size in ((1200, 860), (760, 640)):
        _show(window, *size)
        for language, messages in MESSAGES.items():  # the zone is as wide as its names
            _switch(window, language)
            zone = strip.lit_zone()
            if LIT[side]:
                centers = {name: QPointF(strip.node_x(i), strip.NODE_Y) for i, name in enumerate(gui.ZONES)}
                assert [name for name, center in centers.items() if zone.contains(center)] == LIT[side]
                assert QRectF(strip.rect()).contains(zone), (size, language)
            else:
                assert zone is None
            assert chip.isVisible() and chip.text() == messages[f"side.{side}.chip"]
            assert strip.accessibleName() == f"{messages['gui.route_title']}: {messages[f'side.{side}.chip']}"
    window.start()
    assert dark() and strip.accessibleName() == EN["gui.route_title"]


# The verdict's placeholder


@pytest.mark.parametrize("ran_before", [False, True], ids=["first-start", "second-run"])
def test_verdict_card_shows_the_placeholder_until_there_is_a_verdict(window, net, ran_before):
    _show(window)
    card = window.verdict_card
    if ran_before:
        _run(window)
        assert card.answer.isVisible() and card.chip.isVisible() and not card.placeholder.isVisible()
        assert card.copy_btn.isEnabled()
        window.start()
    for language, messages in MESSAGES.items():
        _switch(window, language)
        assert card.isVisible() and card.placeholder.isVisible()
        assert card.answer.isHidden() and card.chip.isHidden()
        assert (card.hint.text(), card.outcomes.text()) == (messages["gui.verdict_placeholder"], messages["gui.outcomes"])
        assert {side: chip.text() for side, chip in card.outcome_chips.items()} == {
            side: messages[f"side.{side}.chip"] for side in (Side.YOU, Side.ISP, Side.VALVE, Side.PC)
        }
        assert all(chip.isVisible() for chip in card.outcome_chips.values())
        enabled = [button.isEnabled() for button in (card.copy_btn, card.steamstat_btn, card.isdown_btn)]
        assert enabled == [False, True, True]


# The layout


def test_window_opens_at_its_size_in_two_columns(window):
    assert (window.size(), window.minimumSize()) == (QSize(1200, 860), QSize(760, 640))
    assert window.narrow is False


@pytest.mark.parametrize(("width", "narrow"), [(1040, False), (1039, True)])
def test_one_column_starts_just_below_1040(window, width, narrow):
    _show(window, width)
    assert window.narrow is narrow


def test_narrow_window_moves_the_verdict_after_the_hero_and_back(window, net):
    net.loss_every = 3
    made = _run(window)
    _show(window)
    card, tiles = window.verdict_card, list(window.tiles.tiles.values())
    before = window.findChildren(QtWidgets.QWidget)

    def rows_and_columns() -> tuple[int, int]:
        return len({tile.y() for tile in tiles}), len({tile.x() for tile in tiles})

    def wide() -> bool:
        return (window.narrow, card.width(), window.column.indexOf(card), window.side_column.indexOf(card),
                card.scroll_area.isVisible(), card.body.isVisible(), rows_and_columns()) == (False, 400, -1, 0, True, True, (1, 4))

    assert wide()
    _show(window, 1000)
    assert window.narrow and window.side_column.count() == 0
    assert (window.column.indexOf(window.hero), window.column.indexOf(card)) == (0, 1)
    assert window.hero.geometry().bottom() < card.y() < window.tiles.y()
    assert card.width() == window.hero.width()
    assert card.scroll_area.isHidden() and card.body.isVisible()
    assert rows_and_columns() == (2, 2)

    _switch(window, "en")
    _show(window)
    assert wide()
    assert set(window.findChildren(QtWidgets.QWidget)) == set(before)  # the same widgets moved, none made again
    assert card.verdict is made and card.headline.isVisible()
    assert card.headline.text() == i18n.render(made.headline) and _armenian(window) == []


def _cut_off(win: gui.MainWindow) -> list[tuple]:
    """The visible labels and buttons that are smaller than their text, or that stick out of their parent."""
    found = []
    for widget in [*win.findChildren(QtWidgets.QLabel), *win.findChildren(QtWidgets.QPushButton)]:
        if not widget.isVisible() or not widget.text():
            continue
        need = widget.sizeHint()
        if widget.hasHeightForWidth():  # wrapped: any width, if it is high enough for it
            need = QSize(widget.minimumSizeHint().width(), widget.heightForWidth(widget.width()))
        if widget is win.hero.screen_title:
            # Its width is fixed, for one line or for two, and Qt remembers `minimumSizeHint()` from the one before. So the
            # words are measured: a word too long for the line makes the text wider than the label.
            room = widget.contentsRect().size()
            need = widget.size() - room + widget.fontMetrics().boundingRect(
                0, 0, room.width(), 10_000, int(Qt.TextFlag.TextWordWrap), widget.text()).size()
        if need.boundedTo(widget.size()) != need or not widget.parentWidget().rect().contains(widget.geometry()):
            found.append((widget.text(), widget.geometry().getRect(), need.toTuple()))
    return found


FINISHED = {
    "idle": {},
    "home-network-problem": {"loss_every": 3, "router_loss_every": 4},  # the longest texts, two rows of details open
    "only-the-router-warns": {"router_loss_every": 4},  # rule 11: the longest chip, in Armenian (WL-158)
}


@pytest.mark.parametrize("knobs", FINISHED.values(), ids=FINISHED.keys())
@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_nothing_is_cut_off_at_any_size(window, net, language, knobs):
    _switch(window, language)
    if knobs:
        for name, value in knobs.items():
            setattr(net, name, value)
        _run(window)
    strip, ring = window.route.strip, window.ring
    bold = QFontMetricsF(gui._font(strip.font(), 9, gui.SEMIBOLD))
    half = [bold.horizontalAdvance(name) / 2 for name in strip.names]
    for size in ((1200, 860), (1040, 700), (760, 640)):
        _show(window, *size)
        assert window.size() == QSize(*size)
        assert _cut_off(window) == [], size
        for scroll in (window.scroll_area, window.verdict_card.scroll_area):  # no sideways scrolling, so nothing may need it
            assert scroll.isHidden() or scroll.widget().width() <= scroll.viewport().width(), size
        # The painted names: inside the strip, none over the next one
        edges = [(strip.node_x(i) - half[i], strip.node_x(i) + half[i]) for i in range(len(half))]
        assert edges[0][0] >= 0 and edges[-1][1] <= strip.width(), size
        assert all(left[1] < right[0] for left, right in pairwise(edges)), size
    # The ring's caption, 16 px below the centre, stays between the arcs' inner edges
    caption = QFontMetricsF(gui._font(ring.font(), 8, gui.MEDIUM))
    room = 2 * math.sqrt((ring.RADIUS - ring.WIDTH / 2) ** 2 - (16 + caption.height() / 2) ** 2)
    for key in ("status.running", "gui.ready"):
        assert caption.horizontalAdvance(i18n.t(key)) <= room, key


@pytest.mark.parametrize(("height", "fits"), [(15, True), (30, True), (32, True), (45, False), (48, False)])
def test_two_lines_may_be_a_few_pixels_higher_than_twice_the_line_spacing(height, fits):
    """DejaVu Sans at 9.5 pt: 32 px for two lines, 15 from one to the next. Taken for three lines, the question stayed on one
    and the answer beside it was cut."""
    metrics = SimpleNamespace(boundingRect=lambda *_: QSize(100, height), lineSpacing=lambda: 15)
    assert gui._in_two_lines(metrics, "What does Dota show?", 100) is fits
    assert not gui._in_two_lines(metrics, "What does Dota show?", 99)  # a word wider than the line


def test_a_wide_system_font_is_drawn_smaller_and_windows_own_never(qapp):
    """The layout tests here show the rest: on Linux they run with whatever font the system has."""
    base = QtWidgets.QLabel().font()
    widths = {code: QFontMetricsF(gui._font(base, 100)).horizontalAdvance(name) for code, name in LANGUAGE_NAMES.items()}
    assert widths.keys() == gui.SEGOE_WIDTHS.keys()
    if SEGOE_UI:
        assert gui._fitting(base.family()) == 1
        assert widths == pytest.approx(gui.SEGOE_WIDTHS, rel=0.05)  # Windows 10 has the older Segoe UI
    else:
        assert 0.5 < gui._fitting(base.family()) <= 1
        assert all(widths[code] <= room * 1.03 for code, room in gui.SEGOE_WIDTHS.items())  # each letter is whole pixels


WIDTHS = (1200, 1093, 1040, 760)  # as a player narrows the window: two columns, their narrowest (1040), one column
# The answers too long for the narrowest two columns, even beside a wrapped question. The rest is always whole. With
# Windows' font: which ones fit is up to the font, and a Linux has its own.
LONG_ANSWERS = {(CS2, Screen.SEARCHING), (DEADLOCK, Screen.LOGGING_IN)}


@pytest.fixture
def fits(monkeypatch) -> list[int]:
    """The card's width at each `_fit_choice()`. The question's width once came from its layout's, which follows it: at
    some widths the card changed size for ever, until Qt overflowed the stack and took the app with it. Past 20 calls
    since the last `clear()` it is going round in circles: stopped here, a test fails instead of the whole run dying."""
    fit, calls = gui.HeroCard._fit_choice, []

    def counted(hero) -> None:
        calls.append(hero.width())
        if len(calls) <= 20:
            fit(hero)

    monkeypatch.setattr(gui.HeroCard, "_fit_choice", counted)
    return calls


def _every_answer(win: gui.MainWindow):
    """Chooses each game's answers in turn, all in one window: a new one for each would take most of the time."""
    for game in GAMES.values():
        _pick(win, game)
        for screen in (None, *game.screens):
            win.hero.choose(screen)
            yield game, screen


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_no_games_words_push_anything_out_of_the_window(window, net, fits, language):
    # The longest answer once made the hero wider than the scroll area from 1040 px up: its right side was cut off.
    _switch(window, language)
    button = window.hero.screen_btn
    for game, screen in _every_answer(window):
        if screen is None:
            _run(window)  # the verdict's texts are the game's own too, and follow the answer
        for width in WIDTHS:
            fits.clear()
            _show(window, width, 700)
            case = (game.id, screen, width)
            assert window.width() == width
            assert window.scroll_area.widget().width() <= window.scroll_area.viewport().width(), case
            assert button.parentWidget().rect().contains(button.geometry()), case
            # The answer's button alone may be narrower than its text: it paints a shortened one (the next test).
            assert [cut for cut in _cut_off(window) if cut[0] != button.text()] == [], case


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_only_a_long_answer_is_shortened_and_only_after_its_question_wrapped(window, fits, language):
    _switch(window, language)
    question, button = window.hero.screen_title, window.hero.screen_btn

    def lines() -> int:
        return round(question.heightForWidth(question.width()) / question.fontMetrics().height())

    for game, screen in _every_answer(window):
        whole = window.hero.screen_actions[screen].text()
        for width in WIDTHS:
            fits.clear()
            _show(window, width, 700)
            case, shown = (game.id, screen, width), button.shown_text()
            assert button.text() == whole, case  # what a screen reader and the tests get
            assert button.accessibleName() == f"{question.text()} {whole}", case
            if shown != whole:
                assert shown.endswith("…") and whole.startswith(shown[:-1]), case
                assert lines() == 2, case  # the question gives up its one line first
            if not SEGOE_UI:
                continue
            if shown != whole:
                assert (game, screen) in LONG_ANSWERS and width in (1093, 1040), case  # up to about 1130
            elif width == 1040:
                assert (game, screen) not in LONG_ANSWERS, case
            if width == 1200:
                assert lines() == 1, case  # free space beside it: "What does Dota show?" needs no second line


def test_dragging_the_window_narrower_and_wider_settles_at_every_width(window, fits):
    _switch(window, "en")
    for game, screen in sorted(LONG_ANSWERS, key=lambda answer: answer[0].id):
        _pick(window, game)
        window.hero.choose(screen)
        for width in (*range(1240, 759, -8), *range(760, 1241, 8)):
            fits.clear()
            _show(window, width, 700)
            assert len(fits) <= 3, (game.id, width)


# The background, the focus, the screen and the title bar


def test_backdrop_is_drawn_once_for_a_size_and_nothing_uses_an_effect(window, net):
    _show(window)
    backdrop = window.centralWidget()
    drawn = backdrop.cache
    assert drawn.size() == QSize(1200, 860)
    _run(window)
    _switch(window, "en")
    for _ in range(3):
        backdrop.repaint()
    assert backdrop.cache is drawn
    _show(window, 1100, 800)
    assert backdrop.cache is not drawn and backdrop.cache.size() == QSize(1100, 800)
    assert [w for w in window.findChildren(QtWidgets.QWidget) if w.graphicsEffect()] == []


def test_main_button_has_the_focus_first_and_gets_it_back_after_a_run(window, net):
    _show(window)
    assert window.run_btn.hasFocus() and not window.run_btn.keyboard  # focused, but no ring yet
    results = checks.run_checks()
    window.run_btn.click()
    assert window.focusWidget() is window.centralWidget()  # the background's, not the next button's
    window._on_all_done(results, verdict.decide(results))
    assert window.run_btn.hasFocus()
    window.run_btn.click()
    window.isdown_btn.setFocus()  # the user moved on during the run
    window._on_all_done(results, verdict.decide(results))
    assert window.isdown_btn.hasFocus()


def test_focus_stays_off_the_language_buttons_when_the_user_comes_back_mid_run(window, net, qapp):
    """With no focus at all, Qt would give it to the first language on the way back, and Space would switch the language (review)."""
    _show(window)
    results = checks.run_checks()
    window.run_btn.click()
    other = QtWidgets.QWidget()
    other.show()
    for win in (other, window):  # Alt+Tab away and back
        win.activateWindow()
        qapp.processEvents()
        assert qapp.activeWindow() is win
    assert not any(button.hasFocus() for button in window.lang_buttons.values())
    window._on_all_done(results, verdict.decide(results))
    assert window.run_btn.hasFocus()
    other.deleteLater()


def test_focus_leaves_the_verdicts_scroll_area_when_one_column_hides_it(window, net):
    _run(window)
    _show(window, 1200, 640)
    window.verdict_card.scroll_area.setFocus()
    _show(window, 900, 640)
    assert window.focusWidget() is window.scroll_area


def test_focus_ring_is_for_the_keyboard_only(window):
    _show(window)
    russian, english = window.lang_buttons["ru"], window.lang_buttons["en"]
    QTest.mouseClick(russian, Qt.MouseButton.LeftButton)
    assert russian.hasFocus() and not russian.keyboard
    QTest.keyClick(russian, Qt.Key.Key_Right)  # an exclusive group: the arrows choose, Tab leaves it
    assert english.hasFocus() and english.keyboard and i18n.get_language() == "en"
    QTest.keyClick(english, Qt.Key.Key_Tab)
    dota = window.hero.games.buttons["dota2"]
    assert dota.hasFocus() and dota.keyboard  # the game selector: one stop, on the chosen game
    QTest.keyClick(dota, Qt.Key.Key_Tab)
    assert window.hero.screen_btn.hasFocus() and window.hero.screen_btn.keyboard  # the optional answer, above it
    QTest.keyClick(window.hero.screen_btn, Qt.Key.Key_Tab)
    assert window.run_btn.hasFocus() and window.run_btn.keyboard
    QTest.mousePress(window.run_btn, Qt.MouseButton.LeftButton)
    assert window.run_btn.hasFocus() and not window.run_btn.keyboard


@pytest.mark.parametrize("width", [1200, 1000])
def test_tab_goes_from_the_main_button_to_what_comes_next_on_the_screen(window, net, width):
    _run(window)
    _show(window, width)
    assert window.run_btn.hasFocus()  # it keeps the focus when the cards move
    QTest.keyClick(window.run_btn, Qt.Key.Key_Tab)
    assert window.focusWidget() is (window.copy_btn if window.narrow else window.rows["gateway"].toggle)


@pytest.mark.parametrize(
    ("screen", "size", "minimum"),
    [
        ((1920, 1040), (1200, 860), (760, 640)),
        ((1536, 824), (1200, 784), (760, 640)),  # 1920 x 1080 at 125 %: 40 px are the title bar's
        ((700, 500), (700, 460), (700, 460)),
    ],
)
def test_window_fits_a_small_screen(window, monkeypatch, screen, size, minimum):
    monkeypatch.setattr(window, "screen", lambda: SimpleNamespace(availableSize=lambda: QSize(*screen)))
    gui._fit_to_screen(window)
    assert (window.size(), window.minimumSize()) == (QSize(*size), QSize(*minimum))


def _fake_dwmapi(monkeypatch, dwmapi) -> list[tuple[str, int | None]]:
    """Make `ctypes.WinDLL` give `dwmapi`, or raise it. Returns the (name, winmode) of every DLL load."""
    loads = []

    def fake_windll(name, winmode=None):
        loads.append((name, winmode))
        if isinstance(dwmapi, Exception):
            raise dwmapi
        return dwmapi

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "WinDLL", fake_windll, raising=False)  # only Windows has it
    return loads


def test_title_bar_is_asked_to_be_dark(window, monkeypatch):
    calls = []

    def set_attribute(hwnd, attribute, value, size):
        calls.append((hwnd, attribute, type(value._obj), value._obj.value, size))
        return 0

    loads = _fake_dwmapi(monkeypatch, SimpleNamespace(DwmSetWindowAttribute=set_attribute))
    gui._dark_title_bar(window)
    assert loads == [("dwmapi", 0x800)]  # LOAD_LIBRARY_SEARCH_SYSTEM32
    assert calls == [(window.winId(), 20, wintypes.BOOL, 1, ctypes.sizeof(wintypes.BOOL))]  # DWMWA_USE_IMMERSIVE_DARK_MODE = TRUE
    assert set_attribute.argtypes == [wintypes.HWND, wintypes.DWORD, wintypes.LPCVOID, wintypes.DWORD]


@pytest.mark.parametrize("dwmapi", [OSError(126, "not found"), SimpleNamespace()], ids=["no-dll", "no-export"])
def test_title_bar_stays_light_where_windows_cannot_make_it_dark(window, monkeypatch, dwmapi):
    loads = _fake_dwmapi(monkeypatch, dwmapi)
    gui._dark_title_bar(window)  # no exception
    assert len(loads) == 1


@pytest.mark.parametrize(("system", "calls"), [("darwin", 1), ("win32", 0), ("linux", 0)])
def test_on_a_mac_qt_does_not_ask_for_the_generic_icon(qapp, monkeypatch, recwarn, system, calls):
    """Its question froze the window for good on an Intel Mac with macOS 26, at the first focus (WL-174)."""
    monkeypatch.setattr(sys, "platform", system)
    heard = []
    qapp.focusWindowChanged.connect(heard.append)
    try:
        gui._leave_the_dock_icon_alone(qapp)
        qapp.focusWindowChanged.emit(None)
        assert len(heard) == 1 - calls
        gui._leave_the_dock_icon_alone(qapp)  # nobody listens any more: PySide would warn in the player's terminal
        assert not recwarn.list
    finally:
        if not calls:
            qapp.focusWindowChanged.disconnect(heard.append)


def test_a_macs_title_bar_is_dark_too(window, monkeypatch):
    asked = []
    loads = _fake_dwmapi(monkeypatch, AssertionError("loaded"))
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(gui.QGuiApplication, "styleHints", lambda: SimpleNamespace(setColorScheme=asked.append))
    gui._dark_title_bar(window)
    assert asked == [Qt.ColorScheme.Dark] and loads == []


def test_title_bar_is_left_alone_on_linux(window, monkeypatch):
    loads = _fake_dwmapi(monkeypatch, AssertionError("loaded"))
    monkeypatch.setattr(sys, "platform", "linux")
    gui._dark_title_bar(window)
    assert loads == []

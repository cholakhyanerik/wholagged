"""The window's language switcher (WL-32), on a real `MainWindow` on Qt's offscreen platform.

The checks run on FakeNet in the test's thread and their results are handed to the window's slots, as the
worker's signals would: no thread and no network. Windows only for now: on the Linux runner Qt needs system
libraries (`libegl1`, `libxkbcommon0`) that CI doesn't install yet (WL-92).
"""

from __future__ import annotations

import importlib.util
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

if sys.platform != "win32":
    pytest.skip("Qt's system libraries aren't on the Linux runner yet (WL-92)", allow_module_level=True)

QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from PySide6.QtGui import QGuiApplication

from wholagged import APP_NAME, checks, gui, i18n, verdict
from wholagged.locales import LANGUAGE_LABELS, LANGUAGE_NAMES
from wholagged.locales.en import MESSAGES as EN
from wholagged.locales.hy import MESSAGES as HY
from wholagged.models import Status

from fakes import FakeNet

ARMENIAN = re.compile(r"[Ա-և]")


@pytest.fixture(scope="module")
def qapp():
    # The platform as an argument, not QT_QPA_PLATFORM: the environment of the other tests stays as it was.
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication(["pytest", "-platform", "offscreen"])


@pytest.fixture(autouse=True)
def _isolated_i18n_state(monkeypatch):
    """The language is a module global: each test starts in Armenian and gets the old one back afterwards."""
    monkeypatch.setattr(i18n, "_language", i18n.DEFAULT_LANGUAGE)


@pytest.fixture
def window(qapp, monkeypatch):
    monkeypatch.setattr(gui.CheckWorker, "start", lambda self: None)  # start() sets the window up, runs nothing
    win = gui.MainWindow()
    yield win
    win.close()
    win.deleteLater()


@pytest.fixture
def net(monkeypatch):
    return FakeNet().install(monkeypatch)


def _texts(win: gui.MainWindow) -> list[str]:
    """Every label's and button's text, shown or not, but the switcher's: its names stay the same."""
    switcher = set(win.lang_buttons.values())
    labels = [label.text() for label in win.findChildren(QtWidgets.QLabel)]
    buttons = [button.text() for button in win.findChildren(QtWidgets.QPushButton) if button not in switcher]
    return [text for text in labels + buttons if text]


def _armenian(win: gui.MainWindow) -> list[str]:
    return [text for text in _texts(win) if ARMENIAN.search(text)]


def _finish(win: gui.MainWindow, results, made) -> None:
    """What the worker's signals do for a whole run: start, a row per result, then the verdict."""
    win.start()
    for spec in checks.CHECKS:
        win._on_started(spec.key)
        win._on_done(results[spec.key])
    win._on_all_done(results, made)


def _switch(win: gui.MainWindow, code: str) -> None:
    win.lang_buttons[code].click()  # through the button group, as a click does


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
    win.deleteLater()


def test_switching_before_a_run_changes_every_label(window):
    assert window.run_btn.text() == HY["gui.run"]
    _switch(window, "en")
    assert i18n.get_language() == "en"
    assert [b.isChecked() for b in window.lang_buttons.values()] == [False, False, True]
    assert window.subtitle.text() == EN["app.subtitle"]
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.run"], EN["gui.duration"])
    assert (window.copy_btn.text(), window.isdown_btn.text()) == (EN["gui.copy_report"], EN["gui.outage_reports"])
    assert window.verdict_card.advice_title.text() == EN["report.advice"]
    for i, spec in enumerate(checks.CHECKS, 1):
        row = window.rows[spec.key]
        assert row.title.text() == f"{i}. {EN[spec.title_key]}"
        assert (row.summary.text(), row.state.text()) == (EN[spec.hint_key], "")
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
        if res.details:
            assert row.details.text() == "\n".join(i18n.render(line) for line in res.details)
            is_open = res.status in (Status.WARN, Status.FAIL)  # problems stay open, the rest stays closed
            assert row.details_open() is is_open
            assert row.toggle.text() == f"{EN['gui.details']} {'▾' if is_open else '▸'}"
    card = window.verdict_card
    assert card.chip.text() == EN[f"side.{made.side}.chip"]
    assert card.headline.text() == i18n.render(made.headline)
    assert card.explanation.text() == i18n.render(made.explanation)
    assert all(gui._html(i18n.render(tip)) in card.advice.text() for tip in made.advice)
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
    assert window.verdict_card.isHidden() and window.verdict_card.verdict is None
    for spec in checks.CHECKS:
        row = window.rows[spec.key]
        assert (row.summary.text(), row.state.text(), row.details.text()) == (EN[spec.hint_key], "", "")
        assert row.toggle.isHidden()
    assert (window.run_btn.text(), window.status_lbl.text()) == (EN["gui.running"], "")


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
    results, made = shots._run(monkeypatch, shots.SCENARIOS[scenario])
    _finish(window, results, made)
    assert Counter(shots._widget_texts(window)) == Counter(shots._texts(results, made))

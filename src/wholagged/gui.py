"""PySide6 window for wholagged."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QDesktopServices, QFont, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, __version__
from .checks import CHECKS, CheckSpec, run_checks
from .i18n import LANGUAGES, get_language, render, set_language, t
from .icmp import LOAD_LIBRARY_SEARCH_SYSTEM32
from .locales import LANGUAGE_LABELS, LANGUAGE_NAMES
from .models import CheckResult, Side, Status, Verdict
from .report import build_report
from .verdict import decide

STEAMSTAT_URL = "https://steamstat.us/"
ISDOWN_URL = "https://isdown.app/status/dota-2"
# wholagged-<px>.png, made from packaging/icon/wholagged.svg by packaging/icon/make_icons.py (WL-76).
ICONS = Path(__file__).with_name("icons")

BG = "#111317"
CARD = "#1a1d23"
CARD_HI = "#21252c"
BORDER = "#2b3038"
TEXT = "#e9e7e4"
MUTED = "#8d939e"
ACCENT = "#c8402e"
RUNNING = "#58a6ff"

STATUS_COLORS = {
    Status.OK: "#3fb950",
    Status.WARN: "#d29922",
    Status.FAIL: "#f85149",
    Status.SKIP: "#6e7681",
}
# The words are `status.<status>` and `side.<side>.chip` in the catalogues.
SIDE_COLORS = {
    Side.YOU: "#f85149",
    Side.ISP: "#d29922",
    Side.VALVE: "#a371f7",
    Side.PC: "#3fb950",
    Side.UNCLEAR: "#d29922",
}

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; }}
QScrollArea {{ border: none; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 21pt; font-weight: 700; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 10.5pt; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#details {{ color: {MUTED}; font-size: 9pt; }}
QLabel#rowTitle {{ font-size: 11pt; font-weight: 600; }}
QLabel#headline {{ font-size: 15pt; font-weight: 700; }}
QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
QPushButton {{
    background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 8px 14px; font-size: 10pt;
}}
QPushButton:hover {{ border-color: #4a515c; }}
QPushButton:disabled {{ color: #5b616b; }}
QPushButton#primary {{
    background: {ACCENT}; border: none; color: white; font-weight: 700;
    font-size: 11pt; padding: 11px 22px;
}}
QPushButton#primary:hover {{ background: #d9503d; }}
QPushButton#primary:disabled {{ background: #5a2a23; color: #c9a8a2; }}
QPushButton#link {{
    background: transparent; border: none; color: {MUTED}; padding: 2px 0;
    font-size: 9pt; text-align: left;
}}
QPushButton#link:hover {{ color: {TEXT}; }}
QPushButton#lang {{ color: {MUTED}; padding: 4px 10px; font-size: 9pt; font-weight: 600; }}
QPushButton#lang:hover {{ color: {TEXT}; }}
QPushButton#lang:checked {{ color: {TEXT}; border-color: {ACCENT}; }}
QProgressBar {{
    background: {CARD}; border: none; border-radius: 3px; max-height: 6px;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
"""


def _details_label(is_open: bool) -> str:
    return f"{t('gui.details')} {'▾' if is_open else '▸'}"


def _dot(color: str) -> str:
    return f"background: {color}; border-radius: 6px; min-width: 12px; max-width: 12px; min-height: 12px; max-height: 12px;"


class CheckRow(QFrame):
    def __init__(self, spec: CheckSpec, index: int) -> None:
        super().__init__()
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.dot = QLabel()
        self.dot.setFixedSize(12, 12)
        top.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.title = QLabel()  # the texts come from retranslate(), the one place that sets them
        self.title.setObjectName("rowTitle")
        self.summary = QLabel()
        self.summary.setObjectName("muted")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)  # shows text from Valve's API: never as HTML
        self.summary.setWordWrap(True)
        text_col.addWidget(self.title)
        text_col.addWidget(self.summary)
        top.addLayout(text_col, 1)

        self.state = QLabel()
        self.state.setObjectName("muted")
        self.state.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(self.state)
        outer.addLayout(top)

        self.toggle = QPushButton()
        self.toggle.setObjectName("link")
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.clicked.connect(self._toggle_details)
        self.toggle.hide()
        self.details = QLabel()
        self.details.setObjectName("details")
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details.hide()
        detail_box = QVBoxLayout()
        detail_box.setContentsMargins(24, 0, 0, 0)
        detail_box.setSpacing(2)
        detail_box.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignLeft)
        detail_box.addWidget(self.details)
        outer.addLayout(detail_box)

        self.spec = spec
        self.index = index
        self.running = False
        self.result: CheckResult | None = None
        self.set_pending()

    def set_pending(self) -> None:
        self.running = False
        self.result = None
        self.dot.setStyleSheet(_dot("#3a3f48"))
        self.state.setStyleSheet("")
        self.toggle.hide()
        self.details.hide()
        self.details.clear()  # no last run's lines left behind, in its language, under a result without details
        self.retranslate()

    def set_running(self) -> None:
        self.running = True
        self.dot.setStyleSheet(_dot(RUNNING))
        self.state.setStyleSheet(f"color: {RUNNING};")
        self.retranslate()

    def set_result(self, res: CheckResult) -> None:
        self.running = False
        self.result = res
        color = STATUS_COLORS[res.status]
        self.dot.setStyleSheet(_dot(color))
        self.state.setStyleSheet(f"color: {color}; font-weight: 600;")
        # Open the details of problems right away.
        self.details.setVisible(bool(res.details) and res.status in (Status.WARN, Status.FAIL))
        self.toggle.setVisible(bool(res.details))
        self.retranslate()

    def retranslate(self) -> None:
        """Every text in the current language. The result may have been made in another one (a run finished
        before a switch, or one made mid-run while the user switched), so its texts go through `render()`; the
        state word and the toggle are plain `t()` words, looked up again from the status and the toggle."""
        res = self.result
        self.title.setText(f"{self.index}. {self.spec.title}")
        self.summary.setText(render(res.summary) if res else self.spec.hint)
        if res:
            self.state.setText(t(f"status.{res.status}"))
        else:
            self.state.setText(t("status.running") if self.running else "")
        if res and res.details:
            self.details.setText("\n".join(render(line) for line in res.details))
        self.toggle.setText(_details_label(self.details_open()))

    def details_open(self) -> bool:
        # isHidden(), not isVisible(): the details' own state, also while the window itself is hidden.
        return not self.details.isHidden()

    def _toggle_details(self) -> None:
        self.details.setVisible(not self.details_open())
        self.toggle.setText(_details_label(self.details_open()))


class VerdictCard(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(8)
        self.chip = QLabel()
        self.chip.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.headline = QLabel()
        self.headline.setObjectName("headline")
        self.headline.setTextFormat(Qt.TextFormat.PlainText)
        self.headline.setWordWrap(True)
        self.explanation = QLabel()
        self.explanation.setTextFormat(Qt.TextFormat.PlainText)
        self.explanation.setWordWrap(True)
        self.advice_title = QLabel()  # set by retranslate(), like every text of the card
        self.advice_title.setObjectName("rowTitle")
        self.advice = QLabel()
        self.advice.setWordWrap(True)
        self.advice.setTextFormat(Qt.TextFormat.RichText)
        for w in (self.chip, self.headline, self.explanation, self.advice_title, self.advice):
            lay.addWidget(w, 0, Qt.AlignmentFlag.AlignLeft if w is self.chip else Qt.AlignmentFlag(0))
        self.verdict: Verdict | None = None
        self.retranslate()
        self.hide()

    def show_verdict(self, verdict: Verdict) -> None:
        self.verdict = verdict
        color = SIDE_COLORS[verdict.side]
        self.setStyleSheet(
            f"QFrame#card {{ background: {CARD}; border: 2px solid {color}; border-radius: 10px; }}"
        )
        self.chip.setStyleSheet(
            f"color: {BG}; background: {color}; border-radius: 4px; padding: 3px 9px;"
            " font-size: 8.5pt; font-weight: 700;"
        )
        self.retranslate()
        self.show()

    def clear(self) -> None:
        self.verdict = None
        self.hide()

    def retranslate(self) -> None:
        """The verdict in the current language: its texts through `render()`, the chip looked up from its side."""
        self.advice_title.setText(t("report.advice"))
        verdict = self.verdict
        if verdict is None:
            return
        self.chip.setText(t(f"side.{verdict.side}.chip"))
        self.headline.setText(render(verdict.headline))
        self.explanation.setText(render(verdict.explanation))
        # Rendered first, escaped after: escaping first would hand render() a plain str, stuck in the run's language.
        items = "".join(f"<li style='margin-bottom:4px'>{_html(render(a))}</li>" for a in verdict.advice)
        self.advice.setText(f"<ol style='margin-left:-20px'>{items}</ol>")


def _html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class CheckWorker(QThread):
    check_started = Signal(str)
    check_done = Signal(object)
    all_done = Signal(object, object)

    def run(self) -> None:
        results = run_checks(
            on_start=lambda spec: self.check_started.emit(spec.key),
            on_result=self.check_done.emit,
        )
        self.all_done.emit(results, decide(results))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(760, 860)
        self.worker: CheckWorker | None = None
        self.results: dict[str, CheckResult] = {}
        self.verdict: Verdict | None = None
        self.running = False  # from start() to all_done: the worker thread may still be finishing after it
        self.current: CheckSpec | None = None  # the check that runs now, named next to the main button
        self.copied = QTimer(self)  # while active, the copy button says "Copied ✓"
        self.copied.setSingleShot(True)
        self.copied.setInterval(1600)
        self.copied.timeout.connect(self._show_copy_label)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(4)
        title = QLabel(APP_NAME)
        title.setObjectName("title")
        header.addWidget(title, 1)
        # The language switcher: each language under its own name, so a player finds theirs in any language.
        self.lang_group = QButtonGroup(self)  # exclusive: one language is chosen
        self.lang_buttons: dict[str, QPushButton] = {}
        for i, code in enumerate(LANGUAGES):
            button = QPushButton(LANGUAGE_LABELS[code])
            button.setObjectName("lang")
            button.setCheckable(True)
            button.setAccessibleName(LANGUAGE_NAMES[code])
            button.setToolTip(LANGUAGE_NAMES[code])
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.lang_group.addButton(button, i)
            self.lang_buttons[code] = button
            header.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lang_group.idClicked.connect(lambda i: self.switch_language(LANGUAGES[i]))
        self.subtitle = QLabel()
        self.subtitle.setObjectName("subtitle")
        self.subtitle.setWordWrap(True)
        lay.addLayout(header)
        lay.addWidget(self.subtitle)
        lay.addSpacing(6)

        run_row = QHBoxLayout()
        self.run_btn = QPushButton()
        self.run_btn.setObjectName("primary")
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.clicked.connect(self.start)
        run_row.addWidget(self.run_btn)
        self.status_lbl = QLabel()
        self.status_lbl.setObjectName("muted")
        run_row.addWidget(self.status_lbl, 1)
        lay.addLayout(run_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, len(CHECKS))
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        lay.addWidget(self.progress)

        self.verdict_card = VerdictCard()
        lay.addWidget(self.verdict_card)

        self.rows: dict[str, CheckRow] = {}
        for i, spec in enumerate(CHECKS, 1):
            row = CheckRow(spec, i)
            self.rows[spec.key] = row
            lay.addWidget(row)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.copy_btn = QPushButton()
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self.copy_report)
        steamstat_btn = QPushButton("steamstat.us")
        steamstat_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(STEAMSTAT_URL)))
        self.isdown_btn = QPushButton()
        self.isdown_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ISDOWN_URL)))
        for b in (self.copy_btn, steamstat_btn, self.isdown_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            footer.addWidget(b)
        footer.addStretch(1)
        version = QLabel(f"v{__version__}")
        version.setObjectName("muted")
        footer.addWidget(version)
        lay.addSpacing(4)
        lay.addLayout(footer)
        lay.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        self.setCentralWidget(scroll)
        self.retranslate()
        self.run_btn.setFocus()  # the one big action keeps the first focus, ahead of the switcher above it

    # -- language ----------------------------------------------------------- #
    def switch_language(self, code: str) -> None:
        """Show the window in another language, even mid-run: the checks go on, and what they still send is shown
        in the new language too (`render()`)."""
        if code != get_language():
            set_language(code)
            self.retranslate()

    def retranslate(self) -> None:
        """Every text in the current language: the labels with `t()`, from the window's state, and the results and
        the verdict with `render()`, by the rows and the verdict card."""
        self.lang_buttons[get_language()].setChecked(True)  # the group is exclusive: this unchecks the others
        self.subtitle.setText(t("app.subtitle"))
        self._show_run_state()
        self._show_copy_label()
        self.isdown_btn.setText(t("gui.outage_reports"))
        for row in self.rows.values():
            row.retranslate()
        self.verdict_card.retranslate()

    def _show_run_state(self) -> None:
        """The main button and the line next to it: before the first run, while one runs, after it."""
        if self.running:
            self.run_btn.setText(t("gui.running"))
            self.status_lbl.setText(f"{self.current.hint}…" if self.current else "")
        else:
            self.run_btn.setText(t("gui.run_again" if self.verdict is not None else "gui.run"))
            self.status_lbl.setText(t("gui.ready" if self.verdict is not None else "gui.duration"))

    def _show_copy_label(self) -> None:
        self.copy_btn.setText(f"{t('gui.copied')} ✓" if self.copied.isActive() else t("gui.copy_report"))

    # -- actions ------------------------------------------------------------ #
    def start(self) -> None:
        if self.worker and self.worker.isRunning():
            return
        self.results = {}
        self.verdict = None
        self.running = True
        self.current = None
        self.verdict_card.clear()
        self.copy_btn.setEnabled(False)
        for row in self.rows.values():
            row.set_pending()
        self.progress.setValue(0)
        self.run_btn.setEnabled(False)
        self._show_run_state()

        self.worker = CheckWorker(self)
        self.worker.check_started.connect(self._on_started)
        self.worker.check_done.connect(self._on_done)
        self.worker.all_done.connect(self._on_all_done)
        self.worker.start()

    def _on_started(self, key: str) -> None:
        self.rows[key].set_running()
        self.current = self.rows[key].spec
        self._show_run_state()

    def _on_done(self, res: CheckResult) -> None:
        self.results[res.key] = res
        self.rows[res.key].set_result(res)
        self.progress.setValue(len(self.results))

    def _on_all_done(self, results: dict[str, CheckResult], verdict: Verdict) -> None:
        self.results = results
        self.verdict = verdict
        self.running = False
        self.current = None
        self.verdict_card.show_verdict(verdict)
        self.copy_btn.setEnabled(True)
        self.run_btn.setEnabled(True)
        self._show_run_state()

    def copy_report(self) -> None:
        QGuiApplication.clipboard().setText(build_report(self.results, self.verdict))
        self.copied.start()  # a second copy within the 1.6 s starts it again, so the ✓ stays its full time
        self._show_copy_label()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker and self.worker.isRunning():
            self.hide()
            self.worker.wait()  # every check has a timeout, so this ends soon
        event.accept()


def app_icon() -> QIcon:
    """The title bar's, the taskbar's and Alt+Tab's icon: every size in `ICONS`, named by its size. Qt only
    checks each file's format here; it decodes a size when that size is drawn."""
    icon = QIcon()
    for path in ICONS.glob("wholagged-*.png"):
        px = path.stem.removeprefix("wholagged-")
        if px.isascii() and px.isdigit():  # a stray file must never stop the window (or show_error's box)
            icon.addFile(str(path), QSize(int(px), int(px)))
    return icon


def _own_taskbar_button() -> None:
    """Started with uvx, the program is python.exe: Windows would group the window with other Python programs
    and show Python's icon on the taskbar. An app ID of its own gives the button the window's icon.
    Not in the Windows build: its exe has the icon, and in the MSIX the package gives the app its ID (another
    one would part the window from its Start menu entry)."""
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    import ctypes
    from ctypes import wintypes

    with contextlib.suppress(AttributeError, OSError):  # an old or stripped-down Windows: Python's icon, then
        shell32 = ctypes.WinDLL("shell32", winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)
        set_app_id = shell32.SetCurrentProcessExplicitAppUserModelID
        set_app_id.argtypes = [wintypes.LPCWSTR]
        set_app_id.restype = ctypes.c_long  # HRESULT; a failure only leaves Python's icon
        set_app_id(APP_NAME)


def _application() -> QApplication:
    """The one QApplication, with the app's name and icon (the window, the message box and the taskbar)."""
    _own_taskbar_button()  # first: Windows wants the app ID set before the process makes any window
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(app_icon())
    return app


def show_error(message: str) -> None:
    """A command-line mistake, shown where a windowed program has no console (`__init__.usage_error`)."""
    _app = _application()  # kept in a name: Qt needs it alive for the box
    box = QMessageBox(QMessageBox.Icon.Warning, APP_NAME, message)
    box.setTextFormat(Qt.TextFormat.PlainText)  # it quotes what was typed: Qt would read `<b>` in it as markup
    box.exec()


def style_app(app: QApplication) -> QApplication:
    """The app's look: its font and style sheet. `run_gui()` and the Store screenshots
    (`packaging/store/make_screenshots.py`) both use it, so the screenshots show the real window."""
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    return app


def run_gui() -> int:
    app = style_app(_application())
    win = MainWindow()
    win.show()
    return app.exec()

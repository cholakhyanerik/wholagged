"""PySide6 window for wholagged. Its look, "Dark Glass", is described in .claude/rules/gui.md (Design)."""

from __future__ import annotations

import contextlib
import functools
import platform
import ssl
import sys
import time
import traceback
import warnings
from collections.abc import Callable
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from PySide6 import __version__ as PYSIDE_VERSION
from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
    qVersion,
)
from PySide6.QtGui import (
    QActionGroup,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QFocusEvent,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QFontMetricsF,
    QGuiApplication,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
    QResizeEvent,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QStylePainter,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, __version__
from .checks import (
    CHECKS,
    HIGH_PING_MS,
    JITTER_WARN_MS,
    LOSS_WARN_PCT,
    CheckSpec,
    checks_for,
    fmt_ms,
    run_checks,
)
from .games import DOTA2, GAMES, OWN_TEXTS, Game
from .i18n import LANGUAGES, get_language, render, set_language, t
from .icmp import LOAD_LIBRARY_SEARCH_SYSTEM32
from .locales import LANGUAGE_LABELS, LANGUAGE_NAMES
from .models import CheckResult, Screen, Side, Status, Verdict
from .report import build_report
from .verdict import decide

STEAMSTAT_URL = "https://steamstat.us/"
GITHUB_URL = "https://github.com/cholakhyanerik/wholagged"
SPONSORS_URL = "https://github.com/sponsors/cholakhyanerik"
# wholagged-<px>.png, made from packaging/icon/wholagged.svg by packaging/icon/make_icons.py (WL-76).
ICONS = Path(__file__).with_name("icons")
NO_VALUE = "—"
ENTER = "Enter"  # the key's name in a tooltip, the same in every language
COPY_KEYS = QKeySequence("Ctrl+Shift+C")  # on a Mac Qt makes it ⇧⌘C
DWMWA_USE_IMMERSIVE_DARK_MODE = 20

# -- design tokens (.claude/rules/gui.md, Design) ------------------------------ #
BG = "#0b0c10"
GLOW_WINE = "#7a1a3e"
GLOW_PLUM = "#3b1a63"
GLOW_EMBER = "#e5482f"
SOLID = "#16181e"  # a waiting check on the route; menus and tooltips
TEXT = "#f2efec"
TEXT2 = "#a9aeb7"
TEXT3 = "#6f7580"
ACCENT = "#f0603c"
ACCENT_TEXT = "#ff8a65"  # the advice numbers, the keyboard focus
RUNNING = "#5ab0ff"

STATUS_COLORS = {
    Status.OK: "#3fc56b",
    Status.WARN: "#f2b33d",
    Status.FAIL: "#ff5a5f",
    Status.SKIP: "#8a909b",
}
# The words are `status.<status>` and `side.<side>.chip` in the catalogues.
SIDE_COLORS = {
    Side.YOU: "#ff5a5f",
    Side.ISP: "#f2b33d",
    Side.VALVE: "#b48cff",
    Side.PC: "#3fc56b",
    Side.CLIENT: "#f2b33d",  # like the warning row it comes from
    Side.ROUTER: "#f2b33d",  # the same: the router's own row is the warning
    Side.UNCLEAR: "#f2b33d",
}
# A check's mark on the ring, the route and its row: "" (waiting), "running" or its status.
MARK_COLORS = {"running": RUNNING, **STATUS_COLORS}

WINDOW = QSize(1200, 860)
WINDOW_MIN = QSize(760, 640)
TWO_COLUMNS = 1040  # narrower than this: one column, the verdict right after the hero
MARGIN_X, MARGIN_Y = 24, 20
CARD_GAP, COLUMN_GAP = 12, 16
VERDICT_WIDTH = 400
SCROLLBAR, SCROLLBAR_GAP = 4, 8  # its width, and what it keeps from the content
MODIFIERS = (Qt.Key.Key_Alt, Qt.Key.Key_AltGr, Qt.Key.Key_Control, Qt.Key.Key_Meta, Qt.Key.Key_Shift)
CHOICE_GAP = 10  # between "What does Dota show?" and its answer
SHORTENED_WIDTH = 120  # a button that may shorten its text keeps at least this much
LINK_PAD = 6  # room for a link's focus ring: the link starts this much left of the texts around it

# The fonts' points are the design's pixels at 96 to the inch; on a Mac Qt counts 72, so the same points come out small.
FONT_SCALE = 96 / 72 if sys.platform == "darwin" else 1.0
# The sizes are made for Segoe UI, and each Linux has a font of its own (`_fitting()`). How wide Segoe draws each
# language's name at 100 pt:
ANY_FONT = sys.platform not in ("win32", "darwin")
SEGOE_WIDTHS = {"hy": 530, "ru": 487, "en": 422}
REGULAR, MEDIUM = QFont.Weight.Normal, QFont.Weight.Medium
SEMIBOLD, BOLD, EXTRABOLD = QFont.Weight.DemiBold, QFont.Weight.Bold, QFont.Weight.ExtraBold


def _color(value: str, alpha: float = 1.0) -> QColor:
    color = QColor(value)
    color.setAlphaF(alpha)
    return color


def _rgba(value: str, alpha: float) -> str:
    """The same for a style sheet."""
    c = QColor(value)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {round(alpha * 255)})"


def _white(alpha: float) -> str:
    return _rgba("#ffffff", alpha)


def _vertical(top: str, bottom: str) -> str:
    return f"qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 {top}, stop: 1 {bottom})"


# Fonts are set in code (`_set_font()`): a style sheet has no tabular digits.
STYLE = f"""
QWidget {{ color: {TEXT}; }}
QMainWindow {{ background: {BG}; }}
QDialog {{ background: {SOLID}; }}
QScrollArea {{ background: transparent; border: none; }}
QLabel {{ background: transparent; }}
QLabel#muted {{ color: {TEXT2}; }}
QLabel#faint {{ color: {TEXT3}; }}
QLabel#explanation {{ color: {_rgba(TEXT, 0.85)}; }}
QLabel#advice {{ color: {_rgba(TEXT, 0.93)}; }}
QLabel#adviceNumber {{
    color: {ACCENT_TEXT}; background: {_rgba(ACCENT, 0.18)}; border: 1px solid {_rgba(ACCENT, 0.4)};
    border-radius: 11px;
}}
QLabel#details {{
    color: {TEXT2}; background: {_rgba("#000000", 0.24)}; border: 1px solid {_white(0.04)}; border-radius: 12px;
    margin-left: {LINK_PAD}px;
}}
QFrame#glass, QFrame#verdict {{
    background: {_vertical(_white(0.075), _white(0.035))}; border: 1px solid {_white(0.09)}; border-radius: 20px;
}}
QFrame#hero {{
    background: {_white(0.03)}; border: 1px solid {_white(0.09)}; border-radius: 20px;
}}
QFrame#topbar, QFrame#tile {{
    background: {_vertical(_white(0.075), _white(0.035))}; border: 1px solid {_white(0.09)}; border-radius: 16px;
}}
QFrame#line {{ background: {_white(0.09)}; border: none; }}
QFrame#segment {{
    background: {_rgba("#000000", 0.24)}; border: 1px solid {_white(0.07)}; border-radius: 18px;
}}
QPushButton#primary {{
    background: {_vertical("#ff7a4d", "#e5482f")}; border: none; border-radius: 22px; color: white; padding: 0 24px;
}}
QPushButton#primary:hover {{ background: {_vertical("#ff8a5e", "#ee5237")}; }}
QPushButton#primary:pressed {{ background: {_vertical("#e5482f", "#cc3b24")}; }}
QPushButton#primary:disabled {{ background: {_white(0.06)}; border: 1px solid {_white(0.09)}; color: {TEXT3}; }}
QPushButton#ghost {{
    background: {_white(0.06)}; border: 1px solid {_white(0.1)}; border-radius: 18px; padding: 0 14px;
}}
QPushButton#ghost:hover {{ background: {_white(0.11)}; border-color: {_white(0.2)}; }}
QPushButton#ghost:pressed {{ background: {_white(0.04)}; }}
QPushButton#ghost:disabled {{ color: {TEXT3}; }}
QPushButton#link {{
    background: transparent; border: none; color: {TEXT3}; padding: 2px {LINK_PAD}px; text-align: left;
}}
QPushButton#link:hover {{ color: {TEXT}; }}
QPushButton#lang {{
    background: transparent; border: none; border-radius: 14px; color: {TEXT2}; padding: 0 14px;
}}
QPushButton#lang:hover {{ color: {TEXT}; }}
QPushButton#lang:checked {{ background: {_vertical("#ff7a4d", "#e5482f")}; color: white; }}
QPushButton#game {{
    background: transparent; border: 1px solid transparent; border-radius: 14px; color: {TEXT2}; padding: 0 13px;
}}
QPushButton#game:hover {{ color: {TEXT}; }}
QPushButton#game:checked {{ background: {_white(0.12)}; border-color: {_white(0.18)}; color: {TEXT}; }}
QPushButton#game:disabled {{ color: {TEXT3}; }}
QPushButton#game:checked:disabled {{ background: {_white(0.06)}; border-color: {_white(0.09)}; color: {TEXT2}; }}
QScrollBar:vertical {{ background: transparent; border: none; width: {SCROLLBAR}px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {_white(0.16)}; border-radius: 2px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {_white(0.3)}; }}
QScrollBar[keyboard="true"]::handle:vertical {{ background: {ACCENT_TEXT}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QMenu, QToolTip {{ background: {SOLID}; color: {TEXT}; border: 1px solid #2b2e36; }}
QMenu::item {{ padding: 6px 20px; }}
QMenu::item:selected {{ background: #2b2e36; }}
QMenu::item:disabled {{ color: {TEXT3}; }}
"""


@functools.cache
def _fitting(family: str) -> float:
    """What a font's sizes are multiplied by, so that its texts take no more room than Segoe UI's: DejaVu Sans is a
    seventh wider, and cut off a button's words in Armenian. A narrower font keeps its size."""
    if not ANY_FONT:
        return 1.0
    metrics = QFontMetricsF(QFont(family, 100))
    drawn = {code: metrics.horizontalAdvance(LANGUAGE_NAMES[code]) for code in SEGOE_WIDTHS}
    return min(1.0, *(width / drawn[code] for code, width in SEGOE_WIDTHS.items() if drawn[code] > 0))


def _font(base: QFont, pt: float, weight: QFont.Weight = REGULAR, *, micro: bool = False, digits: bool = False) -> QFont:
    """`base` in a role's size and weight. `micro`: capitals with 8 % tracking; `digits`: all of one width, so a
    number doesn't jump while it changes."""
    font = QFont(base)
    font.setPointSizeF(pt * FONT_SCALE * _fitting(font.family()))
    font.setVariableAxis(QFont.Tag("opsz"), pt)  # Segoe UI Variable draws each size its own way
    font.setWeight(weight)
    if micro:
        font.setCapitalization(QFont.Capitalization.AllUppercase)
        font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 108)
    if digits:
        font.setFeature(QFont.Tag("tnum"), 1)
    return font


def _set_font(widget: QWidget, pt: float, weight: QFont.Weight = REGULAR, **role: bool) -> None:
    widget.setFont(_font(widget.font(), pt, weight, **role))


def _label(name: str, pt: float, weight: QFont.Weight = REGULAR, *, wrap: bool = False, **role: bool) -> QLabel:
    """A label without its text: `retranslate()` sets that. Always plain text, as some of it is Valve's."""
    label = QLabel()
    label.setObjectName(name)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)
    _set_font(label, pt, weight, **role)
    return label


def _named(title: str, said: list[str]) -> str:
    """The accessible name of a part made of several labels: "Router ping: 2 ms, OK"."""
    return f"{title}: {', '.join(said)}" if said else title


def _with_keys(text: str, keys: str) -> str:
    """A button's tooltip that names its shortcut: "Copy report (Ctrl+Shift+C)"."""
    return f"{text} ({keys})"


def _details_label(is_open: bool) -> str:
    return f"{t('gui.details')} {'▾' if is_open else '▸'}"


# -- painting ------------------------------------------------------------------ #
def _painter(target: QWidget | QPixmap) -> QPainter:
    p = QPainter(target)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return p


def _draw_round_rect(p: QPainter, rect: QRectF, radius: float, fill: QColor, border: QColor, *,
                     dashed: bool = False) -> None:
    """A rounded rectangle whose 1 px border stays inside `rect`."""
    pen = QPen(border, 1)
    if dashed:
        pen.setDashPattern([5, 4])
    p.setPen(pen)
    p.setBrush(fill)
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius - 0.5, radius - 0.5)


def _draw_glow(p: QPainter, center: QPointF, radius_x: float, radius_y: float, color: str, alpha: float) -> None:
    """An elliptical glow: `color` in the centre, gone at 70 % of the radius."""
    gradient = QRadialGradient(0, 0, 1)
    gradient.setColorAt(0, _color(color, alpha))
    gradient.setColorAt(0.7, _color(color, 0))
    p.save()
    p.translate(center)
    p.scale(radius_x, radius_y)
    p.fillRect(QRectF(-1, -1, 2, 2), gradient)
    p.restore()


def draw_glows(p: QPainter, w: float, h: float) -> None:
    """The three glows of the window's background, over `w` × `h`. The Store's hero art has them too
    (packaging/icon/make_icons.py)."""
    _draw_glow(p, QPointF(0.06 * w, -0.08 * h), 760, 520, GLOW_WINE, 0.55)
    _draw_glow(p, QPointF(1.04 * w, -0.04 * h), 620, 460, GLOW_PLUM, 0.45)
    _draw_glow(p, QPointF(1.02 * w, 1.08 * h), 760, 560, GLOW_EMBER, 0.20)


def _draw_button_glow(p: QPainter, button: QPushButton) -> None:
    """The soft light under an enabled main button, drawn by its card: a few rounded rectangles, no effect object."""
    if not button.isEnabled():
        return
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_color(GLOW_EMBER, 0.035))
    rect = QRectF(button.geometry()).translated(0, 5)
    for grow in range(0, 16, 2):
        radius = rect.height() / 2 + grow
        p.drawRoundedRect(rect.adjusted(-grow, -grow, grow, grow), radius, radius)


def _clip_to_card(p: QPainter, card: QWidget) -> QRectF:
    """Keeps what a card paints over its glass inside its border; returns that area."""
    rect = QRectF(card.rect()).adjusted(1, 1, -1, -1)
    clip = QPainterPath()
    clip.addRoundedRect(rect, 19, 19)
    p.setClipPath(clip)
    return rect


def _icon_paths() -> dict[str, tuple[QPainterPath, QPainterPath]]:
    """The line icons on a 24 × 24 grid: what is stroked, and the dots that are filled."""
    icons = {name: (QPainterPath(), QPainterPath()) for name in ("pc", "home", "isp", "valve", "again", "out", "down")}

    def line(name: str, *points: tuple[float, float]) -> None:
        icons[name][0].moveTo(*points[0])
        for point in points[1:]:
            icons[name][0].lineTo(*point)

    def dots(name: str, *centers: tuple[float, float]) -> None:
        for center in centers:
            icons[name][1].addEllipse(QPointF(*center), 0.9, 0.9)

    icons["pc"][0].addRoundedRect(3, 4, 18, 12, 2.5, 2.5)
    line("pc", (8, 20), (16, 20))
    line("pc", (12, 16), (12, 20))
    icons["home"][0].addRoundedRect(3, 12.5, 18, 7.5, 2.5, 2.5)
    line("home", (7, 12.5), (5.5, 5.5))
    line("home", (17, 12.5), (18.5, 5.5))
    dots("home", (7.5, 16.25), (10.5, 16.25))
    icons["isp"][0].addEllipse(QPointF(12, 12), 9, 9)
    icons["isp"][0].addEllipse(QPointF(12, 12), 3.8, 9)
    line("isp", (3.5, 9), (20.5, 9))
    line("isp", (3.5, 15), (20.5, 15))
    icons["valve"][0].addRoundedRect(4, 3.5, 16, 7, 2, 2)
    icons["valve"][0].addRoundedRect(4, 13.5, 16, 7, 2, 2)
    dots("valve", (8, 7), (8, 17))
    line("valve", (12, 7), (16, 7))
    line("valve", (12, 17), (16, 17))
    icons["again"][0].arcMoveTo(3, 3, 18, 18, -19.5)
    icons["again"][0].arcTo(3, 3, 18, 18, -19.5, -295.5)
    icons["again"][0].lineTo(22.5, 9.5)
    line("again", (22.5, 4), (22.5, 9.5), (17, 9.5))
    line("out", (7, 17), (17, 7))
    line("out", (9, 7), (17, 7), (17, 15))
    line("down", (7, 9.5), (12, 14.5), (17, 9.5))
    return icons


ICON_PATHS = _icon_paths()


def _draw_icon(p: QPainter, name: str, rect: QRectF, color: QColor) -> None:
    lines, dots = ICON_PATHS[name]
    p.save()
    p.translate(rect.topLeft())
    p.scale(rect.width() / 24, rect.height() / 24)
    p.strokePath(lines, QPen(color, 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.fillPath(dots, color)
    p.restore()


def _set_button_icon(button: QPushButton, name: str, color: str, *, after: bool = False) -> None:
    """A line icon beside a button's text (↻ before it, ↗ after it), not part of the text. Drawn for each scale of
    the screen, with the gap to the text inside the picture: Qt's own gap is too small."""
    size, gap = 14, 4
    icon = QIcon()
    for ratio in (1, 2, 3):
        pixmap = QPixmap((size + gap) * ratio, size * ratio)
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = _painter(pixmap)
        _draw_icon(p, name, QRectF(gap if after else 0, 0, size, size), QColor(color))
        p.end()
        icon.addPixmap(pixmap)
    button.setIcon(icon)
    button.setIconSize(QSize(size + gap, size))
    button.setLayoutDirection(Qt.LayoutDirection.RightToLeft if after else Qt.LayoutDirection.LeftToRight)


# -- building blocks ------------------------------------------------------------ #
class Backdrop(QWidget):
    """The window's background: three glows on the dark base, drawn once for a size and kept as a pixmap."""

    def __init__(self) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.cache: QPixmap | None = None

    def resizeEvent(self, event: QResizeEvent) -> None:
        self.cache = None
        super().resizeEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        if self.cache is None or self.cache.devicePixelRatio() != self.devicePixelRatioF():  # moved to another screen
            self.cache = self._render()
        QPainter(self).drawPixmap(0, 0, self.cache)

    def _render(self) -> QPixmap:
        ratio = self.devicePixelRatioF()
        pixmap = QPixmap(self.size() * ratio)
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(QColor(BG))
        p = QPainter(pixmap)
        draw_glows(p, self.width(), self.height())
        p.end()
        return pixmap


class Painted(QWidget):
    """A fixed-size picture: `draw(painter, rect)`."""

    def __init__(self, px: int, draw: Callable[[QPainter, QRectF], None]) -> None:
        super().__init__()
        self.setFixedSize(px, px)
        self._draw = draw

    def paintEvent(self, event: QPaintEvent) -> None:
        self._draw(_painter(self), QRectF(self.rect()))


class Button(QPushButton):
    """A button whose focus ring shows for the keyboard only, as the design has it: the main button has the focus
    from the start, and a ring after each click would be noise."""

    def __init__(self, name: str, pt: float, weight: QFont.Weight, height: int | None = None) -> None:
        super().__init__()
        self.setObjectName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_font(self, pt, weight)
        if height:
            self.setFixedHeight(height)
        self.keyboard = False

    def focusInEvent(self, event: QFocusEvent) -> None:
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self.keyboard = True
        elif event.reason() is Qt.FocusReason.MouseFocusReason:
            self.keyboard = False
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() not in MODIFIERS:  # Alt+Tab to the game and back says nothing about this button
            self.set_keyboard(True)
        super().keyPressEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.set_keyboard(False)
        super().mousePressEvent(event)

    def set_keyboard(self, keyboard: bool) -> None:
        self.keyboard = keyboard
        self.update()

    def draw_button(self, event: QPaintEvent) -> None:
        super().paintEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        self.draw_button(event)
        if not (self.keyboard and self.hasFocus()):
            return
        p = _painter(self)
        rect = QRectF(self.rect())
        link = self.objectName() == "link"
        radius = 6.0 if link else rect.height() / 2
        if not link:  # a dark gap, so the ring is seen on the orange too
            p.setPen(QPen(QColor(BG), 2))
            p.drawRoundedRect(rect.adjusted(3, 3, -3, -3), radius - 3, radius - 3)
        p.setPen(QPen(QColor(ACCENT_TEXT), 2))
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)


class ShorteningButton(Button):
    """A button whose text ends in "…" where there is no room for all of it, in place of pushing its card wider than the
    window. `text()` and the accessible name stay whole."""

    def __init__(self, name: str, pt: float, weight: QFont.Weight, height: int) -> None:
        super().__init__(name, pt, weight, height)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)  # QPushButton's own never shrinks

    def minimumSizeHint(self) -> QSize:
        hint = super().sizeHint()
        return QSize(min(hint.width(), SHORTENED_WIDTH), hint.height())

    def shown_text(self) -> str:
        metrics, whole = self.fontMetrics(), self.sizeHint().width()
        if self.width() >= whole:  # a Linux font's letters are fractions of a pixel wide, and Qt would cut for one
            return self.text()
        around = whole - metrics.horizontalAdvance(self.text())  # the padding and the icon
        return metrics.elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width() - around)

    def draw_button(self, event: QPaintEvent) -> None:
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = self.shown_text()
        QStylePainter(self).drawControl(QStyle.ControlElement.CE_PushButton, option)


class Segments(QFrame):
    """One choice of a few, all in sight: the language, the game. Each button is under a short name, the full one is its
    tooltip and its accessible name. `picked` tells of a click; `buttons[key].setChecked(True)` chooses silently."""

    picked = Signal(str)

    def __init__(self, name: str, choices: dict[str, tuple[str, str]]) -> None:
        super().__init__()
        self.setObjectName("segment")
        self.setFixedHeight(36)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)  # exclusive: one is chosen
        self.buttons: dict[str, Button] = {}
        for key, (short, full) in choices.items():
            button = Button(name, 9, SEMIBOLD, 28)
            button.setText(short)
            button.setCheckable(True)
            button.setAccessibleName(full)
            button.setToolTip(full)
            button.clicked.connect(lambda _checked=False, key=key: self.picked.emit(key))
            self.group.addButton(button)
            self.buttons[key] = button
            lay.addWidget(button)


class PrimaryButton(Button):
    """A main button. Its card draws the glow around it, so the card is drawn again when the button changes."""

    def __init__(self) -> None:
        super().__init__("primary", 10.5, SEMIBOLD, 44)

    def event(self, event: QEvent) -> bool:
        moved = event.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.EnabledChange)
        if moved and (card := self.parentWidget()):
            card.update()
        return super().event(event)


class Pill(QLabel):
    """A fully rounded label: a status with its dot, a side's chip (filled or outlined), the version, the count."""

    def __init__(self, pt: float, weight: QFont.Weight, pad: tuple[int, int], *, dot: bool = False,
                 micro: bool = False) -> None:
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        _set_font(self, pt, weight, micro=micro)
        x, y = pad
        self.setContentsMargins(x + 11 if dot else x, y, x, y)
        self._pad = x
        self._dot: QColor | None = None
        self._fill = self._border = QColor(Qt.GlobalColor.transparent)

    def set_colors(self, text: str, fill: QColor, border: QColor, dot: str | None = None) -> None:
        self.setStyleSheet(f"color: {text};")
        self._fill, self._border = fill, border
        self._dot = QColor(dot) if dot else None
        self.update()

    def set_status(self, color: str) -> None:
        self.set_colors(color, _color(color, 0.14), _color(color, 0.40), color)

    def set_side(self, side: Side, *, filled: bool) -> None:
        color = SIDE_COLORS[side]
        if filled:
            self.set_colors(BG, _color(color), _color(color))
        else:
            self.set_colors(color, _color(color, 0.10), _color(color, 0.45))
        self.setText(t(f"side.{side}.chip"))

    def paintEvent(self, event: QPaintEvent) -> None:
        p = _painter(self)
        rect = QRectF(self.rect())
        _draw_round_rect(p, rect, rect.height() / 2, self._fill, self._border)
        if self._dot:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._dot)
            p.drawEllipse(QPointF(self._pad + 3, rect.center().y()), 3, 3)
        p.end()
        super().paintEvent(event)


class Scroll(QScrollArea):
    """A see-through scroll area with a thin bar. Its content keeps `gap` px free on the right while there is no bar:
    with the bar's width and gap, the cards don't move when it comes and goes. The keyboard reaches it (arrows, Page
    Down) while there is something to scroll; the bar then takes the focus colour."""

    def __init__(self, gap: int) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.viewport().setAutoFillBackground(False)
        self.gap = gap
        self.verticalScrollBar().rangeChanged.connect(self._on_range)

    def set_content(self, content: QWidget) -> None:
        self.setWidget(content)
        content.setAutoFillBackground(False)  # setWidget() turns it on
        self._on_range(0, self.verticalScrollBar().maximum())

    def _on_range(self, _low: int, high: int) -> None:
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus if high > 0 else Qt.FocusPolicy.NoFocus)
        if (content := self.widget()) and (layout := content.layout()):
            margins = layout.contentsMargins()
            margins.setRight(SCROLLBAR_GAP if high > 0 else self.gap)
            layout.setContentsMargins(margins)

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        self._mark_bar(True)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._mark_bar(False)

    def _mark_bar(self, focused: bool) -> None:
        bar = self.verticalScrollBar()
        bar.setProperty("keyboard", focused)
        bar.style().unpolish(bar)
        bar.style().polish(bar)


# -- the hero: the question, the main button, the progress ring ------------------- #
def _count(marks: list[str]) -> str:
    """The finished checks of all: "3/7"."""
    return f"{sum(mark not in ('', 'running') for mark in marks)}/{len(marks)}"


class ProgressRing(QWidget):
    """One arc per check, clockwise from 12 o'clock, in the colour of its status; "3/7" in the middle."""

    RADIUS, WIDTH, GAP = 52, 10, 12  # GAP: degrees between the arcs' ends; their round caps take most of it

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(128, 128)
        self.marks = [""] * len(CHECKS)
        self.caption = ""

    def show_marks(self, marks: list[str], caption: str) -> None:
        self.setAccessibleName(f"{t('gui.checks_title')}: {_count(marks)}" + (f", {caption}" if caption else ""))
        if (marks, caption) != (self.marks, self.caption):
            self.marks, self.caption = marks, caption
            self.update()

    def texts(self) -> list[str]:
        """What it paints, for the tests and the Store screenshots' texts: these aren't labels."""
        return [text for text in (_count(self.marks), self.caption) if text]

    def paintEvent(self, event: QPaintEvent) -> None:
        p = _painter(self)
        rect = QRectF(self.rect())
        circle = QRectF(0, 0, 2 * self.RADIUS, 2 * self.RADIUS)
        circle.moveCenter(rect.center())

        def pen(color: QColor, width: int = self.WIDTH) -> QPen:
            return QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)

        p.setPen(pen(_color("#ffffff", 0.07)))
        p.drawEllipse(circle)
        step = 360 / len(self.marks)
        span = round(-16 * (step - self.GAP))  # in 1/16 of a degree, clockwise
        for i, mark in enumerate(self.marks):
            start = round(16 * (90 - i * step - self.GAP / 2))
            if mark == "running":
                for halo in (4, 8):
                    p.setPen(pen(_color(RUNNING, 0.14), self.WIDTH + halo))
                    p.drawArc(circle, start, span)
            p.setPen(pen(QColor(MARK_COLORS[mark]) if mark else _color("#ffffff", 0.10)))
            p.drawArc(circle, start, span)

        p.setPen(QColor(TEXT))
        p.setFont(_font(self.font(), 19.5, BOLD, digits=True))
        p.drawText(rect.translated(0, -6 if self.caption else 0), Qt.AlignmentFlag.AlignCenter, _count(self.marks))
        p.setPen(QColor(TEXT2))
        p.setFont(_font(self.font(), 8, MEDIUM))
        p.drawText(rect.translated(0, 16), Qt.AlignmentFlag.AlignCenter, self.caption)


SCREENS: tuple[Screen | None, ...] = (None, *Screen)  # what a game can show, in the menu's order; None: not sure


def _screen_text(screen: Screen | None, game: Game) -> str:
    """The game's own words for what it shows; "not sure" and a lag are the same in every game."""
    key = f"gui.screen.{screen or 'none'}"
    return t(game.own(key) if key in OWN_TEXTS else key)


def _in_two_lines(metrics: QFontMetrics, text: str, width: int) -> bool:
    """Whether `text`, wrapped at `width`, takes two lines at most, with no word wider than that."""
    rect = metrics.boundingRect(QRect(0, 0, width, 1000), Qt.TextFlag.TextWordWrap, text)
    return rect.width() <= width and rect.height() < 2.5 * metrics.lineSpacing()  # two lines can be a pixel over 2 ×


class HeroCard(QFrame):
    game_chosen = Signal(object)  # a `Game`
    screen_chosen = Signal(object)  # a `Screen`, or None for "not sure"

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("hero")
        self.setMinimumHeight(290)  # room for the question in three lines (Armenian) above the choice and the button
        self.game = DOTA2
        # What the player says the game shows (WL-148): optional, and the window's own state, never saved or sent. Not named
        # `screen`: that is `QWidget.screen()`.
        self.answer: Screen | None = None
        self.lay = lay = QHBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(20)
        left = QVBoxLayout()
        left.setSpacing(0)
        self.games = Segments("game", {key: (game.short, game.name) for key, game in GAMES.items()})
        self.games.buttons[self.game.id].setChecked(True)
        self.games.picked.connect(lambda key: self.choose_game(GAMES[key]))
        self.question = _label("question", 16, SEMIBOLD, wrap=True)
        self.question.setMaximumWidth(480)
        self.screen_title = _label("muted", 9.5, wrap=True)  # wraps in a narrow column instead of widening the card
        self.screen_btn = ShorteningButton("ghost", 9.5, MEDIUM, 36)
        _set_button_icon(self.screen_btn, "down", TEXT3, after=True)
        self.screen_btn.clicked.connect(self._open_menu)
        # The button shows the answer, the menu lists them. The button's arrow sits after its text, which makes the
        # button right-to-left, and a menu made under it would take that over: its check marks would be on the right.
        self.screen_menu = QMenu(self.screen_btn)
        self.screen_menu.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.screen_actions = {}
        group = QActionGroup(self.screen_menu)  # exclusive: one answer
        for screen in SCREENS:
            action = self.screen_menu.addAction("")
            action.setCheckable(True)
            group.addAction(action)
            action.triggered.connect(lambda _checked=False, picked=screen: self.choose(picked))
            self.screen_actions[screen] = action
        choice = QHBoxLayout()
        choice.setSpacing(CHOICE_GAP)
        choice.addWidget(self.screen_title)
        choice.addWidget(self.screen_btn)
        choice.addStretch(1)
        self.run_btn = PrimaryButton()
        self.status_lbl = _label("muted", 9.5, wrap=True, digits=True)
        run_row = QHBoxLayout()
        run_row.setSpacing(14)
        run_row.addWidget(self.run_btn)
        run_row.addWidget(self.status_lbl, 1)
        left.addWidget(self.games, 0, Qt.AlignmentFlag.AlignLeft)
        left.addSpacing(14)
        left.addWidget(self.question)
        left.addStretch(1)
        left.addSpacing(16)
        left.addLayout(choice)
        left.addSpacing(10)
        left.addLayout(run_row)
        lay.addLayout(left, 1)
        self.ring = ProgressRing()
        lay.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)

    def _open_menu(self) -> None:
        self.screen_menu.popup(self.screen_btn.mapToGlobal(QPoint(0, self.screen_btn.height() + 4)))

    def choose_game(self, game: Game) -> None:
        """The player's game, from the selector or `--game`. An answer the new game doesn't have is dropped before the
        window hears of the game, so nobody reads it."""
        if game is self.game:
            return
        self.game = game
        self.games.buttons[game.id].setChecked(True)
        if self.answer not in (None, *game.screens):
            self.answer = None
        self.retranslate()
        self.game_chosen.emit(game)

    def choose(self, screen: Screen | None) -> None:
        """The player's answer, from the menu: the button shows it, and the window hears of it."""
        if screen != self.answer:
            self.answer = screen
            self.show_screen()
            self.screen_chosen.emit(screen)

    def show_screen(self) -> None:
        text = _screen_text(self.answer, self.game)
        self.screen_btn.setText(text)
        self.screen_btn.setAccessibleName(f"{self.screen_title.text()} {text}")  # the title ends with its own "?"
        self.screen_actions[self.answer].setChecked(True)
        self._fit_choice()

    def _fit_choice(self) -> None:
        """The question and the answer on one line where both fit whole. Where they don't, the question takes two lines, and
        only what then still doesn't fit is cut from the answer. Left to itself, a wrapping label takes a second line
        beside free space, and Qt takes the missing pixels from both.

        The width set here is part of the card's own minimum. So it comes from the text and its font alone, never from
        what the label or a layout says: these follow it, and a very narrow card would then change size for ever."""
        title, card = self.screen_title, self.lay
        text, metrics = title.text(), title.fontMetrics()
        margins = card.contentsMargins()
        room = self.width() - margins.left() - margins.right() - card.spacing() - self.ring.width()
        width = metrics.horizontalAdvance(text) + 2
        if width + CHOICE_GAP + self.screen_btn.sizeHint().width() > room:
            width = next((w for w in range(width // 2, width, 4) if _in_two_lines(metrics, text, w)), width)
        title.setFixedWidth(width)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit_choice()

    def retranslate(self) -> None:
        self.question.setText(t("app.subtitle", title=self.game.name))
        self.screen_title.setText(t("gui.screen.title", game=self.game.short))
        for screen, action in self.screen_actions.items():
            offered = screen in (None, *self.game.screens)
            action.setVisible(offered)
            action.setText(_screen_text(screen, self.game) if offered else "")
        self.show_screen()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)  # the glass
        p = _painter(self)
        rect = _clip_to_card(p, self)
        wine = QLinearGradient(rect.topLeft(), rect.topLeft() + QPointF(rect.height(), rect.height()) * 1.2)  # 135°
        wine.setColorAt(0, _color(GLOW_WINE, 0.38))
        wine.setColorAt(1, _color(GLOW_WINE, 0))
        p.fillRect(rect, wine)
        _draw_glow(p, QRectF(self.ring.geometry()).center(), 380, 230, ACCENT, 0.20)
        _draw_button_glow(p, self.run_btn)


# -- the four metrics ------------------------------------------------------------- #
def metrics(results: dict[str, CheckResult]) -> dict[str, tuple[str, Status | None]]:
    """Each tile's value and status, from what the checks measured anyway; "—" and no status until then. The router's
    tile has its check's status, so it warns about loss there too. The relays' check names only its first problem, so
    their three numbers are held against its limits one by one."""
    tiles: dict[str, tuple[str, Status | None]] = dict.fromkeys(("router", "valve", "loss", "jitter"), (NO_VALUE, None))
    if gateway := results.get("gateway"):
        measured = gateway.latency_ms is not None and gateway.status is not Status.SKIP
        tiles["router"] = (fmt_ms(gateway.latency_ms) if measured else NO_VALUE, gateway.status)
    if relays := results.get("relays"):
        for tile, key, problem, limit, show in (
            ("valve", "best_ms", "high_ping", HIGH_PING_MS, fmt_ms),
            ("loss", "loss", "lossy", LOSS_WARN_PCT, "{:.0f}%".format),
            ("jitter", "jitter", "jittery", JITTER_WARN_MS, fmt_ms),
        ):
            value = relays.data.get(key)
            if value is None or relays.status is Status.SKIP:
                tiles[tile] = (NO_VALUE, relays.status)
            else:
                bad = relays.data.get(problem) or value > limit
                tiles[tile] = (show(value), Status.WARN if bad else Status.OK)
    return tiles


class MetricTile(QFrame):
    def __init__(self, name: str) -> None:
        super().__init__()
        self.setObjectName("tile")
        self.name = name
        self.status: Status | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 11, 16, 11)
        lay.setSpacing(2)
        self.caption = _label("muted", 9.5)
        self.caption.setContentsMargins(0, 0, 18, 0)  # the dot's place
        self.value = _label("value", 19.5, SEMIBOLD, digits=True)
        lay.addWidget(self.caption)
        lay.addWidget(self.value)
        self.show_value(NO_VALUE, None)

    def show_value(self, value: str, status: Status | None) -> None:
        self.status = status
        color = TEXT3 if value == NO_VALUE else STATUS_COLORS[status] if status in (Status.WARN, Status.FAIL) else TEXT
        self.value.setText(value)
        self.value.setStyleSheet(f"color: {color};")
        self._name_it()
        self.update()

    def retranslate(self) -> None:
        self.caption.setText(t(f"gui.metric.{self.name}"))
        self._name_it()

    def _name_it(self) -> None:
        """For a screen reader: the caption, the value and what the dot's colour says; the caption alone before a run."""
        value = self.value.text()
        said = [text for text in (value if value != NO_VALUE else "", t(f"status.{self.status}") if self.status else "") if text]
        self.setAccessibleName(_named(self.caption.text(), said))

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self.status is None:
            return
        p = _painter(self)
        p.setPen(Qt.PenStyle.NoPen)
        for radius, alpha in ((8, 0.22), (4, 1.0)):
            p.setBrush(_color(STATUS_COLORS[self.status], alpha))
            p.drawEllipse(QPointF(self.width() - 21, 20), radius, radius)


class MetricTiles(QWidget):
    """The tiles in one row, or 2 × 2: in the one-column window (`square`), and where a caption wouldn't fit."""

    def __init__(self) -> None:
        super().__init__()
        self.tiles = {name: MetricTile(name) for name in metrics({})}
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(CARD_GAP)
        self.square = False
        self.columns = 0

    def arrange(self) -> None:
        widest = max(tile.minimumSizeHint().width() for tile in self.tiles.values())
        columns = 4 if not self.square and self.width() >= 4 * widest + 3 * CARD_GAP else 2
        if columns == self.columns:
            return
        self.columns = columns
        for tile in self.tiles.values():
            self.grid.removeWidget(tile)
        for i, tile in enumerate(self.tiles.values()):
            self.grid.addWidget(tile, i // columns, i % columns)
        for column in range(4):
            self.grid.setColumnStretch(column, int(column < columns))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.arrange()

    def show_results(self, results: dict[str, CheckResult]) -> None:
        for name, (value, status) in metrics(results).items():
            self.tiles[name].show_value(value, status)

    def retranslate(self) -> None:
        for tile in self.tiles.values():
            tile.retranslate()
        self.arrange()


# -- where the problem is ---------------------------------------------------------- #
ZONES = ("pc", "home", "isp", "valve")  # the nodes, named `gui.zone.<zone>`
SEGMENTS = (("gateway",), ("internet", "dns"), ("steam_api", "steam_cm", "dota_gc", "relays"))  # the checks between
# A verdict's side → its first and last node, and the segment in its colour. "isp" ends before Valve's node. `Side.PC` has
# none: nothing on the route was found at fault, and the verdict says a stuck login is most often Valve's GC, so lighting
# the PC would blame it (WL-149). `Side.CLIENT` lights the PC: an outdated game is a cause on it. `Side.ROUTER` lights the
# home node alone, where the first check sits: the warning is there, and nothing past it (WL-158).
HIGHLIGHTS: dict[Side, tuple[int, int, int | None]] = {
    Side.CLIENT: (0, 0, None),
    Side.ROUTER: (1, 1, None),
    Side.YOU: (0, 1, 0),
    Side.ISP: (2, 2, 2),
    Side.VALVE: (3, 3, None),
    Side.UNCLEAR: (2, 3, None),
}


class RouteStrip(QWidget):
    """The signal's path, PC → home → provider → Valve, with the checks on it and the verdict's side lit up."""

    NODE, NODE_Y, EDGE = 21, 30, 50  # a node's radius and height; from the strip's edge to the first node
    ZONE_HALF = 44  # the lit zone reaches this far past its nodes, or further for a long name

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(92)
        self.marks = {spec.key: "" for spec in CHECKS}
        self.side: Side | None = None
        self.names = [""] * len(ZONES)

    def show_marks(self, marks: dict[str, str], side: Side | None) -> None:
        names = [t(f"gui.zone.{zone}") for zone in ZONES]
        self.setAccessibleName(t("gui.route_title") + (f": {t(f'side.{side}.chip')}" if side else ""))
        if (marks, side, names) != (self.marks, self.side, self.names):
            self.marks, self.side, self.names = marks, side, names
            self.update()

    def texts(self) -> list[str]:
        """The names it paints (the checks' numbers aside), like `ProgressRing.texts()`."""
        return list(self.names)

    def node_x(self, i: int) -> float:
        return self.EDGE + i * (self.width() - 2 * self.EDGE) / (len(ZONES) - 1)

    def lit_nodes(self) -> list[str]:
        first, last, _ = HIGHLIGHTS.get(self.side, (0, -1, None))
        return list(ZONES[first : last + 1])

    def lit_zone(self) -> QRectF | None:
        """The rectangle behind the verdict's side; None without a verdict, and for a side that points nowhere."""
        if self.side not in HIGHLIGHTS:
            return None
        first, last, segment = HIGHLIGHTS[self.side]
        font = QFontMetricsF(_font(self.font(), 9, SEMIBOLD))

        before_number = 0.375 * (self.node_x(1) - self.node_x(0)) - 10  # don't cross check 2 in a narrow strip

        def half(i: int) -> float:
            return max(self.ZONE_HALF, min(font.horizontalAdvance(self.names[i]) / 2 + 8, before_number))

        left = self.node_x(first) - half(first)
        if segment == last:  # the segment after the last node is part of the zone
            right = self.node_x(last + 1) - self.NODE - 8
        else:
            right = self.node_x(last) + half(last)
        return QRectF(left, 4, right - left, 84)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = _painter(self)
        lit, lit_segment, color = self.lit_nodes(), None, TEXT
        if self.side is not None and (zone := self.lit_zone()):
            lit_segment, color = HIGHLIGHTS[self.side][2], SIDE_COLORS[self.side]
            _draw_round_rect(p, zone, 16, _color(color, 0.10), _color(color, 0.45), dashed=self.side is Side.UNCLEAR)

        numbers = {spec.key: n for n, spec in enumerate(CHECKS, 1)}
        for s, keys in enumerate(SEGMENTS):
            x0, x1 = self.node_x(s), self.node_x(s + 1)
            p.setPen(QPen(_color(color, 0.70) if s == lit_segment else _color("#ffffff", 0.14), 2))
            p.drawLine(QPointF(x0 + self.NODE + 4, self.NODE_Y), QPointF(x1 - self.NODE - 4, self.NODE_Y))
            step = 0.25 if len(keys) < 3 else 0.15
            for i, key in enumerate(keys):
                x = x0 + (0.5 + step * (i - (len(keys) - 1) / 2)) * (x1 - x0)
                self._draw_number(p, QPointF(x, self.NODE_Y), numbers[key], self.marks[key])

        for i, zone_name in enumerate(ZONES):
            center = QPointF(self.node_x(i), self.NODE_Y)
            on = zone_name in lit
            p.setBrush(_color("#ffffff", 0.06))
            p.setPen(QPen(_color(color, 0.75) if on else _color("#ffffff", 0.14), 1.25))
            p.drawEllipse(center, self.NODE - 0.5, self.NODE - 0.5)
            _draw_icon(p, zone_name, QRectF(center.x() - 10, center.y() - 10, 20, 20), QColor(color if on else TEXT2))
            p.setPen(QColor(TEXT if on else TEXT2))
            p.setFont(_font(self.font(), 9, SEMIBOLD if on else REGULAR))
            p.drawText(QRectF(center.x() - 100, 56, 200, 22), Qt.AlignmentFlag.AlignCenter, self.names[i])

    def _draw_number(self, p: QPainter, center: QPointF, number: int, mark: str) -> None:
        if mark:
            p.setPen(Qt.PenStyle.NoPen)
            if mark in ("running", Status.WARN, Status.FAIL):
                p.setBrush(_color(MARK_COLORS[mark], 0.25))
                p.drawEllipse(center, 12, 12)
            p.setBrush(QColor(MARK_COLORS[mark]))
        else:
            p.setPen(QPen(_color("#ffffff", 0.16), 1))
            p.setBrush(QColor(SOLID))
        p.drawEllipse(center, 8, 8)
        p.setPen(QColor(BG if mark else TEXT3))
        p.setFont(_font(self.font(), 7.125, EXTRABOLD))  # 9.5 px
        p.drawText(QRectF(center.x() - 10, center.y() - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, str(number))


class RouteCard(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("glass")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 10)
        lay.setSpacing(8)
        header = QHBoxLayout()
        self.title = _label("cardTitle", 10.5, SEMIBOLD)
        self.title.setMinimumHeight(28)  # the chip's, so the card keeps its height when it comes
        self.chip = Pill(8.25, BOLD, (12, 5), micro=True)
        header.addWidget(self.title, 1)
        header.addWidget(self.chip)
        lay.addLayout(header)
        self.strip = RouteStrip()
        lay.addWidget(self.strip)

    def show_marks(self, marks: dict[str, str], side: Side | None) -> None:
        self.title.setText(t("gui.route_title"))
        self.strip.show_marks(marks, side)
        if side:
            self.chip.set_side(side, filled=False)
        else:
            self.chip.clear()
        self.chip.setVisible(side is not None)


# -- the checks --------------------------------------------------------------------- #
class CheckRow(QFrame):
    def __init__(self, spec: CheckSpec, index: int) -> None:
        super().__init__()
        self.spec = spec
        self.running = False
        self.result: CheckResult | None = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 11, 12, 11)
        lay.setSpacing(14 - LINK_PAD)
        self.badge = _label("badge", 11, BOLD, digits=True)
        self.badge.setText(str(index))
        self.badge.setFixedSize(38, 38)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        self.title = _label("rowTitle", 10.5, SEMIBOLD)  # the texts come from retranslate(), which alone sets them
        self.summary = _label("muted", 9.5, wrap=True)
        self.toggle = Button("link", 9, REGULAR)
        self.toggle.clicked.connect(self._toggle_details)
        self.details = _label("details", 9, wrap=True, digits=True)
        self.details.setContentsMargins(13, 9, 13, 9)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.title.setContentsMargins(LINK_PAD, 0, 0, 0)
        self.summary.setContentsMargins(LINK_PAD, 0, 0, 1)
        text_col.addWidget(self.title)
        text_col.addWidget(self.summary)
        text_col.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignLeft)
        text_col.addWidget(self.details)
        text_col.addStretch(1)
        lay.addLayout(text_col, 1)

        state_col = QVBoxLayout()
        state_col.setSpacing(4)
        self.state = Pill(9, SEMIBOLD, (9, 3), dot=True)
        self.latency = _label("faint", 9, digits=True)
        state_col.addWidget(self.state, 0, Qt.AlignmentFlag.AlignRight)
        state_col.addWidget(self.latency, 0, Qt.AlignmentFlag.AlignRight)
        state_col.addStretch(1)
        lay.addLayout(state_col)
        self.set_pending()

    def set_pending(self) -> None:
        self.running = False
        self.result = None
        self.toggle.hide()
        self.details.hide()
        self.details.clear()  # no last run's lines left behind, in its language, under a result without details
        self._show_mark()
        self.retranslate()

    def set_running(self) -> None:
        self.running = True
        self._show_mark()
        self.retranslate()

    def set_result(self, res: CheckResult) -> None:
        self.running = False
        self.result = res
        # Open the details of problems right away.
        self.details.setVisible(bool(res.details) and res.status in (Status.WARN, Status.FAIL))
        self.toggle.setVisible(bool(res.details))
        self._show_mark()
        self.retranslate()

    @property
    def mark(self) -> str:
        """The check's state as the ring and the route show it too (`MARK_COLORS`)."""
        return self.result.status if self.result else "running" if self.running else ""

    def _show_mark(self) -> None:
        color = MARK_COLORS[self.mark] if self.mark else None
        fill, border = (_rgba(color, 0.16), _rgba(color, 0.42)) if color else (_white(0.05), _white(0.09))
        self.badge.setStyleSheet(f"color: {color or TEXT3}; background: {fill}; border: 1px solid {border};"
                                 " border-radius: 11px;")
        if color:
            self.state.set_status(color)
        self.state.setVisible(bool(color))
        self.update()

    def retranslate(self) -> None:
        """Every text in the current language. The result may have been made in another one (a run finished
        before a switch, or one made mid-run while the user switched), so its texts go through `render()`; the
        state word and the toggle are plain `t()` words, looked up again from the status and the toggle."""
        res = self.result
        self.title.setText(self.spec.title)
        hint = f"{self.spec.hint}…" if self.running else self.spec.hint
        self.summary.setText(render(res.summary) if res else hint)
        self.state.setText(t(f"status.{self.mark}") if self.mark else "")
        self.latency.setText(fmt_ms(res.latency_ms) if res and res.latency_ms is not None else "")
        if res and res.details:
            self.details.setText("\n".join(render(line) for line in res.details))
        self.toggle.setText(_details_label(self.details_open()))
        said = (self.state.text(), self.summary.text(), self.latency.text())
        self.setAccessibleName(_named(self.title.text(), [text for text in said if text]))

    def details_open(self) -> bool:
        # isHidden(), not isVisible(): the details' own state, also while the window itself is hidden.
        return not self.details.isHidden()

    def _toggle_details(self) -> None:
        self.details.setVisible(not self.details_open())
        self.toggle.setText(_details_label(self.details_open()))

    def paintEvent(self, event: QPaintEvent) -> None:
        p = _painter(self)
        p.fillRect(QRectF(0, 0, self.width(), 1), _color("#ffffff", 0.06))  # the line above each row
        if self.running:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_color(RUNNING, 0.07))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0, 1, 0, 0), 12, 12)


class ChecksCard(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("glass")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 0, 6, 8)
        lay.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(12, 13, 12, 9)
        self.title = _label("cardTitle", 10.5, SEMIBOLD)
        count = Pill(8.25, MEDIUM, (8, 2))
        count.setText(str(len(CHECKS)))
        count.set_colors(TEXT2, _color("#ffffff", 0.07), QColor(Qt.GlobalColor.transparent))
        header.addWidget(self.title, 1)
        header.addWidget(count)
        lay.addLayout(header)
        self.rows: dict[str, CheckRow] = {}
        for i, spec in enumerate(CHECKS, 1):
            self.rows[spec.key] = CheckRow(spec, i)
            lay.addWidget(self.rows[spec.key])

    def retranslate(self) -> None:
        self.title.setText(t("gui.checks_title"))
        for row in self.rows.values():
            row.retranslate()


# -- the verdict ---------------------------------------------------------------------- #
class Advice(QWidget):
    def __init__(self, number: int) -> None:
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(11)
        self.number = _label("adviceNumber", 8.25, BOLD)
        self.number.setText(str(number))
        self.number.setFixedSize(22, 22)
        self.number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text = _label("advice", 10, wrap=True)
        self.text.setContentsMargins(0, 1, 0, 0)  # the first line level with the number
        lay.addWidget(self.number, 0, Qt.AlignmentFlag.AlignTop)
        lay.addWidget(self.text, 1)


def _draw_server_tile(p: QPainter, rect: QRectF) -> None:
    _draw_round_rect(p, rect, 20, _color("#ffffff", 0.06), _color("#ffffff", 0.09))
    _draw_icon(p, "valve", rect.adjusted(18, 18, -18, -18), QColor(TEXT3))


class VerdictCard(QFrame):
    """The answer, always in sight: until there is one, a hint and the possible answers. The buttons stay at the
    bottom; a long text scrolls above them."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("verdict")
        self.verdict: Verdict | None = None
        self.failed = False  # a finished run whose verdict couldn't be made
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(22, 20, 22, 20)
        self.lay.setSpacing(0)

        header = QHBoxLayout()
        self.title = _label("muted", 8.25, BOLD, micro=True)
        self.title.setMinimumHeight(28)  # the chip's
        self.chip = Pill(8.25, BOLD, (12, 5), micro=True)
        header.addWidget(self.title, 1)
        header.addWidget(self.chip)
        self.lay.addLayout(header)
        self.lay.addSpacing(8)

        self.scroll_area = Scroll(gap=0)
        self.lay.addWidget(self.scroll_area, 1)
        self.body = QWidget()
        self.body_lay = body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        self.placeholder, self.answer = QWidget(), QWidget()
        self._fill_placeholder()
        self._fill_answer()
        body.addWidget(self.placeholder, 1)
        body.addWidget(self.answer, 1)
        self.scroll_area.set_content(self.body)
        self.inline = False

        line = QFrame()
        line.setObjectName("line")
        line.setFixedHeight(1)
        self.lay.addSpacing(12)
        self.lay.addWidget(line)
        self.lay.addSpacing(14)
        self.copy_btn = PrimaryButton()
        self.save_btn = Button("ghost", 10, MEDIUM, 36)
        report = QHBoxLayout()
        report.setSpacing(8)
        report.addWidget(self.copy_btn, 1)
        report.addWidget(self.save_btn)
        self.set_report_enabled(False)
        self.steamstat_btn = Button("ghost", 10, MEDIUM, 36)
        self.steamstat_btn.setText("steamstat.us")
        self.isdown_btn = Button("ghost", 10, MEDIUM, 36)
        links = QHBoxLayout()
        links.setSpacing(8)
        for button in (self.steamstat_btn, self.isdown_btn):
            _set_button_icon(button, "out", TEXT3, after=True)
            links.addWidget(button, 1)
        self.lay.addLayout(report)
        self.lay.addSpacing(10)
        self.lay.addLayout(links)
        self.clear()

    def _fill_placeholder(self) -> None:
        lay = QVBoxLayout(self.placeholder)
        lay.setContentsMargins(0, 12, 0, 12)
        lay.setSpacing(0)
        center = Qt.AlignmentFlag.AlignHCenter
        self.hint = _label("muted", 10, wrap=True)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.outcomes = _label("muted", 8.25, BOLD, micro=True)
        lay.addStretch(1)
        lay.addWidget(Painted(64, _draw_server_tile), 0, center)
        lay.addSpacing(16)
        lay.addWidget(self.hint)
        lay.addSpacing(22)
        lay.addWidget(self.outcomes, 0, center)
        self.outcome_chips: dict[Side, Pill] = {}
        for pair in ((Side.YOU, Side.ISP), (Side.VALVE, Side.PC)):
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addStretch(1)
            for side in pair:
                self.outcome_chips[side] = Pill(8.25, BOLD, (11, 5), micro=True)
                row.addWidget(self.outcome_chips[side])
            row.addStretch(1)
            lay.addSpacing(10)
            lay.addLayout(row)
        lay.addStretch(1)

    def _fill_answer(self) -> None:
        lay = QVBoxLayout(self.answer)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.headline = _label("headline", 15, BOLD, wrap=True)
        self.explanation = _label("explanation", 10, wrap=True)
        self.advice_title = _label("cardTitle", 10.5, SEMIBOLD)
        self.advice: list[Advice] = []  # as many rows as the longest verdict so far needed; the spare ones are hidden
        self.advice_lay = QVBoxLayout()
        self.advice_lay.setSpacing(10)
        lay.addWidget(self.headline)
        lay.addSpacing(10)
        lay.addWidget(self.explanation)
        lay.addSpacing(18)
        lay.addWidget(self.advice_title)
        lay.addSpacing(10)
        lay.addLayout(self.advice_lay)
        lay.addStretch(1)

    def set_inline(self, inline: bool) -> None:
        """In the one-column window the card is part of the scrolled column, as tall as its text: no second scroll
        area inside the first."""
        if inline == self.inline:
            return
        self.inline = inline
        if inline:
            self.scroll_area.takeWidget()
            self.body_lay.setContentsMargins(0, 0, 0, 0)
            self.lay.insertWidget(self.lay.indexOf(self.scroll_area), self.body)
            self.body.show()
        else:
            self.lay.removeWidget(self.body)
            self.scroll_area.set_content(self.body)
        self.scroll_area.setVisible(not inline)

    def set_report_enabled(self, enabled: bool) -> None:
        self.copy_btn.setEnabled(enabled)
        self.save_btn.setEnabled(enabled)

    def show_verdict(self, verdict: Verdict | None) -> None:
        """A finished run's verdict; None when it couldn't be made, which the card then says."""
        self._show(verdict, failed=verdict is None)

    def clear(self) -> None:
        self._show(None)

    def _show(self, verdict: Verdict | None, *, failed: bool = False) -> None:
        self.verdict, self.failed = verdict, failed
        border = f"QFrame#verdict {{ border-color: {_rgba(SIDE_COLORS[verdict.side], 0.45)}; }}" if verdict else ""
        self.setStyleSheet(border)
        self.chip.setVisible(verdict is not None)
        self.answer.setVisible(verdict is not None)
        self.placeholder.setVisible(verdict is None)
        for widget in (self.outcomes, *self.outcome_chips.values()):
            widget.setVisible(not failed)  # no answer is possible any more
        self.scroll_area.verticalScrollBar().setValue(0)
        self.retranslate()
        self.update()

    def retranslate(self) -> None:
        """The verdict in the current language: its texts through `render()`, the chip looked up from its side."""
        self.title.setText(t("report.verdict"))
        self.hint.setText(t("gui.verdict_failed", about=t("gui.about")) if self.failed else t("gui.verdict_placeholder"))
        self.outcomes.setText(t("gui.outcomes"))
        for side, chip in self.outcome_chips.items():
            chip.set_side(side, filled=False)
        self.advice_title.setText(t("report.advice"))
        self.isdown_btn.setText(t("gui.outage_reports"))
        verdict = self.verdict
        if verdict:
            self.chip.set_side(verdict.side, filled=True)
        else:
            self.chip.clear()
        self.headline.setText(render(verdict.headline) if verdict else "")
        self.explanation.setText(render(verdict.explanation) if verdict else "")
        tips = [render(tip) for tip in verdict.advice] if verdict else []
        while len(self.advice) < len(tips):
            self.advice.append(Advice(len(self.advice) + 1))
            self.advice_lay.addWidget(self.advice[-1])
        for i, row in enumerate(self.advice):
            row.text.setText(tips[i] if i < len(tips) else "")
            row.setVisible(i < len(tips))

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)  # the glass
        p = _painter(self)
        rect = _clip_to_card(p, self)
        if self.verdict:
            top = QPointF(rect.left() + rect.width() / 4, -75)  # above the card: only its lower part is seen
            _draw_glow(p, top, 1.25 * rect.width(), 170, SIDE_COLORS[self.verdict.side], 0.22)
        _draw_button_glow(p, self.copy_btn)


# -- small windows over the main one ------------------------------------------------------- #
class Dialog(QDialog):
    """A window over the main one, in its look whatever the system's theme is: a text, and a button that closes it. Made
    anew each time it opens, in the language of that moment: the main window can't be used until it is closed."""

    def __init__(self, parent: QWidget, title: str, text: str = "") -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(title)
        self.setFixedWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24 - LINK_PAD, 22, 24, 20)  # a link starts further left than a text, so its letters line up
        lay.setSpacing(20)
        self.body = QVBoxLayout()
        self.body.setSpacing(6)
        lay.addLayout(self.body)
        if text:
            self.add_text(text)
        self.buttons = QHBoxLayout()
        self.buttons.setContentsMargins(LINK_PAD, 0, 0, 0)
        self.buttons.setSpacing(8)
        self.buttons.addStretch(1)
        self.close_btn = self.add_button(t("gui.close"), self.accept)
        self.close_btn.setDefault(True)
        lay.addLayout(self.buttons)
        _dark_title_bar(self)

    def open(self) -> None:
        self.close_btn.setFocus()
        super().open()
        self.close_btn.set_keyboard(False)  # Qt gives the focus as if Tab was pressed, but nobody used the keyboard yet

    def add_text(self, text: str, name: str = "explanation", pt: float = 10, weight: QFont.Weight = REGULAR) -> None:
        label = _label(name, pt, weight, wrap=True)
        label.setContentsMargins(LINK_PAD, 0, 0, 0)
        label.setText(text)
        self.body.addWidget(label)

    def add_button(self, text: str, action: Callable[[], object], at: int = -1) -> Button:
        button = Button("ghost", 10, MEDIUM, 36)
        button.setText(text)
        button.clicked.connect(lambda _checked=False: action())
        self.buttons.insertWidget(at, button)
        return button


def _licenses_folder() -> Path | None:
    """The license texts the Microsoft Store's package carries next to the program (`make_msix.py`); None elsewhere, where
    each part was installed by itself, with its own."""
    folder = Path(sys.executable).with_name("licenses")
    return folder if getattr(sys, "frozen", False) and folder.is_dir() else None


def open_source_parts() -> list[tuple[str, str]]:
    """The open-source parts the app runs on, each with its version where it says one, and its license. Named as in
    `make_msix.COMPONENTS`; the last two are there in the Windows build only."""
    lgpl = "GNU LGPL v3"
    parts = [
        (f"Python {platform.python_version()}", "PSF License Version 2"),
        (f"Qt {qVersion()}", lgpl),
        (f"Qt for Python (PySide6) {PYSIDE_VERSION}", lgpl),
        (" ".join(ssl.OPENSSL_VERSION.split()[:2]), "Apache License 2.0"),
    ]
    if getattr(sys, "frozen", False):
        parts += [("libffi", "MIT License"), ("PyInstaller", "GNU GPL v2+, Bootloader Exception")]
    return parts


def _open_url(url: str) -> Callable[[], object]:
    return lambda: QDesktopServices.openUrl(QUrl(url))


class AboutDialog(Dialog):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, t("gui.about"))
        header = QHBoxLayout()
        header.setContentsMargins(LINK_PAD, 0, 0, 0)
        header.setSpacing(12)
        icon = app_icon()
        header.addWidget(Painted(40, lambda p, rect: icon.paint(p, rect.toRect())))
        name = _label("title", 13, BOLD)
        name.setText(f"{APP_NAME} {__version__}")
        header.addWidget(name, 1)
        self.body.addLayout(header)
        self.body.addSpacing(8)
        self.add_text(t("gui.about.license"))
        self.body.addSpacing(10)
        self.add_text(t("gui.about.parts"), "cardTitle", 10.5, SEMIBOLD)
        for part, license_name in open_source_parts():
            self.add_text(f"{part} · {license_name}", "muted", 9.5)
        self.folder = _licenses_folder()
        self.licenses_btn = Button("link", 9, REGULAR)
        self.licenses_btn.setText(t("gui.about.license_texts"))
        self.licenses_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))))
        self.licenses_btn.setVisible(self.folder is not None)
        self.body.addWidget(self.licenses_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.github_btn = self.add_button("GitHub", _open_url(GITHUB_URL), 0)
        self.sponsor_btn = self.add_button(t("gui.about.sponsor"), _open_url(SPONSORS_URL), 1)
        for button in (self.github_btn, self.sponsor_btn):
            _set_button_icon(button, "out", TEXT3, after=True)
        for first, second in pairwise((self.licenses_btn, self.github_btn, self.sponsor_btn, self.close_btn)):
            QWidget.setTabOrder(first, second)


# -- the window ------------------------------------------------------------------------- #
def _verdict(results: dict[str, CheckResult], screen: Screen | None, game: Game) -> Verdict | None:
    """`decide()`, or None when it fails: a bug in one rule must not cost the player the results, nor leave the window on
    "Checking…" for ever."""
    try:
        return decide(results, screen, game)
    except Exception:  # noqa: BLE001 - whatever a rule trips over; the window says that there is no verdict
        traceback.print_exc()  # for a terminal; a windowed program has none, and nothing is printed
        return None


class CheckWorker(QThread):
    check_started = Signal(str)
    check_done = Signal(object)
    all_done = Signal(object, object)  # the results, and the verdict or None (`_verdict()`)
    game: Game = DOTA2
    screen: Screen | None = None  # what the player said the game shows when the run started (WL-148)

    def run(self) -> None:
        results = run_checks(
            on_start=lambda spec: self.check_started.emit(spec.key),
            on_result=self.check_done.emit,
            game=self.game,
        )
        self.all_done.emit(results, _verdict(results, self.screen, self.game))


class TopBar(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("topbar")
        self.setFixedHeight(52)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 0, 8, 0)
        lay.setSpacing(0)
        icon = app_icon()
        title = _label("title", 13, BOLD)
        title.setText(APP_NAME)
        self.version = Pill(8.25, MEDIUM, (9, 3))
        self.version.setText(f"v{__version__}")
        self.version.set_colors(TEXT2, _color("#ffffff", 0.06), _color("#ffffff", 0.10))
        lay.addWidget(Painted(26, lambda p, rect: icon.paint(p, rect.toRect())))
        lay.addSpacing(11)
        lay.addWidget(title)
        lay.addSpacing(11)
        lay.addWidget(self.version)
        lay.addSpacing(8)
        self.about_btn = Button("link", 9, MEDIUM)
        lay.addWidget(self.about_btn)
        lay.addStretch(1)
        # The language switcher: each language under its own name, so a player finds theirs in any language.
        self.languages = Segments("lang", {code: (LANGUAGE_LABELS[code], LANGUAGE_NAMES[code]) for code in LANGUAGES})
        lay.addWidget(self.languages)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(WINDOW_MIN)
        self.resize(WINDOW)
        self.worker: CheckWorker | None = None
        self.results: dict[str, CheckResult] = {}
        self.verdict: Verdict | None = None
        self.running = False  # from start() to all_done: the worker thread may still be finishing after it
        self.finished = False  # a run ended and its results are shown, with a verdict or (`_verdict()`) without one
        self.current: CheckSpec | None = None  # the check that runs now, named next to the main button
        self.started_at = 0.0
        self.seconds = QTimer(self)  # ticks while a run goes on
        self.seconds.setInterval(1000)
        self.seconds.setTimerType(Qt.TimerType.PreciseTimer)  # a coarse one is late, and would skip a second now and then
        self.seconds.timeout.connect(self._show_status)
        self.copied, self.saved = QTimer(self), QTimer(self)  # while one is active, its button says "Copied ✓" / "Saved ✓"
        for timer in (self.copied, self.saved):
            timer.setSingleShot(True)
            timer.setInterval(1600)
            timer.timeout.connect(self._show_report_labels)

        self.topbar = TopBar()
        self.about_btn = self.topbar.about_btn
        self.about_btn.clicked.connect(self.show_about)
        self.lang_buttons = self.topbar.languages.buttons
        self.topbar.languages.picked.connect(self.switch_language)
        self.hero = HeroCard()
        self.subtitle, self.ring = self.hero.question, self.hero.ring
        self.run_btn, self.status_lbl = self.hero.run_btn, self.hero.status_lbl
        self.run_btn.clicked.connect(self.start)
        self.hero.game_chosen.connect(self._on_game)
        self.hero.screen_chosen.connect(self._on_screen)
        self.tiles = MetricTiles()
        self.route = RouteCard()
        self.checks_card = ChecksCard()
        self.rows = self.checks_card.rows
        self.verdict_card = VerdictCard()
        self.copy_btn, self.isdown_btn = self.verdict_card.copy_btn, self.verdict_card.isdown_btn
        self.save_btn = self.verdict_card.save_btn
        self.copy_btn.clicked.connect(self.copy_report)
        self.save_btn.clicked.connect(self.save_report)
        self.verdict_card.steamstat_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(STEAMSTAT_URL)))
        self.isdown_btn.clicked.connect(self._open_outage_reports)

        content = QWidget()
        self.column = QVBoxLayout(content)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(CARD_GAP)
        for card in (self.hero, self.tiles, self.route, self.checks_card):
            self.column.addWidget(card)
        self.column.addStretch(1)
        self.scroll_area = Scroll(gap=SCROLLBAR + SCROLLBAR_GAP)
        self.scroll_area.set_content(content)

        self.backdrop = backdrop = Backdrop()
        root = QVBoxLayout(backdrop)
        root.setContentsMargins(0, MARGIN_Y, 0, 0)
        root.setSpacing(COLUMN_GAP)
        top = QHBoxLayout()
        top.setContentsMargins(MARGIN_X, 0, MARGIN_X, 0)
        top.addWidget(self.topbar)
        root.addLayout(top)
        self.columns = QHBoxLayout()
        self.columns.setSpacing(COLUMN_GAP - self.scroll_area.gap)  # the rest of the gap is the scroll area's own
        self.side_column = QVBoxLayout()  # empty in a narrow window
        self.side_column.setContentsMargins(0, 0, 0, MARGIN_Y)
        self.columns.addWidget(self.scroll_area, 1)
        self.columns.addLayout(self.side_column)
        root.addLayout(self.columns, 1)
        self.setCentralWidget(backdrop)
        self.narrow: bool | None = None
        self._arrange(False)
        self.retranslate()
        for keys, action in (
            (QKeySequence(Qt.Key.Key_Return), self._on_enter),
            (QKeySequence(Qt.Key.Key_Enter), self._on_enter),  # the number pad's
            (COPY_KEYS, self.copy_btn.click),  # click(): nothing happens while the button is disabled
        ):
            shortcut = QShortcut(keys, self)
            shortcut.setAutoRepeat(False)  # a key held down would start one check after another
            shortcut.activated.connect(action)
        self.run_btn.setFocus()  # the one big action keeps the first focus, ahead of the switcher above it

    # -- layout --------------------------------------------------------------- #
    def resizeEvent(self, event: QResizeEvent) -> None:
        self._arrange(event.size().width() < TWO_COLUMNS)
        super().resizeEvent(event)

    def _arrange(self, narrow: bool) -> None:
        """Two columns, or one with the verdict right after the hero. The same widgets move between the layouts."""
        if narrow is self.narrow:
            return
        self.narrow = narrow
        focused = self.focusWidget()
        card, margins = self.verdict_card, self.column.contentsMargins()
        if narrow:
            self.side_column.removeWidget(card)
            card.setMinimumWidth(0)
            card.setMaximumWidth(16777215)  # QWIDGETSIZE_MAX: no fixed width any more
            self.column.insertWidget(1, card)
            self.columns.setContentsMargins(MARGIN_X, 0, MARGIN_X - self.scroll_area.gap, MARGIN_Y)
            margins.setBottom(0)
        else:
            self.column.removeWidget(card)
            card.setFixedWidth(VERDICT_WIDTH)
            self.side_column.addWidget(card)
            self.columns.setContentsMargins(MARGIN_X, 0, MARGIN_X, 0)  # the checks run to the window's bottom edge
            margins.setBottom(MARGIN_Y)
        self.column.setContentsMargins(margins)
        card.set_inline(narrow)
        card.show()  # Qt hides a widget that gets another parent
        self.tiles.square = narrow
        self.tiles.arrange()

        # Tab goes as the eye does: the verdict's buttons before the checks in one column, after them in two.
        answer = [card.scroll_area, self.copy_btn, self.save_btn, card.steamstat_btn, self.isdown_btn]
        checks = [row.toggle for row in self.rows.values()]
        order = [self.about_btn, *self.lang_buttons.values(), *self.hero.games.buttons.values(), self.hero.screen_btn, self.run_btn,
                 *(answer + checks if narrow else checks + answer), self.scroll_area]
        for first, second in pairwise(order):
            QWidget.setTabOrder(first, second)
        if focused is card.scroll_area and narrow:
            focused = self.scroll_area  # the card's own scroll area is hidden now
        if focused:
            focused.setFocus()

    # -- language ------------------------------------------------------------- #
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
        self.about_btn.setText(t("gui.about"))
        self.hero.retranslate()
        self._show_run_state()
        self._show_report_labels()
        self.tiles.retranslate()
        self.checks_card.retranslate()
        self.verdict_card.retranslate()

    def _show_run_state(self) -> None:
        """The main button, the line next to it, the ring and the route: before the first run, while one runs,
        after it."""
        done = self.finished
        label = t("gui.running" if self.running else "gui.run_again" if done else "gui.run")
        self.run_btn.setText(label)
        self.run_btn.setToolTip("" if self.running else _with_keys(label, ENTER))
        self._show_status()
        self.status_lbl.setStyleSheet(f"color: {RUNNING if self.running else TEXT2};")
        if not done:
            self.run_btn.setIcon(QIcon())
        elif self.run_btn.icon().isNull():
            _set_button_icon(self.run_btn, "again", "#ffffff")
        marks = {key: row.mark for key, row in self.rows.items()}
        caption = t("status.running") if self.running else t("gui.ready") if done else ""
        self.ring.show_marks(list(marks.values()), caption)
        self.route.show_marks(marks, self.verdict.side if self.verdict else None)

    def _show_status(self) -> None:
        """The line next to the main button: during a run what is checked now, and for how long the run has gone on."""
        if not self.running:
            self.status_lbl.setText(t("gui.ready" if self.finished else "gui.duration"))
            return
        seconds = round(time.monotonic() - self.started_at)
        parts = [f"{self.current.hint}…" if self.current else "", t("gui.elapsed", seconds=seconds) if seconds else ""]
        self.status_lbl.setText(" ".join(filter(None, parts)))

    def _show_report_labels(self) -> None:
        self.copy_btn.setText(f"{t('gui.copied')} ✓" if self.copied.isActive() else t("gui.copy_report"))
        self.copy_btn.setToolTip(_with_keys(t("gui.copy_report"), COPY_KEYS.toString(QKeySequence.SequenceFormat.NativeText)))
        self.save_btn.setText(f"{t('gui.saved')} ✓" if self.saved.isActive() else t("gui.save_report"))

    # -- actions -------------------------------------------------------------- #
    def _park_focus(self, *going: QWidget) -> None:
        """Puts the focus on the background before the widget that has it is disabled or hidden. Qt would move it on as if Tab
        was pressed, to a button nobody chose, and Enter would press that one; a window with no focus gives it to its first
        button when the user comes back to it. (Not hasFocus(): the window may be in the background.)"""
        if self.focusWidget() in going:
            self.backdrop.setFocus()

    def _forget_run(self) -> None:
        """The window as before the first run: nothing measured, no verdict, nothing to copy."""
        self._park_focus(self.copy_btn, self.save_btn, *(row.toggle for row in self.rows.values()))
        self.results = {}
        self.verdict = None
        self.finished = False
        self.current = None
        self.verdict_card.clear()
        self.tiles.show_results({})
        self.verdict_card.set_report_enabled(False)
        for row in self.rows.values():
            row.set_pending()

    def _lock_choices(self, locked: bool) -> None:
        """The game and the answer are read when a run starts, and its verdict is made for them."""
        choices = (*self.hero.games.buttons.values(), self.hero.screen_btn)
        if locked:
            self._park_focus(*choices)
        for button in choices:
            button.setEnabled(not locked)

    def _on_enter(self) -> None:
        """Enter starts the check, unless Tab has led to another button: then it presses that one, whose ring shows. Else
        Enter on "Copy report" would throw away the results it was about to copy."""
        focused = self.focusWidget()
        (focused if isinstance(focused, Button) and focused.keyboard else self.run_btn).click()

    def start(self) -> None:
        if self.worker and self.worker.isRunning():
            return
        self._forget_run()
        self.running = True
        self.started_at = time.monotonic()
        self.seconds.start()
        self._park_focus(self.run_btn)
        self.run_btn.setEnabled(False)
        self._lock_choices(True)
        self._show_run_state()

        self.worker = CheckWorker(self)
        self.worker.game = self.hero.game
        self.worker.screen = self.hero.answer
        self.worker.check_started.connect(self._on_started)
        self.worker.check_done.connect(self._on_done)
        self.worker.all_done.connect(self._on_all_done)
        self.worker.finished.connect(self._on_thread_end)
        self.worker.start()

    def _on_started(self, key: str) -> None:
        self.rows[key].set_running()
        self.current = self.rows[key].spec
        self._show_run_state()

    def _on_done(self, res: CheckResult) -> None:
        self.results[res.key] = res
        self.rows[res.key].set_result(res)
        self.tiles.show_results(self.results)
        self._show_run_state()

    def _on_all_done(self, results: dict[str, CheckResult], verdict: Verdict | None) -> None:
        self.results = results
        self.verdict = verdict
        self.running = False
        self.finished = True
        self.seconds.stop()
        self.current = None
        self.verdict_card.set_report_enabled(True)  # every button first: whatever fails while drawing, the window works
        self.run_btn.setEnabled(True)
        self._lock_choices(False)
        if self.focusWidget() in (None, self.centralWidget()):
            self.run_btn.setFocus()  # back where start() took it from, unless the user moved on
        for row in self.rows.values():
            if row.running:  # the run broke off in this check
                row.set_pending()
        self._show_run_state()
        self.verdict_card.show_verdict(verdict)

    def _on_thread_end(self) -> None:
        """The thread is over, and `all_done` came before this. When it didn't, something outside the checks crashed: the run
        ends with the results so far and no verdict, in place of "Checking…" for ever."""
        if self.running and self.worker and not self.worker.isRunning():  # not a late signal of the run before
            self._on_all_done(self.results, None)

    def _on_game(self, game: Game) -> None:
        """Another game: its name in the texts, and nothing of a finished run left. Those relays, that Game Coordinator
        and that verdict were the other game's. Never during a run: the selector is locked then."""
        for spec in checks_for(game):
            self.rows[spec.key].spec = spec
        if game.outages_url is None:
            self._park_focus(self.isdown_btn)
        self.isdown_btn.setVisible(game.outages_url is not None)  # another game's page would mislead
        self._forget_run()
        self._show_run_state()

    def _open_outage_reports(self) -> None:
        if url := self.hero.game.outages_url:
            QDesktopServices.openUrl(QUrl(url))

    def _on_screen(self, screen: Screen | None) -> None:
        """The player says what the game shows: a finished run's verdict is made again from the same results at
        once, so nobody has to wait for another run. Before the first run, and during one (`start()` forgets the last,
        and the button is locked), there is nothing to make again."""
        if not self.finished:
            return
        self.verdict = _verdict(self.results, screen, self.hero.game)
        self.verdict_card.show_verdict(self.verdict)
        self._show_run_state()

    def _report(self) -> str:
        return build_report(self.results, self.verdict, self.hero.game)

    def copy_report(self) -> None:
        QGuiApplication.clipboard().setText(self._report())
        self.copied.start()  # a second copy within the 1.6 s starts it again, so the ✓ stays its full time
        self._show_report_labels()

    def save_report(self) -> None:
        """The same text into a file, where the player says; nothing is written without that."""
        if not (path := self._ask_for_file()):
            return
        try:
            path.write_text(self._report(), encoding="utf-8-sig")  # the mark tells older Windows programs it is UTF-8
        except OSError:  # no right to write there, a full disk, a drive that is gone
            Dialog(self, t("gui.save_report"), t("gui.save_failed")).open()
            return
        self.saved.start()
        self._show_report_labels()

    def _ask_for_file(self) -> Path | None:
        """The system's own "Save as" window, with a name that says when; None when the player closes it."""
        documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        dialog = QFileDialog(self, t("gui.save_report"), documents, f"{t('gui.text_files')} (*.txt)")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix("txt")  # added before the window asks about replacing a file
        dialog.selectFile(f"{APP_NAME}-{datetime.now().astimezone():%Y-%m-%d-%H%M}.txt")
        chosen = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()
        return Path(dialog.selectedFiles()[0]) if chosen else None

    def show_about(self) -> None:
        AboutDialog(self).open()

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


def _dark_title_bar(win: QWidget) -> None:
    """The system draws the title bar: ask for the dark one, like the window. A Mac then draws everything of the app's
    dark, its "Save as" window too. An older Windows 10 doesn't know the attribute and keeps its light bar."""
    if sys.platform == "darwin":
        QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    with contextlib.suppress(AttributeError, OSError):
        dwmapi = ctypes.WinDLL("dwmapi", winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)
        set_attribute = dwmapi.DwmSetWindowAttribute
        set_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.LPCVOID, wintypes.DWORD]
        set_attribute.restype = ctypes.c_long  # HRESULT; a failure only leaves the light bar
        dark = wintypes.BOOL(True)
        set_attribute(win.winId(), DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark), ctypes.sizeof(dark))


def _application() -> QApplication:
    """The one QApplication, with the app's name and icon (the window, the message box and the taskbar)."""
    _own_taskbar_button()  # first: Windows wants the app ID set before the process makes any window
    app = QApplication.instance()
    if not isinstance(app, QApplication):  # none yet
        app = QApplication(sys.argv)
        _leave_the_dock_icon_alone(app)  # before the first window
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(app_icon())
    return app


def _leave_the_dock_icon_alone(app: QApplication) -> None:
    """On a Mac, Qt asks the system for its generic app icon when the first window gets the focus, to see whether the Dock
    should show that window's icon. The answer took 1 to 4 s on GitHub's Macs, and on one (Intel, macOS 26) it never came: the
    window stayed frozen (WL-174). `setWindowIcon()` gives the Dock our icon anyway, so Qt needn't ask."""
    if sys.platform == "darwin":
        with warnings.catch_warnings(action="ignore"):  # PySide warns when nothing was listening
            app.focusWindowChanged.disconnect()  # everyone: Qt's own listener has no name here


def show_error(message: str) -> None:
    """A command-line mistake, shown where a windowed program has no console (`__init__.usage_error`)."""
    _message_box(QMessageBox.Icon.Warning, message)


def show_message(message: str) -> None:
    """What `--help` and `--version` print, where there is no console (`__init__.say`)."""
    _message_box(QMessageBox.Icon.Information, message)


def _message_box(icon: QMessageBox.Icon, message: str) -> None:
    _app = _application()  # kept in a name: Qt needs it alive for the box
    box = QMessageBox(icon, APP_NAME, message)
    box.setTextFormat(Qt.TextFormat.PlainText)  # it quotes what was typed: Qt would read `<b>` in it as markup
    box.exec()


def style_app(app: QApplication) -> QApplication:
    """The app's look: its font and style sheet. `run_gui()` and the Store screenshots
    (`packaging/store/make_screenshots.py`) both use it, so the screenshots show the real window."""
    if sys.platform == "win32":
        # Windows 11's font has no Armenian letters: those come from Segoe UI, the whole font on Windows 10. Not
        # "Segoe UI Variable Text": that name has no semibold, and Qt would take the bold.
        variable = ["Segoe UI Variable"] if "Segoe UI Variable" in QFontDatabase.families() else []
        app.setFont(_font(QFont([*variable, "Segoe UI"]), 10))
    app.setPalette(QPalette(QColor(SOLID), QColor(SOLID)))  # for what Qt draws itself: a Linux without its own file window
    app.setStyleSheet(STYLE)
    return app


def _fit_to_screen(win: QWidget) -> None:
    """On a small or scaled-up screen (1920 × 1080 at 125 %) the whole window must fit: the verdict's buttons are at
    its bottom."""
    room = win.screen().availableSize() - QSize(0, 40)  # the title bar
    win.setMinimumSize(WINDOW_MIN.boundedTo(room))
    win.resize(WINDOW.boundedTo(room))


def _settings() -> QSettings:
    """Where the player's last language and game are kept, on this computer only: Windows' registry (HKCU), a preferences
    file on a Mac, a file in ~/.config on Linux."""
    settings = QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, APP_NAME, APP_NAME)
    settings.setFallbacksEnabled(False)  # the app's own values only, none set for every program or every user
    return settings


def _remembered(settings: QSettings) -> tuple[str | None, Game | None]:
    """The language and the game chosen last; None for one never chosen, or a value that is none of ours: the settings can
    be edited by hand, or come from a newer version."""
    language, game = settings.value("language"), settings.value("game")
    return (language if isinstance(language, str) and language in LANGUAGES else None,
            GAMES.get(game) if isinstance(game, str) else None)


def _remember_choices(win: MainWindow, settings: QSettings) -> None:
    """Only what the player picks in the window is kept: `--lang` and `--game` are for one start."""
    win.topbar.languages.picked.connect(lambda code: settings.setValue("language", code))
    win.hero.games.picked.connect(lambda key: settings.setValue("game", key))


def run_gui(game: Game | None = None, language: str | None = None) -> int:
    """`game` and `language` are the command line's, None when not typed: then the player's last choice counts. `main()` has
    set `language`, or the computer's, already."""
    app = style_app(_application())
    settings = _settings()
    last_language, last_game = _remembered(settings)
    if language is None and last_language:
        set_language(last_language)
    win = MainWindow()
    win.hero.choose_game(game or last_game or DOTA2)
    _remember_choices(win, settings)
    _fit_to_screen(win)
    _dark_title_bar(win)  # before show(), or the bar would flash white
    win.show()
    return app.exec()

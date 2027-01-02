"""WL-174 trial: how wide the system font is, offscreen and on the real screen."""
import sys
from PySide6.QtGui import QFont, QFontMetricsF, QGuiApplication
from PySide6.QtWidgets import QApplication, QLabel
from wholagged import gui
from wholagged.locales import LANGUAGE_NAMES
app = QApplication(["x", "-platform", sys.argv[1]])
gui.style_app(app)
base = QLabel().font()
screen = QGuiApplication.primaryScreen()
print(sys.argv[1], "| font", base.family(), base.pointSizeF(), "| dpi", screen.logicalDotsPerInch(), "| ratio", screen.devicePixelRatio(), "| fitting", gui._fitting(base.family()))
for pt in (8.25, 10, 15, 100):
    for weight in (QFont.Weight.Normal, QFont.Weight.DemiBold):
        f = QFont(base.family()); f.setPointSizeF(pt * gui.FONT_SCALE); f.setWeight(weight)
        m = QFontMetricsF(f)
        print("  ", pt, weight.name, {c: round(m.horizontalAdvance(n) * 100 / pt) for c, n in LANGUAGE_NAMES.items()})

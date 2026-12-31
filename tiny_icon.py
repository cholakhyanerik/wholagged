"""The smallest Qt window with an icon of its own, and none of our code."""
import faulthandler, sys, time
faulthandler.dump_traceback_later(15, exit=True)
t = time.monotonic(); say = lambda *a: print(f"tiny with icon {time.monotonic()-t:5.1f}", *a, flush=True)
from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication([]); pix = QPixmap(64, 64); pix.fill("red"); app.setWindowIcon(QIcon(pix))
w = QLabel("hello"); w.show(); say("shown")
QTimer.singleShot(1000, app.quit); app.exec(); say("done")

"""The smallest Qt window: does the event loop run here at all?"""
import faulthandler, sys, time
faulthandler.dump_traceback_later(12, exit=True)
t = time.monotonic(); say = lambda *a: print(f"tiny {time.monotonic()-t:5.1f}", *a, flush=True)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication([]); say("app", app.platformName())
w = QLabel("hello"); w.show(); say("shown")
QTimer.singleShot(3000, lambda: (say("timer; has the focus:", app.focusWindow() is not None), app.quit()))
app.exec(); say("done")

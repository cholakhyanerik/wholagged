"""The real window on a real display (WL-169): start a live check, wait for the verdict, take a picture."""
import sys, time
from PySide6.QtCore import QTimer
from wholagged import gui, i18n

i18n.set_language(sys.argv[2] if len(sys.argv) > 2 else "en")
app = gui.style_app(gui._application())
win = gui.MainWindow()
gui._fit_to_screen(win)
win.show()
began, done = time.monotonic(), []
finish = win._on_all_done
win._on_all_done = lambda results, verdict: (finish(results, verdict), done.append((results, verdict)))
QTimer.singleShot(500, win.start)

def look():
    if done:
        results, verdict = done[0]
        print("platform:", app.platformName(), "| visible:", win.isVisible(), "| exposed:", win.windowHandle().isExposed(),
              "| size:", win.width(), "x", win.height(), "| font:", app.font().family())
        print(f"{time.monotonic() - began:.1f} s |", ", ".join(f"{k} {r.status}" for k, r in results.items()))
        print("verdict:", verdict.headline)
        print("picture:", win.grab().save(sys.argv[1]))
        app.exit(0)
    elif time.monotonic() - began > 90:
        print("no verdict in 90 s"); app.exit(1)
timer = QTimer(); timer.timeout.connect(look); timer.start(500)
sys.exit(app.exec())

"""WL-174 trial (never merged): a Qt window with the keyboard focus on a Mac. Usage: mac_trial.py tiny|ours <out dir> <lang>"""
import faulthandler
import os
import subprocess
import sys
import threading
import time

CASE, OUT, LANG = sys.argv[1:4]
LIMIT = 55
T0 = time.monotonic()
beat = [T0]
gaps = []


def say(*a):
    print(f"[{CASE} {LANG} {time.monotonic() - T0:5.1f}]", *a, flush=True)


def watch():
    sampled = False
    while True:
        time.sleep(0.5)
        silent = time.monotonic() - beat[0]
        if silent > 6 and not sampled:
            sampled = True
            say(f"FROZEN for {silent:.0f} s, sampling")
            path = f"{OUT}/sample-{CASE}-{LANG}.txt"
            subprocess.run(["/usr/bin/sample", str(os.getpid()), "2", "-file", path], capture_output=True, timeout=40)
            with open(path, errors="replace") as f:
                lines = f.read().splitlines()
            keep = [l[:200] for l in lines if any(w in l for w in ("QCocoa", "iconFor", "IconServices", "NSWorkspace", "NSMenu", "mach_msg", "_dispatch", "AX"))]
            print("\n".join(keep[:45]), flush=True)
        if time.monotonic() - T0 > LIMIT:
            say(f"GAVE UP, silent for {silent:.1f} s")
            faulthandler.dump_traceback()
            os._exit(3)


def crash(kind, exc, tb):
    import traceback
    traceback.print_exception(kind, exc, tb)
    sys.stderr.flush()
    os._exit(4)


sys.excepthook = crash
threading.Thread(target=watch, daemon=True).start()
from PySide6.QtCore import QLibraryInfo, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel


def start_beat(parent):
    timer = QTimer(parent)

    def tick():
        now = time.monotonic()
        if now - beat[0] > 1:
            gaps.append(round(now - beat[0], 1))
            say(f"came back after {gaps[-1]} s")
        beat[0] = now

    timer.timeout.connect(tick)
    timer.start(100)


if CASE == "tiny":
    app = QApplication([])
    say("app", app.platformName(), "Qt", QLibraryInfo.version().toString())
    w = QLabel("hello")
    w.resize(300, 200)
    w.show()
    w.raise_()
    w.activateWindow()
    start_beat(w)
    QTimer.singleShot(4000, lambda: (say("active:", w.isActiveWindow(), "focus window:", app.focusWindow() is not None,
                                         "gaps:", gaps), app.exit(0)))
    sys.exit(app.exec())

from wholagged import gui
from wholagged.games import DOTA2

made = gui.MainWindow


def window():
    win = made()
    start_beat(win)
    done = []
    finish = win._on_all_done
    win._on_all_done = lambda results, verdict: (finish(results, verdict), done.append((results, verdict)))

    def go():
        app = QApplication.instance()
        win.raise_()
        win.activateWindow()
        QTest.qWait(700)
        say("active:", win.isActiveWindow(), "| focus:", type(app.focusWidget()).__name__,
            "| it is the main button:", app.focusWidget() is win.run_btn)
        QTest.keyClick(app.focusWidget() or win, Qt.Key.Key_Return)
        say("Enter pressed, running:", win.running)
        if not win.running:
            win.start()

    def look():
        if done:
            results, verdict = done[0]
            app = QApplication.instance()
            say("visible:", win.isVisible(), "exposed:", win.windowHandle().isExposed(), "active:", win.isActiveWindow(),
                win.width(), "x", win.height(), app.font().family(), "gaps:", gaps)
            say(", ".join(f"{k} {r.status}" for k, r in results.items()))
            say("verdict:", verdict.headline)
            if sys.platform == "darwin":
                subprocess.run(["/usr/sbin/screencapture", "-x", f"{OUT}/screen-{LANG}.png"], timeout=20)
            say("picture:", win.grab().save(f"{OUT}/window-{LANG}.png"))
            about = gui.AboutDialog(win)
            about.open()
            QTest.qWait(800)
            say("About open and active:", about.isVisible(), about.isActiveWindow())
            about.close()
            app.exit(0)

    QTimer.singleShot(1200, go)
    timer = QTimer(win)
    timer.timeout.connect(look)
    timer.start(500)
    return win


gui.MainWindow = window
from wholagged.i18n import set_language

set_language(LANG)
say("starting run_gui()")
sys.exit(gui.run_gui(DOTA2, LANG))

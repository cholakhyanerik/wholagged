---
paths:
  - "src/wholagged/gui.py"
---

# The window (`gui.py`)

## Threads
- Qt lives only in `gui.py`.
- The checks run in `CheckWorker` (a `QThread`). The UI is updated only through its signals, never from
  the worker thread directly.
- Nothing slow on the GUI thread (rule 3).

## Text and safety
- Text from Valve is shown as plain text (`Qt.TextFormat.PlainText`).
- Rich text only for our own strings, escaped with `_html`.
- Opened URLs are constants.
- `show_error()` is a native message box for command-line mistakes, called before any window (no
  `MainWindow`, no style sheet). It quotes what was typed, so it is `PlainText`: Qt's auto-detection would
  turn `<a href=…>` into a link, which QMessageBox opens.
- Labels go through `t()` (`.claude/rules/i18n.md`); don't add new inline strings. Status words and
  chips are `t(f"status.{status}")` / `t(f"side.{side}.chip")`; their colours stay in `STATUS_COLORS` /
  `SIDE_COLORS`. Arrows and ✓ are code (`_details_label()`), not part of a text.

## The language switch
- ՀԱՅ / РУС / ENG in the header: checkable `lang` buttons in an exclusive `QButtonGroup`, named from
  `locales.LANGUAGE_LABELS` (accessible name and tooltip `LANGUAGE_NAMES`). `switch_language()` →
  `set_language()` → `retranslate()`; the checks go on.
- One place sets each text: `retranslate()` of `MainWindow`, `CheckRow` and `VerdictCard`. Widgets are made
  empty, and the normal flow (`set_pending()`, `set_running()`, `set_result()`, `show_verdict()`,
  `_show_run_state()`) calls the same code. A new label is set in `retranslate()`, never once in
  `__init__`, or it stays in the old language after a switch.
- Texts come from state, never from the label last set: the window's `running` (its own flag: `all_done`
  arrives before the thread ends), `current` (the check named next to the main button) and `verdict`;
  a row's `result` and `running`; the card's `verdict`; `copied.isActive()` (a single-shot `QTimer`, 1.6 s)
  for "Copied ✓".
- Result and verdict texts always go through `render()`: one made in the old language can arrive after a
  switch (`check_done` is queued). Advice is `_html(render(a))`: rendered first, escaped after.
- The state word, the chip and the Details toggle are plain `t()` words, looked up again from
  `res.status`, `verdict.side` and `details_open()`. `details_open()` is `not isHidden()`: `isVisible()` is
  False while the window itself is hidden or not shown yet.
- The run button keeps the first focus (`setFocus()`): the switcher comes first in the tab order.
- Tests: `tests/test_gui.py` (`.claude/rules/tests.md`).

## Design (reuse it, don't invent new styles)
- Dark theme: background `#111317`, card `#1a1d23`, raised `#21252c`, border `#2b3038`, text `#e9e7e4`,
  muted `#8d939e`, accent (primary button, progress) `#c8402e` (hover `#d9503d`), running `#58a6ff`.
- Status colours: OK `#3fb950`, WARN `#d29922`, FAIL `#f85149`, SKIP `#6e7681`.
- Verdict-side chips: you `#f85149`, provider `#d29922`, Valve `#a371f7`, PC / fine `#3fb950`.
- Components by object name: `card` (radius 10, 1 px border), `primary` / `link` buttons (radius 8),
  `lang` buttons (the switcher: 9 pt semibold, muted; the checked one has text colour and an accent border),
  `title` 21 pt bold, `headline` 15 pt bold, `rowTitle` 11 pt semibold, `muted`, `details` 9 pt.
- Segoe UI 10 on Windows. Window 760×860, margins 28/24, spacing 12.

## App, icon and taskbar
- `_application()` is the one place that makes the `QApplication` and gives it the name and the icon, for
  `run_gui()` and for `show_error()`'s box alike.
- `style_app()` gives the app its font (Segoe UI 10 on Windows) and `STYLE`: `run_gui()` and the Store screenshots
  (`packaging/store/make_screenshots.py`) both call it. A visible change to the window means running that script
  again (`.claude/rules/packaging.md`).
- `app_icon()`: every `ICONS/wholagged-<px>.png` (generated: `.claude/rules/packaging.md`), the size taken
  from the name; a name that isn't a number is skipped, never an error. Qt checks each file's format here and
  decodes a size only when it is drawn.
- `_own_taskbar_button()` runs first, before any window: on Windows, when not frozen (uvx runs python.exe),
  `SetCurrentProcessExplicitAppUserModelID(APP_NAME)` gives the window its own taskbar button with the "w"
  instead of Python's (checked on a real taskbar). Never in the frozen build: in the MSIX the package
  assigns the ID, and another one would part the window from its Start menu entry.
- System DLLs load from System32 only (`ctypes.WinDLL(name, winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)`), here
  too; `test_every_system_dll_loads_from_system32_only` scans every module.

## UX principles
- One big obvious action.
- Results appear as each check finishes.
- Problem details open automatically.
- The verdict comes first.
- Every piece of advice is something the user can do now.
- Larger UX ideas become `ux` cards in TASKS.md (rule 15).

## Headless smoke test
`QT_QPA_PLATFORM=offscreen uv run python -c "from PySide6.QtWidgets import QApplication; from wholagged.gui import MainWindow; app = QApplication([]); w = MainWindow(); w.show(); app.processEvents(); print('gui ok')"`
- To look at the window in another language, call `i18n.set_language()` before `MainWindow()` and save
  `w.grab()` to a PNG in the scratchpad. The offscreen platform has no fonts of its own (every letter is a
  box): on Windows set `QT_QPA_FONTDIR=C:/Windows/Fonts` too.

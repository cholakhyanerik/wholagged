---
paths:
  - "src/wholagged/gui.py"
trigger: model_decision
description: "The window: threads, text safety, design tokens, UX principles, taskbar and icon, the headless smoke test. Read before changing src/wholagged/gui.py."
---

# The window (`gui.py`)

## Threads
- Qt lives only in `gui.py`.
- The checks run in `CheckWorker` (a `QThread`). The UI is updated only through its signals, never from
  the worker thread directly.
- Nothing slow on the GUI thread (rule 3).

## Text and safety
- Every label is plain text (`Qt.TextFormat.PlainText`): some of it comes from Valve. Labels are made with
  `_label()`, which sets it; the window has no rich text.
- Opened URLs are constants (`*_URL`: `test_web.py` wants each host in the privacy policy). The one local address is the
  package's own `licenses` folder (`_licenses_folder()`).
- `show_error()` is a native message box for command-line mistakes, called before any window (no
  `MainWindow`, no style sheet), and `show_message()` the same for `--help` and `--version`. The first quotes what was
  typed, so both are `PlainText`: Qt's auto-detection would turn `<a href=…>` into a link, which QMessageBox opens.
- Labels go through `t()` (`.claude/rules/i18n.md`); don't add new inline strings. Status words and
  chips are `t(f"status.{status}")` / `t(f"side.{side}.chip")`; their colours stay in `STATUS_COLORS` /
  `SIDE_COLORS`. Arrows, ✓ and the running hint's "…" are code (`_details_label()`), not part of a text.

## The language switch
- ՀԱՅ / РУС / ENG in the header: checkable `lang` buttons in an exclusive `QButtonGroup`, named from
  `locales.LANGUAGE_LABELS` (accessible name and tooltip `LANGUAGE_NAMES`). `switch_language()` →
  `set_language()` → `retranslate()`; the checks go on.
- One place sets each text: `retranslate()` of `MainWindow`, `HeroCard`, `CheckRow`, `MetricTile` and `VerdictCard`, and
  `show_marks()` of the ring and the route, called from `_show_run_state()`. Widgets are made empty, and the normal
  flow (`set_pending()`, `set_running()`, `set_result()`, `show_verdict()`, `_show_run_state()`) calls the same code.
  A new label is set in `retranslate()`, never once in `__init__`, or it stays in the old language after a switch.
- Texts come from state, never from the label last set: the window's `running` (its own flag: `all_done`
  arrives before the thread ends), `finished` (a run ended, with a verdict or without), `current` (the check named next
  to the main button) and `verdict`;
  a row's `result` and `running`; the card's `verdict` and `failed`; `copied.isActive()` / `saved.isActive()` (single-shot
  `QTimer`s, 1.6 s) for "Copied ✓" / "Saved ✓" (`_show_report_labels()`).
- Result and verdict texts always go through `render()`: one made in the old language can arrive after a
  switch (`check_done` is queued).
- The state word, the chip and the Details toggle are plain `t()` words, looked up again from
  `res.status`, `verdict.side` and `details_open()`. `details_open()` is `not isHidden()`: `isVisible()` is
  False while the window itself is hidden or not shown yet.
- The run button keeps the first focus (`setFocus()`): the switcher comes first in the tab order.
- Tests: `tests/test_gui.py` (`.claude/rules/tests.md`).

## What the window remembers (WL-171)
- The language and the game, in `QSettings` (`_settings()`: this user, this app, no fallbacks): `HKCU\Software\wholagged` on
  Windows (inside the package for the Store's app), a plist on a Mac, `~/.config/wholagged` on Linux.
- Only `run_gui()` touches them, and only a click writes: `_remember_choices()` listens to `Segments.picked`, which a choice
  made by the code never sends. So `--lang` / `--game` win for one start and are not kept, and a bare `MainWindow()` (tests,
  screenshots) keeps nothing. `_remembered()` ignores a value that isn't ours.
- `main()` passes `run_gui()` what was typed, None for what wasn't. The player's answer to "What does Dota show?" is never
  kept. Something new to keep: the privacy policy first (`web.md`).
- Qt keeps something by itself: a `QFileDialog` writes the last folder into `HKCU\Software\QtProject` (its own on Linux and Mac) when
  it is destroyed, even one that was never shown, and Windows' file window has its own list. The policy says so. So only the Linux
  tests make a real one, with Qt's settings moved to `tmp_path`; elsewhere a stand-in, or it would write to the developer's registry.

## A run always ends (WL-171)
- `_verdict()` is `decide()`, or None when a rule crashes (the traceback goes to the terminal). `_on_all_done(results, None)` then
  keeps the rows, frees the main button and enables the report, which has no verdict; the card says `gui.verdict_failed` in
  place of its placeholder and hides the possible answers. So ask `finished`, not `verdict is not None`, whether a run ended.
- `_on_all_done()` frees every button before it draws the verdict. When the thread ends without `all_done` (a crash outside the
  checks), `_on_thread_end()` ends the run with the results so far.

## Design: "Dark Glass" (WL-142; reuse it, don't invent new styles)
Dark only: no light theme, no theme switch. Glass is a translucent fill over the glowing background: no blur, no
`QGraphicsEffect`, no animation. Colours and sizes are the constants at the top of `gui.py`; everything is drawn by
the style sheet `STYLE` and `QPainter` (no QtSvg, no image files but the app icon). Sizes are px at 100 % scaling.

**Colours**
- Background `BG` `#0b0c10` with three glows, each an ellipse (x/y radii) that fades out at 70 % of its radius:
  wine `#7a1a3e` 55 % at (6 %, −8 %) of the window, 760 × 520; plum `#3b1a63` 45 % at (104 %, −4 %), 620 × 460;
  ember `#e5482f` 20 % at (102 %, 108 %), 760 × 560. `draw_glows()` paints them, for the Store's hero art too (`store.md`).
- Surfaces: glass = white 7.5 % → 3.5 % from top to bottom, border white 9 %; raised (ghost buttons, count) white
  6–7 %; hairline between rows white 6 %; inset (open details, language switcher) black 24 %; `SOLID` `#16181e` for a
  waiting number, menus and tooltips.
- Text: `TEXT` `#f2efec` (explanation at 85 %, advice at 93 %), `TEXT2` `#a9aeb7` (summaries, captions), `TEXT3`
  `#6f7580` (latencies, "—", Details, disabled).
- Accent `#f0603c`; main buttons and the chosen language are a gradient `#ff7a4d` → `#e5482f`; `ACCENT_TEXT` `#ff8a65`
  for advice numbers and the keyboard focus; `RUNNING` `#5ab0ff`. The app icon's plate is the main
  button's gradient (`packaging.md`; `test_icons.py` compares them).
- Status: OK `#3fc56b`, WARN `#f2b33d`, FAIL `#ff5a5f`, SKIP `#8a909b`.
  Side: you `#ff5a5f`, provider, your outdated game (`client`), only the router warning (`router`) and unclear `#f2b33d`,
  Valve `#b48cff`, PC / fine `#3fc56b`.
- A tint of a colour: pill fill 14 % + border 40 %; outlined chip 10 % + 45 %; number badge 16 % + 42 %; halo 22–25 %.

**Fonts:** `"Segoe UI Variable"` (Windows 11), else Segoe UI (Windows 10, and always the Armenian letters). Set in code
with `_font()` / `_set_font()`, never in the style sheet, which has no tabular digits (`tnum`).

| Role | pt | Weight |
|---|---|---|
| brand | 13 | 700 |
| question in the hero | 16 | 600 |
| verdict headline | 15 | 700 |
| metric value · ring's count | 19.5, `digits` | 600 · 700 |
| card and row titles, main button | 10.5 | 600 |
| explanation, advice, ghost button | 10 | 400 · 400 · 500 |
| summary, caption, status line | 9.5 | 400 |
| details, latency, route names, language, status pill | 9 | 400–600 |
| micro: chips, small headings | 8.25, `micro` (capitals, +8 % tracking) | 700 |

- The points are the design's px × 0.75, for 96 px to the inch. Qt on macOS counts 72, so `FONT_SCALE` enlarges them there.
- Each Linux has its own font, often a wider one: DejaVu Sans by 14 %, Noto Sans by 7 %. `_fitting()` measures the languages' names
  against Segoe's (`SEGOE_WIDTHS`) and makes the points that much smaller, so every text keeps the room it has here (WL-172: buttons
  and the lit zone were cut off). Windows and macOS are left alone: San Francisco is up to 6 % wider in Russian at 10 pt, and
  every text still fits (WL-174).
- Widths of a text are fractions there. Compare a widget's width with its `sizeHint()` before shortening: `elidedText()` cuts for a tenth of a
  pixel.
- `_font()` also sets the `opsz` axis to the size: without it the offscreen platform draws the letters too wide.
  `"Segoe UI Variable Text"` has no semibold (Qt takes the bold), so it isn't used.

**Sizes**
- Window 1200 × 860, minimum 760 × 640; margins 24 at the sides, 20 above and below; 12 between cards, 16 between columns.
  `run_gui()` shrinks the window (and the minimum) to a small screen: the copy button is at its bottom.
- A small window over the main one is 440 wide, margins 24 / 22 / 20, on `SOLID`.
- Radius: 20 cards, 16 top bar, tiles and the lit zone, 12 details and the running row, 11 number badge; buttons, pills
  and chips fully round.
- Top bar 52 high, right column 400 wide, main button 44 high, ghost button 36, inside a card 18–24, a row 12 × 11.

**Components** (object names for `STYLE`: `glass`, `hero`, `verdict`, `tile`, `topbar`, `segment`, `line`; buttons
`primary`, `ghost`, `link`, `lang`, `game`; labels `muted`, `faint`, `explanation`, `advice`, `adviceNumber`, `details`)
- `Backdrop`: the background, drawn once per size into a pixmap; `resizeEvent` drops it, a screen with another scale too.
- `TopBar`: icon 26, name, version pill, *About* (`link`), then at the right the languages as one segmented control
  (`Segments`: 36 high, buttons 28).
- `Dialog`: a small window over the main one: a text and *Close*, made anew each time (so its texts need no `retranslate()`:
  the main window can't be used meanwhile), shown with `open()`, never `exec()`. `AboutDialog` adds the version, the license,
  `open_source_parts()` (the names as in `make_msix.COMPONENTS`, a test compares them), the links, and in the Store's app the
  button that opens `licenses`. A `QMessageBox` isn't used once the window is there: `STYLE` gives its texts a light colour
  on the system's light background.
- `HeroCard`: glass at 3 % with wine 38 % from the top left (135°) and accent 20 % behind the ring; the game
  selector, question (at most 480 wide), the answer row, main button, `status_lbl` (blue
  during a run). Minimum height 290: the Armenian question takes three lines.
  - The game selector (WL-168): `Segments` ("game" buttons), short names, the full one as tooltip and accessible name. The
    chosen one is white 12 % with a white 18 % border, not orange: the main button stays the one obvious action.
    `HeroCard.game` is the state, `choose_game()` the way in (also for `--game`), `game_chosen` tells the window.
    `_on_game()` forgets the finished run (`_forget_run()`): its relays and its verdict were the other game's. An answer
    the new game doesn't have goes back to "not sure". The selector and the answer are locked during a run
    (`_lock_choices()`).
  - Where the question and the longest answers (CS2's, Deadlock's) don't fit on one line (windows of 1040 to about 1130),
    the question takes two lines (`_fit_choice()`), and what still doesn't fit of the answer ends in "…"
    (`ShorteningButton`; `text()` stays whole). A card wider than its column would be cut off with no way to scroll there
    (`ScrollBarAlwaysOff`): check a longer text anywhere in the hero at 760, 1040, 1093 and 1200.
  - A width set in a `resizeEvent` must not depend on what the widget or its layout says about itself: it is part of the
    card's minimum, so in a narrow card the two changed each other for ever, and Qt overflowed the stack (WL-168).
  - The answer row (WL-148): a muted, wrapping title (`gui.screen.title`) and a 36 high `ghost` button that shows the
    chosen answer with a `down` arrow icon; a click pops a `QMenu` of the four answers (`SCREENS`, checkable, exclusive)
    under it, left to right (the button's arrow after its text makes the button right-to-left, which a menu would inherit).
    The title wraps instead of widening the card. `HeroCard.answer` is the state (`None` = not sure; never saved; not
    `screen`, which is Qt's `QWidget.screen()`); `MainWindow.start()` copies it to the worker and locks the button until
    `_on_all_done()`, and `_on_screen()` makes the verdict again from `self.results` when an answer is picked after a run. The button comes before the main button
    in the tab order, which keeps the first focus. Its texts are `gui.screen.<screen or none>`, or the game's own
    (`_screen_text()`): run-time keys, so `test_gui.py` and `test_games.py` check the catalogues. An answer the game doesn't
    have is hidden in the menu.
- `ProgressRing` 128 × 128: radius 52, width 10, an arc per check clockwise from 12 o'clock, 12° between the arcs' ends
  (round caps take most of it). Arc = `MARK_COLORS`; running has a halo; waiting white 10 % on a full circle of white 7 %.
  In the middle "N/7" and below it, 8 pt, `status.running` during a run, `gui.ready` after, nothing before.
- `MetricTiles`: router ping, ping to Valve, packet loss, jitter: caption, value, at the top right the status dot (8 px
  with a halo of 16; none before a result). `metrics(results)` reads only what the checks measured:
  `gateway.latency_ms` + that check's status; `relays.data` `best_ms` / `loss` / `jitter`, WARN when `high_ping` /
  `lossy` / `jittery` is set or the number is over the check's limit (it flags only its first problem). No data or SKIP → "—" in `TEXT3`. The value takes the status colour on WARN and FAIL only.
- `RouteCard` with `RouteStrip` (92 high): nodes PC, home, provider, Valve at equal distances, the outer ones 50 from the
  edges; a node is a circle of radius 21, white 6 %, border white 14 %, icon 20 in `TEXT2`, name below. Check 1 is on
  the first segment, 2–3 on the second, 4–7 on the third (`SEGMENTS`): circles of radius 8 in the mark's colour with a dark
  number; WARN, FAIL and running have a halo of radius 12; waiting is `SOLID` with a `TEXT3` number.
  - The verdict's side lights a zone (`HIGHLIGHTS`): client → PC; router → home (WL-158: only the router warns, so the
    node where check 1 sits, not the PC and not the rest); you → PC, home and segment 1; isp → provider and
    segment 3; valve → Valve; unclear → provider to Valve with a dashed border (5/4). Zone: fill 10 %, border 45 %; its
    nodes: border 75 %, icon in the side's colour, name `TEXT` 600; its segment: 70 %. No zone without a verdict, and
    none for `Side.PC` (the network is fine): a stuck login is then most often Valve's GC, so lighting the PC would
    blame it (WL-149). A side with no `HIGHLIGHTS` entry is handled by `.get()` / `in`, never `[]`.
  - In the header the side's outlined chip, the same words as in the verdict.
- `ChecksCard` with a `CheckRow` per check: badge 38 × 38 with the number, title, summary, `Details ▸ / ▾`, the open
  details as an inset; at the right the status pill and the latency. Waiting: grey badge, hint, no pill. Running: row blue
  7 %, blue badge, hint with "…", pill `status.running`.
- `VerdictCard`, always visible: label `report.verdict`, filled chip (text `BG`), headline, explanation, numbered advice;
  below a line the copy button with *Save report* (`ghost`) beside it, then the two links (*Outage reports* only for a game with `outages_url`). Border in the side's colour at 45 %, its glow (22 %) at the top.
  Without a verdict (before and during a run): `gui.verdict_placeholder`, `gui.outcomes` and four outlined chips.
  A long text scrolls inside (`Scroll`), the buttons stay. Both report buttons go through `set_report_enabled()`.
  - *Save report*: `_ask_for_file()` is the system's "Save as" window (tests replace it), `.txt` added by `setDefaultSuffix()`, which
    asks before it replaces a file; UTF-8 with a byte order mark; an `OSError` shows `gui.save_failed` in a `Dialog`.
- `Pill`: every fully round label. `Button`: every button; `PrimaryButton`: its card draws its glow (`_draw_button_glow()`).
- Buttons' states: hover `#ff8a5e` → `#ee5237`, pressed `#e5482f` → `#cc3b24`, disabled white 6 % with `TEXT3` text;
  ghost white 6 %, border white 10 %, lighter on hover. The ↻ of *Check again* and the ↗ of the links are button icons,
  not text. Both come from `ICON_PATHS` (line icons on a 24 × 24 grid, stroke 1.75, round ends), like the nodes'.

**Layout**
- Two columns: the left one scrolls (hero, tiles, route, checks), the verdict stands at the right. Narrower than 1040:
  one scrolled column, hero → verdict → tiles 2 × 2 → route → checks. `_arrange()` moves the same widgets between the
  layouts, sets the tab order to what the eye sees, and keeps the focus. The verdict's text leaves its own scroll area
  there (`set_inline()`), so nothing scrolls inside something that scrolls.
- `Scroll`: no frame, bar 4 wide without arrows; `setWidget()` turns `autoFillBackground` on, so `set_content()` turns it off.
- The tiles also go 2 × 2 where the longest caption doesn't fit four times (two columns, window under about 1130).

**Keyboard and screen reader**
- A 2 px `ACCENT_TEXT` ring, with a dark gap, shows on a button reached by the keyboard (`Button.keyboard`), not after a
  click or at the start, when the main button has the focus. A focused `Scroll` shows it on its bar.
- Shortcuts (`QShortcut`, no auto-repeat): Enter and the number pad's → `_on_enter()`: the button Tab led to (`Button.keyboard`),
  else the main one, so Enter on *Copy report* never starts a new check over the results. `COPY_KEYS` (Ctrl+Shift+C) →
  `copy_btn.click()`. Always `click()`: a disabled button does nothing. The tooltips name them (`_with_keys()`), except on the
  main button during a run.
- Before a widget is disabled or hidden, `_park_focus()` puts its focus on the background. Else Qt moves it on as if Tab was
  pressed, to a button nobody chose, which then gets the ring and Enter: a click on CS2 and two Enters opened steamstat.us
  (WL-171, review). With no focus at all, ՀԱՅ gets it when the user comes back with Alt+Tab. A new button that a run or another
  game disables or hides goes through it too. `_on_all_done()` gives the main button the focus unless the user moved on.
- Alt, Ctrl and Shift alone don't make a clicked button a keyboard one (`MODIFIERS`): Alt+Tab to the game and back is no choice.
- The ring's accessible name is `gui.checks_title` + "3/7" + its caption; the route's is its title + the side's chip. A row's is
  title: state, summary, latency; a tile's caption: value, state, with no "—" (`_named()`). They are set where the texts are.
- `status_lbl` during a run: the current hint, then `gui.elapsed` from 1 s on (`_show_status()`, a precise 1 s `QTimer` that runs only
  during a run; the time itself from `time.monotonic()`).

**Pitfalls**
- What `ProgressRing` and `RouteStrip` paint isn't in any label: they give it in `texts()` for the tests and the Store
  screenshots' texts. A new painted text goes there too.
- A layout that holds only a hidden widget squeezed the whole text column of a row: no wrapper layouts around widgets
  that hide (the details' left margin is in `STYLE`).
- `QWidget { color }` reaches menus and tooltips, which then need their own dark background in `STYLE`.
- A style sheet's `border-radius` larger than half the height is ignored: a round button has a fixed height.

## App, icon and taskbar
- `_application()` is the one place that makes the `QApplication` and gives it the name and the icon, for
  `run_gui()` and for `show_error()`'s box alike.
- `style_app()` gives the app its font (Design, Fonts) and `STYLE`: `run_gui()` and the Store screenshots
  (`packaging/store/make_screenshots.py`) both call it. It also sets a dark palette, for what Qt draws itself (its own file window
  on a Linux without one). A visible change to the window means running that script
  again (`.claude/rules/store.md`).
- macOS (WL-174, GitHub's Macs, 2027-01-02): with the keyboard focus the window opens, Enter starts the check, the verdict comes
  and *About* opens on macOS 26.7 and 15.8, each on Apple Silicon and on Intel: `run_gui()` itself, on the real screen.
  - `_leave_the_dock_icon_alone()` made that true for the image `macos-26-intel`, where any Qt window with the focus froze for good
    (WL-169), a bare `QLabel` too. At the first focus Qt's cocoa plugin (`QCocoaIntegration::focusWindowChanged`) asks
    `NSWorkspace iconForContentType:` whether the Dock has the generic icon, and that machine's IconServices never answers. So everything
    that listens to `focusWindowChanged` is disconnected right after the `QApplication` is made, Qt's own listener among them:
    our code must connect to it later, or use `focusChanged`. The Dock gets its icon from `setWindowIcon()`.
  - After a Qt upgrade, look at the window there again: nothing but a real screen shows it. A trial runs on a branch of its own with a
    workflow that starts on a push to it. The guard deletes no branch on GitHub: that is left to the owner, so reuse one that is
    there (`wl-174-mac-trial`). `sample <pid> 2` gives the stack of a frozen window, and
    itself holds the program up for some seconds.
- `app_icon()`: every `ICONS/wholagged-<px>.png` (generated: `.claude/rules/packaging.md`), the size taken
  from the name; a name that isn't a number is skipped, never an error. Qt checks each file's format here and
  decodes a size only when it is drawn.
- `_own_taskbar_button()` runs first, before any window: on Windows, when not frozen (uvx runs python.exe),
  `SetCurrentProcessExplicitAppUserModelID(APP_NAME)` gives the window its own taskbar button with the "w"
  instead of Python's (checked on a real taskbar). Never in the frozen build: in the MSIX the package
  assigns the ID, and another one would part the window from its Start menu entry.
- `_dark_title_bar()` asks for a dark title bar before `show()`. On a Mac: `styleHints().setColorScheme(Dark)`, which makes the
  system's "Save as" window dark too. On Windows `DwmSetWindowAttribute`, attribute 20; any
  failure, also on an older Windows 10, only leaves the light one. `run_gui()` and `Dialog` call it; an offscreen window (tests,
  screenshots) has no real handle, and Windows then refuses it.
- System DLLs load from System32 only (`ctypes.WinDLL(name, winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)`), here
  too; `test_every_system_dll_loads_from_system32_only` scans every module.

## UX principles
- One big obvious action.
- Results appear as each check finishes.
- Problem details open automatically.
- The verdict comes first and stays in sight.
- Every piece of advice is something the user can do now.
- Larger UX ideas go into TASKS.md (rule 15): an epic for the window, or *Later*.

## Headless smoke test
`QT_QPA_PLATFORM=offscreen uv run python -c "from PySide6.QtWidgets import QApplication; from wholagged.gui import MainWindow; app = QApplication([]); w = MainWindow(); w.show(); app.processEvents(); print('gui ok')"`
- To look at the window in another language, call `i18n.set_language()` before `MainWindow()` and save
  `w.grab()` to a PNG in the scratchpad. The offscreen platform has no fonts of its own (every letter is a
  box): on Windows set `QT_QPA_FONTDIR=C:/Windows/Fonts` too.

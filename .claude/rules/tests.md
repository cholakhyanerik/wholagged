---
paths:
  - "tests/**"
trigger: model_decision
description: "FakeNet and its knobs, what each test file covers, pytest pitfalls. Read before changing or adding anything in tests/."
---

# Tests

- Offline only: never touch the real network. The tests that really ping stay inside the computer: 127.0.0.1 through the ICMP
  socket (WL-169), and on Windows through `IcmpSendEcho` 127.0.0.1 (a reply), 127.255.255.255 (nobody answers: a real
  timeout) and 240.0.0.1 (no route: refused at once) (WL-170).
- **Parallel by itself (WL-172):** `addopts` holds `-n auto --maxprocesses 8 --dist worksteal` (pytest-xdist), split by single tests: about 20 s here,
  66 s in one process; twelve were slower than eight. So a test needs no other one and no order, and leaves nothing behind.
  - `-n0` for one process: `--pdb`, `-s`, a `print()`, and a single small file (the processes take 1.5 s to start).
  - `-x` stops at the first failure too; tests that already run in the other processes still end.
  - `tmp_path` is longer there (`popen-gw3`): a test that builds a folder name from its own path passed Windows' 260 characters.
- `tests/fakes.py::FakeNet` replaces `tcp_probe`, `_resolve`, `http_get_json`, `icmp.ping` and `time.sleep`.
- FakeNet plays a Windows PC on every OS: `install()` pins `sys.platform` from `FakeNet(platform="win32")`, or the advice keys
  would depend on the runner (WL-169). Another system's advice: `FakeNet(platform="darwin")`, or a `VerdictCase` with
  `platform=`. A test that builds a real TLS context under it passes `platform=sys.platform`: with `win32` pinned, `ssl`
  looks for Windows' certificate store.
- Each `FakeNet` attribute is a knob that breaks one thing: `internet`, `dns`, `unresolved`, `slow_dns` (their lookup runs
  out of time), `local_hosts` (DNS gives only a local address) and `refused_hosts` (sets of names), `tcp_ok`, `cert_ok`, `relays_ok`, `control_ok`, `loss_every`,
  `relay_extra_ms`, `relay_jitter_ms` (every 2nd relay ping slower), `http[url]` (a JSON answer, an int
  HTTP status, or an exception raised as is to crash a check). Add a knob instead of patching ad hoc.
- The link: `wifi` (True, False = a cable, None), `vpn`, and for `gateway = None` also `dial_up` and `no_route`: together the
  `gateway.Route` that `default_route()` gives. By default nothing is known, so the texts name every possibility.
- The router: `gateway` (its address, `ROUTER` = `192.168.1.1`; None for no
  router), `router_ok`, `router_loss_every`, `router_extra_ms`, `router_jitter_ms`, or `router_rtts` (its
  replies in order, None = lost; a ping past the end is lost; it overrides the others), and `router_error`
  (raised by its ping). It answers whatever `internet` is (that knob is the provider's side). It is pinged
  in every run: a "no ping was sent" test sets `net.gateway = None`.
- `net.ping_timeouts` records `(ip, timeout_ms)` of every ping. `net.clock` is installed as
  `icmp._monotonic`: a router ping adds its reply time (its timeout when lost), a sleep its seconds; other
  pings add nothing. Unit tests of `ping_series` script `icmp._monotonic` instead; it is read before the gap.
- The games on the fake PC: `clients[game.id]` (`CLIENT` = 7001, what `game_install.client_version()` would read; None =
  not installed or unreadable) replaces that function, so no test reads the real Steam folder; `clients_read` lists the
  games asked for. `http` holds every game's own addresses (`Game.relays_url`, `gc_version_url`, `gc_client_url`), and
  one a game doesn't have is a `KeyError`. The fake GC accepts 7001 (`GC_CLIENT_OK`), so the default PC is up to date. `net.requested` lists every URL
  asked for, for "Valve wasn't asked" asserts. `test_scenarios.py`'s `_client(net, installed, minimum)` sets both.
  Its `reads` fixture replaces `client_version` by a function that blocks until `release` is set, with a 0.05 s
  deadline, and joins its threads at teardown: `checks._last_client_read` is module state, and a thread left
  stuck would make every later test's read give no answer.
- FakeNet's answers show up in the Store screenshots and their `.txt` files (`packaging/store/make_screenshots.py`):
  a change to its defaults fails `test_store_listing.py` until the script runs again (Windows).
- FakeNet's router answers cleanly by default, so the verdict uses it (WL-52): slow / jittery relays give
  `past_router` and no internet gives `isp_down`. Lossy relays need `loss_every = 3` (30 %) or more for
  `past_router`; the usual `loss_every = 4` (20 %) is under `_router_would_show()`'s limit and keeps the old
  verdict. To test the relays' own verdicts or `no_internet` (the router can't tell), set
  `net.router_ok = False`.
- Pitfall: the router's ping counter runs on across runs in one test, so a second run (`run()` then
  `run_cli()`) with `router_rtts` gets only lost replies. Use a fresh `FakeNet` or reset `_pings`.
- Relay pings are counted per IP, so `loss_every` and `relay_jitter_ms` give the same per-site lines on
  every run although the relays are pinged in parallel. Control pings are never dropped or slowed;
  pings to `127.x` always answer (0.1 ms), like a real PC. `net.pinged` records every ping (control
  ones too), for "no ping was sent" asserts.
- Fake relays sit at public `155.133.226.N`: `_ipv4` refuses private, loopback and other non-global
  addresses, so a `10.x` relay would be dropped as unusable.
- FakeNet's error words come from `checks.short_error()`, so they are `i18n.Msg` like the real ones.
- `slow_http[url]` is how long an answer takes (past the request's timeout it is a timeout). `net.timeouts[url]` and
  `net.lookup_limits` record how long each request and each probed name's lookup could take.
- Each verdict branch has a scenario in `test_scenarios.py`.
- The echo packet and the socket's ping are in `test_net_helpers.py` (WL-169): `_IcmpSocket` is a scripted socket with its own
  two clocks. The live loopback test asserts that the kernel gave its arrival time, so it checks the `_TIMESTAMPS` numbers
  on the real system; it must pass on macOS and skips on a Linux that refuses the socket.
- Helpers are tested in `test_parsing.py` and `test_net_helpers.py`; the router address in `test_gateway.py`
  (sample routing tables, the ctypes struct layouts, and a fake `iphlpapi` whose
  `InitializeIpInterfaceEntry` sets the real defaults; five Windows-only tests read the real tables). What the router is
  reached through: `linux` (a sysfs in `tmp_path` and a routing table → its `Route`), `_fake_mac()` (both commands'
  answers) and `_FakeIphlpapi(adapters=…)`; a new kind of adapter is an `_adapter()` there. The old tests go through
  small functions that give the address alone. The
  fake DLL reads `byref(x)._obj`, a private ctypes attribute: if a Python upgrade breaks it, fix the fake,
  not `gateway.py`. The DLL-load tests replace `ctypes.WinDLL` (`raising=False`: Linux has none).
- `test_net_limits.py` tests what bounds and guards the network code (WL-167). Its `web` fixture gives canned bytes to
  http.client's own response reader behind urllib's handlers, so redirects, framing and cut answers are the real ones;
  `_Trickle` sends one byte at a time; `dns` replaces `getaddrinfo` and `create_connection`. A test that fakes a whole
  request sets `checks._opener` (`_open_with()` in `test_net_helpers.py`): replacing `urlopen` does nothing, and the
  request would go to the real network.
- `test_games.py` runs every broken network of `test_scenarios.py` (`EVIDENCE`, `PC_EXTRAS`, imported) for each of `GAMES`:
  the same keys, flags and rule as for Dota, only that game's addresses and files, no other game's name in a text. A new
  `EVIDENCE` row is covered by itself; renaming "client-outdated (9)" there means changing `CLIENT_OUTDATED` here.
- The three layout tests in `test_gui.py` take the `fits` fixture: a card that changes size for ever overflows Qt's stack
  and kills the whole run, so past 20 re-fits it is stopped and the test fails instead.
- `test_game_install.py` builds sample Steam folders in `tmp_path` (`_libraries()`, `_dota()`) and always passes
  `client_version()` its `roots`, never reading the real Steam. `_spy_on_files()` records every `os.stat` / `os.open`
  of the module, so a test shows a network path was never touched (after every call); `_local_mounts` is replaced to
  play a mapped drive, and `sys.modules["winreg"]` by a fake for the registry reader, on every OS. FIFO tests are
  POSIX-only; the hostile-text tests bound time and, with `tracemalloc`, memory.
- `test_i18n.py` covers `t()` and `Msg` (lookup, fallbacks, placeholders, rendering a finished run and
  its verdict again) and checks that every catalogue uses the same placeholders as `hy`, that every
  translation has exactly `hy`'s keys, and that ru/en never put a count right before a word
  (ru: nor right after one). It also scans `src/` (with `ast`) so
  every `t("…")` / `Msg("…")` key is in `hy.py` with the right params, and fails on any Armenian letter in a
  package module outside `locales/`. Its window tests read the catalogue only (`WINDOW_HY` pins the Armenian
  words) and never import `gui.py`, so they run on Linux too.
  Its autouse fixture restores the language and the catalogue cache: tests that switch the language belong there.
- `test_gui.py` builds the real `MainWindow` on Qt's offscreen platform (`-platform offscreen` as an
  argument, so no environment variable leaks into other tests) and tests the language switcher, the ring (its arcs by
  pixel), the number tiles, the route's lit zone for each side, the verdict card's placeholder, the answer to "What
  does Dota show?" (its menu, the lock during a run, the verdict made again at once), the one-column layout,
  the focus, the cached background and the dark title bar's call. Results
  are made on FakeNet in the test's thread and handed to the window's slots (`_on_started`, `_on_done`,
  `_on_all_done`) as the worker's signals would; `CheckWorker.start` is replaced by a no-op, so `start()`
  runs no thread and no network. Compare with the real catalogues (`EN`, `HY`), and check
  that no Armenian letter is left in any label or button but the switcher's, nor in what the ring and the route paint
  (`texts()`, `_armenian()`). Resize events arrive only in a shown window, and wrapped texts settle after a few
  `processEvents()`. It also loads
  `make_screenshots.py` and checks, for every language and scenario, that `_texts()` is what the window holds
  (`_widget_texts()`), so a changed label in `gui.py` stales the Store screenshots' texts visibly (WL-130).
  - On every system (Windows and Linux since WL-172, macOS since WL-174). On a Mac the offscreen platform counts 96 points to the inch
    like everywhere, not its screen's 72, so `qapp` sets `gui.FONT_SCALE` to 1: else every text is a third too large and 14
    layout tests fail. A bare Linux needs `libegl1 libgl1 libxkbcommon0 libfontconfig1
    libdbus-1-3 libglib2.0-0t64` (Ubuntu 26.04) and a font; without them the file is skipped, but fails where `CI` is set.
  - Windows has its Segoe UI, Linux whatever font there is: what depends on the font's width asks `SEGOE_UI` first. After a layout
    change run it with a wide font too (Docker, `ubuntu:26.04`, `fonts-dejavu-core`, then `fonts-noto-core`), with the system's own
    `/etc/fonts/conf.d`: it makes letters fractions of a pixel wide.
  - `on_linux` tests what Qt does there itself: its own file window (`_when_a_window_opens()` answers it and closes what is left
    open) and the settings file. `config` moves Qt's settings to `tmp_path`; Windows' registry can't be moved.
  - Its autouse `settings` fixture puts the window's `QSettings` into a file in `tmp_path`: no test reads or changes this
    computer's. `_start_app()` runs `run_gui()` with a function in place of the event loop.
  - Keys go to the shown, active window (`_active()`): a `QShortcut` hears nothing in a hidden one. `started` counts the runs.
- `test_console.py` (WL-171): `--help` and `--version` through `main()`, and `wait_for_enter()` on a fake console (`pc`). It needs no Qt.
- `test_claude_hooks.py` tests the guard hook, the session check (with scratch files and recorded answers) and the copy
  of an edited rule file, and what the Stop hook runs (`_stop()`); `test_antigravity.py` the same hooks as Gemini gets
  them; `test_claude_md.py` checks the three rule files, `.claude/` and `.agents/`: sizes, headers, twins, and that nothing is there for one agent only.
- `test_docs.py` keeps README commands to its reviewed lists (`ALLOWED`, `HARMLESS`); every list entry
  must still be used. It reads the `dota-netcheck` package's README too (its PyPI page). Add a lookalike
  that should be caught to `BAD` (checked in five Markdown forms) rather than loosening `FETCHES` or the
  Markdown reader. Lookalikes use a typo (`dota-netchek`): the old name itself is allowed through uvx.
  A program keeps its path (a network share runs a remote file), and `# comment` is cut only after the
  line is split at `;` / `&` / `|` (cmd.exe and zsh don't read `#` as a comment).
  It also checks each README's language bar (`LANGUAGES`, in the bar's order) and that every `](#anchor)`
  link matches a heading's GitHub anchor (`_anchors()`: plain ATX headings, fenced code skipped, repeats
  numbered like GitHub). A new language is one more `LANGUAGES` entry. A link to a file of the project leads to one that
  exists, and on the two PyPI pages by GitHub's full address.
  The translations keep `README.md`'s structure (`_structure()`: headings, list items, table rows, quotes, fences, in order) and its
  code blocks but for the comments, and the project structure's names (WL-172).
  "Clean computer" (rule 20, `docs.md`): its steps in order and its versions, in each language. A comment in a code block holds no
  `;`, `&` or `|`: what follows one is read as a command.
  The website's pages (`web/public/**/*.html`) go through the same lists: `_HtmlCode` reads each `<pre>` line
  as a command block and `<code>` / `<kbd>` / `<samp>` as inline code, entities decoded first (`page=True`).
- `test_web.py` checks the website offline: `_headers` (CSP `default-src 'none'` and the rest), that pages have
  no script, inline style, form or outside resource, that outside links stay on `OUTSIDE_LINKS` (with lookalikes
  that must fail: a longer name, dot segments, `%2e`, `\`), that the footer links the Store first, that site links
  lead to files, that hy/ru keep the English
  page's tags in order, and that Wrangler is pinned and locked to registry.npmjs.org with sha512 hashes.
- `test_alias.py` keeps `alias/dota-netcheck/` a no-code package at wholagged's version, with the same
  metadata, `[build-system]` and `LICENSE`.
- `test_windows_build.py` pins the Windows build's inputs without building (`packaging/windows/`): the
  `entry.py` name rule (loaded with `importlib`, `wholagged.main` replaced), the spec's `wanted()` (read
  with `ast`, without PyInstaller's globals), one folder with two programs, and the `build` group; also
  both programs' `icon=` / `version=`, `version_numbers()` and the icon `datas`.
- `test_store_listing.py` reads `packaging/store/<language>.md` (the languages from the manifest template): each
  `## Field` heading's one ```` ```text ```` block, against Partner Center's limits and the Store policy
  (`.claude/rules/store.md`). It also loads `packaging/store/make_screenshots.py` with `importlib` (no Qt at
  import, so on Linux too) and checks `screenshots/<language>/` against its `file_names()`: PNG sizes from the
  IHDR chunk, image chunks only (IHDR, pHYs, IDAT, IEND, nothing after IEND, as `test_icons.py` does for the
  icons), and a caption per image. Each image's `.txt` must equal `window_texts()` run now on FakeNet, so a changed
  text or FakeNet result without new screenshots fails ("run make_screenshots.py"; `store.md`). A test that
  patches a catalogue entry resets `i18n._catalogues` too, as `test_i18n.py`'s fixture does.
- `test_store_submit.py` loads `packaging/store/submit.py` with `importlib` and replaces its `request` with `FakeStore`
  (GitHub's OIDC endpoint, Entra ID, the Store API and the blob upload, answered from `answers[(method, url without
  query)]`; `InTurn` answers in turn, `Http` raises the script's `ApiError`, `Down` a network error worded by
  `error_words()` as `request()` does, which a test keeps equal); an autouse fixture makes `urlopen` fail.
  The `store` fixture writes listings and screenshots to `tmp_path` (`listing` is a partial onto them) and gives
  `submit` a fake `Clock`, so polling never sleeps. The fake Store holds the fixture's texts in every field but "What's
  new", so only that one differs by default. A new `## Field` goes into `_fields()` and the test's own `TEXTS` / `LISTS`,
  which spell out the API's names on purpose (the fake takes any name; WL-151), and a new logo into its `LOGOS`. Look an
  image up by its name (`_sent_image()`), not its place in the list. The fake tokens hold `SECRET`: no
  printed line may. A constant named `ACCESS_TOKEN = "…"` trips the guard's credential pattern: the fake is
  `STORE_TOKEN`. It also checks the script against Python 3.10 (`ast.parse(feature_version=…)` misses PEP 701
  f-strings: `_fstrings_newer_than_3_10()`) and the committed listings against `make_screenshots.file_names()`.
- `test_msix.py` loads `packaging/windows/make_msix.py` with `importlib` and needs no Windows SDK: it parses the
  filled-in manifest (capabilities, entry point, alias, tiles, languages, MinVersion, escaping), checks the logos
  and `priconfig.xml`, and runs `main()` on a fake build folder with `sdk_tool` / `run` replaced (the layout,
  strings outside it, the all-or-none identity, `--out` rules, refused files, links and non-x64 programs,
  the files the spec leaves out, read from the spec with `ast`, and the size budget), and the `licenses/` folder
  (`COMMITTED_TEXTS`: every committed text's SHA-256 and first line, an edited copy refused, what the Python texts
  hold, the Python minor they belong to, a build from another Python, a missing or odd Python license, links, the
  names the packer adds, every part and library naming a shipped text), and `NOTICES.txt` (UTF-8 and CRLF, every
  part's heading, version, texts, copyright lines and source, Qt's third-party code with its texts and copyright
  lines, the files listed, the relink paragraph, `BUILD_FILES` and `UV_BUILD_FILES` attributed, unclaimed files and
  empty parts, `QT_FILES` against `BUILD_FILES`' Qt entries and a Qt file outside it (WL-129), a library whose file is gone, non-ASCII build paths, control characters, unreadable or odd versions,
  versions from another environment, another Qt release, the installed Qt against `QT_TEXTS_RELEASE`,
  `file_version()`). Every `main()` run
  needs the `sdk` fixture, which pulls in `python_home` (a fake Python whose DLL matches `_fake_app`'s, with
  `DLLs/_ssl.pyd`) and replaces `package_version` with `PACKAGES` (PyInstaller isn't in the test environment). `_fake_app` holds one file of every part (`FAKE_FILES`, version resources from
  `_version_resource()`): a new part in `COMPONENTS` needs one there. Write texts with `write_bytes`:
  `write_text` and `read_text` translate line ends on Windows.
  Its link test skips where the account may not create symbolic links (Windows without developer mode).
  It also reads `install_test.ps1`, which only runs on a CI runner: its names against `TEST_IDENTITY`, the
  manifest's app id, `APP_NAME`, `CLI_PROGRAM` and `len(CHECKS)`; its patterns against `MARKS`, the English
  labels and `cli.lang_invalid` in all three catalogues; that no key is exported; no control characters.
- `test_net_helpers.py::test_every_system_dll_loads_from_system32_only` reads every package module with
  `ast` (so `gui.py` too, without Qt): no `ctypes.windll` / `cdll` / `oledll` / `pydll`, and every
  `WinDLL` / `CDLL` / `OleDLL` / `PyDLL` / `LoadLibrary` call passes `winmode=…LOAD_LIBRARY_SEARCH_SYSTEM32`.
- `test_icons.py` reads the generated icon files with the standard library (no Qt): the `.ico`'s sizes and
  formats (bitmaps with a real AND mask below 256 px, PNG at 256), the window PNGs named by their size, the
  MSIX logos' sizes, that the plate is the main button's gradient (read from `gui.py`'s text), that the PNGs hold image
  chunks only, and that every file comes from one generator run (equal sizes are equal bytes). The Store's app
  tile icon, poster, box and hero art have no twin, so `png_rgba()` decodes them and `_shape_check()` compares their pixels
  with the SVG's geometry, for the window PNGs too (`packaging.md`, App icon). Its lists change together with
  `packaging/icon/make_icons.py`.
- `test_workflows.py` reads `.github/workflows/*.yml` and `dependabot.yml` as text (no YAML parser in the standard library):
  `_scripts()` collects each `run:` script, inline or block, so a `${{ }}` pasted into one fails. It checks
  the ci-workflow skill's rules in every workflow and the Store workflow's triggers, jobs, environment, secrets,
  hand-over and gating (`.claude/rules/ci.md`), and that `id-token: write` sits only in the two publishing jobs
  (`OIDC_JOBS`: release.yml's `publish`, store.yml's `submit`). `ALLOWED_ACTIONS` is the repo's allowed-actions setting word
  for word (exact SHAs), which the tests can't read: change both together; an unused pin in it fails.
  It also runs both release gates (`release.yml`'s and `store.yml`'s job `build`, step `ref`) in bash for every kind of
  run, with a fake `uv` and `gh` first on PATH and the runner's own bash options (`GATES`, `_run_gate()`; on Windows
  Git's bash, never WSL's; WL-160, WL-161).
- A windowed program is tested by setting `sys.stdout` / `sys.stderr` to None and replacing
  `sys.modules["wholagged.gui"]` with a module whose `show_error` records the message (`_windowed()` in
  `test_i18n.py`).
- `test_packaging.py` keeps each runtime dependency at `name>=A.B[.C…],<A.B+1`, matching the minor in
  `uv.lock`, and `shiboken6` locked at PySide6's version (WL-104).
- Don't weaken an assertion to make a change pass: a failing old test means old behaviour broke.
- The Windows CI job runs the same tests. FakeNet replaces `icmp.ping`; the ctypes ping has its own in `test_net_helpers.py`:
  `_IcmpDll` writes the reply buffer on every system, and the three live ones above run on Windows.

## Pitfalls
- A test of who gets how much of a time limit replaces the module's `time` with a clock of its own: a real `sleep(0.1)` took
  over 0.15 s on GitHub's Mac and failed one that had always passed (WL-169).
- A limit on how long something may take is for one call, never for several in a row (`in_time()` in `test_claude_hooks.py`): four of
  the guard's commands under one limit of 10 s failed on GitHub's Intel Mac, six times slower than here, with none of them slow
  (WL-174).
- pytest puts its own `sys.stdout` and `sys.stdin` back between a fixture and the test: replace them inside the test (WL-171: set in
  the fixture, the "redirected" tests passed without testing anything).
- pytest runs with `-p no:cacheprovider` (no `.pytest_cache`), so `--lf` is not available.
- Tests import `fakes` because pytest's default `prepend` import mode puts `tests/` on `sys.path`;
  there is no `conftest.py`.
- Write invisible characters as `chr(0x2028)` or `"\x85"`, never raw: an edit can turn a `\u` escape into
  the raw character, and ruff catches only some of them (PLE2502). In a regex, name it (`\N{REPLACEMENT
  CHARACTER}`): the Edit tool turned `�` into U+FFFD in `make_msix.py`, and GNU sed reads `\u` in a
  replacement as "upper-case the next letter" (`�` became `Fffd`).

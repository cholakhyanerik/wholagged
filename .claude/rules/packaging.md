---
paths:
  - "pyproject.toml"
  - "uv.lock"
  - ".python-version"
  - "src/wholagged/__init__.py"
  - "alias/**"
  - "packaging/**"
---

# Packaging, version and names

## Version and dependencies
- The version lives in `pyproject.toml`, `__init__.__version__` and `alias/dota-netcheck/pyproject.toml`;
  tests fail if they differ.
- Bump with `uv version --bump patch|minor`, then set the same `__version__` and the alias's `version`.
- Dependencies: `uv add <pkg>` / `uv add --dev <pkg>`. Never hand-edit the lists.
- Runtime dependencies are written `name>=A.B[.C…],<A.B+1` (today `pyside6-essentials>=6.12.1,<6.13`):
  players get the tested minor's patch releases, never an untested Qt (WL-104). PySide6 pins `shiboken6`
  exactly, so the one cap holds both. `update-deps` raises floor and cap together with `uv add`, which
  locks too; `uv lock --upgrade` stays under the cap. `tests/test_packaging.py` checks the floor and the
  cap against the locked version, and `shiboken6` against PySide6's.
- The `[build-system]` range (`uv_build>=<uv>,<next minor>`) is the one table edited by hand (`update-deps`),
  in both pyproject files (`tests/test_alias.py` checks they match).
  Move it together with the `setup-uv` pin: `release.yml` and `store.yml` build `--offline`, so they fail once
  CI's uv is outside the range, rather than downloading a `uv_build` into the release or the Store package.
  CI's uv is the newest one in the pinned setup-uv's checksum list, which can lag the newest uv by a release
  (`update-deps` checks it; the SessionStart hook gives a plain note instead of an ACTION while it does).
- `uv_build` ignores `.gitignore`: `source-exclude` keeps secrets and junk out of the package.

## Names
- The UI and the User-Agent use `APP_NAME` from `__init__.py`; never hard-code the name.
- `wholagged` is the command. `dota-netcheck` is a deprecated alias for the same `main`: keep it working
  (`test_both_commands_are_installed`).

## PyPI
- Published by `.github/workflows/release.yml` (`.claude/rules/ci.md`). `[project.urls]` gives the PyPI
  page its links: the README's relative links don't work there. The same three in both packages: `Source` (the
  repo; not `Homepage`, the owner's choice), `Issues`, `Changelog`.
- `wholagged` and `dota-netcheck` are on PyPI, so both names are ours; their publisher is `release.yml` +
  environment `pypi`, with no API token. To publish: `gh release create vX.Y.Z --verify-tag` on a task's
  tag. A tag alone uploads nothing. Release notes show only commands that are in `ALLOWED` in
  `tests/test_docs.py`; nothing checks them.
- After a task's tag, publish its release yourself (the owner's decision, 2026-12-03; the owner added the
  allow rules `Bash(gh release create *)` and `PowerShell(gh release create *)`):
  `gh release create vX.Y.Z --verify-tag --title "wholagged X.Y.Z" --notes "…"`, then watch `release.yml`
  once and check `https://pypi.org/pypi/wholagged/json` (`info.version`; cached, so it can show the old version for
  some minutes: `/pypi/<name>/X.Y.Z/json` answers at once). If it is refused anyway, give the
  owner the exact command and log it in DECISIONS. Never edit your own permission rules: only the owner does.
- The READMEs install with `uvx wholagged` / `uv tool install wholagged`; the old name as
  `uvx dota-netcheck`. `tests/test_docs.py` keeps README commands to its reviewed lists
  (`.claude/rules/docs.md`).
- The PyPI page shows the README of the newest upload: README-only changes reach it with the next release.
- `uvx` and `uv tool install` ignore `uv.lock`: players get the newest dependencies that `pyproject.toml`
  allows, hence the caps above. A cap reaches players only with a release.
- The uncapped releases 0.3.8, 0.3.11 and 0.3.12 are yanked (WL-106). Otherwise, when no capped Qt wheel
  fits a player's platform, uv would silently fall back to them and the newest Qt. Checked in a scratch
  lock: `wholagged<0.3.13` is unsatisfiable, while an exact `==0.3.12` pin still installs. Yanking is
  web-only on PyPI (Manage → Releases → Options → Yank, owner's login); never delete a release instead.
- uv 0.13 picks or downloads a Python that fits `requires-python` by itself.
- `uv tree --outdated` (the SessionStart hook) shows the newest version on PyPI even above a cap, so a new
  Qt minor is still reported.
- uvx reuses the version it cached first; `uvx wholagged@latest` checks for a newer one.
- `uv tool install` puts the commands in uv's tool bin folder; when it isn't on PATH, uv warns and
  `uv tool update-shell` adds it. To try installs without touching the system, set `UV_TOOL_DIR` and
  `UV_TOOL_BIN_DIR` to a scratch folder.

## The `dota-netcheck` package (`alias/dota-netcheck/`)
- It holds the old name on PyPI, so `uvx dota-netcheck` can't fetch someone else's code. Its only owner is
  the same account as wholagged's: check `ownership` in `https://pypi.org/pypi/dota-netcheck/json`.
- Never delete `wholagged` or `dota-netcheck` on PyPI: anyone may register a deleted name again, and the
  READMEs and players' cached uvx installs point at both. To retire the old name, leave it or archive it.
- No code: `wholagged>=<floor>` and the script `dota-netcheck = "wholagged:main"`, the same as wholagged's,
  so both packages write an identical file (in one environment uv installs both without a warning). Its
  module is a docstring only, because uv_build needs one. `tests/test_alias.py` keeps it so.
- Same version as wholagged: `release.yml` uploads both with every release. The floor stays where it is
  unless old wholagged versions must never be installed through the old name.
- A standalone project, not a uv workspace member: no lock, no venv, not in the dev environment.
  `uv version` / `uv sync` with `--project alias/dota-netcheck` would create a lock and a venv there (with
  `--frozen`, `uv version` refuses), so edit its `version` line by hand.
- `LICENSE` is a copy (`license-files` can't leave the project folder); its README is the PyPI page, in
  en/hy/ru in one file, and `tests/test_docs.py` checks its commands.
- Build it like the release does: `uv build --no-sources --offline alias/dota-netcheck --out-dir dist`.
- Two uv tools can't own the same command: with the `dota-netcheck` tool installed, `uv tool install
  wholagged` stops with "Executable already exists" (and the other way round). Uninstall the old tool first;
  its README says so. Never offer both tool installs side by side.

## Windows build (Microsoft Store)
- PyInstaller, one folder, packed into an MSIX (WL-80; measurements in DECISIONS 2026-11-29). Never
  onefile: it unpacks to `%TEMP%` on every start, trips antivirus heuristics, and a loose exe can load a
  planted DLL from its folder. UPX stays off too.
- `packaging/windows/wholagged.spec` + `entry.py` (WL-81): one folder `wholagged/` with two programs on one
  Analysis, `wholagged.exe` (windowed) and `wholagged-cli.exe` (console; `entry.py` adds `--cli` when it
  runs under that name). Their names come from `APP_NAME` / `CLI_PROGRAM`. About 69 MB, about 55 s.
- PyInstaller is in the `build` dependency group: `uv add` installs it, a plain `uv sync` removes it. Build
  from the repo root into the scratchpad, never inside the repo:
  `uv run --group build pyinstaller packaging/windows/wholagged.spec --noconfirm --clean --distpath <dir>/dist --workpath <dir>/work`
- The spec's `wanted()` leaves out Qt's `opengl32sw.dll` and `translations/`, an app-local UCRT (`ucrtbase.dll`,
  `api-ms-win-*`), Qt's generic input plugins (`plugins/generic/`: TUIO touch, which listens on UDP when asked for
  with `-plugin`) and `Qt6Network.dll`, which only that plugin links (WL-128), matched by their place in the build;
  Qt's DLLs stay separate files (LGPL). `foreign()` stops the build on any file from outside the Python install, the
  venv, PyInstaller's `workpath` and the window's icon folder (`WINDOW_ICONS`: `src/` in an editable install):
  PyInstaller fills gaps from the builder's PATH. `tests/test_windows_build.py` pins both, the two programs and the
  group; it doesn't build, so `make_msix.py` checks the built folder (`NEVER_SHIPPED`, below).
- `excludes` drops `PySide6.QtNetwork`: the PySide6 package lists it, the app never uses it (its HTTPS is
  Python's `ssl`). Its `tls` plugins made PyInstaller look for Qt's OpenSSL (`libssl-3-x64.dll`) on PATH,
  and from Git Bash it found Git's, so `foreign()` stopped the build. The build now works from PowerShell and
  Git Bash alike. `Qt6Network.dll` still came along: not for QtCore, as WL-83 thought, but because the TUIO plugin
  imports it. Find who links a DLL in the import names (`grep -a -o -i -E "Qt6[A-Za-z]+\.dll" <file>`).
  - Check that a build without a DLL still loads: map every shipped Qt file with `LoadLibraryExW` (absolute paths,
    `LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS`, repeated until nothing more loads):
    a missing import fails with error 126 (WL-128 put the TUIO plugin back as the control). Then
    `install_test.ps1`'s `Test-Window` and `Test-Cli` on the folder.
- Both exes get `icon=str(ICON)` (`packaging/windows/wholagged.ico`) and `version=version_info(name)`:
  `ProductName` = `APP_NAME`, `FileDescription` = the program's name (Task Manager shows it), versions from
  `__version__` (`version_numbers()`: four numbers, a part's leading digits). Language-neutral table; no
  `CompanyName` or `LegalCopyright` (the owner's details stay out). Check a build with
  `(Get-Item wholagged.exe).VersionInfo` and `[System.Drawing.Icon]::ExtractAssociatedIcon(…)`.
- The window's PNGs ship as `datas` to `wholagged/icons`, where `gui.app_icon()` looks (next to `gui.py`).
- For the Store (WL-82), build from a clean checkout: the editable install bundles whatever is in `src/`.
- A windowed exe has no console: `sys.stdout` and `sys.stderr` are None, and `print()` to them does
  nothing. `usage_error()` shows a message box then (`gui.show_error`, plain text: it quotes what was
  typed), and `--cli` in the windowed build (`windowed_build()`) names `wholagged-cli.exe` instead of
  printing into nothing.
- Check a build like a clean account would see it: copy the folder to a path with a space and run both
  exes with only `System32` on `PATH` (`ProcessStartInfo`, cleared environment).
  - Pitfall: redirected stdout / stderr give even the windowed exe valid streams, so it prints instead of
    showing the box. Test the box with `Start-Process` (ShellExecute: no handles, like Explorer), read it
    with UI Automation, and close it with its OK button.

## MSIX package (WL-82)
- `packaging/windows/make_msix.py` packs PyInstaller's folder with the Windows SDK's newest `makepri` and
  `makeappx` (about 33 MB), into a folder outside the repo:
  `uv run --group build python packaging/windows/make_msix.py --app <dir>/dist/wholagged --out <dir>/msix`
- `msix/AppxManifest.xml` is a template with `{identity_name}`, `{publisher}`, `{publisher_display_name}`,
  `{version}`, `{app_name}`, `{cli_program}`. The Store identity comes from Partner Center and is passed as
  `--identity-name`, `--publisher`, `--publisher-display-name`, never committed: it can name the owner (rule 9).
  All three or none (then the test identity `wholagged.LocalTest` / `CN=wholagged-local-test`); a missing or
  empty one stops the build, since an unset CI variable is "". In CI they come from environment `store`'s secrets
  `STORE_IDENTITY_NAME`, `STORE_PUBLISHER` and `STORE_PUBLISHER_DISPLAY_NAME` (WL-118: only tags `v*` may deploy to
  it, `.claude/rules/ci.md`) through `env:`, never written into a workflow (public logs).
- The Store product is `wholagged`, an *MSIX or PWA app* (not a game) in Partner Center, Store ID
  `9PLC0R4HZM6S`. Its *Product management* → *Product identity* page shows the three values; if they ever
  change, set them again with `gh secret set <NAME> --env store`, the value on stdin, never in the command line.
  - Without Partner Center (WL-118): a release run's artifact `msix` holds all three in its `AppxManifest.xml`
    (`Identity` `Name` and `Publisher`, `Properties/PublisherDisplayName`). Read them with a script that never
    prints them, check each with the guard's `contains_private()` (`~/.claude/private-patterns.txt` must load), and
    pipe each to `gh secret set`. Compare two packages' identities by a SHA-256 of the three, not by the values.
- Live (first certified 2026-12-13): `https://apps.microsoft.com/detail/9PLC0R4HZM6S`. Check a listing
  without a browser through the Store's own API,
  `https://storeedgefd.dsx.mp.microsoft.com/v9.0/products/9PLC0R4HZM6S?market=US&locale=en-us&deviceFamily=Windows.Desktop`
  (JSON), or `winget show --id 9PLC0R4HZM6S --source msstore`; the web page answers 403 to repeated `curl` calls.
- Which version the Store offers (WL-144): the `PackageFullName` in
  `https://displaycatalog.mp.microsoft.com/v7.0/products/9PLC0R4HZM6S?market=US&languages=en-us`
  (`…wholagged_0.10.0.0_x64__…`). `winget show` says only `Version: Unknown`. 0.10.0 was out within an hour of submission.
- Values are escaped for a `"…"` attribute (`ATTRIBUTE`): `quoteattr` would switch to `'…'` and leave a `"`
  raw, and a quoted CN (`CN="Acme, LLC"`) is a normal certificate subject.
- `--out` must be outside the repo (the guard can't read a package or `resources.pri`, and blocks them by
  name; `.gitignore` ignores them), must not overlap `--app`, and must be new, empty or marked `.make_msix`
  by an earlier run: only then are its `layout/` and `strings/` cleared.
- `--app` ships whole in a public package: only `.exe`, `.dll`, `.pyd`, `.zip` and `.png`, no links or
  junctions, and `wholagged.exe` must be x64 (its PE `Machine`), as the manifest says. A new kind of file
  from a new PyInstaller or Qt stops the build until it is reviewed and added to `APP_FILE_TYPES`.
- It also checks what the spec only filters (WL-83): `NEVER_SHIPPED` refuses Qt's `opengl32sw.dll`,
  `PySide6/translations/`, `PySide6/plugins/tls/`, any `plugins/generic/` and any `Qt6Network.dll` (anywhere: a
  pattern tied to `PySide6/` would miss a copy moved into a plugin folder), `ucrtbase.dll` and
  `api-ms-win-*.dll` anywhere in the folder (they sit under `_internal/`), and `APP_BUDGET_MB` (80, in MiB) refuses
  a bigger folder. The real build is 68.9 MiB in 66 files (PySide6 6.12, WL-128). Raise the budget only after
  finding what grew; `test_msix.py` checks that every `LEFT_OUT_*` entry of the spec is covered.
- `licenses/` (WL-123, WL-124) goes into the layout, not into `--app` (which still refuses `.txt`): `wholagged.txt`
  (`LICENSE`), `Python.txt` (from the build, below) and the texts committed under `packaging/windows/licenses/`,
  each from the source `LICENSES`' comment names:
  - `LGPL-3.0.txt` + `GPL-3.0.txt` (gnu.org), which LGPL v3 §4 asks for with every copy of Qt, PySide6 and
    Shiboken; Qt's wheels hold only Qt's commercial license file.
  - `Python-incorporated.txt` (CPython's `Doc/license.rst` at the `PYTHON_TEXTS_RELEASE` tag) and `expat.txt`
    (its `Modules/expat/COPYING`, which the `.rst` only pulls in with `literalinclude`), `HACL.txt` (hashlib's
    HACL\*, which the `.rst` leaves out: hacl-star's `dist/LICENSE.txt` at the revision the tag's
    `Modules/_hacl/refresh.sh` pins), `Python-Windows.txt` (the tail of python.org's Windows `LICENSE.txt`, which
    `PCbuild/regen.targets` joins: Microsoft Distributable Code, bzip2, libffi, zstd, OpenSSL's Apache 2.0,
    Tcl/Tk) and `Apache-2.0.txt` (apache.org; OpenSSL, PyInstaller's run-time hooks). uv's managed Python (CI)
    ships none of these in its `LICENSE.txt`. Check a new Python's incorporated code against them: `license.rst`
    is not the whole list (HACL\* was missing).
  - All are verbatim: `VERBATIM` (and `test_msix.py`, separately) pins their SHA-256 with LF line ends, checked
    when packing too, since `store.yml` runs no tests. `LICENSES` is built from `VERBATIM`'s names, so no committed
    text ships without a hash. Never edit, reflow or re-save them; only line ends were normalised (python.org's
    file mixes CRLF and LF).
  - The Python texts belong to one minor (`PYTHON_TEXTS`): another Python stops the packer and fails
    `test_the_python_texts_are_this_pythons_minor` until they are taken again. A patch passes the gate, so
    `update-deps` compares its texts by hand (a patch pin would stop the Store build the day uv picks it up).
  - OpenSSL's copyright line is its DLL's `LegalCopyright` without the years (they change with every release);
    libffi's and PyInstaller's are copied from their texts. Apache 2.0 names no holder, so a part under it must
    carry a copyright line (a test checks).
  - `Python.txt` is `LICENSE.txt` from `sys.base_prefix` of the packing Python (`uv run`: the venv PyInstaller ran
    in). `python_license()` first compares the build's `_internal/python3XX.dll` byte for byte with that Python's
    (PyInstaller copies it unchanged) and stops on a mismatch or a missing text: python.org's (35 KB) and uv's
    managed Python (CI, 24 KB; `LICENSE.txt` and the DLL at its root) ship different files. Pack with the
    Python that built the folder.
  - It is the one packaged file from outside the repo (no review, no commit guard), so it must be a real file up
    to 256 KB of UTF-8 with the PSF License heading, no control character but `\t \n \r \f` and no invisible
    format character (Unicode `Cf`: bidi controls, zero-width spaces, a BOM inside; `not_text()`).
  - Every text is read and checked before `--out` is touched; links are refused. `check_app` refuses a top-level
    `Assets`, `licenses`, `AppxManifest.xml` or `resources.pri` in the build folder (`LAYOUT_NAMES`).
  - To try uv's managed Python without touching the system: `UV_PYTHON_INSTALL_DIR=<scratch> uv python install
    3.15 --no-bin --no-registry`, then run it through `uv run --no-project --python <its python.exe>` (the guard
    blocks a bare `python`).
- `licenses/NOTICES.txt` (WL-125) is generated from `COMPONENTS`: each part's license, its texts, source URLs
  (`{version}`, `{series}` = major.minor) and `PurePath.full_match` patterns for its files (case-insensitive; `*`
  stays in one folder, `**` crosses). The two programs (`PROGRAMS`, by name) belong to five parts (wholagged,
  Python, PySide6, Shiboken, PyInstaller: `pyi-archive_viewer --list --recursive` shows what they hold); every
  other file to one. A top-level `.pyd` is Python's only if the packing Python's `DLLs/` ships it
  (`python_modules()`).
  - A file no part claims stops the build, like a new file type, and so does a part with no files left: find whose
    the file is, then add or change the part (and its text, WL-124) and the Store listing's license terms.
    `test_msix.py`'s `BUILD_FILES` pins the real build's 66 paths: update it from a real build when the folder
    changes.
  - Qt's part names its files one by one (`QT_FILES`, WL-129): the 19 that `QT_INSIDE` was checked against. A Qt
    module or plugin the build never had (a new PyInstaller hook can bring one without a Qt upgrade, such as
    `plugins/sqldrivers/qsqlite.dll`, which holds SQLite) stops the packer. `QT_AREA` (any `Qt6*.dll`,
    `PySide6/plugins/**`, `PySide6/qml/**`) is Qt's alone: a file there that isn't in `QT_FILES` stops it even when
    another part's pattern claims it (MSVC's `**/msvcp140*.dll` reaches every folder, WL-129 audit), and the message
    asks to leave it out in the spec, or to read its module's `qt_attribution.json` files, add its code to
    `QT_INSIDE`, then add it to `QT_FILES`. A test keeps `QT_FILES` equal to `BUILD_FILES`' Qt entries. Qt code
    elsewhere (Qt Multimedia's FFmpeg DLLs in `PySide6/`) stays unclaimed with the general message.
  - Pitfall: python.org's and uv's managed Python (CI) name OpenSSL differently (`libcrypto-3.dll` /
    `libcrypto-3-x64.dll`, the same for libssl), and that is the only difference between their builds
    (`UV_BUILD_FILES`). Test a packaging change with both: build with uv's Python in a scratch environment
    (`UV_PYTHON_INSTALL_DIR` and `UV_PROJECT_ENVIRONMENT` in the scratchpad, `uv python install 3.15 --no-bin
    --no-registry`, `uv sync --locked --managed-python --no-default-groups --group build`, then `uv run --no-sync`
    the spec and the packer), which costs no Actions minutes.
  - Versions come from the shipped files where they carry a version resource (`file_version()`: Qt6Core.dll,
    libcrypto, each MSVC runtime DLL), else from the packing environment (`package_version()`: PySide6, Shiboken,
    PyInstaller). Those must be plain numbers (`VERSION`: a `Version:` header is free text), and PySide6 must be
    the shipped Qt's version or a fourth-number release of it (6.12.1.1, never 6.12.10). libffi's DLL has none:
    "the version Python X ships". Pack with `--group build`, or PyInstaller's version is missing.
  - UTF-8 without a BOM (copyright lines keep their names' letters: Michaël; the other texts are BOM-less UTF-8
    too), CRLF, wrapped at 110 characters and never at a hyphen (`wrap()`). The LGPL §4(a) notice comes first. The
    relink paragraph gives both ways: replace the DLLs and `.pyd` files in a copy of the program folder (a copied
    layout folder runs), and rebuild the programs from source for PySide6's and Shiboken's Python modules, which
    PyInstaller puts inside them.
- Third-party code built into a part's files (WL-126) is a `Library` in the part's `inside`, printed in its block
  before `Files:`: the files that hold it (by name; a name the build doesn't hold as that part's stops the packer,
  `check_inside()`), the license, the texts and the makers' copyright lines verbatim. `notice` holds what a license
  asks a binary's documentation to say beyond them: FreeType's (the FTL's "based in part on the work of the
  FreeType Team", WL-127) and libjpeg-turbo's (the IJG License's "based in part on the work of the Independent JPEG
  Group", WL-128) and libtiff's LZW code's (Berkeley's "developed by the University of California, Berkeley",
  WL-128 audit). Read every new license for such a clause.
  - Qt's (`QT_INSIDE`) comes from the `qt_attribution.json` files of Qt's modules at `QT_TEXTS_RELEASE` (6.12.1;
    `gh api repos/qt/<module>/git/trees/v<version>?recursive=1` finds them; some hold a raw tab, so read them with
    `json.loads(…, strict=False)`): their names, license labels and copyright lines (the UCD's label from its
    `LicenseId`, `Unicode-3.0`: the JSON's still says the 2016 agreement), by module in the order of Qt's
    "Third-Party Code Used in Qt" page (`doc.qt.io/qt-6/licenses-used-in-qt.html`: an `<h2>` per module).
  - Kept: what the shipped file holds. Check the DLL itself: printable strings, RTTI class names (`.?AV…@@`),
    exports, a compiled shader (`DXBC`), or imports (`z_inflate` from Qt Core shows Qt GUI has no zlib of its own);
    code that always builds (QRegion, smooth scaling) counts too. A plugin that only imports Qt GUI's FreeType
    doesn't hold it. Today Qt Core's 17 (WL-126) and Qt GUI's 20 plus Wintab in `qwindows.dll` and `qdirect2d.dll`
    (WL-127), then the image plugins' (WL-128): libjpeg-turbo, built into `qjpeg.dll` and `qtiff.dll` (libtiff's
    JPEG compression), at its place in the Qt GUI list, then Qt Image Formats' libtiff and libwebp. The left-out
    ones and why are in the comments above `QT_INSIDE`. Qt SVG holds none: its arc code is Qt GUI's XSVG
    (`Qt6Svg.dll` imports `QGuiSvg`), though qtsvg's `REUSE.toml` still names the USC notice.
  - Qt's JSON can miss a license inside the library (WL-128 audit): libtiff's names only `COPYRIGHT`, yet `tif_lzw.c`
    holds a 1985 Berkeley license and `tif_hash_set.c` an MIT one, and other files add copyright lines. Grep the
    sources the plugin's `CMakeLists.txt` compiles (headers too) for `Copyright` and license words. A license that
    lives only in a source comment ships as an excerpt: `QT_TEXT_SOURCES` gives the path with `#L<first>-L<last>`,
    and the text is those lines with each one's leading ` * ` (` *` when empty) taken off. Such a license is a part
    of its own (`libtiff - LZW compression`), as Qt splits FreeType's BDF and PCF code.
  - libjpeg-turbo's JSON names a `CopyrightFile` (`COPYRIGHT.txt`) instead of `Copyright`: its lines are taken from
    that file. Its two `LicenseFiles` both ship.
  - Texts from code.qt.io (`QT_TEXT_SOURCES`; the GitHub mirror has the same bytes): the library's own license file
    where `qt_attribution.json` names one holding its license alone, as `Qt-<library>.txt` (FreeType's own file
    holds the FTL and the GPL v2 together); a license several share, or one with no file of its own (Wintab's), from
    the module's REUSE folder (`LICENSES/`: `CC0-1.0.txt`, also for BLAKE2's and Keccak's own CC0 files;
    `Unicode-3.0.txt`; `LicenseRef-Lcs-Telegraphics.txt` as `Qt-Wintab.txt`, as SHA-1's was taken), and Apache 2.0
    as apache.org's `Apache-2.0.txt`. Public-domain and CC0 code names a text too: every library does (a test).
    Pinned in `VERBATIM` like the rest.
  - `_fake_app` in `test_msix.py` holds every file a library names (`Qt6Gui.dll`, two platform plugins, the JPEG,
    TIFF and WebP plugins), or `check_inside()` stops every test run of the packer.
  - Any other Qt release, a patch too, stops the packer and fails `test_the_qt_list_is_the_installed_qts_release`
    (a PySide-only 6.12.1.1 ships Qt 6.12.1 and passes). Unlike Python's minor gate this never stops a release by
    surprise: `uv.lock` pins Qt and `store.yml` syncs `--locked`, so only `update-deps` moves it (WL-126 audit).
- Since NOTICES.txt is UTF-8, `check_app` refuses a build path that isn't printable ASCII (`PLAIN_NAME`; a bidi
  control in a file name would show another name than the list holds), and `notices()` runs `not_text()` on the
  finished text (WL-126 audit).
  - The source URLs were checked with `curl` for the versions of 2026-12-06; a wrong version gives 404 (GitHub) or
    a tag page without a tagger (code.qt.io). Check them again when a part changes how it tags releases.
  - It is English only, like the license texts it points to (DECISIONS 2026-12-06).
- CI builds the Store package with `.github/workflows/store.yml` on every published release
  (`.claude/rules/ci.md`); locally, pack with the test identity.
- makepri writes UTF-16 into a pipe: `decode()` makes its error log readable.
- Capabilities: `internetClient` and `runFullTrust` (every packaged Win32 program needs it), nothing else.
  The Start menu entry runs `wholagged.exe`; the app execution alias `wholagged-cli.exe` runs the console
  program, whose own name makes `entry.py` add `--cli`. `test_msix.py` pins all of it.
- Version: `msix_version()` = `__version__`'s three numbers and a 0 (the Store keeps the fourth for itself).
- `resources.pri` (`msix/priconfig.xml`): one index at the project folder's root, with the RESW and folder
  indexers, as a UWP project has it. Pitfall: separate indexes per folder (`startIndexAt`) dropped the
  `Assets/` prefix and the strings, and the manifest's `Assets\X.png` names only resolve as
  `Files/Assets/X.png`. The description is `app.subtitle` from the three catalogues, written as
  `Strings/<lang>/Resources.resw` beside a copy of the logos, outside the layout, so they aren't packed.
  Check a build with `makepri dump /if <layout>/resources.pri /dt detailed`.
- `makeappx pack` validates the manifest against its schema and every `ms-resource:` against the PRI; the
  script shows the tools' file-by-file log only when they fail.
- It signs nothing: Partner Center signs the Store's copy. A local install needs the signing certificate
  trusted machine-wide (admin): with it only in `CurrentUser\TrustedPeople`, `Add-AppxPackage` fails with
  `0x800B0109`, and an unsigned package with programs needs admin too. Hence the install test runs on a hosted
  runner, which is admin and thrown away.

## Install test (WL-115)
- `packaging/windows/install_test.ps1 -Package <test-identity msix>`, from `store.yml` on every run. It refuses
  to install unless `GITHUB_ACTIONS` is `true` and `RUNNER_ENVIRONMENT` is `github-hosted`: its key and the
  machine-wide trust stay behind for a day, so never on a PC of your own or a self-hosted runner.
  - Signs with a self-signed certificate for `CN=wholagged-local-test`, valid one day, key non-exportable in
    `CurrentUser\My` and used by thumbprint (`signtool /sha1 … /s My`): no `.pfx` can exist. Only its public
    part goes into `LocalMachine\TrustedPeople`; then `Add-AppxPackage`.
  - `wholagged-cli --lang en` and `--lang xx` through `cmd.exe /d /c`, with a cleared environment whose PATH is
    System32, Windows and `%LOCALAPPDATA%\Microsoft\WindowsApps` (the alias), from a new empty folder with
    `NoDefaultCurrentDirectoryInExePath` (cmd would look in its current folder first): output read from
    cmd's pipes proves it printed into the calling terminal; exit codes 0 and 2. It checks the header,
    `CheckCount` result lines, `VERDICT:` and `Whose side:`.
  - The window and the `--lang xx` message box start the way the Start menu does, through
    `IApplicationActivationManager` (C# in `Add-Type`), which also gives the process id. UI Automation finds
    the window titled `APP_NAME`, closes it (exit 0); in the box it waits for the OK button (then the label is
    readable too), reads the message and presses OK (exit 2). These two run in the user's normal environment,
    as a player's would: activation doesn't take the caller's.
  - Last, the installed `wholagged.exe` started directly from `InstallLocation` with the same cleared
    environment (`New-CleanStart`) shows its window: Qt, which the terminal program never loads, needs nothing
    from PATH either.
  - A timeout kills the whole process tree (`taskkill /T /F`): killing only cmd.exe would leave the program
    holding the step's output. `[Console]::OutputEncoding` is UTF-8, so the log shows the app's text as it is.
  - Plain ASCII only (`test_msix.py` reads it as bytes): 5.1 reads a `.ps1` without a BOM as ANSI, so a `«` or
    `—` in a pattern would stop matching.
  - The wrong-language message is in the runner's language: `$WrongLanguage` matches all three catalogues.
- Its names (`$Publisher`, `$IdentityName`, `$AppId`, `$AppName`, `$CliCommand`, `$CheckCount`) and patterns are
  checked against the code by `test_msix.py`: a new check, a renamed program or a changed message updates the
  script too.
- Dot-sourced, it only defines its functions: try the terminal, window and box checks on an unpacked build
  with `Test-Cli <dist folder>`, `Test-Window (Start-Process <dist>\wholagged.exe -PassThru)` and
  `Test-MessageBox (Start-Process <dist>\wholagged.exe -ArgumentList '--lang','xx' -PassThru)`.
- Not covered: a PC without the Visual C++ runtime (every runner image has it).

## Store listing (WL-119)
- `packaging/store/<language>.md`: what Partner Center's *Store listings* page takes, one file per
  `<Resource Language>` of the manifest (Partner Center asks for exactly those). `en-us.md` is the source;
  `hy-am.md` and `ru-ru.md` mirror it (the `translator` subagent).
- Each `## Field` heading names a Partner Center field; its one ```` ```text ```` block goes there as it is, sent by
  `submit.py` (Store updates, below). Headings and notes stay English, like Partner Center's own labels.
- Plain text: no URL (Partner Center's rule for the description), HTML or Markdown in a block. The privacy
  policy's URL goes into *Properties* (WL-117), never into the listing.
- Store policy 10.1.3: at most 7 search terms, relevant, no price and no other product's title, so never
  Dota 2, Steam or Valve there (the description may name them, with the trademark line).
- Limits: description 10,000; short description 270 (the field takes 1,000, some views cut at 270); 20 features
  of 200 (the Store adds the bullets); search terms 30 characters, 21 words in all (the older docs' stricter
  reading); copyright 200; "What's new in this version" 1,500; license terms 10,000. `submit.py` has Partner Center's
  own limits (`TEXTS`, `LISTS`: short description 1,000, search terms 40). It stops before any call when a text is over
  its limit, a field is missing, empty or in the file twice, or a text holds a control or invisible character (bidi,
  zero-width, soft hyphen; `UNSEEN`), since nobody sees these texts in Partner Center any more. Only the test counts the
  21 words.
- Keep it true: the description repeats the privacy policy (no ads, no analytics, nothing sent about you) and
  the LICENSE (noncommercial). Change them together.
- The license terms are the only license a Store customer sees: the PolyForm grant, LICENSE's "as is" clause,
  and what the Windows build bundles under its own license (Python: PSF; Qt and PySide6: LGPL v3; PyInstaller's
  start-up code: GPL v2+ with the Bootloader Exception and Apache 2.0; the libraries they bring, such as OpenSSL:
  Apache 2.0), and that their texts come in the app's `licenses` folder. A new part in `make_msix.py`'s
  `COMPONENTS` under another license is named there too (`test_store_listing.py` lists the names).
- Name a limitation where a claim depends on it: the Game Coordinator line says "checked indirectly", the
  Wi-Fi-or-provider feature says "when your router answers ping" (Store policy 10.1).
- `tests/test_store_listing.py` checks the fields and their order, the limits, the layout across languages, a
  description bullet per check in `CHECKS`, `APP_NAME`, the alias and `gui.copy_report`'s label, and the legal
  lines against `LICENSE`. A new check, a renamed button or a new UI language updates the listings too.
- The Store's logos are three PNGs in `packaging/store/` from `make_icons.py` (App icon, below). `submit.py` sends
  them in every listing with each release that changes the app (`LOGOS`: file name → the API's `imageType`; WL-131), so
  nothing under *Store logos → Store display images* is uploaded by hand.
  - `AppTileIcon-300.png` (`Icon`): shown in place of the package's `StoreLogo`, so it fills the image the same way
    (share 1.0, transparent around the plate).
  - `PosterArt-1440x2160.png` (`StoreLogo9x16`; 2:3 in truth) and `BoxArt-2160x2160.png` (`StoreLogoSquare`): Partner
    Center calls the poster the main logo on Windows 10/11 and the box art its fallback; Microsoft Learn says both
    are for games. The icon on the window's background, no text. The Store may lay text over the bottom third, so
    the "w" ends above it.
  - Microsoft Learn (2026-12-24): PNG up to 50 MB, nothing on transparency or margins. Logos have no `description`
    (Microsoft's StoreBroker sends none).
  - A new logo or promotional image: its file from `make_icons.py`, and a line in `LOGOS` with its `imageType`; an
    image of a kind that isn't there stays in the Store as it is.

## Partner Center as it is (WL-117, 2026-12-13)
- The listing's field names differ from Microsoft Learn: search terms are *Additional information → Keywords*
  (7, 40 characters each, 21 words in all; the 30 in `test_store_listing.py` stays the stricter reading);
  *Copyright and trademark info*, *Additional license terms* and *Developed by* (left empty: the publisher name
  shows) sit there too. *Short description* is under *Supplemental fields*.
- Keywords: type one, press Enter. Text left in the box is added again on save (an 8th keyword stops the
  listing with "You cannot add more than 7 keywords"); read the field's `value`, not the chips, which can show
  each keyword twice.
- Screenshots: each image gets its caption in a small editor (*Add image caption*, 200 characters). Uploading
  onto an existing image replaces it and keeps its caption; new ones go into the empty `+` tile, in order.
- An update (WL-144): *Start update* makes a draft with everything from the last submission. Packages: upload the new
  `.msix`; the old one is struck out and goes on *Save*, and the `runFullTrust` warning is expected. Then each
  listing: the texts that changed ("What's new in this version": 1,500 characters), the four images, the logos if
  they changed (*Store logos*), *Save*. Before
  *Submit for certification* the overview says Updated for Packages and Store listings, Complete for Age ratings and
  Unchanged for the rest.
- *Submission options*: the runFullTrust justification takes at most **500 characters** (the text in DECISIONS'
  WL-117 entry). *Notes for certification* moved to *Supplemental info → Additional Testing Information* (6,000).
- *Properties*: the privacy URL field appears only after "Yes, my product uses personal information"; support
  info has Website and Support contact info (URLs), plus a phone and address that stay empty.
- *Pricing*: base price is a currency (USD - United States) and a retail price of 0, which is Free.
- *Age ratings*: the IARC questionnaire for "All Other App Types" is ten Yes/No questions; all No gives 3+,
  Everyone, PEGI 3, USK 0. Saving needs the owner's tick on the IARC Terms of Use (an agreement in their name,
  which the session leaves to them).
- The session drove a separate Edge profile over CDP (`--remote-debugging-port`, Playwright `connect_over_cdp`);
  the owner only logged in. The profile folder is deleted afterwards.
- Store updates (WL-134): every published release's `store.yml` sends its package to the Store itself (job `submit`,
  `packaging/store/submit.py`, `.claude/rules/ci.md`): a new submission from the last published one, this release's
  MSIX in place of the old, and in each listing the screenshots with their captions, the logos and every text of
  `packaging/store/<language>.md` that differs from the Store's (WL-151); then it commits and follows it until
  certification starts. Still by hand: *Properties*, *Pricing*, and *Submission options* (the API has no
  field for the runFullTrust justification, checked 2026-12-23).
  - The texts go under their names in the API's "Base listing resource" (Microsoft Learn; `TEXTS`, `LISTS`): Description
    `description`, What's new `releaseNotes`, Short description `shortDescription`, Copyright and trademark info
    `copyrightAndTrademarkInfo`, Additional license terms `licenseTerms`; Product features `features` and Search terms
    `keywords` are arrays, an item per line. A new `## Field` in the files needs its name there (a test says so).
  - The files win: a text changed in Partner Center goes back to the file's with the next app release.
  - A new listing language is added in Partner Center first: a submission without it stops the job ("the submission has no
    … listing").
  - The job's log names what it sends: "New listing texts: en-us (description, releaseNotes), …". Texts are compared
    line by line, without line ends and trailing blanks. Captions and images aren't compared: they go out with every
    submission.
  - A text named with every release is one the Store hands back altered (harmless, the same text goes out again) or one
    the API ignores: look at the public page once, and if it still shows the old text, that field needs another way.
  - What the Store shows now can be read without a login, in the public catalogue's answer (the `displaycatalog` address
    below, one `languages=` at a time): `LocalizedProperties[0]` holds `ProductDescription` and `ShortDescription`, the
    other texts are elsewhere in it. Its line ends are bare LF (2026-12-23).
  - A docs-only release sends no text either; its notice names those that wait ("Listing texts that wait for the next
    release that changes the app: …"). A text that can't wait (a claim that became wrong) needs a new "What's new" too,
    which sends the release to the Store.
  - Before a release that changes the app, update each listing's `## What's new in this version` (the translator
    subagent; 1,500 characters; it is what Store players read). That text decides: when the English one is what
    the Store already shows, the release changes nothing for Store players (docs, tooling) and the job sends nothing.
    A release that changes the app without a new text doesn't reach the Store: the job's notice says so, and only a
    new patch release with the text fixes it (the job runs the tag's files). The same while the last app release is
    still in certification: a pending submission whose English text is ours means "docs only, skip".
  - Skipped too when the Store already offers this or a newer version, or a pending submission holds it. Another
    pending submission (one started in Partner Center) stops the job: finish or delete it, then re-run the job.
    A submission the job made and couldn't commit is deleted.
  - The same stop meets a release made while the last app release is still in certification (a few hours at least,
    up to days): the job fails with "a submission is already in progress", and the repo is fine. Wait until the Store
    offers the earlier version (`displaycatalog.mp.microsoft.com/v7.0/products/9PLC0R4HZM6S?market=US&languages=en-us`,
    `PackageFullName`), then re-run the failed job while the `msix` artifact lasts (`retention-days: 3`); after that
    only a new patch release sends it. Two app releases within a day are best made one: the later one then reaches
    the Store by itself.
  - Partner Center doesn't show an API submission's changes before it is committed, and one edited in Partner
    Center can no longer be committed through the API: never touch a pending submission by hand.
  - The Store API's app is the Store ID; its token comes from Entra ID (memory and DECISIONS 2026-12-20 hold the
    setup: tenant "Default Directory", app "wholagged GitHub Store release" with the Developer role, federated
    credential for environment `store-submit`). If the API ever refuses Developer, Partner Center's docs ask for
    Manager: raise it there, then re-run the job.
  - Fallback by hand (WL-144's way above) only when the job can't run; it would block the next job until certified.

## Store screenshots (WL-120)
- `packaging/store/make_screenshots.py` (Windows only) writes `screenshots/<listing language>/<n>-<scenario>.png`:
  the real `MainWindow` after a FakeNet run (`SCENARIOS`: provider, home network, Valve, all fine), drawn on Qt's
  offscreen platform. Run it after any visible change to the window or the verdict texts, and commit what it
  writes; the same code gives the same bytes, so a run without a change leaves git clean.
- `QT_SCALE_FACTOR=2` gives 2400 × 1720 from the 1200 × 860 window: Partner Center wants 1366 × 768 or larger.
  `QT_QPA_FONTDIR` points at Windows' fonts (offscreen has none), and `gui.style_app()` gives the app's own font
  and style sheet, the same call as `run_gui()`: without it the window is Qt's grey default. Qt variables from the
  shell that change the look (`QT_OVERRIDES`: style, DPI, scaling) are removed first, so the bytes stay the same.
- The images may carry image chunks only (IHDR, pHYs, IDAT, IEND): a text or EXIF chunk could put a path or a
  machine name into the public repo, and the guard reads diffs as text (`test_store_listing.py`).
- The verdict card stands beside the checks, its answer in the top two thirds the Store asks for. Nothing is drawn
  over the window: the Store forbids added logos and marketing text. `_shot()` hides the version beside the name, so a
  version bump alone doesn't need new screenshots.
- The `## Screenshot captions` field of each listing has one line per image, in file order (200 characters each).
  A new scenario needs its line in all three listings. `test_store_listing.py` loads the script without Qt (it
  imports `gui` inside its functions), and checks the folders, names, PNG sizes and captions.
- Stale images (WL-130): next to each PNG the script writes `<n>-<scenario>.txt`, the window's texts one per line
  (`_texts()`: top bar, hero with the ring's texts, tiles, route, every row with its open details, verdict, buttons;
  never the version).
  `test_the_screenshots_show_the_current_texts` makes them again without Qt (`window_texts()`) and says "run
  make_screenshots.py" when a verdict, advice, summary, label or FakeNet result changed. So a text change in
  `locales/` usually means running the script (Windows) in the same task; the PNGs of untouched scenarios stay
  byte-identical.
  - `_texts()` mirrors `gui.py` by hand, so it is compared with the real window's visible labels and buttons
    (`_widget_texts()`, with what the ring and the route paint: their `texts()`) by `_shot()`,
    which stops with "update _texts()", and by `test_gui.py` for every language and scenario (Windows), so a
    changed label in `gui.py` fails a test too. A new label in the window needs its line there. It lists
    scrolled-out widgets too (the last checks): their change asks for a run that leaves the PNGs as they were.
  - Never edit a `.txt` by hand to make the test pass: the PNG beside it would keep the old text.
  - Files of a removed scenario are deleted only after all of a listing's shots worked, so a stopped run leaves
    the old ones in place.
  - The run pins `sys.platform` to `win32` (`_run()`): the Store's screenshots are the Windows app, and the test
    runs on the Linux runner too. Per-platform advice must read `sys.platform` for the pin to hold (WL-40). A
    module first imported inside the run that reads the platform at import would stay set up for Windows in that
    test process: import such modules at the top.
  - The `.txt` files are written with LF; git checks them out with CRLF on Windows (`core.autocrlf`), so the test
    reads them with universal line ends.

## App icon (WL-76)
- `packaging/icon/wholagged.svg` is the one source: a white "w" (a ping graph) on an accent `#c8402e`
  rounded square. Keep it hand-written: no editor metadata, `<image>` or `href` (`test_icons.py`).
- After changing it: `uv run python packaging/icon/make_icons.py` (Qt offscreen, QtSvg from
  `pyside6-essentials`), then commit everything it writes. Never edit a PNG or the `.ico` by hand.
  - `src/wholagged/icons/wholagged-<px>.png`: the window, 9 sizes; shipped in the wheel (uv_build takes every
    file in the package) and in the Windows build (`datas`).
  - `packaging/windows/wholagged.ico`: 8 sizes, 32-bit bitmaps with an AND mask below 256 px, PNG at 256.
    Qt's own ICO writer saves one image per file, so `ico()` / `dib()` write the container.
  - `packaging/windows/msix/Assets/`: the MSIX logos, named with MRT qualifiers (WL-82 needs `makepri`).
  - `packaging/store/`: the Store listing's logos, never packed: the app tile icon (WL-121), poster art and box art
    (`STORE_ART`, WL-131), whose `ART_BACKGROUND` is `gui.BG`: a new window background needs a new run (a test says so).
  - `web/public/favicon.svg` (a byte copy of the source) and `favicon-32.png` (the same bytes as the window's
    32 px PNG): the website's icon (`.claude/rules/web.md`).
- It deletes PNGs of sizes it no longer makes. The same SVG gives the same bytes (git stays clean); a Qt
  upgrade may change them, which is fine to commit.
- PNGs hold only `IHDR`, `pHYs`, `IDAT`, `IEND`: no text chunk with a name or a path (public repo).
- `tests/test_icons.py` pins the sizes, formats, mask, accent colour and that all files come from one run;
  change its lists together with the generator's.
  - Where no other file holds the same image (the app tile icon), "one run" is checked by pixels: `png_rgba()`
    (zlib, the row filters undone; itself checked against the `.ico`'s bitmaps) reads the PNG, and `_shape_check()`
    compares every pixel with the SVG's geometry (`viewBox`, the `<rect>` with its `rx`, the polyline's `points`
    and `stroke-width`): distances to the rounded square and to the line say stroke colour, accent or transparent;
    pixels within one image pixel of an edge are skipped. It also covers the window PNGs, so the byte chain to
    the `.ico` and the MSIX logos starts at the current SVG, and the poster and box art (one pixel in 7 both ways:
    all 7.8 million would take too long).
  - It models exactly today's shapes: one rounded `<rect>` and one polyline with round caps and joins. A new
    element, a path or another cap or join makes it fail until `_shape_check()` models it too.

## Pitfalls
- After renaming the distribution or a script, `uv run` (inexact sync) installs the new one next to the old
  one, and the next `uv sync` (exact) removes the old one with every script both list.
  - Run `uv sync` before any `uv run` after such a rename.
  - Repair with `uv sync --reinstall-package wholagged`.
- This shell has `.venv\Scripts` on PATH, so `uv run <cmd>` in another checkout silently falls back to
  this venv's script. Take it off PATH when reproducing install problems elsewhere.
- A new system Python patch (3.15.2 → 3.15.3) makes the next `uv sync` / `uv add` rebuild `.venv`. VS Code's
  Python tool extensions (Black, isort, autopep8) run from `.venv\Scripts\python.exe`, so the rebuild deletes
  `Lib` and stops at "Access is denied" on `Scripts`. Don't stop their processes (they are the owner's): move the
  left-over `.exe` files from `.venv\Scripts` to the scratchpad (a running exe can be moved on the same drive)
  and run `uv sync` in the same command. The hooks survive the half-built venv (`claude-tooling.md`).
- `uv build` writes a `.gitignore` (`*`) into the output folder; upload-artifact leaves it out (hidden file).
- uv 0.13 writes a normalised `pyproject.toml` into the sdist and keeps the original next to it as
  `pyproject.toml.orig` (like Cargo): expected, and only our own comments are in it.

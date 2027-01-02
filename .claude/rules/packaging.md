---
paths:
  - "pyproject.toml"
  - "uv.lock"
  - ".python-version"
  - "src/wholagged/__init__.py"
  - "alias/**"
  - "packaging/icon/**"
  - "src/wholagged/icons/**"
trigger: model_decision
description: "Version, dependency caps, names, PyPI, the dota-netcheck alias, the app icon, uv pitfalls. Read before changing pyproject.toml, uv.lock, .python-version, src/wholagged/__init__.py, alias/, packaging/icon/ or src/wholagged/icons/."
---

# Packaging, version and names

## Version and dependencies
- The version lives in `pyproject.toml`, `__init__.__version__` and `alias/dota-netcheck/pyproject.toml`;
  tests fail if they differ.
- Bump with `uv version --bump patch|minor`, then set the same `__version__` and the alias's `version`. Since 1.0 a major version
  means that an old command, option or format stopped working, which rule 4 avoids.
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
- A new version is installable a few minutes after the upload, not at once: the index (`/simple/`) comes from a cache, a different
  one in each place, and `uvx wholagged@X.Y.Z` says "no version" until then. Try it with `--refresh` (WL-174).
- The Linux packages the README names are what `ldd` misses for Qt's `libqxcb.so` on GitHub's bare Ubuntu 26.04; Qt's own message names
  `libxcb-cursor0` only, whichever is missing. After a Qt minor upgrade, look again (WL-174).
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

## App icon (WL-76)
- `packaging/icon/wholagged.svg` is the one source: a white "w" (a ping graph) on a rounded square in the orange of
  the window's main button, `#ff7a4d` at the top → `#e5482f` at the bottom (WL-174). Keep it hand-written: no editor metadata,
  `<image>` or `href` (`test_icons.py`).
- After changing it: `uv run python packaging/icon/make_icons.py` (Qt offscreen, QtSvg from
  `pyside6-essentials`), then commit everything it writes. Never edit a PNG or the `.ico` by hand.
  - `src/wholagged/icons/wholagged-<px>.png`: the window, 9 sizes; shipped in the wheel (uv_build takes every
    file in the package) and in the Windows build (`datas`).
  - `packaging/windows/wholagged.ico`: 8 sizes, 32-bit bitmaps with an AND mask below 256 px, PNG at 256.
    Qt's own ICO writer saves one image per file, so `ico()` / `dib()` write the container.
  - `packaging/windows/msix/Assets/`: the MSIX logos, named with MRT qualifiers (WL-82 needs `makepri`).
  - `packaging/store/`: the Store listing's logos, never packed: the app tile icon (WL-121), poster art and box art
    (`STORE_ART`, WL-131) and the 16:9 hero art (`STORE_HERO`, WL-174), on the window's background (`gui.BG`, the hero art with
    `gui.draw_glows()` too): a new window background needs a new run (a test says so).
  - `web/public/favicon.svg` (a byte copy of the source) and `favicon-32.png` (the same bytes as the window's
    32 px PNG): the website's icon (`.claude/rules/web.md`).
- It deletes PNGs of sizes it no longer makes. The same SVG gives the same bytes (git stays clean); a Qt
  upgrade may change them, which is fine to commit.
- PNGs hold only `IHDR`, `pHYs`, `IDAT`, `IEND`: no text chunk with a name or a path (public repo).
- `tests/test_icons.py` pins the sizes, formats, mask, the plate's gradient and that all files come from one run;
  change its lists together with the generator's.
  - Where no other file holds the same image (the app tile icon), "one run" is checked by pixels: `png_rgba()`
    (zlib, the row filters undone; itself checked against the `.ico`'s bitmaps) reads the PNG, and `_shape_check()`
    compares every pixel with the SVG's geometry (`viewBox`, the `<rect>` with its `rx`, the polyline's `points`
    and `stroke-width`): distances to the rounded square and to the line say stroke colour, the gradient's colour at that
    height (± 2) or transparent;
    pixels within one image pixel of an edge are skipped. It also covers the window PNGs, so the byte chain to
    the `.ico` and the MSIX logos starts at the current SVG, and the poster, box and hero art (one pixel in 7 both ways,
    in 13 for the hero art: all of them would take too long; `_backdrop()` computes its glows from the design's numbers).
  - It models exactly today's shapes: one rounded `<rect>` with a vertical two-stop gradient and one polyline
    with round caps and joins. A new element, a path or another cap or join makes it fail until `_shape_check()` models it too.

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

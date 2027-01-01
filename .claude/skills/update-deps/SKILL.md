---
name: update-deps
description: Bring wholagged's Python version and dependencies up to date (CLAUDE.md rules 1 and 2) - match the system Python, upgrade packages, the uv build backend and pinned GitHub Actions, and adapt the code. Use when the session-start check reports an ACTION for Python or dependencies, and at the start of each milestone.
---

# Update the Python version and dependencies

uv only. Never pip, venv or bare `python` (the guard hook blocks them).

## 1. Python must match the system (rule 1)
1. `uv python list --only-installed`. The "system" Python is the newest stable CPython installed outside
   the project's `.venv`. Compare its `major.minor` with `.python-version`.
2. If the system one is newer, first check that every dependency supports it: try
   `uv lock --upgrade --python X.Y` on a scratch copy of the tree, or check that PyPI has wheels
   (PySide6 / shiboken6 are the usual blockers).
3. If supported: `uv python pin X.Y`, set `requires-python = ">=X.Y"` in `pyproject.toml` and `alias/dota-netcheck/pyproject.toml`, `uv lock`,
   `uv sync`, then update the Python badge and text ("Clean computer" too) in `README.md`, `README.hy.md`, `README.ru.md`,
   and the Python version in `.github/workflows/*` if it is set there. ruff takes its target version from
   `requires-python`, so nothing else to change there.
4. If not supported yet: keep the current pin, log it in `DECISIONS.md`, and add
   "move to Python X.Y when <package> supports it" to the epic in `TASKS.md` it fits best.

## 2. Packages (rule 2)
1. `uv tree --outdated --depth 1 --all-groups` lists what is behind (the `build` group too: PyInstaller).
2. `uv lock --upgrade` (or `uv lock --upgrade-package <name>`), then `uv sync`.
   Runtime dependencies are capped at the next minor (`name>=A.B.C,<A.B+1`), so this takes only patch
   releases. When the list shows a new minor or major of one (say `X.Y.Z`), raise its floor and cap in one
   command: `uv add "pyside6-essentials>=X.Y.Z,<X.Y+1"` (it locks and syncs too), then do step 3 and verify
   as in section 4.
3. For each **major** bump, and each PySide6 minor, read the package's changelog for breaking changes and
   adapt the code (PySide6: deprecated enums and APIs; pytest: removed options).
4. Raise the lower bounds to the versions you tested. A runtime spec without a cap replaces the capped one,
   so always write both: `uv add "pyside6-essentials>=A.B.C,<A.B+1"`, `uv add --dev "pytest>=…" "ruff>=…"`,
   `uv add --group build "pyinstaller>=…"` (this one installs the group; a plain `uv sync` removes it again).
   `tests/test_packaging.py` fails unless the floor is the locked minor and the cap the next one, and
   unless `shiboken6` is locked at PySide6's version. Never hand-edit the dependency lists.
5. `uv audit` must report no known vulnerabilities (it covers the `build` group too).
6. New ruff or ty version? Run `uv run ruff check` / `uv run ty check` and fix new findings rather than silencing them.
7. New Python, PySide6 or PyInstaller (a new Qt minor often needs new PyInstaller hooks)? Rebuild the
   Windows app once (`.claude/rules/windows-build.md`) and run both programs. Once the Store package ships
   (WL-82), Python's, OpenSSL's and Qt's security fixes reach players only through a rebuild and a release.
   Pack it too (`make_msix.py`): a file the new version adds that no part in `COMPONENTS` claims stops it, and
   `NOTICES.txt` shows the new versions. A new Qt module or plugin stops it too, since Qt claims only `QT_FILES`:
   leave it out in the spec, or read its module's `qt_attribution.json` files and update `QT_INSIDE`, `QT_FILES`
   and `test_msix.py`'s `BUILD_FILES` together. A new Python minor also needs the Python license texts taken again
   from the sources `make_msix.py`'s comment above `VERBATIM` names (then `VERBATIM` and `PYTHON_TEXTS`); until then
   `test_the_python_texts_are_this_pythons_minor` fails and the packer stops. A new Python patch passes that gate,
   so compare its texts by hand: `Doc/license.rst` and `Modules/expat/COPYING` at the new tag, hacl-star's
   `dist/LICENSE.txt` at the revision the tag's `Modules/_hacl/refresh.sh` pins, and the tail of the new python.org
   `LICENSE.txt` from "Additional Conditions for this Windows binary build" (LF line ends), against the pinned
   hashes; take any that changed, and move `PYTHON_TEXTS_RELEASE` to the new release.
   Qt is gated by its exact release (WL-126): any new Qt, a patch too, fails
   `test_the_qt_list_is_the_installed_qts_release` and stops the packer until `QT_INSIDE` is taken again. List
   the attribution and license files at both tags and diff the two lists (never `compare`: it returns at most
   300 files and missed zlib's, PCRE2's and TinyCBOR's changes in 6.12.0...6.12.1), for qtbase and qtimageformats:
   `gh api "repos/qt/qtbase/git/trees/v<tag>?recursive=1" --jq '.truncated, (.tree[] | select(.path | test("qt_attribution[.]json$|LICEN[CS]E|COPYING")) | "\(.sha) \(.path)")'`
   (gh's jq refuses `\.` in a string, hence `[.]`; check `truncated` is false). Retake every changed
   `qt_attribution.json` entry (a library a Windows build holds, its license and copyright lines) and license file
   (`QT_TEXT_SOURCES`' paths, hashes in `VERBATIM` and `COMMITTED_TEXTS`), add new ones, then move
   `QT_TEXTS_RELEASE`.

## 3. Build backend and tools
- The website's Wrangler (`web/`, `.claude/rules/web.md`): `npm outdated --prefix web`; to update, in `web/`
  run `npm install --save-dev --save-exact --ignore-scripts wrangler@<version>`, then `npm audit --prefix web`
  (no known vulnerabilities), `npm audit signatures --prefix web` (valid registry signatures) and, from `web/`,
  `node node_modules/wrangler/bin/wrangler.js deploy --dry-run`. Its `engines` want a newer Node → the READMEs' "Clean computer".
- `[build-system] requires` must be `uv_build>=<CI's uv>,<next minor>` (for example uv 0.13.9 →
  `uv_build>=0.13.9,<0.14.0`), where CI's uv is the newest one the pinned `setup-uv` knows (below), even when the
  local uv is newer. This is the one table that is edited by hand, in
  `pyproject.toml` and in `alias/dota-netcheck/pyproject.toml` alike (`tests/test_alias.py`). A new minor of uv goes into the
  READMEs' "Clean computer" too (`tests/test_docs.py`).
- GitHub Actions (when workflows exist): bump each pinned action to its latest release SHA,
  for example `gh api repos/actions/checkout/releases/latest --jq .tag_name` and then
  `gh api repos/actions/checkout/commits/<tag> --jq .sha`. Keep the `# vX.Y.Z` comment next to the SHA.
  The repo runs only the exact SHAs on its allow-list: replace the old pin in `ALLOWED_ACTIONS`
  (`tests/test_workflows.py`) and in the repo setting, as `.claude/rules/ci.md` says, or CI refuses the action.
- Dependabot's pull request (the session check names it; monthly, all actions in one) is a notice. Never merge it: its SHAs aren't on the
  allow-list, so CI refuses to start or fails. `gh pr diff <n>` shows the new pins; check each as `ci.md` says (`compare` prints
  `identical`), change the setting first, then the workflows and `ALLOWED_ACTIONS` in one commit of your own on `main`. Dependabot then
  closes its pull request by itself; close it by hand if it doesn't within a day.
- `setup-uv` installs the newest uv in **its own** checksum list (`version: latest-known`), not the newest
  uv. That uv must be inside the `uv_build` range, or the offline builds in `release.yml` and `store.yml` fail and
  `uv sync` fetches an unpinned `uv_build`. So bump the pin to the newest release like the other actions, and set the
  range from the newest uv in that release's list in the same commit:
  `gh api -H "Accept: application/vnd.github.raw" "repos/astral-sh/setup-uv/contents/src/download/checksum/known-checksums.json?ref=<tag>" | grep -oE 'windows-msvc-[0-9.]+"' | sort -V | tail -1`
  - The session check's note "Build backend: … stays with uv X here …" is this same check, already done: nothing to do.
  - Its ACTION means that CI's uv is past the range, that a newer setup-uv is out, or that the hook couldn't tell: run
    the command above before touching the range.

## 4. Verify and ship
`uv run ruff check`, `uv run ty check`, `uv run pytest -q`, and the headless GUI smoke test from `finish-task`. Record
everything under `Dependencies` in CHANGELOG, then run `finish-task`.

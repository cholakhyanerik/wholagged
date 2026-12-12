---
paths:
  - ".claude/**"
  - "CLAUDE.md"
  - "tests/test_claude_hooks.py"
  - "tests/test_claude_md.py"
---

# Claude Code tooling (`.claude/`) and keeping CLAUDE.md short

## Hooks
- Hooks run with `uv run --no-project python` and call `uv run --frozen`, so they never rewrite `uv.lock`.
- Each hook command is `VIRTUAL_ENV= uv run --no-project --no-config --directory "${CLAUDE_PROJECT_DIR}" --quiet
  python -I …` (`test_claude_hooks.py`). It needs a POSIX shell (Claude Code runs hooks through Git Bash on Windows).
  - `VIRTUAL_ENV=`: VS Code sets it to the project's `.venv`, and `uv run` exits 2 on a broken *active* venv (a
    half-finished rebuild), which Claude Code reads as "block": every Bash, Edit and Write call, even Monitor,
    stopped until the owner ran `uv sync`. Without it uv skips a missing interpreter and takes the system Python.
    The hooks use the standard library only, so any Python 3.15 runs them. A `python.exe` that exists but can't
    run still blocks: then `uv sync` from a terminal.
  - `--directory`: uv reads `.venv`, `.python-version` and `uv.toml` from its working folder upwards, so one planted
    in a folder the session moved into (`c:\tmp`, an unpacked download) would choose the guard's interpreter. From
    the repo it finds only the project's. `--no-config` also skips user-level `uv.toml`; `-I` keeps `PYTHON*`
    variables and the script's folder off `sys.path`.
  - The hook then starts in the repo, so `guard.py` first moves to the event's `cwd` (`enter_session_cwd()`): a
    command's relative paths (`rm -rf ..`) are judged from the session's folder, as before.
- `guard.py` fails open (a crash lets the call run): keep `tests/test_claude_hooks.py` green when changing it.
- The guard also checks commands nested in `uv run`, `bash -c`, `powershell -Command` and `cmd /c`.
- A recursive delete is blocked for a drive root, the repo, `.git`, the home folder and any folder that holds one of
  them (`C:/dev`, `C:/Users`).
  - `expand_path()` expands `$VAR`, `${VAR}`, `%VAR%`, `$env:VAR`, `${env:VAR}` and `~`; on Windows it reads Git
    Bash's `/c/dev`, any admin share `//host/c$/` and the device forms `//?/C:/`, `//?/UNC/host/c$/` as `C:/dev`
    (on Linux `\` stays a plain character).
  - `judged_folder()`: a wildcard (`*?[{`) counts from the path before its first part, and a `..` after it climbs
    from there: `C:/d*`, `~/[^x]*`, `/c/*/wholagged` and `/c/tmp/*/../../dev` are blocked, and so is `build*` in the
    repo's own folder (name the paths exactly). Matching the pattern instead missed `[^x]`, `?*` and middle parts.
    It uses the OS's own `Path.parts`: with `PurePosixPath`, `C:/d*` began with a bare `C:`, the current folder.
  - Bash brace lists are expanded (`expand_braces()`), then PowerShell's `Remove-Item a,b` is split per item.
  - Relative targets are judged from every folder the command may be in (`moved()`, at most 16): the session's,
    and each place a `cd` / `pushd` / `Push-Location` / `Set-Location -Path:X`, `env -C`, `sudo -D` or
    `uv [run] --directory` leads. A `cd` can fail, run in a subshell or be undone (`cd -`, `popd`), so the session's
    folder is never dropped; the cost is that `cd /c/tmp && rm -rf build*` is blocked while the session is in the
    repo (give the full path instead). Past 16 folders the oldest `cd` destinations go, never the newest.
  - Limits, because a crash or a hook past its 30 s timeout lets the call run: brace expansion is iterative and
    stops at 64 words (the word then counts as a wildcard), and one recursive delete may need at most 2000
    target × folder checks (`MAX_PATH_CHECKS`), or it is blocked.
  - `unwrap()` knows each wrapper's options that take a value (`sudo -u root rm`, `nice -n 5 rm`) and reads
    `env -S "…"` as the command; uv's global options before `run` (`uv --quiet run …`) are skipped.
  - Not modelled: bash backslash escapes (`\.\./x`), variables set in the same command (`D=/c/dev; rm -rf $D`) and
    command substitution. The guard is a net for mistakes, not a sandbox.
- Documents and spreadsheets (pdf, docx, xlsx, csv) are not committed unless listed in
  `.claude/hooks/allowed-documents.txt`.
- `stop_check.py` runs the tests when code, `CLAUDE.md`, `.claude/rules/`, a README, `alias/`, `packaging/` or `web/`
  changed.
- `session_start.py` reports CLAUDE.md growing past ~200 lines.

## Agents and skills
- Subagents use `model: inherit` and no `effort` field (rule 13).
- Agents and skills added to `.claude/` load only in the next session. In the session that creates them,
  run a `general-purpose` agent and tell it to follow the agent file.
- The auto-mode classifier may refuse edits to permission rules in `.claude/settings.json`. Don't work
  around it; mention it to the owner.

## CLAUDE.md and `.claude/rules/` (rule 17)
- CLAUDE.md holds only the owner's rules, the architecture and pointers. Aim for ~200 lines; 400 is the limit.
- Everything else goes into a `.claude/rules/<topic>.md` file that starts with a `paths:` list:
  ```
  ---
  paths:
    - "src/wholagged/gui.py"
  ---
  ```
- `paths:` is required: a rules file without it loads in every session.
- Globs are relative to the repo root. Write each one out; no `{a,b}` braces.
- Every glob must match at least one file, or the file silently never loads (for example after a rename).
- List every rules file in CLAUDE.md's "Where the details are" table.
- Keep rules files short; split one when it grows.
- `tests/test_claude_md.py` checks all of the above, the 400-line limit and that CLAUDE.md has no `@` imports.

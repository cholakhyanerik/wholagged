---
paths:
  - "**/*.py"
  - "pyproject.toml"
trigger: model_decision
description: "Best practices for the project's Python 3.15 (rule 19), ruff, encoding pitfalls on Windows. Read before writing or changing any .py file or pyproject.toml."
---

# Python: best practices (rule 19)

## Style and tools
- Modern typed Python 3.15: `from __future__ import annotations`, dataclasses, `StrEnum`, PEP 695 generics.
- ruff must be clean. `# noqa: <code> - <reason>` only with a reason.
- ruff's default rule set is broad (`BLE`, `RUF`, `PLW`, `I`, …); the project adds `S` (security) and `W` (stray whitespace).
- No `ruff format` (DECISIONS 2026-12-31): break lines by hand like the code around them, at about 120 characters.
- **`uv run ty check`** (WL-172) must be clean too: `src`, `packaging`, `.claude/hooks`, not the tests (their fakes are the wrong type on
  purpose, and every line of theirs runs). `python-platform = "all"` checks the code for each system in one run.
  - Fix the cause: keep a layout or a widget in an attribute instead of asking Qt for it (`layout()` can be None), narrow a value once
    with `is not None`. `# ty: ignore[<rule>] - <reason>` only where a stub is wrong: PySide6's `QImage.save()` says `bytes`, but takes
    only a `str`. So run what a type fix changed.
  - An attribute with the name of a Qt method (`self.scroll`) hides it: pick another name.
- `fakes` is configured as a local module for import sorting.
- uv only: never `pip`, `venv`, `requirements.txt` or a bare `python` (the guard hook blocks them).

## How code is written here
- **Types say what is possible.** New functions are annotated (tests needn't be); a fixed set of values is a `StrEnum`,
  not a string; a missing value is `None`, never 0 or `""` that could be read as a result ("can't tell" is a state of its
  own: `SKIP`).
- **Logic apart from I/O.** What decides or parses takes plain data and returns plain data (`decide()`, the parsers), so
  the tests need no network, window or real PC. What touches the system is small and replaceable.
- **Narrow errors.** Catch the exception you can do something about, where you can. `except Exception` only at a boundary
  that must survive (a check, a hook, the app's start), with the reason in its `noqa`. No error is dropped silently:
  it becomes a result, a note or a message.
- **Everything outside is bounded.** Each socket and HTTP call has a timeout, so does each process the app or a hook
  starts; a read has a size limit, a pool a worker limit. Input from Valve, files and the command line is checked
  before use (`checks.md`).
- **Resources close themselves:** `with` for files, sockets, pools and handles.
- `pathlib` for paths, f-strings for text, `encoding="utf-8"` on every text file, argv lists for processes (no
  `shell=True`). No mutable default argument, no work at import beyond constants.
- **Standard library first.** A dependency needs a reason that outweighs its size, updates and license (`packaging.md`).
- One function does one thing and is named after it; no copy of code that exists, no code for "later".
- A comment or docstring says why, or what would go wrong; the code says what.
- A bug fix comes with a test that failed before it (`tests.md`).
- The other languages here follow their own practices the same way: PowerShell in `packaging/windows/`, HTML and CSS in
  `web/`, YAML and bash in `.github/`.

## Pitfalls
- Python 3.15 runs in UTF-8 mode by default, so printing Armenian to a Windows console or pipe is safe.
- Windows PowerShell 5.1's `Set-Content -Encoding utf8` / `Out-File` write a BOM (it slipped into both
  `pyproject.toml` files once). Worse, `Get-Content` reads a UTF-8 file as the ANSI code page: passed on to
  `Set-Content -Encoding utf8` or `>`, each Armenian and Russian letter becomes two wrong ones (measured 2026-12-27).
  Edit files with the edit tools or `sed` in Bash, never PowerShell writes: the guard blocks them in the repo (WL-173,
  `claude-tooling.md`). 5.1 is Gemini's only shell on Windows. Logs and scratch files go outside the repo.
- Through the Bash tool, a heredoc turns `\\` into `\`, even quoted (`<<'EOF'`): `'\\b'` in a Python string
  written that way became a backspace (WL-115). Write text with backslashes with the Write or Edit tool.

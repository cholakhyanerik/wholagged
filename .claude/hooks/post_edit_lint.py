"""PostToolUse hook: what follows every edit of a file, right away.

- A Python file: `ruff check` on it. Problems go back to the agent on stderr with exit code 2, so they are fixed in the
  same step instead of piling up.
- CLAUDE.md, AGENTS.md or GEMINI.md in the repo's root: its text is copied over the other two, since Claude Code reads
  one of them and Gemini the others (CLAUDE.md rule 17). guard.py lets such an edit start only from three equal files.

By hand, after a change no hook saw (a shell command, a merge):
    uv run --no-project python .claude/hooks/post_edit_lint.py --sync CLAUDE.md
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE_FILES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")


def sync_rules(name: str) -> list[str]:
    """Copy the rule file `name` over the other two; the names of those that changed."""
    text = (ROOT / name).read_bytes()
    changed = [other for other in RULE_FILES if other != name
               and not ((ROOT / other).is_file() and (ROOT / other).read_bytes() == text)]
    for other in changed:
        (ROOT / other).write_bytes(text)
    return changed


def after_rule_edit(name: str) -> int:
    """Two files that differ from each other were not one text before this edit: copying would lose what one holds."""
    others = {(ROOT / other).read_bytes().replace(b"\r\n", b"\n") for other in RULE_FILES
              if other != name and (ROOT / other).is_file()}
    if len(others) > 1:
        print(f"{name} was not copied: the other two rule files differ from each other. Look at `git diff`, bring the "
              f"changes together in {name}, then run `uv run --no-project python .claude/hooks/post_edit_lint.py --sync "
              f"{name}`.", file=sys.stderr)
        return 2
    if changed := sync_rules(name):
        context = f"The same text is now in {' and '.join(changed)} too (one text, rule 17): commit all three together."
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}))
    return 0


def lint(rel: Path) -> int:
    try:
        proc = subprocess.run(
            ["uv", "run", "--frozen", "--quiet", "ruff", "check", "--output-format", "concise", str(rel)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 0
    if proc.returncode == 1:  # 1 = lint findings; anything else is a tool problem, not the code's
        print(f"ruff found problems in {rel}. Fix them now:\n{proc.stdout.strip()}", file=sys.stderr)
        return 2
    if proc.returncode != 0:
        print(f"post_edit_lint: ruff could not run ({proc.returncode}): {proc.stderr.strip()[:300]}", file=sys.stderr)
    return 0


def main() -> int:
    # Windows looks for a program in the current folder (the repo) before PATH: no planted uv.exe runs.
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    if sys.argv[1:2] == ["--sync"]:
        if len(sys.argv) != 3 or sys.argv[2] not in RULE_FILES:
            print(f"usage: post_edit_lint.py --sync <{' | '.join(RULE_FILES)}>", file=sys.stderr)
            return 1
        changed = sync_rules(sys.argv[2])
        print(f"{' and '.join(changed)} now hold {sys.argv[2]}'s text" if changed else "the three were equal already")
        return 0
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        return 0
    path = (event.get("tool_input") or {}).get("file_path") or ""
    try:
        rel = Path(path).resolve().relative_to(ROOT)
    except ValueError:
        return 0  # outside the repo
    if not (ROOT / rel).is_file():
        return 0
    if rel.as_posix() in RULE_FILES:
        return after_rule_edit(rel.as_posix())
    return lint(rel) if rel.suffix == ".py" else 0


if __name__ == "__main__":
    sys.exit(main())

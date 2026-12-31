"""The project's hooks for Gemini in Antigravity (CLAUDE.md, "Two agents, one setup").

`.agents/hooks.json` starts this script, in the repo, with the event's name. It turns Antigravity's event into Claude
Code's, runs the hook Claude Code runs for it and turns the answer back, so a rule added to a hook holds for both agents:

- SessionStart: session_start.py's status, and the index of the memory both agents share.
- PreToolUse: guard.py's rules. A block is `deny`. An ask is `force_ask`, because a plain `ask` passes where the user
  allowed everything (the Turbo preset). `allow` only hands the call on to Antigravity's own permissions.
- PostToolUse: post_edit_lint.py. What it says is added to the tool's result, the one way to the agent there.
- Stop: stop_check.py, when the main agent has finished its turn.

Every answer is JSON on stdout with exit code 0. Antigravity takes anything else for a broken hook and runs the call, and
with Turbo nothing else would look at it. So whatever keeps the guard from judging is an ask: a crash, a call it can't
read, more than ANSWER_SECONDS, a start that fails (the command then prints .agents/guard-off.json).
Formats: antigravity.google/docs/hooks, seen live with 1.6.4 (.claude/rules/antigravity.md). tests/test_antigravity.py
covers it.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import threading
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

HOOKS = Path(__file__).resolve().parent
ROOT = HOOKS.parents[1]
ANSWER_SECONDS = 25  # Antigravity gives the guard 30 s (.agents/hooks.json), then runs the call
SHELL = "PowerShell" if os.name == "nt" else "Bash"  # what run_command runs: Windows PowerShell 5.1, sh elsewhere
# Tools that open no file and send nothing outside: other agents, questions, timers. Claude Code's aren't judged either.
INSIDE = frozenset({
    "invoke_subagent", "define_subagent", "manage_subagents", "send_message", "ask_question", "schedule",
})
# In any other call the name of an argument says what it holds.
PATH_ARGUMENT = re.compile(r"path|(?<!pro)file|folder|dir|uri", re.IGNORECASE)
COMMAND_ARGUMENT = re.compile(r"command|cmd", re.IGNORECASE)
CODE_ARGUMENT = re.compile(r"script|code|source", re.IGNORECASE)
WRITING_TOOL = re.compile(r"write|edit|replace|sed_|create|delete|move|rename", re.IGNORECASE)  # its paths are written
TYPES_INTO_A_COMMAND = frozenset({"manage_task", "send_command_input"})  # their `Input`
# An edit here can switch the guard off, so it asks. Claude Code has such protected paths of its own.
GUARD_FILES = re.compile(r"(?i)^(?:\.git/|\.agents/(?:hooks|guard-off)\.json$|\.claude/(?:hooks/|settings[^/]*\.json$))")
# Antigravity has a memory of its own, whose tools it doesn't offer yet (1.6.4). Written to, it would part the two agents.
OWN_MEMORY = frozenset({"memory_write", "memory_delete"})
MEMORY_PROJECT = "c--dev-wholagged"  # the shared memory's folder, as the rules name it
MEMORY_LINES, MEMORY_BYTES = 200, 25_000  # as much of MEMORY.md as Claude Code loads by itself


def load(name: str) -> types.ModuleType:
    """The hook `<name>.py` beside this file as a module, always compiled from its source: a `.pyc` planted in
    `__pycache__`, which git doesn't show, would run unseen."""
    path = HOOKS / f"{name}.py"
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(path.read_bytes(), path, "exec", dont_inherit=True), module.__dict__)  # noqa: S102 - our own hook
    return module


def run_hook(name: str, event: dict[str, object]) -> tuple[int, str, str]:
    """A hook's exit code, stdout and stderr for a Claude Code event, run in this process."""
    hook = load(name)
    out, err = io.StringIO(), io.StringIO()
    stdin, sys.stdin = sys.stdin, io.TextIOWrapper(io.BytesIO(json.dumps(event).encode()))
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = hook.main()
    finally:
        sys.stdin = stdin
    return code, out.getvalue().strip(), err.getvalue().strip()


def in_subagent(event: dict[str, Any]) -> bool:
    """A subagent's own conversation: Claude Code starts no SessionStart or Stop hook there either."""
    root = event.get("rootConversationId")
    return bool(root) and root != event.get("conversationId")


def local_path(path: str) -> str:
    """A path as the other hooks read it: Antigravity's file tools take a `file:` address too. One that names no file
    raises, so the call is asked about."""
    return str(Path.from_uri(path)) if path[:5].lower() == "file:" else path


# --------------------------------------------------------------------------- #
# SessionStart
# --------------------------------------------------------------------------- #
def memory_folder() -> Path | None:
    """The memory both agents use: the folder Claude Code keeps for this project (named by the repo's path), outside the
    repo because the repo is public. A worktree or a clone has another path, so the owner's own folder comes next."""
    names = (re.sub(r"[^A-Za-z0-9]", "-", str(ROOT)), MEMORY_PROJECT)
    folders = [Path.home() / ".claude" / "projects" / name / "memory" for name in names]
    return next((folder.resolve() for folder in folders if (folder / "MEMORY.md").is_file()), None)


def shared_memory() -> str:
    """The memory's index with how to use it; "" where there is none (a contributor's PC)."""
    folder = memory_folder()
    if folder is None:
        return ""
    index = (folder / "MEMORY.md").read_bytes()[:MEMORY_BYTES].decode("utf-8", errors="ignore")
    return (
        f"The memory you share with Claude Code is {folder.as_posix()}. Its index, MEMORY.md, is below: open the notes "
        "that fit the task. They say what was true when they were written, so check a file or a flag they name. A new "
        "fact that outlives this session and isn't in the repo goes there too: one file per fact (header `name`, "
        "`description`, `metadata: type`) and its line in MEMORY.md. Never copy a note into the repo, which is public."
        "\n\n" + "\n".join(index.splitlines()[:MEMORY_LINES])
    )


def session_start(event: dict[str, Any]) -> dict[str, object]:
    if in_subagent(event):
        return {}
    parts: list[str] = []
    for part in (lambda: run_hook("session_start", {})[1], shared_memory):
        try:
            parts.append(part())
        except Exception as exc:  # noqa: BLE001 - neither the status nor the memory may cost the agent the other
            print(f"antigravity.py: {type(exc).__name__}: {exc}", file=sys.stderr)
    text = "\n\n".join(part for part in parts if part)
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]} if text else {}


# --------------------------------------------------------------------------- #
# PreToolUse
# --------------------------------------------------------------------------- #
def named_texts(value: object, name: str = "") -> Iterator[tuple[str, str]]:
    """Every text in a tool's arguments, however deep, with the name of the argument that holds it."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from named_texts(item, key)
    elif isinstance(value, list):
        for item in value:
            yield from named_texts(item, name)
    elif isinstance(value, str) and value:
        yield name, value


def as_claude_code(name: str, args: dict[str, object]) -> list[tuple[str, dict[str, object]]]:
    """A tool call as guard.py judges it: Claude Code's tools and their input. A tool without a rule there, or one whose
    arguments a new version renamed, is judged by the names of its arguments: all of them as sent outside (secrets,
    private details), a path as a file it reads, a command as one the shell runs, code as a script fed to `python -`."""
    if name in INSIDE:
        return []
    command, path = args.get("CommandLine"), args.get("Path")
    if name == "run_command" and isinstance(command, str):
        return [(SHELL, {"command": command})]
    if name == "read_file" and isinstance(path, str):
        return [("Read", {"file_path": local_path(path)})]
    named = list(named_texts(args))
    if name in ("write_file", "edit_file") and isinstance(path, str):  # `Target`: the old text, in each of `Edits` too
        written = "\n".join(text for key, text in named if key not in ("Path", "Target"))
        return [("Write", {"file_path": local_path(path), "content": written})]
    calls: list[tuple[str, dict[str, object]]] = [
        ("WebSearch" if name == "search_web" else f"mcp__antigravity__{name}", args),
    ]
    writes = WRITING_TOOL.search(f"{name} {args.get('ToolName')}")  # `ToolName`: call_mcp_tool's
    for key, text in named:
        if PATH_ARGUMENT.search(key) or text[:6].lower() == "file:/":
            file = local_path(text)
            calls.append(("Grep", {"path": file}) if "grep" in name else ("Read", {"file_path": file}))
            if writes:
                calls.append(("Write", {"file_path": file}))
        if COMMAND_ARGUMENT.search(key) or (key == "Input" and name in TYPES_INTO_A_COMMAND):
            calls.append((SHELL, {"command": text}))
        if CODE_ARGUMENT.search(key):
            calls.append(("Bash", {"command": f"uv run python - <<'END_OF_CODE'\n{text}\nEND_OF_CODE"}))
    if name in ("run_command", "read_file", "write_file", "edit_file") and len(calls) == 1:
        raise LookupError(f"{name} without a command or a file the guard can read")
    return calls


def ask(reason: str) -> dict[str, object]:
    return {"decision": "force_ask", "reason": reason}


def before_tool(event: dict[str, Any]) -> dict[str, object]:
    call = event["toolCall"]
    name, args = str(call["name"]), call.get("args") or {}
    if name in OWN_MEMORY and (folder := memory_folder()):
        return {"decision": "deny", "reason": (
            "The memory is one for both agents, and Claude Code can't see yours. Write the note as a file in "
            f"{folder.as_posix()} and add its line to MEMORY.md there (AGENTS.md, \"Two agents, one setup\").")}
    guard = load("guard")
    guard.enter_session_cwd(event)
    if name == "run_command":  # `Cwd` isn't in the docs of 1.6.4; if it comes, the command runs there
        guard.enter_session_cwd({"cwd": args.get("Cwd")})
    asks: list[str] = []  # every part is judged first: an approved ask must not let a blocked part through
    for tool, tool_input in as_claude_code(name, args):
        try:
            guard.decide({"tool_name": tool, "tool_input": tool_input})
        except guard.Ask as exc:
            asks.append(f"guard.py: {exc}")
        except guard.Blocked as exc:
            if not (exc.private and guard.EXTERNAL_TOOLS.match(tool)):  # else only the user may send their details
                return {"decision": "deny", "reason": f"Blocked by .claude/hooks/guard.py: {exc}"}
            asks.append(f"guard.py: {exc}")
        if tool == "Write" and GUARD_FILES.match(edited := guard.repo_path(str(tool_input["file_path"])) or ""):
            asks.append(f"An edit of {guard.shown(edited)} can switch off the guard that watches your calls: the owner "
                        "confirms it.")
    return ask(asks[0]) if asks else {"decision": "allow"}


# --------------------------------------------------------------------------- #
# PostToolUse and Stop
# --------------------------------------------------------------------------- #
def after_tool(event: dict[str, Any]) -> dict[str, object]:
    path = (event["toolCall"].get("args") or {}).get("Path")
    if event.get("error") or not isinstance(path, str):
        return {}
    file = Path(str(event.get("cwd") or ROOT)) / local_path(path)
    code, out, err = run_hook("post_edit_lint", {"tool_name": "Edit", "tool_input": {"file_path": str(file)}})
    note = err if code == 2 else json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""
    result = event.get("result") or "The file is written."
    return {"overwriteResult": f"{result}\n\n{note}"} if note else {}


def stop(event: dict[str, Any]) -> dict[str, object]:
    """Only a turn the agent ended itself, with nothing left running, can be sent back to work."""
    if in_subagent(event) or event.get("terminationReason") != "NO_TOOL_CALL" or event.get("fullyIdle") is False:
        return {}
    code, _, err = run_hook("stop_check", {"stop_hook_active": event.get("continuationActive") is True})
    return {"decision": "continue", "reason": err} if code == 2 else {}


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
EVENTS: dict[str, Callable[[dict[str, Any]], dict[str, object]]] = {
    "SessionStart": session_start, "PreToolUse": before_tool, "PostToolUse": after_tool, "Stop": stop,
}


def say(answer: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(answer))
    sys.stdout.flush()


def main() -> int:
    # Windows looks for a program in the current folder before PATH: no planted git.exe or uv.exe runs.
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    speaker = threading.Lock()  # whoever takes it gives the one answer

    def too_late() -> None:
        if speaker.acquire(blocking=False):
            say(ask(f"The guard needed more than {ANSWER_SECONDS} s to judge this call. Check it yourself."))
            os._exit(0)  # the main thread may still wait for git or scan a huge text

    timer = threading.Timer(ANSWER_SECONDS, too_late)
    timer.daemon = True
    if name == "PreToolUse":
        timer.start()
    answer: dict[str, object] = {}
    try:
        answer = EVENTS[name](json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception as exc:  # noqa: BLE001 - see the module docstring: a crash asks before a tool, else says nothing
        print(f"antigravity.py: {type(exc).__name__}: {exc}", file=sys.stderr)
        if name == "PreToolUse":
            answer = ask(f"The guard could not judge this call ({type(exc).__name__}: {str(exc)[:200]!r}). Check it "
                         "yourself. If every call asks, Antigravity changed its format (.claude/rules/antigravity.md).")
    if speaker.acquire(blocking=False):
        timer.cancel()
        say(answer)
    else:
        timer.join()
    return 0


if __name__ == "__main__":
    sys.exit(main())

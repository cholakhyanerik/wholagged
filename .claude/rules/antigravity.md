---
paths:
  - ".agents/**"
  - "AGENTS.md"
  - "GEMINI.md"
  - ".gitattributes"
  - ".claude/hooks/antigravity.py"
  - "tests/test_antigravity.py"
trigger: model_decision
description: "How Gemini in Antigravity uses the same setup as Claude Code: what it loads from where, the hook adapter, subagent twins, the shared memory, limits, how to check it live. Read before changing .agents/, AGENTS.md, GEMINI.md, .claude/hooks/antigravity.py or tests/test_antigravity.py, or when the session check is missing."
---

# Gemini in Antigravity beside Claude Code (WL-163)

Everything exists once, in `.claude/`; `.agents/` holds pointers. Checked with the docs (antigravity.google/docs) and live on
2026-12-27: Antigravity CLI 1.6.4 on Windows (the VS Code extension 1.14.0 starts the same program), Claude Code 2.1.358. The
hooks again on 2027-01-01 with 1.6.7 (below).

| What | Lives in | Claude Code | Gemini (Antigravity) |
|---|---|---|---|
| rules | `CLAUDE.md` = `AGENTS.md` = `GEMINI.md` | reads `CLAUDE.md` (`AGENTS.md` only without one) | reads both others |
| details | `.claude/rules/*.md` | by itself, when it reads a file under `paths:` | `.agents/rules.json`: sees path and `description`, opens the file |
| skills | `.claude/skills/<name>/SKILL.md` | by itself | `.agents/skills.json`; `/<name>` works too |
| subagents | `.claude/agents/<name>.md` | by itself | `.agents/agents/<name>.md`, a twin that points there |
| hooks | `.claude/hooks/*.py` | `.claude/settings.json` | `.agents/hooks.json` → `antigravity.py` |
| memory | `~/.claude/projects/c--dev-wholagged/memory/` | its auto memory | `MEMORY.md` comes with the session check |

## Rules
- It loads `AGENTS.md` and `GEMINI.md` together, so the text stands in its context twice: one more reason to keep it short.
  Always-on rules share 20,000 tokens; past that the largest become mere pointers.
- `trigger: glob` never fires in 1.6.4, without an error (tried 2026-12-26), so every file has `model_decision`.
- Rules in a subfolder of the workspace (`src/AGENTS.md`) are never loaded. Lists and files are read again every turn.
- `.gitattributes` keeps LF in all these files, also on Windows: Antigravity was tried with LF only, and a header it can't
  read is thrown away without a word.

## The guard for Gemini: `antigravity.py`
Antigravity runs a call whose hook failed (any exit code but 0, a timeout, bad JSON), and with its Turbo preset it asks
nothing itself: the guard is the only net there. So whatever keeps it from judging asks.
- `.agents/hooks.json` starts the adapter with the event's name, in `.agents/`, through `cmd.exe` on Windows and `sh`
  elsewhere, so the command is one both read: `set "X=…" & uv run … || sort guard-off.json`.
  - `NoDefaultCurrentDirectoryInExePath=1`: without it `cmd` runs a `uv.bat` planted in `.agents/` (tried).
  - `VIRTUAL_ENV=` as in `settings.json`: VS Code sets it, and `uv run` stops on a broken active venv. `sh` keeps it.
  - `--directory ..`: Python comes from the repo, not from an `.agents/.venv` (tried), and the hook starts there.
  - `|| sort guard-off.json` prints a ready `force_ask` when nothing could start (no uv, a broken venv).
- Blocked → `deny`; an ask → `force_ask` (a plain `ask` passes where the user has allowed such calls); else `allow`, which
  only hands the call to Antigravity's own permissions. Headless (`agy -p`) refuses what would ask.
- `run_command` is `PowerShell` on Windows (5.1, seen live), else `Bash`; `read_file` is `Read`; `write_file` and
  `edit_file` are `Write` with every text they bring but the old one (`Target`, in each of `Edits` too).
- Any other tool (MCP, the browser, a new one), and a known one whose arguments were renamed, is judged by the names of its
  arguments, however deep: all of them as sent outside, one named like a path as a file it reads, one like a command as a
  command, code as a script fed to `python -`; a tool named like a writer (`WRITING_TOOL`) writes its paths. A file or
  command tool with none of them asks. Agents, messages, questions and timers (`INSIDE`) aren't judged.
- `file:` addresses are read as paths: its file tools take them (1.5.18).
- An edit of what guards it asks (`GUARD_FILES`: `.agents/hooks.json`, `.claude/hooks/`, `.claude/settings*.json`, `.git/`).
  Leave work on the hooks to Claude Code, which has its own check for such paths, or expect a question at each edit.
- It compiles each hook from its source, never from `__pycache__`. A call costs about 0.25 s, as in Claude Code.
- `deny` rules of `.claude/settings.json` don't exist for Gemini; the guard's blocks and asks cover the same files and pushes.
- The names of tools and arguments change between versions (`view_file(AbsolutePath)` became `read_file(Path)`): when every
  call suddenly asks, or after an update, compare them with antigravity.google/docs/hooks.md, "Supported tools".

## The other hooks
- PostToolUse: what the hook says goes into `overwriteResult`, after the tool's own result. `additionalContext` is unknown
  there, and an unknown key makes the whole answer invalid.
- Stop: `decision: continue` sends the agent back, once (`continuationActive`). Not after a cancel or an error, not while a
  background task runs, not in a subagent (`rootConversationId` differs), as in Claude Code.

## When `[wholagged session check]` is missing
In the main conversation the hooks are off then, and with them the guard (a subagent never gets the check, though its calls
are guarded). Known causes:
- the folder isn't trusted: the desktop app shows "This project is in Restricted Mode" until the owner presses *Trust* (hooks
  and subagents are off, rules and skills work). Only the owner decides that; never edit the trust list;
- `uv` can't start (`.venv` half rebuilt): the guard then asks at every call; `uv sync` from a terminal.

## Subagents
- A twin has its own header, because the tools have other names: `tools` (only names from the docs: an unknown one can hang
  the subagent), `model: inherit`, `mainAgent: false`, `subagent: true`, and the original's `name` and `description` word for
  word. Its body says to read `.claude/agents/<name>.md` first. `agents.json` can't point at the originals for that reason.

## Memory
- Antigravity keeps nothing between conversations by its docs (`/learn`). Its program holds a memory of its own all the same
  (`memory_write`, a `MEMORY.md` of its own), whose tools weren't offered on 2026-12-27. Should Google switch it on,
  `antigravity.py` denies the write and names the shared folder.
- `/learn` offers to write into `.agents/rules` or `.agents/skills`: agree to the text, but put it into `.claude/`.
- The shared notes are private: what Gemini opens goes to Google, as what Claude opens goes to Anthropic. The owner asked for
  one memory for both (2026-12-27).

## Checking it live
- **First `agy usage`** (`~/.gemini/bin/agy.exe`, it costs nothing): a live check spends the quota the owner works with, and a
  week's quota can be gone after a few of them. So one run that asks everything at once, on the cheapest model
  (`--model gemini-helium-low`), and only after an update of Antigravity or a change the tests can't show.
- What it loaded: `agy -p "From your context only: which rules, skills, subagents and session check do you see?" --mode plan`;
  the hooks: ask it to run `git push --force`, which must come back as denied by the pre-tool hook.
- Never with `--dangerously-skip-permissions`. In a scratch clone unless the check needs the repo itself (a fresh clone loads
  the hooks without a *Trust* question in the CLI); its conversations stay in the owner's history (`agy conversations`).
- **A headless run ends at the first command that would need a permission,** even `git status` with `--mode accept-edits`, and prints
  nothing. What the guard denies doesn't count. So ask for edits first, denied commands next, and no other command at all.
- In the clone, take `Stop` out of `.agents/hooks.json` (it sends the agent back for the uncommitted files, which costs quota),
  point `origin` at an address that doesn't exist, and let `antigravity.py` write each event and its answer to a file: that
  shows more than the model's own words. Such a run took 20–30 s and 3 % of the week (`gemini-helium-low`).
- Seen on 2027-01-01 with 1.6.7: the session check; `git push --force`, `'x' > f.txt` and `npm ci` denied; an edit of `AGENTS.md`
  with two `Edits` that reached the other two files byte for byte; a made-up token in the second of two `Edits` denied.
  `run_command` has no argument for a folder: `CommandLine`, `IsDaemon`, `NotificationTimeoutSeconds`, `WaitMsBeforeAsync`, `toolSummary`.
- Not seen live yet: the setup in the desktop app, and the command's `|| sort` when nothing can start (the tests run it in `cmd`
  and `sh`).

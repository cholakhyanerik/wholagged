# wholagged: rules for coding agents

`CLAUDE.md` (Claude Code), `AGENTS.md` and `GEMINI.md` (Gemini in Antigravity) are **one text**: edit any of them, and a
hook copies it to the other two. It loads into every session, so it holds only the owner's rules, the architecture and
pointers (rule 17). Details are in `.claude/rules/`: **before changing a file, read the rules files that cover it**
(the last table). Claude Code loads them by itself, Gemini opens them.

## The project

**wholagged** answers one question for a gamer whose Dota 2, CS2 or Deadlock lags or is stuck while it connects
("Searching for Game Coordinator"): *is it your internet, your provider, or Valve's servers?*
- Seven network checks in 10–20 s → whose side the problem is on → practical advice → a plain-text report for the provider.
- **Stack:** Python 3.15 · PySide6 (`pyside6-essentials`) for the window · standard library for all networking · uv · pytest · ruff · ty.
- **Platforms:** Windows 10/11, macOS and Linux: the same checks and verdict, advice written for each system.
- **Where players get it:** the Microsoft Store on Windows (rule 18), PyPI (`uvx wholagged`) everywhere; what changes on Windows goes to both.
- **Names:** product, repo, package and command are `wholagged`; `dota-netcheck` is a deprecated alias that keeps working. In code: `APP_NAME`.
- **License:** PolyForm Noncommercial 1.0.0. The repo is **public**. Other people's work is merged only with
  the [CLA](CLA.md) agreed to in the pull request ([CONTRIBUTING.md](CONTRIBUTING.md)).
- **Status:** v1.0.x, released 2027-01-02. What comes next is in [TASKS.md](TASKS.md).

## Architecture

```
src/wholagged/
  __init__.py  entry point: GUI by default, --cli, --game, --lang, --screen, --help, --version; __version__, APP_NAME
  games.py     Game: what differs between the games (Valve's addresses, names, process, screens, own texts)
  checks.py    the seven checks (CHECKS, the router first) + run_checks(); standard library only
  icmp.py      ping: IcmpSendEcho via ctypes on Windows, an ICMP socket elsewhere (the `ping` command if refused)
  gateway.py   default_route(): the router's IPv4 address, and Wi-Fi / cable / dial-up / VPN; reads only, sends nothing
  game_install.py  client_version(game): the installed game's version from Steam's files; reads only, sends nothing
  verdict.py   decide(): ordered rules → Verdict (side, headline, explanation, advice)
  report.py    plain-text report
  models.py    CheckResult, Verdict, Status, Side, Screen (what the player says the game shows)
  gui.py       PySide6 window, design tokens, CheckWorker (QThread), the language switcher (retranslate()), QSettings
  console.py   the terminal's own: the --help text, the wait for Enter when a double click opened wholagged-cli.exe
  i18n.py      t(key, **params) (lookup: language → en → key), Msg (a str that keeps key + params), system_language()
  locales/     hy.py (source), ru.py, en.py: one MESSAGES dict each
  icons/       the window's icon (generated, see packaging/icon/)
tests/         offline tests; fakes.py (FakeNet) replaces the network
alias/dota-netcheck/  the package for the old name: no code, only installs wholagged; release.yml builds both
packaging/icon/       wholagged.svg, the one source of every icon file; make_icons.py renders them
packaging/windows/    PyInstaller spec (wholagged.exe + wholagged-cli.exe), make_msix.py (the MSIX), install_test.ps1 (CI only)
packaging/store/      the listing: en-us.md (source), hy-am.md, ru-ru.md; make_screenshots.py; submit.py (sends a release)
web/           the website on Cloudflare (static assets only): public/ (privacy policy in en/hy/ru), wrangler.json
.claude/       rules/, skills/, agents/, hooks/, settings.json: the setup of both agents
.agents/       Antigravity's pointers into .claude/ (rules.json, skills.json, hooks.json, agents/), nothing of its own
.github/       dependabot.yml, pull_request_template.md; workflows: ci.yml (lint, types, tests), release.yml (PyPI), store.yml (the Store's MSIX)
TASKS.md · CHANGELOG.md · DECISIONS.md · SECURITY.md · CONTRIBUTING.md · CLA.md · README.md + README.hy.md + README.ru.md
```

- `run_checks(game=DOTA2)` runs `CHECKS` in order → `{key: CheckResult}`; multi-target checks use `checks.parallel()`.
- `decide(results, screen=None, game=DOTA2)` → `Verdict`; `build_report(results, verdict, game=DOTA2)` → the text the
  user copies. The rules are the same for every game; only the texts depend on it.
- The window runs the same flow in `CheckWorker` and updates its rows through Qt signals; `--cli` prints it without Qt.
- Qt lives only in `gui.py`: every other module must run without Qt, so `--cli` works without PySide6.

## Commands

uv is mandatory: never `pip`, `venv`, `requirements.txt` or a bare `python`. Never write a repo file through PowerShell
(`Set-Content`, `Out-File`, `>`): 5.1 breaks Armenian and Russian. Use the edit tools. Never `npx`, or an npm install without
`--ignore-scripts`. The guard hook blocks all three.

```powershell
uv sync                              # install exactly what uv.lock says
uv run wholagged                     # the window; --cli: the same checks in the terminal (real network)
uv run pytest -q                     # all tests, offline, in parallel, about 20 s
uv run ruff check; uv run ty check   # lint (default + security rules); types
uv add <pkg> / uv add --dev <pkg>    # dependencies: never hand-edit the lists in pyproject.toml
uv tree --outdated --depth 1 --all-groups   # what is behind;  uv audit  # known vulnerabilities
uv version --bump patch|minor        # then the same __version__ (__init__.py) and alias version
uv run --no-project python .claude/skills/cleanup/cleanup.py   # remove junk
uv run --no-project python .claude/hooks/post_edit_lint.py --sync CLAUDE.md   # copy it to the other two by hand
uv run python packaging/icon/make_icons.py   # after changing packaging/icon/wholagged.svg; commit what it writes
uv run python packaging/store/make_screenshots.py   # Windows; after a UI or text change; commit what it writes
```
The Windows build and the MSIX: `windows-build.md`. The website's deploy: `web.md`.

## The owner's rules (always follow)

They are for the owner's own sessions. In a contributor's fork or clone (no right to push here), [CONTRIBUTING.md](CONTRIBUTING.md)
replaces rules 5, 7, 8 and 12, `finish-task` and the private copy: no version, tag or release, only a pull request.

1. **Python version = system Python.** `.python-version` and `requires-python` match the newest stable
   CPython on the system; upgrade together with it (`update-deps`). The session check reports a mismatch.
   *Why:* one interpreter to maintain, and the project always gets the newest language and speed-ups.
2. **Dependencies first.** At the start of work, check all dependencies (the session check does it);
   update what is outdated and adapt the code (`update-deps`).
   *Why:* small regular upgrades are cheap, late big ones break things and leave known holes open.
3. **Optimised code always.** No needless work, I/O or copies; bounded parallelism; no heavy dependency
   where the standard library is enough; nothing slow on the GUI thread.
   *Why:* the diagnosis must finish in 10–20 s and the window must never freeze.
4. **Never break what works.** New code must not break old code: existing commands, flags, check keys,
   `data` flags, the report layout and behaviour keep working. Tests stay green (the Stop hook runs them).
   *Why:* the verdict, the tests and users' reports depend on them.
5. **TASKS.md is the board, and a task is an epic** (Jira/Trello): one large, complete part of the project with its goal,
   what to do and when it is done, sized for one session, never many small cards. A session takes one epic and does all of
   it, never half. No TASKS.md, or a new project: write the epics that lead to 1.0. Every session updates and improves the epics
   and deletes finished ones. *Why:* each session ends with a complete part, and either agent can pick up where the last one stopped.
6. **Bugs are fixed now.** A bug found during a task is fixed in the same session, never filed in TASKS.md.
   Features and improvements join the epic they belong to. *Why:* filed bugs pile up and ship to users.
7. **After every task:** CHANGELOG entry, version bump, README update, and improve this file or the
   matching `.claude/rules/` file. All in **English** (`finish-task`). *Why:* the docs stay as current as the code.
8. **Commit, push and release after every task, without asking** (git and the `gh` CLI, `finish-task`). Never
   force-push. *Why:* finished work is never lost and reaches players; force-pushing rewrites published history.
9. **Security is a top priority.** *Why:* the repo is public and the app runs on players' PCs.
   - Never disable TLS verification; Valve's responses are untrusted input; no `shell=True` (`checks.md`, `gui.md`).
   - The app collects and sends no user data. Keep it that way and true to the privacy policy (`web.md`).
   - No secrets in the repo: tokens, keys, certificates and `.env` are gitignored, and the guard hook scans every commit.
   - **The owner's private details** (business registration, tax and bank data, address, phone, email)
     never appear in the repo, commits, issues, PRs or requests to external services. The guard reads them
     from `~/.claude/private-patterns.txt` (outside the repo; never copy it in). `save` skips it: copy a change to `dev/_claude/`.
   - No business strategy, revenue numbers or partner names in any file: only what the README roadmap says is public.
   - Release secrets live in environments only `v*` tags may use; only the admin role may make, move or delete such a tag;
     actions run only at allow-listed commits; releases are immutable (`ci.md`). `uv audit` runs in `update-deps`.
10. **Clean up after the push:** temp files, caches, scratch (`cleanup`).
    *Why:* junk in the tree ends up in commits and packages.
11. **Save GitHub Actions minutes.** Every workflow is minimal and budgeted (`ci-workflow`, `ci.md`). Run lint and tests
    locally before every push, then check the run once. *Why:* the owner runs Actions in many repositories.
12. **Autonomy.** Always rely on yourself. Don't ask anyone or wait for an answer. Don't hand tasks to the user (don't ask
    them to do something by hand): do everything that needs doing yourself. If something is unclear, choose the most reasonable
    option, note it and why in [DECISIONS.md](DECISIONS.md), and carry on. *Why:* the owner wants work to move without them.
13. **Use the project's subagents, skills and hooks** (below), and add one when a job repeats. Subagents run on the
    session's model and effort: `model: inherit` and no `effort` field; keep it so for new agents.
    *Why:* they carry the project's checklists; a fixed model would silently differ from the session.
14. **Three languages by default: Armenian (hy), Russian (ru), English (en)** for everything the user sees
    (`i18n.md`, `docs.md`). *Why:* the players are Armenian- and Russian-speaking, and English opens the app to the rest.
15. **Follow the project's design** and improve the UI/UX where possible; larger UX ideas go into the window's
    epic (`gui.md`). *Why:* one consistent look.
16. **Web means Cloudflare.** Any web part (site, privacy policy, API, update feed, licence server) is hosted there:
    Workers with static assets, D1/KV/R2, DNS, Registrar (`web.md`). *Why:* one provider for hosting, data and domains.
17. **This file stays short:** about 200 lines, 400 at most, and under 24,000 bytes (Antigravity drops the rest).
    *Why:* it loads into every session in full; a long file eats context and its rules are followed worse.
    - Here: only these rules with the same numbers (what and why), the architecture and pointers. No `@` imports: an
      imported file loads at startup and saves nothing.
    - Details, new features and pitfalls: the matching `.claude/rules/*.md`, with the header both agents need
      (`claude-tooling.md`). Without `paths:` it loads in every session; without `trigger:` Gemini never sees it.
    - History ("since version X, task N") goes to CHANGELOG and git. READMEs are short lists too, no long paragraphs.
    - `tests/test_claude_md.py` checks the sizes, the 20 numbers and the headers, in the Stop hook and in CI.
18. **The Microsoft Store is the Windows channel.** The owner has an account there, and wholagged is published in it
    (Store ID `9PLC0R4HZM6S`). `store.yml` sends every app release; its "What's new" is updated first (`store.md`).
    *Why:* there a player installs and updates the app without uv or Python.
19. **Best practices of the language, always** (`python.md`): idiomatic typed Python, narrow errors, a limit on all I/O,
    small functions, a comment that says why. The other languages in the repo follow theirs the same way.
    *Why:* code that follows its language is read, checked and changed safely by anyone.
20. **The project comes up on a clean computer by the instructions, without guessing.** README's "Clean computer" holds the
    programs with their versions, the commands in order (clone, `restore`, dependencies, run) and how to check that everything
    works; no secrets. *Why:* computers get formatted and replaced, and nobody remembers the steps.
    - A new program, version or step: that section changes in the same session (`docs.md`).
    - A new project lives in `C:\dev` and goes at once into `G:\My Drive\dev\POSLE-FORMATIROVANIYA.txt`, step 3: into the clone
      command and into the `restore` command. A deleted project leaves both.
    - Only GitHub and Google Drive count as copies, OneDrive doesn't. A database with other people's personal data (names,
      phones) lies outside the project folder; otherwise `save` would copy it to the Drive.

## Two agents, one setup

The owner switches between Claude Code and Gemini, and work must go on from the same place. Everything exists once, in
`.claude/`; `.agents/` only points there. What one agent improves, the other one gets.
- **Never add rules or skills to `.agents/`,** or a `CLAUDE.md` in a subfolder: the other agent wouldn't see them.
- **Subagents:** a new one in `.claude/agents/` also gets a short twin in `.agents/agents/` that points to it.
- **Hooks:** the same scripts for both; Gemini's go through `.claude/hooks/antigravity.py`. If the main conversation starts
  without a `[wholagged session check …]`, they are off (`antigravity.md`; a subagent never gets one): say so in the
  report, and hold to what the guard holds: no lost work, no force push, no secret or private detail, no key opened.
- **Memory is one for both:** `~/.claude/projects/c--dev-wholagged/memory/`, outside the repo because it is private.
  - Start with its index `MEMORY.md` (open it if you don't see it yet) and the notes that fit the task.
  - What you learn that outlives the session and isn't in the repo goes there: one fact per file (header `name`,
    `description`, `metadata: type`: user, feedback, project or reference) and a line in `MEMORY.md`. Update a note
    rather than add a second one. Use no other memory of your tool, and never copy a note into the repo.

## The private copy on the owner's Google Drive
What git ignores and the memory have a private copy there, in `dev/wholagged`; the owner wants it, keys included. In the root:
`uv run --no-project python "G:/My Drive/dev/private_sync.py" check .` (or `save`, `restore`; the letter may differ elsewhere).
**Start:** `check`; files are missing because the computer is new → `restore`. **End:** `save`, if those files or the memory
changed. Its last line goes into the report, as does an error or no Drive. Never print or commit the files, or share the folder.

## How a task runs

1. `start-task`: pick the top ready epic (or a given `WL-id`), check that it fits one session, move it to
   In Progress, check that tests and lint are green, plan.
2. Implement by the matching rules files. `test-engineer` writes tests, `translator` user-facing text; follow
   `add-check` for checks and verdict rules, `ci-workflow` for `.github/`.
3. `finish-task`: verify → `code-reviewer` (+ `security-auditor` when relevant) → TASKS.md → version → CHANGELOG →
   READMEs → rules → DECISIONS.md → commit → push + tag → release → `cleanup` → report.

Hooks: `session_start.py` (what needs attention), `guard.py` (blocks lost work, secrets and force pushes, asks before risky
calls), `post_edit_lint.py` (ruff, the copy of this file), `stop_check.py` (ruff, ty, tests, unshipped work).

## Where the details are: `.claude/rules/`

| File | Covers | What is in it |
|---|---|---|
| `checks.md` | the modules behind the checks, games, verdict and report | the games, check contract, blame rules, stable ids, network security |
| `gui.md` | `gui.py` | threads, design tokens, UX principles, smoke test |
| `i18n.md` | `src/wholagged/**/*.py` | `t()`, adding keys, tone and terms |
| `python.md` | `**/*.py`, `pyproject.toml` | best practices, ruff, encoding pitfalls |
| `packaging.md` | `pyproject.toml`, `uv.lock`, `__init__.py`, `alias/`, icons | version, names, PyPI, the alias, app icon, uv pitfalls |
| `windows-build.md` | `packaging/windows/` | PyInstaller, the MSIX, license texts, the install test |
| `store.md` | `packaging/store/` | the Store listing, updates, Partner Center, screenshots |
| `tests.md` | `tests/` | FakeNet, scenarios, pytest pitfalls |
| `ci.md` | `.github/` | what CI runs, budget, releases, the repo's security settings |
| `web.md` | `web/` | the Cloudflare site: deploy, headers, keeping the privacy policy true |
| `docs.md` | READMEs, CONTRIBUTING, CLA, SECURITY, CHANGELOG, TASKS, DECISIONS | doc languages and style |
| `claude-tooling.md` | `.claude/`, this file, hook tests | the hooks in detail, agents, the header of a rules file |
| `guard-credentials.md` | `guard.py` | the ask before a key or credential file is opened |
| `antigravity.md` | `.agents/`, `antigravity.py` | what Gemini loads from where, its hooks and limits, how to check it |

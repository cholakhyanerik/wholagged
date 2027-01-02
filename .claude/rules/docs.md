---
paths:
  - "README*.md"
  - "SECURITY.md"
  - "CONTRIBUTING.md"
  - "CLA.md"
  - ".github/pull_request_template.md"
  - "alias/*/README.md"
  - "CHANGELOG.md"
  - "TASKS.md"
  - "DECISIONS.md"
trigger: model_decision
description: "Languages, style and layout of the docs. Read before changing a README, SECURITY.md, CONTRIBUTING.md, CLA.md, CHANGELOG.md, TASKS.md or DECISIONS.md, and before merging a pull request."
---

# Docs

## Languages
- `README.md` (English) is the source. `README.hy.md` and `README.ru.md` mirror it in every
  change (the `translator` subagent).
- Line 1 of each is the language bar `English · Հայերեն · Русский`: its own language in bold, the others as
  links. `README.md` links to GitHub's full URLs, here and to any file of the project (it is also the PyPI page, where
  relative links lead nowhere); the translations link relatively.
- An in-page link uses the translated heading's GitHub anchor (lower case, punctuation dropped, spaces as
  `-`): renaming a heading breaks the links to it. Keep headings plain text (no inline Markdown, links or
  emoji), as the check models only those. `tests/test_docs.py` checks the bar and the anchors.
- `alias/dota-netcheck/README.md` (its PyPI page) holds en, hy and ru in one file: change all three
  together (the `translator` subagent). PyPI renders no heading anchors, so no in-page language links.
- `SECURITY.md`, `CONTRIBUTING.md`, `CLA.md`, `CLAUDE.md` (= `AGENTS.md` = `GEMINI.md`), `CHANGELOG.md`, `TASKS.md`, `DECISIONS.md` and everything in
  `.claude/` and `.agents/` are English only.
- The translations keep README.md's structure and code: the same headings, list items, table rows and commands in the same order
  (`tests/test_docs.py`). Only words and the comments in code differ.

## Style
- READMEs use short lists and tables. No long paragraphs: at most a sentence or two of intro per section.
- History ("since v0.x", "in WL-n") goes to CHANGELOG and git, not into READMEs or CLAUDE.md.
  A version a user needs in order to act (for example in troubleshooting) is not history.
- Keep the README checks table in sync with `CHECKS`, and the verdict list with `verdict.py`.
- Getting started puts the Microsoft Store first (Windows players need no uv:
  `https://apps.microsoft.com/detail/9PLC0R4HZM6S`, and its `winget … -s msstore` line), then PyPI (`uvx`,
  `uv tool install`, every platform), and the clone under "From source". The Store badge sits second in the
  badge row.
- **"Clean computer" (rule 20)** takes a computer with nothing installed to the running app, without guesses: the programs with
  their versions, then the code, the author's `restore`, `uv sync`, the app, the checks. It changes in the session that changes one
  of them. What only one part needs (the website, the Store's package) is a row with a link to its rules file, which has the steps.
  - Everybody can read it: no secrets, and what needs the owner's accounts is marked "only for the author".
  - `tests/test_docs.py` keeps the order and compares Python, uv and Node with `.python-version`, the `uv_build` range and
    Wrangler's `engines`. No test compares the others: Git 2.31 and gh 2.28 are the first with an option we use
    (`rev-parse --path-format` in the author's script, `run list --event` in `ci.md`), the Windows SDK is the one of the
    manifest's `MaxVersionTested`.
  - Each winget line names its source (`-s winget`): without it a new Windows asks about the Store's terms, and takes the
    next pasted lines for the answer.
  - Try a changed step where nothing is installed: a fresh clone, only Git and uv on PATH, empty `APPDATA` and `LOCALAPPDATA`
    folders, `UV_PYTHON_PREFERENCE=only-managed`. `USERPROFILE` stays as short as a real one (`C:\Users\x`, it needn't exist): the
    guard takes no deeper folder for a home, so three of its tests fail in one.
- Every line of a code block must be in `ALLOWED` (fetches something) or `HARMLESS` in
  `tests/test_docs.py`, word for word; so must any inline command that installs or downloads. Add one
  only after checking what it fetches. The old name only through uvx (`uvx dota-netcheck`),
  never as `uv tool install dota-netcheck`: two uv tools can't share its command.
- Tag command blocks `powershell`; tag blocks that aren't commands (the project structure) `text`.
- Show commands only as fenced or inline code: prose and indented blocks aren't read. Never put a
  command not to type in code: say it in words.

## Files
- CHANGELOG: Keep a Changelog, entries written for users, each ending with the task id; update the
  compare links (`finish-task`).
- SECURITY.md: how to report a vulnerability privately, and what is in scope. The form's address in it and in the three
  READMEs is `REPORT_FORM` in `tests/test_docs.py`; its commands go through the READMEs' reviewed list. A new part
  players use (a server, an update feed) joins its scope in the same task.
- CONTRIBUTING.md: what helps, the rules for the code and the pull request, for people who never saw this repo; the setup is a link to
  "Clean computer", the details a link to `.claude/rules/`. A rule here that changes what a contributor does changes it too.
- CLA.md (WL-174): without it a stranger's code could not be in a commercial license, so **nothing of theirs is merged before the box
  in their pull request is ticked**, a one-line fix and a translation included. A changed text gets a new version number, in the
  box of `.github/pull_request_template.md` and in `AGREEMENTS` (`tests/test_docs.py`, its hash) too, and holds only for what is submitted after it was agreed to.
  Its author is the holder that `LICENSE` names. How a stranger's pull request is read and merged: `ci.md`, Security.
- TASKS.md: epics, each a complete part of the project done in one session (rule 5); the format is in its header.
  Small new work goes into the epic it belongs to. A rules file that points at planned work names the epic's id.
- DECISIONS.md: newest first; date, decision, why. Revisit by adding an entry, never by rewriting one.
- The repo is public: no business strategy, revenue numbers or partner names. Only what the README
  roadmap says is public.

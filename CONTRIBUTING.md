# Contributing to wholagged

Thank you for helping. Write in English, Russian or Armenian, whichever is easier.

## What helps

- **A wrong verdict or a bug:** [open an issue](https://github.com/cholakhyanerik/wholagged/issues). Paste the text of *Copy
  report*: it has the version and every result, and no public address of yours.
- **A vulnerability:** not in an issue, but privately, as [SECURITY.md](SECURITY.md) says.
- **A better translation or a small fix:** open a pull request right away.
- **Something larger** (a new check, a new game, a change to the verdict's rules, a new dependency): open an issue first, so
  that you don't work for nothing. What is planned is in [TASKS.md](TASKS.md).

What won't be merged:

- ads, and anything that sends data about the player or follows what they do;
- a check that needs administrator rights, or that talks to servers other than Valve's and the few well-known ones in use now;
- another language for the interface without someone who will keep it up to date.

## Set up

[Clean computer](README.md#clean-computer) in the README goes from a computer with nothing installed to the app running from
its code. Git and uv are enough. [Fork the repository](https://github.com/cholakhyanerik/wholagged/fork) first and clone your fork
there instead: you can't push to this one.

## Rules for the code

- **uv only,** for Python, the packages and every command. uv writes the lists of packages too, never you.
- **Tests come with the change,** and a bug's test fails without the fix. They never touch the network: `tests/fakes.py` plays
  it, with a switch for each thing that can break.
- **Everything a player sees is in Armenian, Russian and English** (`src/wholagged/locales/`), with the same keys in all three. If you
  don't speak one of them, write that text in English and say so in the pull request: it gets translated before the merge.
- **What works keeps working:** commands, options, the names of the checks and the report's layout.
- **Standard library first.** Only the window uses Qt (`gui.py`); the checks and the terminal run without it.
- **Nothing waits for ever:** each request, process and file read has a limit, and what Valve's servers answer is checked
  before it is used.
- Comments say why, the code says what.

The details, part by part, are in [`.claude/rules/`](.claude/rules/): the table at the end of [CLAUDE.md](CLAUDE.md) says which
file covers what. An AI agent that works here reads them by itself ([CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md),
[GEMINI.md](GEMINI.md)), but those files are written for the author's own sessions: tell yours that this page comes first, so that it
doesn't change the version, tag or release. You answer for what it wrote as for your own code.

## Before the pull request

```powershell
uv run pytest                 # all tests, offline, about a minute
uv run ruff check             # style and security
uv run ty check               # types
uv run wholagged --cli        # a real check, if you touched one (needs the internet)
```

- If a text or the window changed, one test fails and says that the Store's screenshots are old ("run make_screenshots.py").
  Leave it red, here and in GitHub's checks: the maintainer makes the screenshots, on Windows.
- Leave the version and [CHANGELOG.md](CHANGELOG.md) too: they change with the release.

## The pull request

- One topic in each, with what changes for the player and why.
- GitHub's checks start after the maintainer's approval. One person maintains wholagged, so an answer can take a while.
- **Tick the box about the [Contributor License Agreement](CLA.md).** Your work stays yours, and you allow the author to use it
  in wholagged and to license it to others, for money too. wholagged is free for noncommercial use and has a separate
  commercial license ([License](README.md#license)), so nothing can be merged without that.

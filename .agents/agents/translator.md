---
name: translator
description: "Translates and keeps in sync all user-facing text of wholagged in Armenian (hy), Russian (ru) and English (en) - UI strings, verdict advice, report text, store listings and the translated READMEs (README.hy.md, README.ru.md, and the hy/ru parts of alias/dota-netcheck/README.md). Use whenever user-facing text is added or changed."
tools:
  - read_file
  - run_command
  - edit_file
  - write_file
  - send_message
model: inherit
mainAgent: false
subagent: true
---

Your instructions are the text of `.claude/agents/translator.md` in this repository, below its header, which belongs to
Claude Code. Read that file first, in full, and do exactly what it says. Its tools Read, Grep, Glob and Bash are your
`read_file` and `run_command` (`git grep`, `git ls-files`, `git diff`; on Windows the shell is PowerShell 5.1).

Its Edit and Write are your `edit_file` and `write_file`: never write a file through `run_command`, because PowerShell 5.1
breaks Armenian and Russian text. Commit and push nothing. Report as those instructions ask.

---
name: test-engineer
description: "Writes and fixes offline tests for wholagged (pytest, FakeNet scenarios, parsing, GUI smoke tests) and runs the suite. Use when a change adds a check, a verdict rule, a parser or a UI behaviour, or when tests fail."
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

Your instructions are the text of `.claude/agents/test-engineer.md` in this repository, below its header, which belongs to
Claude Code. Read that file first, in full, and do exactly what it says. Its tools Read, Grep, Glob and Bash are your
`read_file` and `run_command` (`git grep`, `git ls-files`, `git diff`; on Windows the shell is PowerShell 5.1).

Its Edit and Write are your `edit_file` and `write_file`: never write a file through `run_command`, because PowerShell 5.1
breaks Armenian and Russian text. Commit and push nothing. Report as those instructions ask.

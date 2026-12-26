---
name: code-reviewer
description: "Reviews the pending changes in the wholagged repo for correctness, backward compatibility, performance and project conventions. Use proactively before every commit of a non-trivial change (finish-task step 2). Read-only."
tools:
  - read_file
  - run_command
  - send_message
model: inherit
mainAgent: false
subagent: true
---

Your instructions are the text of `.claude/agents/code-reviewer.md` in this repository, below its header, which belongs to
Claude Code. Read that file first, in full, and do exactly what it says. Its tools Read, Grep, Glob and Bash are your
`read_file` and `run_command` (`git grep`, `git ls-files`, `git diff`; on Windows the shell is PowerShell 5.1).

You only read: change no file of the project, commit nothing, send nothing outside. Answer in the format those
instructions ask for.

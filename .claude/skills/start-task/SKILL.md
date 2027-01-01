---
name: start-task
description: Start work on the next epic from TASKS.md (or the WL-id given as argument) - pick it, make sure it fits one session, move it to In Progress and plan all of it. Use at the start of any piece of work in the wholagged repo.
argument-hint: "[WL-id]"
---

# Start a task

A task is an epic: one large, complete part of the project (rule 5). A session takes one and finishes all of it.

Before step 1, `check` the private copy (CLAUDE.md); files missing because the computer is new → `restore`, then the rest of
README's "Clean computer" (rule 20).

1. Read `TASKS.md`. Take the epic the user named (`/start-task WL-12`), if any; an epic left in **In Progress** comes next;
   otherwise the first one in **To Do** whose `depends on` are all done (no longer on the board). If To Do is empty, turn
   the top idea of **Later** into an epic. No `TASKS.md` at all: write it first, as the epics that lead to version 1.0.
   An `ACTION (rule 9)` line from the session check about waiting private vulnerability reports comes before
   any epic: follow finish-task's "A privately reported vulnerability".
2. Check that it can be finished in this session. Only when it clearly can't, divide it into two epics that are each a
   complete part a player or contributor can use, and take the first. Never cut it into small cards.
3. Move the epic to **In Progress** (only one at a time). Tick its items as they are done, so an interrupted session can go
   on from there.
4. Make sure the base is sound before building on it: `uv run ruff check`, `uv run ty check` and `uv run pytest -q` pass.
   If something was already broken, fix it first (bugs are fixed in the session, never filed as tasks).
5. Read the code the task touches and write a 3–6 bullet plan in your reply. No questions to the user:
   where something is unclear, pick the most reasonable option and log it in `DECISIONS.md`.
6. Implement following `CLAUDE.md` and the `.claude/rules/` files for the paths you touch. Use the subagents where they help: `test-engineer` for tests,
   `translator` for user-facing text, `code-reviewer` / `security-auditor` before committing.
7. When the acceptance criteria are met, run the `finish-task` skill.

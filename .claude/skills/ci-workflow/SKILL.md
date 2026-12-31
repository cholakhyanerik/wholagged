---
name: ci-workflow
description: Rules and a template for writing or changing GitHub Actions workflows in wholagged so they stay cheap (the owner runs many repos with Actions) and secure. Use for any change under .github/.
---

# GitHub Actions: cheap and safe

The owner has many repositories that use Actions, so every workflow must spend as few runner minutes
as possible. Public repos get free standard runners, but private repos share a monthly quota in which
Windows minutes count 2× and macOS minutes 10×; write every workflow as if it were metered.

## Budget rules
1. **Test locally first** (`uv run ruff check`, `uv run ty check`, `uv run pytest -q`) so CI is not used to find bugs.
2. **Trigger narrowly:** `push` to `main` and `pull_request`, with `paths:` limited to code and config
   (`src/**`, `tests/**`, `.claude/**`, `.agents/**`, the three rule files and `.gitattributes` (their tests
   keep both agents on one setup), `pyproject.toml`, `uv.lock`,
   `.python-version`, `.github/workflows/**`, `README*.md`, whose commands `tests/test_docs.py` checks, and
   `alias/**`, the `dota-netcheck` package, `LICENSE`, which it ships a copy of, and `packaging/**`, the
   Windows build that `tests/test_windows_build.py` pins).
   Other docs-only changes don't run CI. Write the list once as a YAML
   anchor (`paths: &code-paths`) and reuse it (`paths: *code-paths`). Tag pushes don't trigger CI, because
   the `push` filter lists only `branches`. No `schedule:` unless it is really needed (then weekly at most). Add `workflow_dispatch` for manual runs.
3. **Cancel superseded runs:** `concurrency: { group: ${{ github.workflow }}-${{ github.ref }}, cancel-in-progress: true }`.
4. **Hard time limit** on every job: `timeout-minutes: 10`. pytest uses every core of the runner by itself.
5. **Cheapest runner by default:** `ubuntu-latest` for lint and tests. Add `windows-latest` (the main platform)
   only to the test job. macOS is for the tests alone, on `pull_request` and `workflow_dispatch` only, after
   the cheaper jobs passed (`ci.yml`'s job `macos`; `tests/test_workflows.py` counts it).
6. **No uv cache** (`enable-cache: false`); install with `uv sync --locked`. Measured in WL-1 on Linux: a cold
   `uv sync` took 2 s and saving the cache 4 s, and setup-uv keys the cache on `pyproject.toml` + `uv.lock`,
   which every task's version bump changes. Turn it on only when timings show it saves time (e.g. packages
   built from source), and never in release or signing jobs.
7. `fail-fast: true` in matrices; one job for lint and tests when possible, with ruff and ty only on Linux
   (`if: runner.os == 'Linux'`), because their results don't depend on the OS.
8. Artifacts only when needed, with `retention-days: 3`. Release builds only on `release: published` or
   `workflow_dispatch`, never on `push: tags` (every finished task creates a tag): `release.yml` (PyPI) and
   `store.yml` (the Store's MSIX: its `build` and `store` jobs are the only Windows jobs outside the tests).
9. Dependabot (`.github/dependabot.yml`): `github-actions` ecosystem, monthly, grouped into one PR, never merged as it is (`update-deps`).

## Security rules
- Top-level `permissions: contents: read`; widen per job only when a job needs it.
- Pin every action to a full commit SHA with a version comment (GitHub enforces it). Resolve it with
  `gh api repos/<owner>/<repo>/releases/latest --jq .tag_name`, then
  `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha`.
- Only the exact pins on the repo's allow-list may run (`ALLOWED_ACTIONS` in `tests/test_workflows.py`
  mirrors it). Reuse a pin already in use; prefer a `run:` step to a new action. A new or bumped pin goes into
  the workflow, `ALLOWED_ACTIONS` and the setting together (`.claude/rules/ci.md`).
- Never use `pull_request_target` with a checkout of PR code. Never echo secrets.
- `persist-credentials: false` on `actions/checkout` unless the job pushes.
- uv itself: `setup-uv` with `version: latest-known` and `require-checksums: true`, so CI runs the newest uv
  the pinned action has a checksum for. uv moves forward when `update-deps` bumps the `setup-uv` pin.

## Template
The live workflow is `.github/workflows/ci.yml`; copy its current SHA pins rather than resolving new ones.
```yaml
name: CI
on:
  push:
    branches: [main]
    paths: &code-paths
      - "src/**"
      - "tests/**"
      - ".claude/**"
      - ".agents/**"
      - "CLAUDE.md"
      - "AGENTS.md"
      - "GEMINI.md"
      - ".gitattributes"
      - "pyproject.toml"
      - "uv.lock"
      - ".python-version"
      - ".github/workflows/**"
      - "README*.md"
  pull_request:
    paths: *code-paths
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    strategy:
      fail-fast: true
      matrix:
        os: [ubuntu-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    timeout-minutes: 10
    steps: &test-steps
      - uses: actions/checkout@<sha> # vX.Y.Z
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@<sha> # vX.Y.Z
        with:
          version: latest-known
          require-checksums: true
          enable-cache: false
      - run: uv sync --locked
      - run: uv run ruff check
        if: runner.os == 'Linux'
      - run: uv run ty check
        if: runner.os == 'Linux'
      - run: <the library Qt needs and the image lacks, as in ci.yml>
        if: runner.os == 'Linux'
      - run: uv run pytest -q
  macos:
    needs: test
    if: github.event_name != 'push'
    runs-on: macos-26-intel
    timeout-minutes: 10
    steps: *test-steps
```
On Linux Qt needs system libraries before PySide6 can be imported; `tests/test_gui.py` fails without them where `CI` is set.

## After pushing
Check once: `gh run list --limit 1`. If it failed: `gh run view <id> --log-failed`, fix, push again.

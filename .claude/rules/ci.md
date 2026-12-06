---
paths:
  - ".github/**"
---

# GitHub Actions (rule 11)

Every change under `.github/` follows the `ci-workflow` skill (budget rules, template, SHA pins).

## What runs
- `.github/workflows/ci.yml`: `uv sync --locked` and pytest on `ubuntu-latest` + `windows-latest`;
  ruff on Linux only.
- Triggers: code pushes to `main` and PRs. The `paths` list: `src`, `tests`, `.claude/hooks`,
  `pyproject.toml`, `uv.lock`, `.python-version`, workflows, `README*.md` (`tests/test_docs.py`
  checks the install commands players copy, so a README-only PR or web edit is tested too), `alias/**`
  (the `dota-netcheck` package, `tests/test_alias.py`), `LICENSE` (the alias ships a copy),
  `packaging/**` (`tests/test_windows_build.py` pins the Windows build) and `web/**` (`tests/test_web.py`:
  the website's headers, pages and Wrangler pin; CI never deploys it).
- Other docs-only commits and tag pushes don't run it; a task's version bump does.
- After a push, check the run once: `gh run list --workflow ci.yml --limit 1`.
- `.github/workflows/release.yml`: on `release: published`, checks that the tag is `v<version>`, builds
  wholagged and `alias/dota-netcheck` offline with uv's bundled backend (`uv build --no-sources --offline`,
  after `uv python install`), checks that `dist` holds exactly both at that version, and uploads with
  `uv publish --trusted-publishing always --check-url …`: wholagged first, then dota-netcheck in its own
  step, never `continue-on-error`: a refused upload of the old name turns the run red. `--check-url`
  skips files already uploaded, so a failed publish job can be re-run ("Re-run failed jobs") while its
  artifact lasts (3 days); after that, publish a new release. A manual run only builds:
  `gh workflow run release.yml` is the dry run. A task's tag never publishes; only a published release does.
- `.github/workflows/store.yml` (WL-83, WL-115): on `release: published` and by hand
  (`gh workflow run store.yml [--ref <branch or vX.Y.Z>]`), one `windows-latest` job, about 1.5 minutes:
  - step `ref` sets `store=true` only when the ref is the tag `v<version>` (`GITHUB_REF_TYPE` /
    `GITHUB_REF_NAME`, `-ceq`); any other tag, or a release that isn't the version's, stops the run. Only with
    `store=true` do the Store-identity pack and the upload run, so no Store package of unreleased code exists;
  - `uv sync --locked --managed-python --no-default-groups --group build --no-install-project` (the app's
    locked wheels, PySide6, PyInstaller; no dev tools; uv's own Python even once the image has a 3.15), then
    the same with `--offline` for the project: only uv's bundled `uv_build` may build it, as in `release.yml`;
  - PyInstaller into `$RUNNER_TEMP`; with `store=true`, `make_msix.py` with the Store identity;
  - on every run, the same build packed with the test identity and `packaging/windows/install_test.ps1`
    (`shell: powershell`, 5.1): about 20 s, never uploaded (`.claude/rules/packaging.md`). A manual run from a
    branch is the way to try a packaging change: it never touches the Store identity, and push CI doesn't run;
  - last, with `store=true`, the Store `.msix` as artifact `msix` (3 days, `compression-level: 0`): a build that
    failed its install test leaves no package to submit. Only a green run's artifact goes to Partner Center.
  - The secrets sit in the Store pack step's own `env:`, never a job's or the workflow's, which would hand them
    to every step of a branch run too (`test_the_secrets_are_in_the_store_pack_steps_env_only`).
  - It publishes nothing: Partner Center signs and ships the package (WL-117). Download it with
    `gh run download <id> -n msix -D <scratch dir>`; after 3 days run it again on the tag. It can only be
    dispatched once the file is on `main`, and runs the file as the chosen ref has it.
  - A separate workflow, not a job in `release.yml`: PyPI's dry run stays a short Linux job, a Store failure
    never turns the PyPI release red, and the workflow PyPI trusts never sees the Store secrets.
  - The three secrets reach `make_msix.py` only through the step's `env:` and `"$env:NAME"` (pwsh passes an
    empty value as `""`, which `make_msix.py` refuses). Secrets are masked in logs; the artifact's manifest
    holds the identity, which the Store page shows anyway once the app is out.
- `tests/test_workflows.py` reads every workflow as text: SHA pins, no `${{ }}` inside a `run:` script,
  `timeout-minutes: 10`, `persist-credentials: false`, no uv cache, `retention-days: 3`, and the Store
  workflow's triggers, secrets and gating (`_steps()` splits its job). A new workflow joins its
  `test_every_workflow_is_checked` list.

## Budget
- Narrow `paths`, `concurrency` cancel-in-progress, `timeout-minutes: 10`.
- No uv cache (measured slower); a checksum-verified uv.
- Windows only for tests and the Store's MSIX with its install test (`store.yml`: releases and manual runs
  only); macOS only on PRs or manual runs.
- Release builds only on `release: published` / `workflow_dispatch`. No cron jobs.

## Security
- Least-privilege `permissions`, SHA-pinned actions, `persist-credentials: false`.
- On GitHub: secret scanning, push protection and Dependabot alerts are enabled.
- PyPI: Trusted Publishing (OIDC) only, never a token. PyPI trusts `release.yml` + the `pypi` environment
  (one publisher for both projects), which only tags `v*` may deploy to. `id-token: write` is on the
  publish job alone, which runs no checkout or build: it uploads the build job's artifact. Renaming
  `release.yml` or the environment breaks publishing until the PyPI publisher is changed too.

## Pitfalls
- Local `actionlint` via `uvx` is refused by the auto-mode classifier; the first CI run validates a workflow.
- Windows steps run in `pwsh`: write `$env:NAME`, not `$NAME`. Only the last native command's exit code fails
  the step, so give each native command its own step or check `$LASTEXITCODE`. The `runner` context isn't available in a job-level `env:`; use `$env:RUNNER_TEMP` in scripts and
  `${{ runner.temp }}` in a step's `with:`.
- A `workflow_dispatch` workflow can only be run by hand once its file is on `main`.
- Windows PowerShell 5.1 (`shell: powershell`) for the Appx cmdlets and UI Automation: PowerShell 7 reaches
  the Appx module only through a compatibility session. In a function, a native command's output joins the
  return value: pipe it to `Out-Host`.
- Hosted Windows runners block outbound ICMP (the CLI's relay and router checks come back SKIP), but have an
  interactive desktop: packaged apps start and UI Automation sees their windows.

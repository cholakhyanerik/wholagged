"""The GitHub Actions workflows (`.github/workflows/`), read as text: the standard library has no YAML parser, and
the rules checked here are about lines (the ci-workflow skill, `.claude/rules/ci.md`)."""

from __future__ import annotations

import fnmatch
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
CI = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
STORE = (ROOT / ".github" / "workflows" / "store.yml").read_text(encoding="utf-8")
SECRETS = ("STORE_IDENTITY_NAME", "STORE_PUBLISHER", "STORE_PUBLISHER_DISPLAY_NAME")  # WL-116
ENTRA = ("ENTRA_TENANT_ID", "ENTRA_CLIENT_ID")  # WL-134: environment `store-submit`'s, not secret but private


def _scripts(text: str) -> list[str]:
    """Every `run:` script: the inline value, or the block scalar's lines (indented deeper than the key). A block's
    header may carry an indentation and a chomping indicator in either order, and a comment."""
    lines, scripts = text.splitlines(), []
    for number, line in enumerate(lines):
        match = re.match(r"(\s*)(- )?run:\s*(.*)$", line)
        if not match:
            continue
        column = len(match[1]) + len(match[2] or "")
        if not re.fullmatch(r"[|>]([1-9]?[+-]?|[+-][1-9])\s*(#.*)?", match[3]):
            scripts.append(match[3])
            continue
        block = []
        for following in lines[number + 1:]:
            if following.strip() and len(following) - len(following.lstrip()) <= column:
                break
            block.append(following)
        scripts.append("\n".join(block))
    return scripts


def test_the_script_reader_finds_inline_and_block_scripts():
    text = "steps:\n  - run: uv sync\n  - name: x\n    run: |\n      echo a\n\n      echo b\n    env:\n      A: b\n"
    assert _scripts(text) == ["uv sync", "      echo a\n\n      echo b"]


@pytest.mark.parametrize("header", ["|", ">-", "| # pwsh", "|2", "|-2", "|2-", ">+  # x"])
def test_the_script_reader_reads_every_block_header(header):
    """A header it didn't know would hide the block, and a `${{ }}` in it, from the injection test."""
    text = f"steps:\n  - run: {header}\n      echo ${{{{ github.event.release.name }}}}\n  - run: uv sync\n"
    assert _scripts(text) == ["      echo ${{ github.event.release.name }}", "uv sync"]


def _count(text: str, line: str) -> int:
    """Lines that are exactly `line` (after the indent, before a comment): `timeout-minutes: 100` isn't one."""
    return len(re.findall(rf"^\s*(- )?{re.escape(line)}\s*(#.*)?$", text, re.MULTILINE))


def test_values_are_counted_whole():
    text = "a:\n  timeout-minutes: 10 # ok\n  timeout-minutes: 100\n  - retention-days: 3\n  retention-days: 30\n"
    assert _count(text, "timeout-minutes: 10") == _count(text, "retention-days: 3") == 1


def test_every_workflow_is_checked():
    assert [path.name for path in WORKFLOWS] == ["ci.yml", "release.yml", "store.yml"]


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_every_action_is_pinned_to_a_full_commit(path):
    uses = re.findall(r"uses:\s*(\S+)", path.read_text(encoding="utf-8"))
    assert uses
    for action in uses:
        assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", action), action


# The repository's allowed-actions setting, word for word (WL-5; `patterns_allowed`, GitHub-owned and verified
# actions off): each pin by its exact SHA, so a commit from a fork of an allowed action ("impostor commit") is
# refused too. A pin bump replaces its line here and in the setting (`update-deps`, `.claude/rules/ci.md`).
DEPENDABOT = "github/dependabot-action@*"  # GitHub's Dependency Graph jobs run it at `@main`
ALLOWED_ACTIONS = (
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951",
    DEPENDABOT,
)


def _uses(path: Path) -> list[str]:
    return re.findall(r"uses:\s*(\S+)", path.read_text(encoding="utf-8"))


def _allowed(action: str) -> bool:
    return any(fnmatch.fnmatchcase(action, pattern) for pattern in ALLOWED_ACTIONS)


@pytest.mark.parametrize(
    "action",
    [
        "actions/checkout@" + "0" * 40,  # another commit of an allowed action, a fork's one included
        "actions/checkout@v7.0.1",
        "astral-sh/setup-uv@v10",
        "actions/cache@3d3c42e5aac5ba805825da76410c181273ba90b1",
        "actions-x/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
        "github/codeql-action@main",
        "github/dependabot-action-x@main",
    ],
)
def test_the_allow_list_refuses_anything_else(action):
    assert not _allowed(action)


def test_the_allow_list_keeps_dependabots_own_job():
    assert _allowed("github/dependabot-action@main")


def test_the_allow_list_holds_exact_pins_and_dependabots_pattern_only():
    """The SessionStart hook holds the live setting to the same shape (WL-136): a wider pattern fails here first."""
    assert DEPENDABOT == "github/dependabot-action@*"
    for action in ALLOWED_ACTIONS:
        assert action == DEPENDABOT or re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", action, re.ASCII), action


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_every_action_is_on_the_repositorys_allow_list(path):
    """GitHub refuses any other action when the run starts: change the setting and this list together (ci.md)."""
    for action in _uses(path):
        assert _allowed(action), action


def test_every_allowed_pin_is_still_used():
    """A bumped pin's old SHA left in the list (and so in the setting) would still be allowed to run."""
    used = {action for path in WORKFLOWS for action in _uses(path)}
    assert set(ALLOWED_ACTIONS) - {DEPENDABOT} == used


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_no_expression_is_pasted_into_a_script(path):
    """A `${{ }}` inside `run:` becomes part of the script before it runs (injection); values go through `env:`."""
    scripts = _scripts(path.read_text(encoding="utf-8"))
    assert scripts
    for script in scripts:
        assert "${{" not in script, script


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_every_job_is_cheap_and_locked_down(path):
    text = path.read_text(encoding="utf-8")
    assert re.search(r"^permissions:\n  contents: read\n(?!  )", text, re.MULTILINE)  # that one line, nothing more
    assert text.count("runs-on:") == _count(text, "timeout-minutes: 10")
    assert text.count("actions/checkout@") == _count(text, "persist-credentials: false")
    setup_uv = text.count("astral-sh/setup-uv@")
    assert setup_uv == _count(text, "enable-cache: false") == _count(text, "require-checksums: true")
    assert text.count("actions/upload-artifact@") == _count(text, "retention-days: 3")
    assert "pull_request_target" not in text and "schedule:" not in text


def test_macos_minutes_are_spent_on_pull_requests_and_manual_runs_only():
    """A macOS minute costs ten Linux ones (WL-3): no push spends one, and nothing does before the cheaper runners
    passed. The steps are job `test`'s own, by a YAML anchor, so both test the same way."""
    triggers = CI[CI.index("\non:\n") : CI.index("\npermissions:")]
    assert re.findall(r"^  ([\w-]+):", triggers, re.MULTILINE) == ["push", "pull_request", "workflow_dispatch"]
    jobs = _jobs(CI)
    assert list(jobs) == ["test", "macos"]
    assert _count(jobs["test"], "steps: &test-steps") == 1
    assert _lines(jobs["macos"]) == [
        "needs: test", "if: github.event_name != 'push'", "runs-on: macos-26-intel", "timeout-minutes: 10",
        "steps: *test-steps",
    ]
    # no other job of any workflow runs on it: the name and the runner above are all there is
    assert sum(_code(path.read_text(encoding="utf-8")).lower().count("macos") for path in WORKFLOWS) == 2


def test_ci_checks_the_types_and_opens_the_window_on_linux():
    """Both once, on the cheapest runner. Without Qt's libraries tests/test_gui.py fails there: `CI` is set (WL-172)."""
    steps = _steps(_jobs(CI)["test"].replace(" &test-steps\n", "\n"))
    linux = [step for step in steps if "if: runner.os == 'Linux'" in step]
    tools = ("ruff check", "ty check", "libegl1")
    assert [next(tool for tool in tools if tool in step) for step in linux] == list(tools)
    assert "run: uv run pytest -q" in steps[-1] and "if:" not in steps[-1]  # after the libraries, on every system
    # Checked against its hash before anything of it reaches the machine
    commands = [line.split()[0] for line in _lines(linux[-1])[1:] if not line.startswith(("https://launchpad.net/", "if:"))]
    assert commands == ["curl", "echo", "sudo"]
    assert re.search(r'echo "[0-9a-f]{64}  \$RUNNER_TEMP/libegl1\.deb" \| sha256sum -c$', linux[-1], re.MULTILINE)


def test_dependabot_brings_the_actions_once_a_month_in_one_pull_request():
    text = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert _lines(text) == [
        "version: 2", "updates:", "- package-ecosystem: github-actions", "directory: /", "schedule:", "interval: monthly",
        "groups:", "github-actions:", 'patterns: ["*"]',
    ]


def test_the_store_package_is_built_for_a_published_release_or_by_hand_only():
    """Every task tags a commit; only a release (or a manual run) spends Windows minutes on a package (WL-83)."""
    triggers = STORE[STORE.index("\non:\n") : STORE.index("\npermissions:")]
    assert triggers.split() == ["on:", "release:", "types:", "[published]", "workflow_dispatch:"]
    # the build and the package on Windows; the submission, HTTPS calls only, on Linux (half the minutes' cost)
    assert [[line for line in _settings(job) if line.startswith("runs-on:")] for job in JOBS.values()] == [
        ["runs-on: windows-latest"], ["runs-on: windows-latest"], ["runs-on: ubuntu-latest"],
    ]


def _jobs(text: str) -> dict[str, str]:
    """Each job by name, from its `  name:` line under `jobs:` to the next job's."""
    body = text[text.index("\njobs:\n") :]
    names = re.findall(r"^  ([\w-]+):$", body, re.MULTILINE)
    return dict(zip(names, re.split(r"^  [\w-]+:$", body, flags=re.MULTILINE)[1:], strict=True))


def _head(job: str) -> str:
    """A job's own settings, before its steps, without comment lines."""
    lines = job[: job.index("    steps:\n")].splitlines()
    return "\n".join(line for line in lines if line.strip() and not line.lstrip().startswith("#"))


def _steps(job: str) -> list[str]:
    """A job's steps, each from its `- ` line to the next one, without the comment lines between them."""
    code = "\n".join(line for line in job[job.index("    steps:\n") :].splitlines() if not line.lstrip().startswith("#"))
    return re.split(r"\n(?=      - )", code)[1:]


def _code(text: str) -> str:
    """The text without its comments (they may name what the code must not hold)."""
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


def _settings(job: str) -> list[str]:
    """A job's settings, one per line, without indent or comments: the code, not the wording, is pinned."""
    return [line.strip() for line in _code(_head(job)).splitlines() if line.strip()]


def _step(job: str, marker: str) -> str:
    [step] = [step for step in _steps(job) if marker in step]
    return step


# WL-118: job `build` on every run, job `store` (environment `store`, the Store identity) on the release tag only.
# WL-134: job `submit` (environment `store-submit`, an OIDC token) after job `store`, so on the release tag only too.
JOBS = _jobs(STORE)
BUILD, STORE_JOB, SUBMIT = JOBS["build"], JOBS["store"], JOBS["submit"]
CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1"
DOWNLOAD = "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2"
SUBMIT_SCRIPT = '/usr/bin/python3 -I -S packaging/store/submit.py --package "$RUNNER_TEMP"/msix/wholagged-*-x64.msix'


def test_the_step_reader_splits_the_store_workflow_into_its_jobs():
    assert list(JOBS) == ["build", "store", "submit"]
    names = {key: [re.search(r"(name|uses|run): (.+)", step)[2] for step in _steps(job)] for key, job in JOBS.items()}
    setup_uv = "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2"
    assert names["build"][:3] == [CHECKOUT, setup_uv, "Is the ref the tag of this version's published release"]
    assert names["store"][:2] == [CHECKOUT, setup_uv]
    assert names["submit"] == [CHECKOUT, DOWNLOAD, "Submit it to the Microsoft Store"]
    assert [len(steps) for steps in names.values()] == [9, 7, 3]


def test_the_store_identity_comes_from_secrets_through_env_only():
    """Never written into the workflow or pasted into a script: the logs are public (rule 9)."""
    code = [line.split("#", 1)[0].strip() for line in STORE.splitlines()]  # comments may say "secrets"
    lines = [line for line in code if "secrets" in line]
    assert lines == [f"{name}: ${{{{ secrets.{name} }}}}" for name in (*SECRETS, *ENTRA)]
    # The whole script, word for word: one more command could print a value in a form masking misses (WL-118 audit).
    [pack] = _scripts(_step(STORE_JOB, "--identity-name"))
    assert pack.split() == [
        "uv", "run", "--no-sync", "python", "packaging/windows/make_msix.py",
        "--app", '"$env:RUNNER_TEMP/dist/wholagged"', "--out", '"$env:RUNNER_TEMP/msix"',
        "--identity-name", '"$env:STORE_IDENTITY_NAME"', "--publisher", '"$env:STORE_PUBLISHER"',
        "--publisher-display-name", '"$env:STORE_PUBLISHER_DISPLAY_NAME"',
    ]
    # No job with the Store identity or the build widens the workflow's `contents: read`: job store needs nothing more
    # (WL-118 audit). The one other `permissions:` is job submit's OIDC token (test below).
    assert "permissions" not in _code(BUILD) + _code(STORE_JOB)
    assert _count(_code(STORE), "permissions:") == 2 and _count(_code(SUBMIT), "permissions:") == 1


STORE_ONLY = "if: steps.ref.outputs.store == 'true'"


def test_the_store_package_is_made_only_on_the_release_tag_of_its_version():
    """A release, or a manual run on its tag: a Store package of unreleased code must never exist (WL-83 audit). What the
    step answers for each kind of run: `test_the_release_gates_as_the_runner_runs_them`."""
    steps = _steps(BUILD)
    step = _step(BUILD, "id: ref")
    assert "if:" not in step  # every run
    # its id is the one the output names, it runs in bash, as those tests run it, and the read-only token reaches it
    # alone, through its env:
    assert _lines(step)[:6] == [
        "- name: Is the ref the tag of this version's published release", "id: ref", "shell: bash", "env:",
        "GH_TOKEN: ${{ github.token }}", "run: |",
    ]
    assert _code(STORE).count("github.token") == 1 and _code(STORE).count("store=true") == 1
    assert "continue-on-error" not in _code(STORE)  # a gate that stopped the run stops it
    # before anything is installed or built
    assert steps.index(step) < min(i for i, other in enumerate(steps) if "uv sync" in other)
    # job build runs on every ref (a branch run keeps its install test), hands its answer on, and ships the build
    # only then; job store runs only then, after job build (whose install test passed), and on no other condition
    assert _settings(BUILD) == [
        "runs-on: windows-latest", "timeout-minutes: 10", "outputs:", "store: ${{ steps.ref.outputs.store }}",
    ]
    assert re.findall(r"^\s+if: (.+)$", _step(BUILD, "upload-artifact@"), re.MULTILINE) == [STORE_ONLY[4:]]
    assert _settings(STORE_JOB) == [
        "needs: build", "if: needs.build.outputs.store == 'true'", "runs-on: windows-latest", "timeout-minutes: 10",
        "environment: store",
    ]
    assert not re.search(r"^\s+if:", "\n".join(_steps(STORE_JOB)), re.MULTILINE)  # its steps all run then


def test_only_the_store_job_holds_the_store_identity():
    """WL-118: environment `store`'s secrets reach a job that names it, and only tags v* may deploy to it (repo
    settings, like `pypi`). A branch that edits this file can't reach them, and every run's build and install test
    run without them."""
    assert _count(STORE, "environment: store") == 1 and "environment:" in _head(STORE_JOB)
    build = _code(BUILD)
    assert "environment" not in build and "secrets" not in build and "--identity-name" not in build
    # The identity stays in job store, the Entra IDs in job submit (WL-134): neither job gets the other's.
    assert not any(name in _code(BUILD) + _code(SUBMIT) for name in SECRETS)
    assert not any(name in _code(BUILD) + _code(STORE_JOB) for name in ENTRA)
    assert "store-submit" not in _code(BUILD) + _code(STORE_JOB)
    # Nothing of the build runs where the identity is: only make_msix.py, on the build job's folder.
    runs = [script.strip() for script in _scripts(STORE_JOB) if "uv run" in script]
    assert len(runs) == 1 and runs[0].startswith("uv run --no-sync python packaging/windows/make_msix.py")
    assert "pyinstaller" not in _code(STORE_JOB).lower() and "install_test" not in _code(STORE_JOB)


def test_the_secrets_are_in_the_store_pack_steps_env_only():
    """Not in a job's or the workflow's `env:`, which would hand the identity to every step (WL-115 audit)."""
    code = "\n".join(line.split("#", 1)[0] for line in STORE.splitlines())  # comments may say "secrets."
    pack, send = _step(STORE_JOB, "--identity-name"), _step(SUBMIT, "submit.py")
    assert pack.count("secrets.") == len(SECRETS) and send.count("secrets.") == len(ENTRA)
    assert code.count("secrets.") == pack.count("secrets.") + send.count("secrets.")
    for step in (pack, send):
        assert re.search(r"\n {8}env:( #.*)?\n", step)  # the step's own env:
    assert not re.search(r"^( {4})?env:", STORE, re.MULTILINE)  # neither the workflow's nor a job's


def test_every_run_installs_the_test_package_and_ships_nothing_of_it():
    """WL-115: the build with the test identity, installed on the runner and run, on a release too (about 20 s), so
    every Store package that ships comes from a build that was installed and started; never uploaded, never with the
    Store secrets."""
    pack, install = _step(BUILD, "--out \"$env:RUNNER_TEMP/msix-test\""), _step(BUILD, "install_test.ps1")
    assert "if:" not in pack and "if:" not in install
    assert "--identity-name" not in pack and "secrets" not in pack + install  # make_msix.py's test identity
    assert "shell: powershell" in install  # Windows PowerShell 5.1: the Appx module, UI Automation
    assert _scripts(install) == [
        './packaging/windows/install_test.ps1 -Package (Get-Item "$env:RUNNER_TEMP/msix-test/*.msix").FullName'
    ]
    assert STORE.count("upload-artifact@") == 2 and "upload-artifact@" not in SUBMIT
    assert not any("msix-test" in _step(job, "upload-artifact@") for job in (BUILD, STORE_JOB))
    # the build's upload is its job's last step, after the install test, and job store needs it: a build that failed
    # its install test leaves no Store package to download
    upload = _step(BUILD, "upload-artifact@")
    assert _steps(BUILD).index(install) < _steps(BUILD).index(upload) == len(_steps(BUILD)) - 1
    assert _steps(STORE_JOB).index(_step(STORE_JOB, "upload-artifact@")) == len(_steps(STORE_JOB)) - 1


def test_the_store_build_installs_only_locked_code_on_uvs_own_python():
    """The build group, not the dev tools; uv's Python even when the runner has one; the project built offline, so
    no unlocked build backend is downloaded into the package (as release.yml). Job store syncs the same environment:
    make_msix.py checks that the build bundles its Python, and reads PyInstaller's version from it."""
    base = "uv sync --locked --managed-python --no-default-groups --group build"
    for job in (BUILD, STORE_JOB):  # job submit installs nothing (test below)
        syncs = [script for script in _scripts(job) if script.startswith("uv sync")]
        assert syncs == [f"{base} --no-install-project", f"{base} --offline"]
    runs = [script.strip() for script in _scripts(STORE) if "uv run" in script]
    assert len(runs) == 3 and all(run.startswith("uv run --no-sync ") for run in runs)  # no sync back to dev tools


def test_the_store_build_ships_only_the_package():
    upload = _step(STORE_JOB, "upload-artifact@")
    assert "name: msix" in upload and "path: ${{ runner.temp }}/msix/*.msix" in upload  # not the layout or strings
    assert "--distpath \"$env:RUNNER_TEMP/dist\"" in BUILD  # built outside the checkout
    # job build hands over PyInstaller's folder only, and job store packs exactly that folder
    folder = "path: ${{ runner.temp }}/dist/wholagged/"
    handover, download = _step(BUILD, "upload-artifact@"), _step(STORE_JOB, "download-artifact@")
    assert "name: app" in handover and folder in handover
    # this run's artifact only: a run-id or token would let it pack another run's folder (WL-118 audit)
    assert [line.strip() for line in download.splitlines()] == [
        "- uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2", "with:", "name: app",
        folder,
    ]
    assert '--app "$env:RUNNER_TEMP/dist/wholagged"' in _step(STORE_JOB, "--identity-name")
    assert _steps(STORE_JOB).index(download) < _steps(STORE_JOB).index(_step(STORE_JOB, "--identity-name"))


def _lines(step: str) -> list[str]:
    """A step's code, one setting per line, without indent or comments."""
    return [line.strip() for line in _code(step).splitlines() if line.strip()]


def test_the_submit_job_runs_after_the_store_job_in_its_own_environment():
    """WL-134: after job store, so only on the release tag of the version and never when job store was skipped or
    failed; in environment `store-submit`, which only tags v* may deploy to and whose OIDC subject Entra ID trusts;
    with the one permission an OIDC token needs, on Linux. Its own queue, never cancelled: a newer run cutting it off
    half-way would leave a submission that blocks the next ones, and two tags' runs would race for it (WL-134 audit)."""
    assert _settings(SUBMIT) == [
        "needs: store", "runs-on: ubuntu-latest", "timeout-minutes: 10", "environment: store-submit",
        "concurrency:", "group: store-submit", "cancel-in-progress: false",
        "permissions:", "contents: read", "id-token: write",
    ]
    assert not re.search(r"^\s+(- )?if:", _code(SUBMIT), re.MULTILINE)  # no always(), no condition of its own
    assert _count(STORE, "environment: store-submit") == 1


def test_the_submit_job_runs_only_the_standard_library_script_on_this_runs_package():
    """The repo's packaging/store/ (the script, the listings, the screenshots) and job store's package, nothing else:
    no uv, no pip, nothing installed, nothing of the build; the runner's own python3, isolated (-I). The tenant and
    client IDs only in the submit step's own env:."""
    checkout, download, send = _steps(SUBMIT)
    assert _lines(checkout) == [
        f"- uses: {CHECKOUT.split(' #')[0]}", "with:", "persist-credentials: false", "sparse-checkout: packaging/store",
    ]
    # this run's package only: a run-id or token would let it send another run's (as job store's download)
    assert _lines(download) == [
        f"- uses: {DOWNLOAD.split(' #')[0]}", "with:", "name: msix", "path: ${{ runner.temp }}/msix/",
    ]
    assert "name: msix" in _step(STORE_JOB, "upload-artifact@")  # what job store uploads
    # the whole script, word for word, and the IDs through the step's env: only
    assert _lines(send) == [
        "- name: Submit it to the Microsoft Store", "env:",
        *(f"{name}: ${{{{ secrets.{name} }}}}" for name in ENTRA), f"run: {SUBMIT_SCRIPT}",
    ]
    assert _scripts(SUBMIT) == [SUBMIT_SCRIPT]
    assert not re.search(r"\b(uvx?|pip3?|pipx)\b|setup-uv|setup-python|requirements", _code(SUBMIT))
    assert (ROOT / "packaging" / "store" / "submit.py").is_file()  # inside the sparse checkout


# WL-160: PyPI gets a version from its release's own run, or from a manual one on that release's tag (GitHub never
# started v0.13.2's runs). Job `build` decides, job `publish` follows.
RELEASE = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
RELEASE_JOBS = _jobs(RELEASE)
RELEASE_BUILD, PUBLISH = RELEASE_JOBS["build"], RELEASE_JOBS["publish"]


def test_pypi_gets_a_version_only_when_the_build_jobs_gate_says_so():
    """The gate is one step, on every run and before anything is built; its answer is job publish's only condition. That
    job runs in environment `pypi`, which only tags v* may deploy to, and holds the OIDC token and nothing else."""
    triggers = _code(RELEASE)[_code(RELEASE).index("\non:\n") : _code(RELEASE).index("\npermissions:")]
    assert triggers.split() == ["on:", "release:", "types:", "[published]", "workflow_dispatch:"]
    assert list(RELEASE_JOBS) == ["build", "publish"]
    assert _settings(RELEASE_BUILD) == [
        "runs-on: ubuntu-latest", "timeout-minutes: 10", "outputs:", "publish: ${{ steps.ref.outputs.publish }}",
    ]
    assert _settings(PUBLISH) == [
        "needs: build", "if: needs.build.outputs.publish == 'true'", "runs-on: ubuntu-latest", "timeout-minutes: 10",
        "environment:", "name: pypi", "url: https://pypi.org/project/wholagged/", "permissions:", "id-token: write",
    ]
    steps, gate = _steps(RELEASE_BUILD), _step(RELEASE_BUILD, "id: ref")
    assert not any(re.search(r"^\s+(- )?(if|continue-on-error):", _code(step), re.MULTILINE)
                   for step in steps + _steps(PUBLISH))
    assert steps.index(gate) < min(i for i, step in enumerate(steps) if "uv build" in step)
    # its id is the one the output names (another would leave it empty: every release green, none published), it runs in
    # the runner's default shell, `bash -e`, as below, and the read-only token reaches it alone, through its env:
    assert _lines(gate)[:5] == [
        "- name: Is the ref the tag of this version's published release", "id: ref", "env:",
        "GH_TOKEN: ${{ github.token }}", "run: |",
    ]
    assert _code(RELEASE).count("github.token") == 1


def _bash() -> str | None:
    """The runner's bash; on Windows the one that comes with Git, never WSL's `bash.exe` in System32."""
    if os.name != "nt":
        return shutil.which("bash")
    git = shutil.which("git")
    candidates = [folder / "bin" / "bash.exe" for folder in Path(git).parents] if git else []
    return next((str(path) for path in candidates if path.is_file()), None)


# What `gh api` does for a published release, for a draft or none, and when GitHub fails or can't be reached
FOUND, NONE = "exit 0", "echo 'gh: Not Found (HTTP 404)' >&2; exit 1"
DOWN, OFFLINE = "echo 'gh: HTTP 503' >&2; exit 1", "echo 'error connecting to api.github.com' >&2; exit 1"
GATE = {  # event, ref, gh's answer about v1.2.3 -> exit code, does it publish, does it ask GitHub
    "the release's own run": ("release", "refs/tags/v1.2.3", DOWN, 0, True, False),
    "by hand on the release's tag": ("workflow_dispatch", "refs/tags/v1.2.3", FOUND, 0, True, True),
    "by hand on a tag without a release": ("workflow_dispatch", "refs/tags/v1.2.3", NONE, 0, False, True),
    "by hand while GitHub fails": ("workflow_dispatch", "refs/tags/v1.2.3", DOWN, 1, False, True),
    "by hand while GitHub can't be reached": ("workflow_dispatch", "refs/tags/v1.2.3", OFFLINE, 1, False, True),
    "by hand on another version's tag": ("workflow_dispatch", "refs/tags/v1.2.4", FOUND, 0, False, False),
    "by hand on a longer tag": ("workflow_dispatch", "refs/tags/v1.2.3-rc1", FOUND, 0, False, False),
    "by hand on main": ("workflow_dispatch", "refs/heads/main", FOUND, 0, False, False),
    "by hand on a branch named like the tag": ("workflow_dispatch", "refs/heads/v1.2.3", FOUND, 0, False, False),
    "a release of another version": ("release", "refs/tags/v1.2.4", FOUND, 1, False, False),
    "another event on a branch": ("push", "refs/heads/main", FOUND, 1, False, False),  # should a trigger ever be added
}
# The Store's gate (WL-161) answers the same, but a tag that isn't the version's stops its run: PyPI's dry run is a short
# Linux job, the Store's would spend Windows minutes on a tag nobody meant.
STORE_GATE = GATE | {
    "by hand on another version's tag": ("workflow_dispatch", "refs/tags/v1.2.4", FOUND, 1, False, False),
    "by hand on a longer tag": ("workflow_dispatch", "refs/tags/v1.2.3-rc1", FOUND, 1, False, False),
    "by hand on the tag in capitals": ("workflow_dispatch", "refs/tags/V1.2.3", FOUND, 1, False, False),
}
# Each gate: its job, the output it writes, the end of a green run's notice, and the runner's bash options (GitHub's docs:
# `bash -e` where a step names no shell, these where it names bash)
PYPI = (RELEASE_BUILD, "publish", "built only, nothing goes to PyPI", ["-e"])
MS_STORE = (BUILD, "store", "install test only, no Store package", ["--noprofile", "--norc", "-eo", "pipefail"])
GATES = {f"{name}: {case}": (gate, *run) for name, gate, runs in (("PyPI", PYPI, GATE), ("Store", MS_STORE, STORE_GATE))
         for case, run in runs.items()}


@pytest.mark.skipif(_bash() is None, reason="needs bash")
@pytest.mark.parametrize("gate, event, ref, answer, code, publishes, asks", GATES.values(), ids=GATES)
def test_the_release_gates_as_the_runner_runs_them(tmp_path, gate, event, ref, answer, code, publishes, asks):
    """The step's own script in the runner's bash, with a `uv` that says 1.2.3 and a `gh` that gives `answer`. Only a 404
    is "no release": a run started by hand because something was lost must not end green without publishing."""
    _, name, nothing, _ = gate
    done, output, asked = _run_gate(tmp_path, gate, event, ref, uv="echo 1.2.3", gh=answer)
    assert done.returncode == code, done.stdout + done.stderr
    assert output == (f"{name}=true\n" if publishes else "")
    assert asked == (["api --silent repos/owner/repo/releases/tags/v1.2.3"] if asks else [])
    lines = done.stdout.splitlines()
    if publishes:
        assert lines == []
    else:  # says in the log why nothing was published
        [line] = lines
        assert line.startswith("::error::" if code else "::notice::")
        assert "v1.2.3" in line and (code or line.endswith(nothing))


@pytest.mark.skipif(_bash() is None, reason="needs bash")
@pytest.mark.parametrize("gate", [PYPI, MS_STORE], ids=["PyPI", "Store"])
def test_the_release_gates_stop_when_uv_cant_tell_the_version(tmp_path, gate):
    done, output, asked = _run_gate(tmp_path, gate, "workflow_dispatch", "refs/tags/v", uv="exit 2", gh=FOUND)
    assert done.returncode == 2 and output == "" and asked == []


def _run_gate(folder: Path, gate: tuple, event: str, ref: str, *, uv: str,
              gh: str) -> tuple[subprocess.CompletedProcess, str, list]:
    """The gate's exit code and log, what it wrote to GITHUB_OUTPUT, and what it asked gh for."""
    job, _, _, options = gate
    [script] = _scripts(_step(job, "id: ref"))
    programs, output, asked = folder / "bin", folder / "output", folder / "asked"
    programs.mkdir()
    for path in (output, asked):
        path.touch()
    for name, body in {"uv": uv, "gh": f'echo "$*" >> "$ASKED"\n{gh}'}.items():
        (programs / name).write_bytes(f"#!/bin/sh\n{body}\n".encode())
        (programs / name).chmod(0o755)
    (folder / "step.sh").write_bytes(textwrap.dedent(script).encode())
    env = {**os.environ, "PATH": os.pathsep.join((str(programs), os.environ["PATH"])), "ASKED": asked.as_posix(),
           "GITHUB_EVENT_NAME": event, "GITHUB_REF": ref, "GITHUB_REPOSITORY": "owner/repo",
           "GITHUB_REF_TYPE": "tag" if ref.startswith("refs/tags/") else "branch", "GITHUB_OUTPUT": output.as_posix()}
    done = subprocess.run(  # noqa: S603 - our own workflow's script, with stand-ins for uv and gh
        [_bash(), *options, (folder / "step.sh").as_posix()], env=env, capture_output=True, text=True, encoding="utf-8",
        timeout=30, check=False)
    return done, output.read_text(encoding="utf-8"), asked.read_text(encoding="utf-8").splitlines()


OIDC_JOBS = {("release.yml", "publish"), ("store.yml", "submit")}  # PyPI's Trusted Publishing; the Store's Entra ID


def test_only_the_two_publishing_jobs_may_ask_for_an_oidc_token():
    """`id-token: write` lets a job's code get a token that PyPI or Entra ID trusts: only the two jobs that publish, each
    a job of its own in an environment only tags v* may deploy to; never for a whole workflow. They hold the only
    job-level `permissions:` blocks."""
    found = set()
    for path in WORKFLOWS:
        text = _code(path.read_text(encoding="utf-8"))
        assert "id-token" not in text[: text.index("\njobs:\n")], path.name
        for name, job in _jobs(text).items():
            if "permissions:" in job:
                found.add((path.name, name))
                assert _count(job, "id-token: write") == 1, (path.name, name)
            else:
                assert "id-token" not in job, (path.name, name)
    assert found == OIDC_JOBS

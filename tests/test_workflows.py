"""The GitHub Actions workflows (`.github/workflows/`), read as text: the standard library has no YAML parser, and
the rules checked here are about lines (the ci-workflow skill, `.claude/rules/ci.md`)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
STORE = (ROOT / ".github" / "workflows" / "store.yml").read_text(encoding="utf-8")
SECRETS = ("STORE_IDENTITY_NAME", "STORE_PUBLISHER", "STORE_PUBLISHER_DISPLAY_NAME")  # WL-116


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
    assert re.search(r"^permissions:\n  contents: read$", text, re.MULTILINE)
    assert text.count("runs-on:") == _count(text, "timeout-minutes: 10")
    assert text.count("actions/checkout@") == _count(text, "persist-credentials: false")
    setup_uv = text.count("astral-sh/setup-uv@")
    assert setup_uv == _count(text, "enable-cache: false") == _count(text, "require-checksums: true")
    assert text.count("actions/upload-artifact@") == _count(text, "retention-days: 3")
    assert "pull_request_target" not in text and "schedule:" not in text


def test_the_store_package_is_built_for_a_published_release_or_by_hand_only():
    """Every task tags a commit; only a release (or a manual run) spends Windows minutes on a package (WL-83)."""
    triggers = STORE[STORE.index("\non:\n") : STORE.index("\npermissions:")]
    assert triggers.split() == ["on:", "release:", "types:", "[published]", "workflow_dispatch:"]
    assert "runs-on: windows-latest" in STORE


def test_the_store_identity_comes_from_secrets_through_env_only():
    """Never written into the workflow or pasted into a script: the logs are public (rule 9)."""
    code = [line.split("#", 1)[0].strip() for line in STORE.splitlines()]  # comments may say "secrets"
    lines = [line for line in code if "secrets" in line]
    assert lines == [f"{name}: ${{{{ secrets.{name} }}}}" for name in SECRETS]
    pack = next(script for script in _scripts(STORE) if "make_msix.py" in script)
    for option, name in zip(("--identity-name", "--publisher", "--publisher-display-name"), SECRETS, strict=True):
        assert f'{option} "$env:{name}"' in pack


def test_the_store_build_runs_only_on_the_release_tag_of_its_version():
    """For a release and a manual run alike: a Store package of unreleased code must never exist (WL-83 audit)."""
    step = STORE[STORE.index("- name: The ref is the release tag of the package version") :]
    step = step[: step.index("\n      - ")]
    assert "if:" not in step  # every run, not only releases
    [script] = _scripts(step)
    # -cne: PowerShell's -ne ignores case, and V0.9.5 is not the tag v0.9.5
    assert 'if ($env:GITHUB_REF_TYPE -cne "tag" -or $env:GITHUB_REF_NAME -cne "v$version")' in script
    assert "exit 1" in script
    assert "if ($LASTEXITCODE) { exit $LASTEXITCODE }" in script  # a failed `uv version` isn't the last command
    assert STORE.index(step) < STORE.index("uv sync")  # before anything is installed or built


def test_the_store_build_installs_only_locked_code_on_uvs_own_python():
    """The build group, not the dev tools; uv's Python even when the runner has one; the project built offline, so
    no unlocked build backend is downloaded into the package (as release.yml)."""
    syncs = [script for script in _scripts(STORE) if script.startswith("uv sync")]
    base = "uv sync --locked --managed-python --no-default-groups --group build"
    assert syncs == [f"{base} --no-install-project", f"{base} --offline"]
    runs = [script.strip() for script in _scripts(STORE) if "uv run" in script]
    assert len(runs) == 2 and all(run.startswith("uv run --no-sync ") for run in runs)  # no sync back to dev tools


def test_the_store_build_ships_only_the_package():
    assert 'path: ${{ runner.temp }}/msix/*.msix' in STORE  # not the layout, the strings or PyInstaller's work
    assert "--distpath \"$env:RUNNER_TEMP/dist\"" in STORE  # built outside the checkout

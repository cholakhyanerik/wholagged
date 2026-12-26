"""One short text of rules for both agents, its details in .claude/rules/, and one setup (CLAUDE.md rule 17, WL-163).

Claude Code reads CLAUDE.md, Gemini in Antigravity AGENTS.md and GEMINI.md; everything else lies in `.claude/`, and
`.agents/` points there. What breaks this breaks silently in both programs: a rules file without `paths:` loads into
every session, one without `trigger:` is thrown away, the end of a long file never arrives, and a file in the wrong place
is seen by one agent only.
"""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).parents[1]
CLAUDE_MD = ROOT / "CLAUDE.md"
RULE_FILES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
RULES = sorted((ROOT / ".claude" / "rules").glob("*.md"))
AGENTS = sorted((ROOT / ".claude" / "agents").glob("*.md"))
SKILLS = sorted((ROOT / ".claude" / "skills").glob("*/SKILL.md"))
MAX_LINES = 400  # the owner's limit (rule 17)
MAX_BYTES = 24_000  # Antigravity cuts a rule file or a preloaded skill here and drops the rest
MAX_RULE_CHARS = 40_000  # Claude Code gives a 200K session only the first 40,000 characters of an on-demand file
MAX_READ_BYTES, MAX_READ_LINES = 45 * 1024, 800  # one read of a file in Antigravity


@functools.cache
def repo_files() -> tuple[PurePosixPath, ...]:
    """Tracked and new, not ignored, files: what CI's checkout holds once the task is committed."""
    git = shutil.which("git")
    assert git, "git is needed to list the repo's files"
    out = subprocess.run(  # noqa: S603 - fixed argv, no user input
        [git, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    return tuple(PurePosixPath(name) for name in out.split("\0") if name and (ROOT / name).is_file())


@dataclass
class Header:
    """The frontmatter of a file, read strictly: only the YAML forms both programs are known to take."""

    fields: dict[str, str]
    lists: dict[str, list[str]]


def header(text: str) -> Header:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "no frontmatter: the file must start with a `---` line (no BOM, no empty line before it)"
    found = Header({}, {})
    items: list[str] | None = None
    for line in match[1].split("\n"):
        if item := re.fullmatch(r"  - (.+)", line):
            assert items is not None, f"a list item without a name: {line!r}"
            items.append(_scalar(item[1]))
            continue
        field = re.fullmatch(r"([\w-]+):(?: (.+))?", line)
        assert field, f"not a plain `name: value` line: {line!r}"
        assert field[1] not in found.fields | found.lists, f"`{field[1]}` twice"
        items = None
        if field[2] is None:
            items = found.lists[field[1]] = []
        else:
            found.fields[field[1]] = _scalar(field[2])
    return found


def _scalar(text: str) -> str:
    """A YAML value: in double quotes without a quote or a backslash inside, or plain without what YAML would read as
    more than text (`: ` starts a map, ` #` a comment, a leading `*` or `{` an alias or a map)."""
    if quoted := re.fullmatch(r'"([^"\\]*)"', text):
        return quoted[1]
    assert re.match(r"[\w./~]", text) and ": " not in text and " #" not in text, f"quote this value: {text!r}"
    return text


def test_the_header_reader_is_strict():
    read = header('---\npaths:\n  - "src/**/*.py"\n  - tests/**\nname: x\n---\n# Title\n---\n')
    assert read == Header({"name": "x"}, {"paths": ["src/**/*.py", "tests/**"]})
    for bad in ("# Title\n", "\n---\nname: x\n---\n", "\ufeff---\nname: x\n---\n", "---\nname: x: y\n---\n",
                "---\nname: *x\n---\n", '---\nname: "a "b""\n---\n', "---\n  - x\n---\n", "---\nname: x\nname: y\n---\n",
                "---\npaths:\n- x\n---\n", "---\nname: x\n"):
        with pytest.raises(AssertionError):
            header(bad)


# --- The rule files --------------------------------------------------------------------------------------------------
def test_the_three_rule_files_are_one_text():
    texts = {name: (ROOT / name).read_text(encoding="utf-8") for name in RULE_FILES}
    differ = [name for name in RULE_FILES[1:] if texts[name] != texts["CLAUDE.md"]]
    assert not differ, (f"{differ} differ from CLAUDE.md. See `git diff`, then copy the right one over the others: "
                        "uv run --no-project python .claude/hooks/post_edit_lint.py --sync <file>")


@pytest.mark.parametrize("name", RULE_FILES)
def test_a_rule_file_is_short(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    lines = len(text.splitlines())
    assert lines <= MAX_LINES, f"{name} has {lines} lines (limit {MAX_LINES}): move details to .claude/rules/"
    size = len(text.encode()) + lines  # as git checks it out on Windows, with CRLF
    assert size < MAX_BYTES, f"{name} has {size} bytes: Antigravity drops everything after {MAX_BYTES}"


def test_the_rule_files_import_nothing():
    """Both programs load an import at startup: `@path` for Claude Code, `@[label](path)` for Antigravity. Neither
    reads them inside code."""
    text = re.sub(r"```.*?```", "", CLAUDE_MD.read_text(encoding="utf-8"), flags=re.DOTALL)
    text = re.sub(r"`[^`\n]*`", "", text)
    assert not re.findall(r"(?<!\S)@[\w~./\\-]+|@\[[^\]]*\]\(", text), "an @import loads at startup: use .claude/rules/"


def test_the_owners_rules_keep_their_numbers_and_reasons():
    """The owner's list has 19 rules with the same numbers in every project; each says what and why."""
    text = CLAUDE_MD.read_text(encoding="utf-8")
    section = re.search(r"(?ms)^## The owner's rules.*?$(.*?)^## ", text)
    assert section
    rules = re.split(r"(?m)^(?=\d+\. \*\*)", section[1])[1:]
    assert [int(rule.split(".", 1)[0]) for rule in rules] == list(range(1, 20))
    assert not [rule.split("\n", 1)[0] for rule in rules if "*Why:*" not in rule]


def test_git_keeps_the_line_ends_both_agents_were_checked_with():
    """With core.autocrlf git writes CRLF on Windows; a header nobody has tried that way could be thrown away silently."""
    git = shutil.which("git")
    names = [f.as_posix() for f in repo_files() if f.parts[0] in (".claude", ".agents", *RULE_FILES)]
    out = subprocess.run(  # noqa: S603 - fixed argv, the repo's own names
        [git, "check-attr", "-z", "eol", "--stdin"], cwd=ROOT, input="\0".join(names).encode(), capture_output=True,
        check=True,
    ).stdout.decode().split("\0")
    found = dict(zip(out[0::3], out[2::3], strict=False))  # name, attribute, value, and so on
    assert found == dict.fromkeys(names, "lf") and len(names) > 30


def test_rules_are_nowhere_that_only_one_agent_reads():
    names = {f.as_posix() for f in repo_files()}
    assert {name for name in names if PurePosixPath(name).name.casefold() in {f.casefold() for f in RULE_FILES}} == set(
        RULE_FILES), "a CLAUDE.md, AGENTS.md or GEMINI.md elsewhere reaches one agent only: use .claude/rules/"
    ours = {f".agents/{name}" for name in ("hooks.json", "guard-off.json", "rules.json", "skills.json")}
    ours |= {f".agents/agents/{agent.name}" for agent in AGENTS}
    beside = {name for name in names if re.match(r"(?i)[._]agents?/", name)}
    assert beside == ours, "rules and skills live in .claude/, a subagent there gets a twin in .agents/agents/"


# --- .claude/rules/ --------------------------------------------------------------------------------------------------
def test_rules_files_lie_directly_in_the_folder():
    assert RULES
    nested = [f for f in repo_files() if f.is_relative_to(".claude/rules") and len(f.parts) != 3]
    assert not nested, "Antigravity looks one folder deep"
    assert json.loads((ROOT / ".agents" / "rules.json").read_text(encoding="utf-8")) == {
        "entries": [{"path": ".claude/rules"}],
    }


@pytest.mark.parametrize("rule", RULES, ids=lambda p: p.name)
def test_a_rules_file_reaches_both_agents_only_when_needed(rule):
    text = rule.read_text(encoding="utf-8")
    head = header(text)
    assert set(head.lists) == {"paths"} and set(head.fields) == {"trigger", "description"}
    assert head.lists["paths"], "without `paths:` Claude Code loads the file in every session"
    for pattern in head.lists["paths"]:
        assert "{" not in pattern, f"write `{pattern}` out as separate globs"
        assert any(f.full_match(pattern) for f in repo_files()), f"`{pattern}` matches no file"
    assert head.fields["trigger"] == "model_decision", "Antigravity drops a file without a valid trigger"
    assert "Read before" in head.fields["description"], "Gemini decides by the description: name what the file covers"
    assert 60 <= len(head.fields["description"]) <= 400


@pytest.mark.parametrize("rule", RULES, ids=lambda p: p.name)
def test_a_rules_file_arrives_whole(rule):
    text = rule.read_text(encoding="utf-8")
    lines = text.count("\n")
    assert len(text) + lines <= MAX_RULE_CHARS, "Claude Code cuts the end off in a 200K session: split the file"
    assert len(text.encode()) + lines <= MAX_READ_BYTES and lines <= MAX_READ_LINES, "more than one read for Gemini"


@pytest.mark.parametrize("rule", RULES, ids=lambda p: p.name)
def test_a_rules_file_is_listed_in_claude_md(rule):
    row = f"| `{rule.name}` |"
    assert row in CLAUDE_MD.read_text(encoding="utf-8"), f"add {rule.name} to CLAUDE.md's last table"


def test_every_named_rules_file_exists():
    """A file split or renamed leaves its old name in the rules, skills and agents."""
    known = {rule.name for rule in RULES} | {agent.name for agent in AGENTS}
    pages = [CLAUDE_MD, *RULES, *AGENTS, *SKILLS]
    named = {(page.name, name) for page in pages
             for name in re.findall(r"`(?:\.claude/rules/)?([a-z][a-z-]*\.md)`", page.read_text(encoding="utf-8"))}
    other = {"en-us.md", "hy-am.md", "ru-ru.md"}  # the Store listing's
    assert not {(page, name) for page, name in named if name not in known | other}


# --- Skills and subagents --------------------------------------------------------------------------------------------
def test_both_agents_read_the_same_skills():
    assert SKILLS
    assert json.loads((ROOT / ".agents" / "skills.json").read_text(encoding="utf-8")) == {
        "entries": [{"path": ".claude/skills"}],
    }


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.parent.name)
def test_a_skill_fits_both_agents(skill):
    text = skill.read_text(encoding="utf-8")
    fields = header(text).fields
    assert fields["name"] == skill.parent.name
    assert 0 < len(fields["description"]) <= 1024
    assert len(text.encode()) + text.count("\n") < MAX_BYTES
    assert not re.search(r"\$(?:ARGUMENTS|\d)", text), "only Claude Code fills a placeholder in"


# Antigravity's names for the tools Claude Code's subagents have (antigravity.google/docs/hooks, "Supported tools"): an
# unknown name can hang the subagent.
TWIN_TOOLS = {"Read": "read_file", "Grep": "run_command", "Glob": "run_command", "Bash": "run_command",
              "Edit": "edit_file", "Write": "write_file"}


@pytest.mark.parametrize("agent", AGENTS, ids=lambda p: p.stem)
def test_a_subagent_has_its_twin_for_gemini(agent):
    ours = header(agent.read_text(encoding="utf-8")).fields
    text = (ROOT / ".agents" / "agents" / agent.name).read_text(encoding="utf-8")
    twin = header(text)
    assert ours["name"] == agent.stem and ours["model"] == "inherit" and "effort" not in ours  # rule 13
    assert twin.fields == {"name": ours["name"], "description": ours["description"], "model": "inherit",
                           "mainAgent": "false", "subagent": "true"}
    tools = {TWIN_TOOLS[tool] for tool in ours["tools"].split(", ")}
    assert set(twin.lists) == {"tools"} and sorted(twin.lists["tools"]) == sorted(tools | {"send_message"})
    assert f"`.claude/agents/{agent.name}`" in text, "the twin points at the original"

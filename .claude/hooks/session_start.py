"""SessionStart hook: what needs attention before work starts (CLAUDE.md rules 1, 2, 5, 8, 9, 11, 17).

Prints a short plain-text status that Claude Code adds to the session context:
system Python vs the project pin, outdated dependencies (the website's Wrangler too), the uv build backend
range, leftovers from the last session, the last CI run, GitHub's release settings, the size of CLAUDE.md
and the next tasks.
It never fails the session: every probe has a timeout and degrades to a note.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLAUDE_MD_TARGET_LINES = 200  # rule 17's soft target; tests/test_claude_md.py enforces the hard limit


def run(*args: str, timeout: float = 20) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return -1, f"{type(exc).__name__}"
    return proc.returncode, proc.stdout.strip()


def ver(text: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", text)[:3])


def python_status() -> str:
    pin = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
    code, out = run("uv", "python", "list", "--only-installed", "--output-format", "json")
    if code != 0:
        return f"Python: project pin {pin}; could not list installed interpreters ({out[:80]})"
    system = []
    for item in json.loads(out or "[]"):
        path = item.get("path") or ""
        parts = item.get("version_parts") or {}
        if item.get("implementation") != "cpython" or item.get("variant") != "default":
            continue
        if not re.fullmatch(r"[\d.]+", item.get("version", "")) or str(ROOT).lower() in path.lower():
            continue  # pre-releases and the project's own .venv
        system.append((parts.get("major", 0), parts.get("minor", 0), parts.get("patch", 0)))
    if not system:
        return f"Python: project pin {pin}; no system CPython found"
    newest = max(system)
    newest_s = ".".join(map(str, newest))
    if newest[:2] > ver(pin)[:2]:
        return f"ACTION (rule 1): system Python {newest_s} is newer than the project pin {pin}. Run /update-deps."
    return f"Python: system {newest_s}, project {pin} - OK"


def deps_status() -> str:
    code, out = run("uv", "tree", "--outdated", "--depth", "1", "--frozen", "--all-groups", timeout=30)  # build too
    if code != 0:
        return "Dependencies: could not check (offline?)"
    outdated = [re.sub(r"^[\s│├└─]+", "", line) for line in out.splitlines() if "(latest:" in line]
    if outdated:
        return "ACTION (rule 2): outdated dependencies: " + "; ".join(outdated) + ". Run /update-deps."
    return "Dependencies: up to date"


WRANGLER_LATEST_URL = "https://registry.npmjs.org/wrangler/latest"


def web_deps_status() -> str:
    """The website's one tool: `web/package.json` pins Wrangler exactly; npm's newest is one small JSON."""
    package = ROOT / "web" / "package.json"
    if not package.exists():
        return ""
    pinned = json.loads(package.read_text(encoding="utf-8")).get("devDependencies", {}).get("wrangler", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+", pinned):
        return f"ACTION (rule 2): web/package.json should pin wrangler exactly, not {pinned!r}. Run /update-deps."
    try:
        with urllib.request.urlopen(WRANGLER_LATEST_URL, timeout=10) as resp:
            latest = str(json.loads(resp.read(1_000_000)).get("version", ""))  # a few kB; never read unbounded
    except (OSError, ValueError, AttributeError):
        return "Web dependencies: could not check (offline?)"
    if re.fullmatch(r"\d+\.\d+\.\d+", latest) and ver(latest) > ver(pinned):
        return f"ACTION (rule 2): the website's wrangler {pinned} is behind {latest} (web/). Run /update-deps."
    return ""


def build_backend_status() -> str:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    req = next((r for r in pyproject.get("build-system", {}).get("requires", []) if r.startswith("uv_build")), "")
    upper = re.search(r"<\s*([\d.]+)", req)
    code, out = run("uv", "--version")
    if code != 0 or not upper:
        return ""
    uv_v = ver(out)
    if uv_v >= ver(upper.group(1)):
        return f"ACTION (rule 2): uv {'.'.join(map(str, uv_v))} is past the build backend range `{req}`. Run /update-deps."
    return ""


def git_status() -> str:
    _, dirty = run("git", "status", "--porcelain", "--untracked-files=all")
    code, ahead = run("git", "rev-list", "--count", "@{u}..HEAD")
    notes = []
    if dirty:
        notes.append(f"{len(dirty.splitlines())} uncommitted file(s) left from an earlier session")
    if code == 0 and ahead not in ("", "0"):
        notes.append(f"{ahead} unpushed commit(s)")
    return ("ACTION (rule 8): " + ", ".join(notes) + ". Finish or commit them first.") if notes else "Git: clean"


def ci_status() -> str:
    code, out = run(
        "gh", "run", "list", "--limit", "1", "--json", "status,conclusion,workflowName,headBranch", timeout=15
    )
    if code != 0 or not out or out == "[]":
        return ""
    last = json.loads(out)[0]
    if last.get("conclusion") in ("failure", "timed_out", "startup_failure"):
        return f"ACTION: the last CI run ({last.get('workflowName')}, {last.get('headBranch')}) failed. Fix it first."
    return f"CI: last run {last.get('conclusion') or last.get('status')}"


REPO_API = "repos/cholakhyanerik/wholagged"  # fixed, as in .claude/rules/ci.md: GH_REPO or a remote can't redirect it
RELEASE_ENVIRONMENTS = ("pypi", "store")  # only `v*` tags may deploy to them (.claude/rules/ci.md)
SECRET_STORES = ("actions", "dependabot", "agents", "codespaces")  # every place a repository secret can live
TAG_RULESET = "release-tags"
TAG_RULES = {"creation", "update", "deletion", "non_fast_forward"}
ADMIN_BYPASS = [(5, "RepositoryRole", "always")]  # (actor_id, actor_type, bypass_mode)
GONE = "gone"  # gh's answer was a 404


def gh_api(endpoint: str) -> object:
    """The parsed answer; GONE for a 404; None when gh gives none (offline, not signed in, a timeout)."""
    code, out = run("gh", "api", f"{REPO_API}/{endpoint}" if endpoint else REPO_API, timeout=10)
    try:
        answer = json.loads(out)
    except ValueError:
        return None
    if code == 0:
        return answer
    return GONE if isinstance(answer, dict) and str(answer.get("status")) == "404" else None


def release_drift(answers: dict[str, object]) -> tuple[list[str], list[str]]:
    """What differs from the WL-118 release settings, and what couldn't be read, one short phrase each. `answers`
    maps an endpoint (as `release_settings_status()` asks for it) to `gh_api()`'s answer; TAG_RULESET to the
    ruleset's, GONE when the list doesn't hold it. Only the fields the settings set are compared."""
    drift: list[str] = []
    unread: list[str] = []
    for store in SECRET_STORES:
        listing = answers.get(f"{store}/secrets?per_page=100")
        if not isinstance(listing, dict):
            unread.append(f"the {store} secrets")
            continue
        names = [str(s.get("name", "")) for s in listing.get("secrets", [])]
        if listing.get("total_count", 0) > len(names):
            unread.append(f"the {store} secrets past the first {len(names)}")
        if stray := sorted(name for name in names if name.upper().startswith("STORE_")):
            drift.append(f"{store} secret(s) {', '.join(stray)} exist: delete them, environment `store` holds its own")
    listing = answers.get("environments?per_page=100")
    if isinstance(listing, dict):
        if extra := sorted({str(e.get("name")) for e in listing.get("environments", [])} - set(RELEASE_ENVIRONMENTS)):
            drift.append(f"environment(s) {', '.join(extra)} aren't checked: give each one `v*` tag rule and add it to "
                         "RELEASE_ENVIRONMENTS, or delete it")
    else:
        unread.append("the environments list")
    for env in RELEASE_ENVIRONMENTS:
        settings = answers.get(f"environments/{env}")
        policies = answers.get(f"environments/{env}/deployment-branch-policies")
        if settings is GONE:
            drift.append(f"environment `{env}` is gone")
            continue
        if not isinstance(settings, dict):
            unread.append(f"environment `{env}`")
        else:
            policy = settings.get("deployment_branch_policy") or {}
            if policy.get("custom_branch_policies") is not True or policy.get("protected_branches") is not False:
                drift.append(f"environment `{env}` no longer deploys from its own tag rule only")
        if not isinstance(policies, dict):
            unread.append(f"environment `{env}`'s deployment rules")
        elif (rules := [(p.get("name"), p.get("type")) for p in policies.get("branch_policies", [])]) != [("v*", "tag")]:
            drift.append(f"environment `{env}`'s deployment rules are {rules}, not one `v*` tag rule")
    ruleset = answers.get(TAG_RULESET)
    if ruleset is GONE:
        drift.append(f"ruleset `{TAG_RULESET}` is gone")
    elif not isinstance(ruleset, dict) or "bypass_actors" not in ruleset:  # only an admin sees who may bypass
        unread.append(f"ruleset `{TAG_RULESET}`")
    else:
        ref_name = (ruleset.get("conditions") or {}).get("ref_name") or {}
        bypass = [(a.get("actor_id"), a.get("actor_type"), a.get("bypass_mode")) for a in ruleset["bypass_actors"]]
        checks = {
            "not active": ruleset.get("enforcement") != "active",
            "not on tags `refs/tags/v*`": ruleset.get("target") != "tag"
            or ref_name.get("include") != ["refs/tags/v*"] or bool(ref_name.get("exclude")),
            "missing a rule": not TAG_RULES <= {r.get("type") for r in ruleset.get("rules", [])},
            "bypassed by more than the admin role": bypass != ADMIN_BYPASS,
        }
        drift += [f"ruleset `{TAG_RULESET}` {what}" for what, failed in checks.items() if failed]
    return drift, unread


def release_settings_status() -> str:
    """CLAUDE.md rule 9: the settings that keep the release secrets on `v*` tags (WL-118) live on GitHub, where no
    test sees them; this notices a `gh secret set STORE_…` without `--env store` or a loosened policy or ruleset.
    Only an admin can read them all, so anyone else gets a note, never an ACTION."""
    endpoints = ["", "environments?per_page=100", "rulesets?per_page=100"]
    endpoints += [f"{store}/secrets?per_page=100" for store in SECRET_STORES]
    endpoints += [f"environments/{env}{tail}" for env in RELEASE_ENVIRONMENTS
                  for tail in ("", "/deployment-branch-policies")]
    with ThreadPoolExecutor(max_workers=len(endpoints)) as pool:
        answers = dict(zip(endpoints, pool.map(gh_api, endpoints), strict=True))
    repo = answers[""]
    if not isinstance(repo, dict):
        return "Release settings: could not check (offline, or gh not signed in?)"
    if (repo.get("permissions") or {}).get("admin") is not True:
        return "Release settings: not checked (reading them needs admin rights on the repository)"
    listed = answers["rulesets?per_page=100"]
    if isinstance(listed, list):
        found = [r.get("id") for r in listed if r.get("name") == TAG_RULESET]
        if found and isinstance(found[0], int):
            answers[TAG_RULESET] = gh_api(f"rulesets/{found[0]}")
        elif len(listed) < 100:  # a full page may hold more
            answers[TAG_RULESET] = GONE
    drift, unread = release_drift(answers)
    note = f" Could not read {', '.join(unread)}." if unread else ""
    if drift:
        return ("ACTION (rule 9): the release settings drifted: " + "; ".join(drift)
                + ". Restore them as .claude/rules/ci.md says." + note)
    if unread:
        return f"Release settings: could not read {', '.join(unread)}; the rest is as it should be"
    return "Release settings: OK"


def private_guard_status() -> str:
    path = Path(os.environ.get("WHOLAGGED_PRIVATE_PATTERNS") or Path.home() / ".claude" / "private-patterns.txt")
    try:
        entries = [s for line in path.read_text(encoding="utf-8").splitlines()
                   if (s := line.strip()) and not s.startswith("#")]
    except OSError:
        entries = []
    if not entries:
        return (f"ACTION (security): {path} is missing or empty, so the guard can't block the owner's private "
                "details. Recreate it from the private memory notes (one literal per line), outside the repo.")
    return ""


def claude_md_status() -> str:
    lines = len((ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines())
    if lines > CLAUDE_MD_TARGET_LINES:
        return (f"ACTION (rule 17): CLAUDE.md has {lines} lines (aim for ~{CLAUDE_MD_TARGET_LINES}; "
                "tests/test_claude_md.py enforces the hard limit). Move details to path-scoped .claude/rules/ files.")
    return ""


def tasks_status() -> str:
    path = ROOT / "TASKS.md"
    if not path.exists():
        return "ACTION (rule 5): TASKS.md is missing. Create it."
    lanes: dict[str, list[str]] = {}
    lane = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            lane = line[3:].strip()
        elif line.startswith("### ") and lane:
            lanes.setdefault(lane, []).append(line[4:].strip())
    doing = next((v for k, v in lanes.items() if k.lower().startswith("in progress")), [])
    todo = next((v for k, v in lanes.items() if k.lower().startswith("to do")), [])
    backlog = next((v for k, v in lanes.items() if k.lower().startswith("backlog")), [])
    parts = []
    if doing:
        parts.append("in progress: " + " | ".join(doing))
    if todo:
        parts.append("next: " + " | ".join(todo[:3]))
    elif backlog:  # start-task pulls from the Backlog then, so the board isn't empty
        parts.append("To Do is empty, top of the Backlog (check depends on): " + " | ".join(backlog[:3]))
    return "Tasks: " + ("; ".join(parts) if parts else "board is empty, plan the next milestone")


def safe(probe: Callable[[], str]) -> str:
    try:
        return probe()
    except Exception as exc:  # noqa: BLE001 - a broken probe must not break the session
        return f"{probe.__name__}: failed ({type(exc).__name__})"


def main() -> int:
    lines = ["[wholagged session check - .claude/hooks/session_start.py]"]
    probes = (python_status, deps_status, web_deps_status, build_backend_status, git_status, ci_status,
              release_settings_status, private_guard_status, claude_md_status, tasks_status)
    # All at once: the network probes wait on uv, npm and GitHub, and one after another their timeouts could
    # add up past the hook's own limit, which would lose the whole status. The lines keep their order.
    with ThreadPoolExecutor(max_workers=len(probes)) as pool:
        lines += ["- " + line for line in pool.map(safe, probes) if line]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

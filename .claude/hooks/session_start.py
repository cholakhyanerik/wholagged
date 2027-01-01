"""SessionStart hook: what needs attention before work starts (CLAUDE.md rules 1, 2, 5, 8, 9, 11, 17).

Prints a short plain-text status that Claude Code adds to the session context (antigravity.py does it for Gemini):
system Python vs the project pin, outdated dependencies (the website's Wrangler too), the uv build backend
range, leftovers from the last session, the last CI run, GitHub's release and Actions settings, waiting private
vulnerability reports, the size of CLAUDE.md and whether AGENTS.md and GEMINI.md still say the same, and the next tasks.
It never fails the session: every probe has a timeout and degrades to a note.
"""

from __future__ import annotations

import ast
import contextlib
import json
import os
import re
import subprocess
import sys
import threading
import tomllib
import urllib.request
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLAUDE_MD_TARGET_LINES = 200  # rule 17's soft target; tests/test_claude_md.py enforces the hard limits
RULE_FILES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")  # one text for both agents; post_edit_lint.py copies an edited one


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


RELEASE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
FETCH_SECONDS = 10


def fetch_json(url: str, limit: int = 1_000_000) -> object:
    """A public JSON file; None when there is no answer, or none within `limit` bytes and FETCH_SECONDS. urlopen's own
    timeout counts anew for each address of the host (raw.githubusercontent.com has eight) and each read, which could
    outlast the hook's 60 s and lose the whole status; so a daemon thread reads, and is left behind when it is late."""
    answers: list[object] = []

    def read() -> None:
        with (contextlib.suppress(OSError, ValueError, HTTPException),
              urllib.request.urlopen(url, timeout=FETCH_SECONDS) as resp):  # noqa: S310 - only the fixed https URLs below
            answers.append(json.loads(resp.read(limit)))

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reader.join(FETCH_SECONDS)
    return answers[0] if answers else None


WRANGLER_LATEST_URL = "https://registry.npmjs.org/wrangler/latest"


def web_deps_status() -> str:
    """The website's one tool: `web/package.json` pins Wrangler exactly; npm's newest is one small JSON."""
    package = ROOT / "web" / "package.json"
    if not package.exists():
        return ""
    pinned = json.loads(package.read_text(encoding="utf-8")).get("devDependencies", {}).get("wrangler", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+", pinned):
        return f"ACTION (rule 2): web/package.json should pin wrangler exactly, not {pinned!r}. Run /update-deps."
    answer = fetch_json(WRANGLER_LATEST_URL)
    if not isinstance(answer, dict):
        return "Web dependencies: could not check (offline?)"
    latest = str(answer.get("version", ""))
    if re.fullmatch(r"\d+\.\d+\.\d+", latest) and ver(latest) > ver(pinned):
        return f"ACTION (rule 2): the website's wrangler {pinned} is behind {latest} (web/). Run /update-deps."
    return ""


# CI installs the newest uv in the checksum list of its pinned setup-uv (`version: latest-known`), and its offline
# builds need that uv inside the `uv_build` range: the range follows CI's uv, not the local one (update-deps).
SETUP_UV_PIN = re.compile(r"uses:[ \t]*astral-sh/setup-uv@([0-9a-f]{40})[ \t]+#[ \t]*(v[0-9]+\.[0-9]+\.[0-9]+)\b")
SETUP_UV_LATEST_URL = "https://api.github.com/repos/astral-sh/setup-uv/releases/latest"
CHECKSUMS_URL = "https://raw.githubusercontent.com/astral-sh/setup-uv/{}/src/download/checksum/known-checksums.json"
CHECKSUMS_LIMIT = 5_000_000  # bytes; about 600 kB with uv 0.13.12, some 3 kB more with each uv


def ci_uv_held_below(upper: tuple[int, ...]) -> str:
    """CI's uv, when it is still below `upper` and no newer setup-uv is out (as far as GitHub answers), so the range
    has to stay; "" when the range can move, or when the pin or its list can't be read."""
    pins = {pin for path in (ROOT / ".github" / "workflows").glob("*.yml")
            for pin in SETUP_UV_PIN.findall(path.read_text(encoding="utf-8"))}
    if len(pins) != 1:
        return ""
    [(sha, tag)] = pins
    listed = fetch_json(CHECKSUMS_URL.format(sha), CHECKSUMS_LIMIT)
    names = [key.rpartition("-")[2] for key in listed] if isinstance(listed, dict) else []  # "x86_64-…-msvc-0.13.12"
    newest = max((ver(name) for name in names if RELEASE.fullmatch(name)), default=None)
    if newest is None or newest >= upper:
        return ""
    release = fetch_json(SETUP_UV_LATEST_URL)
    latest = str(release.get("tag_name", "")) if isinstance(release, dict) else ""
    if RELEASE.fullmatch(latest.removeprefix("v")) and ver(latest) > ver(tag):
        return ""
    return ".".join(map(str, newest))


def build_backend_status() -> str:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    req = next((r for r in pyproject.get("build-system", {}).get("requires", []) if r.startswith("uv_build")), "")
    upper = re.search(r"<\s*([\d.]+)", req)
    code, out = run("uv", "--version")
    if code != 0 or not upper:
        return ""
    uv_v = ver(out)
    if uv_v < ver(upper.group(1)):
        return ""
    uv = ".".join(map(str, uv_v))
    if ci_uv := ci_uv_held_below(ver(upper.group(1))):
        return f"Build backend: `{req}` stays with uv {uv} here: CI's uv is {ci_uv}, the newest its setup-uv knows"
    return f"ACTION (rule 2): uv {uv} is past the build backend range `{req}`. Run /update-deps."


def git_status() -> str:
    _, dirty = run("git", "status", "--porcelain", "--untracked-files=all")
    code, ahead = run("git", "rev-list", "--count", "@{u}..HEAD")
    notes = []
    if dirty:
        notes.append(f"{len(dirty.splitlines())} uncommitted file(s) left from an earlier session")
    if code == 0 and ahead not in ("", "0"):
        notes.append(f"{ahead} unpushed commit(s)")
    return ("ACTION (rule 8): " + ", ".join(notes) + ". Finish or commit them first.") if notes else "Git: clean"


# The workflows' events that only people with write access start; `pull_request` is left out, since a fork's runs its
# own workflow file, whose author chose the run's name and the branch's (WL-141 audit). Filtered by GitHub, so a fork's
# many runs can't push the repo's own out of the page either.
OWN_EVENTS = ("push", "release", "workflow_dispatch")


def ci_status() -> str:
    """The newest run of the repo's own: one per event in OWN_EVENTS, in parallel, and the newest of them. A run whose
    `head_repository` isn't the repo is skipped as well, so no stranger's text reaches the session."""
    endpoints = [f"actions/runs?event={event}&per_page=1" for event in OWN_EVENTS]
    with ThreadPoolExecutor(max_workers=len(endpoints)) as pool:
        answers = list(pool.map(gh_api, endpoints))
    own = []
    for answer in answers:
        runs = answer.get("workflow_runs") if isinstance(answer, dict) else None
        own += [run_ for run_ in runs if isinstance(run_, dict) and isinstance(head := run_.get("head_repository"), dict)
                and str(head.get("full_name")).lower() == REPO] if isinstance(runs, list) else []
    if not own:
        return ""
    last = max(own, key=lambda run_: str(run_.get("created_at")))  # ISO 8601 in UTC: text order is time order
    if last.get("conclusion") in ("failure", "timed_out", "startup_failure"):
        run_of = _listed([str(last.get("name")), str(last.get("head_branch"))])
        return f"ACTION: the last CI run ({run_of}) failed. Fix it first."
    return f"CI: last run {_listed([str(last.get('conclusion') or last.get('status'))])}"


def dependabot_status() -> str:
    """Dependabot's pull request with newer GitHub Actions (`.github/dependabot.yml`), which waits until someone looks. Only
    that there is one: whoever opens a pull request writes its title."""
    pulls = gh_api("issues?creator=dependabot%5Bbot%5D&state=open&per_page=1")  # GitHub filters: others can't push it off
    authors = [pull.get("user") for pull in pulls if isinstance(pull, dict)] if isinstance(pulls, list) else []
    if not any(isinstance(author, dict) and author.get("login") == "dependabot[bot]" for author in authors):
        return ""
    return ("ACTION (rule 2): Dependabot has an open pull request. Never merge it as it is: update-deps, section 3, says how "
            "to take its pins over.")


REPO = "cholakhyanerik/wholagged"  # lower case, as compared
REPO_API = f"repos/{REPO}"  # fixed, as in .claude/rules/ci.md: GH_REPO or a remote can't redirect it
RELEASE_ENVIRONMENTS = ("pypi", "store", "store-submit")  # only `v*` tags may deploy to them (.claude/rules/ci.md)
SECRET_STORES = ("actions", "dependabot", "agents", "codespaces")  # every place a repository secret can live
TAG_RULESET = "release-tags"
TAG_RULES = {"creation", "update", "deletion", "non_fast_forward"}
ADMIN_BYPASS = [(5, "RepositoryRole", "always")]  # (actor_id, actor_type, bypass_mode)
GONE = "gone"  # gh's answer was a 404


def gh_api(endpoint: str) -> object:
    """The parsed answer; {} for a 204 (no body, as `vulnerability-alerts` says "on"); GONE for a 404; None when gh
    gives none (offline, not signed in, a timeout)."""
    code, out = run("gh", "api", f"{REPO_API}/{endpoint}" if endpoint else REPO_API, timeout=10)
    if code == 0 and not out:
        return {}
    try:
        answer = json.loads(out)
    except ValueError:
        return None
    if code == 0:
        return answer
    return GONE if isinstance(answer, dict) and str(answer.get("status")) == "404" else None


def release_drift(answers: dict[str, object]) -> tuple[list[str], list[str]]:
    """What differs from the WL-118 release settings, and what couldn't be read, one short phrase each. `answers`
    maps an endpoint (as `repo_settings_status()` asks for it) to `gh_api()`'s answer; TAG_RULESET to the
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
            drift.append(f"{store} secret(s) {_listed(stray)} exist: delete them, environment `store` holds its own")
    listing = answers.get("environments?per_page=100")
    if isinstance(listing, dict):
        if extra := {str(e.get("name")) for e in listing.get("environments", [])} - set(RELEASE_ENVIRONMENTS):
            # Counted, never named: a job that names a missing environment makes it, a fork's approved run too.
            drift.append(f"{len(extra)} environment(s) besides {', '.join(RELEASE_ENVIRONMENTS)} exist, unchecked: "
                         "give each one `v*` tag rule and add it to RELEASE_ENVIRONMENTS, or delete it")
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


# The repo's Actions settings (WL-5) and private vulnerability reporting (WL-93), as .claude/rules/ci.md lists them:
# endpoint → {field: the value it must have}.
ACTIONS_SETTINGS = {
    "actions/permissions": {"enabled": True, "allowed_actions": "selected", "sha_pinning_required": True},
    "actions/permissions/selected-actions": {"github_owned_allowed": False, "verified_allowed": False},
    "actions/permissions/fork-pr-contributor-approval": {"approval_policy": "all_external_contributors"},
    "actions/permissions/workflow": {
        "default_workflow_permissions": "read", "can_approve_pull_request_reviews": False,
    },
    "immutable-releases": {"enabled": True},  # off: `{"enabled": false}` today, or the 404 GitHub's docs describe
    "private-vulnerability-reporting": {"enabled": True},  # off: the form SECURITY.md links to is gone
}
ALLOW_LIST = "actions/permissions/selected-actions"
# What the allow-list may hold, fixed here rather than read from the repo, so a widened ALLOWED_ACTIONS can't make the
# hook ask for a wider setting: exact pins (`owner/repo[/path]@<40 hex>`, as test_workflows.py pins every `uses:`)
# and the one pattern Dependabot's Dependency Graph jobs need (ci.md).
EXACT_PIN = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", re.ASCII)
DEPENDABOT_PATTERN = "github/dependabot-action@*"
ALLOWED_ACTIONS_SOURCE = "tests/test_workflows.py"  # its ALLOWED_ACTIONS is the allow-list word for word
SOURCE_LIMIT = 256_000  # bytes; the file is about 15 kB
SCANNING = ("secret_scanning", "secret_scanning_push_protection")  # in the repo answer's `security_and_analysis`
ALERTS = "vulnerability-alerts"  # Dependabot alerts: a 204 when on, a 404 when off
# SECURITY.md's private reports (WL-141): `triage` is a report nobody has accepted yet, `draft` one accepted whose fix
# isn't published. GitHub answers an unknown state with an empty list, so the names are pinned by a test.
ADVISORY_STATES = ("triage", "draft")
ADVISORY_PAGE = 100  # GitHub's largest page; a full one may hold more


def advisories(state: str) -> str:
    return f"security-advisories?state={state}&per_page={ADVISORY_PAGE}"


def _listed(names: list[str], most: int = 10) -> str:
    """Names from GitHub or the repo, for the status line: a plain name as it is, anything else as a JSON string, so
    no newline or lookalike text can start a line of its own; at most `most`, then how many more."""
    shown = [name if re.fullmatch(r"[\w./@*:-]{1,200}", name, re.ASCII) else json.dumps(name[:200])
             for name in names[:most]]
    return ", ".join(shown) + (f" and {len(names) - most} more" if len(names) > most else "")


def _pin_ok(pattern: str) -> bool:
    return pattern == DEPENDABOT_PATTERN or EXACT_PIN.fullmatch(pattern) is not None


def _bindings(tree: ast.Module) -> Counter[str] | None:
    """How often each name is bound anywhere in the module (assignments, loop and `with` targets, `del`, imports,
    `def` / `class`, `global`, `except … as`, `match` captures, type parameters); None for `from … import *`."""
    names: Counter[str] = Counter()
    for node in ast.walk(tree):
        match node:
            case ast.Name(id=name, ctx=ast.Store() | ast.Del()):
                names[name] += 1
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
                names[name] += 1
            case ast.Global(names=bound) | ast.Nonlocal(names=bound):
                names.update(bound)
            case ast.alias(name="*"):
                return None  # binds names no reader can see
            case ast.alias(name=name, asname=asname):
                names[asname or name.partition(".")[0]] += 1
            case ast.ExceptHandler(name=str(name)) | ast.MatchAs(name=str(name)) | ast.MatchStar(name=str(name)):
                names[name] += 1
            case ast.MatchMapping(rest=str(name)) | ast.TypeVar(name=name) | ast.ParamSpec(name=name):
                names[name] += 1
            case ast.TypeVarTuple(name=name):
                names[name] += 1
    return names


def allowed_actions() -> list[str] | None:
    """ALLOWED_ACTIONS as `tests/test_workflows.py` sets it, read with `ast` (the hook runs no test code), so a pin
    bump still changes one list in the repo. Only a tuple or list of string literals or names of module-level strings
    (DEPENDABOT), each name bound once in the whole file, by a plain top-level `NAME = …`. Anything else (a second
    binding anywhere, `+=`, a call, an f-string, `*rest`) or a file that isn't a plain, small one gives None: a note,
    never a guess. `globals()`, `exec` and the like aren't modelled: the tests compare this with the imported list."""
    path = ROOT / ALLOWED_ACTIONS_SOURCE
    try:
        if path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as source:
            data = source.read(SOURCE_LIMIT + 1)
        if len(data) > SOURCE_LIMIT:
            return None
        tree = ast.parse(data.decode("utf-8-sig"))  # a BOM (PowerShell 5.1's writes) is no reason to give up
    except (OSError, SyntaxError, ValueError, MemoryError, RecursionError):  # deep nesting overflows the parser
        return None
    bound = _bindings(tree)
    if bound is None:
        return None
    plain: dict[str, ast.expr] = {}  # top-level `NAME = value` / `NAME: T = value` of names bound nowhere else
    for node in tree.body:
        match node:
            case ast.Assign(targets=[ast.Name(id=name)], value=value) | ast.AnnAssign(
                target=ast.Name(id=name), value=ast.expr() as value
            ) if bound[name] == 1:
                plain[name] = value
    value = plain.get("ALLOWED_ACTIONS")
    if not isinstance(value, ast.Tuple | ast.List):
        return None
    read = [text for item in value.elts if (text := _string(item, plain)) is not None]
    return read if len(read) == len(value.elts) else None  # one it can't read: never a guess


def _string(node: ast.expr | None, plain: dict[str, ast.expr]) -> str | None:
    """A string literal's text, or that of a plain name holding one; None for anything else."""
    if isinstance(node, ast.Name):
        node = plain.get(node.id)
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def actions_drift(answers: dict[str, object], allowed: list[str] | None) -> tuple[list[str], list[str]]:
    """What differs from ACTIONS_SETTINGS and the allow-list, and what couldn't be read, as `release_drift()` gives them.
    `allowed` is `allowed_actions()`. With Actions off, their permissions are judged by `enabled` alone (GitHub then
    leaves the other fields out); the allow-list exists only under `allowed_actions: selected` (else a 409). Any entry
    but an exact pin or DEPENDABOT_PATTERN is drift, on GitHub or in ALLOWED_ACTIONS, never a pin to add."""
    drift: list[str] = []
    unread: list[str] = []
    permissions = answers.get("actions/permissions")
    read = isinstance(permissions, dict)
    off = read and permissions.get("enabled") is not True
    for endpoint, expected in ACTIONS_SETTINGS.items():
        if endpoint == ALLOW_LIST and read and (off or permissions.get("allowed_actions") != "selected"):
            continue  # the permissions' own phrase says why
        answer = answers.get(endpoint)
        if answer is GONE and endpoint == "immutable-releases":
            drift.append("`immutable-releases` is off (a 404)")
            continue
        if not isinstance(answer, dict):
            unread.append(f"`{endpoint}`")
            continue
        if off and endpoint == "actions/permissions":
            expected = {"enabled": True}
        drift += [f"`{endpoint}` {field} is {json.dumps(answer.get(field))}, not {json.dumps(value)}"
                  for field, value in expected.items() if answer.get(field) != value]
        if endpoint != ALLOW_LIST:
            continue
        live = answer.get("patterns_allowed")
        live = {str(pattern) for pattern in live} if isinstance(live, list) else set()
        if wide := sorted(pattern for pattern in live if not _pin_ok(pattern)):
            drift.append(f"`{ALLOW_LIST}` allows {_listed(wide)}: not an exact pin")
        if allowed is None:
            unread.append(f"ALLOWED_ACTIONS in {ALLOWED_ACTIONS_SOURCE}")
            continue
        if loose := sorted({pattern for pattern in allowed if not _pin_ok(pattern)}):
            drift.append(f"ALLOWED_ACTIONS in {ALLOWED_ACTIONS_SOURCE} holds {_listed(loose)}: only exact pins and "
                         f"{DEPENDABOT_PATTERN} belong there")
        wanted = {pattern for pattern in allowed if _pin_ok(pattern)}
        if extra := sorted(live - wanted - set(wide)):  # word for word: an exact SHA (impostor commits, ci.md)
            drift.append(f"`{ALLOW_LIST}` allows {_listed(extra)}, which ALLOWED_ACTIONS doesn't list")
        if missing := sorted(wanted - live):
            drift.append(f"`{ALLOW_LIST}` lacks {_listed(missing)} from ALLOWED_ACTIONS")
    return drift, unread


def alerts_drift(answers: dict[str, object]) -> tuple[list[str], list[str]]:
    """Secret scanning and push protection (the repo answer's `security_and_analysis`, which only an admin gets) and
    Dependabot alerts, which CLAUDE.md rule 9 says are on; as `release_drift()` gives them."""
    drift: list[str] = []
    unread: list[str] = []
    repo = answers.get("")
    analysis = repo.get("security_and_analysis") if isinstance(repo, dict) else None
    if isinstance(analysis, dict):
        for key in SCANNING:
            status = entry.get("status") if isinstance(entry := analysis.get(key), dict) else None
            if status != "enabled":
                drift.append(f"`security_and_analysis` {key} is {json.dumps(status)}, not \"enabled\"")
    else:
        unread.append("`security_and_analysis`")
    alerts = answers.get(ALERTS)
    if alerts is GONE:
        drift.append(f"`{ALERTS}` are off (a 404): Dependabot alerts")
    elif not isinstance(alerts, dict):
        unread.append(f"`{ALERTS}`")
    return drift, unread


def advisories_waiting(answers: dict[str, object]) -> tuple[str, list[str]]:
    """An ACTION line when private vulnerability reports wait (WL-141), and what couldn't be read. Any GitHub user can
    write one, so only the length of each list is taken: no title, text or link of theirs reaches the session."""
    waiting: list[str] = []
    unread: list[str] = []
    for state in ADVISORY_STATES:
        listing = answers.get(advisories(state))
        if not isinstance(listing, list):
            unread.append(f"the `{state}` security advisories")
        elif listing:
            count = f"{ADVISORY_PAGE} or more" if len(listing) >= ADVISORY_PAGE else str(len(listing))
            waiting.append(f"{count} in `{state}`")
    if not waiting:
        return "", unread
    return ("ACTION (rule 9): private vulnerability reports are waiting (" + ", ".join(waiting) + "). Before the next "
            "epic, follow finish-task's \"A privately reported vulnerability\": fix and release a `triage` one; a "
            "`draft` whose fix is out waits only to be published."), unread


def repo_settings_status() -> str:
    """CLAUDE.md rule 9: the settings that keep the release secrets on `v*` tags (WL-118), limit what workflows may
    run (WL-5), scan for secrets and take private reports (WL-93) live on GitHub, where no test sees them; this
    notices a `gh secret set STORE_…` without `--env store`, a loosened policy or ruleset, or a setting clicked back.
    A second line follows when private reports wait (WL-141). Only an admin can read them all, so anyone else gets a
    note, never an ACTION."""
    endpoints = ["", "environments?per_page=100", "rulesets?per_page=100"]
    endpoints += [f"{store}/secrets?per_page=100" for store in SECRET_STORES]
    endpoints += [f"environments/{env}{tail}" for env in RELEASE_ENVIRONMENTS
                  for tail in ("", "/deployment-branch-policies")]
    endpoints += [*ACTIONS_SETTINGS, ALERTS, *map(advisories, ADVISORY_STATES)]
    with ThreadPoolExecutor(max_workers=len(endpoints)) as pool:  # one round of calls, then the ruleset's
        answers = dict(zip(endpoints, pool.map(gh_api, endpoints), strict=True))
    repo = answers[""]
    if not isinstance(repo, dict):
        return "Repo settings: could not check (offline, or gh not signed in?)"
    if (repo.get("permissions") or {}).get("admin") is not True:
        return "Repo settings: not checked (reading them needs admin rights on the repository)"
    # First, so that a crash in the settings' parsing below can't hide a waiting report.
    reports, reports_unread = advisories_waiting(answers)
    reports = "\n" + reports if reports else ""  # a line of its own: main() gives each line its "- "
    try:
        listed = answers["rulesets?per_page=100"]
        if isinstance(listed, list):
            found = [r.get("id") for r in listed if r.get("name") == TAG_RULESET]
            if found and isinstance(found[0], int):
                answers[TAG_RULESET] = gh_api(f"rulesets/{found[0]}")
            elif len(listed) < 100:  # a full page may hold more
                answers[TAG_RULESET] = GONE
        drift, unread = release_drift(answers)
        for more_drift, more_unread in (actions_drift(answers, allowed_actions()), alerts_drift(answers)):
            drift += more_drift
            unread += more_unread
    except Exception as exc:  # noqa: BLE001 - an answer of a shape GitHub never gave before: a note, and the reports
        note = f" Could not read {', '.join(reports_unread)}." if reports_unread else ""
        return f"Repo settings: could not judge them ({type(exc).__name__}).{note}" + reports
    unread += reports_unread
    note = f" Could not read {', '.join(unread)}." if unread else ""
    if drift:
        return ("ACTION (rule 9): the repo's settings drifted: " + "; ".join(drift)
                + ". Restore them as .claude/rules/ci.md says." + note + reports)
    if unread:
        return f"Repo settings: could not read {', '.join(unread)}; the rest is as it should be" + reports
    return "Repo settings: OK" + reports


def private_guard_status() -> str:
    path = Path(os.environ.get("WHOLAGGED_PRIVATE_PATTERNS") or Path.home() / ".claude" / "private-patterns.txt")
    try:
        entries = [s for line in path.read_text(encoding="utf-8").splitlines()
                   if (s := line.strip()) and not s.startswith("#")]
    except OSError:
        entries = []
    if not entries:
        return (f"ACTION (security): {path} is missing or empty, so the guard can't block the owner's private "
                "details. A new computer: copy it there from the owner's Drive, `dev/_claude/private-patterns.txt`. No copy: "
                "recreate it from the private memory notes (one literal per line), outside the repo.")
    return ""


def claude_md_status() -> str:
    """The three rule files as text, so line ends (git writes CRLF here) don't count; a missing one differs too."""
    texts = {name: path.read_text(encoding="utf-8", errors="replace") if (path := ROOT / name).is_file() else ""
             for name in RULE_FILES}
    notes: list[str] = []
    if len(set(texts.values())) > 1:
        notes.append("ACTION (rule 17): CLAUDE.md, AGENTS.md and GEMINI.md differ, but they are one text: the other agent "
                     "works by other rules. Look at `git diff`, then copy the right one over the others: "
                     "`uv run --no-project python .claude/hooks/post_edit_lint.py --sync <file>`.")
    lines = max(len(text.splitlines()) for text in texts.values())
    if lines > CLAUDE_MD_TARGET_LINES:
        notes.append(f"ACTION (rule 17): CLAUDE.md has {lines} lines (aim for ~{CLAUDE_MD_TARGET_LINES}; "
                     "tests/test_claude_md.py enforces the hard limit). Move details to path-scoped .claude/rules/ files.")
    return "\n".join(notes)


def tasks_status() -> str:
    path = ROOT / "TASKS.md"
    if not path.exists():
        return "ACTION (rule 5): TASKS.md is missing. Create it."
    lanes: dict[str, list[str]] = {}
    ideas = False
    lane = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            lane = line[3:].strip()
        elif line.startswith("### ") and lane:
            lanes.setdefault(lane, []).append(line[4:].strip())
        elif line.startswith("- ") and lane.lower().startswith("later"):
            ideas = True
    doing = next((v for k, v in lanes.items() if k.lower().startswith("in progress")), [])
    todo = next((v for k, v in lanes.items() if k.lower().startswith("to do")), [])
    parts = []
    if doing:
        parts.append("in progress: " + " | ".join(doing))
    if todo:
        parts.append("next: " + " | ".join(todo[:3]))
    elif ideas:  # start-task makes an epic of one then, so the board isn't empty
        parts.append("To Do is empty: turn the top idea of Later into an epic")
    return "Tasks: " + ("; ".join(parts) if parts else "board is empty, plan the next milestone")


def safe(probe: Callable[[], str]) -> str:
    try:
        return probe() or ""  # a bare `return` is no line
    except Exception as exc:  # noqa: BLE001 - a broken probe must not break the session
        return f"{getattr(probe, '__name__', 'a probe')}: failed ({type(exc).__name__})"


def main() -> int:
    # The hook runs in the repo, and Windows looks for a program in the current folder before PATH: a planted gh.exe
    # or git.exe would run as ours, unasked (WL-141 audit; the guard does the same).
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    lines = ["[wholagged session check - .claude/hooks/session_start.py]"]
    probes = (python_status, deps_status, web_deps_status, build_backend_status, git_status, ci_status,
              dependabot_status, repo_settings_status, private_guard_status, claude_md_status, tasks_status)
    # All at once: the network probes wait on uv, npm and GitHub, and one after another their timeouts could
    # add up past the hook's own limit, which would lose the whole status. The lines keep their order.
    with ThreadPoolExecutor(max_workers=len(probes)) as pool:  # a probe may give several lines, split at "\n" only
        lines += ["- " + line for status in pool.map(safe, probes) for line in status.split("\n") if line]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

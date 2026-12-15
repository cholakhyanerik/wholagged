"""PreToolUse guard (CLAUDE.md rules 4, 9 and uv only: never break or lose work).

Shell commands (Bash, PowerShell), including commands nested in `uv run`, `bash -c`,
`powershell -Command` and `cmd /c`. Blocked (exit code 2, the reason goes to Claude on stderr):
- pip / venv / poetry / conda and bare `python`: this project uses uv only;
- force / mirror / delete pushes, skipped git hooks, and commands that throw work away
  (`reset --hard`, `clean`, `checkout .`, `restore .`, `stash drop|clear`, `branch -D`);
- recursive deletes of a root, the home folder, the repo, `.git` or a folder that holds them;
- running a download directly (`curl ... | sh`, `iex (irm ...)`, `bash <(curl ...)`);
- deleting the repo or changing its visibility (gh repo / gh api), and a force push or a deleted branch or tag
  through `gh api` (`git/refs`, WL-138);
- secrets and the owner's private details in the command, in what `git commit` would record and in
  what `git push` would publish.
Asked first (permissionDecision "ask"; a blocked part of the same command still blocks it):
- `gh secret set STORE_…` without `--env store` (WL-118), or with a name it can't see (`-f`, `$n`, xargs);
- a write to the repo's security settings (WL-137): `gh api` to the Actions permissions, environments, rulesets,
  immutable releases, Dependabot alerts, private reporting, secrets, collaborators, deploy keys or a transfer, a
  `security_and_analysis` field, a GraphQL mutation, `gh repo edit --enable-secret-scanning…`, a write deploy key;
- gh's token or the account's push access (WL-138): `gh auth token` (also in `"$(…)"` and unquoted heredocs),
  `--show-token`, `git credential fill` and helpers' `get`, `--scopes`, `gh ssh-key` / `gpg-key add`, `user/…keys`,
  `gh alias set`, `gh config set pager|editor|browser`, `gh extension install`, and `gh secret set` / `delete`
  outside environment `store`.

File writes (Edit, Write, MultiEdit, NotebookEdit) inside the repo: secrets and private details are blocked.
External tools (web, artifacts, MCP connectors): secrets are blocked; private details make Claude Code ask
the user first (permissionDecision "ask"), since only the user may approve sending them.

Private details are never stored in this public repo. They are read from ~/.claude/private-patterns.txt
(one literal per line, `#` starts a comment) or from the file named by WHOLAGGED_PRIVATE_PATTERNS.

The guard fails open: if it crashes, it prints a warning and lets the call run, so a bug here can't lock
the session. tests/test_claude_hooks.py covers it.
"""

from __future__ import annotations

import bisect
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.parse
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_DOCUMENTS = Path(__file__).with_name("allowed-documents.txt")
MAX_DEPTH = 4

SECRET_PATTERNS = [
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}"), "GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}"), "GitHub fine-grained token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
    (re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"), "private key"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), "Anthropic API key"),
    (re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"), "API secret key"),
    (re.compile(r"\b[sr]k_live_[A-Za-z0-9]{20,}"), "Stripe live key"),
    (re.compile(r"\bpypi-AgE[A-Za-z0-9_-]{50,}"), "PyPI token"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "Google API key"),
    (re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"), "npm token"),
    (re.compile(r"(?i)\b(?:CLOUDFLARE|CF)_API_(?:TOKEN|KEY)\s*[:=]\s*['\"]?[A-Za-z0-9_-]{20,}"), "Cloudflare API token"),
    (
        re.compile(
            # `o?auth` and `refresh` without a leading \b: Wrangler's login file says `oauth_token = "…"`.
            r"(?i)(?:\b(?:api[_-]?key|secret[_-]?key|client[_-]?secret|access[_-]?token|password|passwd)"
            r"|(?:o?auth|refresh)[_-]?token)"
            r"\b['\"]?\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"  # `['\"]?`: a JSON key, `"authToken": "…"`
        ),
        "hard-coded credential",
    ),
]
SECRET_FILE_RE = re.compile(
    r"(?i)(^|/)(\.env(\..+)?|\.dev\.vars|\.pypirc|\.npmrc|\.netrc|id_(rsa|ed25519|ecdsa)(\.pub)?"
    r"|credentials[^/]*\.json|secrets?\.[a-z]+|settings\.local\.json)$"
    r"|\.(pem|key|pfx|p12|keystore|jks)$"
)
DOCUMENT_RE = re.compile(r"(?i)\.(pdf|docx?|xlsx?|xlsm|ods|odt|rtf|csv)$")
# Store packages and resource indexes (WL-82): build output, and a Store build holds the Partner Center identity
# compressed or in UTF-16, where the text scan can't see it.
PACKAGE_RE = re.compile(r"(?i)\.(msix|msixbundle|msixupload|appx|appxbundle|appxupload|pri)$")

PY_TOOLS = re.compile(r"^(pip|pip3|pip3\.\d+|pipx|pipenv|poetry|virtualenv|conda|mamba)$")
PY_INTERPRETERS = re.compile(r"^(python|python3|python3\.\d+|pythonw|py)$")
WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "nice", "xargs", "&", "call", "start"}
POSIX_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
POWERSHELLS = {"powershell", "pwsh"}
UV_RUN_VALUE_OPTS = {
    "--with", "-w", "--with-editable", "--with-requirements", "--python", "-p", "--package", "--group",
    "--extra", "--only-group", "--no-group", "--env-file", "--directory", "--project", "--index",
    "--default-index", "--index-url", "--extra-index-url", "--find-links", "-f", "--cache-dir",
    "--config-file", "--exclude-newer", "--color", "--prerelease", "--resolution", "--index-strategy",
    "--keyring-provider", "--link-mode", "--config-setting", "-C", "--python-platform",
}
UV_RUN_PYTHON_OPTS = {"-m", "--module", "-s", "--script", "--gui-script"}
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
DANGEROUS_TARGETS = {
    "/", "/*", "~", "~/*", "$home", "${home}", "$env:userprofile", "%userprofile%", "*", ".", "..", ":/",
}
DRIVE_ROOT = re.compile(r"^(?:[a-z]:/?|/[a-z]/?)\*?$", re.IGNORECASE)
MSYS_DRIVE = re.compile(r"^/(?:cygdrive/)?([a-z])(?:/|$)", re.IGNORECASE)  # Git Bash / Cygwin: /c/dev
# A drive by another name: //?/C:/ and //./C:/ (device paths), //?/UNC/host/c$/, and any host's admin share //host/c$/
# (this PC answers to 127.x, its LAN address and its names alike, so every host counts).
DRIVE_SHARE = re.compile(r"^//(?:[?.]/(?:unc/[^/]+/([a-z])\$|([a-z]):)|[^/?.][^/]*/([a-z])\$)(?:/|$)", re.IGNORECASE)
PS_ENV = re.compile(r"\$(?:env:(\w+)|\{env:(\w+)\})", re.IGNORECASE)  # PowerShell's $env:X / ${env:X}
WILDCARD = re.compile(r"[*?\[{]")  # glob characters and bash's {a,b}
BRACE_LIST = re.compile(r"\{([^{}]*,[^{}]*)\}")
CD_COMMANDS = {"cd", "chdir", "set-location", "sl", "pushd", "push-location"}
MAX_FOLDERS = 16  # folders a command may be in after its `cd`s
MAX_PATH_CHECKS = 2000  # targets × folders in one recursive delete: well under the hook's 30 s
# Wrapper options that take a value, so the value isn't taken for the program (`sudo -u root rm`).
WRAPPER_VALUE_OPTS = {
    "sudo": {"-u", "--user", "-g", "--group", "-h", "--host", "-p", "--prompt", "-C", "--close-from", "-D",
             "--chdir", "-r", "--role", "-t", "--type", "-U", "--other-user", "-T", "--command-timeout"},
    "env": {"-u", "--unset", "-C", "--chdir"},
    "nice": {"-n", "--adjustment"},
    "xargs": {"-a", "--arg-file", "-d", "--delimiter", "-E", "-I", "-L", "--max-lines", "-n", "--max-args", "-P",
              "--max-procs", "-s", "--max-chars"},
    "time": {"-f", "--format", "-o", "--output"},
    "exec": {"-a"},
}
WRAPPER_CHDIR_OPTS = {"sudo": {"-D", "--chdir"}, "env": {"-C", "--chdir"}}  # they move where the program starts
ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# `if x; then git push -f; fi`, `{ …; }`, `! cmd`: the command follows the keyword. Not `for` / `case` / `select`,
# whose part is words, not a command. PowerShell's `if (…) { … }` is split at the braces (`split_commands`).
SHELL_KEYWORDS = {"if", "then", "else", "elif", "elseif", "do", "while", "until", "!", "{", "}", "coproc"}
CMD_IF_TESTS = {"exist", "errorlevel", "defined", "cmdextversion"}  # cmd's `if [not] exist X command`
# PowerShell runs an assignment's value: `$o = git push -f`, `$o=git …`, `[int]$n += …`, a hashtable's `b = git …`.
PS_ASSIGN_OP = re.compile(r"(?:[+\-*/%]|\?\?)?=")
PS_ASSIGN_GLUED = re.compile(r"^(?:\[[\w.]+\])?\$[\w:{}]+(?:[+\-*/%]|\?\?)?=")
# A download piped to a shell on the same line (`downloads_into_a_shell()`): two searches per line. One pattern
# with `[^\n]*?` between them retried from every downloader word, so `curl|` ×30000 ran past the hook's timeout,
# and the call ran (WL-137 audit).
DOWNLOADER = re.compile(r"(?i)\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b")
INTO_A_SHELL = re.compile(
    r"(?i)\|\s*(?:sudo\s+(?:-\S+\s+)*|env\s+)*(sh|bash|zsh|dash|iex|invoke-expression|pwsh|powershell|python3?)\b"
)
DOWNLOAD_EXEC = [
    re.compile(r"(?i)\b(iex|invoke-expression)\b[\s(]*\(?\s*(irm|iwr|invoke-webrequest|invoke-restmethod|new-object)\b"),
    re.compile(r"<\(\s*(curl|wget)\b"),
]
# A heredoc's start (`<<EOF`, `<<-'EOF'`, `<< "EOF"`, `<<\EOF`; not bash's `<<<` here-string): `cut_heredocs()`.
HEREDOC_START = re.compile(  # 1 quote, 2 its word; 3 a `\`, 4 the bare word, which ends where bash ends a word
    r"(?<!<)<<(?!<)-?[ \t]*(?:(['\"])([A-Za-z_]\w*)\1|(\\?)([A-Za-z_]\w*)(?=[\s;&|<>()]|$))"
)
LEADING_WORD = re.compile(r"\s*([A-Za-z_]\w*)")
EXTERNAL_TOOLS = re.compile(r"^(WebFetch|WebSearch|Artifact|ArtifactComments|mcp__.+)$")
# The repo as `gh api` names it: owner/repo, one variable for both (`$GH_REPO`), or its numeric id, which GitHub
# serves the same endpoints under (`repositories/1467055670/…`).
REPO_PART = r"(?i)^/?(?:repos/(?:[^/]+/[^/]+|[^/]*\$[^/]*)|repositories/[^/]+)"
REPO_API_PATH = re.compile(REPO_PART + r"/?$")
# The repo's security settings (rule 9, .claude/rules/ci.md) and who may push to or own it: a write asks first
# (WL-137). Not a block, since pin bumps (ci.md) and WL-93's private reporting write here on purpose.
SECURITY_ENDPOINTS = (
    "actions/permissions", "actions/oidc", r"actions/runs/[^/]+/(?:approve|pending_deployments)", "environments",
    "rulesets", r"branches/[^/]+/protection", "immutable-releases", "vulnerability-alerts", "automated-security-fixes",
    "private-vulnerability-reporting", "secret-scanning", "dependabot/alerts",
    "(?:actions|dependabot|agents|codespaces)/secrets", "collaborators", "invitations", "keys", "transfer", "hooks",
)
GIT_REFS_PATH = re.compile(REPO_PART + r"/git/refs/")  # `gh api` spellings of a force push or a deleted branch/tag
SECURITY_API_PATH = re.compile(REPO_PART + "/(?:" + "|".join(SECURITY_ENDPOINTS) + ")(?:/|$)")
# The account's own keys and secrets (WL-138): an SSH or signing key pushes to every repo, a Codespaces secret can be
# granted to this one.
USER_API_PATH = re.compile(r"(?i)^/?user/(?:keys|gpg_keys|ssh_signing_keys|codespaces/secrets|installations)(?:/|$)")
GH_AUTH_VALUE_OPTS = {"-h", "--hostname", "-s", "--scopes", "-r", "--remove-scopes", "-p", "--git-protocol"}
READ_METHODS = {"GET", "HEAD"}
# A GraphQL query the guard can't see: a command substitution, a variable, a here-string's `''` or nothing at all.
UNSEEN_QUERY = re.compile(r"^\s*$|\$\(|`|<\(|^\s*\$\{?[\w:]+\}?\s*$")
GH_FALSE = {"false", "f", "0"}  # pflag's ParseBool, lower-cased: `--allow-write=False` is off


class Blocked(Exception):
    def __init__(self, message: str, private: bool = False) -> None:
        super().__init__(message)
        self.private = private


class Ask(Exception):
    """Not forbidden, but the user should see it first (permissionDecision "ask"). A command that also holds a
    blocked part is still blocked: `check_command` looks at every part before it lets an ask through."""


def credential_ask(command: str) -> Ask:
    return Ask(f"`{command}` prints the token git's credential helper holds for GitHub (Git Credential Manager, or gh "
               "after `gh auth setup-git`) into the transcript.")


# --------------------------------------------------------------------------- #
# Secrets and private details
# --------------------------------------------------------------------------- #
def private_patterns_path() -> Path:
    return Path(os.environ.get("WHOLAGGED_PRIVATE_PATTERNS") or Path.home() / ".claude" / "private-patterns.txt")


def private_patterns() -> list[str]:
    try:
        lines = private_patterns_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [s for line in lines if (s := line.strip()) and not s.startswith("#")]


def _squash(text: str) -> str:
    """Case-fold and drop spaces and punctuation, so "+374 (41) 17-68" matches "3744117 68"."""
    return re.sub(r"[\W_]+", "", text.casefold())


def contains_private(text: str) -> bool:
    lowered = text.casefold()
    squashed_lines: list[str] | None = None
    for literal in private_patterns():
        if literal.casefold() in lowered:
            return True
        squashed = _squash(literal)
        if len(squashed) >= 6:
            # Line by line, so digits from neighbouring lines are never glued into a false match.
            if squashed_lines is None:
                squashed_lines = [_squash(line) for line in text.splitlines()]
            if any(squashed in line for line in squashed_lines):
                return True
    return False


def scan_text(text: str, where: str) -> None:
    """Raise Blocked if `text` holds a secret or one of the owner's private details."""
    for pattern, name in SECRET_PATTERNS:
        if pattern.search(text):
            raise Blocked(f"{where} contains what looks like a {name}. Never commit or send secrets.")
    if contains_private(text):
        raise Blocked(
            f"{where} contains one of the owner's private details (listed in ~/.claude/private-patterns.txt). "
            "Business and personal data must never reach the public repo or an external service.",
            private=True,
        )


def git(*args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    return proc.returncode, proc.stdout


def allowed_documents() -> set[str]:
    try:
        lines = ALLOWED_DOCUMENTS.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {s.replace("\\", "/") for line in lines if (s := line.strip()) and not s.startswith("#")}


def check_file_names(names: list[str], where: str) -> None:
    allowed = allowed_documents()
    for name in names:
        name = name.strip().replace("\\", "/")
        if not name:
            continue
        if SECRET_FILE_RE.search(name):
            raise Blocked(f"{where}: `{name}` looks like a secrets file and must not be committed. Add it to .gitignore.")
        if PACKAGE_RE.search(name):
            raise Blocked(
                f"{where}: `{name}` is a Store package or resource index: build output that can carry the Partner "
                "Center identity where the guard can't read it. Build into a folder outside the repo."
            )
        if DOCUMENT_RE.search(name) and name not in allowed:
            raise Blocked(
                f"{where}: `{name}` is a document or spreadsheet. These often hold private data, so they are not "
                "committed by default. If it is public by design, add its path to .claude/hooks/allowed-documents.txt."
            )


def scan_pending_commit() -> None:
    """Scan everything a commit from this tree could record: staged, unstaged and untracked files."""
    names = set(git("diff", "--cached", "--name-only", "--diff-filter=AR")[1].splitlines())
    untracked = git("ls-files", "--others", "--exclude-standard")[1].splitlines()
    names |= set(untracked)
    secret_names = set(git("diff", "--cached", "--name-only")[1].splitlines()) | set(
        git("diff", "--name-only")[1].splitlines()
    )
    check_file_names(sorted(names), "The pending commit")
    for name in sorted(secret_names):
        if SECRET_FILE_RE.search(name.replace("\\", "/")):
            raise Blocked(f"`{name}` looks like a secrets file and must not be committed.")
    added = [
        line[1:]
        for diff in (git("diff", "--cached", "-U0")[1], git("diff", "-U0")[1])
        for line in diff.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]
    scan_text("\n".join(added), "The pending commit")
    for name in untracked:
        path = ROOT / name
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        scan_text(text, f"Untracked file `{name}`")


def scan_push() -> None:
    """Scan the commits a push would publish, however they were made (IDE, terminal, a failed-open hook)."""
    for rng in ("@{u}..HEAD", "origin/main..HEAD"):
        code, _ = git("rev-list", "--count", rng)
        if code == 0:
            break
    else:
        return  # nothing to compare against (no upstream yet)
    _, added = git("log", "--diff-filter=AR", "--name-only", "--format=", rng)
    check_file_names(added.splitlines(), "The commits being pushed")
    _, log = git("log", "-p", "-U0", "--format=%an <%ae>%n%B", rng)
    # Removed lines ("-") were published before; only new content and the messages matter here.
    scan_text("\n".join(line for line in log.splitlines() if not line.startswith("-")), "The commits being pushed")


# --------------------------------------------------------------------------- #
# Parsing shell commands
# --------------------------------------------------------------------------- #
def drop_comments(command: str, powershell: bool) -> str:
    """The command with its comments blanked: from a `#` that starts a word, unquoted, to the end of the line, as
    bash and PowerShell read it. Else `# don't` opened a quote that hid every later line. Not for `cmd /c`, which
    has no such comments."""
    comments = [False] * len(command)
    quote_mask(command, powershell, comments)
    return "".join(" " if comment else c for c, comment in zip(command, comments, strict=True))


def quote_mask(command: str, powershell: bool, comments: list[bool] | None = None) -> list[bool]:
    """True for every character that is quoted or escaped (the quote marks included). Given `comments`, comments are
    skipped as such (their quotes open nothing) and marked there."""
    escape = "`" if powershell else "\\"
    mask = [False] * len(command)
    quote: str | None = None
    i = 0
    while i < len(command):
        c = command[i]
        if quote:
            mask[i] = True
            if c == escape and quote == '"' and i + 1 < len(command):
                mask[i + 1] = True
                i += 2
                continue
            if c == quote:
                quote = None
        elif comments is not None and c == "#" and (i == 0 or command[i - 1] in " \t\r\n;|&(){"):
            end = command.find("\n", i)
            end = len(command) if end < 0 else end
            comments[i:end] = [True] * (end - i)
            i = end
            continue
        elif c in "'\"":
            quote = c
            mask[i] = True
        elif c == escape and i + 1 < len(command):
            mask[i] = mask[i + 1] = True
            i += 2
            continue
        i += 1
    return mask


def split_commands(command: str, powershell: bool = False) -> list[str]:
    """Split a command line into simple commands at unquoted operators."""
    operators = ("&&", "||", "|&", "$(", ";", "|", "&", "\n", "(", ")") + (() if powershell else ("`",))
    mask = quote_mask(command, powershell)
    parts: list[str] = []
    blocks: list[bool] = []  # PowerShell: True for a script block `{ … }`, False for `${env:X}` / `@{ … }`
    start = i = 0
    while i < len(command):
        if powershell and not mask[i] and command[i] in "{}":
            if command[i] == "{":
                blocks.append(i == 0 or command[i - 1] not in "$@")
                block = blocks[-1]
            else:
                block = blocks.pop() if blocks else True
            if block:  # `ForEach-Object { gh secret set $_ }`: the block's commands are commands of their own
                parts.append(command[start:i])
                start = i + 1
            i += 1
            continue
        op = None if mask[i] else next((o for o in operators if command.startswith(o, i)), None)
        if op:
            parts.append(command[start:i])
            i += len(op)
            start = i
        else:
            i += 1
    parts.append(command[start:])
    return [p.strip() for p in parts if p.strip()]


def blank_quotes(command: str, powershell: bool) -> str:
    mask = quote_mask(command, powershell)
    return "".join(" " if m and c not in "'\"" else c for c, m in zip(command, mask))


def tokens_of(segment: str, powershell: bool = False) -> list[str]:
    posix = not powershell and "\\" not in segment  # Windows paths would lose their backslashes
    try:
        return [t if posix else t.strip("'\"") for t in shlex.split(segment, posix=posix)]
    except ValueError:
        return segment.split()


def unwrap(tokens: list[str]) -> tuple[list[str], list[str]]:
    """The command under assignments and wrappers (`sudo -u root rm …` → `rm …`, `env -S "rm …"` → `rm …`), and
    the folders the wrappers start it in (`env -C /c/dev`, `sudo -D /c/dev`)."""
    folders: list[str] = []
    while tokens:
        first = tokens[0].lower()
        if first == "if":  # bash's `if cmd`; cmd's `if [/i] [not] exist X cmd`, `if errorlevel 1 cmd`, `if a==b cmd`
            tokens = tokens[1:]
            while tokens and tokens[0].lower() in ("/i", "not"):
                tokens = tokens[1:]
            if tokens and tokens[0].lower() in CMD_IF_TESTS:
                tokens = tokens[2:]
            elif tokens and "==" in tokens[0] and not tokens[0].startswith("=="):
                tokens = tokens[1:]
            elif len(tokens) > 2 and tokens[1] == "==":
                tokens = tokens[3:]
            continue
        if first == "function":  # `function f { rm -rf ~; }`: the name, then the body
            tokens = tokens[2:]
            continue
        if ENV_ASSIGNMENT.match(tokens[0]) or first in SHELL_KEYWORDS:
            tokens = tokens[1:]
            continue
        name = program(tokens[0])
        if name not in WRAPPERS:
            break
        tokens = tokens[1:]
        values, chdirs = WRAPPER_VALUE_OPTS.get(name, set()), WRAPPER_CHDIR_OPTS.get(name, set())
        while tokens and tokens[0].startswith("-"):
            option, has_inline, inline = tokens[0].partition("=")
            takes = option in values and not has_inline
            value = inline if has_inline else (tokens[1] if takes and len(tokens) > 1 else "")
            if option in chdirs:
                folders.append(value)
            if name == "env" and option in ("-S", "--split-string"):  # the value is the command line itself
                value = inline if has_inline else (tokens[1] if len(tokens) > 1 else "")
                tokens = tokens_of(value) + tokens[1 if has_inline else 2 :]
                break
            tokens = tokens[2:] if takes else tokens[1:]
    return tokens, folders


def strip_wrappers(tokens: list[str]) -> list[str]:
    return unwrap(tokens)[0]


def option_values(options: list[str], names: set[str]) -> list[str]:
    """The values given to `names` in an option list: `--directory X` and `--directory=X`."""
    values = []
    for i, option in enumerate(options):
        name, has_inline, inline = option.partition("=")
        if name in names:
            values.append(inline if has_inline else (options[i + 1] if i + 1 < len(options) else ""))
    return values


def moved(folders: tuple[Path | None, ...], targets: list[str]) -> tuple[Path | None, ...]:
    """`folders` plus where each target leads from each of them. Every folder a command may be in is kept (a `cd`
    can fail, run in a subshell or be undone by `cd -` / `popd`), and a delete is judged from all of them."""
    found = list(folders)
    for target in targets:
        for folder in folders:
            try:
                path = shell_path(target, folder)
            except (OSError, RuntimeError, ValueError):
                continue
            if path not in found:
                found.append(path)
    return (found[0], *found[1:][-(MAX_FOLDERS - 1) :])  # the session's folder and the newest ones


def program(token: str) -> str:
    return re.split(r"[\\/]", token)[-1].lower().removesuffix(".exe")


def short_flags(tokens: list[str]) -> set[str]:
    return {ch for t in tokens if re.match(r"^-[A-Za-z]+$", t) for ch in t[1:]}


def after_uv_run(args: list[str]) -> list[str]:
    """The command `uv run [options] <command>` runs; [] when it runs Python itself."""
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return args[i + 1 :]
        if not a.startswith("-"):
            return args[i:]
        if a in UV_RUN_PYTHON_OPTS:
            return []
        i += 2 if a in UV_RUN_VALUE_OPTS else 1
    return []


def nested_command(name: str, args: list[str]) -> tuple[str, bool] | None:
    """The command string a shell runs: `bash -c "..."`, `pwsh -Command ...`, `cmd /c ...`."""
    lowered = [a.lower() for a in args]
    if name in POSIX_SHELLS and "-c" in lowered:
        i = lowered.index("-c")
        return (args[i + 1] if i + 1 < len(args) else ""), False
    if name in POWERSHELLS:
        for flag in ("-command", "-c"):
            if flag in lowered:
                return " ".join(args[lowered.index(flag) + 1 :]), True
    if name == "cmd":
        for flag in ("/c", "/k"):
            if flag in lowered:
                return " ".join(args[lowered.index(flag) + 1 :]), False
    return None


def expand_path(raw: str) -> str:
    """A path as the shell reads it: variables (`$HOME`, `${HOME}`, `%USERPROFILE%`, `$env:USERPROFILE`) and `~`
    expanded, and on Windows `/` separators, with Git Bash's `/c/dev` and the admin-share and device forms
    (`//host/c$/`, `//?/C:/`, `//?/UNC/host/c$/`) written as `C:/dev`."""
    expanded = PS_ENV.sub(lambda m: "${" + (m[1] or m[2]) + "}", raw)
    expanded = os.path.expanduser(os.path.expandvars(expanded))
    if os.name == "nt":  # on Linux `\` is never a separator and `/c/dev` is a real path
        expanded = expanded.replace("\\", "/")
        expanded = DRIVE_SHARE.sub(lambda m: next(g for g in m.groups() if g) + ":/", expanded)
        expanded = MSYS_DRIVE.sub(r"\1:/", expanded)
    return expanded


def expand_braces(word: str, limit: int = 64) -> list[str]:
    """Bash's brace lists, innermost first: `{x,/c/dev}` is `x` and `/c/dev`, `a{b,c}d` is `abd` and `acd`. Past
    `limit` words it gives the word back as it is, and its `{` makes it count as a wildcard (no recursion: a chain
    of 1200 lists once crashed the guard, and a crash lets the call run)."""
    pending, words = [word], []
    while pending:
        current = pending.pop()
        match = BRACE_LIST.search(current)
        if not match:
            words.append(current)
            continue
        pending += [current[: match.start()] + choice + current[match.end() :] for choice in match[1].split(",")]
        if len(pending) + len(words) > limit:
            return [word]
    return words


def shell_path(raw: str, cwd: Path | None = None) -> Path:
    """The absolute path a shell acts on. Relative paths start at `cwd` (where a `cd` earlier in the command
    may have moved to) or at the session's folder."""
    return ((cwd or Path.cwd()) / expand_path(raw)).resolve()


def dangerous_target(target: str, cwd: Path | None = None) -> bool:
    raw = target.strip("'\"")
    if not raw:
        return False  # `a, b` leaves an empty piece: nothing is named
    norm = raw.replace("\\", "/").casefold()
    while norm.startswith("./") and len(norm) > 2:
        norm = norm[2:]
    if len(norm) > 1:
        norm = norm.rstrip("/") or "/"
    if norm in DANGEROUS_TARGETS or DRIVE_ROOT.match(norm) or PurePosixPath(norm).name == ".git":
        return True
    try:
        path = judged_folder(Path(expand_path(raw)), cwd)
    except (OSError, RuntimeError, ValueError):
        return False
    # A folder that holds the repo or the home folder (`C:/dev`, `C:/Users`) deletes them too.
    kept = (ROOT, ROOT / ".git", Path.home().resolve())
    return path == Path(path.anchor) or any(folder.is_relative_to(path) for folder in kept)


def judged_folder(path: Path, cwd: Path | None) -> Path:
    """The folder a delete of `path` reaches. A wildcard can name anything in its folder (`C:/d*`, `~/[^x]*`,
    `/c/*/wholagged`), so the path counts up to its first part with one; a `..` after it climbs from there
    (`/c/tmp/*/../../dev` reaches `C:/`)."""
    parts = path.parts
    first = next((i for i, part in enumerate(parts) if WILDCARD.search(part)), len(parts))
    folder = ((cwd or Path.cwd()) / (Path(*parts[:first]) if first else Path("."))).resolve()
    depth = lowest = 0
    for part in parts[first:]:
        depth += -1 if part == ".." else 0 if part == "." else 1
        lowest = min(lowest, depth)
    for _ in range(-lowest):
        folder = folder.parent
    return folder


# --------------------------------------------------------------------------- #
# Rules
# --------------------------------------------------------------------------- #
def check_git(args: list[str]) -> None:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        opt = args[i]
        value = args[i + 1] if opt in GIT_VALUE_OPTS and i + 1 < len(args) else ""
        if (opt == "-c" and value.lower().startswith("core.hookspath")) or opt.lower().startswith("-ccore.hookspath"):
            raise Blocked("Overriding core.hooksPath skips git hooks. That is not allowed.")
        i += 2 if opt in GIT_VALUE_OPTS else 1
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1 :]
    if (sub == "credential" and rest[:1] == ["fill"]) or (sub.startswith("credential-") and "get" in rest):
        raise credential_ask(f"git {sub} {'fill' if sub == 'credential' else 'get'}")  # `credential-store --file x get`
    flags = short_flags(rest)
    targets = [a for a in rest if not a.startswith("-")]
    wildcard = any(t.replace("\\", "/").rstrip("/") in ("", ".", ":", ":/", "*", ":/*") for t in targets)
    if sub == "push":
        if (
            any(a in ("--force", "--mirror", "--delete", "--prune") or a.startswith("--force-with-lease") for a in rest)
            or flags & {"f", "d"}
            or any(a.startswith(("+", ":")) for a in rest)
        ):
            raise Blocked("Force, mirror and delete pushes are not allowed. Push normally; if rejected, rebase first.")
        if "--no-verify" in rest:
            raise Blocked("Skipping git hooks (--no-verify) is not allowed.")
        scan_push()
    elif sub == "commit":
        if "--no-verify" in rest or "--no-gpg-sign" in rest or "n" in flags:
            raise Blocked("Skipping git hooks or signing (--no-verify / -n / --no-gpg-sign) is not allowed.")
        scan_pending_commit()
    elif sub == "add" and ("--force" in rest or "f" in flags):
        check_file_names(targets, "git add --force")
    elif sub == "reset" and "--hard" in rest:
        raise Blocked("`git reset --hard` destroys work. Use `git stash`, `git restore <file>` or `git revert`.")
    elif sub == "clean" and not ("n" in flags or "--dry-run" in rest):
        raise Blocked("`git clean` deletes untracked work for good. Use the cleanup skill (or `git clean -n` to look).")
    elif sub == "checkout" and wildcard:
        raise Blocked("`git checkout .` throws away all local changes. Restore single files by name.")
    elif sub == "restore" and wildcard and ("--staged" not in rest or "--worktree" in rest or "W" in flags):
        raise Blocked("`git restore .` throws away all local changes. Restore single files by name.")
    elif sub == "stash" and targets[:1] in (["drop"], ["clear"]):
        raise Blocked("Dropping stashes loses work. Leave the stash; it costs nothing.")
    elif sub == "branch" and ("D" in flags or ("--delete" in rest and "--force" in rest)):
        raise Blocked("Force-deleting a branch can lose unmerged work. Use `git branch -d` (merged only).")
    elif sub in ("filter-branch", "filter-repo"):
        raise Blocked("Rewriting history is not allowed.")


GH_SECRET_VALUE_OPTS = {"-a", "--app", "-b", "--body", "-e", "--env", "-f", "--env-file", "-o", "--org",
                        "-R", "--repo", "-r", "--repos", "-v", "--visibility"}
GH_API_VALUE_OPTS = {"-X", "--method", "-f", "--raw-field", "-F", "--field", "-H", "--header", "--input", "-q",
                     "--jq", "-t", "--template", "--hostname", "-p", "--preview", "--cache"}
GH_API_HOST = re.compile(r"(?i)^https?://[^/]+/(?:api/v3/)?")  # a full URL names the same endpoint
SECRET_NAME = re.compile(r"[A-Za-z0-9_]+")
REDIRECT = re.compile(r"\d*(?:<<<|<<|>>|&>|>&|<|>)")  # matched at a word's start; whole word: the target follows
REPO_FIELDS = {"private", "visibility", "archived"}


def gh_args(args: list[str], value_opts: set[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """Options and plain words as gh (pflag) reads them: `--opt value`, `--opt=value`, `-o value`, `-ovalue`,
    `-o=value`; `--` ends the options."""
    options: list[tuple[str, str]] = []
    words: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            words += args[i + 1 :]
            break
        if not arg.startswith("-") or arg == "-":
            words.append(arg)
        elif arg.startswith("--"):
            option, has_value, value = arg.partition("=")
            if option in value_opts and not has_value:
                i += 1
                value = args[i] if i < len(args) else ""
            options.append((option, value))
        else:  # short flags, clustered: `-iX DELETE` is `-i` and `-X DELETE`; a value flag takes the rest
            for j in range(1, len(arg)):
                option = "-" + arg[j]
                if option not in value_opts:
                    options.append((option, ""))
                    continue
                if rest := arg[j + 1 :]:
                    value = rest.removeprefix("=")
                else:
                    i += 1
                    value = args[i] if i < len(args) else ""
                options.append((option, value))
                break
        i += 1
    return options, words


def gh_subcommand(args: list[str]) -> tuple[str, list[str]]:
    """The subcommand after a group's options and the other arguments, those options included. gh (cobra) gives
    an option it doesn't know yet the next word as its value: `gh secret -e pypi set …` runs `set` with `-e pypi`."""
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "--":
        arg = args[i]
        carries = "=" in arg or (not arg.startswith("--") and len(arg) > 2)  # `--repo=o/r`, `-Ro/r`
        i += 1 if carries or arg == "--help" else 2  # `-h` too takes the next word: `gh auth -h github.com token`
    if i >= len(args) or args[i] == "--":
        return "", args
    return args[i], args[:i] + args[i + 1 :]


def check_gh_secret_set(args: list[str]) -> None:
    """The Store identity belongs in environment `store` only (WL-118): a repository, organisation or Dependabot
    secret of that name reaches jobs the environment's `v*` policy keeps it from."""
    options, names = gh_args(args, GH_SECRET_VALUE_OPTS)
    names = without_redirects(names)  # `< value.txt` feeds the value: no name there
    env = next((value for option, value in reversed(options) if option in ("-e", "--env")), "")  # the last one wins
    if env.lower() == "store":
        return
    if store := [name for name in names if name.upper().startswith("STORE_")]:  # GitHub upper-cases names
        raise Ask(f"`gh secret set {store[0]}` without `--env store` makes a secret that branch runs can read. "
                  "The Store identity lives in environment `store` only (.claude/rules/ci.md).")
    if any(option in ("-f", "--env-file") for option, _ in options):
        raise Ask("`gh secret set -f` sets every name in the file outside environment `store`; check it holds no "
                  "`STORE_*` name (.claude/rules/ci.md).")
    if not names or not SECRET_NAME.fullmatch(names[0]):  # `$n` in a loop, a name from xargs or stdin
        raise Ask("The guard can't see which secret `gh secret set` names here. A `STORE_*` one belongs in "
                  "environment `store` only (`--env store`, .claude/rules/ci.md).")
    raise security_ask(f"`gh secret set {shown(names[0])}` outside environment `store`")  # as `gh api` asks (WL-138)


def check_gh_secret_delete(args: list[str]) -> None:
    """Deleting a secret outside environment `store` asks, as the same `gh api -X DELETE` does (WL-138)."""
    options, names = gh_args(args, GH_SECRET_VALUE_OPTS)
    env = next((value for option, value in reversed(options) if option in ("-e", "--env")), "")
    if env.lower() != "store":
        raise security_ask(f"`gh secret delete{f' {shown(names[0])}' if names else ''}` outside environment `store`")


def check_gh_config_set(args: list[str]) -> None:
    """`gh config set pager|editor|browser` names a program gh runs later, unseen by the guard, as an alias does."""
    _, words = gh_args(args, {"-h", "--host"})
    if words and words[0].lower() in ("pager", "editor", "browser"):
        raise security_ask(f"`gh config set {shown(words[0])}` (a program gh runs later)")


def check_gh_auth(subcommand: str, args: list[str]) -> None:
    """gh's own token (WL-138): a raw API call with it gets around every `gh api` rule, and printed it is a leaked
    secret in the transcript; more scopes widen what it may do."""
    options, _ = gh_args(args, GH_AUTH_VALUE_OPTS)
    if subcommand == "token":
        raise Ask("`gh auth token` hands out gh's token: a raw API call with it gets around the guard's `gh api` "
                  "rules, and printed it lands in the transcript. Use `gh api` instead.")
    if subcommand == "git-credential":  # gh's own helper, what `git credential fill` calls
        raise credential_ask("gh auth git-credential")
    if subcommand == "status" and any(option in ("-t", "--show-token") and value.lower() not in GH_FALSE
                                      for option, value in options):
        raise Ask("`gh auth status --show-token` prints gh's token into the transcript.")
    if subcommand in ("login", "refresh") and any(option in ("-s", "--scopes") for option, _ in options):
        raise security_ask(f"`gh auth {subcommand} --scopes`, which widens what gh's token may do,")


def without_redirects(words: list[str]) -> list[str]:
    """The words a command gets, without redirects (`2>/dev/null`, `< value.txt`) and their targets."""
    return [word for i, word in enumerate(words)
            if not REDIRECT.match(word) and not (i and REDIRECT.fullmatch(words[i - 1]))]


def unquoted(word: str) -> str:
    """A word without quote characters: in PowerShell, or a part with a backslash, shlex leaves the quotes inside a
    word (`repos/o/r/'rulesets'/1`, `mu"t"ation`), where the shell would drop them."""
    return word.replace("'", "").replace('"', "")


def gh_api_call(args: list[str]) -> tuple[str, str, list[tuple[str, str]], bool]:
    """`gh api`'s method, endpoint (a full URL made a path, without the query or a `#` fragment, which gh drops),
    fields as (name, value) and whether `--input` gives a body. Fields or a body make it a POST unless a method is
    given, as in gh."""
    options, words = gh_args(args, GH_API_VALUE_OPTS)
    words = without_redirects(words)
    method = unquoted(next((value for option, value in reversed(options) if option in ("-X", "--method")), "")).upper()
    fields = [(unquoted(name), unquoted(value)) for option, field in options
              if option in ("-f", "--raw-field", "-F", "--field") for name, _, value in [field.partition("=")]]
    body = any(option == "--input" for option, _ in options)
    endpoint = re.split(r"[?#]", GH_API_HOST.sub("", unquoted(words[0])), maxsplit=1)[0] if words else ""
    endpoint = urllib.parse.unquote(endpoint)  # GitHub decodes the path itself: `user/%6Beys` is `user/keys`
    return method or ("POST" if fields or body else "GET"), endpoint, fields, body


def shown(text: str) -> str:
    """A name from a command, for a reason Claude Code shows: as it is if plain, else as a JSON string (no newline
    can start a line of its own), at most 200 characters."""
    return text if re.fullmatch(r"[\w./@{}$:-]{1,200}", text, re.ASCII) else json.dumps(text[:200])


def security_ask(what: str) -> Ask:
    return Ask(f"{what} can change the repository's security settings or who may push to it (rule 9; "
               ".claude/rules/ci.md lists them). The SessionStart check reads only some of them back: confirm the "
               "change is meant.")


def unseen_endpoint(endpoint: str) -> bool:
    """An endpoint the guard can't read: none (`xargs gh api -X DELETE`), a substitution, or a variable past the
    repo part (`repos/$GH_REPO/…` alone is read)."""
    if not endpoint or "`" in endpoint or "$(" in endpoint:
        return True
    return "$" in re.sub(REPO_PART, "", endpoint)


def check_gh_api(args: list[str]) -> None:
    method, endpoint, fields, body = gh_api_call(args)
    names = [name.lower() for name, _ in fields]
    if GIT_REFS_PATH.match(endpoint):  # rule 8 through the API: `git push -f` / `--delete` are blocked already
        if method == "DELETE":
            raise Blocked("Deleting a branch or tag through the API is not allowed (release tags stay, rule 8).")
        if method not in READ_METHODS and any(name.lower() == "force" and value.lower() not in GH_FALSE
                                              for name, value in fields):
            raise Blocked("A forced ref update through the API is a force push. That is not allowed (rule 8).")
        if method not in READ_METHODS and body:
            raise Blocked("A body from `--input` to a ref can't be checked for `force`; pass `-f sha=…` fields.")
    if REPO_API_PATH.match(endpoint) and method not in READ_METHODS:
        if method == "DELETE":
            raise Blocked("Deleting the repository is not allowed.")
        if any(name in REPO_FIELDS for name in names):
            raise Blocked("Changing the repository visibility or archiving it is not allowed.")
        if body:
            raise Blocked("A body from `--input` to the repository itself can't be checked; pass the settings "
                          "as `-f name=value` fields.")
        if any(name.partition("[")[0] == "security_and_analysis" for name in names):  # secret scanning, push protection
            raise security_ask(f"`gh api -X {shown(method)}` of the repository's `security_and_analysis`")
    elif endpoint.strip("/").lower() == "graphql":  # any method; only a mutation writes (rulesets have some)
        query = [value for name, value in fields if name.lower() == "query"]
        if body or not query or any(value.startswith("@") or UNSEEN_QUERY.search(value) or "mutation" in value.lower()
                                    for value in query):
            raise security_ask("A GraphQL mutation (or a query the guard can't read: `@file`, `--input`, `$(…)`, "
                               "a variable)")
    elif method not in READ_METHODS and (SECURITY_API_PATH.match(endpoint) or USER_API_PATH.match(endpoint)
                                         or unseen_endpoint(endpoint)):
        raise security_ask(f"`gh api -X {shown(method)} {shown(endpoint) if endpoint else '(no endpoint)'}`")


def check_gh(args: list[str]) -> None:
    command, rest = gh_subcommand(args)  # gh takes options before the command too: `gh -X PUT api …`
    if command == "secret":
        subcommand, rest = gh_subcommand(rest)
        if subcommand == "set":
            check_gh_secret_set(rest)
        elif subcommand in ("delete", "remove"):
            check_gh_secret_delete(rest)
    elif command == "auth":
        check_gh_auth(*gh_subcommand(rest))
    elif command in ("ssh-key", "gpg-key") and gh_subcommand(rest)[0] == "add":
        raise security_ask(f"`gh {command} add` (a key for the whole account, every repo included)")
    elif command == "config" and (setting := gh_subcommand(rest))[0] == "set":
        check_gh_config_set(setting[1])
    elif command == "alias" and (subcommand := gh_subcommand(rest)[0]) in ("set", "import"):
        raise security_ask(f"`gh alias {subcommand}` (an alias runs as another command, which the guard can't follow)")
    elif command in ("extension", "extensions", "ext") and gh_subcommand(rest)[0] in ("install", "upgrade"):
        raise Ask("`gh extension install` downloads code that later runs as a gh command. Read it first.")
    elif command == "repo":
        subcommand, rest = gh_subcommand(rest)  # `gh repo --visibility=public edit` runs `edit` with the flag
        if subcommand in ("delete", "archive"):
            raise Blocked("Deleting or archiving the repository is not allowed.")
        if subcommand == "edit" and any(a.startswith("--visibility") for a in rest):
            raise Blocked("Changing the repository visibility is not allowed.")
        if subcommand == "edit" and any(a.startswith(("--enable-secret-scanning", "--enable-advanced-security"))
                                        for a in rest):
            raise security_ask("`gh repo edit --enable-secret-scanning…`")
        if subcommand == "deploy-key":
            subcommand, rest = gh_subcommand(rest)
            options, _ = gh_args(rest, {"-R", "--repo", "-t", "--title"})
            if subcommand == "add" and any(option in ("-w", "--allow-write") and value.lower() not in GH_FALSE
                                           for option, value in options):
                raise security_ask("A deploy key with write access")
    elif command == "api":
        check_gh_api(rest)


def check_delete(name: str, args: list[str], folders: tuple[Path | None, ...] = (None,)) -> None:
    if name in ("rd", "rmdir", "del", "erase"):
        switches = {a.lower() for a in args if re.match(r"^/[a-z]$", a, re.IGNORECASE)}
        recursive = "/s" in switches or "r" in short_flags(args) or any(a.lower().startswith("-recurse") for a in args)
        targets = [a for a in args if a.lower() not in switches and not a.startswith("-")]
    else:  # rm (POSIX), Remove-Item / ri / rm alias (PowerShell)
        flags = short_flags(args)
        recursive = bool(flags & {"r", "R"}) or any(a.lower() in ("--recursive",) or a.lower().startswith("-recurse")
                                                     for a in args)
        targets = [a for a in args if not a.startswith("-")]
    # Bash's `{x,/c/dev}` names both; PowerShell's `Remove-Item C:\x,C:\dev` too (`a, b` leaves an empty piece).
    targets = [piece for t in targets for word in expand_braces(t) for piece in word.split(",") if piece.strip()]
    if recursive and len(targets) * len(folders) > MAX_PATH_CHECKS:  # a hook that times out lets the call run
        raise Blocked(f"Too many paths to check in one recursive delete ({len(targets)}). Split it up.")
    if recursive and any(dangerous_target(t, folder) for t in targets for folder in folders):
        raise Blocked("Recursive delete of a root, the home folder, the repo, `.git` or a folder that holds them "
                      "is not allowed. Name the exact paths to delete.")


def cd_target(tokens: list[str]) -> list[str]:
    """Where a `cd` / `Set-Location` / `pushd` segment may move to ([] for anything else, `cd -` and `popd`, which
    only go back to a folder the command was already in)."""
    tokens = strip_wrappers(tokens)
    if not tokens or program(tokens[0]) not in CD_COMMANDS or tokens[1:] == ["-"]:
        return []
    for arg in tokens[1:]:
        option, has_value, value = arg.partition(":")
        if has_value and option.lower() in ("-path", "-literalpath"):  # Set-Location -Path:C:\dev
            return [value]
        if not arg.startswith("-") and arg.lower() != "/d":  # cmd's `cd /d C:\dev`
            return [arg]
    return ["~"]  # bash's bare `cd` goes home (PowerShell's stays, and the folder it was in is still judged)


def after_assignment(tokens: list[str]) -> list[str]:
    """PowerShell runs an assignment's value as a command: the tokens after `$o =` (or a glued `$o=`), also inside
    a hashtable opened on the same line (`$h = @{ a = git … }`)."""
    while tokens:
        if tokens[0] == "@{":
            tokens = tokens[1:]
        elif len(tokens) > 2 and PS_ASSIGN_OP.fullmatch(tokens[1]):
            tokens = tokens[2:]
        elif glued := PS_ASSIGN_GLUED.match(tokens[0]):
            rest = tokens[0][glued.end() :]
            tokens = ([rest] if rest else []) + tokens[1:]
        else:
            break
    return tokens


def check_tokens(tokens: list[str], powershell: bool, depth: int, folders: tuple[Path | None, ...] = (None,)) -> None:
    if depth > MAX_DEPTH:  # `uv run ` a thousand times was a RecursionError, and the guard failed open
        raise Ask("This command is nested deeper than the guard reads; check what it runs.")
    if powershell:
        tokens = after_assignment(tokens)
    tokens, wrapper_folders = unwrap(tokens)
    folders = moved(folders, wrapper_folders)  # env -C /c/dev rm -rf wholagged
    if not tokens:
        return
    name, args = program(tokens[0]), tokens[1:]
    if PY_TOOLS.match(name):
        raise Blocked(f"`{name}` is not used here: uv is mandatory (uv add / uv remove / uv sync / uvx).")
    if PY_INTERPRETERS.match(name):
        raise Blocked(
            "Bare `python` is not used here: run `uv run python ...` (project code) "
            "or `uv run --no-project python ...` (stand-alone scripts)."
        )
    if name == "uv":
        start = 0
        while start < len(args) and args[start].startswith("-"):  # global options: `uv --quiet run …`
            option, has_inline, _ = args[start].partition("=")
            start += 2 if option in UV_RUN_VALUE_OPTS and not has_inline else 1
        options, args = args[:start], args[start:]
        if args[:1] == ["pip"] and args[1:2] and args[1] in ("install", "uninstall", "sync"):
            raise Blocked("`uv pip install` bypasses uv.lock. Use `uv add` / `uv remove` / `uv sync`.")
        if args[:1] == ["run"]:
            inner = after_uv_run(args[1:])
            if inner and not PY_INTERPRETERS.match(program(inner[0])):
                options += args[1 : len(args) - len(inner)]
                uv_folders = moved(folders, option_values(options, {"--directory"}))  # uv run --directory /c/dev
                check_tokens(inner, powershell, depth + 1, uv_folders)
        return
    nested = nested_command(name, args)
    if nested is not None:
        check_command(nested[0], powershell=nested[1], depth=depth + 1, folders=folders, comments=name != "cmd")
    elif name == "git":
        check_git(args)
    elif name == "gh":
        check_gh(args)
    elif name.startswith("git-credential-") and "get" in args:  # a helper run by hand, as git would
        raise credential_ask(f"{name} get")
    elif name in ("rm", "remove-item", "ri", "del", "rd", "rmdir", "erase"):
        check_delete(name, args, folders)


def join_continued_lines(text: str, powershell: bool) -> str:
    """A continued line made one: bash drops `\\⏎`, PowerShell reads `` `⏎ `` as a space. Not inside single quotes,
    where both keep it: `cmd /c 'rd /s /q C:\\⏎x'` hands cmd the root `C:\\`, then `x`."""
    escape = "`" if powershell else "\\"
    out: list[str] = []
    single = double = False
    i = 0
    while i < len(text):
        char = text[i]
        if char == escape and not single:
            newline = 3 if text.startswith("\r\n", i + 1) else 2 if text.startswith("\n", i + 1) else 0
            if newline:
                out.append(" " if powershell else "")
                i += newline
                continue
            out.append(text[i : i + 2])  # an escaped character: `\'` opens no quote
            i += 2
            continue
        if char == "'" and not double:
            single = not single
        elif char == '"' and not single:
            double = not double
        out.append(char)
        i += 1
    return "".join(out)


def cut_heredocs(text: str) -> tuple[str, list[str]]:
    """The text without heredoc bodies and their end lines (input for a command, not commands), and the bodies of
    unquoted ones (`<<EOF`), where the shell still runs `$(…)` and backticks. The start line stays: the shell runs
    what follows `<<EOF` on it (`cat <<'X' && git push -f`). An end marker that never comes cuts nothing, as before.
    Each line is read once: a regex retried from every `<<` ran past the hook's timeout on long input (WL-138).
    A body never runs past where bash ends it, or it would hide commands: a start counts only outside quotes and
    comments, a bare word ends where bash's does (`<<EOF.` is no `EOF` heredoc), and any line whose first word is
    the marker ends it (`EOF)` ends a heredoc inside `$(…)`); ending too early only makes the guard read more."""
    lines = text.split("\n")
    ends: dict[str, list[int]] = {}  # a line's first word → where such lines sit: the end markers a heredoc may find
    for number, line in enumerate(lines):
        if first := LEADING_WORD.match(line):
            ends.setdefault(first.group(1), []).append(number)
    kept: list[str] = []
    expanding: list[str] = []
    number = 0
    while number < len(lines):
        line = lines[number]
        last = number
        cut: list[tuple[int, int]] = []
        for start in heredoc_starts(line):  # `cat <<A <<B`: B's body follows A's
            found = ends.get(start.group(2) or start.group(4), [])
            following = bisect.bisect_right(found, last)
            if following == len(found):
                break
            if not (start.group(1) or start.group(3)):
                expanding.append("\n".join(lines[last + 1 : found[following]]))
            last = found[following]
            cut.append(start.span())
        for begin, end in reversed(cut):
            line = line[:begin] + line[end:]
        kept.append(line)
        number = last + 1
    return "\n".join(kept), expanding


def heredoc_starts(line: str) -> list[re.Match[str]]:
    """The `<<WORD`s bash reads on a line: not inside quotes or a comment (`echo "<<EOF"`, `cat <<EOF # <<X`)."""
    if "<<" not in line:
        return []
    comments = [False] * len(line)
    mask = quote_mask(line, False, comments)
    return [start for start in HEREDOC_START.finditer(line) if not mask[start.start()] and not comments[start.start()]]


def cut_herestrings(text: str) -> tuple[str, list[str]]:
    """PowerShell here-strings (`@'⏎…⏎'@`, `@"⏎…⏎"@`) made `''`, and the bodies of `@"` ones, whose `$(…)` runs.
    The closing `'@` / `"@` starts its line; read line by line, as `cut_heredocs()`."""
    lines = text.split("\n")
    closers: dict[str, list[int]] = {"'": [], '"': []}
    for number, line in enumerate(lines):
        if line[:2] in ("'@", '"@'):
            closers[line[0]].append(number)
    kept: list[str] = []
    expanding: list[str] = []
    number = 0
    while number < len(lines):
        line = lines[number].removesuffix("\r")
        quote = line[-1:] if line[-2:] in ("@'", '@"') else ""
        found = closers.get(quote, [])
        following = bisect.bisect_right(found, number)
        if not quote or following == len(found):
            kept.append(lines[number])
            number += 1
            continue
        end = found[following]
        if quote == '"':
            expanding.append("\n".join(lines[number + 1 : end]))
        kept.append(line[:-2] + "''" + lines[end][2:])
        number = end + 1
    return "\n".join(kept), expanding


def quoted_substitutions(text: str, powershell: bool, everywhere: bool = False) -> list[str]:
    """The commands a shell runs from inside a double-quoted word: bash's `$(…)` and `` `…` ``, PowerShell's
    `$(…)` (WL-138: `curl -H "Authorization: token $(gh auth token)"`). Unquoted ones are parts of their own already
    (`split_commands()`); single quotes and escapes (`\\$(`, `` `$( ``) run nothing. `everywhere`: the whole text
    expands, quotes or not (an unquoted heredoc's body, a PowerShell `@"` here-string's)."""
    escape = "`" if powershell else "\\"
    found: list[str] = []
    single, double = False, everywhere
    i = 0
    while i < len(text):
        char = text[i]
        if char == escape and not single:
            i += 2
            continue
        if double and text.startswith("$(", i):
            end = closing_paren(text, i + 2, escape)
            found.append(text[i + 2 : end])
            i = end + 1
            continue
        if double and char == "`" and not powershell:
            end = i + 1
            while end < len(text) and text[end] != "`":
                end += 2 if text[end] == "\\" else 1
            found.append(text[i + 1 : end])
            i = end + 1
            continue
        if not (single or double or powershell) and text.startswith("$'", i):
            i = ansi_c_end(text, i)
            continue
        if char == "'" and not double:
            single = not single
        elif char == '"' and not single and not everywhere:
            double = not double
        i += 1
    return found


def ansi_c_end(text: str, start: int) -> int:
    """Just past bash's `$'…'` at `start`, a quote in which `\\` escapes (`$'it\\'s'`): read as a plain `'`, its
    `\\'` closed it and the quotes after it were read the wrong way round."""
    i = start + 2
    while i < len(text) and text[i] != "'":
        i += 2 if text[i] == "\\" else 1
    return i + 1


def closing_paren(text: str, start: int, escape: str) -> int:
    """Where the `$(` before `start` closes, with its own quotes and escapes: `"$(echo ')'; rm -rf /)"` runs the
    `rm`. The end of the text if it never closes."""
    depth, single, double = 1, False, False
    i = start
    while i < len(text):
        char = text[i]
        if char == escape and not single:
            i += 2
            continue
        if escape == "\\" and not (single or double) and text.startswith("$'", i):
            i = ansi_c_end(text, i)
            continue
        if char == "'" and not double:
            single = not single
        elif char == '"' and not single:
            double = not double
        elif not single and not double and char in "()":
            depth += 1 if char == "(" else -1
            if not depth:
                return i
        i += 1
    return len(text)


def downloads_into_a_shell(text: str) -> bool:
    """A downloader word with a later `| sh` (or iex, python …) on the same line: lines split at `\\n` only, as
    the shell reads them."""
    for line in text.split("\n"):
        if (download := DOWNLOADER.search(line)) and INTO_A_SHELL.search(line, download.end()):
            return True
    return False


def check_command(command: str, powershell: bool = False, depth: int = 0,
                  folders: tuple[Path | None, ...] = (None,), comments: bool = True, inner: bool = False) -> None:
    """`inner`: a substitution, a slice of a command already scanned for secrets and cut of its heredocs."""
    if depth > MAX_DEPTH:  # an ask, not a pass: `cmd /c ` six times around a write would have run unseen
        raise Ask("This command is nested deeper than the guard reads; check what it runs.")
    body, expanding = command, []
    if not inner:
        scan_text(command, "The command")
        body, expanding = cut_heredocs(command)
        body, more = cut_herestrings(body)
        expanding += more
    substitutions: list[str] = []
    if comments:  # bash and PowerShell; `cmd /c` has no `#` comments, `\` continuations (`C:\⏎` stays a root) or `$(`
        # A continued line is one command. Left in, it split the command, or `\` became a word that hid what
        # followed (GitHub's docs write `gh api \⏎ --method PUT \⏎ /repos/…`), even the repo-delete block (WL-137).
        body = drop_comments(join_continued_lines(body, powershell), powershell)
        substitutions = quoted_substitutions(body, powershell)  # `"$(git push -f)"` runs as well
        substitutions += [found for text in expanding for found in quoted_substitutions(text, powershell, True)]
    plain = blank_quotes(body, powershell)
    if downloads_into_a_shell(plain) or any(pattern.search(plain) for pattern in DOWNLOAD_EXEC):
        raise Blocked("Never run a download directly. Download it, read it, then decide.")
    ask = crash = None
    for segment in split_commands(body, powershell):
        tokens = tokens_of(segment, powershell)
        try:
            check_tokens(tokens, powershell, depth, folders)
        except Ask as exc:  # a later part may still be blocked: an approved ask must not run it
            ask = ask or exc
        except Blocked:
            raise
        except Exception as exc:  # noqa: BLE001 - judge the other parts first: a block or an ask still counts
            crash = crash or exc
        try:
            folders = moved(folders, cd_target(tokens))  # `cd /c/dev && rm -rf wholagged`
        except Exception as exc:  # noqa: BLE001 - as above
            crash = crash or exc
    for text in substitutions:  # last, with every folder a `cd` before them leads to: `cd /c/dev; x="$(rm -rf …)"`
        try:
            check_command(text, powershell=powershell, depth=depth + 1, folders=folders, inner=True)
        except Ask as exc:
            ask = ask or exc
        except Blocked:
            raise
        except Exception as exc:  # noqa: BLE001 - as above
            crash = crash or exc
    if ask and crash:  # the user approves the whole command, so say what wasn't checked
        raise Ask(f"{ask} Another part of this command could not be checked ({type(crash).__name__}).")
    if ask:
        raise ask
    if crash:
        raise crash  # fails open in main(), as before


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def inside_repo(path: str) -> bool:
    try:
        Path(path).resolve().relative_to(ROOT)
    except ValueError:
        return False
    return True


def check_write(tool_input: dict) -> None:
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not path or not inside_repo(path):
        return  # e.g. the private memory directory, the scratchpad
    pieces = [tool_input.get("content"), tool_input.get("new_string"), tool_input.get("new_source")]
    pieces += [e.get("new_string") for e in tool_input.get("edits") or [] if isinstance(e, dict)]
    scan_text("\n".join(p for p in pieces if isinstance(p, str)), f"The text for `{Path(path).name}`")


def decide(event: dict) -> None:
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        check_command(tool_input.get("command") or "", powershell=tool == "PowerShell")
    elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        check_write(tool_input)
    elif EXTERNAL_TOOLS.match(tool):
        scan_text(json.dumps(tool_input, ensure_ascii=False), f"The input for {tool}")
        path = tool_input.get("file_path")
        if tool == "Artifact" and isinstance(path, str):  # the page being published is a local file
            try:
                scan_text(Path(path).read_text(encoding="utf-8", errors="replace")[:5_000_000], f"`{Path(path).name}`")
            except OSError:
                pass


def enter_session_cwd(event: dict) -> None:
    """The hook starts in the repo (`uv run --directory`, so uv never takes an interpreter from a `.venv` where the
    session happens to be), but a command's relative paths are the session's: judge them from its folder."""
    cwd = event.get("cwd")
    if isinstance(cwd, str) and cwd:
        try:
            os.chdir(cwd)
        except (OSError, ValueError):
            pass  # a folder that is gone (or a NUL in the name): relative paths are judged from the repo


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        enter_session_cwd(event)
        decide(event)
    except Ask as exc:
        decision = {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                    "permissionDecisionReason": f"guard.py: {exc}"}
        print(json.dumps({"hookSpecificOutput": decision}))
    except Blocked as exc:
        if exc.private and EXTERNAL_TOOLS.match(str(event.get("tool_name", ""))):
            # Only the user may approve sending their details to an outside service.
            decision = {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                        "permissionDecisionReason": f"guard.py: {exc}"}
            print(json.dumps({"hookSpecificOutput": decision}))
            return 0
        print(f"Blocked by .claude/hooks/guard.py: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - fail open, see the module docstring
        print(f"guard.py warning (call allowed): {type(exc).__name__}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

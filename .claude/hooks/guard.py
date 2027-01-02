"""PreToolUse guard (CLAUDE.md rules 4, 9 and uv only: never break or lose work).

Shell commands (Bash, PowerShell), including commands nested in `uv run`, `bash -c`,
`powershell -Command` and `cmd /c`. Blocked (exit code 2, the reason goes to Claude on stderr):
- pip / venv / poetry / conda and bare `python`: this project uses uv only;
- force / mirror / delete pushes, skipped git hooks, and commands that throw work away
  (`reset --hard`, `clean`, `checkout .`, `restore .`, `stash drop|clear`, `branch -D`);
- recursive deletes of a root, the home folder, the repo, `.git` or a folder that holds them;
- running a download directly (`curl ... | sh`, `iex (irm ...)`, `bash <(curl ...)`);
- npm code nobody has read (WL-173): `npx`, `npm exec`, and an npm install, `ci` or update without `--ignore-scripts`;
- a text file of the repo written by PowerShell (`Set-Content`, `Out-File`, `>` …), which breaks Armenian and Russian
  (WL-173; asked where the guard can't see which file it is);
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
  outside environment `store`;
- a private key or a credential file named by any command (WL-139): anything in an `.ssh` folder but its public files,
  `.git-credentials`, gh's `hosts.yml`, Wrangler's login, `.env` and the rest of SECRET_FILE_RE's names but `*.pub`,
  also in code given to an interpreter (.claude/rules/guard-credentials.md);
- the same file opened by the Read or Grep tool (WL-140): Read's `file_path`, Grep's `path` and `glob`;
- an encoded PowerShell command (`-EncodedCommand`), and a command the guard can't read within HOOK_SECONDS.

File writes (Edit, Write, MultiEdit, NotebookEdit) inside the repo: secrets and private details are blocked, and so
are rules or skills where only one of the two agents would read them, and an edit of CLAUDE.md, AGENTS.md or GEMINI.md
while the three differ (`check_shared_setup()`, WL-163).
External tools (web, artifacts, MCP connectors): secrets are blocked; private details make Claude Code ask
the user first (permissionDecision "ask"), since only the user may approve sending them.

Gemini's calls in Antigravity come here too, through antigravity.py, which turns them into Claude Code's events.

Private details are never stored in this public repo. They are read from ~/.claude/private-patterns.txt
(one literal per line, `#` starts a comment) or from the file named by WHOLAGGED_PRIVATE_PATTERNS.

The guard fails open: if it crashes, it prints a warning and lets the call run, so a bug here can't lock
the session. tests/test_claude_hooks.py covers it.
"""

from __future__ import annotations

import bisect
import fnmatch
import itertools
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path, PurePosixPath
from typing import NamedTuple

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
# `.credentials.json`: Claude Code's own login on Windows and Linux; `_netrc`: curl's and git's `.netrc` on Windows.
CREDENTIAL_FILE_NAMES = (
    r"\.env(\..+)?|\.dev\.vars|\.pypirc|\.npmrc|\.netrc|_netrc|\.git-credentials|id_(rsa|ed25519|ecdsa)(\.pub)?"
    r"|\.?credentials[^/]*\.json|secrets?\.[a-z]+|settings\.local\.json|private-patterns\.txt"
)  # `private-patterns.txt`: the owner's private details the guard reads (WL-139 audit)
KEY_EXTENSIONS = r"pem|key|pfx|p12|keystore|jks"
SECRET_FILE_RE = re.compile(rf"(?i)(^|/)({CREDENTIAL_FILE_NAMES})$|\.({KEY_EXTENSIONS})$")
# A command that names a private key or a credential file asks first (WL-139): reading it puts the secret into the
# transcript. SECRET_FILE_RE's names but public keys, gh's token file (`hosts.yml`), git's and AWS's `credentials`,
# anything in an `.ssh` folder but its public files, and Wrangler's login (`.wrangler/config/`).
CREDENTIAL_NAME = re.compile(rf"(?i)^(?:{CREDENTIAL_FILE_NAMES}|hosts\.yml|credentials)$")
KEY_FILE = re.compile(rf"(?i).\.(?:{KEY_EXTENSIONS})$")  # `server.key`, `.tls.key`; not a bare `.key`
PUBLIC_SSH_FILE = re.compile(r"(?i)^(?:.+\.pub|known_hosts(?:\.old)?|config|authorized_keys2?)$")
# A home folder as `names_credential()` sees it (lower case, no leading `/`): Windows' (and its old `Documents and
# Settings` junction), Linux's, macOS', root's, or a `~` / variable left unexpanded.
HOME_FOLDER = re.compile(
    r"(?:[a-z]:/)?(?:home|users|documents and settings)/[^/]+|root|~[^/]*|\$\{?(?:home|userprofile)\}?|%userprofile%"
)
HOME_SAMPLES = ("c:/users/x", "home/x", "users/x", "root", "c:/documents and settings/x")  # `is_home()`
SHORT_NAME = re.compile(r"([^~./\s]{1,6})~\d{1,6}(?:\.([^./]{1,3}))?")  # Windows' 8.3 name: `ssh~1`, `id_ed2~1.pub`
# `--file=x`, `-Path:x`, `dd if=x`, `gh api -F k=@x`. A name part can't start with `-`: `-*[\w.-]+` backtracked n² on
# a word of dashes, and 64 kB of them ran the hook past its timeout (WL-139 review).
OPTION_VALUE = re.compile(r"-*[\w.][\w.-]*[=:](.+)", re.DOTALL)
GLUED_SHORT = re.compile(r"-[A-Za-z](.+)", re.DOTALL)  # `curl -d@.env`, `curl -T.env`
REDIRECT_PREFIX = re.compile(r"^\d*[<>&]+")  # `<x`, `0<x`, `2>x`
PATHLIKE = re.compile(r"(?:~|/|\$|%|[A-Za-z]:[\\/])")  # text that starts like a path is judged all the same
NO_READ = {"test", "[", "test-path", "stat", "touch"}  # name a file without reading it or printing its name
FIND_EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
FIND_NAME_TESTS = {"-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename"}
# Code given to an interpreter (`python -c`, or a heredoc fed to one) is searched for an SSH folder or a credential
# file's name: `Path.home() / '.ssh' / 'id_rsa'` shows no path a word could match (WL-139 audit).
INTERPRETER_NAME = re.compile(r"python[\d.]*|pythonw|py|node|deno|bun|perl|ruby|php|osascript")
INTERPRETERS = r"python[\d.]*|pythonw|py|node|deno|bun|perl|ruby|php|osascript|bash|sh|zsh|dash|ksh|pwsh|powershell"
# A heredoc's start line that feeds an interpreter, `uv run … -` too (uv reads a script from its input).
INTERPRETER_LINE = re.compile(rf"(?i)(?:^|[\s/\\|;&(])(?:{INTERPRETERS})(?:\.exe)?(?=[\s;&|)]|$)")
UV_RUN = re.compile(r"(?i)(?:^|\s)uv(?:\.exe)?\s+run\b")  # with a `-` word: `feeds_interpreter()`
STDIN_WORD = re.compile(r"(?:^|\s)-(?=\s|$)")
INTERPRETER_WORD = re.compile(rf"(?i)(?:^|[\s/\\])(?:{INTERPRETERS}|uv)(?:\.exe)?(?=\s|$)")  # a pipe's reader
SHOPT = re.compile(r"\bshopt\s")  # `shopt -s dotglob` (`uses_dotglob()`)
FIND_REGEX_HINT = re.compile(r"(?i)ssh|id_|credential|netrc|npmrc|pypirc|hosts|env|wrangler|pem|key|pfx|p12")
MAX_PATH_CHARS = 4096  # PATH_MAX: a longer word is no path the guard judges, so it asks
MAX_PATH_PARTS = 256
CODE_CREDENTIAL = re.compile(
    r"(?i)\.ssh\b|\.git-credentials|\bhosts\.yml\b|\.credentials\.json|(?<![\w.-])\.env\b(?![\w-])"
    r"|(?<![\w.])[._]netrc\b|\.npmrc\b|\.pypirc\b|\.dev\.vars\b|\.wrangler\b|\bid_(?:rsa|ed25519|ecdsa|dsa)\b(?!\.pub)"
    r"|\bsettings\.local\.json\b"
)
# Wildcard names guessed against where the guard doesn't read the folder (`*/.e*`): one of each kind.
CREDENTIAL_SAMPLES = (
    ".env", ".dev.vars", ".git-credentials", ".netrc", "_netrc", ".npmrc", ".pypirc", "hosts.yml", "credentials",
    ".credentials.json", "credentials.json", "secrets.json", "settings.local.json", "id_rsa", "id_ed25519", "id_ecdsa",
    "x.pem", "x.key", "x.pfx", "x.p12", "x.keystore", "x.jks",
)
# For Grep's `glob` (`glob_picks_credential()`): more names, and those of ordinary files. A glob that matches one of
# the latter takes in a whole common type (`*.json`, `**/*.yml`), not a credential.
GLOB_SAMPLES = (*CREDENTIAL_SAMPLES, ".env.local", "secret.yaml", "secrets.yaml", "secrets.yml", "credentials-x.json",
                "private-patterns.txt")
ORDINARY_SAMPLES = ("x.json", "x.yml", "x.yaml", "x.txt")
HARMLESS_NAME = re.compile(r"(?i)\.(?:pyi?|[jt]sx?|md|html|example|sample|template)$")  # `credentials_in()`
MAX_IGNORED = 20  # credential files in one repo folder that `skipped_by_grep()` asks git about, in one call
FOLDER_LISTERS = {"ls", "dir", "gci", "get-childitem"}  # may name the `.ssh` folder, never a key in it
# Options whose value is text, never a file (`text_words()`): a message, a jq filter or template, a title, notes, a
# test selection; `git log`'s pickaxe and filters too.
TEXT_OPTIONS = {
    "git": {"-m", "--message"},
    "gh": {"-q", "--jq", "-t", "--template", "--title", "-b", "--body", "-n", "--notes"},
    "pytest": {"-k", "-m"},
}
GIT_LOG_COMMANDS = {"log", "show", "whatchanged", "reflog", "shortlog"}
GIT_NO_READ = {"check-ignore", "check-attr", "ls-files", "status"}  # name files, print no content
GIT_LOG_TEXT = {"-S", "-G", "--grep", "--author", "--committer"}
# A search, a stream editor or jq takes a pattern before its files (`search_pattern()`): per program, the options that
# take the next word(s), so `grep -A 3 '\.env' f` finds the pattern. Select-String's and findstr's in lower case.
SEARCH_VALUE_OPTIONS = {
    "grep": {opt: 1 for opt in (
        "-A", "-B", "-C", "-m", "-d", "-D", "--after-context", "--before-context", "--context", "--max-count",
        "--directories", "--devices", "--label", "--include", "--exclude", "--exclude-dir", "--exclude-from",
        "--binary-files", "--group-separator",
    )},
    "rg": {opt: 1 for opt in (
        "-A", "-B", "-C", "-m", "-M", "-t", "-T", "-g", "-j", "-E", "-r", "-d", "--after-context", "--before-context",
        "--context", "--max-count", "--max-columns", "--type", "--type-not", "--glob", "--iglob", "--threads",
        "--encoding", "--replace", "--max-depth", "--ignore-file", "--sort", "--sortr", "--colors", "--max-filesize",
        "--path-separator", "--pre", "--pre-glob", "--type-add", "--type-clear", "--context-separator", "--engine",
        "--field-match-separator", "--field-context-separator", "--dfa-size-limit", "--regex-size-limit",
    )},
    "select-string": {opt: 1 for opt in ("-path", "-literalpath", "-context", "-encoding", "-include", "-exclude",
                                         "-culture")},
    "findstr": {},
    "sed": {"-l": 1, "--line-length": 1},
    "awk": {"-v": 1, "-F": 1, "--assign": 1, "--field-separator": 1},
    "jq": {"--arg": 2, "--argjson": 2, "--slurpfile": 2, "--rawfile": 2, "-L": 1, "--indent": 1},
}
SEARCH_ALIASES = {"egrep": "grep", "fgrep": "grep", "sls": "select-string", "gawk": "awk", "gojq": "jq", "jaq": "jq",
                  "yq": "jq"}
PATTERN_VALUE_OPTIONS = {"-e", "--regexp", "--expression", "-pattern", "--source"}  # the pattern itself
LONG_PATTERN_OPTIONS = ("--regexp", "--expression", "--source", "--file", "--from-file")
SELECT_STRING_SWITCHES = ("-casesensitive", "-simplematch", "-notmatch", "-allmatches", "-list", "-quiet", "-raw",
                          "-noemphasis")
PATTERN_FILE_OPTIONS = {"-f", "--file", "--from-file"}  # a file of patterns: judged, and no word is the pattern
MAX_GLOBS = 64  # folder reads for wildcards in one command, so a crafted one can't run past the hook's 30 s
GLOB_SECONDS = 5.0  # and the time they may take
WRITE_SECONDS = 5.0  # for PowerShell's writes: the other rules come after them
CD_SECONDS = 3.0  # to follow a command's `cd`s (`moved()`)
HOOK_SECONDS = 20.0  # all the guard may spend on one command before it asks (the hook times out at 30 s)
MAX_FOLDER_NAMES = 4096  # names read from one folder; past them its wildcards are guessed (`globbed()`)
MAX_GREP_NAMES = 50_000  # the same for the one or two folders a Grep searches (`credentials_in()`)
MAX_NAME = 255  # a longer path part is no file name: not matched as a pattern (fnmatch compiles each)
DOCUMENT_RE = re.compile(r"(?i)\.(pdf|docx?|xlsx?|xlsm|ods|odt|rtf|csv)$")
# Store packages and resource indexes (WL-82): build output, and a Store build holds the Partner Center identity
# compressed or in UTF-16, where the text scan can't see it.
PACKAGE_RE = re.compile(r"(?i)\.(msix|msixbundle|msixupload|appx|appxbundle|appxupload|pri)$")

PY_TOOLS = re.compile(r"^(pip|pip3|pip3\.\d+|pipx|pipenv|poetry|virtualenv|conda|mamba)$")
PY_INTERPRETERS = re.compile(r"^(python|python3|python3\.\d+|pythonw|py)$")
WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "nice", "xargs", "&", "call", "start", "timeout",
            "stdbuf", "ionice", "flock", "chronic"}
POSIX_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
POWERSHELLS = {"powershell", "pwsh"}
# PowerShell's own parameters that take a value, by any unambiguous prefix (`-ex Bypass`), and their aliases.
PS_VALUE_PARAMS = ("-executionpolicy", "-version", "-inputformat", "-outputformat", "-windowstyle",
                   "-configurationname", "-configurationfile", "-psconsolefile", "-workingdirectory", "-settingsfile")
PS_VALUE_ALIASES = {"-ep", "-ex", "-if", "-of", "-wd", "-v", "-w", "-o", "-inp", "-config"}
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
BRACE_LIST = re.compile(r"\{([^{},]*,[^{}]*)\}")  # up to its first comma: `[^{}]*,` was n² on `{,,,…` (WL-139 audit)
# A redirection before the command (`<x git push -f`, `2>/dev/null git …`): bash runs the command after it. Its target
# is glued (`<x`) or the next word (`< x`).
REDIRECTION = re.compile(r"\d*(?:<<<|<>|[<>]&|>>|&>>?|[<>])(.*)", re.DOTALL)
GLUED_REDIRECTION = re.compile(r"(\d*(?:<<<|<>|[<>]&|>>|&>>?|[<>]))")  # `split_redirections()`
CD_COMMANDS = {"cd", "chdir", "set-location", "sl", "pushd", "push-location"}
CD_UNDONE = re.compile(r"(?i)\(|\bpop(?:d|-location)\b|\b(?:cd|chdir|pushd)\s+-(?![\w-])")  # a subshell, or a way back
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
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "ionice": {"-c", "--class", "-n", "--classdata", "-t"},
    "flock": {"-w", "--timeout", "-E", "--conflict-exit-code"},
    "stdbuf": {"-i", "--input", "-o", "--output", "-e", "--error"},
}
WRAPPER_POSITIONALS = {"timeout": 1, "flock": 1}  # `timeout 60 git push -f`, `flock /tmp/x git …`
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
# npm (WL-173), by npm 12's own list (`lib/utils/cmd-list.js`): what installs or rebuilds packages, and so runs their
# install scripts, with its aliases and typos. npm takes an unambiguous start of a name too (`npm_command()`).
NPM_INSTALLS = frozenset({
    "install", "i", "in", "ins", "inst", "insta", "instal", "isnt", "isnta", "isntal", "isntall", "add",
    "ci", "ic", "clean-install", "install-clean", "isntall-clean", "update", "u", "up", "upgrade", "udpate",
    "ud", "install-test", "it", "install-ci-test", "cit", "sit", "si", "clean-install-test", "rebuild", "rb", "link", "ln",
    "dedupe", "ddp", "dd",
    # these two bring the whole tree in line with the lockfile, missing packages included
    "uninstall", "unlink", "remove", "rm", "r", "un", "prune",
})
NPM_RUNS = frozenset({"exec", "x"})  # `npx` by another name
NPM_CREATES = frozenset({"init", "create", "cr", "innit"})  # with a name after it: `npm create vite` runs `create-vite`
# Every option of npm 12 that takes a value (its `definitions.js`), so that value isn't taken for the command.
NPM_VALUE_OPTS = frozenset({
    "--_auth", "--access", "--allow-directory", "--allow-file", "--allow-git", "--allow-remote", "--allow-scripts",
    "--also", "--audit-level", "--auth-type", "--before", "--ca", "--cache", "--cache-max", "--cache-min", "--cafile",
    "--call", "--cert", "--cidr", "--cpu", "--depth", "--diff", "--diff-dst-prefix", "--diff-src-prefix",
    "--diff-unified", "--editor", "--expect-result-count", "--expires", "--fetch-retries", "--fetch-retry-factor",
    "--fetch-retry-maxtimeout", "--fetch-retry-mintimeout", "--fetch-timeout", "--git", "--globalconfig", "--heading",
    "--https-proxy", "--include", "--init-author-email", "--init-author-name", "--init-author-url", "--init-license",
    "--init-module", "--init-type", "--init-version", "--init.author.email", "--init.author.name", "--init.author.url",
    "--init.license", "--init.module", "--init.version", "--install-strategy", "--key", "--libc", "--local-address",
    "--location", "--lockfile-version", "--loglevel", "--logs-dir", "--logs-max", "--maxsockets", "--message",
    "--min-release-age", "--min-release-age-exclude", "--name", "--node-gyp", "--node-options", "--noproxy", "--omit",
    "--only", "--orgs", "--orgs-permission", "--os", "--otp", "--pack-destination", "--package", "--packages",
    "--packages-and-scopes-permission", "--password", "--prefix", "--preid", "--provenance-file", "--proxy", "--reg",
    "--registry", "--replace-registry-host", "--save-prefix", "--sbom-format", "--sbom-type", "--scope", "--scopes",
    "--script-shell", "--searchexclude", "--searchlimit", "--searchopts", "--searchstaleness", "--shell", "--tag",
    "--tag-version-prefix", "--token-description", "--umask", "--user-agent", "--userconfig", "--viewer", "--which",
    "--workspace", "--browser", "--edit-dir", "--extension-file",
    "--global-ignore-file", "--patches-dir", "--to", "-C", "-L", "-c", "-m", "-w",
})
NPM_CLI = {"npm-cli.js": "npm", "npx-cli.js": "npx"}  # `node …/npm/bin/npm-cli.js ci`
OTHER_JS_MANAGERS = frozenset({"pnpm", "pnpx", "yarn", "yarnpkg", "bunx", "corepack"})
BUN_INSTALLS = frozenset({"x", "create", "add", "install", "i", "update"})  # `bun x.ts` runs a file of the repo
JS_LOOKS = {"--version", "-v", "--help", "-h"}  # a program given only these runs no package
# PowerShell writes (WL-173), by what 5.1 itself does with each spelling. `[^{}\n]*` in `${…}`: without the `{` it read
# to the end from every `${`, n² (42 s for 200 kB).
PS_TOKEN = re.compile(
    r"""(?P<single>'[^']*+')|(?P<double>"(?:[^"`]|`.)*+")|(?P<open>[$@]?\()|(?P<close>\))|(?P<end>[;|&\n{}])"""
    r"""|(?P<space>[^\S\n]+)|(?P<redirect>>>?(?:&\d)?)"""
    r"""|(?P<text>(?:`.|\$\{[^{}\n]*\}|[^\s'"();|&{}>`$@]|[$@](?!\())++|.)""", re.DOTALL)
PS_STREAM = re.compile(r"[1-6*]")  # `2>x`, `*>x`; in `echo 12>x` it is text
PS_ASSIGNED = re.compile(r"(?:\[[\w.\[\]]+\])?\$(?:(\w+):)?(\w+)(?:([^\w\s=]{0,2}=)(.*))?", re.DOTALL)
PS_OPERATOR = re.compile(r"[^\w\s=]{0,2}=")  # `=`, `+=`, `??=`
PS_NAME = re.compile(r"\$(?:\{(?:(\w+):)?(\w+)\}|(?:(\w+):)?(\w+))(\.\w+)?")
PS_PATH_OF = re.compile(r"(?i)\.(?:path|fullname|providerpath)$")  # `$f.FullName`, `(Resolve-Path x).Path`: the path itself
PS_TEMP = re.compile(r"(?i)\[(?:system\.)?io\.path\]::gettemp(?:path|filename)$")
PS_COMBINE = re.compile(r"(?i)\[(?:system\.)?io\.path\]::combine$")
PS_IO_WRITE = re.compile(r"(?i)\[(?:system\.)?io\.file\]::((?:write|append)\w*)$")
PS_OPTION = re.compile(r"-([A-Za-z]+)(?::(.*))?", re.DOTALL)
PS_WRITERS = frozenset({"set-content", "sc", "add-content", "ac", "out-file", "tee-object", "tee"})
PS_FILE_PARAMS = ("-path", "-filepath", "-literalpath", "-pspath", "-lp")
PS_SWITCHES = ("-append", "-force", "-noclobber", "-nooverwrite", "-nonewline", "-passthru", "-whatif", "-wi", "-confirm",
               "-cf", "-asbytestream", "-usetransaction", "-usetx", "-verbose", "-vb", "-debug", "-db")
PS_SAME_PATH = frozenset({"resolve-path", "rvpa", "convert-path", "cvpa", "get-item", "gi"})  # give back their argument
PS_MAKERS = frozenset({"new-item", "ni", "mkdir", "md"})  # give back what they made
UNSEEN = "\0"  # stands for a part of a path the guard can't read; no path holds one
LISTED = "\1"  # a comma outside quotes, which parts two names
UNSEEN_PART = re.compile(r"[\0$]")  # a `$` still there: bash fills it in before PowerShell sees it
PS_PROVIDER = re.compile(r"(?i)^(?:microsoft\.powershell\.core[\\/])?filesystem::")
NOT_A_FILE = re.compile(r"(?i)(?:nul$|\w{2,}:)")  # `NUL`, `env:X`, `variable:x`
BINARY_FILE = re.compile(r"(?i)\.(?:png|ico|jpe?g|gif|webp|bmp|zip|gz|whl|exe|dll|pyd|pyc|msix|pri|ttf|otf|woff2?)$")
EXTERNAL_TOOLS = re.compile(r"^(WebFetch|WebSearch|Artifact|ArtifactComments|mcp__.+)$")
# The repo as `gh api` names it: owner/repo, one variable for both (`$GH_REPO`), or its numeric id, which GitHub
# serves the same endpoints under (`repositories/1467055670/…`).
REPO_PART = r"(?i)^/?(?:repos/(?:[^/]+/[^/]+|[^/]*\$[^/]*)|repositories/[^/]+)"
REPO_API_PATH = re.compile(REPO_PART + r"/?$")
# The repo's security settings (rule 9, .claude/rules/ci.md) and who may push to or own it: a write asks first
# (WL-137). So does publishing a private report before its fix is out (WL-93). Not a block, since pin bumps (ci.md)
# and finish-task's last step for a reported flaw write here on purpose.
SECURITY_ENDPOINTS = (
    "actions/permissions", "actions/oidc", r"actions/runs/[^/]+/(?:approve|pending_deployments)", "environments",
    "rulesets", r"branches/[^/]+/protection", "immutable-releases", "vulnerability-alerts", "automated-security-fixes",
    "private-vulnerability-reporting", "security-advisories", "secret-scanning", "dependabot/alerts",
    "(?:actions|dependabot|agents|codespaces)/secrets", "collaborators", "invitations", "keys", "transfer", "hooks",
)
GIT_REFS_PATH = re.compile(REPO_PART + r"/git/refs/")  # `gh api` spellings of a force push or a deleted branch/tag
SECURITY_API_PATH = re.compile(REPO_PART + "/(?:" + "|".join(SECURITY_ENDPOINTS) + ")(?:/|$)")
# The account's own keys and secrets (WL-138): an SSH or signing key pushes to every repo, a Codespaces secret can be
# granted to this one.
USER_API_PATH = re.compile(r"(?i)^/?user/(?:keys|gpg_keys|ssh_signing_keys|codespaces/secrets|installations)(?:/|$)")
GH_AUTH_VALUE_OPTS = {"-h", "--hostname", "-s", "--scopes", "-r", "--remove-scopes", "-p", "--git-protocol"}
READ_METHODS = {"GET", "HEAD"}
# Someone else's pull request (WL-174): the branch GitHub keeps for it, and its merge through the API.
PULL_REF = re.compile(r"(?i)(?:^|[+:/])pull/[^/:]+/(?:head|merge)(?::|$)|^\+?(?:refs/)?pull/")
MERGE_API_PATH = re.compile(REPO_PART + r"/pulls/[^/]+/merge(?:/|$)")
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


class WriteAsk(Ask):
    """A PowerShell write the guard can't place (WL-173). It gives way to any other ask, in a nested command too: the user
    approves the whole command after reading one reason, and a token's or a key's matters more (`weightier()`)."""


def weightier(held: Ask | None, new: Ask) -> Ask:
    return new if held is None or (isinstance(held, WriteAsk) and not isinstance(new, WriteAsk)) else held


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
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
        timeout=HOOK_SECONDS,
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
        elif comments is not None and (c == "#" or (powershell and command.startswith("<#", i))) and (
                i == 0 or command[i - 1] in " \t\r\n;|&(){"):
            closing = "\n" if c == "#" else "#>"  # PowerShell's `<# … #>` (WL-173); never closed, it runs nothing at all
            end = command.find(closing, i)
            end = len(command) if end < 0 else end + (0 if c == "#" else 2)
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
    """A part's words. Bash's `$'…'` is read as `'…'` (`cat $'.env'`), and a redirection glued to a word is a word of
    its own (`cat<.env`, `.env>&2`, `git<x push`: `split_redirections()`)."""
    if not powershell:
        segment = segment.replace("$'", "'")
    posix = not powershell and "\\" not in segment  # Windows paths would lose their backslashes
    try:
        tokens = [t if posix else without_quotes(t) for t in shlex.split(segment, posix=posix)]
    except ValueError:
        tokens = segment.split()
    return split_redirections(tokens)


def without_quotes(word: str) -> str:
    """A word without the quotes around it, of one kind only: `"'x' | Out-Null; git push -f"`, a nested shell's command, lost
    the inner `'` too, and the odd one left hid the push (WL-173)."""
    return word.strip(word[0]) if len(word) > 1 and word[0] == word[-1] and word[0] in "'\"" else word.strip("'\"")


def split_redirections(tokens: list[str]) -> list[str]:
    """Each redirection glued into a word as a word of its own, with its target glued on: `cat<.env` is `cat` `<.env`.
    Not in a word with a space (a quoted message, `-m "a -> b"`)."""
    split: list[str] = []
    for token in tokens:
        pieces = GLUED_REDIRECTION.split(token) if not any(char.isspace() for char in token) else [token]
        if len(pieces) == 1:
            split.append(token)
            continue
        split += [piece for piece in [pieces[0]] + [op + rest for op, rest in zip(pieces[1::2], pieces[2::2],
                                                                                    strict=True)] if piece]
    return split


def without_redirections(tokens: list[str]) -> tuple[list[str], list[str]]:
    """A command's words without its redirections, and those (with their targets): `git push --force >log` is
    `git push --force` to every rule, and `<.env` a word the credential check judges. The first word is the program
    (`unwrap()` has taken any redirection before it)."""
    kept, redirections = tokens[:1], []
    i = 1
    while i < len(tokens):
        if redirect := REDIRECTION.fullmatch(tokens[i]):
            step = 1 if redirect[1] else 2
            redirections += tokens[i : i + step]
            i += step
        else:
            kept.append(tokens[i])
            i += 1
    return kept, redirections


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
        if redirect := REDIRECTION.fullmatch(tokens[0]):  # `<x git push -f` ran the push unseen (WL-139 audit)
            tokens = tokens[1:] if redirect[1] else tokens[2:]
            continue
        name = program(tokens[0])
        if name not in WRAPPERS:
            break
        tokens = tokens[1:]
        if name == "command" and tokens and re.fullmatch(r"-p?[vV]", tokens[0]):
            return [], folders  # `command -v npx` only says where it is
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
        else:
            tokens = tokens[WRAPPER_POSITIONALS.get(name, 0) :]  # timeout's duration, flock's lock file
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
    can fail, run in a subshell or be undone by `cd -` / `popd`), and a delete is judged from all of them. Past
    CD_SECONDS it stops and says so in GLOB_STATE["lost"]: `check_command` asks then."""
    found = list(folders)
    started = time.monotonic()
    for target in targets:
        for folder in folders:
            if GLOB_STATE["cd_left"] <= time.monotonic() - started:  # `cd a; ` 700 times: 50 s (WL-173 audit)
                GLOB_STATE["lost"] = True
                break
            try:
                path = shell_path(target, folder)
            except (OSError, RuntimeError, ValueError):
                continue
            if path not in found:
                found.append(path)
    GLOB_STATE["cd_left"] -= time.monotonic() - started
    return (found[0], *found[1:][-(MAX_FOLDERS - 1) :])  # the session's folder and the newest ones


def program(token: str) -> str:
    return re.split(r"[\\/]", token)[-1].lower().removesuffix(".exe")


def short_flags(tokens: list[str]) -> set[str]:
    return {ch for t in tokens if re.match(r"^-[A-Za-z]+$", t) for ch in t[1:]}


def uv_subcommand(args: list[str]) -> int:
    """Where uv's subcommand starts, past its global options (`uv --quiet run …`)."""
    start = 0
    while start < len(args) and args[start].startswith("-"):
        option, has_inline, _ = args[start].partition("=")
        start += 2 if option in UV_RUN_VALUE_OPTS and not has_inline else 1
    return start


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
    if name in POSIX_SHELLS:
        found = shell_command_index(args)
        return None if found is None else ((args[found[1]] if found[1] is not None else ""), False)
    if name in POWERSHELLS:
        return powershell_command(args)
    if name == "cmd":  # `/c`, `/k` and `/r`, any case, glued too: `cmd /cgit push -f` (WL-139 audit)
        for i, arg in enumerate(args):
            if arg[:2].lower() in ("/c", "/k", "/r"):
                return " ".join([arg[2:], *args[i + 1 :]]).strip(), False
    return None


def shell_command_index(args: list[str]) -> tuple[int, int | None] | None:
    """Where a POSIX shell's `-c` option is (in any cluster: `-lc`, `-ec`) and the command it runs (the next word that
    is no option); None for a script (`bash x.sh`). Before WL-139's audit, `bash -lc 'git push -f'` ran unseen."""
    i = 0
    while i < len(args):
        arg = args[i]
        if re.fullmatch(r"[-+][A-Za-z]*c[A-Za-z]*", arg) and arg.startswith("-"):
            command = next((j for j in range(i + 1, len(args)) if not args[j].startswith(("-", "+"))), None)
            return i, command
        if arg == "--" or not arg.startswith(("-", "+")):
            return None
        i += 2 if arg in ("-o", "+o", "-O", "+O") else 1  # `bash -o pipefail -c …`
    return None


def powershell_command(args: list[str]) -> tuple[str, bool] | None:
    """The command PowerShell runs: after `-Command` or any prefix of it (`-c`, `-comm`), `-Command:"…"`,
    `-CommandWithArgs`, with `/` for `-` too, or its first word that is no parameter (Windows PowerShell 5.1 runs
    `powershell "git push -f"`). An encoded command asks; a script (`-File`) is not read (WL-139 audit)."""
    i = 0
    while i < len(args):
        arg = args[i].lower()
        arg = "-" + arg[1:] if arg.startswith("/") else arg
        if arg.startswith("-command:"):
            return " ".join([args[i][len("-command:") :], *args[i + 1 :]]), True
        if not arg.startswith("-"):
            return " ".join(args[i:]), True
        if len(arg) > 1 and ("-command".startswith(arg) or arg in ("-cwa", "-commandwithargs")):
            return " ".join(args[i + 1 :]), True
        if len(arg) > 1 and ("-encodedcommand".startswith(arg) or arg == "-ec"):
            raise Ask("An encoded PowerShell command (`-EncodedCommand`) can't be read: decode it and check it.")
        if len(arg) > 1 and "-file".startswith(arg):
            return None
        takes = arg in PS_VALUE_ALIASES or (len(arg) > 2 and any(name.startswith(arg) for name in PS_VALUE_PARAMS))
        i += 2 if takes else 1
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
    return resolved((cwd or Path.cwd()) / expand_path(raw))


def network_path(path: str) -> bool:
    """A path another computer serves (`//host/share`, `\\\\host\\share`). `expand_path()` has made this PC's own admin
    shares and device paths `C:/` already."""
    return os.name == "nt" and path.replace("\\", "/").startswith("//")


def resolved(path: Path) -> Path:
    """`path.resolve()`, but a network path is only made absolute (a string operation): resolving or listing it on
    Windows opens an SMB session, which hands the user's NTLM hash to any host a command names, before the command
    is even judged (WL-139 review)."""
    return Path(os.path.abspath(path)) if network_path(str(path)) else path.resolve()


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
    folder = resolved((cwd or Path.cwd()) / (Path(*parts[:first]) if first else Path(".")))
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
def git_alias_ask() -> Ask:
    return Ask("A git alias that starts with `!` runs a shell command the guard never reads (as `gh alias set` does); "
               "check what it runs.")


def check_git(args: list[str]) -> None:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        opt = args[i]
        value = args[i + 1] if opt in GIT_VALUE_OPTS and i + 1 < len(args) else ""
        if (opt == "-c" and value.lower().startswith("core.hookspath")) or opt.lower().startswith("-ccore.hookspath"):
            raise Blocked("Overriding core.hooksPath skips git hooks. That is not allowed.")
        setting = value if opt == "-c" else opt[2:] if opt.startswith("-c") else ""
        if setting.lower().startswith("alias.") and setting.partition("=")[2].lstrip().startswith("!"):
            raise git_alias_ask()  # `git -c alias.x='!git push -f' x` (WL-139 audit)
        i += 2 if opt in GIT_VALUE_OPTS else 1
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1 :]
    if sub == "config" and any(a.lower().startswith("alias.") and b.lstrip().startswith("!")
                               for a, b in itertools.pairwise(rest)):
        raise git_alias_ask()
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
    elif sub in ("fetch", "pull") and any(PULL_REF.search(unquoted(target)) for target in targets):
        raise stranger_ask(f"`git {sub}` of a pull request")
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


def stranger_ask(what: str) -> Ask:
    """The hooks run from the working tree, so a stranger's branch checked out here runs as the owner at the next call."""
    return Ask(f"{what} brings someone else's code onto this computer, where the hooks and `uv run` would run it as the "
               "owner. Read it with `gh pr diff` instead; its tests run on GitHub (.claude/rules/ci.md).")


def merge_ask(what: str) -> Ask:
    return Ask(f"{what}: has the whole diff been read, is the box about the CLA ticked, and is this the commit that was "
               "read (`--match-head-commit <sha>`)? See .claude/rules/ci.md.")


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
    elif method not in READ_METHODS and MERGE_API_PATH.match(endpoint):
        raise merge_ask(f"`gh api -X {shown(method)} {shown(endpoint)}` merges a pull request")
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
    elif command == "co" or (command == "pr" and (subcommand := gh_subcommand(rest)[0]) in ("checkout", "co")):
        raise stranger_ask("`gh pr checkout`")  # `gh co` is gh's own alias for it
    elif command == "pr" and subcommand == "merge":
        raise merge_ask("`gh pr merge`")


def npm_command(args: list[str]) -> tuple[str, list[str]]:
    """npm's subcommand as it is in NPM_INSTALLS and the like, and the words after it. npm finds it past its options
    (`npm --prefix web ci`), in camelCase (`cleanInstall`) and by the start of its name (`npm upd`)."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in NPM_VALUE_OPTS or args[i + 1 : i + 2] in (["true"], ["false"], ["always"]) else 1
    if i >= len(args):
        return "", []
    given = re.sub(r"([A-Z])", r"-\1", args[i]).lower()
    known = NPM_INSTALLS | NPM_RUNS | NPM_CREATES
    if given not in known and len(given) > 2:  # two letters are npm's other aliases, or too few for it
        given = next((name for name in sorted(known) if name.startswith(given)), given)
    return given, args[i + 1 :]


def ignores_scripts(args: list[str]) -> bool:
    """`--ignore-scripts` as npm reads it: the last one counts, and `=false`, a `false` after it or `--no-…` is off."""
    ignored = False
    for i, arg in enumerate(args):
        if arg == "--":
            break
        option, has_value, value = arg.partition("=")
        if option == "--ignore-scripts":
            value = value if has_value else (args[i + 1] if i + 1 < len(args) else "")
            ignored = value.lower() not in ("false", "0", "null")
        elif option == "--no-ignore-scripts":
            ignored = False
    return ignored


def check_javascript(given: str, args: list[str]) -> None:
    """npm code nobody has read (WL-173): a package can run its install scripts, or itself through `npx`, as the owner,
    whose Cloudflare login the website's Wrangler uses. The lockfile's packages are installed without their scripts."""
    name = re.sub(r"\.(?:cmd|ps1)$", "", program(given))
    if name == "node":
        script = next((i for i, arg in enumerate(args) if not arg.startswith("-")), None)
        if script is None or program(args[script]) not in NPM_CLI:
            return
        name, args = NPM_CLI[program(args[script])], args[script + 1 :]
    if args and set(args) <= JS_LOOKS:
        return
    if (name in OTHER_JS_MANAGERS or (name == "bun" and args[:1] and args[0] in BUN_INSTALLS)
            or (name == "deno" and any(arg.startswith("npm:") for arg in args))):
        raise Blocked(f"npm packages through `{name}` are not used here: the website's tools come through npm, "
                      "`npm ci --ignore-scripts --prefix web` (.claude/rules/web.md).")
    command, words = npm_command(args) if name == "npm" else ("", args)
    if (name == "npx" or given.lower() in ("wrangler", "wrangler.cmd", "wrangler.ps1")  # not `web/node_modules/.bin/wrangler`
            or (command in NPM_RUNS and not (words and set(words) <= JS_LOOKS))
            or (command in NPM_CREATES and any(not word.startswith("-") for word in words))):
        raise Blocked(f"`{f'{name} {command}'.strip()}` runs a package nobody has read, from the registry or another copy on "
                      "this computer. Run the locked one: in `web/`, `node node_modules/wrangler/bin/wrangler.js …` "
                      "(.claude/rules/web.md).")
    fixes = command == "audit" and "fix" in words
    if (command in NPM_INSTALLS or fixes) and not (ignores_scripts(args) or set(words) & {"--help", "-h"}):
        raise Blocked(f"`npm {command}{' fix' if fixes else ''}` can run the install scripts of every package it brings. "
                      "Add `--ignore-scripts` (.claude/rules/web.md).")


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


GLOB_STATE: dict = {}  # the command being judged: its deadlines, folder reads and their results (`reset_globs()`)


def reset_globs(dotglob: bool = False) -> None:
    """A fresh budget for each command the hook judges (`check_command` at the top)."""
    now = time.monotonic()
    GLOB_STATE.update(until=now + HOOK_SECONDS, late=False, reads=MAX_GLOBS, read_until=now + GLOB_SECONDS,
                      folders={}, globs={}, dotglob=dotglob, write_until=now + WRITE_SECONDS, cd_left=CD_SECONDS, lost=False,
                      cd_undone=False)


reset_globs()


def uses_dotglob(command: str) -> bool:
    """`shopt -s dotglob` somewhere in the command: bash's `*` takes dot names then. Read piece by piece, in linear
    time (one pattern from every `shopt` to the line's end was n²: 36 s for 168 kB, WL-139 audit)."""
    return any("dotglob" in piece and SHOPT.search(piece) for piece in re.split(r"[\n;&|]", command))


def out_of_time() -> None:
    """Ask once the guard has spent HOOK_SECONDS on a command's files: past the hook's 30 s timeout the call would
    run. From then on only the credential work stops (`GLOB_STATE["late"]`, `check_tokens`): every part still meets
    the other rules, so a `git push --force` later in the command stays blocked."""
    if GLOB_STATE["late"] or time.monotonic() > GLOB_STATE["until"]:
        GLOB_STATE["late"] = True
        raise Ask("This command takes the guard too long to read for credential files; check what it names.")


def key_file_ask(what: str, name: str, verb: str = "names") -> Ask:
    return Ask(f"{what} {verb} {shown(name)}, which may hold a private key or a credential (an SSH key, gh's, git's or "
               "Wrangler's login, a `.env`): reading it puts the secret into the transcript (rule 9). Confirm that "
               "file is needed.")


def feeds_interpreter(line: str) -> bool:
    """Whether a heredoc's start line feeds an interpreter: the piece of the line that holds a `<<` (split at `;` and
    `&`, pipes kept: `cat <<'X' | python -`) runs one, or runs `uv run … -`. Not `uv run ruff … && git commit -F - <<X`:
    the commit's message is text."""
    for piece in re.split(r"[;&]", line):
        if "<<" in piece and (INTERPRETER_LINE.search(piece) or (UV_RUN.search(piece) and STDIN_WORD.search(piece))):
            return True
    return False


def interpreter_ask(fed: list[tuple[str, list[str]]], body: str) -> Ask | None:
    """An ask for code an interpreter reads from its input that names an SSH folder or a credential file
    (`CODE_CREDENTIAL`), which no word of the command shows: a heredoc fed to it (`uv run python - <<'EOF'`,
    `bash <<'X'`; each start line read once, with all its bodies: once per body was n², WL-139 audit), or a line piped
    into it (`echo "…" | uv run python -`)."""
    try:
        for line, bodies in fed:
            out_of_time()
            if feeds_interpreter(line):
                for text in bodies:
                    if found := CODE_CREDENTIAL.search(text):
                        return key_file_ask("The script fed to it", found[0])
        for line in body.split("\n"):
            pieces = line.split("|")
            piped = len(pieces) > 1 and any(INTERPRETER_WORD.search(piece) for piece in pieces[1:])
            if piped and (found := CODE_CREDENTIAL.search(line)):
                return key_file_ask("The text piped into it", found[0])
    except Ask as exc:
        return exc
    return None


def check_credential_words(name: str, words: list[str], tokens: list[str], redirections: list[str],
                           folders: tuple[Path | None, ...], powershell: bool) -> None:
    """Ask before a command names a private key or a credential file (WL-139): reading one puts the secret into the
    transcript, and from there into anything Claude sends. `words` are all of the part's words, assignments' and
    wrappers' too (`K=~/.ssh/id_rsa`, `xargs -a x`); `tokens` the program and its arguments without `redirections`
    (`<.env`), which are judged as well. Not judged: a bare program name (only as written: `gc (".env")` leaves the
    file where a program goes), text (`text_words()`, unless it starts like a path), a nested shell's command and what
    `uv run` runs (each judged as a command of its own), and what a test or `touch` names (`NO_READ`). A listing or a
    `cd` may name the `.ssh` folder itself (`ls -la ~/.ssh`), never a key in it. Code given to an interpreter
    (`python -c`) is searched for such names (`CODE_CREDENTIAL`)."""
    args = tokens[1:]
    first = next((i for i, word in enumerate(words) if tokens and word is tokens[0]), None)
    if name and first is not None:
        judged = words[:first] + redirections
        if name in NO_READ:
            rest: list[str] = []
        elif nested_command(name, args) is not None:
            # `bash -c 'cat "$0"' ~/.ssh/id_rsa`: a POSIX shell's words after its command are its `$0`, `$1` …
            found = shell_command_index(args) if name in POSIX_SHELLS else None
            rest = [arg for i, arg in enumerate(args) if found and i not in found]
        elif name == "uv" and (inner := uv_run_inner(args)):
            rest = args[: len(args) - len(inner)]
        else:
            skipped = text_words(name, args)
            rest = [arg for i, arg in enumerate(args) if i not in skipped or PATHLIKE.match(arg)]
    else:  # `env -S "cat .env"` made new words; an assignment alone has no program
        judged, rest = words + args + redirections, []
    check_code_words(name, args, redirections)
    if name == "find" and any(arg in FIND_EXEC for arg in args):  # `find ~ -name 'id_*' -exec cat {} +`
        for test, value in itertools.pairwise(args):
            pattern = value.replace("\\", "/").rpartition("/")[2].casefold()
            if (test.lower() in FIND_NAME_TESTS and any(fnmatch.fnmatchcase(s, pattern) for s in CREDENTIAL_SAMPLES)
                    or test.lower() in ("-regex", "-iregex") and FIND_REGEX_HINT.search(value)):
                raise key_file_ask("`find … -exec`", value)
    dots = powershell or GLOB_STATE["dotglob"] or os.name == "nt"  # Windows programs expand `*` to dot names too
    if tokens and first is not None:  # the program word as written: `gc (".env")`
        for raw in word_paths(tokens[0], powershell):
            if names_credential(as_path(raw), dots) == "file":
                raise key_file_ask("The command", raw)
    listing = name in FOLDER_LISTERS or name in CD_COMMANDS
    here = session_folder()
    for word, folder_passes in [(word, False) for word in judged] + [(word, listing) for word in rest]:
        out_of_time()
        for raw in word_paths(word, powershell):
            kind = credential_path(raw, folders, here, dots)
            if kind == "file" or (kind == "folder" and not folder_passes):
                raise key_file_ask(f"`{shown(name or word)}`", raw)


def session_folder() -> Path:
    try:
        return Path.cwd()
    except OSError:  # the session's folder is gone
        return ROOT


def check_file_tool(tool: str, tool_input: dict) -> None:
    """Ask before the Read or Grep tool opens a private key or a credential file (WL-140): Read's `file_path` or Grep's
    `path` names one (as written, or where a link or an 8.3 name leads), Grep's `glob` picks one, or one lies in the
    folder Grep searches. Relative paths are the session's. The `.ssh` folder itself asks for Grep only, which reads
    every key in it; Read gives no content of a folder."""
    reset_globs()
    given = tool_input.get("file_path" if tool == "Read" else "path")
    given = (given.strip() if isinstance(given, str) else "") or "."  # the tools trim a path too
    path = as_path(given)
    if len(path) > MAX_PATH_CHARS or path.count("/") > MAX_PATH_PARTS:
        raise key_file_ask("A path too long to judge", path[:80] + "…")
    full = session_folder() / path
    spellings = [full.as_posix()]
    try:
        spellings.append(resolved(full).as_posix())
    except (OSError, RuntimeError, ValueError):
        pass  # a link loop, a NUL in the name: judged as written
    kinds = {names_credential(spelling, True, is_path=True) for spelling in spellings}
    if "file" in kinds or ("folder" in kinds and tool == "Grep"):
        raise key_file_ask(f"`{tool}`", given)
    if tool == "Grep":
        glob = tool_input.get("glob")
        picked = grep_globs(glob) if isinstance(glob, str) else []
        for piece in picked:
            out_of_time()
            if glob_picks_credential(spellings[-1], piece):
                raise key_file_ask("`Grep`'s glob", piece)
        if not picked:  # no glob, or only excluding ones: every file
            found = credentials_in(spellings[-1])
            if found and not skipped_by_grep(spellings[-1], found):
                raise key_file_ask("`Grep`", found[0], "would search")


def grep_globs(glob: str) -> list[str]:
    """The patterns Grep's `glob` takes in, split at spaces and at commas outside braces as the tool does; brace lists
    expanded (first, so the commas left are separators), the excluding ones (`!*.py`) dropped."""
    if len(glob) > MAX_PATH_CHARS:
        raise key_file_ask("A glob too long to judge", glob[:80] + "…")
    found: list[str] = []
    for word in glob.split():
        variants = expand_braces(word)
        if variants == [word] and BRACE_LIST.search(word):
            raise key_file_ask("A brace list with more words than the guard expands", word[:80] + "…")
        found += [piece for variant in variants for piece in variant.split(",")]
    # ripgrep reads `{.env}` as `.env`, and `\` as an escape (`id\_rsa`); a session may mean a Windows path by it.
    plain = [piece.replace("{", "").replace("}", "") for piece in found]
    pieces = [piece.replace("\\", by) for piece in plain for by in ("", "/")]
    return [piece for piece in dict.fromkeys(pieces) if piece and not piece.startswith("!")]


def glob_picks_credential(folder: str, piece: str) -> bool:
    """Whether one of Grep's patterns picks a credential file in `folder`. It names one (`.env`, `.ssh/**`), or its
    last part matches a usual name (`id_*`, `*.pem`) without taking in every file of an ordinary type (`*.json` would
    ask at each search), or a file it matches lies right there (`*.json` in `~/.claude`, `credentials_in()`)."""
    *above, last = piece.split("/")
    prefix = "/".join(part for part in above if part not in ("", ".", "**"))  # `**` stands for no folder too
    pattern = last.casefold().replace("[^", "[!")

    def takes(samples: tuple[str, ...]) -> bool:
        return len(last) <= MAX_NAME and any(fnmatch.fnmatchcase(sample, pattern) for sample in samples)

    where = f"{folder}/{prefix}" if prefix else folder
    if prefix or re.sub(r"[*?\[\]!^]", "", last):  # more than wildcards
        if names_credential(f"{where}/{last}", True, is_path=True):
            return True
        if takes(GLOB_SAMPLES) and not takes(ORDINARY_SAMPLES):
            return True
    return not WILDCARD.search(prefix) and bool(credentials_in(where, pattern))


def credentials_in(folder: str, pattern: str = "*") -> list[str]:
    """The credential files, and the `.ssh` folder, right in `folder` whose name matches `pattern`. Never lists a
    network share. Source code and samples (`secrets.py`, `.env.example`) hold no secret: left in, each Grep in their
    folder would ask."""
    if network_path(folder) or len(pattern) > MAX_NAME:
        return []
    return [f"{folder}/{name}" for name in folder_names(folder, MAX_GREP_NAMES) or ()
            if fnmatch.fnmatchcase(name.casefold(), pattern) and not HARMLESS_NAME.search(name)
            and names_credential(f"{folder}/{name}", True, is_path=True)]


def skipped_by_grep(folder: str, files: list[str]) -> bool:
    """Whether a Grep of `folder` in the repo without a glob skips all these files, because git ignores them. A glob
    that takes files in beats `.gitignore`, and so does a search right in an ignored folder (both checked with the
    tool, WL-140 review). `--no-index`: judged by the patterns alone, as ripgrep does."""
    if not files or len(files) > MAX_IGNORED or not inside_repo(folder):
        return False
    if git("check-ignore", "-q", "--no-index", "--", folder)[0] == 0:
        return False
    return len(git("check-ignore", "--no-index", "--", *files)[1].splitlines()) == len(files)


def check_code_words(name: str, args: list[str], redirections: list[str]) -> None:
    """Code given to an interpreter (`python -c`, `-Ic`, `node -e`, `perl -le`, a `<<<` here-string), as the program or
    what `uv run` runs, that names an SSH folder or a credential file: `Path.home().joinpath('.ssh', 'id_rsa')` shows
    no path a word could match. Every word after the interpreter is searched, so a glued or clustered code option
    needs no list."""
    if name == "uv":
        start = uv_subcommand(args)
        inner = after_uv_run(args[start + 1 :]) if args[start : start + 1] == ["run"] else []
        name, args = (program(inner[0]), inner[1:]) if inner else ("", [])
    if INTERPRETER_NAME.fullmatch(name):
        for code in args + redirections:
            if found := CODE_CREDENTIAL.search(code):
                raise key_file_ask(f"`{shown(name)}`'s code", found[0])


def word_paths(word: str, powershell: bool) -> list[str]:
    """The paths a word may name: itself and without quote characters (PowerShell's `gc .e'nv'`, and bash's in a part
    with a backslash, where shlex keeps them), the value of `--file=x`, `-Path:x`, `dd if=x`, `gh api -F k=@x` or a
    glued short option (`curl -d@.env`, `-T.env`), PowerShell's list pieces (`gc a,b`), each without a leading
    redirection (`<x`, `0<x`) or `@` (curl's and gh's "send this file"), and without gh's `#label`
    (`gh release upload v1 x#y`). PowerShell's escapes are dropped (``~\\.s`sh``)."""
    if powershell:
        word = word.replace("`", "")
    found = [word, unquoted(word)]
    for pattern in (OPTION_VALUE, GLUED_SHORT):
        found += [value[1] for text in found[:2] if (value := pattern.match(text))]
    if powershell:
        found += [piece for text in found for piece in text.split(",")]
    cleaned: list[str] = []
    for text in found:
        text = REDIRECT_PREFIX.sub("", text).lstrip("@")
        cleaned += [text, text.partition("#")[0]] if "#" in text else [text]
    return [raw for raw in dict.fromkeys(cleaned) if raw and "\n" not in raw]


def as_path(raw: str) -> str:
    """A word as a path with `/` separators, variables and `~` expanded (on Linux too: a PowerShell test names
    `~\\.ssh\\id_rsa`)."""
    try:
        return expand_path(raw).replace("\\", "/")
    except ValueError:
        return raw.replace("\\", "/")


def text_words(name: str, args: list[str]) -> set[int]:
    """Where `args` hold text, never a file: a search's pattern (`search_pattern()`), a message (`git commit -m`,
    `-am`, `--message=…`), `git log`'s pickaxe and filters (`-S`, `--grep`), a jq filter or template, a title or notes
    (`gh … --jq`, `gh release create -n`) and a test selection (`pytest -k`). Else a message or a filter that ends in
    a key's path (`-m "docs: never cat ~/.ssh/id_rsa"`) would ask."""
    options = TEXT_OPTIONS.get(name, set())
    if name == "git":
        sub = 0
        while sub < len(args) and args[sub].startswith("-"):  # git's own options: `git -C x log`
            sub += 2 if args[sub] in GIT_VALUE_OPTS else 1
        command = args[sub] if sub < len(args) else ""
        if command == "grep":
            return {sub + 1 + i for i in search_pattern("grep", args[sub + 1 :])}
        if command in GIT_NO_READ:  # `git check-ignore -v .env` reads no file
            return set(range(sub + 1, len(args)))
        if command in GIT_LOG_COMMANDS:
            options = options | GIT_LOG_TEXT
    found = search_pattern(name, args)
    for i, arg in enumerate(args):
        if arg in options:
            found.add(i + 1)
        elif arg.startswith("--") and arg.partition("=")[0] in options:
            found.add(i)
        elif options and arg.startswith("-") and not arg.startswith("--") and len(arg) > 2:
            for j, letter in enumerate(arg[1:], 1):  # `-am msg`: the value follows; `-mmsg`: it is glued on
                if not letter.isalpha():
                    break
                if f"-{letter}" in options:
                    found.add(i + 1 if j == len(arg) - 1 else i)
                    break
    return found


def search_pattern(name: str, args: list[str]) -> set[int]:
    """Where a search, a stream editor or jq takes its pattern (`grep -A 3 '\\.env' f`, `jq .key f`, `sed 's/a/b/' f`):
    the value of `-e` / `-Pattern` (also glued: `-e.`, `-ie.`), else its first word that is neither an option nor an
    option's value (`SEARCH_VALUE_OPTIONS`). With `-f` the pattern is in a file: that file is judged, and no word is a
    pattern."""
    name = SEARCH_ALIASES.get(name, name)
    if name not in SEARCH_VALUE_OPTIONS:
        return set()
    takes = SEARCH_VALUE_OPTIONS[name]
    slashes = name == "findstr"  # cmd's `/i`, `/c:text`, `/g:file`
    fold = slashes or name == "select-string"  # options in any case, never in clusters
    found: set[int] = set()
    given = False
    i = 0
    while i < len(args):
        key = args[i].lower() if fold else args[i]
        option, glued, _ = key.partition("=")
        if key == "--":
            if not given and i + 1 < len(args):
                found.add(i + 1)
            break
        if redirection := REDIRECTION.fullmatch(key):  # `grep <.env .`: a redirection is no pattern (its target is judged)
            i += 1 if redirection[1] else 2
            continue
        if option.startswith("--") and len(option) > 2:  # GNU takes any unambiguous prefix: `--reg=.`, `--e=p`
            longer = [full for full in LONG_PATTERN_OPTIONS if full.startswith(option)]
            option = longer[0] if len(longer) == 1 else option
        if name == "select-string":  # PowerShell: any prefix, and every parameter but a switch takes a value
            option = "-pattern" if len(option) > 4 and "-pattern".startswith(option) else option
            if option.startswith("-") and option != "-pattern":
                switch = len(option) > 2 and any(full.startswith(option) for full in SELECT_STRING_SWITCHES)
                i += 1 if switch else 2
                continue
        if option in PATTERN_VALUE_OPTIONS or (slashes and key.startswith("/c:")):
            given = True
            found.add(i if glued or slashes else i + 1)
            i += 1 if glued or slashes else 2
        elif option in PATTERN_FILE_OPTIONS or (slashes and key.startswith("/g:")):
            given = True
            i += 1 if glued or slashes else 2
        elif not fold and key.startswith("-") and not key.startswith("--") and len(key) > 2:
            step = 1  # a cluster of short options: `-ie.` gives the pattern `.`, `-A3` a value, `-rf x` a file
            for j in range(1, len(key)):
                letter, rest = f"-{key[j]}", key[j + 1 :]
                if letter in PATTERN_VALUE_OPTIONS:
                    given = True
                    found.add(i if rest else i + 1)
                    step = 1 if rest else 2
                    break
                if letter in PATTERN_FILE_OPTIONS:
                    given = True
                    step = 1 if rest else 2
                    break
                if letter in takes:
                    step = 1 if rest else 1 + takes[letter]
                    break
            i += step
        elif key.startswith("-") or (slashes and key.startswith("/")):
            i += 1 + (0 if glued else takes.get(key, 0))
        else:
            if not given:
                found.add(i)
            break
    return found


def uv_run_inner(args: list[str]) -> list[str]:
    """The command `uv [options] run [options] <command>` runs and the guard judges on its own; [] for none, and for
    Python itself (`check_program` doesn't follow it)."""
    start = uv_subcommand(args)
    if args[start : start + 1] != ["run"]:
        return []
    inner = after_uv_run(args[start + 1 :])
    return inner if inner and not PY_INTERPRETERS.match(program(inner[0])) else []


def credential_path(raw: str, folders: tuple[Path | None, ...], here: Path, dots: bool) -> str:
    """"file" when a command word names a credential file, "folder" when only the `.ssh` folder (or Wrangler's
    `config`) itself, else "". Judged as written (brace lists expanded), from each folder the command may be in
    (`cd ~/.ssh && cat github`), and by what a wildcard in its last part stands for there (`globbed()`). `dots`: a
    wildcard takes dot names (PowerShell, Windows programs, bash after `dotglob`). A path too long to judge, or a
    brace list past `expand_braces()`'s limit, asks: judged as written, `{,,,…}{,,,…}.env` passed (WL-139 audit)."""
    path = as_path(raw)
    if len(path) > MAX_PATH_CHARS or path.count("/") > MAX_PATH_PARTS:
        raise key_file_ask("A path too long to judge", path[:80] + "…")
    relative = not re.match(r"(?:/|[A-Za-z]:/|~|\$|%)", path)
    places: list[Path | None] = [folder or here for folder in folders] if relative else [None]
    variants = expand_braces(path)
    if variants == [path] and BRACE_LIST.search(path):
        raise key_file_ask("A brace list with more words than the guard expands", path[:80] + "…")
    kinds: set[str] = set()
    for variant in variants:
        out_of_time()
        kinds.add(names_credential(variant, dots))
        kinds.update(names_credential(f"{place.as_posix()}/{variant}", dots) for place in places if place is not None)
        if "file" not in kinds:
            kinds.add(globbed(variant, places, dots))
        if "file" in kinds:
            return "file"
    return "folder" if "folder" in kinds else ""


def path_parts(path: str) -> list[str]:
    """A path's parts as Windows reads them too, in lower case: trailing dots and spaces dropped (`.ssh.` is `.ssh`,
    `"id_rsa "` is `id_rsa`) and an alternate data stream cut off (`.env::$DATA` is `.env`)."""
    parts: list[str] = []
    for i, part in enumerate(posixpath.normpath(path).casefold().split("/")):
        if ":" in part and not (i == 0 and len(part) == 2):  # but a drive, `c:`
            part = part.split(":", 1)[0]
        if part != "..":
            part = part.rstrip(". ")
        if part:
            parts.append(part)
    return parts


def names_credential(path: str, dots: bool, is_path: bool = False) -> str:
    """"file" when a path (`/` separators) names a private key or a credential file, "folder" for the `.ssh` folder
    or a Wrangler `config` folder itself, else "". A wildcard or 8.3 folder part counts as a folder it could match
    (`matches_name()`); a wildcard file name only in such a folder (`globbed()` reads the others). `is_path`: a tool's
    path, so a space in its last part (`~/.ssh/my key`) doesn't make it a sentence."""
    parts = path_parts(path)
    absolute = bool(re.match(r"(?:/|[A-Za-z]:|~|\$|%)", path))
    # A sentence (`… ~/.ssh/id_rsa keys`) is no file.
    if not parts or (not is_path and any(char.isspace() for char in parts[-1])):
        return ""
    last = parts[-1]
    # A wildcard or an 8.3 name stands for `.ssh` only in a home folder (`~/.ss*`, PowerShell's `~\*\github`,
    # `%USERPROFILE%\SSH~1`), not `src\*\x.py`. A home folder has at most three parts (`c:/users/x`).
    ssh = [i for i, part in enumerate(parts) if part == ".ssh" or (
        i <= 3 and matches_name(part, ".ssh", dots) and is_home("/".join(parts[:i]), absolute))]
    short = SHORT_NAME.fullmatch(last)
    if ssh:
        if ssh[-1] == len(parts) - 1:
            return "folder"  # `tar czf x.tgz ~/.ssh`, `grep -r . ~/.ssh` read every key in it
        if short:
            return "" if short[2] == "pub" else "file"
        public = last.endswith(".pub") if WILDCARD.search(last) else PUBLIC_SSH_FILE.match(last)
        return "" if public else "file"
    for i, (part, following) in enumerate(itertools.pairwise(parts)):  # a wildcard needs its dot here: not `*/*`
        if matches_name(part, ".wrangler", False) and matches_name(following, "config", False):
            return "folder" if i + 2 == len(parts) else "file"
    if WILDCARD.search(last):
        return ""
    if short:  # Windows' 8.3 name for a long one: `GIT-CR~1` is `.git-credentials`
        key = short[2] in ("pem", "key", "pfx", "p12", "jks")
        return "file" if key or any(squeezed(sample).startswith(short[1]) for sample in CREDENTIAL_SAMPLES
                                    if not sample.startswith("x.")) else ""
    if (CREDENTIAL_NAME.match(last) and not last.endswith(".pub")) or KEY_FILE.search(last):
        return "file"
    return ""


def is_home(folder: str, absolute: bool) -> bool:
    """A home folder (`HOME_FOLDER`), or an absolute wildcard path that could be one (`c:/*/*`, from `/c/*/*/.ss*/x`;
    a relative word is judged from its folders too, `credential_path()`)."""
    if HOME_FOLDER.fullmatch(folder):
        return True
    return bool(absolute and WILDCARD.search(folder) and len(folder) <= MAX_NAME) and any(
        fnmatch.fnmatchcase(home, folder.replace("[^", "[!")) for home in HOME_SAMPLES
    )


def squeezed(name: str) -> str:
    """A long name as its 8.3 name begins: no dots or spaces (`.ssh` → `ssh`)."""
    return name.replace(".", "").replace(" ", "")


def matches_name(part: str, name: str, dots: bool) -> bool:
    """A path part that is `name`, its 8.3 name (`ssh~1`), or a wildcard the shell would match to it: bash's skips dot
    names unless it starts with a dot (`.ss*`) or `dotglob` is on, PowerShell's doesn't (`~\\*\\github`)."""
    if part == name:
        return True
    if (short := SHORT_NAME.fullmatch(part)) and not short[2]:
        return squeezed(name).startswith(short[1])
    if len(part) > MAX_NAME or not WILDCARD.search(part):
        return False
    return (dots or part.startswith(".") or not name.startswith(".")) and fnmatch.fnmatchcase(
        name, part.replace("[^", "[!")
    )


def globbed(path: str, places: list[Path | None], dots: bool) -> str:
    """The kind (`names_credential()`) of what a wildcard in a path's last part stands for, as the shell expands it:
    "file" if one is a credential file, else "folder" if one is the `.ssh` folder, else "". Worked out once per folder
    and pattern in a command (`glob_kinds()`): a list per variant made `{*,*,…}` quadratic."""
    folder, slash, last = path.rpartition("/")
    if not WILDCARD.search(last) or len(last) > MAX_NAME:
        return ""
    pattern = last.casefold().replace("[^", "[!")
    target = ((folder or "/") + ("/" if folder.endswith(":") else "")) if slash else ""
    kinds: set[str] = set()
    for place in places:
        out_of_time()
        where = target if place is None else (f"{place.as_posix()}/{target}" if target else place.as_posix())
        key = (where.casefold() if os.name == "nt" else where, pattern, dots)
        if key not in GLOB_STATE["globs"]:
            GLOB_STATE["globs"][key] = glob_kinds(where, WILDCARD.search(folder) is not None, pattern, dots)
        kinds.add(GLOB_STATE["globs"][key])
        if "file" in kinds:
            return "file"
    return "folder" if "folder" in kinds else ""


def glob_kinds(where: str, wild: bool, pattern: str, dots: bool) -> str:
    """What `pattern` matches in the folder `where`, read once per command (`folder_names()`). A folder the guard
    doesn't read (`wild`: a wildcard in it, which could walk a drive; a network share; one past MAX_FOLDER_NAMES
    names) is guessed instead: the pattern against usual credential names (`*/.e*` matches `.env`), unless it is
    wildcards only (`*/*`)."""

    def hits(name: str) -> bool:
        return bool((dots or pattern.startswith(".") or not name.startswith("."))
                    and fnmatch.fnmatchcase(name.casefold(), pattern))

    names = None if wild or network_path(where) else folder_names(where)
    if names is None:
        guessable = re.sub(r"[*?\[\]{}!^]", "", pattern)
        return "file" if guessable and any(hits(sample) for sample in CREDENTIAL_SAMPLES) else ""
    found = ""
    for name in names:
        if hits(name) and (kind := names_credential(f"{where}/{name}", dots)):
            if kind == "file":
                return "file"
            found = kind
    return found


def folder_names(folder: str, most: int | None = None) -> list[str] | None:
    """The names in a folder, read once per command; None past `most` (MAX_FOLDER_NAMES) of them. Past MAX_GLOBS reads or
    GLOB_SECONDS it asks instead, as a guard past its 30 s lets the call run."""
    cache = GLOB_STATE["folders"]
    key = folder.casefold() if os.name == "nt" else folder
    if key in cache:
        return cache[key]
    if GLOB_STATE["reads"] <= 0 or time.monotonic() > GLOB_STATE["read_until"]:
        raise Ask("This command has more wildcards than the guard expands to look for credential files; check what "
                  "they name.")
    GLOB_STATE["reads"] -= 1
    names: list[str] | None = []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if len(names) == (most or MAX_FOLDER_NAMES):
                    names = None
                    break
                names.append(entry.name)
    except (OSError, ValueError):
        names = []
    cache[key] = names
    return names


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
    words = tokens  # every word, an assignment's and a wrapper's too: `K=~/.ssh/id_rsa`, `$k = "~\.ssh\id_rsa"`
    if powershell:
        tokens = after_assignment(tokens)
    tokens, wrapper_folders = unwrap(tokens)
    folders = moved(folders, wrapper_folders)  # env -C /c/dev rm -rf wholagged
    tokens, redirections = without_redirections(tokens)  # `git push --force >log`
    name = program(tokens[0]) if tokens else ""
    if tokens:
        check_javascript(tokens[0], tokens[1:])
        check_program(name, tokens[1:], powershell, depth, folders)
    if not GLOB_STATE["late"]:  # out of time: the rules above still run on every part, so a block stays a block
        check_credential_words(name, words, tokens, redirections, folders, powershell)


def check_program(name: str, args: list[str], powershell: bool, depth: int, folders: tuple[Path | None, ...]) -> None:
    """The rules for one program and its arguments, wrappers and assignments taken off."""
    if PY_TOOLS.match(name):
        raise Blocked(f"`{name}` is not used here: uv is mandatory (uv add / uv remove / uv sync / uvx).")
    if PY_INTERPRETERS.match(name):
        raise Blocked(
            "Bare `python` is not used here: run `uv run python ...` (project code) "
            "or `uv run --no-project python ...` (stand-alone scripts)."
        )
    if name == "uv":
        start = uv_subcommand(args)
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
    elif name == "find":  # `find . -exec git push -f \;` runs a command of its own (WL-139 audit)
        for inner in find_commands(args):
            check_tokens(inner, powershell, depth + 1, folders)


def find_commands(args: list[str]) -> list[list[str]]:
    """The commands a `find` runs: each `-exec` / `-execdir` / `-ok` / `-okdir` up to its `;` or `+`."""
    commands: list[list[str]] = []
    for i, arg in enumerate(args):
        if arg in FIND_EXEC:
            end = next((j for j in range(i + 1, len(args)) if args[j] in (";", "+", "\\;")), len(args))
            if end > i + 1:
                commands.append(args[i + 1 : end])
    return commands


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


def cut_heredocs(text: str) -> tuple[str, list[str], list[tuple[str, list[str]]]]:
    """The text without heredoc bodies and their end lines (input for a command, not commands), the bodies of
    unquoted ones (`<<EOF`), where the shell still runs `$(…)` and backticks, and every body with its start line (a
    script fed to `python -`: `interpreter_ask()`). The start line stays: the shell runs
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
    fed: list[tuple[str, list[str]]] = []
    number = 0
    while number < len(lines):
        line = lines[number]
        last = number
        cut: list[tuple[int, int]] = []
        bodies: list[str] = []
        for start in heredoc_starts(line):  # `cat <<A <<B`: B's body follows A's
            found = ends.get(start.group(2) or start.group(4), [])
            following = bisect.bisect_right(found, last)
            if following == len(found):
                break
            bodies.append("\n".join(lines[last + 1 : found[following]]))
            if not (start.group(1) or start.group(3)):
                expanding.append(bodies[-1])
            last = found[following]
            cut.append(start.span())
        if bodies:
            fed.append((line, bodies))  # the start line once, with all its bodies
        for begin, end in reversed(cut):
            line = line[:begin] + line[end:]
        kept.append(line)
        number = last + 1
    return "\n".join(kept), expanding, fed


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
    if powershell:  # it ends a line at a lone carriage return too: `git status\rgit push -f` ran unseen (WL-163 audit)
        command = command.replace("\r\n", "\n").replace("\r", "\n")
    body, expanding, fed = command, [], []
    if not depth and not inner:
        reset_globs(dotglob=uses_dotglob(command))  # bash's `*` takes dot names then
    if not inner:
        scan_text(command, "The command")
        body, expanding, fed = cut_heredocs(command)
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
    if not depth and not inner:
        GLOB_STATE["cd_undone"] = bool(CD_UNDONE.search(plain))
    ask: Ask | None = interpreter_ask(fed, body)
    crash = None
    if powershell:
        try:
            check_powershell_writes(body, folders)
        except Ask as exc:
            ask = weightier(ask, exc)
        except Blocked:
            raise
        except Exception as exc:  # noqa: BLE001 - as below: the other rules still judge the command
            crash = exc
    for segment in split_commands(body, powershell):
        tokens = tokens_of(segment, powershell)
        try:
            check_tokens(tokens, powershell, depth, folders)
        except Ask as exc:  # a later part may still be blocked: an approved ask must not run it
            ask = weightier(ask, exc)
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
            ask = weightier(ask, exc)
        except Blocked:
            raise
        except Exception as exc:  # noqa: BLE001 - as above
            crash = crash or exc
    if GLOB_STATE["lost"] and not ask:
        ask = Ask("This command changes its folder more often than the guard follows; check where each part runs.")
    if ask and crash:  # the user approves the whole command, so say what wasn't checked
        raise type(ask)(f"{ask} Another part of this command could not be checked ({type(crash).__name__}).")
    if ask:
        raise ask
    if crash:
        raise crash  # fails open in main(), as before


# --------------------------------------------------------------------------- #
# The repo's text files written by PowerShell (WL-173)
# --------------------------------------------------------------------------- #
class Piece(NamedTuple):
    """A piece of a PowerShell word. `kind`: "text" (bare), "single" / "double" (quoted, with its quotes), "group"
    (`(…)`, whose statements are `inside`) or "redirect" (a `>` or `>>`, a word of its own)."""

    kind: str
    text: str = ""
    inside: tuple[list[list[Piece]], ...] = ()


type Word = list[Piece]
type Known = dict[str, str]  # a variable's name in lower case → its text, with UNSEEN for what the guard can't read


def powershell_statements(text: str) -> list[list[Word]]:
    """A PowerShell command's statements as words, in the order they run: those inside a `(…)` before the one around it.
    Read in one pass with a stack, so neither depth nor length costs more than its characters."""
    every: list[list[Word]] = []
    around: list[tuple[list[list[Word]], list[Word], Word]] = []
    statements: list[list[Word]] = []  # of the group being read
    words: list[Word] = []
    word: Word = []

    def end_word() -> None:
        nonlocal word
        if word:
            words.append(word)
            word = []

    def end_statement() -> None:
        nonlocal words
        end_word()
        if words:
            statements.append(words)
            every.append(words)
            words = []

    def end_group() -> None:
        nonlocal statements, words, word
        end_statement()
        group = Piece("group", inside=tuple(statements))
        statements, words, word = around.pop()
        word.append(group)

    for token in PS_TOKEN.finditer(text):
        kind = token.lastgroup or "text"
        if kind == "open":
            around.append((statements, words, word))
            statements, words, word = [], [], []
        elif kind == "close":
            if around:
                end_group()
        elif kind == "end":
            end_statement()
        elif kind == "space":
            end_word()
        elif kind == "redirect" and redirects(word, first=not words):
            if len(word) == 1 and PS_STREAM.fullmatch(word[0].text):
                word = []
            end_word()
            if "&" not in token[0]:  # `2>&1` writes no file
                words.append([Piece("redirect", token[0])])
        else:
            word.append(Piece("text" if kind == "redirect" else kind, token[0]))
    while around:  # a `(` that never closes
        end_group()
    end_statement()
    return every


def redirects(word: Word, first: bool) -> bool:
    """Whether a `>` right after `word` redirects, as 5.1 reads it: after a space, a quoted word, a group, a stream's number,
    `$x` at the start of a statement or `$x.Length`. In any other word it is a letter: `echo a->b`."""
    if not word or word[-1].kind == "group" or word[0].kind != "text":
        return True
    text = word[0].text
    return len(word) == 1 and bool(PS_STREAM.fullmatch(text) or (text.startswith("$") and (first or "." in text)))


def expand_names(text: str, known: Known, quoted: bool, depth: int = 0) -> str:
    """`text` with its variables and `$(…)` filled in, UNSEEN for each the guard can't read. In quotes `$x.md` is `$x` and
    `.md`; bare, a member of `$x`, and only one that gives the same path back is read (PS_PATH_OF)."""
    if len(text) > MAX_PATH_CHARS:
        return UNSEEN
    room = MAX_PATH_CHARS  # `$a = "$a$a$a"` sixty times over would fill the memory

    def value(name: re.Match[str]) -> str:
        nonlocal room
        scope, variable, member = (name[1] or name[3] or "").lower(), name[2] or name[4], name[5] or ""
        if member and not quoted and not PS_PATH_OF.fullmatch(member):
            return UNSEEN
        if scope == "env":
            found = known.get(f"env:{variable.lower()}", os.environ.get(variable, UNSEEN))
        else:
            found = known.get(variable.lower(), UNSEEN)
        room -= len(found)
        return (found if room >= 0 else UNSEEN) + (member if quoted else "")

    filled: list[str] = []
    at = 0
    while (start := text.find("$(", at)) >= 0:  # only inside double quotes: a bare one is a group
        end = closing_paren(text, start + 2, "`")
        inside = powershell_statements(text[start + 2 : end])
        filled += [PS_NAME.sub(value, text[at:start]), value_text(inside[-1], known, depth + 1) if inside else ""]
        at = end + 1
    filled.append(PS_NAME.sub(value, text[at:]))
    return "".join(filled).replace("`", "")


def word_text(word: Word, known: Known, depth: int = 0) -> str:
    """The text a word stands for (a path, a cmdlet's name), with UNSEEN for each part the guard can't read."""
    texts: list[str] = []
    for i, piece in enumerate(word):
        before = word[i - 1] if i else Piece("")
        found = UNSEEN
        if piece.kind == "single":
            found = piece.text[1:-1]
        elif piece.kind == "double":
            found = expand_names(piece.text[1:-1], known, True, depth)
        elif piece.kind == "group":
            if PS_TEMP.search(before.text):
                found = ""  # its empty `()`
            elif PS_COMBINE.search(before.text) and piece.inside:
                found = "/".join(value_text(argument, known, depth + 1) for argument in arguments(piece.inside[0]))
            elif before.kind != "text" and len(piece.inside) == 1:  # after a bare name it holds a method's arguments
                found = value_text(piece.inside[0], known, depth + 1)
        elif PS_TEMP.search(piece.text):  # `[IO.Path]::GetTempFileName()`
            found = temporary_file()
        elif PS_COMBINE.search(piece.text):
            found = ""  # the path is in the group after it
        elif before.kind == "group":  # `(Resolve-Path x).Path`
            found = "" if PS_PATH_OF.fullmatch(piece.text) else UNSEEN if piece.text.startswith(".") else piece.text.replace(",", LISTED)
        elif not piece.text.startswith(("@", "[")):  # a splat (`@options`), a type (`[string]$x`)
            found = expand_names(piece.text.replace(",", LISTED), known, False, depth)
        texts.append(found)
    return path_text(texts)


def path_text(texts: list[str], between: str = "") -> str:
    """The texts as one, UNSEEN past the length of a path: a variable could grow in each statement and fill the memory."""
    return between.join(texts) if sum(map(len, texts)) <= MAX_PATH_CHARS else UNSEEN


def temporary_file() -> str:
    """Some file in the temporary folder, to judge where a new one lands; nothing is opened."""
    return f"{os.environ.get('TEMP') or '/tmp'}/x"  # noqa: S108 - as above


def value_text(words: list[Word], known: Known, depth: int = 0) -> str:
    """The text an expression gives: one word, `"a" + "b"`, `Join-Path a b`, `Resolve-Path x`, `mkdir x`, `Get-Location`;
    else UNSEEN."""
    if not words or depth > MAX_DEPTH:
        return UNSEEN
    texts = [word_text(word, known, depth) for word in words if not PS_OPTION.fullmatch(word[0].text)]
    name = program(texts[0]) if texts and words[0][0].kind == "text" else ""
    if name in ("get-location", "gl", "pwd"):
        return known.get("pwd", UNSEEN)
    if name == "new-temporaryfile":
        return temporary_file()
    if name in PS_MAKERS:
        made = written_word(words[1:])
        return word_text(made, known, depth) if made else UNSEEN
    if len(words) == 1:
        return texts[0] if texts else UNSEEN
    if len(words) % 2 and all(word == [Piece("text", "+")] for word in words[1::2]):
        return path_text(texts[::2])
    if name == "join-path" or (name in PS_SAME_PATH and len(texts) == 2):
        return path_text(texts[1:], "/")
    return UNSEEN


def assignment(words: list[Word]) -> tuple[str, list[Word]] | None:
    """A variable's name (`env:x` for `$env:X`) and the words of the value it gets: `$x = …`, `$x=…`. `$x += …` and the
    `$x in …` of a `foreach` give no words: what it holds then isn't worked out."""
    assigned = PS_ASSIGNED.fullmatch(words[0][0].text) if words[0][0].kind == "text" else None
    if not assigned:
        return None
    name = f"env:{assigned[2]}" if (assigned[1] or "").lower() == "env" else assigned[2]
    if assigned[3]:
        glued = ([Piece("text", assigned[4])] if assigned[4] else []) + words[0][1:]
        operator, value = assigned[3], ([glued] if glued else []) + words[1:]
    elif len(words) > 1 and len(words[0]) == 1 and (
            PS_OPERATOR.fullmatch(words[1][0].text) or words[1][0].text.lower() == "in"):
        operator, value = words[1][0].text, words[2:]
    else:
        return None
    return name.lower(), value if operator == "=" else []


def written_word(words: list[Word]) -> Word | None:
    """The word after a writing cmdlet that names its file: `-Path` and the like by any start of the name (`-Fi x`,
    `-Path:x`), else the first word that is no parameter and no parameter's value. None for `Tee-Object -Variable x`."""
    first: Word | None = None
    i = 0
    while i < len(words):
        option = PS_OPTION.fullmatch(words[i][0].text) if words[i][0].kind == "text" else None
        if not option:
            word, i = listed(words, i)
            first = first or word
            continue
        value = ([Piece("text", option[2])] if option[2] else []) + words[i][1:]
        i += 1
        name = f"-{option[1].lower()}"
        names_file = any(full.startswith(name) for full in PS_FILE_PARAMS)
        if not names_file and any(full.startswith(name) for full in PS_SWITCHES):
            continue
        if not value and i < len(words):
            value, i = listed(words, i)
        if names_file:
            return value or None
    return first


def listed(words: list[Word], i: int) -> tuple[Word, int]:
    """The word at `i`, with the rest of its list if a comma joins them (`a.md, b.md`), and where the next word is."""
    word = list(words[i])
    i += 1
    while i < len(words) and (word[-1].text.endswith(",") and word[-1].kind == "text" or words[i][0].text.startswith(",")):
        word += words[i]
        i += 1
    return word, i


def io_writes(words: list[Word], known: Known) -> list[tuple[str, str]]:
    """Each `[IO.File]::WriteAllText(path, …)` (and its `Write…` / `Append…` kin) in a statement, with the path."""
    found: list[tuple[str, str]] = []
    for word in words:
        for call, group in itertools.pairwise(word):
            if group.kind == "group" and call.kind == "text" and (method := PS_IO_WRITE.search(call.text)):
                given = arguments(group.inside[0])[:1] if group.inside else []
                found.append((f"[IO.File]::{method[1]}", value_text(given[0] if given else [], known)))
    return found


def arguments(words: list[Word]) -> list[list[Word]]:
    """A method's arguments: the words between the commas outside quotes."""
    found: list[list[Word]] = [[]]
    for word in words:
        current: Word = []
        for piece in word:
            if piece.kind != "text":
                current.append(piece)
                continue
            first, *others = piece.text.split(",")
            if first:
                current.append(Piece("text", first))
            for other in others:
                if current:
                    found[-1].append(current)
                found.append([])
                current = [Piece("text", other)] if other else []
        if current:
            found[-1].append(current)
    return found


def unseen_write_ask(what: str) -> WriteAsk:
    return WriteAsk(f"The guard can't see which file `{what}` writes here. PowerShell breaks Armenian and Russian letters in "
                    "the repo's files: name the file by its plain path, or use the edit tools.")


def late_write_ask() -> WriteAsk:
    return WriteAsk("This command is too long for the guard to look for PowerShell's writes in time; check what it writes.")


def check_repo_write(what: str, target: str, places: list[Path | None]) -> None:
    """Block a write to a text file of the repo. A relative `target` starts at the last of `places` (None: nobody knows
    where); if that is outside the repo but another one isn't, it asks. Where only the file's name is UNSEEN
    (`"C:\\tmp\\$name.txt"`), its folder decides."""
    folder = places[-1]
    for path in target.split(LISTED):  # `Set-Content a.md,b.md`
        path = expand_path(PS_PROVIDER.sub("", path.strip()))
        if not path or NOT_A_FILE.match(path) or BINARY_FILE.search(path):  # `$null` is known as ""
            continue
        if time.monotonic() > GLOB_STATE["write_until"]:
            raise late_write_ask()
        if unseen := UNSEEN_PART.search(path):
            path = path[: unseen.start()]
            above = path[: max(path.rfind("/"), path.rfind("\\")) + 1]
            path = above or ("." if path and not path.endswith(":") else "")
        absolute = Path(path).is_absolute()
        if not path or len(path) > MAX_PATH_CHARS or path.count("/") > MAX_PATH_PARTS or not (folder or absolute):
            raise unseen_write_ask(what)
        if name := repo_path(path, folder):
            raise Blocked(f"`{what}` writes `{shown(name)}{'/…' if unseen else ''}` through PowerShell. Windows PowerShell 5.1 "
                          "reads UTF-8 as the ANSI code page and writes UTF-16 or a BOM, which breaks Armenian and Russian "
                          "letters. Change the repo's files with the edit tools; write logs and scratch files outside the repo.")
        if not absolute and any(other and repo_path(path, other) for other in places[:-1]):
            raise unseen_write_ask(what)
        if unseen and ROOT.is_relative_to(resolved((folder or Path()) / path)):  # `C:/dev/$x`: the repo, or its neighbour
            raise unseen_write_ask(what)


def folder_exists(path: Path) -> bool:
    """A network folder counts as one: a look at it would open an SMB session (`resolved()`)."""
    return network_path(str(path)) or path.is_dir()


def follow_cd(words: list[Word], known: Known, places: list[Path | None], made: set[Path]) -> list[Path | None]:
    """Where PowerShell may be after `cd` and its arguments. It goes on in the old folder when the new one doesn't exist,
    so one that the command itself hasn't `made` leads nowhere known."""
    target = written_word(words)
    if target is None:
        return places
    to = word_text(target, known)
    if UNSEEN_PART.search(to):
        return [None]
    absolute = Path(expand_path(to)).is_absolute()
    found: list[Path | None] = []
    for place in places[-1:] if absolute else places:
        late = time.monotonic() > GLOB_STATE["write_until"]
        path = shell_path(to, place) if (place or absolute) and not late else None
        sure = path and (path in made or folder_exists(path))
        found.append(path if sure else None)
    return found


def forget_parameters(words: list[Word], known: Known) -> None:
    """`param($f)` and `function x($f)` give `$f` a value nobody sees here, whatever it held before."""
    if words[0][0].text.lower() in ("param", "function", "filter"):
        for group in (piece for word in words for piece in word if piece.kind == "group"):
            for piece in (piece for statement in group.inside for word in statement for piece in word):
                for name in PS_NAME.finditer(piece.text if piece.kind == "text" else ""):
                    known[(name[2] or name[4]).lower()] = UNSEEN


def check_powershell_writes(body: str, folders: tuple[Path | None, ...]) -> None:
    """Block PowerShell's own writes to the repo's text files: `Set-Content`, `Add-Content`, `Out-File`, `Tee-Object`,
    `[IO.File]::Write…` / `Append…` and `>`. Paths are followed through plain variables (`$s = "C:\\tmp"; … > "$s\\x"`)
    and `cd`; where that fails while the command starts or works in the repo, it asks. What a program writes itself
    (`cmd /c "… > x"`, `git`) keeps its bytes and passes."""
    if time.monotonic() > GLOB_STATE["write_until"]:  # a nested one of many
        raise late_write_ask()
    last = folders[-1] or session_folder()
    sure = not GLOB_STATE["cd_undone"] and folder_exists(last)  # `cd /c/tmp && powershell …`: the `cd` has worked
    started: list[Path | None] = [last] if sure else [folder or session_folder() for folder in folders]
    places = started
    left: list[list[Path | None]] = []  # where `Push-Location` was called
    made: set[Path] = set()  # folders `mkdir` and `New-Item` make
    known: Known = {"null": "", "home": str(Path.home())}
    ask: Ask | None = None
    for words in powershell_statements(body):
        known["pwd"] = str(places[-1]) if places[-1] else UNSEEN
        forget_parameters(words, known)
        if assigned := assignment(words):
            name, words = assigned
            known[name] = value_text(words, known)
        writes = [(word[0].text, word_text(words[i + 1], known) if i + 1 < len(words) else "", places)
                  for i, word in enumerate(words) if word[0].kind == "redirect"]
        words = [word for i, word in enumerate(words)
                 if word[0].kind != "redirect" and not (i and words[i - 1][0].kind == "redirect")]
        # .NET doesn't follow `cd`: its relative paths start where PowerShell was started.
        writes += [(what, target, started) for what, target in io_writes(words, known)]
        if words and words[0] == [Piece("text", ".")]:  # `. Set-Content x`
            words = words[1:]
        given = word_text(words[0], known) if words else ""
        command = "" if given.lower().endswith(".exe") else program(given)  # `sc.exe` and Git's `tee.exe` are programs
        written = written_word(words[1:]) if command in PS_WRITERS | PS_MAKERS else None
        if written and command in PS_WRITERS:  # shown by its plain name: the text before it could forge the reason
            writes.append((re.split(r"[\\/]", given)[-1], word_text(written, known), places))
        elif written and places[-1] and not UNSEEN_PART.search(text := word_text(written, known)):
            for path in (shell_path(name, places[-1]) for name in text.split(LISTED)):
                made.update((path, *path.parents) if len(path.parts) <= MAX_PATH_PARTS else ())
        elif command in CD_COMMANDS:
            if command in ("pushd", "push-location"):
                left.append(places)
            places = follow_cd(words[1:], known, places, made)
        elif command in ("popd", "pop-location") and left:
            places = left.pop()
        for what, target, where in writes:
            try:
                check_repo_write(what, target, where)
            except Ask as exc:  # a later write may still be a block
                ask = ask or exc
        if time.monotonic() > GLOB_STATE["write_until"]:
            ask = ask or late_write_ask()
            break
    if ask and any(place and inside_repo(str(place)) for place in (*started, *places)):
        raise ask


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def repo_path(path: str, folder: Path | None = None) -> str | None:
    """A path (a relative one from `folder`, else the session's) as the repo names it (`/` separators), or None
    outside it: device and admin-share spellings
    (`\\\\?\\C:\\dev\\…`, `//localhost/c$/…`) are read as `C:/…` first (`expand_path()`), or the secret scan was skipped
    for them (WL-139 audit)."""
    try:
        return resolved((folder or Path()) / expand_path(path)).relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return None


def inside_repo(path: str) -> bool:
    return repo_path(path) is not None


# One text for both agents (CLAUDE.md rule 17): post_edit_lint.py copies an edited one over the other two.
RULE_FILES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
# Where Antigravity alone would look for rules and skills; its pointers (`.agents/rules.json` …) and twins stay there.
ONE_AGENTS_PLACE = re.compile(r"(?i)^[._]agents?/(?:(?:rules|skills)/|(?:AGENTS|GEMINI)\.md$)")


def check_shared_setup(name: str) -> None:
    """What keeps one setup for Claude Code and Gemini (CLAUDE.md, "Two agents, one setup"; WL-163): a rule or a skill
    is written where both read it, and an edit of a rule file starts from three equal ones, or the copy that follows
    it would overwrite what only another one holds."""
    if ONE_AGENTS_PLACE.match(name):
        raise Blocked(f"`{name}` would be seen by Gemini only. Rules and skills live once, in .claude/rules/ and "
                      ".claude/skills/, where both agents read them (CLAUDE.md, \"Two agents, one setup\").")
    if name.casefold() in {file.casefold() for file in RULE_FILES}:
        texts = {path.read_bytes().replace(b"\r\n", b"\n") for file in RULE_FILES if (path := ROOT / file).is_file()}
        if len(texts) > 1:  # as bytes: one saved in another encoding differs, and crashes nothing
            raise Blocked("CLAUDE.md, AGENTS.md and GEMINI.md differ, and they are one text: an edit now would "
                          "overwrite what only one of them holds. Look at `git diff`, copy the newest over the others "
                          "with `uv run --no-project python .claude/hooks/post_edit_lint.py --sync <file>`, then add "
                          "what the others held.")


def check_write(tool_input: dict) -> None:
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    name = repo_path(path) if path else None
    if name is None:
        return  # e.g. the private memory directory, the scratchpad
    pieces = [tool_input.get("content"), tool_input.get("new_string"), tool_input.get("new_source")]
    pieces += [e.get("new_string") for e in tool_input.get("edits") or [] if isinstance(e, dict)]
    scan_text("\n".join(p for p in pieces if isinstance(p, str)), f"The text for `{Path(path).name}`")
    check_shared_setup(name)


def decide(event: dict) -> None:
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        check_command(tool_input.get("command") or "", powershell=tool == "PowerShell")
    elif tool in ("Read", "Grep"):
        check_file_tool(tool, tool_input)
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
    session happens to be), but a command's relative paths are the session's: judge them from its folder. Windows
    looks for a program in the current folder before PATH, so a `git.exe` planted there would run as the guard's own
    git (WL-140 audit): the variable turns that off."""
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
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

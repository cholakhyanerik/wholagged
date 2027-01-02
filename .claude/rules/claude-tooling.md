---
paths:
  - ".claude/**"
  - "CLAUDE.md"
  - "AGENTS.md"
  - "GEMINI.md"
  - "tests/test_claude_hooks.py"
  - "tests/test_claude_md.py"
trigger: model_decision
description: "What the guard hook blocks and asks and how it reads commands, the session and Stop hooks, agents and skills, the header a rules file needs. Read before changing .claude/, CLAUDE.md, AGENTS.md, GEMINI.md, tests/test_claude_hooks.py or tests/test_claude_md.py."
---

# The agents' tooling (`.claude/`) and keeping CLAUDE.md short

One setup for Claude Code and Gemini (WL-163). This file: the hooks themselves and the rules files. What Antigravity loads
from where, and how it calls these hooks: `antigravity.md`.

## Hooks
- Hooks run with `uv run --no-project python` and call `uv run --frozen`, so they never rewrite `uv.lock`.
- Each hook command is `VIRTUAL_ENV= uv run --no-project --no-config --directory "${CLAUDE_PROJECT_DIR}" --quiet
  python -I …` (`test_claude_hooks.py`). It needs a POSIX shell (Claude Code runs hooks through Git Bash on Windows).
  - `VIRTUAL_ENV=`: VS Code sets it to the project's `.venv`, and `uv run` exits 2 on a broken *active* venv (a
    half-finished rebuild), which Claude Code reads as "block": every Bash, Edit and Write call, even Monitor,
    stopped until the owner ran `uv sync`. Without it uv skips a missing interpreter and takes the system Python.
    The hooks use the standard library only, so any Python 3.15 runs them. A `python.exe` that exists but can't
    run still blocks: then `uv sync` from a terminal.
  - `--directory`: uv reads `.venv`, `.python-version` and `uv.toml` from its working folder upwards, so one planted
    in a folder the session moved into (`c:\tmp`, an unpacked download) would choose the guard's interpreter. From
    the repo it finds only the project's. `--no-config` also skips user-level `uv.toml`; `-I` keeps `PYTHON*`
    variables and the script's folder off `sys.path`.
  - The hook then starts in the repo, so `guard.py` first moves to the event's `cwd` (`enter_session_cwd()`): a
    command's relative paths (`rm -rf ..`) are judged from the session's folder, as before. It also sets
    `NoDefaultCurrentDirectoryInExePath`: Windows looks for a program in the current folder before PATH, so a
    `git.exe` planted there would have run as the guard's own git. The other three hooks set it first thing in
    `main()` too, since they run in the repo (`test_every_hook_looks_for_programs_on_path_only`).
- `guard.py` fails open (a crash lets the call run): keep `tests/test_claude_hooks.py` green when changing it.
- The guard also checks commands nested in `uv run`, `bash -c`, `powershell -Command` and `cmd /c`. Deeper than
  `MAX_DEPTH` (4) it asks instead of reading on: before WL-137, `uv run ` ×1000 was a RecursionError (fail open)
  and `cmd /c ` ×6 went unread. Each shell's own spellings (WL-139 audits; before them each ran `git push -f`
  unseen):
  - bash: any option cluster with `c` (`-lc`, `-ec`, `-o pipefail -c`: `shell_command_index()`), the command being
    the next word that is no option; `bash x.sh` runs a script, not read.
  - cmd: `/c`, `/k` and `/r`, any case, glued too (`cmd /cgit …`).
  - PowerShell (`powershell_command()`): any prefix of `-Command` (`-comm`, `-co`), `-Command:"…"`,
    `-CommandWithArgs`, `/` for `-`, and the first word that is no parameter (5.1 runs `powershell "git push -f"`);
    parameters that take a value by prefix or alias (`PS_VALUE_PARAMS`, `PS_VALUE_ALIASES`: `-ex Bypass`). An
    encoded command (`-EncodedCommand`, `-enc`, `-e`, `-ec`) asks; `-File` runs a script, not read.
  - `find … -exec` / `-execdir` / `-ok` runs its command up to `;` or `+` (`find_commands()`), judged as a command.
  - A git alias that starts with `!` (`git -c alias.x='!…'`, `git config alias.x '!…'`) asks, as `gh alias set` does.
- PowerShell ends a line at a lone carriage return too, so it is read as `\n` there (WL-163 audit: `git status` + CR +
  `git push -f` ran unseen); to bash it is a plain character.
- A continued line is one command (`join_continued_lines()`, before splitting): bash's `\⏎` is removed, PowerShell's
  `` `⏎ `` becomes a space. Left in, `\` was a word of its own that hid the endpoint of GitHub's docs-style
  `gh api \⏎ --method PUT \⏎ /repos/…`, and even the repo-delete block. Not inside single quotes, where both shells
  keep it (`cmd /c 'rd /s /q C:\⏎x'` hands cmd the root), and not in `cmd /c`, which has no such continuation.
- A download piped to a shell is found per line in two searches (`downloads_into_a_shell()`), lines split at `\n`
  only: one pattern with `[^\n]*?` was quadratic, and `curl|` ×30000 ran past the hook's 30 s timeout.
- A recursive delete is blocked for a drive root, the repo, `.git`, the home folder and any folder that holds one of
  them (`C:/dev`, `C:/Users`).
  - `expand_path()` expands `$VAR`, `${VAR}`, `%VAR%`, `$env:VAR`, `${env:VAR}` and `~`; on Windows it reads Git
    Bash's `/c/dev`, any admin share `//host/c$/` and the device forms `//?/C:/`, `//?/UNC/host/c$/` as `C:/dev`
    (on Linux `\` stays a plain character).
  - `judged_folder()`: a wildcard (`*?[{`) counts from the path before its first part, and a `..` after it climbs
    from there: `C:/d*`, `~/[^x]*`, `/c/*/wholagged` and `/c/tmp/*/../../dev` are blocked, and so is `build*` in the
    repo's own folder (name the paths exactly). Matching the pattern instead missed `[^x]`, `?*` and middle parts.
    It uses the OS's own `Path.parts`: with `PurePosixPath`, `C:/d*` began with a bare `C:`, the current folder.
  - Bash brace lists are expanded (`expand_braces()`), then PowerShell's `Remove-Item a,b` is split per item.
  - Relative targets are judged from every folder the command may be in (`moved()`, at most 16): the session's,
    and each place a `cd` / `pushd` / `Push-Location` / `Set-Location -Path:X`, `env -C`, `sudo -D` or
    `uv [run] --directory` leads. A `cd` can fail, run in a subshell or be undone (`cd -`, `popd`), so the session's
    folder is never dropped; the cost is that `cd /c/tmp && rm -rf build*` is blocked while the session is in the
    repo (give the full path instead). Past 16 folders the oldest `cd` destinations go, never the newest.
  - Limits, because a crash or a hook past its 30 s timeout lets the call run: brace expansion is iterative and
    stops at 64 words (the word then counts as a wildcard), and one recursive delete may need at most 2000
    target × folder checks (`MAX_PATH_CHECKS`), or it is blocked.
  - `unwrap()` knows each wrapper's options that take a value (`sudo -u root rm`, `nice -n 5 rm`) and the words it
    takes before the command (`WRAPPER_POSITIONALS`: `timeout 60 git …`, `flock /tmp/x git …`), and reads
    `env -S "…"` as the command; uv's global options before `run` (`uv --quiet run …`) are skipped, and so is a
    redirection before the command (`REDIRECTION`: `<x git push -f`, `2>/dev/null git …` ran unseen before WL-139).
  - Redirections are no arguments (`without_redirections()` in `check_tokens`): `git push --force >log` and
    `git<x push --force` (`tokens_of()` splits a redirection glued into a word without spaces) meet the git rules as
    `git push --force`.
  - Comments are dropped before splitting (`drop_comments()`: an unquoted `#` that starts a word, to the line's
    end), so `# don't` opens no quote that would hide the next lines; not inside `cmd /c`, which has no `#` comments.
  - A part that starts with a shell keyword (`if`, `then`, `do`, `while`, `!`, `{`, `coproc` …: `SHELL_KEYWORDS`),
    `function NAME` or cmd's `if [not] exist X` / `if errorlevel N` / `if a==b` is judged from the command after
    it. PowerShell script blocks (`if (…) { … }`, `ForEach-Object { … }`) are split into their own parts, while
    `${env:X}` and `@{ … }` stay whole; an assignment's value is the command (`$o = git push -f`, a hashtable's
    `b = git …`: `after_assignment()`). Not `for` / `case`: their part is words.
  - gh's options are read as gh (pflag) reads them (`gh_args()`): `-XPATCH`, `-X=PATCH`, `--method=PATCH`, a
    cluster `-iX DELETE`, `--` ends them. `gh_subcommand()` gives an option before the subcommand the next word, as
    cobra does (`gh secret -e pypi set …`), `-h` too: gh 2.106.1 runs `gh auth -h github.com token` as `token`;
    only `--help` stands alone. `check_gh()` finds every level with it, the command too (`gh -X PUT api …`,
    `gh repo --visibility=public edit`). `gh_api_call()` gives `gh api`'s method (fields or `--input` make it a
    POST, as in gh), endpoint (a full URL made a path; the query, a `#` fragment, which gh drops, and redirect words
    gone; percent-decoded, as GitHub decodes `user/%6Beys`) and fields as (name, value), quote characters removed
    (`unquoted()`: in PowerShell or a part with a backslash, shlex leaves them inside a word).
  - The repo in an endpoint (`REPO_PART`, case-insensitive): `repos/<owner>/<repo>`, one variable for both
    (`repos/$GH_REPO`) or `repositories/<id>`, which GitHub serves the same endpoints under.
  - A substitution inside double quotes runs too, so it is checked as a nested command (`quoted_substitutions()`,
    WL-138): bash's `"$(…)"` and `` "`…`" ``, PowerShell's `"$(…)"`; not in single quotes or after an escape
    (`\$(`, `` `$( ``). Unquoted ones are parts of their own already (`split_commands()`). A `$(…)` ends at its own
    `)`, quotes inside it read on their own (`closing_paren()`); never closed, it runs to the end. Bash's `$'…'` is
    a quote in which `\` escapes (`ansi_c_end()`), so `$'it\'s'` doesn't turn the quotes after it. They are judged
    after the command's parts, with every folder a `cd` among them leads to (`cd /c/dev; x="$(rm -rf …)"`), and
    with `inner=True`: no second secret scan or heredoc cut of a slice already scanned. Not in `cmd /c`.
  - Heredoc bodies are cut line by line (`cut_heredocs()`, linear: one regex retried from every `<<` was quadratic,
    and 160 kB of `cat <<a⏎` took 12 s); what follows `<<EOF` on its line stays, since the shell runs it. An
    unquoted heredoc's body (`<<EOF`, not `<<'EOF'` / `<<\EOF`) and a PowerShell `@"…"@` here-string's
    (`cut_herestrings()`) still run `$(…)`, so their substitutions are judged too.
  - A cut never runs past where bash ends the body, or it would hide commands (`heredoc_starts()`): a `<<X` in
    quotes or a comment starts nothing (`cat <<EOF # <<X`, `echo "<<EOF"`), a bare marker ends where bash's word
    does (`<<EOF.` is no `EOF` heredoc), and any line whose first word is the marker ends the body (`EOF)` ends one
    inside `$(…)`): ending too early only makes the guard read more.
  - Not modelled: bash backslash escapes (`\.\./x`), variables set in the same command (`D=/c/dev; rm -rf $D`),
    `case` branches (a `case x in a)` inside `$(…)` ends it early), backticks nested inside backticks, and shells fed
    by a heredoc or a pipe (`bash <<'X'`, `… | bash`); for gh, a token gh never hands out (`GH_TOKEN` already set),
    aliases that exist already, and `GH_PAGER` / `GH_BROWSER` / `GH_EDITOR`. The guard is a net for mistakes, not a
    sandbox.
- npm code nobody has read is blocked (`check_javascript()`, WL-173): it would run as the owner, whose Cloudflare login the
  website's Wrangler uses.
  - `npx`, `npm exec` / `x`, `npm init` / `create` with a name, and a bare `wrangler` (whatever copy is on PATH;
    `web/node_modules/.bin/wrangler` is the locked one and passes). What installs or
    rebuilds (`NPM_INSTALLS`: `install`, `ci`, `update`, `rebuild`, `link`, `dedupe`, their aliases and typos; `uninstall` and
    `prune` too, which bring the whole tree in line with the lockfile) and `npm audit fix`, unless `--ignore-scripts` is on (the
    last one counts; `=false`, a `false` after it, `--no-ignore-scripts` and anything after `--` don't). pnpm, yarn, bunx and
    corepack altogether, `bun x` / `add` / `install` and `deno … npm:x`.
  - The command is found as npm 12 finds it (`npm_command()`, from its own `lib/utils/cmd-list.js`): past options and their
    values (`npm --prefix web ci`; `NPM_VALUE_OPTS`, from its `definitions.js`), in camelCase, by the start of a name. Also `npm.cmd`,
    `npx.ps1` and `node …/npm-cli.js`.
  - Passes: `view`, `ls`, `outdated`, `audit`, `audit signatures`, `npx --version`, `npm ci --help`, `npm run x` (the repo's own
    script), and a lookup: `command -v npx` runs nothing (`unwrap()`).
  - npm 12 runs only approved packages' scripts by default; older ones run all. The flag says it for both.
- PowerShell's own writes to a text file of the repo are blocked (`check_powershell_writes()`, WL-173): 5.1 reads UTF-8 as the
  ANSI code page and writes UTF-16 or a BOM. `Set-Content`, `Add-Content`, `Out-File`, `Tee-Object`, their aliases,
  `[IO.File]::Write…` / `Append…`, and `>` of any stream; in the PowerShell tool, in Gemini's shell on Windows and in
  `powershell -Command "…"`.
  - Passes: a file outside the repo, `$null`, `NUL`, `2>&1`, `Tee-Object -Variable`, `env:X`, a binary file (`BINARY_FILE`), and
    what a program writes itself (`cmd /c "git show HEAD:x > x"`, `Copy-Item`), which keeps the bytes. So does all of Bash.
  - It has a small reader of its own (`powershell_statements()`: one pass; statements → words → pieces), since
    `split_commands()` cuts at every `(`, which parts `Set-Content (Join-Path …)` from its path, and `2>&1` at its `&`.
  - `>` redirects only where 5.1 says so (`redirects()`; the test's table was measured): after a space, a quoted word, a `(…)`,
    a stream's number, `$x` at the start. In `echo a->b` it is a letter.
  - A path is followed through what scratch scripts use: `$s = "…"`, `$env:TEMP`, `$PWD`, `"$s\x"`, `"a" + "b"`, `Join-Path`,
    `[IO.Path]::Combine`, `Resolve-Path`, `mkdir`, `(Get-Item x).FullName`, temporary files, `cd` / `Push-Location` / `Pop-Location`.
  - What it can't read becomes `UNSEEN` inside the text, not an unknown whole: in `"$env:TEMP\a_$PID.txt"` the folder decides.
    With no folder to go by (`$_.FullName`, a parameter, a splat) it asks, but only while the command starts or works in the repo.
  - `places` holds every folder PowerShell may be in, the likeliest last: a relative path there is blocked, one that is in the
    repo only from another asks. A nested PowerShell starts where the last `cd` led if that folder exists and nothing may have
    undone it (`CD_UNDONE`: a `(`, `cd -`, `popd`). A `cd` to a folder that doesn't exist, and that the command doesn't make, leads
    nowhere known: the shell goes on in the old one. .NET doesn't follow `cd` at all (measured).
  - A comma parts two files only outside quotes (`LISTED`).
  - Its ask gives way to any other (`WriteAsk`, `weightier()`), from a nested command too: the owner approves the whole command
    after reading one reason, and a token's or a key's matters more. Nothing from the command goes into a reason but through
    `shown()` or as a fixed name.
  - Time: `WRITE_SECONDS` of the hook's 30 s, checked at every path (one path of 2,000 parts × 600 took 34.5 s), then it asks and
    the other rules go on. `moved()` has `CD_SECONDS` for the same reason. No text grows past `MAX_PATH_CHARS`.
  - Not modelled: `Export-Csv`, `New-Item -Value`, `StreamWriter`, a script file (`-File`), `iex "…"`, `Start-Process`, quotes inside
    `"$(… "x" …)"`, a temporary file moved over one of the repo, and text 5.1 pipes to a program (it sends Armenian and
    Russian as `?`).
  - A replay of 10,087 past commands changed eight answers, each a real breach: seven `npx wrangler`, and the `Set-Content`
    that once put a BOM into both `pyproject.toml`.
- PowerShell's `<# … #>` is a comment where a word could start (`quote_mask()`, WL-173), so what stands in it is no command.
- Only one kind of quotes comes off a word (`without_quotes()`, WL-173): with both, `powershell -c "'x' | Out-Null; git push -f"`
  kept an odd `'` that hid the push.
- Documents and spreadsheets (pdf, docx, xlsx, csv) are not committed unless listed in
  `.claude/hooks/allowed-documents.txt`.
- `stop_check.py` runs ruff, ty and the tests (`CHECKS`; all of them, as the next stop checks nothing) when code, a rule file, `.claude/`, `.agents/`, a
  README, `SECURITY.md`, `CONTRIBUTING.md`, `CLA.md`, `alias/`, `packaging/`, `web/` or `.github/` changed.
- `session_start.py` reports CLAUDE.md growing past ~200 lines, and AGENTS.md or GEMINI.md that no longer say the same.
- One text in three files (WL-163): after an edit of CLAUDE.md, AGENTS.md or GEMINI.md, `post_edit_lint.py` copies it to
  the other two and says so.
  - Before the edit, the guard blocks it while the three differ (`check_shared_setup()`): the owner may have changed one
    by hand, and the copy would overwrite that. The way out is in its message: look at `git diff`, `--sync <the newest>`,
    then add what the others held. They are compared as bytes without git's CRLF: read as UTF-8, one that PowerShell
    saved in another encoding crashed the guard, which lets the call run. The secret scan of the edit comes first.
  - A change by a shell command or a merge is seen by no hook: the Stop hook's tests, the session check and CI find it.
  - The guard also blocks a file in `.agents/rules/` or `.agents/skills/` (and Antigravity's other spellings, `.agent/`,
    `_agents/`), and an `AGENTS.md` / `GEMINI.md` in there: only Gemini would see it.
- `build_backend_status()` (WL-152): the local uv past the `uv_build` range is an ACTION only when CI's uv isn't held
  back. The range has to hold CI's uv, the newest in the pinned `setup-uv`'s checksum list, not the local one.
  - `ci_uv_held_below()` takes the one `setup-uv` pin (SHA and `# vX.Y.Z` comment) from the workflows and reads its
    `known-checksums.json` at that SHA. Newest uv there still under the range's end → the plain note "Build backend: …
    stays …"; at or past it → the ACTION, whether or not the list holds the local uv (the offline builds would fail).
  - A setup-uv release newer than the pin brings the ACTION back even if its list wasn't read: `update-deps` bumps the
    pin first, and the note returns if CI's uv is still held back. Without it the note would never end, since a pinned
    list never changes.
  - No single pin, or no usable answer for the list → the ACTION. No answer for the release → the note.
- `fetch_json()` reads the hook's public files (that list, the release, Wrangler's newest version) with `urlopen`, no
  gh login: a byte limit (`run()` can't cap what `gh api` prints) and `FETCH_SECONDS` for the whole call, in a daemon
  thread left behind when late, as `urlopen`'s timeout counts anew per address and read.
- `dependabot_status()` (WL-172): an ACTION while Dependabot has a pull request open. The author's login alone decides (nobody else can
  have one with `[bot]`), and nothing of the pull request is shown.
- `session_start.py`'s `repo_settings_status()` reads GitHub's release settings (WL-135) and Actions settings
  (WL-136) with `gh api repos/cholakhyanerik/wholagged/…` (the repo fixed, so `GH_REPO` or an `upstream` remote
  can't point it elsewhere; every endpoint in one parallel round (22 today), 10 s each, then the ruleset by the id
  the list gives; about 1.5 s, the test `test_session_start_asks_github_all_at_once` holds every call at a barrier).
  - Only for an admin (`permissions.admin` of the repo): anyone else gets "not checked", never an ACTION, as they
    can't read secrets or a ruleset's bypass list. No repo answer at all: "could not check (offline …)".
  - Drift, in one `ACTION (rule 9)` line: a `STORE_*` secret among the actions, Dependabot, agents or Codespaces
    secrets; environments besides `pypi`, `store` and `store-submit` (a count, never their names: a job that names a
    missing environment makes it, an approved run of a fork's workflow too); one of those gone (a 404), not custom-policy or not
    exactly one `v*` tag rule; ruleset `release-tags` gone, not active, not on `refs/tags/v*` alone, short of its
    four rules or bypassed by more than the admin role. Only the fields the settings set are compared.
  - What it couldn't read (a timeout, a second page, a ruleset without `bypass_actors`) is a note, never drift.
  - Actions drift, in the same line: each field of `ACTIONS_SETTINGS` (`ci.md`'s WL-5 values) that differs, as
    "`<endpoint>` <field> is <value>, not <expected>"; immutable releases answering 404 (as GitHub's docs say it
    may) is drift too. Private vulnerability reporting (WL-93) sits in the same table. Actions off: only `enabled` is
    judged there. The allow-list is skipped unless `allowed_actions` is `selected` (GitHub gives a 409 then).
  - The allow-list against `ALLOWED_ACTIONS` as a set, after a shape check fixed in the hook (`EXACT_PIN`,
    `DEPENDABOT_PATTERN`), not read from the repo: any other entry, live or in `ALLOWED_ACTIONS`, is drift ("not an
    exact pin" / "only exact pins … belong there"), never a pin to add. So a widened `DEPENDABOT` in the tests can't
    make the hook ask for a wider setting (WL-136 audit). `test_workflows.py` checks the same shape.
  - Secret scanning and push protection (`security_and_analysis` in the repo answer, admins only) must be
    `enabled`; `vulnerability-alerts` (Dependabot alerts) answers 204, which `gh_api()` gives as `{}`, or 404 (off).
  - `allowed_actions()` reads `ALLOWED_ACTIONS` from `tests/test_workflows.py` with `ast`, never importing it: a
    tuple or list of string literals or names of module-level strings (`DEPENDABOT`). The list and each name must
    be bound exactly once in the whole file (`_bindings()`: assignments anywhere, loops, `with`, walrus, imports,
    `def`, `global`, `except … as`, `match` captures, `del`), by a plain top-level `NAME = …`; `from … import *`,
    `+=`, a call, an f-string or `*rest` give None, a note, never a guess. `globals()` / `exec` aren't modelled: a
    test compares the reader with the imported list. A symlink, a non-file, over 256 kB, or a parser overflow
    (`MemoryError` / `RecursionError` on deep nesting) also give None; a BOM is fine.
  - Names from GitHub or the repo go through `_listed()`: a plain name as is, anything else as a JSON string, ten at
    most, so no newline in a crafted name can forge a line of the session context.
  - Private vulnerability reports (WL-141): `security-advisories?state=triage` (sent, not accepted) and `=draft`
    (accepted, fix not published) in the same round; `advisories_waiting()` gives a second line,
    ``ACTION (rule 9): private vulnerability reports are waiting (N in `triage`, …)``, under the settings line. Only
    each list's length is read: a stranger writes the title and text. GitHub answers a misspelt state with `[]`, so
    the tests spell both states out; a full page (100) reads "100 or more"; an answer that isn't a list is a note.
    It is worked out before the settings are judged, which run in a `try`: an answer of a new shape gives "could
    not judge them", and the reports line still follows.
  - `main()` splits a probe's output at `\n` and gives each line its `- `, so text from outside must go through
    `_listed()`, `json.dumps` or `repr` first, or be left out. Text a stranger can write is left out: report
    contents, environment names, and the runs of a fork's pull request, whose workflow file and branch its author
    chose. `ci_status()` asks `gh_api()` for the newest run of each event in `OWN_EVENTS` (`push`, `release`,
    `workflow_dispatch`: `actions/runs?event=…&per_page=1`, in parallel; GitHub filters, so a fork's many runs can't
    push ours off the page) and names the newest whose `head_repository` is this repo. A new trigger in a workflow
    joins `OWN_EVENTS` unless a fork can start it.
  - `release_drift()`, `actions_drift()`, `alerts_drift()` and `advisories_waiting()` are pure; the tests feed them
    recorded answers. A new release environment goes into `RELEASE_ENVIRONMENTS` (`pypi`, `store`, `store-submit`
    since WL-134), or every session reports it.
- Besides blocking, the guard can ask (`raise Ask`, printed as permissionDecision "ask"): `gh secret set` without
  `--env store` (the last `--env` wins) asks for any name (WL-138); a `STORE_*` name, `-f` or a name it can't see
  (`$n` in a loop, `xargs`, none) each give their own reason. `check_command` judges every part of a command before
  an ask goes out, so
  `gh secret set STORE_X; git push -f` is still blocked; a part that crashes while an ask is pending gives the ask
  instead of failing open.
- It also asks before a write to the repo's security settings (WL-137; `check_gh_api()`, `security_ask()`):
  - `gh api` with any method but GET / HEAD to an endpoint `SECURITY_API_PATH` matches (`SECURITY_ENDPOINTS`, a
    whole path part): `actions/permissions…`, `actions/oidc…` (WL-134's token subject), run approvals
    (`actions/runs/<id>/approve`, `pending_deployments`), `environments…`, `rulesets…`, branch protection,
    `immutable-releases`, `vulnerability-alerts`, `automated-security-fixes`, `private-vulnerability-reporting`,
    `security-advisories…` (publishing a report before its fix is out), `secret-scanning…` (push-protection bypasses, alert dismissals), `dependabot/alerts`, the actions / Dependabot /
    agents / Codespaces secrets, webhooks (`hooks`), and who may push to or own the repo (`collaborators`,
    `invitations`, `keys`, `transfer`: an added admin bypasses `release-tags`).
  - Blocked, not asked: rule 8 through the API (`GIT_REFS_PATH`): a DELETE of `git/refs/…` (a branch or a tag; the
    admin's token gets past `release-tags`), a ref PATCH with `force` true, and one with an `--input` body it can't
    read. A plain fast-forward PATCH and a new ref (POST) pass.
  - A write whose endpoint it can't read (`unseen_endpoint()`): none (`xargs gh api -X DELETE`), `$(…)`, a backtick,
    or a variable past the repo part (`repos/$GH_REPO/issues` alone is read).
  - A PATCH of the repo with a `security_and_analysis[…]` field. `gh api graphql` (any method) with a mutation, a
    query it can't read (`@file`, `--input`, `$(…)`, a variable, a here-string's `''`: `UNSEEN_QUERY`) or none;
    rulesets have GraphQL mutations.
  - `gh repo edit --enable-secret-scanning…` / `--enable-advanced-security`, and `gh repo deploy-key add` with
    `-w` / `--allow-write` (pflag's false values `false`, `f`, `0` turn it off; `-w=false` still asks).
  - An ask, not a block: pin bumps (`ci.md`) and finish-task's reported flaws write there on purpose. The reason names the endpoint through
    `shown()` (a JSON string unless plain), so a crafted one can't add lines to the prompt.
  - The SessionStart check reads back the Actions, release, scanning, alert and private reporting settings, not
    collaborators, keys, invitations or a transfer: for those the ask is the only net.
- And before gh's own token or the account's push access leaves its place (WL-138):
  - `gh auth token`, also inside `"$(…)"` (a raw API call with it gets around every `gh api` rule);
    `gh auth status -t` / `--show-token`; `git credential fill`, and a helper's `get` anywhere in its arguments
    (`gh auth git-credential`, `git credential-manager`, `git credential-store --file x get`,
    `git-credential-*.exe`): they print the token git's helper holds for GitHub (Git Credential Manager here, or gh
    after `gh auth setup-git`); `gh auth login` / `refresh` with `-s` / `--scopes` (`check_gh_auth()`).
  - `gh ssh-key add`, `gh gpg-key add`, and `gh api` writes to `user/keys`, `user/gpg_keys`,
    `user/ssh_signing_keys`, `user/codespaces/secrets`, `user/installations` (`USER_API_PATH`): access for the
    whole account.
  - `gh alias set` / `import` (an alias runs as a command the guard never sees), `gh config set pager` / `editor` /
    `browser` (a program gh runs later) and `gh extension install` / `upgrade` (downloaded code that runs as a gh
    command).
  - `gh secret set` / `delete` (alias `remove`) of any name outside environment `store`, as the same `gh api`
    write asks (`check_gh_secret_delete()`); `STORE_*` names keep their own reason.
- And before someone else's pull request comes in (WL-174; `stranger_ask()`, `merge_ask()`; why: `ci.md`): `gh pr checkout` / `co`, `gh co`
  (gh's own alias), `git fetch` / `pull` of `pull/<n>/head`, `gh pr merge`, and the API's `pulls/<n>/merge`. Not modelled: a clone
  or a fetch of the stranger's own repository.
- And before any command, Read or Grep names a private key or a credential file (WL-139, WL-140):
  `guard-credentials.md`. A tool the guard judges must be in the PreToolUse matcher of `settings.json` too
  (`test_the_settings_send_the_guard_every_tool_it_judges`).

## Agents and skills
- Subagents use `model: inherit` and no `effort` field (rule 13). Each has a twin in `.agents/agents/` with the same `name`
  and `description` (`antigravity.md`): change both.
- A skill's `name` is its folder's, and its `description` stays under 1,024 characters (the Agent Skills standard, which
  both agents read). No `$ARGUMENTS` or `$1` in its text: Antigravity doesn't fill them in, and Claude Code adds what the
  user typed at the end by itself.
- Agents and skills added to `.claude/` load only in the next session. In the session that creates them,
  run a `general-purpose` agent and tell it to follow the agent file.
- The auto-mode classifier may refuse edits to permission rules in `.claude/settings.json`. Don't work
  around it; mention it to the owner.

## CLAUDE.md and `.claude/rules/` (rule 17)
- CLAUDE.md (= AGENTS.md = GEMINI.md) holds only the owner's rules, the architecture and pointers. Aim for ~200 lines; 400
  and 24,000 bytes are the limits: Antigravity cuts a rule file there and drops the rest.
- Everything else goes into a `.claude/rules/<topic>.md` file with a header that serves both agents:
  ```
  ---
  paths:
    - "src/wholagged/gui.py"
  trigger: model_decision
  description: "What is in it. Read before changing src/wholagged/gui.py."
  ---
  ```
- `paths:` is Claude Code's, which skips every other field: it loads the file when it reads a matching one. Without it,
  or with YAML that doesn't parse, the file loads in every session.
- `trigger:` and `description:` are Antigravity's: Gemini sees the path and the description and opens the file itself, so
  the description names the files it covers. Without a valid `trigger` the file is silently discarded.
- Keep the description on one line in double quotes, without `"` or `\` inside: both YAML readers take that.
- Globs are relative to the repo root. Write each one out; no `{a,b}` braces.
- Every glob must match at least one file, or the file silently never loads (for example after a rename).
- The files lie directly in `.claude/rules/`: Antigravity looks one folder deep.
- **At most 40,000 characters, 45 KiB and 800 lines.** Claude Code gives a session with a 200K context only the first
  40,000 characters of a file that loads on demand (code.claude.com/docs/en/memory), and one read in Antigravity ends at
  45 KiB or 800 lines. The rest comes only if the agent decides to read on. `packaging.md` had 50,183 characters, so its
  end, the Store part, was missing there (WL-163): split a file well before that.
- List every rules file in CLAUDE.md's last table.
- `tests/test_claude_md.py` checks all of the above, and that CLAUDE.md has no `@` imports.

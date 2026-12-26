---
paths:
  - ".claude/hooks/guard.py"
  - "tests/test_claude_hooks.py"
trigger: model_decision
description: "The guard's ask before a command, Read or Grep opens a private key or a credential file: what counts, what passes, time limits. Read before changing .claude/hooks/guard.py or its tests."
---

# The guard's credential-file ask (WL-139, WL-140)

`guard.py` asks before a Bash or PowerShell command names a private key or a credential file
(`check_credential_words()`): reading one puts the secret into the transcript, and from there into anything Claude
sends. `cat ~/.ssh/id_ed25519` read the key `origin` pushes with. The Read and Grep tools ask for the same files
(`check_file_tool()`). The rest of the guard: `claude-tooling.md`. For Gemini's `read_file` and commands the ask
comes through `antigravity.py`.

## What counts (`names_credential()`, `path_parts()`)
- Anything in an `.ssh` folder but `*.pub`, `known_hosts`, `config` and `authorized_keys`; the `.ssh` folder itself
  (`tar`, `cp -r`, `grep -r` read every key in it).
- A `.wrangler/config` folder and its files (Wrangler's Cloudflare login); `hosts.yml` (gh's token) and `credentials`
  (git's, AWS's) anywhere; SECRET_FILE_RE's names (`.env`, `.git-credentials`, `.netrc` / `_netrc`,
  `.credentials.json`, `private-patterns.txt`, `*.pem`, `*.key`, …) but `*.pub`. A bare `.key` is no name.
- Windows' other spellings: trailing dots and spaces (`.ssh.`, `"id_rsa "`), an alternate stream (`.env::$DATA`),
  an 8.3 name (`SSH~1`, `GIT-CR~1`: `SHORT_NAME`, matched by its first letters).
- A last part with a space inside is a sentence, not a file (`… ~/.ssh/id_rsa keys`), but not in a tool's path
  (`is_path`: Read of `~/.ssh/my key` asks).
- A wildcard or 8.3 folder part counts as `.ssh` only right under a home folder (`is_home()`: `HOME_FOLDER`, at most
  three parts, or an absolute wildcard path that could be one, `/c/*/*/.ss*`), so `gc src\*\x.py` passes. A wildcard
  takes dot names (`dots`) in PowerShell, on Windows (its programs expand a quoted `*` themselves: `findstr . *`) and
  in bash after `shopt -s dotglob` (`uses_dotglob()`); bash's own `*` skips them. A `.wrangler` wildcard needs its dot.

## Which words are judged
- Every word of the part, assignments' and wrappers' too (`K=~/.ssh/id_rsa`, `xargs -a x`), and its redirections
  (`without_redirections()`: `<.env cat`, `cat<.env`, `cat .env>&2`; `tokens_of()` splits a redirection glued into a
  word without spaces, `split_redirections()`). In each (`word_paths()`): the word without quote characters
  (`gc .e'nv'`), the value of `--x=` / `-X:` / `if=` / `k=@x` (`OPTION_VALUE`) or of a glued short option
  (`curl -d@.env`, `-T.env`), PowerShell's list pieces, without a leading `@` or redirection, and without gh's
  `#label` (`gh release upload v1 ~/.git-credentials#x` publishes it). PowerShell's backticks are dropped, bash's
  `$'…'` is read as `'…'`, and `\` is read as `/` on every OS.
- The program word as written (`gc (".env")` and cmd's `for /f … in (.env)` leave the file where a program goes).
- A relative name also from each folder the command may be in (`cd ~/.ssh && cat github`).
- A POSIX shell's words after its `-c` command (`bash -c 'cat "$0"' ~/.ssh/id_rsa`).
- Code (`CODE_CREDENTIAL` names: `Path.home() / '.ssh'` shows no path): every word after an interpreter that is the
  program or what `uv run` runs (`check_code_words()`: `python -Ic`, `perl -le`, a `<<<` here-string), a heredoc fed
  to one (`feeds_interpreter()`: the piece of the start line with the `<<` runs an interpreter or `uv run … -`), and
  a line piped into one (`echo "…" | uv run python -`). So a script that writes docs about these files asks too:
  write such text with the Edit tool. A commit message's heredoc is text (`… && git commit -F - <<'EOF'`).
- `find … -exec` with a `-name` / `-path` pattern that matches `CREDENTIAL_SAMPLES`, or a `-regex` that names one
  (`FIND_REGEX_HINT`, never compiled: a crafted regex would be ReDoS).
- A brace list past `expand_braces()`'s 64 words, and a path past `MAX_PATH_CHARS` / `MAX_PATH_PARTS`, ask: judged
  as written, `{,,,,,,,,}{,,,,,,,,}.env` passed.

## What needs no prompt
- A bare program name; a test, `stat` or `touch` (`NO_READ`); git's `check-ignore`, `ls-files`, `status`
  (`GIT_NO_READ`), whose redirections are still judged (`--stdin < .env` prints the lines).
- A listing or a `cd` (`FOLDER_LISTERS`, `CD_COMMANDS`) naming the `.ssh` folder itself: `ls -la ~/.ssh` passes,
  `ls ~/.ssh/id_rsa` asks (its output can reach `xargs cat`).
- Text (`text_words()`): `TEXT_OPTIONS` (`git … -m` / `-am` / `--message=`, `git log -S` / `--grep`, gh's `--jq` /
  `--template` / `--title` / `--body` / `--notes`, `pytest -k`); a search's, a stream editor's or jq's pattern
  (`search_pattern()`: `-e` / `-Pattern`, glued (`-e.`, `-ie.`) or abbreviated (`--reg=`, `--e=`, awk's `--source`),
  else the first word that is no option, no option's value (`SEARCH_VALUE_OPTIONS`; every Select-String parameter
  but a switch takes one) and no redirection; with `-f` the pattern file is judged and no word is a pattern;
  `git grep` too). Text that starts like a path (`PATHLIKE`: `~`, `/`, `$`, `%`, `C:\`) is judged all the same.
- A nested shell's command and what `uv run` runs: each is judged as a command of its own (`uv_run_inner()`).

## The Read and Grep tools (`check_file_tool()`, WL-140)
- Read's `file_path` and Grep's `path` are judged as written and where they lead (`resolved()`: a link, an 8.3 name),
  relative ones from the event's `cwd`. The `.ssh` folder itself asks for Grep only: Read gives no folder's content.
- Grep's `glob` (`grep_globs()`: split at spaces and commas outside braces, excluding patterns dropped) asks when a
  pattern names such a file (`.env`, `.ssh/**`) or matches one of `GLOB_SAMPLES` (`id_*`, `*.pem`), but not when it
  takes in a whole ordinary type (`ORDINARY_SAMPLES`): `*.json` and `**/*.yml` match `secrets.json` and `hosts.yml`.
  `\` is read both as ripgrep's escape (`id\_rsa`) and as a Windows separator; `**` as no folder too.
- Grep also asks when a credential file or the `.ssh` folder lies right in the folder it searches or its glob names
  (`~`, `~/.claude`, `login/**/*.json`: `credentials_in()`, one listing with `folder_names()`) and the glob takes it in.
  Source code and samples there (`HARMLESS_NAME`: `secrets.py`, `.env.example`) don't count.
- In the repo, without a glob, a file git ignores doesn't count (`skipped_by_grep()`), as the tool skips it; else every
  Grep in `.claude/` would ask for `settings.local.json`. Checked with the tool: a glob that takes files in (`*.json`)
  beats `.gitignore`, and a search right in an ignored folder reads it, so both ask. At most two `git check-ignore`
  calls; past `MAX_IGNORED` files it asks.
- Grep's `pattern` is text. Glob isn't hooked: it lists names, like `ls`.
- The hook costs about 0.2 s per call. A replay of this project's 3788 past Read and Grep calls asked for none.
- Not modelled: a credential file deeper under the searched folder (Grep in `~/.config` reads `gh/hosts.yml`, as
  `grep -r token ~/.config` does), or in one with over `MAX_GREP_NAMES` names; a `!` pattern or Grep's `type` that
  leaves the file out (`!.credentials.json` in `~/.claude` still asks).

## Wildcards and time
- A wildcard in the last part is expanded where the command runs (`globbed()`): `cat .e*` asks only where a `.env`
  is. Each folder is listed once per command (`folder_names()`, `os.scandir`, at most `MAX_FOLDER_NAMES` names) and
  each folder and pattern judged once (`glob_kinds()`, one kind back, not a list: a list per brace variant made
  `{*,*,…}` quadratic). A folder it doesn't list (a wildcard in it, which could walk a drive; a network share; a
  bigger one) is guessed: the pattern against `CREDENTIAL_SAMPLES` (`*/.e*` asks), unless it is wildcards only.
- Past `MAX_GLOBS` folder reads or `GLOB_SECONDS` it asks, and past `HOOK_SECONDS` (20 s) for the whole command
  (`out_of_time()`, in the word loop, every variant and glob, and per heredoc start line): a hook past its 30 s lets
  the call run. Out of time, only the credential work stops (`GLOB_STATE["late"]`): every part still meets the other
  rules, so a later `git push --force` stays blocked. `check_command` resets all of it (`reset_globs()`).
- Linear by design, each with a test that also runs it through the real hook: `OPTION_VALUE` (`-*[\w.-]+` was n² on
  a word of dashes: 35 s for 64 kB), `BRACE_LIST` (`[^{}]*,` was n² on `{,,,…`: 36.7 s), `uses_dotglob()` (one
  pattern from every `shopt`: 36 s), heredoc start lines read once with all their bodies (37 s), `feeds_interpreter()`
  and `UV_RUN` (no `[^\n]*` between two words), the home-folder join (at most three parts).
- Network paths (`//host/share` on Windows, `network_path()`) are never listed or resolved (`resolved()`, for the
  delete and `cd` rules and `inside_repo()` too): that opens an SMB session, which hands the user's NTLM hash to any
  host a command names before the command is judged. A test spies on `os.scandir` and `Path.resolve`.

## Tests
- A path test must hold on Linux too (CI): Git Bash's `/c/…` is `C:/…` on Windows only (`expand_path()`), so such a
  case gets a Windows-only test, and the shared list spells it so both read it (`/*/*/.ss*/github`).
- Wildcards read the test's folder: the autouse fixture's `private-patterns.txt` sits in `tmp_path`, so put the
  test's files in a subfolder.

## Limits
- It runs after the part's other rules, so `git add -f .env` stays blocked.
- Not modelled: a program that opens the file itself (a script file, `ssh` finding its key), a variable used later
  (`cat $K`), names fed through a pipe or a substitution (`ls ~/.ssh | xargs cat`, `cd ~/.ssh && cat $(ls)`,
  `gci ~/.ssh | gc`), a wildcard folder part that isn't `.ssh` (`~/.config/*/x`: guessed by the name only), bash's
  `\` escapes and `$@` inside a name, cmd's `^`, a `.wrangler` wildcard without its dot (PowerShell's `~\*\config`).
- `settings.json` denies Read of `.env`, `*.pem`, `*.key`, `*.pfx` and `*.p12` outright; the hook's ask covers the rest.
- A replay of this project's past commands (about 8000) found no slow one; the new asks were scripts that write
  docs about these files, tests that plant them, and real reads of gh's or Wrangler's login or the patterns file.

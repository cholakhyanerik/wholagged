# Changelog

All notable changes to wholagged are listed here, newest first.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.1] - 2027-01-02

Nothing changes in the app.

### Fixed
- README: on a minimal Linux with X11 the window needs more system packages than the one named. The command installs all of them
  now. (WL-174)

## [1.0.0] - 2027-01-02

The first full version: Dota 2, CS2 and Deadlock, seven checks from your router to Valve's relays, a verdict that tells your home
network, your provider and Valve apart, in Armenian, Russian and English, on Windows, macOS and Linux.

### Added
- The Microsoft Store page has a wide picture at the top, the app's icon on the window's background. (WL-174)
- [CONTRIBUTING.md](CONTRIBUTING.md): how to help, with the rules for the code. A pull request agrees to the
  [Contributor License Agreement](CLA.md): your work stays yours, and it may also be
  a part of wholagged's commercial licenses. (WL-174)

### Changed
- The app icon has the orange of the window's main button: in the window, in Start, on the taskbar, in the Store and on the
  website. (WL-174)
- On a Mac, the window's title bar and the "Save as" window are dark, like the rest of the app. (WL-174)
- For contributors: the window's tests run on macOS too, for every pull request. (WL-174)

### Security
- For contributors: the hook that checks the coding agents' commands asks before someone else's pull request is checked out or
  merged, and the rules say how one is read. (WL-174)

### Fixed
- On a Mac, the window could freeze for good as soon as it opened, seen on an Intel one with macOS 26: Qt, which draws the window,
  waited for an icon the system never sent. The app doesn't let it ask any more. The window now works on macOS 15 and 26, on
  Apple Silicon and on Intel. (WL-174)

## [0.18.3] - 2027-01-01

Nothing changes in the app.

### Added
- README: "Clean computer", the way from a computer with nothing installed to the app running from its source code: which programs
  and versions it takes, the commands in order, and how to check that everything works.

### Changed
- README: the winget line that installs uv names its source (`-s winget`), so a new Windows doesn't ask about the Microsoft
  Store's terms first.
- For contributors: the project's rules have a 20th one that keeps "Clean computer" up to date, and the tests compare its versions
  with the project's own files.
- For contributors: on a new computer the session check says where the list of private details is copied from, and the rules say how
  to set up the website's tool and the Windows SDK.

### Fixed
- On the PyPI page, the README's links to the license, the changelog and the project's other files led nowhere. They open GitHub now.
- README: it said that the window's own tests run on Windows only. They run on Linux too.

## [0.18.2] - 2027-01-01

Nothing changes in the app.

### Security
- For contributors: the hook that checks the coding agents' commands also blocks npm code nobody has read: `npx`, and an npm
  install without `--ignore-scripts`. (WL-173)

### Changed
- For contributors: the same hook blocks text files of the repo written by Windows PowerShell (`Set-Content`, `Out-File`, `>` …),
  which breaks Armenian and Russian letters. (WL-173)

### Fixed
- For contributors: the hook overlooked a command inside another shell when quotes of both kinds stood around it, and one after
  hundreds of `cd`s. (WL-173)

## [0.18.1] - 2026-12-31

### Fixed
- On Linux, some texts in the window were cut off when the system's font is wider than Windows' (DejaVu Sans, Noto Sans): *Copy
  report* in Armenian, the question at the top, the frame around the guilty side. Such a font is now drawn a little smaller, so
  every text fits. (WL-172)
- On Linux, the answer to "What does Dota show?" could end in "…" although there was room for all of it. (WL-172)

### Changed
- For contributors: the tests run in parallel by themselves, about 20 seconds instead of a minute; the window's tests run on Linux
  too; `uv run ty check` checks the types, on GitHub as well; a test keeps the Armenian and Russian READMEs in step with the
  English one. (WL-172)
- GitHub's checks, whole jobs before → after: Windows 72–126 s → 73–84 s, macOS 145–179 s → 79–81 s. Linux took 27–38 s and takes
  about 41 s, now with 200 window tests and the types. (WL-172)

### Dependencies
- Development only: pytest-xdist 3.9.0 and ty 1.5.0 added. Once a month Dependabot reports new versions of the GitHub Actions in use.
  (WL-172)

## [0.18.0] - 2026-12-31

### Added
- The window remembers the language and the game you picked and opens with them the next time. Both are kept on your
  computer only; `--lang` and `--game` still win, for that start. (WL-171)
- Shortcuts: Enter starts the check or starts it again, Ctrl+Shift+C (⇧⌘C on a Mac) copies the report. If you moved to another
  button with Tab, Enter presses that button. (WL-171)
- *Save report* writes the report to a text file where you choose, next to *Copy report*. (WL-171)
- While a check runs, the window shows how many seconds have passed. (WL-171)
- *About* at the top of the window: the version, the license, links to GitHub and GitHub Sponsors, the open-source parts
  inside, and in the Microsoft Store's app their license texts. (WL-171)
- Screen readers read each check and each number with its state as one line. (WL-171)
- `--help` (`-h`) lists the options in your language, `--version` shows the version. In a program without a console they open a
  message box. (WL-171)

### Changed
- `wholagged-cli` started outside a terminal (a double click, Win+R) waits for Enter, so its window no longer closes on the
  verdict. In a terminal, or when its output goes to a file or another program, it ends as before. (WL-171)
- The privacy policy says what the app remembers, what *Save report* does and which pages *About* opens. (WL-171)

### Fixed
- An error inside the app while it made the verdict left the window on "Checking…" for good. Now the results stay, the report can
  be copied without a verdict, and the check can be run again. (WL-171)

## [0.17.0] - 2026-12-31

### Added
- The verdict names what you really use. When the trouble starts at home, it says your Wi-Fi, or your cable and router,
  instead of listing them all, and the first step fits: a cable test on Wi-Fi, a look at the cable on a cable. (WL-170)
- With no internet and no router, the app tells three cases apart: your computer isn't connected to a network, the
  connection it dials itself (PPPoE, a modem) has no internet, or your VPN has none. (WL-170)
- When your traffic goes through a VPN, the verdict says so where the VPN may be the cause, and turning it off is the first
  step. (WL-170)
- The home network row and the report say whether your computer is on Wi-Fi or a cable, and whether a VPN is on, when the
  system tells. (WL-170)

### Changed
- On a cable, the advice no longer talks about Wi-Fi. (WL-170)
- The privacy policy says that the app reads what kind of connection leads to your router, and that the report names it. (WL-170)
- On Windows, one check opens a handful of ping handles instead of one per ping. (WL-170)

### Fixed
- With a VPN on a TAP adapter (OpenVPN's classic driver) that takes all traffic, the home network check measured the VPN
  instead of your router. The same happened on Linux with NetworkManager's OpenVPN. (WL-170)
- On Windows, a router that took a moment to answer could be counted as packet loss, and the verdict could then blame your home
  network. Windows stops waiting for a ping up to half a second too early; the app now allows for that. A router that ignores
  ping takes about 3 seconds of the check now, instead of 1.7. (WL-170)

## [0.16.0] - 2026-12-31

### Added
- macOS and Linux are supported like Windows. The advice there is written for the system: how to change and flush DNS, where
  the hosts file is, which firewall to look at, how Steam's menu and the key to leave the game are called. On Windows every
  text is as it was. On a Mac the window has been tried on GitHub's test machines only so far; the README says what to do if
  it freezes on yours. (WL-169)
- On Linux, a failed certificate check also points at the `ca-certificates` package. (WL-169)
- On a Mac, an app started without a terminal language takes it from System Settings → General → Language & Region. (WL-169)

### Changed
- On macOS and Linux the app pings by itself, without the system's `ping` command and without admin rights. The timeouts are
  exact now, so a silent router costs less than two seconds instead of three or more. The command is still used where the
  system doesn't let ordinary users ping. (WL-169)
- The privacy policy says what the pings carry on macOS and Linux, and that on a Mac the list of languages can come from your
  preferences file. (WL-169)

## [0.15.0] - 2026-12-31

### Added
- Counter-Strike 2 and Deadlock, next to Dota 2. Pick your game at the top of the window, or with `--game cs2` or
  `--game deadlock` in the terminal: the relays, the Game Coordinator, the verdict, the advice and the report are then about
  that game. Dota 2 stays the default. (WL-168)
- When your Deadlock is older than Valve's servers accept, the verdict says so and how to update it, as it already did for
  Dota 2. Valve doesn't publish that for CS2. (WL-168)

### Changed
- "What does Dota show?" asks about the chosen game, with that game's own messages. (WL-168)
- The first line of the report names the game that was checked; for Dota 2 it is the same as before. (WL-168)
- For an outdated game the badge and the report's "Whose side" line say "your game" instead of "your Dota". (WL-168)
- The privacy policy names the three games: a request to Valve says which game you picked, and only Dota 2's and Deadlock's
  version files are read. (WL-168)
- For contributors: `dota_install.py` is `game_install.py` now, and `games.py` holds what differs between the games. (WL-168)
- For contributors: what git ignores and the agents' memory have a private copy on the owner's Google Drive, compared at the
  start of a session and saved at its end (`CLAUDE.md`, the skills `start-task` and `finish-task`).

### Security
- For contributors: the tool that deploys the website uses `ws` 8.23.4, which fixes four known ways to crash or exhaust it.
  The app doesn't use it. (WL-168)

## [0.14.0] - 2026-12-29

### Added
- When DNS gives a local address instead of the real one for most Steam login servers (an ad blocker, a changed hosts file
  or a provider's DNS does that), the verdict names DNS and says what to do. Before, it pointed at a firewall or the
  provider's route. (WL-167)

### Changed
- On a connection that stalls, a run usually ends in under half a minute. Each request to Valve and each DNS lookup now has
  a limit for all of it, and once Steam's DNS or Valve stops answering, the later requests wait less. (WL-167)
- The time shown for a login server is the connection alone, without the DNS lookup, and names are connected to over IPv4
  only, like the DNS check and the pings. (WL-167)
- For contributors: `TASKS.md` holds epics now, each a large, complete part of the project that one session finishes, in place
  of many small cards. The 40 open cards became eight epics, and nothing was dropped. (WL-167)

### Fixed
- When the connection broke in the middle of Valve's answer, the verdict could blame Valve for a bad answer. It is a network
  error now. (WL-167)
- After you turned a proxy off, checking again in the same window still went through it. (WL-167)

### Security
- A redirect from HTTPS to `http://` or `ftp://` is never followed, so nobody on the way can put their own answer in place of
  Valve's. (WL-167)
- A login server's name that DNS leads to this computer or its own network is never connected to. (WL-167)
- A mistyped proxy setting is never quoted in the report: it could hold the proxy's password. (WL-167)

## [0.13.9] - 2026-12-28

### Changed
- For contributors: what the Microsoft Store is told about why the app needs full trust now says that it reads Steam's
  local game records, as it has since 0.11.0. `.claude/rules/store.md` says how to change that text: Partner Center shows
  the field only after a package upload. The app didn't change. (WL-156)

## [0.13.8] - 2026-12-27

### Added
- For contributors: the repo now works the same way with Claude Code and with Gemini in Antigravity. `AGENTS.md` and
  `GEMINI.md` hold the rules of `CLAUDE.md` word for word; the detailed rules, skills, subagents and hooks exist once, in
  `.claude/`, and `.agents/` points there. The hooks that stop lost work, force pushes and leaked secrets check
  Gemini's calls too. The app and its package didn't change. (WL-163)
- For contributors: two rules more, 19 in all: the Microsoft Store is the Windows channel, and every language in the repo
  is written by its best practices (`.claude/rules/python.md` says what that means here). (WL-163)

### Changed
- For contributors: a change to the three rule files, `.claude/` or `.agents/` now starts CI, which checks their size and
  that both agents find everything. (WL-163)

### Fixed
- For contributors: Claude Code gives a session with a 200K context only the first 40,000 characters of a rules file, so the
  end of the packaging rules, the Microsoft Store part, was missing there. They are three files now, and a test keeps
  every rules file under that limit. (WL-163)

### Security
- For contributors: the guard hook reads a lone carriage return in a PowerShell command as the new line it is there. A force
  push or a delete after one passed it unseen. (WL-163)

## [0.13.7] - 2026-12-24

### Added
- For contributors: the tests run on macOS too, for every pull request and when CI is started by hand, once they passed on
  Windows and Linux. A push to `main` doesn't run them there, since macOS minutes are the most expensive. (WL-3)

## [0.13.6] - 2026-12-24

### Added
- For contributors: poster art (1440 × 2160) and box art (2160 × 2160) for the Microsoft Store page, made by
  `make_icons.py` from the app icon like every other size. (WL-131)

### Changed
- For contributors: a release that changes the app now sends the Store's logos too (the poster, the box art and the
  app tile icon), in all three languages, so no picture is uploaded in Partner Center by hand any more. Players see
  the new pictures on the Store page after the next such release; the app and its package didn't change. (WL-131)

## [0.13.5] - 2026-12-24

### Security
- For contributors: a manual run of `store.yml` on a version's tag sends the package to the Microsoft Store only when that
  version's GitHub release is published. On a tag without a release it now only builds the package and tests its
  installation, as on a branch, so trying one can't ship it to players. If GitHub doesn't answer whether the release
  exists, the run stops. The app and its package didn't change. (WL-161)

## [0.13.4] - 2026-12-23

### Added
- For contributors: a release can be sent to PyPI by hand when GitHub never starts its workflow, as happened to 0.13.2:
  `gh workflow run release.yml --ref vX.Y.Z` publishes when the ref is the version's own tag, from v0.13.4 on, and its
  GitHub release is published. On any other ref a manual run only builds, as before. The app didn't change. (WL-160)

### Changed
- PyPI goes from 0.13.1 to this version: the changes of 0.13.2, whose release GitHub never ran, and of 0.13.3 arrive
  there with it. All of them are for contributors only. (WL-160)

## [0.13.3] - 2026-12-23

### Changed
- For contributors: a release that changes the app now brings all the texts of its Microsoft Store page up to date: the
  description, the short description, the features, the search terms, the copyright line and the license terms go out
  with it from `packaging/store/` wherever they differ from the Store's, as "What's new" and the screenshots already
  did. None of them is pasted in Partner Center any more, and one changed there goes back to the file's text. The job's
  log names the texts it sends; a release that changes nothing for Store players sends none, and its notice names those
  that wait. The app and its package didn't change. (WL-151)

## [0.13.2] - 2026-12-23

### Changed
- For contributors: when Claude Code starts a session in the repo with a uv newer than the build backend's range, it
  asks to raise the range only if CI can follow: when CI's uv, the newest one the pinned `setup-uv` knows, is past the
  range too, or a newer `setup-uv` is out. Until then it says in a plain note that the range stays. The app and its
  package didn't change. (WL-152)

### Fixed
- For contributors: a download host that never answers can no longer hold that session check past its time limit, which
  would have lost the whole status: each download has 10 seconds in all, not for each address. (WL-152)

### Dependencies
- For contributors: the website's Wrangler 4.177.0 (from 4.176.2), which needs 35 packages fewer; `npm audit` finds no
  known vulnerabilities and every package's registry signature checks out. (update-deps)

## [0.13.1] - 2026-12-22

### Changed
- When only your router's ping answers unevenly (or only the first hop's, if it isn't a home router) and everything past
  it is fine, the verdict's chip no longer says "NETWORK IS FINE" beside a yellow row. It now says "ONLY THE ROUTER
  WARNS", the report's "Whose side" line says "Only the first hop, usually your router, answered unevenly; nothing past
  it showed a problem", and *Where the problem is* lights your home network, in the warning colour. The verdict's text and
  advice are as before. In English, Armenian and Russian. (WL-158)
- For contributors: `Side` has a new member, `ROUTER` (`"router"`), which is now the side of rule 11 (it was `Side.PC`);
  it has `side.router` and `side.router.chip`, an amber `SIDE_COLORS` entry and a `HIGHLIGHTS` entry for the home node.
  (WL-158)

## [0.13.0] - 2026-12-21

### Added
- The terminal program can now be told what your Dota shows, as the window's menu can: `wholagged --cli --screen
  searching`, `--screen logging-in` or `--screen lag` (`--screen=lag` too; the last one wins; case doesn't matter).
  When every check passes, the verdict's explanation and first steps then fit that screen, as in the window; a network
  problem, an outdated Dota, a GC version switch or a warning router keep their own verdicts. Without the option the
  output is what it was. A wrong or missing value prints `--screen: unknown value "…". Use one of: searching,
  logging-in, lag` in your language (the one `--lang` picked, if any) and exits with 2, for the window too: a wrong value
  is never ignored. The window itself has its menu and takes no `--screen`. In English, Armenian and Russian. (WL-157)
- For contributors: `run_cli()` takes the answer (`run_cli(screen)`, `None` as before); `option_value()` reads any
  `--name X` / `--name=X` option, which `lang_option()` and the new `screen_option()` use, and `screen_from_name()`
  turns the value into a `models.Screen`. (WL-157)

## [0.12.1] - 2026-12-21

### Changed
- When every check passes, or only your router's row warns, *Where the problem is* no longer lights "Your PC" (it lights
  nothing, and the chip still says the network is fine): a Dota stuck on the Game Coordinator is then most often Valve's
  side, which the verdict's text already said. (WL-149)

### Fixed
- When the Dota installed on your PC is too old for Valve's servers, the verdict's chip and the report's "Whose side"
  line said "network is fine" and "Valve's GC or your computer", which its own text never claims. They now point at your
  Dota ("YOUR DOTA IS OLD", "Your Dota: its version is too old for Valve's servers"), and the route lights your PC for
  it. In English, Armenian and Russian. (WL-149)
- For contributors: `Side` has a new member, `CLIENT` (`"client"`), which is now the side of the outdated-Dota verdict
  (it was `Side.PC`); `gui.HIGHLIGHTS` has no entry for `Side.PC` any more, so read it with `.get()`. (WL-149)

## [0.12.0] - 2026-12-21

### Added
- You can now tell wholagged what your Dota shows. Above *Start check* a small menu asks "What does Dota show?":
  "Searching…" / "Connecting…", "Connected…; logging in…", "Lag in a match", or "Not sure" (the default). When every
  check passes, the verdict's explanation and first steps fit that screen: Steam being online first for "Searching…"
  (Dota reaches the Game Coordinator through Steam), steamstat.us first for "Logging in…" (no firewall step: Dota is
  already connected), and for a lag running the check again while it happens, a nearer region, closing downloads and
  the Wi-Fi tip. If Valve's relays couldn't be measured, the lag text says so instead of calling ping, loss and jitter
  normal. Picking an answer after a run changes the verdict at once, without another run. The answer is never saved
  or sent, it stays in the open window, and it never overrules what the checks found: a network problem, an
  outdated Dota, a GC version switch or a warning router keep their own verdicts. In English, Armenian and Russian.
  (WL-148)

### Dependencies
- For contributors: nothing was behind. The uv build backend stays at `>=0.13.12,<0.14.0`: CI's `setup-uv` 10.4.2 is
  still its newest release and doesn't know uv 0.14.0 yet (checked again). (update-deps)

## [0.11.0] - 2026-12-21

### Added
- The Game Coordinator row and the verdict now tell when your Dota is older than the version Valve's Game Coordinator
  accepts. It refuses an old client, and Dota then hangs on "Logging in…" although your network is fine. The row turns
  yellow with both version numbers, and the verdict ("Your Dota is older than Valve's servers accept") starts with
  quitting Steam completely and opening it again, so that it updates Dota. Any network problem the checks find still
  decides first: the version comes from Steam's files, which anyone using the PC can edit, so it is a hint. In English,
  Armenian and Russian. (WL-155)

### Changed
- The app now reads Dota's version from Steam's files on your computer (Steam's folder, its library list, Dota's install
  record and version file), and the privacy policy says so in all three languages. Nothing from them is sent, saved or
  shown but the two version numbers, and only when Dota is out of date. On Windows a file on a network drive is never
  opened, and a read that hangs is given up after 1.5 seconds, so a dead network drive can't slow the checks. (WL-155)
- The verdict list in the README has a new rule 9 (an outdated Dota); the Game Coordinator's version switch and the
  last two rules moved down by one. (WL-155)

### Dependencies
- For contributors: the website's Wrangler 4.176.1 (from 4.176.0); `npm audit` finds no known vulnerabilities, every
  package's registry signature checks out and a deploy dry run passes. The uv build backend stays at
  `>=0.13.12,<0.14.0`: CI's `setup-uv` 10.4.2, still its newest release, doesn't know uv 0.14.0 yet. Nothing else was
  behind. (update-deps)

## [0.10.5] - 2026-12-20

### Added
- For contributors: the code can now read the installed Dota 2 client's version from Steam's files on the computer,
  in every Steam library, on Windows, Linux and macOS. The checks don't use it yet, so the app behaves as before; the
  next version uses it to tell an outdated Dota from a Game Coordinator problem. It only reads, never opens a folder on
  a network share, and sends nothing. (WL-154)

## [0.10.4] - 2026-12-20

### Security
- For contributors: when Claude Code starts a session in the repo, it now says how many private vulnerability reports
  are waiting on GitHub (not yet accepted, or accepted with the fix not yet published), so a reported flaw comes
  before the next card. Only the number is shown: anyone on GitHub can write a report, so its title and text never
  reach the session. (WL-141)
- For contributors: the session check no longer shows text that a stranger could write. The last CI run it reports
  is the repo's own: a fork's pull request runs its own workflow file and picks its branch's name, so such runs are
  skipped. Unknown deployment environments are counted, not named. (WL-141)
- For contributors: Claude Code's session, stop and lint hooks no longer run a `gh.exe`, `git.exe` or `uv.exe` that
  was left in the repo's folder, in place of the real one; the command guard already didn't. The app and its package
  didn't change. (WL-141)

## [0.10.3] - 2026-12-20

### Dependencies
- For contributors: ruff 0.17.8 (from 0.17.7), with no new findings. The website's Wrangler 4.176.0 (from 4.175.0);
  `npm audit` finds no known vulnerabilities and every package's registry signature checks out. The site was
  redeployed with it; its pages didn't change. The uv build backend stays at `>=0.13.12,<0.14.0`: CI's `setup-uv`
  10.4.2 doesn't know uv 0.14.0 yet. The app and its package didn't change. (update-deps)

## [0.10.2] - 2026-12-20

### Changed
- Releases now reach the Microsoft Store by themselves: the release workflow sends the package, "What's new" in
  English, Armenian and Russian, and the screenshots with their captions to the Store, then submits them for
  certification. It signs in with GitHub's OIDC token, so the release workflow holds no Store password or key. Store players get
  a new version as soon as Microsoft certifies it; this one brings them 0.10.1's Game Coordinator fix. (WL-134)

## [0.10.1] - 2026-12-20

### Added
- When Valve is switching the Dota 2 Game Coordinator to another version, the GC row turns yellow and the verdict says
  so: while the GC restarts, Dota can hang on "Logging in…" and matches can drop to "Reconnect", and it usually passes
  on its own. (WL-145)

### Fixed
- With every check green, the verdict no longer suggests that a Dota stuck on the Game Coordinator is your computer's
  fault. The GC can answer Valve's Web API and still not let players in when it's overloaded or restarting, and
  nobody can see that from outside. So the verdict now says that such a hang is most often Valve's, and its first
  step is to look at steamstat.us. The GC row's details and the report say what the check can and can't see. (WL-145)

## [0.10.0] - 2026-12-17

### Added
- *Where the problem is*: the path from your PC through your home network and provider to Valve, with the seven checks on
  it. After a check, the part where the problem sits is lit up. (WL-142)
- Four numbers at a glance: ping to your router, ping to Valve, packet loss and jitter. (WL-142)

### Changed
- The window has a new look: dark glass cards, a progress ring with a segment for each check, and the verdict always in
  sight beside the checks with its buttons. Before the first check it shows which answers are possible. (WL-142)
- The window is wider (1200 × 860) and fits itself to a small screen. Make it narrow and everything moves into one
  column, the verdict right after the main button. (WL-142)
- On Windows the title bar is dark too, where Windows can do it. (WL-142)
- The focus is visible when you use the keyboard, and returns to the main button after a check. (WL-142)
- New Microsoft Store screenshots of the new window. (WL-142)

## [0.9.34] - 2026-12-17

### Security
- For contributors: Claude Code now also asks before its Read and Grep tools open a private key or a credential file
  (anything in an `.ssh` folder but its public files, `.env`, `.git-credentials`, gh's, Wrangler's and Claude Code's own
  logins), as it already did for commands. Grep asks too when its file filter picks such a file or when one lies in
  the folder it searches; a search of `*.json` or `*.yml` elsewhere needs no prompt. The app and its package didn't
  change. (WL-140)
- For contributors: on Windows the guard no longer runs a `git.exe` that lies in the session's current folder instead
  of the installed git. (WL-140)

## [0.9.33] - 2026-12-17

### Security
- A vulnerability can now be reported privately, through
  [GitHub's form](https://github.com/cholakhyanerik/wholagged/security/advisories/new) instead of a public issue. The
  new [SECURITY.md](SECURITY.md) says what to include, what is in scope (the app, its releases, the website) and what
  happens next; the READMEs link to both. (WL-93)
- For contributors: Claude Code checks at the start of every session that private reporting is still on, and asks before
  it publishes or changes a reported vulnerability. The app and its package didn't change. (WL-93)

## [0.9.32] - 2026-12-17

### Dependencies
- The website's Wrangler 4.175.0 (from 4.174.0); `npm audit` finds no known vulnerabilities and every package's
  registry signature checks out. The site itself didn't change. (update-deps)

## [0.9.31] - 2026-12-16

### Fixed
- For contributors: a guard test that spelled a path the Git Bash way (`/c/…`, the C: drive on Windows only) now runs
  on Windows alone, so the tests pass on Linux again. The app and its package didn't change. (WL-139)

## [0.9.30] - 2026-12-16

### Security
- For contributors: Claude Code now asks before a command names a private key or a credential file, since reading
  one puts the secret into the session: anything in an `.ssh` folder but its public files (`*.pub`, `known_hosts`,
  `config`), `.git-credentials`, gh's `hosts.yml`, Wrangler's and Claude Code's own logins, `.netrc`, `.env` and other
  secret-looking names. It also catches such a file sent with `curl -d@…` or `gh release upload …#label`, read
  through a redirection (`<.env`), a wildcard that matches one where the command runs, a plain name after
  `cd ~/.ssh`, Windows' other spellings of a name (`SSH~1`, a trailing dot, `::$DATA`), and Python or Node code that
  names one. Listing the `.ssh` folder, a test of a file, a search's pattern, a commit message and public keys need no
  prompt. `.git-credentials`, `_netrc` and `.credentials.json` also can't be committed now. (WL-139)
- For contributors: the command guard no longer misses a forbidden command written after a redirection
  (`<x git push --force`, `git<x push …`), inside `bash -lc '…'`, `cmd /r …`, `powershell "…"` or a shortened
  `-Command`, after `timeout 60`, or in `find … -exec`. It asks before an encoded PowerShell command and a git alias
  that runs a shell command. It never opens a network path a command names (`//host/share`), which on Windows would
  have sent the user's sign-in hash to that computer before the command was even judged, and it scans a file written
  through a `\\?\C:\…` path like any other. Crafted commands can no longer keep it busy past its time limit. The app
  and its package didn't change. (WL-139)

## [0.9.29] - 2026-12-16

### Dependencies
- The website's Wrangler 4.174.0 (from 4.173.1); `npm audit` finds no known vulnerabilities and every package's
  registry signature checks out. The site itself didn't change. The uv build backend stays at `>=0.13.12`: CI's
  `setup-uv` 10.4.2 doesn't know uv 0.13.13 or newer yet. (update-deps)

## [0.9.28] - 2026-12-16

### Changed
- On PyPI, the link to the GitHub repository is now called "Source" instead of "Homepage", for both `wholagged` and
  `dota-netcheck`. It leads to the same place; the app didn't change. (owner's request)

## [0.9.27] - 2026-12-15

### Security
- For contributors: Claude Code now also asks before a session uses gh's own token outside gh (`gh auth token`,
  also inside a quoted command), prints it (`gh auth status --show-token`, `git credential fill`) or widens its
  scopes, adds a key for the whole GitHub account (SSH, signing or GPG), sets a gh alias or installs a gh
  extension, and before any secret is set or deleted outside the Store's environment. (WL-138)
- For contributors: the command guard now also checks a command inside a double-quoted `$(…)` or backticks, or in
  an unquoted heredoc, which the shell runs too, so `echo "$(git push --force)"` is blocked like `git push --force`.
  A force push or a deleted branch or tag is blocked through `gh api` as well. Very long commands with heredocs are
  checked in well under a second instead of running past the guard's time limit. The app and its package didn't
  change. (WL-138)

## [0.9.26] - 2026-12-15

### Security
- For contributors: Claude Code now asks before a session changes the repository's security settings on GitHub:
  the Actions permissions and allow-list, environments, rulesets, immutable releases, Dependabot alerts, private
  vulnerability reporting, secrets, secret scanning and push protection (bypasses too), run approvals,
  collaborators and invitations, deploy keys with write access, and a transfer. It asks for `gh api` writes (by any
  path to the repository, or when it can't see the path), GraphQL mutations, `gh repo edit` and
  `gh repo deploy-key add`; reading them needs no prompt. (WL-137)
- For contributors: the command guard now reads a command split over several lines (`\` or a PowerShell backtick)
  as one command, and gh options written before the command, so neither hides a forbidden one. It asks rather than
  lets through a command nested too deep to read, and a very long line can no longer slow it past its time limit.
  The app and its package didn't change. (WL-137)

## [0.9.25] - 2026-12-15

### Security
- For contributors: a Claude Code session of the repository's admin now also checks the GitHub Actions settings at
  start: Actions limited to the exact reviewed action commits (the same list the tests keep, and never a wildcard),
  SHA pinning required, every fork pull request waiting for approval, immutable releases, a read-only default
  workflow token that can't approve pull requests, and secret scanning, push protection and Dependabot alerts on.
  Each setting that changed is named, so a click in the settings page can't loosen them unnoticed. The app and its
  package didn't change. (WL-136)

## [0.9.24] - 2026-12-14

### Security
- For contributors: a Claude Code session of the repository's admin now starts by checking the GitHub settings
  that keep the release credentials on release tags (no Store secret outside its environment, both release
  environments limited to `v*` tags, no other environment, the release-tag ruleset intact) and names anything that
  changed. Claude Code also asks before a Store secret is set anywhere but its environment. (WL-135)
- For contributors: Claude Code's command guard now also catches a forbidden command inside `if` / `while` / `{ }`,
  a function, a PowerShell script block or assignment, or after a comment with an apostrophe, and every spelling of
  a `gh api` call that changes the repository's visibility. The app and its package didn't change. (WL-135)

## [0.9.23] - 2026-12-14

### Security
- For contributors: GitHub Actions in this repository now run only the exact, reviewed commits of the four actions
  the workflows use, which GitHub enforces instead of the tests alone, so neither a tag nor a lookalike commit from
  a fork can slip in. Every pull request from a fork waits for the owner's approval before its workflows run, not
  only a contributor's first. Releases are now immutable: once published, a release's tag and files can't be
  changed. A test keeps the workflows and the allow-list in step. The app and its package didn't change. (WL-5)

## [0.9.22] - 2026-12-14

### Security
- For contributors: the Microsoft Store identity the Store package is built with is now kept in a GitHub
  environment that only release tags may use, instead of in repository secrets that any workflow on any branch
  could read. The Store workflow builds and tests the app in one job and packs the Store's package in a second job,
  the only one that can reach the identity, and only on the release tag. Branch runs keep their install test. Only
  the repository's admin may now create, move or delete a release tag (`v*`), which both release environments
  trust. The app and its package didn't change. (WL-118)

## [0.9.21] - 2026-12-14

### Development
- For contributors: the Store package's license list can no longer miss code inside a new Qt file. Qt's part of
  `NOTICES.txt` now names its 19 files one by one instead of claiming every Qt module and plugin, so a Qt file the
  build never had (a new PyInstaller hook can bring one without a Qt upgrade, such as the SQLite driver plugin,
  which has SQLite built in) stops the Store packing until its third-party code is reviewed and named. The app
  and its package didn't change. (WL-129)

## [0.9.20] - 2026-12-13

### Added
- **wholagged is on the Microsoft Store:** <https://apps.microsoft.com/detail/9PLC0R4HZM6S>. Microsoft approved
  version 0.9.17 the day it was submitted. On Windows it is now the easiest way to get the app: free, no Python
  or uv needed, kept up to date by the Store, with the `wholagged-cli` command for the terminal. (WL-132)
  - The READMEs in all three languages put the Store first in *Getting started*, with a badge and a
    `winget install --id=9PLC0R4HZM6S -e -s msstore` line for the terminal; PyPI stays the way for macOS and Linux.
  - The privacy policy pages link the Store too. The policy itself didn't change.
  - For contributors: the website test now holds each outside link to its exact place. A longer name
    (`wholagged-fork`, another Store id) or a `..` path that a browser would resolve to another project
    fails, and so do winget lines without the Store source or with a mistyped id in the READMEs.

## [0.9.19] - 2026-12-13

### Changed
- wholagged is submitted to the Microsoft Store: version 0.9.17 is in certification, free in every market, with
  its listing in English, Armenian and Russian, an age rating of 3+ (PEGI 3, ESRB Everyone) and the privacy policy
  linked. It goes live as soon as Microsoft approves it, usually within a few hours to three working days.
  Nothing in the app changed. (WL-117)
  - For contributors: `.claude/rules/packaging.md` records how Partner Center's pages really look (field names,
    the 7-keyword and 500-character limits, where the certification notes live), for the next Store update.

## [0.9.18] - 2026-12-13

### Development
- For contributors: the Store screenshots can no longer show old text unnoticed.
  `packaging/store/make_screenshots.py` writes each screenshot's texts next to it, and a test makes them again on
  every run and asks for new screenshots when a verdict, a piece of advice, a check's summary or a window label
  changed. The script and a window test check that list against the real window, so a new or changed label in the
  window can't slip past either. (WL-130)

## [0.9.17] - 2026-12-13

### Added
- The Microsoft Store listing's app tile icon, 300 × 300: the app's own icon, which the Store shows on its pages in
  place of the package's small logo. (WL-121)
  - For contributors: `packaging/icon/make_icons.py` writes it to `packaging/store/AppTileIcon-300.png` with the
    other icon files. A test compares every pixel of it, and of the window's icons, with the shapes in
    `wholagged.svg`, so a changed colour, corner, stroke or point without a new run fails.

## [0.9.16] - 2026-12-12

### Added
- Screenshots for the Microsoft Store listing in English, Armenian and Russian: the real window after four runs,
  one per verdict side (the provider, your home network, Valve, everything fine), with a caption for each in the
  listing of its language. (WL-120)
  - For contributors: `packaging/store/make_screenshots.py` draws them on Windows from offline runs, so no packet
    is sent and every run gives the same images. Run it after a visible change to the window.

## [0.9.15] - 2026-12-12

### Dependencies
- ruff 0.17.7 (from 0.17.6), and the website's Wrangler 4.173.1 (from 4.172.1), which needs Node 22.19 or newer.
  `npm audit` and `uv audit` find no known vulnerabilities, and every package's registry signature checks out.
  The uv build backend stays at `>=0.13.12`: CI's `setup-uv` 10.4.2 doesn't know uv 0.13.13 or 0.13.14 yet.
  (update-deps)

### Development
- For contributors using Claude Code: a half-rebuilt `.venv` no longer blocks every tool call. The hooks clear
  VS Code's `VIRTUAL_ENV`, so uv skips a venv without an interpreter and runs them on the system Python. (update-deps)

### Security
- For contributors using Claude Code: the hooks choose their Python from the repo only. A `.venv`,
  `.python-version` or `uv.toml` left in a folder the session moved into can no longer pick the interpreter that
  runs the guard, and `PYTHON*` variables no longer reach it. (update-deps)
- The guard hook now also blocks a recursive delete of a folder that holds the repo or the home folder (`C:/dev`,
  `C:/Users`), however it is written. (update-deps)
  - Through a wildcard or a brace list (`C:/d*`, `~/[^x]*`, `/c/*/wholagged`, `{x,/c/dev}`, `/c/tmp/*/../../dev`);
    a wildcard in the repo's own folder (`build*`) is blocked too, so name the paths exactly.
  - In Git Bash's (`/c/dev`) or UNC spelling (`//?/C:/dev`, `//localhost/c$/dev`), through `$env:` / `${env:}`
    variables, or as one item of PowerShell's `Remove-Item a,b`.
  - After a `cd`, `pushd` or `Set-Location` earlier in the same command (`cd /c/dev && rm -rf wholagged`), or
    started in another folder by `env -C`, `sudo -D` or `uv run --directory`.
- The guard hook now also checks the command behind wrapper options that take a value (`sudo -u root rm …`,
  `nice -n 5 rm …`), behind `env -S "…"`, and behind uv's global options (`uv --quiet run rm …`), which it used to
  let through unchecked. (update-deps)

## [0.9.14] - 2026-12-09

### Added
- The Microsoft Store package's `NOTICES.txt` now also names the third-party code inside Qt's image plugins, with
  the license, the license text and the copyright lines of each. (WL-128)
  - libjpeg-turbo, in the JPEG and TIFF plugins (`qjpeg.dll`, `qtiff.dll`). Its entry says that the app is based in
    part on the work of the Independent JPEG Group, as its license asks.
  - libtiff, in the TIFF plugin (`qtiff.dll`), and libwebp, in the WebP plugin (`qwebp.dll`).
  - libtiff's parts that have a license of their own, which Qt's list leaves out: its LZW code, from the
    University of California, Berkeley (its entry acknowledges that, as the license asks), and its hash set
    (MIT License), plus the copyright lines of its PixarLog, LogLuv and fax code.
  - Their license texts are in the `licenses` folder, word for word from Qt's source: `Qt-libjpeg-turbo.txt`,
    `Qt-IJG.txt`, `Qt-libtiff.txt`, `Qt-libtiff-LZW.txt`, `Qt-libtiff-hash-set.txt` and `Qt-libwebp.txt`.

### Security
- The Windows app no longer ships Qt's TUIO touch plugin, which would listen for touch input on the network if
  started with `-plugin`, nor `Qt6Network.dll`, which only that plugin used. The app never needed either, and it is
  1.8 MB smaller. (WL-128)

## [0.9.13] - 2026-12-09

### Added
- The Microsoft Store package's `NOTICES.txt` now also names the third-party code built into Qt GUI
  (`Qt6Gui.dll`) and Qt's Windows platform plugins, with the license, the license text and the copyright lines
  of each, as Qt itself lists them. (WL-127)
  - Qt GUI: FreeType (with its BDF and PCF drivers and Qt's anti-aliasing rasterizer based on it), HarfBuzz,
    libpng, MD4C, the Emoji Segmenter, the D3D12 and Vulkan memory allocators, Microsoft's D3D12 mipmap shader,
    the OpenGL and OpenGL ES headers, the Vulkan API registry, the smooth scaling algorithm, the X Server region
    code, XSVG's arc code, the Adobe Glyph List, WebGradients and the sRGB colour profile.
  - `qwindows.dll` and `qdirect2d.dll`: the Wintab API, for graphics tablets.
  - FreeType's entry says that the app is based in part on the work of the FreeType Team, as the FreeType License
    asks.
  - Their license texts are in the `licenses` folder, word for word from Qt's source: `Qt-FreeType.txt`,
    `Qt-FreeType-BDF.txt`, `Qt-FreeType-PCF.txt`, `Qt-HarfBuzz.txt`, `Qt-libpng.txt`, `Qt-MD4C.txt`,
    `Qt-D3D12MA.txt`, `Qt-VMA.txt`, `Qt-MiniEngine.txt`, `Qt-OpenGL.txt`, `Qt-Vulkan.txt`,
    `Qt-QImageTransform.txt`, `Qt-XConsortium.txt`, `Qt-XSVG.txt`, `Qt-AGLFN.txt`, `Qt-WebGradients.txt`,
    `Qt-ICC.txt` and `Qt-Wintab.txt`.

## [0.9.12] - 2026-12-09

### Dependencies
- The website's Wrangler 4.172.1 (from 4.171.0); `npm audit` finds no known vulnerabilities and every package's
  registry signature checks out. The uv build backend stays at `>=0.13.12`: CI's `setup-uv` 10.4.2 doesn't
  know uv 0.13.13 yet. (update-deps)

## [0.9.11] - 2026-12-06

### Added
- The Microsoft Store package's `NOTICES.txt` now names the third-party code built into Qt Core
  (`Qt6Core.dll`), with the license, the license text and the copyright lines of each, as Qt itself lists them.
  (WL-126)
  - The code: zlib, PCRE2 and its JIT compiler, double-conversion, the easing curves, the hash functions (BLAKE2,
    MD4, MD5, SHA-1, SHA-3, SHA-384/512), SipHash, TinyCBOR, Apache Tika's MIME types, and Unicode's character
    and locale data.
  - Their license texts are in the `licenses` folder, word for word from Qt's source: `Qt-zlib.txt`,
    `Qt-PCRE2.txt`, `Qt-SLJIT.txt`, `Qt-double-conversion.txt`, `Qt-easing.txt`, `Qt-RFC6234.txt`,
    `Qt-SHA1.txt`, `Qt-brg_endian.txt`, `Qt-TinyCBOR.txt`, `CC0-1.0.txt` and `Unicode-3.0.txt`.
- For contributors: the package is not made in any of these cases (WL-126):
  - the build has a Qt release other than the one this list was taken from (a test fails too, until the list
    is taken again);
  - the list names code in a file the build no longer has;
  - a file in the build folder isn't named in plain ASCII;
  - `NOTICES.txt` would hold a control or invisible character.

### Changed
- `NOTICES.txt` is UTF-8 now, so names in copyright lines keep their letters. (WL-126)

## [0.9.10] - 2026-12-06

### Added
- The Microsoft Store package's `licenses` folder now carries the licenses of the code inside Python and of
  PyInstaller's start-up code, word for word from their sources. (WL-124)
  - `Python-incorporated.txt`: Python's own list of the code it includes and the license of each, such as
    libmpdec, mimalloc, Zstandard and the Unicode Character Database.
  - `expat.txt`: the license of expat, the XML parser inside Python.
  - `HACL.txt`: the license of HACL*, the code behind Python's hash functions, which Python's own list leaves out.
  - `Python-Windows.txt`: the extra terms of Python's Windows build: Microsoft's runtime, bzip2, libffi, Zstandard
    and OpenSSL.
  - `Apache-2.0.txt`: the Apache License 2.0, for OpenSSL and PyInstaller's run-time hooks.
  - `NOTICES.txt` names each part's license texts, and the copyright lines of OpenSSL, libffi, PyInstaller and
    Microsoft.
- For contributors: the package is not made with a Python whose minor version differs from the one the Python
  license texts were taken for, and a test fails until they are taken again. (WL-124)

### Fixed
- The Store listing's license terms now also name PyInstaller, whose start-up code is in the app, and say that the
  license texts come with the app. (WL-124)

## [0.9.9] - 2026-12-06

### Added
- The Microsoft Store package's `licenses` folder now has `NOTICES.txt`: every part the Windows app is built from,
  with its version, its license, where its source is, and which of the app's files it supplied. (WL-125)
  - The parts: wholagged, Python, OpenSSL, libffi, Qt, Qt for Python (PySide6), Shiboken, PyInstaller and the
    Microsoft Visual C++ Runtime.
  - It starts with the notice the GNU LGPL asks for: the app uses Qt, Qt for Python and Shiboken under that
    license. It also explains how to run the app with your own build of them: replace their library files in a
    copy of the app's folder, or rebuild the app from its source for their Python modules.
- For contributors: the package is not made in any of these cases (WL-125):
  - one of the app's files belongs to none of the parts that `NOTICES.txt` names;
  - a part's version can't be read, or isn't plain numbers;
  - the PySide6 and Shiboken where the app is packed aren't the versions it was built with.

### Fixed
- For contributors: an invisible character in the packaging script's license check is now written as a named
  character. It behaved the same, but nobody could see it. (WL-125)

## [0.9.8] - 2026-12-06

### Added
- The Microsoft Store package now carries the license texts of what it contains, in a `licenses` folder
  where the app is installed. (WL-123)
  - `wholagged.txt`: wholagged's own license (PolyForm Noncommercial 1.0.0).
  - `Python.txt`: the license of the Python inside the app, taken from the very Python it was built with.
  - `LGPL-3.0.txt` and `GPL-3.0.txt`: the GNU licenses that Qt and Qt for Python (PySide6) come under, word
    for word as gnu.org publishes them.
- For contributors: the package is not made when a GNU text was changed, when the build's Python isn't the one
  packing it, or when that Python's license file is missing or doesn't look like one. (WL-123)

## [0.9.7] - 2026-12-06

### Added
- The Microsoft Store listing in English, Armenian and Russian: the description, a short description, the
  product features, search terms, and the copyright and license lines, ready for Partner Center. (WL-119)
  - It says only what the app does and what the privacy policy and the license already say: no ads, no
    analytics, nothing sent about you, free for noncommercial use. It names its limits too: the Game Coordinator
    is checked indirectly, and Wi-Fi is told apart from the provider only when the router answers ping.
  - The license terms add the license's "as is" clause and name what the Windows app bundles under its own
    license: Python, Qt and Qt for Python, and libraries such as OpenSSL.
- For contributors: a test keeps the listing within the Store's limits and rules: plain text without links,
  no other product's name or a price in the search terms, the same lines in every language, and a line for
  each check. (WL-119)

## [0.9.6] - 2026-12-06

### Added
- The Microsoft Store package is now installed and started on a clean Windows before it ships. (WL-115)
  - Every Store build also installs a test copy on a fresh, throwaway Windows machine and runs it as a player
    would: `wholagged-cli` in a terminal and the window, each with no Python or uv on PATH, the window from the
    Start menu, and the message box for a mistyped `--lang`.
  - The check takes about 20 seconds per release. A build that fails it leaves no Store package to submit.
- For contributors: running the Store workflow by hand on a branch tries a packaging change, install test
  included, without the Store identity. (WL-115)

### Changed
- For contributors: the Store's own package is made only from the release tag of the current version; a
  manual run on any other branch skips it. (WL-115)

## [0.9.5] - 2026-12-06

### Added
- For contributors: every published release now also builds the Microsoft Store package. (WL-83)
  - A new workflow builds the Windows app on a clean Windows runner, packs it into an MSIX with the Store
    identity from the repository's secrets, and keeps the package for 3 days as a download of the run.
    Partner Center signs and publishes it; the workflow publishes nothing itself.
  - It can also be run by hand on a release's tag, for example to make the package again after those 3 days;
    it never packs code that isn't a release.
- Tests for the GitHub Actions workflows: every action is pinned to a commit, no value is pasted into a script,
  and the Store identity reaches the build only through masked secrets. (WL-83)

### Security
- The Store package is checked before packing: it can't ship Qt's software OpenGL, Qt's translations or TLS
  plugins, or an app-local copy of Windows' C runtime, even if a new PyInstaller or Qt brings them back, and it
  stops when the app's folder grows past 80 MB, so nothing unreviewed reaches players. (WL-83)

## [0.9.4] - 2026-12-05

### Added
- The name **wholagged** is reserved on the Microsoft Store. (WL-116)
  - For contributors: the package identity Partner Center assigned is kept as repository secrets, ready for
    the release workflow that builds the Store package (WL-83); it is still never written into the repository.

## [0.9.3] - 2026-12-04

### Added
- For contributors: the Windows build can now be packed into an MSIX for the Microsoft Store. (WL-82)
  - `packaging/windows/make_msix.py` packs the build folder with the Windows SDK. The package is set up so the
    Start menu entry opens the window and `wholagged-cli` runs in any terminal through an app execution alias;
    installing it on a clean Windows is tested next (WL-115).
  - It refuses to pack anything that isn't part of the build, so nothing else can slip into the public
    package.
  - The package asks only for internet access (and the full-trust permission every desktop program needs),
    shows the app's own icon on a transparent tile, and describes itself in English, Armenian and Russian.
  - The Store identity from Partner Center is given when packing and never stored in the repository.

## [0.9.2] - 2026-12-04

### Added
- A privacy policy page, in English, Armenian and Russian: wholagged collects no personal data, and the page
  lists exactly what the app contacts during a check and what stays on your computer. It is ready for the
  Microsoft Store listing. (WL-84)
  - English: https://wholagged.cholakhyanerik.workers.dev/privacy/
  - Հայերեն: https://wholagged.cholakhyanerik.workers.dev/hy/privacy/
  - Русский: https://wholagged.cholakhyanerik.workers.dev/ru/privacy/
- The README links to the privacy policy, in each of its three languages. (WL-84)
- For contributors: the website lives in `web/` (static files on Cloudflare, deployed with a pinned
  Wrangler). (WL-84)
  - Tests check its security headers, that its pages run no script and load nothing from elsewhere, that the
    privacy policy names every host the app contacts, and that every command shown on it is on the same
    reviewed list as the READMEs'.
  - The cleanup script leaves `node_modules` alone; the session check reports a newer Wrangler; Claude Code's
    guard also stops Wrangler, npm and Cloudflare tokens.

### Changed
- For contributors: the README command check reads a program written with `.exe` anywhere in inline code,
  not only at its start, and the session check runs its probes at the same time. (WL-84)

## [0.9.1] - 2026-12-04

### Added
- The README is now in Russian too (`README.ru.md`), and the top of every README links to all three
  languages: English · Հայերեն · Русский. (WL-35)

### Fixed
- The English README's language links work on PyPI too: they point at GitHub instead of a file PyPI doesn't
  have. (WL-35)

## [0.9.0] - 2026-12-03

### Added
- Switch the language right in the window: the ՀԱՅ / РУС / ENG buttons at the top. (WL-32)
  - It works at any moment, even while the checks run: they go on, and every text changes at once, the
    finished rows, the verdict and the advice too.
  - *Copy report* copies the report in the language you see, also for a check made in another one.
  - `--lang` still picks the language at start.

### Fixed
- Clicking *Copy report* twice in a row no longer brings the button's label back too early; "Copied ✓" now
  stays its full time after the last click. (WL-32)

## [0.8.0] - 2026-12-03

### Added
- wholagged has an icon of its own: a white "w" drawn like a ping graph, on the app's red accent colour.
  (WL-76)
  - The window's title bar, the taskbar and Alt+Tab show it, also when you start the app with `uvx`
    (before, Windows showed Python's icon and grouped the window with other Python programs).
  - Both programs of the Windows build carry it, and Explorer's file details and Task Manager show their
    name and version instead of PyInstaller's.
  - For contributors: `packaging/icon/wholagged.svg` is the one source; `packaging/icon/make_icons.py`
    renders the window's PNGs, the `.ico` and the logos for the coming Microsoft Store package from it.

### Fixed
- For contributors: the Windows build no longer fails when started from Git Bash. It leaves out Qt's
  network module, which the app never uses and which made the build look for OpenSSL in other programs'
  folders; the build is 0.7 MB smaller. (WL-76)

## [0.7.1] - 2026-12-03

### Added
- For contributors: a Windows build that starts without uv or Python, as one folder (about 72 MB) with two
  programs: `wholagged.exe` opens the window, `wholagged-cli.exe` runs the checks in the terminal. It is
  the base of the coming Microsoft Store package. PyInstaller sits in a separate `build` dependency group,
  so a plain `uv sync` doesn't install it. The build ships only files from Python and the project's
  environment, never DLLs picked up from other folders on the computer. (WL-81)

### Fixed
- A program without a console (the windowed `wholagged.exe`, or `pythonw`) no longer exits silently on a
  wrong `--lang`: it shows the message in a message box. The windowed `wholagged.exe` started with `--cli`
  says to use `wholagged-cli.exe` instead of running the checks into nothing. (WL-81)

### Changed
- For contributors: CI and the dependency check cover the Windows build too (`packaging/`, PyInstaller).
  (WL-81)

## [0.7.0] - 2026-12-03

### Added
- The verdict now uses the **Home network (router)** check to tell whose side a problem is on. (WL-52)
  - Lag or packet loss to Valve, and the router shows it too → **your home network** (Wi-Fi, a cable or the
    router; or the provider's first hop if your computer is plugged straight into the provider's cable).
  - Lag or packet loss to Valve, but the router answers quickly with no loss → **your provider**. The advice
    starts with closing downloads at home and a cable test, which look the same. Packet loss is blamed on
    the provider only from 21% on: less can slip past the router's 10 pings.
  - The first hop isn't a home router (a public or CGNAT address) and shows the trouble → **your provider**.
  - No internet: no router found → **check your connection** (cable, Wi-Fi, or a PPPoE / modem / VPN
    connection); the router answers → **the internet stops on the provider's side**; a silent or lossy
    router → the same verdict as before.
  - Only the router row is yellow → still "the network is fine", but the verdict says so (for a home router,
    its advice starts with the Wi-Fi tip). It no longer reads "the network is fine" under a yellow row
    without a word.
  - A router that doesn't answer ping still changes nothing.

### Dependencies
- PySide6 6.12.1, the uv build backend 0.13.12, and `astral-sh/setup-uv` 10.4.2 in CI. (WL-52)

## [0.6.0] - 2026-11-30

### Added
- A new first check, **Home network (router)**: 10 pings to your router, with packet loss, average ping and
  jitter. It shows whether the trouble already starts on your own Wi-Fi or cable, before the provider.
  - It runs first, so it still answers "is my router there?" when the internet is down.
  - A router that ignores ping, or no router found, only skips the check: nobody is blamed.
  - One lost reply out of 10 is not counted as packet loss yet; it takes two.
  - When the first hop isn't a home router (a public address: the provider's or a VPN's), the row says
    "the first hop" instead of "the router".
  - Your router's address is shown only when it is a private one (like `192.168.1.1`). A public address
    would point to you, so it never appears in the window, the report or the terminal.
  - It doesn't change the verdict yet; the rules that use it come next. (WL-51)

### Changed
- Finding the router: a PC that dials the internet itself (PPPoE, L2TP, a mobile broadband modem) or uses
  Windows' built-in VPN now has no router. It used to get another adapter's gateway or the provider's peer, which
  is often the provider's network. WireGuard-type VPN adapters are skipped, so the router under the VPN is
  found. (WL-51)

## [0.5.0] - 2026-11-30

The first release on PyPI since 0.3.13, so it also brings everything listed under 0.3.14 to 0.4.0: most of
all, the English and Russian translations, and the language picked from your computer's settings.

### Added
- `--lang hy`, `--lang ru` or `--lang en` picks the language by hand, for the window and for `--cli`
  (`uvx wholagged --lang hy`). It wins over your computer's settings. A wrong or missing value names the
  allowed ones and stops, in your computer's language. (WL-31)

## [0.4.0] - 2026-11-29

### Added
- The app now speaks your language: Armenian, Russian or English, picked from your computer's settings.
  - It starts in Armenian if Armenian is your Windows display language, your regional format, or one of
    the languages in Settings → Language (where the Armenian keyboard puts it).
  - Otherwise your system's display language decides: Russian for Russian, Belarusian, Kazakh and Kyrgyz,
    English for everything else.
  - The window, the verdict, the advice, the copied report and the `--cli` output all follow it.
  - Picking the language by hand comes next. (WL-30)

## [0.3.19] - 2026-11-29

### Changed
- For contributors: the Microsoft Store version will be built with PyInstaller as one folder inside an MSIX
  package, never as a single self-unpacking exe. On this app it starts as fast as Nuitka (about 0.25 s to
  the window) and builds in half the time without a C compiler. Inside the Store package it is also the
  form least likely to trip antivirus false alarms. The measurements are in DECISIONS.md. (WL-80)

## [0.3.18] - 2026-11-29

### Added
- Groundwork for telling a Wi-Fi or router problem apart from a provider problem: wholagged can now find
  your router's address (the default gateway) on Windows, Linux and macOS. It only reads your computer's
  routing table and sends nothing. Behind a VPN, or with both a cable and Wi-Fi connected, it picks the
  connection Windows really uses. The "home network" check that uses it comes next. (WL-50)

### Security
- On Windows, the system network library (`iphlpapi.dll`) is now loaded only from the Windows system
  folder, never from the app's own folder, where a planted copy could stand in for it. (WL-50)

## [0.3.17] - 2026-11-29

### Added
- A full Russian translation of everything the app shows: the window, the checks, the verdicts, the advice,
  the copied report and the `--cli` output. It talks to you informally («ты») and uses the words Russian-speaking
  gamers use (пинг, потери пакетов, джиттер, роутер, провайдер). Counts read right for any number, and the
  "pick the nearest region" advice names the check, «Игровая сеть Valve», like the other languages. The app still
  starts in Armenian; picking the language comes with the next language tasks. (WL-28)
- For contributors: the tests now require the Russian catalogue to have exactly the Armenian keys, like the
  English one. (WL-29)

## [0.3.16] - 2026-11-29

### Fixed
- The "pick the nearest region" advice in Armenian told you to look for the relay list "above". In the
  window the list sits below the verdict. The advice now names the check, «Valve-ի խաղային ցանց», so
  it is right in the window, the copied report and the `--cli` output. A test keeps every language
  pointing at the check by its title. (WL-27)

## [0.3.15] - 2026-11-29

### Added
- A full English translation of everything the app shows: the window, the checks, the verdicts, the advice,
  the copied report and the `--cli` output. The app still starts in Armenian; picking the language
  comes with the next language tasks. English is also what any language shows for a text it hasn't
  translated yet. (WL-27)
- For contributors: the tests now check that the English catalogue has exactly the Armenian keys, and
  that Russian and English never put a count right before the noun it counts: with no plural forms in the
  app, that would read "1 servers". In Russian, a count may not follow a verb that agrees with it either.
  (WL-27)

## [0.3.14] - 2026-11-28

### Security
- The older releases 0.3.8, 0.3.11 and 0.3.12 are withdrawn (yanked) on PyPI. They allowed any Qt, and uv
  could still fall back to them on a platform the tested Qt has no build for. `uvx wholagged` now always
  gets 0.3.13 or newer; an install pinned to an old version with `==` keeps working. (WL-106)

## [0.3.13] - 2026-11-28

### Security
- `uvx wholagged` and `uv tool install wholagged` now stay on the Qt (PySide6) minor version the tests
  ran on. They still get its bug and security fixes, but a new Qt version only arrives with a wholagged
  release that was tested with it. Before, they got any new Qt the day it came out. (WL-104)

### Dependencies
- PySide6 is limited to `>=6.12.0,<6.13`; for contributors, `update-deps` raises the limit together with
  the lock, and a test keeps them in step (and `shiboken6` at PySide6's version). (WL-104)

### Fixed
- For contributors: when To Do is empty, the session check now names the top Backlog cards instead of
  calling the board empty. (WL-104)

## [0.3.12] - 2026-11-28

### Security
- `dota-netcheck`, the old name, now belongs to this project on PyPI too: version 0.3.11 uploaded it as a
  package that only installs wholagged. `uvx dota-netcheck` runs the same app, and the READMEs now show it
  without `--from wholagged`. (WL-105)
- For contributors: the check of the READMEs' commands no longer accepts an allowed command run from a
  path or a network share (`\\host\share\uvx.exe …`), or a second command hidden after a `#`, which
  cmd.exe and zsh don't read as a comment. (WL-105)

## [0.3.11] - 2026-11-28

### Security
- `dota-netcheck`, the old name, will be this project's on PyPI too: a package of that name that only
  installs wholagged and the old command. Once it is uploaded, `uvx dota-netcheck` can't run anyone
  else's code. It isn't on PyPI yet: until it is (WL-105), keep using `uvx --from wholagged dota-netcheck`,
  as the README says. (WL-102)
- For contributors: the release workflow builds and uploads that package with every release, after
  wholagged and at the same version, and checks that it ships exactly those four files. (WL-102)

## [0.3.10] - 2026-11-27

### Added
- The README now shows the quickest way in: `uvx wholagged` runs the app straight from PyPI, and
  `uv tool install wholagged` installs it as a command (`uv tool upgrade wholagged` updates it). You only
  need to clone the repo to work on the code. uv fetches Python 3.15 by itself if your PC has an older
  one. The README also shows:
  - how to install uv on Windows;
  - that uvx keeps the version it downloaded first, and `uvx wholagged@latest` checks for a newer one;
  - what to do if the command isn't found after installing.

  It also has a PyPI badge. The Armenian README has the same changes. (WL-103)

### Security
- The README shows the old name only as `uvx --from wholagged dota-netcheck`. Without `--from wholagged`,
  uvx would look up `dota-netcheck` on PyPI, a name this project doesn't own yet, so it could run anyone's
  package. (WL-103)
- For contributors: the commands in the READMEs are now on a reviewed list in `tests/test_docs.py`.
  Every line of a command block, and every inline command that installs or downloads something (uvx,
  uv tool, pip, winget, a clone, …), must be on it word for word, or the tests fail. CI and the Stop hook
  now also run the tests when only a README changes. (WL-103)

## [0.3.9] - 2026-11-27

### Added
- wholagged is on PyPI: https://pypi.org/project/wholagged/. Version 0.3.8 was the first upload, made
  by the release workflow without a stored token, so the name now belongs to this project. (WL-101)

## [0.3.8] - 2026-11-27

### Security
- For contributors: a release workflow can publish wholagged to PyPI with Trusted Publishing, so no
  upload token exists anywhere. It runs only when a GitHub release is published, and only release tags
  (`v*`) may use its `pypi` environment. It also checks that the tag matches the package version and
  builds offline. The package isn't on PyPI yet, and no install instructions mention it. (WL-15)

### Changed
- The package metadata links to the repository, the issue tracker and this changelog. (WL-15)

## [0.3.7] - 2026-11-27

### Changed
- The window's buttons, row states, verdict chips, subtitle and "Details" toggles now come from the
  translation catalogue, like the checks, the verdict and the report before them. Every text the app
  shows is now ready to be translated. Everything reads exactly as before. (WL-26)
- For contributors: the tests now fail on any Armenian letter left in the app's code (outside the
  catalogues), and they find new modules by themselves. (WL-26)

## [0.3.6] - 2026-11-27

### Changed
- The labels of the copied report ("Time", "System", the verdict heading, whose side it is, "What to do")
  and of the `--cli` output now come from the translation catalogue. The report keeps its exact layout,
  and everything reads exactly as before. (WL-25)
- For contributors: `report.SIDE_LABELS` is replaced by `report.side_label(side)`, which returns the
  label in the current language. (WL-25)

## [0.3.5] - 2026-11-27

### Changed
- The verdict's headline, explanation and advice now come from the translation catalogue. A verdict
  remembers which texts it is made of, so it can later be shown again in another language without
  running the checks again. Everything reads exactly as before. (WL-24)

## [0.3.4] - 2026-11-27

### Changed
- The results of the Steam login server, Dota 2 Game Coordinator and Valve game network checks now come
  from the translation catalogue, and so do "skipped because there is no internet" and the "internal
  error" note. Like the first three checks, a finished result can later be shown again in another
  language. Everything reads exactly as before. (WL-23)

### Fixed
- A malformed relay list from Valve no longer crashes the game network check into "internal error".
  Relay addresses that can't be Valve's no longer mislead the verdict either. An address that doesn't
  answer used to blame your provider; your own PC or home router answered like a perfect relay. Such
  entries are skipped, so the check says it couldn't tell. (WL-23)
- A Steam login server list with unusable addresses (a malformed name, `localhost`, an odd port) no longer
  crashes the check or makes the verdict blame your provider; Steam's web servers are checked instead.
  (WL-23)
- When the game network check is skipped for any reason other than a blocked ping, the advice no longer
  says that your network blocks ICMP. (WL-23)
- Names and versions from Valve, and error messages from the system or a proxy, are shown as one short
  line of plain text, so a malformed answer can't add fake lines to the report you send your provider or
  send control codes to your terminal. (WL-23)
- A very long or deeply nested answer from Valve no longer slows the run or crashes a check. (WL-23)

## [0.3.3] - 2026-11-25

### Changed
- The results of the internet, DNS and Steam Web API checks, and the short error words such as
  "timeout", now come from the translation catalogue. Each result also remembers which text it is, so
  a finished check can later be shown again in another language without running it again. Everything
  reads exactly as before. (WL-22)

## [0.3.2] - 2026-11-25

### Changed
- The names and short descriptions of the six checks now come from the translation catalogue, so they
  can be shown in Russian and English once those translations exist. They read exactly as before.
  (WL-21)

## [0.3.1] - 2026-11-23

### Changed
- The READMEs are easier to scan: long paragraphs are now short lists, and version history moved out of
  them into this changelog. The app itself doesn't change. (WL-96)
- For contributors: `CLAUDE.md` is down to the project rules, the architecture and pointers (170 lines,
  was 235). The details now live in `.claude/rules/`, one file per topic, each loaded only when the files
  it covers are read. A new rule 17 keeps it that way, and a test fails if `CLAUDE.md` grows past 400
  lines or a rules file isn't scoped to existing files. (WL-96)

## [0.3.0] - 2026-11-22

### Added
- Translation support, the base for the Armenian, Russian and English interface: the app now has one
  catalogue of texts per language and is ready to switch between them. Nothing you see changes yet: the
  window stays in Armenian until its texts move into the catalogues and get their Russian and English
  versions. (WL-20)

## [0.2.4] - 2026-11-22

### Changed
- The READMEs (English and Armenian) now show the `wholagged` command, and the finished "one name
  everywhere" roadmap item is gone. (WL-14)

## [0.2.3] - 2026-11-22

### Changed
- Requests to Steam now identify the app as `wholagged/<version>` (they said `dota-netcheck/<version>`),
  and the Windows ping packet carries `wholagged` in its 32-byte payload. Nothing else about the
  checks changes. (WL-13)

## [0.2.2] - 2026-11-22

### Added
- A `wholagged` command: `uv run wholagged` opens the window, `uv run wholagged --cli` runs in the
  terminal. (WL-12)

### Changed
- The project is now named `wholagged` (it was `dota-netcheck`). If, in a clone made before v0.2.2,
  `uv run dota-netcheck` says "Failed to spawn" after an update, run
  `uv sync --reinstall-package wholagged` once; a plain `uv sync` right after `git pull` avoids it. (WL-12)

### Deprecated
- The `dota-netcheck` command. It still works exactly as before and starts the same app; use `wholagged`
  instead. (WL-12)

### Security
- Builds also leave out `.dev.vars`, `.pypirc`, `.npmrc`, `.netrc` and SSH key files, matching
  `.gitignore` and the guard hook. (WL-12)

## [0.2.1] - 2026-11-22

### Changed
- The Python package is renamed from `dota_netcheck` to `wholagged` (`src/wholagged/`). The
  `dota-netcheck` command works exactly as before. `python -m dota_netcheck` is now
  `python -m wholagged`, and code that imported `dota_netcheck` must import `wholagged`. (WL-11)

### Fixed
- Armenian README: four article and case-ending slips ("կոճակն", "clipboard-ում", "uv-ն", "Tool-ն"). (WL-11)

### Security
- Builds leave out secret and junk files even if one is dropped into `src/` (`.env*`, `.pem`, `.key`,
  `.pfx`, `.p12`, temp and backup files): uv_build doesn't read `.gitignore`. (WL-11)

## [0.2.0] - 2026-11-22

### Changed
- The app is now called **wholagged** everywhere you see it: the window title, the header, the terminal
  output and the copied report (it was "Dota 2 Network Check"). The subtitle says the app checks your
  Dota 2 connection. (WL-10)
- The report and the terminal output now start with the app version and the game (`wholagged 0.2.0 · Dota 2`), so a pasted
  report shows which version produced it. (WL-10)

## [0.1.3] - 2026-11-22

### Added
- CI now also runs the tests on Windows, the main platform, next to Linux. If one platform fails, the
  other job stops at once. (WL-2)

### Changed
- CI lints only on Linux (the result doesn't depend on the OS) and no longer keeps a uv cache: on Linux a fresh
  install took 2 s, saving the cache took 4 s, and every version bump made the cache unusable anyway.
  (WL-2)

## [0.1.2] - 2026-11-22

### Added
- Continuous integration: every push to `main` and every pull request that changes code, tests, the
  dependencies or the Python version is linted (ruff) and tested (pytest) on Linux. Docs-only changes and
  tag pushes don't start it. A CI badge is in the README. (WL-1)

### Security
- The workflow has read-only repository access, pins its actions to full commit SHAs, doesn't keep the
  checkout token and installs a checksum-verified uv. (WL-1)

### Development
- The `ci-workflow` skill's trigger list now also covers `.claude/hooks/**` (the guard hook has tests) and
  `.python-version`. The skill now requires a checksum-verified uv tied to the `setup-uv` pin, and leaves
  the uv cache on its default (`auto`), with no cache in release or signing jobs. (WL-1)

## [0.1.1] - 2026-11-22

### Fixed
- macOS: the relay ping check no longer always fails. The system `ping` now gets its timeout in
  milliseconds on macOS (it was given 1, which macOS reads as 1 ms) and in seconds on Linux.
- macOS and Linux: `ping` runs in a neutral locale, so reading its output no longer depends on the
  system language.
- An HTTPS certificate failure towards Steam is no longer blamed on your provider. It now gets its own
  verdict ("your side") with advice: check the system clock, turn off the antivirus HTTPS scanning, log
  in on the Wi-Fi page, install CA certificates on macOS.
- A TLS handshake that is cut off, for example by a provider's filter, is not mistaken for a certificate
  problem. Only a rejected certificate gives the new verdict, and the report shows the reason.
- A connection that drops while Valve's answer is being read now counts as a failed request instead of
  ending the check as an internal error.
- The HTTP User-Agent now carries the real app version instead of a fixed `0.1`.

### Changed
- Jitter is computed with `itertools.pairwise` (same result, no list copy).

### Security
- Dependabot vulnerability alerts are enabled for the repository (secret scanning and push protection
  were already on).
- ruff now also runs the flake8-bandit security rules.
- Text that comes from Valve's API is always shown as plain text in the window, never as rich text.
- Answers from Valve larger than 4 MB are refused, and the login-server list is type-checked before use.
- Ping accepts only a strict IPv4 address, so a malformed relay address from the API is ignored.

### Dependencies
- `uv lock --upgrade`: all packages were already at their latest versions (PySide6 6.12.0,
  pytest 9.2.0); `uv audit` reports no known vulnerabilities.
- Build backend range raised to `uv_build>=0.13.9,<0.14.0` to match uv 0.13.
- New dev dependency: `ruff` 0.17.6.

### Development
- `CLAUDE.md` with the project rules, `TASKS.md` with the v1.0 board, `DECISIONS.md`, and this changelog.
- Claude Code tooling in `.claude/`: subagents (code-reviewer, security-auditor, translator,
  test-engineer), skills (start-task, finish-task, update-deps, cleanup, add-check, ci-workflow) and hooks
  (session status, security and uv guard, lint on edit, tests before stopping).
- Tests for all fixes above and for the guard hook (24 → 118 tests). pytest no longer creates a
  `.pytest_cache` folder.

## [0.1.0] - 2026-11-22

### Added
- First version: six network checks (internet, DNS, Steam Web API, Steam login servers, Dota 2 Game
  Coordinator, Valve relays with ping, packet loss and jitter), a verdict on whose side the problem is
  with practical advice, a copyable report, a PySide6 window and a `--cli` mode. Armenian interface.
- License: PolyForm Noncommercial 1.0.0.

[Unreleased]: https://github.com/cholakhyanerik/wholagged/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/cholakhyanerik/wholagged/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.18.3...v1.0.0
[0.18.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.18.2...v0.18.3
[0.18.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.18.1...v0.18.2
[0.18.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.18.0...v0.18.1
[0.18.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.9...v0.14.0
[0.13.9]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.8...v0.13.9
[0.13.8]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.7...v0.13.8
[0.13.7]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.6...v0.13.7
[0.13.6]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.5...v0.13.6
[0.13.5]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.4...v0.13.5
[0.13.4]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.3...v0.13.4
[0.13.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.2...v0.13.3
[0.13.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.12.1...v0.13.0
[0.12.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.10.5...v0.11.0
[0.10.5]: https://github.com/cholakhyanerik/wholagged/compare/v0.10.4...v0.10.5
[0.10.4]: https://github.com/cholakhyanerik/wholagged/compare/v0.10.3...v0.10.4
[0.10.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.10.2...v0.10.3
[0.10.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.34...v0.10.0
[0.9.34]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.33...v0.9.34
[0.9.33]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.32...v0.9.33
[0.9.32]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.31...v0.9.32
[0.9.31]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.30...v0.9.31
[0.9.30]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.29...v0.9.30
[0.9.29]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.28...v0.9.29
[0.9.28]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.27...v0.9.28
[0.9.27]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.26...v0.9.27
[0.9.26]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.25...v0.9.26
[0.9.25]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.24...v0.9.25
[0.9.24]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.23...v0.9.24
[0.9.23]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.22...v0.9.23
[0.9.22]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.21...v0.9.22
[0.9.21]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.20...v0.9.21
[0.9.20]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.19...v0.9.20
[0.9.19]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.18...v0.9.19
[0.9.18]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.17...v0.9.18
[0.9.17]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.16...v0.9.17
[0.9.16]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.15...v0.9.16
[0.9.15]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.14...v0.9.15
[0.9.14]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.13...v0.9.14
[0.9.13]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.12...v0.9.13
[0.9.12]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.11...v0.9.12
[0.9.11]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.10...v0.9.11
[0.9.10]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.9...v0.9.10
[0.9.9]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.8...v0.9.9
[0.9.8]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.7...v0.9.8
[0.9.7]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.6...v0.9.7
[0.9.6]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.5...v0.9.6
[0.9.5]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.4...v0.9.5
[0.9.4]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.3...v0.9.4
[0.9.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.2...v0.9.3
[0.9.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.7.1...v0.8.0
[0.7.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.19...v0.4.0
[0.3.19]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.18...v0.3.19
[0.3.18]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.17...v0.3.18
[0.3.17]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.16...v0.3.17
[0.3.16]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.15...v0.3.16
[0.3.15]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.14...v0.3.15
[0.3.14]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.13...v0.3.14
[0.3.13]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.12...v0.3.13
[0.3.12]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.11...v0.3.12
[0.3.11]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.10...v0.3.11
[0.3.10]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.9...v0.3.10
[0.3.9]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.8...v0.3.9
[0.3.8]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.7...v0.3.8
[0.3.7]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.6...v0.3.7
[0.3.6]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.5...v0.3.6
[0.3.5]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.4...v0.3.5
[0.3.4]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.3...v0.3.4
[0.3.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.2.4...v0.3.0
[0.2.4]: https://github.com/cholakhyanerik/wholagged/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/cholakhyanerik/wholagged/compare/v0.1.3...v0.2.0
[0.1.3]: https://github.com/cholakhyanerik/wholagged/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/cholakhyanerik/wholagged/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/cholakhyanerik/wholagged/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/cholakhyanerik/wholagged/releases/tag/v0.1.0

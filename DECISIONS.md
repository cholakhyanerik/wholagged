# Decisions

Decisions taken without asking ([CLAUDE.md](CLAUDE.md) rule 12), newest first.
Each entry: the decision, then why. Revisit an entry by adding a new one; don't rewrite history.

## 2027-01-02

- **The icon's plate is the main button's own gradient, straight down (WL-174).** The epic named the two colours; the direction
  comes from the button, so the icon and the button beside it in the window look alike. A test compares the two.
- **The hero art shows the icon on the window's background with its glows (WL-174).** Plain `BG`, as on the poster and box art, looked
  empty at 16:9. The glows come from the window's own code (`gui.draw_glows()`), and the test computes them from the design's numbers. 3840 × 2160, the larger of
  the two sizes Partner Center takes.
- **The website's accent became the window's `#f0603c` (WL-174).** The old red beside the new icon looked like a mistake.
- **Qt no longer asks a Mac for its generic icon (WL-174).** No Mac is at hand, so GitHub's were asked: the real `run_gui()`, with the
  keyboard focus, Enter, a whole check and *About*. Three were fine; the Intel one with macOS 26 froze for good, as in WL-169. Its
  stack named the cause: a question of Qt's whose answer we don't need. Calling that one machine broken would have been easier, but
  a player's Mac can be in the same state. Disconnecting the signal is the only way to stop it: Qt has no switch for it. With that
  all four work, the Dock shows our icon, and the README's known issue is gone.
- **The Mac's text stays as large as it is (WL-174).** The window's tests first failed there with cut-off buttons, and a smaller font was
  ready. But Qt's offscreen platform draws for 96 points to the inch where a Mac's screen has 72, so the tests saw text a third
  too large. At the true size all of them pass with the old code, so the fix went into the test.
- **CI's Mac stays `macos-26-intel` (WL-174).** The window's 205 tests pass there too, in 25 s, and a machine with something broken in it
  finds more than a healthy one.
- **The agreement is a file of its own with a version number, and the pull request's box names it (WL-174).** What someone agreed to must
  stay clear when the text changes. It is a license, not a transfer: the contributor keeps the copyright, which is all that a
  commercial license needs and asks less of a person who fixes a typo. No bot checks the box: that would be one more app with
  access to the repo, for a handful of pull requests that are read anyway.
- **The agreement was written for this project, not by a lawyer (WL-174).** It follows the structure of the well-known ones (Apache's and
  Harmony's). Nothing depends on it yet: no stranger's code is in the repo. A lawyer's reading before the first larger contribution would
  be worth its price.
- **CONTRIBUTING.md and CLA.md are in English only (WL-174),** like SECURITY.md: who writes code here reads English, and an agreement in
  three languages would need a rule for which one counts. Issues and pull requests may be in any of the three.
- **A stranger's pull request never runs on the owner's computer (WL-174, from the security audit).** CONTRIBUTING.md invites them, and the
  hooks run from the working tree: a checked-out branch would run its own guard as the owner. So it is read as a diff, its tests run
  on GitHub, and the guard asks before a checkout, a fetch of its branch or a merge. A question, not a block: the owner may want it.
- **1.0.0 is published before its last checks (WL-174).** The epic wants the released app checked, in the Store's version also, and only a
  release gets there. The epic stays in progress until then; whatever turns up goes into 1.0.1.
- **The released app passed them (WL-174).** From PyPI: the terminal on Windows, Linux and two Macs, in three languages and games, and
  the window on Linux and the Macs. From the Store, updated from 0.18.0: Russian and CS2, picked before the update, were still chosen; a
  check ran to its verdict; *About* opened the folder with the 45 license files; `wholagged-cli` started as Win+R does waited for
  Enter. One thing stays open: right after the update, the first press on the license button opened nothing within four seconds.
  Six more presses did at once, so the cause isn't known and nothing was changed.
- **1.0.1 is for the README alone (WL-174).** PyPI shows the README of the newest upload, and 1.0.0's names one Linux package of seven.
- **The board is empty after 1.0 (WL-174).** What is next, the paid monitoring by the README's roadmap, is a milestone of its own: the
  session that takes it writes its goal with fresh eyes.

## 2027-01-01

- **"The project comes up on a clean computer" is rule 20, not a section beside the rules like the private copy.** The owner calls it a
  general rule, and the sessions in two other projects gave it the same number today, so the numbers stay alike everywhere.
- **Git and uv are all that "Clean computer" asks for; the rest is marked with the one part that needs it.** Tried with nothing else on
  PATH and an empty user profile: uv brought Python 3.15 itself, and the app, the lint, the types and all 7,059 tests ran. A system
  Python (rule 1) is the owner's setup, not a need of the project.
- **uv "0.13 or newer", compared by its minor version.** 0.13.0 passed all the tests too. The full number in `uv_build`'s range moves with
  almost every uv, and each move would have changed three READMEs without telling anybody anything.
- **The `restore` line stands in the public README.** The owner asked for it there. It names a folder on their own Drive and nothing
  secret, and is marked as the author's own; everybody else skips it.
- **Every winget line in the READMEs names its source, `-s winget`.** Without it winget opens the Store's source as well, which asks
  a new Windows to accept its terms and takes the next pasted lines for the answer. The uv line in "Getting started" has it too, so
  there is one spelling to review.
- **The website's and the Store package's steps stay in their rules files, and the README links there.** Who sets up a computer for the
  app needs neither.
- **The session check names the Drive's copy of the private details.** It told a new computer to write the list anew from the notes,
  which is the guessing this rule is against.

- **A PowerShell write whose file the guard can't work out asks; it is neither blocked nor let through (WL-173).** `$_.FullName` in a loop
  over `*.py` is the likeliest way to break every catalogue at once, and the same words write a scratch file. The guard follows
  what scratch scripts really use (a variable with a plain path, `$env:TEMP`, `Join-Path`, `cd`), so the question is rare: none in
  10,087 past commands.
- **A log file in the repo's folder is blocked too (WL-173),** also one git ignores. Asking git each time costs time, and the scratch
  folder is the place for it. Binary files pass: there is no text in them to break.
- **The npm rule covers more than the epic named (WL-173).** `npm exec` and `npm create` are `npx` by another name, and `rebuild`,
  `link`, `dedupe`, `uninstall`, `prune` and `audit fix` can run install scripts as `install` does. A bare `wrangler` is a copy from
  anywhere on the computer. pnpm, yarn, bunx and corepack are blocked whole: nothing here uses them. `npm run` passes: it runs the
  repo's own scripts, which are read like other code.
- **A relative write is asked about when it is in the repo from only one of the folders it may start in (WL-173, from the audit).** After
  `(cd /c/tmp && ls); powershell …` the last `cd` has ended with its subshell. A delete is blocked in that case; here a question is
  enough, since git still has the file.
- **Two older gaps closed with it (rule 6).** A chain of 700 `cd`s kept the guard busy for 50 s, past the hook's limit, and the command
  then ran. Following them now has 3 s, after which the guard asks. And `powershell -c "'x' | Out-Null; git push -f"` ran unread:
  both kinds of quotes were taken off its ends.
- **`npx` is blocked even with `--no-install` (WL-173).** The seven past uses all had it, and it still takes a global or cached copy (WL-84).
- **The live check in Antigravity took two runs, not one (WL-173).** The first ended at a plain `git status`, which a headless run can't
  ask about. The second held only edits. Together 6 % of the week's quota, with 74 % left.

## 2026-12-31

- **The tests run in at most eight processes, split by single tests (WL-172).** On 16 cores eight took about 20 s and twelve 25 s, against
  66 s in one. GitHub's runners have four cores and use them all.
- **The Linux job on GitHub is no faster, and stays so (WL-172).** The epic wanted every job faster. On equal cores the tests take
  half as long (38 s → 18 s, 23 s with the window's), but GitHub's Linux runner is two real cores, its speed varies by half from run
  to run, and the job now does more. What was wasted is gone: `apt-get install` took 25 s for one library of 30 kB, which now
  comes from Launchpad by its hash. Splitting the job would cost more minutes than it saves.
- **ty checks what ships and what guards the repo, not the tests (WL-172).** Of its 301 findings 250 were in the tests, nearly all of
  them fakes of the wrong type on purpose or values a test knows are there. Those lines run on every push anyway. The app, the packaging scripts and the
  hooks have no exception but one wrong stub of PySide6's.
- **No `ruff format` (WL-172).** It would rewrite 45 of 95 files, 4,600 lines in for 1,700 out: tables of settings and test cases
  that are laid out by hand become one word per line, and `git blame` ends at that commit. What it would guard is checked by the lint:
  stray whitespace (`W`) now too.
- **On Linux a wide font is drawn smaller, in one place (WL-172).** The other way was to widen the card, shorten the padding and give the
  question a fourth line, each for one font and one language. DejaVu's letters are bigger at the same size, so it reads the same.
- **The window's tests stay off macOS (WL-172).** GitHub's Mac freezes in any Qt window that gets the focus; WL-174 looks at a real one.
- **Dependabot's pull request is a notice, not something to merge (WL-172).** Its new commits aren't on the repo's allow-list, so its
  checks fail, and allowing them first would mean trusting a pull request before it was read. A session checks the pins and
  commits them itself with the list; Dependabot then closes its own.
- **The Store gets no new version for 0.18.1 (WL-172).** Nothing changes for a player on Windows, so "What's new" stays as it is, and
  the release job then sends nothing.
- **Only a click in the window is remembered (WL-171).** `--lang` and `--game` count for one start: a shortcut with `--game cs2` must
  not change what the next plain start opens with. What the player said the game shows isn't kept: it is about one moment.
- **The terminal program doesn't read the remembered choice (WL-171).** The settings are Qt's, and `--cli` has to work without
  PySide6. It follows the computer's language and `--lang`, as before.
- **Enter presses the button that Tab led to, else the main one (WL-171).** The epic said "Enter starts or restarts the check". Taken
  word for word, Enter on *Copy report* would have thrown away the results it was about to copy.
- **The seconds stand after the current check's hint, from 1 on (WL-171).** The ring has no room for them, and on the main button
  its width would change every second.
- **A run without a verdict says that this is the app's bug (WL-171)** and points at GitHub in *About*. The report holds the results
  only: what went wrong inside goes to the terminal, if there is one, not into a text meant for a provider.
- **The saved report is UTF-8 with a byte order mark (WL-171).** Without it, older Windows programs that a provider's support may use
  show Armenian and Russian as garbage. The system's own "Save as" window asks for the place each time.
- **The policy says that the "Save as" window remembers the last folder (WL-171, from the security audit).** Qt writes it into settings
  all Qt programs share, and Windows keeps a list of its own. Putting Qt's old values back after each use would touch other
  programs' settings and still not cover Windows' list.
- **The About window lists the parts from the code, not from `NOTICES.txt` (WL-171).** Only the Store's package has that file. A test compares
  the names with `make_msix.COMPONENTS`; Microsoft's C++ runtime isn't open source and is named in `NOTICES.txt` only.
- **`wholagged-cli.exe` waits only when it is alone in a console that has a window (WL-171).** `GetConsoleProcessList` tells it: a
  terminal's shell is in the list too. A script that opens a console window just for it, with nothing redirected (`Start-Process -Wait`), waits as well;
  that can't be told from a double click. No time limit instead: a verdict takes a while to read.
- **`--help` puts each text under its option, not beside it (WL-171).** The window program shows it in a message box, where the letters
  differ in width and columns wouldn't line up.
- **The app's palette is dark now (WL-171),** for what Qt draws itself: on a Linux without a system file window, *Save report* opens
  Qt's own, which would have shown light text on white.
- **What the system doesn't say stays "can't tell" (WL-170).** Each new fact (Wi-Fi, a cable, a dial-up link, a VPN, no route) is
  used only when it is sure. Else the old texts, which name every cause, stay word for word, and so do the old flags.
- **The link changes the words and the steps, never whose side it is (WL-170).** Knowing that you're on Wi-Fi doesn't prove the
  Wi-Fi guilty; the router's pings still decide. A VPN that is on shares the blame with the provider under it: from
  outside a dead VPN and a dead line look the same, so the side stays "your provider's route, a VPN or a firewall".
- **Ethernet without a device counts as a VPN only with a real way out under it (WL-170).** The epic asked for "not hardware and
  not Hyper-V". Bridges and teams of network cards aren't hardware either, and taking one for a VPN would have cost those
  players their router row. A VPN has to reach its server, so a second route must exist; without it nothing changes.
- **The router under a VPN that took the default route away is found by the route to the VPN's server (WL-170),** which such a VPN
  has to leave in place. It is looked at only when the traffic goes into a VPN.
- **Windows' built-in VPNs count as a dial-up connection (WL-170).** They share PPP's interface type. Asking the Remote Access
  service would tell them apart, but it hands over the connection's name and more, for a rare case; the text names both.
- **A dial-up link that is up but has no internet is still "your side" (WL-170),** as before: a stuck link and a provider that is
  down can't be told apart from here, and reconnecting is the first step for both.
- **On a Mac, the router under a VPN isn't looked for (WL-170).** The row is skipped and says that a VPN takes the traffic. It
  was measured as "your router" when the VPN had a next hop of its own, which was wrong.
- **On Linux the kernel's `uevent` file tells the interface (WL-170),** not only the `wireless` folder the epic named: newer kernels
  can be built without that folder.
- **The report says that a VPN is on (WL-170, from the security audit).** A provider reads it, and some players may not want
  that. But a slow VPN is the first thing its support has to rule out, the row's details hold the same line, and the privacy policy
  names it.
- **Windows gets more time for a ping than we want to wait (WL-170, found in the review).** `IcmpSendEcho` looks at the clock
  twice a second and gives up at the tick *before* its timeout. With the router's 500 ms, a live server 155 ms away lost 14 of
  48 pings, and one 301 ms away 23; with 1,000 ms none. So it is asked for up to half a second more, and a reply slower than our
  own limit still counts as lost. The price is a second and a half more for a router that ignores ping. The relays' 1,000 ms stays: it means half a second at least, and more would only slow down
  a run on a network that blocks ping.
- **A narrow route to 1.1.1.1 says nothing about the way out (WL-170, found in the review).** A work VPN that hands out 1.1.1.1 as
  its DNS sends only that address through itself. Only a route of `/8` or wider counts, as VPNs that take everything use.
- **`default_gateway()` became `default_route()` (WL-170).** It was internal, and its one caller needs all the facts from one
  reading of the table. The old tests kept their assertions.
- **The live ping tests use 127.255.255.255 for a timeout and 240.0.0.1 for "unreachable" (WL-170).** Both were tried on Windows 11:
  no packet leaves the computer, so the suite stays offline.
- **A ping's answer is told by its payload, not by its identifier or sender (WL-169).** Linux writes its own identifier over ours,
  and macOS hands every ICMP socket the replies to all programs' pings. Eight random bytes in the payload are enough for both.
- **The kernel's arrival time is used, not Python's (WL-169).** Taking turns with the system's `ping`, our first version showed
  more jitter, on a Mac and on a Linux with busy cores: it counted how long the thread took to wake up. A game running next to
  the check does the same, and the verdict would have blamed the network.
- **The `ping` command stays as the fallback, only for a socket the system refuses (WL-169).** Distributions differ in whether
  ordinary users may ping (`net.ipv4.ping_group_range`). An error after the socket exists is a lost ping: the command would go
  the same way and only take longer.
- **The advice differs by system only where a menu, a command or a program does (WL-169):** eight keys have a macOS text, five of
  them a Linux one too. Windows keeps the plain keys, so nothing changes there, and other Unix systems get Linux's.
- **On macOS and Linux the firewall advice names Steam and the game, not a process (WL-169).** Deadlock and, on a Mac, CS2 run
  there only through a Windows layer, so the process name depends on how the player started the game. macOS's own firewall
  filters incoming connections only, so the advice is about firewall apps.
- **`AppleLanguages` is read from the preferences file with `plistlib` (WL-169),** not through the `defaults` command or
  CoreFoundation: no process at start and typed data. A language named by `LANG` wins, as the epic says, so Armenian further
  down a Mac's list doesn't override a terminal set to English.
- **The privacy policy names both new things (WL-169, from the security audit):** the random bytes in the pings on macOS and
  Linux, and the preferences file a Mac's language list is in. It said "only fixed filler data" and "none of your own files".
- **macOS and Linux are called supported now, with one open point named in the README (WL-169).** The checks, the terminal and our
  ping next to the system's own ran for real on a GitHub Mac and in a Linux container, and the window made a whole check on
  X11 (Xvfb) and on a Mac's screen. But on that Mac any Qt window that gets the keyboard focus freezes, a bare `QLabel` too:
  Qt asks macOS for the generic app icon then, and that machine's icon service doesn't answer. Ours was fine without the focus. It
  isn't our code, but nobody has opened the window on a player's own Mac, so the README says so and points at `--cli`.
- **No new "What's new" for the Store (WL-169):** nothing changes for a Windows player, so the Store keeps 0.15.0.
- **All three games get the Game Coordinator check (WL-168).** The epic expected CS2 and Deadlock to have no public address for
  it. Asked live, Valve answers `GetServerVersion` for both, at the moment of asking, and gives 404 for a game without a GC.
  CS2's versions are zeros and it has no `GetClientVersion`, so an outdated CS2 can't be told and its files are never read.
- **The rules don't know the game (WL-168).** The network is the same for all three, so the same trouble gets the same verdict;
  only addresses and texts depend on the game. The check's key stays `dota_gc` for all of them (rule 4).
- **The game's name is a parameter, and a text of its own is written only where the games really differ (WL-168):** their
  messages, their region setting, their line on steamstat.us. A full set of texts per game would have been about 200 more
  strings to keep in step.
- **The games' words and file names were taken from SteamDB's GameTracking repositories (WL-168),** not from articles: these
  hold the games' own text files. Two articles were already wrong about today's CS2 and Deadlock.
- **"Connecting to the Counter-Strike network…" is one answer in the menu, not two (WL-168).** CS2 shows it both while it
  connects and while it logs in, so `--screen logging-in` with `--game cs2` is refused with the names that fit.
- **Picking another game clears the finished run (WL-168)** instead of starting a new one by itself: the old verdict was about
  the other game, and a check starts only when the player asks.
- **`Side.CLIENT` says "your game" (WL-168),** not a name: the report's first line and the headline have it already.
- **The outage page for CS2 is isdown.app's `counter-strike-global-offensive`; Deadlock has no button (WL-168).** The site
  refuses programs, so its pages were looked up in a search engine: that one is listed, and none for Deadlock is.
- **The chosen game isn't remembered yet (WL-168).** Storing a setting is new for the app and changes the privacy policy, so it
  went into WL-171, next to the language.
- **"Names and trademarks of Valve Corporation" (WL-168)** in the READMEs and the Store: it holds for each of the three games
  without a claim about the legal state of each name.
- **Four Store screenshots stay, one with CS2 and one with Deadlock (WL-168),** instead of a set per game: the selector shows all
  three names in each of them.

- **`ws` is pinned over Wrangler's own choice (WL-168).** `npm audit` names four flaws in the 8.23.1 its newest release pins. Only
  its local preview server uses `ws`, and this project never starts that, but the audit has to stay clean to be worth reading. An exact
  `overrides` entry of the patch release is the smallest fix; npm's own suggestion was to go back to Wrangler 3.

## 2026-12-29

- **The owner changed rule 5: a task is an epic (WL-167).** One large, complete part of the project with its goal, what to do and
  when it is done, finished in one session, in place of many small cards. The 40 open cards became eight epics (WL-167 to
  WL-174); each names the cards it replaces, since older entries here still use their ids. Bugs are still never filed.
- **WL-166 is done:** the Store's public catalogue offers 0.13.8, so app releases reach the Store again.
- **The network epic went first, before the games (WL-167).** It closes the open findings of a security audit (rule 9), and the
  games will send more requests through the same code.
- **A login server's name that leads to a local address counts as a failed probe, not as an unusable entry (WL-167).** WL-100
  wanted it skipped like a malformed one. But Valve's list comes over a verified connection and DNS doesn't, so the cause is
  an ad blocker or a hosts file, and skipping it would have shown "Steam web servers are reachable" in green to a player whose
  Steam can't log in. When it is most names, the verdict is DNS (of the three web
  servers probed without a list: all, as a hosts file may block some of Steam's sites on purpose).
- **Stand-in addresses count as real ones (WL-167).** Clash and sing-box answer DNS with 198.18.0.0/15, some company VPNs with
  100.64.0.0/10 and Proxifier with 127.8.x.x, and carry the connection themselves. "Public addresses only" would have blamed
  the DNS of every player who uses one. Of the loopback addresses only 127.0.0.0/16 is this computer, and a private address is
  local only in the home router's /24: AntiZapret VPNs answer with 10.224.0.0/15 (from the review, not tried here).
- **One silent address of Valve's no longer uses up a request (WL-167).** `api.steampowered.com` has two. With a total deadline
  and urllib's own timeout, the first one would have taken all 8 s (found in the review), so each gets 3 s.
- **The probes of named servers use IPv4 only (WL-167).** The DNS check, the pings and the internet check already do; IPv6 is an
  idea of its own under Later. Requests to Valve's Web API still use whatever the system prefers.
- **After a timeout only those steps get 3 s that can't change the blame (WL-167).** Full waits would add up to 27 s and more on a
  stalling network. After a Steam name's lookup timed out that is every step, since the verdict is DNS then; after the Steam
  API did, only the relay list, since an earlier rule has the verdict then. The first versions hurried more, and the reviews
  showed wrong verdicts: with only google.com blocked, a slow Web API became "blocked by your provider", and a silent GC hid
  a lossy line behind "your network is fine". The price is about 25 s in place of 20 when all of Valve's API is silent.
  Half a minute is the usual end of a stalling run, not a bound: steps that all end just within their limits add up to about
  a minute, and cutting them would cost true answers on slow lines.
- **At most 24 lookups and requests at once, abandoned ones included (WL-167),** instead of closing each abandoned one's
  socket, which needs private parts of `http.client`. Only someone on the way who keeps them busy can reach that number.
- **A request that can't start (a mistyped proxy, a malformed redirect) skips the check (WL-167).** It says nothing about the
  network. The error's own text is dropped, because it quotes the proxy setting, password included.
- **A lookup gets 6 s, not less (WL-167):** Linux asks its second DNS server only after 5 s, and that answer still counts.

## 2026-12-28

- **The runFullTrust justification now names the files the app reads (WL-156).** "It reads no user files" was only loosely
  true since WL-155, and "the only PC files" is what the code does on Windows: only `dota_install.py` opens files that aren't the
  app's own. `iphlpapi.dll` was dropped to stay under 500 characters. The new text, 492 characters:
  "wholagged is a Win32 desktop app (Python and Qt, built with PyInstaller) packaged as MSIX, so it runs as
  Windows.FullTrustApplication, which needs runFullTrust. It diagnoses the network with Win32 APIs an app container
  lacks: ICMP echo (IcmpSendEcho) to the router and Valve's game relays, and the IPv4 routing table (GetBestRoute2,
  GetIpForwardTable2) to find the router. No admin rights, drivers or services. The only PC files it reads are
  Steam's local game records; it sends no user data."
- **0.13.8's package went to the Store with it, although it changes nothing for players (WL-156).** Partner Center shows
  the field only in a draft that got a package of its own, and *Save* on the old one didn't help. 0.13.8 is 0.13.1's code
  with another version number, built and tested by its release's `store.yml` run.
- **Partner Center's internal web API wasn't used to change the text (WL-156).** The page's own answers show the field, but
  that API is undocumented, and a wrong write there could spoil the submission unseen.
- **Waiting for the certification is a card of its own, WL-166 (as WL-132 was after WL-117).** It can take three business
  days, and nothing in the repo depends on it.

## 2026-12-27

- **The owner asked for one memory, one set of rules and one set of skills for Claude Code and Gemini (WL-163).** The rules
  are the owner's list of 19, with its numbers; 18 (the Microsoft Store) and 19 (best practices) are new here.
- **`CLAUDE.md`, `AGENTS.md` and `GEMINI.md` are three equal files, not one with two pointers (WL-163).** The list asks for the
  full rules in each and forbids imports, and a symlink is a one-line text file in a Windows clone without Developer Mode.
  A hook copies an edit to the other two; tests, the session check and CI compare them.
- **Everything else exists once, in `.claude/`, also what the list puts into `.agents/rules/` for Gemini (WL-163).** Two sets
  would drift apart, and the list's first wish is that one agent's change reaches the other. `.agents/rules.json` and
  `skills.json` point there, one header serves both programs, and the guard refuses a rule or skill in `.agents/`.
- **An edit of a rule file is refused while the three differ (WL-163).** The copy after it would silently overwrite what the
  owner changed by hand in one of the others.
- **One adapter, `antigravity.py`, instead of teaching four hooks a second format (WL-163).** The hooks' code and tests stay as
  they are, and a new rule in the guard holds for both agents at once.
- **For Gemini a guard that can't judge asks, while for Claude Code it lets the call run (WL-163).** Claude Code still has its
  own permissions then; Antigravity runs such a call, and with its Turbo preset it asks nothing. That holds for a crash, a
  format it doesn't know, more than 25 seconds and a hook that can't start.
- **Gemini has to ask before it edits the hooks, their settings or `.git/` (WL-163 audit),** although rule 12 wants no questions:
  one such edit switches the only net off, and Claude Code asks or has its classifier decide there too.
- **The shared memory is Claude Code's folder, outside the repo (WL-163).** It holds private notes and the repo is public.
  Gemini gets its index at the start of a session and is refused its own memory, should Google switch that on.
- **`packaging.md` is split by folder into `packaging.md`, `windows-build.md` and `store.md` (WL-163),** word for word: Claude Code
  leaves its end out in a 200K session. The icon's part stays in `packaging.md`, because `wholagged.svg` names that file
  and the website serves a copy of it.
- **CI watches the rule files, `.claude/` and `.agents/` (WL-163).** The list asks for a test or a hook on their size, and an edit
  outside both agents meets no hook. It would have added 12 runs to the last 125 commits; public repos run free.
- **The guard doesn't yet stop text written through PowerShell, Gemini's only shell on Windows (WL-163).** The rules forbid it and
  the tests notice broken letters; a block needs its own cases, so it is card WL-164.

## 2026-12-24

- **WL-3 went before WL-156, the only card in To Do.** WL-156 needs the owner's login in Partner Center (as on 2026-12-23),
  so the first ready card of the Backlog was next.
- **macOS is a job of its own that waits for the others, not a third system in the matrix (WL-3).** In the matrix it would
  start together with them, and `fail-fast` would stop it only after it had spent minutes on a broken commit. The price
  is that a macOS-only failure shows a minute and a half later.
- **Its steps are job `test`'s, by a YAML anchor (WL-3),** as the file already does for `paths`: a copy could drift.
- **It runs on an Intel Mac (`macos-26-intel`), not on the card's `macos-latest` (WL-3).** GitHub cancelled the job on
  `macos-latest` twice after 15 minutes in the queue, for want of Arm machines; a red pull request that tested nothing
  is worse than the other processor. The macOS version is the same, and the tests are Python on a fake network. What
  only an Arm Mac would show stays untested.
- **It was tried on `main`, not on a branch (WL-3).** Pushes don't run the job, so `main`'s own checks stay as they were, and
  a trial branch would have stayed on GitHub: the guard refuses to delete one.

- **The Store gets poster and box art although Microsoft Learn says both "do not apply to apps" (WL-131).** Partner
  Center's own page for this app offers them and calls the poster the main logo on Windows 10/11. The worst case is
  that the Store ignores them. Should it refuse a submission for them instead, their lines come out of `LOGOS` in
  `submit.py` and a patch release follows; that risk is the one WL-151 took for the texts.
- **Both show the icon on the window's dark background, not on nothing (WL-131).** A poster is shown as a full card, so
  a transparent one would leave the icon floating on a colour the Store picks. The plate is centred, as the card
  asks, so its lower edge reaches the bottom third that the Store may lay text over; the "w" ends above it. The tile
  icon stays transparent, like the package's own logo.
- **The logos go out with every app release, not compared first (WL-131),** like the screenshots. One file per language
  in the upload although they are the same: Microsoft's docs don't say whether two listings may name one file, and
  the copies are 250 kB.
- **They reach the Store with the next release that changes the app (WL-131).** This one changes nothing for players, and
  a submission for the pictures alone could hold up an app release behind it (as WL-151 decided for the texts).
- **The test looks at one pixel in 7 both ways (WL-131).** All 7.8 million in Python would add about 20 s to every run.
  The review tried the sample on both images: the icon moved by 1 px, enlarged by 2 px, or a background one shade off
  each fail it. Only a stray mark of up to 6 px could slip through, and the generator draws none.

- **No-go: no keyed Web API signal for the Dota GC on a Worker of ours (WL-153).** What such a key can read shows some GC
  restarts, not refused logins, which is the hang the GC row can't see (WL-145). A green light from it would clear Valve
  wrongly again, and the price is the first server of ours that the app would talk to.
  - **How it was measured, without a key:** OpenDota's public table holds the matches that `GetMatchHistoryBySequenceNum`
    gives. Valve numbers them as it records them, so when the numbers of matches that ended together spread out, they
    were recorded late. Five outages that Instatus dates from players' reports (2026-12-15 to 23), and the evening of
    WL-145's hang.
  - **Four of the five show it:** late recording for 10 to 20 minutes on 15, 22 and 23 December, longer and in two waves in
    the night to the 17th, while new matches stopped for 2 to 8 minutes at a time.
  - **The other two don't:** nothing on 18 December, and on WL-145's evening (17:00 to 22:56 UTC on the 19th) one
    4-minute blip just above the threshold. Matches kept starting and ending all that evening.
  - Matches went on ending in all six, and a match's start is known only once it has ended, so the pause in new matches
    reaches the API a match's length later. The table doesn't say at what time a match was recorded, so how soon a live
    check would have seen a restart is unknown.
- **`GetTopLiveGame` and `GetLiveLeagueGames` were not tried (WL-153).** They answer 403 without a key, and a key is an
  agreement in the owner's name, not worth asking for on this evidence: both list matches under way, which went on during
  the hang. No Valve page or report found says how they behave in an outage. That half is an inference, not a measurement.
- **The Web API Terms would allow it, with strings (read 2026-12-24, "Last updated July 2010") (WL-153):** 100,000 calls a day
  (one a minute is 1,440), the key confidential and personal, the data never shown as endorsed by Valve or "available from a
  third party", "as is" disclaimers passed on to players, and Valve may end access without notice.
- **What would reopen it (WL-153):** a Valve endpoint that reports GC logins, or Valve's written consent to a monitor (WL-146).
  WL-153 ships as a `docs:` commit without a version or release, as WL-146 did.

- **`store.yml`'s gate is `release.yml`'s bash script on the Windows runner (`shell: bash`), no longer PowerShell
  (WL-161).** With the question to GitHub it has as many cases as PyPI's, and the tests can run bash on every system
  (`pwsh` isn't on this PC), so both gates go through one table of runs instead of a word-for-word comparison. Git's bash
  and `gh` are part of the Windows runner image.
- **Another version's tag still stops a manual Store run, while PyPI's dry run goes on there (WL-161).** It did before, and
  a run there can only be a mistake: it would spend Windows minutes on testing a package nobody asked for.
- **An unanswered question about the release stops the Store run, although it could still be an install test (WL-161).**
  Whoever starts it on a tag usually wants the Store, and a green run that sent nothing would hide that, as for PyPI
  (WL-160).
- **A `v*` tag never moves, even before its release, instead of the gates comparing commits (WL-161 audit).** An old run
  started again after the tag moved would pass the gate with the old code. Only the admin can move a tag, versions are
  free, and a check in both gates would cost another request and more cases for something the rule already rules out.

## 2026-12-23

- **A manual run of `release.yml` on a published release's tag publishes (WL-160).** Until now the publish job never ran
  by hand, so a release whose event GitHub lost, or whose failed run outlived its artifact, could reach PyPI only as a
  new version. "A task's tag never publishes" still holds: the gate asks GitHub for the tag's published release. Who can
  start it: anyone with write access, but only with the files of a `v*` tag, which only the admin can make, once it has a
  published release, which write access is enough to create, as it already was for the release's own run (WL-160 audit).
- **On a tag without a release, another tag or a branch, a manual run stays a green dry run (WL-160).** An error there
  would break the dry run that `main` uses. A notice says why nothing went out, and the publish job shows as skipped.
  When GitHub fails to answer whether the release exists, the run is red instead: it is started by hand because something was
  lost already, and a green run that published nothing would hide it (WL-160 audit).
- **Uploading the same version twice is harmless because the build is reproducible (WL-160).** Checked, not assumed:
  0.13.1 built from its tag on this Windows PC with CI's backend version gave all four files byte for byte as PyPI has
  them, so `--check-url` skips them. Should a later uv change that, PyPI refuses the other file and the run is red.
- **The gate's script is run in the tests, not only compared word for word like `store.yml`'s (WL-160).** It is bash,
  which every CI runner and this PC have, and its cases (a branch named like the tag, a draft) are easier to get wrong
  than to read.
- **One release, 0.13.4, covers WL-151 and WL-160;** v0.13.3 stays a tag, as finish-task says for two tasks in one
  session. If GitHub loses this release's event too, v0.13.4 is the first tag that can be published by hand.

- **WL-151 went before WL-156, the top card.** WL-156 is done in Partner Center behind the owner's login, together with
  the next edit made there by hand, and nothing waits for one now (as WL-130 went before WL-117). With WL-151 the
  listing's texts are never pasted again, and the API takes WL-131's images too, so there will be no such edit to join:
  WL-156 now asks for an update of its own, when the owner is there and nothing is pending, and stands last in To Do.
- **A docs-only release sends no listing text either; its notice names those that wait (WL-151).** The API could send a
  listing without a new package, but every submission goes through certification and blocks the next one for hours or
  days (0.13.0 held up 0.13.1), so a reworded description could hold up an app release. The notice costs no request:
  the published submission is read anyway. It also tries the comparison on the Store's real answer with a release that
  sends nothing, before one that does. On 2026-12-23 the public page differed from the files in one line of the
  description in each language (the Game Coordinator's, reworded in 0.11.0): it goes out with the next app release.
- **Texts are compared line by line, not word by word as "What's new" is for "does this release change the app?"
  (WL-151).** There a false "changed" would send players an update that changes nothing. Here a false "same" would keep
  an old layout in the Store, and a false "changed" only sends the same text again.
- **The repo's files win over Partner Center (WL-151).** Telling a text the owner changed there from one the files
  changed would need the last text we sent kept somewhere; `packaging/store/` is the listing's source, and its intro
  now says so.
- **Accepted: a listing text that the Store refuses now holds back the whole app update until a new patch release
  (WL-151 audit).** That was WL-134's reason to leave these texts out. "What's new" and the captions have carried the
  same risk since then without a failure, the tests hold every text to the Store's limits and rules, and a change is a
  few words in a text that passed certification before. The other way was worse: the description's 0.11.0 wording was
  never pasted.
- **The script refuses invisible characters and a repeated heading in a listing file (WL-151 audit).** Nobody pastes
  and sees these texts any more: a bidi control or a zero-width space would show players something else than the review
  read, and of two blocks with one heading the last would win silently. Checked in `submit.py`, as `store.yml` runs no
  tests; the test of the committed files goes through the same code.
- **The short description is sent although the API's page describes it for Xbox only (WL-151).** Partner Center has the
  field for every app (WL-117 filled it in), its guide says the text may show at the top of the listing, and
  Microsoft's own `msstore` CLI has it in the listing model of every packaged app.
- **No new release only because GitHub lost v0.13.2's release event.** Neither workflow had started three hours after
  it was published, with nothing wrong on our side. An immutable release can't be published again, 0.13.2 changed
  nothing for players, and a release for the retry alone would have been empty: its changes reach PyPI with the next
  release. A way to publish such a release by hand is a card (WL-160), first in To Do: 1.0.0 must not depend on one
  event.

- **The build backend's check compares CI's uv with the range, not the local uv with the list (WL-152 review).** The card
  asked whether the pinned `setup-uv` knows the local uv. But CI installs the newest uv of that list: with a list up to
  0.14.0 and uv 0.14.1 here, "stays" would have been said while CI's uv was already outside `<0.14.0` and the offline
  builds failed. `update-deps` now sets the range from CI's uv as well, in the commit that bumps the pin.
- **A newer `setup-uv` release brings that ACTION back (WL-152).** A list pinned by SHA never changes, so the note "the
  range stays" would have hidden the very day CI can follow. The check only compares the newest release's tag with the
  pin's: `update-deps` bumps the pin either way, and if CI's uv is still held back, the next session gets the note again.
- **The checksum list and the release are read with `urlopen`, not the card's `gh api` (WL-152).** The hook's `run()`
  collects all a program prints, so a size cap needs a reader of its own around gh, while `resp.read(limit)` is what the
  Wrangler check already does (now shared, `fetch_json()`). Both files are public, and it works without a gh login.
  GitHub's limit for anonymous calls (60 an hour) is far off: one call per session, only while uv is past the range.
- **No answer for the release gives the note, no answer for the list the ACTION (WL-152).** With the list read, it is
  certain that CI's uv is below the range's end, so raising it now would break the offline builds; without it nothing is
  known, and the card keeps the ACTION for that.

## 2026-12-22

- **Rule 11 (only the router warns) has a side of its own, `Side.ROUTER`, and lights the home node (WL-158).** WL-149 had
  left it on `Side.PC` with a headline of its own, so the verdict card's chip ("NETWORK IS FINE") and the report's "Whose
  side" line still contradicted the yellow row, and its route stayed dark. The card allowed "the home zone (or the first
  segment)": the home node alone is lit, in the warning amber. The PC would blame the computer for a router that answered
  ping late (WL-149's reason), the first segment alone has no zone to draw (a segment is only coloured inside one), and
  the whole path would blame the network. "Home" is where check 1 sits and what the row's title says ("Home network
  (router)"), so the first-hop variant (a public or CGNAT hop) lights it too: one side, and its headline says which hop
  answered unevenly. This revises the rule 11 half of the 2026-12-21 entry on the lit route; its all-fine half stands.
- **The chip and the long line say the router's warning, not a verdict about the network.** "Only the router warns" /
  "Only the first hop, usually your router, answered unevenly; nothing past it showed a problem": "showed" because the
  relays or the GC may have been unmeasured, and "usually" because the first hop can be the provider's. The colour is the
  warning amber, like the outdated Dota's (the row it comes from). The first-hop variant shares them: "router" is the
  common case, "usually" makes the long line true for a provider's hop too, and its headline still says "first hop"
  (a chip of its own would be a second side for the same row). The verdict placeholder's four "possible answers"
  chips stay as they were: this is a rare, advice-only outcome. No new Store screenshot: none of the four scenarios is
  rule 11; the release still has a new "What's new" text, since the window's and the report's words changed (0.13.1).

## 2026-12-21

- **`--screen` is checked for the window too but changes only `--cli` (WL-157).** The card asked for the option to reach
  `decide()`, which only the terminal program calls itself; the window has its menu (WL-148). Three choices the card left
  open: (1) a valid `--screen` with no `--cli` is ignored instead of preselecting the menu: that would need `run_gui()`
  and the hero to take it, a different feature, and nobody asked for it; (2) a wrong value is an error in the window
  too (exit 2, a message box without a console), so a wrong value never goes unnoticed; (3) the error is in the language
  chosen by then (`--lang` is read first), unlike `cli.lang_invalid`, whose chosen language is the mistake. The names are
  `models.Screen`'s values with `-` for `_` (`logging-in`, as the card spelt it); `logging_in` is not accepted, and a
  value is read case-insensitively and trimmed like `--lang`. The release bumps the minor (a new option) and its Store
  "What's new" says so, since `wholagged-cli` is part of the Store app.

- **An outdated Dota gets its own side, `Side.CLIENT`, instead of the card's "follow the headline key" (WL-149).** The
  card asked for the route, the chip and the report line to be chosen by the verdict's headline key, so that `Side.PC`
  could stay. A text key is a poor discriminator: `Side.PC` meant two things (nothing found on the network; a cause on
  the PC) and every consumer would have had to sniff the same key. A side of its own gives each one its colour, chip,
  report line and route entry through the tables that already exist (`SIDE_KEYS`, `SIDE_COLORS`, `HIGHLIGHTS`), and
  `test_i18n.py` / `test_gui.py` already run over `Side`, so a missing text or colour fails a test. `Side.PC`'s value
  and all its other verdicts are unchanged; only the 0.11.0 outdated-Dota verdict moved from `pc` to `client`.
- **The all-fine verdict (and rule 11's) lights nothing on the route** (the card allowed "nothing" or "PC and Valve
  together"). Two lit zones would have needed a second shape for one verdict; "nothing" is what is known: no part of the
  path was found at fault, and the verdict says a stuck login is most often Valve's GC. Rule 11 (only the router warns)
  is `Side.PC` too and follows it: its yellow number 1 on the first segment already marks the warning, and lighting the
  PC for it blamed the computer for a router that answered ping late. `HIGHLIGHTS` has no `Side.PC` entry, so the code
  reads it with `.get()` / `in`.
- **The outdated Dota's colour is the warning amber** (the colour of its yellow row), not the PC's green (it would read
  as "fine") or `YOU`'s red (a broken connection). The verdict placeholder's four "possible answers" chips stay as they
  were: it is a rare, advice-only outcome and not one of the four places the problem usually is.
- **This is an app release (0.12.1), so the Store's "What's new" is a new text** (`store.yml` sends nothing when it is
  the one the Store already shows). Only the all-fine screenshot changed (its route has no lit zone).

- **What Dota shows is an optional answer that only the last verdict rule reads (WL-148, 0.12.0).** `decide()` takes
  `screen` (`models.Screen`: searching, logging in, lag; `None` = not sure). The all-green rule 12 picks the explanation
  and the first steps by it and keeps `verdict.pc.headline`, since the checks found the network fine either way. Every
  rule above it ignores the answer, so evidence always wins (tested for each rule), and rule 11 (only the router warns)
  keeps its text, which already names both the lag and the stuck screens. Not tied to the GC: an unmeasured relay list
  turns the lag text into "weren't measured", never "normal".
- **"Searching…" and "Connecting…" are one choice, not two.** The card named four answers (nothing / Searching / Logging in /
  lag). The checks can't tell the first two apart and no source here says they differ, so the button reads
  `"Searching…" / "Connecting…"`. The card's guess that the screens "point to the Steam session, the route and the GC"
  was not confirmed: the explanations say what is known (Dota reaches the GC through Steam; "logging in" means the GC
  was reached) and keep "most often Valve's GC" first, as WL-145 did. What differs is the order of the steps: Steam being
  online comes first for "Searching…" (no GC session yet), steamstat.us stays first for "Logging in…" and its list drops
  the firewall and launch-options steps (Dota is connected), and a lag starts with running the check again while it
  happens, since one 10-20 s sample can miss a burst.
- **The answer is a window state, not "for this run only" in the strict sense.** It is never saved or sent (the privacy
  policy needs no change), but it stays in the open window, so *Check again* keeps it: a player re-checking after a Steam
  restart is usually still on the same screen. It is read when a run starts and locked until the verdict is there, and
  picking one afterwards makes the verdict again from the same results at once (a pure function, microseconds, on the
  GUI thread), so nobody waits 10-20 s to see an answer's text. Resetting after every run would have made the choice
  harder to use for little gain.
- **A menu button, not chips.** Four to five quoted Dota messages in three languages don't fit a segmented control in a
  760 px window; the button shows the answer and a menu lists the options. The title wraps in a narrow column rather than
  widening the card (the left column would scroll sideways), and the hero's minimum height grew by 46 px (276) for the
  Armenian question's three lines above the new row. The Tab order puts the answer before the main button, as it sits on
  the screen; the main button still has the first focus. `--cli` has no way to give it yet (WL-157).
- **Only Dota's own words are English in the answer's labels** (`"Searching…" / "Connecting…"`, `"Connected…; logging
  in…"`), the same string in all three languages, like the quotes in the verdict texts; "Lag in a match" and "Not sure" are
  translated.

- **An outdated Dota is a verdict rule of its own, rule 9, after every network rule and before the GC's version switch
  (WL-155).** The card says "only advice": it must never override direct network evidence, since Steam's files are
  the user's to edit. So rules 1-8 win (the row still goes yellow), and on a quiet network the verdict is `Side.PC`
  with its own headline: adding one more tip to the "your network is fine" verdict would have kept a headline that
  blames Valve's GC for what the player can fix. It sits before `gc_updating` because restarting Steam surely helps
  and waiting doesn't; with both true the row says "outdated" and keeps both flags. The old rules 9-11 became 10-12
  (README, `checks.md`, the tests' comments follow).
- **The texts carry no numbers and never call the network fine.** The two versions are in the row (and so in the
  report); the verdict's explanation says only what happens. The router may warn and the relays may be unmeasured
  there, as under `gc_updating`, so the advice adds the Wi-Fi tip and the relays' note the same way.
- **Valve's `GetClientVersion` is asked only when the local version was read.** With no Dota to compare, the request
  is needless (rule 3). It still runs beside `GetServerVersion`, not after it: `_client_versions()` waits for the
  read (milliseconds) and then asks, so the check takes as long as the slower request. The oldest version counts only
  as a positive number of at most nine digits, like `ClientVersion`; anything else, a failed request included, claims
  nothing. Equal or newer is fine (a beta can be ahead).
- **The read of Steam's files runs in a daemon thread started first, with a 1.5 s deadline from the start, and no
  second thread starts while one is stuck.** A thread can't be stopped, and a library on a dead network mount can
  block a read for minutes; the window can re-run the checks every few seconds, so without that rule they would pile
  up on the same mount. A run that finds one stuck reads nothing and asks Valve nothing. 1.5 s is far above the real
  cost (a few small files, 1.6 ms on this PC, warm) and inside the run's 10-20 s.
  - The `GetClientVersion` request gets `HTTP_TIMEOUT_S` minus that deadline (6.5 s), so the read and the request
    together never outlast the old single request's 8 s (audit). A thread the OS can't start loses only the hint.
  - That Valve is asked only when a Dota was found is a one-bit fact about the PC ("a readable Dota install exists")
    that Valve could infer from the second request. It is accepted: the URL is constant, with no query, and Valve
    already sees the first request from the same address. Asking always would add a needless request (rule 3).
- **FakeNet's PC has a current Dota by default (7001, the version its GC accepts), not no Dota.** Every scenario then
  exercises the new request and the comparison, and the rows keep their old texts, so no Store screenshot changed.
  Tests never read the real Steam folder: `FakeNet.install` replaces `client_version`.
- **The privacy policy says what is read, in the "stays on your computer" list,** not in the list of network requests:
  Steam's folder (the registry on Windows), the library list, Dota's install record and version file; only the version
  is used, shown (the row, the report) when Dota is out of date, and nothing is saved or sent. The report bullet names
  the version number; the "does not do" list says "reads none of your own files except the Steam records named
  above". No host was added: `GetClientVersion` is on `api.steampowered.com`. New date 21 December 2026.
  - The security audit made two sentences smaller: "never opens a file on a network drive" is now Windows only
    ("elsewhere it reads only where Steam itself keeps its games"), since a mount on Linux or macOS isn't detected
    (2026-12-20); and "reads no files but the Steam records" became "none of your own files", since the app also reads
    system certificates, the routing table and its own program files. The Store's "What's new" says the version number
    is never sent, not that "nothing is sent" (the app sends its requests to Valve).
  - Release order: the site is deployed and its live pages checked before the release is published, since the Store
    text and the app point at the policy.
- **The Store listing's description changed in the files, but isn't pasted into Partner Center in this task.** The
  Game Coordinator line now says the version is read from Steam's files and never sent; every older claim in the
  listing is still true (no data collected, nothing sent), and the privacy policy the Store links to is live as of the
  deploy. WL-151 will send the description with a release; "What's new" goes out with this one by itself.
- **No screenshot scenario for the outdated Dota.** The four scenarios stay as they are; the new texts appear in none
  of them, which `test_store_listing.py` confirms.
- **One release, 0.11.0, covers WL-154 and WL-155** (a new feature, so a minor bump). The `v0.10.5` tag stays without
  a release, as WL-154 decided: its code did nothing alone.

## 2026-12-20

- **WL-147 is split in two (WL-154, WL-155):** reading the local version across three platforms with its own safety
  rules, and the check, verdict, three languages and the privacy policy, are each about an `S`. The reader ships first
  and unused, so the privacy policy ("it doesn't read your files") stays true until the release that calls it.
- **Only the libraries that list Dota are searched when any does (WL-154 review).** A leftover copy in another library
  could otherwise answer while the listed one is mid-update, and WL-155 would call an up-to-date client outdated: no
  answer ("can't tell") is better than a wrong one. The same when none of the listed ones may be opened (a mapped
  drive): the choice is made on Steam's whole list, not on what is left after the safety filter (audit re-check).
- **On Windows the reader opens only paths on local volumes (WL-154 audit).** `os.listvolumes()` / `os.listmounts()`
  list them with no I/O in 0.3 ms; a mapped SMB or WebDAV drive is no volume, so it is never touched, even when a stale
  library entry names its letter (Steam's folder is writable by every local user). A `subst` drive gives None too,
  which costs only the hint. On Linux and macOS a network mount (`/mnt/nas`) isn't detected: telling it needs
  `/proc/self/mountinfo` or `statfs`, Steam's folder there is the user's own, and reading their own storage is what
  Steam does; instead WL-155 bounds the time. Symbolic links to a share aren't modelled: creating one needs admin or
  Developer Mode, and Windows refuses junctions to remote paths (both checked by the audit).
- **The KeyValues string pattern is possessive (`*+`, Python 3.11+) (WL-154 audit):** same matches, but no backtracking
  state per character (153 MB for a 1 MB string before), so a crafted file can't use the memory up; the library list's
  cap dropped to 256 kB (real ones are a few kB).
- **No WL-154 release of its own:** its tag waits for WL-155's, and one release covers both, so PyPI and the Store get
  the reader only together with the code that uses it and the privacy policy that says so.
- **No-go: we don't run our own Dota GC login monitor (WL-146).** It would need a dedicated Steam account that logs in
  and talks to the GC through a non-Valve client, and the Steam Subscriber Agreement (read on store.steampowered.com
  on 2026-12-20) forbids both: §4.C "Automation": "You may not use any form of scripts, bots, macros, or other
  non-human-controlled systems … to interact with Content and Services on Steam in any manner", and §2.G(ii): no
  "emulate or redirect the communication protocols used by Valve in any network feature" … "without the prior
  written consent of Valve". §4.D lets Valve close such accounts without notice. SteamDB's and OpenDota's bots show
  Valve tolerating it, not allowing it, and this project is public, on the Microsoft Store and has a named publisher:
  it can't rest on tolerance, and creating the account would mean accepting the agreement while planning to break it.
  The only clean route is Valve's prior written consent, an agreement in the owner's name, which the session leaves to
  the owner; the app needs nothing new meanwhile (the GC row's note and the all-green verdict already say what it
  can't see, WL-145). Valve's sanctioned channel is the Steam Web API with a key kept on our Worker: WL-153.
- **What the spike found, should consent ever come (WL-146):**
  - Cloudflare can carry it: a Durable Object opens an outbound WebSocket (custom ports on by default since compat
    date 2024-09-02); an open outbound socket keeps the object awake only 15 minutes, so an alarm every ≤ 60 s; awake
    all day it uses about 10,800 GB-s a day, 83 % of the Free plan's 13,000 (Paid's $5 covers it); KV on Free takes
    1,000 writes a day, so the JSON is written on a change only; `_headers` don't apply to a script's responses.
    Every Worker request carries `CF-Worker: <zone>`, which would name our site to Valve.
  - Steam: CM over `wss://<host>:443/cmsocket/` from `ISteamDirectory/GetCMListForConnect` (TLS only, gzip'd Multi
    messages); log on with a refresh token (about 200 days, renewed only through a logged-on session), obtained once
    off the Worker since its password step needs RSA PKCS#1 v1.5, which Workers' WebCrypto lacks; then
    `ClientGamesPlayed` 570, the GC's hello (4006) through `ClientToGC`, and welcome (4004) or connection status
    (4009: `NO_SESSION_IN_LOGON_QUEUE` and others). About ten protobuf messages, 400–700 lines, no Node-free library.
  - A session already held doesn't show that new logins hang: a monitor must leave and launch the game again and time
    hello → welcome. One session per account, logon throttling (`AccountLoginDeniedThrottle`), and Steam's Tuesday
    maintenance would need handling, or it raises false alarms.
- **WL-146 ships as a `docs:` commit without a version or release,** like the other decisions-only changes: nothing
  reaches players, PyPI or the Store, and no workflow runs for these files.
- **The waiting-reports line counts `triage` and `draft` with two calls (WL-141),** not one unfiltered list: the API
  takes one state per call, and an unfiltered first page could miss a report behind 100 newer published ones. Both
  calls join the settings' parallel round, so they cost no time. Only the lists' lengths are read.
- **The reports line is a second line of `repo_settings_status()`, and `main()` splits at `\n` (WL-141),** rather than
  a probe of its own: the round already holds the admin check and the answers, and a second probe would ask GitHub for
  the repo twice. Splitting made every probe's outside text matter, which the audit then checked.
- **The session check shows no text a stranger can write (WL-141 audit).** A fork's pull request names its run from
  its own workflow file and picks its branch's name, and an approved run of it can make an environment by naming one.
  So `ci_status()` reports the repo's own newest run and extra environments are counted, not named; escaping alone
  kept them on one line but still put a stranger's sentence into an ACTION line. The runs are asked for by event
  (`push`, `release`, `workflow_dispatch`, one run each, in parallel, about 14 kB per call) rather than the newest 100
  runs (1.4 MB, 2.5 s here) or 10 (which a fork's ten pushes would fill): GitHub filters, a fork can't start those
  events, and `head_repository` is still checked. Runs of our own pull requests (Dependabot's) are no longer the "last
  run"; their result shows on the pull request.
- **A `draft` report keeps the ACTION until it is published (WL-141 review),** although its fix may be out and only the
  Store's update awaited: the line says that such a draft waits only to be published, so a session doesn't redo the
  fix, and the advisory stays on the agenda until finish-task's last step publishes it.
- **The other three hooks set `NoDefaultCurrentDirectoryInExePath` too (WL-141 audit),** found while reviewing the
  card: on this PC a `git.exe` planted in the hook's folder ran without it. Fixed in the session (rule 6).
- **The `uv_build` range stays `>=0.13.12,<0.14.0` with uv 0.14.0 installed**, for the same reason as on 2026-12-09:
  `setup-uv` 10.4.2 is still the newest and knows no later uv, so CI would run 0.13.12 outside a raised range and the
  offline builds in `release.yml` and `store.yml` would fail. Locally uv 0.14.0 fetches `uv_build` 0.13.x for a build.
  The recurring ACTION became card WL-152.
- **The dependency update ships as its own patch, 0.10.3, before the next card:** rule 2 puts dependencies first, and
  the release changes nothing for Store players (its "What's new" is unchanged, so `store.yml` sends nothing).
- **CLAUDE.md's `packaging/windows/` line points to `packaging.md`** instead of listing the MSIX's parts, which
  `packaging.md` already holds, to bring the file back to 200 lines (rule 17).
- **Store submissions go through the Store submission API from `store.yml`, signed in with GitHub OIDC (WL-134).** The
  owner asked to automate the Store step. Partner Center's own "Create Microsoft Entra ID" button is disabled for this
  account, so its existing Entra tenant was associated; Partner Center's Entra sign-ins refuse a personal Microsoft
  account, so a work account in that tenant did that (the owner keeps its password). The Entra app was created from Partner Center with the **Developer** role (packages and submissions; no
  finances, no account settings), not Manager as Microsoft's docs ask: least privilege first, Manager only if the API
  refuses it. It has no client secret: one federated credential trusts this repo's immutable OIDC subject for
  environment `store-submit` (`v*` tags only), so nothing can leak or expire. A community project does the same
  (akivajp/msstore-submit), which is how OIDC was known to work with this API.
- **The tenant and client IDs are environment secrets though neither is a secret (WL-134):** the tenant's domain
  carries the owner's mailbox name, and the logs are public.
- **Job `submit` checks out `packaging/store` (WL-134),** where the card said "no checkout": the danger in a job that
  can mint the OIDC token is third-party code (`uv sync`'s packages), not our own files at the release tag. It runs
  our standard-library script on the Ubuntu runner's Python (half the price of Windows), so the script stays valid
  Python 3.10 (a test parses it so).
- **"What's new" decides whether a release reaches the Store (WL-134).** Every release runs `store.yml`; a docs-only
  release would send Store players an update that changes nothing. The session updates the listings' "What's new"
  for every release that changes the app (finish-task), so an English text equal to the one the Store shows means
  "skip". A forgotten text skips an app release, which the job's notice and finish-task's check catch.
- **The screenshots and captions are sent with every submission (WL-134):** simpler than finding what changed, and the
  listing always matches the repo. Description, features, keywords and license terms are not sent yet: they rarely
  change, and a wrong field there would fail certification (WL-151).
- **A pending submission the job didn't make stops it (WL-134):** it may be the owner's work in Partner Center, which
  an API call must not replace. A submission the job made and couldn't commit is deleted, so a re-run starts clean.
- **WL-150 is folded into the first automatic submission (0.10.2),** which carries 0.10.1's fix to Store players.
  It worked on the first run: the Developer role was enough, the commit reached PreProcessing in about 4 minutes.

- **A green GC row no longer clears Valve (WL-145).** The owner's Dota hung on "Connected to the Dota 2 Game Coordinator;
  logging in…" mid-match, while every row was green and the verdict pointed at the PC. Steam's `connection_log.txt` showed
  Steam logged on to its CM the whole evening, and `GetServerVersion` answered live (its `response_time` equals the
  server's `Date`): the GC answered the Web API and still refused logins. No keyless Valve endpoint shows logins
  (`GetTopLiveGame` and the like need a key), so the fix is honesty: the row's note says what it can't see, the
  all-green verdict says a GC hang is most often Valve's, and its advice starts with steamstat.us. The side stays `PC`
  (its chip already says "the network is fine"); its long name in the report no longer names the computer alone.
- **steamstat.us is never read by the app (WL-145).** Its API sits behind a Cloudflare challenge, and its front end's
  README asks third parties not to use it. Our own GC monitor is WL-146.
- **`deploy_version` ≠ `active_version` in `GetServerVersion` means "Valve is switching the GC" (WL-145).** Both were
  7045 when checked; the incident ran on 7043, and 7044 and 7045 followed within the day. A deploy restarts the GC, which
  is when logins hang. Not yet seen live during a switch, so it is only a warning plus the Valve verdict when nothing else
  is wrong (rule 9, after the network rules): direct evidence about the network still wins. If a mismatch is ever seen
  while Dota logs in fine, drop the rule. Only numbers count: the versions are parsed strictly (`_gc_number`), and an
  odd value keeps the old OK path.
- **Rule 9 is worded as a likelihood, not a fact (WL-145 review and audit).** It can fire under a yellow router row or
  unmeasured relays, and the signal is unconfirmed: its explanation says "Steam answers" and "can hang", never "your
  network is fine" or "nothing to fix"; it adds the Wi-Fi tip for a warning home router and the relays' note, and ends
  with restarting Steam, so a false alarm still leaves a step. "Another version", not "a new one": a rollback fires too.
- **One GC note for every status (WL-145 review).** The note sits under red and yellow GC rows too (their details open
  by themselves), so it says "even when the GC answers here…" instead of describing a green row.
- **The route keeps lighting "Your PC" for an all-green run for now (WL-149):** a window change with its own tests and
  screenshots, not needed to stop the wrong advice.

## 2026-12-17

- **The redesign is one task and one release (WL-142).** The owner asked for it in one go, so the card is bigger than `S`,
  with its parts as checkboxes instead of cards: a half-new window should never ship.
- **Where the design's text and its pictures differ, the pictures win (WL-142).** The verdict's light is a soft ellipse at
  the top left, not a straight 22 % gradient; the hero's glass is 3 %, not 7.5 %; `unclear` leaves the segment grey; the
  ring's gap is 12° instead of "about 10°", as round ends would touch. Checked by comparing pixels: the background is
  equal, the cards differ by a few units of 255.
- **What Qt can't do like the design (WL-142):** line spacing in plain text is the font's own (the design's is looser; rich
  text could, but Valve's text must stay plain); the main buttons' glow is a few translucent rounded rectangles, not a
  blur. Segoe UI is narrower than the design's Inter, so some texts take a line less.
- **The app icon keeps its colour (WL-142).** The design shows it in the new orange, but it is also the `.ico` and the Store's
  logos, and the task named the window only: WL-143. The window's `ACCENT` and the icon's colour are separate now, and
  `test_icons.py` pins the icon's.
- **The focus ring shows for the keyboard only (WL-142).** The design has no ring on the freshly opened window, whose main
  button has the focus, and asks for a visible keyboard focus: that is what browsers call focus-visible. The scroll
  areas show it on their bar, as a frame would move the cards.
- **A number tile warns when its number is over the check's limit, not only by the check's flag (WL-142 review).** The design
  asked for the flag, but the relays' check flags its first problem only: 40 % loss with 330 ms of ping would have shown a
  green dot on the ping.
- **The "Router ping" tile keeps its name when the first hop is the provider's (WL-142 audit):** the row below says which it is,
  and a tile has no room for two names.
- **Fonts are enlarged on macOS (WL-142 review),** where Qt counts 72 points to the inch; nobody has seen it on a real Mac yet.
- **After a run the focus goes back to the main button (WL-142).** Qt used to hand it to the next button when the main one was
  disabled; with a visible ring that would look like a key press nobody made.
- **The Store submission of 0.10.0 is its own card (WL-144).** It needs the owner's login to Partner Center, and the owner asked
  for this release without questions; PyPI has the version and the package is saved, so nothing is lost by waiting.
  Done the same evening: the owner clicked through Partner Center in their own browser, the session checked each step. The
  card stays until the Store offers the version.
- **The window shrinks to a small screen (WL-142).** 1200 × 860 doesn't fit 1920 × 1080 at 125 %, and the copy button is at
  the bottom. Only `run_gui()` does it; the tests and the screenshots use the full size.
- **The four numbers go 2 × 2 in a two-column window under about 1130 px too (WL-142):** "Ping մինչև router" doesn't fit a
  quarter of the column there.
- **↻ and ↗ are button icons, the row numbers labels of their own (WL-142),** so the existing texts stay word for word.
- **The Store screenshots leave the version out (WL-142).** It moved from the footer, which was out of view, to the top bar:
  each release would have made all twelve images stale.
- **WL-73 (sizes and scaling) is done with the redesign, and "Light theme" left the board:** the owner wants dark only.
- **The guard judges Read and Grep in its hook, with no new deny rule (WL-140).** An ask lets the owner approve the rare
  real need, and a permission rule is theirs to add. The price is the hook's 0.2 s on each Read and Grep.
- **Grep asks for a folder that holds a credential file right in it, past the card.** `~/.claude` and `~/.config/gh` name
  no secret, but a search for "token" there prints the login. One listing finds it; deeper folders stay unseen, as for
  `grep -r`, since a walk could take minutes. In the repo a file git ignores doesn't count when the search has no
  glob: Grep skips it then. With a glob it doesn't (review), so `*.json` in `.claude/` asks.
- **`*.json` and `**/*.yml` pass as Grep globs** although `secrets.json` and `hosts.yml` match them: asking at each
  ordinary search would teach everyone to approve without reading. 3788 past calls replayed gave no ask.
- **The Glob tool isn't hooked:** it shows names only, and `ls ~/.ssh` passes too.
- **Grep's own list of names (`GLOB_SAMPLES`), not a longer shared one (audit).** In the shared list `secrets.yaml` and
  `private-patterns.txt` would make `cat */*.yaml` and `cat */*.txt` ask, which nobody needs.
- **The guard no longer runs a `git.exe` from the session's folder (audit, rule 6).** Commits and pushes had the same
  hole before this card; one environment variable closes it for all of them.
- **`SECURITY.md` is English only, reports are welcome in three languages (WL-93).** GitHub shows one security policy
  per repo, and its readers are researchers; players reach it through the READMEs' Security section, which is
  translated.
- **No response time, no bounty and no legal promise in it.** One person maintains the project, and a missed deadline
  would be worse than none. It promises an answer in the private report, a fix as a new version, then a published
  advisory with credit.
- **`finish-task` got a section for a reported flaw (WL-93 review).** Its usual steps push the commit, CHANGELOG and
  DECISIONS entry with the why before the release exists, which would have given the flaw away first. The guard also
  asks before a write to `security-advisories`, since publishing one can't be undone.
- **Getting past the guard hook is out of scope.** `claude-tooling.md` already calls it a net for mistakes, not a
  sandbox, so a bypass is an ordinary issue. The release workflows and the website are in scope, as the card says,
  and so are leaked secrets and private details (audit), which a public issue would only spread. Finders are asked to
  stop at the proof and to test in a fork: a real release or upload can't be undone.
- **A report's proof of concept is never run on the owner's PC (audit).** Any GitHub user can send one, and a session
  holds gh's admin token and the Cloudflare login; the flaw is reproduced with the project's own code instead.
- **The known hardening cards (WL-98, WL-99, WL-100) are pointed to, not hidden:** TASKS.md is public anyway, and it
  saves a finder from reporting them again.
- **The SessionStart check reads private reporting too, past the card.** With the setting off the form is gone, and a
  finder would be left with a public issue. `ci.md` wants every new setting in `ACTIONS_SETTINGS`; it costs one more
  call in the same parallel round.
- **CI and the Stop hook count `SECURITY.md` as a tested file,** since `test_docs.py` now checks its form link and
  commands: a wrong address would send a private report to someone else's repository.
- **The site wasn't deployed again for Wrangler 4.175.0:** no file it serves changed.

## 2026-12-16

- **A credential file named by a command asks, never blocks (WL-139).** The owner may need `ssh -i`, `ssh-add` or a
  look at `~/.ssh/config`'s neighbours; an ask lets them decide, while a block would push them to switch the guard
  off. It runs after a part's other rules, so a blocked part (`git add -f .env`) stays blocked.
- **Wider than the card's list (WL-139).** Any name in an `.ssh` folder but its public files counts, not only `id_*`
  (keys are often named `github` or `work`), and so does the `.ssh` folder itself (`tar`, `cp -r`, `grep -r` read
  every key in it). Added from this machine's own logins: Wrangler's `.wrangler/config/` (the website's Cloudflare
  login), Claude Code's `.credentials.json`, git's and AWS's `credentials`, Windows' `_netrc`. `hosts.yml` counts
  anywhere, though Ansible uses the name too: none is used here, and the cost is one prompt.
- **What needs no prompt (WL-139):** a listing or a `cd` naming the `.ssh` folder itself (`ls -la ~/.ssh`), but not
  a key in it, as its output can reach `xargs cat` (review); a test, `stat`, `touch` and git's `check-ignore`, which
  read nothing (audit); text the program never opens: a search's or jq's pattern (`grep '\.env'` reads like a
  Windows path once `\` is a separator), a commit message, gh's `--jq` and notes, `pytest -k`; a last part with a
  space, which is a sentence rather than a file. `rm` of such a file still asks: it may be the user's only key.
- **A wildcard is expanded on disk, last part only (WL-139).** Matching a pattern against the list of names would ask
  for every `cat *` and `*.yml`; listing the folder asks only where a credential really is, the way the shell expands
  it. A folder it doesn't list (a wildcard in it could walk a drive; a network share; one past 4096 names) is guessed
  from the pattern instead. Each folder is listed and each pattern judged once per command, at most 64 reads and
  5 s, and the whole command may take 20 s; then it asks, so a crafted command can't run the hook past its 30 s.
- **Code given to an interpreter is searched for these names (WL-139 audit).** `uv run python -c "…"` and a heredoc
  fed to Python are the likeliest way a mistaken session reads a key, and no word shows the path. The cost: a script
  that writes docs mentioning `.env` asks too, so such text is written with the Edit tool. A replay of about 7900
  past commands found 37 new asks, mostly such scripts in guard work, and no slow command.
- **Older gaps closed in the same card (rule 6):** a redirection before or glued into the command
  (`<x git push --force`, `git<x push …`), `bash -lc`, `cmd /r` and `/cgit`, PowerShell's `/c`, positional command
  and shortened `-Command`, `timeout` / `flock` / `stdbuf` / `ionice` / `chronic`, and `find -exec` let every rule be
  skipped; an encoded PowerShell command and a git alias starting with `!` now ask. `inside_repo()` reads
  `\\?\C:\…` as `C:\…`, so the Write tool's secret scan covers that spelling too.
- **Out of time, only the credential check stops (second audit).** An ask at 20 s for the whole command turned a
  later `git push --force` into an ask; now every part still meets the other rules, which are cheap.
- **On Windows a wildcard takes dot names.** Its programs expand a quoted `*` themselves (`findstr . *` prints
  `.env`), and the guard can't tell a quoted `*` from bash's once shlex has read it; the cost is a prompt for `cat *`
  in a folder that holds a `.env`.
- **`private-patterns.txt` counts as a credential file:** a `cat` of it puts the owner's private details into the
  transcript (second audit). Committing it was never allowed, and now names it too.
- **Three audit rounds, then stop.** The rules file lists what isn't modelled (names fed through pipes and
  substitutions, variables used later, scripts that open the file themselves): the guard is a net for mistakes, not a
  sandbox, and WL-140 covers the Read and Grep tools.
- **The guard's credential rules got a rules file of their own (`guard-credentials.md`):** `claude-tooling.md` had
  passed 230 lines, and the rules say to split a file that grows.
- **A network path is never opened, by the new code or the old (WL-139 review, rule 6).** Listing or resolving
  `//host/share` on Windows starts an SMB session that sends the user's NTLM hash to that host before the command is
  judged; the delete and `cd` rules resolved such paths already. They are now only made absolute.
- **A wildcard folder part stands for `.ssh` only right under a home folder.** PowerShell's `*` matches dot names, so
  `~\*\github` must ask, but `gc src\*\x.py` shouldn't.
- **`.git-credentials`, `_netrc` and `.credentials.json` joined `SECRET_FILE_RE` (WL-139):** they are secrets wherever
  they are, so committing one is now blocked too.
- **The Read and Grep tools get the same check in their own card (WL-140)** rather than a `Read(~/.ssh/**)` deny
  rule, which the card left to the owner: a hook edit needs no permission-rule change.
- **The Wrangler update ships as its own `chore:` commit and version (0.9.29), released together with WL-139 as
  0.9.30:** finish-task allows one release for two tasks in a session, and one push saves an Actions run.
- **The privacy policy is the whole site (the owner's decision).** WL-133, a page that presented the app with its
  Store link, is deleted, and every plan that counted on such a page is cut: CLAUDE.md rule 16's example list
  and `web.md`. A "download page" counts as the same thing: for wholagged it would hold just what WL-133 did.
  `/`, `/hy` and `/ru` keep redirecting to the policy (302); nothing on the live site changes.
- **Three older entries were edited, against this file's "don't rewrite history":** the owner asked for every
  mention gone, and those entries planned such a page (the WL-132 footer entry, and two WL-84 entries on the
  URLs and on Cloudflare). Only the plan was cut; the decisions they record stand.
- **Shipped as a `docs:` commit with no version or release:** the app, the package and the site don't change,
  as with the `docs:` commits for WL-5 and WL-118.
- **PyPI's repo link is `Source`, released at once as 0.9.28 (the owner agreed to the rename).** PyPI shows
  `[project.urls]` only from a new upload, and rule 8 releases every task rather than leaving it for the next one.
  `Source` is a label PyPI knows (it gets the code icon); `Repository` would do as well. The app didn't change, so
  no Store submission.

## 2026-12-15

- **Substitutions inside double quotes are read for every check, not only for `gh auth token` (WL-138).** The
  card's own example (`curl -H "Authorization: token $(gh auth token)"`) hides the command inside a quoted word,
  which the guard never split. A scanner that reads it as a nested command costs the same for every check, and so
  `echo "$(git push --force)"` is blocked as well. A text search for "gh auth token" would have asked on commit
  messages that only mention it.
- **More token paths than the card named:** `gh auth status --show-token` and `git credential fill` print the token
  into the transcript, and `gh auth login --scopes` widens it like `refresh`. `gh extension install` / `upgrade`
  fetches code that runs as a gh command, and `user/codespaces/secrets` can be granted to this repo. Each asks.
- **The heredoc cutter keeps what follows `<<EOF` on its line (WL-138 review).** The old pattern cut the rest of
  that line with the body, so `cat <<'X' && git push -f` hid the push; the shell runs it, so the guard now reads it.
  The cut is line by line, and an end marker that never comes still cuts nothing, as before. Unquoted heredocs and
  `@"` here-strings expand `$(…)`, so their substitutions are judged; quoted ones (`<<'EOF'`, `@'`) are text.
- **`gh api` spellings of a force push and of a deleted branch or tag are blocked in this card (rule 6).** The
  audit found `PATCH …/git/refs/heads/main -F force=true` and `DELETE …/git/refs/tags/v0.9.1` passing, while
  `git push -f` and `--delete` were blocked; the owner's admin token also gets past `release-tags`. A block, not an
  ask, matches rule 8 ("never force-push"). A fast-forward PATCH and a new ref still pass.
- **`-h` before a gh subcommand takes the next word, as gh 2.106.1 runs it.** The guard had read it as help, so
  `gh auth -h github.com token` passed. Checked by the audit against the real gh, not the docs.
- **The SSH private key is a new card (WL-139), not part of this one.** A plain `cat ~/.ssh/id_ed25519` reads the
  key `origin` pushes with, which has no passphrase. The guard can ask before a command names a key file, but the
  sturdier fix, a `Read(~/.ssh/**)` deny rule in `.claude/settings.json`, is a permission change the owner makes
  (`claude-tooling.md`: the auto-mode check may refuse such edits, and a subagent's advice doesn't authorise one).
- **A substitution is checked as a slice, not as a new command (`inner=True`).** Each one re-read the
  private-patterns file and re-ran the heredoc cut, so 160 kB of `"$(a)"` took 4 s and nesting multiplied it toward
  the hook's timeout. Its text is part of a command already scanned, so the slice skips both.
- **`gh secret delete` inside environment `store` passes, as the card says.** Deleting the Store identity breaks
  only the next Store build, loudly, and the owner resets it from Partner Center's values; asking there would add
  a prompt to the one place the secrets belong.
- **The guard's security asks go a little past the card's list (WL-137).** The card named the endpoints WL-135/136
  check. The guard also asks before writes to `private-vulnerability-reporting` (a security setting WL-93 turns on)
  and to `collaborators`, `keys` and `transfer`: an added admin or a write deploy key gets around `release-tags`,
  and a transfer takes the repo away much as a delete does. It also asks before the other ways to change the same
  settings: a GraphQL mutation (rulesets have them), `gh repo edit --enable-secret-scanning…` and
  `gh repo deploy-key add --allow-write`. Each is one more word in a pattern, and an ask costs one prompt.
- **Any GraphQL mutation asks, not only ruleset ones.** Mutation names change, and the project's workflow uses
  none; a query the guard can't read (`@file`, `--input`, no `query` field) asks too.
- **The review's and audit's findings were fixed in WL-137, the guard bugs among them (rule 6).** Some predated
  the card (WL-135): a `\⏎` line continuation hid a `gh api` endpoint, even from the repo-delete block, and options
  before a gh command (`gh -X PATCH api …`, `gh repo --yes=true delete`) went unread. Deep nesting crashed the
  guard, so it failed open, and a long `curl|…` line ran past the hook's timeout. Fixing them now cost less than
  shipping an ask they defeat.
- **Past `MAX_DEPTH`, the guard asks instead of passing.** It used to return without a word, and a deeper level
  of `uv run` crashed it, so both let the call run. An ask means a person reads what the guard could not.
- **A `gh api` write whose endpoint the guard can't see asks** (none, `$(…)`, a variable past the repo part).
  `repos/$GH_REPO/…` stays readable, so ordinary scripted calls to other endpoints don't ask.
- **More endpoints than the card named:** run approvals, `actions/oidc` (the subject claim WL-134 will trust),
  `secret-scanning` (push-protection bypasses and alert dismissals), `dependabot/alerts`, `invitations`, branch
  protection and `automated-security-fixes`. Each lets a session approve, dismiss or grant what rule 9 relies on;
  one more word each in the pattern.
- **Account-wide keys, raw REST with gh's token, `gh alias` and non-`STORE_*` `gh secret` writes became a card
  (WL-138)** rather than more of this one: they leave the repo's own settings, and asking before every
  `gh secret set` changes behaviour that `test_claude_hooks.py` pins today.
- **HEAD counts as a read for the repo endpoint too.** The visibility and archive blocks used to fire on any method
  but GET, so a HEAD with a `private` field was blocked. A HEAD changes nothing, so this one block is gone
  intentionally (rule 4: no real command loses a block it needs).
- **One check and one line for the release and Actions settings, now "Repo settings" (WL-136).** The card's "a line
  for each that differs" became one phrase per differing field in the existing `ACTION (rule 9)` line, as WL-135
  does for its own drift. One round of parallel calls and one admin check serve both. The prefix changed from
  "Release settings" because the line now covers more than the release.
- **Actions phrases name the endpoint and field as GitHub does** ("`actions/permissions` sha_pinning_required is
  false, not true"), not prose. A session can then restore the value with the documented `gh api` call without
  having to work out which endpoint a sentence meant.
- **The allow-list is compared as a set, not in order.** GitHub keeps no meaningful order, and a duplicate allows
  nothing more. A wildcard replacing an exact SHA shows as one pin added and one missing, so it is never
  mistaken for a match.
- **With Actions off, only `enabled` is judged for `actions/permissions`, and the allow-list is skipped.** GitHub
  then leaves out the other fields and gives a 409 for the allow-list, so naming them would add false phrases.
  The other endpoints are still judged.
- **An `ALLOWED_ACTIONS` the `ast` reader can't follow is a note, not drift.** Guessing from a list it read in part
  could report an "OK" that isn't. A note tells the session that the allow-list wasn't compared.
- **The allow-list's shape is fixed in the hook, not read from the repo (WL-136 audit).** `ALLOWED_ACTIONS` alone
  could be widened (`*/dependabot-action@*` passed every workflow test). The hook would then have reported the
  live setting as "lacking" the wide pattern, and with rule 12 a session would widen it. Now only exact SHAs and
  `github/dependabot-action@*` count, both in the list and live. `test_workflows.py` checks the same shape, so a
  wide entry fails CI first.
- **The reader wants each name bound exactly once in the whole file (WL-136 audit and review).** "The last
  top-level assignment wins" misread `if True: ALLOWED_ACTIONS = …`, `D = E = …` and `D, E = …`, so the hook read
  a list Python never ran. Counting every binding is stricter than needed (a function's local `D` also counts),
  but a wrong refusal is only a note, while a wrong reading can be an "OK".
- **A 404 from `immutable-releases` is drift, not a note (WL-136 audit).** GitHub's REST docs say the endpoint
  answers 404 when the setting is off. Today it answers `{"enabled": false}` (checked on another of the owner's
  repos), but if GitHub starts following its docs, turning the setting off must not read as "could not read".
- **Secret scanning, push protection and Dependabot alerts are checked too, beyond the card (WL-136 audit).** Rule
  9 relies on them, two come free in the repo answer the check already fetches, and Dependabot alerts cost one
  more call in the same round. A separate card would have cost another release.

## 2026-12-14

- **The release-settings check is stricter than the card (WL-135).** Besides "one `v*` tag rule" it wants each
  environment's `deployment_branch_policy` still custom: switched to "no restriction" or "protected branches", its
  list of rules no longer decides, so a check of the list alone could pass a wide-open environment. Besides
  "active" it wants the ruleset on `refs/tags/v*` alone, with its four rules and only the admin role bypassing: a
  ruleset that is active but narrowed, or bypassable by writers, protects nothing. Each costs a field it already
  reads.
- **The ruleset is found by name, then read by the id the list gives (WL-135).** One call more than reading id
  29438373 directly, but a ruleset deleted and made again (a new id) is judged by what it says, not reported gone.
- **The check prints "Release settings: OK" when nothing drifted (WL-135)**, like the CI line: silence would look
  the same as a check that never ran.
- **Only a 404 or a wrong value is drift; what couldn't be read is a note (WL-135 review).** The first version
  called every unread answer drift, so a timeout among ten calls, or a contributor's session (no admin: secrets give
  401/403, a ruleset comes without its bypass list), would start with "the release settings drifted … restore
  them", and rule 12 might have a session "restore" settings that were fine. Now the repo's `permissions.admin`
  decides whether to check at all, and gh's error body tells a 404 (gone) from any other failure.
- **The repo is fixed in the probe, not `{owner}/{repo}` (WL-135 audit).** gh fills that from `GH_REPO`, the default
  set with `gh repo set-default` or an `upstream` remote first, so a session in a fork or with another project's
  `GH_REPO` would audit the wrong repo. `ci.md` names the repo in every command already.
- **The probe also reads the Dependabot, agents and Codespaces secrets and the environments list (WL-135 audit).**
  The guard asks before a `STORE_*` secret goes to any of them, but an approved ask landed where the probe never
  looked. A third environment is reported until it joins `RELEASE_ENVIRONMENTS` with its own `v*` rule, since its
  secrets reach any branch the environment allows. Four more parallel calls; the probe still takes under 2 s.
- **`gh secret set` without `--env store` also asks when it can't see the name (WL-135).** With `-f` the names are in
  a file; with `$n` in a loop, `xargs` or no name at all they are nowhere. A dotenv or a loop over the three names is
  exactly how the Store identity would be set at once.
- **An ask never cuts the check short (WL-135).** `check_command` keeps judging the later parts of a command and
  raises the ask only if none is blocked; otherwise approving `gh secret set STORE_X; git push -f` would run both.
  A part that crashes while an ask is pending gives the ask rather than failing open. `gh api` writes to
  `actions/secrets` are left to WL-137 with the other settings writes; a hand-made one needs an encrypted value.
- **The older guard holes the three reviews found were fixed here, not filed (rule 6).** `gh api` read only `-X DELETE`
  as two words, so `-XPATCH`, `-X=PATCH`, a full URL, `-fprivate=true` or fields alone (gh's implicit POST) could
  change the repo's visibility; a `--input` body to the repo itself is now blocked, as it can't be read. A part
  that began with `if` / `then` / `do` / `!` / `{` / `function f` / `coproc` or cmd's `if exist X`, sat in a
  PowerShell script block or was a PowerShell assignment's value (`$o = git push -f`) skipped every check, and a
  comment with an apostrophe (`# don't`) hid every later line. `gh secret -R o/r set …` (an option before `set`)
  skipped the new ask. Shells fed by a heredoc or a pipe stay unmodelled, as noted in `claude-tooling.md`.
- **Comments are dropped for bash and PowerShell only, not inside `cmd /c` (WL-135).** cmd has no `#` comments, so
  dropping one there would hide `cmd /c "echo #x & rd /s /q C:\"`. An unquoted `cmd /c echo #x & rd …` is allowed:
  the outer bash or PowerShell reads `#x & rd …` as a comment, so `rd` never runs.

- **SHA pinning stays on (WL-5).** This settles the entry below that switched it on untested: on 0.9.23's push
  (27dcdd4) both Dependency Graph runs downloaded `github/dependabot-action@main` and passed, as did CI, so GitHub
  doesn't hold its own dynamic job to the setting.
- **The allow-list holds the exact SHAs in use, not "GitHub's own actions and `astral-sh/setup-uv`" as the card
  said (WL-5 audit, medium).** GitHub resolves a SHA from any fork of a repo under the upstream name, so with
  `github_owned_allowed` and `astral-sh/setup-uv@*` (applied first) a PR bumping a pin to a fork's commit would
  pass both settings and the tests, then run in `release.yml`'s publish job and the Store job. The cost is that a
  pin bump changes the setting too (`update-deps`, `ci.md`) and a Dependabot pin PR (WL-4) fails CI until then: a
  few times a year, against a hole in the two most sensitive jobs. Each SHA was checked `identical` to its upstream
  tag with `gh api repos/<o>/<r>/compare/<tag>...<sha>` before it went in.
- **`github/dependabot-action@*` stays on the list (WL-5).** GitHub's dynamic Dependency Graph workflow
  (Dependabot's uv and pip graphs, on a push to `main` that changes `pyproject.toml` or `uv.lock`) runs it at
  `@main`; nothing documents that it is exempt from the allow-list, and losing it would silence the Dependabot
  alerts rule 9 relies on. `verified_allowed` stays off: no Marketplace action is needed.
- **SHA pinning was switched on before the Dependency Graph was seen to survive it (WL-5).** That workflow can't be
  started by hand; it runs on a push to `main` that changes a manifest (the version bump does), and it uses
  `github/dependabot-action@main`, a branch, which the setting refuses in the repo's own workflows. No source says
  whether GitHub's dynamic workflows are exempt, so this task's own push is the test: if its two Dependency Graph
  runs fail on the pin, the setting goes back off and a new entry here says so. With the exact-SHA list that would
  cost little: the list itself refuses every other ref of the four actions.
- **A test holds the allow-list word for word (`ALLOWED_ACTIONS`), as the tests can't read repo settings (WL-5).** A
  new or bumped pin then fails locally instead of at the start of a GitHub run, and an old SHA left behind fails
  too. The settings' drift is WL-136's (it reads that list with `ast`), after WL-135 builds the SessionStart check.
- **The audit's other findings became cards, not part of WL-5 (WL-5 audit).** Where WL-134's credential lives (its
  own environment, a job that installs nothing, OIDC where possible) is that card's design; private vulnerability
  reporting is WL-93, moved up before WL-134; a guard "ask" for settings writes is WL-137. Required reviewers on
  `store` were left off: the only reviewer would be the owner's account the sessions already use.
- **0.9.23 is released although the app didn't change (WL-5).** CLAUDE.md rule 8 asks for a release after every
  task, 0.9.21 and 0.9.22 had none, and the release runs `release.yml` and `store.yml` under the new settings: the
  first run of each with the allow-list and SHA pinning enforced, and the first immutable release. Its `msix`
  artifact is not submitted to the Store (nothing in the app changed).

- **The `store` job gets the build job's folder as an artifact instead of building again (WL-118).** On the 0.9.20
  release run the build took 37 s of the job's 1 min 38 s; GitHub bills each job by the started minute, so a
  `store` job that only syncs, downloads and packs (about 40 s) bills one minute, and one that builds again bills
  two. Both jobs sync from the same `uv.lock` with the same uv, so `make_msix.py`'s check that the build bundles its
  own Python still holds.
- **The identity was moved from the 0.9.20 release run's Store package, never printed (WL-118).** A scratch script
  read the three values from its `AppxManifest.xml`, checked their shape and the guard's `contains_private()` (all
  clear, with the private patterns loaded) and piped each to `gh secret set --env store`. The repository secrets
  were deleted right after, before any run used the new ones, so the next run proves the environment works rather
  than falling back to them; the artifact (kept until 2026-12-16) was the way back if it didn't.
- **The `v*` tag ruleset was done in WL-118, not left in WL-5 (WL-118 review and audit).** Both reviewers found that
  any `v*` tag passes the environment's policy and that a tag's workflow file is whatever its commit holds, so
  without it the card only moved the hole from branches to tags (medium; high once WL-134 adds a credential that
  can submit to Store players). Ruleset `release-tags`: creation, update, deletion and force-moves of `refs/tags/v*`
  only for the Repository admin role, as WL-5 described; the owner's account bypasses it, so task tags still work.
  WL-5's other settings go before WL-134 (its `depends on`); the settings-drift check is WL-135, as it is new work.
- **0.9.22 is checked with a manual Store run on its tag, not with a release (WL-118).** Nothing in the app
  changed, so a PyPI upload would be noise; `gh workflow run store.yml --ref v0.9.22` runs both jobs as a release
  would, and its package's identity is compared with 0.9.20's by a SHA-256 of the three values. Its `msix` artifact
  is not submitted.
- **Qt's files are named in `make_msix.py` (`QT_FILES`), not read from a list file or from `BUILD_FILES` (WL-129).**
  The packer can't import the tests, and the list belongs next to `QT_INSIDE`, which was checked against exactly
  these files; a test keeps the two lists equal.
- **`QT_AREA` is Qt's alone (WL-129 audit):** any `Qt6*.dll`, `PySide6/plugins/**` and `PySide6/qml/**` may hold only
  `QT_FILES`, even where another part's pattern matches (MSVC's `**/msvcp140*.dll` reaches every folder), so no
  pattern elsewhere can carry an unreviewed file past the check. It isn't widened to all of `PySide6/`: PySide6's
  own `.pyd` and MSVC files sit there. Qt code elsewhere (Qt Multimedia's FFmpeg DLLs) still stops the packer as
  unclaimed, with the general message.
- **The message for a new Qt file offers leaving it out first (WL-129):** a plugin the app doesn't need (a SQL
  driver, a multimedia backend) is better left out in `wholagged.spec` than reviewed and shipped, as WL-128 did with
  the TUIO plugin.
- **`NEVER_SHIPPED` keeps matching anywhere in the folder (WL-129).** Its reason was that Qt claimed `plugins/**`;
  that is gone, but a refused file moved into another folder is just as unwanted, and loosening a check that costs
  nothing would break rule 4.
- **No GitHub release and no Store submission for 0.9.21 (WL-129).** Only the packer's check changed: a real build
  packs into the same files with the same NOTICES.txt (checked with python.org's and uv's Python), so the Store
  package would be 0.9.17's app with a new number, and PyPI's wheel holds no `packaging/`. Tagged in git like 0.9.18.

## 2026-12-13

- **One Store link everywhere, `https://apps.microsoft.com/detail/9PLC0R4HZM6S`, no `?hl=` (WL-132).** The Store
  picks the listing language from the browser; its website has no Armenian (for `hl=hy-am` it showed English), and
  one URL keeps the translated pages' outside links identical, as `test_web.py` checks.
- **The winget line names the Store source, `-s msstore` (WL-132).** The id alone would also search winget's
  community repository; the source keeps the command to our Store product. `winget show` found it there before it
  went into the READMEs; the session didn't install it on the owner's PC.
- **The PyPI heading became "From PyPI (Windows, macOS, Linux)" (WL-132):** with the Store first, "quickest" no
  longer held, and macOS and Linux players need to see that PyPI is their way in.
- **0.9.20 is not sent to the Store (WL-132):** it changes only the READMEs, the site and the tests, so the Store
  package would be 0.9.17's app with a new number. From now on, a release that changes the app is sent to the Store
  in the same session (finish-task step 10); automating that is WL-134.
- **The review's low finding was fixed in this change, not filed (WL-132):** outside links on the site are now held
  to their exact place (`_outside_link_allowed()`); the Store entry would otherwise have added a third prefix hole.
- **The Store link goes in the privacy pages' footer (WL-132):** the card asks for the Store link on the site's
  pages, and the privacy pages are the only ones; their footer now leads with it.
- **WL-117 is done at "In certification", not at "live" (WL-117).** The card's last step was the submission;
  waiting for Microsoft is outside the session, so the follow-up (link the live page, or act on a failed
  certification) is its own card, WL-132, first in To Do.
- **No GitHub release for 0.9.19, and no README change yet.** Nothing in the package changed, so it is tagged in
  git like 0.9.18; the READMEs get the Store link once the page is live (WL-132), not a link that 404s today.
- **The feedback survey Partner Center opened after submitting was closed unanswered:** an opinion is the owner's.
- **The session filled Partner Center itself; the owner only logged in (WL-117, the owner's request).** No browser
  tool was available, so it started Edge with a separate profile and `--remote-debugging-port` (localhost) and
  drove it with Playwright over CDP. Credentials and cookies never passed through the session.
- **Revisited: the personal-information question is Yes, with the privacy URL (WL-117).** Partner Center shows
  the URL field only after Yes, and "No" would leave the listing without the policy. The app's connections do give
  the player's IP address to Valve, Cloudflare, Google and Quad9, which the policy names, so Yes is the honest
  broad reading and the safer one for certification.
- **The IARC Terms of Use are accepted by the owner, not the session.** Saving the rating needs a tick that agrees
  to IARC's terms and states the owner's age; the auto-mode check refused it as an agreement in the owner's name,
  and the session didn't work around that.
- **The runFullTrust justification was cut to 471 characters for the field's 500 (WL-117):** "wholagged is a Win32
  desktop app (Python and Qt, built with PyInstaller) packaged as MSIX, so it runs as
  Windows.FullTrustApplication, which needs runFullTrust. It diagnoses the network with Win32 APIs an app
  container lacks: ICMP echo (IcmpSendEcho, iphlpapi.dll) to the router and Valve's game relays, and the IPv4
  routing table (GetBestRoute2, GetIpForwardTable2) to find the router. No admin rights, drivers or services; it
  reads no user files and sends no user data."
- **Only the 300 × 300 app tile icon is uploaded; poster and box art are a card (WL-131).** The listing page
  calls 9:16 poster art the Windows main logo, Microsoft Learn calls it games-only; the package's logos are used
  without it, so it doesn't hold up the first submission.
- **WL-117 submits 0.9.17's package, not a new build.** 0.9.18 changed only a test and the screenshot script, so
  0.9.17's Store artifact is today's app; its run (49031651580) passed the install test. It was downloaded to
  `C:\tmp\wholagged-store\msix\` before the artifact's three days ran out, so the submission doesn't race them.
- **The app goes live as soon as it passes certification (WL-117), before 1.0.** Rule 8 is about reaching
  players; a manual hold would only add an owner step. The milestone's other cards change the app through
  ordinary Store updates.
- **The Store's *Website* is the GitHub repository, *Support contact info* its issues page (WL-117).** The
  `workers.dev` root only redirects to the privacy policy, and the README is the project's page. Support info is
  public in the Store, so never the owner's email; the privacy policy already sends questions to issues.
- **The personal-information question is answered No, with the privacy URL anyway (WL-117).** The policy says
  the app collects and sends nothing about the player; servers see the IP of any connection, which it names.
  If Partner Center sets Yes itself from the package's capabilities, it stays Yes: the URL is there either way.
- **Category Utilities + tools with no subcategory (WL-117).** Its only subcategories are Backup + manage and
  File managers; Developer tools > Networking would mislabel a players' tool.
- **The owner's guide is a private claude.ai page built from `packaging/store/` by a script, not a repo file.**
  It is one session's click-path through Partner Center, whose labels change; the texts it copies stay in the
  listings, and what the owner reports back (missing fields, the rating) goes into the rules and the listings.
- **WL-118 takes the identity from the Store package's manifest.** It holds all three values unmasked, rendered
  from today's secrets, and Partner Center's upload check confirms them, so moving the secrets needs no second
  Partner Center visit.
- **WL-130 went before WL-117, the top card.** WL-117 is done in Partner Center with the owner's login, so this
  session can't do it alone; as with WL-15 (the owner's PyPI account), it waits for the owner while the next ready
  card is done. It stays first in To Do.
- **The screenshots' texts are a readable `.txt` per image, not a hash (WL-130).** The card asked for "a small text
  fingerprint". A list of lines shows in the diff which text changed, and a failing test shows it too; the files
  are a few KB and hold only catalogue text and FakeNet's offline results.
- **The list is every text of the finished window, not only the verdict and the summaries the card named.** A
  changed row title, status word or button label leaves an old screenshot as surely. The footer's buttons are in it
  although scrolled out of view (Qt can't tell the test what is visible without fonts), so a change to them asks
  for a run that leaves the PNGs byte-identical; the version label is left out, or every release would.
- **`_texts()` is checked against the real window when the script runs and in `test_gui.py`**, since it mirrors
  `gui.py` by hand: the script stops on any visible label or button it doesn't list, or any line the window
  doesn't hold. The review showed that the script's check alone let a changed label in `gui.py` pass every test,
  so the window test (Windows, like every `test_gui.py` test until WL-92) runs the same comparison for all twelve
  screenshots.
- **The texts are Windows' on every runner: the run pins `sys.platform` to `win32`.** The Store sells the Windows
  app; today only `advice.cert_macos_python` reads the platform, and WL-40 will add more (its card now says so).
- **No GitHub release for 0.9.18.** Nothing in the package changed (a test, the screenshot script and its texts),
  so it is tagged in git like WL-116 and WL-106, which saves the release and Store workflows' minutes; 0.9.17 is
  the release of today's code.

- **The Store's app tile icon fills its 300 × 300 image like `StoreLogo` (share 1.0), not with the medium tile's
  margin (WL-121).** Microsoft Learn says the Store shows it in place of the package's image on Store pages, and the
  package's `StoreLogo` is drawn edge to edge; the plate in `wholagged.svg` keeps its own 1/16 transparent margin.
  The page names no rule on transparency or margins, so the transparent corners stay, as in every other logo.
- **"Comes from the same run" is checked by pixels, not bytes (WL-121).** No other generated file is the icon at
  300 px over the whole image, so the card's byte comparison has nothing to compare with. The test decodes the PNG
  with zlib (no Qt on the Linux runner) and checks every pixel against the SVG's geometry, skipping anti-aliased
  edges; the decoder is checked against the `.ico`'s uncompressed bitmaps. A first version probed eight points, and
  the review showed it missed a changed corner radius, stroke width or point; the whole-image check catches a
  change of 2 view units in each. It covers the window PNGs too (about 0.3 s in all), which nothing compared with
  the SVG before.
- **The upload is noted in each listing's intro, not as a `## Field`.** `test_store_listing.py` treats every
  `## ` heading as a text field to paste, and the image is a file, not text.

## 2026-12-12

- **The Store screenshots are the whole window at twice its size, 1520 × 1720 (WL-120).** Partner Center takes
  1366 × 768 or larger; the 760 × 860 window at 100 % is too small, and stretching it to a landscape 1366 × 768
  would show a layout no player sees. `QT_SCALE_FACTOR=2` draws the real one sharp, like a 200 % display, and
  meets the size either way round.
- **Four scenarios, the three blamed sides first** (provider, home network, Valve, all fine): the first image is the
  one the Store shows largest, and "whose side is it" is the app's question. The card's order put "all fine"
  third; nothing depended on it.
- **The screenshot folders are named like the listings (`en-us`, `hy-am`, `ru-ru`)**, not like the app's languages,
  so each listing file and its images pair by name, as Partner Center pairs them.
- **`run_gui()`'s font and style sheet became `gui.style_app()`**, so the screenshots can't drift from the real
  look: the first render without them showed Qt's grey default window.
- **The captions follow the window's own wording**, "most often Wi-Fi, the cable or the router" included, after
  the translator noticed the first English draft was firmer than the app (Store policy 10.1: no claim the app
  doesn't make).
- **The script reuses `tests/fakes.py`** rather than a second set of fake results: the scenarios are the ones the
  verdict tests pin, and a change to FakeNet shows up in the screenshots' next run.
- **The hooks run as `VIRTUAL_ENV= uv run --no-project --directory "${CLAUDE_PROJECT_DIR}"`.** Rebuilding the venv
  for Python 3.15.3 stopped at "Access is denied" (VS Code's Black, isort and autopep8 extensions run from
  `.venv\Scripts\python.exe`). Once the left-over launchers were moved away, uv exited 2 on the broken venv that
  VIRTUAL_ENV names, Claude Code read that as "block", and every Bash, Edit, Write and Monitor call was refused
  until the owner ran `uv sync`. Tested alternatives: `--python-preference only-system` and `--isolated` still
  fail on a broken active venv, and `--project` doesn't steer discovery under `--no-project`. Clearing VIRTUAL_ENV
  alone let a `.venv` planted in the session's folder (`c:\tmp`) run the guard, so `--directory` pins the search
  to the repo, and the guard moves to the event's `cwd` so relative paths are judged as before. The security
  audit added `--no-config` (user-level `uv.toml`) and `python -I` (`PYTHON*` variables); every hook was run with
  them before the switch.
- **A `python.exe` that exists but can't run still blocks every call.** The audit suggested ending each hook with
  `|| exit 0` and having the guard block through a JSON "deny" instead of exit 2. Not done: any uv failure would
  then switch the guard off without a word, for a state (a truncated or wrong-architecture launcher) far rarer
  than the missing one fixed here; the rules name the way out (`uv sync` from a terminal).
- **The owner's processes were left running.** Stopping VS Code's extension servers would have freed the venv at
  once, but they were not started by this session. The launchers were moved instead (a running exe can be moved on
  the same drive); doing that and `uv sync` in one command is the documented way now (`packaging.md`).
- **The guard's gaps found in review are fixed here, not filed** (rule 6): a folder that holds the repo or home,
  wildcards and brace lists, Git Bash and local UNC drive paths, `$env:` / `${env:}` variables, PowerShell's comma
  lists and a `cd` earlier in the command. A first version matched each wildcard with `fnmatch`; the audit beat it
  with `[^x]*` (bash's "not x", a literal `^` to fnmatch), `~/?*` and `/c/*/wholagged`. Now a wildcard is judged by
  the path before its first part, which blocks `rm -rf build*` in the repo root too: the guard already asks for
  exact paths, and a missed home folder costs far more than naming two folders.
- **A command's deletes are judged from every folder it may be in**, not from the last `cd`: the second audit round
  showed that following the last `cd` let through `cd /missing; rm -rf ../wholagged`, `(cd x) && …` and `cd -`,
  which HEAD blocked (rule 4). Keeping the session's folder plus every destination can only block more than HEAD.
  The price, found in the third round: `cd /c/tmp && rm -rf build*` is blocked while the session is in the repo.
  Dropping the earlier folders after a `cd` joined by `&&` to an existing folder would fix it, but needs the
  operators from `split_commands()`; no workflow here deletes that way, and the guard's message asks for the full
  path, which works. Revisit if it gets in the way.
- **The guard stops crafted commands from crashing or stalling it** (third round): brace expansion is iterative
  with a 64-word cap, the folder list keeps the newest `cd`s, and a recursive delete with more than 2000 target ×
  folder checks is blocked, since a hook that crashes or passes its 30 s timeout lets the call run.
- **Bash backslash escapes stay unmodelled** (`rm -rf \.\./wholagged`). The tokenizer keeps backslashes so that
  Windows paths survive (`C:\dev`), and telling the two apart needs the shell that runs the command; the audit
  rated it low, and a deliberate disguise has easier ways past any static check (`uv run python -c …`).
- **The `uv_build` floor stays at 0.13.12 with uv 0.13.14 installed**, for the same reason as on 2026-12-09:
  `setup-uv` 10.4.2 is still the newest and knows no later uv.
- **The dependency update and the hook fix ship together as 0.9.15**, ahead of WL-120: both are tooling, and one
  version and one release cover them.

## 2026-12-09

- **Qt Network and the TUIO touch plugin are left out of the Windows build, not named (WL-128).** WL-83 thought
  nothing linked `Qt6Network.dll`; its import names show that `plugins/generic/qtuiotouchplugin.dll` does, and only
  it. TUIO (touch input over UDP) is loaded only when asked for with `-plugin TuioTouch` or `QT_QPA_GENERIC_PLUGINS`,
  and the app never asks: leaving both out drops a way to open a network listener, 1.8 MB, and the Public Suffix
  List (MPL 2.0) and libpsl the notices would have had to name. Checked on a real build: all 33 Qt, PySide6 and
  Shiboken files load without it (the TUIO plugin put back fails with error 126), and the install test's window and
  terminal checks pass. The whole `plugins/generic/` folder goes, since Qt's other generic plugins are for Linux
  input devices and none would ever be asked for.
- **libjpeg-turbo is named for `qtiff.dll` too, and stands in Qt GUI's place on Qt's page (WL-128).** The TIFF plugin
  links Qt's bundled libjpeg-turbo for JPEG-compressed TIFFs (its CMake's `JPEG_SUPPORT`; the same messages and
  copyright string as `qjpeg.dll`). qtbase's JSON files it under `qtgui`, so it sits between HarfBuzz and LibPNG, and
  Qt Image Formats' libtiff and libwebp follow Qt GUI's list. Its JSON has no `Copyright` field but a
  `CopyrightFile`, whose 15 lines are printed; both of its `LicenseFiles` ship.
- **libjpeg-turbo's entry carries the IJG notice (WL-128).** The IJG License's condition (2), repeated in libjpeg-turbo's
  LICENSE: a product distributed as executable code must say in its documentation that it "is based in part on the
  work of the Independent JPEG Group". It goes in `Library.notice`, like FreeType's.
- **libtiff is named beyond what Qt's JSON says (WL-128 audit and review).** Qt names only libtiff's `COPYRIGHT`,
  and its `REUSE.toml` labels every file `libtiff`, but `qtiff.dll` compiles `tif_lzw.c`, whose 1985 Berkeley license
  wants its notice "duplicated in all such forms" and documentation to "acknowledge that the software was developed
  by the University of California, Berkeley", and `tif_hash_set.c` (MIT, Even Rouault). Both become parts of their
  own with a `notice` for Berkeley, as Qt splits FreeType's BDF and PCF code; the copyright lines the compiled files
  add (Pixar, Greg Ward Larson, Frank D. Cringle, Even Rouault 2022) join libtiff's. Sam Leffler's and SGI's other
  year ranges fall inside Qt's two lines, so they aren't repeated.
- **A license found only in a source comment ships as an excerpt (WL-128).** Neither text exists as a file anywhere
  in Qt; the comment's lines are the license as its authors wrote it. Only the C comment markers (` * `) are taken
  off, and `QT_TEXT_SOURCES` names the exact lines (`#L1463-L1480`), so anyone can take them again. The hash set's
  own block, not a generic `MIT.txt`: MIT asks for "this permission notice", with its holder.
- **`NEVER_SHIPPED` refuses `Qt6Network.dll` and `plugins/generic/` anywhere in the build (WL-128 audit).** Qt's part
  claims `plugins/**`, so a copy under another plugin folder would have shipped as Qt's.
- **libwebp's PATENTS file isn't shipped (WL-128).** It is Google's patent grant to users, not a condition on
  redistribution, and Qt's JSON names only `COPYING`.
- **What Qt GUI holds was read from the shipped DLLs, not assumed from Qt's defaults (WL-127).** The wheel has no
  `qtgui-config.h` or SBOM, so each library was matched against the shipped (byte-identical to the wheel's)
  `Qt6Gui.dll` and plugins: FreeType's driver names and BDF/PCF property names, `HB_SHAPER_LIST`, libpng's messages
  and `1.6.59`, MD4C's URL, the embedded `sRGB2014.icc`, AGL glyph names, the WebGradients presets, D3D12MA's and
  VMA's RTTI, the D3D12 shader's `DXBC`, `QGuiSvg::pathArc`, `disableEmojiSegmenter`, and `WTInfoW` in two platform
  plugins. Code Qt GUI always compiles (QRegion's X Server helper, the smooth scaling, the gray rasterizer, the GL
  and Vulkan function tables) counts as held.
- **Left out of Qt GUI's list (WL-127):** the Cocoa plugin, the Android style, XCB-XInput, Pixman (ARM NEON only),
  DejaVu Fonts (no fonts ship), and "Freetype 2 - zlib": Qt's CMake builds FreeType with
  `FT_CONFIG_OPTION_SYSTEM_ZLIB`, and `Qt6Gui.dll` imports `z_inflate…` from `Qt6Core.dll`, whose zlib Qt Core's
  list names already. LibJPEG-turbo stays WL-128's (`qjpeg.dll`), though Qt's page lists it under Qt GUI.
- **XSVG goes in, though Qt's page doesn't list it under Qt GUI (WL-127).** Its JSON says `QDocModule: qtsvg`, but
  the file is qtbase's `src/gui/util/qguisvg.cpp` and `QGuiSvg::pathArc` is exported from `Qt6Gui.dll`. Placed in
  the page's case-sensitive order, between "X Server helper" and "sRGB".
- **FreeType's entry carries the FTL's disclaimer and credit line (WL-127).** The FTL asks a binary distribution's
  documentation to say the software "is based in part of the work of the FreeType Team"; copyright lines don't say
  that. `Library.notice` holds it, with the credit the FTL encourages, its `<year>` set to 2026 (FreeType 2.15.0,
  whose copyright lines run to 2026). NOTICES.txt in the package is the documentation; the Store listing's license
  terms already point to the `licenses` folder, so they are unchanged. One disclaimer covers the gray rasterizer,
  which is derived from FreeType.
- **Every library keeps its own license file, even when several are MIT (WL-127):** seven MIT texts differ only in
  their copyright lines, but `qt_attribution.json` names a file for each, and WL-126's rule ships that file. The two
  OpenGL header sets share theirs (`LICENSE.KHRONOS.txt`). Wintab has none (its terms are in `wintab.h`), so it
  takes Qt's REUSE text `LicenseRef-Lcs-Telegraphics.txt`, as SHA-1 did. The emoji segmenter's Apache 2.0 is the
  apache.org copy that ships already; Qt's copy has no NOTICE file to pass on.
- **The AGLFN's label is spelled as the other BSD 3-clause entries (WL-127).** Its JSON says "BSD 3-Clause", Qt Core's
  "BSD 3-clause": the same license, so NOTICES.txt spells it one way (`BSD_3`).
- **The Wrangler update ships as its own patch, 0.9.12, ahead of WL-127.** Rule 2 puts dependencies first, and
  finish-task gives every shipped change a version; one GitHub release at the end of the session covers both tags.
  The site is redeployed with the new Wrangler although its pages didn't change (`web.md`: deploy after every
  change to `web/`), so the live site is always what the locked tool produces.
- **The `uv_build` floor stays at 0.13.12 with uv 0.13.13 installed.** The newest `setup-uv` (10.4.2) has no
  checksum for uv 0.13.13, so CI would run an older uv than the floor and the offline builds in `release.yml` and
  `store.yml` would fail. Raise it when a `setup-uv` release knows 0.13.13.

## 2026-12-06

- **WL-126 is split by file into three cards.** qtbase's and qtimageformats' `qt_attribution.json` files at v6.12.1
  list about 35 libraries a Windows build can hold, each with its own text; together far more than an `S` card. Qt
  Core's 17 come first with the mechanism (`Library`, `Component.inside`); Qt GUI and the Windows plugins are WL-127,
  the image plugins and Qt Network WL-128.
- **NOTICES.txt is UTF-8 now, without a BOM (WL-126).** Copyright lines are copied verbatim, and Qt's carry
  non-ASCII names (Keccak's "Michaël Peeters"; FreeType's and HarfBuzz's in WL-127 have more). The packaged texts
  are BOM-less UTF-8 already (`Unicode-3.0.txt` has a "©"), and Notepad opens valid BOM-less UTF-8 as UTF-8; a
  transliterated name would no longer be the notice its authors wrote.
- **Every library names a text, public-domain and CC0 code too (WL-126).** MD4 and MD5 point at `CC0-1.0.txt`
  (Qt's `LicenseId`), SHA-1 at Qt's own public-domain note. One uniform rule a test holds is worth 7 KB.
- **Qt's copyright lines are printed even where the library's license file has its own (WL-126).** Qt's
  `Copyright` field sums up every source file it ships (TinyCBOR's file says 2017, Qt 2015-2026), and zlib's file
  has no copyright line at all.
- **No versions for the libraries inside Qt (WL-126).** Nothing reads them from the binaries, some are commit
  hashes, and every Qt patch would change them; Qt's own source link (`v6.12.1`) names the exact code.
- **Apache Tika's MIME types ship with the Apache text and Qt's copyright line only (WL-126).** Qt takes only
  `tika-mimetypes.xml` and carries no Tika `NOTICE` file with it, so there is no NOTICE text to pass on.
- **Qt's list is gated by the exact Qt release, not by the minor (WL-126 audit).** Python's texts are gated by
  minor because `store.yml` takes uv's newest Python patch, and a patch gate would stop releases. Qt is pinned in
  `uv.lock` and synced `--locked`, so only `update-deps` moves it: an exact gate never stops a release by surprise
  and turns its manual patch comparison into a hard stop.
- **Build paths must be printable ASCII (WL-126 audit).** NOTICES.txt lists every path of the build folder, and
  since it is UTF-8 a bidi control in a planted file name would reach it. All 68 real paths are ASCII, so
  `check_app` refuses any other, and the finished text goes through `not_text()` too.
- **Shared licenses ship once, by SPDX id (WL-126).** BLAKE2's own `COPYING` (CC0 and Apache together) and Keccak's
  `CC0_LICENSE` say what `CC0-1.0.txt` and `Apache-2.0.txt` say, so those two are named instead; Apache 2.0 stays
  apache.org's copy (with its appendix), which already ships. The UCD's license is printed by its SPDX id
  (`Unicode-3.0`, the text shipped), not Qt's older label "Unicode License Agreement - Data Files and Software
  (2016)".
- **Three Qt Core entries are left out (WL-126):** forkfd (Unix only), QEventDispatcher on macOS, and tl::expected,
  a private header that only Qt's Android and HarmonyOS code uses (GitHub code search of qt/qtbase).
- **WL-124 is split: Python's and PyInstaller's texts now, Qt's third-party code as WL-126.** The PySide6 wheels'
  SBOMs cover PySide6 only and point at Qt's own (qtbase, qtsvg…), which aren't shipped, so Qt's list and texts
  need their own research in Qt's source; both together are more than an `S` card.
- **Python's third-party texts are whole published documents, not excerpts (WL-124).** CPython's `license.rst` is
  committed whole (it also covers code this build doesn't ship, such as the W3C test suite), and python.org's
  Windows section whole, Tcl/Tk included although tkinter isn't bundled. A whole document is verbatim by
  construction and pinned by one hash; cutting it up would make every cut a judgement call.
- **`Python-Windows.txt` comes from the python.org installer on the build PC (WL-124).** python.org publishes that
  text only inside its Windows installer: CPython's `PCbuild/regen.targets` (`_LicenseSources`) joins `LICENSE`,
  `PC/crtlicense.txt` and the bzip2, libffi, zstd, OpenSSL and Tcl/Tk license files into the build's `LICENSE.txt`.
  The installed 3.15.2 is the official one (Authenticode-signed by the PSF), and the section applies to uv's build
  too, which links the same libraries with the same toolchain. Only its mixed CRLF/LF line ends were normalised.
  Without a python.org install, the same text can be rebuilt from those files at the tag.
- **HACL\* gets its own text (WL-124 review).** Python's hashlib (SHA-2, SHA-3, BLAKE2, MD5) is HACL\* code compiled
  into `python3XX.dll`, MIT-licensed, but CPython's `license.rst` has no section for it. `HACL.txt` is hacl-star's
  `dist/LICENSE.txt` at the revision `Modules/_hacl/refresh.sh` pins for the tag, byte for byte the header of the
  vendored files.
- **The Store listing's license terms now name PyInstaller (WL-124 review).** Its bootloader and run-time hooks are
  in both programs; the rule that a bundled part under its own license is named there had missed it since WL-119.
- **No separate texts for xz, the GPL v2 or Microsoft's own terms (WL-124).** xz 5.6 and later (liblzma in
  `_lzma.pyd`) is 0BSD, which asks for no notice; PyInstaller's Bootloader Exception lets the programs ship under
  any terms; Microsoft's redistribution conditions are in `Python-Windows.txt`, which the MSVC runtime's entry names.
- **The Python texts are gated by minor, not by patch (WL-124 audit).** The audit suggested pinning 3.15.2 exactly,
  since a patch can change the Windows tail's library versions. But `store.yml` takes uv's newest 3.15, so a patch
  pin would stop the release's Store build the day a new patch appears, before any session could act. Instead
  `update-deps` compares the texts of each new patch with the pinned hashes.
- **OpenSSL's copyright line has no years (WL-124).** Its DLL says "Copyright 1998-2026 The OpenSSL Authors. All
  rights reserved."; years pinned in the repo would go stale with each OpenSSL update, and Apache 2.0 asks for the
  license text with a binary, not a dated line.
- **`NOTICES.txt` is English only (WL-125).** Rule 14 asks for three languages in what the user sees, but this is a
  legal notice next to license texts that exist only in English (the GNU texts may not be changed, translations of
  them aren't official), and license names, versions and URLs read the same in every language. The Store listing's
  license terms, which every customer sees, stay translated.
- **A file may belong to several parts in `NOTICES.txt` (WL-125).** The card said "attributed to one", but the two
  programs are PyInstaller's bootloader with wholagged's code and modules from Python, PySide6 and Shiboken attached
  (`pyi-archive_viewer`): naming one owner would hide four licenses. Every other file has exactly one owner, which
  `test_msix.py` checks.
- **Versions come from the shipped files where they carry one, else from the packing environment (WL-125).** Qt,
  OpenSSL and the MSVC runtime have version resources in their DLLs; PySide6's and Shiboken's DLLs and the programs'
  bootloader don't, so their versions come from `importlib.metadata` where `uv run` packs (the build's own
  environment in `store.yml`), checked against the shipped Qt. libffi's DLL carries no version at all, so the notice
  says "the version Python X ships" rather than guess.
- **The relink instructions say to copy the program folder, not to unpack the `.msix` (WL-125).** A Store customer
  never gets the `.msix` file, but can copy the installed folder; a copied layout folder runs `wholagged-cli.exe`
  (checked from a path with a space).
- **The Microsoft Visual C++ runtime is named although its license needs no notice (WL-125).** The DLLs are
  Distributable Code under the Visual Studio license terms; naming them keeps the rule that every file has an owner.
- **CI's packaging path was reproduced locally, not with a dispatched `store.yml` run (WL-125 audit).** The audit
  found that uv's managed Python names OpenSSL `libcrypto-3-x64.dll`, which the first version of `COMPONENTS`
  didn't claim, so the release's Store build would have stopped. Building and packing with uv's Python in a scratch
  environment showed the whole difference (two file names) and proved the fix at no Actions minutes (rule 11).
- **The relink paragraph names both routes LGPL v3 §4(d) allows (WL-125 review).** Qt's, PySide6's and Shiboken's
  libraries are separate files a user can replace in a copy of the program folder, but PyInstaller puts PySide6's
  and Shiboken's Python modules inside the programs; for those, the notice points to rebuilding from wholagged's
  public source with its spec. Collecting them as loose files instead would add file types and size for no user.
- **The raw U+FFFD in `make_msix.py`'s `NOT_TEXT` (v0.9.8) was a bug, fixed in WL-125 rather than filed.** It
  behaved the same as the escape, but it was an invisible character in public source, which the tests rule forbids.

- **WL-123 is split: the license texts now (WL-123), the per-file attribution in `NOTICES.txt` later (WL-125).**
  The texts are one piece of work; attributing every file of the build (and stopping on an unattributed one) is
  another, and both together are more than an `S` card. WL-124 now depends on WL-125, WL-117 on all three.
- **The package's `licenses/` names: `wholagged.txt`, `Python.txt`, `LGPL-3.0.txt`, `GPL-3.0.txt` (WL-123).**
  `.txt` so a double-click opens Notepad; a component's own license under the component's name, a shared license
  under its SPDX id. `NOTICES.txt` (WL-125) will join them, so the About dialog (WL-75) opens one folder.
- **The GNU texts are gnu.org's current copies, not Git for Windows' `COPYING3` (WL-123).** Both were compared: the
  GPL differs only in four links gnu.org has since updated (`https://`, and one page moved from `/philosophy/` to
  `/licenses/`). Taking both texts from one source keeps them consistent; the LGPL was read in full, both are plain
  ASCII, and their SHA-256 is pinned in `make_msix.py` (checked when packing) and in `test_msix.py`.
- **uv's managed Python was checked locally instead of an extra `store.yml` run before the release (WL-123
  review).** Both reviewers asked to prove the CI path before tagging, because a Store build that fails after the
  release needs a new version. Installed into the scratchpad (`--no-bin --no-registry`), uv's 3.15.2 has
  `LICENSE.txt` (23,601 bytes, passing the new checks) and `python315.dll` at the root of its `base_prefix`, and
  loads that DLL: the same facts `python_license()` relies on, at no Actions minutes (rule 11). The release's own
  `store.yml` run is the end-to-end proof.
- **`Python.txt` is checked for shape, not pinned (WL-123 audit).** Its bytes differ by Python build and release;
  a size limit, the PSF heading and no control characters catch a wrong or tampered file without a pin to update
  on every Python upgrade.
- **The Python text is the packing Python's `LICENSE.txt`, after checking its DLL is the bundled one (WL-123).**
  PyInstaller copies `python3XX.dll` unchanged from the Python it runs on (a real build's was byte-identical), and
  `uv run` packs from the same venv. python.org's and uv's managed Python ship different license files, so a byte
  comparison of the DLL is what proves the text belongs to the build; a mismatch stops the build instead.

- **The missing license texts in the Windows build are two P1 cards, WL-123 and WL-124, not a same-session fix
  (WL-119 audit).** Rule 6 says a bug is fixed in the session that finds it. This is missing work rather than a
  regression: the build never carried notices, and a correct fix needs verbatim texts for about twenty components
  inside Python's and Qt's binaries, which is more than an `S` card. Nothing reaches Store users before it:
  WL-117, the first submission, now depends on both, and PyPI installs PySide6 with its own metadata. The owner
  can overrule this by asking for it now. This revises the two WL-119 entries below that put the fix in this session.
- **WL-85 is split into WL-119 (texts), WL-120 (screenshots) and WL-121 (the Store logo).** Texts in three
  languages with a test, a screenshot script and a logo are more than one `S` card.
- **The Store logo is a 300 × 300 app tile icon, not box art (WL-119).** The card asked for "1:1 box art", but
  Microsoft Learn's *Screenshots and images* page says box art and poster art are for games and "do not apply to
  apps"; for an app it "strongly recommends" the 1:1 app tile icon, which replaces the package's icon on Store pages.
- **The listing is one Markdown file per manifest language, not Partner Center's CSV import (WL-119).** The import
  needs a template exported from Partner Center, whose rows and ids aren't documented, and in WL-117 the owner is
  in Partner Center anyway. A ```` ```text ```` block per field keeps the exact text and gives GitHub's copy
  button; file names are the manifest's `<Resource Language>` codes, the languages Partner Center asks for.
- **No Dota 2, Steam or Valve in the search terms (WL-119).** Store policy 10.1.3 forbids other products' titles
  there. The description names them for what the app checks, with the trademark line, as the README does.
- **The stricter limits where the current docs give none (WL-119).** Search terms 30 characters and 21 words in
  all, copyright 200 characters: Partner Center's older documentation; the current pages state only "seven terms".
  Staying under the stricter reading costs nothing.
- **"What's new" and "Developed by" stay empty (WL-119).** Microsoft Learn says to leave "What's new" blank on the
  first submission, and "Published by" shows the publisher display name anyway. The copyright line is the
  LICENSE's Required Notice, which is already public; no other personal detail goes into the listing.
- **The license terms carry LICENSE's "as is" clause and name the bundled licenses (WL-119 audit).** Partner
  Center's field may be the only license text a Store customer sees, and the Windows build bundles Python (PSF)
  and Qt / PySide6 (LGPL v3). No URL to the license: the field is plain text like the rest, and the package itself
  is to carry the texts (the next fix in this session).
- **No release for WL-119.** Nothing in the package changed; 0.9.7 is tagged in git like other doc-only tasks
  (WL-116). The license texts the package must carry (WL-119 audit) change the package, so that fix gets its own
  version and release, and WL-117 submits a package that has them.
- **The install test runs on every Store run, releases included, not only by hand (WL-115).** The card said
  `workflow_dispatch` only, for the budget, but it measured about 20 s (3 s to pack, 17 s to install and run).
  On every release, each Store package that ships comes from a build that was installed and started, instead
  of relying on someone to run it by hand after a PyInstaller or Qt update.
- **Steps in the one Store job, not a job of its own (WL-115).** The test package is packed from the same
  PyInstaller folder seconds after the Store one, with no artifact passed between runners and no second
  runner to start. The installed package runs from its own folder, so what else the build left on the runner
  doesn't help it start.
- **A manual run from a branch builds and install-tests, without the Store identity (WL-115).** This revises
  "a run from `main` stops" (WL-83 audit): the Store identity and the upload still need the version's release
  tag, so no Store package of unreleased code exists, but a packaging change can now be tried in CI from a
  branch, without spending a release tag or running push CI.
- **The Start menu path is `IApplicationActivationManager` (WL-115).** It is what `shell:AppsFolder` and the
  Start menu use, it passes arguments (`--lang xx`) and it returns the process id, which UI Automation and the
  exit code need. The window and the box start in the user's normal environment, as a player's would:
  activation doesn't take the caller's. So "no Python on PATH" is checked twice more by hand: the terminal
  program through its alias, and the installed `wholagged.exe` started directly with the cleared environment,
  which shows that Qt (never loaded by the terminal program) needs nothing from PATH either (review finding).
- **The terminal program runs through `cmd.exe /d /c`, with a cleared environment (WL-115).** A player types
  `wholagged-cli` in a terminal, which finds the alias on PATH; output read from cmd's pipes shows it printed
  into that terminal, not a console of its own. PATH holds only System32, Windows and the alias folder.
- **The Store package is uploaded last, after the install test (WL-115 audit).** A release whose install test
  fails leaves no artifact to submit, instead of a downloadable package next to a red check. The installed
  test app runs from its own folder and never touches the Store package's folder.
- **The install test refuses to install outside a GitHub-hosted runner (WL-115 audit).** Its signing key and
  the machine-wide trust stay for a day; on a PC or a self-hosted runner, any program of that user could sign
  a package the machine accepts. The check reads `GITHUB_ACTIONS` and `RUNNER_ENVIRONMENT`; dot-sourcing it
  for the local window checks installs nothing.
- **Windows PowerShell 5.1 for the install test (WL-115).** It has the Appx cmdlets and UI Automation
  built in; PowerShell 7 reaches Appx only through a compatibility session. The same 5.1 is on the owner's PC,
  so the window checks were tried there on an unpacked build first.

- **The Store package gets its own workflow, `store.yml`, not a job in `release.yml` (WL-83).** Both run on
  `release: published` and by hand. Apart, PyPI's dry run (`gh workflow run release.yml`) stays a one-minute
  Linux job, a failed Windows build never turns the PyPI release red, and the workflow PyPI trusts for
  publishing never holds the Store secrets. WL-115's install test can join `store.yml` as a manual-only job.
- **The built folder is checked by `make_msix.py`, not by a separate workflow step (WL-83).** The folder is
  walked once, the same checks run in CI and on a local pack, and they are tested offline with a fake folder.
  `NEVER_SHIPPED` matches anywhere in the folder, stricter than the spec's filters, which match PyInstaller's
  destinations; a test keeps every `LEFT_OUT_*` entry of the spec covered.
- **The size budget is 80 MiB (WL-83).** The real build is 70.7 MiB in 68 files (PySide6 6.12): room for Qt
  patch releases, but Qt's software OpenGL (19.7 MB) or a new Qt module would cross it.
- **The artifact may carry the Store identity (WL-83).** A public repository's artifacts can be downloaded by
  any signed-in GitHub user for its 3 days. The manifest holds the package name, the publisher `CN=…` and the
  display name, which the Store page and the Store's own package show to everyone once the app is out; the
  logs still mask all three. Not uploaded as a release asset, so it never stays public for good.
- **The runner uses uv's Python, not `actions/setup-python` (WL-83).** uv installs the `.python-version`
  Python checksum-verified, as `release.yml` does, with no extra action to pin. `--managed-python` keeps it so
  once the runner image ships a 3.15 of its own (uv would otherwise prefer that one; review finding).
  PyInstaller's `foreign()` check accepts only files from that Python, the venv and PyInstaller's own folder.
- **A Store package is only ever built from a release tag (WL-83 audit).** Manual runs too must name the tag
  (`--ref vX.Y.Z`); a run from `main` stops at the first step. Otherwise a package of unreleased code would
  carry the real Store identity and the next version number, and could be submitted by mistake. The cost: the
  workflow's first real run is the 0.9.5 release itself, not a dry run from `main`.
- **The project is installed `--offline`, after its locked dependencies (WL-83 audit).** Like `release.yml`'s
  `uv build --offline`: once uv outgrows the `[build-system]` range, an online sync would download an
  unlocked `uv_build` into the job that makes the Store package.
- **The Store secrets stay repository secrets for now; a `v*`-only environment is WL-118 (WL-83 audit).** GitHub
  never returns a secret's value, so moving them needs Partner Center again; WL-117 is the owner's next Partner
  Center session. Until then only writers (the owner) can dispatch a branch, and the values go public at launch.
- **The workflow tests read YAML as text (WL-83).** The standard library has no YAML parser and the rules
  checked are line-level (pins, `${{ }}` in scripts, secrets in `env:`); a YAML dependency isn't worth it.

## 2026-12-05

- **All three Store identity values are repository secrets, not `vars` (WL-116).** The publisher `CN=…` alone
  would be harmless as a variable, but the package name and the display name carry the account's name, and
  one kind of storage keeps WL-83's workflow simple. Secrets are masked in the public logs. The names are
  `STORE_IDENTITY_NAME`, `STORE_PUBLISHER` and `STORE_PUBLISHER_DISPLAY_NAME`, after `make_msix.py`'s options.
- **The Store product is an *MSIX or PWA app*, not a game (WL-116).** wholagged is a network utility; Partner
  Center's game types add Xbox and game-rating steps it doesn't need. The owner reserved it that way.
- **The values were checked before storing (WL-116).** `make_msix.py`'s `manifest()` rendered them into a
  manifest that parses, with a valid package name; packing with makeappx is WL-83's job.
- **No release for WL-116 (WL-116).** Nothing in the package changed; 0.9.4 is tagged in git like other
  doc-only tasks (WL-106), and the next code release uploads it.
- **The first Store submission is its own card, WL-117.** Reserving the name was the owner's part; pricing,
  the age rating, the package and the listings come after WL-83, WL-85 and WL-115.

## 2026-12-04

- **The website stays on its free `workers.dev` address; a custom domain comes later (the owner's
  decision).** The owner confirmed it after WL-84: the Store listing and the READMEs use
  `https://wholagged.cholakhyanerik.workers.dev/privacy/`. A domain is a "Later" item on the board, and
  moving to it is a DNS change plus a redirect.
- **WL-82 is split: the package is built and validated here, installing it is WL-115 (WL-82).** Installing
  an MSIX needs its signing certificate trusted machine-wide, and an unsigned package with programs needs
  admin too; this session has neither admin rights nor a Python-free account. A throwaway certificate in
  `CurrentUser\TrustedPeople` was tried and refused (`0x800B0109`), then removed. A hosted Windows runner is
  admin and throwaway, so the install test runs there after WL-83 builds the package in CI.
- **The manifest asks for `runFullTrust` as well as `internetClient` (WL-82).** The card said "only
  internetClient", but every packaged Win32 program (`EntryPoint="Windows.FullTrustApplication"`) must declare
  `runFullTrust`; the Store accepts it for desktop apps. Nothing else is asked for, and `test_msix.py` pins it.
  Running the app in an AppContainer instead (Win32 app isolation) would cut off `IcmpSendEcho` and the
  routing table, which the checks need.
- **The Store identity is passed when packing, never committed (WL-82).** Partner Center assigns the package
  name and publisher, and the publisher display name is the account's name, which can be the owner's (rule 9).
  Without them `make_msix.py` uses a test identity that can never collide with the Store's.
- **The package's description is `app.subtitle`, in the three languages (WL-82).** The window already shows
  that sentence and it is translated; reusing it keeps rule 14 without new strings. It reaches the package
  through per-language `.resw` files in `resources.pri`.
- **MinVersion is Windows 10 1809 (10.0.17763.0) (WL-82).** Qt 6 (PySide6 6.12) supports Windows 10 1809 and
  later, and 1809 is the first version with full MSIX support, so an older Windows couldn't run the app anyway.
  (The manifest's alias and transparent tiles alone would work from 1607.)
- **`make_msix.py` refuses rather than guesses (WL-82 review and audit).** A half-given Store identity, an
  `--out` inside the repo or overlapping `--app`, a non-empty `--out` it didn't make, a link or an unexpected
  file type in the build folder, or a non-x64 program each stop the build with a message. Each would otherwise
  fail late (at Partner Center, at launch) or ship something it shouldn't in a public package.
- **The website deploys with Wrangler, pinned in `web/package.json`, not with `cf` (WL-84).** Cloudflare
  recommends its newer `cf` CLI for new projects, but `cf` is still in beta, keeps its own login and can't sign
  in from an unattended session, while Wrangler already has the owner's saved login and refreshes it by
  itself. Wrangler is pinned exactly with a lockfile, installed with `npm ci --ignore-scripts` (a static
  deploy needs no install scripts), and sends no telemetry from this project (`send_metrics: false`).
  Revisit when `cf` is stable and an API token is set up for it.
- **A static-assets-only Worker on its `workers.dev` address, for now (WL-84).** No Worker script means
  `_headers` covers every response and there is no code to secure; no custom domain exists yet, and buying one
  is the owner's call (a cost). The Store listing needs a URL that works, which `workers.dev` gives. Moving to
  a custom domain later is a DNS change plus a redirect.
- **URLs: `/privacy/` in English, `/hy/privacy/` and `/ru/privacy/` (WL-84).** Partner Center takes one
  privacy URL for the app, so it gets the English page, and every page has the language bar. The language
  prefix leaves room for later pages in all three languages. `/`, `/hy` and `/ru` redirect with 302 (not 301),
  so their target can change later without fighting browsers' cached redirects.
- **The CSP is `default-src 'none'` with only `style-src 'self'` and `img-src 'self'` (WL-84).** The pages need
  nothing else; no script can run even if one were injected, and `test_web.py` keeps pages free of inline
  styles, scripts and other origins so the policy never needs loosening.
- **The privacy policy describes the code as it is, and changes before the code does (WL-84).** It names each
  host the app contacts, what the report holds (date, time zone, OS) and that nothing is stored. The
  `translator` subagent checked the draft against `checks.py`, `report.py` and `gui.py` and found the gaps
  (a fallback Steam host, the report's time zone, a claim about stored settings that WL-33 hasn't made true
  yet); the English was fixed first. WL-33's card now includes updating the policy.
- **The website deploys with `node node_modules/wrangler/bin/wrangler.js deploy`, never `npx` (WL-84 audit).**
  `npx --no-install` still falls back to a global, cached or `C:\node_modules` Wrangler, which would run with
  the owner's Cloudflare login; the path runs only the locked file. `package.json` has no `npm run` scripts, so
  there is one way to deploy. Making the guard enforce it is WL-114.
- **Web pages are checked by allow-lists, and their prose isn't read for commands (WL-84 review and audit).**
  `test_web.py` lists the tags a page may use and the outside sites it may link to, so a new tag or site is a
  reviewed change. Commands go only in code elements, which `test_docs.py` reads (fail-closed on unclosed or
  sloppy markup); prose isn't read, as in the READMEs, where reading it would flag words like "git" in text.
- **HSTS keeps `includeSubDomains`, without `preload` (WL-84 audit).** On the `workers.dev` address it covers
  only subdomains that don't exist. Revisit with a custom domain.
- **The policy's contact is GitHub issues, with a warning that they are public (WL-84).** Rule 9 keeps the
  owner's email and other details out of the repo; GitHub is the project's public channel already.

- **`README.md`'s language bar links to GitHub's full URLs; the translations link relatively (WL-35).**
  `README.md` is also wholagged's PyPI page, where `README.hy.md` / `README.ru.md` are not files, so a relative
  link there was a 404 for exactly the reader looking for another language. The full URL works on both sites.
  The other relative links in `README.md` (LICENSE, TASKS.md, `verdict.py`) stay as they are: they are for
  contributors, who read the README on GitHub.
- **The anchor check models GitHub's slugs, not every Markdown form (WL-35).** `_anchors()` in
  `tests/test_docs.py` reads plain ATX headings and skips fenced code, which is all the READMEs use; its
  results were checked against GitHub's Markdown API for Armenian, Cyrillic, punctuation and repeated
  headings. A heading with inline Markdown or an emoji would need more; the rule in `docs.md` keeps headings
  plain.
- **`README.ru.md` follows the Russian UI's words** (the `translator` subagent): «Копировать отчёт»,
  «Пропущено», «вывод» for the verdict, «файрвол» as the general word and «брандмауэр Windows» for Windows'
  own, informal «ты» like the app.

## 2026-12-03

- **The window shows every result and the verdict through `render()`, always (WL-32).** This revisits the
  2026-11-25 entry, which planned to render only when the run's language differs from the current one. Always
  rendering is one dict lookup and a format per text (seven rows, one verdict), and it covers the case that
  entry named: a result made in the old language that reaches the window after a switch (`check_done` is
  queued). There is no language comparison to get wrong.
- **The window's state decides its labels, not the label last set (WL-32).** `MainWindow` keeps `running`,
  `current` (the check running now) and `verdict`; a row keeps its `result`, the verdict card its `verdict`.
  `retranslate()` sets every text again from them, and the normal flow calls the same code, so a run and a
  switch can't disagree. `running` is the window's own flag: `all_done` arrives while the worker thread may
  still be finishing, so `isRunning()` can't say whether a run is shown as done.
- **"Copied ✓" is timed by one `QTimer` of the window instead of a `QTimer.singleShot` per click (WL-32).**
  A switch during the 1.6 s must show the ✓ in the new language, so the window has to know whether it is in
  that period (`isActive()`). It also fixes a second copy within the 1.6 s: the first click's timer used to
  bring the label back early.
- **The language buttons' names live in `locales/__init__.py`, not in the catalogues (WL-32).** Each language
  is written in itself (ՀԱՅ / РУС / ENG, and Հայերեն / Русский / English for screen readers), the same in
  every language, so a player finds theirs whatever is shown. As catalogue keys they would need three equal
  copies or loading every catalogue at start; `locales/` is the one package folder allowed Armenian letters.
- **The checked language has the accent border; the run button keeps the first focus (WL-32).** No new
  colour (`.claude/rules/gui.md`), and the switcher, now first in the tab order, doesn't take Space / Enter
  from the one big action.
- **The report follows the switch in the same task, so WL-34 is done and deleted (WL-32).** Without it, a
  run copied after a switch would put the new language's labels around the run's old words. WL-34's title
  also named "language in the header": it had no criterion, and the report's words already show its
  language, so the header (the provider reads it: rule 4) stays as it is.
- **`tests/test_gui.py` runs on Windows only for now (WL-32).** On the Linux runner Qt's system libraries are
  missing, and a Qt that can't load its platform may abort the whole pytest process instead of raising
  `ImportError`. WL-92 now holds the Linux part.
- **The app icon is a white "w" drawn like a ping graph, on the accent `#c8402e` (WL-76).** Three drafts
  were rendered from 256 down to 16 px: a plain bold "w", a "w" whose last stroke shoots up like a lag spike,
  and a flat line with a "w"-shaped dip (a pulse). The spike version reads as a check mark ("all fine"), and
  the pulse is the usual health-app sign and thin at 16 px. The plain "w" stays legible at 16 px, is the
  product's initial, and its zigzag still looks like a latency graph. Rounded-square plate, 1/16 margin.
- **One SVG is the source; a Qt script renders every file, and the files are committed (WL-76).** The window
  needs PNGs at run time and PyInstaller needs an `.ico` at build time, so neither can be made on the fly
  without adding Pillow or a build step. QtSvg is already in `pyside6-essentials`. Qt's own ICO writer saves
  one image per file, so `make_icons.py` writes the multi-size container itself (stdlib `struct`).
- **The `.ico` holds bitmaps below 256 px and a PNG at 256 (WL-76),** as Windows' own icons do: older tools and
  icon APIs expect bitmaps for the small sizes, and a 256 px bitmap would add about 260 KB.
- **The window reads PNGs, not the `.ico` (WL-76).** PNG is built into QtGui; ICO needs Qt's `qico` image
  plugin, which a trimmed build could lose without any error. The size comes from the file name: Qt only
  checks each file's format at start (about 8 ms for all nine, cold) and decodes a size when it is drawn.
- **The `.ico`'s bitmaps carry a real AND mask (WL-76 review),** set where a pixel is fully transparent.
  Windows draws by the alpha, but code that draws by the mask (16-bit colour over RDP, old image lists)
  would show the rounded corners as black squares with an empty one.
- **The Windows build leaves out `PySide6.QtNetwork` (found during WL-76).** The build failed from Git Bash:
  QtNetwork's `tls` plugins made PyInstaller search PATH for Qt's OpenSSL DLLs, and Git Bash's PATH has
  Git's, which `foreign()` rightly refused. The app never uses QtNetwork (its HTTPS is Python's `ssl`), so
  excluding it fixes the build from any shell and drops 0.7 MB of plugins. A bug, so fixed in the session
  (rule 6), not filed.
- **The version resource has the product name, the program's own name and `__version__`, nothing else
  (WL-76).** Task Manager shows `FileDescription`, so it is the program's name (`wholagged` /
  `wholagged-cli`): names, so the table is language-neutral and needs no translation. No `CompanyName` or
  `LegalCopyright`: the card asks for neither, and the owner's business details stay out of the build
  (rule 9).
- **An explicit AppUserModelID only when not frozen (WL-76).** Started with uvx, the process is python.exe,
  and Windows shows Python's icon on the taskbar and groups the window with other Python programs; an ID of
  its own fixes both. In the MSIX the package assigns the app its ID, and another one would part the
  window's taskbar button from its Start menu entry, so the frozen build doesn't set one.
- **The MSIX logos are made now, with MRT names (WL-76).** The card asks for Store sizes, and the MSIX tools
  resolve `scale-` / `targetsize-` names through `resources.pri`, which is the standard layout; WL-82 runs
  `makepri`. Only scale 100 and 200 (the rest are scaled from them) and targetsize 16/24/32/48/256, plus
  the same targetsizes as `altform-unplated` (the taskbar and title bar take those; without them Windows 10
  draws the icon small on a backplate). The Windows 10 medium tile gets the icon at two thirds of its size,
  the others fill the image. A Store-listing
  box art waits for WL-85, which knows what Partner Center asks for.

- **Claude publishes the release after every task (the owner's decision).** This revisits the entry below
  that kept "give the owner the command". The owner added the allow rules `Bash(gh release create *)` and
  `PowerShell(gh release create *)` and asked for the project rule: CLAUDE.md rule 8, `finish-task` step 10
  and `.claude/rules/packaging.md` now say so. A release is one short `release.yml` run (about 30 s), and
  when two tasks ship in one session, one release of the last tag covers both.

- **0.7.1 is on PyPI.** This revisits the entry below that left 0.7.0's release to the owner. The owner
  asked Claude in the chat to run `gh release create` itself; the classifier let it through on that
  request, `release.yml` uploaded both packages, and PyPI shows 0.7.1 for `wholagged` and
  `dota-netcheck`. 0.7.0 stays a tag without a release: 0.7.1 includes it, and one release is one Actions
  run. The standing rule (`.claude/rules/packaging.md`: give the owner the command) is unchanged: the
  classifier refused Claude rewriting it, and an allow rule for releases is the owner's to add.

- **The Windows build has two programs in one folder: `wholagged.exe` (windowed) and `wholagged-cli.exe`
  (console) (WL-81).** A windowed exe can't print to the terminal it was started from (cmd and PowerShell
  don't wait for it, so attaching to their console mixes its output with the prompt), and a console exe
  opens a black window behind the app when started from the Start menu. Two programs is what Python itself
  does (`python.exe` / `pythonw.exe`). Both share one Analysis, so the second costs only its 2.5 MB exe. The
  console one runs the CLI because of its name (`entry.py`), so there is still one `main()`.
- **The windowed exe answers `--cli` with a message box naming `wholagged-cli.exe` (WL-81).** Without it,
  `wholagged.exe --cli` ran the checks and printed into nothing. A usage error, exit code 2, like a wrong
  `--lang`.
- **"Works on a clean Windows user account" was checked without creating one (WL-81).** Making an account
  needs admin rights and changes the owner's PC. Instead: the build was copied to a folder with a space in
  its path, and both exes ran with a cleared environment (only `System32` on `PATH`, no uv, Python or
  venv), from an empty working folder. The CLI ran all checks, the window opened in about 0.5 s and closed
  with exit code 0, and both message boxes were read through UI Automation. The MSVC runtime and
  `python315.dll` ship inside the folder, so it needs nothing installed. A real clean machine is WL-82's
  MSIX test.
- **The build is 74.3 MB with the two leave-outs, 68 s on this PC (WL-81)**, under WL-80's estimate of 78
  MB. The leave-outs are matched by the file's place in the build (`wanted()` in the spec), not by hook
  options. `test_windows_build.py` pins the spec, not the built folder: a new PyInstaller or Qt that moves
  or renames those files would bring them back unnoticed, so WL-83's release build checks the result.
- **The build ships only files from the Python install, the venv and PyInstaller's work folder, and no
  app-local UCRT (WL-81 security audit).** PyInstaller fills gaps from folders on the builder's PATH: here
  `ucrtbase.dll` and 39 `api-ms-win-*.dll` came from the Windows Performance Toolkit. Harmless today (signed,
  and Windows 10/11 always load their own), but what ships must not depend on a PATH that has 17 folders
  the user can write to. The spec leaves the UCRT out and stops the build on any other file from outside
  (`foreign()`). Leaving the UCRT out saves 2.1 MB: the folder is 72.4 MB.
- **`--cli` without a console names `wholagged-cli.exe` only in the frozen windowed build (WL-81 review).**
  Under pythonw that file doesn't exist, and `wholagged-cli.exe` started detached is the terminal program
  itself: both run the checks as before. A wrong `--lang` gets the message box in any program without a
  console, and if PySide6 isn't installed it still exits 2 quietly, as before.

- **Any router warning explains any relay warning (WL-52).** Loss at the router with jitter on the relays
  still points home: Wi-Fi trouble shows as loss in one series and jitter in another, and 10 router pings
  are too few to match the kinds one by one.
- **Only a perfect router clears the home network (WL-52).** "Provider" needs the router OK *and* every
  reply back. 10 pings hide a few percent of Wi-Fi loss (at 8 % loss, 0–1 of 10 are lost 81 % of the time),
  so one lost reply gives the old "connection quality" verdict instead of blaming the provider. Even 10 of
  10 come back 43 % of the time at 8 % loss, so that verdict asks for a cable test before the call to the
  provider (`advice.wifi_try_cable`, in place of the gaming VPN tip).
- **Packet loss past a clean router is the provider's only from about 21 % (WL-52 review).** At the relays'
  7 % (their threshold), 10 clean router pings still happen half the time, and the router is pinged seconds
  before the relays. So a clean router clears the home network of a loss only when 10 clean replies would be
  under a 10 % chance at that loss (`CLEAN_ROUTER_MAX_CHANCE`); below it, the old "connection quality"
  verdict. Ping and jitter past a clean router need no such bar: every reply measures them.
- **No router and no internet names every cause (WL-52 review).** `no_gateway` is also a PC that dials
  PPPoE itself, a USB modem or Windows' built-in VPN, so "your computer isn't connected" would be false for
  them when the provider is down. The headline says "no router and no internet: check your connection", and
  the advice covers the dial-up link and a VPN. Telling them apart in `gateway.py` is WL-111.
- **Every "provider" verdict past the first hop also names a VPN, and closes downloads first (WL-52
  review).** The router check finds the real router under a WireGuard tunnel, so a dead or slow VPN looks
  like the provider. A computer on a public first hop sits right on the provider's line, where its own
  downloads cause the same lag.
- **No internet with a lossy router gives the old verdict, not "provider" (WL-52).** Heavy Wi-Fi loss can
  fail the TCP probes by itself. A router that answers slowly or unevenly but without loss still gives
  "provider": TCP works through that.
- **A private next hop is always worded "home network, or the provider's first hop" (WL-52).** The card
  asked for that wording "unless the relays prove the rest of the route clean", but nothing past the first
  hop tells who owns it, so the hedge stays. WL-110 (Wi-Fi vs cable) is what can firm it up.
- **Only the router warning is still "the network is fine" (WL-52, rule 9).** Routers often answer pings to
  themselves last, and nothing past the router suffered, so blaming the home network would rest on one row.
  The verdict gets its own headline and starts its advice with the Wi-Fi tip, so a yellow row never sits
  under the plain "the network is fine".
- **"Provider" past a clean router starts its advice with closing downloads at home (WL-52).** A line filled
  by other devices looks exactly like trouble on the provider's side; the explanation says so.
- **v0.7.0 is tagged and pushed; its PyPI release waits for the owner (WL-52).** `gh release create` is
  refused in auto mode (`.claude/rules/packaging.md`), so the owner gets the command right after the tag,
  as the card asked: until it ships, 0.6.0 on PyPI can show a yellow router row under "the network is fine".
- **WL-52 is a minor release (0.7.0), shipped together with the PySide6 6.12.1 update.** New verdicts users
  see; one release and one CI run instead of two (rule 11).

## 2026-11-30

- **0.6.0 is on PyPI (the owner released it the same day), before WL-52.** This revisits the entry below:
  until WL-52 ships, a yellow router row can sit under "the network is fine", so WL-52 is the next task
  and its release follows right after it.

- **0.5.0 is on PyPI after all.** This revisits the entry below that says it waits for the owner: its GitHub
  release was published on 2026-11-29 and `release.yml` uploaded it (PyPI's latest is 0.5.0). 0.6.0 (WL-51)
  is tagged but not released, and should go out together with WL-52: until then a yellow router row can
  sit under "the network is fine".

- **The home network check runs first, not right before the relays (WL-51).** The card asked for "before
  the relay check". First also meets that, and it has two advantages:
  - the rows read from the nearest hop to the farthest: router, internet, DNS, Steam, GC, relays;
  - `run_checks()` skips everything after a failed internet check, and "is your router there?" matters most
    exactly then (WL-52 can tell a dead Wi-Fi from a dead provider).
  It adds one row at the top of the report. The layout of every existing row stays the same.
- **Ten pings to the router with a 500 ms timeout, giving up after three silent ones and starting none
  after 2.5 s (WL-51).**
  - A router answers in a few ms, so a slower reply is as bad as a lost one for a game.
  - A router that ignores ping costs about 1.7 s on Windows (10 pings would cost about 6 s).
  - The 2.5 s deadline (both audits): a lossy Wi-Fi waits out a timeout per lost reply, which would add
    up to 5 s on Windows and 10 s on Linux before the internet check even starts. Now it is 3 s at most on
    Windows; the loss is counted over the pings that were sent.
  - Loss and jitter use the relays' thresholds (5 %, 30 ms), so loss or jitter at the router explains the
    same warning on the relays, which is the comparison WL-52 makes. Loss also needs two lost replies
    (`GATEWAY_MIN_LOST`): of 10 pings one is already 10 %, while the relays' 30 pings need two too.
  - High ping to the router is its own flag at 50 ms, judged by the median: Wi-Fi is normally under 10 ms,
    and 50 ms of a player's ping lost inside the home is a real problem. One late reply among quick ones
    moves the mean, not the median: that is jitter, not a slow router.
- **When the first hop isn't private, the row says "the first hop", not "the router" (WL-51 review).** A
  public or CGNAT next hop is the provider's or a VPN's, so "packet loss on the way to the router" under
  "Home network" would point at the wrong side. Its own keys, one per whole sentence.
- **No gateway behind a PPP connection; VPN adapters are skipped (WL-51).** This revisits WL-50's "a
  full-tunnel VPN's own next hop counts as the gateway".
  - When the best route leaves through a PPP interface (type 23), `default_gateway()` gives None. That
    covers PPPoE or L2TP dialled by the PC, and Windows' built-in VPNs, which share the type. With
    "dual access" (an L2TP or PPPoE login next to a DHCP lease from the provider's LAN), the Ethernet
    adapter's gateway is the provider's LAN. Pinging it as "your router" would blame the home network for the provider's equipment.
    Built-in VPNs lose the router row (skipped, nobody blamed), and gamers rarely use them.
  - In the table fallback, a PPP default is ranked like the others and gives None when it wins. With
    WireGuard over PPPoE, skipping it would hand back the Ethernet adapter's gateway again.
  - A PPP default via a peer address (`default via 10.64.64.64 dev ppp0`, common with USB modems on Linux)
    is no router either: the peer is the provider's. The same goes for macOS's `interface: ppp*`.
  - Mobile broadband is a dial-up link too (WL-51 review): Windows' WWAN types 243 / 244, and Linux `ww*`
    (ModemManager's `wwan0`, systemd's `wwp…`). Its gateway is the operator's, and its 30–60 ms would read
    as a slow router. A phone shared over Wi-Fi or USB tethering is a router (Wi-Fi / Ethernet type) and
    stays one. Not checked against a live modem.
  - Default routes on WireGuard / Wintun (53) and tunnel (131) adapters are skipped. The router the tunnel
    runs over is found instead, as for VPN split routes.
  - TAP adapters are Ethernet (6), so a TAP VPN's own 0/0 next hop is still returned. Telling it apart
    needs `GetIfEntry2`'s `HardwareInterface` flag (WL-109).
- **The router's address is shown only when it is private (RFC 1918), and checked against exactly those
  three ranges (WL-51).** `ipaddress.is_private` also covers documentation, benchmarking and other ranges
  that are no home router's. A public or CGNAT next hop narrows down the user's public IP: the row then
  says the first hop isn't a home router and shows no address.
- **WL-51 is a minor release (0.6.0):** a new check that players see.

- **0.5.0 is tagged and pushed, but its PyPI release waits for the owner (WL-31).** This revisits the entry
  below that says it is released. CI was green on Linux and Windows, but in auto mode the permission
  classifier refused `gh release create v0.5.0 --verify-tag` as an outward-facing action. It wasn't worked
  around. The owner publishes it with that command; `release.yml` then uploads wholagged and
  dota-netcheck. Until then PyPI still serves 0.3.13.

- **`--lang` is parsed by hand, not with argparse (WL-31).** `main()` only looked for `--cli` so far, and
  `run_gui()` passes `sys.argv` on to Qt, which reads options of its own (`-platform`, `-style`).
  `parse_known_args()` would leave those alone, but argparse writes its usage errors in English, outside
  the catalogues, and exits by itself. It also adds `-h`/`--help` and takes abbreviations (`--la ru`),
  which we'd have to translate or rule out. A dozen lines keep every message translated. `--lang X` and
  `--lang=X` are both accepted, and the last one wins, as with most command-line tools. A translated
  `--help` is a card of its own (WL-108).
- **A wrong `--lang` value stops with exit code 2 and the allowed values, in the OS language (WL-31).** 2 is
  what argparse and most tools return for a usage error. The message is in the language the computer is
  set to, which is still active: a player who mistyped the language may not read the one they asked for.
  It goes to stderr in window mode too, since `--lang` is typed in a terminal anyway.
- **0.5.0 is released to PyPI (WL-31).** WL-30 held 0.4.0 back until a player whose computer has no Armenian
  setting could get Armenian back. `--lang hy` does that, so the translations, the automatic language
  choice and `--lang` reach players together. A feature, so a minor bump, as the finish-task rule says.

## 2026-11-29

- **Armenian wins if any Windows language setting names it (WL-30).** Three settings are read: the display
  language, the regional format and the user's language list (Settings → Language, in the registry under
  `HKCU\Control Panel\International\User Profile`, value `Languages`). Many Armenian players run
  Windows with an English or Russian display language and regional format, because the Armenian display
  language is only a partial pack. Armenian is then only in the list, where the Armenian keyboard puts it. The review of WL-30 found
  exactly that on a typical Armenian setup (display and format `en-US`, list `en-US, ru, hy`), which the
  first version turned to English. Otherwise the display language decides (on POSIX: `LANGUAGE`, then
  `LC_ALL`, `LC_MESSAGES`, `LANG`), since it is what the user reads the system in. "Country or region"
  (the GeoID) is not used: Russian speakers living in Armenia set it too. A Russian speaker with an
  Armenian keyboard gets Armenian; WL-31 (`--lang`) and WL-32 (the switcher) let them change it.
- **Windows reads the language through `kernel32`, not `locale` (WL-30).** `locale.getlocale()` on
  Windows gives names like `Armenian_Armenia` and the ANSI code page, not `hy-AM`. `GetUserDefaultUILanguage`
  + `LCIDToLocaleName` and `GetUserDefaultLocaleName` give BCP 47 names, cost microseconds, and need no
  extra package. kernel32 loads from System32 only, like iphlpapi. The language list comes from `winreg`
  (standard library), read once and capped at 32 names.
- **`system_language()` catches any exception (WL-30 review).** It runs before the window or the CLI
  exists, so an unexpected error there (a ctypes `ArgumentError`, a registry oddity) would stop the app
  from starting. A failed detection only means English.
- **`main()` sets the language; the module default stays `hy` (WL-30).** Picking it at import would make
  the tests depend on the machine (`test_default_language_is_armenian`, the Armenian report layout) and
  would read the OS in library use too.
- **0.4.0 is a minor release, tagged but not uploaded to PyPI until WL-31 (WL-30).** This is the first
  version where a player can see Russian or English. But an Armenian player whose computer has no
  Armenian setting would lose Armenian, with no way back until `--lang` exists. Rule 4: they ship together,
  so WL-31 moved to the top of To Do as P1.

- **The Windows build uses PyInstaller in one-folder mode, packed into an MSIX; never onefile (WL-80).**
  Measured on this project on 2026-11-29: Python 3.15.2, PySide6 6.12, Windows 11 x64. The probe opens the
  main window offscreen and quits; start-up is the median of six runs after the first.
  - PyInstaller 6.22.3, onedir: builds on 3.15 in 50 s with no C compiler. The folder is 104 MB (41 MB
    zipped), of which `opengl32sw.dll` is 19.7 MB and Qt's `translations/` 6.7 MB, both unneeded by a
    widgets window, so about 78 MB after WL-81. Start-up is 0.26 s (1.1 s on the very first run, while
    Defender scans the new files); `uv run` takes 0.41–0.46 s. Defender: no threats.
  - Nuitka 4.4, standalone, MSVC 14.5: builds on 3.15 in 111 s and needs a C compiler on the runner
    (Nuitka 4.2 still called 3.15 support experimental). 75 MB (29 MB zipped), start-up 0.25 s.
    Defender: no threats.
  - Briefcase: not built. Its Windows output is an MSI (WiX) or a ZIP, not an MSIX, so it would add a
    second toolchain and its own project config for nothing the Store package needs.
  - Why PyInstaller: start-up is the same, and the size gap mostly closes with the two leave-outs. Builds
    take half the time with no compiler to set up, so the release workflow (WL-83) stays cheap (rule 11).
  - Antivirus false positives come mostly from onefile builds, which unpack to `%TEMP%` on every start, and
    from unsigned exes. One folder inside a Store MSIX avoids both: Microsoft signs the package after
    certification, and its install folder can't be written by the user, which also closes the DLL-planting
    gap from the WL-50 audit. Nuitka's better false-positive record matters less there. If a false positive
    still shows up: rebuild PyInstaller's bootloader from source and report the file to Microsoft. Nuitka
    stays the fallback.
  - One folder also keeps Qt's DLLs as separate files the user can replace, which is what the LGPL asks of
    PySide6/Qt.
- **The router address lives in its own module, `gateway.py` (WL-50).** It reads the routing table and
  sends nothing, unlike `icmp.py`, and WL-51's check is its only user. A separate module keeps `icmp.py`
  about ping and lets the ctypes layouts be tested on their own.
- **Windows asks `GetBestRoute2` first and reads `GetIpForwardTable2` only as a fallback (WL-50).** The best
  route to a public address (`1.1.1.1`; a table lookup, no packet) applies Windows' interface metrics, so
  with both Ethernet and Wi-Fi up it picks the one traffic really uses, in one call. The table is still
  needed behind a VPN: its split routes (`0/1` + `128/1`) or an on-link tunnel default win the lookup but
  have no router behind them. There, each default route's metric is its own part plus its interface's
  (`GetIpInterfaceEntry`), as Windows ranks them; both reviews of WL-50 found that the route's part alone
  is 0 for every DHCP route, so Ethernet and Wi-Fi tied. A route on a disconnected interface is skipped.
- **A full-tunnel VPN's own next hop counts as the gateway (WL-50).** The interface type in
  `InterfaceLuid >> 48` would catch WireGuard (53) and built-in VPNs (23), but PPPoE is 23 too and TAP
  adapters are Ethernet (6), so it is only a partial filter. WL-51 decides, together with blaming the home
  network only for a private next hop.
- **`iphlpapi.dll` loads from System32 only, in `icmp.py` too (WL-50 audit).** ctypes' default search
  starts in the application's folder. Today that is the Python install, but a frozen exe (WL-80/81) run
  from Downloads would load a planted `IPHLPAPI.DLL` from there. This is hardening, not the whole fix:
  Python's `_socket` imports the DLL statically, before any ctypes call. The fix is WL-80's: ship as an
  MSIX, whose folder the user can't write to, never as a loose exe.
- **macOS and FreeBSD run `/sbin/route` by its absolute path (WL-50),** so a `route` earlier on `PATH`
  can't stand in for it. The `ping` command is still looked up on `PATH`; WL-41 replaces it.
- **WL-50 is a patch release (0.3.18).** Nothing calls `default_gateway()` yet, so nothing a player sees
  changes; WL-51 adds the check that uses it.
- **WL-29 is folded into WL-28 (0.3.17).** Its whole card was adding `ru` to `COMPLETE_TRANSLATIONS` and
  dropping the `ru` escape in `test_window_texts_carry_no_layout`. That is the check that WL-28 is
  complete, so it ships in the same commit. Like 0.3.15/0.3.16, 0.3.17 is a patch release, tagged but not
  uploaded to PyPI: Russian can't be picked yet (WL-30–32).
- **Russian wording choices (WL-28):** «» quotes around UI names (the copy button, the relay check's
  title); "серверы входа" for Steam's login (CM) servers; "релей-серверы" for relays; "брандмауэр Windows"
  in `advice.firewall_allow`, because that is what Russian Windows calls it, and "файрвол" everywhere
  else; Steam menu paths as the Russian Steam client names them ("Свойства → Установленные файлы →
  Проверить целостность файлов игры", «Параметры запуска», "Steam → Выход"); "Searching for Game
  Coordinator" stays in English, as in hy and en; the hotspot test says "точка доступа". Buttons may be up
  to ~1.45× the English length («Копировать отчёт»): the window's buttons size to their text, and a Russian
  window render shows the footer has room.

- **The Armenian `advice.nearest_region` fix is applied, as 0.3.16 (WL-27).** The owner allowed the
  `hy.py` edit that the permission system had blocked for the translator (entry below). It shipped as its
  own patch version, because 0.3.15 was already tagged. Like 0.3.15, it is tagged but not uploaded to
  PyPI. A test now requires every language's text to contain `check.relays.title`, so the pointer can't
  drift back to "above" or "below".

- **WL-27 is a patch release, 0.3.15, and is tagged but not uploaded to PyPI (WL-27).** The English texts
  can't be picked yet (WL-30–32), so nothing a player sees changes. That follows WL-22 … WL-26, which also
  prepared the languages in patch versions. The next code release uploads it.
- **Counts are checked by parameter name (`COUNTS`: `count`, `ok`, `total`, `sent`) (WL-27).** `t()` has no
  plural forms, so in ru and en a count must never stand right before the noun it counts. The parameter
  name is the only thing that marks a count in a template. A test fails if one of the four names stops
  being used, and a new count parameter is added to the list (`.claude/rules/i18n.md`). `of` / `из` may
  stand next to a count, because neither agrees with the number. For Russian alone, a count may not come
  right after a word either: a verb or short adjective there agrees with it ("Ответили 1"). English
  past-tense verbs don't, so "pings sent {sent}" stays.
- **English wording choices (WL-27):** "computer", not "PC", since macOS and Linux users see the texts too;
  "provider", not "ISP", to match the rest of the app; "Done" for `gui.ready`, since it is only shown after
  a run; "pings sent {sent}", since gamers read "pings 10" as a 10 ms ping; "DNS lookup failed" for
  `error.dns`, which keeps the "DNS" of the Armenian text; "Addresses that didn't resolve: {names}", since
  one name failing is the common case; straight double quotes throughout. `advice.report_to_isp` quotes the "Copy report" button exactly, and a test now keeps every
  language's text naming the button the way the window shows it.
- **English `advice.nearest_region` names the check instead of saying "above" (WL-27).** In the window the
  verdict sits above the check rows, so Armenian's "see the relay list above" is right only in the report
  and the CLI. The English text says "under Valve's game network". The same fix for `hy.py`, written by the
  translator, was blocked by the permission system when the translator tried to apply it. It is waiting
  for the owner: `(relay-ների ցուցակը տես «Valve-ի խաղային ցանց» տողում)`.
- **WL-29 shrinks to adding `ru` to `COMPLETE_TRANSLATIONS` (WL-27).** The key-set test exists now and
  covers `en`. The placeholder, format-spec, empty-text and count checks already run for `ru`.

## 2026-11-28

- **WL-106 is done: the owner yanked wholagged 0.3.8, 0.3.11 and 0.3.12 (WL-106).** PyPI's JSON marks all
  three yanked and 0.3.13 as the only live release. A scratch lock resolves `wholagged` and `dota-netcheck`
  to 0.3.13 with Qt 6.12.0; `wholagged<0.3.13` is unsatisfiable, and `==0.3.12` still installs.
- **The missing yank reason on 0.3.8 and 0.3.11 stays missing (WL-106).** Only 0.3.12 shows the reason.
  Adding it means un-yanking and yanking again, which reopens the fallback for that time. A reason is only
  a message: the yank works the same without it.
- **No release for WL-106 (WL-106).** Only docs changed; 0.3.14 is tagged in git like other doc-only tasks
  (WL-103), and the next code release uploads it.
- **Runtime dependencies are capped at the next minor: `pyside6-essentials>=6.12.0,<6.13` (WL-104).** `uvx`
  and `uv tool install` ignore `uv.lock`, so without a cap players got any new Qt minor the day it was
  uploaded, before CI or `uv audit` saw it. A minor is where PySide6 changes APIs, the `shiboken6` ABI
  and the minimum OS versions; with the cap, the README's minimum versions hold for PyPI installs too.
- **Patch releases still reach players; no exact pin (WL-104).** Patches are Qt's bug and security fixes,
  and an `==` pin would keep known holes on players' PCs until the next wholagged release. The usual case
  against upper bounds (resolver conflicts for projects that depend on yours) doesn't apply: wholagged is
  an application nobody imports.
- **The test holds every runtime dependency to the same form, not only Qt (WL-104).** The reason (uvx
  ignores the lock) is the same for any package. Qt is the only one today; a new one gets a floor and a
  cap at its locked minor, or `tests/test_packaging.py` says how to write it.
- **The SessionStart hook stays as it is (WL-104).** `uv tree --outdated` reports the newest version on
  PyPI even above a cap (checked in a scratch project: `idna>=3.0,<3.5` showed "latest: v3.20"), so a new
  Qt minor still sends the session to `update-deps`, which now raises the cap with `uv add`.
- **0.3.13 is released to PyPI (WL-104).** The cap only protects players once a version with it is
  uploaded. 6.12.0 is still the newest Qt, so nobody is exposed yet, and releasing now puts the cap in
  place before 6.13 ships.
- **The old uncapped versions (0.3.8, 0.3.11, 0.3.12) are yanked in a card of their own, WL-106 (WL-104).**
  A fresh `uvx wholagged` normally resolves the newest wholagged. But when no capped Qt wheel fits a
  player's platform, uv silently falls back to an old one with the newest Qt; the WL-104 audit reproduced
  that with fake wheels. Yanking doesn't touch installed or cached environments, and `==` pins still
  install yanked versions, so nobody's working install breaks. It waits for 0.3.13 to be live. PyPI has no
  API for yanking, so it is the owner's step in the web UI. Only wholagged needs it: the old `dota-netcheck`
  releases ask for `wholagged>=0.3.11`, which then resolves only to capped versions.
- **The test also checks that `shiboken6` is locked at PySide6's version (WL-104).** The one cap covers both
  only while PySide6 pins `shiboken6` exactly. If a release loosens that pin, the next lock upgrade fails
  the test instead of shipping an untested pair.
- **The SessionStart hook names the top Backlog cards when To Do is empty (WL-104).** It said "board is
  empty, plan the next milestone" with 49 cards in the Backlog, although `start-task` pulls from there.
  Rule 6: fixed in the session that found it, with tests. To Do also gets the ready P1 cards (WL-27,
  WL-28, WL-50, WL-80) and WL-106, so the board is current (rule 5).

- **v0.3.11 (WL-102's tag) was released right after the owner added the pending publisher (WL-105).** A
  pending publisher doesn't reserve a name; only the first upload does. Both uploads passed, PyPI's
  `ownership` for `dota-netcheck` lists only the owner's account (as for wholagged), and
  `uvx dota-netcheck --cli` from PyPI in a scratch tool folder ran the checks on wholagged 0.3.11.
- **The READMEs show `uvx dota-netcheck`; `uv tool install dota-netcheck` stays off the list (WL-105).** The
  tool install would conflict with `uv tool install wholagged` (two uv tools can't share a command), and
  `uv tool install wholagged` already installs the old command. `uvx --from wholagged dota-netcheck` left
  the list, since no README uses it any more.
- **The guard's lookalike tests use the typo `dota-netchek` instead of the old name (WL-105).** The old name
  is allowed now; a typo of it is exactly what anyone may still register, so each disguise (case, `.exe`,
  no-break space, path, chains) is still proven to be caught.
- **The README command check keeps a program's path and cuts `# comment` per command (WL-105).** The
  WL-105 audit found that `\\host\share\uvx.exe dota-netcheck` passed as `uvx dota-netcheck`, and that
  `uvx wholagged # && …` passed although cmd.exe and zsh would run the chain. Both were there since WL-103;
  rule 6 fixes them now. No README needs a path, so none changed.
- **Never delete either name on PyPI (WL-105).** A deleted project's name can be registered again by anyone,
  and the READMEs and cached uvx installs point at both names. `.claude/rules/packaging.md` says so.
- **0.3.12 is released to PyPI although only docs and tests changed (WL-105).** wholagged's PyPI page (the
  0.3.11 README) says the `dota-netcheck` package "isn't this project's". That is now false, and it
  contradicts the alias's own page from the same owner, so a player could take the real alias for a
  squatter. One release run fixes it, and both packages stay at the same version.

- **WL-102 is split: this repo's side is done, and the first upload is WL-105 (WL-102).** PyPI accepts
  `dota-netcheck` only after the owner adds its pending publisher (their login; there is no API for it),
  and the README change is only safe once the name is ours. Same split as WL-15 / WL-101.
- **No release in WL-102 (WL-102).** Without the pending publisher, a release would upload wholagged
  0.3.11, which only gains docs and tooling, and then fail on the alias. WL-105 releases once the owner has
  done their step. `gh workflow run release.yml` (the dry run) checks the new build steps on CI.
- **The alias is a standalone project in `alias/dota-netcheck/`, not a uv workspace member (WL-102).** A
  member would go into `uv.lock`, and its `wholagged` dependency would need a workspace source, which the
  release's `--no-sources` build drops. Standalone, it builds with the same offline backend, and there is no
  lock, venv or extra package in the dev environment.
- **Its version is always wholagged's, and every release uploads both (WL-102).** PyPI refuses a version it
  already has. Rebuilt files aren't byte-identical once uv changes (the wheel names its generator), so
  `uv publish --check-url` couldn't skip them either. Same version: no special case in the workflow, and
  one check covers both. Its `version` line is set by hand: `uv version --project` there would create a
  lock and a venv.
- **It depends on `wholagged>=0.3.11`, not `==` (WL-102).** Users of the old name then always get the newest
  wholagged, even after a release where the alias upload failed, and the pin isn't one more number to edit
  in every task.
- **Its command is `wholagged:main`, the same entry point as wholagged's own `dota-netcheck` (WL-102).** Both
  packages then write an identical file. Checked with scratch builds: `uv tool install dota-netcheck` and
  `uvx dota-netcheck --cli` installed and ran it with no warning. The alias has its own script because
  `uv tool install` refuses a package that has no executables itself.
- **The module is a docstring only, and a test keeps it so (WL-102).** uv_build needs a module. With no code
  in it, there is nothing in the alias to review or keep in sync.
- **The alias ships its own copy of `LICENSE` (WL-102).** `license-files` can't point outside the project
  folder, and the license asks that copies come with its terms. A test keeps the copy identical.
- **Upload wholagged first, then the alias in its own step, with no `continue-on-error` (WL-102).** While
  PyPI refuses the old name, wholagged's files still go up, and a name someone else took first turns the run
  red. Both steps get the same token scope: PyPI's token covers every project of the shared publisher, so the
  split orders the uploads but can't narrow them. Both use `--check-url`, so re-running the job after the
  second step failed skips the files already uploaded (same artifact, same bytes) instead of stopping.
- **The alias README tells old-tool users to uninstall first (WL-102).** Two uv tools can't own one
  command, so `uv tool install wholagged` fails while the `dota-netcheck` tool is installed (reproduced in a
  scratch tool folder). `uv tool uninstall dota-netcheck` fetches nothing, so it is in `HARMLESS`.
- **The alias has wholagged's `source-exclude` too, and no other `[tool]` table (WL-102).** Defence in depth
  like wholagged's (rule 9); `tests/test_alias.py` pins the table, so a build-backend option that ships more
  can't be added unnoticed.
- **Its README (the PyPI page) has English, Armenian and Russian in one file (WL-102).** PyPI shows a single
  README, and rule 14 asks for all three. `tests/test_docs.py` reads it like the repo's READMEs. No
  in-page language links: PyPI renders no heading anchors.

## 2026-11-27

- **No PyPI release for WL-103 (WL-103).** Only the READMEs changed, and the package already on PyPI
  (0.3.8) works as documented. Checked in scratch folders: `uv tool install wholagged` installs both
  commands, `uv tool upgrade` works, and `uvx --from wholagged dota-netcheck --cli` runs the checks. The
  PyPI page shows the README of the newest upload, so the next code release takes these steps there.
- **The README installs uv with `winget` on Windows (WL-103).** It is one of the installers in uv's own
  docs, and players already have it on Windows 10/11. It doesn't pipe a downloaded script into
  PowerShell. Other platforms get a link to uv's install guide.
- **PyPI comes first in Getting started, and the clone is "From source" (WL-103).** Players only want to
  run the app. Contributors still find the clone steps and the dev commands right below.
- **README commands are on reviewed lists, in `tests/test_docs.py` (WL-103).** Until WL-102 reserves
  `dota-netcheck`, a command that fetches that name could run someone else's package.
  - Two review rounds shaped it. Parsing `uvx` arguments let `--with=`, `&&` chains, `pipx` and `git+`
    URLs through. A list of fetch commands still let `uv run -w` and `gh repo clone` through.
  - So every line of a code block must be listed word for word (`ALLOWED` fetches, `HARMLESS` doesn't).
    Only a block marked `text` is exempt. Inline code is checked against the fetch-command list, since
    prose spans name things like `uv.lock`.
  - Markdown is read the way GitHub renders it: inside `>` quotes, inline code wrapped across lines,
    CommonMark fence closing. A lone backtick fails the test.
  - Prose and indented blocks aren't read, so the READMEs say what not to type in words, never as code.
- **CI and the Stop hook also run on README-only changes (WL-103).** Otherwise the guard only runs on the
  next code push, and a README-only PR or web edit could publish a bad command first. Every task commit
  bumps `pyproject.toml` and runs CI anyway, so this adds runs only for README-only edits.
- **No `--python=3.15` step in the READMEs (WL-103).** The review asked whether `uvx wholagged` fails when
  an older Python is found first; uv's tool docs say tools use "the first it finds". Tested with uv 0.13
  and only a managed 3.14: uv logs "Refining interpreter with: Python >=3.15" and downloads 3.15 itself.
- **The README mentions `uvx wholagged@latest` (WL-103).** uv's docs say uvx reuses the version it cached
  first, so a player who never adds `@latest` would keep an old verdict logic.
- **No upper bound on PySide6 for PyPI installs yet (WL-103).** `uvx` and `uv tool install` ignore
  `uv.lock`, so players get the newest Qt. A cap changes how `update-deps` works, so it is its own card
  (WL-104).
- **WL-102 is now P1 (WL-103).** The READMEs now lead with uvx, so a squatted `dota-netcheck` is a more
  likely mistake. It needs the owner's PyPI login once.

- **The first PyPI upload is v0.3.8, released as it was tagged (WL-101).** It is the first tag whose
  commit has `release.yml`, it passed CI, and a release of an existing tag needs no new version. The name
  was free until then, so the sooner the better. Installing it from PyPI in a clean environment worked:
  both commands are there, and the window module imports.
- **READMEs don't tell users to install from PyPI yet (WL-101).** That is a docs change in two languages
  with its own wording (WL-103), and the alias needs care until WL-102 reserves `dota-netcheck`.

- **WL-15 is split: this repo's side is done, and the first upload is WL-101 (WL-15).** PyPI's docs say a
  pending publisher "does not create a project or reserve a project's name until it is actually used to
  publish", and someone else registering the name first invalidates it. So only a first release reserves
  `wholagged`. Adding the pending publisher needs the owner's PyPI login (there is no API for it). That
  is the one step no session can do, and WL-101 lists the exact form values. Both names were still free on
  PyPI on this date.
- **Build and publish are two jobs, and only publish has `id-token: write` (WL-15).** The OIDC permission
  never reaches the checkout or the build. The publish job uploads the build job's artifact, which
  download-artifact checks by digest. `uv publish --trusted-publishing always` fails rather than fall back to
  a token. The build runs `--offline`, so only uv's bundled `uv_build` can build, and nothing is fetched
  while it does.
- **`uv publish`, not `pypa/gh-action-pypi-publish` (WL-15).** uv is already in every job, and it saves one
  more third-party action to pin and trust. The PyPA action would also make PEP 740 attestations; that can
  be added later if verified provenance on PyPI is wanted.
- **`workflow_dispatch` on `release.yml` only builds (WL-15).** It is the dry run that validates the
  workflow and the package. The publish job runs only for `release: published`, and the `pypi`
  environment accepts only `v*` tags.
- **No required reviewers on the `pypi` environment (WL-15).** The owner works alone, and publishing a
  release already needs write access. A reviewer gate would turn every release into a manual step for the
  owner (rule 12). WL-5 hardens who may create `v*` tags instead.
- **`dota-netcheck` isn't reserved in WL-15 (WL-15).** No doc ever told users to install it from PyPI
  (checked across git history). Reserving it needs a second, alias package, so it is its own card
  (WL-102) after the first release.

- **The window's row states are `status.<status>` (plus `status.running`), its other texts `gui.<what>`
  (WL-26).** `status.*` mirrors `side.*`: one key per enum member, read as `t(f"status.{status}")`. Because
  the key scan can't see a key built at run time, a test checks the catalogue has one for every member.
  The row's "Checking…" and the button's "Checking…" are two keys (`status.running`, `gui.running`). They
  read the same in Armenian, but Russian words them differently ("Проверяется…" / "Проверяю…").
- **The ▸ / ▾ of "Details" and the ✓ of "Copied" stay in code, not in the texts (WL-26).** They are
  layout, like the report's ": ", and one `gui.details` key then serves both states of the toggle.
- **The window's "What to do" reuses `report.advice` (WL-26),** as the card suggested: it was the same word
  in the window and in the report, and one key keeps them in step.
- **The Armenian-letter test scans every module of the package, not a hand-kept list (WL-26).** All move
  cards are done, so a list could only fall behind. A new module is checked without anyone adding it.
  The scan reads files as text: importing `gui.py` would need Qt's system libraries on the Linux runner
  (the GUI smoke test is WL-92).

- **The report's keys are the labels only ("Ժամանակ", "Ում կողմից"); the code adds ": " and the value
  (WL-25).** People send the report to their provider, so its layout must not change with a translation
  (rule 4). A whole-line template such as "Time: {time}" would let a translator move or drop the
  value. The CLI prints the verdict with the same `report.*` labels, so the terminal and the copied report
  read the same, and the translator writes them once.
- **`SIDE_LABELS` became `SIDE_KEYS` plus `side_label(side)` (WL-25).** A dict of rendered strings would
  freeze the language at import. Only `run_cli()` used it, and it is not one of the stable identifiers.
  `side_label()` keeps the old fallback: a side it doesn't know is shown as it is.
- **The report and the CLI use `t()`, not `Msg` (WL-25).** Their text is built and used at once, in
  the current language. Showing a finished run's results in the report in the current language is WL-34
  (`render()`), unchanged.
- **The product line "wholagged <version> · Dota 2" stays in code, not in the catalogue (WL-25).** It has
  no words to translate, and tests and users' reports rely on it as the report's first line. The game
  name moves to the game model in WL-60.

- **Advice keys are named by what the advice says (`advice.use_cable`), not by the verdict that gives it
  (WL-24).** Five pieces of advice appear in more than one verdict (cable, router restart, firewall,
  hotspot, the report for the provider). One key each keeps them worded the same everywhere, and the
  translator writes each one once. For WL-40's per-platform advice, one small helper that picks the
  platform's key replaces the shared key, instead of five copies of a string to change.
- **Advice that differs by even a word keeps its own key (WL-24)** ("download-ները, torrent-ները,
  stream-ները" versus "download-ները և stream-ները", or "Անջատիր VPN-ը / proxy-ն" versus "…, եթե միացված
  է"), so every text stays exactly as it was. A move card changes no wording.
- **The three phrases used inside other advice (steamstat, hotspot, the report for the provider) are
  nested `Msg` params, made once at the top of `decide()` (WL-24).** They used to be module constants glued
  on with `+`. A constant `Msg` would freeze the language at import, and `+` would flatten the result to
  plain text in one language. With a template such as "{steamstat}. If it's red there too, just wait",
  a translator can also move or re-punctuate the phrase.
- **The verdict's numbers follow the check results' convention (WL-24): the loss percentage goes in raw
  with `{loss:.0f}` in the template, and times go in as `fmt_ms()` strings (`{ms}`, `{jitter}`).** The
  first version passed times raw as `{ms:.0f} ms`; the review caught that `{ms}` would then mean "a
  number" in the verdict and "a formatted time" in the check results, and a translator following the
  catalogue notes would drop the " ms". The output is the same either way: both verdicts need more than
  1 ms, so `fmt_ms()` never takes its "<1 ms" branch.
- **The placeholder for a nested phrase is named after its key: `{steamstat}`, `{hotspot}`,
  `{report_to_isp}` (WL-24).** Renamed from `{report}` before the ru and en catalogues exist, when it
  costs one line.

- **The Steam login (CM) check has separate keys for the login and the web servers (WL-23):**
  `check.steam_cm.ok` / `.web_ok` and `.fail` / `.web_fail`. The old code glued the Armenian case endings
  (`-ից`, `-ը`) onto one shared "Steam's login / web servers" word. That can't be translated: Russian and
  English change the words around it differently. Four whole sentences cost the translator a little more
  and read right in every language.
- **Numbers that the text formats keep their format spec in the template (`{loss:.0f}%`)**, and the code
  passes the raw number (WL-23). The rendered text is unchanged, and WL-32 re-renders from the number,
  not from a string rounded in the worker thread. Times stay `fmt_ms()` strings (`{ms}`), as in checks 1–3.
- **The GC note is built on every call (`_gc_note()`), not as the module constant `GC_NOTE` (WL-23).** A
  `Msg` made at import would freeze the language of that moment. Nothing outside `check_dota_gc` used the
  constant.
- **`dota_gc` failures reuse one key, `check.dota_gc.down` ("… ({error})"), for both a 5xx answer and
  `success = false` (WL-23).** Passing `success = false` as the error keeps that text exactly as before,
  and the translator writes the sentence once.
- **Bugs in reading Valve's answers and error texts were fixed in WL-23, not filed (rule 6).** The
  `test-engineer`, `code-reviewer` and `security-auditor` passes found most of them. Every check now goes
  through the same helpers: `_valve_text()` (a short, printable, one-line `str`, else None), `_ipv4()`
  (a strict public unicast address, else None), `_host()` (that, or a public DNS name), `_gc_version()`
  and `_clip()` (anyone else's words as one printable line).
  - **The rule behind them:** bad data from Valve must be skipped (SKIP, or the web-server fallback),
    never blamed on anyone, and never shown as sent.
  - `parse_sdr_pops` trusted the types in the SDR config: a `desc` or `ipv4` that was a list made `Pop`
    unhashable, and `relays: 5` raised `TypeError`. Either one crashed the relay check into "internal
    error". Wrong-typed entries are now skipped, and a missing or unusable `desc` falls back to the site
    code.
  - A relay address that can't be pinged (`"1.2.3.4:27015"`) made every ping fail. With 1.1.1.1 still
    answering, that read as `routing` and **blamed the provider for Valve's bad data**. A non-public one
    can answer: 127.0.0.1 is the PC, and 192.168.1.1 or 10.0.0.1 is often the home router, which would
    give a fake perfect ping and a wrong "network is fine". `_ipv4()` now takes only `is_global`,
    non-multicast addresses. FakeNet's relays moved from 10.0.0.x to 155.133.226.x (Valve's own public
    range) so the tests use addresses the app accepts.
  - A CM host that can't be a server failed every probe while the API answered, which blamed the
    provider. Examples: "cm host", "[2001:db8::1]", or "localhost" and "0x7f.0.0.1" (both the PC, where the
    Steam client's own ports answer), or one-label names any LAN machine may answer. `_host()` takes a
    strict public IPv4 address, or a name of two or more ASCII labels ending in a letters-only one, and
    not `localhost` / `local`. A list with no usable host falls back to Steam's web servers, as an empty
    list already did. IPv6 CM endpoints are not accepted: Valve's list has none, and the checks are
    IPv4-only. A real name that resolves to a private address still gets through; resolving and filtering
    every address would need its own change (WL-100).
  - A CM port such as `"²"` passed `str.isdigit()` and then `int()` raised, crashing the login-server
    check. Ports must now be ASCII digits in 1–65535.
  - Valve's texts (relay site names, data centers, CM endpoints, the GC version) were shown as sent, and
    so were error texts from the OS or a proxy (`short_error()` falls back to `str(exc)`, and a proxy's
    "Tunnel connection failed: 403 …" reason is the proxy's own words). A line break there could fake a
    line in the report, and an escape code would run in a terminal. Valve's texts must now pass
    `_valve_text()`, or they are replaced (site code, `?`) or left out. Error texts are cleaned by
    `_clip()`, every non-printable character becoming a space.
  - A body nested deeper than the JSON parser's stack raised `RecursionError`, which isn't a
    `ValueError`; it is now "the answer is not JSON".
  - Work on Valve's answers is bounded (rule 3). The data-center list stops at the 5 it shows (it was
    quadratic over every server). More than `MAX_POPS = 128` relay sites is treated as a bad answer
    (SKIP), not cut: dict order could drop the nearest site and make the ping look high, which blames the
    user. Valve lists a few dozen sites, and two ping rounds of 128 stay within the run's budget.
  - **Limits:** 64 characters for Valve's names and 20 for the GC version (a number). Hostnames get the
    DNS limit of 253. Checked against Valve's live answers on 2026-11-27: the longest relay site name is
    exactly 40 characters (the first limit, 40, had no margin left), and the old and new parsers keep the
    same 36 relay sites and the same 65 login-server targets. A name that is refused only shows the site
    code instead.
- **The verdict said "ICMP is blocked" whenever the relay check was skipped. It now says so only for
  `icmp_blocked`, and gives a neutral "the relays weren't checked" line otherwise (WL-23).** The fix was
  first planned for WL-24, but WL-23 made the case common: malformed relay lists now end as SKIP instead of
  crashing. The new line is the key `advice.relays_unchecked`, so no new inline Armenian is added; WL-24
  moves the rest of the advice.
- **Two weaknesses older than WL-23 became cards instead of being fixed here: following an https → http
  redirect (WL-98) and timeouts that are per socket call rather than a total deadline (WL-99).** They
  are hardening of the HTTP client, not bugs in the code this card touched, and each needs its own tests.
  WL-99 also covers DNS lookups, which have no timeout of their own.

## 2026-11-25

- **Results carry key + params, as `i18n.Msg`: a `str` subclass that is rendered when it is made and
  also keeps `key` and `params` (WL-22).** The checks and `decide()` run in the worker thread, so any
  rendered text freezes the language of that moment. Of the card's two options, this one lets WL-32
  switch the language of a finished run (rows, verdict, report) with `i18n.render()`, which the plain
  rendered strings could not. Making it a `str` keeps everything that already uses results working
  unchanged: the report, the CLI, Qt labels, `in` / `==` in the tests and the user's report layout.
  A separate key + params object (not a `str`) would have meant changing every reader and test at once.
  - Parameters that are themselves `Msg` (an error word inside a summary) are rendered again too.
    `HttpFailure.message` keeps the `Msg`, because `str(exc)` would flatten it to one language.
  - The GUI keeps showing the text as it was made; re-rendering on display would be needless work while
    the language can't change (rule 3). WL-32 calls `render()` when the language switches, and WL-34
    calls it when the report is built.
  - Texts with no words to translate stay plain f-strings: `api.steampowered.com → 1.2.3.4 (4 ms)`,
    `Cloudflare (1.1.1.1:443) — 12 ms`. `fmt_ms()` keeps "ms", which gamers read the same in all three
    languages. The OS's own error text (`strerror`) and OpenSSL's certificate reason stay as they come.
  - `check.probe_failed` ("{target} — failed ({error})") is shared by every check that probes a list of
    servers, so the translator writes it once; WL-23 reuses it for the Steam login servers.
  - `CheckSpec.title` / `.hint` now return a fresh `Msg` instead of `t()`'s plain text (this revisits the
    WL-21 entry below), so `run_checks()`'s `res.title = spec.title` keeps the key as well.
  - A result can reach the window after a language switch, because `check_done` is a queued signal.
    WL-32 therefore renders every result it shows whenever the run's language differs from the current
    one, not only the rows already on screen at the moment of the switch.
  - `Msg.__reduce__` keeps a copy's text as it was made: `str`'s default would rebuild the copy as
    `Msg(rendered text)`, looking the text up as a key.
- **`CheckSpec` stores i18n keys (`title_key`, `hint_key`) and `title` / `hint` are properties that call
  `t()` on every read (WL-21).** Every place that shows them (the window's rows and status line, the
  CLI, `res.title` in the report) keeps reading `spec.title` and gets the current language; nothing
  caches a rendered title. The keys are written out in `CHECKS` rather than built from `spec.key`, so a
  search for `check.dns.title` finds where it is used. A spec built with plain text instead of a key
  (one existing test does this) still shows that text, because `t()` returns an unknown key as it is.
- **The "move" cards (WL-21 … WL-26) add their keys to `hy.py` only; `ru.py` and `en.py` get them in
  WL-27 / WL-28.** The language is always `hy` until WL-30, so no user sees a missing translation
  meanwhile. Translating the whole catalogue in one pass also lets the translator keep the terms
  consistent across checks, verdicts and the UI.

## 2026-11-23

- **The owner's note on keeping CLAUDE.md short became rule 17,** done as card WL-96 (no card existed;
  the next free QUALITY id). One card, not two: the README change applies the same style rule and is `XS`.
- **CLAUDE.md keeps the rules, the architecture, the commands and the tooling table;** the details went to
  nine `.claude/rules/` files cut by where they apply (checks, gui, i18n, python, packaging, tests, ci,
  claude-tooling, docs). The security essentials stay in rule 9, because secrets and private data matter
  in every file, commit and request, which no `paths:` glob can cover.
- **Every rule now states its why.** The owner gave the what; the whys were inferred from the project and
  kept to one line each. The owner can correct any of them.
- **The size limit is a pytest test** (`tests/test_claude_md.py`), not a CI-only check: the Stop hook runs
  it locally whenever CLAUDE.md or `.claude/rules/` changes, and CI runs it with every task because the
  version bump touches `pyproject.toml`. `CLAUDE.md` is not added to CI's `paths`, so a docs-only fix
  costs no runner minutes (rule 11). The SessionStart hook reports CLAUDE.md past ~200 lines, the soft
  target.
- **The test also requires every `paths:` glob to match a file and every rules file to be listed in
  CLAUDE.md:** a glob broken by a rename makes its rules silently never load, and an unlisted file is
  invisible to anyone reading CLAUDE.md. Brace globs (`{a,b}`) are refused because the test's
  `PurePath.full_match` can't expand them.
- **Rules-file globs are matched against `git ls-files --cached --others --exclude-standard`,** the
  files CI's checkout will hold once the task is committed. A tree walk would also count ignored local
  files (a glob matching only those passes locally and fails in CI). git also never walks `.venv`.
- **The `core.autocrlf` note moved into the finish-task skill:** it matters only when committing, and no
  `paths:` glob covers "running git".

## 2026-11-22

- **Translation catalogues are Python modules, one per language** (`src/wholagged/locales/{hy,ru,en}.py`,
  a `MESSAGES` dict each), as the card suggested: no file I/O or parser, packaged with the code, checked by
  ruff, and only the needed language is imported (lazily, once). Armenian is the source catalogue. They are
  loaded with plain `from .locales import hy` statements, not `importlib` with a computed name, so a
  freezer (PyInstaller or Nuitka, WL-80/81) bundles all three.
- **`t()` never raises for ordinary values (str, int, float, None):** lookup goes current language →
  English → the key itself (an empty translation
  counts as missing), and a field whose parameter is missing stays exactly as written (`{name}`,
  `{pops[0]}`, `{ms!r}`), so a missing text shows up instead of crashing the window. Fields are rendered one
  by one with `string.Formatter`, because `format_map` with a `__missing__` dict indexed or converted the
  stand-in text (`{pops[0]}` became `{`). Parameters are only substituted into our own templates, so
  untrusted values from Valve can't inject format fields.
- **`set_language()` accepts only `hy`, `ru` and `en` (any case) and raises ValueError otherwise.** Mapping OS
  locales such as `hy_AM` or `be` is WL-30's job, and WL-31's `--lang` can show the allowed values from the
  error. The default stays `hy`, so the app looks the same until WL-30.
- **The catalogues start with one real key, `app.subtitle`**, in all three languages (the translator's text
  from WL-10), so the format and the tests work on real data; WL-26 wires it into the window.
- **The I18N "move" cards WL-21 … WL-26 moved from Backlog to To Do**, now that WL-20 unblocks them; WL-15
  waits behind them, since it needs the owner's PyPI account.
- **The User-Agent is built from `APP_NAME`; the ICMP payload stays a literal (WL-13).** `checks.py` already
  imports from the package, so the name has one source there. `icmp.py` keeps a fixed 32-byte literal
  (`wholagged-ping-0123456789abcdefg`) so its size can't drift; a test checks the prefix and the length.
- **`[tool.uv.build-backend] module-name` is removed (WL-12):** with the project named `wholagged`, uv_build
  finds `src/wholagged/` by itself, so the line would only repeat the default.
- **The `dota-netcheck` alias prints no deprecation notice.** The CHANGELOG marks it deprecated; a runtime
  notice would need a new user-facing string in three languages (before i18n exists) and would only add noise
  to a command that keeps working.
- **The upgrade break in old clones is documented, not worked around.** A plain `uv sync` after `git pull`
  uninstalls `dota-netcheck` and then installs `wholagged`, and both commands work. The break needs an inexact
  `uv run` first (it installs `wholagged` next to the old distribution), then an exact `uv sync`, which removes
  the old distribution and the `dota-netcheck` script both list. `uv sync --reinstall-package wholagged` repairs
  it from any state, and the next change to `pyproject.toml` (every release) heals it. The automatic
  alternative, `[tool.uv] reinstall-package = ["wholagged"]`, rebuilds the project on every `uv run` (rule 3).
  A test now checks that both commands are installed, so a broken dev venv fails the Stop hook with the fix.
- **No `dota_netcheck` import shim after the package rename (WL-11).** wholagged is an app, not a library:
  nothing outside the repo imports the package or runs it with `python -m`, and the `dota-netcheck` command
  (what users run) keeps working. A shim would be a second top-level module in the wheel for no user.
- **The build excludes secret and junk patterns (`source-exclude`)**, because uv_build ignores `.gitignore`;
  the WL-11 audit showed a `.pfx` dropped into `src/wholagged/` would ship. Verified with planted files.
- **Reserving `wholagged` on PyPI is a card (WL-15), not done here:** it needs the owner's PyPI account, and
  nothing installs from PyPI today (the README says `uv` from a clone only).
- **Until WL-12, `[tool.uv.build-backend] module-name = "wholagged"`** tells uv_build where the package is,
  because it otherwise derives the module from the project name (`dota-netcheck` → `dota_netcheck`).
- **The product name lives in one constant, `APP_NAME` in the package `__init__`**, next to `__version__`.
  The window, the CLI banner and the report use it, so the name isn't scattered again.
- **The report header and the CLI banner carry the version and the game (`wholagged 0.2.0 · Dota 2`).** The card only asked for the
  name. A pasted report is most useful when you can tell which version wrote it, and the layout stays the
  same: the header is still a single line.
- **The subtitle, the CLI banner and the report header name the game ("Dota 2")**, so when CS2 and Deadlock arrive the game becomes
  a `{game}` placeholder (the translator suggested hy `Ստուգում է {game}-ի կապը՝ …`). The window title and
  the big title label in the window are just "wholagged".
- **WL-10 bumps the minor version (0.2.0)**: its card type is `feature` and the name is visible to users.
- **CI keeps no uv cache (`enable-cache: false`), against WL-1's "uv cache" criterion.** The first run
  measured on Linux a cold `uv sync --locked` (Python 3.15 and PySide6 included) at 2 s and the cache save at 4 s, and
  the cache key changes with every version bump. The `ci-workflow` skill now says so; turn the cache back on
  only if timings show it pays off.
- **ruff runs only in the Linux job of the matrix:** lint results don't depend on the OS, so the Windows job
  only syncs and tests.
- **CI also triggers on `.claude/hooks/**` and `.python-version`**, beyond the skill's original list:
  `tests/test_claude_hooks.py` loads the guard hook, and `.python-version` picks the Python that uv installs
  in CI. The `paths` list is written once as a YAML anchor (supported by GitHub Actions) and reused for
  `pull_request`, so the two lists can't drift apart.
- **CI installs the full lock (`uv sync --locked`), PySide6 included**, though today's tests don't import
  Qt: it proves the lock installs on the runner, and the headless GUI test (WL-92) will need it. The uv
  cache doesn't make this cheap: setup-uv keys it on the hash of `pyproject.toml` and `uv.lock`, and every
  task bumps the version in both, so task pushes miss it; only re-runs and unchanged PR pushes hit.
  Whether to keep it is decided from the first runs' timings (WL-2).
- **WL-1 and WL-2 ship as two versions** (0.1.2, then 0.1.3): one card in progress at a time, and one
  commit, tag and CHANGELOG entry per finished task.
- **CI uses `setup-uv` with `version: latest-known` and `require-checksums: true`, and leaves `enable-cache` on
  its default (`auto`)**, following the WL-1 security audit. uv in CI moves only with a reviewed bump of the
  action pin. `auto` caches on these triggers, and it won't restore a possibly poisoned cache in a future
  release job. The audit's repo-setting findings (fork PR approval, enforced SHA pinning) became WL-5 rather
  than being changed here: they are outside this card, and enforced pinning first needs a check that it
  doesn't break GitHub's own Dependency Graph job.
- **"A docs-only push does not start CI" rests on the `paths` filter.** The push filter lists only
  `branches`, so tag pushes don't start it either. A finished docs task still runs CI, because its version
  bump touches `pyproject.toml` and `uv.lock`; only commits without a bump are free.
- **"System Python" means the newest stable CPython installed outside the project's `.venv`**
  (`uv python list --only-installed`). The project pins its `major.minor` in `.python-version` and
  `requires-python`. Today that is 3.15.2 → 3.15, so no change was needed. The SessionStart hook reports a
  mismatch, and the `update-deps` skill moves the project, after checking that PySide6 has wheels for it.
- **Subagents use `model: inherit` and set no `effort`**, so they run on the session's model and effort
  level (documented Claude Code behaviour). Skills set neither field either.
- **Hooks are Python scripts run with `uv run --no-project python`** (uv-only rule; about 0.1 s each).
  The guard fails open, so a bug in it can't lock the session; `tests/test_claude_hooks.py` covers it instead.
- **The owner's private details are listed in `~/.claude/private-patterns.txt`, outside the repo.** The
  guard blocks them in commands, in files written inside the repo and in commits. Putting the values into
  the repo, even inside a hook, would publish them.
- **An HTTPS certificate failure is a "your side" verdict (`Side.YOU`)**, not `Side.PC`: the PC side shows a
  green "network is fine" chip, which would mislead. It isn't `Side.ISP` either: the usual causes are the
  clock, antivirus HTTPS scanning, a captive portal or missing CA certificates.
- **Known issues listed in the README were fixed now, not filed** (macOS `-W`, Linux locale, SSL blamed on
  the provider), following the bug rule. "Advice is Windows-specific" stays a feature card (WL-40),
  because it needs new texts in three languages.
- **ruff is the linter: its default rules plus flake8-bandit (`S`).** `ruff format` is not adopted yet,
  because it would rewrite every file (WL-90).
- **Versioning:** SemVer, 0.x until 1.0. Every finished task bumps the version (minor for a feature, patch
  for everything else), gets a CHANGELOG entry and a `vX.Y.Z` git tag. `v0.1.0` is tagged on commit
  `0789ab9` (the state before this session) and `v0.1.1` on the commit that ships these changes.
- **The certificate flag is `cert_error`, and it means a rejected certificate only**
  (`ssl.SSLCertVerificationError`). Other TLS failures keep the earlier route-based verdicts, because a
  handshake cut off by a provider's filter must not be called "your PC". The name was settled before
  the first release, so no compatibility alias is needed.
- **External tools (web, artifacts, MCP connectors) are scanned too.** A secret is always blocked. One of
  the owner's private details makes Claude Code ask the owner first, because only they may approve sending
  that data to a specific service.
- **Documents and spreadsheets are not committed by default** (pdf, docx, xlsx, csv): such files often hold
  private data. A file that is public by design goes into `.claude/hooks/allowed-documents.txt`.
- **The `uv run *` permission rule stays.** The guard checks the command inside `uv run`, so that rule
  can't be used to run a blocked command.
- **Languages:** the UI defaults are Armenian, Russian and English (I18N epic). `CLAUDE.md`, `CHANGELOG.md`,
  `TASKS.md` and `DECISIONS.md` are English only. `README.md` is the English source; `README.hy.md` and
  `README.ru.md` mirror it.
- **No CI yet in this session.** WL-1 … WL-4 add it per the `ci-workflow` skill. The repo is public, so
  standard runners are free, but workflows are written as if metered, because the owner runs Actions in
  many repositories.
- **Dependabot alerts on, Dependabot security-update PRs off**: each PR would start CI runs. Updates go
  through the `update-deps` skill instead. With alerts on, GitHub runs its own "Dependency Graph" job when
  the lockfile changes; it's free on a public repo and appears in `gh run list`.
- **Cloudflare for anything web.** There is no web part yet. The privacy-policy page for the Store (WL-84)
  and any later update feed or licence server go on Cloudflare (Workers static assets,
  DNS, Registrar).
- **Task ids use the `WL-` prefix**, and only `XS`/`S` cards may be worked on. Bigger ones are split first.
- **The pytest cache provider is off**, to keep the tree clean (rule 10). As a result `--lf` isn't available.

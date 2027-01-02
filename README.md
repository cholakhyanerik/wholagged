**English** · [Հայերեն](https://github.com/cholakhyanerik/wholagged/blob/main/README.hy.md) · [Русский](https://github.com/cholakhyanerik/wholagged/blob/main/README.ru.md)

# wholagged

[![CI](https://github.com/cholakhyanerik/wholagged/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/cholakhyanerik/wholagged/actions/workflows/ci.yml)
[![Microsoft Store](https://img.shields.io/badge/Microsoft%20Store-wholagged-0078D6)](https://apps.microsoft.com/detail/9PLC0R4HZM6S)
[![PyPI](https://img.shields.io/pypi/v/wholagged?logo=pypi&logoColor=white)](https://pypi.org/project/wholagged/)
[![Python 3.15+](https://img.shields.io/badge/python-3.15%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platforms: Windows, macOS, Linux](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20%7C%20Linux-0078D6)](#requirements)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-blue)](https://github.com/cholakhyanerik/wholagged/blob/main/LICENSE)
[![Sponsor](https://img.shields.io/badge/sponsor-GitHub%20Sponsors-EA4AAA?logo=githubsponsors&logoColor=white)](#support-the-project)

**Dota 2 is stuck on "Searching for Game Coordinator", or CS2 or Deadlock lags. Is the problem your internet, your provider, or Valve's servers?**

wholagged is a small desktop tool that answers that one question in about 10–20 seconds:

- you pick your game: Dota 2, Counter-Strike 2 or Deadlock;
- it runs seven network checks, from your router to ping and packet loss on Valve's game relays;
- it tells you whose side the problem is on;
- it lists steps to fix it.

It runs on Windows ([get it from the Microsoft Store](https://apps.microsoft.com/detail/9PLC0R4HZM6S)), macOS and Linux
([from PyPI](#from-pypi-windows-macos-linux)).

## Features

- **One-click diagnosis.** Seven checks run one after another; the window updates as each one finishes.
- **Three games.** *Dota / CS2 / Deadlock* at the top of the window, or `--game dota2`, `--game cs2`, `--game deadlock`:
  - the relays, the Game Coordinator, the verdict, the advice and the report are about that game;
  - picking another game clears the last result, which was about the old one.
- **A clear verdict:** whose side the problem is on (yours, your provider's, Valve's, or your PC / Steam
  client) and what to do next.
- **The whole picture in one window:**
  - the verdict stays in sight beside the checks (in a narrow window, above them);
  - four numbers: ping to your router, ping to Valve, packet loss and jitter;
  - *Where the problem is*: the path from your PC to Valve with the problem spot lit up (nothing is lit when the
    network is fine).
- **Your Wi-Fi or your provider?** Pings to your router show whether lag starts at home or past it, and the verdict names
  your Wi-Fi, your cable, your dial-up connection or your VPN when your system says which one you use.
- **Say what the game shows (optional).** Above *Start check*, pick the game's own message, such as "Searching…" /
  "Connecting…" in Dota 2, or "Lag in a match". When every check passes, the explanation and the first steps fit that
  screen; it is never saved or sent, and it never overrules what the checks found. In the terminal,
  `--cli --screen searching`, `--screen logging-in` (not in CS2, whose menu doesn't tell the two apart) or
  `--screen lag` says the same.
- **A report you can copy or save.** *Copy report* puts all results on the clipboard as plain text, headed by the
  app name and version; *Save report* writes the same text to a file. Evidence for your provider's support team.
- **No admin rights needed.** The app pings by itself, through the Windows `IcmpSendEcho` API or an ordinary user's ICMP
  socket on macOS and Linux:
  - no UAC prompt and no `sudo`;
  - no console window flashing up;
  - the results don't depend on the system's language.
- **Advice for your system.** Steps such as changing the DNS or checking the firewall are written for Windows, macOS or
  Linux, whichever you run.
- **GUI or terminal.** A PySide6 window by default; `--cli` prints the same checks in the terminal (from the
  Microsoft Store: the `wholagged-cli` command).
- **In your language.** Armenian, Russian or English, picked from your computer's language settings:
  - Armenian if Armenian is your Windows display language, your regional format, or one of the languages
    in Settings → Language (for example, because you type with the Armenian keyboard);
  - otherwise your system's display language decides: Russian for Russian, Belarusian, Kazakh and Kyrgyz,
    English for everything else;
  - on macOS and Linux the terminal's language (`LANG`) decides; when macOS sets none, the list in System Settings →
    General → Language & Region does, with Armenian first here too;
  - the ՀԱՅ / РУС / ENG buttons at the top of the window switch it at any time, even during a check: the
    results, the verdict and the copied report follow;
  - `--lang hy`, `--lang ru` or `--lang en` picks it at start, for the window and for `--cli`.
- **It remembers your choice.** The window opens with the language and the game you picked last. Both are kept on
  your computer only.
- **Works from the keyboard and with a screen reader.** Enter starts the check, Ctrl+Shift+C copies the report: see
  [Options and shortcuts](#options-and-shortcuts).
- **Quick links** to [steamstat.us](https://steamstat.us/) and to isdown.app's page about [Dota 2](https://isdown.app/status/dota-2) or
  [CS2](https://isdown.app/status/counter-strike-global-offensive), to compare with what other players are seeing.
- **No data collected.** The app sends nothing about you anywhere and keeps no history of checks: see the
  [privacy policy](https://wholagged.cholakhyanerik.workers.dev/privacy/).

## Requirements

- Windows 10 or 11 (for macOS and Linux, see [Platform support](#platform-support))
- From the Microsoft Store: nothing else.
- From PyPI or from source: [uv](https://docs.astral.sh/uv/) by Astral. **uv is required:**
  - install it on Windows with `winget install --id=astral-sh.uv -e -s winget`, then open a new terminal; or see
    [uv's install guide](https://docs.astral.sh/uv/getting-started/installation/);
  - the project is managed only with uv (`pyproject.toml` + `uv.lock`);
  - there is no `requirements.txt`, and `pip install` is not supported;
  - uv downloads Python 3.15 for you if you don't have it.

## Getting started

### From the Microsoft Store (Windows)

- [Get wholagged from the Microsoft Store](https://apps.microsoft.com/detail/9PLC0R4HZM6S): free, no Python or uv
  needed, and the Store keeps it up to date.
- It opens from the Start menu. For the terminal it adds the `wholagged-cli` command: the same checks, no window. Started
  outside a terminal (for example with Win+R), it waits for Enter before it closes.
- Or install it from the terminal with winget:

```powershell
winget install --id=9PLC0R4HZM6S -e -s msstore
```

### From PyPI (Windows, macOS, Linux)

wholagged is on [PyPI](https://pypi.org/project/wholagged/), so you don't need to clone anything.
Run it once, without installing:

```powershell
uvx wholagged                 # opens the window
uvx wholagged --cli           # runs in the terminal, no window
uvx wholagged --game cs2      # checks Counter-Strike 2 (dota2, cs2 or deadlock)
uvx wholagged --lang hy       # in Armenian, whatever the computer is set to (hy, ru or en)
```

Or install it as a command:

```powershell
uv tool install wholagged     # installs the wholagged command
wholagged                     # opens the window
wholagged --cli               # runs in the terminal, no window
uv tool upgrade wholagged     # updates to the newest version
```

- uvx keeps the version it downloaded first: `uvx wholagged@latest` checks for a newer one.
- The old name still works: `uvx dota-netcheck` runs the same app, and `uv tool install` also installs the
  `dota-netcheck` command.

### From source

For contributors, or to run code that isn't released yet. With nothing installed yet, start at
[Clean computer](#clean-computer). Before you change something, read
[CONTRIBUTING.md](https://github.com/cholakhyanerik/wholagged/blob/main/CONTRIBUTING.md).

```powershell
git clone https://github.com/cholakhyanerik/wholagged.git
cd wholagged
uv sync
uv run wholagged              # opens the window
```

Other commands:

```powershell
uv run wholagged --cli        # runs in the terminal, no window
uv run pytest                 # runs the tests (offline, uses a fake network)
uv run ruff check             # lints the code
uv run ty check               # checks the types
```

Updating an existing clone:

```powershell
git pull
uv sync
```

### Options and shortcuts

Options, for `wholagged` and, except `--cli`, for the Store's `wholagged-cli` too:

| Option | What it does |
|---|---|
| `--cli` | Runs the checks in the terminal, without a window |
| `--game dota2`, `cs2` or `deadlock` | The game to check. Without it: Dota 2, or in the window the one you picked last |
| `--screen searching`, `logging-in` or `lag` | What the game shows, so that the advice fits it (in the terminal only; CS2 has no `logging-in`) |
| `--lang hy`, `ru` or `en` | The language. Without it: your computer's, or in the window the one you picked last |
| `--help` or `-h` | Lists the options, in your language |
| `--version` | Shows the version |

`--game` and `--lang` count for that start only: the window keeps remembering what you picked in it.

Shortcuts in the window:

| Keys | What they do |
|---|---|
| Enter | Starts the check, or starts it again. If you moved to another button with Tab, it presses that button |
| Ctrl+Shift+C (⇧⌘C on a Mac) | Copies the report |
| Tab, Shift+Tab | Next and previous button |

### Troubleshooting

- `wholagged` isn't found after `uv tool install`: run `uv tool update-shell` once, then open a new terminal.
- `--lang` changes nothing, or the app isn't in your computer's language: uvx is still running a version it
  downloaded earlier. Run `uvx wholagged@latest` once (or `uv tool upgrade wholagged` if you installed it).
- The old `dota-netcheck` command says "Failed to spawn" after you update a clone older than v0.2.2
  (the rename to wholagged): run `uv sync --reinstall-package wholagged` once. The `wholagged` command works either way.

## What it checks

| # | Check | How | What it tells you |
|---|---|---|---|
| 1 | Home network | Finds your router in the routing table and whether Wi-Fi or a cable leads to it, then 10 pings to it | Ping, packet loss and jitter on your own Wi-Fi or cable: is a problem at home or past it? |
| 2 | Internet connection | TCP connection to port 443 on 1.1.1.1, 8.8.8.8 and 9.9.9.9 (plain IPs, no DNS) | Are you online at all? |
| 3 | DNS | Resolves `api.steampowered.com`, `steamcommunity.com` and `google.com` | Can your DNS find Steam? |
| 4 | Steam Web API | `ISteamDirectory/GetCMListForConnect` | Can you reach Valve, and does Valve answer normally? |
| 5 | Steam login servers | TCP connection to the 6 nearest connection manager (CM) servers | Can the Steam client log in? |
| 6 | The game's Game Coordinator | `IGCVersion_<app id>/GetServerVersion`; for Dota 2 and Deadlock also `GetClientVersion` and the game's version in Steam's files on your PC | Is the GC answering, is Valve switching it to another version, and is your game too old for it? (indirect check) |
| 7 | Valve's game network | ICMP ping to the SDR relays Valve lists for the game (`GetSDRConfig`), then 10 pings to each of the 3 fastest | Ping, packet loss, jitter and routing problems |

- No internet: the checks after it are skipped. The router check runs first, so it still shows whether your
  router answers.
- Your router's address is shown only when it is a private one (like `192.168.1.1`). A public address
  would point to you, so it is never shown or put in the report.
- The router ignores ping, or no router is found: the home network check is skipped, and the verdict is
  the same as without it. The one exception is no internet and no router: then the routing table says whether your computer
  isn't connected, or its dial-up connection or VPN has no internet.
- Your system doesn't say whether you're on Wi-Fi or a cable: the texts name both.
- The CM server list can't be fetched or has no usable server: check 5 tests Steam's web servers instead.
- Valve's data that doesn't look right (a malformed address, an odd name, a huge list) is skipped, and
  never blamed on you or your provider.
- A check crashes: it is marked as skipped, and the remaining checks still run.

## How the verdict is decided

The rules in [`verdict.py`](https://github.com/cholakhyanerik/wholagged/blob/main/src/wholagged/verdict.py) are checked from top to bottom, and the first one that matches decides the verdict:

1. No internet:
   - no router found → **your side**:
     - no way to the internet in the routing table → your computer isn't connected (cable, Wi-Fi, no address from the
       router, or a PPPoE / modem connection that is down)
     - your computer dials its connection itself (PPPoE, a modem, a built-in VPN) → that connection, or the provider
       behind it
     - all traffic goes into a VPN → the VPN, or the internet under it
     - the system doesn't say → the advice covers all of these
   - the router answers without loss → **your provider** (the internet stops past your router), or your VPN if the traffic
     goes through one
   - the router doesn't answer, or loses packets → **your side** (can't tell more)
2. DNS can't resolve Steam, or gives a local address instead of the real one for most login servers (an ad blocker, a
   changed hosts file, the provider's DNS) → **your side (DNS)**
3. HTTPS to Steam fails the certificate check → **your side** (wrong system clock, antivirus HTTPS scanning, a Wi-Fi login page or missing CA certificates; not your provider)
4. Valve answers with a 5xx error or an empty server list, or the GC reports `success=false` → **Valve's side**
5. The internet works, but no Steam server is reachable → **Valve or your provider** (check steamstat.us and try a phone hotspot)
6. Only some Steam servers are reachable → **provider, firewall or VPN**
7. Steam is reachable and 1.1.1.1 answers ping, but Valve's relays don't → **your provider's route to Valve**
8. Packet loss > 5%, ping > 150 ms or jitter > 30 ms to Valve's relays:
   - the router shows loss, a slow ping or jitter too → **your home network**: your Wi-Fi if your computer is on it, the
     cable or the router if it's on a cable (or the provider's first hop if that cable comes straight from the provider)
   - the first hop isn't a home router (a public or CGNAT address) and shows it too → **your provider**
     (unless downloads fill the line)
   - the router answers quickly with no loss → **your provider**, or your VPN if the traffic goes through one (unless
     downloads at home fill the line; on Wi-Fi, a cable test confirms it). For packet loss only from 21% on: less can
     slip past the router's 10 pings
   - otherwise (the router wasn't measured, or lost one reply) → **connection quality** (your side)
9. No network rule above matched, but the Dota 2 or Deadlock installed on your PC is older than the GC accepts → **your computer**
   (the GC doesn't let the game in until Steam updates it; the advice starts with restarting Steam)
10. No network rule above matched, but the GC's deployed version differs from the running one → **Valve's side**
    (Valve is switching the GC to another version, and logins can hang while it restarts)
11. Only the router row warns → **only the router** (or the first hop) answered unevenly, and nothing past it showed a
    problem (many routers answer ping last); for a home router the advice starts with the Wi-Fi or the cable
12. Everything passes → **the network is fine**. A Game Coordinator that still hangs is most often Valve's
    (overloaded or restarting, which can't be seen from outside), so the advice starts with steamstat.us; if
    it's green there, the PC or the Steam client. If you said what the game shows, only this verdict's explanation
    and steps follow it: a game that is still connecting starts with Steam being online, one that is logging in
    keeps steamstat.us first, and a lag starts with running the check again while it happens

The rules are the same for every game. Only the texts differ: the game's own messages, its program and its region setting.

Each verdict comes with practical advice, for example:

- restart the router;
- switch DNS to 1.1.1.1 / 8.8.8.8;
- allow `steam.exe` and the game (`dota2.exe`, `cs2.exe` or `deadlock.exe`) through the firewall;
- test over a phone hotspot;
- verify the game files.

## Limitations

- **The Game Coordinator is checked indirectly,** through the Web API: a direct check needs a Steam login.
  If that endpoint changes, the check is skipped and Valve is not blamed.
- **A green GC row means the GC answers, not that it lets players in.** When it's overloaded or restarting,
  the game can't log in while the Web API still answers. Only a switch to another GC version, or a game
  that's too old for it, shows.
- **CS2's versions aren't compared.** Valve doesn't publish them, so an outdated CS2 and a switch of its GC don't show.
- **Your Dota 2's or Deadlock's version comes from Steam's files,** on your computer only (the privacy policy says what
  is read). It is a hint: any user of the PC can edit those files, so it never overrides what the network checks found.
  If the game or Steam isn't found, that part is skipped.
- **The tool only opens steamstat.us in your browser** and never reads its data: that endpoint is not a
  public API, and its owners ask people not to use it.
- **ICMP blocked on your network:** relay ping can't be measured, and that check is skipped.
- **A connection that stalls:** each step has a time limit, and once Steam's DNS or Valve stops answering, the later
  requests wait less. The run then usually ends in under half a minute; on a very slow line it can take up to a minute.
- **No router to measure:** a PC that dials the internet itself (PPPoE, L2TP, a mobile broadband modem) or
  uses Windows' built-in VPN has no router the app can name, so the home network check is skipped. The same goes for a Mac
  whose VPN takes all traffic.
- **A VPN isn't always visible:** some VPN programs, WireGuard on Linux among them, don't show in the main routing table.
  The verdict then still names a VPN as one of the possible causes.

## Platform support

The checks and the verdict are the same on every platform; the advice is written for your system.

| Platform | Status | Where to get it |
|---|---|---|
| Windows 10 / 11 | ✅ Supported | Microsoft Store or PyPI |
| Linux | ✅ Supported | PyPI |
| macOS | ✅ Supported | PyPI |

### Known issues (fixes planned)

- **A Linux that keeps ping from ordinary users** (`net.ipv4.ping_group_range` leaves your group out): the app uses the
  `ping` command instead, so that has to be installed.
- **Fewer test runs on macOS.** Every code change is tested on Windows and Linux; on macOS only pull requests and
  runs started by hand.

### Minimum system versions

These come from the PySide6 wheels in `uv.lock`; the PyPI package stays on the same Qt minor version:

- macOS 14 Sonoma or newer
- Linux x86_64 with glibc 2.34+ (for example Ubuntu 22.04+, Debian 12+)
- Linux ARM64 with glibc 2.39+ (for example Ubuntu 24.04+)
- On Linux with X11, the window also needs some system packages. A desktop usually has most of them already, a minimal
  system none. On Debian/Ubuntu: `sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0 libegl1`

## Clean computer

From a computer with nothing installed to the app running from its source code. Git and uv are enough for that; the other
programs are for single parts of the project.

| Program | Version | What for |
|---|---|---|
| [Git](https://git-scm.com/) | 2.31 or newer | The code. Before the first commit it asks for your name and email |
| [uv](https://docs.astral.sh/uv/) | 0.13 or newer | Python, the packages and every command of the project |
| Python | 3.15 | Nothing to do: uv downloads it if the computer doesn't have it |
| [GitHub CLI](https://cli.github.com/) | 2.28 or newer | Only to push and release: sign in once with `gh auth login` |
| [Node.js](https://nodejs.org/) | 22.19 or newer | Only to deploy the website: [the steps](https://github.com/cholakhyanerik/wholagged/blob/main/.claude/rules/web.md) |
| Windows SDK | 10.0.26100 or newer | Only to pack the Microsoft Store's package by hand: [the steps](https://github.com/cholakhyanerik/wholagged/blob/main/.claude/rules/windows-build.md) |
| Google Drive | any | Only for the author: the private copy of what isn't on GitHub |

The commands are for PowerShell on Windows 10 or 11:

- a freshly installed Windows may not have winget yet: get [App Installer](https://apps.microsoft.com/detail/9nblggh4nns1) from
  the Microsoft Store;
- on macOS and Linux, take Git and uv from their websites; the other commands are the same, in a folder of your choice;
- Linux with X11 also needs `libxcb-cursor0`, sometimes more ([Minimum system versions](#minimum-system-versions)).

1. Install the programs. Then close the terminal and open a new one, or it won't find them:

```powershell
winget install --id=Git.Git -e -s winget
winget install --id=astral-sh.uv -e -s winget
winget install --id=GitHub.cli -e -s winget             # only to push and release
winget install --id=OpenJS.NodeJS.LTS -e -s winget      # only for the website
winget install --id=Google.GoogleDrive -e -s winget     # only for the author
```

2. Only the author: sign in to Google Drive and wait for the folder `G:\My Drive\dev` (the drive's letter may differ).

3. Get the code and the private files (only the author has them), install what the project needs, and start the app:

```powershell
git clone https://github.com/cholakhyanerik/wholagged.git C:/dev/wholagged
cd C:/dev/wholagged
uv run --no-project python "G:/My Drive/dev/private_sync.py" restore .    # only for the author
uv sync                       # installs exactly what uv.lock lists
uv run wholagged              # opens the window (close it to go on)
```

4. Check that everything works:

```powershell
uv run ruff check             # "All checks passed!"
uv run ty check               # "All checks passed!"
uv run pytest                 # the last line says "passed" and no "failed" (offline, about a minute)
uv run wholagged --cli        # seven checks and a verdict (needs the internet)
```

The `restore` line is for the author's own computers; the app, the tests and the build don't need it:

- the last line it prints says `[OK]`;
- run it before the first session of an AI agent in the project's folder: it also brings back the agents' notes.

## Project structure

```text
src/wholagged/
  __init__.py   entry point (GUI by default, --cli for the terminal, --game and --lang to pick the game and the
                language, --screen with --cli)
  games.py      the games: what differs between Dota 2, CS2 and Deadlock (Valve's addresses, names, screens)
  checks.py     the seven network checks (standard library only)
  icmp.py       ping: IcmpSendEcho on Windows (ctypes), an ICMP socket on macOS and Linux
  gateway.py    finds your router in the routing table, and whether Wi-Fi, a cable, a dial-up link or a VPN is in use
  game_install.py finds the installed game's version in Steam's files (reads only, sends nothing)
  verdict.py    turns the check results into a verdict
  report.py     plain-text report
  models.py     data classes: CheckResult, Verdict, Status, Side
  gui.py        PySide6 window
  console.py    for the terminal: the --help text, and the wait for Enter when a double click opened it
  i18n.py       translations: t(key) in the current language (hy / ru / en)
  locales/      the text catalogues: hy.py (the source), ru.py, en.py
  icons/        the window's icon in every size (made by packaging/icon/make_icons.py)
tests/
  fakes.py            fake network with switches to break each part
  test_scenarios.py   end-to-end scenarios: break one thing, expect one verdict
  test_games.py       the same for each game: only its own addresses, its own names in the texts, --game
  test_parsing.py     parsing of Valve's API responses
  test_net_helpers.py HTTP error handling, ping (the echo packet, the socket, the command), version sync
  test_net_limits.py  deadlines, redirects, answers cut off in the middle, local addresses from DNS
  test_gateway.py     finding the router, Wi-Fi, a dial-up link and a VPN on Windows, Linux and macOS
  test_game_install.py finding a game's version in sample Steam folders, never opening a network path
  test_docs.py        README, SECURITY.md and website commands are on a reviewed list; language, section, file and report links work
  test_web.py         the website: security headers, no scripts, the privacy policy names every host
  test_alias.py       the dota-netcheck package stays an empty alias
  test_packaging.py   dependencies stay on the tested Qt version
  test_windows_build.py the Windows build: its two programs, what it leaves out, the build group
  test_msix.py        the Microsoft Store package: its manifest, capabilities, logos, license texts and NOTICES.txt
  test_store_listing.py the Microsoft Store listing: the Store's limits and rules, the same layout in every language,
                      and screenshots that show the current texts
  test_store_submit.py  sending a release to the Store, against a fake Store API (no network)
  test_workflows.py   the GitHub Actions workflows: pinned actions, no secret in a script
  test_icons.py       the icon files: their sizes, formats and colour
  test_i18n.py        translation lookup, placeholders and fallbacks
  test_console.py     --help and --version, and when the terminal program waits for Enter
  test_gui.py         the window: language switcher, game selector, ring, numbers, path, layout (on Qt's
                      offscreen platform)
  test_claude_hooks.py the hooks that check an AI agent's work in this repo
  test_antigravity.py the same hooks as Gemini gets them in Antigravity
  test_claude_md.py   keeps CLAUDE.md short and the same as AGENTS.md and GEMINI.md, and its rules files valid
alias/dota-netcheck/  the dota-netcheck package (the old name): only installs wholagged
packaging/icon/       the app icon: wholagged.svg (the source) and make_icons.py (renders every size)
packaging/windows/    the Windows build (PyInstaller): wholagged.exe and wholagged-cli.exe in one folder,
                      their .ico, and make_msix.py, which packs them for the Microsoft Store (msix/: the
                      manifest and the logos; licenses/: the license texts the package carries);
                      install_test.ps1 installs the package on a CI machine and runs it
packaging/store/      the Microsoft Store listing in English, Armenian and Russian, its screenshots
                      (make_screenshots.py), its logos and wide picture (made by make_icons.py) and submit.py,
                      which sends each release to the Store
web/                  the website on Cloudflare: the privacy policy in three languages
.claude/, .agents/    rules, skills and hooks for AI agents: one setup for Claude Code and Gemini
```

Development notes:

- how to contribute: [CONTRIBUTING.md](https://github.com/cholakhyanerik/wholagged/blob/main/CONTRIBUTING.md), and the
  [Contributor License Agreement](https://github.com/cholakhyanerik/wholagged/blob/main/CLA.md) every pull request agrees to;
- planned work: [TASKS.md](https://github.com/cholakhyanerik/wholagged/blob/main/TASKS.md);
- the history of changes: [CHANGELOG.md](https://github.com/cholakhyanerik/wholagged/blob/main/CHANGELOG.md);
- the rules for contributors and AI agents: [CLAUDE.md](https://github.com/cholakhyanerik/wholagged/blob/main/CLAUDE.md), with the details in [`.claude/rules/`](https://github.com/cholakhyanerik/wholagged/blob/main/.claude/rules/).
  [AGENTS.md](https://github.com/cholakhyanerik/wholagged/blob/main/AGENTS.md) and [GEMINI.md](https://github.com/cholakhyanerik/wholagged/blob/main/GEMINI.md) are the same text for other agents.

## Roadmap

The checker is free for personal use, and all of its source code, including the future Pro version, will stay public.

Planned:

- **Background monitoring (paid Pro version):** record ping and packet loss for the whole day, show graphs,
  and build a PDF report you can send to your provider as evidence.

### Transparency

In the future, the app may suggest a third-party service, such as a gaming route optimizer, and some of these
suggestions may be affiliate links. If that happens, these suggestions will:

- always be clearly marked as a recommendation and as an affiliate link;
- appear only when the verdict points to your provider's route or an unstable connection, where such a service can actually help;
- never appear when the problem is on Valve's side, on your Wi-Fi or on your PC;
- never change the verdict itself. The verdict logic is public in [`verdict.py`](https://github.com/cholakhyanerik/wholagged/blob/main/src/wholagged/verdict.py), so anyone can check this.

## Support the project

If this tool saved you some frustration while waiting in the queue, you can support its development on GitHub Sponsors:

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor-%E2%9D%A4-EA4AAA?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/cholakhyanerik)

## Security

Found a vulnerability in the app, its releases or the website? Please don't open a public issue:

- [report it privately on GitHub](https://github.com/cholakhyanerik/wholagged/security/advisories/new);
- [SECURITY.md](https://github.com/cholakhyanerik/wholagged/blob/main/SECURITY.md) says what to include and what is in scope.

## License

wholagged is **source-available** under the [PolyForm Noncommercial License 1.0.0](https://github.com/cholakhyanerik/wholagged/blob/main/LICENSE).
The code is public, but it is not open source in the OSI sense.

- ✅ **Free for noncommercial use:** personal use, gaming, hobby projects and study, and use by charities,
  schools and other noncommercial organizations. You may change the code and share it, as long as it stays
  noncommercial and comes with the license.
- ❌ **Commercial use requires a separate license from the author.** This includes selling the software or
  anything based on it, offering it as a paid service, and using it inside a business (for example, a computer club or an office).
- 📦 **The Windows app bundles parts under their own licenses:** Python (PSF License), and Qt and Qt for Python
  (GNU LGPL v3). Their license texts come with it, in the `licenses` folder where it is installed, with
  `NOTICES.txt`, which lists every part with its version, license and source, and the third-party code inside
  Qt (such as zlib, PCRE2, FreeType and HarfBuzz), each with its own license.

For a commercial license, [open an issue](https://github.com/cholakhyanerik/wholagged/issues) or contact the author on GitHub.

## Disclaimer

Dota 2, Counter-Strike 2, Deadlock and Steam are names and trademarks of Valve Corporation. This project is not affiliated with or endorsed by Valve.

# TASKS

The task board for **wholagged**, kept like a Jira/Trello board. It is updated in every session
([CLAUDE.md](CLAUDE.md) rule 5): a finished card is deleted (its history goes to
[CHANGELOG.md](CHANGELOG.md)), new work is added as small cards, and the order of **To Do** is the
priority order.

**Card format:** `### WL-<id> · <title>`, then `type · priority · size · epic · depends on`, one line
on why, and acceptance criteria.
Types: `feature` `ux` `chore` `test` `ci` `docs` `security`. Priority: `P1` needed for v1.0, `P2`
should be in v1.0, `P3` nice to have. Size: `XS` ≤ 30 min, `S` ≤ 2 h. Bigger cards are split before
work starts. Bugs are never filed here: they are fixed in the session that finds them.

## Milestone v1.0: wholagged 1.0 on the Microsoft Store

Definition of done:
- the app, the package and the command are called **wholagged**;
- the UI, the verdicts and the report are available in **Armenian, Russian and English**, picked from
  the OS and switchable;
- it tells a **Wi-Fi / router** problem apart from a **provider** problem (gateway ping);
- it covers **Dota 2, CS2 and Deadlock**;
- it runs on Windows 10/11, and on macOS/Linux with native ping and per-platform advice;
- CI runs on every code push (cheaply) and is green on Windows and Linux;
- it is published on the **Microsoft Store** with an AM/RU/EN listing and a privacy policy page.

Epics: `CI` · `BRAND` · `I18N` · `XPLAT` · `NET` · `GAMES` · `UX` · `STORE` · `QUALITY`

---

## In Progress

_Nothing in progress._

---

## To Do

### WL-123 · The Windows build carries its license texts
`security` · `P1` · `S` · STORE · depends on: —
Found in the WL-119 audit: the MSIX holds no license text at all (`APP_FILE_TYPES` allows no `.txt`), while it
bundles Python (PSF) and Qt, PySide6 and Shiboken (LGPL v3, whose §4 asks for a notice and the GPL and LGPL texts
with every copy). The Qt wheels ship only Qt's commercial license file, and uv's managed Python (CI) has a shorter
`LICENSE.txt` than python.org's (no libffi, no Apache text), so the texts must come from the repo.
- [ ] `make_msix.py` writes `licenses/` into the layout: wholagged's `LICENSE`, the bundled Python's
      `LICENSE.txt` (stop if missing), and `LGPL-3.0.txt` + `GPL-3.0.txt` committed verbatim under
      `packaging/windows/licenses/` (Git for Windows' `COPYING3` is a local GPL-3.0 copy; LGPL-3.0 from gnu.org,
      read in full before committing)
- [ ] `NOTICES.txt` names each bundled component with its version and license, and where Qt's and PySide6's
      source is; every file in the app folder is attributed to one (Python, OpenSSL, libffi, MSVC runtime, Qt,
      PySide6, Shiboken, PyInstaller's bootloader), and an unattributed one stops the build like `APP_FILE_TYPES`
      (the v0.9.6 package's 57 files are the starting list); `test_msix.py` covers it

### WL-124 · Third-party notices for the libraries inside Python's and Qt's binaries
`security` · `P1` · `S` · STORE · depends on: WL-123
Python's extension modules link OpenSSL (Apache-2.0), libffi, expat, bzip2, xz, zstd, mpdecimal and the Unicode
data; Qt's DLLs and image plugins hold freetype, harfbuzz, libpng, libjpeg, libtiff, libwebp, pcre2, zlib,
double-conversion, md4c and more. Their licenses ask for their notice with every copy.
- [ ] the list for the shipped files, from Qt 6.12's "Licenses used in Qt" and the PySide6 wheels' SBOMs
      (`dist-info/sboms/`), checked against the built folder
- [ ] their verbatim texts and copyright lines in `NOTICES.txt`; a test that every component it names has a text

### WL-120 · Store screenshots in en, hy and ru
`docs` · `P1` · `S` · STORE · depends on: —
Split from WL-85. A listing needs at least one desktop screenshot: PNG, 1366 × 768 or larger, up to 10, a
caption of up to 200 characters each, no added logos or marketing text (Partner Center's rules); critical
content in the top two thirds.
- [ ] a script renders the real window offscreen with FakeNet scenarios (a provider verdict, a home network
      verdict, all fine, Valve's side) in each language into `packaging/store/screenshots/<lang>/`
- [ ] a `## Screenshot captions` field in each `packaging/store/<lang>.md` (one per image, in order);
      `test_store_listing.py` checks the sizes and that every caption has its image

### WL-121 · Store app tile icon (300 × 300) from the icon source
`docs` · `P1` · `XS` · STORE · depends on: —
Split from WL-85. For an app (not a game) Partner Center's Store logos are a 1:1 app tile icon, 300 × 300,
"strongly recommended" (it replaces the package's icon on Store pages); box art and poster art are for games.
- [ ] `make_icons.py` writes `packaging/store/AppTileIcon-300.png` from `packaging/icon/wholagged.svg`;
      `test_icons.py` pins its size and that it comes from the same run

### WL-117 · First Store submission
`chore` · `P1` · `S` · STORE · depends on: WL-120, WL-121, WL-123, WL-124
The name is reserved in Partner Center (an *MSIX or PWA app*, Store ID `9PLC0R4HZM6S`); the product stays a
draft until it has a package. Partner Center needs the owner's login, so the owner clicks and the session
guides and fills in the texts.
- [ ] *Pricing and availability*: free, all markets; *Properties*: category Utilities & tools, the privacy
      URL `https://wholagged.cholakhyanerik.workers.dev/privacy/`
- [ ] *Age ratings*: the IARC questionnaire (no user content, no purchases, no data shared)
- [ ] *Packages*: the MSIX from `store.yml`'s run for the release (artifact `msix`, 3 days; its install test
      green); *Submission options*: why the app needs `runFullTrust` (a restricted capability): a desktop
      program that pings and reads the routing table
- [ ] *Store listings* in en, hy and ru from `packaging/store/` (WL-119 to WL-121), then submit for certification

### WL-118 · Store secrets in a `store` environment that only `v*` tags may use
`security` · `P2` · `XS` · STORE · depends on: —
Found in the WL-83 audit: repository secrets reach any workflow on any branch, so a writer's branch that edits
`store.yml` and is dispatched could print them. GitHub never returns a secret's value, so they must be entered
again from Partner Center's *Product identity* page: do it in WL-117's Partner Center session.
- [ ] environment `store` with a deployment policy for tags `v*` only (like `pypi`); the three values set with
      `gh secret set --env store` from stdin, then the repository secrets deleted; `test_workflows.py` checks it
- [ ] only the Store packing and upload run in a job with `environment: store` (it gets the build folder from
      the build job, or builds again: measure), so manual runs from a branch keep their install test (WL-115)
- [ ] before storing, each value is checked with the guard's `contains_private()` (`~/.claude/private-patterns.txt`):
      the artifact's manifest holds them unmasked

---

## Backlog (v1.0)

### WL-3 · macOS job on pull requests and manual runs only
`ci` · `P2` · `XS` · CI · depends on: WL-1
macOS minutes are the most expensive, so not on every push.
- [ ] a `macos-latest` job on `pull_request` / `workflow_dispatch` only, green

### WL-4 · Dependabot for GitHub Actions versions (monthly, grouped)
`security` · `P2` · `XS` · CI · depends on: WL-1
- [ ] `.github/dependabot.yml`: `github-actions` ecosystem, monthly, one grouped PR

### WL-5 · Harden the repo's Actions settings
`security` · `P2` · `XS` · CI · depends on: WL-1
Found in the WL-1 audit: after one merged PR, a contributor's next PR can rewrite `ci.yml` and run without
approval, and SHA pinning is a convention, not enforced.
- [ ] fork PR approval policy `all_external_contributors`
- [ ] `sha_pinning_required: true`, after checking that GitHub's own "Dependency Graph" runs still succeed
- [ ] a tag ruleset for `v*`: no deletion, no force update, and only the Repository admin role may create
      them (bypass), so task tags still work. The `pypi` environment trusts these tag names (WL-15 audit)
- [ ] immutable releases on (`gh api -X PUT repos/cholakhyanerik/wholagged/immutable-releases`), so a
      published release's tag can't be moved (WL-15 audit)
- [ ] allowed actions limited to GitHub's own (`actions/*`) and `astral-sh/setup-uv` (WL-83 audit: today
      `allowed_actions: all`; the tests check pins only in files that pass CI, not in a dispatched branch)
- [ ] settings listed in CLAUDE.md rule 9 and `.claude/rules/ci.md`

### WL-33 · Remember the chosen language
`ux` · `P2` · `XS` · I18N · depends on: —
- [ ] stored with `QSettings`; an explicit `--lang` wins over the stored value
- [ ] the privacy policy (`web/public/`, three languages, new date) says the language is stored on the computer
      only; redeploy the site

### WL-108 · Translated `--help`
`ux` · `P3` · `XS` · I18N · depends on: WL-31
Now that there is a real option, `wholagged --help` should list `--cli` and `--lang` instead of opening the
window (WL-31 review).
- [ ] `--help` / `-h` prints the options in the current language (`cli.help`) and exits 0; tests

### WL-40 · Per-platform advice (Windows / macOS / Linux)
`feature` · `P2` · `S` · XPLAT · depends on: WL-24
- [ ] firewall, DNS-flush, adapter and process-name tips have macOS and Linux variants; tests per platform
- [ ] README known issue "Advice is Windows-specific" removed

### WL-107 · macOS: pick the language from the system settings, not only from `LANG`
`feature` · `P2` · `XS` · XPLAT · depends on: —
An app started outside a terminal (from Finder, or later as a `.app`) has no `LANG`, so `system_language()`
gives English there. Terminal.app sets `LANG`, so `uvx wholagged` started from it is fine.
- [ ] read the preferred languages (`AppleLanguages`: CoreFoundation via ctypes, or
      `defaults read -g AppleLanguages` with a fixed argv and a timeout) when no POSIX variable names one;
      unit tests with sample output

### WL-41 · Native unprivileged ICMP on Linux and macOS
`feature` · `P2` · `S` · XPLAT · depends on: —
No `ping` subprocess and no output parsing.
- [ ] `SOCK_DGRAM` + `IPPROTO_ICMP` echo with timeout; falls back to the `ping` command when the OS
      refuses (Linux `net.ipv4.ping_group_range`)

### WL-42 · Unit tests for the ICMP echo packet (build, checksum, parse)
`test` · `P2` · `XS` · XPLAT · depends on: WL-41

### WL-43 · Update the platform table and known issues after XPLAT
`docs` · `P2` · `XS` · XPLAT · depends on: WL-40, WL-41, WL-3

### WL-109 · Skip TAP VPN adapters when finding the router on Windows
`feature` · `P3` · `XS` · NET · depends on: —
A full-tunnel VPN on a TAP adapter (interface type 6, like Ethernet) that replaces the default route with
its own next hop is still taken for the router (WL-51 decision), so its tunnel is measured as "home network".
- [ ] `GetIfEntry2` (`MIB_IF_ROW2`, checked against the live API once) for the best route's interface;
      `HardwareInterface` false and not Hyper-V's vEthernet → fall back to the table like a WireGuard adapter

### WL-110 · Tell Wi-Fi from a cable for the home network verdict
`feature` · `P2` · `S` · NET · depends on: —
A private next hop can be the provider's (a cable straight from the provider with `10.x` addresses), so the
home network verdict (WL-52) also names "the provider's first hop". On Wi-Fi the first hop is always the home
access point, so the verdict could say "your Wi-Fi" outright.
- [ ] `data["wifi"]` from the default route's interface type (Windows: `interface_type(luid) == 71`;
      Linux: `/sys/class/net/<if>/wireless`; macOS: later), never raising; tests with sample tables
- [ ] `home_network` names the Wi-Fi when `wifi` is set, and its advice starts with the cable test

### WL-111 · Tell "no route" from a dial-up link in the home network check
`feature` · `P3` · `S` · NET · depends on: —
`no_gateway` covers both a PC with no network and one that dials PPPoE / a modem / Windows' built-in VPN
itself, so WL-52's no-internet verdict has to name every cause.
- [ ] a new `data["dial_up"]` flag (old flags unchanged) when the winning default route is a dial-up link,
      on Windows, Linux and macOS, never raising; tests with sample tables
- [ ] no internet + `dial_up` → "the dial-up connection or the provider behind it is down"; a true "no
      route" → "not connected (cable / Wi-Fi)"

### WL-53 · Time the Steam CM connection without the DNS lookup
`chore` · `P3` · `XS` · NET · depends on: —
- [ ] resolve first, then time only `connect()`; same fallback over all addresses as today

### WL-54 · Reuse one ICMP handle per thread on Windows
`chore` · `P3` · `XS` · NET · depends on: —
- [ ] `IcmpCreateFile` once per worker thread instead of once per ping; same results

### WL-98 · Never follow a redirect out of HTTPS
`security` · `P2` · `XS` · NET · depends on: —
Found in the WL-23 audit: `urlopen`'s default opener follows a 3xx from Valve's https URL to `http://` or
`ftp://`, after which anyone on the path controls the JSON.
- [ ] one module-level opener whose redirect handler refuses any target that isn't `https` (the 3xx then
      becomes `HttpFailure` with its status); https → https redirects still work
- [ ] unit tests for the handler; TLS verification and timeouts unchanged

### WL-99 · Total deadline for each HTTP request and DNS lookup
`security` · `P2` · `S` · NET · depends on: —
Found in the WL-23 audit: `timeout=` applies to each socket call, so a middlebox trickling a segment every
few seconds keeps `resp.read()` going far past `HTTP_TIMEOUT_S`, and `getaddrinfo` has no timeout at all.
- [ ] `http_get_json` reads in chunks against a monotonic deadline and raises `HttpFailure(error.timeout)`
- [ ] DNS lookups (`_resolve`, `tcp_probe`) give up after a bounded time without blocking the run
- [ ] the run stays within 10–20 s with a trickling fake server; offline tests

### WL-100 · Probe a Steam login server only at public addresses
`security` · `P3` · `XS` · NET · depends on: WL-53
Found in the WL-23 audit: `_host()` refuses `localhost` and numeric tricks, but a real DNS name can still
resolve to 127.0.0.1 or a LAN address, where the Steam client's own ports would answer.
- [ ] resolve each CM host once (with WL-53) and connect only to addresses that pass `_ipv4()`; a host with
      none counts as unusable, like a malformed one

### WL-60 · Game model: Dota 2, CS2, Deadlock
`feature` · `P2` · `S` · GAMES · depends on: WL-11
- [ ] a `Game` record (name, appid 570 / 730 / 1422450, SDR and GC URLs); Dota 2 stays the default

### WL-61 · Relay list and GC check for the selected game
`feature` · `P2` · `S` · GAMES · depends on: WL-60
- [ ] `GetSDRConfig?appid=<game>`; the GC check is SKIP for a game without a public GC endpoint

### WL-62 · Game selector in the window and `--game` in the CLI
`ux` · `P2` · `S` · GAMES · depends on: WL-61
- [ ] `--game dota2|cs2|deadlock`; a selector in the header next to the language switcher

### WL-63 · Game-specific advice texts in three languages
`feature` · `P2` · `S` · GAMES · depends on: WL-62, WL-29
- [ ] "verify game files", process names and launch options per game

### WL-70 · Keyboard shortcuts
`ux` · `P2` · `XS` · UX · depends on: —
- [ ] Enter starts / restarts the check, Ctrl+Shift+C copies the report; shown in button tooltips

### WL-71 · Show elapsed seconds while checking
`ux` · `P3` · `XS` · UX · depends on: —

### WL-72 · Accessible names for status dots and buttons
`ux` · `P2` · `XS` · UX · depends on: WL-26
- [ ] `setAccessibleName` / `setAccessibleDescription` so a screen reader reads each row's status

### WL-73 · Minimum window size and High-DPI check
`ux` · `P2` · `XS` · UX · depends on: —
- [ ] nothing is cut off at 125 % and 150 % scaling or at the minimum size

### WL-74 · "Save report" to a text file
`ux` · `P2` · `XS` · UX · depends on: —

### WL-75 · About dialog
`ux` · `P2` · `XS` · UX · depends on: WL-10
- [ ] version, license (noncommercial), GitHub and Sponsors links
- [ ] names the bundled open-source parts (Qt, PySide6: LGPL v3; Python) and opens the package's `licenses/` (WL-123)

### WL-122 · Store hero image (16:9) from the icon source
`ux` · `P3` · `XS` · STORE · depends on: WL-121
Partner Center recommends a 16:9 "super hero art" (1920 × 1080 PNG) for every app: the main image at the top of
the listing on Windows 10. It must not hold the product's name or other text (Microsoft Learn, WL-119).
- [ ] `make_icons.py` renders it from `packaging/icon/wholagged.svg` on the accent colour (no text), into
      `packaging/store/`; `test_icons.py` pins its size

### WL-112 · Keep the terminal program's window open when it was double-clicked
`ux` · `P3` · `XS` · STORE · depends on: —
`wholagged-cli.exe` started from Explorer gets a console of its own, which closes the moment the verdict is
printed.
- [ ] when the console belongs to this process alone (`GetConsoleProcessList` returns 1), wait for Enter
      after the verdict, with a translated prompt; never from a terminal or with redirected output

### WL-86 · `--version` command-line option
`feature` · `P3` · `XS` · STORE · depends on: —

### WL-90 · Decide on `ruff format`
`chore` · `P3` · `XS` · QUALITY · depends on: WL-1
- [ ] either one reformat commit plus a format check in CI, or a logged decision not to

### WL-91 · Type checking with `ty` (Astral)
`chore` · `P3` · `S` · QUALITY · depends on: WL-1
- [ ] `ty check` clean; added to CI and to the Stop hook

### WL-92 · Window tests on the Linux runner too
`test` · `P2` · `XS` · QUALITY · depends on: —
`tests/test_gui.py` builds the real window on Qt's offscreen platform, but skips off Windows: on `ubuntu-latest`
Qt needs system libraries, and a Qt that can't load its platform may abort the process instead of raising.
- [ ] `ci.yml` installs `libegl1` and `libxkbcommon0` on Linux (check the budget in `.claude/rules/ci.md`), and
      `test_gui.py` drops its `win32` skip; it still skips cleanly where `import PySide6.QtWidgets` fails

### WL-113 · The window never stays on "Running…" if the verdict crashes
`chore` · `P3` · `XS` · QUALITY · depends on: —
`run_checks()` turns a crashing check into a result, but `decide()` in `CheckWorker.run` has no such guard: an
exception there would leave the main button disabled for good (WL-32 review; no known way to trigger it).
- [ ] `all_done` always arrives: on an exception the rows stay, the main button works again, *Copy report*
      copies the results without a verdict (`build_report(results, None)` already supports it); a test

### WL-95 · Test the Windows ctypes ping on the Windows runner
`test` · `P2` · `XS` · QUALITY · depends on: —
Found in WL-2: CI runs on Windows, but FakeNet replaces `icmp.ping`, so `_ping_windows` (`IcmpSendEcho`)
is never executed by any test.
- [ ] a Windows-only test (`skipif` elsewhere) loads `iphlpapi.dll` via `_load_iphlpapi()` and pings
      `127.0.0.1` through `_ping_windows`, getting a number; loopback only, so the suite stays offline
      (hosted runners block outbound ICMP). If loopback ICMP fails on the runner, check the reply parsing
      with a fake reply buffer instead
- [ ] a timeout or unreachable reply returns `None`, not an exception

### WL-97 · Test that the translated READMEs keep the English structure
`chore` · `P3` · `XS` · QUALITY · depends on: —
README changes are mirrored by hand (the `translator` subagent); nothing catches a missed section or list.
Found in WL-96.
- [ ] a test compares `README.md` with `README.hy.md` and `README.ru.md`: the same
      number of `##` / `###` headings, table rows, code blocks and links, and identical code blocks
- [ ] passes on the current files

### WL-114 · The guard stops npm and npx runs that could execute unreviewed code
`security` · `P2` · `XS` · QUALITY · depends on: —
Found in the WL-84 audit: the website's Wrangler runs with the owner's Cloudflare login, and `npx` falls back
to a global, cached or `C:\node_modules` copy; npm install scripts run by default.
- [ ] `guard.py` blocks `npx` (the rules use `node node_modules/wrangler/bin/wrangler.js`) and
      `npm i|install|ci|add|update` without `--ignore-scripts`, also nested in `bash -c` / `powershell`; tests

### WL-93 · SECURITY.md
`security` · `P2` · `XS` · QUALITY · depends on: —
- [ ] how to report a vulnerability privately (GitHub private vulnerability reporting enabled)

### WL-94 · CONTRIBUTING.md with a CLA
`docs` · `P2` · `S` · QUALITY · depends on: —
External contributions need a CLA so commercial licences can still be sold.
- [ ] contribution rules (uv, tests, languages) and the CLA text; PR template checkbox

---

## Later (after v1.0)

Epics that get split into cards when they are pulled into a milestone.

- **PRO · Background monitoring (paid).** Ping and loss to relays and the router all day, local storage,
  graphs, and a PDF report for the provider.
- **AFF · Recommendations.** Optional third-party suggestion, only for provider-route or packet-loss
  verdicts, clearly marked as a recommendation and an affiliate link, with tests proving it never changes
  the verdict (README → Transparency).
- **IPv6** checks next to IPv4.
- **Light theme** that follows the OS.
- **Cancel** button for a running check.
- **Custom domain** for the website (Cloudflare Registrar), when the owner decides to buy one: point the
  site at it, redirect the `workers.dev` address there, update the privacy-policy links in the READMEs and
  the Store listing, and revisit HSTS `preload`.

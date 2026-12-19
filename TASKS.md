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

### WL-150 · Send 0.10.1 to the Microsoft Store
`chore` · `P1` · `XS` · STORE · depends on: —
The GC fix (WL-145) is on PyPI; Store players get it only with a new submission, and Partner Center needs the owner's
login. The release run's `msix` artifact is kept 3 days (until 2026-12-22) and is saved on the owner's PC in
`C:/tmp/wholagged-store/0.10.1/`.
- [ ] package uploaded; in all three listings the two changed screenshots (`3-valve`, `4-all-fine`), the 4th caption and
      "What's new" (from the CHANGELOG's 0.10.1); submitted for certification (`.claude/rules/packaging.md`, "Partner
      Center as it is")
- [ ] the saved copy deleted once the Store offers 0.10.1

### WL-141 · SessionStart tells when a private vulnerability report is waiting
`security` · `P2` · `XS` · QUALITY · depends on: —
Found in the WL-93 review: only GitHub's notification to the owner announces a report, so a session can start on the
next card while a reported flaw waits.
- [ ] `session_start.py` counts the advisories in state `triage` or `draft` (`security-advisories`, an admin's answer
      only) and prints an `ACTION (rule 9)` line with the number alone, never a title or text: a stranger wrote them
- [ ] tests with recorded answers; `claude-tooling.md`

### WL-146 · Spike: our own Dota GC login monitor on Cloudflare
`feature` · `P2` · `S` · NET · depends on: —
No keyless Valve endpoint shows whether the GC lets players in (WL-145), and steamstat.us asks other apps not to use its
data: only a client logged in to the GC sees a login hang.
- [ ] find out whether a Cloudflare Durable Object can keep a dedicated free Steam account logged in to the Dota 2 GC
      (Steam CM over WebSocket, the GC's hello / welcome) and notice a hang within a minute; Steam's rules for such
      accounts; its credentials only as Worker secrets
- [ ] a DECISIONS entry with the design (a small `gc.json` on our domain: state, since, checked at; no user data, but the
      privacy policy and SECURITY.md's scope grow) or a no-go; cards for the Worker, the app reading it as a second GC
      signal (a stale answer never blames anyone) and the policy

### WL-147 · Tell an outdated Dota client from a GC problem
`feature` · `P2` · `S` · NET · depends on: —
After a patch the GC refuses a client older than `IGCVersion_570/GetClientVersion`'s `min_allowed_version`, and
restarting Steam so it updates Dota fixes it: the one GC-login cause on the PC the app could see.
- [ ] read `ClientVersion` from `game/dota/steam.inf` in Dota's Steam library (`HKCU\Software\Valve\Steam` →
      `SteamPath`, then `steamapps/libraryfolders.vdf`), standard library only, size-capped, never raising; nothing is
      sent anywhere
- [ ] `GetClientVersion` next to `GetServerVersion` (in parallel); local < `min_allowed_version` → a `client_outdated`
      flag and the advice "restart Steam so it updates Dota"; tests with sample files and answers

### WL-148 · Ask what Dota shows, to fit the verdict to it
`ux` · `P3` · `S` · UX · depends on: —
"Searching for…", "Connecting to…" and "Connected…; logging in…" point to different places (Steam's session, the route,
the GC itself), but the window can't see Dota's screen, so the all-green verdict has to name them all (WL-145).
- [ ] an optional choice near the main button (nothing / Searching / Logging in / lag in a match), for this run only;
      the all-green verdict's explanation and first advice follow it; three languages; new Store screenshots

### WL-149 · Don't light "Your PC" on the route for an all-green run
`ux` · `P3` · `XS` · UX · depends on: —
Found in the WL-145 review: `Side.PC` lights the route's PC node, while the all-green verdict now says a GC hang is
most often Valve's and its report side reads "Valve's GC or your computer".
- [ ] the route lights nothing (or PC and Valve together) for `Side.PC`; `test_gui.py`'s lit-zone tests; new Store
      screenshots

### WL-134 · Store updates without a browser: send the release's MSIX from `store.yml`
`ci` · `P2` · `S` · STORE · depends on: —
Found in the WL-132 review: the Store doesn't follow PyPI, so an app-changing release reaches Store players only
after a session fills Partner Center by hand (finish-task step 10), within the 3 days the `msix` artifact is kept.
A job that names an environment gets all its secrets on the runner, and job `store` runs the locked build packages'
Python (`.pth` files run at start-up), so the credential must not sit there (WL-5 audit, high).
- [ ] an Entra ID app linked to the Partner Center account with the least role that can submit; prefer workload
      identity federation (GitHub OIDC, `id-token: write` on that one job, the repo's immutable `sub` prefix +
      `:environment:<name>`, checked against a real token) over a client secret, once the submission API or
      `msstore` CLI is seen to accept such a token; a secret, if unavoidable, has the shortest expiry
- [ ] a new environment of its own (for example `store-submit`, one `v*` tag policy like `store`), used by one job
      with no checkout, no `setup-uv`, no `uv sync`: it downloads `msix` and submits from a `run:` step, anything
      secret in that step's `env:` only (`release.yml`'s `publish` job is the model)
- [ ] that job creates and commits the submission with that release's package (Microsoft's submission API, or the
      `msstore` CLI pinned by version and hash), on a published release only; "What's new" from the CHANGELOG;
      Microsoft's own GitHub action isn't on the repo's allow-list (WL-5): a `run:` step, or add its exact SHA as
      `ci.md` says
- [ ] `ci.md`, `packaging.md` and finish-task follow; the run stays within the Actions budget (`ci-workflow`)

### WL-131 · Store poster art (9:16) and box art (1:1) from the icon source
`ux` · `P3` · `XS` · STORE · depends on: WL-117
Partner Center's listing page calls 9:16 poster art "the main logo for customers on Windows 10/11" and 1:1 box
art the fallback, although Microsoft Learn calls both games-only; WL-117 shipped only the 300 × 300 tile icon.
- [ ] `make_icons.py` renders `packaging/store/PosterArt-1440x2160.png` and `BoxArt-2160x2160.png` from
      `wholagged.svg` (no title text, the plate centred), checked by pixels like the tile icon (WL-121)
- [ ] uploaded in all three listings with the next Store update; the listings' intro and packaging.md say so

---

## Backlog (v1.0)

### WL-3 · macOS job on pull requests and manual runs only
`ci` · `P2` · `XS` · CI · depends on: WL-1
macOS minutes are the most expensive, so not on every push.
- [ ] a `macos-latest` job on `pull_request` / `workflow_dispatch` only, green

### WL-4 · Dependabot for GitHub Actions versions (monthly, grouped)
`security` · `P2` · `XS` · CI · depends on: WL-1
- [ ] `.github/dependabot.yml`: `github-actions` ecosystem, monthly, one grouped PR
- [ ] its PRs fail CI until the new SHAs are on the allow-list (WL-5): the session that merges one updates
      `ALLOWED_ACTIONS` and the setting first, after the `compare` check in `ci.md`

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
- [ ] the variant is chosen from `sys.platform` (like `advice.cert_macos_python`), which the Store screenshots'
      texts pin to `win32` (`make_screenshots._run()`), so they stay the Windows app's on every runner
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
- [ ] `--game dota2|cs2|deadlock`; a selector in the hero, where the `DOTA 2` pill is now

### WL-63 · Game-specific advice texts in three languages
`feature` · `P2` · `S` · GAMES · depends on: WL-62, WL-29
- [ ] "verify game files", process names and launch options per game

### WL-70 · Keyboard shortcuts
`ux` · `P2` · `XS` · UX · depends on: —
- [ ] Enter starts / restarts the check, Ctrl+Shift+C copies the report; shown in button tooltips

### WL-71 · Show elapsed seconds while checking
`ux` · `P3` · `XS` · UX · depends on: —

### WL-72 · Accessible names for the check rows and the number tiles
`ux` · `P2` · `XS` · UX · depends on: —
The ring and the route have theirs (WL-142).
- [ ] `setAccessibleName` / `setAccessibleDescription` so a screen reader reads each row's check, status and latency
      together, and each tile's caption, value and status

### WL-143 · The app icon in the window's new orange
`ux` · `P3` · `S` · UX · depends on: —
The design draws the icon's plate as the gradient `#ff7a4d` → `#e5482f`; the icon is still the older `#c8402e`, beside it
in the top bar. It is one source for the window, the `.ico`, the Store's logos and the tile, so it changes everywhere at once.
- [ ] `wholagged.svg` with the gradient, `make_icons.py` run, `test_icons.py`'s colour and pixel checks for a gradient
- [ ] new Store screenshots; the new logos go to Partner Center with that release's package

### WL-74 · "Save report" to a text file
`ux` · `P2` · `XS` · UX · depends on: —

### WL-75 · About dialog
`ux` · `P2` · `XS` · UX · depends on: WL-10
- [ ] version, license (noncommercial), GitHub and Sponsors links
- [ ] names the bundled open-source parts (Qt, PySide6: LGPL v3; Python) and opens the package's `licenses/`
      folder (beside the exe in the installed package; `make_msix.py`'s `LICENSES`)

### WL-122 · Store hero image (16:9) from the icon source
`ux` · `P3` · `XS` · STORE · depends on: —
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
- **Cancel** button for a running check.
- **Custom domain** for the website (Cloudflare Registrar), when the owner decides to buy one: point the
  site at it, redirect the `workers.dev` address there, update the privacy-policy links in the READMEs and
  the Store listing, and revisit HSTS `preload`.

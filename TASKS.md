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

### WL-149 · Don't light "Your PC" on the route for an all-green run
`ux` · `P3` · `XS` · UX · depends on: —
Found in the WL-145 review: `Side.PC` lights the route's PC node, while the all-green verdict now says a GC hang is
most often Valve's and its report side reads "Valve's GC or your computer".
- [ ] the route lights nothing (or PC and Valve together) for the all-green verdict, but still the PC
      for an outdated Dota (`verdict.client_outdated`, WL-155: a real PC-side cause), so the choice follows the
      verdict's headline key, not `Side.PC` alone (the all-green verdict made for what Dota shows, WL-148, keeps
      `verdict.pc.headline`: the same rule covers it); `test_gui.py`'s lit-zone tests; new Store screenshots
- [ ] the same for the window's chip ("NETWORK IS FINE", `side.pc.chip`) and the report's side line ("Valve's GC or
      your computer, not the network", `side.pc`): an outdated Dota's verdict says "your Dota", not the network or
      Valve's GC (found in the WL-155 review; the verdict's own texts never call the network fine there)

### WL-157 · Say what Dota shows in `--cli` too
`feature` · `P3` · `XS` · UX · depends on: —
The window's optional answer (WL-148) fits the all-green verdict to Dota's screen; the terminal program has no way to
give it, so it always prints the general verdict.
- [ ] `--screen searching|logging-in|lag` (`--screen=lag` too; a wrong value prints a translated `cli.screen_invalid`
      to stderr and returns 2, like `--lang`) passed to `decide()`; the README's option list and tests follow

### WL-152 · SessionStart asks to raise `uv_build` only when CI's uv can follow
`chore` · `P3` · `XS` · QUALITY · depends on: —
Sessions with uv 0.13.13, 0.13.14 and 0.14.0 got "uv is past the build backend range" as an ACTION, and `update-deps`
each time kept the floor because the pinned `setup-uv` didn't know that uv yet.
- [ ] `build_backend_status()` reads the `setup-uv` pin's SHA from the workflows and checks its
      `known-checksums.json` (`gh api`, raw, size-capped, in the existing parallel round) for the local uv; unknown →
      a plain note "keep the floor until setup-uv knows uv X", not an ACTION; no answer → the ACTION as today
- [ ] tests with recorded answers; `claude-tooling.md`

### WL-156 · Reword the runFullTrust justification in Partner Center
`docs` · `P3` · `XS` · STORE · depends on: —
The justification pasted in Partner Center (DECISIONS' WL-117 entry) ends "it reads no user files and sends no user
data". Since 0.11.0 the app reads Steam's version records on the PC (WL-155); they are no user files in the usual
sense, but the sentence is now only loosely true, and the Store carries it into every update.
- [ ] *Submission options* → the justification (500 characters at most) says the app reads only Steam's local game
      records, and the entry in DECISIONS follows; done in Partner Center by the session (Edge + CDP, the owner only
      logs in), together with the next listing edit that is pasted by hand

### WL-151 · Send the rest of the Store listing with a release
`ci` · `P3` · `S` · STORE · depends on: —
WL-134's job sends the package, "What's new" and the screenshots; a changed description, features, keywords or
license terms are still pasted in Partner Center.
- [ ] `submit.py` sends `description`, `shortDescription`, `features`, `keywords`, `copyrightAndTrademarkInfo` and
      `licenseTerms` from `packaging/store/<language>.md`, only when they differ from the published listing; offline
      tests against the API's field names; `packaging.md` follows

### WL-153 · Spike: a keyed Web API signal for the Dota GC on our Worker
`feature` · `P3` · `S` · NET · depends on: —
A monitor that logs in to the GC as a bot breaks the Steam Subscriber Agreement (WL-146); the Steam Web API is Valve's
sanctioned way in, but its Dota endpoints need a key, which only a server can keep secret.
- [ ] find out from Valve's docs and reports of past GC outages whether a keyed endpoint (`IDOTA2Match_570/GetTopLiveGame`,
      `GetLiveLeagueGames`, the newest match sequence number) fails or goes stale while the GC refuses logins; the Web
      API Terms' limits (100,000 calls a day, the key kept confidential, nothing that looks endorsed by Valve)
- [ ] a DECISIONS entry with the design (a Worker on a one-minute cron, the key as a Worker secret, a small `gc.json`;
      the privacy policy and SECURITY.md's scope grow) or a no-go; the owner registers the key (an agreement in their
      name), the session does the rest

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
- [ ] `all_done` always arrives (the answer button of WL-148 stays locked until it does, too): on an exception the rows
      stay, the main button works again, *Copy report*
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

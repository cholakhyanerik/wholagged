---
paths:
  - "src/wholagged/checks.py"
  - "src/wholagged/icmp.py"
  - "src/wholagged/gateway.py"
  - "src/wholagged/game_install.py"
  - "src/wholagged/games.py"
  - "src/wholagged/verdict.py"
  - "src/wholagged/models.py"
  - "src/wholagged/report.py"
trigger: model_decision
description: "The games, the check contract, who gets the blame, stable ids, network security. Read before changing src/wholagged/checks.py, icmp.py, gateway.py, game_install.py, games.py, verdict.py, models.py or report.py."
---

# Checks, verdict and report

The step-by-step recipe for a new check or verdict rule is the `add-check` skill.

## Games (`games.py`, WL-168)
- `Game` holds everything that differs between Dota 2, CS2 and Deadlock: Valve's addresses (from the app id), the names,
  the firewall's process, the words it shows (`login`, `screens`), the folder of its version, its outage page. `DOTA2` is
  the default of `run_checks()`, `decide()` and `build_report()`, so a call without a game is as it always was.
- The rules never look at the game: the same broken network gives the same rule, side, keys and flags for all three. Only
  texts and addresses depend on it. The key `dota_gc` stays for every game (Stable identifiers).
- A check reads `ctx.game`. No `if game is CS2`: a difference is a field of `Game`.
- Texts: params first (`game=game.short` inside a sentence, `title=game.name` as in Steam's library, `login`, `process`).
  A text of its own only where the games differ in more than the name: the key is in `OWN_TEXTS`, the plain key is
  Dota's, the others are `<key>.<game id>`, and the code asks `game.own(key)`. A key outside the set raises.
- What Valve gives (asked live 2026-12-31):
  - `GetSDRConfig` for each app id, with the same relays but other sites in the list (37, 46 and 34 of them measured).
  - `IGCVersion_<app id>/GetServerVersion` for all three, live (`response_time` is the server's `Date`; an app without a
    GC gives 404). CS2's versions are 0: an OK row without a version, and `gc_updating` can't be seen.
  - `GetClientVersion` for Dota and Deadlock only (404 for CS2). So CS2 has `version_folder=None`: there is nothing to
    compare with, and its files are never read (the privacy policy says so).
- The games' own words, processes and folders come from SteamDB's GameTracking repositories (`game/<folder>/steam.inf`,
  `*_english.txt`, `game/bin/win64/`): look there, not in articles. Deadlock is still changing: check its words again there
  when its texts are touched.
  - CS2's menu says "Connecting to the Counter-Strike network..." until it is logged in, so it has no `LOGGING_IN`.
  - Deadlock: "Network Not Connected" without a session, "Connecting to Network" / "Logging in..." while it logs in.
  - Region: a list in Dota; in CS2 only "Max Acceptable Matchmaking Ping"; Deadlock picks it itself and shows it.
- steamstat.us has lines for all three; the exact row is only known for Dota, so the others say "the lines about {game}".
  No outage page is known for Deadlock: `outages_url=None` hides the button rather than open another game's page.
- A new game: its `Game`, its own texts in three languages, its words in the READMEs, the Store listing and the policy.
  FakeNet and `test_games.py` pick it up from `GAMES`.

## Checks (`checks.py`, `icmp.py`)
- Standard library only, so `--cli` runs without Qt.
- Every socket, HTTP and ping call has a timeout (`TCP_TIMEOUT_S`, `HTTP_TIMEOUT_S`, `icmp.DEFAULT_TIMEOUT_MS`), and
  every step a deadline (Deadlines, below).
- Fan out with `checks.parallel()`; its worker count is the bound.
- A check is `check_x(ctx: Context) -> CheckResult(key, status, summary, details, latency_ms, data)`.
  Checks share data through `Context`.
- **`SKIP` means "can't tell" and never blames anyone.**
- Facts for the verdict go in `data` flags.
- `run_checks()` skips everything after a failed internet check and turns a crashing check into `SKIP`.
  Still handle expected failures inside the check.
- The whole run stays within about 10–20 s.

## Deadlines (WL-167)
- A socket timeout covers one call: an answer that trickles in renews it with every read, and `getaddrinfo()` has none.
  So each step has a total: `HTTP_TIMEOUT_S` (8 s) for a whole request (DNS, connection, headers, body; `_ShortConnect` gives each address 3 s of it, so a silent
  first one leaves time for the second: `api.steampowered.com` has two), `DNS_DEADLINE_S`
  (6 s: Linux asks its second DNS server only after 5) for a lookup, `CONNECT_DEADLINE_S` (4.5 s) for all of a server's
  addresses.
- `_within(seconds, work)` runs what can't be stopped in a daemon thread and gives up waiting. The thread lives on, so
  `work` should end by itself soon after: the OS's resolver does, and `_download()` reads with `read1()` (one socket read
  at a time) and watches the same deadline. Never `resp.read(n)`: it waits for all `n` bytes. What someone keeps busy
  anyway is capped: past `MAX_BOUNDED_CALLS` live ones a new call is a timeout at once.
- Shorter waits (`HURRIED_DEADLINE_S`, 3 s) after a timeout, only where they can't change who is blamed: `ctx.lookup_s`,
  `ctx.request_s`, `ctx.relay_list_s`. `dns_stalled` (a Steam name's lookup; google.com alone doesn't count) shortens all
  three, since rule 2 has the verdict then; `steam_api_stalled` only the relay list, since a rule before the relays' has it.
  A silent GC shortens nothing: without the relay list a lossy line would read "your network is fine".
- So a stalling run usually ends in under half a minute (`test_stalling_steps_add_up_to_less_than_half_a_minute`; a new step
  that waits for the network joins that sum). It is no bound: steps that all end just within their limits add up to about a
  minute.
- Measured 2026-12-29: 5 to 6 s on a working network, 20.1 s with Valve's answers at one byte per 0.5 s.

## Ping (`icmp.py`)
- Windows: `IcmpSendEcho` through one handle per thread (`_thread.icmp`; opening and closing one takes 0.16 ms, a loopback ping
  0.3 ms), closed by `_IcmpHandle.__del__` when the thread ends and its local storage goes. Only a reply with status 0 counts:
  "unreachable" comes back as a reply too, from a router. One that couldn't be opened isn't kept.
- Windows gives up on a tick of 500 ms, so up to half a second *before* the timeout it was given: at 500 ms a server 155 ms away
  lost 14 of 48 pings. `_asked_timeout()` asks for up to 500 ms more, never past a second unless the caller did, and a reply
  slower than the caller's limit is dropped. So a timeout under a second is kept, and a second means 0.5 to 1 s.
- Elsewhere `_ping_posix()` (WL-169): an unprivileged ICMP socket (`SOCK_DGRAM` + `IPPROTO_ICMP`),
  a new one per ping. The `ping` command runs only when the OS refuses to *create* it (Linux: the group is outside
  `net.ipv4.ping_group_range`; FreeBSD). An error after that (no route, "unreachable", a firewall) is a lost ping.
- A reply counts by the sequence number and the whole payload (8 random bytes at its end), never by the identifier: Linux
  writes its own there, and its own checksum.
- macOS differs from Linux (seen on a real Mac, 2026-12-31): the packet comes with its IPv4 header, and every ICMP socket gets
  the replies to other programs' pings and to our parallel ones. `connect()` leaves only the pinged address's, the
  payload sorts out the rest, and the timeout is for the whole wait, so foreign packets never renew it.
- The time is the kernel's (`SO_TIMESTAMP` through `recvmsg()`), as in the system's `ping`: with our own clock, a computer busy
  with a game wakes the thread late, and that read as jitter (Linux with every core busy: 4.5 ms by our clock, 0.5 ms by the
  kernel's, 0.4 ms by the command). It is a wall-clock time, so it counts only between the send and our own reading.
  Python's `socket` has no names for the option, hence `_TIMESTAMPS`.

## The way to the internet (`gateway.py`)
- `default_route()` returns a `Route`: `gateway` (the default route's next hop as a strict IPv4 string, or None), `wifi` (True,
  False = a cable, None), `dial_up`, `vpn`, `missing` (WL-170). It only reads the routing table and the list of adapters:
  no packets, nothing sent. It never raises (`except Exception` → an empty `Route`).
- **An unset field means "can't tell", never "no"**: a VPN in another routing table (WireGuard on Linux) isn't seen, and
  `missing` is set only when the table was read. So the texts for an unset one keep naming every possibility.
- What an interface is, is a `Link`; the parsers take a `link(interface)` function, so sample tables need no real system.
- Windows: `GetBestRoute2` toward `1.1.1.1` (no packet), so the interface metrics decide as for real
  traffic. If that route isn't `0.0.0.0/0` with a next hop (a VPN's `0/1` + `128/1`, a tunnel's on-link
  default), the default routes with a next hop from `GetIpForwardTable2`, ranked like Windows does.
- `MIB_IPFORWARD_ROW2.Metric` is only the route's own part (0 for every DHCP default route). Windows adds the
  interface's metric (`GetIpInterfaceEntry`, `MIB_IPINTERFACE_ROW.Metric`); `route print` shows the sum.
  Ranking by the route's part alone ties Ethernet and Wi-Fi.
- Linux: `/proc/net/route`, the up default route with `RTF_GATEWAY` and the lowest metric. Its addresses are
  network-order bytes printed as a native integer: decode with `sys.byteorder`.
- macOS / FreeBSD: `/sbin/route -n get default` by absolute path (fixed argv, `LC_ALL=C`, 2 s timeout).
- `gateway_ip()` refuses what can't be a next hop: `0.0.0.0/8`, loopback, link-local, multicast,
  `240/4` and broadcast. Private and CGNAT (`100.64/10`) addresses are fine: they are what a router has.
- A dial-up link means no router: PPP (type 23: PPPoE / L2TP / a modem dialled by the PC, and Windows'
  built-in VPNs, which share it) and mobile broadband (243 / 244), `_DIAL_UP_TYPES`, with
  `interface_type(luid)` = `InterfaceLuid >> 48`. Another adapter's gateway is then often the provider's
  LAN, off the path, and the peer (`10.64.64.64`) is the provider's or the operator's.
  - Windows: a best route on one gives None. In the table fallback a dial-up default is ranked like the
    others and gives None when it wins (PPPoE under a WireGuard tunnel).
  - Linux: a winning `ppp*` / `ww*` default (`_DIAL_UP_NAMES`), on-link or via its peer, gives None.
    macOS/FreeBSD: the `interface:` line.
  - A phone shared over Wi-Fi or USB tethering is a router (Wi-Fi / Ethernet type) and stays one.
- The best route counts as the way out only when it is `/8` or wider (`_WAY_OUT_PREFIX`): a VPN that carries 1.1.1.1 alone (its
  DNS) takes no other traffic, so then the default routes of the table decide.
- WireGuard / Wintun (53) and tunnel (131) adapters are skipped: the router on a real adapter is found
  instead, as for split routes, and `vpn` is set.
- Ethernet's type (6) says little: a cable, a TAP adapter (OpenVPN's classic driver), Hyper-V's vEthernet, a bridge. So
  `_link_windows()` asks `GetIfEntry2` (0.1 ms) for that type only (`ethernet_link()`):
  - `HardwareInterface` set: `PhysicalMediumType` 14 is a cable, 9 Wi-Fi, anything else (a phone over USB) can't be told;
  - not set, and the name starts with one of `_BRIDGES`: it leads to the router, link unknown;
  - not set otherwise: `Link.SOFTWARE`. It counts as a VPN only when a real adapter has a way out under it, since a VPN must
    reach its server: another default route or, when the VPN took that away (`ways_out(under_vpn=True)`), a route to one
    address. With nothing under it, or the same router there (a team next to the Wi-Fi), it stays the router as before: a team or a bridge of a maker we don't know.
- Linux: `/sys/class/net/<interface>`: `DEVTYPE=wlan` in `uevent` or a `wireless` folder is Wi-Fi, `tun_flags` or
  `DEVTYPE=wireguard` a VPN, a `device` without a `DEVTYPE` a cable, unless its driver is a phone's or a virtual machine's
  (`_NOT_A_CABLE`: WSL's card says nothing about the host's Wi-Fi). A VPN's default through its own next hop
  (NetworkManager's OpenVPN: `default via 10.8.0.1 dev tun0`) is skipped too, and `vpn` is set when it, or a `0.0.0.0/1`
  on a tunnel, beats the router's route.
- macOS: the interface's name gives a VPN (`utun*`, `ipsec*`: no router then, the one under it isn't looked for) and
  `networksetup -listallhardwareports` (fixed argv, 2 s) the Wi-Fi, asked only about a found router. No default route is
  "not in table" on stderr. FreeBSD: `wlan*` is Wi-Fi.
- An adapter's name, MAC address or a VPN's name is never kept, shown or put into an error.
- The ctypes structs use fixed-size types (`c_uint32`, not `c_ulong`, which is 64-bit on Linux), so their
  64-bit Windows layout is tested on every OS: `MIB_IPFORWARD_ROW2` is 104 bytes (the table's rows start
  at 8), `MIB_IPINTERFACE_ROW` 168. Check a new struct against the live API once (scratchpad script).

## The installed game (`game_install.py`)
- `client_version(game)` gives `ClientVersion` from `game/<version_folder>/steam.inf` (`dota`, `citadel`) as an int, or
  None; None before any file is touched for a game without a `version_folder`. It only reads files and never raises. The GC check calls it (WL-155) through `start_client_read()`, and the privacy policy says what is read: a new
  kind of file read goes into the policy (all three languages, a new date) in the same task.
- The way there: Steam's folder (`steam_roots()`: the registry's `SteamPath`, then Program Files, read from
  `os.environ`, whose lookups ignore case on Windows; a dict of the environment would not), then
  `steamapps/libraryfolders.vdf`, then `appmanifest_<app id>.acf`'s `installdir` (a plain folder name only), then `steam.inf`.
  - When any library lists the game's app id, only those it may open are searched, and none of them gives None (a mapped drive):
    a leftover copy elsewhere would call an up-to-date client outdated. Else (the pre-2021 format of plain paths,
    2021's entries without `apps`, no readable list) every library, then Steam's own folder, which keeps the last of
    `MAX_LIBRARIES` places.
  - Each Steam folder and library is looked at once (`~/.steam/steam` links to `~/.local/share/Steam`).
- `parse_keyvalues()` reads Valve's KeyValues text: keys lower-cased, the first of two equal keys wins, `\\` escapes,
  `//` comments, `[$X]` conditions skipped, at most `MAX_DEPTH` deep. Its token pattern is linear in time and memory:
  the string body's loop is possessive (`*+`); without it Python's engine kept 153 bytes per character (tested).
- What it opens (`_local_path()`, `_read()`), since the app sends nothing and must never block:
  - absolute paths not spelled as a network path (`\\host`, `//host`, `\\?\UNC`; `\??\UNC` and relative paths aren't
    absolute), nor under macOS's automounts `/net`, `/Network` (normalised and case-folded: its disks ignore case);
  - on Windows only paths on a local volume (`os.listvolumes()` / `os.listmounts()`, 0.3 ms, no I/O): a mapped network
    drive is no volume. A `subst` drive isn't either and gives None, which is harmless;
  - only regular files, checked by `os.stat()` (also not stored only in the cloud: OneDrive's recall attributes,
    `CLOUD_ONLY`, since opening one downloads it) and again on the open handle (`O_NONBLOCK` on POSIX), so a file
    swapped for a FIFO or a pipe in between is refused before a read could block; under a size cap; UTF-8.
  - Not modelled: a network mount on Linux or macOS (`/mnt/nas`): the user's own storage, read as Steam reads it; and a
    symbolic link to a share (needs admin or Developer Mode; Windows refuses junctions to remote paths). So the caller
    must bound the time: `checks.start_client_read()` runs it in a daemon thread of its own and returns the function
    that waits `CLIENT_READ_DEADLINE_S` (1.5 s, from the start) and gives None when there is no answer, never in
    `parallel()`, whose pool waits. A stuck thread can't be stopped, so while one lives no second one starts
    (`_last_client_read`; a window re-run every few seconds would pile them up on a dead mount): that run reads nothing.
- `ClientVersion` is 1–9 ASCII digits above 0; the key is matched in ASCII only (`casefold()` reads `ſ` as `s`).
- Any local user can edit Steam's files on Windows (`Users:(F)` on its folder), so the version is a hint: an outdated
  client may advise, never override direct network evidence, and no path is ever shown (only the two version numbers,
  as ints, in the row's summary and so in the report: the privacy policy says so).

## Home network check (`check_gateway`, key `gateway`)
- First in `CHECKS` (nearest hop first), so it runs even when the internet check fails.
- Calls `default_route()` itself, so it runs in the worker thread (macOS runs two commands, 2 s each at most).
- 10 pings (`GATEWAY_PINGS`) with a 500 ms timeout. `ping_series()` stops after 3 silent first pings
  (`give_up_after`) and starts none after 2.5 s (`deadline_s`): a lossy link waits out a timeout per lost
  reply. About 1 s on a normal router, 1.7 s on a silent one and 3 s at most; on Windows, whose waits are up to twice as
  long (Ping, above), 3 s and 3.5 s (about 5 s where Linux needs the `ping` command, which rounds the timeout up
  to 1 s).
- Its own `try` around the pings: through `run_checks()` a crash would show `str(exc)`, which can carry the
  hidden address (`subprocess.TimeoutExpired` holds the argv). It shows only the exception's type.
- No gateway → SKIP `no_gateway`, with `dial_up`, `vpn` or `no_route` next to it when the table says why
  (`_no_router()`); no answer → SKIP `no_reply`. Neither blames anyone. The row for `no_route` says what the table holds, not
  "you're offline": Linux can keep the way out in another table, and the internet check settles it.
- `data`: `wifi` (True / False) and `vpn` (True), left out when unknown; `private` (RFC 1918, `gateway.is_rfc1918()`), `loss`, `avg_ms`, `median_ms`, `jitter`, and one of
  `lossy` (≥ `GATEWAY_MIN_LOST` lost replies and > `LOSS_WARN_PCT`: one of 10 is already 10 %),
  `high_ping` (median > `GATEWAY_HIGH_PING_MS`, 50 ms: one late reply is jitter, not a slow router),
  `jittery` (> `JITTER_WARN_MS`).
- Only a private address is ever shown (`check.gateway.address`). A public or CGNAT one is the provider's
  or a VPN's and narrows down the user's public IP: `check.gateway.address_hidden`, never the address.
- The summaries say "the router" only for a private address; otherwise the `check.gateway.first_hop_*`
  keys. Both keys are written out in the code, so the catalogue scan in `test_i18n.py` sees them.
- The verdict reads it through `private`, `no_gateway`, `lossy`, `loss`, the link's flags and the status (see Verdict below).

## GC check (`check_dota_gc`, key `dota_gc`)
- One keyless request, `IGCVersion_<app id>/GetServerVersion`. Its answer is live (`response_time` equals the server's
  `Date`), but it only shows that the GC answers the Web API: an overloaded or restarting GC refuses logins
  ("Connected…; logging in…") while this stays green (WL-145). Never word an OK row or a verdict as if it proved logins.
- 5xx or `success` ≠ true → FAIL `gc_down`; 4xx, bad JSON, a network error → SKIP `unknown`.
- `deploy_version` ≠ `active_version` (both parsed by `_gc_number()`: positive, ASCII digits, ≤ 20 characters) → WARN
  `gc_updating`: Valve is switching the GC to another version (a rollback too). An odd value keeps the OK path.
- The installed game older than `GetClientVersion`'s `min_allowed_version` → WARN `client_outdated` (WL-155; Dota and
  Deadlock): the GC refuses that client, and Dota hangs on "Logging in" until Steam updates it.
  - Side by side in `check_dota_gc()`: the read of Steam's files (its own thread, started first), the
    `GetServerVersion` request, and `_client_versions()`, which waits for the read and then asks `GetClientVersion`: the
    check takes as long as the slowest, not their sum. Valve is asked only when the local version was read (no game, no
    request), with 4 s at most (`CLIENT_REQUEST_TIMEOUT_S`, less in a hurried run), so the read and the request together
    never outlast the check's own request. A thread the OS can't start gives no answer too.
  - Any failure of the second request, or an odd answer (`success` not true, `min_allowed_version` not a positive
    number of at most 9 digits like `ClientVersion`), is None: nothing is claimed. A GC that doesn't answer
    (`gc_down`, `unknown`) returns before the comparison.
  - Both flags can hold (`gc_updating` too): the row's summary then tells `client_outdated`, the step that surely helps.
  - Equal or newer is fine (a beta can be ahead). The numbers shown are the parsed ints, never a text from a file.
- `check.dota_gc.note` goes under every status, and red and yellow rows open their details by themselves: it must read
  right under each, so it never describes a green row.
- steamstat.us is only ever opened by the user: its data endpoint is not public and its owners ask apps not to use it.
  Never log in to Steam or the GC as a bot for a login-level signal: Steam's Subscriber Agreement forbids it (§4.C
  Automation, §2.G protocol emulation without Valve's written consent; WL-146). A keyed Web API signal is a no-go too:
  match data shows some GC restarts, not refused logins (WL-153).

## Blame carefully
- Only evidence that points one way may decide the side.
- An answer cut off in the middle is the network's fault: `_download()` compares it with `Content-Length` and raises
  `IncompleteRead` (`error.reset`). `http.client` gives the half as if it were whole, and as "not JSON" it blamed Valve.
- Example: `cert_error` is set only for a rejected certificate (`ssl.SSLCertVerificationError`), not for
  any TLS error: a handshake cut off by a middlebox can be the provider.

## Stable identifiers (rule 4)
- Check keys (`gateway`, `internet`, `dns`, `steam_api`, `steam_cm`, `dota_gc`, `relays`) and `data` flags are an API
  for the verdict, the tests and users' reports. Never rename them.
- Keep the report layout (`report.py`): people send it to their provider. Its labels come from
  `report.*` keys; the marks, colons, indents, numbering and the product line stay in code.

## Verdict (`verdict.py`)
- `decide()` rules run top to bottom; the first match wins.
- Keep the numbered rule comments in order and the README "How the verdict is decided" list in sync.
- `decide(results, screen)`: `screen` is the player's optional answer to "What does Dota show?" (or CS2, Deadlock; `models.Screen`, WL-148;
  `None` = not sure; the window's menu gives it, and `--cli --screen X` does for the terminal, WL-157). Only rule 12
  (everything answers) reads it: it picks the explanation (`verdict.pc.explanation_searching`
  / `_logging_in` / `_lag`, `_lag_unmeasured` when the relays were SKIP) and the first steps, and keeps `verdict.pc.headline`.
  Every rule above, rule 11 too, ignores it, so evidence always wins (`test_scenarios.py` runs every screen against
  each rule). A screen the game doesn't have (`Game.screens`) is no
  answer. A stuck screen keeps the GC note; a lag drops it; "logging in" drops the firewall and launch-options steps
  (Dota is connected). A new screen needs its text, steps and a case in `test_i18n.py`'s `VERDICT_CASES`.
- Each verdict has a side, a headline, an explanation and 3–6 advice items the user can do now (the verdicts of
  rules 11 and 12 add up to three notes to their five: the Wi-Fi tip, the GC and the relays).
- The verdicts of rules 11 and 12 (`Side.ROUTER`, `Side.PC`) always start with a GC note after the Wi-Fi tip: `advice.gc_unchecked` when
  `dota_gc` is SKIP, else `advice.gc_steamstat_first`. A GC hang with everything green is most often Valve's.
- `client_outdated` (rule 9) comes after every network rule (direct evidence wins; the row still shows it) and
  before `gc_updating`: restarting Steam is the sure step, waiting isn't. Its side is `Side.CLIENT`, not `Side.PC`
  (WL-149): the window lights the PC for it, and its chip and report line say "your game"; `Side.PC` stands for "nothing
  found on the network" (the window lights nothing, the chip says the network is fine). Its advice is
  `advice.client_update` (restart Steam so it updates Dota), `advice.verify_files`, `advice.gc_steamstat_first` (the
  version is only a hint, and an overloaded GC refuses logins too), the Wi-Fi tip for a warning home router, the relays'
  note. Its texts never call the network fine and carry no params: the numbers are in the row.
- `gc_updating` (rule 10) gives Valve's side only when every network rule above passed: direct evidence wins. Its
  texts never call the network fine (the router may warn, the relays may be unmeasured: their note is added), nor
  promise there's nothing to fix: the version switch's meaning isn't confirmed live yet (DECISIONS 2026-12-20).
- Its texts are `Msg` made in `decide()` (the worker thread), so the window's language switch can show a
  verdict again in another language (`add-check` has the key scheme). The phrases used inside other advice (`steamstat`, `hotspot`,
  `report_to_isp`) are built at the top of `decide()`, not at import.
- Advice whose steps differ between the systems (menus, commands, firewalls) has its key in `SYSTEM_TEXTS` with the systems
  that have a text of their own (WL-169): `Msg(for_system(key))` gives `<key>.macos` / `<key>.linux`, the plain key is
  Windows' (and every system's where none is named; other Unix systems get Linux's). It reads `sys.platform` at call time:
  the screenshots and FakeNet pin it. New advice with a menu, command or program name in it gets all three.
- Off Windows the firewall advice names the game (`{title}`), not `Game.process`: under Proton that is a Windows name.
- Advice holds our own words only: never put Valve's text into it (the window shows it as plain text anyway).
- A new `Side` needs `side.<side>` and `side.<side>.chip` in all three catalogues (`report.SIDE_KEYS`), a colour in
  `gui.SIDE_COLORS`, a `gui.HIGHLIGHTS` entry unless it points nowhere, and its case in `test_gui.py`'s `LIT`.

- Rule 2 has a second half: `steam_cm`'s `local_dns` (fewer than half of the login servers answer, or none of the web
  servers, and every other name leads only to local addresses) is DNS too
  (`verdict.dns.explanation_local`; it names the provider's DNS too, as some block with a local address), unless `cert_error` says it is a Wi-Fi login page (rule 3).

### The router in the verdict
- The router decides only where the trouble starts. A SKIP router (no reply, a crash) or a missing row leaves
  every verdict as it was. One exception: `no_gateway` with no internet is "not connected" (the side, YOU,
  is the same as without the row).
- No internet: the router answers and isn't `lossy` → ISP (`isp_down`); silent or lossy → the old verdict.
- Relays' quality problem (`_quality()`): any router warning → the trouble starts at the first hop
  (private: YOU, `home_network`; public / CGNAT: ISP, `first_hop`). A clean router (OK **and** `loss == 0`)
  → ISP, `past_router`; for packet loss only when `_router_would_show()` it (≥ ~21 %: 10 clean replies under
  a 10 % chance). Anything else (one lost reply of 10, a smaller loss) → the old verdict: 10 pings can hide a
  few percent of Wi-Fi loss.
- No internet without a router (`_offline_without_a_router()`, side YOU): `vpn` → `vpn_down`, `dial_up` → `dial_up` (its route
  is there, so the link is up: it is stuck, or the provider behind it is down), `no_route` → `no_route` ("isn't connected").
  None of them → `not_connected`, which names every cause.
- Every ISP verdict past the first hop names a VPN even when none is seen (some can't be), and
  `first_hop` / `past_router` start with closing downloads (a full line looks the same).
- "Home network" is said only for a private next hop, and still names the provider's first hop (a cable
  straight from the provider can have a `10.x` next hop), except on Wi-Fi: that is the user's own.
- **The link changes words and steps, never the rule or the side** (tested for every rule). `wifi_tip` is the "try a cable"
  step: firm on Wi-Fi, gone on a cable; `link_tip` puts `advice.check_cable` in its place. No "if you're on Wi-Fi" once it
  is known. New advice about Wi-Fi, a cable or a VPN goes through these and `vpn_off`.
- `vpn` moves "turn it off" to the first step wherever the VPN may be the cause (rules 1a, 1b, 1c, 7, 8c, 8d; a VPN that lost its
  server often blocks the router's pings too, which leads to 1c, and a Mac shows no router under one: 8d), and rules 1b and 8c name
  the VPN or the provider under it: from outside the two look the same. The side stays ISP, whose label names a VPN.
- Windows' built-in VPNs share PPP's type, so they are `dial_up`, and its texts name them.
- The relays' explanation (with its numbers) goes into the new one as the nested `problem` param.
- Only the router warns → rule 11, `Side.ROUTER` (WL-158; routers often answer ping last, and nothing past it showed
  a problem), with its own headline, chip and report line so a yellow row never sits under "the network is fine";
  the route lights the home node, in the warning amber. The first-hop variant (a public or CGNAT hop) has the same
  side: the check's own place on the route is "home" either way, and its headline says which hop answered unevenly.
- `past_router` advice starts with closing downloads at home (a full line looks like the provider's fault),
  then the cable test (10 clean pings can still hide some Wi-Fi loss), then the hotspot and the report.

## Security of the network code (rule 9)
- Never disable TLS verification.
- Valve's responses are untrusted input: check types before use and cap their size (`MAX_BODY_BYTES`).
  - Check every nested value, not only the top level. A list where a string was expected crashes
    `set`/`dict`/dataclass hashing (`Pop`), and a check that crashes ends up as "internal error".
  - A Valve text shown to the user goes through `_valve_text()` (short, printable, one line, else None).
    A line break could fake a line in the report. An address goes through `_ipv4()` (strict, public,
    unicast), a server host through `_host()` (that, or a public DNS name; no `localhost`).
  - Anyone else's words (OS errors, `str(exc)`, a proxy's reason) go through `_clip()`: one printable line.
  - Bad data from Valve must be skipped (SKIP or the web-server fallback), never blamed on anyone: an
    address that can't be pinged looks like a routing problem, and a private one (the home router) like
    a perfect relay.
  - Bound the work on an answer (rule 3): stop a loop at what is shown (`SHOWN_DATA_CENTERS`), and treat
    more than `MAX_POPS` relay sites as a bad answer instead of cutting the list.
  - Parse numbers with `isascii() and isdigit()`: `"²".isdigit()` is true, but `int("²")` raises.
  - `json.loads` raises `RecursionError` (not `ValueError`) for deep nesting: catch both.
- Requests go through `_opener()` only: its redirect handler refuses anything but https, so a 3xx to `http://` or `ftp://`
  stays an answer with that status. `urllib.request.urlopen` would follow it. An allowed redirect's own body is closed
  unread, as urllib would read all of it. A new opener per request (about 20 ms) sees a proxy turned off meanwhile.
- `BadAddressError` (`InvalidURL`, `ValueError`: a mistyped proxy, a malformed redirect) skips the check, and never shows
  the error's own text: it quotes the proxy setting, password included.
- `tcp_probe()` connects to a name only at addresses that aren't local (`_is_local()`: 127.0.0.0/16, 0.0.0.0/8, link-local,
  multicast, reserved, the home router's /24 from `ctx.router`), or it gives `error.local_address`: the Steam client's own
  ports would answer there.
  - Not "public only": VPN and proxy programs answer DNS with stand-in addresses and carry the connection (Clash, sing-box:
    198.18.0.0/15; 100.64.0.0/10; AntiZapret: 10.224.0.0/15; Proxifier: 127.8.x.x). Refusing those would blame the DNS of
    everyone who uses one, so a private address counts as local only beside the router.
  - IPv4 only, like the DNS check and the pings; `ms` is the connection's time, without the lookup.
- No `shell=True`; `subprocess` gets a fixed argv.
- System DLLs load from System32 only: `ctypes.WinDLL("iphlpapi.dll", winmode=icmp.LOAD_LIBRARY_SEARCH_SYSTEM32)`.
  The default search starts in the app's own folder, where a frozen exe run from Downloads would pick up a
  planted DLL.
- Ping accepts only a strict IPv4 address `str` (`ipaddress`). BSD ping gets `-n`: without it, an ICMP
  error from a router makes it look up the router's name, sending the address to the DNS server.
- OS output is parsed line by line with `[ \t]*`, never `\s*` with `MULTILINE` (it runs on into the next
  line and backtracks over blank lines), and only its first 4 KB (`_ROUTE_MAX_CHARS`).
- The User-Agent uses `APP_NAME`. The one literal app name is in the 32-byte ICMP payload in `icmp.py` (off Windows its last
  8 bytes are random). The privacy policy says what the pings carry: change both together.

---
paths:
  - "src/wholagged/checks.py"
  - "src/wholagged/icmp.py"
  - "src/wholagged/gateway.py"
  - "src/wholagged/verdict.py"
  - "src/wholagged/models.py"
  - "src/wholagged/report.py"
---

# Checks, verdict and report

The step-by-step recipe for a new check or verdict rule is the `add-check` skill.

## Checks (`checks.py`, `icmp.py`)
- Standard library only, so `--cli` runs without Qt.
- Every socket, HTTP and ping call has a timeout (`TCP_TIMEOUT_S`, `HTTP_TIMEOUT_S`, `icmp.DEFAULT_TIMEOUT_MS`).
- Fan out with `checks.parallel()`; its worker count is the bound.
- A check is `check_x(ctx: Context) -> CheckResult(key, status, summary, details, latency_ms, data)`.
  Checks share data through `Context`.
- **`SKIP` means "can't tell" and never blames anyone.**
- Facts for the verdict go in `data` flags.
- `run_checks()` skips everything after a failed internet check and turns a crashing check into `SKIP`.
  Still handle expected failures inside the check.
- The whole run stays within about 10–20 s.

## The router address (`gateway.py`)
- `default_gateway()` returns the default route's next hop as a strict IPv4 string, or None. It only reads
  the routing table: no packets, nothing shown or sent. It never raises (OS, ctypes and parse errors → None).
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
- A full-tunnel VPN that replaces the default route with its own next hop is returned as the gateway.
- The ctypes structs use fixed-size types (`c_uint32`, not `c_ulong`, which is 64-bit on Linux), so their
  64-bit Windows layout is tested on every OS: `MIB_IPFORWARD_ROW2` is 104 bytes (the table's rows start
  at 8), `MIB_IPINTERFACE_ROW` 168. Check a new struct against the live API once (scratchpad script).
- For WL-51/52: blame "your home network" only for a private (RFC 1918) next hop. A public or CGNAT one is
  the provider's equipment (a PC plugged straight into the provider, or a full-tunnel VPN). Never print a
  non-private gateway in the report or the CLI: it narrows down the user's public IP. Call
  `default_gateway()` in the worker thread (`route` on macOS can take up to 2 s).

## Blame carefully
- Only evidence that points one way may decide the side.
- Example: `cert_error` is set only for a rejected certificate (`ssl.SSLCertVerificationError`), not for
  any TLS error: a handshake cut off by a middlebox can be the provider.

## Stable identifiers (rule 4)
- Check keys (`internet`, `dns`, `steam_api`, `steam_cm`, `dota_gc`, `relays`) and `data` flags are an API
  for the verdict, the tests and users' reports. Never rename them.
- Keep the report layout (`report.py`): people send it to their provider. Its labels come from
  `report.*` keys; the marks, colons, indents, numbering and the product line stay in code.

## Verdict (`verdict.py`)
- `decide()` rules run top to bottom; the first match wins.
- Keep the numbered rule comments in order and the README "How the verdict is decided" list in sync.
- Each verdict has a side, a headline, an explanation and 3–5 advice items the user can do now.
- Its texts are `Msg` made in `decide()` (the worker thread), so WL-32 can show a verdict again in another
  language (`add-check` has the key scheme). The phrases used inside other advice (`steamstat`, `hotspot`,
  `report_to_isp`) are built at the top of `decide()`, not at import.
- Advice is shown as rich text (`gui.py` escapes it with `_html()`): never put Valve's text into advice.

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
- Open hardening: no https → http redirects (WL-98), total deadlines (WL-99), public CM addresses (WL-100).
- No `shell=True`; `subprocess` gets a fixed argv.
- System DLLs load from System32 only: `ctypes.WinDLL("iphlpapi.dll", winmode=icmp.LOAD_LIBRARY_SEARCH_SYSTEM32)`
  (`LOAD_LIBRARY_SEARCH_SYSTEM32`). The default search starts in the app's own folder, where a frozen exe
  run from Downloads would pick up a planted DLL.
- Ping accepts only a strict IPv4 address (`ipaddress`).
- The User-Agent uses `APP_NAME`. The one literal app name is the fixed 32-byte ICMP payload in `icmp.py`.

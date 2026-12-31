"""Network checks: who is to blame, your internet or Valve's servers.

Every check function takes a shared Context and returns a CheckResult.
Only the standard library is used here, so the module also runs without Qt
(`uv run wholagged --cli`).
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import re
import socket
import ssl
import statistics
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import Any

from . import APP_NAME, __version__, game_install, gateway, icmp
from .games import DOTA2, Game
from .i18n import Msg
from .models import CheckResult, Status

TCP_TIMEOUT_S = 3.0  # one address
CONNECT_DEADLINE_S = 4.5  # all addresses of a server together: a second one still gets a try after a silent first
HTTP_TIMEOUT_S = 8.0  # a whole request: the DNS lookup, the connection, the headers and the body together
DNS_DEADLINE_S = 6.0  # one lookup: Linux asks its second DNS server only after 5 s, and that answer still counts
HURRIED_DEADLINE_S = 3.0  # a step after one that ran out of time (Context)
MAX_BOUNDED_CALLS = 24  # lookups and requests at once, abandoned ones too; a run needs eight at most
MAX_BODY_BYTES = 4_000_000  # Valve's largest answer (the SDR config) is far below this
READ_CHUNK_BYTES = 65_536
USER_AGENT = f"{APP_NAME}/{__version__}"

CM_LIST_URL = (
    "https://api.steampowered.com/ISteamDirectory/GetCMListForConnect/v1/"
    "?cellid=0&format=json"
)

# Plain IPs, so the internet check does not depend on DNS.
INTERNET_PROBES = [
    ("1.1.1.1", 443, "Cloudflare"),
    ("8.8.8.8", 443, "Google"),
    ("9.9.9.9", 443, "Quad9"),
]
STEAM_DNS_NAMES = ["api.steampowered.com", "steamcommunity.com"]
OTHER_DNS_NAMES = ["google.com"]
CONTROL_PING_IPS = ["1.1.1.1", "8.8.8.8"]
# Used when the CM list could not be fetched.
STEAM_FALLBACK_HOSTS = [
    ("store.steampowered.com", 443, "web"),
    ("steamcommunity.com", 443, "web"),
    ("api.steampowered.com", 443, "web"),
]

CM_TARGETS = 6
SHOWN_DATA_CENTERS = 5
# Valve lists a few dozen relay sites. More than this is a bad answer, not a list to cut: dict order could
# drop the nearest site and make the ping look high. Two ping rounds of 128 at 24 workers stay within budget.
MAX_POPS = 128
QUALITY_PINGS = 10
QUALITY_POPS = 3
LOSS_WARN_PCT = 5.0
HIGH_PING_MS = 150.0
JITTER_WARN_MS = 30.0
# The router: 10 pings like each relay. A router answers in a few ms, so a reply slower than the timeout is as
# bad as a lost one for a game; three silent pings in a row from the start mean it ignores ping.
GATEWAY_PINGS = 10
GATEWAY_TIMEOUT_MS = 500
GATEWAY_GIVE_UP = 3
GATEWAY_MIN_LOST = 2  # with 10 pings one lost reply is 10%: a single Wi-Fi hiccup is not packet loss yet
GATEWAY_DEADLINE_S = 2.5  # a lossy Wi-Fi waits out a timeout per lost reply: about 1 s normally, 3.5 s at most
GATEWAY_HIGH_PING_MS = 50.0


@dataclass
class Context:
    game: Game = DOTA2  # the one the player chose: its relays, its Game Coordinator and its installed version
    internet_ok: bool = True
    cm_servers: list[dict[str, Any]] = field(default_factory=list)
    router: str | None = None  # the home router's address: private, else None
    # What ran out of time: on a network that stalls, every step's full wait would add up to a minute. A shorter wait
    # must never change who is blamed, so it is given only where a timeout can't: after a Steam name's lookup stalled
    # the verdict is DNS whatever follows, and after the Steam API did, a verdict that comes before the relays'. The
    # login servers and the GC keep their full time then: they still decide which one.
    dns_stalled: bool = False
    steam_api_stalled: bool = False

    @property
    def lookup_s(self) -> float:
        return HURRIED_DEADLINE_S if self.dns_stalled else DNS_DEADLINE_S

    @property
    def request_s(self) -> float:
        return HURRIED_DEADLINE_S if self.dns_stalled else HTTP_TIMEOUT_S

    @property
    def relay_list_s(self) -> float:
        return HURRIED_DEADLINE_S if self.steam_api_stalled else self.request_s


@dataclass(frozen=True)
class Pop:
    code: str
    desc: str
    ip: str


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _clip(text: str, limit: int = 70) -> str:
    """Someone else's words (the OS's, a server's, a proxy's) as one short line of printable text.

    A proxy's reason phrase or a bad HTTP status line can carry line breaks and terminal escape codes; they
    would fake lines in the report and run in a terminal. Every non-printable character becomes a space.
    """
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


VALVE_TEXT_MAX_CHARS = 64  # relay site and data center names ("Washington DC (Sterling)") are far shorter
MAX_HOSTNAME_CHARS = 253  # the DNS limit
_THIS_COMPUTER = ipaddress.IPv4Network("127.0.0.0/16")  # what ad blockers, hosts files and Linux (127.0.1.1) use


def _valve_text(value: object, limit: int = VALVE_TEXT_MAX_CHARS) -> str | None:
    """A text from Valve that is safe to show: a short, printable, one-line `str`, stripped; else None.

    Valve's answers are untrusted input, and their texts end up in the rows and in the report users send to
    their provider: a line break or a control character there could fake a line of the report.
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text if text and len(text) <= limit and text.isprintable() else None


def _ipv4(value: object) -> str | None:
    """A strict, public, unicast IPv4 address from Valve ("155.133.226.1"), or None.

    A malformed address would only fail to ping, which reads as a routing problem. A non-public one is
    never a Valve server, and it can answer: 127.0.0.1 is the PC itself and 192.168.1.1 is often the home
    router, so either would show a perfect ping for a site that wasn't measured. `is_global` rules out
    private, shared (CGNAT), loopback, link-local, documentation, reserved and broadcast addresses; it lets
    multicast through, so that is checked on its own.
    """
    if not isinstance(value, str):
        return None
    try:
        addr = ipaddress.IPv4Address(value)
    except ValueError:
        return None
    return str(addr) if addr.is_global and not addr.is_multicast else None


_HOST_LABEL = re.compile(r"(?!-)[A-Za-z0-9-]{1,63}(?<!-)")
_TOP_LABEL = re.compile(r"[A-Za-z]{2,63}")  # "net": letters only, so "0x7f.0.0.1" can't pass as a name
_LOCAL_NAMES = ("localhost", "local")  # the PC itself, or names any machine on the LAN may answer


def _host(value: str) -> str | None:
    """A server's host from Valve: a strict public IPv4 address or a public DNS name, else None.

    A name has two or more ASCII labels of letters, digits and hyphens and ends in a letters-only label.
    Anything else can't be a Valve server: "cm host" and "[2001:db8::1]" can't be reached, so a list of
    them would blame the provider; "localhost", "0x7f.0.0.1" (127.0.0.1 to the resolver) and one-label LAN
    names reach the PC or the LAN, where the Steam client's own ports would answer. Skipped, a bad list falls
    back to Steam's web servers instead.
    """
    if value.replace(".", "").isdigit():  # all digits: only a strict address ("1.2.3" resolves oddly)
        return _ipv4(value)
    name = value.removesuffix(".")
    labels = name.split(".")
    if (
        len(name) > MAX_HOSTNAME_CHARS
        or len(labels) < 2
        or not all(_HOST_LABEL.fullmatch(label) for label in labels)
        or not _TOP_LABEL.fullmatch(labels[-1])
        or labels[-1].lower() in _LOCAL_NAMES
    ):
        return None
    return value


class LocalAddressError(OSError):
    """DNS gave a server's name only local addresses."""


class BadAddressError(ValueError):
    """A request that can't even start: a mistyped proxy setting, or a redirect to a malformed address.

    Not an HttpFailure: it says nothing about the network, so the check is skipped and nobody is blamed. It carries no
    text of the error it stands for, which can quote the proxy's address with its password.
    """


def short_error(exc: BaseException | str) -> str:
    """A few words on what went wrong: our own (translated) words for the common errors, else the OS's text."""
    if isinstance(exc, str):
        return exc if isinstance(exc, Msg) else _clip(exc)
    if isinstance(exc, LocalAddressError):
        return Msg("error.local_address")
    if isinstance(exc, BadAddressError):
        return Msg("error.bad_address")
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return Msg("error.timeout")
    if isinstance(exc, ConnectionRefusedError):
        return Msg("error.refused")
    if isinstance(exc, (ConnectionResetError, http.client.IncompleteRead)):  # both: cut off in the middle
        return Msg("error.reset")
    if isinstance(exc, socket.gaierror):
        return Msg("error.dns")
    if isinstance(exc, ssl.SSLError):
        return Msg("error.ssl")
    text = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
    return _clip(text) or type(exc).__name__  # nothing printable left: at least say what it was


def _is_error(error: str | None, key: str) -> bool:
    """Whether `error`, as `short_error()` gave it, is the one with this key."""
    return isinstance(error, Msg) and error.key == key


def _within[R](seconds: float, work: Callable[[], R]) -> R:
    """What `work()` returns or raises, or TimeoutError when it hasn't ended after `seconds`.

    For what no timeout can stop: `getaddrinfo()` waits as long as the system's resolver likes, and a request is a
    series of socket calls that each get the full timeout again. `work` runs in a daemon thread of its own, never in
    `parallel()`, whose pool waits for every task. An abandoned thread can't be stopped. It mostly ends soon after: the
    resolver gives up, and `_download()` watches the clock while it reads. One that someone keeps busy (many silent
    addresses, headers that trickle in) can live on, so past MAX_BOUNDED_CALLS no more start: that is a timeout too.
    """
    if sum(thread.name == "bounded-call" for thread in threading.enumerate()) >= MAX_BOUNDED_CALLS:
        raise TimeoutError
    answer: Future[R] = Future()

    def run() -> None:
        try:
            answer.set_result(work())
        except BaseException as exc:  # noqa: BLE001 - whatever it is belongs to the caller, who gets it below
            answer.set_exception(exc)

    threading.Thread(target=run, name="bounded-call", daemon=True).start()
    return answer.result(timeout=seconds)


def _lookup(name: str, deadline_s: float) -> list[str]:
    """The IPv4 addresses DNS gives for `name`. Raises OSError; TimeoutError when `deadline_s` ran out."""
    infos = _within(deadline_s, lambda: socket.getaddrinfo(name, 443, socket.AF_INET, socket.SOCK_STREAM))
    return [str(info[4][0]) for info in infos]


def _is_local(ip: str, router: str | None = None) -> bool:
    """Whether `ip` is this computer, a neighbour of the home router or no server's address at all.

    Not simply "not public": VPN and proxy programs answer DNS with stand-in addresses (198.18.0.0/15, 100.64.0.0/10,
    AntiZapret's 10.224.0.0/15, Proxifier's 127.8.x.x) and carry the connection through their tunnel, so a server
    really does answer there. A private address is only local beside the router: an ad blocker's or a login page's.
    """
    address = ipaddress.IPv4Address(ip)
    if address.is_loopback:
        return address in _THIS_COMPUTER
    if router and address in ipaddress.IPv4Network(f"{router}/24", strict=False):
        return True
    return gateway.gateway_ip(ip) is None


def tcp_probe(
    host: str, port: int, timeout: float = TCP_TIMEOUT_S, lookup_s: float = DNS_DEADLINE_S, router: str | None = None
) -> tuple[float | None, str | None]:
    """Open a TCP connection and close it. Returns (ms, error); the time is the connection's, without the DNS lookup.

    A name is connected to only at addresses that aren't local: the name comes from Valve, but the address from
    whoever answers the DNS question, and on this computer the Steam client's own ports would answer.
    """
    try:
        addresses = [host] if _ipv4(host) else [ip for ip in _lookup(host, lookup_s) if not _is_local(ip, router)]
    except OSError as exc:
        return None, short_error(exc)
    error: OSError = LocalAddressError()
    deadline = time.monotonic() + max(timeout, CONNECT_DEADLINE_S)
    for address in addresses:
        left = min(timeout, deadline - time.monotonic())
        if left <= 0:
            break
        t0 = time.perf_counter()
        try:
            with socket.create_connection((address, port), timeout=left):
                return (time.perf_counter() - t0) * 1000, None
        except OSError as exc:
            error = exc
    return None, short_error(error)


class HttpFailure(Exception):
    def __init__(self, message: str, status: int | None = None, cert_error: str | None = None) -> None:
        super().__init__(message)
        self.message = message  # may be a Msg; `str(exc)` would flatten it to text in one language
        self.status = status
        # Set (to the reason) only when the server's certificate was rejected: system clock, antivirus
        # HTTPS scanning, captive portal or missing CA certificates. Other TLS errors, such as a handshake
        # cut off by a middlebox, stay unflagged because they can be the provider's route.
        self.cert_error = cert_error


class _HttpsRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to another https address.

    urllib also goes on to `http://` and `ftp://`, where anyone on the way could write the answer. A refused redirect
    stays what it is, an answer with a 3xx status.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            return None
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            fp.close()  # or urllib reads this answer's body to its end first, with no limit on its size or time
        return new


class _ShortConnect(http.client.HTTPConnection):
    """Gives each of the server's addresses a part of the time only, so a silent first one leaves some for the next."""

    _through_proxy = False

    def set_tunnel(self, *args, **kwargs) -> None:
        self._through_proxy = True
        super().set_tunnel(*args, **kwargs)

    def connect(self) -> None:
        whole = self.timeout
        # Through a proxy, connect() also waits for it to reach Valve, which takes its time.
        if whole is not None and not self._through_proxy:
            self.timeout = min(TCP_TIMEOUT_S, whole / 2)
        try:
            super().connect()
        finally:
            self.timeout = whole
        self.sock.settimeout(whole)


class _HttpsConnection(http.client.HTTPSConnection, _ShortConnect):
    """HTTPSConnection.connect() opens the TCP connection with _ShortConnect's, then does TLS in the whole time."""


class _HttpsHandler(urllib.request.HTTPSHandler):
    def __init__(self) -> None:
        self._tls = ssl.create_default_context()  # verifies the certificate and the host name
        self._tls.set_alpn_protocols(["http/1.1"])
        super().__init__(context=self._tls)

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(_HttpsConnection, req, context=self._tls)


def _opener() -> urllib.request.OpenerDirector:
    """A new one for each request (about 20 ms): it reads the system's proxy settings when it is made, and a player
    who turned a proxy off as advised must not be measured through it again."""
    return urllib.request.build_opener(_HttpsHandler, _HttpsRedirects)


def _download(opener: urllib.request.OpenerDirector, req: urllib.request.Request, timeout: float) -> bytes:
    """The answer's body, one byte longer than MAX_BODY_BYTES at most. Raises TimeoutError once `timeout` is over."""
    deadline = time.monotonic() + timeout
    body = bytearray()
    with opener.open(req, timeout=timeout) as resp:
        # read1() returns what one socket read brings: read() would wait for all of it, and each of its socket reads
        # gets the full timeout again, so an answer that trickles in could hold it for hours.
        while chunk := resp.read1(min(READ_CHUNK_BYTES, MAX_BODY_BYTES + 1 - len(body))):
            body += chunk
            if time.monotonic() > deadline:
                raise TimeoutError
        # A connection cut in the middle looks like the end to read1(). Without this check half an answer would be
        # "not JSON", and the verdict would blame Valve for it.
        if len(body) <= MAX_BODY_BYTES and resp.length:
            raise http.client.IncompleteRead(b"", resp.length)
    return bytes(body)


def http_get_json(url: str, timeout: float = HTTP_TIMEOUT_S) -> tuple[Any, float]:
    """The JSON answer and the time it took in ms.

    Raises HttpFailure, `timeout` seconds after the call at the latest, or BadAddressError.
    """
    req = urllib.request.Request(  # noqa: S310 - only our own https URLs: CM_LIST_URL and a Game's
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    opener = _opener()  # before the clock starts: the time shown is the network's
    t0 = time.perf_counter()
    try:
        body = _within(timeout, lambda: _download(opener, req, timeout))
    except urllib.error.HTTPError as exc:
        exc.close()  # the error is the answer itself, with its connection still open
        raise HttpFailure(f"HTTP {exc.code}", status=exc.code) from exc
    except urllib.error.URLError as exc:
        reason = exc.reason
        cert = None
        if isinstance(reason, ssl.SSLCertVerificationError):
            cert = _clip(getattr(reason, "verify_message", None) or "") or "certificate verify failed"
        raise HttpFailure(short_error(reason), cert_error=cert) from exc
    except http.client.InvalidURL:  # an HTTPException, but about the address, not the network
        raise BadAddressError from None
    except (OSError, http.client.HTTPException) as exc:  # the link drops while the body is read, or the time is over
        raise HttpFailure(short_error(exc)) from exc
    except ValueError:
        raise BadAddressError from None
    ms = (time.perf_counter() - t0) * 1000
    if len(body) > MAX_BODY_BYTES:
        raise HttpFailure(Msg("error.too_big"), status=200)
    try:
        return json.loads(body), ms
    except (ValueError, RecursionError) as exc:  # RecursionError: nesting deeper than the parser's stack
        raise HttpFailure(Msg("error.not_json"), status=200) from exc


def parallel[T, R](func: Callable[[T], R], items: Iterable[T], workers: int = 16) -> list[R]:
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        return list(pool.map(func, items))


def fmt_ms(ms: float) -> str:
    return "<1 ms" if ms < 1 else f"{ms:.0f} ms"


def rtt_stats(got: list[float]) -> tuple[float | None, float | None]:
    """The average and the jitter (mean change between one answer and the next) of the answered pings."""
    avg = statistics.fmean(got) if got else None
    jitter = statistics.fmean(abs(a - b) for a, b in pairwise(got)) if len(got) >= 2 else None
    return avg, jitter


# --------------------------------------------------------------------------- #
# 0. Home network: ping, packet loss and jitter to the router (the default gateway)
# --------------------------------------------------------------------------- #
def check_gateway(ctx: Context) -> CheckResult:
    # Only reads the routing table, but macOS runs two commands for it, 2 s each at most: this is the worker thread.
    route = gateway.default_route()
    ip = route.gateway
    if ip is None:
        return _no_router(route)
    private = gateway.is_rfc1918(ip)
    ctx.router = ip if private else None
    # A public or CGNAT next hop is the provider's equipment or a VPN's, and it narrows down the user's public
    # address: it is never shown, in the window, the report or the CLI.
    where = [Msg("check.gateway.address", ip=ip) if private else Msg("check.gateway.address_hidden")]
    data: dict[str, Any] = {"private": private}
    if route.wifi is not None:  # missing when the system doesn't say
        where.append(Msg("check.gateway.over_wifi") if route.wifi else Msg("check.gateway.over_cable"))
        data["wifi"] = route.wifi
    if route.vpn:
        where.append(Msg("check.gateway.over_vpn"))
        data["vpn"] = True

    try:
        rtts = icmp.ping_series(ip, GATEWAY_PINGS, GATEWAY_TIMEOUT_MS, give_up_after=GATEWAY_GIVE_UP,
                                deadline_s=GATEWAY_DEADLINE_S)
    except Exception as exc:  # noqa: BLE001 - not via run_checks(): str(exc) can carry the hidden address
        return CheckResult("gateway", Status.SKIP, Msg("check.internal_error", error=type(exc).__name__), where,
                           data=data)
    got = [r for r in rtts if r is not None]
    # The summaries name "the router" only for a private address; else "the first hop", whoever's it is.
    # Both keys are written out (one key per whole sentence), so the catalogue scan in test_i18n sees them.
    if not got:
        # Many routers ignore ping: that says nothing about the network, so nobody is blamed.
        summary = Msg("check.gateway.no_reply") if private else Msg("check.gateway.first_hop_no_reply")
        return CheckResult("gateway", Status.SKIP, summary, where, data=data | {"no_reply": True})

    avg, jitter = rtt_stats(got)
    avg = avg or 0.0
    # The router's ping is the median: one late reply among quick ones is jitter, not a slow router.
    typical = statistics.median(got)
    lost = len(rtts) - len(got)
    loss = 100.0 * lost / len(rtts)
    jit = fmt_ms(jitter) if jitter is not None else "—"
    jitter = jitter or 0.0
    details = [*where, Msg("check.gateway.quality", sent=len(rtts), loss=loss, avg=fmt_ms(avg), jitter=jit)]
    data |= {"loss": round(loss, 1), "avg_ms": round(avg, 1), "median_ms": round(typical, 1),
             "jitter": round(jitter, 1)}

    def result(status: Status, summary: str, flag: str | None = None) -> CheckResult:
        return CheckResult("gateway", status, summary, details, latency_ms=typical,
                           data=(data | {flag: True}) if flag else data)

    # One lost or late reply of 10 is 10%: the relays' 30 pings need two too, so the router needs two.
    if lost >= GATEWAY_MIN_LOST and loss > LOSS_WARN_PCT:
        return result(Status.WARN, Msg("check.gateway.lossy", loss=loss) if private
                      else Msg("check.gateway.first_hop_lossy", loss=loss), "lossy")
    if typical > GATEWAY_HIGH_PING_MS:
        ms = fmt_ms(typical)
        return result(Status.WARN, Msg("check.gateway.high_ping", ms=ms) if private
                      else Msg("check.gateway.first_hop_high_ping", ms=ms), "high_ping")
    if jitter > JITTER_WARN_MS:
        return result(Status.WARN, Msg("check.gateway.jittery", jitter=jit) if private
                      else Msg("check.gateway.first_hop_jittery", jitter=jit), "jittery")
    ms = fmt_ms(typical)  # the summary's ping is the typical one, as for "slow"; the detail line has the average
    return result(Status.OK, Msg("check.gateway.ok", ms=ms, loss=loss, jitter=jit) if private
                  else Msg("check.gateway.first_hop_ok", ms=ms, loss=loss, jitter=jit))


def _no_router(route: gateway.Route) -> CheckResult:
    """No router to measure: the row says why, as far as the routing table tells. Nobody is blamed for it."""
    data = {"no_gateway": True}
    summary, why = Msg("check.gateway.not_found"), Msg("check.gateway.not_found_why")
    if route.missing:
        data["no_route"] = True
        why = Msg("check.gateway.no_route_why")
    if route.vpn:
        data["vpn"] = True
        why = Msg("check.gateway.vpn_why")
    if route.dial_up:
        data["dial_up"] = True
        summary, why = Msg("check.gateway.dial_up"), Msg("check.gateway.dial_up_why")
    details: list[str] = [why, Msg("check.gateway.over_vpn")] if route.dial_up and route.vpn else [why]
    return CheckResult("gateway", Status.SKIP, summary, details, data=data)


# --------------------------------------------------------------------------- #
# 1. Internet
# --------------------------------------------------------------------------- #
def check_internet(ctx: Context) -> CheckResult:
    results = parallel(lambda p: tcp_probe(p[0], p[1]), INTERNET_PROBES)
    details: list[str] = []
    ok: list[float] = []
    for (ip, port, name), (ms, err) in zip(INTERNET_PROBES, results):
        if ms is None:
            details.append(Msg("check.probe_failed", target=f"{name} ({ip}:{port})", error=err))
        else:
            details.append(f"{name} ({ip}:{port}) — {fmt_ms(ms)}")
            ok.append(ms)

    ctx.internet_ok = bool(ok)
    if not ok:
        return CheckResult("internet", Status.FAIL, Msg("check.internet.fail"), details)
    return CheckResult(
        "internet",
        Status.OK,
        Msg("check.internet.ok", ok=len(ok), total=len(INTERNET_PROBES), ms=fmt_ms(min(ok))),
        details,
        latency_ms=min(ok),
    )


# --------------------------------------------------------------------------- #
# 2. DNS
# --------------------------------------------------------------------------- #
def _resolve(name: str) -> tuple[str | None, float | None, str | None]:
    t0 = time.perf_counter()
    try:
        addresses = _lookup(name, DNS_DEADLINE_S)
    except OSError as exc:
        return None, None, short_error(exc)
    return addresses[0], (time.perf_counter() - t0) * 1000, None


def check_dns(ctx: Context) -> CheckResult:
    names = STEAM_DNS_NAMES + OTHER_DNS_NAMES
    results = parallel(_resolve, names)
    details: list[str] = []
    failed: list[str] = []
    times: list[float] = []
    for name, (ip, ms, err) in zip(names, results):
        if ip is None:
            failed.append(name)
            details.append(Msg("check.dns.name_failed", name=name, error=err))
        else:
            times.append(ms or 0.0)
            details.append(f"{name} → {ip} ({fmt_ms(ms or 0.0)})")
        if name in STEAM_DNS_NAMES and _is_error(err, "error.timeout"):  # another name alone says little about Steam's
            ctx.dns_stalled = True

    steam_failed = any(n in failed for n in STEAM_DNS_NAMES)
    if len(failed) == len(names):
        return CheckResult("dns", Status.FAIL, Msg("check.dns.fail"), details, data={"steam_dns_fail": True})
    if failed:
        return CheckResult(
            "dns",
            Status.WARN,
            Msg("check.dns.some_failed", names=", ".join(failed)),
            details,
            data={"steam_dns_fail": steam_failed},
        )
    return CheckResult("dns", Status.OK, Msg("check.dns.ok", ms=fmt_ms(max(times))), details,
                       latency_ms=max(times))


# --------------------------------------------------------------------------- #
# 3. Steam Web API
# --------------------------------------------------------------------------- #
def check_steam_api(ctx: Context) -> CheckResult:
    try:
        data, ms = http_get_json(CM_LIST_URL, timeout=ctx.request_s)
    except HttpFailure as exc:
        ctx.steam_api_stalled = _is_error(exc.message, "error.timeout")
        if exc.status is not None:
            # We reached Valve, but Valve answered with an error.
            return CheckResult(
                "steam_api",
                Status.WARN,
                Msg("check.steam_api.server_error", error=exc.message),
                [CM_LIST_URL],
                data={"reached": True, "server_error": True},
            )
        if exc.cert_error:
            # The certificate presented for Valve's name was rejected, so we can't tell whether Valve was
            # reached at all. Usually the PC or a captive portal, not the provider's route.
            return CheckResult(
                "steam_api",
                Status.FAIL,
                Msg("check.steam_api.cert_error", error=exc.message),
                [CM_LIST_URL, Msg("check.steam_api.certificate", reason=exc.cert_error)],
                data={"reached": False, "cert_error": True},
            )
        return CheckResult(
            "steam_api",
            Status.FAIL,
            Msg("check.steam_api.unreachable", error=exc.message),
            [CM_LIST_URL],
            data={"reached": False},
        )

    response = data.get("response") if isinstance(data, dict) else None
    servers = response.get("serverlist") if isinstance(response, dict) else None
    servers = [s for s in servers if isinstance(s, dict)] if isinstance(servers, list) else []
    if not servers:
        return CheckResult(
            "steam_api",
            Status.WARN,
            Msg("check.steam_api.empty"),
            data={"reached": True, "server_error": True},
        )

    ctx.cm_servers = servers
    dcs: list[str] = []
    for s in servers:
        dc = _valve_text(s.get("dc"))
        if dc and dc not in dcs:
            dcs.append(dc)
            if len(dcs) == SHOWN_DATA_CENTERS:  # all that is shown; a longer search is wasted (rule 3)
                break
    return CheckResult(
        "steam_api",
        Status.OK,
        Msg("check.steam_api.ok", ms=fmt_ms(ms), count=len(servers)),
        [Msg("check.steam_api.data_centers", dcs=", ".join(dcs))] if dcs else [],
        latency_ms=ms,
        data={"reached": True},
    )


# --------------------------------------------------------------------------- #
# 4. Steam login (CM) servers
# --------------------------------------------------------------------------- #
def pick_cm_targets(servers: list[dict[str, Any]], limit: int = CM_TARGETS) -> list[tuple[str, int, str]]:
    websockets = [s for s in servers if s.get("type") == "websockets"]
    pool = websockets or servers
    out: list[tuple[str, int, str]] = []
    for s in pool:
        endpoint = _valve_text(s.get("endpoint"), MAX_HOSTNAME_CHARS + 7)  # host, trailing ".", ":", port
        host, sep, port = (endpoint or "").rpartition(":")
        host = _host(host) if sep and host else None
        # ASCII digits only: "²".isdigit() is true, but int("²") raises.
        if not host or not (port.isascii() and port.isdigit() and 0 < int(port) <= 65535):
            continue
        out.append((host, int(port), _valve_text(s.get("dc")) or "?"))
        if len(out) >= limit:
            break
    return out


def check_steam_cm(ctx: Context) -> CheckResult:
    targets = pick_cm_targets(ctx.cm_servers)
    fallback = not targets
    if fallback:
        targets = STEAM_FALLBACK_HOSTS

    results = parallel(lambda t: tcp_probe(t[0], t[1], lookup_s=ctx.lookup_s, router=ctx.router), targets)
    details: list[str] = []
    ok: list[float] = []
    for (host, port, dc), (ms, err) in zip(targets, results):
        label = f"{host}:{port} [{dc}]"
        if ms is None:
            details.append(Msg("check.probe_failed", target=label, error=err))
        else:
            ok.append(ms)
            details.append(f"{label} — {fmt_ms(ms)}")
    if fallback:
        details.insert(0, Msg("check.steam_cm.fallback"))

    n_ok, n = len(ok), len(targets)
    data = {"fallback": fallback, "ok": n_ok, "total": n}
    # Most servers can't be reached, and only because their names lead to local addresses: that is the DNS (an ad
    # blocker's, a hosts file), not a route. Of the three web servers not one may answer: a hosts file often blocks a
    # few of Steam's sites on purpose, which stops no login.
    blocked = n_ok == 0 if fallback else n_ok * 2 < n
    if blocked and all(_is_error(err, "error.local_address") for ms, err in results if ms is None):
        data["local_dns"] = True
    # Separate keys for the login and the web servers: a language inflects the words around them differently.
    if n_ok == 0:
        summary = Msg("check.steam_cm.web_fail") if fallback else Msg("check.steam_cm.fail")
        return CheckResult("steam_cm", Status.FAIL, summary, details, data=data)
    median = statistics.median(ok)
    if n_ok * 2 >= n:
        shown = fmt_ms(median)
        summary = (Msg("check.steam_cm.web_ok", ok=n_ok, total=n, ms=shown) if fallback
                   else Msg("check.steam_cm.ok", ok=n_ok, total=n, ms=shown))
        return CheckResult("steam_cm", Status.OK, summary, details, latency_ms=median, data=data)
    return CheckResult("steam_cm", Status.WARN, Msg("check.steam_cm.partial", ok=n_ok, total=n), details,
                       latency_ms=median, data=data)


# --------------------------------------------------------------------------- #
# 5. The game's Game Coordinator (indirect, through the Web API). The key `dota_gc` is from the time of one game and
#    stays: users' reports, the verdict and the tests know it (rule 4).
# --------------------------------------------------------------------------- #
GC_VERSION_MAX_CHARS = 20  # Valve's version is a number; anything longer is not one
CLIENT_READ_DEADLINE_S = 1.5  # the installed version takes milliseconds to read; longer means a stuck network mount
# The hint's request starts after that read, so read + request stay within the check's own request (HTTP_TIMEOUT_S, or
# HURRIED_DEADLINE_S); the request is only a hint, so it gets half of it.
CLIENT_REQUEST_TIMEOUT_S = 4.0


def _gc_note(game: Game) -> list[str]:
    # Made on every call, not once at import, so it is in the language of the run.
    return [Msg("check.dota_gc.note", game=game.short, login=game.login)]


def _gc_number(value: object) -> int | None:
    """A GC version from Valve as a positive number (an int, or ASCII digits), else None."""
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or len(value) > GC_VERSION_MAX_CHARS or not (value.isascii() and value.isdigit()):
        return None
    return int(value) or None  # 0 means "no version"


def _gc_version(result: dict[str, Any]) -> str | None:
    """Valve's GC version as short text, or None when it is missing or not a number / short string."""
    for name in ("active_version", "deploy_version"):
        value = result.get(name)
        if not value or isinstance(value, bool):  # 0 / "" mean "no version": try the next one
            continue
        text = _valve_text(str(value) if isinstance(value, int) else value, GC_VERSION_MAX_CHARS)
        if text:
            return text
    return None


_last_client_read: list[threading.Thread] = []  # the newest read of the installed version: at most one thread


def start_client_read(game: Game) -> Callable[[], int | None]:
    """Starts reading the installed game's version and returns the function that waits for it.

    The read runs in a daemon thread of its own, never in `parallel()`: that pool waits for every task, and a library on
    a dead network mount can block a read for minutes. The wait ends `CLIENT_READ_DEADLINE_S` after the start and gives
    None when there is no answer then. A thread can't be stopped, so while one is still stuck no second one starts (a
    window re-run every few seconds would pile them up on the same mount) and that run gets no answer at all.
    Not locked: a run starts only after the last one ended (the window refuses a second worker, the terminal makes one).
    """
    if _last_client_read and _last_client_read[0].is_alive():
        return lambda: None
    answer: list[int | None] = []
    thread = threading.Thread(target=lambda: answer.append(game_install.client_version(game)), name="client-read",
                              daemon=True)
    deadline = time.monotonic() + CLIENT_READ_DEADLINE_S
    try:
        thread.start()
    except RuntimeError:  # the OS has no thread to give: the hint is lost, the check isn't
        return lambda: None
    _last_client_read[:] = [thread]

    def wait() -> int | None:
        thread.join(max(0.0, deadline - time.monotonic()))
        return answer[0] if answer else None

    return wait


def _ask(url: str, timeout: float = HTTP_TIMEOUT_S) -> tuple[Any, float] | HttpFailure:
    """`http_get_json()` with its failure returned instead of raised, so two requests can run side by side."""
    try:
        return http_get_json(url, timeout=timeout)
    except HttpFailure as exc:
        return exc


def _client_versions(game: Game, installed: Callable[[], int | None], timeout: float) -> tuple[int, int] | None:
    """(the installed game's version, the oldest one Valve's GC accepts), or None when either is unknown.

    Valve is asked only once the local version is known: with no game to compare, the request would be needless. Any
    odd answer is None, never an accusation: this only adds a hint to what the network checks found, and a hint must
    never cost the GC check its own answer, so even a crash here is None."""
    try:
        local = installed()
        if local is None:
            return None
        answer = _ask(game.gc_client_url, timeout=timeout)
        result = answer[0].get("result") if not isinstance(answer, HttpFailure) and isinstance(answer[0], dict) else None
        if not isinstance(result, dict) or result.get("success") is not True:
            return None
        minimum = _gc_number(result.get("min_allowed_version"))
        # A version has at most as many digits as the local one can: a longer number from Valve isn't one.
        return (local, minimum) if minimum and minimum < 10**game_install.VERSION_MAX_DIGITS else None
    except Exception:  # noqa: BLE001 - the hint must never cost the GC check its answer
        return None


def check_dota_gc(ctx: Context) -> CheckResult:
    game = ctx.game
    note = _gc_note(game)
    # The two requests and the read of Steam's files run side by side: the run takes as long as the slowest.
    wait_for_installed = start_client_read(game)
    hint_timeout = min(CLIENT_REQUEST_TIMEOUT_S, ctx.request_s - CLIENT_READ_DEADLINE_S)
    with ThreadPoolExecutor(max_workers=2) as pool:
        asked = pool.submit(_ask, game.gc_version_url, timeout=ctx.request_s)
        compared = pool.submit(_client_versions, game, wait_for_installed, hint_timeout)
        answer, versions = asked.result(), compared.result()
    if isinstance(answer, HttpFailure):
        if answer.status is not None and answer.status >= 500:
            return CheckResult("dota_gc", Status.FAIL,
                               Msg("check.dota_gc.down", game=game.short, error=answer.message),
                               note, data={"gc_down": True})
        # 4xx, bad JSON or a network error: we can't judge.
        return CheckResult("dota_gc", Status.SKIP, Msg("check.dota_gc.unknown", error=answer.message), note,
                           data={"unknown": True})

    data, ms = answer
    result = data.get("result") if isinstance(data, dict) else None
    if not isinstance(result, dict) or "success" not in result:
        return CheckResult("dota_gc", Status.SKIP, Msg("check.dota_gc.bad_answer"),
                           note, data={"unknown": True})
    if result.get("success") is not True:
        return CheckResult("dota_gc", Status.FAIL,
                           Msg("check.dota_gc.down", game=game.short, error="success = false"),
                           note, data={"gc_down": True})

    # The installed game is older than the GC accepts: it refuses the login, and Dota hangs on "Logging in" until Steam
    # updates it. A hint only: Steam's files are the user's to edit, so the verdict puts it after every network
    # rule (the row still shows it). Both flags can hold at once; the row then tells the actionable one.
    flags: dict[str, bool] = {}
    outdated = versions if versions is not None and versions[0] < versions[1] else None
    if outdated:
        flags["client_outdated"] = True
    # The deployed version differs from the running one: Valve is switching the GC to another version. While it
    # restarts, the game can hang while it logs in and matches drop to "Reconnect", although the GC still answers here.
    # CS2's are always 0, "no version", so nothing is claimed for it.
    active, deploy = _gc_number(result.get("active_version")), _gc_number(result.get("deploy_version"))
    updating = bool(active and deploy and active != deploy)
    if updating:
        flags["gc_updating"] = True
    if outdated:
        local, minimum = outdated
        return CheckResult("dota_gc", Status.WARN,
                           Msg("check.dota_gc.client_outdated", game=game.short, local=local, minimum=minimum),
                           note, latency_ms=ms, data=flags)
    if updating:
        return CheckResult("dota_gc", Status.WARN,
                           Msg("check.dota_gc.updating", ms=fmt_ms(ms), active=active, deploy=deploy),
                           note, latency_ms=ms, data=flags)

    version = _gc_version(result)
    summary = (Msg("check.dota_gc.ok_version", game=game.short, ms=fmt_ms(ms), version=version) if version
               else Msg("check.dota_gc.ok", game=game.short, ms=fmt_ms(ms)))
    return CheckResult("dota_gc", Status.OK, summary, note, latency_ms=ms)


# --------------------------------------------------------------------------- #
# 6. Valve game network (SDR relays): ping, packet loss, jitter
# --------------------------------------------------------------------------- #
def parse_sdr_pops(cfg: Any) -> list[Pop]:
    """Valve's relay sites with one IPv4 address each. Entries of the wrong type are skipped, not trusted."""
    pops = cfg.get("pops") if isinstance(cfg, dict) else None
    if not isinstance(pops, dict):
        return []
    out: list[Pop] = []
    for key, pop in pops.items():
        code = _valve_text(key)
        relays = pop.get("relays") if isinstance(pop, dict) else None
        if not code or not isinstance(relays, list):
            continue
        # A strict address, or the site is skipped: one that can't be pinged would look like a routing problem.
        ip = next((addr for r in relays if isinstance(r, dict) and (addr := _ipv4(r.get("ipv4")))), None)
        if ip:
            out.append(Pop(code, _valve_text(pop.get("desc")) or code, ip))
    return out


@dataclass
class Quality:
    pop: Pop
    sent: int
    received: int
    avg_ms: float | None
    jitter_ms: float | None

    @property
    def loss_pct(self) -> float:
        return 100.0 * (self.sent - self.received) / self.sent if self.sent else 0.0


def measure_quality(pop: Pop, count: int = QUALITY_PINGS) -> Quality:
    rtts = icmp.ping_series(pop.ip, count)
    got = [r for r in rtts if r is not None]
    avg, jitter = rtt_stats(got)
    return Quality(pop, count, len(got), avg, jitter)


def check_relays(ctx: Context) -> CheckResult:
    try:
        cfg, _ = http_get_json(ctx.game.relays_url, timeout=ctx.relay_list_s)
    except HttpFailure as exc:
        return CheckResult("relays", Status.SKIP, Msg("check.relays.list_failed", error=exc.message))
    pops = parse_sdr_pops(cfg)
    if not pops:
        return CheckResult("relays", Status.SKIP, Msg("check.relays.empty"))
    if len(pops) > MAX_POPS:
        return CheckResult("relays", Status.SKIP, Msg("check.relays.list_failed", error=Msg("error.too_big")))

    control = parallel(icmp.ping, CONTROL_PING_IPS)
    first = parallel(lambda p: icmp.ping(p.ip), pops, workers=24)
    rtt = dict(zip(pops, first))
    missing = [p for p in pops if rtt[p] is None]
    for pop, value in zip(missing, parallel(lambda p: icmp.ping(p.ip), missing, workers=24)):
        rtt[pop] = value

    answered = {pop: ms for pop, ms in rtt.items() if ms is not None}
    responding = sorted((p for p in pops if p in answered), key=answered.__getitem__)
    control_ok = any(c is not None for c in control)
    if not responding:
        if control_ok:
            return CheckResult(
                "relays",
                Status.WARN,
                Msg("check.relays.routing"),
                [Msg("check.relays.checked", count=len(pops))],
                data={"routing": True},
            )
        return CheckResult(
            "relays",
            Status.SKIP,
            Msg("check.relays.icmp_blocked"),
            data={"icmp_blocked": True},
        )

    details: list[str] = [f"{p.desc} ({p.code}) — {fmt_ms(rtt[p] or 0.0)}" for p in responding[:6]]
    details.append(Msg("check.relays.responded", ok=len(responding), total=len(pops)))

    quality = parallel(measure_quality, responding[:QUALITY_POPS])
    for q in quality:
        avg = fmt_ms(q.avg_ms) if q.avg_ms is not None else "—"
        jit = fmt_ms(q.jitter_ms) if q.jitter_ms is not None else "—"
        details.append(
            Msg("check.relays.quality", pop=q.pop.desc, sent=q.sent, loss=q.loss_pct, avg=avg, jitter=jit)
        )

    total_sent = sum(q.sent for q in quality)
    total_recv = sum(q.received for q in quality)
    loss = 100.0 * (total_sent - total_recv) / total_sent if total_sent else 0.0
    best = min((q for q in quality if q.avg_ms is not None), key=lambda q: q.avg_ms or 0.0, default=None)
    best_ms = best.avg_ms if best and best.avg_ms is not None else (rtt[responding[0]] or 0.0)
    best_name = best.pop.desc if best else responding[0].desc
    jitters = [q.jitter_ms for q in quality if q.jitter_ms is not None]
    jitter = min(jitters) if jitters else 0.0
    data = {"loss": round(loss, 1), "best_ms": round(best_ms, 1), "jitter": round(jitter, 1)}

    if loss > LOSS_WARN_PCT:
        return CheckResult("relays", Status.WARN, Msg("check.relays.lossy", loss=loss),
                           details, latency_ms=best_ms, data=data | {"lossy": True})
    if best_ms > HIGH_PING_MS:
        return CheckResult("relays", Status.WARN, Msg("check.relays.high_ping", ms=fmt_ms(best_ms), pop=best_name),
                           details, latency_ms=best_ms, data=data | {"high_ping": True})
    if jitter > JITTER_WARN_MS:
        return CheckResult("relays", Status.WARN, Msg("check.relays.jittery", ms=fmt_ms(jitter)),
                           details, latency_ms=best_ms, data=data | {"jittery": True})
    return CheckResult(
        "relays",
        Status.OK,
        Msg("check.relays.ok", pop=best_name, ms=fmt_ms(best_ms), loss=loss),
        details,
        latency_ms=best_ms,
        data=data,
    )


# --------------------------------------------------------------------------- #
# Runner
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class CheckSpec:
    key: str
    title_key: str  # i18n keys; `title` and `hint` look them up in the language current when they are read
    hint_key: str
    func: Callable[[Context], CheckResult]
    game: Game = DOTA2  # named in the Game Coordinator's title (`checks_for()`)

    @property
    def title(self) -> str:
        # A Msg, so `CheckResult.title` can be shown again in another language.
        return Msg(self.title_key, title=self.game.name)

    @property
    def hint(self) -> str:
        return Msg(self.hint_key)


CHECKS: list[CheckSpec] = [
    # The router first: from the nearest hop to the farthest, and it still runs when the internet is down.
    CheckSpec("gateway", "check.gateway.title", "check.gateway.hint", check_gateway),
    CheckSpec("internet", "check.internet.title", "check.internet.hint", check_internet),
    CheckSpec("dns", "check.dns.title", "check.dns.hint", check_dns),
    CheckSpec("steam_api", "check.steam_api.title", "check.steam_api.hint", check_steam_api),
    CheckSpec("steam_cm", "check.steam_cm.title", "check.steam_cm.hint", check_steam_cm),
    CheckSpec("dota_gc", "check.dota_gc.title", "check.dota_gc.hint", check_dota_gc),
    CheckSpec("relays", "check.relays.title", "check.relays.hint", check_relays),
]


def checks_for(game: Game) -> list[CheckSpec]:
    """`CHECKS` for one game: the same checks in the same order, with that game's name in their titles."""
    return [replace(spec, game=game) for spec in CHECKS]


def run_checks(
    on_start: Callable[[CheckSpec], None] | None = None,
    on_result: Callable[[CheckResult], None] | None = None,
    game: Game = DOTA2,
) -> dict[str, CheckResult]:
    ctx = Context(game=game)
    results: dict[str, CheckResult] = {}
    for spec in checks_for(game):
        if on_start:
            on_start(spec)
        if not ctx.internet_ok:
            res = CheckResult(spec.key, Status.SKIP, Msg("check.skipped_no_internet"))
        else:
            try:
                res = spec.func(ctx)
            except Exception as exc:  # noqa: BLE001 - a bug in a check must not kill the run
                res = CheckResult(spec.key, Status.SKIP, Msg("check.internal_error", error=short_error(exc)))
        res.title = spec.title
        results[spec.key] = res
        if on_result:
            on_result(res)
    return results

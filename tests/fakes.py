"""A fake network so the checks can be tested without internet."""

from __future__ import annotations

import socket
import ssl
import sys
from urllib.parse import urlsplit

from wholagged import checks, game_install, gateway, icmp
from wholagged.games import GAMES, Game

CM_LIST = {
    "response": {
        "serverlist": [
            {"endpoint": "ext1-fra1.steamserver.net:27019", "type": "websockets", "dc": "fra1"},
            {"endpoint": "ext2-fra1.steamserver.net:27019", "type": "websockets", "dc": "fra1"},
            {"endpoint": "ext1-sto1.steamserver.net:27019", "type": "websockets", "dc": "sto1"},
            {"endpoint": "ext1-vie1.steamserver.net:443", "type": "websockets", "dc": "vie1"},
            {"endpoint": "155.133.248.34:27017", "type": "netfilter", "dc": "fra1"},
        ],
        "success": True,
    }
}
SDR = {
    "revision": 1,
    "pops": {
        "sto": {"desc": "Stockholm", "relays": [{"ipv4": "155.133.226.1", "port_range": [27015, 27060]}]},
        "vie": {"desc": "Vienna", "relays": [{"ipv4": "155.133.226.2", "port_range": [27015, 27060]}]},
        "fra": {"desc": "Frankfurt", "relays": [{"ipv4": "155.133.226.3", "port_range": [27015, 27060]}]},
        "dxb": {"desc": "Dubai", "relays": [{"ipv4": "155.133.226.4", "port_range": [27015, 27060]}]},
        "sgp": {"desc": "Singapore", "relays": [{"ipv4": "155.133.226.5", "port_range": [27015, 27060]}]},
        "nocfg": {"desc": "No relays"},
    },
}
GC_OK = {"result": {"success": True, "deploy_version": 7001, "active_version": 7001}}
GC_CLIENT_OK = {"result": {"success": True, "min_allowed_version": 7001, "active_version": 7001}}
# CS2's own answer (2026-12-31): it is up, but its versions are zeros.
GC_NO_VERSION = {"result": {"success": True, "deploy_version": 0, "active_version": 0}}
CLIENT = 7001  # every game installed on the fake PC: the version the fake GC accepts
RELAY_MS = {
    "155.133.226.1": 58.0,
    "155.133.226.2": 47.0,
    "155.133.226.3": 52.0,
    "155.133.226.4": 71.0,
    "155.133.226.5": 160.0,
}
CONTROL = {"1.1.1.1": 9.0, "8.8.8.8": 11.0}
ROUTER = "192.168.1.1"  # the default gateway: a home router's private address
ROUTER_MS = 2.0
LOOPBACK_MS = 0.1


# The error words the real helpers give: `short_error()` of the exception they would catch, so the fake
# network returns the same `i18n.Msg` texts as production, in the language current when the check runs.
def _timeout() -> str:
    return checks.short_error(TimeoutError())


def _no_such_name() -> str:
    return checks.short_error(socket.gaierror())


def _bad_certificate() -> str:
    return checks.short_error(ssl.SSLCertVerificationError(1, "certificate verify failed"))


def _refused() -> str:
    return checks.short_error(ConnectionRefusedError())


def _local_address() -> str:
    return checks.short_error(checks.LocalAddressError())


class FakeNet:
    """Each attribute is a knob a test can turn to break one part of the network.

    It plays a Windows PC wherever the tests run: the advice depends on `sys.platform` (`verdict.for_system()`), and most
    tests compare Windows' texts. `platform` makes it a Mac ("darwin") or a Linux PC ("linux").
    """

    def __init__(self, platform: str = "win32") -> None:
        self.platform = platform
        self.internet = True
        self.dns = True
        self.unresolved: set[str] = set()  # names that don't resolve while the rest of DNS works
        self.refused_hosts: set[str] = set()  # names that resolve but refuse TCP (a firewall, a blocked route)
        self.local_hosts: set[str] = set()  # names DNS gives only a local address for (an ad blocker, a hosts file)
        self.slow_dns: set[str] = set()  # names whose lookup runs out of time
        # url -> the JSON answer; an int is that HTTP status; an exception is raised as is (a bug in the check)
        self.http: dict[str, object] = {
            checks.CM_LIST_URL: CM_LIST,
        }
        # What Valve really answers for each game (`Game`'s addresses). One game's answer is changed by its own address,
        # and an address a game doesn't have is a KeyError: asking for it is a bug.
        for game in GAMES.values():
            self.http[game.relays_url] = SDR
            self.http[game.gc_version_url] = GC_OK if game.version_folder else GC_NO_VERSION
            if game.version_folder:
                self.http[game.gc_client_url] = GC_CLIENT_OK
        # The version of each game the PC has installed (`Game.id` -> version), as `game_install.client_version()`
        # reads it from Steam's files: None for no such game (or one that can't be read). The real Steam folder is never
        # touched by a test.
        self.clients: dict[str, int | None] = dict.fromkeys(GAMES, CLIENT)
        self.clients_read: list[str] = []  # the games whose files were asked for
        self.requested: list[str] = []  # every URL asked for, to show a request was (not) made
        self.timeouts: dict[str, float] = {}  # the timeout each URL was asked with (the last time)
        self.slow_http: dict[str, float] = {}  # url -> seconds its answer takes: past the request's timeout, a timeout
        self.lookup_limits: set[float] = set()  # how long the probed servers' names had to resolve
        self.tcp_ok = True
        self.cert_ok = True  # False: HTTPS certificate check fails (clock, antivirus, captive portal)
        self.relays_ok = True
        self.control_ok = True
        self.loss_every: int | None = None  # drop every Nth ping to each relay
        self.relay_extra_ms = 0.0
        self.relay_jitter_ms = 0.0  # every 2nd ping to each relay is this much slower; control pings aren't
        # Pings per relay IP. Counted per IP, not in total: the relays are pinged in parallel threads, and a
        # shared counter would hand out the dropped or slow pings in whatever order the threads ran.
        self._pings: dict[str, int] = {}
        self.pinged: list[str] = []  # every ping, control ones too, for "no ping was sent" asserts
        # The router (the default gateway). It answers whatever the internet does: `internet = False` is the
        # provider's side. None: no default route with a router (not connected, PPPoE dialled by the PC).
        self.gateway: str | None = ROUTER
        # What else the routing table says (`gateway.Route`). By default it doesn't say how the PC reaches the router, nor
        # why there is none, so the texts name every possibility.
        self.wifi: bool | None = None  # True: Wi-Fi, False: a cable
        self.dial_up = False  # the PC dials the internet itself; goes with `gateway = None`
        self.vpn = False  # the traffic enters a VPN; `gateway` is the router under it, or None
        self.no_route = False  # the table has no way to the internet; goes with `gateway = None`
        self.router_ok = True  # False: the router ignores ping (or the Wi-Fi is gone)
        self.router_loss_every: int | None = None  # drop every Nth ping to the router
        self.router_extra_ms = 0.0
        self.router_jitter_ms = 0.0  # every 2nd ping to the router is this much slower
        # The router's replies in order (None: lost), in place of the knobs above; a ping past the end is lost.
        self.router_rtts: list[float | None] | None = None
        self.router_error: BaseException | None = None  # raised by a ping to the router (a crash in the ping code)
        self.ping_timeouts: list[tuple[str, int]] = []  # (ip, timeout_ms) of every ping
        # A simulated clock for `icmp._monotonic` (ping_series' deadline), in seconds. A ping to the router takes
        # its reply time, or its timeout when unanswered; every sleep adds its seconds. Other pings take no time:
        # they run in parallel threads after the router, and no deadline reads the clock for them.
        self.clock = 0.0

    def install(self, monkeypatch) -> FakeNet:
        monkeypatch.setattr(sys, "platform", self.platform)
        monkeypatch.setattr(checks, "tcp_probe", self.tcp_probe)
        monkeypatch.setattr(checks, "_resolve", self.resolve)
        monkeypatch.setattr(checks, "http_get_json", self.http_get_json)
        monkeypatch.setattr(icmp, "ping", self.ping)
        monkeypatch.setattr(game_install, "client_version", self.client_version)
        monkeypatch.setattr(gateway, "default_route", lambda platform=None: self.route())
        monkeypatch.setattr(icmp.time, "sleep", self._sleep)
        monkeypatch.setattr(icmp, "_monotonic", lambda: self.clock)
        return self

    def route(self) -> gateway.Route:
        return gateway.Route(self.gateway, self.wifi, self.dial_up, self.vpn, self.no_route)

    def client_version(self, game: Game, roots=None):
        self.clients_read.append(game.id)
        return self.clients[game.id] if game.version_folder else None

    def _sleep(self, seconds):
        self.clock += seconds

    def tcp_probe(self, host, port, timeout=0, lookup_s=checks.DNS_DEADLINE_S, router=None):
        if not checks._ipv4(host):
            self.lookup_limits.add(lookup_s)  # set.add is atomic: the servers are probed in parallel threads
        if not self.internet:
            return None, _timeout()
        if host[0].isdigit() and host.count(".") == 3 and host in CONTROL | {"9.9.9.9": 0}:
            return 12.0, None
        if not self.dns or host in self.unresolved:
            return None, _no_such_name()
        if host in self.slow_dns:
            return None, _timeout()
        if host in self.local_hosts:
            return None, _local_address()
        if host in self.refused_hosts:
            return None, _refused()
        return (35.0, None) if self.tcp_ok else (None, _timeout())

    def resolve(self, name):
        if name in self.slow_dns:
            return None, None, _timeout()
        if self.internet and self.dns and name not in self.unresolved:
            return "1.2.3.4", 4.0, None
        return None, None, _no_such_name()

    def http_get_json(self, url, timeout=0):
        self.requested.append(url)  # list.append is atomic: the GC's two requests run in parallel threads
        self.timeouts[url] = timeout
        if self.slow_http.get(url, 0) > timeout:
            raise checks.HttpFailure(_timeout())
        if not (self.internet and self.dns and self.tcp_ok):
            raise checks.HttpFailure(_timeout())
        host = urlsplit(url).hostname
        if host in self.unresolved:
            raise checks.HttpFailure(_no_such_name())
        if host in self.refused_hosts:
            raise checks.HttpFailure(_refused())
        if not self.cert_ok:
            raise checks.HttpFailure(_bad_certificate(), cert_error="certificate has expired")
        value = self.http[url]
        if isinstance(value, BaseException):
            raise value
        if isinstance(value, int):
            raise checks.HttpFailure(f"HTTP {value}", status=value)
        return value, 120.0

    def ping(self, ip, timeout_ms=icmp.DEFAULT_TIMEOUT_MS):
        self.pinged.append(ip)  # list.append is atomic: safe from the ping threads
        self.ping_timeouts.append((ip, timeout_ms))
        if ip.startswith("127."):
            return LOOPBACK_MS  # the PC itself answers, whatever the network does
        if ip == self.gateway:
            rtt = self._router_ping(ip)
            self.clock += (timeout_ms if rtt is None else rtt) / 1000  # a lost reply waits out the timeout
            return rtt
        if not self.internet:
            return None
        if ip in CONTROL:
            return CONTROL[ip] if self.control_ok else None
        if not self.relays_ok:
            return None
        n = self._pings[ip] = self._pings.get(ip, 0) + 1  # one thread at a time pings a given relay
        if self.loss_every and n % self.loss_every == 0:
            return None
        base = RELAY_MS.get(ip)
        if base is None:
            return None
        return base + self.relay_extra_ms + (self.relay_jitter_ms if n % 2 == 0 else 0.0)

    def _router_ping(self, ip):
        if self.router_error is not None:
            raise self.router_error
        if not self.router_ok:
            return None
        n = self._pings[ip] = self._pings.get(ip, 0) + 1  # the router is pinged one ping at a time
        if self.router_rtts is not None:
            return self.router_rtts[n - 1] if n <= len(self.router_rtts) else None
        if self.router_loss_every and n % self.router_loss_every == 0:
            return None
        return ROUTER_MS + self.router_extra_ms + (self.router_jitter_ms if n % 2 == 0 else 0.0)

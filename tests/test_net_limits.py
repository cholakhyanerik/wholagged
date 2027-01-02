"""Every network step ends in time and reaches only Valve (WL-167): redirects, deadlines, answers cut off in the middle,
local addresses from DNS. Offline: http.client's own reader runs on canned bytes, and sockets and DNS are replaced."""

from __future__ import annotations

import gc
import http.client
import io
import socket
import ssl
import sys
import threading
import time
import urllib.request
from types import SimpleNamespace

import pytest

from wholagged import checks
from wholagged.checks import Context, HttpFailure
from wholagged.games import DOTA2
from wholagged.i18n import Msg
from wholagged.models import Side, Status
from wholagged.report import build_report
from wholagged.verdict import decide

from fakes import CM_LIST, FakeNet

URL = "https://valve.example/list"
BODY = b'{"answer": 1}'


class _Socket:
    """What http.client.HTTPResponse needs of a socket: a file to read the answer from."""

    def __init__(self, raw: io.RawIOBase) -> None:
        self.raw = raw

    def makefile(self, mode: str) -> io.BufferedReader:
        return io.BufferedReader(self.raw)


class _Trickle(io.RawIOBase):
    """An answer whose body comes one byte at a time, `gap_s` apart; `head` comes at once."""

    def __init__(self, head: bytes, body: bytes, gap_s: float) -> None:
        self.parts = [head, *(body[i : i + 1] for i in range(len(body)))]
        self.gap_s = gap_s
        self.reads = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        if not self.parts:
            return 0
        if self.reads:
            time.sleep(self.gap_s)
        self.reads += 1
        part = self.parts.pop(0)
        buffer[: len(part)] = part
        return len(part)


def _response(req: urllib.request.Request, raw: io.RawIOBase) -> http.client.HTTPResponse:
    """The answer as urllib's `do_open()` hands it on."""
    resp = http.client.HTTPResponse(_Socket(raw), method="GET")
    resp.begin()
    resp.url = req.full_url
    resp.msg = resp.reason
    return resp


def _head(*headers: str, status: str = "200 OK") -> bytes:
    return "\r\n".join([f"HTTP/1.1 {status}", *headers, "", ""]).encode()


@pytest.fixture
def web(monkeypatch):
    """`web[url]` is the raw answer for each https URL; `web.opened` lists every URL that was opened, whatever its scheme."""

    class Web(dict):
        opened: list[str]

    site = Web()
    site.opened = []

    def answer(handler, req):
        site.opened.append(req.full_url)
        raw = site[req.full_url]
        return _response(req, io.BytesIO(raw) if isinstance(raw, bytes) else raw)

    for handler, method in ((checks._HttpsHandler, "https_open"), (urllib.request.HTTPHandler, "http_open"),
                            (urllib.request.FTPHandler, "ftp_open")):
        monkeypatch.setattr(handler, method, answer)
    monkeypatch.setattr(urllib.request, "getproxies", dict)  # this computer's proxy settings stay out of it
    return site


def _failure(url: str = URL, timeout: float = 5.0) -> HttpFailure:
    with pytest.raises(HttpFailure) as info:
        checks.http_get_json(url, timeout=timeout)
    return info.value


# Redirects


@pytest.mark.parametrize("status", ["301 Moved", "302 Found", "303 See Other", "307 Temporary", "308 Permanent"])
@pytest.mark.parametrize("target", ["http://valve.example/list", "HTTP://valve.example/list", "ftp://valve.example/list"])
def test_a_redirect_out_of_https_is_refused_and_keeps_its_status(web, status, target):
    web[URL] = _head(f"Location: {target}", "Content-Length: 0", status=status)
    web[target] = _head(f"Content-Length: {len(BODY)}") + BODY
    failure = _failure()
    assert web.opened == [URL]  # the other address was never opened
    assert failure.status == int(status[:3])
    assert failure.message == f"HTTP {status[:3]}"


@pytest.mark.parametrize("location", ["https://cdn.example/x", "/x", "//cdn.example/x"])
def test_a_redirect_to_another_https_address_still_works(web, location):
    target = "https://valve.example/x" if location == "/x" else "https://cdn.example/x"
    web[URL] = _head(f"Location: {location}", "Content-Length: 0", status="302 Found")
    web[target] = _head(f"Content-Length: {len(BODY)}") + BODY
    assert checks.http_get_json(URL)[0] == {"answer": 1}
    assert web.opened == [URL, target]


def test_a_redirect_out_of_https_is_refused_after_an_allowed_one_too(web):
    web[URL] = _head("Location: https://cdn.example/x", "Content-Length: 0", status="302 Found")
    web["https://cdn.example/x"] = _head("Location: http://cdn.example/x", "Content-Length: 0", status="302 Found")
    assert _failure().status == 302
    assert web.opened == [URL, "https://cdn.example/x"]


@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")  # urllib drops the canned answer unclosed
def test_a_redirect_to_a_malformed_address_blames_nobody(web):
    web[checks.CM_LIST_URL] = _head("Location: https://[oops/x", "Content-Length: 0", status="302 Found")
    with pytest.raises(checks.BadAddressError):  # no HttpFailure, which the Steam API check reads as "unreachable"
        checks.check_steam_api(Context())
    gc.collect()  # finalize that answer here, under the filter, not in the middle of another test


def test_a_followed_redirects_own_body_is_never_read(web):
    web[URL] = endless = _Trickle(_head("Location: https://cdn.example/x", "Connection: close", status="302 Found"),
                                  b" " * 1000, gap_s=0.0)
    web["https://cdn.example/x"] = _head(f"Content-Length: {len(BODY)}") + BODY
    assert checks.http_get_json(URL)[0] == {"answer": 1}
    assert endless.reads == 1  # the head; urllib would read the whole body, however long, before it goes on


def test_a_proxy_turned_off_is_gone_at_the_next_request(monkeypatch):
    proxies = {"https": "http://proxy.example:3128"}
    monkeypatch.setattr(urllib.request, "getproxies", lambda: proxies)

    def used() -> list[dict]:
        return [handler.proxies for handler in checks._opener().handlers if isinstance(handler, urllib.request.ProxyHandler)]

    assert used() == [proxies]
    monkeypatch.setattr(urllib.request, "getproxies", dict)
    assert used() in ([], [{}])


@pytest.mark.parametrize("proxy", ["http:/user:SECRETpw@proxy.example:3128", "http://user:SECRETpw"])
def test_a_mistyped_proxy_skips_the_checks_and_never_shows_its_password(monkeypatch, proxy):
    ask = checks.http_get_json
    FakeNet(platform=sys.platform).install(monkeypatch)  # the real TLS setup reads this system's certificates
    monkeypatch.setattr(checks, "http_get_json", ask)  # the real one: it fails before anything is sent
    monkeypatch.setattr(socket, "create_connection", lambda *args, **kwargs: pytest.fail("connected"))
    monkeypatch.setattr(urllib.request, "getproxies", lambda: {"https": proxy})
    monkeypatch.setattr(urllib.request, "proxy_bypass", lambda host: False)
    results = checks.run_checks()
    verdict = decide(results)
    assert {results[key].status for key in ("steam_api", "dota_gc", "relays")} == {Status.SKIP}
    assert results["steam_api"].summary.params["error"].key == "error.bad_address"
    assert verdict.side == Side.PC  # nobody is blamed for a setting on this computer
    assert "SECRET" not in build_report(results, verdict)


# Answers cut off in the middle

CUT = {
    "content-length": _head("Content-Length: 400") + BODY,
    "nothing-of-it": _head("Content-Length: 400"),
    "chunked": _head("Transfer-Encoding: chunked") + b"190\r\n" + BODY,
    "between-chunks": _head("Transfer-Encoding: chunked") + b"d\r\n" + BODY + b"\r\n",
}


@pytest.mark.parametrize("raw", CUT.values(), ids=CUT.keys())
def test_an_answer_cut_off_in_the_middle_is_the_networks_fault_not_valves(web, raw):
    web[URL] = raw
    failure = _failure()
    assert failure.status is None  # with a status it would read as "Valve answered, but badly"
    assert isinstance(failure.message, Msg) and failure.message.key == "error.reset"


def test_a_server_list_cut_off_in_the_middle_does_not_blame_valve(web):
    web[checks.CM_LIST_URL] = CUT["content-length"]
    result = checks.check_steam_api(Context())
    assert result.status == Status.FAIL
    assert result.data == {"reached": False}


@pytest.mark.parametrize("raw", [
    _head(f"Content-Length: {len(BODY)}") + BODY,
    _head("Transfer-Encoding: chunked") + b"5\r\n" + BODY[:5] + b"\r\n8\r\n" + BODY[5:] + b"\r\n0\r\n\r\n",
    _head("Connection: close") + BODY,
], ids=["content-length", "chunked", "until-closed"])
def test_a_whole_answer_is_read_whatever_way_it_is_framed(web, raw):
    web[URL] = raw
    assert checks.http_get_json(URL)[0] == {"answer": 1}


def test_the_body_is_read_to_the_limit_and_no_further(web, monkeypatch):
    monkeypatch.setattr(checks, "MAX_BODY_BYTES", len(BODY))
    web[URL] = _head(f"Content-Length: {len(BODY)}") + BODY
    assert checks.http_get_json(URL)[0] == {"answer": 1}  # exactly the limit still fits
    web[URL] = _head(f"Content-Length: {len(BODY) + 1}") + BODY + b" "
    failure = _failure()
    assert failure.message.key == "error.too_big" and failure.status == 200


# Deadlines


def _bounded_threads() -> list[threading.Thread]:
    return [thread for thread in threading.enumerate() if thread.name == "bounded-call"]


@pytest.mark.parametrize("head", [_head("Content-Length: 400"), _head("Connection: close")], ids=["length", "no-length"])
def test_an_answer_that_trickles_in_ends_at_the_deadline(web, head):
    # Each read is quick, so a timeout per socket call would let all 400 of them pass: 8 s here, hours for a real list.
    web[URL] = trickle = _Trickle(head, b" " * 400, gap_s=0.02)
    started = time.monotonic()
    failure = _failure(timeout=0.2)
    assert time.monotonic() - started < 2
    assert failure.message.key == "error.timeout" and failure.status is None
    for thread in _bounded_threads():
        thread.join(2)
    assert not _bounded_threads()  # the download stopped too, it isn't left running
    assert trickle.parts  # with most of the answer unread


class _Tls:
    """An ssl context whose connection is the socket itself, so a whole request runs without a network."""

    def set_alpn_protocols(self, protocols): ...

    def wrap_socket(self, sock, server_hostname):
        assert server_hostname == "valve.example"
        return sock


class _Wire(_Socket):
    timeouts: list[float]

    def settimeout(self, seconds):
        self.timeouts.append(seconds)

    def sendall(self, data): ...

    def setsockopt(self, *args): ...

    def close(self): ...


@pytest.fixture
def two_addresses(monkeypatch):
    """A server whose first address is silent and whose second answers at once. Lists every timeout that was set."""
    timeouts: list[float] = []

    def create_connection(address, timeout, source_address=None):
        timeouts.append(timeout)
        time.sleep(timeout)  # the first address uses up what each address gets, then the second one connects
        wire = _Wire(io.BytesIO(_head(f"Content-Length: {len(BODY)}") + BODY))
        wire.timeouts = timeouts
        return wire

    monkeypatch.setattr(socket, "create_connection", create_connection)
    monkeypatch.setattr(checks.ssl, "create_default_context", _Tls)
    monkeypatch.setattr(urllib.request, "getproxies", dict)
    return timeouts


def test_a_silent_first_address_leaves_time_for_the_second(two_addresses):
    # api.steampowered.com has two. With the whole time for each address, the first would use it all up.
    assert checks.http_get_json(URL, timeout=0.6)[0] == {"answer": 1}
    assert two_addresses == [pytest.approx(0.3), pytest.approx(0.6)]  # connecting; then TLS and the answer


@pytest.mark.parametrize(("whole", "each"), [(8.0, checks.TCP_TIMEOUT_S), (3.0, 1.5)])
def test_each_address_gets_a_part_of_the_time_but_a_proxy_all_of_it(monkeypatch, whole, each):
    given = []
    monkeypatch.setattr(http.client.HTTPConnection, "connect", lambda self: given.append(self.timeout) or setattr(
        self, "sock", _Wire(io.BytesIO())) or setattr(self.sock, "timeouts", given))
    for tunnel in (False, True):
        connection = checks._HttpsConnection("valve.example", timeout=whole, context=_Tls())
        if tunnel:
            connection.set_tunnel("valve.example", 443)
        connection.connect()
        assert connection.timeout == whole
    assert given == [each, whole, whole, whole]


def test_the_connection_to_valve_is_still_verified():
    handler = checks._HttpsHandler()
    assert handler._tls.check_hostname is True
    assert handler._tls.verify_mode == ssl.CERT_REQUIRED
    used = [type(h) for h in checks._opener().handlers if isinstance(h, urllib.request.HTTPSHandler)]
    assert used == [checks._HttpsHandler]  # in place of urllib's own, not beside it


def test_a_request_that_hangs_before_the_answer_ends_at_the_deadline(monkeypatch):
    release = threading.Event()

    class Hanging:
        def open(self, req, timeout):
            release.wait(5)  # a DNS lookup inside urllib, which no socket timeout covers
            raise TimeoutError

    monkeypatch.setattr(checks, "_opener", Hanging)
    started = time.monotonic()
    try:
        assert _failure(timeout=0.05).message.key == "error.timeout"
        assert time.monotonic() - started < 2
    finally:
        release.set()


def test_within_hands_on_the_result_and_the_error():
    assert checks._within(5, lambda: 42) == 42
    with pytest.raises(ZeroDivisionError):
        checks._within(5, lambda: 1 // 0)


def test_calls_that_never_end_cannot_pile_up(monkeypatch):
    for thread in _bounded_threads():  # an earlier test's: one that ended meanwhile would make room for a fourth (WL-174)
        thread.join(10)
    monkeypatch.setattr(checks, "MAX_BOUNDED_CALLS", 3)
    release = threading.Event()
    started = []

    def stuck():
        started.append(1)
        release.wait(5)

    try:
        for _ in range(10):
            with pytest.raises(TimeoutError):
                checks._within(0.01, stuck)
        assert len(_bounded_threads()) == 3 >= len(started)
    finally:
        release.set()


@pytest.fixture
def stuck_dns(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args: release.wait(5) and [])
    monkeypatch.setattr(checks, "DNS_DEADLINE_S", 0.05)
    yield
    release.set()
    for thread in _bounded_threads():
        thread.join(5)


def test_a_dns_server_that_never_answers_ends_at_the_deadline(stuck_dns):
    started = time.monotonic()
    ip, ms, error = checks._resolve("steamcommunity.com")
    assert (ip, ms, error.key) == (None, None, "error.timeout")
    ms, error = checks.tcp_probe("cm.example.net", 443, lookup_s=0.05)
    assert (ms, error.key) == (None, "error.timeout")
    assert time.monotonic() - started < 2


@pytest.fixture
def net(monkeypatch):
    return FakeNet().install(monkeypatch)


def _run(net):
    results = checks.run_checks()
    return results, decide(results)


def test_a_healthy_run_gives_every_step_its_full_time(net):
    _run(net)
    assert {net.timeouts[url] for url in (checks.CM_LIST_URL, DOTA2.gc_version_url, DOTA2.relays_url)} == {
        checks.HTTP_TIMEOUT_S}
    assert net.lookup_limits == {checks.DNS_DEADLINE_S}


def _stall_dns(net):
    net.slow_dns = {"steamcommunity.com"}


def _stall_api(net):
    net.slow_http = dict.fromkeys(net.http, 60)


@pytest.mark.parametrize(("stall", "requests", "lookups", "rule"), [
    (_stall_dns, checks.HURRIED_DEADLINE_S, checks.HURRIED_DEADLINE_S, "dns"),  # DNS has the verdict already
    (_stall_api, checks.HTTP_TIMEOUT_S, checks.DNS_DEADLINE_S, "partial"),  # the login servers and the GC still decide it
], ids=["dns", "steam-api"])
def test_after_a_step_ran_out_of_time_the_later_ones_wait_less(net, stall, requests, lookups, rule):
    stall(net)
    _, verdict = _run(net)
    assert verdict.headline.key == f"verdict.{rule}.headline"
    assert net.timeouts[checks.CM_LIST_URL] == net.timeouts[DOTA2.gc_version_url] == requests
    assert net.timeouts[DOTA2.relays_url] == checks.HURRIED_DEADLINE_S
    assert net.lookup_limits == {lookups}
    # The installed version's read may use up its own deadline first: the hint never outlasts the check's own request.
    assert net.timeouts[DOTA2.gc_client_url] + checks.CLIENT_READ_DEADLINE_S <= requests


def test_a_silent_gc_never_hides_a_lossy_line(net):
    # An overloaded GC on a slow line: with a shorter wait the relay list would be missing, and the verdict "all fine".
    net.slow_http = {DOTA2.gc_version_url: 60, DOTA2.relays_url: 4.0}
    net.loss_every = 4
    results, verdict = _run(net)
    assert results["dota_gc"].status == Status.SKIP
    assert results["relays"].data["lossy"] is True
    assert verdict.headline.key == "verdict.lossy.headline"


def test_a_silent_steam_api_never_hides_a_gc_that_is_down(net):
    net.slow_http = {checks.CM_LIST_URL: 60, DOTA2.gc_version_url: 4.0}
    net.http[DOTA2.gc_version_url] = 503
    results, verdict = _run(net)
    assert results["dota_gc"].data["gc_down"] is True
    assert verdict.side == Side.VALVE


def test_a_name_that_is_not_steams_never_makes_a_slow_network_the_providers_fault(net):
    # Only google.com is blocked, silently, and Valve's Web API needs 4 s: with a shorter wait it would "fail", and the
    # verdict would be "blocked by your provider".
    net.slow_dns = {"google.com"}
    net.slow_http = dict.fromkeys(net.http, 4.0)
    results, verdict = _run(net)
    assert results["steam_api"].status == Status.OK
    assert verdict.side == Side.PC


def test_a_failure_that_came_at_once_does_not_hurry_the_later_steps(net):
    net.http[checks.CM_LIST_URL] = 503
    net.unresolved = {"google.com"}
    _run(net)
    assert net.timeouts[DOTA2.relays_url] == checks.HTTP_TIMEOUT_S


def test_stalling_steps_add_up_to_less_than_half_a_minute():
    hurried = checks.HURRIED_DEADLINE_S
    before = 1.0 + checks.TCP_TIMEOUT_S  # a router that answers, and one internet probe of three that doesn't
    dead_dns = before + checks.DNS_DEADLINE_S + 4 * hurried  # DNS, Web API, login servers, GC, relay list
    silent_valve = before + checks.HTTP_TIMEOUT_S + checks.CONNECT_DEADLINE_S + checks.HTTP_TIMEOUT_S + hurried
    assert max(dead_dns, silent_valve) < 30


# Login servers: where a name leads


@pytest.fixture
def dns(monkeypatch):
    """`dns(ip, …)` sets what every name resolves to; `dns.connected` lists (address, timeout) of every connection."""

    class Dns:
        def __init__(self):
            self.connected: list[tuple[str, float]] = []
            self.dead: set[str] = set()  # addresses that don't answer
            self.wait = lambda timeout: None  # what a dead address does with the time it is given
            self.lookup_takes_s = 0.0

        def __call__(self, *ips):
            def getaddrinfo(name, port, family, kind):
                time.sleep(self.lookup_takes_s)
                return [(family, kind, 6, "", (ip, port)) for ip in ips]

            monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)

    fake = Dns()

    def create_connection(address, timeout):
        fake.connected.append((address[0], timeout))
        if address[0] in fake.dead:
            fake.wait(timeout)
            raise TimeoutError
        return io.BytesIO()  # closes itself like a socket

    monkeypatch.setattr(socket, "create_connection", create_connection)
    return fake


LOCAL = ["127.0.0.1", "127.0.0.2", "127.0.1.1", "0.0.0.0", "192.168.1.1", "192.168.1.77", "169.254.7.7", "224.0.0.1",  # noqa: S104 - DNS answers
         "255.255.255.255"]


@pytest.mark.parametrize("ip", LOCAL)
def test_a_server_name_that_leads_into_the_own_network_is_never_connected_to(dns, ip):
    dns(ip)
    ms, error = checks.tcp_probe("cm.example.net", 27019, router="192.168.1.1")
    assert ms is None and error.key == "error.local_address"
    assert dns.connected == []


@pytest.mark.parametrize("ip", ["155.133.248.34", "198.18.0.7", "100.80.1.2", "127.8.1.1", "10.224.0.9", "192.168.2.1"])
@pytest.mark.parametrize("router", ["192.168.1.1", None])
def test_public_and_a_vpn_programs_stand_in_addresses_are_connected_to(dns, ip, router):
    dns(ip)
    ms, error = checks.tcp_probe("cm.example.net", 27019, router=router)
    assert ms is not None and error is None
    assert [address for address, _ in dns.connected] == [ip]


def test_a_local_address_beside_a_public_one_is_only_skipped(dns):
    dns("192.168.1.1", "155.133.248.34")
    assert checks.tcp_probe("cm.example.net", 27019, router="192.168.1.1")[1] is None
    assert [address for address, _ in dns.connected] == ["155.133.248.34"]


def test_the_time_is_the_connections_without_the_dns_lookup(dns):
    dns.lookup_takes_s = 0.3
    dns("155.133.248.34")
    ms, _ = checks.tcp_probe("cm.example.net", 27019)
    assert ms < 150


def test_an_address_needs_no_lookup(dns, monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args: pytest.fail("looked an address up"))
    assert checks.tcp_probe("1.1.1.1", 443)[1] is None


def test_the_second_address_is_tried_when_the_first_is_silent(dns):
    dns("155.133.248.34", "155.133.248.35")
    dns.dead = {"155.133.248.34"}
    assert checks.tcp_probe("cm.example.net", 27019)[1] is None
    assert [address for address, _ in dns.connected] == ["155.133.248.34", "155.133.248.35"]


def test_many_silent_addresses_share_one_deadline(dns, monkeypatch):
    # A clock of its own: with real pauses, a slow machine used the whole deadline up at the first address.
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(checks, "time", SimpleNamespace(monotonic=lambda: clock.now, perf_counter=lambda: clock.now))
    monkeypatch.setattr(checks, "CONNECT_DEADLINE_S", 0.375)
    ips = [f"155.133.248.{n}" for n in range(1, 21)]
    dns(*ips)
    dns.dead, dns.wait = set(ips), lambda timeout: setattr(clock, "now", clock.now + timeout)
    ms, error = checks.tcp_probe("cm.example.net", 27019, timeout=0.25)
    assert ms is None and error.key == "error.timeout"
    assert dns.connected == [(ips[0], 0.25), (ips[1], 0.125)]  # the second gets what is left, the other 18 nothing


CM_NAMES = {host for host, _, _ in checks.pick_cm_targets(CM_LIST["response"]["serverlist"])}


def test_login_servers_that_all_lead_into_the_own_network_are_a_dns_problem(net):
    net.local_hosts = CM_NAMES
    results, verdict = _run(net)
    assert results["steam_cm"].status == Status.FAIL
    assert results["steam_cm"].data["local_dns"] is True
    assert verdict.side == Side.YOU
    assert verdict.explanation.key == "verdict.dns.explanation_local"
    assert verdict.advice[0].key == "advice.dns_change"


def test_one_login_server_that_still_answers_does_not_hide_the_dns_problem(net):
    net.local_hosts = set(sorted(CM_NAMES)[1:])
    results, verdict = _run(net)
    assert results["steam_cm"].status == Status.WARN
    assert verdict.explanation.key == "verdict.dns.explanation_local"


def test_a_few_local_names_among_answering_servers_change_nothing(net):
    net.local_hosts = {min(CM_NAMES)}
    results, verdict = _run(net)
    assert results["steam_cm"].status == Status.OK and "local_dns" not in results["steam_cm"].data
    assert verdict.side == Side.PC


@pytest.mark.parametrize(("hop", "router"), [("192.168.1.1", "192.168.1.1"), ("100.64.0.1", None), (None, None)])
def test_the_probes_know_the_home_routers_address_only(net, monkeypatch, hop, router):
    net.gateway = hop
    given = set()
    probe = checks.tcp_probe

    def spy(host, port, **kwargs):
        given.add(kwargs.get("router", "none given"))
        return probe(host, port, **kwargs)

    monkeypatch.setattr(checks, "tcp_probe", spy)
    _run(net)
    assert given == {router, "none given"}  # the internet check probes addresses, which need no router


def test_one_login_server_that_fails_otherwise_is_no_dns_problem(net):
    first, *rest = sorted(CM_NAMES)
    net.local_hosts, net.refused_hosts = set(rest), {first}
    results, verdict = _run(net)
    assert "local_dns" not in results["steam_cm"].data
    assert verdict.headline.key == "verdict.partial.headline"


@pytest.mark.parametrize("answer", [503, None], ids=["valve-503", "list-timed-out"])
def test_a_hosts_file_that_blocks_some_of_steams_sites_is_not_the_verdict(net, answer):
    # Without the server list the three web servers are probed: two are blocked on purpose, the API's own name isn't.
    if answer:
        net.http[checks.CM_LIST_URL] = answer
    else:
        net.slow_http = {checks.CM_LIST_URL: 60}
    net.local_hosts = {"store.steampowered.com", "steamcommunity.com"}
    results, verdict = _run(net)
    assert results["steam_cm"].status == Status.WARN and "local_dns" not in results["steam_cm"].data
    assert verdict.headline.key == ("verdict.valve.headline" if answer else "verdict.partial.headline")


def test_a_wifi_login_page_is_named_before_the_dns(net):
    # It answers every name with its own local address, but its certificate says what it is.
    net.cert_ok = False
    net.local_hosts = {host for host, _, _ in checks.STEAM_FALLBACK_HOSTS}
    results, verdict = _run(net)
    assert results["steam_cm"].data["local_dns"] is True
    assert verdict.headline.key == "verdict.cert.headline"

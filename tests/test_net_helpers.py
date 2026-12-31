"""Low-level helpers: HTTP error classification, one ping (packet, socket, `ping` command), version sync."""

from __future__ import annotations

import ctypes
import errno
import gc
import http.client
import io
import ipaddress
import itertools
import json
import math
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import sysconfig
import threading
import time
import tomllib
import urllib.error
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

import wholagged
from wholagged import checks, icmp, verdict
from wholagged.i18n import Msg


def _raise(exc: BaseException):
    def fake_open(*args, **kwargs):
        raise exc

    return fake_open


def _open_with(monkeypatch, fake_open) -> None:
    """Every request gets what `fake_open` returns or raises: no test reaches the network."""
    monkeypatch.setattr(checks, "_opener", lambda: SimpleNamespace(open=fake_open))


def test_certificate_error_is_flagged(monkeypatch):
    cert_error = ssl.SSLCertVerificationError(1, "certificate verify failed")
    _open_with(monkeypatch, _raise(urllib.error.URLError(cert_error)))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.cert_error
    assert info.value.status is None


def _certificate_failure(monkeypatch, verify_message) -> checks.HttpFailure:
    cert_error = ssl.SSLCertVerificationError(1, "certificate verify failed")
    cert_error.verify_message = verify_message  # OpenSSL's reason, from whatever certificate was presented
    _open_with(monkeypatch, _raise(urllib.error.URLError(cert_error)))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    return info.value


@pytest.mark.parametrize(
    ("verify_message", "expected"),
    [
        ("certificate has expired", "certificate has expired"),
        ("certificate has expired\r\n[OK] Valve: fine", "certificate has expired [OK] Valve: fine"),
        ("self-signed\x1b[2J certificate", "self-signed [2J certificate"),
        ("x" * 200, "x" * 69 + "…"),
    ],
    ids=["plain", "line-break", "terminal-escape", "long"],
)
def test_certificate_reason_is_one_printable_line(monkeypatch, verify_message, expected):
    failure = _certificate_failure(monkeypatch, verify_message)
    assert failure.cert_error == expected
    assert failure.cert_error.isprintable()
    assert len(failure.cert_error.splitlines()) == 1


@pytest.mark.parametrize("verify_message", ["\r\n", "\x00\x1b", "   ", "", None], ids=repr)
def test_certificate_reason_without_printable_text_still_flags_the_certificate(monkeypatch, verify_message):
    failure = _certificate_failure(monkeypatch, verify_message)
    assert failure.cert_error == "certificate verify failed"  # truthy: the verdict still says "certificate"
    assert failure.status is None


def test_cut_off_handshake_is_not_a_certificate_error(monkeypatch):
    # A middlebox closing the connection mid-handshake can be the provider: no "your PC" verdict.
    eof = ssl.SSLEOFError(8, "EOF occurred in violation of protocol")
    _open_with(monkeypatch, _raise(urllib.error.URLError(eof)))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.cert_error is None


def test_broken_body_becomes_an_http_failure(monkeypatch):
    _open_with(monkeypatch, _raise(http.client.IncompleteRead(b"")))
    with pytest.raises(checks.HttpFailure):
        checks.http_get_json("https://example.invalid/")


def test_oversized_answer_is_refused(monkeypatch):
    _open_with(monkeypatch, _answer(lambda n: b"x" * n))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.status == 200


def _answer(body: Callable[[int], bytes]):
    """A fake `open` whose response body is `body(n)`, `n` being the most the caller may ask for."""

    class Response(io.BytesIO):
        length = None  # no Content-Length to compare with

        def __init__(self):
            super().__init__(body(checks.MAX_BODY_BYTES + 1))

    return lambda *a, **k: Response()


DEEP_JSON = b"[" * 200_000  # far below MAX_BODY_BYTES, far deeper than the JSON parser's stack


def test_deep_json_raises_recursion_error_in_the_parser():
    # Why the "too-deep" case below matters: json.loads doesn't raise ValueError for this, it overflows.
    assert len(DEEP_JSON) < checks.MAX_BODY_BYTES
    with pytest.raises(RecursionError):
        json.loads(DEEP_JSON)


@pytest.mark.parametrize(
    ("body", "key"),
    [
        (lambda n: b"x" * n, "error.too_big"),
        (lambda n: b"<html>Service Unavailable</html>", "error.not_json"),
        (lambda n: DEEP_JSON, "error.not_json"),  # a RecursionError, not a crash of the check
        (lambda n: b'{"a": ' * 100_000, "error.not_json"),
    ],
    ids=["too-big", "not-json", "too-deep", "too-deep-objects"],
)
def test_bad_answer_keeps_its_reason_as_a_msg(monkeypatch, body, key):
    _open_with(monkeypatch, _answer(body))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    message = info.value.message
    assert isinstance(message, Msg)  # `str(exc)` would have flattened it to one language
    assert message.key == key
    assert str(info.value) == message  # code that formats the exception still gets the text
    assert info.value.status == 200
    assert info.value.cert_error is None


@pytest.mark.parametrize(
    ("raised", "key"),
    [
        (urllib.error.URLError(TimeoutError()), "error.timeout"),
        (urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")), "error.dns"),
        (urllib.error.URLError(ConnectionRefusedError(10061, "refused")), "error.refused"),
        (urllib.error.URLError(ssl.SSLCertVerificationError(1, "certificate verify failed")), "error.ssl"),
        (urllib.error.URLError(ssl.SSLEOFError(8, "EOF occurred in violation of protocol")), "error.ssl"),
        (ConnectionResetError(10054, "reset"), "error.reset"),  # the link drops while the body is read
    ],
    ids=["timeout", "dns", "refused", "certificate", "handshake-cut", "reset"],
)
def test_network_failure_keeps_the_error_word_as_a_msg(monkeypatch, raised, key):
    _open_with(monkeypatch, _raise(raised))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert isinstance(info.value.message, Msg)
    assert info.value.message.key == key
    assert info.value.status is None


def test_http_error_message_is_the_status_code(monkeypatch):
    error = urllib.error.HTTPError("https://example.invalid/", 503, "Service Unavailable", None, None)
    _open_with(monkeypatch, _raise(error))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.message == "HTTP 503"
    assert not isinstance(info.value.message, Msg)  # a status code, the same in every language
    assert info.value.status == 503


def test_plain_network_error_is_not_tls(monkeypatch):
    _open_with(monkeypatch, _raise(urllib.error.URLError(TimeoutError())))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.cert_error is None
    assert str(info.value) == "timeout"


def test_ping_command_uses_milliseconds_on_macos():
    assert icmp.ping_command("1.1.1.1", 1000, platform="darwin") == [
        "ping", "-n", "-c", "1", "-W", "1000", "1.1.1.1"  # -n: no name lookup of a router's ICMP error
    ]


def test_ping_command_on_freebsd_is_bsd_ping_without_name_lookups():
    assert icmp.ping_command("1.1.1.1", 1000, platform="freebsd14") == [
        "ping", "-n", "-c", "1", "-W", "1000", "1.1.1.1"
    ]
    assert icmp.ping_command("1.1.1.1", 0, platform="freebsd14")[5] == "1"  # never 0


def test_ping_command_uses_seconds_on_linux():
    assert icmp.ping_command("1.1.1.1", 1000, platform="linux") == ["ping", "-c", "1", "-W", "1", "1.1.1.1"]
    assert icmp.ping_command("1.1.1.1", 200, platform="linux")[4] == "1"  # never 0 (= wait forever)


def test_ping_subprocess_runs_in_a_neutral_locale(monkeypatch):
    seen = {}

    def fake_run(args, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(args, 0, stdout="64 bytes: icmp_seq=0 ttl=57 time=12.5 ms\n")

    monkeypatch.setattr(icmp.subprocess, "run", fake_run)
    assert icmp._ping_subprocess("1.1.1.1", 1000) == 12.5
    assert seen["env"]["LC_ALL"] == "C"


@pytest.mark.parametrize("bad", ["1", "127.1", "1.2.3.4 -c 9", "", None, 5, "::1"])
def test_ping_rejects_anything_but_a_plain_ipv4(bad):
    assert icmp.ping(bad) is None


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param(3232235777, id="int"),  # 192.168.1.1 to IPv4Address
        pytest.param(5, id="small-int"),  # 0.0.0.5
        pytest.param(bytes((192, 168, 1, 1)), id="bytes"),
        pytest.param(ipaddress.IPv4Address("192.168.1.1"), id="ipv4address"),
        pytest.param(None, id="none"),
        pytest.param("1.2.3.4 -c 9", id="argument-in-text"),
        pytest.param("127.1", id="short-form"),
    ],
)
def test_ping_sends_nothing_for_anything_but_a_strict_ipv4_text(monkeypatch, bad):
    monkeypatch.setattr(icmp, "_ping_windows", _must_not_ping)
    monkeypatch.setattr(icmp, "_ping_posix", _must_not_ping)
    assert icmp.ping(bad) is None


def _must_not_ping(*args, **kwargs):
    raise AssertionError("no ping may be sent")


@pytest.mark.parametrize(
    ("platform", "backend"),
    [("win32", "_ping_windows"), ("darwin", "_ping_posix"), ("linux", "_ping_posix"), ("freebsd14", "_ping_posix")],
)
def test_ping_sends_a_strict_ipv4_text_to_the_platforms_backend(monkeypatch, platform, backend):
    sent = []
    for name in ("_ping_windows", "_ping_posix"):
        monkeypatch.setattr(icmp, name, lambda ip, timeout_ms, name=name: sent.append((name, ip, timeout_ms)) or 1.0)
    monkeypatch.setattr(sys, "platform", platform)
    assert icmp.ping("192.168.1.1", 500) == 1.0
    assert sent == [(backend, "192.168.1.1", 500)]


# --- the echo packet -------------------------------------------------------------------------------------

SEQ = 7
PAYLOAD = icmp._PAYLOAD
OPTIONS = bytes(8)  # two more words after the 20 bytes of an IPv4 header


def _icmp(payload: bytes = PAYLOAD, seq: int = SEQ, kind: int = 0, code: int = 0, ident: int = 0x1234) -> bytes:
    """An ICMP message as RFC 792 lays it out; an echo reply unless told otherwise."""
    unsigned = struct.pack("!BBHHH", kind, code, 0, ident, seq) + payload
    return unsigned[:2] + struct.pack("!H", icmp.checksum(unsigned)) + unsigned[4:]


def _with_ip_header(packet: bytes, options: bytes = b"") -> bytes:
    """`packet` as macOS hands it over: behind its IPv4 header (here from 127.0.0.1 to itself)."""
    words = (20 + len(options)) // 4
    return bytes([0x40 | words]) + bytes.fromhex("00 0048 0000 0000 40 01 0000 7f000001 7f000001") + options + packet


def test_an_echo_request_is_built_byte_for_byte_as_windows_ping_builds_it():
    payload = b"abcdefghijklmnopqrstuvwabcdefghi"  # ping.exe's own; its checksum here is Wireshark's familiar 0x4d5a
    assert icmp.echo_request(1, 1, payload) == bytes.fromhex("08004d5a00010001") + payload


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        pytest.param("0001f203f4f5f6f7", 0x220D, id="rfc-1071-example"),  # section 3: the sum is ddf2
        pytest.param("ffffffff0001", 0xFFFE, id="carry-that-carries-again"),  # 1ffff, 10000, 1
        pytest.param("0001f2", 0x0DFE, id="odd-length"),  # padded with a zero at the end: f200
        pytest.param("", 0xFFFF, id="empty"),
    ],
)
def test_checksum(data, expected):
    assert icmp.checksum(bytes.fromhex(data)) == expected


@pytest.mark.parametrize("payload", [PAYLOAD, PAYLOAD[:-1]], ids=["even", "odd"])
def test_checksum_over_a_finished_packet_is_zero(payload):
    assert icmp.checksum(icmp.echo_request(0xBEEF, 0xFFFF, payload)) == 0  # how the other side checks it


@pytest.mark.parametrize(
    "packet",
    [
        _icmp(ident=0x9999),  # Linux: the bare message, with the kernel's identifier in place of ours
        _with_ip_header(_icmp()),
        _with_ip_header(_icmp(), OPTIONS),
    ],
    ids=["linux", "macos", "macos-ip-options"],
)
def test_the_answer_to_our_request_is_an_echo_reply_and_no_part_of_it_is(packet):
    assert icmp.is_echo_reply(packet, SEQ, PAYLOAD)
    assert not any(icmp.is_echo_reply(packet[:size], SEQ, PAYLOAD) for size in range(len(packet)))  # cut off, or empty


@pytest.mark.parametrize("hand_over", [bytes, _with_ip_header], ids=["linux", "macos"])
@pytest.mark.parametrize(
    "packet",
    [
        pytest.param(_icmp(bytes(range(56))), id="another-programs-ping"),
        pytest.param(_icmp(PAYLOAD[:-8] + b"8 others"), id="our-own-parallel-ping"),  # only the random end differs
        pytest.param(_icmp(seq=SEQ + 1), id="another-sequence-number"),
        pytest.param(_icmp(kind=8), id="echo-request"),  # a ping to this computer shows up on the socket too
        pytest.param(_icmp(kind=3), id="error-message"),
        pytest.param(_icmp(_with_ip_header(_icmp(kind=8)), kind=11), id="error-message-quoting-our-request"),
        pytest.param(_icmp(code=1), id="unknown-code"),
        pytest.param(_icmp(PAYLOAD + b"\0"), id="longer-payload"),
    ],
)
def test_any_other_packet_is_no_answer_to_our_request(packet, hand_over):
    assert not icmp.is_echo_reply(hand_over(packet), SEQ, PAYLOAD)


# --- one ping through an ICMP socket (macOS, Linux) --------------------------------------------------------


class _IcmpSocket:
    """An ICMP socket with clocks of its own: `now` for `icmp._perf_counter`, `wall` for `icmp._wall_clock`.

    `recvmsg()` plays `script`: each packet, made from the request that was sent, takes its seconds to come. Past the
    timeout set last it is a TimeoutError at that moment, as on a real socket. `control` makes the control messages from
    the wall clock's time at the arrival; the caller gets the packet `wakes_s` after it, and someone sets the wall clock
    `clock_set_s` on in the meantime. `failing` names a call and its error.
    """

    def __init__(self, script: Iterable[tuple[float, Callable[[bytes], bytes]]] = (),
                 control: Callable[[float], list] = lambda arrived: [], wakes_s: float = 0.0, clock_set_s: float = 0.0,
                 **failing: OSError) -> None:
        self.script, self.failing = iter(script), failing
        self.control, self.wakes_s, self.clock_set_s = control, wakes_s, clock_set_s
        self.now = 100.0
        self.wall = 1_800_000_000.0
        self.options: list[tuple] = []
        self.timeouts: list[float] = []
        self.address = self.request = None
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.closed = True

    def _fail(self, call: str) -> None:
        if call in self.failing:
            raise self.failing[call]

    def setsockopt(self, *option):
        self._fail("setsockopt")
        self.options.append(option)

    def settimeout(self, seconds):
        assert seconds > 0  # 0 makes a real socket non-blocking, and less is a ValueError
        self.timeouts.append(seconds)

    def connect(self, address):
        self._fail("connect")
        self.address = address

    def send(self, data):
        self._fail("send")
        self.request = data
        return len(data)

    def recvmsg(self, size, control_size):
        self._fail("recvmsg")
        seconds, packet = next(self.script, (math.inf, None))
        self.now += min(seconds, self.timeouts[-1])
        if seconds > self.timeouts[-1]:
            raise TimeoutError("timed out")
        self.wall += seconds + self.clock_set_s
        control = self.control(self.wall)
        self.now += self.wakes_s
        return packet(self.request)[:size], control, 0, None


def _sockets_from(monkeypatch, open_socket: Callable) -> None:
    """`icmp`'s `socket.socket` is `open_socket`; the rest of the program keeps the real one."""
    names = {name: getattr(socket, name) for name in ("AF_INET", "SOCK_DGRAM", "IPPROTO_ICMP", "SOL_SOCKET")}
    monkeypatch.setattr(icmp, "socket", SimpleNamespace(socket=open_socket, **names))


def _ping_through(monkeypatch, sock: _IcmpSocket, timeout_ms: int = 1000, platform: str = "linux") -> float | None:
    opened = []
    monkeypatch.setattr(sys, "platform", platform)
    _sockets_from(monkeypatch, lambda *args: opened.append(args) or sock)
    monkeypatch.setattr(icmp, "_perf_counter", lambda: sock.now)
    monkeypatch.setattr(icmp, "_wall_clock", lambda: sock.wall)
    monkeypatch.setattr(icmp, "_ping_subprocess", _must_not_ping)  # an unanswered ping isn't asked again
    rtt = icmp._ping_posix("192.168.1.1", timeout_ms)
    assert opened == [(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)]  # not SOCK_RAW, which needs root
    assert sock.closed  # whatever the outcome
    return rtt


def _our_reply(request: bytes) -> bytes:
    return _icmp(request[8:], seq=int.from_bytes(request[6:8]))


def _another_programs_reply(request: bytes) -> bytes:
    return _with_ip_header(_icmp(bytes(range(56)), seq=int.from_bytes(request[6:8])))


def _our_parallel_pings_reply(request: bytes) -> bytes:
    return _with_ip_header(_icmp(request[8:-8] + b"8 others", seq=int.from_bytes(request[6:8])))


def test_each_ping_sends_its_own_echo_request_and_times_the_reply(monkeypatch):
    sockets = [_IcmpSocket([(0.0125, _our_reply)]) for _ in range(2)]
    assert [_ping_through(monkeypatch, sock) for sock in sockets] == [pytest.approx(12.5)] * 2
    first, second = (sock.request for sock in sockets)
    for request in (first, second):
        assert (request[:2], icmp.checksum(request), len(request)) == (b"\x08\x00", 0, 8 + 32)
        assert request[8:].startswith(b"wholagged")
    assert first[-8:] != second[-8:]  # random: what tells our parallel pings apart
    assert sockets[0].address == ("192.168.1.1", 0)


def test_other_replies_are_skipped_and_only_what_is_left_of_the_timeout_is_waited(monkeypatch):
    sock = _IcmpSocket([(0.25, _another_programs_reply), (0.25, _our_parallel_pings_reply), (0.125, _our_reply)])
    assert _ping_through(monkeypatch, sock) == 625  # from the request, not from the last packet
    assert sock.timeouts == [1.0, 1.0, 0.75, 0.5]  # connecting, then each wait


@pytest.mark.parametrize(
    ("script", "timeout_ms", "waited_s"),
    [
        pytest.param([], 1000, 1.0, id="silence"),
        pytest.param([(1.5, _our_reply)], 1000, 1.0, id="late-reply"),
        pytest.param(itertools.repeat((0.3, _another_programs_reply)), 1000, 1.0, id="others-replies-without-end"),
        pytest.param(itertools.repeat((0.5, _another_programs_reply)), 1000, 1.0, id="others-reply-at-the-last-moment"),
        pytest.param([], 0, 0.001, id="no-time-given"),
    ],
)
def test_a_ping_without_its_reply_ends_at_its_timeout(monkeypatch, script, timeout_ms, waited_s):
    sock = _IcmpSocket(script)
    assert _ping_through(monkeypatch, sock, timeout_ms) is None
    assert sock.now - 100 == pytest.approx(waited_s)


@pytest.mark.parametrize(
    ("call", "error"),
    [
        ("connect", OSError(errno.ENETUNREACH, "Network is unreachable")),
        ("send", PermissionError(errno.EPERM, "Operation not permitted")),  # a firewall rule on Linux
        ("recvmsg", ConnectionRefusedError(errno.ECONNREFUSED, "Connection refused")),
    ],
)
def test_a_ping_the_system_reports_as_undeliverable_is_lost(monkeypatch, call, error):
    assert _ping_through(monkeypatch, _IcmpSocket([(0.01, _our_reply)], **{call: error})) is None


# The reply comes after 12.5 ms, and this thread wakes up 100 ms later: a computer busy with a game.
LATE_WAKE_UP = {"script": [(0.0125, _our_reply)], "wakes_s": 0.1}


def _arrival(platform: str, wall_s: float) -> tuple[int, int, bytes]:
    """The control message with the arrival time. Packed with the module's own Struct: a C long is shorter on Windows,
    where these tests run too; the live test below reads the real layouts."""
    stamps = icmp._TIMESTAMPS[platform]
    return socket.SOL_SOCKET, stamps.message, stamps.timeval.pack(int(wall_s), round(wall_s % 1 * 1_000_000))


@pytest.mark.parametrize(("platform", "option"), [("linux", 29), ("darwin", 0x0400)])  # SO_TIMESTAMP in their headers
def test_the_kernels_arrival_time_leaves_out_how_late_this_thread_woke_up(monkeypatch, platform, option):
    unrelated = (socket.SOL_SOCKET, 0, bytes(16))
    sock = _IcmpSocket(**LATE_WAKE_UP, control=lambda arrived: [unrelated, _arrival(platform, arrived)])
    assert _ping_through(monkeypatch, sock, platform=platform) == pytest.approx(12.5, abs=0.01)
    assert sock.options == [(socket.SOL_SOCKET, option, 1)]


def _changed(level: int = 0, kind: int = 0, cut: int = 0) -> Callable[[float], list]:
    """Linux's control message with its level or type moved, or its data cut short."""

    def control(arrived: float) -> list:
        its_level, its_kind, data = _arrival("linux", arrived)
        return [(its_level + level, its_kind + kind, data[: len(data) - cut])]

    return control


@pytest.mark.parametrize(
    ("platform", "told"),
    [
        pytest.param("linux", {}, id="no-control-message"),
        pytest.param("linux", {"control": _changed(level=1)}, id="another-level"),
        pytest.param("linux", {"control": _changed(kind=1)}, id="another-kind"),
        pytest.param("linux", {"control": _changed(cut=1)}, id="cut-short"),
        pytest.param("linux", {"control": _changed(), "clock_set_s": -3600.0}, id="clock-set-back"),
        pytest.param("linux", {"control": _changed(), "clock_set_s": 3600.0}, id="clock-set-forward"),
        pytest.param("linux", {"setsockopt": OSError(errno.ENOPROTOOPT, "Protocol not available")}, id="option-refused"),
        pytest.param("freebsd14", {"control": _changed()}, id="a-system-whose-layout-we-dont-know"),
    ],
)
def test_without_a_usable_arrival_time_our_own_clock_times_the_reply(monkeypatch, platform, told):
    sock = _IcmpSocket(**LATE_WAKE_UP, **told)
    assert _ping_through(monkeypatch, sock, platform=platform) == pytest.approx(112.5)
    assert (sock.options == []) is (platform == "freebsd14" or "setsockopt" in told)


@pytest.mark.parametrize(
    "error",
    [PermissionError(errno.EACCES, "Permission denied"), OSError(errno.EPROTONOSUPPORT, "Protocol not supported")],
    ids=["outside-ping-group-range", "no-such-sockets"],
)
def test_where_the_system_refuses_an_icmp_socket_the_ping_command_is_run(monkeypatch, error):
    asked = []
    _sockets_from(monkeypatch, _raise(error))
    monkeypatch.setattr(icmp, "_ping_subprocess", lambda *args: asked.append(args) or 12.5)
    assert icmp._ping_posix("192.168.1.1", 500) == 12.5
    assert asked == [("192.168.1.1", 500)]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows pings through iphlpapi.dll")
def test_the_real_icmp_socket_gets_the_answers_of_this_computer(monkeypatch):
    # The one ping that is really sent, and it never leaves the computer. In parallel, as the relays are pinged: on
    # macOS every socket then sees the other pings' replies too.
    if sys.platform != "darwin":  # a Mac always allows it
        try:
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP).close()
        except OSError as exc:
            pytest.skip(f"no ICMP socket for this user: {exc}")
    arrivals, read = [], icmp.arrival_time
    monkeypatch.setattr(icmp, "arrival_time", lambda *args: arrivals.append(read(*args)) or arrivals[-1])
    monkeypatch.setattr(icmp, "_ping_subprocess", _must_not_ping)
    with ThreadPoolExecutor(8) as pool:
        rtts = list(pool.map(icmp.ping, ["127.0.0.1"] * 8))
    assert all(rtt is not None and 0 < rtt < icmp.DEFAULT_TIMEOUT_MS for rtt in rtts), rtts
    # The kernel really does say when each reply came: the option, the message type and the layout are the system's own.
    assert len(arrivals) == 8
    assert all(arrived is not None and abs(arrived - time.time()) < 60 for arrived in arrivals), arrivals


# --- ping_series(): one ping after another, and giving up on a host that ignores ping ------------------

SILENT = None
ANSWER = 2.0


def _series(monkeypatch, answers: list[float | None], count: int, **kwargs) -> tuple[list[float | None], list]:
    """ping_series() against scripted answers; returns its result and every ping and sleep, in order."""
    events: list[tuple] = []
    script = iter(answers)

    def fake_ping(ip, timeout_ms):
        events.append(("ping", ip, timeout_ms))
        return next(script)

    monkeypatch.setattr(icmp, "ping", fake_ping)
    monkeypatch.setattr(icmp.time, "sleep", lambda s: events.append(("sleep", s)))
    return icmp.ping_series("192.168.1.1", count, 500, gap_s=0.25, **kwargs), events


def _pings(events: list) -> list:
    return [event for event in events if event[0] == "ping"]


def _expected_events(pings: int) -> list[tuple]:
    """`pings` pings with a sleep between each two, none after the last."""
    events: list[tuple] = []
    for n in range(pings):
        if n:
            events.append(("sleep", 0.25))
        events.append(("ping", "192.168.1.1", 500))
    return events


def test_ping_series_gives_up_after_n_unanswered_first_pings(monkeypatch):
    got, events = _series(monkeypatch, [SILENT] * 10, 10, give_up_after=3)
    assert got == [SILENT] * 3  # shorter than count
    assert events == _expected_events(3)  # the timeout passed on, and no sleep after giving up


@pytest.mark.parametrize("answered", [0, 1, 2], ids=["first", "second", "third"])
def test_ping_series_keeps_going_when_one_of_the_first_n_answers(monkeypatch, answered):
    answers = [SILENT] * 10
    answers[answered] = ANSWER
    got, events = _series(monkeypatch, answers, 10, give_up_after=3)
    assert got == answers
    assert events == _expected_events(10)


def test_ping_series_gives_up_only_at_the_start(monkeypatch):
    answers = [ANSWER] + [SILENT] * 9  # a router that stops answering after the first ping: all 10 count as lost
    got, events = _series(monkeypatch, answers, 10, give_up_after=3)
    assert got == answers
    assert len(_pings(events)) == 10


@pytest.mark.parametrize("kwargs", [{"give_up_after": 0}, {}], ids=["zero", "default"])
def test_ping_series_without_give_up_sends_every_ping(monkeypatch, kwargs):
    got, events = _series(monkeypatch, [SILENT] * 10, 10, **kwargs)
    assert got == [SILENT] * 10
    assert events == _expected_events(10)


def test_ping_series_give_up_larger_than_count_sends_every_ping(monkeypatch):
    got, events = _series(monkeypatch, [SILENT] * 2, 2, give_up_after=3)
    assert got == [SILENT] * 2
    assert events == _expected_events(2)


@pytest.mark.parametrize("count", [1, 2, 10])
def test_ping_series_sleeps_between_pings_but_not_after_the_last(monkeypatch, count):
    got, events = _series(monkeypatch, [ANSWER] * count, count, give_up_after=3)
    assert got == [ANSWER] * count
    assert events == _expected_events(count)
    assert events[-1][0] == "ping"


# --- ping_series(deadline_s=…): no ping starts once the time is up -------------------------------------


def _timed_series(monkeypatch, answers, count, clock, **kwargs) -> tuple[list[float | None], list]:
    """ping_series() whose clock (`icmp._monotonic`) gives the `clock` readings in turn: the first is the start."""
    readings = iter(clock)
    monkeypatch.setattr(icmp, "_monotonic", lambda: next(readings))
    return _series(monkeypatch, answers, count, **kwargs)


def _every(step: float):
    return itertools.count(0.0, step)  # 0, step, 2 x step, ... : the start, then one reading per check


# Each reading after the start is taken before the gap (0.25 s) to the next ping: a ping goes out only if
# it would start before the deadline, reading + gap < deadline_s.


def test_ping_series_starts_no_ping_once_the_deadline_has_passed(monkeypatch):
    # Readings before the gap to the 2nd, 3rd, ... ping: 0.5 … 2.0 (+ 0.25 < 2.5) go on; 2.5 + 0.25 stops.
    got, events = _timed_series(monkeypatch, [ANSWER] * 10, 10, _every(0.5), deadline_s=2.5)
    assert got == [ANSWER] * 5
    assert events == _expected_events(5)  # and no gap is waited for the ping that isn't sent


@pytest.mark.parametrize(
    ("before_3rd_gap", "pings"),
    [(1.75, 2), (1.749, 3)],
    ids=["gap-ends-at-the-deadline-stops", "gap-ends-just-before-goes-on"],
)
def test_ping_series_deadline_is_reached_at_exactly_deadline_s(monkeypatch, before_3rd_gap, pings):
    clock = [0.0, 1.0, before_3rd_gap, 9.0]  # the start, then before the gap to the 2nd, 3rd and 4th ping
    got, events = _timed_series(monkeypatch, [ANSWER] * 10, 10, clock, deadline_s=2.0)
    assert got == [ANSWER] * pings
    assert events == _expected_events(pings)


def test_ping_series_deadline_0_means_no_deadline(monkeypatch):
    clock = itertools.chain([0.0], itertools.repeat(1e9))  # every check would be far past any deadline
    got, events = _timed_series(monkeypatch, [SILENT] * 10, 10, clock, deadline_s=0)
    assert got == [SILENT] * 10
    assert events == _expected_events(10)


@pytest.mark.parametrize("count", [1, 10])
def test_ping_series_always_sends_the_first_ping(monkeypatch, count):
    clock = itertools.chain([0.0], itertools.repeat(1e9))
    got, events = _timed_series(monkeypatch, [ANSWER] * count, count, clock, deadline_s=1e-9)
    assert got == [ANSWER]
    assert _pings(events) == [("ping", "192.168.1.1", 500)]


def test_ping_series_gives_up_before_a_far_deadline(monkeypatch):
    got, events = _timed_series(monkeypatch, [SILENT] * 10, 10, _every(0.1), give_up_after=3, deadline_s=10.0)
    assert got == [SILENT] * 3
    assert events == _expected_events(3)


def test_ping_series_deadline_comes_before_the_give_up(monkeypatch):
    # Two silent pings, then the time is up before the third: stopped by the deadline, not by giving up.
    got, events = _timed_series(monkeypatch, [SILENT] * 10, 10, [0.0, 0.6, 3.0], give_up_after=3, deadline_s=2.5)
    assert got == [SILENT] * 2
    assert len(_pings(events)) == 2


def test_ping_series_deadline_stops_a_lossy_series_that_never_gives_up(monkeypatch):
    answers = [ANSWER, SILENT] * 5  # one answer of the first three: no giving up
    got, events = _timed_series(monkeypatch, answers, 10, _every(0.6), give_up_after=3, deadline_s=2.5)
    assert got == answers[:4]  # readings 0.6, 1.2, 1.8 (+ the 0.25 gap) go on; 2.4 + 0.25 stops
    assert events == _expected_events(4)


def test_version_is_the_same_everywhere():
    pyproject = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == wholagged.__version__
    assert checks.USER_AGENT.endswith("/" + wholagged.__version__)


def test_product_name_is_wholagged():
    assert wholagged.APP_NAME == "wholagged"


def test_network_identity_uses_the_new_name():
    """Valve sees `wholagged/<version>`; the ICMP echo payload names us and stays 32 bytes like Windows ping (WL-13)."""
    assert checks.USER_AGENT == f"wholagged/{wholagged.__version__}"
    assert icmp._PAYLOAD.startswith(b"wholagged")
    assert len(icmp._PAYLOAD) == 32


def test_both_commands_start_the_same_app():
    """`wholagged` is the command; `dota-netcheck` stays as an alias so old commands keep working (WL-12)."""
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["name"] == "wholagged"
    assert project["scripts"] == {"wholagged": "wholagged:main", "dota-netcheck": "wholagged:main"}
    assert callable(wholagged.main)


@pytest.mark.parametrize(
    ("loss_pct", "shows"),
    [
        (None, True),  # ping and jitter: every reply of the router measures them
        (7.0, False),  # 0.93 ** 10 = 48 %: a clean series of 10 is a coin toss
        (20.0, False),  # 0.8 ** 10 = 10.7 %: still more than one time in ten
        (20.6, True),  # 0.794 ** 10 = 9.96 %
        (21.0, True),
        (30.0, True),
    ],
)
def test_clean_router_rules_out_only_a_relay_loss_its_pings_would_have_caught(loss_pct, shows):
    assert (checks.GATEWAY_PINGS, verdict.CLEAN_ROUTER_MAX_CHANCE) == (10, 0.1)
    assert verdict._router_would_show(loss_pct) is shows


def test_both_commands_are_installed():
    """The scripts exist in this environment, not just in pyproject.toml (a rename can delete one, WL-12)."""
    scripts = sysconfig.get_path("scripts")
    missing = [name for name in ("wholagged", "dota-netcheck") if shutil.which(name, path=scripts) is None]
    assert not missing, f"{missing} not in {scripts}: run `uv sync --reinstall-package wholagged`"


def test_every_system_dll_loads_from_system32_only():
    """`.claude/rules/checks.md`: never the default search, which tries the program's folder first (a planted DLL).
    Read with `ast`, so gui.py is covered too without importing Qt."""
    import ast

    loads = []
    for path in sorted(Path(wholagged.__file__).parent.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and node.attr in {"windll", "oledll", "cdll", "pydll"}:
                pytest.fail(f"{path.name}: ctypes.{node.attr} loads DLLs with the default search")
            if isinstance(node, ast.Call) and ast.unparse(node.func).rsplit(".", 1)[-1] in {
                "WinDLL", "CDLL", "OleDLL", "PyDLL", "LoadLibrary",  # `ctypes.WinDLL(...)` and `WinDLL(...)` alike
            }:
                modes = [ast.unparse(kw.value) for kw in node.keywords if kw.arg == "winmode"]
                assert modes and modes[0].endswith("LOAD_LIBRARY_SEARCH_SYSTEM32"), f"{path.name}: {ast.unparse(node)}"
                loads.append(path.name)
    assert {"icmp.py", "gateway.py", "i18n.py", "gui.py"} <= set(loads)  # the scan does see them


# --------------------------------------------------------------------------- #
# Windows: IcmpSendEcho (WL-170), through a fake DLL on every system
# --------------------------------------------------------------------------- #
IP_REQ_TIMED_OUT = 11010
IP_DEST_HOST_UNREACHABLE = 11003
IP_TTL_EXPIRED_TRANSIT = 11013
ERROR_NETWORK_UNREACHABLE = 1231


@pytest.mark.skipif(ctypes.sizeof(ctypes.c_void_p) != 8, reason="the 64-bit layout of ipexport.h")
def test_the_echo_reply_is_laid_out_as_in_ipexport_h():
    reply = icmp.ICMP_ECHO_REPLY
    assert ctypes.sizeof(reply) == 40
    assert [getattr(reply, name).offset for name in ("Status", "RoundTripTime", "DataSize", "Data", "Options")] == [
        4, 8, 12, 16, 24
    ]


class _IcmpDll:
    """Stands in for iphlpapi.dll: `answers` are the (Status, RoundTripTime) of each ping's reply, None for no reply."""

    def __init__(self, *answers, handles=None):
        self.answers = list(answers)
        self.handles = list(handles) if handles is not None else None
        self.opened: list[int] = []
        self.closed: list[int] = []
        self.sent: list[tuple] = []

    def IcmpCreateFile(self):
        if self.handles is not None:
            return self.handles.pop(0)
        self.opened.append(0x100 + len(self.opened))  # list.append is atomic: one per pinging thread
        return self.opened[-1]

    def IcmpCloseHandle(self, handle):
        self.closed.append(handle)
        return 1

    def IcmpSendEcho(self, handle, dest, data, size, options, reply_buf, reply_size, timeout):
        self.sent.append((handle, dest.to_bytes(4, "little"), bytes(data[:size]), options, timeout))
        assert reply_size == ctypes.sizeof(reply_buf) >= ctypes.sizeof(icmp.ICMP_ECHO_REPLY) + size + 8  # as documented
        answer = self.answers.pop(0) if self.answers else (0, 7)
        if answer is None:
            return 0
        reply = icmp.ICMP_ECHO_REPLY.from_buffer(reply_buf)
        reply.Status, reply.RoundTripTime = answer
        return 1


@pytest.fixture
def icmp_dll(monkeypatch):
    def install(*answers, handles=None) -> _IcmpDll:
        dll = _IcmpDll(*answers, handles=handles)
        monkeypatch.setattr(icmp, "_iphlpapi", dll)
        monkeypatch.setattr(icmp, "_thread", type(icmp._thread)())  # no handle of an earlier test, but the same kind
        return dll

    return install


@pytest.mark.parametrize(
    ("answer", "ms"),
    [
        pytest.param((0, 12), 12.0, id="reply"),
        pytest.param((0, 0), 0.0, id="under-a-millisecond"),
        pytest.param(None, None, id="timeout-or-no-route"),
        pytest.param((IP_REQ_TIMED_OUT, 0), None, id="timeout-in-the-buffer"),
        pytest.param((IP_DEST_HOST_UNREACHABLE, 3), None, id="unreachable"),  # a router answered, not the address
        pytest.param((IP_TTL_EXPIRED_TRANSIT, 3), None, id="expired-in-transit"),
        pytest.param((0, 500), 500.0, id="just-in-time"),
        pytest.param((0, 501), None, id="later-than-asked"),  # Windows was given more time than the caller gave
    ],
)
def test_windows_ping_reads_the_reply(icmp_dll, answer, ms):
    dll = icmp_dll(answer)
    assert icmp._ping_windows("192.168.1.20", 500) == ms
    (_, dest, payload, options, timeout), = dll.sent
    assert (dest, payload, options, timeout) == (bytes((192, 168, 1, 20)), icmp._PAYLOAD, None, 1000)


@pytest.mark.parametrize(
    ("wanted", "asked"), [(1, 501), (200, 700), (500, 1000), (700, 1000), (1000, 1000), (2000, 2000)]
)
def test_windows_is_asked_to_wait_longer_than_a_short_timeout(icmp_dll, wanted, asked):
    # It gives up as much as 500 ms early: a router's reply after 100 ms would be lost one time in five.
    dll = icmp_dll()
    icmp._ping_windows("192.168.1.1", wanted)
    assert dll.sent[0][-1] == asked


def test_windows_pings_of_one_thread_share_one_handle(icmp_dll):
    dll = icmp_dll((0, 1), None, (IP_REQ_TIMED_OUT, 0), (0, 2))
    assert [icmp._ping_windows("192.168.1.1", 100) for _ in range(4)] == [1.0, None, None, 2.0]  # a lost one spoils nothing
    assert len(dll.opened) == 1
    assert {sent[0] for sent in dll.sent} == set(dll.opened)
    assert dll.closed == []


def test_each_threads_handle_is_closed_when_the_thread_ends(icmp_dll):
    dll = icmp_dll()
    barrier = threading.Barrier(4, timeout=10)

    def work(ip):
        barrier.wait()  # all four threads are pinging at once
        return [icmp._ping_windows(ip, 100) for _ in range(5)]

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(work, [f"192.168.1.{i}" for i in range(4)])) == [[7.0] * 5] * 4
    gc.collect()
    assert len(set(dll.opened)) == len(dll.opened) == 4
    assert sorted(dll.closed) == dll.opened
    by_address: dict[bytes, set[int]] = {}
    for handle, dest, *_ in dll.sent:
        by_address.setdefault(dest, set()).add(handle)
    assert all(len(handles) == 1 for handles in by_address.values())  # no thread used another's


@pytest.mark.parametrize("bad", [None, 0, ctypes.c_void_p(-1).value], ids=["null", "zero", "invalid-handle-value"])
def test_windows_handle_that_cant_be_opened_is_a_lost_ping_and_is_tried_again(icmp_dll, bad):
    dll = icmp_dll(handles=[bad, 0x200])
    assert icmp._ping_windows("192.168.1.1", 100) is None
    assert dll.sent == []
    assert dll.closed == []  # nothing was opened
    assert icmp._ping_windows("192.168.1.1", 100) == 7.0
    assert [sent[0] for sent in dll.sent] == [0x200]


# The real IcmpSendEcho. None of these leaves the computer: 127.0.0.0/8 stays inside it, and Windows has no route to
# 240.0.0.0/4 at all.
real_windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows' own ping API")


@real_windows
def test_real_windows_ping_of_this_computer_is_answered():
    rtts = icmp.ping_series("127.0.0.1", 5, timeout_ms=1000, gap_s=0)
    assert len(rtts) == 5
    assert all(type(rtt) is float and 0 <= rtt < 1000 for rtt in rtts)


@real_windows
def test_real_windows_ping_without_an_answer_waits_out_its_timeout():
    # Windows looks at its clock twice a second, so the pings start at ten points of one tick: a wait that ends early
    # shows in some of them.
    def unanswered(delay_s):
        time.sleep(delay_s)
        start = time.perf_counter()
        rtt = icmp.ping("127.255.255.255", 500)  # the loopback network's broadcast address: nobody answers it
        return rtt, ctypes.get_last_error(), time.perf_counter() - start

    with ThreadPoolExecutor(max_workers=10) as pool:
        pings = list(pool.map(unanswered, [i * 0.05 for i in range(10)]))
    assert {(rtt, error) for rtt, error, _ in pings} == {(None, IP_REQ_TIMED_OUT)}
    assert min(took for _, _, took in pings) > 0.45
    assert max(took for _, _, took in pings) < 5


@real_windows
def test_real_windows_ping_of_an_unreachable_address_ends_at_once():
    start = time.perf_counter()
    assert icmp.ping("240.0.0.1", 5000) is None
    assert time.perf_counter() - start < 2.5  # it didn't wait for the timeout
    assert ctypes.get_last_error() == ERROR_NETWORK_UNREACHABLE
    assert icmp.ping("127.0.0.1", 1000) is not None  # the thread's handle still works

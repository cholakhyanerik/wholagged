"""Low-level helpers: HTTP error classification, the ping command, version sync."""

from __future__ import annotations

import http.client
import ipaddress
import itertools
import json
import shutil
import socket
import ssl
import subprocess
import sysconfig
import tomllib
import urllib.error
from collections.abc import Callable
from pathlib import Path

import pytest

import wholagged
from wholagged import checks, icmp, verdict
from wholagged.i18n import Msg


def _raise(exc: BaseException):
    def fake_urlopen(*args, **kwargs):
        raise exc

    return fake_urlopen


def test_certificate_error_is_flagged(monkeypatch):
    cert_error = ssl.SSLCertVerificationError(1, "certificate verify failed")
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(urllib.error.URLError(cert_error)))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.cert_error
    assert info.value.status is None


def _certificate_failure(monkeypatch, verify_message) -> checks.HttpFailure:
    cert_error = ssl.SSLCertVerificationError(1, "certificate verify failed")
    cert_error.verify_message = verify_message  # OpenSSL's reason, from whatever certificate was presented
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(urllib.error.URLError(cert_error)))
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
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(urllib.error.URLError(eof)))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.cert_error is None


def test_broken_body_becomes_an_http_failure(monkeypatch):
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(http.client.IncompleteRead(b"")))
    with pytest.raises(checks.HttpFailure):
        checks.http_get_json("https://example.invalid/")


def test_oversized_answer_is_refused(monkeypatch):
    class Big:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            return b"x" * n

    monkeypatch.setattr(checks.urllib.request, "urlopen", lambda *a, **k: Big())
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.status == 200


def _answer(body: Callable[[int], bytes]):
    """A fake `urlopen` whose response body is `body(n)` for `read(n)`."""

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            return body(n)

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
    monkeypatch.setattr(checks.urllib.request, "urlopen", _answer(body))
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
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(raised))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert isinstance(info.value.message, Msg)
    assert info.value.message.key == key
    assert info.value.status is None


def test_http_error_message_is_the_status_code(monkeypatch):
    error = urllib.error.HTTPError("https://example.invalid/", 503, "Service Unavailable", None, None)
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(error))
    with pytest.raises(checks.HttpFailure) as info:
        checks.http_get_json("https://example.invalid/")
    assert info.value.message == "HTTP 503"
    assert not isinstance(info.value.message, Msg)  # a status code, the same in every language
    assert info.value.status == 503


def test_plain_network_error_is_not_tls(monkeypatch):
    monkeypatch.setattr(checks.urllib.request, "urlopen", _raise(urllib.error.URLError(TimeoutError())))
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
    monkeypatch.setattr(icmp, "_ping_subprocess", _must_not_ping)
    assert icmp.ping(bad) is None


def _must_not_ping(*args, **kwargs):
    raise AssertionError("no ping may be sent")


def test_ping_sends_a_strict_ipv4_text_to_the_platforms_backend(monkeypatch):
    sent = []
    monkeypatch.setattr(icmp, "_ping_windows", lambda ip, timeout_ms: sent.append((ip, timeout_ms)) or 1.0)
    monkeypatch.setattr(icmp, "_ping_subprocess", lambda ip, timeout_ms: sent.append((ip, timeout_ms)) or 1.0)
    assert icmp.ping("192.168.1.1", 500) == 1.0
    assert sent == [("192.168.1.1", 500)]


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

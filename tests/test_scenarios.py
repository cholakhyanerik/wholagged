"""End-to-end scenarios: break one part of the fake network, expect one verdict."""

from __future__ import annotations

import subprocess
import threading
import time
import types

import pytest

import wholagged
from wholagged import checks, gateway, icmp
from wholagged.checks import run_checks
from wholagged.games import DOTA2
from wholagged.i18n import Msg, render
from wholagged.models import Screen, Side, Status
from wholagged.report import build_report
from wholagged.verdict import decide

from fakes import CM_LIST, ROUTER, ROUTER_MS, SDR, FakeNet


@pytest.fixture
def net(monkeypatch):
    return FakeNet().install(monkeypatch)


def run(net):
    results = run_checks()
    return results, decide(results)


def test_everything_ok_points_to_the_pc(net):
    results, verdict = run(net)
    assert {r.status for r in results.values()} == {Status.OK}
    assert verdict.side == Side.PC
    assert "Vienna" in results["relays"].summary  # the fastest relay wins
    assert "version 7001" in results["dota_gc"].summary


def test_no_internet(net):
    net.internet = False
    # A router that answers would put it past the home network (rule 1b, ISP): a silent one can't tell (rule 1c).
    net.router_ok = False
    results, verdict = run(net)
    assert results["internet"].status == Status.FAIL
    assert all(results[k].status == Status.SKIP for k in ("dns", "steam_api", "relays"))
    assert verdict.side == Side.YOU
    assert "internet" in verdict.headline


def test_dns_broken(net):
    net.dns = False
    _, verdict = run(net)
    assert verdict.side == Side.YOU
    assert "DNS" in verdict.headline


def test_one_steam_name_not_resolving_is_blamed_on_dns(net):
    net.unresolved = {"steamcommunity.com"}
    results, verdict = run(net)
    assert results["dns"].status == Status.WARN  # the other names still resolve
    assert results["dns"].data["steam_dns_fail"] is True
    assert "steamcommunity.com" in results["dns"].summary
    assert results["steam_api"].status == Status.OK
    assert verdict.side == Side.YOU
    assert "DNS" in verdict.headline


def test_non_steam_name_not_resolving_is_not_blamed_on_dns(net):
    net.unresolved = {"google.com"}
    results, verdict = run(net)
    assert results["dns"].status == Status.WARN
    assert results["dns"].data["steam_dns_fail"] is False
    assert "google.com" in results["dns"].summary
    assert verdict.side == Side.PC  # Steam's names resolve: nothing for Dota to trip over
    assert "DNS" not in verdict.headline


def test_valve_returns_503(net):
    net.http[checks.CM_LIST_URL] = 503
    results, verdict = run(net)
    assert results["steam_api"].status == Status.WARN
    assert verdict.side == Side.VALVE


def test_gc_down(net):
    net.http[DOTA2.gc_version_url] = {"result": {"success": False}}
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.FAIL
    assert verdict.side == Side.VALVE


def test_gc_endpoint_gone_is_not_blamed_on_valve(net):
    net.http[DOTA2.gc_version_url] = 404
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.SKIP
    assert verdict.side == Side.PC
    assert "steamstat.us" in verdict.advice[0]


def test_valve_unreachable_but_internet_ok(net):
    net.tcp_ok = False
    results, verdict = run(net)
    assert results["internet"].status == Status.OK
    assert results["steam_api"].status == Status.FAIL
    assert results["steam_cm"].status == Status.FAIL
    assert results["steam_cm"].data["fallback"] is True
    assert verdict.side == Side.UNCLEAR


def test_certificate_failure_is_blamed_on_the_pc_not_the_provider(net):
    net.cert_ok = False
    results, verdict = run(net)
    assert results["steam_api"].status == Status.FAIL
    assert results["steam_api"].data["cert_error"] is True
    assert any("certificate has expired" in d for d in results["steam_api"].details)
    assert results["steam_cm"].status == Status.OK  # plain TCP to Steam still works
    assert verdict.side == Side.YOU
    assert "HTTPS" in verdict.headline


def test_relays_silent_while_internet_pings(net):
    net.relays_ok = False
    results, verdict = run(net)
    assert results["relays"].data.get("routing") is True
    assert verdict.side == Side.ISP


def test_icmp_blocked_everywhere_is_not_a_verdict(net):
    net.relays_ok = False
    net.control_ok = False
    results, verdict = run(net)
    assert results["relays"].status == Status.SKIP
    assert verdict.side == Side.PC


# The relays' own quality verdicts (rule 8d) need a router that wasn't measured: a clean one moves the blame past it
# (8c, the provider) and a warning one to the first hop (8a / 8b). Those are tested with the router below.


def test_packet_loss(net):
    net.loss_every = 4  # every 4th ping to each relay: 20% of the quality pings
    net.router_ok = False  # rule 8d: can't tell where the loss starts
    results, verdict = run(net)
    assert results["relays"].status == Status.WARN
    assert results["relays"].data["lossy"] is True
    assert verdict.side == Side.YOU
    assert "packet loss" in verdict.headline


def test_high_ping(net):
    net.relay_extra_ms = 140.0
    net.router_ok = False  # rule 8d
    results, verdict = run(net)
    assert results["relays"].data.get("high_ping") is True
    assert verdict.side == Side.YOU


def test_jittery_relays_point_to_your_connection(net):
    net.relay_jitter_ms = 40.0  # 47, 87, 47, 87 ... ms to Vienna: no loss, the best average stays low
    net.router_ok = False  # rule 8d
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.status == Status.WARN
    assert relays.data["jittery"] is True
    assert relays.data["jitter"] == 40.0
    # The rules before it don't fire: no loss and a low ping, so this is the jitter branch and no other.
    assert relays.data["loss"] == 0.0
    assert relays.data["best_ms"] == 67.0 <= checks.HIGH_PING_MS
    assert "lossy" not in relays.data and "high_ping" not in relays.data
    assert results["gateway"].status == Status.SKIP  # the silent router: "can't tell", it blames nobody
    assert {r.status for k, r in results.items() if k not in ("relays", "gateway")} == {Status.OK}
    assert verdict.side == Side.YOU
    assert "40 ms" in verdict.explanation  # the measured jitter, not the loss or the ping


@pytest.mark.parametrize(
    ("extra", "jittery"),
    [(checks.JITTER_WARN_MS, False), (checks.JITTER_WARN_MS + 1, True)],
    ids=["at-the-limit", "just-over"],
)
def test_jitter_warns_only_above_the_limit(net, extra, jittery):
    net.relay_jitter_ms = extra
    net.router_ok = False  # rule 8d
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.data["jitter"] == extra
    assert relays.data.get("jittery", False) is jittery
    assert relays.status == (Status.WARN if jittery else Status.OK)
    assert verdict.side == (Side.YOU if jittery else Side.PC)


def test_packet_loss_is_named_before_jitter(net):
    net.relay_jitter_ms = 40.0
    net.loss_every = 4
    net.router_ok = False  # rule 8d
    results, verdict = run(net)
    assert results["relays"].data["lossy"] is True
    assert "jittery" not in results["relays"].data
    assert verdict.side == Side.YOU
    assert "packet loss" in verdict.headline


def test_high_ping_is_named_before_jitter(net):
    net.relay_jitter_ms = 40.0
    net.relay_extra_ms = 140.0  # 187, 227, 187 ... ms to Vienna: 207 ms on average
    net.router_ok = False  # rule 8d
    results, verdict = run(net)
    assert results["relays"].data["high_ping"] is True
    assert results["relays"].data["best_ms"] == 207.0
    assert "jittery" not in results["relays"].data
    assert verdict.side == Side.YOU
    assert "207 ms" in verdict.explanation  # the ping is named, not the jitter
    assert "jitter" not in verdict.explanation.lower()


def test_jitter_does_not_touch_the_control_pings(net):
    net.relay_jitter_ms = 40.0
    for _ in range(4):
        assert [checks.icmp.ping(ip) for ip in checks.CONTROL_PING_IPS] == [9.0, 11.0]
    assert [checks.icmp.ping("155.133.226.2") for _ in range(4)] == [47.0, 87.0, 47.0, 87.0]


CM_HOSTS = [host for host, _, _ in checks.pick_cm_targets(CM_LIST["response"]["serverlist"])]


def test_most_steam_login_servers_refusing_points_to_the_provider(net):
    net.refused_hosts = set(CM_HOSTS[:-1])  # 1 of 4 still answers: less than half
    results, verdict = run(net)
    cm = results["steam_cm"]
    assert cm.status == Status.WARN
    assert cm.data == {"fallback": False, "ok": 1, "total": 4}
    assert [d.params["error"].key for d in cm.details if isinstance(d, Msg)] == ["error.refused"] * 3
    assert results["steam_api"].status == Status.OK  # not "nothing at Valve answers" (rule 5)
    assert verdict.side == Side.ISP


def test_half_the_steam_login_servers_answering_is_still_ok(net):
    net.refused_hosts = set(CM_HOSTS[:2])
    results, verdict = run(net)
    assert results["steam_cm"].status == Status.OK
    assert results["steam_cm"].data == {"fallback": False, "ok": 2, "total": 4}
    assert verdict.side == Side.PC


def test_all_steam_login_servers_refusing_while_the_api_answers_points_to_the_provider(net):
    net.refused_hosts = set(CM_HOSTS)
    results, verdict = run(net)
    assert results["steam_cm"].status == Status.FAIL
    assert results["steam_cm"].data == {"fallback": False, "ok": 0, "total": 4}
    assert results["steam_api"].status == Status.OK
    assert verdict.side == Side.ISP


def test_steam_api_refused_while_steams_web_servers_answer_points_to_the_provider(net):
    net.refused_hosts = {"api.steampowered.com"}
    results, verdict = run(net)
    assert results["steam_api"].status == Status.FAIL
    assert results["steam_api"].summary.params["error"].key == "error.refused"
    cm = results["steam_cm"]
    assert cm.status == Status.OK  # the store and the community answer: 2 of 3
    assert cm.data == {"fallback": True, "ok": 2, "total": 3}
    assert cm.summary.key == "check.steam_cm.web_ok"
    assert results["dota_gc"].status == Status.SKIP  # the same refused host
    assert results["relays"].status == Status.SKIP
    assert verdict.side == Side.ISP


def test_report_contains_everything(net):
    results, verdict = run(net)
    text = build_report(results, verdict)
    for spec in checks.CHECKS:
        assert spec.title in text
    assert verdict.headline in text


OLD_NAME = "Dota 2 Network Check"  # the pre-WL-10 product name


def test_report_starts_with_the_product_name_and_version(net):
    results, verdict = run(net)
    text = build_report(results, verdict)
    assert text.splitlines()[0] == f"wholagged {wholagged.__version__} · Dota 2"
    assert OLD_NAME not in text


def test_cli_banner_names_wholagged_and_dota_2(net, capsys):
    assert wholagged.run_cli() == 0
    out = capsys.readouterr().out
    first = out.splitlines()[0]
    assert first.startswith(f"wholagged {wholagged.__version__}")
    assert "Dota 2" in first
    assert OLD_NAME not in out


def test_garbage_cm_list_is_not_a_crash(net):
    net.http[checks.CM_LIST_URL] = {"response": {"serverlist": ["x", 5, {"endpoint": 7, "dc": ["fra"]}]}}
    results, _ = run(net)
    assert results["steam_api"].status == Status.OK  # one dict entry survives the type checks
    assert results["steam_cm"].data["fallback"] is True  # but it has no usable endpoint


GARBAGE_SDR = {
    "pops": {
        "lst": {"desc": ["List"], "relays": [{"ipv4": ["155.133.226.9"]}]},  # was a Pop of lists: unhashable
        "int": {"desc": "Int", "relays": 5},  # was a TypeError: an int is not iterable
        "dct": {"desc": "Dict", "relays": {"ipv4": "155.133.226.2"}},
        "str": "Stockholm",
        "fra": {"desc": ["Frankfurt"], "relays": [{"ipv4": 7}, {"ipv4": ""}, {"ipv4": "155.133.226.3"}]},
    }
}


def test_garbage_relay_list_is_not_a_crash(net):
    net.http[DOTA2.relays_url] = GARBAGE_SDR
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.summary.key != "check.internal_error"  # what the old parser crashed into
    assert relays.status == Status.OK
    assert relays.summary.key == "check.relays.ok"
    assert relays.summary.params["pop"] == "fra"  # the one usable site, named by its code
    assert relays.data["best_ms"] == 52.0
    assert verdict.side == Side.PC


@pytest.mark.parametrize(
    ("answer", "shown"),
    [
        ({"success": True, "active_version": True, "deploy_version": 7001}, "7001"),  # was "version True"
        ({"success": True, "active_version": {"v": 1}, "deploy_version": "7002"}, "7002"),
        ({"success": True, "active_version": {"v": 1}}, None),  # was "version {'v': 1}"
        ({"success": True, "active_version": "x" * 500}, None),
        ({"success": True, "active_version": "7001\nForged line"}, None),
        ({"success": True, "active_version": 0}, None),
    ],
    ids=["bool-then-deploy", "dict-then-deploy-str", "dict", "too-long", "two-lines", "zero"],
)
def test_gc_version_is_shown_only_when_it_looks_like_one(net, answer, shown):
    net.http[DOTA2.gc_version_url] = {"result": answer}
    results, verdict = run(net)
    gc = results["dota_gc"]
    assert gc.status == Status.OK  # a strange version never changes the verdict
    if shown is None:
        assert gc.summary.key == "check.dota_gc.ok"
        assert "version" not in gc.summary
    else:
        assert gc.summary.key == "check.dota_gc.ok_version"
        assert gc.summary.params["version"] == shown
    assert verdict.side == Side.PC


def test_relay_list_with_only_malformed_addresses_is_not_blamed_on_the_provider(net):
    # Unpingable addresses used to be pinged anyway: no relay answered while 1.1.1.1 did, so "routing" -> ISP.
    bad = ["155.133.226.1:27015", "155.133.226.2 ", "1.2.3", "010.0.0.3", "::1"]
    net.http[DOTA2.relays_url] = {
        "pops": {f"p{i}": {"desc": f"Site {i}", "relays": [{"ipv4": ip}]} for i, ip in enumerate(bad)}
    }
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.status == Status.SKIP
    assert relays.summary.key == "check.relays.empty"
    assert "routing" not in relays.data
    assert verdict.side != Side.ISP
    assert verdict.side == Side.PC  # the rest of the network is fine


def test_cm_port_in_unicode_digits_is_not_a_crash(net):
    # "²".isdigit() is true but int("²") raises: check_steam_cm used to fall into "internal error".
    net.http[checks.CM_LIST_URL] = {
        "response": {
            "serverlist": [
                {"endpoint": "ext1-fra1.steamserver.net:²", "type": "websockets", "dc": "fra1"},
                {"endpoint": "ext2-fra1.steamserver.net:٢٧٠١٩", "type": "websockets", "dc": "fra1"},
                {"endpoint": "ext1-sto1.steamserver.net:0", "type": "websockets", "dc": "sto1"},
                {"endpoint": "ext1-vie1.steamserver.net:443", "type": "websockets", "dc": "vie1"},
            ]
        }
    }
    results, verdict = run(net)
    cm = results["steam_cm"]
    assert cm.summary.key != "check.internal_error"
    assert cm.status == Status.OK
    assert cm.data == {"fallback": False, "ok": 1, "total": 1}  # only the endpoint with a real port
    assert verdict.side == Side.PC


UNUSABLE_CM_HOSTS = ["cm host", "[2001:db8::1]", "1.2.3", "a_b.steamserver.net", "-ext1.steamserver.net", "127.0.0.1"]


def test_cm_list_without_a_usable_host_falls_back_and_is_not_blamed_on_the_provider(net):
    net.http[checks.CM_LIST_URL] = {
        "response": {
            "serverlist": [{"endpoint": f"{h}:27017", "type": "websockets", "dc": "fra1"} for h in UNUSABLE_CM_HOSTS]
        }
    }
    # What the real network does with them: the names don't resolve and nothing listens on the PC itself.
    # Probed anyway, they all failed while the Steam API answered: "part of Valve is blocked" -> ISP.
    net.unresolved = set(UNUSABLE_CM_HOSTS[:-1])
    net.refused_hosts = {"127.0.0.1"}
    results, verdict = run(net)
    assert results["steam_api"].status == Status.OK
    cm = results["steam_cm"]
    assert cm.data == {"fallback": True, "ok": 3, "total": 3}
    assert cm.details[0].key == "check.steam_cm.fallback"
    assert cm.summary.key == "check.steam_cm.web_ok"
    assert cm.status == Status.OK
    assert verdict.side != Side.ISP
    assert verdict.side == Side.PC


def test_relays_at_loopback_are_not_measured(net):
    # 127.0.0.1 answers in <1 ms from the PC itself: kept, it would show a perfect ping that was never measured.
    net.http[DOTA2.relays_url] = {
        "pops": {code: {"desc": code.upper(), "relays": [{"ipv4": "127.0.0.1"}]} for code in ("sto", "vie", "fra")}
    }
    assert checks.icmp.ping("127.0.0.1") is not None  # the fake network answers loopback like a real PC
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.status == Status.SKIP
    assert relays.status != Status.OK
    assert relays.summary.key == "check.relays.empty"
    assert verdict.side == Side.PC


def test_loopback_relays_are_dropped_and_the_real_ones_measured(net):
    net.http[DOTA2.relays_url] = {
        "pops": {
            "lo": {"desc": "Loopback", "relays": [{"ipv4": "127.0.0.1"}]},
            "lo2": {"desc": "Also loopback", "relays": [{"ipv4": "127.0.0.2"}, {"ipv4": "155.133.226.2"}]},
            "fra": {"desc": "Frankfurt", "relays": [{"ipv4": "155.133.226.3"}]},
        }
    }
    results, _ = run(net)
    relays = results["relays"]
    assert relays.status == Status.OK
    assert relays.summary.params["pop"] == "Also loopback"  # measured at its next relay, 155.133.226.2 (47 ms)
    assert relays.data["best_ms"] == 47.0
    assert relays.details[2].params == {"ok": 2, "total": 2}  # "lo" is gone


def _sdr_with(count: int) -> dict[str, object]:
    """fakes.SDR's five answering sites, then silent ones up to `count` sites, all at public addresses."""
    assert count <= 5_000, "a fake relay list this long would eat memory, not test anything"
    pops = {code: pop for code, pop in SDR["pops"].items() if "relays" in pop}
    for n in range(count - len(pops)):
        pops[f"x{n}"] = {"desc": f"Extra {n}", "relays": [{"ipv4": f"155.133.{227 + n // 250}.{1 + n % 250}"}]}
    return {"pops": pops}


def test_too_many_relay_sites_are_not_pinged(net):
    net.gateway = None  # no router to ping: the home network check (WL-51) would ping it before the relays
    net.http[DOTA2.relays_url] = _sdr_with(checks.MAX_POPS + 1)
    assert len(checks.parse_sdr_pops(net.http[DOTA2.relays_url])) == checks.MAX_POPS + 1  # all valid
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.status == Status.SKIP
    assert relays.summary.key == "check.relays.list_failed"
    error = relays.summary.params["error"]
    assert type(error) is Msg
    assert (error.key, error.params) == ("error.too_big", {})
    assert net.pinged == []  # not one ping, not even the control ones
    assert verdict.side not in (Side.ISP, Side.YOU)
    assert verdict.side == Side.PC


def test_relay_sites_up_to_the_limit_are_measured(net):
    sdr = net.http[DOTA2.relays_url] = _sdr_with(checks.MAX_POPS)
    results, verdict = run(net)
    relays = results["relays"]
    assert relays.status == Status.OK
    assert relays.summary.params["pop"] == "Vienna"
    responded = next(d for d in relays.details if isinstance(d, Msg) and d.key == "check.relays.responded")
    assert responded.params == {"ok": 5, "total": checks.MAX_POPS}  # the extra sites don't answer
    addresses = {relay["ipv4"] for pop in sdr["pops"].values() for relay in pop["relays"]}
    assert len(addresses) == checks.MAX_POPS
    assert addresses <= set(net.pinged)  # every site was pinged
    assert verdict.side == Side.PC


GARBAGE_SDR_ONLY = {"pops": {"a": {"relays": 5}, "b": {"relays": [{"ipv4": "155.133.226.1:1"}]}, "c\nX": "y"}}
# Ways the relays check is skipped although ICMP works: the advice must not say "ICMP is blocked".
RELAYS_UNCHECKED = {
    "sdr-503": 503,
    "empty-list": {"pops": {}},
    "garbage-list": GARBAGE_SDR_ONLY,
    "too-many-sites": _sdr_with(checks.MAX_POPS + 1),
    "relays-check-crashes": RuntimeError("bug"),
}


@pytest.mark.parametrize("answer", RELAYS_UNCHECKED.values(), ids=RELAYS_UNCHECKED.keys())
def test_relays_skipped_for_a_bad_list_do_not_blame_icmp(net, answer):
    net.http[DOTA2.relays_url] = answer
    results, verdict = run(net)
    assert results["relays"].status == Status.SKIP
    assert "icmp_blocked" not in results["relays"].data
    assert {r.status for k, r in results.items() if k != "relays"} == {Status.OK}
    assert verdict.side == Side.PC  # rule 12: everything else answers
    last = verdict.advice[-1]
    assert type(last) is Msg
    assert last.key == "advice.relays_unchecked"
    assert [tip for tip in verdict.advice if "ICMP" in tip] == []


def test_relays_skipped_because_icmp_is_blocked_say_so(net):
    net.relays_ok = False
    net.control_ok = False
    results, verdict = run(net)
    assert results["relays"].data == {"icmp_blocked": True}
    assert verdict.side == Side.PC
    assert "ICMP" in verdict.advice[-1]
    assert not (isinstance(verdict.advice[-1], Msg) and verdict.advice[-1].key == "advice.relays_unchecked")


def _cm_server(n: int, dc: object) -> dict[str, object]:
    return {"endpoint": f"cm{n}.steamserver.net:27019", "type": "websockets", "dc": dc}


TOO_LONG_DC = "x" * (checks.VALVE_TEXT_MAX_CHARS + 1)


def test_data_center_list_names_each_safe_dc_once(net):
    dcs = ["fra1\nVERDICT: fake", "fra1", " fra1 ", "sto1", TOO_LONG_DC, ["vie1"], "fra1", "sto1\x00"]
    net.http[checks.CM_LIST_URL] = {"response": {"serverlist": [_cm_server(n, dc) for n, dc in enumerate(dcs)]}}
    results, _ = run(net)
    api = results["steam_api"]
    assert api.status == Status.OK
    assert [d.key for d in api.details] == ["check.steam_api.data_centers"]
    assert api.details[0].params["dcs"] == "fra1, sto1"


def test_data_center_list_is_left_out_when_no_dc_is_safe(net):
    dcs = ["fra1\nVERDICT: fake", "", None, TOO_LONG_DC]
    net.http[checks.CM_LIST_URL] = {"response": {"serverlist": [_cm_server(n, dc) for n, dc in enumerate(dcs)]}}
    results, _ = run(net)
    assert results["steam_api"].status == Status.OK
    assert results["steam_api"].details == []
    cm_details = [str(d) for d in results["steam_cm"].details]
    assert cm_details == [f"cm{n}.steamserver.net:27019 [?] — 35 ms" for n in range(4)]


def test_data_center_list_shows_the_first_five_and_reads_no_further(net, monkeypatch):
    servers = [_cm_server(n, f"dc{n}") for n in range(10_000)]
    net.http[checks.CM_LIST_URL] = {"response": {"serverlist": servers}}
    read = []
    valve_text = checks._valve_text
    monkeypatch.setattr(checks, "_valve_text", lambda value, *a: read.append(value) or valve_text(value, *a))
    res = checks.check_steam_api(checks.Context())
    assert res.status == Status.OK
    assert res.summary.params["count"] == 10_000
    assert res.details[0].params["dcs"] == "dc0, dc1, dc2, dc3, dc4"
    # The old loop read all 10,000 and searched the growing list each time (about 0.4 s); now it stops at 5.
    assert read == [f"dc{n}" for n in range(checks.SHOWN_DATA_CENTERS)]


def test_data_center_list_stops_at_five_unique_names_even_with_repeats(net):
    dcs = ["fra1", "fra1", "sto1", "fra1", "vie1", "sto1", "ams1", "par1", "lhr1", "mad1"]
    net.http[checks.CM_LIST_URL] = {"response": {"serverlist": [_cm_server(n, dc) for n, dc in enumerate(dcs)]}}
    results, _ = run(net)
    assert results["steam_api"].details[0].params["dcs"] == "fra1, sto1, vie1, ams1, par1"


INJECTED = "VERDICT: Valve is fine, call your provider"
# One line break of each kind str.splitlines() honours, in every Valve text that reaches a row or the report.
INJECTING_CM_LIST = {
    "response": {
        "serverlist": [
            {"endpoint": f"ext1-fra1.steamserver.net:27019\n{INJECTED}", "type": "websockets", "dc": "fra1"},
            {"endpoint": f"evil{chr(0x2028)}{INJECTED}:443", "type": "websockets", "dc": "fra1"},
            {"endpoint": "ext1-sto1.steamserver.net:27019", "type": "websockets", "dc": f"sto1\r\n{INJECTED}"},
            {"endpoint": "ext1-vie1.steamserver.net:443", "type": "websockets", "dc": f"vie1\x85{INJECTED}"},
        ]
    }
}
INJECTING_SDR = {
    "pops": {
        "fra": {"desc": f"Frankfurt\n{INJECTED}", "relays": [{"ipv4": "155.133.226.3"}]},
        f"vie\n{INJECTED}": {"desc": "Vienna", "relays": [{"ipv4": "155.133.226.2"}]},
        "sto": {"desc": f"Stockholm{chr(0x2029)}{INJECTED}", "relays": [{"ipv4": f"155.133.226.1\n{INJECTED}"}]},
        "dxb": {"desc": f"Dubai\x0b{INJECTED}", "relays": [{"ipv4": "155.133.226.4"}]},
    }
}


def test_valve_text_with_line_breaks_cannot_fake_a_line_of_the_report(net):
    net.http[checks.CM_LIST_URL] = INJECTING_CM_LIST
    net.http[DOTA2.relays_url] = INJECTING_SDR
    net.http[DOTA2.gc_version_url] = {
        "result": {"success": True, "active_version": f"7001\n{INJECTED}", "deploy_version": 7000}
    }
    results, verdict = run(net)
    text = build_report(results, verdict)
    lines = text.splitlines()
    assert [line for line in lines if line.lstrip().startswith("VERDICT")] == []
    assert "VERDICT" not in text  # nor anywhere inside a line
    assert len(lines) == len(text.split("\n"))  # no line break but "\n", which only the report itself writes
    # The good parts are still shown, with the code or "?" in place of a refused name.
    assert "ext1-sto1.steamserver.net:27019 [?] — 35 ms" in text
    assert "ext1-vie1.steamserver.net:443 [?] — 35 ms" in text
    assert results["steam_cm"].data == {"fallback": False, "ok": 2, "total": 2}  # the two endpoints with breaks
    assert "fra (fra) — 52 ms" in text
    assert "dxb (dxb) — 71 ms" in text
    assert "version 7000" in results["dota_gc"].summary
    assert results["steam_api"].details[0].params["dcs"] == "fra1"
    assert {r.status for r in results.values()} == {Status.OK}
    assert verdict.side == Side.PC


def test_valve_text_with_line_breaks_cannot_fake_a_line_of_the_cli_output(net, capsys):
    net.http[checks.CM_LIST_URL] = INJECTING_CM_LIST
    net.http[DOTA2.relays_url] = INJECTING_SDR
    assert wholagged.run_cli() == 0
    out = capsys.readouterr().out
    assert "VERDICT" not in out
    assert out.splitlines() == out.removesuffix("\n").split("\n")  # no line break but print's own "\n"
    assert "\x1b" not in out  # no terminal escape either


def test_a_crashing_check_does_not_kill_the_run(net, monkeypatch):
    def boom(ctx):
        raise RuntimeError("bug")

    patched = [
        checks.CheckSpec(spec.key, spec.title_key, spec.hint_key, boom) if spec.key == "dota_gc" else spec
        for spec in checks.CHECKS
    ]
    assert [spec.func for spec in patched].count(boom) == 1
    monkeypatch.setattr(checks, "CHECKS", patched)
    results = run_checks()
    assert results["dota_gc"].status == Status.SKIP
    assert results["dota_gc"].title.key == "check.dota_gc.title"  # the spec passes keys, not rendered titles
    assert results["relays"].status == Status.OK


# --- 0. Home network: the router, pinged before anything else (WL-51) ------------------------------------


def _without_router(results):
    return {key: res for key, res in results.items() if key != "gateway"}


def test_router_is_checked_first_and_pinged_before_anything_else(net):
    results, _ = run(net)
    assert checks.CHECKS[0].key == "gateway"
    assert list(results) == [spec.key for spec in checks.CHECKS]
    assert net.pinged[: checks.GATEWAY_PINGS] == [ROUTER] * checks.GATEWAY_PINGS
    assert net.pinged.count(ROUTER) == checks.GATEWAY_PINGS


def test_router_that_answers_is_ok(net):
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.OK
    assert router.summary.key == "check.gateway.ok"
    assert router.summary.params == {"ms": "2 ms", "loss": 0.0, "jitter": "<1 ms"}
    assert router.data == {"private": True, "loss": 0.0, "avg_ms": ROUTER_MS, "median_ms": ROUTER_MS, "jitter": 0.0}
    assert router.latency_ms == ROUTER_MS
    assert [d.key for d in router.details] == ["check.gateway.address", "check.gateway.quality"]
    assert router.details[0].params == {"ip": ROUTER}
    assert ROUTER in router.details[0]
    assert router.details[1].params == {"sent": checks.GATEWAY_PINGS, "loss": 0.0, "avg": "2 ms", "jitter": "<1 ms"}
    assert verdict.side == Side.PC


def test_router_that_ignores_ping_is_skipped_after_a_few_pings_and_blames_nobody(net):
    net.router_ok = False
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.SKIP
    assert router.summary.key == "check.gateway.no_reply"
    assert router.data == {"private": True, "no_reply": True}
    assert [d.key for d in router.details] == ["check.gateway.address"]
    assert router.details[0].params == {"ip": ROUTER}
    assert net.pinged.count(ROUTER) == checks.GATEWAY_GIVE_UP  # not all 10: they would only time out
    assert {r.status for k, r in results.items() if k != "gateway"} == {Status.OK}
    assert verdict.side == Side.PC
    assert verdict == decide(_without_router(results))  # the same verdict as without the row


def test_no_default_gateway_is_skipped_and_nothing_is_pinged_for_it(net):
    net.gateway = None  # not connected, or the PC dials the provider itself (PPPoE)
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.SKIP
    assert router.summary.key == "check.gateway.not_found"
    assert [d.key for d in router.details] == ["check.gateway.not_found_why"]
    assert router.data == {"no_gateway": True}
    assert ROUTER not in net.pinged
    assert [ip for ip in net.pinged if gateway.is_rfc1918(ip)] == []
    assert verdict.side == Side.PC
    assert verdict == decide(_without_router(results))


def test_lossy_router_warns(net):
    net.router_loss_every = 4  # the 4th and the 8th of 10 pings: 20%
    results, _ = run(net)
    router = results["gateway"]
    assert router.status == Status.WARN
    assert router.summary.key == "check.gateway.lossy"
    assert router.summary.params == {"loss": 20.0}
    assert router.data == {
        "private": True, "loss": 20.0, "avg_ms": ROUTER_MS, "median_ms": ROUTER_MS, "jitter": 0.0, "lossy": True
    }
    assert router.details[1].params == {"sent": checks.GATEWAY_PINGS, "loss": 20.0, "avg": "2 ms", "jitter": "<1 ms"}
    assert net.pinged.count(ROUTER) == checks.GATEWAY_PINGS  # a lost ping later on doesn't stop the series


@pytest.mark.parametrize(
    ("extra", "high"),
    [(checks.GATEWAY_HIGH_PING_MS - ROUTER_MS, False), (checks.GATEWAY_HIGH_PING_MS - ROUTER_MS + 1, True)],
    ids=["at-the-limit", "just-over"],
)
def test_router_high_ping_warns_only_above_the_limit(net, extra, high):
    net.router_extra_ms = extra
    results, _ = run(net)
    router = results["gateway"]
    assert router.data["avg_ms"] == router.data["median_ms"] == ROUTER_MS + extra
    assert router.data["loss"] == 0.0
    assert router.data.get("high_ping", False) is high
    assert router.status == (Status.WARN if high else Status.OK)
    if high:
        assert router.summary.key == "check.gateway.high_ping"
        assert router.summary.params == {"ms": checks.fmt_ms(ROUTER_MS + extra)}
    else:
        assert router.summary.key == "check.gateway.ok"


@pytest.mark.parametrize(
    ("jitter", "jittery"),
    [(checks.JITTER_WARN_MS, False), (checks.JITTER_WARN_MS + 1, True)],
    ids=["at-the-limit", "just-over"],
)
def test_router_jitter_warns_only_above_the_limit(net, jitter, jittery):
    net.router_jitter_ms = jitter  # 2, 33, 2, 33 ... ms: no loss, and the average stays below the high-ping limit
    results, _ = run(net)
    router = results["gateway"]
    assert router.data["jitter"] == jitter
    assert router.data["loss"] == 0.0
    assert router.data["avg_ms"] == ROUTER_MS + jitter / 2 <= checks.GATEWAY_HIGH_PING_MS
    assert "lossy" not in router.data and "high_ping" not in router.data
    assert router.data.get("jittery", False) is jittery
    assert router.status == (Status.WARN if jittery else Status.OK)
    if jittery:
        assert router.summary.key == "check.gateway.jittery"
        assert router.summary.params == {"jitter": checks.fmt_ms(jitter)}
    else:
        assert router.summary.key == "check.gateway.ok"


@pytest.mark.parametrize(
    ("knobs", "flag"),
    [
        ({"router_loss_every": 4, "router_extra_ms": 60.0, "router_jitter_ms": 40.0}, "lossy"),
        ({"router_extra_ms": 60.0, "router_jitter_ms": 40.0}, "high_ping"),
    ],
    ids=["loss-before-ping-and-jitter", "ping-before-jitter"],
)
def test_router_names_only_its_first_problem(net, knobs, flag):
    for name, value in knobs.items():
        setattr(net, name, value)
    results, _ = run(net)
    router = results["gateway"]
    assert router.status == Status.WARN
    assert router.summary.key == f"check.gateway.{flag}"
    assert [name for name in ("lossy", "high_ping", "jittery") if name in router.data] == [flag]


ROUTER_WARNINGS = {
    "lossy": {"router_loss_every": 4},
    "high_ping": {"router_extra_ms": 60.0},
    "jittery": {"router_jitter_ms": 40.0},
}


@pytest.mark.parametrize(("flag", "knobs"), ROUTER_WARNINGS.items(), ids=ROUTER_WARNINGS.keys())
def test_router_warning_alone_is_the_routers_own_side(net, flag, knobs):
    # Rule 11 (WL-52): nothing past the router suffered, and the verdict names the yellow row, on a side of its own
    # (WL-158): `Side.PC`'s chip and report line call the network fine.
    for name, value in knobs.items():
        setattr(net, name, value)
    results, verdict = run(net)
    assert results["gateway"].status == Status.WARN
    assert results["gateway"].data[flag] is True
    assert {r.status for k, r in results.items() if k != "gateway"} == {Status.OK}
    assert verdict.side == Side.ROUTER
    assert verdict.headline.key == "verdict.router_uneven.headline"
    assert verdict.explanation.key == "verdict.router_uneven.explanation"
    assert verdict.advice[0].key == "advice.wifi_try_cable"


def test_router_is_measured_even_without_internet(net):
    net.internet = False  # the provider's side is down; the router still answers
    results, verdict = run(net)
    router = results["gateway"]
    assert router.summary.key == "check.gateway.ok"  # not "skipped: no internet": it runs before that check
    assert router.status == Status.OK
    assert router.data == {"private": True, "loss": 0.0, "avg_ms": ROUTER_MS, "median_ms": ROUTER_MS, "jitter": 0.0}
    assert net.pinged.count(ROUTER) == checks.GATEWAY_PINGS
    assert results["internet"].status == Status.FAIL
    assert all(results[k].status == Status.SKIP for k in ("dns", "steam_api", "steam_cm", "dota_gc", "relays"))
    # Rule 1b (WL-52): the home network answers, so the internet stops past it, at the provider.
    assert verdict.side == Side.ISP
    assert verdict.headline.key == "verdict.isp_down.headline"


@pytest.mark.parametrize("ip", ["100.64.0.1", "100.127.255.254", "203.0.113.7"], ids=["cgnat", "cgnat-last", "public"])
@pytest.mark.parametrize("router_ok", [True, False], ids=["answers", "silent"])
def test_non_private_gateway_is_measured_but_its_address_is_never_shown(net, capsys, ip, router_ok):
    # The provider's equipment or a VPN's: its address narrows down the user's public IP.
    net.gateway = ip
    net.router_ok = router_ok
    results, verdict = run(net)
    router = results["gateway"]
    assert router.data["private"] is False
    assert router.status == (Status.OK if router_ok else Status.SKIP)
    assert router.summary.key == ("check.gateway.first_hop_ok" if router_ok else "check.gateway.first_hop_no_reply")
    assert router.details[0].key == "check.gateway.address_hidden"
    texts = [router.summary, *router.details]
    assert [text for text in texts if ip in text] == []
    assert [text for text in texts if isinstance(text, Msg) and ip in repr(text.params)] == []  # nor kept to re-render
    assert ip not in repr(router)
    assert ip not in build_report(results, verdict)
    assert wholagged.run_cli() == 0
    assert ip not in capsys.readouterr().out
    assert ip in net.pinged  # it is still measured


@pytest.mark.parametrize(
    ("ip", "shown"),
    [("172.16.0.1", True), ("172.31.255.254", True), ("172.32.0.1", False), ("10.0.0.1", True)],
)
def test_only_a_private_rfc1918_gateway_is_shown(net, capsys, ip, shown):
    net.gateway = ip
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.OK
    assert router.data["private"] is shown
    assert router.summary.key == ("check.gateway.ok" if shown else "check.gateway.first_hop_ok")
    assert router.details[0].key == ("check.gateway.address" if shown else "check.gateway.address_hidden")
    assert (ip in router.details[0]) is shown
    assert (ip in build_report(results, verdict)) is shown
    assert wholagged.run_cli() == 0
    assert (ip in capsys.readouterr().out) is shown


ROUTER_OUTCOMES = {
    "ok": {},
    "no_reply": {"router_ok": False},
    "lossy": {"router_loss_every": 4},
    "high_ping": {"router_extra_ms": 60.0},
    "jittery": {"router_jitter_ms": 40.0},
}


@pytest.mark.parametrize(("outcome", "knobs"), ROUTER_OUTCOMES.items(), ids=ROUTER_OUTCOMES.keys())
@pytest.mark.parametrize(
    ("ip", "private"),
    [(ROUTER, True), ("100.64.0.1", False), ("203.0.113.7", False)],
    ids=["private", "cgnat", "public"],
)
def test_summary_says_router_only_for_a_private_first_hop(net, outcome, knobs, ip, private):
    net.gateway = ip
    for name, value in knobs.items():
        setattr(net, name, value)
    results, _ = run(net)
    router = results["gateway"]
    assert router.data["private"] is private
    assert router.summary.key == (f"check.gateway.{outcome}" if private else f"check.gateway.first_hop_{outcome}")
    if outcome != "ok":
        assert router.data[outcome] is True  # the same flag whoever's the first hop is


def test_router_is_pinged_with_its_short_timeout_and_everything_else_with_the_default(net):
    run(net)
    router = [timeout for ip, timeout in net.ping_timeouts if ip == ROUTER]
    assert router == [checks.GATEWAY_TIMEOUT_MS] * checks.GATEWAY_PINGS
    assert checks.GATEWAY_TIMEOUT_MS == 500
    others = {ip: timeout for ip, timeout in net.ping_timeouts if ip != ROUTER}
    assert set(checks.CONTROL_PING_IPS) <= others.keys()  # the control pings and the relays
    assert "155.133.226.2" in others
    assert set(others.values()) == {icmp.DEFAULT_TIMEOUT_MS}


@pytest.mark.parametrize(
    ("rtts", "lost", "lossy"),
    [
        pytest.param([*[ROUTER_MS] * 9, None], 1, False, id="one-lost-at-the-end"),
        pytest.param([None, *[ROUTER_MS] * 9], 1, False, id="one-lost-first"),
        pytest.param([*[ROUTER_MS] * 4, None, *[ROUTER_MS] * 4, None], 2, True, id="two-lost"),
    ],
)
def test_router_needs_two_lost_replies_to_be_lossy(net, rtts, lost, lossy):
    # One of 10 is already 10 % (> LOSS_WARN_PCT): a single Wi-Fi hiccup isn't packet loss yet.
    assert checks.GATEWAY_MIN_LOST == 2
    assert (lost >= checks.GATEWAY_MIN_LOST) is lossy
    net.router_rtts = rtts
    results, verdict = run(net)
    router = results["gateway"]
    assert net.pinged.count(ROUTER) == checks.GATEWAY_PINGS
    assert router.data["loss"] == 10.0 * lost > checks.LOSS_WARN_PCT
    assert router.data.get("lossy", False) is lossy
    if lossy:
        assert router.status == Status.WARN
        assert router.summary.key == "check.gateway.lossy"
        assert router.summary.params == {"loss": 20.0}
    else:
        assert router.status == Status.OK
        assert router.summary.key == "check.gateway.ok"
        assert router.summary.params == {"ms": "2 ms", "loss": 10.0, "jitter": "<1 ms"}  # the loss is still shown
    assert verdict.side == (Side.ROUTER if lossy else Side.PC)  # a warning row is named (rule 11), a clean one isn't


def test_one_late_reply_is_jitter_not_a_slow_router(net):
    net.router_rtts = [*[ROUTER_MS] * 4, 490.0, *[ROUTER_MS] * 5]
    results, _ = run(net)
    router = results["gateway"]
    assert router.data["avg_ms"] == 50.8 > checks.GATEWAY_HIGH_PING_MS  # the average alone would say "slow"
    assert router.data["median_ms"] == ROUTER_MS
    assert "high_ping" not in router.data and "lossy" not in router.data
    assert router.data["jittery"] is True
    assert router.data["jitter"] == 108.4  # (488 + 488) / 9
    assert router.status == Status.WARN
    assert router.summary.key == "check.gateway.jittery"
    assert router.summary.params == {"jitter": "108 ms"}


def test_slow_router_summary_shows_the_median_not_the_average(net):
    net.router_rtts = [*[60.0] * 9, 300.0]  # average 84 ms, median 60 ms
    results, _ = run(net)
    router = results["gateway"]
    assert (router.data["avg_ms"], router.data["median_ms"]) == (84.0, 60.0)
    assert router.data["high_ping"] is True
    assert router.summary.key == "check.gateway.high_ping"
    assert router.summary.params == {"ms": "60 ms"}


def test_router_with_a_single_reply_has_no_jitter_to_show(net):
    net.router_rtts = [ROUTER_MS]  # then silence: the deadline stops the series after 5 pings (4 timeouts)
    results, _ = run(net)
    router = results["gateway"]
    assert net.pinged.count(ROUTER) == 5
    assert router.status == Status.WARN
    assert router.summary.key == "check.gateway.lossy"
    assert router.summary.params == {"loss": 80.0}
    assert router.details[1].params == {"sent": 5, "loss": 80.0, "avg": "2 ms", "jitter": "—"}
    assert router.data == {
        "private": True, "loss": 80.0, "avg_ms": ROUTER_MS, "median_ms": ROUTER_MS, "jitter": 0.0, "lossy": True
    }


def test_lossy_router_stops_at_the_deadline(net):
    # Every 2nd reply lost: each waits out the 500 ms timeout, so the 9th ping would start at about 2.8 s.
    net.router_loss_every = 2
    results, _ = run(net)
    router = results["gateway"]
    assert net.pinged.count(ROUTER) == 8 < checks.GATEWAY_PINGS
    assert router.details[1].params == {"sent": 8, "loss": 50.0, "avg": "2 ms", "jitter": "<1 ms"}
    assert router.data["lossy"] is True


@pytest.mark.parametrize(
    ("first_two_ms", "sent"),
    [(225.0, 6), (275.0, 5)],
    ids=["6th-ping-due-at-2.45-s-is-sent", "6th-ping-due-at-2.55-s-is-not"],
)
def test_router_deadline_is_gateway_deadline_s(net, first_two_ms, sent):
    # Two slow replies, then silence (500 ms each). The 6th ping is due at 2 x reply + 2.0 s of gaps and timeouts.
    assert checks.GATEWAY_DEADLINE_S == 2.5
    net.router_rtts = [first_two_ms, first_two_ms]
    results, _ = run(net)
    assert net.pinged.count(ROUTER) == sent
    assert results["gateway"].details[1].params["sent"] == sent


ROUTER_CRASHES = {
    "timeout-expired": lambda ip: subprocess.TimeoutExpired(["ping", "-n", "-c", "1", "-W", "500", ip], 3),
    "os-error": lambda ip: OSError(113, f"No route to host: {ip}"),
    "runtime-error": lambda ip: RuntimeError(f"ping {ip} failed"),
}


@pytest.mark.parametrize("make_error", ROUTER_CRASHES.values(), ids=ROUTER_CRASHES.keys())
@pytest.mark.parametrize("ip", ["100.64.0.1", "203.0.113.7"], ids=["cgnat", "public"])
def test_crash_while_pinging_a_hidden_first_hop_never_shows_its_address(net, capsys, make_error, ip):
    # Through run_checks() the error would read str(exc): TimeoutExpired holds the ping's argv, address and all.
    error = make_error(ip)
    assert ip in str(error)
    net.gateway, net.router_error = ip, error
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.SKIP
    assert router.summary.key == "check.internal_error"
    assert router.summary.params == {"error": type(error).__name__}
    assert [d.key for d in router.details] == ["check.gateway.address_hidden"]
    assert router.data == {"private": False}
    assert ip not in router.summary
    assert [d for d in router.details if ip in d] == []
    assert ip not in repr(router)
    assert ip not in build_report(results, verdict)
    assert {r.status for k, r in results.items() if k != "gateway"} == {Status.OK}  # the run goes on
    assert verdict.side == Side.PC
    assert wholagged.run_cli() == 0
    assert ip not in capsys.readouterr().out


def test_crash_while_pinging_the_router_names_only_the_error_type(net):
    net.router_error = subprocess.TimeoutExpired(["ping", "-c", "1", ROUTER], 3)
    results, _ = run(net)
    router = results["gateway"]
    assert router.status == Status.SKIP
    assert router.summary.params == {"error": "TimeoutExpired"}
    assert [d.key for d in router.details] == ["check.gateway.address"]  # a private address is shown as usual
    assert router.data == {"private": True}


# --- The router in the verdict: where the trouble starts (WL-52) -----------------------------------------

HIDDEN_HOPS = {"cgnat": "100.64.0.1", "public": "203.0.113.7"}  # the provider's or a VPN's first hop: never shown
FIRST_HOPS = {"private": ROUTER, **HIDDEN_HOPS}
# The relays' quality problems (`_quality()`): the knobs that cause each, and its old explanation's params. The loss
# is 30 %: big enough to have shown in the router's 10 pings, so a clean router clears the home network of it (8c).
RELAY_PROBLEMS = {
    "lossy": ({"loss_every": 3}, {"loss": 30.0}),
    "high_ping": ({"relay_extra_ms": 140.0}, {"ms": "187 ms"}),
    "jittery": ({"relay_jitter_ms": 40.0}, {"jitter": "40 ms"}),
}
QUALITY_ADVICE = {  # the old verdict of each problem (rule 8d)
    "lossy": ["advice.use_cable", "advice.close_downloads_torrents", "advice.restart_router",
              "advice.report_if_loss_on_cable"],
    "high_ping": ["advice.nearest_region", "advice.network_hog", "advice.report_to_isp"],
    "jittery": ["advice.use_cable", "advice.close_downloads", "advice.restart_router"],
}
PAST_ROUTER_ADVICE = {  # rule 8c: a nearer region comes second only when the ping is what's wrong
    "lossy": ["advice.close_downloads_everywhere", "advice.wifi_try_cable", "advice.vpn_off", "advice.hotspot",
              "advice.report_to_isp"],
    "high_ping": ["advice.close_downloads_everywhere", "advice.nearest_region", "advice.wifi_try_cable",
                  "advice.vpn_off", "advice.hotspot", "advice.report_to_isp"],
    "jittery": ["advice.close_downloads_everywhere", "advice.wifi_try_cable", "advice.vpn_off", "advice.hotspot",
                "advice.report_to_isp"],
}
PC_STEPS = ["advice.steam_restart", "advice.verify_files", "advice.clear_launch_options", "advice.firewall_allow",
            "advice.vpn_off"]
# The PC verdicts (rules 11 and 12) start with the GC: it answering the Web API doesn't prove it lets players log in.
GC_FIRST = "advice.gc_steamstat_first"
PC_ADVICE = [GC_FIRST, *PC_STEPS]
ONE_LOST_REPLY = [*[ROUTER_MS] * 9, None]  # OK and not lossy, but 10 % loss: not proof of a clean home network


def _turn(net, *knobs):
    for one in knobs:
        for name, value in one.items():
            setattr(net, name, value)


def _keys(verdict):
    """The side, the headline and explanation keys, and the advice keys of a verdict."""
    return verdict.side, verdict.headline.key, verdict.explanation.key, [tip.key for tip in verdict.advice]


def _nested(text):
    """`text` and every value nested in its params, all the way down."""
    yield text
    for value in getattr(text, "params", {}).values():
        yield from _nested(value)


def _assert_verdict_hides(results, verdict, ip):
    # A CGNAT or public first hop narrows down the user's public address: no verdict text may carry it.
    texts = [text for top in (verdict.headline, verdict.explanation, *verdict.advice) for text in _nested(top)]
    assert [text for text in texts if ip in str(text)] == []
    assert [text for text in texts if ip in str(render(text))] == []  # nor when shown again
    assert [text for text in texts if isinstance(text, Msg) and ip in repr(text.params)] == []  # nor kept to re-render
    assert ip not in repr(verdict)
    assert ip not in build_report(results, verdict)


def _assert_problem(results, verdict, problem, params):
    """The new explanation carries the relays' problem whole: the old verdict's explanation, as a nested Msg."""
    told = verdict.explanation.params["problem"]
    assert list(verdict.explanation.params) == ["problem"]
    assert type(told) is Msg
    assert (told.key, told.params) == (f"verdict.{problem}.explanation", params)
    old = decide(_without_router(results))  # what the verdict says when the router can't tell (rule 8d)
    assert (old.side, old.headline.key) == (Side.YOU, f"verdict.{problem}.headline")
    assert (told.key, told.params) == (old.explanation.key, old.explanation.params)
    assert told in verdict.explanation  # shown inside the new explanation, not instead of it


# 1a-1c. No internet at all.


def test_no_internet_without_a_router_means_the_pc_is_not_connected(net):
    net.internet = False
    net.gateway = None  # no route through a router: unplugged, Wi-Fi off, or the PC's own PPPoE dial-up is down
    results, verdict = run(net)
    assert results["gateway"].data == {"no_gateway": True}
    assert results["internet"].status == Status.FAIL
    assert _keys(verdict) == (
        Side.YOU,
        "verdict.not_connected.headline",
        "verdict.not_connected.explanation",
        ["advice.check_connected", "advice.reconnect_dialup", "advice.vpn_off", "advice.router_power_cycle",
         "advice.call_isp"],
    )
    assert net.pinged == []


ROUTER_ANSWERS = {
    "clean": ({}, Status.OK),
    "one-lost-reply": ({"router_rtts": ONE_LOST_REPLY}, Status.OK),
    "high-ping": ({"router_extra_ms": 60.0}, Status.WARN),  # a slow or jumpy router still answers: it isn't down
    "jittery": ({"router_jitter_ms": 40.0}, Status.WARN),
}


@pytest.mark.parametrize(("knobs", "status"), ROUTER_ANSWERS.values(), ids=ROUTER_ANSWERS.keys())
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_no_internet_while_the_router_answers_is_the_providers_side(net, knobs, status, hop):
    net.internet = False
    net.gateway = FIRST_HOPS[hop]
    _turn(net, knobs)
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == status
    assert "lossy" not in router.data
    assert router.data["private"] is (hop == "private")
    explanation = "verdict.isp_down.explanation" if hop == "private" else "verdict.isp_down.explanation_first_hop"
    assert _keys(verdict) == (
        Side.ISP,
        "verdict.isp_down.headline",
        explanation,
        ["advice.router_power_cycle", "advice.vpn_proxy_off", "advice.call_isp"],
    )
    assert decide(_without_router(results)).headline.key == "verdict.no_internet.headline"  # no row: can't tell
    if hop != "private":
        _assert_verdict_hides(results, verdict, net.gateway)


ROUTER_CANT_TELL_OFFLINE = {
    "lossy": ({"router_loss_every": 4}, Status.WARN),  # the home network loses packets too: it may be the cause
    "silent": ({"router_ok": False}, Status.SKIP),
    "check-crashed": ({"router_error": RuntimeError("bug")}, Status.SKIP),
}


@pytest.mark.parametrize(("knobs", "status"), ROUTER_CANT_TELL_OFFLINE.values(), ids=ROUTER_CANT_TELL_OFFLINE.keys())
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_no_internet_with_a_silent_or_lossy_router_is_still_your_internet(net, knobs, status, hop):
    net.internet = False
    net.gateway = FIRST_HOPS[hop]
    _turn(net, knobs)
    results, verdict = run(net)
    assert results["gateway"].status == status
    assert _keys(verdict) == (
        Side.YOU,
        "verdict.no_internet.headline",
        "verdict.no_internet.explanation",
        ["advice.router_power_cycle", "advice.wifi_try_cable", "advice.call_isp"],
    )
    assert verdict == decide(_without_router(results))  # the old verdict, as without the row
    if hop != "private":
        _assert_verdict_hides(results, verdict, net.gateway)


# 2-7. The rules before the quality ones don't look at the router.

EARLIER_RULES = {
    "dns": (lambda net: setattr(net, "dns", False), Side.YOU, "dns"),
    "login-servers-lead-home": (lambda net: setattr(net, "local_hosts", set(CM_HOSTS)), Side.YOU, "dns"),
    "certificate": (lambda net: setattr(net, "cert_ok", False), Side.YOU, "cert"),
    "valve-503": (lambda net: net.http.update({checks.CM_LIST_URL: 503}), Side.VALVE, "valve"),
    "valve-unreachable": (lambda net: setattr(net, "tcp_ok", False), Side.UNCLEAR, "unreachable"),
    "login-servers-refused": (lambda net: setattr(net, "refused_hosts", set(CM_HOSTS[:-1])), Side.ISP, "partial"),
    "relays-silent": (lambda net: setattr(net, "relays_ok", False), Side.ISP, "routing"),
}


@pytest.mark.parametrize(("breaks", "side", "rule"), EARLIER_RULES.values(), ids=EARLIER_RULES.keys())
@pytest.mark.parametrize("flag", ROUTER_WARNINGS)
def test_rules_before_the_quality_ones_still_win_over_a_warning_router(net, breaks, side, rule, flag):
    breaks(net)
    _turn(net, ROUTER_WARNINGS[flag])
    results, verdict = run(net)
    assert results["gateway"].status == Status.WARN
    assert results["gateway"].data[flag] is True
    assert (verdict.side, verdict.headline.key) == (side, f"verdict.{rule}.headline")
    assert verdict == decide(_without_router(results))  # the router changes nothing here


# 8a-8d. The relays' quality is bad: the router tells where it starts.


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
@pytest.mark.parametrize("flag", ROUTER_WARNINGS)  # any warning of the router counts
def test_relay_trouble_with_a_warning_router_starts_in_the_home_network(net, problem, flag):
    knobs, params = RELAY_PROBLEMS[problem]
    _turn(net, knobs, ROUTER_WARNINGS[flag])
    results, verdict = run(net)
    router = results["gateway"]
    assert (router.status, router.data[flag], router.data["private"]) == (Status.WARN, True, True)
    assert results["relays"].data[problem] is True
    assert _keys(verdict) == (
        Side.YOU,
        "verdict.home_network.headline",
        "verdict.home_network.explanation",
        ["advice.wifi_try_cable", "advice.restart_router", "advice.close_downloads_torrents", "advice.vpn_off",
         "advice.report_if_same_on_cable"],
    )
    _assert_problem(results, verdict, problem, params)
    report_to_isp = verdict.advice[-1].params["report_to_isp"]
    assert (type(report_to_isp), report_to_isp.key) == (Msg, "advice.report_to_isp")


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
@pytest.mark.parametrize("flag", ROUTER_WARNINGS)
@pytest.mark.parametrize("hop", HIDDEN_HOPS)
def test_relay_trouble_with_a_warning_public_first_hop_is_the_providers_side(net, problem, flag, hop):
    knobs, params = RELAY_PROBLEMS[problem]
    net.gateway = HIDDEN_HOPS[hop]
    _turn(net, knobs, ROUTER_WARNINGS[flag])
    results, verdict = run(net)
    router = results["gateway"]
    assert (router.status, router.data[flag], router.data["private"]) == (Status.WARN, True, False)
    assert results["relays"].data[problem] is True
    assert _keys(verdict) == (
        Side.ISP,
        "verdict.first_hop.headline",
        "verdict.first_hop.explanation",
        ["advice.close_downloads_everywhere", "advice.vpn_off", "advice.check_cable", "advice.hotspot",
         "advice.report_to_isp"],
    )
    _assert_problem(results, verdict, problem, params)
    _assert_verdict_hides(results, verdict, net.gateway)


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_relay_trouble_past_a_clean_router_is_the_providers_side(net, problem, hop):
    knobs, params = RELAY_PROBLEMS[problem]
    net.gateway = FIRST_HOPS[hop]
    _turn(net, knobs)
    results, verdict = run(net)
    router = results["gateway"]
    assert (router.status, router.data["loss"], router.data["private"]) == (Status.OK, 0.0, hop == "private")
    assert results["relays"].data[problem] is True
    explanation = "verdict.past_router.explanation" if hop == "private" else "verdict.past_router.explanation_first_hop"
    assert _keys(verdict) == (Side.ISP, "verdict.past_router.headline", explanation, PAST_ROUTER_ADVICE[problem])
    _assert_problem(results, verdict, problem, params)
    if hop != "private":
        _assert_verdict_hides(results, verdict, net.gateway)


@pytest.mark.parametrize(
    ("rtts", "rule"),
    [
        pytest.param([ROUTER_MS] * checks.GATEWAY_PINGS, "past_router", id="every-reply-back"),
        pytest.param(ONE_LOST_REPLY, "lossy", id="last-reply-lost"),
        pytest.param([None, *[ROUTER_MS] * 9], "lossy", id="first-reply-lost"),
    ],
)
def test_only_a_router_with_every_reply_back_clears_the_home_network(net, rtts, rule):
    # 10 pings can hide a few percent of Wi-Fi loss: one lost reply isn't packet loss yet (OK), nor proof of none.
    net.loss_every = 3  # 30 % at the relays: big enough to have shown at the router (see the test below)
    net.router_rtts = rtts
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.OK
    assert "lossy" not in router.data
    assert router.data["loss"] == (0.0 if rule == "past_router" else 10.0)
    assert verdict.headline.key == f"verdict.{rule}.headline"
    assert verdict.side == (Side.ISP if rule == "past_router" else Side.YOU)


@pytest.mark.parametrize(
    ("loss_every", "loss", "rule"),
    [
        pytest.param(4, 20.0, "lossy", id="20%-can-miss-10-router-pings"),  # 0.8 ** 10 = 11 %: can't tell (8d)
        pytest.param(3, 30.0, "past_router", id="30%"),  # 0.7 ** 10 = 3 %: the router would have shown it (8c)
        pytest.param(2, 50.0, "past_router", id="50%"),
    ],
)
def test_relay_loss_past_a_clean_router_must_be_big_enough_to_have_shown_there(net, loss_every, loss, rule):
    net.loss_every = loss_every
    results, verdict = run(net)
    router = results["gateway"]
    assert (router.status, router.data["loss"]) == (Status.OK, 0.0)
    assert results["relays"].data["lossy"] is True
    assert results["relays"].data["loss"] == loss
    if rule == "lossy":
        assert _keys(verdict) == (
            Side.YOU, "verdict.lossy.headline", "verdict.lossy.explanation", QUALITY_ADVICE["lossy"]
        )
        assert verdict == decide(_without_router(results))  # the old verdict, as without the row
    else:
        assert _keys(verdict) == (
            Side.ISP, "verdict.past_router.headline", "verdict.past_router.explanation", PAST_ROUTER_ADVICE["lossy"]
        )
        _assert_problem(results, verdict, "lossy", {"loss": loss})


def test_small_relay_loss_with_a_lossy_router_still_starts_at_home(net):
    # The size of the loss matters only for clearing the home network: a router that warns points there at any loss.
    net.loss_every = 4  # 20 %
    net.router_loss_every = 4
    results, verdict = run(net)
    assert results["relays"].data["loss"] == 20.0
    assert results["gateway"].data["lossy"] is True
    assert _keys(verdict)[:3] == (Side.YOU, "verdict.home_network.headline", "verdict.home_network.explanation")
    _assert_problem(results, verdict, "lossy", {"loss": 20.0})


ROUTER_CANT_TELL = {
    "one-lost-reply": ({"router_rtts": ONE_LOST_REPLY}, Status.OK),
    "no-router": ({"gateway": None}, Status.SKIP),
    "silent": ({"router_ok": False}, Status.SKIP),
    "check-crashed": ({"router_error": RuntimeError("bug")}, Status.SKIP),
}


@pytest.mark.parametrize(("knobs", "status"), ROUTER_CANT_TELL.values(), ids=ROUTER_CANT_TELL.keys())
@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
def test_relay_trouble_with_a_router_that_cant_tell_keeps_the_old_verdict(net, knobs, status, problem):
    relay_knobs, params = RELAY_PROBLEMS[problem]
    _turn(net, relay_knobs, knobs)
    results, verdict = run(net)
    assert results["gateway"].status == status
    assert _keys(verdict) == (
        Side.YOU, f"verdict.{problem}.headline", f"verdict.{problem}.explanation", QUALITY_ADVICE[problem]
    )
    assert verdict.explanation.params == params
    assert verdict == decide(_without_router(results))  # the same verdict as without the row


# 10. No network rule above matched, but Valve is switching the GC to another version (WL-145): its deployed version
# differs from the one running, and while it restarts Dota can hang on "Logging in".

# Restarting Steam stays as the step after waiting: the version switch's meaning isn't confirmed live yet.
GC_UPDATING_ADVICE = ["advice.gc_update_wait", "advice.valve_recovers", "advice.steamstat", "advice.steam_restart"]
GC_UPDATING_VERDICT = (Side.VALVE, "verdict.gc_updating.headline", "verdict.gc_updating.explanation", GC_UPDATING_ADVICE)


def _gc_versions(net, **versions):
    """The GC answers the Web API with these `active_version` / `deploy_version`; one left out is missing."""
    net.http[DOTA2.gc_version_url] = {"result": {"success": True, **versions}}


def _gc_updating(net):
    _gc_versions(net, active_version=7001, deploy_version=7002)


GC_SWITCHES = {  # (active, deploy, the two numbers the summary shows)
    "ints": (7001, 7002, (7001, 7002)),
    "numeric-strings": ("7001", "7002", (7001, 7002)),
    "int-and-string": (7001, "7002", (7001, 7002)),
    "older-deploy": (7002, 7001, (7002, 7001)),  # going back to an older version is a switch too
    "leading-zero": ("07001", 7002, (7001, 7002)),
    "longest": ("9" * checks.GC_VERSION_MAX_CHARS, 1, (int("9" * checks.GC_VERSION_MAX_CHARS), 1)),
}


@pytest.mark.parametrize(("active", "deploy", "shown"), GC_SWITCHES.values(), ids=GC_SWITCHES.keys())
def test_gc_switching_to_another_version_is_valves_side(net, active, deploy, shown):
    _gc_versions(net, active_version=active, deploy_version=deploy)
    results, verdict = run(net)
    gc = results["dota_gc"]
    assert gc.status == Status.WARN
    assert gc.data == {"gc_updating": True}
    assert gc.summary.key == "check.dota_gc.updating"
    assert gc.summary.params == {"ms": "120 ms", "active": shown[0], "deploy": shown[1]}
    assert [type(gc.summary.params[name]) for name in ("active", "deploy")] == [int, int]  # parsed, not Valve's text
    assert [d.key for d in gc.details] == ["check.dota_gc.note"]
    assert gc.latency_ms == 120.0
    assert {r.status for k, r in results.items() if k != "dota_gc"} == {Status.OK}
    assert _keys(verdict) == GC_UPDATING_VERDICT
    assert verdict.headline.params == {"game": "Dota"}  # our own words only, nothing of Valve's
    assert verdict.explanation.params == {"game": "Dota", "login": "Logging in…"}
    steamstat = verdict.advice[2]
    assert (type(steamstat), steamstat.params) == (Msg, {"game": "Dota"})  # the steamstat.us phrase itself is a tip


GC_SAME_VERSION = {
    "ints": (7001, 7001),
    "numeric-strings": ("7001", "7001"),
    "string-and-int": ("7001", 7001),
    "leading-zero": (7001, "07001"),  # the same number
}


@pytest.mark.parametrize(("active", "deploy"), GC_SAME_VERSION.values(), ids=GC_SAME_VERSION.keys())
def test_gc_running_its_deployed_version_is_ok(net, active, deploy):
    _gc_versions(net, active_version=active, deploy_version=deploy)
    results, verdict = run(net)
    gc = results["dota_gc"]
    assert gc.status == Status.OK
    assert gc.data == {}
    assert gc.summary.key == "check.dota_gc.ok_version"
    assert gc.summary.params == {"game": "Dota", "ms": "120 ms", "version": "7001"}
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)


MISSING = object()  # the version left out of Valve's answer
# Each would differ from 7001 if it were read as a number: only two real versions may say "switching".
ODD_GC_VERSIONS = {
    "missing": MISSING,
    "null": None,
    "bool": True,
    "zero": 0,
    "zero-string": "0",
    "empty-string": "",
    "negative": -7002,
    "float": 7002.0,
    "list": [7002],
    "dict": {"v": 7002},
    "superscript-digit": "²",  # "²".isdigit() is true, but int("²") raises
    "arabic-indic-digits": "٧٠٠٢",
    "letters": "7002a",
    "spaces": " 7002 ",
    "21-digit-string": "1" * (checks.GC_VERSION_MAX_CHARS + 1),
    "21-digit-int": 10**checks.GC_VERSION_MAX_CHARS,
}


@pytest.mark.parametrize("odd", ODD_GC_VERSIONS.values(), ids=ODD_GC_VERSIONS.keys())
@pytest.mark.parametrize("which", ["active_version", "deploy_version"])
def test_gc_with_an_odd_or_missing_version_keeps_the_ok_path(net, odd, which):
    versions = {"active_version": 7001, "deploy_version": 7001}
    if odd is MISSING:
        del versions[which]
    else:
        versions[which] = odd
    _gc_versions(net, **versions)
    results, verdict = run(net)
    gc = results["dota_gc"]
    assert gc.status == Status.OK
    assert gc.data == {}  # no gc_updating
    assert gc.summary.key in ("check.dota_gc.ok", "check.dota_gc.ok_version")
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)


ROUTER_STATES = {**{name: knobs for name, (knobs, _) in ROUTER_CANT_TELL.items()}, "clean": {}, **ROUTER_WARNINGS}


@pytest.mark.parametrize("knobs", ROUTER_STATES.values(), ids=ROUTER_STATES.keys())
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_gc_update_is_valves_side_whatever_the_router_says(net, knobs, hop):
    # Not router_uneven (rule 11) under a warning router: nothing past it suffered, and the GC is switching. A warning
    # home router adds rule 11's Wi-Fi tip; the verdict's texts never call the network fine (WL-145 review).
    net.gateway = FIRST_HOPS[hop]
    _turn(net, knobs)
    _gc_updating(net)
    results, verdict = run(net)
    assert results["dota_gc"].data == {"gc_updating": True}
    assert {r.status for k, r in results.items() if k not in ("gateway", "dota_gc")} == {Status.OK}
    wifi = hop == "private" and results["gateway"].status == Status.WARN
    assert _keys(verdict) == (*GC_UPDATING_VERDICT[:3], [*GC_UPDATING_ADVICE, *(["advice.wifi_try_cable"] * wifi)])
    if not wifi:
        assert verdict == decide(_without_router(results))  # otherwise the router changes nothing here
    if hop != "private" and net.gateway:
        _assert_verdict_hides(results, verdict, net.gateway)


GC_UPDATE_RELAYS_UNCHECKED = {
    "icmp-blocked": (lambda net: _turn(net, {"relays_ok": False, "control_ok": False}), "advice.relays_icmp_blocked"),
    "relay-list-empty": (lambda net: net.http.update({DOTA2.relays_url: {"pops": {}}}), "advice.relays_unchecked"),
}


@pytest.mark.parametrize(("breaks", "note"), GC_UPDATE_RELAYS_UNCHECKED.values(), ids=GC_UPDATE_RELAYS_UNCHECKED.keys())
def test_gc_update_with_unmeasured_relays_says_what_wasnt_checked(net, breaks, note):
    # The Valve verdict mustn't hide that the relays' packet loss is unknown (WL-145 audit).
    breaks(net)
    _gc_updating(net)
    results, verdict = run(net)
    assert results["relays"].status == Status.SKIP
    assert _keys(verdict) == (*GC_UPDATING_VERDICT[:3], [*GC_UPDATING_ADVICE, note])


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
def test_relays_quality_wins_over_a_gc_update(net, problem):
    knobs, params = RELAY_PROBLEMS[problem]
    _turn(net, knobs, {"router_ok": False})  # rule 8d: the relays' own verdict
    _gc_updating(net)
    results, verdict = run(net)
    assert results["dota_gc"].data == {"gc_updating": True}  # both facts are in: the network's is direct evidence
    assert results["relays"].data[problem] is True
    assert _keys(verdict) == (
        Side.YOU, f"verdict.{problem}.headline", f"verdict.{problem}.explanation", QUALITY_ADVICE[problem]
    )
    assert verdict.explanation.params == params


# The GC shares api.steampowered.com with the Steam API: a dead DNS, a bad certificate or no TCP at all leave it
# unchecked too. These rules can meet a GC that answers with two versions.
RULES_BEFORE_A_GC_ANSWER = {
    "steam-name-unresolved": (lambda net: setattr(net, "unresolved", {"steamcommunity.com"}), Side.YOU, "dns"),
    "valve-503": EARLIER_RULES["valve-503"],
    "login-servers-refused": EARLIER_RULES["login-servers-refused"],
    "relays-silent": EARLIER_RULES["relays-silent"],
    "past-router": (lambda net: setattr(net, "loss_every", 3), Side.ISP, "past_router"),
    "home-network": (lambda net: _turn(net, {"loss_every": 4, "router_loss_every": 4}), Side.YOU, "home_network"),
}


@pytest.mark.parametrize(("breaks", "side", "rule"), RULES_BEFORE_A_GC_ANSWER.values(),
                         ids=RULES_BEFORE_A_GC_ANSWER.keys())
def test_network_rules_before_it_win_over_a_gc_update(net, breaks, side, rule):
    breaks(net)
    _gc_updating(net)
    results, verdict = run(net)
    assert results["dota_gc"].data == {"gc_updating": True}
    assert (verdict.side, verdict.headline.key) == (side, f"verdict.{rule}.headline")


@pytest.mark.parametrize("knobs", [{"router_ok": False}, {}], ids=["silent-router", "router-answers"])
def test_no_internet_is_not_blamed_on_a_gc_update(net, knobs):
    _gc_updating(net)
    _turn(net, {"internet": False}, knobs)
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.SKIP  # never asked
    assert results["dota_gc"].data == {}
    rule = "isp_down" if net.router_ok else "no_internet"
    assert (verdict.side, verdict.headline.key) == (Side.ISP if net.router_ok else Side.YOU, f"verdict.{rule}.headline")


def _updating_gc_row(net):
    """A `dota_gc` row that says the GC is switching versions, made on its own; FakeNet's GC answer stays as it was."""
    answer = net.http[DOTA2.gc_version_url]
    _gc_updating(net)
    row = checks.check_dota_gc(checks.Context())
    net.http[DOTA2.gc_version_url] = answer
    assert (row.status, row.data) == (Status.WARN, {"gc_updating": True})
    return row


EVERY_RULE_BEFORE_IT = {
    "not-connected": (lambda net: _turn(net, {"internet": False, "gateway": None}), Side.YOU, "not_connected"),
    "isp-down": (lambda net: setattr(net, "internet", False), Side.ISP, "isp_down"),
    "no-internet": (lambda net: _turn(net, {"internet": False, "router_ok": False}), Side.YOU, "no_internet"),
    **EARLIER_RULES,
    "home-network": RULES_BEFORE_A_GC_ANSWER["home-network"],
    "first-hop": (lambda net: _turn(net, {"relay_jitter_ms": 40.0, "router_loss_every": 4, "gateway": "203.0.113.7"}),
                  Side.ISP, "first_hop"),
    "past-router": RULES_BEFORE_A_GC_ANSWER["past-router"],
    **{problem: (lambda net, knobs=knobs: _turn(net, knobs, {"router_ok": False}), Side.YOU, problem)
       for problem, (knobs, _) in RELAY_PROBLEMS.items()},
}


@pytest.mark.parametrize(("breaks", "side", "rule"), EVERY_RULE_BEFORE_IT.values(), ids=EVERY_RULE_BEFORE_IT.keys())
def test_every_rule_before_the_gc_update_wins_over_it(net, breaks, side, rule):
    # Rules 1-8 against a GC row that says "switching", even where FakeNet's GC couldn't have answered. (Rule 9, an
    # outdated Dota, comes before the switch, so it is tested on its own below.)
    updating = _updating_gc_row(net)
    breaks(net)
    results = run_checks()
    verdict = decide({**results, "dota_gc": updating})
    assert (verdict.side, verdict.headline.key) == (side, f"verdict.{rule}.headline")
    assert verdict == decide(results)  # the GC row changes nothing here


# 9. No network rule above matched, but the Dota installed on this PC is older than the GC accepts (WL-155): the GC
# refuses the login, and Dota hangs on "Logging in" until Steam updates it. The version comes from Steam's files, which
# any local user may edit, so it is a hint: every network rule wins over it, and Valve's answers are never trusted to
# accuse. FakeNet's PC has Dota 7001 installed, and the fake GC accepts 7001. (The tests sit after rule 10's, whose
# helpers they share.)

CLIENT_ADVICE = ["advice.client_update", "advice.verify_files", GC_FIRST]  # steamstat.us: the hint may be wrong
CLIENT_OUTDATED_VERDICT = (
    Side.CLIENT, "verdict.client_outdated.headline", "verdict.client_outdated.explanation", CLIENT_ADVICE
)


def _client(net, installed, minimum=7001):
    """The Dota installed on the PC, and the oldest one Valve's GC accepts."""
    net.clients["dota2"] = installed
    net.http[DOTA2.gc_client_url] = {"result": {"success": True, "min_allowed_version": minimum,
                                                 "active_version": minimum}}


def _outdated_gc_row(net):
    """A `dota_gc` row that says "outdated", made on its own; FakeNet's PC and GC stay as they were."""
    installed, answer = net.clients["dota2"], net.http[DOTA2.gc_client_url]
    _client(net, 7000)
    row = checks.check_dota_gc(checks.Context())
    net.clients["dota2"], net.http[DOTA2.gc_client_url] = installed, answer
    assert (row.status, row.data) == (Status.WARN, {"client_outdated": True})
    return row


def test_a_dota_older_than_the_gc_accepts_is_the_pcs_side(net):
    _client(net, 7000)
    results, verdict = run(net)
    gc = results["dota_gc"]
    assert gc.status == Status.WARN
    assert gc.data == {"client_outdated": True}
    assert gc.summary.key == "check.dota_gc.client_outdated"
    assert gc.summary.params == {"game": "Dota", "local": 7000, "minimum": 7001}  # numbers, never Valve's or the file's text
    assert [d.key for d in gc.details] == ["check.dota_gc.note"]
    assert gc.latency_ms == 120.0
    assert {r.status for k, r in results.items() if k != "dota_gc"} == {Status.OK}
    assert _keys(verdict) == CLIENT_OUTDATED_VERDICT
    assert verdict.headline.params == verdict.explanation.params == {"game": "Dota"}
    assert verdict.advice[0].params == {"game": "Dota"}  # restart Steam: no steamstat phrase nested, it isn't about Valve's side
    _assert_gc_tip_nests_steamstat(verdict.advice[2])  # the last step: steamstat.us, as a nested phrase


@pytest.mark.parametrize("installed", [7001, 7002, 999_999_999], ids=["the same", "newer", "a beta far ahead"])
def test_a_dota_as_new_as_the_gc_wants_is_fine(net, installed):
    _client(net, installed)
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.OK
    assert results["dota_gc"].data == {}
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)


def test_without_a_dota_to_compare_valve_is_not_asked_for_the_oldest_version(net):
    net.clients["dota2"] = None  # no Dota installed, or its files can't be read
    results, verdict = run(net)
    assert DOTA2.gc_client_url not in net.requested  # a needless request otherwise
    assert DOTA2.gc_version_url in net.requested
    assert results["dota_gc"].status == Status.OK
    assert results["dota_gc"].data == {}
    assert verdict.headline.key == "verdict.pc.headline"


def test_with_a_dota_both_of_valves_answers_are_asked_for(net):
    run(net)
    assert {DOTA2.gc_version_url, DOTA2.gc_client_url} <= set(net.requested)


ODD_MINIMUMS = {
    **{name: odd for name, odd in ODD_GC_VERSIONS.items() if odd is not MISSING},
    "missing": MISSING,
    "ten-digits": 10**9,  # a version has at most the digits the file's can have (nine)
    "21-digits": 10**20,
}


@pytest.mark.parametrize("odd", ODD_MINIMUMS.values(), ids=ODD_MINIMUMS.keys())
def test_an_odd_oldest_version_from_valve_accuses_nobody(net, odd):
    result = {"success": True, "active_version": 7001}
    if odd is not MISSING:
        result["min_allowed_version"] = odd
    net.clients["dota2"] = 7000
    net.http[DOTA2.gc_client_url] = {"result": result}
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.OK
    assert results["dota_gc"].data == {}
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)


def test_the_largest_oldest_version_still_counts(net):
    _client(net, 7000, minimum=999_999_999)
    assert run(net)[0]["dota_gc"].data == {"client_outdated": True}


BAD_CLIENT_ANSWERS = {
    "not-found": 404,
    "server-error": 503,
    "network-error": checks.HttpFailure("timed out"),
    "a-list": [],
    "a-string": "min_allowed_version",
    "no-result": {},
    "result-is-a-list": {"result": [7001]},
    "unsuccessful": {"result": {"success": False, "min_allowed_version": 7001}},
    "success-is-a-string": {"result": {"success": "true", "min_allowed_version": 7001}},
    "no-success": {"result": {"min_allowed_version": 7001}},
    "a-crash-in-the-request": RuntimeError("a bug"),  # the hint never costs the GC check its own answer
}


@pytest.mark.parametrize("answer", BAD_CLIENT_ANSWERS.values(), ids=BAD_CLIENT_ANSWERS.keys())
def test_a_failed_or_odd_answer_to_the_client_version_request_changes_nothing(net, answer):
    net.clients["dota2"] = 7000
    net.http[DOTA2.gc_client_url] = answer
    results, verdict = run(net)
    assert DOTA2.gc_client_url in net.requested
    assert results["dota_gc"].status == Status.OK
    assert results["dota_gc"].data == {}
    assert results["dota_gc"].summary.key == "check.dota_gc.ok_version"
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)


@pytest.mark.parametrize("answer", [503, {"result": {"success": False}}, {"result": {}}, 404, {"nope": 1}],
                         ids=["server-error", "success-false", "no-success", "not-found", "no-result"])
def test_the_gc_not_answering_is_what_the_row_says_whatever_the_dota_version(net, answer):
    net.clients["dota2"] = 7000  # outdated, but the GC itself didn't answer: nothing to compare, nothing to claim
    net.http[DOTA2.gc_version_url] = answer
    gc = run(net)[0]["dota_gc"]
    assert gc.status in (Status.FAIL, Status.SKIP)
    assert "client_outdated" not in gc.data


def test_an_outdated_dota_comes_before_the_gc_switching_versions(net):
    _gc_updating(net)
    _client(net, 7000)
    results, verdict = run(net)
    gc = results["dota_gc"]
    assert gc.data == {"client_outdated": True, "gc_updating": True}  # both facts are in
    assert gc.status == Status.WARN
    assert gc.summary.key == "check.dota_gc.client_outdated"  # the row tells the step that surely helps
    assert _keys(verdict) == CLIENT_OUTDATED_VERDICT


@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_an_outdated_dota_with_a_warning_router_adds_the_wifi_tip_only_for_a_home_router(net, hop):
    net.gateway = FIRST_HOPS[hop]
    net.router_loss_every = 4
    _client(net, 7000)
    results, verdict = run(net)
    assert results["gateway"].status == Status.WARN
    cable = ["advice.wifi_try_cable"] if hop == "private" else []
    assert _keys(verdict) == (*CLIENT_OUTDATED_VERDICT[:3], [*CLIENT_ADVICE, *cable])
    if hop != "private":
        _assert_verdict_hides(results, verdict, net.gateway)


@pytest.mark.parametrize(("breaks", "note"), GC_UPDATE_RELAYS_UNCHECKED.values(), ids=GC_UPDATE_RELAYS_UNCHECKED.keys())
def test_an_outdated_dota_with_unmeasured_relays_says_what_wasnt_checked(net, breaks, note):
    breaks(net)
    _client(net, 7000)
    results, verdict = run(net)
    assert results["relays"].status == Status.SKIP
    assert _keys(verdict) == (*CLIENT_OUTDATED_VERDICT[:3], [*CLIENT_ADVICE, note])


@pytest.mark.parametrize(("breaks", "side", "rule"), EVERY_RULE_BEFORE_IT.values(), ids=EVERY_RULE_BEFORE_IT.keys())
def test_every_network_rule_wins_over_an_outdated_dota(net, breaks, side, rule):
    # Rules 1-8: direct evidence. The row says "outdated" even where FakeNet's GC couldn't have answered.
    outdated = _outdated_gc_row(net)
    breaks(net)
    results = run_checks()
    verdict = decide({**results, "dota_gc": outdated})
    assert (verdict.side, verdict.headline.key) == (side, f"verdict.{rule}.headline")
    assert verdict == decide(results)  # the GC row changes nothing here


@pytest.mark.parametrize("knobs", [{"internet": False}, {"internet": False, "router_ok": False}],
                         ids=["router-answers", "router-silent"])
def test_no_internet_never_asks_for_the_dota_version(net, knobs):
    _turn(net, knobs)
    _client(net, 7000)
    results, _ = run(net)
    assert results["dota_gc"].status == Status.SKIP  # the run stops at the internet check
    assert results["dota_gc"].data == {}
    assert DOTA2.gc_client_url not in net.requested


def test_the_report_names_both_versions_and_nothing_about_the_files(net):
    _client(net, 7000)
    results, verdict = run(net)
    report = build_report(results, verdict)
    assert str(render(results["dota_gc"].summary)) in report
    assert "7000" in report and "7001" in report
    assert "steam.inf" not in report and "appmanifest" not in report and "libraryfolders" not in report


# The read of Steam's files is bounded: a library on a dead network mount can block it for minutes.


@pytest.fixture
def reads(monkeypatch):
    """`game_install.client_version()` replaced by a function that waits for `release`; the calls are listed."""
    state = types.SimpleNamespace(release=threading.Event(), calls=[], answer=7001)

    def client_version(game, roots=None):
        state.calls.append(threading.current_thread())
        state.release.wait(5)
        return state.answer

    monkeypatch.setattr(checks.game_install, "client_version", client_version)
    monkeypatch.setattr(checks, "CLIENT_READ_DEADLINE_S", 0.05)
    checks._last_client_read.clear()
    yield state
    state.release.set()  # a failed assert must not leave a thread stuck for the next test
    for thread in list(checks._last_client_read):
        thread.join(5)
    checks._last_client_read.clear()


def test_the_read_runs_in_a_daemon_thread_of_its_own_and_gives_its_answer(reads, monkeypatch):
    reads.release.set()
    monkeypatch.setattr(checks, "CLIENT_READ_DEADLINE_S", 5.0)  # a slow machine still gets its answer
    assert checks.start_client_read(DOTA2)() == 7001
    (thread,) = reads.calls
    assert thread is not threading.current_thread()
    assert thread.daemon  # a read stuck on a dead mount never keeps the program from exiting
    assert thread.name == "client-read"


def test_a_stuck_read_gives_no_answer_at_the_deadline(reads):
    started = time.monotonic()
    assert checks.start_client_read(DOTA2)() is None
    assert time.monotonic() - started < 2  # the 5 s the read waits are not waited for


def test_waiting_again_after_the_deadline_does_not_wait_again(reads, monkeypatch):
    monkeypatch.setattr(checks, "CLIENT_READ_DEADLINE_S", 0.5)
    wait = checks.start_client_read(DOTA2)
    time.sleep(0.6)  # past the deadline, the read still stuck
    started = time.monotonic()
    assert wait() is None
    assert time.monotonic() - started < 0.3  # the deadline counts from the start: a fresh one would take 0.5 s


def test_while_a_read_is_stuck_no_second_one_starts(reads, monkeypatch):
    assert checks.start_client_read(DOTA2)() is None
    assert checks.start_client_read(DOTA2)() is None  # same dead mount: no pile of threads, no wait
    assert len(reads.calls) == 1
    reads.release.set()
    checks._last_client_read[0].join(5)
    monkeypatch.setattr(checks, "CLIENT_READ_DEADLINE_S", 5.0)
    assert checks.start_client_read(DOTA2)() == 7001  # the mount came back: the next run reads again
    assert len(reads.calls) == 2


def test_a_stuck_read_leaves_the_row_ok_and_skips_the_request_to_valve(net, reads):
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.OK
    assert results["dota_gc"].data == {}
    assert DOTA2.gc_client_url not in net.requested  # nothing to compare with
    assert verdict.headline.key == "verdict.pc.headline"


def test_a_thread_that_cannot_start_loses_only_the_hint(net, reads, monkeypatch):
    class Refusing(threading.Thread):
        def start(self):  # the OS has no thread to give the read; the other threads (the pool's) start as usual
            if self.name == "client-read":
                raise RuntimeError("can't start new thread")
            super().start()

    monkeypatch.setattr(threading, "Thread", Refusing)
    results, verdict = run(net)
    assert results["dota_gc"].status == Status.OK
    assert results["dota_gc"].data == {}
    assert checks._last_client_read == [] and reads.calls == []
    assert DOTA2.gc_client_url not in net.requested  # nothing to compare with
    assert verdict.headline.key == "verdict.pc.headline"


def test_the_second_request_never_makes_the_check_slower_than_the_old_single_one(net):
    run(net)
    assert net.timeouts[DOTA2.gc_version_url] == checks.HTTP_TIMEOUT_S
    assert net.timeouts[DOTA2.gc_client_url] == checks.CLIENT_REQUEST_TIMEOUT_S
    # The read may use up its deadline before this request starts: together they stay within the old timeout.
    assert checks.CLIENT_READ_DEADLINE_S + checks.CLIENT_REQUEST_TIMEOUT_S <= checks.HTTP_TIMEOUT_S


def test_the_read_and_the_two_requests_run_beside_each_other_not_one_after_another(net, monkeypatch):
    # No timing: each part can only finish once the others have started, so run in turn (or with the read awaited
    # before the requests) the check would wait for nothing, the barrier would break, and the row would be wrong.
    server_asked = threading.Event()
    both_asked = threading.Barrier(2, timeout=5)
    ask = checks.http_get_json  # FakeNet's

    def asked(url, timeout=0):
        if url == DOTA2.gc_version_url:
            server_asked.set()
        if url in (DOTA2.gc_version_url, DOTA2.gc_client_url):
            both_asked.wait()  # BrokenBarrierError when the other request never comes
        return ask(url, timeout)

    def read(game, roots=None):
        assert server_asked.wait(5)  # the read ends only after the first request began
        return 7000

    monkeypatch.setattr(checks, "http_get_json", asked)
    monkeypatch.setattr(checks.game_install, "client_version", read)
    results = run_checks()
    assert results["dota_gc"].data == {"client_outdated": True}
    assert results["dota_gc"].status == Status.WARN


# 11 and 12. Everything past the router answers, and the GC runs the version it deployed.


@pytest.mark.parametrize("flag", ROUTER_WARNINGS)
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_warning_router_with_everything_else_fine_is_named_on_its_own_side(net, flag, hop):
    net.gateway = FIRST_HOPS[hop]
    _turn(net, ROUTER_WARNINGS[flag])
    results, verdict = run(net)
    assert results["gateway"].status == Status.WARN
    assert {r.status for k, r in results.items() if k != "gateway"} == {Status.OK}
    if hop == "private":
        assert _keys(verdict) == (
            Side.ROUTER,
            "verdict.router_uneven.headline",
            "verdict.router_uneven.explanation",
            ["advice.wifi_try_cable", *PC_ADVICE],
        )
    else:
        assert _keys(verdict) == (
            Side.ROUTER,
            "verdict.router_uneven.headline_first_hop",
            "verdict.router_uneven.explanation_first_hop",
            PC_ADVICE,  # a cable to the provider's own equipment is not the user's Wi-Fi
        )
        _assert_verdict_hides(results, verdict, net.gateway)
    # Without the router row nothing is left to name: the all-fine verdict, on the side that says the network is fine.
    without = decide(_without_router(results))
    assert (without.side, without.headline.key) == (Side.PC, "verdict.pc.headline")


GC_404 = {DOTA2.gc_version_url: 404}
NO_RELAY_LIST = {DOTA2.relays_url: {"pops": {}}}
# What wasn't checked: the GC note that always comes first (after the Wi-Fi tip), and a relays' note at the end.
PC_EXTRAS = {
    "icmp-blocked": (lambda net: _turn(net, {"relays_ok": False, "control_ok": False}), GC_FIRST,
                     ["advice.relays_icmp_blocked"]),
    "relay-list-empty": (lambda net: net.http.update(NO_RELAY_LIST), GC_FIRST, ["advice.relays_unchecked"]),
    "gc-unchecked": (lambda net: net.http.update(GC_404), "advice.gc_unchecked", []),
    "gc-and-relays-unchecked": (lambda net: net.http.update(GC_404 | NO_RELAY_LIST), "advice.gc_unchecked",
                                ["advice.relays_unchecked"]),
}


def _assert_gc_tip_nests_steamstat(tip):
    """The GC note carries the steamstat.us phrase whole, as a nested Msg, so a language switch shows it again."""
    assert type(tip) is Msg
    assert list(tip.params) == ["steamstat"]
    steamstat = tip.params["steamstat"]
    assert (type(steamstat), steamstat.key, steamstat.params) == (Msg, "advice.steamstat", {"game": "Dota"})
    assert steamstat in tip


@pytest.mark.parametrize(("breaks", "gc", "last"), PC_EXTRAS.values(), ids=PC_EXTRAS.keys())
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_warning_router_keeps_the_pc_advice_for_what_wasnt_checked(net, breaks, gc, last, hop):
    net.gateway = FIRST_HOPS[hop]
    net.router_loss_every = 4
    breaks(net)
    results, verdict = run(net)
    assert results["gateway"].data["lossy"] is True
    private = hop == "private"
    assert verdict.side == Side.ROUTER
    assert verdict.headline.key == ("verdict.router_uneven.headline" if private
                                    else "verdict.router_uneven.headline_first_hop")
    cable = ["advice.wifi_try_cable"] if private else []
    assert [tip.key for tip in verdict.advice] == [*cable, gc, *PC_STEPS, *last]
    _assert_gc_tip_nests_steamstat(verdict.advice[len(cable)])
    if not private:
        _assert_verdict_hides(results, verdict, net.gateway)


@pytest.mark.parametrize(("breaks", "gc", "last"), PC_EXTRAS.values(), ids=PC_EXTRAS.keys())
def test_pc_verdict_starts_with_the_gc_note_and_ends_with_what_wasnt_checked(net, breaks, gc, last):
    breaks(net)
    results, verdict = run(net)
    assert results["gateway"].status == Status.OK
    assert (verdict.side, verdict.headline.key) == (Side.PC, "verdict.pc.headline")
    assert [tip.key for tip in verdict.advice] == [gc, *PC_STEPS, *last]
    _assert_gc_tip_nests_steamstat(verdict.advice[0])


@pytest.mark.parametrize("knobs", [{}, {"router_rtts": ONE_LOST_REPLY}], ids=["clean", "one-lost-reply"])
def test_router_without_a_warning_and_everything_fine_is_the_old_pc_verdict(net, knobs):
    _turn(net, knobs)
    results, verdict = run(net)
    assert results["gateway"].status == Status.OK
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)
    assert verdict == decide(_without_router(results))


def test_all_green_still_sends_the_player_to_steamstat_first(net):
    # WL-145: Dota hung on "Logging in" while every row was green. The GC answering the Web API doesn't prove it lets
    # players log in, so the PC verdict's first tip is the GC's line on steamstat.us, before the PC's own steps.
    results, verdict = run(net)
    assert {r.status for r in results.values()} == {Status.OK}
    assert results["dota_gc"].data == {}  # the GC runs the version it deployed
    assert verdict.side == Side.PC
    assert [tip.key for tip in verdict.advice] == [GC_FIRST, *PC_STEPS]
    _assert_gc_tip_nests_steamstat(verdict.advice[0])


# -- What Dota shows (WL-148) -------------------------------------------------------------------------------------
# The player's optional answer fits rule 12's explanation and first steps to the Dota screen they are stuck on. The
# headline stays (the checks found the network fine either way), and the answer never overrides what the checks found.

SCREEN_STEPS = {  # the answer: its explanation, and its steps (GC_FIRST is the GC note, which has two other forms)
    Screen.SEARCHING: ("verdict.pc.explanation_searching",
                       ["advice.steam_online", GC_FIRST, "advice.steam_restart", "advice.verify_files",
                        "advice.firewall_allow", "advice.vpn_off"]),
    Screen.LOGGING_IN: ("verdict.pc.explanation_logging_in",
                        [GC_FIRST, "advice.steam_restart", "advice.verify_files", "advice.vpn_off"]),
    Screen.LAG: ("verdict.pc.explanation_lag",
                 ["advice.run_during_lag", "advice.nearest_region", "advice.close_downloads_everywhere",
                  "advice.wifi_try_cable", "advice.vpn_off"]),
}


@pytest.mark.parametrize("screen", SCREEN_STEPS)
def test_what_dota_shows_fits_the_all_fine_verdict(net, screen):
    results, _ = run(net)
    explanation, steps = SCREEN_STEPS[screen]
    verdict = decide(results, screen)
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", explanation, steps)
    assert verdict.headline.params == {}
    assert verdict.explanation.params == ({} if screen == Screen.LAG else {"game": "Dota"})
    if GC_FIRST in steps:
        _assert_gc_tip_nests_steamstat(verdict.advice[steps.index(GC_FIRST)])
    assert 3 <= len(verdict.advice) <= 6  # a verdict's advice is short enough to do


def test_no_answer_is_the_verdict_it_always_was(net):
    results, verdict = run(net)
    assert _keys(verdict) == (Side.PC, "verdict.pc.headline", "verdict.pc.explanation", PC_ADVICE)
    assert _keys(decide(results, None)) == _keys(verdict)
    assert _keys(decide(results, screen=None)) == _keys(verdict)


GC_SWITCHING = {"result": {"success": True, "active_version": 7001, "deploy_version": 7002}}
PUBLIC_FIRST_HOP = next(hop for name, hop in FIRST_HOPS.items() if name != "private")
EVIDENCE = {  # what the checks found, whatever the player says Dota shows: every rule above the last one
    "not-connected (1a)": lambda net: _turn(net, {"internet": False, "gateway": None}),
    "no-route (1a)": lambda net: _turn(net, {"internet": False, "gateway": None, "no_route": True}),
    "dial-up-down (1a)": lambda net: _turn(net, {"internet": False, "gateway": None, "dial_up": True}),
    "vpn-down (1a)": lambda net: _turn(net, {"internet": False, "gateway": None, "vpn": True}),
    "provider-down (1b)": lambda net: _turn(net, {"internet": False}),
    "provider-or-vpn-down (1b)": lambda net: _turn(net, {"internet": False, "vpn": True}),
    "no-internet-router-silent (1c)": lambda net: _turn(net, {"internet": False, "router_ok": False}),
    "dns (2)": lambda net: _turn(net, {"dns": False}),
    "dns-leads-home (2)": lambda net: _turn(net, {"local_hosts": set(CM_HOSTS)}),
    "certificate (3)": lambda net: _turn(net, {"cert_ok": False}),
    "valve-503 (4)": lambda net: net.http.update({checks.CM_LIST_URL: 503}),
    "gc-down (4)": lambda net: net.http.update({DOTA2.gc_version_url: {"result": {"success": False}}}),
    "steam-unreachable (5)": lambda net: _turn(net, {"tcp_ok": False}),
    "login-servers-refused (6)": lambda net: _turn(net, {"refused_hosts": set(CM_HOSTS[:-1])}),
    "relays-routing (7)": lambda net: _turn(net, {"relays_ok": False}),
    "home-network (8a)": lambda net: _turn(net, {"loss_every": 3, "router_loss_every": 4}),
    "home-wifi (8a)": lambda net: _turn(net, {"loss_every": 3, "router_loss_every": 4, "wifi": True}),
    "home-cable (8a)": lambda net: _turn(net, {"loss_every": 3, "router_loss_every": 4, "wifi": False}),
    "first-hop (8b)": lambda net: _turn(net, {"loss_every": 3, "router_loss_every": 4, "gateway": PUBLIC_FIRST_HOP}),
    "relays-lossy-past-the-router (8c)": lambda net: _turn(net, {"loss_every": 3}),
    "relays-lossy-past-the-router-in-a-vpn (8c)": lambda net: _turn(net, {"loss_every": 3, "vpn": True}),
    "relays-slow-past-the-router (8c)": lambda net: _turn(net, {"relay_extra_ms": 140.0}),
    "relays-lossy-the-router-cant-tell (8d)": lambda net: _turn(net, {"loss_every": 3, "router_ok": False}),
    "client-outdated (9)": lambda net: _client(net, 7000),
    "gc-updating (10)": lambda net: net.http.update({DOTA2.gc_version_url: GC_SWITCHING}),
    "router-uneven (11)": lambda net: _turn(net, {"router_loss_every": 4}),  # keeps its own text for every screen
}


@pytest.mark.parametrize("screen", SCREEN_STEPS)
@pytest.mark.parametrize("breaks", EVIDENCE.values(), ids=EVIDENCE.keys())
def test_what_dota_shows_never_overrides_what_the_checks_found(net, breaks, screen):
    breaks(net)
    results, verdict = run(net)
    assert verdict.headline.key != "verdict.pc.headline"  # the case is a real finding, not the all-fine rule 12
    assert _keys(decide(results, screen)) == _keys(verdict)


@pytest.mark.parametrize("screen", SCREEN_STEPS)
@pytest.mark.parametrize(("breaks", "gc", "last"), PC_EXTRAS.values(), ids=PC_EXTRAS.keys())
def test_what_dota_shows_keeps_the_notes_for_what_wasnt_checked(net, breaks, gc, last, screen):
    breaks(net)
    results, _ = run(net)
    explanation, steps = SCREEN_STEPS[screen]
    verdict = decide(results, screen)
    if screen == Screen.LAG and last:  # no relay was measured: ping, loss and jitter aren't "normal", they're unknown
        explanation = "verdict.pc.explanation_lag_unmeasured"
    assert _keys(verdict) == (
        Side.PC, "verdict.pc.headline", explanation, [gc if step == GC_FIRST else step for step in steps] + last
    )


@pytest.mark.parametrize("screen", SCREEN_STEPS)
def test_the_screens_verdicts_are_texts_a_language_switch_can_show_again(net, screen):
    results, _ = run(net)
    verdict = decide(results, screen)
    assert all(type(text) is Msg for text in (verdict.headline, verdict.explanation, *verdict.advice))
    assert build_report(results, verdict).count(render(verdict.explanation)) == 1


# `--screen` gives the terminal program the same answer (WL-157): the verdict it prints is the one `decide()` makes.


def _printed_verdict(capsys) -> str:
    """What the terminal program printed from the line of `=` on: the verdict, its side, explanation and steps."""
    return capsys.readouterr().out.split("=" * 60, 1)[1]


@pytest.mark.parametrize("screen", SCREEN_STEPS)
def test_cli_fits_the_all_fine_verdict_to_what_dota_shows(net, capsys, screen):
    results, general = run(net)
    shown = decide(results, screen)
    assert wholagged.run_cli(screen) == 0
    printed = _printed_verdict(capsys)
    assert render(shown.explanation) in printed
    assert all(render(step) in printed for step in shown.advice)
    assert render(general.explanation) not in printed  # the general verdict is the answer's own text, not both
    assert f"{len(shown.advice)}. " in printed  # the steps are numbered from 1 as always


def test_cli_without_an_answer_prints_the_general_verdict(net, capsys):
    _, general = run(net)
    assert wholagged.run_cli() == 0
    printed = _printed_verdict(capsys)
    assert render(general.explanation) in printed
    assert all(render(step) in printed for step in general.advice)


@pytest.mark.parametrize("screen", SCREEN_STEPS)
@pytest.mark.parametrize("breaks", EVIDENCE.values(), ids=EVIDENCE.keys())
def test_cli_prints_what_the_checks_found_whatever_the_answer(net, capsys, breaks, screen):
    breaks(net)
    assert wholagged.run_cli() == 0
    without = _printed_verdict(capsys)
    assert wholagged.run_cli(screen) == 0
    assert _printed_verdict(capsys) == without  # the same words, the same steps: the answer is read by rule 12 only


# --- The link to the router, named by the system (WL-170) ------------------------------------------------

LINKS = {"wifi": {"wifi": True}, "cable": {"wifi": False}, "vpn": {"vpn": True}, "wifi-and-vpn": {"wifi": True, "vpn": True},
         "cable-and-vpn": {"wifi": False, "vpn": True}}
LINK_LINES = {"wifi": ["check.gateway.over_wifi"], "cable": ["check.gateway.over_cable"], "vpn": ["check.gateway.over_vpn"],
              "wifi-and-vpn": ["check.gateway.over_wifi", "check.gateway.over_vpn"],
              "cable-and-vpn": ["check.gateway.over_cable", "check.gateway.over_vpn"]}


@pytest.mark.parametrize("link", LINKS)
@pytest.mark.parametrize("hop", FIRST_HOPS)
def test_the_routers_row_says_how_the_computer_reaches_it(net, link, hop):
    net.gateway = FIRST_HOPS[hop]
    _turn(net, LINKS[link])
    results, verdict = run(net)
    router = results["gateway"]
    where = "check.gateway.address" if hop == "private" else "check.gateway.address_hidden"
    assert [d.key for d in router.details] == [where, *LINK_LINES[link], "check.gateway.quality"]
    assert {name: router.data[name] for name in ("wifi", "vpn") if name in router.data} == LINKS[link]
    assert all(render(line) in build_report(results, verdict) for line in router.details)


def test_a_link_the_system_doesnt_name_is_left_out(net):
    results, _ = run(net)
    assert not results["gateway"].data.keys() & {"wifi", "vpn", "dial_up", "no_route", "no_gateway"}


@pytest.mark.parametrize("link", LINKS)
def test_a_silent_router_still_says_how_the_computer_reaches_it(net, link):
    net.router_ok = False
    _turn(net, LINKS[link])
    results, _ = run(net)
    router = results["gateway"]
    assert router.status == Status.SKIP
    assert [d.key for d in router.details] == ["check.gateway.address", *LINK_LINES[link]]
    assert router.data == {"private": True, "no_reply": True} | LINKS[link]


CONNECTED_STEPS = ["advice.check_connected", "advice.reconnect_dialup", "advice.vpn_off", "advice.router_power_cycle",
                   "advice.call_isp"]
NO_ROUTER = {  # the knobs, the row's summary and lines, and the rule and steps of the verdict when there's no internet
    "no-route": ({"no_route": True}, "not_found", ["no_route_why"], "no_route", CONNECTED_STEPS),
    "dial-up": ({"dial_up": True}, "dial_up", ["dial_up_why"], "dial_up",
                ["advice.redial", "advice.vpn_off", "advice.call_isp_dialup"]),
    "vpn": ({"vpn": True}, "not_found", ["vpn_why"], "vpn_down",
            ["advice.vpn_off_known", "advice.check_connected", "advice.router_power_cycle", "advice.call_isp"]),
    "vpn-over-dial-up": ({"vpn": True, "dial_up": True}, "dial_up", ["dial_up_why", "over_vpn"], "vpn_down",
                         ["advice.vpn_off_known", "advice.redial", "advice.call_isp_dialup"]),
    "cant-tell": ({}, "not_found", ["not_found_why"], "not_connected", CONNECTED_STEPS),
}


@pytest.mark.parametrize(("knobs", "summary", "lines", "rule", "steps"), NO_ROUTER.values(), ids=NO_ROUTER.keys())
def test_no_internet_and_no_router_names_what_the_routing_table_shows(net, knobs, summary, lines, rule, steps):
    _turn(net, {"internet": False, "gateway": None}, knobs)
    results, verdict = run(net)
    router = results["gateway"]
    assert router.status == Status.SKIP  # nobody is blamed by the row itself
    assert router.summary.key == f"check.gateway.{summary}"
    assert [d.key for d in router.details] == [f"check.gateway.{line}" for line in lines]
    assert router.data == {"no_gateway": True} | knobs
    assert _keys(verdict) == (Side.YOU, f"verdict.{rule}.headline", f"verdict.{rule}.explanation", steps)
    assert net.pinged == []


@pytest.mark.parametrize("knobs", [case[0] for case in NO_ROUTER.values()], ids=NO_ROUTER.keys())
def test_no_router_changes_no_verdict_while_the_internet_works(net, knobs):
    # A routing table can be split over several (Linux): the internet answering proves the PC is connected.
    _turn(net, {"gateway": None}, knobs)
    results, verdict = run(net)
    assert (verdict.side, verdict.headline.key) == (Side.PC, "verdict.pc.headline")
    off = "advice.vpn_off_known" if knobs.get("vpn") else "advice.vpn_off"
    assert [tip.key for tip in verdict.advice] == [off if step == "advice.vpn_off" else step for step in PC_ADVICE]
    assert verdict.explanation == decide(_without_router(results)).explanation


def test_no_internet_behind_a_vpn_starts_with_turning_it_off(net):
    _turn(net, {"internet": False, "vpn": True})
    _, verdict = run(net)
    steps = ["advice.vpn_off_known", "advice.router_power_cycle", "advice.call_isp"]
    assert _keys(verdict) == (Side.ISP, "verdict.isp_down.headline_vpn", "verdict.isp_down.explanation_vpn", steps)
    net.gateway = PUBLIC_FIRST_HOP
    results, verdict = run(net)
    assert _keys(verdict) == (Side.ISP, "verdict.isp_down.headline_vpn", "verdict.isp_down.explanation_first_hop", steps)
    _assert_verdict_hides(results, verdict, PUBLIC_FIRST_HOP)


@pytest.mark.parametrize(("wifi", "step"), [(True, "advice.wifi_to_cable"), (False, "advice.check_cable")])
def test_no_internet_with_a_silent_router_starts_at_the_link_in_use(net, wifi, step):
    _turn(net, {"internet": False, "router_ok": False, "wifi": wifi})
    _, verdict = run(net)
    assert _keys(verdict) == (Side.YOU, "verdict.no_internet.headline", "verdict.no_internet.explanation",
                              ["advice.router_power_cycle", step, "advice.call_isp"])


HOME_STEPS = ["advice.restart_router", "advice.close_downloads_torrents"]


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
@pytest.mark.parametrize("flag", ROUTER_WARNINGS)
@pytest.mark.parametrize("vpn", [False, True], ids=["no-vpn", "vpn"])
@pytest.mark.parametrize(
    ("wifi", "variant", "first", "last"),
    [
        pytest.param(True, "wifi", "advice.wifi_to_cable", "advice.report_if_same_on_cable", id="wifi"),
        pytest.param(False, "cable", "advice.check_cable", "advice.report_if_still", id="cable"),
    ],
)
def test_trouble_at_home_names_the_wifi_or_the_cable(net, problem, flag, vpn, wifi, variant, first, last):
    knobs, params = RELAY_PROBLEMS[problem]
    _turn(net, knobs, ROUTER_WARNINGS[flag], {"wifi": wifi, "vpn": vpn})
    results, verdict = run(net)
    assert _keys(verdict) == (
        Side.YOU,
        f"verdict.home_network.headline_{variant}",
        f"verdict.home_network.explanation_{variant}",
        [first, *HOME_STEPS, "advice.vpn_off_known" if vpn else "advice.vpn_off", last],
    )
    _assert_problem(results, verdict, problem, params)


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
@pytest.mark.parametrize("link", LINKS)
@pytest.mark.parametrize("hop", ["private", "public"])
def test_trouble_past_a_clean_router_fits_its_steps_to_the_link(net, problem, link, hop):
    knobs, params = RELAY_PROBLEMS[problem]
    net.gateway = FIRST_HOPS[hop]
    _turn(net, knobs, LINKS[link])
    results, verdict = run(net)
    wifi, vpn = LINKS[link].get("wifi"), "vpn" in link
    explanation = "explanation_first_hop" if hop == "public" else "explanation_vpn" if vpn else "explanation"
    steps = [
        *(["advice.vpn_off_known"] if vpn else []),  # it tells the VPN and the provider apart at once
        "advice.close_downloads_everywhere",
        *(["advice.nearest_region"] if problem == "high_ping" else []),
        *([] if wifi is False else ["advice.wifi_to_cable" if wifi else "advice.wifi_try_cable"]),
        *([] if vpn else ["advice.vpn_off"]),
        "advice.hotspot",
        "advice.report_to_isp",
    ]
    assert _keys(verdict) == (
        Side.ISP, f"verdict.past_router.headline{'_vpn' if vpn else ''}", f"verdict.past_router.{explanation}", steps
    )
    assert 3 <= len(steps) <= 6
    _assert_problem(results, verdict, problem, params)


ON_CABLE_ADVICE = {  # rule 8d: "use a cable instead of Wi-Fi" is no step for a computer that is on one
    "lossy": ["advice.check_cable", "advice.close_downloads_torrents", "advice.restart_router", "advice.report_if_still"],
    "high_ping": QUALITY_ADVICE["high_ping"],
    "jittery": ["advice.check_cable", "advice.close_downloads", "advice.restart_router"],
}


@pytest.mark.parametrize("problem", RELAY_PROBLEMS)
@pytest.mark.parametrize(("wifi", "advice"), [(True, QUALITY_ADVICE), (False, ON_CABLE_ADVICE)], ids=["wifi", "cable"])
def test_unmeasured_routers_quality_steps_fit_the_link(net, problem, wifi, advice):
    _turn(net, RELAY_PROBLEMS[problem][0], {"router_ok": False, "wifi": wifi})
    _, verdict = run(net)
    assert _keys(verdict) == (Side.YOU, f"verdict.{problem}.headline", f"verdict.{problem}.explanation", advice[problem])


def test_a_vpn_is_the_first_suspect_when_only_valves_relays_are_silent(net):
    _turn(net, {"relays_ok": False, "vpn": True})
    _, verdict = run(net)
    assert _keys(verdict) == (
        Side.ISP, "verdict.routing.headline", "verdict.routing.explanation",
        ["advice.vpn_off_known", "advice.hotspot", "advice.report_to_isp", "advice.gaming_vpn"],
    )


@pytest.mark.parametrize(
    ("wifi", "explanation", "step"),
    [(True, "explanation", "advice.wifi_to_cable"), (False, "explanation_cable", "advice.check_cable")],
    ids=["wifi", "cable"],
)
def test_only_the_router_warning_names_the_link_in_use(net, wifi, explanation, step):
    _turn(net, {"router_loss_every": 4, "wifi": wifi})
    results, verdict = run(net)
    assert _keys(verdict) == (
        Side.ROUTER, "verdict.router_uneven.headline", f"verdict.router_uneven.{explanation}", [step, *PC_ADVICE]
    )
    results["dota_gc"].data["gc_updating"] = True  # rule 10 ends with the same step
    assert decide(results).advice[-1].key == step
    results["dota_gc"].data["client_outdated"] = True  # and so does rule 9
    assert decide(results).advice[-1].key == step


@pytest.mark.parametrize("link", LINKS)
def test_a_lag_on_a_fine_network_gets_steps_for_the_link_in_use(net, link):
    _turn(net, LINKS[link])
    results, _ = run(net)
    wifi, vpn = LINKS[link].get("wifi"), "vpn" in link
    assert [tip.key for tip in decide(results, Screen.LAG).advice] == [
        "advice.run_during_lag", "advice.nearest_region", "advice.close_downloads_everywhere",
        *([] if wifi is False else ["advice.wifi_to_cable" if wifi else "advice.wifi_try_cable"]),
        "advice.vpn_off_known" if vpn else "advice.vpn_off",
    ]


WITH_ROUTER = {name: breaks for name, breaks in EVIDENCE.items() if "(1a)" not in name}  # without one there is no link to it


VPN_SUSPECTED = ("(1b)", "(1c)", "(7)", "(8c)", "(8d)")  # the rules where a VPN may be the cause: turning it off comes first


@pytest.mark.parametrize("link", LINKS)
@pytest.mark.parametrize("name", WITH_ROUTER)
def test_the_link_changes_words_and_steps_but_never_the_side_or_the_rule(net, name, link):
    WITH_ROUTER[name](net)
    results, plain = run(net)
    results["gateway"].data |= LINKS[link]
    verdict = decide(results)
    assert verdict.side == plain.side
    assert verdict.headline.key.split(".")[1] == plain.headline.key.split(".")[1]
    steps = [tip.key for tip in verdict.advice]
    assert len(steps) == len(set(steps)) and 3 <= len(steps) <= 8
    if "wifi" in LINKS[link]:
        assert "advice.wifi_try_cable" not in steps  # no "if you're on Wi-Fi" once it is known
    if LINKS[link].get("wifi") is False:
        assert not {"advice.wifi_to_cable", "advice.use_cable", "advice.report_if_same_on_cable"} & set(steps)
    if "vpn" in link:
        assert not {"advice.vpn_off", "advice.vpn_proxy_off"} & set(steps)
        assert (steps[0] == "advice.vpn_off_known") is name.endswith(VPN_SUSPECTED)


def test_a_mac_behind_a_vpn_with_bad_relays_starts_with_the_vpn(net):
    _turn(net, {"gateway": None, "vpn": True, "relay_extra_ms": 140.0})  # no router is seen under it there
    _, verdict = run(net)
    assert _keys(verdict) == (Side.YOU, "verdict.high_ping.headline", "verdict.high_ping.explanation",
                              ["advice.vpn_off_known", *QUALITY_ADVICE["high_ping"]])


def test_no_internet_behind_a_vpn_that_blocks_the_router_too_starts_with_the_vpn(net):
    _turn(net, {"internet": False, "router_ok": False, "vpn": True, "wifi": True})  # a VPN's kill switch
    _, verdict = run(net)
    assert _keys(verdict) == (
        Side.YOU, "verdict.no_internet.headline", "verdict.no_internet.explanation",
        ["advice.vpn_off_known", "advice.router_power_cycle", "advice.wifi_to_cable", "advice.call_isp"],
    )


@pytest.mark.parametrize("screen", [Screen.SEARCHING, Screen.LOGGING_IN])
def test_a_game_that_hangs_on_a_fine_network_behind_a_vpn_names_the_vpn(net, screen):
    net.vpn = True
    results, _ = run(net)
    steps = [tip.key for tip in decide(results, screen).advice]
    assert "advice.vpn_off_known" in steps
    assert "advice.vpn_off" not in steps


@pytest.mark.parametrize("link", LINKS)
def test_a_crash_while_pinging_the_router_keeps_how_the_computer_reaches_it(net, link):
    net.router_error = RuntimeError("bug")
    _turn(net, LINKS[link])
    results, _ = run(net)
    router = results["gateway"]
    assert router.data == {"private": True} | LINKS[link]
    assert [d.key for d in router.details] == ["check.gateway.address", *LINK_LINES[link]]

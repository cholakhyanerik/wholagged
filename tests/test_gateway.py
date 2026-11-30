"""The default gateway: the address filters, /proc/net/route, `route -n get`, the Windows route structs and types."""

from __future__ import annotations

import ctypes
import functools
import ipaddress
import re
import subprocess
import sys
import types
from collections.abc import Callable

import pytest

from wholagged import gateway, icmp
from wholagged.gateway import (
    AF_INET,
    IF_TYPE_PPP,
    IF_TYPE_PROP_VIRTUAL,
    IF_TYPE_TUNNEL,
    IF_TYPE_WWANPP,
    IF_TYPE_WWANPP2,
    MIB_IPFORWARD_ROW2,
    MIB_IPFORWARD_TABLE2,
    MIB_IPINTERFACE_ROW,
    NO_ERROR,
    gateway_ip,
    interface_type,
    is_rfc1918,
    parse_proc_net_route,
    parse_route_get,
    pick_gateway,
    route_gateway,
)

AF_INET6 = 23  # Windows' value (ws2def.h)
ERROR_INVALID_PARAMETER = 87
ERROR_NOT_FOUND = 1168  # what GetIpInterfaceEntry returns for a LUID it doesn't know

# --------------------------------------------------------------------------- #
# gateway_ip()
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "raw",
    ["192.168.1.1", "10.0.0.1", "172.16.0.1", "100.64.0.1", "8.8.8.8", "1.1.1.1"],
    ids=["home-router", "private-10", "private-172", "cgnat", "public", "public-2"],
)
def test_gateway_ip_accepts_unicast_text(raw):
    assert gateway_ip(raw) == raw


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (bytes((192, 168, 1, 1)), "192.168.1.1"),
        (bytes((10, 0, 0, 1)), "10.0.0.1"),
        (bytes((100, 64, 0, 1)), "100.64.0.1"),
        (bytes((8, 8, 8, 8)), "8.8.8.8"),
    ],
    ids=["home-router", "private-10", "cgnat", "public"],
)
def test_gateway_ip_reads_4_bytes_in_network_order(raw, expected):
    assert gateway_ip(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("0.0.0.0", id="unspecified"),  # noqa: S104 - a sample address, nothing binds to it
        pytest.param("127.0.0.1", id="loopback"),
        pytest.param("127.255.255.254", id="loopback-other"),
        pytest.param("169.254.1.1", id="link-local"),
        pytest.param("224.0.0.1", id="multicast"),
        pytest.param("239.255.255.250", id="multicast-ssdp"),
        pytest.param("255.255.255.255", id="broadcast"),
        pytest.param("240.0.0.1", id="reserved"),
        pytest.param("1", id="one-number"),
        pytest.param("127.1", id="short-form"),
        pytest.param("192.168.1.1 x", id="trailing-text"),
        pytest.param("192.168.1.01", id="leading-zero"),  # ipaddress refuses leading zeros (octal ambiguity)
        pytest.param("192.168.1.1/24", id="with-prefix"),
        pytest.param(" 192.168.1.1", id="leading-space"),
        pytest.param("192.168.1.1\n", id="trailing-newline"),
        pytest.param("１９２.１６８.１.１", id="fullwidth-digits"),
        pytest.param("192.168.1.256", id="octet-too-big"),
        pytest.param("", id="empty-text"),
        pytest.param("fe80::1", id="ipv6-text"),
        pytest.param("::ffff:192.168.1.1", id="ipv4-mapped-ipv6"),
        pytest.param("link#5", id="link-name"),
        pytest.param(bytes(4), id="unspecified-bytes"),
        pytest.param(bytes((127, 0, 0, 1)), id="loopback-bytes"),
        pytest.param(bytes((169, 254, 1, 1)), id="link-local-bytes"),
        pytest.param(b"", id="no-bytes"),
        pytest.param(bytes((192, 168, 1)), id="3-bytes"),
        pytest.param(bytes((192, 168, 1, 1, 0)), id="5-bytes"),
        pytest.param(bytes(16), id="16-bytes"),
        pytest.param(None, id="none"),
    ],
)
def test_gateway_ip_refuses_what_cannot_be_a_gateway(raw):
    assert gateway_ip(raw) is None


@pytest.mark.parametrize("raw", ["0.0.0.1", "0.1.2.3", "0.255.255.255", bytes((0, 0, 0, 1))])
def test_gateway_ip_refuses_the_this_network_block(raw):
    # 0.0.0.0/8 is "this network" (RFC 1122 3.2.1.3): only a source address, never a next hop.
    assert gateway_ip(raw) is None


# --------------------------------------------------------------------------- #
# is_rfc1918(): only a private LAN address is ever shown
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "ip",
    [
        "10.0.0.0",
        "10.0.0.1",
        "10.255.255.255",
        "172.16.0.0",
        "172.16.0.1",
        "172.31.255.254",
        "172.31.255.255",
        "192.168.0.0",
        "192.168.1.1",
        "192.168.255.255",
    ],
)
def test_is_rfc1918_takes_the_three_private_ranges_edge_to_edge(ip):
    assert is_rfc1918(ip) is True


@pytest.mark.parametrize(
    "ip",
    [
        pytest.param("9.255.255.255", id="just-below-10/8"),
        pytest.param("11.0.0.0", id="just-above-10/8"),
        pytest.param("172.15.255.255", id="just-below-172.16/12"),
        pytest.param("172.32.0.0", id="just-above-172.16/12"),
        pytest.param("172.32.0.1", id="172.32-host"),
        pytest.param("192.167.255.255", id="just-below-192.168/16"),
        pytest.param("192.169.0.0", id="just-above-192.168/16"),
        pytest.param("100.64.0.1", id="cgnat-first"),
        pytest.param("100.127.255.254", id="cgnat-last"),
        pytest.param("8.8.8.8", id="public"),
        pytest.param("203.0.113.7", id="documentation"),
        pytest.param("127.0.0.1", id="loopback"),
        pytest.param("169.254.1.1", id="link-local"),
        pytest.param("0.0.0.0", id="unspecified"),  # noqa: S104 - a sample address, nothing binds to it
        pytest.param("255.255.255.255", id="broadcast"),
    ],
)
def test_is_rfc1918_refuses_shared_public_and_special_addresses(ip):
    assert is_rfc1918(ip) is False


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("192.168.1", id="three-octets"),
        pytest.param("192.168.1.1.1", id="five-octets"),
        pytest.param("192.168.1.256", id="octet-too-big"),
        pytest.param("192.168.01.1", id="leading-zero"),
        pytest.param(" 192.168.1.1", id="leading-space"),
        pytest.param("192.168.1.1\n", id="trailing-newline"),
        pytest.param("192.168.1.1/24", id="with-prefix"),
        pytest.param("10.0.0.0/8", id="network"),
        pytest.param("3232235777", id="one-number"),
        pytest.param("１９２.１６８.１.１", id="fullwidth-digits"),
        pytest.param("::ffff:192.168.1.1", id="ipv4-mapped-ipv6"),
        pytest.param("fd00::1", id="ipv6-private"),
        pytest.param("router.local", id="name"),
        pytest.param("link#5", id="link-name"),
    ],
)
def test_is_rfc1918_garbage_text_is_not_private(text):
    assert is_rfc1918(text) is False


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(3232235777, id="int"),  # 192.168.1.1 to IPv4Address
        pytest.param(167772161, id="int-10"),  # 10.0.0.1
        pytest.param(bytes((192, 168, 1, 1)), id="bytes"),
        pytest.param(bytearray((10, 0, 0, 1)), id="bytearray"),
        pytest.param(ipaddress.IPv4Address("192.168.1.1"), id="ipv4address"),
        pytest.param(None, id="none"),
        pytest.param(["192.168.1.1"], id="list"),
    ],
)
def test_is_rfc1918_takes_only_text(value):
    # IPv4Address() would read an int or 4 bytes as a private address: only a dotted str counts.
    assert is_rfc1918(value) is False


# --------------------------------------------------------------------------- #
# /proc/net/route
# --------------------------------------------------------------------------- #
PROC_HEADER = "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT"
# Little-endian rows, as an x86/ARM kernel prints them: 192.168.1.1 is 0101A8C0.
ETH0_DEFAULT = "eth0 00000000 0101A8C0 0003 0 0 100 00000000 0 0 0"  # default via 192.168.1.1
ETH0_LAN = "eth0 0001A8C0 00000000 0001 0 0 100 00FFFFFF 0 0 0"  # 192.168.1.0/24, on-link
WLAN0_DEFAULT = "wlan0 00000000 0100000A 0003 0 0 600 00000000 0 0 0"  # default via 10.0.0.1
WLAN0_DEFAULT_SAME_METRIC = "wlan0 00000000 0100000A 0003 0 0 100 00000000 0 0 0"
OPENVPN_DEF1 = (
    "tun0 00000000 0100080A 0003 0 0 0 00000080 0 0 0",  # 0.0.0.0/1 via 10.8.0.1
    "tun0 00000080 0100080A 0003 0 0 0 00000080 0 0 0",  # 128.0.0.0/1 via 10.8.0.1
    "eth0 057100CB 0101A8C0 0007 0 0 0 FFFFFFFF 0 0 0",  # the VPN server 203.0.113.5/32 via the router
)


def _proc_table(*rows: str) -> str:
    # Tab-separated and padded to 127 columns, like the kernel's fib_route_seq_show().
    lines = [PROC_HEADER, *("\t".join(row.split(" ")) for row in rows)]
    return "".join(f"{line:<127}\n" for line in lines)


def _proc_hex(ip: str, byteorder: str) -> str:
    return f"{int.from_bytes(ipaddress.IPv4Address(ip).packed, byteorder):08X}"


def test_proc_route_reads_the_default_gateway():
    assert parse_proc_net_route(_proc_table(ETH0_DEFAULT, ETH0_LAN), byteorder="little") == "192.168.1.1"


def test_proc_route_big_endian_reads_the_bytes_as_printed():
    assert parse_proc_net_route(_proc_table(ETH0_DEFAULT, ETH0_LAN), byteorder="big") == "1.1.168.192"


@pytest.mark.parametrize("byteorder", ["little", "big"])
def test_proc_route_round_trips_an_address_in_either_byte_order(byteorder):
    row = f"eth0 00000000 {_proc_hex('172.16.5.254', byteorder)} 0003 0 0 100 00000000 0 0 0"
    assert parse_proc_net_route(_proc_table(row), byteorder=byteorder) == "172.16.5.254"


@pytest.mark.parametrize(
    "rows",
    [(ETH0_DEFAULT, WLAN0_DEFAULT), (WLAN0_DEFAULT, ETH0_DEFAULT)],
    ids=["lowest-first", "lowest-last"],
)
def test_proc_route_lowest_metric_wins_in_any_order(rows):
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") == "192.168.1.1"


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ((ETH0_DEFAULT, WLAN0_DEFAULT_SAME_METRIC), "192.168.1.1"),
        ((WLAN0_DEFAULT_SAME_METRIC, ETH0_DEFAULT), "10.0.0.1"),
    ],
    ids=["eth0-first", "wlan0-first"],
)
def test_proc_route_metric_tie_keeps_the_first_row(rows, expected):
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") == expected


def test_proc_route_openvpn_def1_halves_are_not_the_default():
    table = _proc_table(*OPENVPN_DEF1, ETH0_DEFAULT, ETH0_LAN)
    assert parse_proc_net_route(table, byteorder="little") == "192.168.1.1"


def test_proc_route_only_openvpn_def1_halves_have_no_default():
    assert parse_proc_net_route(_proc_table(*OPENVPN_DEF1), byteorder="little") is None


PPP0_ON_LINK = "ppp0 00000000 00000000 0001 0 0 0 00000000 0 0 0"  # PPPoE dialled by the PC, metric 0
PPP0_ON_LINK_METRIC_200 = "ppp0 00000000 00000000 0001 0 0 200 00000000 0 0 0"
PPP0_ON_LINK_METRIC_100 = "ppp0 00000000 00000000 0001 0 0 100 00000000 0 0 0"  # ties ETH0_DEFAULT
# NetworkManager / pppd (a USB modem, PPPoE): "default via 10.64.64.64 dev ppp0", the peer's address, RTF_GATEWAY.
PPP0_VIA_PEER = "ppp0 00000000 4040400A 0003 0 0 0 00000000 0 0 0"
PPP0_VIA_PEER_METRIC_200 = "ppp0 00000000 4040400A 0003 0 0 200 00000000 0 0 0"
PPP0_DOWN = "ppp0 00000000 4040400A 0002 0 0 0 00000000 0 0 0"  # RTF_GATEWAY without RTF_UP
TUN0_ON_LINK = "tun0 00000000 00000000 0001 0 0 0 00000000 0 0 0"  # a VPN's on-link default, metric 0
# Dial-up interfaces: pppd's ppp0, and mobile broadband (ModemManager's wwan0, systemd's predictable wwp0s20u4i6).
DIAL_UP_IFACES = pytest.mark.parametrize("iface", ["ppp0", "wwan0", "wwp0s20u4i6"])


def _on(iface: str, row: str) -> str:
    """A PPP0_* row on another interface."""
    return row.replace("ppp0", iface, 1)


@DIAL_UP_IFACES
@pytest.mark.parametrize("first", [True, False], ids=["dial-up-first", "dial-up-last"])
def test_proc_route_winning_on_link_dial_up_default_gives_none(iface, first):
    # WL-51: the PC dials the provider itself, so eth0's gateway (often the provider's LAN) is not on the path.
    rows = (_on(iface, PPP0_ON_LINK), ETH0_DEFAULT) if first else (ETH0_DEFAULT, _on(iface, PPP0_ON_LINK))
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") is None


@DIAL_UP_IFACES
@pytest.mark.parametrize("first", [True, False], ids=["dial-up-first", "dial-up-last"])
def test_proc_route_winning_dial_up_default_via_its_peer_gives_none(iface, first):
    # The peer (10.64.64.64, a private address) is the provider's or the operator's end, not a home router.
    rows = (_on(iface, PPP0_VIA_PEER), ETH0_DEFAULT) if first else (ETH0_DEFAULT, _on(iface, PPP0_VIA_PEER))
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") is None


def test_proc_route_winning_ppp_default_via_its_peer_gives_none():
    ppp0_via_peer = "ppp0 00000000 4040400A 0003 0 0 0 00000000 0 0 0"  # default via 10.64.64.64 dev ppp0
    assert parse_proc_net_route(_proc_table(ppp0_via_peer, ETH0_DEFAULT), byteorder="little") is None


@DIAL_UP_IFACES
@pytest.mark.parametrize("row", [PPP0_ON_LINK, PPP0_VIA_PEER], ids=["on-link", "via-peer"])
def test_proc_route_dial_up_default_alone_gives_none(iface, row):
    assert parse_proc_net_route(_proc_table(_on(iface, row)), byteorder="little") is None


@DIAL_UP_IFACES
@pytest.mark.parametrize(
    ("first", "expected"), [(True, None), (False, "192.168.1.1")], ids=["dial-up-first", "eth0-first"]
)
def test_proc_route_dial_up_metric_tie_keeps_the_first_row(iface, first, expected):
    link = _on(iface, PPP0_ON_LINK_METRIC_100)
    rows = (link, ETH0_DEFAULT) if first else (ETH0_DEFAULT, link)
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") == expected


@DIAL_UP_IFACES
@pytest.mark.parametrize("first", [True, False], ids=["dial-up-first", "dial-up-last"])
def test_proc_route_dial_up_default_that_is_down_is_skipped(iface, first):
    rows = (_on(iface, PPP0_DOWN), ETH0_DEFAULT) if first else (ETH0_DEFAULT, _on(iface, PPP0_DOWN))
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") == "192.168.1.1"


@pytest.mark.parametrize("iface", ["vppp0", "vwwan0", "eth0", "tunww0"])
def test_proc_route_interface_with_a_dial_up_prefix_only_further_in_its_name_keeps_its_gateway(iface):
    row = f"{iface} 00000000 0100000A 0003 0 0 0 00000000 0 0 0"  # via 10.0.0.1, metric 0: beats eth0's 100
    assert parse_proc_net_route(_proc_table(row, ETH0_DEFAULT), byteorder="little") == "10.0.0.1"


@pytest.mark.parametrize(
    "rows", [(TUN0_ON_LINK, ETH0_DEFAULT), (ETH0_DEFAULT, TUN0_ON_LINK)], ids=["tun-first", "tun-last"]
)
def test_proc_route_tunnel_on_link_default_with_a_lower_metric_is_skipped(rows):
    # The VPN's tunnel runs over the router: it is still found.
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") == "192.168.1.1"


@DIAL_UP_IFACES
@pytest.mark.parametrize("row", [PPP0_ON_LINK_METRIC_200, PPP0_VIA_PEER_METRIC_200], ids=["on-link", "via-peer"])
@pytest.mark.parametrize("first", [True, False], ids=["dial-up-first", "dial-up-last"])
def test_proc_route_dial_up_default_with_a_higher_metric_loses_to_eth0s_router(iface, row, first):
    rows = (_on(iface, row), ETH0_DEFAULT) if first else (ETH0_DEFAULT, _on(iface, row))
    assert parse_proc_net_route(_proc_table(*rows), byteorder="little") == "192.168.1.1"


@pytest.mark.parametrize(
    "row",
    [
        pytest.param("ppp0 00000000 00000000 0001 0 0 0 00000000 0 0 0", id="on-link-ppp"),
        pytest.param("eth0 00000000 0101A8C0 0001 0 0 100 00000000 0 0 0", id="no-rtf-gateway"),
        pytest.param("eth0 00000000 0101A8C0 0002 0 0 100 00000000 0 0 0", id="down"),
        pytest.param("eth0 00000000 0101A8C0 0000 0 0 100 00000000 0 0 0", id="no-flags"),
        pytest.param("eth0 00000000 00000000 0003 0 0 100 00000000 0 0 0", id="gateway-zero"),
        pytest.param("lo 00000000 0100007F 0003 0 0 100 00000000 0 0 0", id="gateway-loopback"),
        pytest.param("eth0 00000000 0101FEA9 0003 0 0 100 00000000 0 0 0", id="gateway-link-local"),
        pytest.param("eth0 0000000A 0101A8C0 0003 0 0 100 000000FF 0 0 0", id="not-default-10/8"),
        pytest.param(ETH0_LAN, id="lan-route"),
    ],
)
def test_proc_route_without_a_usable_default_gives_none(row):
    assert parse_proc_net_route(_proc_table(row), byteorder="little") is None


@pytest.mark.parametrize(
    "row",
    [
        pytest.param("eth0 0x000000 0100000A 0003 0 0 0 00000000 0 0 0", id="destination-0x"),
        pytest.param("eth0 0_000000 0100000A 0003 0 0 0 00000000 0 0 0", id="destination-underscore"),
        pytest.param("eth0 00000000 0x00000A 0003 0 0 0 00000000 0 0 0", id="gateway-0x"),
        pytest.param("eth0 00000000 1_000000 0003 0 0 0 00000000 0 0 0", id="gateway-underscore"),
        pytest.param("eth0 00000000 100000A 0003 0 0 0 00000000 0 0 0", id="gateway-7-digits"),
        pytest.param("eth0 00000000 00100000A 0003 0 0 0 00000000 0 0 0", id="gateway-9-digits"),
        pytest.param("eth0 00000000 ZZZZZZZZ 0003 0 0 0 00000000 0 0 0", id="gateway-not-hex"),
        pytest.param("eth0 00000000 0100000A 0003 0 0 0 0x000000 0 0 0", id="mask-0x"),
        pytest.param("eth0 00000000 0100000A +3 0 0 0 00000000 0 0 0", id="flags-plus"),
        pytest.param("eth0 00000000 0100000A 0x3 0 0 0 00000000 0 0 0", id="flags-0x"),
        pytest.param("eth0 00000000 0100000A 0003 0 0 abc 00000000 0 0 0", id="metric-not-digits"),
        pytest.param("eth0 00000000 0100000A 0003 0 0 ² 00000000 0 0 0", id="metric-superscript-two"),
        pytest.param("eth0 00000000 0100000A 0003 0 0 ０ 00000000 0 0 0", id="metric-fullwidth-zero"),
        pytest.param(f"eth0 00000000 0100000A 0003 0 0 {'0' * 11} 00000000 0 0 0", id="metric-11-digits"),
        # int() refuses more than 4300 digits (ValueError): it used to lose the whole table, eth0's router too.
        pytest.param(f"eth0 00000000 0100000A 0003 0 0 {'0' * 5000} 00000000 0 0 0", id="metric-5000-digits"),
        pytest.param("eth0 00000000 0100000A 0003 0 0 0", id="short-row"),
        pytest.param("eth0", id="iface-only"),
        pytest.param("", id="blank-line"),
    ],
)
def test_proc_route_skips_a_malformed_row(row):
    # Each row has metric 0 and a gateway other than eth0's: if it were taken, it would beat eth0's metric 100.
    assert parse_proc_net_route(_proc_table(row), byteorder="little") is None
    assert parse_proc_net_route(_proc_table(row, ETH0_DEFAULT), byteorder="little") == "192.168.1.1"
    assert parse_proc_net_route(_proc_table(ETH0_DEFAULT, row), byteorder="little") == "192.168.1.1"


@pytest.mark.parametrize(
    ("metric", "expected"),
    [
        pytest.param("0" * 10, "10.0.0.1", id="10-digit-zero"),  # 0: beats eth0's 100
        pytest.param("4294967295", "192.168.1.1", id="u32-max"),  # read, and loses to eth0's 100
        pytest.param("99", "10.0.0.1", id="two-digits"),
    ],
)
def test_proc_route_reads_a_metric_of_up_to_10_digits(metric, expected):
    row = f"wlan0 00000000 0100000A 0003 0 0 {metric} 00000000 0 0 0"
    assert parse_proc_net_route(_proc_table(row), byteorder="little") == "10.0.0.1"  # taken when alone
    assert parse_proc_net_route(_proc_table(row, ETH0_DEFAULT), byteorder="little") == expected


def test_linux_route_file_with_a_5000_digit_metric_still_finds_the_router(monkeypatch, tmp_path):
    route = tmp_path / "route"
    eth0 = f"eth0 00000000 {_proc_hex('192.168.1.1', sys.byteorder)} 0003 0 0 100 00000000 0 0 0"
    huge = f"wlan0 00000000 {_proc_hex('10.0.0.1', sys.byteorder)} 0003 0 0 {'0' * 5000} 00000000 0 0 0"
    route.write_bytes(_proc_table(huge, eth0).encode("ascii"))
    monkeypatch.setattr(gateway, "PROC_NET_ROUTE", str(route))
    assert gateway.default_gateway(platform="linux") == "192.168.1.1"


@pytest.mark.parametrize(
    "text",
    ["", "\n", PROC_HEADER, PROC_HEADER + "\n", _proc_table()],
    ids=["empty", "newline", "header", "header-newline", "padded-header"],
)
def test_proc_route_empty_or_header_only_gives_none(text):
    assert parse_proc_net_route(text, byteorder="little") is None


def test_proc_route_default_byte_order_is_the_machines():
    row = f"eth0 00000000 {_proc_hex('192.168.1.1', sys.byteorder)} 0003 0 0 100 00000000 0 0 0"
    assert parse_proc_net_route(_proc_table(row)) == "192.168.1.1"


# --------------------------------------------------------------------------- #
# route -n get default (macOS, FreeBSD)
# --------------------------------------------------------------------------- #
MACOS_ROUTE_GET = (
    "   route to: default\n"
    "destination: default\n"
    "       mask: default\n"
    "    gateway: 192.168.1.1\n"
    "  interface: en0\n"
    "      flags: <UP,GATEWAY,DONE,STATIC,PRFCLONING>\n"
    " recvpipe  sendpipe  ssthresh  rtt,msec    rttvar  hopcount      mtu     expire\n"
    "       0         0         0         0         0         0      1500         0 \n"
)
FREEBSD_ROUTE_GET = (
    "   route to: 0.0.0.0\n"
    "destination: 0.0.0.0\n"
    "       mask: 0.0.0.0\n"
    "    gateway: 10.0.2.2\n"
    "        fib: 0\n"
    "  interface: em0\n"
    "      flags: <UP,GATEWAY,DONE,STATIC>\n"
    " recvpipe  sendpipe  ssthresh  rtt,msec    mtu        weight    expire\n"
    "       0         0         0         0      1500         1         0 \n"
)


def test_route_get_reads_the_macos_gateway():
    assert parse_route_get(MACOS_ROUTE_GET) == "192.168.1.1"


def test_route_get_reads_the_freebsd_gateway():
    assert parse_route_get(FREEBSD_ROUTE_GET) == "10.0.2.2"


# PPPoE (or a built-in L2TP VPN) dialled by the Mac: the default route leaves through ppp0 via the peer.
MACOS_PPP_ROUTE_GET = MACOS_ROUTE_GET.replace("gateway: 192.168.1.1", "gateway: 10.64.64.64").replace(
    "interface: en0", "interface: ppp0"
)
FREEBSD_PPP_ROUTE_GET = FREEBSD_ROUTE_GET.replace("interface: em0", "interface: ppp0")


@pytest.mark.parametrize(
    "text",
    [
        MACOS_PPP_ROUTE_GET,
        FREEBSD_PPP_ROUTE_GET,
        MACOS_ROUTE_GET.replace("en0", "ppp1"),
        MACOS_PPP_ROUTE_GET.replace("ppp0", "wwan0"),
        FREEBSD_PPP_ROUTE_GET.replace("ppp0", "wwan0"),
    ],
    ids=["macos", "freebsd", "macos-ppp1", "macos-wwan0", "freebsd-wwan0"],
)
def test_route_get_through_a_dial_up_interface_gives_none_despite_an_ipv4_gateway(text):
    assert parse_route_get(text) is None
    # The same output on an Ethernet interface reads its gateway: only the interface hides it.
    dial_up = re.search(r"interface: (\S+)", text).group(1)
    assert parse_route_get(text.replace(f"interface: {dial_up}", "interface: en0")) is not None


@pytest.mark.parametrize(
    ("interface", "expected"),
    [
        pytest.param("en0", "192.168.1.1", id="en0"),
        pytest.param("en7", "192.168.1.1", id="usb-ethernet"),
        pytest.param("bridge100", "192.168.1.1", id="bridge"),
        pytest.param("vppp0", "192.168.1.1", id="ppp-further-in-the-name"),
        pytest.param("vwwan0", "192.168.1.1", id="ww-further-in-the-name"),
        pytest.param("ppp0", None, id="ppp0"),
        pytest.param("wwan0", None, id="wwan0"),
        pytest.param("wwp0s20u4i6", None, id="wwp-predictable-name"),
    ],
)
def test_route_get_only_an_interface_named_like_a_dial_up_link_hides_the_gateway(interface, expected):
    assert parse_route_get(MACOS_ROUTE_GET.replace("interface: en0", f"interface: {interface}")) == expected


def test_route_get_ppp_elsewhere_in_the_output_does_not_hide_the_gateway():
    text = MACOS_ROUTE_GET.replace("   route to: default", "   route to: ppp0.example")
    assert parse_route_get(text) == "192.168.1.1"


@pytest.mark.parametrize(
    "line",
    ["    gateway: link#5\n", "    gateway: fe80::1%en0\n", "    gateway: utun3\n", "    gateway: 127.0.0.1\n"],
    ids=["link-index", "ipv6-scoped", "interface-name", "loopback"],
)
def test_route_get_non_ipv4_gateway_gives_none(line):
    assert parse_route_get(MACOS_ROUTE_GET.replace("    gateway: 192.168.1.1\n", line)) is None


def test_route_get_without_a_gateway_line_gives_none():
    on_link = MACOS_ROUTE_GET.replace("    gateway: 192.168.1.1\n", "").replace("GATEWAY,", "")
    assert parse_route_get(on_link) is None


@pytest.mark.parametrize(
    "text",
    ["", "route: writing to routing socket: not in table\n"],
    ids=["empty", "not-in-table"],
)
def test_route_get_without_output_gives_none(text):
    assert parse_route_get(text) is None


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param("    gateway:\n10.0.0.1\n", id="address-on-the-next-line"),
        pytest.param("    gateway:\n\n10.0.0.1\n", id="address-after-a-blank-line"),
        pytest.param("    gateway: \n  10.0.0.1\n", id="address-indented-on-the-next-line"),
    ],
)
def test_route_get_reads_a_gateway_only_from_its_own_line(lines):
    assert parse_route_get(MACOS_ROUTE_GET.replace("    gateway: 192.168.1.1\n", lines)) is None


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param("  interface:\n ppp0\n", id="name-on-the-next-line"),
        pytest.param("  interface:\n\nwwan0\n", id="name-after-a-blank-line"),
    ],
)
def test_route_get_reads_an_interface_only_from_its_own_line(lines):
    assert parse_route_get(MACOS_ROUTE_GET.replace("  interface: en0\n", lines)) == "192.168.1.1"


def test_route_get_takes_tabs_around_the_gateway():
    assert parse_route_get(MACOS_ROUTE_GET.replace("    gateway: 192.168.1.1", "\tgateway:\t192.168.1.1\t")) == (
        "192.168.1.1"
    )
    tabbed_ppp = MACOS_ROUTE_GET.replace("  interface: en0", "\tinterface:\tppp0\t")
    assert parse_route_get(tabbed_ppp) is None


def _fake_route(monkeypatch, result: str | BaseException = MACOS_ROUTE_GET, returncode: int = 0) -> list:
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        if isinstance(result, BaseException):
            raise result
        return subprocess.CompletedProcess(args, returncode, stdout=result, stderr="")

    monkeypatch.setattr(gateway.subprocess, "run", fake_run)
    return calls


BSD_PLATFORMS = pytest.mark.parametrize("platform", ["darwin", "freebsd14"])


@BSD_PLATFORMS
def test_bsd_runs_a_fixed_route_command_without_a_shell(monkeypatch, platform):
    calls = _fake_route(monkeypatch)
    assert gateway.default_gateway(platform=platform) == "192.168.1.1"
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == gateway.ROUTE_COMMAND == ["/sbin/route", "-n", "get", "default"]
    assert not kwargs.get("shell")
    assert 0 < kwargs["timeout"] <= 5
    assert kwargs["env"]["LC_ALL"] == "C"
    assert kwargs.get("capture_output") or kwargs.get("stdout") == subprocess.PIPE
    assert not kwargs.get("check")  # the return code is handled, not raised


@BSD_PLATFORMS
def test_bsd_failed_route_command_gives_none(monkeypatch, platform):
    _fake_route(monkeypatch, returncode=1)  # stdout still holds a gateway: the return code decides
    assert gateway.default_gateway(platform=platform) is None


@BSD_PLATFORMS
@pytest.mark.parametrize(
    "error",
    [FileNotFoundError(2, "No such file or directory"), subprocess.TimeoutExpired(gateway.ROUTE_COMMAND, 2)],
    ids=["no-route-binary", "timeout"],
)
def test_bsd_route_command_that_cannot_run_gives_none(monkeypatch, platform, error):
    _fake_route(monkeypatch, error)
    assert gateway.default_gateway(platform=platform) is None


GATEWAY_LINE = "    gateway: 192.168.1.1\n"


@BSD_PLATFORMS
@pytest.mark.parametrize(
    ("padding", "expected"),
    [
        pytest.param(gateway._ROUTE_MAX_CHARS - len(GATEWAY_LINE) - 1, "192.168.1.1", id="line-ends-at-4096"),
        pytest.param(gateway._ROUTE_MAX_CHARS, None, id="line-starts-after-4096"),
    ],
)
def test_bsd_reads_only_the_first_4096_characters_of_the_route_output(monkeypatch, platform, padding, expected):
    assert gateway._ROUTE_MAX_CHARS == 4096
    output = "x" * padding + "\n" + GATEWAY_LINE
    assert parse_route_get(output) == "192.168.1.1"  # read whole, the line would be found
    _fake_route(monkeypatch, output)
    assert gateway.default_gateway(platform=platform) == expected


# --------------------------------------------------------------------------- #
# Linux: reading /proc/net/route
# --------------------------------------------------------------------------- #


def test_linux_reads_the_route_file(monkeypatch, tmp_path):
    route = tmp_path / "route"
    row = f"eth0 00000000 {_proc_hex('192.168.1.1', sys.byteorder)} 0003 0 0 100 00000000 0 0 0"
    route.write_bytes(_proc_table(row).encode("ascii"))
    monkeypatch.setattr(gateway, "PROC_NET_ROUTE", str(route))
    assert gateway.default_gateway(platform="linux") == "192.168.1.1"


def test_linux_non_ascii_interface_name_does_not_break_the_read(monkeypatch, tmp_path):
    route = tmp_path / "route"
    row = f"wl\xff0 00000000 {_proc_hex('192.168.1.1', sys.byteorder)} 0003 0 0 100 00000000 0 0 0"
    route.write_bytes(_proc_table(row).encode("latin-1"))
    monkeypatch.setattr(gateway, "PROC_NET_ROUTE", str(route))
    assert gateway.default_gateway(platform="linux") == "192.168.1.1"


def test_linux_missing_route_file_gives_none(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "PROC_NET_ROUTE", str(tmp_path / "missing"))
    assert gateway.default_gateway(platform="linux") is None


# --------------------------------------------------------------------------- #
# default_gateway(): dispatch and errors
# --------------------------------------------------------------------------- #
BACKENDS = {
    "win32": "_gateway_windows",
    "linux": "_gateway_linux",
    "darwin": "_gateway_bsd",
    "freebsd14": "_gateway_bsd",
}


def _must_not_run(*args, **kwargs):
    raise AssertionError("this backend must not run")


@pytest.mark.parametrize(("platform", "backend"), BACKENDS.items())
def test_default_gateway_asks_the_platforms_backend(monkeypatch, platform, backend):
    for name in set(BACKENDS.values()):
        monkeypatch.setattr(gateway, name, _must_not_run)
    monkeypatch.setattr(gateway, backend, lambda: "192.168.1.1")
    assert gateway.default_gateway(platform=platform) == "192.168.1.1"


@pytest.mark.parametrize("platform", ["aix", "emscripten", "wasi"])
def test_unknown_platform_gives_none_and_reads_nothing(monkeypatch, platform):
    for name in set(BACKENDS.values()):
        monkeypatch.setattr(gateway, name, _must_not_run)
    assert gateway.default_gateway(platform=platform) is None


@pytest.mark.parametrize(("platform", "backend"), BACKENDS.items())
@pytest.mark.parametrize(
    "error",
    [
        OSError(22, "Invalid argument"),
        PermissionError(13, "Permission denied"),
        AttributeError("function 'GetBestRoute2' not found"),
        ValueError("bad table"),
        UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
        ctypes.ArgumentError("argument 4: wrong type"),
        RuntimeError("unexpected"),
        TypeError("bad argument type"),
        OverflowError("int too big to convert"),
    ],
    ids=[
        "os-error",
        "permission",
        "missing-export",
        "value-error",
        "undecodable-output",
        "ctypes-argument-error",
        "runtime-error",
        "type-error",
        "overflow-error",
    ],
)
def test_default_gateway_failing_backend_gives_none(monkeypatch, platform, backend, error):
    def failing():
        raise error

    monkeypatch.setattr(gateway, backend, failing)
    assert gateway.default_gateway(platform=platform) is None


def test_windows_without_iphlpapi_gives_none(monkeypatch):
    monkeypatch.delattr(gateway.ctypes, "WinDLL", raising=False)
    monkeypatch.setattr(gateway, "_netio", functools.cache(gateway._netio.__wrapped__))  # no cached DLL
    assert gateway.default_gateway(platform="win32") is None


# --------------------------------------------------------------------------- #
# Windows: the netioapi.h structs and the route rows
# --------------------------------------------------------------------------- #
# The structs hold 64-bit fields, which MSVC aligns to 8 on 32-bit Windows too: only a 32-bit platform other
# than Windows (i386 Linux aligns them to 4) lays them out differently.
needs_netioapi_layout = pytest.mark.skipif(
    ctypes.alignment(ctypes.c_uint64) != 8,
    reason="netioapi.h layout: 64-bit fields aligned to 8, as on Windows and most other platforms",
)


@needs_netioapi_layout
@pytest.mark.parametrize(
    ("struct", "size"),
    [
        (gateway.SOCKADDR_IN, 16),
        (gateway.SOCKADDR_IN6, 28),
        (gateway.SOCKADDR_INET, 28),
        (gateway.IP_ADDRESS_PREFIX, 32),
        (MIB_IPFORWARD_ROW2, 104),
        (MIB_IPINTERFACE_ROW, 168),
    ],
    ids=lambda value: value.__name__ if isinstance(value, type) else str(value),
)
def test_route_struct_size_matches_netioapi_h(struct, size):
    assert ctypes.sizeof(struct) == size


@needs_netioapi_layout
@pytest.mark.parametrize(
    ("struct", "field", "offset"),
    [
        (MIB_IPFORWARD_TABLE2, "Table", 8),
        (gateway.IP_ADDRESS_PREFIX, "PrefixLength", 28),
        (gateway.SOCKADDR_IN, "sin_addr", 4),
        (MIB_IPFORWARD_ROW2, "InterfaceIndex", 8),
        (MIB_IPFORWARD_ROW2, "DestinationPrefix", 12),
        (MIB_IPFORWARD_ROW2, "NextHop", 44),
        (MIB_IPFORWARD_ROW2, "Metric", 84),
        (MIB_IPFORWARD_ROW2, "Loopback", 92),
        (MIB_IPFORWARD_ROW2, "Origin", 100),
        (MIB_IPINTERFACE_ROW, "Family", 0),
        (MIB_IPINTERFACE_ROW, "InterfaceLuid", 8),
        (MIB_IPINTERFACE_ROW, "InterfaceIndex", 16),
        (MIB_IPINTERFACE_ROW, "Metric", 148),
        (MIB_IPINTERFACE_ROW, "NlMtu", 152),
        (MIB_IPINTERFACE_ROW, "Connected", 156),
    ],
    ids=lambda value: value.__name__ if isinstance(value, type) else str(value),
)
def test_route_struct_field_offset_matches_netioapi_h(struct, field, offset):
    assert getattr(struct, field).offset == offset


def _luid(if_type: int, index: int) -> int:
    # NET_LUID (ifdef.h): the interface type in bits 48-63, its index among that type's interfaces in 24-47.
    return if_type << 48 | index << 24


ETHERNET = _luid(6, 1)  # IF_TYPE_ETHERNET_CSMACD
ETHERNET_2 = _luid(6, 2)  # a second wired adapter (a USB dongle, a dock)
WIFI = _luid(71, 1)  # IF_TYPE_IEEE80211
VPN_TUNNEL = _luid(53, 1)  # IF_TYPE_PROP_VIRTUAL: a WireGuard / Wintun / OpenVPN adapter
IP_TUNNEL = _luid(131, 1)  # IF_TYPE_TUNNEL: an encapsulation tunnel (Teredo, 6to4, IP-HTTPS)
PPP = _luid(23, 1)  # IF_TYPE_PPP: PPPoE dialled by the PC, or a built-in VPN (SSTP, IKEv2, L2TP)
WWAN = _luid(243, 1)  # IF_TYPE_WWANPP: a mobile broadband modem (GSM / LTE)
WWAN2 = _luid(244, 1)  # IF_TYPE_WWANPP2: a mobile broadband modem (CDMA)
LOOPBACK = _luid(24, 1)  # IF_TYPE_SOFTWARE_LOOPBACK
# Interface metrics as Windows gives them (by link speed for Ethernet and Wi-Fi; a VPN client sets its own
# low one so its tunnel wins). The route's own Metric of a DHCP default route is 0: these decide.
INTERFACE_METRICS = {
    ETHERNET: 25, ETHERNET_2: 25, WIFI: 55, VPN_TUNNEL: 5, IP_TUNNEL: 5, PPP: 1, WWAN: 1, WWAN2: 1, LOOPBACK: 75
}
TUNNEL_ADAPTERS = pytest.mark.parametrize("luid", [VPN_TUNNEL, IP_TUNNEL], ids=["prop-virtual", "tunnel"])
# Dial-up links: no router of the user's behind them (PPPoE / a built-in VPN, and mobile broadband modems).
DIAL_UP_ADAPTERS = pytest.mark.parametrize("dial_up", [PPP, WWAN, WWAN2], ids=["ppp", "wwanpp", "wwanpp2"])


def test_interface_types_are_the_ipifcons_h_values():
    assert (IF_TYPE_PPP, IF_TYPE_PROP_VIRTUAL, IF_TYPE_TUNNEL) == (23, 53, 131)
    assert (IF_TYPE_WWANPP, IF_TYPE_WWANPP2) == (243, 244)
    assert gateway._DIAL_UP_TYPES == {IF_TYPE_PPP, IF_TYPE_WWANPP, IF_TYPE_WWANPP2}
    assert gateway._TUNNEL_TYPES == {IF_TYPE_PROP_VIRTUAL, IF_TYPE_TUNNEL}


@pytest.mark.parametrize(
    ("luid", "expected"),
    [
        pytest.param(ETHERNET, 6, id="ethernet"),
        pytest.param(WIFI, 71, id="wifi"),
        pytest.param(PPP, IF_TYPE_PPP, id="ppp"),
        pytest.param(WWAN, IF_TYPE_WWANPP, id="wwanpp"),
        pytest.param(WWAN2, IF_TYPE_WWANPP2, id="wwanpp2"),
        pytest.param(VPN_TUNNEL, IF_TYPE_PROP_VIRTUAL, id="prop-virtual"),
        pytest.param(IP_TUNNEL, IF_TYPE_TUNNEL, id="tunnel"),
        pytest.param(_luid(23, 0xFFFFFF), IF_TYPE_PPP, id="largest-index"),  # the index never leaks into the type
        pytest.param(_luid(6, 1) | 0xFFFFFF, 6, id="reserved-bits-set"),  # the low 24 bits are reserved
        pytest.param(_luid(0xFFFF, 0xFFFFFF) | 0xFFFFFF, 0xFFFF, id="all-ones"),
        pytest.param(0, 0, id="zero"),
    ],
)
def test_interface_type_is_the_top_16_bits_of_the_luid(luid, expected):
    assert interface_type(luid) == expected


CONNECTED = {luid: (metric, True) for luid, metric in INTERFACE_METRICS.items()}  # for _FakeIphlpapi
ROUTER = (192, 168, 1, 1)  # the Ethernet side's router
OTHER_ROUTER = (10, 0, 0, 1)  # another network's router (Wi-Fi, the second adapter)


def _row(
    next_hop: tuple[int, int, int, int] = ROUTER,
    *,
    luid: int = ETHERNET,
    prefix_length: int = 0,
    metric: int = 0,
    family: int = AF_INET,
    next_hop_family: int | None = None,
    loopback: bool = False,
) -> MIB_IPFORWARD_ROW2:
    row = MIB_IPFORWARD_ROW2()
    row.InterfaceLuid = luid
    row.DestinationPrefix.PrefixLength = prefix_length
    row.DestinationPrefix.Prefix.si_family = family
    row.NextHop.Ipv4.sin_family = family if next_hop_family is None else next_hop_family
    row.NextHop.Ipv4.sin_addr[:] = bytes(next_hop)
    row.Metric = metric
    row.Loopback = loopback
    return row


ON_LINK = (0, 0, 0, 0)


def test_route_gateway_reads_the_default_routes_next_hop():
    assert route_gateway(_row((192, 168, 1, 1))) == "192.168.1.1"


@pytest.mark.parametrize(
    "row",
    [
        pytest.param(_row(prefix_length=1), id="vpn-half"),
        pytest.param(_row(prefix_length=32), id="host-route"),
        pytest.param(_row(ON_LINK), id="on-link"),
        pytest.param(_row((127, 0, 0, 1)), id="next-hop-loopback"),
        pytest.param(_row((169, 254, 0, 1)), id="next-hop-link-local"),
        pytest.param(_row(loopback=True), id="loopback-route"),
        pytest.param(_row(family=AF_INET6), id="ipv6-family"),
        pytest.param(_row(next_hop_family=AF_INET6), id="ipv6-next-hop"),
        pytest.param(_row(next_hop_family=0), id="no-next-hop-family"),
    ],
)
def test_route_gateway_refuses_anything_but_an_ipv4_default_with_a_next_hop(row):
    assert route_gateway(row) is None


ETHERNET_DEFAULT = _row(ROUTER, luid=ETHERNET)  # route metric 0 + interface 25
WIFI_DEFAULT = _row(OTHER_ROUTER, luid=WIFI)  # route metric 0 + interface 55


@pytest.mark.parametrize(
    "rows",
    [[WIFI_DEFAULT, ETHERNET_DEFAULT], [ETHERNET_DEFAULT, WIFI_DEFAULT]],
    ids=["wifi-first", "ethernet-first"],
)
def test_pick_gateway_ethernet_beats_wifi_although_both_route_metrics_are_0(rows):
    assert pick_gateway(rows, INTERFACE_METRICS.get) == "192.168.1.1"


@pytest.mark.parametrize(
    "rows",
    [
        [_row(ROUTER, luid=ETHERNET, metric=40), WIFI_DEFAULT],
        [WIFI_DEFAULT, _row(ROUTER, luid=ETHERNET, metric=40)],
    ],
    ids=["ethernet-first", "wifi-first"],
)
def test_pick_gateway_compares_route_metric_plus_interface_metric(rows):
    # Ethernet 40 + 25 = 65 loses to Wi-Fi 0 + 55 = 55: neither part alone decides.
    assert pick_gateway(rows, INTERFACE_METRICS.get) == "10.0.0.1"


SECOND_ETHERNET_DEFAULT = _row(OTHER_ROUTER, luid=ETHERNET_2)  # 0 + 25, as Ethernet's
ETHERNET_DEFAULT_METRIC_30 = _row(ROUTER, luid=ETHERNET, metric=30)  # 30 + 25, as Wi-Fi's 0 + 55


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        pytest.param([ETHERNET_DEFAULT, SECOND_ETHERNET_DEFAULT], "192.168.1.1", id="same-interface-metric"),
        pytest.param([SECOND_ETHERNET_DEFAULT, ETHERNET_DEFAULT], "10.0.0.1", id="same-interface-metric-swapped"),
        pytest.param([ETHERNET_DEFAULT_METRIC_30, WIFI_DEFAULT], "192.168.1.1", id="same-sum"),
        pytest.param([WIFI_DEFAULT, ETHERNET_DEFAULT_METRIC_30], "10.0.0.1", id="same-sum-swapped"),
    ],
)
def test_pick_gateway_tie_keeps_the_first_row(rows, expected):
    assert pick_gateway(rows, INTERFACE_METRICS.get) == expected


@pytest.mark.parametrize(
    ("wifi_luid", "metrics"),
    [
        pytest.param(WIFI, {**INTERFACE_METRICS, WIFI: None}, id="disconnected"),
        pytest.param(_luid(71, 9), INTERFACE_METRICS, id="unknown-interface"),
    ],
)
def test_pick_gateway_skips_a_route_on_an_interface_without_a_metric(wifi_luid, metrics):
    # Listed first with route metric 0: taken as metric 0 (or as a tie), it would win.
    rows = [_row(OTHER_ROUTER, luid=wifi_luid), ETHERNET_DEFAULT]
    assert pick_gateway(rows, metrics.get) == "192.168.1.1"


def test_pick_gateway_interface_metric_0_is_a_metric_not_a_missing_one():
    rows = [WIFI_DEFAULT, ETHERNET_DEFAULT]
    assert pick_gateway(rows, {ETHERNET: 0, WIFI: 55}.get) == "192.168.1.1"


def test_pick_gateway_without_any_interface_metric_gives_none():
    assert pick_gateway([WIFI_DEFAULT, ETHERNET_DEFAULT], lambda luid: None) is None


def test_pick_gateway_skips_a_wireguard_on_link_default_on_a_low_metric_tunnel():
    rows = [_row(ON_LINK, luid=VPN_TUNNEL), ETHERNET_DEFAULT]  # 0 + 5 would beat 0 + 25
    assert pick_gateway(rows, INTERFACE_METRICS.get) == "192.168.1.1"


def _recording(metrics: dict[int, int | None]) -> tuple[list[int], Callable[[int], int | None]]:
    """An `interface_metric` that answers from `metrics` and records every LUID it is asked about."""
    asked: list[int] = []

    def metric(luid: int) -> int | None:
        asked.append(luid)
        return metrics.get(luid)

    return asked, metric


@TUNNEL_ADAPTERS
@pytest.mark.parametrize("first", [True, False], ids=["listed-first", "listed-last"])
def test_pick_gateway_skips_a_default_with_a_next_hop_on_a_virtual_or_tunnel_adapter(luid, first):
    # Route metric 0 + an interface metric of 5 would beat Ethernet's 0 + 25: the adapter's type decides.
    other = _row((10, 8, 0, 1), luid=luid)
    rows = [other, ETHERNET_DEFAULT] if first else [ETHERNET_DEFAULT, other]
    asked = []

    def metric(row_luid):
        asked.append(row_luid)
        return INTERFACE_METRICS.get(row_luid)

    assert pick_gateway(rows, metric) == "192.168.1.1"
    assert asked == [ETHERNET]  # skipped before its interface is looked up


@TUNNEL_ADAPTERS
def test_pick_gateway_with_only_virtual_or_tunnel_defaults_gives_none(luid):
    assert pick_gateway([_row((10, 8, 0, 1), luid=luid, metric=0)], INTERFACE_METRICS.get) is None


# A dial-up default: PPPoE dialled by the PC (or a built-in VPN), or a mobile broadband modem. It is ranked like any
# default, and when it wins there is no router: the traffic leaves through the dial-up link, and Ethernet's gateway
# is not on the path.
DIAL_UP_DEFAULTS = pytest.mark.parametrize(
    "next_hop",
    [(10, 20, 30, 1), (203, 0, 113, 1), ON_LINK],
    ids=["private-next-hop", "public-next-hop", "on-link"],
)


@DIAL_UP_ADAPTERS
@DIAL_UP_DEFAULTS
@pytest.mark.parametrize("first", [True, False], ids=["listed-first", "listed-last"])
def test_pick_gateway_lower_metric_dial_up_default_wins_and_gives_none(dial_up, next_hop, first):
    link = _row(next_hop, luid=dial_up)  # 0 + 1 beats Ethernet's 0 + 25
    rows = [link, ETHERNET_DEFAULT] if first else [ETHERNET_DEFAULT, link]
    asked, metric = _recording(INTERFACE_METRICS)
    assert pick_gateway(rows, metric) is None
    assert asked == ([dial_up, ETHERNET] if first else [ETHERNET, dial_up])  # the dial-up interface IS looked up


@DIAL_UP_ADAPTERS
@DIAL_UP_DEFAULTS
@pytest.mark.parametrize("first", [True, False], ids=["listed-first", "listed-last"])
def test_pick_gateway_higher_metric_dial_up_default_loses_to_the_ethernet_router(dial_up, next_hop, first):
    link = _row(next_hop, luid=dial_up, metric=50)  # 50 + 1 loses to Ethernet's 0 + 25
    rows = [link, ETHERNET_DEFAULT] if first else [ETHERNET_DEFAULT, link]
    asked, metric = _recording(INTERFACE_METRICS)
    assert pick_gateway(rows, metric) == "192.168.1.1"
    assert sorted(asked) == sorted([dial_up, ETHERNET])


@DIAL_UP_ADAPTERS
@pytest.mark.parametrize("disconnected", [True, False], ids=["disconnected", "unknown-interface"])
@DIAL_UP_DEFAULTS
def test_pick_gateway_dial_up_default_on_an_interface_without_a_metric_is_skipped(dial_up, disconnected, next_hop):
    # Listed first with route metric 0: taken as metric 0 (or as a tie), it would win and give None.
    luid = dial_up if disconnected else _luid(interface_type(dial_up), 9)
    metrics = {**INTERFACE_METRICS, dial_up: None} if disconnected else INTERFACE_METRICS
    rows = [_row(next_hop, luid=luid), ETHERNET_DEFAULT]
    assert pick_gateway(rows, metrics.get) == "192.168.1.1"


@DIAL_UP_ADAPTERS
@pytest.mark.parametrize(
    ("first", "expected"), [(True, None), (False, "192.168.1.1")], ids=["dial-up-first", "ethernet-first"]
)
def test_pick_gateway_dial_up_tie_keeps_the_first_row(dial_up, first, expected):
    link = _row(ON_LINK, luid=dial_up, metric=24)  # 24 + 1 = Ethernet's 0 + 25
    rows = [link, ETHERNET_DEFAULT] if first else [ETHERNET_DEFAULT, link]
    assert pick_gateway(rows, INTERFACE_METRICS.get) == expected


NOT_DEFAULT_ROUTES = {
    "vpn-half": {"next_hop": (10, 20, 30, 1), "prefix_length": 1},
    "on-link-half": {"next_hop": ON_LINK, "prefix_length": 1},
    "host-route": {"next_hop": (10, 20, 30, 1), "prefix_length": 32},
    "loopback-route": {"next_hop": (10, 20, 30, 1), "loopback": True},
    "ipv6-family": {"next_hop": (10, 20, 30, 1), "family": AF_INET6},
}


@DIAL_UP_ADAPTERS
@pytest.mark.parametrize("route", NOT_DEFAULT_ROUTES.values(), ids=NOT_DEFAULT_ROUTES.keys())
def test_pick_gateway_skips_a_dial_up_route_that_is_not_the_default(dial_up, route):
    # A built-in VPN's split routes don't carry the internet's traffic: the router stays on the path.
    link = _row(route["next_hop"], luid=dial_up, **{k: v for k, v in route.items() if k != "next_hop"})
    asked, metric = _recording(INTERFACE_METRICS)
    assert pick_gateway([link, ETHERNET_DEFAULT], metric) == "192.168.1.1"
    assert asked == [ETHERNET]  # skipped before its interface is looked up


@DIAL_UP_ADAPTERS
@DIAL_UP_DEFAULTS
def test_pick_gateway_with_only_a_dial_up_default_gives_none(dial_up, next_hop):
    asked, metric = _recording(INTERFACE_METRICS)
    assert pick_gateway([_row(next_hop, luid=dial_up)], metric) is None
    assert asked == [dial_up]


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        pytest.param(_row(), True, id="default-with-next-hop"),
        pytest.param(_row(ON_LINK), True, id="on-link-default"),
        pytest.param(_row(ON_LINK, luid=PPP), True, id="ppp-on-link-default"),
        pytest.param(_row(prefix_length=1), False, id="vpn-half"),
        pytest.param(_row(prefix_length=32), False, id="host-route"),
        pytest.param(_row(loopback=True), False, id="loopback-route"),
        pytest.param(_row(family=AF_INET6), False, id="ipv6-family"),
    ],
)
def test_is_default_route_is_any_ipv4_0_0_0_0_slash_0_that_is_not_loopback(row, expected):
    assert gateway._is_default_route(row) is expected


def test_pick_gateway_skips_openvpn_halves_and_local_routes():
    rows = [
        _row((127, 0, 0, 1), luid=LOOPBACK, prefix_length=8, metric=256, loopback=True),  # 127.0.0.0/8
        _row(ON_LINK, luid=ETHERNET, prefix_length=24, metric=256),  # 192.168.1.0/24, on-link
        _row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1),  # 0.0.0.0/1 via the tunnel
        _row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1),  # 128.0.0.0/1 via the tunnel
        ETHERNET_DEFAULT,
    ]
    assert pick_gateway(rows, INTERFACE_METRICS.get) == "192.168.1.1"


def test_pick_gateway_asks_only_for_the_interfaces_of_default_routes_with_a_next_hop():
    # Each answer is a GetIpInterfaceEntry call: the halves, the on-link and the local routes need none.
    asked = []

    def metric(luid):
        asked.append(luid)
        return INTERFACE_METRICS.get(luid)

    rows = [
        _row((127, 0, 0, 1), luid=LOOPBACK, prefix_length=8, loopback=True),
        _row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1),
        _row(ON_LINK, luid=VPN_TUNNEL),
        WIFI_DEFAULT,
        ETHERNET_DEFAULT,
    ]
    assert pick_gateway(rows, metric) == "192.168.1.1"
    assert asked == [WIFI, ETHERNET]


@pytest.mark.parametrize(
    "rows",
    [[], [_row(ON_LINK)], [_row(prefix_length=1), _row(prefix_length=1)]],
    ids=["empty", "on-link-only", "halves-only"],
)
def test_pick_gateway_without_a_default_next_hop_gives_none(rows):
    assert pick_gateway(rows, INTERFACE_METRICS.get) is None


# --------------------------------------------------------------------------- #
# Windows: GetBestRoute2 first, the forward table only behind a VPN or a tunnel
# --------------------------------------------------------------------------- #
TABLE_BEHIND_VPN = [_row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1), ETHERNET_DEFAULT]


def _fake_windows(
    monkeypatch, best: MIB_IPFORWARD_ROW2 | None, table: list[MIB_IPFORWARD_ROW2] | None
) -> tuple[list, _FakeIphlpapi]:
    lib, calls = _FakeIphlpapi([], interfaces=CONNECTED), []  # answers the interface lookups

    def best_route(got):
        assert got is lib
        calls.append("best")
        return best

    def forward_table(got):
        if table is None:
            raise AssertionError("the forward table must not be read")
        assert got is lib
        calls.append("table")
        return table

    monkeypatch.setattr(gateway, "_netio", lambda: lib)
    monkeypatch.setattr(gateway, "_best_route", best_route)
    monkeypatch.setattr(gateway, "_forward_table", forward_table)
    return calls, lib


def test_windows_default_best_route_skips_the_table(monkeypatch):
    calls, lib = _fake_windows(monkeypatch, best=_row(ROUTER), table=None)
    assert gateway.default_gateway(platform="win32") == "192.168.1.1"
    assert calls == ["best"]
    assert lib.interface_calls == []  # GetBestRoute2 has applied the interface metrics already


@pytest.mark.parametrize(
    "best",
    [
        pytest.param(_row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1), id="vpn-half"),
        pytest.param(_row(ON_LINK, luid=VPN_TUNNEL), id="tunnel-on-link-default"),
        pytest.param(None, id="no-best-route"),
    ],
)
def test_windows_falls_back_to_the_table(monkeypatch, best):
    calls, lib = _fake_windows(monkeypatch, best=best, table=TABLE_BEHIND_VPN)
    assert gateway._gateway_windows() == "192.168.1.1"
    assert calls == ["best", "table"]
    assert [call[2:] for call in lib.interface_calls if call[0] == "get"] == [(AF_INET, ETHERNET)]


def test_windows_table_without_a_default_gives_none(monkeypatch):
    _fake_windows(monkeypatch, best=_row(prefix_length=1), table=[_row(prefix_length=1)])
    assert gateway.default_gateway(platform="win32") is None


def test_windows_table_with_every_interface_down_gives_none(monkeypatch):
    calls, lib = _fake_windows(monkeypatch, best=None, table=[WIFI_DEFAULT, ETHERNET_DEFAULT])
    lib.interfaces = {WIFI: (55, False), ETHERNET: (25, False)}
    assert gateway._gateway_windows() is None
    assert calls == ["best", "table"]


BEST_DIAL_UP_ROUTES = {
    "next-hop": {"next_hop": (10, 20, 30, 1)},
    "public-next-hop": {"next_hop": (203, 0, 113, 1)},
    "on-link": {"next_hop": ON_LINK},
    "vpn-half": {"next_hop": (10, 20, 30, 1), "prefix_length": 1},
}


@DIAL_UP_ADAPTERS
@pytest.mark.parametrize("route", BEST_DIAL_UP_ROUTES.values(), ids=BEST_DIAL_UP_ROUTES.keys())
def test_windows_best_route_on_a_dial_up_link_gives_none_without_reading_the_table(monkeypatch, dial_up, route):
    # PPPoE dialled by the PC (or a built-in VPN, the same type) or a mobile broadband modem: Ethernet's gateway is
    # often the provider's LAN, and the peer is the provider's or the operator's.
    best = _row(route["next_hop"], luid=dial_up, prefix_length=route.get("prefix_length", 0))
    calls, lib = _fake_windows(monkeypatch, best=best, table=None)  # reading the table would fail the test
    assert gateway.default_gateway(platform="win32") is None
    assert calls == ["best"]
    assert lib.interface_calls == []


@pytest.mark.parametrize("luid", [VPN_TUNNEL, IP_TUNNEL], ids=["prop-virtual", "tunnel"])
def test_windows_best_route_with_a_next_hop_on_a_virtual_or_tunnel_adapter_falls_back_to_the_table(monkeypatch, luid):
    # WireGuard's own default via its peer: the router the tunnel runs over is in the table, on Ethernet.
    tunnel_default = _row((10, 8, 0, 1), luid=luid)
    calls, lib = _fake_windows(monkeypatch, best=tunnel_default, table=[tunnel_default, ETHERNET_DEFAULT])
    assert gateway._gateway_windows() == "192.168.1.1"
    assert calls == ["best", "table"]
    assert [call[2:] for call in lib.interface_calls if call[0] == "get"] == [(AF_INET, ETHERNET)]


def test_windows_best_route_on_wifi_is_taken_without_the_table(monkeypatch):
    calls, lib = _fake_windows(monkeypatch, best=WIFI_DEFAULT, table=None)
    assert gateway._gateway_windows() == "10.0.0.1"
    assert calls == ["best"]
    assert lib.interface_calls == []


class _FakeIphlpapi:
    # Stands in for iphlpapi.dll: GetIpForwardTable2 hands out a table it owns, FreeMibTable wipes it, and
    # GetIpInterfaceEntry answers from `interfaces` (LUID -> (metric, connected)).
    def __init__(
        self,
        rows: list[MIB_IPFORWARD_ROW2],
        status: int = NO_ERROR,
        *,
        null: bool = False,
        interfaces: dict[int, tuple[int, bool]] | None = None,
    ):
        self.rows, self.status, self.null = rows, status, null
        self.families: list[int] = []
        self.freed: list[int] = []
        self.best: MIB_IPFORWARD_ROW2 | None = None
        self.probes: list[tuple[int, bytes]] = []
        self.interfaces = interfaces or {}
        self.interface_calls: list[tuple] = []  # ("init", row address) / ("get", row address, family, luid)
        row_size = ctypes.sizeof(MIB_IPFORWARD_ROW2)
        size = max(MIB_IPFORWARD_TABLE2.Table.offset + len(rows) * row_size, ctypes.sizeof(MIB_IPFORWARD_TABLE2))
        self.buffer = (ctypes.c_uint64 * (size // 8 + 1))()  # 8-aligned, like the DLL's heap
        table = MIB_IPFORWARD_TABLE2.from_buffer(self.buffer)
        table.NumEntries = len(rows)
        start = ctypes.addressof(self.buffer) + MIB_IPFORWARD_TABLE2.Table.offset
        for i, row in enumerate(rows):
            ctypes.memmove(start + i * row_size, ctypes.addressof(row), row_size)
        self.table = table

    def GetIpForwardTable2(self, family, table_ref):
        self.families.append(family)
        if self.status == NO_ERROR and not self.null:
            table_ref._obj.contents = self.table
        return self.status

    def FreeMibTable(self, table):
        self.freed.append(ctypes.addressof(table.contents))
        ctypes.memset(self.buffer, 0xFF, ctypes.sizeof(self.buffer))

    def GetBestRoute2(self, luid, index, source, dest_ref, options, row_ref, source_ref):
        dest = dest_ref._obj
        self.probes.append((dest.si_family, bytes(dest.Ipv4.sin_addr)))
        if self.best is None:
            return 1231  # ERROR_NETWORK_UNREACHABLE
        ctypes.memmove(ctypes.addressof(row_ref._obj), ctypes.addressof(self.best), ctypes.sizeof(self.best))
        return NO_ERROR

    def InitializeIpInterfaceEntry(self, row_ref):
        row = row_ref._obj
        assert isinstance(row, MIB_IPINTERFACE_ROW)
        # What the real one leaves (read once on Windows 11): Family and LUID 0, Metric and Connected all ones.
        # A caller that set Family or the LUID before this call loses them, and the lookup fails.
        ctypes.memset(ctypes.addressof(row), 0, ctypes.sizeof(row))
        row.Metric, row.Connected = 0xFFFFFFFF, 0xFF
        self.interface_calls.append(("init", ctypes.addressof(row)))

    def GetIpInterfaceEntry(self, row_ref):
        row = row_ref._obj
        assert isinstance(row, MIB_IPINTERFACE_ROW)
        self.interface_calls.append(("get", ctypes.addressof(row), row.Family, row.InterfaceLuid))
        if row.Family != AF_INET:
            return ERROR_INVALID_PARAMETER
        if row.InterfaceLuid not in self.interfaces:
            return ERROR_NOT_FOUND  # the row keeps Initialize's values, Connected 0xFF included
        row.Metric, connected = self.interfaces[row.InterfaceLuid]
        row.Connected = int(connected)
        return NO_ERROR


def _route_view(row: MIB_IPFORWARD_ROW2) -> tuple[int, int, int, bytes]:
    return row.InterfaceLuid, row.DestinationPrefix.PrefixLength, row.Metric, bytes(row.NextHop.Ipv4.sin_addr)


def test_forward_table_copies_every_row_before_freeing_it():
    rows = [_row((127, 0, 0, 1), luid=LOOPBACK, prefix_length=8, metric=256), *TABLE_BEHIND_VPN]
    lib = _FakeIphlpapi(rows)
    got = gateway._forward_table(lib)
    assert lib.families == [AF_INET]
    assert lib.freed == [ctypes.addressof(lib.buffer)]
    assert [_route_view(row) for row in got] == [_route_view(row) for row in rows]  # the table is wiped by now
    assert pick_gateway(got, INTERFACE_METRICS.get) == "192.168.1.1"


def test_forward_table_empty_table_gives_no_rows():
    lib = _FakeIphlpapi([])
    assert gateway._forward_table(lib) == []
    assert lib.freed == [ctypes.addressof(lib.buffer)]


@pytest.mark.parametrize(("status", "null"), [(8, False), (NO_ERROR, True)], ids=["error", "null-table"])
def test_forward_table_failure_gives_no_rows_and_frees_nothing(status, null):
    lib = _FakeIphlpapi(TABLE_BEHIND_VPN, status, null=null)
    assert gateway._forward_table(lib) == []
    assert lib.freed == []


def test_best_route_asks_for_the_route_to_the_probe_address():
    lib = _FakeIphlpapi([])
    lib.best = _row((192, 168, 1, 1), metric=25)
    best = gateway._best_route(lib)
    assert lib.probes == [(AF_INET, bytes((1, 1, 1, 1)))]
    assert best is not None
    assert _route_view(best) == _route_view(lib.best)
    assert route_gateway(best) == "192.168.1.1"


def test_best_route_failure_gives_none():
    lib = _FakeIphlpapi([])
    assert gateway._best_route(lib) is None


# --------------------------------------------------------------------------- #
# Windows: the interface metric (GetIpInterfaceEntry)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("metric", [25, 0, 9999], ids=["automatic", "zero", "manual-maximum"])
def test_interface_metric_reads_a_connected_interfaces_metric(metric):
    lib = _FakeIphlpapi([], interfaces={ETHERNET: (metric, True)})
    assert gateway._interface_metric(lib, ETHERNET) == metric


def test_interface_metric_of_an_unknown_interface_is_none():
    # The failed lookup leaves Connected 0xFF and Metric 0xFFFFFFFF in the row: only the status tells.
    lib = _FakeIphlpapi([], interfaces={ETHERNET: (25, True)})
    assert gateway._interface_metric(lib, WIFI) is None
    assert lib.interface_calls[-1][2:] == (AF_INET, WIFI)


def test_interface_metric_of_a_disconnected_interface_is_none():
    lib = _FakeIphlpapi([], interfaces={WIFI: (55, False)})
    assert gateway._interface_metric(lib, WIFI) is None


def test_interface_metric_initializes_the_row_then_asks_for_the_luids_ipv4_entry():
    lib = _FakeIphlpapi([], interfaces=CONNECTED)
    assert gateway._interface_metric(lib, VPN_TUNNEL) == 5
    (init, init_row), (get, get_row, family, luid) = lib.interface_calls
    assert (init, get) == ("init", "get")
    assert get_row == init_row  # the row Initialize filled is the one sent
    assert (family, luid) == (AF_INET, VPN_TUNNEL)


def test_windows_fallback_through_the_dll_ranks_by_interface_metric(monkeypatch):
    # Behind a VPN's split routes: Wi-Fi's default is listed first, both route metrics are 0.
    table = [
        _row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1),  # 0.0.0.0/1
        _row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1),  # 128.0.0.0/1
        WIFI_DEFAULT,
        ETHERNET_DEFAULT,
    ]
    lib = _FakeIphlpapi(table, interfaces=CONNECTED)
    lib.best = table[0]  # GetBestRoute2 picks the VPN's half
    monkeypatch.setattr(gateway, "_netio", lambda: lib)
    assert gateway._gateway_windows() == "192.168.1.1"
    assert lib.probes == [(AF_INET, bytes((1, 1, 1, 1)))]
    assert lib.families == [AF_INET]
    assert lib.freed == [ctypes.addressof(lib.buffer)]
    assert [call[2:] for call in lib.interface_calls if call[0] == "get"] == [(AF_INET, WIFI), (AF_INET, ETHERNET)]


PROVIDER_LAN = (10, 77, 0, 1)  # the gateway of the Ethernet adapter the PPPoE link runs over: the provider's LAN


@pytest.mark.parametrize(
    "wireguard",
    [
        pytest.param(_row((10, 8, 0, 1), luid=VPN_TUNNEL), id="tunnel-next-hop"),
        pytest.param(_row(ON_LINK, luid=VPN_TUNNEL), id="tunnel-on-link"),
        pytest.param(_row((10, 8, 0, 1), luid=VPN_TUNNEL, prefix_length=1), id="tunnel-half"),
    ],
)
@DIAL_UP_ADAPTERS
def test_windows_wireguard_over_a_dial_up_link_gives_none(monkeypatch, wireguard, dial_up):
    # GetBestRoute2 picks the WireGuard tunnel, so the table is read: the PPPoE (or modem) default wins there
    # (0 + 1 against Ethernet's 0 + 25), and Ethernet's gateway, the provider's LAN, is not on the path.
    table = [
        wireguard,
        _row(ON_LINK, luid=dial_up),
        _row(PROVIDER_LAN, luid=ETHERNET),
    ]
    lib = _FakeIphlpapi(table, interfaces=CONNECTED)
    lib.best = wireguard
    monkeypatch.setattr(gateway, "_netio", lambda: lib)
    assert gateway._gateway_windows() is None
    assert lib.probes == [(AF_INET, bytes((1, 1, 1, 1)))]
    assert lib.families == [AF_INET]  # the table was read
    assert lib.freed == [ctypes.addressof(lib.buffer)]
    looked_up = [call[2:] for call in lib.interface_calls if call[0] == "get"]
    assert looked_up == [(AF_INET, dial_up), (AF_INET, ETHERNET)]


@DIAL_UP_ADAPTERS
def test_windows_wireguard_over_ethernet_with_a_disconnected_dial_up_link_finds_the_router(monkeypatch, dial_up):
    # The same PC with its PPPoE connection (or modem) down: the table's Ethernet router is the way out again.
    table = [_row((10, 8, 0, 1), luid=VPN_TUNNEL), _row(ON_LINK, luid=dial_up), ETHERNET_DEFAULT]
    lib = _FakeIphlpapi(table, interfaces={**CONNECTED, dial_up: (1, False)})
    lib.best = table[0]
    monkeypatch.setattr(gateway, "_netio", lambda: lib)
    assert gateway._gateway_windows() == "192.168.1.1"


# --------------------------------------------------------------------------- #
# Windows: iphlpapi.dll is loaded from System32 only
# --------------------------------------------------------------------------- #
LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800


class _AnyDll:
    # A loaded DLL as the loaders use it: every export takes argtypes and restype.
    def __getattr__(self, name):
        export = types.SimpleNamespace()
        setattr(self, name, export)
        return export


def _record_dll_loads(monkeypatch) -> list[tuple[str, int | None]]:
    loads = []

    def fake_windll(name, mode=0, handle=None, use_errno=False, use_last_error=False, winmode=None):  # CDLL's
        loads.append((name, winmode))
        return _AnyDll()

    monkeypatch.setattr(ctypes, "WinDLL", fake_windll, raising=False)  # there is no WinDLL off Windows
    return loads


@pytest.fixture
def uncached_netio():
    gateway._netio.cache_clear()
    yield
    gateway._netio.cache_clear()  # no fake DLL left for later tests


@pytest.mark.usefixtures("uncached_netio")
def test_gateway_loads_iphlpapi_from_system32_only(monkeypatch):
    loads = _record_dll_loads(monkeypatch)
    lib = gateway._netio()
    assert isinstance(lib, _AnyDll)
    assert gateway._netio() is lib  # loaded once
    assert loads == [("iphlpapi.dll", LOAD_LIBRARY_SEARCH_SYSTEM32)]


def test_ping_loads_iphlpapi_from_system32_only(monkeypatch):
    monkeypatch.setattr(icmp, "_iphlpapi", None)  # restored after the test, fake DLL and all
    loads = _record_dll_loads(monkeypatch)
    lib = icmp._load_iphlpapi()
    assert isinstance(lib, _AnyDll)
    assert icmp._load_iphlpapi() is lib  # loaded once
    assert loads == [("iphlpapi.dll", LOAD_LIBRARY_SEARCH_SYSTEM32)]


# --------------------------------------------------------------------------- #
# Windows only: the real routing table (read locally, no packet is sent)
# --------------------------------------------------------------------------- #
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="reads the Windows routing table")


@windows_only
def test_windows_default_gateway_is_none_or_a_strict_ipv4_address():
    found = gateway.default_gateway()
    assert found is None or gateway_ip(found) == found


@windows_only
def test_windows_forward_table_rows_line_up_with_the_api():
    rows = gateway._forward_table(gateway._netio())
    assert rows, "every Windows PC has the loopback routes"
    assert all(row.DestinationPrefix.Prefix.si_family == AF_INET for row in rows)
    assert all(row.NextHop.si_family == AF_INET for row in rows)
    assert all(row.DestinationPrefix.PrefixLength <= 32 for row in rows)
    prefixes = {(bytes(row.DestinationPrefix.Prefix.Ipv4.sin_addr), row.DestinationPrefix.PrefixLength) for row in rows}
    assert (bytes((127, 0, 0, 0)), 8) in prefixes


@windows_only
def test_windows_interface_metric_of_the_best_route_is_none_or_a_plausible_number():
    lib = gateway._netio()
    best = gateway._best_route(lib)
    if best is None:
        pytest.skip("this PC has no route to the internet")
    metric = gateway._interface_metric(lib, best.InterfaceLuid)
    assert metric is None or (type(metric) is int and 0 <= metric <= 10000)


@windows_only
def test_windows_interface_row_lines_up_with_the_api():
    # The same interface seen through both structs: its index sits at offset 16 here and 8 in the route row,
    # and a shifted NlMtu (next to Metric) would read a neighbouring field.
    lib = gateway._netio()
    best = gateway._best_route(lib)
    if best is None:
        pytest.skip("this PC has no route to the internet")
    row = MIB_IPINTERFACE_ROW()
    lib.InitializeIpInterfaceEntry(ctypes.byref(row))
    row.Family, row.InterfaceLuid = AF_INET, best.InterfaceLuid
    if lib.GetIpInterfaceEntry(ctypes.byref(row)) != NO_ERROR:
        pytest.skip("the best route's interface has no IPv4 entry")
    assert (row.Family, row.InterfaceLuid, row.InterfaceIndex) == (AF_INET, best.InterfaceLuid, best.InterfaceIndex)
    assert 68 <= row.NlMtu <= 65535  # IPv4's minimum MTU (RFC 791) up to the largest packet
    assert row.Connected in (0, 1)

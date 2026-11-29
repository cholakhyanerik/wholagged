"""The default gateway: the address filter, /proc/net/route, `route -n get`, the Windows route structs."""

from __future__ import annotations

import ctypes
import functools
import ipaddress
import subprocess
import sys
import types

import pytest

from wholagged import gateway, icmp
from wholagged.gateway import (
    AF_INET,
    MIB_IPFORWARD_ROW2,
    MIB_IPFORWARD_TABLE2,
    MIB_IPINTERFACE_ROW,
    NO_ERROR,
    gateway_ip,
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


def test_proc_route_on_link_default_with_a_lower_metric_is_skipped():
    ppp0 = "ppp0 00000000 00000000 0001 0 0 0 00000000 0 0 0"
    assert parse_proc_net_route(_proc_table(ppp0, ETH0_DEFAULT), byteorder="little") == "192.168.1.1"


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
        pytest.param("eth0 00000000 0100000A 0003 0 0 0", id="short-row"),
        pytest.param("eth0", id="iface-only"),
        pytest.param("", id="blank-line"),
    ],
)
def test_proc_route_skips_a_malformed_row(row):
    # Each row has metric 0 and a gateway other than eth0's: if it were taken, it would beat eth0's metric 100.
    assert parse_proc_net_route(_proc_table(row), byteorder="little") is None
    assert parse_proc_net_route(_proc_table(row, ETH0_DEFAULT), byteorder="little") == "192.168.1.1"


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
    ],
    ids=["os-error", "permission", "missing-export", "value-error", "undecodable-output"],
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
LOOPBACK = _luid(24, 1)  # IF_TYPE_SOFTWARE_LOOPBACK
# Interface metrics as Windows gives them (by link speed for Ethernet and Wi-Fi; a VPN client sets its own
# low one so its tunnel wins). The route's own Metric of a DHCP default route is 0: these decide.
INTERFACE_METRICS = {ETHERNET: 25, ETHERNET_2: 25, WIFI: 55, VPN_TUNNEL: 5, LOOPBACK: 75}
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

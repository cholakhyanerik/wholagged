"""The default gateway (the home router) address, to tell a Wi-Fi/router problem from a provider one.

`default_gateway()` returns the IPv4 address of the next hop of the default route, or None when it is
unknown. It sends no packets: it only reads the system's routing table.

- Windows: `GetBestRoute2` (iphlpapi.dll, via ctypes) gives the route that traffic to the internet takes,
  with the interface metrics applied. When that route is not a plain default route with a next hop on a
  real adapter (a VPN's split routes `0.0.0.0/1` + `128.0.0.0/1`, a tunnel's on-link default, or a
  WireGuard adapter's own next hop), the default routes of `GetIpForwardTable2` on real adapters (with a
  next hop) and on PPP connections are ranked the way Windows ranks them: the route's metric plus its
  interface's (`GetIpInterfaceEntry`). A route on a disconnected or unknown interface is skipped.
- Linux: `/proc/net/route`, the default route with the lowest metric (the kernel's choice) among those
  with a gateway and those on `ppp*`.
- macOS / FreeBSD: `route -n get default` (a fixed argv, no shell); its `interface:` line tells PPP apart.

Traffic that leaves through a dial-up link has no router we can name, so the result is None: PPP
(Windows' interface type 23, `ppp*` elsewhere: PPPoE, L2TP or a modem dialled by the PC, and Windows'
built-in VPNs, which share the type) or mobile broadband (types 243 / 244, Linux `ww*`). Its peer is the provider's, and another adapter's
gateway is often off the path (a provider's LAN next to its PPPoE). A full-tunnel VPN on a TAP adapter
looks like Ethernet: its own next hop is returned.
"""

from __future__ import annotations

import ctypes
import functools
import ipaddress
import os
import re
import subprocess
import sys
from collections.abc import Callable

from .icmp import LOAD_LIBRARY_SEARCH_SYSTEM32

# --------------------------------------------------------------------------- #
# Shared
# --------------------------------------------------------------------------- #


def gateway_ip(raw: bytes | str) -> str | None:
    """The address as a string if it can be a gateway: unicast, not 0.x.x.x, loopback or link-local."""
    try:
        ip = ipaddress.IPv4Address(raw)  # bytes: 4 bytes in network order; str: strict dotted quad
    except (ipaddress.AddressValueError, ValueError, TypeError):
        return None
    if ip.packed[0] == 0 or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
        return None  # 0.0.0.0/8 is "this network", never a next hop; is_reserved covers 255.255.255.255
    return str(ip)


_RFC1918 = tuple(ipaddress.IPv4Network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def is_rfc1918(ip: str) -> bool:
    """Whether `ip` is a private LAN address (RFC 1918), as a home router has.

    A public or shared (CGNAT, `100.64.0.0/10`) next hop is the provider's equipment or a VPN's, never the
    home network; it also narrows down the user's public address, so it is never shown.
    """
    if not isinstance(ip, str):  # IPv4Address would also take an int or 4 bytes
        return False
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return any(addr in net for net in _RFC1918)


def default_gateway(platform: str = sys.platform) -> str | None:
    """The IPv4 address of the default gateway, or None when it is unknown or the system has none."""
    try:
        if platform == "win32":
            return _gateway_windows()
        if platform.startswith("linux"):
            return _gateway_linux()
        if platform == "darwin" or platform.startswith("freebsd"):
            return _gateway_bsd()
    except Exception:  # noqa: BLE001 - never raises: a missing DLL or export, a ctypes or parse error -> unknown
        return None
    return None


# --------------------------------------------------------------------------- #
# Linux: /proc/net/route
# --------------------------------------------------------------------------- #
PROC_NET_ROUTE = "/proc/net/route"
# Dial-up interfaces: pppd's `ppp0`, and mobile broadband (ModemManager's `wwan0`, systemd's `wwp0s20u4i6`).
_DIAL_UP_NAMES = ("ppp", "ww")
_RTF_UP = 0x1
_RTF_GATEWAY = 0x2
_HEX32 = re.compile(r"[0-9A-Fa-f]{8}")  # int(x, 16) alone would take "0x1", " 1", "1_0"
_FLAGS = re.compile(r"[0-9A-Fa-f]{1,8}")


def parse_proc_net_route(text: str, byteorder: str = sys.byteorder) -> str | None:
    """The gateway of the default route with the lowest metric in a `/proc/net/route` table.

    Addresses there are the 4 network-order bytes printed as a native integer, so on a little-endian
    machine 192.168.1.1 reads `0101A8C0`. A default on a dial-up interface (`ppp*`: PPPoE, L2TP or a modem
    dialled by the PC; `ww*`: mobile broadband), on-link or via the peer's or operator's address like
    `10.64.64.64`, that wins gives None: no home router is on that path. Other on-link defaults (a VPN's tunnel) are skipped, so the router the tunnel
    runs over is still found.
    """
    best: tuple[int, str | None] | None = None
    for line in text.splitlines()[1:]:  # the first line is the header
        fields = line.split()
        if len(fields) < 8:
            continue
        iface, dest, gateway, flags, _, _, metric, mask = fields[:8]
        if not all(_HEX32.fullmatch(f) for f in (dest, gateway, mask)) or not _FLAGS.fullmatch(flags):
            continue
        if not (metric.isascii() and metric.isdigit() and len(metric) <= 10):  # a u32; int() caps at 4300 digits
            continue
        bits = int(flags, 16)
        if int(dest, 16) or int(mask, 16) or not bits & _RTF_UP:
            continue  # not a default route, or down
        if iface.startswith(_DIAL_UP_NAMES):
            ip = None  # the PC dials the provider itself: its peer is the provider's, another adapter's gateway off the path
        elif bits & _RTF_GATEWAY:
            ip = gateway_ip(int(gateway, 16).to_bytes(4, byteorder))
            if not ip:
                continue
        else:
            continue  # an on-link tunnel default
        if best is None or int(metric) < best[0]:
            best = (int(metric), ip)
    return best[1] if best else None


def _gateway_linux() -> str | None:
    with open(PROC_NET_ROUTE, encoding="ascii", errors="replace") as f:
        return parse_proc_net_route(f.read())


# --------------------------------------------------------------------------- #
# macOS / FreeBSD: route -n get default
# --------------------------------------------------------------------------- #
ROUTE_COMMAND = ["/sbin/route", "-n", "get", "default"]
_ROUTE_TIMEOUT_S = 2
# `[ \t]`, not `\s`: a line's pattern must not run on into the next one (and back off over blank lines).
_GATEWAY_LINE = re.compile(r"^[ \t]*gateway:[ \t]*(\S+)[ \t]*$", re.MULTILINE)
_INTERFACE_LINE = re.compile(r"^[ \t]*interface:[ \t]*(\S+)[ \t]*$", re.MULTILINE)
_ROUTE_MAX_CHARS = 4096  # `route get` prints a dozen short lines
# A neutral locale keeps the labels ("gateway:") in English whatever the system language is.
_ROUTE_ENV = {**os.environ, "LC_ALL": "C", "LANG": "C"}


def parse_route_get(text: str) -> str | None:
    """The `gateway:` line of `route -n get default`, if it is an IPv4 address (not `link#5` or IPv6).

    None when the route leaves through a dial-up interface (`ppp*`): its gateway is the provider's peer.
    """
    interface = _INTERFACE_LINE.search(text)
    if interface and interface.group(1).startswith(_DIAL_UP_NAMES):
        return None
    match = _GATEWAY_LINE.search(text)
    return gateway_ip(match.group(1)) if match else None


def _gateway_bsd() -> str | None:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell, no user input
            ROUTE_COMMAND,
            capture_output=True,
            text=True,
            timeout=_ROUTE_TIMEOUT_S,
            env=_ROUTE_ENV,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return parse_route_get(proc.stdout[:_ROUTE_MAX_CHARS])


# --------------------------------------------------------------------------- #
# Windows: GetBestRoute2 / GetIpForwardTable2 (netioapi.h) via ctypes
# --------------------------------------------------------------------------- #
# The structs use fixed-size types (ULONG is 32 bits on Windows), so their layout is the same on 64-bit
# platforms and on 32-bit Windows, and the tests check it on Linux too. Sizes: SOCKADDR_INET 28,
# IP_ADDRESS_PREFIX 32, MIB_IPFORWARD_ROW2 104 (the table's rows start at offset 8), MIB_IPINTERFACE_ROW 168.
AF_INET = 2
NO_ERROR = 0
_ROUTE_PROBE = bytes((1, 1, 1, 1))  # only looked up in the routing table, never contacted
# Interface types (ipifcons.h): the top 16 bits of a NET_LUID. Ethernet is 6 and Wi-Fi 71; TAP adapters
# (OpenVPN) and Hyper-V's vEthernet are 6 too.
IF_TYPE_PPP = 23  # PPPoE / L2TP dialled by the PC, and Windows' built-in VPNs (SSTP, IKEv2, L2TP, PPTP)
IF_TYPE_PROP_VIRTUAL = 53  # WireGuard / Wintun and other virtual adapters
IF_TYPE_TUNNEL = 131  # encapsulation tunnels
IF_TYPE_WWANPP = 243  # mobile broadband (GSM / LTE)
IF_TYPE_WWANPP2 = 244  # mobile broadband (CDMA)
_TUNNEL_TYPES = frozenset({IF_TYPE_PROP_VIRTUAL, IF_TYPE_TUNNEL})
# No router of the user's behind these: the PC dials the provider or the mobile operator itself.
_DIAL_UP_TYPES = frozenset({IF_TYPE_PPP, IF_TYPE_WWANPP, IF_TYPE_WWANPP2})


def interface_type(luid: int) -> int:
    """The interface type (`IF_TYPE_*`) of a NET_LUID: its top 16 bits."""
    return luid >> 48


class SOCKADDR_IN(ctypes.Structure):
    _fields_ = [
        ("sin_family", ctypes.c_uint16),
        ("sin_port", ctypes.c_uint16),
        ("sin_addr", ctypes.c_uint8 * 4),  # network order
        ("sin_zero", ctypes.c_uint8 * 8),
    ]


class SOCKADDR_IN6(ctypes.Structure):
    _fields_ = [
        ("sin6_family", ctypes.c_uint16),
        ("sin6_port", ctypes.c_uint16),
        ("sin6_flowinfo", ctypes.c_uint32),
        ("sin6_addr", ctypes.c_uint8 * 16),
        ("sin6_scope_id", ctypes.c_uint32),
    ]


class SOCKADDR_INET(ctypes.Union):
    _fields_ = [("Ipv4", SOCKADDR_IN), ("Ipv6", SOCKADDR_IN6), ("si_family", ctypes.c_uint16)]


class IP_ADDRESS_PREFIX(ctypes.Structure):
    _fields_ = [("Prefix", SOCKADDR_INET), ("PrefixLength", ctypes.c_uint8)]


class MIB_IPFORWARD_ROW2(ctypes.Structure):
    _fields_ = [
        ("InterfaceLuid", ctypes.c_uint64),
        ("InterfaceIndex", ctypes.c_uint32),
        ("DestinationPrefix", IP_ADDRESS_PREFIX),
        ("NextHop", SOCKADDR_INET),
        ("SitePrefixLength", ctypes.c_uint8),
        ("ValidLifetime", ctypes.c_uint32),
        ("PreferredLifetime", ctypes.c_uint32),
        ("Metric", ctypes.c_uint32),
        ("Protocol", ctypes.c_int32),
        ("Loopback", ctypes.c_uint8),
        ("AutoconfigureAddress", ctypes.c_uint8),
        ("Publish", ctypes.c_uint8),
        ("Immortal", ctypes.c_uint8),
        ("Age", ctypes.c_uint32),
        ("Origin", ctypes.c_int32),
    ]


class MIB_IPFORWARD_TABLE2(ctypes.Structure):
    _fields_ = [("NumEntries", ctypes.c_uint32), ("Table", MIB_IPFORWARD_ROW2 * 1)]  # Table[NumEntries]


class MIB_IPINTERFACE_ROW(ctypes.Structure):
    _fields_ = [
        ("Family", ctypes.c_uint16),
        ("InterfaceLuid", ctypes.c_uint64),
        ("InterfaceIndex", ctypes.c_uint32),
        ("MaxReassemblySize", ctypes.c_uint32),
        ("InterfaceIdentifier", ctypes.c_uint64),
        ("MinRouterAdvertisementInterval", ctypes.c_uint32),
        ("MaxRouterAdvertisementInterval", ctypes.c_uint32),
        ("AdvertisingEnabled", ctypes.c_uint8),
        ("ForwardingEnabled", ctypes.c_uint8),
        ("WeakHostSend", ctypes.c_uint8),
        ("WeakHostReceive", ctypes.c_uint8),
        ("UseAutomaticMetric", ctypes.c_uint8),
        ("UseNeighborUnreachabilityDetection", ctypes.c_uint8),
        ("ManagedAddressConfigurationSupported", ctypes.c_uint8),
        ("OtherStatefulConfigurationSupported", ctypes.c_uint8),
        ("AdvertiseDefaultRoute", ctypes.c_uint8),
        ("RouterDiscoveryBehavior", ctypes.c_int32),
        ("DadTransmits", ctypes.c_uint32),
        ("BaseReachableTime", ctypes.c_uint32),
        ("RetransmitTime", ctypes.c_uint32),
        ("PathMtuDiscoveryTimeout", ctypes.c_uint32),
        ("LinkLocalAddressBehavior", ctypes.c_int32),
        ("LinkLocalAddressTimeout", ctypes.c_uint32),
        ("ZoneIndices", ctypes.c_uint32 * 16),  # ScopeLevelCount
        ("SitePrefixLength", ctypes.c_uint32),
        ("Metric", ctypes.c_uint32),  # added to each route's own Metric
        ("NlMtu", ctypes.c_uint32),
        ("Connected", ctypes.c_uint8),
        ("SupportsWakeUpPatterns", ctypes.c_uint8),
        ("SupportsNeighborDiscovery", ctypes.c_uint8),
        ("SupportsRouterDiscovery", ctypes.c_uint8),
        ("ReachableTime", ctypes.c_uint32),
        ("TransmitOffload", ctypes.c_uint8),  # NL_INTERFACE_OFFLOAD_ROD: one byte of bit fields
        ("ReceiveOffload", ctypes.c_uint8),
        ("DisableDefaultRoutes", ctypes.c_uint8),
    ]


def _is_default_route(row: MIB_IPFORWARD_ROW2) -> bool:
    prefix = row.DestinationPrefix
    return prefix.PrefixLength == 0 and prefix.Prefix.si_family == AF_INET and not row.Loopback


def route_gateway(row: MIB_IPFORWARD_ROW2) -> str | None:
    """The next hop of an IPv4 default route (`0.0.0.0/0`), or None for any other route."""
    if not _is_default_route(row) or row.NextHop.si_family != AF_INET:
        return None
    return gateway_ip(bytes(row.NextHop.Ipv4.sin_addr))  # 0.0.0.0 (on-link) is refused there


def pick_gateway(rows: list[MIB_IPFORWARD_ROW2], interface_metric: Callable[[int], int | None]) -> str | None:
    """The next hop of the default route Windows would use among `rows`, or None.

    A route's `Metric` is only its own part (0 for a DHCP default route): Windows adds the metric of the
    route's interface, which `interface_metric(luid)` gives, or None for an interface that is down or unknown
    (its routes are skipped). Routes on virtual and tunnel adapters are skipped: their next hop is a VPN's.
    A dial-up default (PPP or mobile broadband, e.g. PPPoE under a WireGuard tunnel) is ranked too, and gives
    None when it wins: the traffic leaves without a router, and another adapter's gateway is off the path. The first of
    a tie wins.
    """
    found: list[tuple[int, str | None]] = []
    for row in rows:
        kind = interface_type(row.InterfaceLuid)
        if kind in _TUNNEL_TYPES:
            continue
        if kind in _DIAL_UP_TYPES:
            if not _is_default_route(row):
                continue
            ip = None
        elif not (ip := route_gateway(row)):
            continue
        if (extra := interface_metric(row.InterfaceLuid)) is not None:
            found.append((row.Metric + extra, ip))
    return min(found, key=lambda pair: pair[0])[1] if found else None


@functools.cache
def _netio():
    from ctypes import wintypes

    lib = ctypes.WinDLL("iphlpapi.dll", winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)
    lib.GetBestRoute2.argtypes = [
        ctypes.c_void_p,  # InterfaceLuid (NULL: any)
        wintypes.ULONG,  # InterfaceIndex (0: any)
        ctypes.c_void_p,  # SourceAddress (NULL: any)
        ctypes.POINTER(SOCKADDR_INET),  # DestinationAddress
        wintypes.ULONG,  # AddressSortOptions
        ctypes.POINTER(MIB_IPFORWARD_ROW2),  # BestRoute
        ctypes.POINTER(SOCKADDR_INET),  # BestSourceAddress
    ]
    lib.GetBestRoute2.restype = wintypes.DWORD
    lib.GetIpForwardTable2.argtypes = [wintypes.USHORT, ctypes.POINTER(ctypes.POINTER(MIB_IPFORWARD_TABLE2))]
    lib.GetIpForwardTable2.restype = wintypes.DWORD
    lib.FreeMibTable.argtypes = [ctypes.c_void_p]
    lib.FreeMibTable.restype = None
    lib.InitializeIpInterfaceEntry.argtypes = [ctypes.POINTER(MIB_IPINTERFACE_ROW)]
    lib.InitializeIpInterfaceEntry.restype = None
    lib.GetIpInterfaceEntry.argtypes = [ctypes.POINTER(MIB_IPINTERFACE_ROW)]
    lib.GetIpInterfaceEntry.restype = wintypes.DWORD
    return lib


def _best_route(lib) -> MIB_IPFORWARD_ROW2 | None:
    dest = SOCKADDR_INET()
    dest.Ipv4.sin_family = AF_INET
    dest.Ipv4.sin_addr[:] = _ROUTE_PROBE
    row, source = MIB_IPFORWARD_ROW2(), SOCKADDR_INET()
    if lib.GetBestRoute2(None, 0, None, ctypes.byref(dest), 0, ctypes.byref(row), ctypes.byref(source)) != NO_ERROR:
        return None
    return row


def _forward_table(lib) -> list[MIB_IPFORWARD_ROW2]:
    table = ctypes.POINTER(MIB_IPFORWARD_TABLE2)()
    if lib.GetIpForwardTable2(AF_INET, ctypes.byref(table)) != NO_ERROR or not table:
        return []
    try:
        count = table.contents.NumEntries
        rows = (MIB_IPFORWARD_ROW2 * count).from_address(
            ctypes.addressof(table.contents) + MIB_IPFORWARD_TABLE2.Table.offset
        )
        return [MIB_IPFORWARD_ROW2.from_buffer_copy(row) for row in rows]  # copied: the table is freed below
    finally:
        lib.FreeMibTable(table)


def _interface_metric(lib, luid: int) -> int | None:
    """The IPv4 metric of the interface `luid`, or None when it is disconnected or unknown."""
    row = MIB_IPINTERFACE_ROW()
    lib.InitializeIpInterfaceEntry(ctypes.byref(row))
    row.Family = AF_INET
    row.InterfaceLuid = luid
    if lib.GetIpInterfaceEntry(ctypes.byref(row)) != NO_ERROR or not row.Connected:
        return None
    return row.Metric


def _gateway_windows() -> str | None:
    lib = _netio()
    best = _best_route(lib)
    if best is not None:
        kind = interface_type(best.InterfaceLuid)
        if kind in _DIAL_UP_TYPES:
            # PPPoE, L2TP or mobile broadband dialled by the PC, or a built-in VPN (PPP's type too): no router can
            # be named. An Ethernet adapter's gateway next to a PPPoE link is often the provider's LAN.
            return None
        if kind not in _TUNNEL_TYPES and (ip := route_gateway(best)):
            return ip  # the common case: the table is read only behind a VPN or a tunnel
    return pick_gateway(_forward_table(lib), functools.partial(_interface_metric, lib))

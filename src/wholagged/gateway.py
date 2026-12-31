"""The way to the internet: the home router's address and the link to it, to tell a home problem from a provider one.

`default_route()` returns a `Route`: the IPv4 next hop of the default route, whether Wi-Fi or a cable leads to it, and
whether the traffic leaves through a dial-up link or a VPN instead. What the system doesn't say stays "can't tell". It
sends no packets: it only reads the system's routing table and its list of network adapters.

- Windows: `GetBestRoute2` (iphlpapi.dll, via ctypes) gives the route that traffic to the internet takes,
  with the interface metrics applied. When that route is not a plain default route with a next hop on a
  real adapter (a VPN's split routes `0.0.0.0/1` + `128.0.0.0/1`, a tunnel's on-link default, or a VPN
  adapter's own next hop), the default routes of `GetIpForwardTable2` on real adapters (with a
  next hop) and on PPP connections are ranked the way Windows ranks them: the route's metric plus its
  interface's (`GetIpInterfaceEntry`). A route on a disconnected or unknown interface is skipped.
  `GetIfEntry2` tells a cable from a VPN's TAP adapter, which has Ethernet's type too.
- Linux: `/proc/net/route`, the default route with the lowest metric (the kernel's choice) among those
  with a gateway and those on `ppp*`; `/sys/class/net/<interface>` says what the interface is.
- macOS / FreeBSD: `route -n get default` (a fixed argv, no shell); its `interface:` line tells PPP and a VPN's tunnel
  apart, and macOS's `networksetup` names the Wi-Fi.

Traffic that leaves through a dial-up link has no router we can name: PPP
(Windows' interface type 23, `ppp*` elsewhere: PPPoE, L2TP or a modem dialled by the PC, and Windows'
built-in VPNs, which share the type) or mobile broadband (types 243 / 244, Linux `ww*`). Its peer is the provider's, and
another adapter's gateway is often off the path (a provider's LAN next to its PPPoE).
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
from dataclasses import dataclass, replace
from enum import Enum, auto
from pathlib import Path
from typing import Literal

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


@dataclass(frozen=True)
class Route:
    """How this computer's traffic leaves for the internet. A field that isn't set means "can't tell"."""

    gateway: str | None = None  # the default route's next hop: normally the home router
    wifi: bool | None = None  # the link to that next hop: Wi-Fi (True) or a cable (False)
    dial_up: bool = False  # the computer dials the internet itself, so there is no router to name
    vpn: bool = False  # the traffic enters a VPN first; `gateway` is then the router under it, if there is one to see
    missing: bool = False  # the routing table was read and holds no way to the internet: not connected


class Link(Enum):
    """What a network interface is, as far as the system says."""

    WIFI = auto()
    CABLE = auto()
    DIAL_UP = auto()
    TUNNEL = auto()  # a VPN's (or a proxy's) virtual adapter
    SOFTWARE = auto()  # Windows: Ethernet without a device behind it: a VPN's TAP adapter, or a bridge we don't know
    OTHER = auto()  # can't tell


_IS_WIFI = {Link.WIFI: True, Link.CABLE: False}


def default_route(platform: str = sys.platform) -> Route:
    """How traffic to the internet leaves this computer. Never raises: an empty `Route` when nothing can be told."""
    try:
        if platform == "win32":
            return _route_windows()
        if platform.startswith("linux"):
            return _route_linux()
        if platform == "darwin" or platform.startswith("freebsd"):
            return _route_bsd(platform)
    except Exception:  # noqa: BLE001 - never raises: a missing DLL or export, a ctypes or parse error -> unknown
        return Route()
    return Route()


# --------------------------------------------------------------------------- #
# Linux: /proc/net/route
# --------------------------------------------------------------------------- #
PROC_NET_ROUTE = "/proc/net/route"
SYS_CLASS_NET = "/sys/class/net"
# Dial-up interfaces: pppd's `ppp0`, and mobile broadband (ModemManager's `wwan0`, systemd's `wwp0s20u4i6`).
_DIAL_UP_NAMES = ("ppp", "ww")
_RTF_UP = 0x1
_RTF_GATEWAY = 0x2
_HEX32 = re.compile(r"[0-9A-Fa-f]{8}")  # int(x, 16) alone would take "0x1", " 1", "1_0"
_FLAGS = re.compile(r"[0-9A-Fa-f]{1,8}")
_HALF = 0x80000000  # the mask of 0.0.0.0/1: a VPN takes all traffic with it and 128.0.0.0/1, and leaves the default route
_UEVENT_MAX_CHARS = 4096  # a handful of short KEY=value lines
# Network cards that say nothing about a cable at home: a phone's USB tethering, and a virtual machine's (WSL's too).
_NOT_A_CABLE = frozenset({"rndis_host", "ipheth", "hv_netvsc", "virtio_net", "vmxnet3"})


def _uevent(folder: Path) -> dict[str, str]:
    """The KEY=value lines of a sysfs `uevent` file."""
    with open(folder / "uevent", encoding="ascii", errors="replace") as f:
        return dict(line.partition("=")[::2] for line in f.read(_UEVENT_MAX_CHARS).splitlines())


def link_by_name(interface: str) -> Link:
    """What the name alone says: a dial-up link, or can't tell."""
    return Link.DIAL_UP if interface.startswith(_DIAL_UP_NAMES) else Link.OTHER


def _link_linux(interface: str) -> Link:
    """What sysfs says about an interface. A bridge, a container's link or a missing folder is `OTHER`."""
    if (link := link_by_name(interface)) is not Link.OTHER:
        return link
    if "/" in interface or interface in {".", ".."}:  # the kernel allows no such name: never leave the folder
        return Link.OTHER
    folder = Path(SYS_CLASS_NET, interface)
    try:
        kind = _uevent(folder).get("DEVTYPE")
    except OSError:
        return Link.OTHER
    if kind == "wireguard" or (folder / "tun_flags").exists():  # every TUN and TAP interface has that file
        return Link.TUNNEL
    if kind == "wlan" or (folder / "wireless").exists():  # newer kernels may lack the folder, old drivers the type
        return Link.WIFI
    if kind is None:  # a phone over Bluetooth, a bridge and most virtual ones have a type
        try:
            driver = _uevent(folder / "device").get("DRIVER")
        except OSError:  # no device behind it
            return Link.OTHER
        return Link.OTHER if driver is None or driver in _NOT_A_CABLE else Link.CABLE
    return Link.OTHER


def parse_proc_net_route(
    text: str, byteorder: Literal["little", "big"] = sys.byteorder, link: Callable[[str], Link] = link_by_name
) -> Route:
    """The default route with the lowest metric in a `/proc/net/route` table; `link(interface)` says what each is.

    Addresses there are the 4 network-order bytes printed as a native integer, so on a little-endian
    machine 192.168.1.1 reads `0101A8C0`. A default on a dial-up interface (`ppp*`: PPPoE, L2TP or a modem
    dialled by the PC; `ww*`: mobile broadband), on-link or via the peer's or operator's address like
    `10.64.64.64`, that wins gives no gateway: no home router is on that path. A VPN's defaults, on-link or through its
    own next hop, are skipped, so the router the tunnel runs over is still found.
    """
    best: tuple[int, Route] | None = None
    tunnel: int | None = None  # the metric of the best route into a VPN
    way_out = False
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
        width = int.from_bytes(int(mask, 16).to_bytes(4, byteorder))
        if int(dest, 16) or width not in {0, _HALF} or not bits & _RTF_UP:
            continue  # not the way to the internet, or down
        way_out = True
        kind = link(iface)
        if kind is Link.TUNNEL:
            cost = int(metric) if not width else -1  # a more exact route wins over every default, whatever its metric
            tunnel = cost if tunnel is None else min(tunnel, cost)
            continue
        if width:
            continue
        if kind is Link.DIAL_UP:
            # The PC dials the provider itself: its peer is the provider's, another adapter's gateway off the path.
            route = Route(dial_up=True)
        elif bits & _RTF_GATEWAY and (ip := gateway_ip(int(gateway, 16).to_bytes(4, byteorder))):
            route = Route(ip, wifi=_IS_WIFI.get(kind))
        else:
            continue  # an on-link default (a tunnel we don't know), or no address a router can have
        if best is None or int(metric) < best[0]:
            best = (int(metric), route)
    if best is None:
        # Without its header the file wasn't read as a table: nothing is claimed then.
        return Route(vpn=tunnel is not None, missing=not way_out and text.startswith("Iface"))
    return replace(best[1], vpn=tunnel is not None and tunnel < best[0])


def _route_linux() -> Route:
    with open(PROC_NET_ROUTE, encoding="ascii", errors="replace") as f:
        return parse_proc_net_route(f.read(), link=_link_linux)


# --------------------------------------------------------------------------- #
# macOS / FreeBSD: route -n get default, networksetup
# --------------------------------------------------------------------------- #
ROUTE_COMMAND = ["/sbin/route", "-n", "get", "default"]
PORTS_COMMAND = ["/usr/sbin/networksetup", "-listallhardwareports"]  # macOS only
_ROUTE_TIMEOUT_S = 2
# `[ \t]`, not `\s`: a line's pattern must not run on into the next one (and back off over blank lines).
_GATEWAY_LINE = re.compile(r"^[ \t]*gateway:[ \t]*(\S+)[ \t]*$", re.MULTILINE)
_INTERFACE_LINE = re.compile(r"^[ \t]*interface:[ \t]*(\S+)[ \t]*$", re.MULTILINE)
_ROUTE_MAX_CHARS = 4096  # `route get` prints a dozen short lines
_PORTS_MAX_CHARS = 16_384  # three short lines per port; a dock adds a few ports
# What `route` says on stderr when there is no default route: macOS, then FreeBSD.
_NO_ROUTE_WORDS = ("not in table", "route has not been found")
_BSD_TUNNEL_NAMES = ("utun", "tun", "tap", "ipsec", "wg")
# A neutral locale keeps the labels ("gateway:") in English whatever the system language is.
_ROUTE_ENV = {**os.environ, "LC_ALL": "C", "LANG": "C"}


def parse_route_get(text: str, link: Callable[[str], Link] = link_by_name) -> Route:
    """The `gateway:` line of `route -n get default`, if it is an IPv4 address (not `link#5` or IPv6).

    No gateway when the route leaves through a dial-up interface (`ppp*`): it is the provider's peer; or through a VPN's
    tunnel (`utun*`): it is the VPN's. `link(interface)` is asked only about the way to a gateway.
    """
    found = _INTERFACE_LINE.search(text)
    interface = found.group(1) if found else ""
    if link_by_name(interface) is Link.DIAL_UP:
        return Route(dial_up=True)
    if interface.startswith(_BSD_TUNNEL_NAMES):
        return Route(vpn=True)
    match = _GATEWAY_LINE.search(text)
    ip = gateway_ip(match.group(1)) if match else None
    return Route(ip, wifi=_IS_WIFI.get(link(interface))) if ip else Route()


def parse_hardware_ports(text: str, interface: str) -> Link:
    """What `networksetup -listallhardwareports` calls `interface`: a `Hardware Port:` line, then its `Device:` line."""
    port = ""
    for line in text.splitlines():
        label, _, value = line.partition(":")
        if label == "Hardware Port":
            port = value.strip()
        elif label == "Device" and value.strip() == interface:
            if port in {"Wi-Fi", "WLAN"}:  # German macOS may use its own word, which would read as a "LAN" below
                return Link.WIFI
            # "Ethernet", "Thunderbolt Ethernet Slot 1", "USB 10/100/1000 LAN"; not "iPhone USB" or "Thunderbolt Bridge".
            return Link.CABLE if "Ethernet" in port or port.endswith("LAN") else Link.OTHER
    return Link.OTHER


def _run(command: list[str]) -> subprocess.CompletedProcess[str] | None:
    """The finished `command` (one of the two above), or None when it can't run or takes too long."""
    try:
        return subprocess.run(  # noqa: S603 - fixed argv, no shell, no user input
            command,
            capture_output=True,
            encoding="utf-8",
            errors="replace",  # an odd byte in a port's name must not cost the router that `route` has found
            timeout=_ROUTE_TIMEOUT_S,
            env=_ROUTE_ENV,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def _link_macos(interface: str) -> Link:
    proc = _run(PORTS_COMMAND)
    if proc is None or proc.returncode != 0:
        return Link.OTHER
    return parse_hardware_ports(proc.stdout[:_PORTS_MAX_CHARS], interface)


def _link_freebsd(interface: str) -> Link:
    return Link.WIFI if interface.startswith("wlan") else Link.OTHER  # FreeBSD's own name for every Wi-Fi interface


def _route_bsd(platform: str) -> Route:
    proc = _run(ROUTE_COMMAND)
    if proc is None:
        return Route()
    if any(words in proc.stderr[:_ROUTE_MAX_CHARS] for words in _NO_ROUTE_WORDS):
        return Route(missing=True)
    if proc.returncode != 0:
        return Route()
    return parse_route_get(proc.stdout[:_ROUTE_MAX_CHARS], _link_macos if platform == "darwin" else _link_freebsd)


# --------------------------------------------------------------------------- #
# Windows: GetBestRoute2 / GetIpForwardTable2 / GetIfEntry2 (netioapi.h) via ctypes
# --------------------------------------------------------------------------- #
# The structs use fixed-size types (ULONG is 32 bits on Windows), so their layout is the same on 64-bit
# platforms and on 32-bit Windows, and the tests check it on Linux too. Sizes: SOCKADDR_INET 28,
# IP_ADDRESS_PREFIX 32, MIB_IPFORWARD_ROW2 104 (the table's rows start at offset 8), MIB_IPINTERFACE_ROW 168,
# MIB_IF_ROW2 1352.
AF_INET = 2
NO_ERROR = 0
_ROUTE_PROBE = bytes((1, 1, 1, 1))  # only looked up in the routing table, never contacted
# The way out is a default route or the few wide ones a VPN covers it with (0.0.0.0/1, WireGuard's 0.0.0.0/5, a proxy's
# 1.0.0.0/8). A narrower route to the probe is about that address alone: a work VPN that hands out 1.1.1.1 as its DNS.
_WAY_OUT_PREFIX = 8
# Interface types (ipifcons.h): the top 16 bits of a NET_LUID.
IF_TYPE_ETHERNET = 6  # a cable, but TAP adapters (OpenVPN), Hyper-V's vEthernet and bridges too
IF_TYPE_PPP = 23  # PPPoE / L2TP dialled by the PC, and Windows' built-in VPNs (SSTP, IKEv2, L2TP, PPTP)
IF_TYPE_PROP_VIRTUAL = 53  # WireGuard / Wintun and other virtual adapters
IF_TYPE_WIFI = 71
IF_TYPE_TUNNEL = 131  # encapsulation tunnels
IF_TYPE_WWANPP = 243  # mobile broadband (GSM / LTE)
IF_TYPE_WWANPP2 = 244  # mobile broadband (CDMA)
_TUNNEL_TYPES = frozenset({IF_TYPE_PROP_VIRTUAL, IF_TYPE_TUNNEL})
# No router of the user's behind these: the PC dials the provider or the mobile operator itself.
_DIAL_UP_TYPES = frozenset({IF_TYPE_PPP, IF_TYPE_WWANPP, IF_TYPE_WWANPP2})
# MIB_IF_ROW2.PhysicalMediumType (NDIS_PHYSICAL_MEDIUM).
MEDIUM_WIFI = 9
MEDIUM_ETHERNET = 14
HARDWARE_INTERFACE = 0x1  # the first bit of MIB_IF_ROW2.InterfaceAndOperStatusFlags
# Ethernet without a device of its own that does lead to the router: Hyper-V's adapter for the PC itself, and Windows'
# network bridge or team. The names are the drivers' own, the same in every language of Windows.
_BRIDGES = ("Hyper-V Virtual Ethernet Adapter", "Microsoft Network Adapter Multiplexor Driver")


def interface_type(luid: int) -> int:
    """The interface type (`IF_TYPE_*`) of a NET_LUID: its top 16 bits."""
    return luid >> 48


def link_by_type(luid: int) -> Link:
    """What the interface type alone says. Ethernet can be anything, so it is `OTHER` here."""
    kind = interface_type(luid)
    if kind in _DIAL_UP_TYPES:
        return Link.DIAL_UP
    if kind in _TUNNEL_TYPES:
        return Link.TUNNEL
    return Link.WIFI if kind == IF_TYPE_WIFI else Link.OTHER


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


class MIB_IF_ROW2(ctypes.Structure):
    # It also holds the adapter's name and MAC addresses. Only its kind is read, and nothing of it is shown.
    _fields_ = [
        ("InterfaceLuid", ctypes.c_uint64),
        ("InterfaceIndex", ctypes.c_uint32),
        ("InterfaceGuid", ctypes.c_uint8 * 16),
        ("Alias", ctypes.c_uint16 * 257),  # WCHAR[IF_MAX_STRING_SIZE + 1]: c_wchar has 4 bytes off Windows
        ("Description", ctypes.c_uint16 * 257),
        ("PhysicalAddressLength", ctypes.c_uint32),
        ("PhysicalAddress", ctypes.c_uint8 * 32),
        ("PermanentPhysicalAddress", ctypes.c_uint8 * 32),
        ("Mtu", ctypes.c_uint32),
        ("Type", ctypes.c_uint32),
        ("TunnelType", ctypes.c_int32),
        ("MediaType", ctypes.c_int32),
        ("PhysicalMediumType", ctypes.c_int32),
        ("AccessType", ctypes.c_int32),
        ("DirectionType", ctypes.c_int32),
        ("InterfaceAndOperStatusFlags", ctypes.c_uint8),  # one byte of bit fields
        ("OperStatus", ctypes.c_int32),
        ("AdminStatus", ctypes.c_int32),
        ("MediaConnectState", ctypes.c_int32),
        ("NetworkGuid", ctypes.c_uint8 * 16),
        ("ConnectionType", ctypes.c_int32),
        ("SpeedsAndCounters", ctypes.c_uint64 * 20),  # from TransmitLinkSpeed to OutQLen
    ]


def ethernet_link(row: MIB_IF_ROW2) -> Link:
    """What an adapter of Ethernet's type really is."""
    if not row.InterfaceAndOperStatusFlags & HARDWARE_INTERFACE:
        name = bytes(row.Description).decode("utf-16-le", errors="replace")
        return Link.OTHER if name.startswith(_BRIDGES) else Link.SOFTWARE
    # A phone's USB or Bluetooth link has another medium, and an old driver may name none: can't tell then.
    return {MEDIUM_WIFI: Link.WIFI, MEDIUM_ETHERNET: Link.CABLE}.get(row.PhysicalMediumType, Link.OTHER)


def _is_default_route(row: MIB_IPFORWARD_ROW2) -> bool:
    prefix = row.DestinationPrefix
    return prefix.PrefixLength == 0 and prefix.Prefix.si_family == AF_INET and not row.Loopback


def route_gateway(row: MIB_IPFORWARD_ROW2) -> str | None:
    """The next hop of an IPv4 default route (`0.0.0.0/0`), or None for any other route."""
    return _next_hop(row) if _is_default_route(row) else None


def _next_hop(row: MIB_IPFORWARD_ROW2) -> str | None:
    if row.NextHop.si_family != AF_INET:
        return None
    return gateway_ip(bytes(row.NextHop.Ipv4.sin_addr))  # 0.0.0.0 (on-link) is refused there


def _is_host_route(row: MIB_IPFORWARD_ROW2) -> bool:
    prefix = row.DestinationPrefix
    return prefix.PrefixLength == 32 and prefix.Prefix.si_family == AF_INET and not row.Loopback


def ways_out(
    rows: list[MIB_IPFORWARD_ROW2],
    interface_metric: Callable[[int], int | None],
    link: Callable[[int], Link] = link_by_type,
    *,
    under_vpn: bool = False,
) -> list[tuple[Link, Route]]:
    """The ways to the internet among `rows` that aren't a VPN's tunnel, each with its link, in Windows' order.

    A route's `Metric` is only its own part (0 for a DHCP default route): Windows adds the metric of the
    route's interface, which `interface_metric(luid)` gives, or None for an interface that is down or unknown
    (its routes are skipped). Routes on virtual and tunnel adapters are skipped: their next hop is a VPN's.
    A dial-up default (PPP or mobile broadband, e.g. PPPoE under a WireGuard tunnel) is ranked too, without a
    gateway: the traffic leaves without a router, and another adapter's gateway is off the path. The first of
    a tie wins.

    `under_vpn`: a VPN that replaces the default route keeps one route to its own server through the router, so after the
    default routes come those to a single address on a real adapter.
    """
    found: list[tuple[bool, int, Link, Route]] = []
    for row in rows:
        host = under_vpn and _is_host_route(row)
        if not host and not _is_default_route(row):
            continue
        kind = link(row.InterfaceLuid)
        if kind is Link.TUNNEL or (host and kind in {Link.DIAL_UP, Link.SOFTWARE}):
            continue
        if kind is Link.DIAL_UP:
            route = Route(dial_up=True)
        elif ip := _next_hop(row):
            route = Route(ip, wifi=_IS_WIFI.get(kind))
        else:
            continue
        if (extra := interface_metric(row.InterfaceLuid)) is not None:
            found.append((host, row.Metric + extra, kind, route))
    found.sort(key=lambda way: way[:2])
    return [(kind, route) for _, _, kind, route in found]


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
    lib.GetIfEntry2.argtypes = [ctypes.POINTER(MIB_IF_ROW2)]
    lib.GetIfEntry2.restype = wintypes.DWORD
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


def _link_windows(lib, luid: int) -> Link:
    """What the interface `luid` is. Only Ethernet's type needs a second look."""
    if interface_type(luid) != IF_TYPE_ETHERNET:
        return link_by_type(luid)
    row = MIB_IF_ROW2()
    row.InterfaceLuid = luid
    return ethernet_link(row) if lib.GetIfEntry2(ctypes.byref(row)) == NO_ERROR else Link.OTHER


def _route_windows() -> Route:
    lib = _netio()
    link = functools.cache(functools.partial(_link_windows, lib))
    best = _best_route(lib)
    leads_out = best is not None and best.DestinationPrefix.PrefixLength <= _WAY_OUT_PREFIX
    kind = link(best.InterfaceLuid) if leads_out else None
    if kind is Link.DIAL_UP:
        # PPPoE, L2TP or mobile broadband dialled by the PC, or a built-in VPN (PPP's type too): no router can
        # be named. An Ethernet adapter's gateway next to a PPPoE link is often the provider's LAN.
        return Route(dial_up=True)
    own = route_gateway(best) if leads_out and kind is not Link.TUNNEL else None
    if own and kind is not Link.SOFTWARE:
        return Route(own, wifi=_IS_WIFI.get(kind))  # the common case: the table is read only behind a VPN or a tunnel
    rows = _forward_table(lib)
    into_vpn = kind in {Link.TUNNEL, Link.SOFTWARE}
    ways = ways_out(rows, functools.partial(_interface_metric, lib), link, under_vpn=into_vpn)
    for under, route in ways:
        if under is not Link.SOFTWARE:
            if own and route.gateway == own:
                break  # both lead to the same router: a team of network cards next to the Wi-Fi, not a VPN
            return replace(route, vpn=into_vpn)
    if own:
        # A VPN has to reach its server through a real adapter, by another way. With none to see this is no VPN we can
        # tell: more likely a bridge or a team of a maker we don't know, so its own next hop is the router.
        return Route(own)
    if ways:
        return replace(ways[0][1], vpn=kind is Link.TUNNEL)
    # Even an offline PC has its loopback routes: an empty table is one that couldn't be read.
    return Route(vpn=kind is Link.TUNNEL, missing=best is None and bool(rows))

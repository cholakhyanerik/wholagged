"""ICMP ping without admin rights.

On Windows it uses IcmpSendEcho from iphlpapi.dll (the same API that ping.exe
uses), so it needs no admin rights, opens no console window and does not depend
on the Windows language.

macOS and Linux have ICMP sockets for ordinary users (`SOCK_DGRAM` with
`IPPROTO_ICMP`): the echo packet is built and read here, with an exact timeout.
Where the system refuses one (Linux: the user's group is outside
`net.ipv4.ping_group_range`; FreeBSD has none), the `ping` command does it.
"""

from __future__ import annotations

import contextlib
import ipaddress
import os
import re
import socket
import struct
import subprocess
import sys
import time
from typing import NamedTuple

DEFAULT_TIMEOUT_MS = 1000
# Load iphlpapi.dll from System32 only, never from the app's folder (gateway.py uses it too).
LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800
_PAYLOAD = b"wholagged-ping-0123456789abcdefg"  # 32 bytes, like Windows ping
_monotonic = time.monotonic  # ping_series()' clock; tests replace this name, not the time module's
_perf_counter = time.perf_counter  # one ping's stopwatch; replaced in tests the same way
_wall_clock = time.time  # the clock of the kernel's timestamps; replaced in tests the same way


def ping(ip: str, timeout_ms: int = DEFAULT_TIMEOUT_MS) -> float | None:
    """Send one echo request. Returns the round-trip time in ms, or None."""
    if not isinstance(ip, str):  # IPv4Address would also take an int or 4 bytes
        return None
    try:
        ip = str(ipaddress.IPv4Address(ip))  # strict: rejects "1", "127.1", "1.2.3.4 x"
    except ValueError:
        return None
    if sys.platform == "win32":
        return _ping_windows(ip, timeout_ms)
    return _ping_posix(ip, timeout_ms)


def ping_series(
    ip: str,
    count: int,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    gap_s: float = 0.1,
    give_up_after: int = 0,
    deadline_s: float = 0.0,
) -> list[float | None]:
    """Send `count` echo requests one after another.

    With `give_up_after`, stop when that many first requests all went unanswered: the host ignores ping,
    and waiting out every other timeout would only make the run longer. With `deadline_s`, start no request
    that would go out once that many seconds have passed, after the gap (a lossy link waits out a timeout
    per lost reply). The list is shorter then. The first request always goes out, and no gap is waited for
    a request that won't be sent.
    """
    results: list[float | None] = []
    start = _monotonic()
    for i in range(count):
        if i:
            if deadline_s and _monotonic() - start + gap_s >= deadline_s:
                break
            time.sleep(gap_s)
        results.append(ping(ip, timeout_ms))
        if i + 1 == give_up_after and all(r is None for r in results):
            break
    return results


# --------------------------------------------------------------------------- #
# Windows: IcmpSendEcho via ctypes
# --------------------------------------------------------------------------- #
_iphlpapi = None


def _load_iphlpapi():
    global _iphlpapi
    if _iphlpapi is not None:
        return _iphlpapi

    import ctypes
    from ctypes import wintypes

    lib = ctypes.WinDLL("iphlpapi.dll", use_last_error=True, winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)
    lib.IcmpCreateFile.argtypes = []
    lib.IcmpCreateFile.restype = wintypes.HANDLE
    lib.IcmpSendEcho.argtypes = [
        wintypes.HANDLE,  # IcmpHandle
        ctypes.c_ulong,  # DestinationAddress (IPAddr, network byte order)
        ctypes.c_void_p,  # RequestData
        wintypes.WORD,  # RequestSize
        ctypes.c_void_p,  # RequestOptions (NULL)
        ctypes.c_void_p,  # ReplyBuffer
        wintypes.DWORD,  # ReplySize
        wintypes.DWORD,  # Timeout (ms)
    ]
    lib.IcmpSendEcho.restype = wintypes.DWORD
    lib.IcmpCloseHandle.argtypes = [wintypes.HANDLE]
    lib.IcmpCloseHandle.restype = wintypes.BOOL
    _iphlpapi = lib
    return lib


def _echo_reply_struct():
    import ctypes

    class IP_OPTION_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("Ttl", ctypes.c_ubyte),
            ("Tos", ctypes.c_ubyte),
            ("Flags", ctypes.c_ubyte),
            ("OptionsSize", ctypes.c_ubyte),
            ("OptionsData", ctypes.c_void_p),
        ]

    class ICMP_ECHO_REPLY(ctypes.Structure):
        _fields_ = [
            ("Address", ctypes.c_ulong),
            ("Status", ctypes.c_ulong),
            ("RoundTripTime", ctypes.c_ulong),
            ("DataSize", ctypes.c_ushort),
            ("Reserved", ctypes.c_ushort),
            ("Data", ctypes.c_void_p),
            ("Options", IP_OPTION_INFORMATION),
        ]

    return ICMP_ECHO_REPLY


_ECHO_REPLY = None


def _ping_windows(ip: str, timeout_ms: int) -> float | None:
    import ctypes

    global _ECHO_REPLY
    if _ECHO_REPLY is None:
        _ECHO_REPLY = _echo_reply_struct()

    lib = _load_iphlpapi()
    handle = lib.IcmpCreateFile()
    invalid = ctypes.c_void_p(-1).value
    if not handle or handle == invalid:
        return None
    try:
        request = ctypes.create_string_buffer(_PAYLOAD, len(_PAYLOAD))
        # reply struct + echoed data + 8 bytes for an ICMP error + some slack
        reply_size = ctypes.sizeof(_ECHO_REPLY) + len(_PAYLOAD) + 8 + 64
        reply_buf = ctypes.create_string_buffer(reply_size)
        # IPAddr is the 4 address bytes in network order, read as a native ULONG
        dest = int.from_bytes(socket.inet_aton(ip), "little")
        count = lib.IcmpSendEcho(
            handle, dest, request, len(_PAYLOAD), None, reply_buf, reply_size, timeout_ms
        )
        if count == 0:
            return None
        reply = _ECHO_REPLY.from_buffer(reply_buf)
        if reply.Status != 0:  # IP_SUCCESS
            return None
        return float(reply.RoundTripTime)
    finally:
        lib.IcmpCloseHandle(handle)


# --------------------------------------------------------------------------- #
# macOS and Linux: an unprivileged ICMP socket
# --------------------------------------------------------------------------- #
_ECHO_REQUEST = 8
_ECHO_REPLY_TYPE = 0
_ECHO_HEADER = struct.Struct("!BBHHH")  # type, code, checksum, identifier, sequence number (RFC 792)
_TOKEN_BYTES = 8  # the random end of the payload: only the answer to this very request carries it back
_MAX_REPLY_BYTES = 256  # an IP header (60 at most) and our 40 bytes; a longer packet isn't ours, and is cut


class _Timestamps(NamedTuple):
    """How a system hands over a packet's arrival time (`SO_TIMESTAMP`); Python's socket module has no names for it."""

    option: int  # SO_TIMESTAMP
    message: int  # SCM_TIMESTAMP, the control message's type
    timeval: struct.Struct


_TIMESTAMPS = {
    "linux": _Timestamps(29, 29, struct.Struct("@ll")),
    "darwin": _Timestamps(0x0400, 0x02, struct.Struct("@li")),
}
_CONTROL_BYTES = 64  # one control message with a timeval takes 32


def checksum(data: bytes) -> int:
    """The Internet checksum (RFC 1071). Over a packet that already holds its checksum it gives 0."""
    if len(data) % 2:
        data += b"\0"
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total > 0xFFFF:
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF


def echo_request(ident: int, seq: int, payload: bytes) -> bytes:
    """An ICMP echo request. Linux writes its own identifier and checksum over ours; macOS sends the packet as it is."""
    unsigned = _ECHO_HEADER.pack(_ECHO_REQUEST, 0, 0, ident, seq) + payload
    return _ECHO_HEADER.pack(_ECHO_REQUEST, 0, checksum(unsigned), ident, seq) + payload


def is_echo_reply(packet: bytes, seq: int, payload: bytes) -> bool:
    """Whether `packet`, as an ICMP socket hands it over, answers the request with this `seq` and `payload`.

    macOS gives every ICMP socket the replies to other programs' pings too, and to our own parallel ones, so the
    whole payload has to match. The identifier isn't compared: Linux sends its own instead of ours.
    """
    if packet and packet[0] >> 4 == 4:  # macOS leaves the IPv4 header on; an echo reply itself starts with a 0
        packet = packet[(packet[0] & 0x0F) * 4 :]
    if len(packet) < _ECHO_HEADER.size:
        return False
    kind, code, _, _, got_seq = _ECHO_HEADER.unpack_from(packet)
    return (kind, code, got_seq) == (_ECHO_REPLY_TYPE, 0, seq) and packet[_ECHO_HEADER.size :] == payload


def arrival_time(control: list[tuple[int, int, bytes]], stamps: _Timestamps | None) -> float | None:
    """When the kernel received a packet, by the wall clock, from `recvmsg()`'s control messages; None if it didn't say."""
    for level, kind, data in control:
        if stamps and (level, kind) == (socket.SOL_SOCKET, stamps.message) and len(data) >= stamps.timeval.size:
            seconds, microseconds = stamps.timeval.unpack_from(data)
            return seconds + microseconds / 1_000_000
    return None


def _ping_posix(ip: str, timeout_ms: int) -> float | None:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except OSError:  # not for this user, or not on this system
        return _ping_subprocess(ip, timeout_ms)
    with sock:
        return _ping_socket(sock, ip, timeout_ms)


def _ping_socket(sock: socket.socket, ip: str, timeout_ms: int) -> float | None:
    """One echo request through an ICMP socket of its own, so a late reply can't be taken for the next one's."""
    ident, seq = struct.unpack("!HH", os.urandom(4))
    payload = _PAYLOAD[:-_TOKEN_BYTES] + os.urandom(_TOKEN_BYTES)
    request = echo_request(ident, seq, payload)
    limit_s = max(1, timeout_ms) / 1000
    stamps = _TIMESTAMPS.get(sys.platform)
    if stamps:
        with contextlib.suppress(OSError):  # without it our own clock has to do
            sock.setsockopt(socket.SOL_SOCKET, stamps.option, 1)
    try:
        sock.settimeout(limit_s)
        sock.connect((ip, 0))  # macOS then passes on this address's packets only; Linux reports some "unreachable" errors at once
        sent_at = _wall_clock()
        start = _perf_counter()
        sock.send(request)
        # The limit is for the whole wait: someone else's replies must not renew it.
        while (left := start + limit_s - _perf_counter()) > 0:
            sock.settimeout(left)
            packet, control, _, _ = sock.recvmsg(_MAX_REPLY_BYTES, _CONTROL_BYTES)
            took = _perf_counter() - start
            if is_echo_reply(packet, seq, payload):
                # The kernel's time leaves out how long this thread took to wake up: on a computer busy with a game that
                # would read as jitter. It only counts between the send and now, as someone may set the clock meanwhile.
                arrived = arrival_time(control, stamps)
                if arrived is not None and 0 < arrived - sent_at < took:
                    took = arrived - sent_at
                return took * 1000
    except OSError:  # no reply in time (TimeoutError), no route, "unreachable", refused by a firewall
        return None
    return None


# --------------------------------------------------------------------------- #
# Where the system refuses that socket: the ping command
# --------------------------------------------------------------------------- #
_TIME_RE = re.compile(r"time[=<]\s*([\d.]+)")
# A neutral locale keeps the output in English with "." as the decimal mark,
# so _TIME_RE works whatever the system language is.
_PING_ENV = {**os.environ, "LC_ALL": "C", "LANG": "C"}


def ping_command(ip: str, timeout_ms: int, platform: str = sys.platform) -> list[str]:
    """The `ping` arguments for one echo request on a non-Windows system."""
    if platform == "darwin" or platform.startswith("freebsd"):
        # BSD ping: -W is the wait time in milliseconds. -n: an ICMP error from a router is printed without
        # looking up its name, which would send the address to the DNS server.
        return ["ping", "-n", "-c", "1", "-W", str(max(1, timeout_ms)), ip]
    # Linux (iputils / busybox): -W is the wait time in seconds.
    return ["ping", "-c", "1", "-W", str(max(1, round(timeout_ms / 1000))), ip]


def _ping_subprocess(ip: str, timeout_ms: int) -> float | None:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, ip is validated by ping()
            ping_command(ip, timeout_ms),
            capture_output=True,
            text=True,
            timeout=max(1, timeout_ms / 1000) + 2,
            env=_PING_ENV,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = _TIME_RE.search(proc.stdout)
    if proc.returncode != 0 or not match:
        return None
    return float(match.group(1))

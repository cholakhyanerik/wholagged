"""ICMP ping without admin rights.

On Windows it uses IcmpSendEcho from iphlpapi.dll (the same API that ping.exe
uses), so it needs no admin rights, opens no console window and does not depend
on the Windows language. On other systems it falls back to the `ping` command
(only for development).
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import subprocess
import sys
import time

DEFAULT_TIMEOUT_MS = 1000
# Load iphlpapi.dll from System32 only, never from the app's folder (gateway.py uses it too).
LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800
_PAYLOAD = b"wholagged-ping-0123456789abcdefg"  # 32 bytes, like Windows ping
_monotonic = time.monotonic  # ping_series()' clock; tests replace this name, not the time module's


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
    return _ping_subprocess(ip, timeout_ms)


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
# Other systems: the ping command (development only)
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

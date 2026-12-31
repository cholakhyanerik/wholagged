"""The installed game's version, read from Steam's files on this computer.

After a patch the Game Coordinator refuses a client older than Valve's `min_allowed_version`, and Dota, for one, then
hangs on "Logging in"; restarting Steam so it updates the game fixes it. `client_version()` gives the local version so
the GC check can compare. It only reads files and never raises.

1. Steam's folder (`steam_roots()`): on Windows `HKCU\\Software\\Valve\\Steam` → `SteamPath`, then Program Files; on
   Linux `~/.steam/steam`, `$XDG_DATA_HOME/Steam`, Flatpak's and Snap's; on macOS `~/Library/Application Support/Steam`.
2. Its libraries (`steamapps/libraryfolders.vdf`, Valve's KeyValues text). When any lists the game's app id, only those
   are searched, so a stale copy elsewhere can't answer; else every library and Steam's own folder.
3. `steamapps/appmanifest_<app id>.acf` in a library gives the game's folder name (`installdir`).
4. `steamapps/common/<installdir>/game/<version_folder>/steam.inf` gives `ClientVersion=<number>`.

What it opens (`_local_path()`, `_read()`): only absolute paths that aren't spelled as a network path (`\\\\host`,
`//host`, `\\??\\UNC`, `/net/`); on Windows only on a local volume, so a mapped network drive is never touched; only
regular files, checked again on the open handle (a FIFO or pipe would block), not stored only in the cloud (opening
would download them), under a size cap and valid UTF-8. A library on a POSIX network mount is the user's own storage
and is read as Steam reads it: the caller runs this under a deadline, so a dead mount can't stall the check.
"""

from __future__ import annotations

import os
import posixpath
import re
import stat
import sys
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from .games import DOTA2, Game

LIBRARIES_MAX_BYTES = 256_000  # libraryfolders.vdf: about 25 bytes per installed app
MANIFEST_MAX_BYTES = 256_000  # appmanifest_<app id>.acf: about 2 kB
INF_MAX_BYTES = 16_000  # steam.inf: about 220 bytes
MAX_LIBRARIES = 64  # Steam's own folder keeps the last place
MAX_DEPTH = 8  # libraryfolders.vdf nests 3 deep, a manifest 2
VERSION_MAX_DIGITS = 9
# FILE_ATTRIBUTE_OFFLINE, _RECALL_ON_OPEN, _RECALL_ON_DATA_ACCESS: a cloud-only file (OneDrive) that opening downloads
CLOUD_ONLY = 0x1000 | 0x40000 | 0x400000
NETWORK_PREFIXES = ("/net/", "/network/")  # macOS's automounts, case-folded: looking a path up there reaches the host


# --------------------------------------------------------------------------- #
# Valve's KeyValues text (.vdf / .acf)
# --------------------------------------------------------------------------- #

# Linear in time and memory: every branch consumes a character, and the string body's loop is possessive (`*+`), so
# the engine keeps no backtracking state per character (153 MB for a 1 MB string without it).
_TOKEN = re.compile(r'\s+|//[^\n]*|"((?:[^"\\]|\\.)*+)"|([{}])|([^\s{}"]+)', re.DOTALL)
_ESCAPES = {"n": "\n", "t": "\t"}


def _tokens(text: str) -> Iterator[tuple[str, str]]:
    """("string", value) and ("open" | "close", brace) tokens; ValueError on text that isn't KeyValues."""
    pos = 0
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if match is None:  # an unterminated string
            raise ValueError("unreadable KeyValues")
        pos = match.end()
        quoted, brace, bare = match.groups()
        if brace:
            yield ("open" if brace == "{" else "close"), brace
        elif quoted is not None:
            yield "string", re.sub(r"\\(.)", lambda m: _ESCAPES.get(m[1], m[1]), quoted, flags=re.DOTALL)
        elif bare is not None and not bare.startswith("["):  # `[$WIN32]` conditions are skipped
            yield "string", bare


def parse_keyvalues(text: str) -> dict[str, object]:
    """Nested dicts of strings, keys lower-cased as Valve reads them case-insensitively; the first of two equal keys
    wins. ValueError on unbalanced braces, a key without a value, or nesting deeper than MAX_DEPTH."""
    root: dict[str, object] = {}
    stack = [root]
    key: str | None = None
    for kind, value in _tokens(text):
        if kind == "open":
            if key is None or len(stack) > MAX_DEPTH:
                raise ValueError("misplaced or too deep '{'")
            child: dict[str, object] = {}
            stack[-1].setdefault(key.lower(), child)
            stack.append(child)
            key = None
        elif kind == "close":
            if key is not None or len(stack) == 1:
                raise ValueError("misplaced '}'")
            stack.pop()
        elif key is None:
            key = value
        else:
            stack[-1].setdefault(key.lower(), value)
            key = None
    if key is not None or len(stack) != 1:
        raise ValueError("unfinished KeyValues")
    return root


# --------------------------------------------------------------------------- #
# Which paths it opens
# --------------------------------------------------------------------------- #


def _local_mounts() -> tuple[str, ...] | None:
    """Windows: where the local volumes are mounted (`c:\\`, or a folder), normcased; a mapped network drive is no
    volume. None off Windows, where no such list exists."""
    if not hasattr(os, "listvolumes"):
        return None
    mounts: list[str] = []
    try:
        for volume in os.listvolumes():
            try:
                mounts += os.listmounts(volume)
            except OSError:  # a volume that went away meanwhile
                continue
    except OSError:
        return ()
    return tuple(os.path.normcase(mount) for mount in mounts if mount)


def _network_path(text: str) -> bool:
    """`\\\\host\\share`, `//host/share` or a mix: opening one would reach out to the host."""
    return len(text) >= 2 and text[0] in "\\/" and text[1] in "\\/"


def _under(name: str, mount: str) -> bool:
    return name == mount.rstrip(os.sep) or name.startswith(mount if mount.endswith(os.sep) else mount + os.sep)


def _local_path(text: str, mounts: tuple[str, ...] | None) -> bool:
    """A folder it may look in: absolute (a relative one is the current folder's), not spelled as a network path (an
    NT `\\??\\UNC\\host` isn't absolute either), and on Windows on a local volume."""
    if not text or "\0" in text or _network_path(text) or not os.path.isabs(text):
        return False
    # macOS's disks ignore case, and `/usr/../net` or a bare `/net` reach the automount too.
    folded = posixpath.normpath(text).casefold()
    if any(folded == prefix.rstrip("/") or folded.startswith(prefix) for prefix in NETWORK_PREFIXES):
        return False
    return mounts is None or any(_under(os.path.normcase(os.path.normpath(text)), mount) for mount in mounts)


def _read(path: Path, max_bytes: int) -> str | None:
    """The file's text, or None: not a regular file, stored only in the cloud, bigger than `max_bytes`, unreadable or
    not UTF-8 (a BOM is fine). The open handle is checked again, so a file swapped for a FIFO or a pipe after the first
    look is refused before a read could block on it."""
    try:
        info = os.stat(path)
        if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & CLOUD_ONLY:
            return None
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0))
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return None
            data = b""
            while len(data) <= max_bytes and (chunk := os.read(fd, max_bytes + 1 - len(data))):
                data += chunk
        finally:
            os.close(fd)
        return data.decode("utf-8-sig") if len(data) <= max_bytes else None
    except (OSError, ValueError):  # ValueError: UnicodeDecodeError, or a NUL in the path
        return None


def _key(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def _libraries(steam: Path, mounts: tuple[str, ...] | None, seen: set[str], app_id: str) -> list[Path]:
    """The libraries to search, none of them in `seen` (which it extends): the ones that list the game, else every
    other one and Steam's own folder."""
    text = _read(steam / "steamapps" / "libraryfolders.vdf", LIBRARIES_MAX_BYTES)
    try:
        folders = parse_keyvalues(text).get("libraryfolders") if text is not None else None
    except ValueError:
        folders = None
    listed: list[str] = []
    others: list[str] = []
    for key, entry in folders.items() if isinstance(folders, dict) else ():
        if len(listed) + len(others) >= MAX_LIBRARIES - 1:
            break
        if not key.isdigit():  # `contentstatsid` and other fields of the old format
            continue
        if isinstance(entry, str):  # before 2021: "1" "D:\\SteamLibrary"
            others.append(entry)
        elif isinstance(entry, dict) and isinstance(path := entry.get("path"), str):
            apps = entry.get("apps")  # a 2021 entry may have no list yet
            (listed if isinstance(apps, dict) and app_id in apps else others).append(path)
    # Decided on the whole list: when Steam lists the game only in libraries it may not open (a mapped drive), no
    # answer beats a leftover copy elsewhere.
    found: list[Path] = []
    for path in listed or [*others, str(steam)]:
        if _local_path(path, mounts) and (name := _key(path)) not in seen:
            seen.add(name)
            found.append(Path(path))
    return found


def _plain_name(name: object) -> bool:
    """A folder name on its own: no separator, no `..`, no drive."""
    return (isinstance(name, str) and name not in ("", ".", "..") and not any(c in name for c in "/\\:\0")
            and name.strip() == name)


def parse_steam_inf(text: str) -> int | None:
    """`ClientVersion=7045` as 7045; None when it is missing, empty, not plain digits or longer than 9 digits."""
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        key = key.strip()
        if sep and key.isascii() and key.lower() == "clientversion":  # ASCII only: casefold() reads a long s as an s
            value = value.strip()
            if value.isascii() and value.isdigit() and len(value) <= VERSION_MAX_DIGITS and int(value) > 0:
                return int(value)
            return None
    return None


def _version_in(library: Path, game: Game) -> int | None:
    manifest = _read(library / "steamapps" / f"appmanifest_{game.app_id}.acf", MANIFEST_MAX_BYTES)
    if manifest is None:
        return None
    try:
        state = parse_keyvalues(manifest).get("appstate")
    except ValueError:
        return None
    folder = state.get("installdir") if isinstance(state, dict) else None
    if not _plain_name(folder):
        return None
    game_folder = library / "steamapps" / "common" / str(folder) / "game" / str(game.version_folder)
    inf = _read(game_folder / "steam.inf", INF_MAX_BYTES)
    return parse_steam_inf(inf) if inf is not None else None


# --------------------------------------------------------------------------- #
# Steam's folder
# --------------------------------------------------------------------------- #


def _windows_steam_path() -> str | None:
    """`SteamPath` from `HKCU\\Software\\Valve\\Steam` (Steam writes it at every start), or None."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            value, kind = winreg.QueryValueEx(key, "SteamPath")
    except (ImportError, OSError):
        return None
    return value if kind == winreg.REG_SZ and isinstance(value, str) and value else None


def steam_roots(platform: str = sys.platform, home: Path | None = None,
                env: Mapping[str, str] | None = None) -> list[Path]:
    """The folders Steam may live in on this platform, most likely first. `os.environ` by default: on Windows its
    lookups ignore case, as the variables' names do."""
    env = os.environ if env is None else env
    if platform == "win32":
        roots = [path] if (path := _windows_steam_path()) else []
        if program_files := env.get("ProgramFiles(x86)") or env.get("ProgramFiles"):
            roots.append(os.path.join(program_files, "Steam"))
        return [Path(root) for root in roots]
    home = Path.home() if home is None else home
    if platform == "darwin":
        return [home / "Library" / "Application Support" / "Steam"]
    data = env.get("XDG_DATA_HOME", "")
    data_home = Path(data) if os.path.isabs(data) else home / ".local" / "share"  # a relative one is ignored (XDG)
    return [
        home / ".steam" / "steam",
        data_home / "Steam",
        home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",  # Flatpak
        home / "snap" / "steam" / "common" / ".local" / "share" / "Steam",  # Snap
    ]


def client_version(game: Game = DOTA2, roots: Iterable[Path] | None = None) -> int | None:
    """The installed game's `ClientVersion`, from the first Steam folder and library that has one, or None.
    Reads a few small files; sends nothing and never raises. Each folder is looked at once, even when two roots are
    the same folder (`~/.steam/steam` links to `~/.local/share/Steam`). A game without a `version_folder` is None
    before any file is touched."""
    if game.version_folder is None:
        return None
    try:
        mounts = _local_mounts()
        seen_roots: set[str] = set()
        seen_libraries: set[str] = set()
        for steam in steam_roots() if roots is None else roots:
            text = str(steam)
            if not _local_path(text, mounts) or (name := _key(text)) in seen_roots:
                continue
            seen_roots.add(name)
            for library in _libraries(Path(text), mounts, seen_libraries, str(game.app_id)):
                if (version := _version_in(library, game)) is not None:
                    return version
    except Exception:  # noqa: BLE001 - an odd file or platform must never stop the checks
        return None
    return None

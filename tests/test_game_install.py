"""The installed game's version from Steam's files: sample Steam folders in tmp_path, never the real one, and nothing
is sent anywhere. Most tests read Dota's; what differs between the games is at the end."""

from __future__ import annotations

import os
import sys
import time
import tracemalloc
import types
from pathlib import Path

import pytest

from wholagged import game_install
from wholagged.game_install import client_version, parse_keyvalues, parse_steam_inf, steam_roots
from wholagged.games import CS2, DEADLOCK, DOTA2

INF = """ClientVersion=7045
ServerVersion=7045
ProductName=dota2_workshop
appID=570
SourceRevision=11358592
VersionDate=Dec 18 2026
"""


def _vdf_path(path: Path) -> str:
    """A path as Steam writes it in a .vdf: backslashes doubled."""
    return str(path).replace("\\", "\\\\")


def _libraries(steam: Path, *libraries: tuple[Path, list[str]]) -> None:
    """Steam's current libraryfolders.vdf: one numbered entry per library, with its app ids."""
    entries = []
    for n, (path, apps) in enumerate(libraries):
        app_lines = "".join(f'\t\t\t"{app}"\t\t"123"\n' for app in apps)
        entries.append(f'\t"{n}"\n\t{{\n\t\t"path"\t\t"{_vdf_path(path)}"\n\t\t"label"\t\t""\n'
                       f'\t\t"apps"\n\t\t{{\n{app_lines}\t\t}}\n\t}}\n')
    _write(steam / "steamapps" / "libraryfolders.vdf", '"libraryfolders"\n{\n' + "".join(entries) + "}\n")


def _dota(library: Path, inf: str = INF, installdir: str = "dota 2 beta") -> None:
    _write(library / "steamapps" / "appmanifest_570.acf",
           f'"AppState"\n{{\n\t"appid"\t\t"570"\n\t"name"\t\t"Dota 2"\n\t"StateFlags"\t\t"4"\n'
           f'\t"installdir"\t\t"{installdir}"\n\t"buildid"\t\t"27523821"\n}}\n')
    _write(library / "steamapps" / "common" / installdir / "game" / "dota" / "steam.inf", inf)


def _write(path: Path, text: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode() if isinstance(text, str) else text)


@pytest.fixture
def steam(tmp_path) -> Path:
    root = tmp_path / "Steam"
    (root / "steamapps").mkdir(parents=True)
    return root


def test_reads_the_version_from_steams_own_library(steam):
    _libraries(steam, (steam, ["570", "228980"]))
    _dota(steam)
    assert client_version(roots=[steam]) == 7045


def test_finds_dota_in_a_second_library(steam, tmp_path):
    games = tmp_path / "Игры" / "SteamLibrary"  # a Cyrillic folder, as many players have
    _libraries(steam, (steam, ["228980"]), (games, ["570"]))
    _dota(games, INF.replace("7045", "7046"))
    assert client_version(roots=[steam]) == 7046


def test_prefers_the_library_that_lists_dota(steam, tmp_path):
    other = tmp_path / "Old"
    _libraries(steam, (steam, ["228980"]), (other, ["570"]))
    _dota(steam, INF.replace("7045", "7000"))  # a stale copy Steam no longer lists
    _dota(other)
    assert client_version(roots=[steam]) == 7045


def test_reads_the_old_library_list_without_apps(steam, tmp_path):
    games = tmp_path / "SteamLibrary"
    _write(steam / "steamapps" / "libraryfolders.vdf",
           f'"LibraryFolders"\n{{\n\t"TimeNextStatsReport"\t\t"1"\n\t"ContentStatsID"\t\t"-1"\n'
           f'\t"1"\t\t"{_vdf_path(games)}"\n}}\n')
    _dota(games)
    assert client_version(roots=[steam]) == 7045


def test_falls_back_to_steams_own_folder_without_a_library_list(steam):
    _dota(steam)
    assert client_version(roots=[steam]) == 7045


def test_takes_the_first_steam_folder_that_has_dota(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    first.mkdir()
    _dota(second)
    assert client_version(roots=[first, second]) == 7045
    assert client_version(roots=[tmp_path / "missing"]) is None
    assert client_version(roots=[]) is None


@pytest.mark.parametrize(
    ("inf", "version"),
    [
        (INF, 7045),
        ("\ufeffClientVersion=7045\r\nServerVersion=7045\r\n", 7045),  # a BOM and CRLF
        ("clientversion = 7045 \n", 7045),
        ("ServerVersion=7045\nClientVersion=7044\nClientVersion=9999\n", 7044),  # the first one
        ("ClientVersion=\n", None),
        ("ClientVersion=abc\n", None),
        ("ClientVersion=-5\n", None),
        ("ClientVersion=0\n", None),
        ("ClientVersion=1234567890\n", None),  # longer than any version
        ("ClientVersion=７０４５\n", None),  # full-width digits are digits to isdigit(), not to Valve
        ("ServerVersion=7045\n", None),
        ("", None),
    ],
)
def test_reads_only_a_plain_client_version(inf, version):
    assert parse_steam_inf(inf.removeprefix("\ufeff")) == version


def test_reads_a_steam_inf_with_a_bom(steam):
    _dota(steam, "\ufeffClientVersion=7045\r\n")
    assert client_version(roots=[steam]) == 7045


@pytest.mark.parametrize("installdir", ["..", ".", "", "../dota 2 beta", "a/b", "a\\b", "C:dota", " dota", "x\0y"])
def test_refuses_an_install_folder_that_isnt_a_plain_name(steam, installdir):
    _write(steam / "steamapps" / "appmanifest_570.acf",
           f'"AppState"\n{{\n\t"installdir"\t\t"{installdir.replace(chr(92), chr(92) * 2)}"\n}}\n')
    _write(steam / "steamapps" / "game" / "dota" / "steam.inf", INF)  # where ".." would lead
    _write(steam / "game" / "dota" / "steam.inf", INF)
    assert client_version(roots=[steam]) is None


def test_refuses_oversized_files(steam, monkeypatch):
    _dota(steam)
    monkeypatch.setattr(game_install, "INF_MAX_BYTES", len(INF) - 1)
    assert client_version(roots=[steam]) is None
    monkeypatch.setattr(game_install, "INF_MAX_BYTES", len(INF))
    assert client_version(roots=[steam]) == 7045
    monkeypatch.setattr(game_install, "MANIFEST_MAX_BYTES", 10)
    assert client_version(roots=[steam]) is None


def test_an_oversized_library_list_still_leaves_steams_own_folder(steam, tmp_path, monkeypatch):
    other = tmp_path / "Other"
    _libraries(steam, (other, ["570"]))
    _dota(other, INF.replace("7045", "7046"))
    _dota(steam)
    monkeypatch.setattr(game_install, "LIBRARIES_MAX_BYTES", 10)
    assert client_version(roots=[steam]) == 7045


@pytest.mark.parametrize(
    "broken",
    [
        b'"AppState"\n{\n\t"installdir"\t\t"dota 2 beta\n}\n',  # an unterminated string
        b'"AppState"\n{\n\t"installdir"\t\t"dota 2 beta"\n',  # an unclosed brace
        b'"AppState"\n}\n',
        b'"AppState"\n{\n\t"installdir"\n}\n',  # a key without a value
        b'"AppState"\n{\n\t"installdir"\t\t"dota 2 beta"\n}\n"x"\n',
        b"\xff\xfe\x00\x00not utf-8",
        b'"a"{"b"{"c"{"d"{"e"{"f"{"g"{"h"{"i"{"j"{}}}}}}}}}}',  # deeper than MAX_DEPTH
    ],
)
def test_a_broken_manifest_gives_none(steam, broken):
    _write(steam / "steamapps" / "appmanifest_570.acf", broken)
    _write(steam / "steamapps" / "common" / "dota 2 beta" / "game" / "dota" / "steam.inf", INF)
    assert client_version(roots=[steam]) is None


def test_a_broken_library_list_still_leaves_steams_own_folder(steam):
    _write(steam / "steamapps" / "libraryfolders.vdf", '"libraryfolders"\n{\n\t"0"\n\t{\n')
    _dota(steam)
    assert client_version(roots=[steam]) == 7045


def test_keyvalues_reads_escapes_comments_conditions_and_case():
    text = ('// written by Steam\n"LibraryFolders"\n{\n\t"0" { "Path" "C:\\\\Games\\\\Steam" "Label" "a \\"b\\"" }\n'
            '\t"1" { "path" "D:\\\\X" [$WIN32] }\n\tbare value\n}\n')
    assert parse_keyvalues(text) == {"libraryfolders": {
        "0": {"path": "C:\\Games\\Steam", "label": 'a "b"'}, "1": {"path": "D:\\X"}, "bare": "value",
    }}


def test_keyvalues_keeps_the_first_of_two_equal_keys():
    assert parse_keyvalues('"a" "1" "A" "2" "b" { "c" "3" } "B" { "c" "4" }') == {"a": "1", "b": {"c": "3"}}


@pytest.mark.parametrize(
    "text",
    ['"' + "\\" * 200_000, '"' + "\\a" * 100_000, '"' + "a" * 200_000, "{" * 100_000, "}" * 100_000,
     '"a" ' * 100_001],
)
def test_keyvalues_refuses_long_hostile_text_quickly(text):
    start = time.perf_counter()
    with pytest.raises(ValueError):
        parse_keyvalues(text)
    assert time.perf_counter() - start < 2  # linear: a backtracking pattern would take minutes


@pytest.mark.parametrize("text", ["/" * 200_000, "[" * 200_000, " \t\n" * 100_000])  # a comment, a condition
def test_keyvalues_reads_long_empty_text_quickly(text):
    start = time.perf_counter()
    assert parse_keyvalues(text) == {}
    assert time.perf_counter() - start < 2


def _spy_on_files(monkeypatch) -> list[str]:
    """Every path the module stats or opens, so a test can show it never touched one."""
    touched: list[str] = []
    real_stat, real_open = os.stat, os.open
    monkeypatch.setattr(game_install.os, "stat", lambda path, *a, **k: touched.append(str(path)) or real_stat(path, *a, **k))
    monkeypatch.setattr(game_install.os, "open", lambda path, *a, **k: touched.append(str(path)) or real_open(path, *a, **k))
    return touched


NETWORK = ["\\\\nas\\games", "//nas/games", "\\/nas/games", "/\\nas\\games", "\\\\?\\UNC\\nas\\games",
           "\\??\\UNC\\nas\\games", "/net/nas/games", "/Network/Servers/nas/games", "/NET/nas/games",
           "/usr/../net/nas/games", "/./network/nas", "/net"]


def _never_touched(network: str, touched: list[str]) -> bool:
    return not any("nas" in path or path.startswith(network) for path in touched)


@pytest.mark.parametrize("network", NETWORK)
def test_never_opens_a_library_on_a_network_path(steam, tmp_path, monkeypatch, network):
    """Opening `\\\\host\\share` makes Windows sign in to the host: nothing may be sent anywhere. Steam lists Dota only
    there, so the leftover copy in Steam's own folder must not answer either."""
    _write(steam / "steamapps" / "libraryfolders.vdf",
           f'"libraryfolders"\n{{\n\t"0"\n\t{{\n\t\t"path"\t\t"{network.replace(chr(92), chr(92) * 2)}"\n'
           f'\t\t"apps"\n\t\t{{\n\t\t\t"570"\t\t"1"\n\t\t}}\n\t}}\n}}\n')
    _dota(steam, INF.replace("7045", "7000"))
    other = tmp_path / "Other Steam"
    _dota(other)
    touched = _spy_on_files(monkeypatch)
    assert client_version(roots=[steam]) is None
    assert touched and _never_touched(network, touched)
    assert client_version(roots=[Path(network), other]) == 7045  # as a Steam folder of its own too
    assert _never_touched(network, touched)


def test_never_opens_a_folder_off_the_local_volumes(steam, monkeypatch):
    """Windows: a mapped network drive is no local volume (`os.listvolumes()`), so it is never opened."""
    _dota(steam)
    elsewhere = os.path.normcase(os.path.join(os.sep, "elsewhere")) + os.sep
    monkeypatch.setattr(game_install, "_local_mounts", lambda: (elsewhere,))
    touched = _spy_on_files(monkeypatch)
    assert client_version(roots=[steam]) is None
    assert touched == []
    monkeypatch.setattr(game_install, "_local_mounts", lambda: (os.path.normcase(steam.anchor),))
    assert client_version(roots=[steam]) == 7045


@pytest.mark.skipif(os.name != "nt", reason="volumes are listed on Windows only")
def test_the_local_volumes_hold_the_system_drive():
    mounts = game_install._local_mounts()
    assert mounts and os.path.normcase(os.environ["SystemDrive"] + "\\") in mounts


def test_skips_a_relative_library_path(steam, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _dota(tmp_path / "relative", INF.replace("7045", "7046"))
    _write(steam / "steamapps" / "libraryfolders.vdf",
           '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"relative"\n\t\t"apps"\n\t\t{\n\t\t\t"570"\t\t"1"\n'
           "\t\t}\n\t}\n}\n")
    _dota(steam)
    assert client_version(roots=[steam]) is None  # never the current folder's 7046; Steam lists Dota only there


@pytest.mark.skipif(os.name == "nt", reason="FIFOs are POSIX")
def test_never_waits_on_a_fifo(steam):
    _dota(steam)
    inf = steam / "steamapps" / "common" / "dota 2 beta" / "game" / "dota" / "steam.inf"
    inf.unlink()
    os.mkfifo(inf)
    assert client_version(roots=[steam]) is None


def test_never_raises(monkeypatch, steam):
    _dota(steam)

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(game_install, "_libraries", boom)
    assert client_version(roots=[steam]) is None
    monkeypatch.setattr(game_install, "steam_roots", boom)
    assert client_version() is None


def test_steam_roots_on_windows_come_from_the_registry_then_program_files(monkeypatch):
    monkeypatch.setattr(game_install, "_windows_steam_path", lambda: "c:/program files (x86)/steam")
    monkeypatch.delenv("ProgramFiles", raising=False)
    monkeypatch.setenv("ProgramFiles(x86)", "C:\\Program Files (x86)")  # read from os.environ, as the app does
    assert steam_roots("win32") == [
        Path("c:/program files (x86)/steam"), Path(os.path.join("C:\\Program Files (x86)", "Steam")),
    ]
    monkeypatch.setattr(game_install, "_windows_steam_path", lambda: None)
    assert steam_roots("win32", env={}) == []
    assert steam_roots("win32", env={"ProgramFiles": "C:\\Program Files"}) == [
        Path(os.path.join("C:\\Program Files", "Steam")),
    ]


def test_steam_roots_on_windows_need_no_home_folder(monkeypatch):
    def no_home():
        raise RuntimeError("no home")

    monkeypatch.setattr(Path, "home", no_home)
    monkeypatch.setattr(game_install, "_windows_steam_path", lambda: "c:/steam")
    assert steam_roots("win32", env={}) == [Path("c:/steam")]


class _FakeKey:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _fake_winreg(value, kind=1, missing=False):
    def open_key(root, path):
        assert path == "Software\\Valve\\Steam"
        if missing:
            raise FileNotFoundError(path)
        return _FakeKey()

    return types.SimpleNamespace(HKEY_CURRENT_USER=0x80000001, REG_SZ=1, OpenKey=open_key,
                                 QueryValueEx=lambda key, name: (value, kind))


@pytest.mark.parametrize(
    ("fake", "found"),
    [
        (_fake_winreg("c:/program files (x86)/steam"), "c:/program files (x86)/steam"),
        (_fake_winreg("c:/steam", kind=2), None),  # REG_EXPAND_SZ: not what Steam writes
        (_fake_winreg(""), None),
        (_fake_winreg(["c:/steam"], kind=7), None),
        (_fake_winreg("c:/steam", missing=True), None),  # Steam was never installed
    ],
)
def test_the_registry_reader_takes_only_a_plain_string(monkeypatch, fake, found):
    monkeypatch.setitem(sys.modules, "winreg", fake)
    assert game_install._windows_steam_path() == found


def test_steam_roots_on_macos_and_linux(tmp_path):
    assert steam_roots("darwin", tmp_path, {}) == [tmp_path / "Library" / "Application Support" / "Steam"]
    assert steam_roots("linux", tmp_path, {}) == [
        tmp_path / ".steam" / "steam",
        tmp_path / ".local" / "share" / "Steam",
        tmp_path / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",
        tmp_path / "snap" / "steam" / "common" / ".local" / "share" / "Steam",
    ]
    assert steam_roots("linux", tmp_path, {"XDG_DATA_HOME": str(tmp_path / "data")})[1] == tmp_path / "data" / "Steam"
    # A relative XDG_DATA_HOME is ignored, as the XDG spec says.
    assert steam_roots("linux", tmp_path, {"XDG_DATA_HOME": "data"})[1] == tmp_path / ".local" / "share" / "Steam"


def test_skips_a_relative_steam_folder(steam, tmp_path, monkeypatch):
    monkeypatch.chdir(steam)
    _dota(steam)
    assert client_version(roots=[Path(".")]) is None
    assert client_version(roots=[Path("."), steam]) == 7045


def test_never_reads_the_listed_librarys_stale_twin(steam, tmp_path):
    """Steam lists Dota in one library, whose version file is missing (an update, a lost drive): a leftover copy in
    Steam's own folder must not answer, or the app would call an up-to-date client outdated."""
    games = tmp_path / "Games"
    _libraries(steam, (steam, ["228980"]), (games, ["570"]))
    _dota(games)
    (games / "steamapps" / "common" / "dota 2 beta" / "game" / "dota" / "steam.inf").unlink()
    _dota(steam, INF.replace("7045", "7000"))
    assert client_version(roots=[steam]) is None


def test_reads_a_2021_library_list_whose_entries_have_no_apps(steam, tmp_path):
    games = tmp_path / "SteamLibrary"
    _write(steam / "steamapps" / "libraryfolders.vdf",
           f'"libraryfolders"\n{{\n\t"0"\n\t{{\n\t\t"path"\t\t"{_vdf_path(steam)}"\n\t}}\n'
           f'\t"1"\n\t{{\n\t\t"path"\t\t"{_vdf_path(games)}"\n\t}}\n}}\n')
    _dota(games)
    assert client_version(roots=[steam]) == 7045


def test_keeps_a_place_for_steams_own_folder_past_the_library_cap(steam, tmp_path, monkeypatch):
    monkeypatch.setattr(game_install, "MAX_LIBRARIES", 4)
    entries = "".join(f'\t"{n}"\t\t"{_vdf_path(tmp_path / f"lib{n}")}"\n' for n in range(1, 50))
    _write(steam / "steamapps" / "libraryfolders.vdf", f'"LibraryFolders"\n{{\n{entries}}}\n')
    _dota(steam)
    _dota(tmp_path / "lib10", INF.replace("7045", "7046"))  # past the cap: never searched
    touched = _spy_on_files(monkeypatch)
    assert client_version(roots=[steam]) == 7045
    assert not any("lib4" in path or "lib10" in path for path in touched)


def test_looks_at_the_same_steam_folder_once(steam, tmp_path, monkeypatch):
    calls = []
    libraries = game_install._libraries
    monkeypatch.setattr(game_install, "_libraries", lambda *a: calls.append(a[0]) or libraries(*a))
    assert client_version(roots=[steam, Path(str(steam) + os.sep), steam / "steamapps" / ".."]) is None
    assert len(calls) == 1


def test_reads_only_an_ascii_key():
    assert parse_steam_inf("ClientVer\u017fion=1234\n") is None  # a long s, which casefold() reads as an s


def test_skips_a_file_stored_only_in_the_cloud(steam, monkeypatch):
    """OneDrive's placeholders: opening one downloads it, so the attributes are read first."""
    _dota(steam)
    real_stat = os.stat

    def cloud_stat(path, *args, **kwargs):
        info = real_stat(path, *args, **kwargs)
        if str(path).endswith("steam.inf"):
            return types.SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400000)  # recall on data access
        return info

    monkeypatch.setattr(game_install.os, "stat", cloud_stat)
    assert client_version(roots=[steam]) is None


@pytest.mark.skipif(os.name == "nt", reason="FIFOs are POSIX")
def test_never_waits_on_a_file_swapped_for_a_fifo(steam, monkeypatch):
    """The first look saw a regular file; by the open it is a FIFO: the open handle is checked before any read."""
    _dota(steam)
    inf = steam / "steamapps" / "common" / "dota 2 beta" / "game" / "dota" / "steam.inf"
    regular = os.stat(inf)
    inf.unlink()
    os.mkfifo(inf)
    real_stat = os.stat
    monkeypatch.setattr(game_install.os, "stat",
                        lambda path, *a, **k: regular if str(path) == str(inf) else real_stat(path, *a, **k))
    assert client_version(roots=[steam]) is None


def test_keyvalues_keeps_memory_flat_on_a_long_string():
    """The string body's loop is possessive: Python's engine kept 153 bytes per character without it."""
    text = '"' + "a" * 256_000 + '" "' + "\\a" * 128_000 + '"'
    tracemalloc.start()
    try:
        assert len(parse_keyvalues(text)["a" * 256_000]) == 128_000
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 8_000_000


def test_nothing_imports_a_network_module():
    """It only reads files: no socket, HTTP or subprocess in the module."""
    source = Path(game_install.__file__).read_text(encoding="utf-8")
    for name in ("socket", "urllib", "http", "subprocess", "ctypes"):
        assert f"import {name}" not in source and f"from {name}" not in source


# -- The other games (WL-168) --------------------------------------------------------------------------------------


def _install(library: Path, app_id: int, folder: str, version: int) -> None:
    """A game as Steam installs it: its manifest, and its version under `game/<folder>`."""
    installdir = f"Game {app_id}"
    _write(library / "steamapps" / f"appmanifest_{app_id}.acf",
           f'"AppState"\n{{\n\t"appid"\t\t"{app_id}"\n\t"installdir"\t\t"{installdir}"\n}}\n')
    _write(library / "steamapps" / "common" / installdir / "game" / folder / "steam.inf", f"ClientVersion={version}\n")


def test_reads_deadlocks_version_from_its_own_manifest_and_folder(steam):
    _libraries(steam, (steam, ["1422450"]))
    _install(steam, 1422450, "citadel", 6001)  # the game's name inside its own files
    assert client_version(DEADLOCK, roots=[steam]) == 6001


def test_each_game_gives_its_own_version_when_both_are_installed(steam, tmp_path):
    other = tmp_path / "Other"
    _libraries(steam, (steam, ["570"]), (other, ["1422450"]))
    _dota(steam)
    _install(other, 1422450, "citadel", 6001)
    _dota(other, INF.replace("7045", "7000"))  # leftovers, each in the library Steam lists for the other game
    _install(steam, 1422450, "citadel", 5000)
    assert client_version(DOTA2, roots=[steam]) == client_version(roots=[steam]) == 7045  # Dota by default
    assert client_version(DEADLOCK, roots=[steam]) == 6001


def test_one_games_files_never_answer_for_another(steam):
    _dota(steam)
    assert client_version(DEADLOCK, roots=[steam]) is None
    (steam / "steamapps" / "appmanifest_570.acf").unlink()
    _install(steam, 1422450, "citadel", 6001)
    assert client_version(DOTA2, roots=[steam]) is None
    _install(steam, 570, "citadel", 6001)  # the right manifest, but the version of another game in its folder
    assert client_version(DOTA2, roots=[steam]) is None


def test_cs2_has_no_version_and_no_file_is_touched_for_it(steam, monkeypatch):
    """Valve doesn't publish the oldest CS2 it accepts: there is nothing to compare, so nothing to read."""
    _libraries(steam, (steam, ["730", "570"]))
    _dota(steam)
    for folder in ("csgo", "None"):  # its real folder, and what a `version_folder` of None would be spelt as
        _install(steam, 730, folder, 14000)
    touched = _spy_on_files(monkeypatch)
    monkeypatch.setattr(game_install, "steam_roots", lambda: touched.append("the registry") or [steam])
    assert client_version(CS2) is None
    assert client_version(CS2, roots=[steam]) is None
    assert touched == []
    assert client_version(DOTA2) == 7045 and "the registry" in touched  # the spies see a read when there is one

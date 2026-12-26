# PyInstaller spec for the Windows build (WL-81; why PyInstaller and one folder: DECISIONS 2026-11-29).
# One folder, never onefile, with two programs that share it:
#   wholagged.exe      the window, no console
#   wholagged-cli.exe  the same checks in the terminal (entry.py adds --cli)
# Build it from the repo root into a folder outside the repo (`.claude/rules/windows-build.md`):
#   uv run --group build pyinstaller packaging/windows/wholagged.spec --noconfirm --clean --distpath <dir>/dist --workpath <dir>/work
# The app is then <dir>/dist/wholagged/.

import sys
from pathlib import Path

# SPECPATH, workpath, Analysis, PYZ, EXE and COLLECT are the globals PyInstaller runs a spec with.
import wholagged
from wholagged import APP_NAME, CLI_PROGRAM, __version__

HERE = Path(SPECPATH)  # this file's folder
# The icons come from packaging/icon/make_icons.py (WL-76): the exes' .ico, and the window's PNGs, which the
# app reads from its package folder (gui.app_icon()), so they ship next to its modules.
ICON = HERE / "wholagged.ico"
WINDOW_ICONS = Path(wholagged.__file__).parent / "icons"

# Files the app never loads, matched on their place in the build, case-insensitively:
# - Qt's software OpenGL (19.7 MB) and Qt's own translations (6.7 MB; the app's texts are in wholagged.locales);
# - an app-local Universal CRT (ucrtbase.dll, api-ms-win-*.dll). Windows 10 and 11 always load their own, and
#   PyInstaller takes these from whatever folder on the builder's PATH has them;
# - Qt's generic input plugins (TUIO touch, which listens for touch events on UDP when asked for with -plugin) and
#   Qt Network, which only that plugin links (WL-128): it would bring the Public Suffix List (MPL 2.0) and libpsl.
LEFT_OUT_FILES = {"pyside6/opengl32sw.dll", "ucrtbase.dll", "pyside6/qt6network.dll"}
LEFT_OUT_PREFIXES = ("pyside6/translations/", "api-ms-win-", "pyside6/plugins/generic/")


def wanted(entry):
    dest = entry[0].replace("\\", "/").lower()
    return dest not in LEFT_OUT_FILES and not dest.startswith(LEFT_OUT_PREFIXES)


def foreign(entries, roots):
    """Files from outside `roots`: from a PATH folder anyone could have written to."""
    roots = [Path(root).resolve() for root in roots]
    return sorted(src for _, src, _ in entries if not any(Path(src).resolve().is_relative_to(root) for root in roots))


def version_numbers(version):
    """`__version__` as the four numbers of a Windows version resource: "0.8.0" → (0, 8, 0, 0), "1.0.0rc1" →
    (1, 0, 0, 0). Only the leading digits of a part count, and a missing part is 0."""
    numbers = []
    for part in version.split(".")[:4]:
        digits = ""
        for char in part:
            if not ("0" <= char <= "9"):
                break
            digits += char
        numbers.append(int(digits or "0"))
    return tuple(numbers + [0] * (4 - len(numbers)))


def version_info(name):
    """The version resource Explorer's Details tab and Task Manager read: the program's name and `__version__`.
    The strings are names, so the table is language-neutral (0000) in UTF-16 (04B0)."""
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo,
        StringFileInfo,
        StringStruct,
        StringTable,
        VarFileInfo,
        VarStruct,
        VSVersionInfo,
    )

    numbers = version_numbers(__version__)
    strings = {
        "ProductName": APP_NAME,
        "ProductVersion": __version__,
        "FileDescription": name,  # the name Task Manager shows for the process
        "FileVersion": __version__,
        "InternalName": name,
        "OriginalFilename": f"{name}.exe",
    }
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo([StringTable("000004B0", [StringStruct(key, value) for key, value in strings.items()])]),
            VarFileInfo([VarStruct("Translation", [0x0000, 0x04B0])]),
        ],
    )


a = Analysis(
    [str(HERE / "entry.py")],
    datas=[(str(WINDOW_ICONS / "*.png"), "wholagged/icons")],
    # QtNetwork comes in only because the PySide6 package lists it; the app's HTTPS is Python's ssl. Its TLS
    # plugins made PyInstaller look for Qt's OpenSSL DLLs on PATH, and take Git's from a Git Bash PATH. Qt6Network.dll
    # still came along for the TUIO plugin: LEFT_OUT_* drops both.
    excludes=["tkinter", "PySide6.QtNetwork"],
    noarchive=False,
)
a.binaries = [entry for entry in a.binaries if wanted(entry)]
a.datas = [entry for entry in a.datas if wanted(entry)]
# Everything shipped comes from the Python install, the venv, PyInstaller's own work folder (base_library.zip),
# or the app's own icon folder (from src/ in an editable install).
if stray := foreign(a.binaries + a.datas, [sys.base_prefix, sys.prefix, workpath, WINDOW_ICONS]):
    raise SystemExit("The build would ship files from outside Python and the venv:\n" + "\n".join(stray))
pyz = PYZ(a.pure)


def program(name, console):
    # UPX stays off: packed exes trip antivirus heuristics (DECISIONS 2026-11-29).
    return EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=name,
        console=console,
        icon=str(ICON),  # not PyInstaller's own (WL-76)
        version=version_info(name),
        upx=False,
        strip=False,
        debug=False,
    )


COLLECT(
    program(APP_NAME, console=False),
    program(CLI_PROGRAM.removesuffix(".exe"), console=True),
    a.binaries,
    a.datas,
    name=APP_NAME,
    upx=False,
    strip=False,
)

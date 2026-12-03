# PyInstaller spec for the Windows build (WL-81; why PyInstaller and one folder: DECISIONS 2026-11-29).
# One folder, never onefile, with two programs that share it:
#   wholagged.exe      the window, no console
#   wholagged-cli.exe  the same checks in the terminal (entry.py adds --cli)
# Build it from the repo root into a folder outside the repo (`.claude/rules/packaging.md`):
#   uv run --group build pyinstaller packaging/windows/wholagged.spec --noconfirm --clean --distpath <dir>/dist --workpath <dir>/work
# The app is then <dir>/dist/wholagged/.

import sys
from pathlib import Path

# SPECPATH, workpath, Analysis, PYZ, EXE and COLLECT are the globals PyInstaller runs a spec with.
from wholagged import APP_NAME, CLI_PROGRAM

HERE = Path(SPECPATH)  # this file's folder

# Files the app never loads, matched on their place in the build, case-insensitively:
# - Qt's software OpenGL (19.7 MB) and Qt's own translations (6.7 MB; the app's texts are in wholagged.locales);
# - an app-local Universal CRT (ucrtbase.dll, api-ms-win-*.dll). Windows 10 and 11 always load their own, and
#   PyInstaller takes these from whatever folder on the builder's PATH has them.
LEFT_OUT_FILES = {"pyside6/opengl32sw.dll", "ucrtbase.dll"}
LEFT_OUT_PREFIXES = ("pyside6/translations/", "api-ms-win-")


def wanted(entry):
    dest = entry[0].replace("\\", "/").lower()
    return dest not in LEFT_OUT_FILES and not dest.startswith(LEFT_OUT_PREFIXES)


def foreign(entries, roots):
    """Files from outside `roots`: from a PATH folder anyone could have written to."""
    roots = [Path(root).resolve() for root in roots]
    return sorted(src for _, src, _ in entries if not any(Path(src).resolve().is_relative_to(root) for root in roots))


a = Analysis(
    [str(HERE / "entry.py")],
    excludes=["tkinter"],
    noarchive=False,
)
a.binaries = [entry for entry in a.binaries if wanted(entry)]
a.datas = [entry for entry in a.datas if wanted(entry)]
# Everything shipped comes from the Python install, the venv, or PyInstaller's own work folder (base_library.zip).
if stray := foreign(a.binaries + a.datas, [sys.base_prefix, sys.prefix, workpath]):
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

"""The Windows build (WL-81): `packaging/windows/`, built with PyInstaller from the `build` dependency group.

The build itself takes a minute and needs Windows, so it isn't run here: these tests pin its inputs. How to
build and check it is in `.claude/rules/windows-build.md`.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
import tomllib
from pathlib import Path

import pytest

import wholagged

ROOT = Path(__file__).parents[1]
WINDOWS = ROOT / "packaging" / "windows"
SPEC = (WINDOWS / "wholagged.spec").read_text(encoding="utf-8")
MAIN = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
LOCK = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))


def _entry():
    spec = importlib.util.spec_from_file_location("wholagged_windows_entry", WINDOWS / "entry.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # its sys.exit() runs only as __main__
    return module


@pytest.mark.parametrize(
    ("program", "args", "expected"),
    [
        ("wholagged.exe", [], []),
        ("wholagged.exe", ["--lang", "ru"], ["--lang", "ru"]),
        ("wholagged-cli.exe", [], ["--cli"]),
        ("WHOLAGGED-CLI.EXE", ["--lang", "en"], ["--cli", "--lang", "en"]),  # Windows names ignore case
        ("wholagged-cli.exe", ["--cli", "--lang", "en"], ["--cli", "--lang", "en"]),  # never twice
    ],
)
def test_terminal_program_runs_the_cli_and_the_windowed_one_the_window(monkeypatch, program, args, expected):
    seen = []
    monkeypatch.setattr(sys, "executable", str(Path("C:/Program Files/wholagged") / program))
    monkeypatch.setattr(sys, "argv", [program, *args])
    monkeypatch.setattr(wholagged, "main", lambda: seen.append(sys.argv[1:]) or 7)
    assert _entry().run() == 7
    assert seen == [expected]


def _spec_function(name: str):
    """A function from the spec with the constants it reads, without running PyInstaller's Analysis."""
    tree = ast.parse(SPEC)
    keep = [
        node for node in tree.body
        if (isinstance(node, ast.FunctionDef) and node.name == name)
        or (isinstance(node, ast.Assign) and all(getattr(t, "id", "").startswith("LEFT_OUT") for t in node.targets))
    ]
    namespace: dict = {"sys": sys, "Path": Path}  # the spec's own imports
    exec(compile(ast.Module(keep, type_ignores=[]), "wholagged.spec", "exec"), namespace)  # noqa: S102 - our own file
    return namespace[name]


@pytest.mark.parametrize(
    ("destination", "kept"),
    [
        ("PySide6/opengl32sw.dll", False),  # software OpenGL: 19.7 MB a widgets window never loads
        ("PySide6\\OPENGL32SW.DLL", False),
        ("PySide6/translations/qtbase_ru.qm", False),  # Qt's own texts: 6.7 MB, the app has its own
        ("PySide6/translations/qt_help_hy.qm", False),
        ("otherpackage/translations/ru.mo", True),  # only Qt's: another package's translations would be its data
        ("opengl32sw.dll", True),  # only Qt's copy is matched, by its place
        ("ucrtbase.dll", False),  # an app-local Universal CRT: Windows 10 and 11 always load their own
        ("api-ms-win-crt-runtime-l1-1-0.dll", False),
        ("API-MS-WIN-CORE-FILE-L1-1-0.DLL", False),
        ("PySide6/Qt6Core.dll", True),
        ("PySide6/plugins/platforms/qwindows.dll", True),
        ("PySide6/Qt6Network.dll", False),  # only the TUIO plugin links it (WL-128): the PSL and libpsl stay out
        ("PySide6/plugins/generic/qtuiotouchplugin.dll", False),  # TUIO touch listens on UDP when asked for
        ("PySide6/plugins/imageformats/qjpeg.dll", True),
        ("PySide6/Qt6NetworkAuth.dll", True),  # only Qt Network itself is matched, by its full name
        ("wholagged/locales/ru.py", True),  # the app's own translations stay
        ("python315.dll", True),
        ("VCRUNTIME140.dll", True),  # the MSVC runtime does ship: Windows doesn't always have it
    ],
)
def test_build_leaves_out_only_what_the_app_never_loads(destination, kept):
    assert _spec_function("wanted")((destination, "C:/source/file", "BINARY")) is kept


def test_build_refuses_files_from_outside_python_and_the_venv(tmp_path):
    foreign = _spec_function("foreign")
    work = tmp_path / "work"
    roots = [sys.base_prefix, sys.prefix, str(work)]
    inside = [
        ("python315.dll", str(Path(sys.base_prefix) / "python315.dll"), "BINARY"),
        ("PySide6/Qt6Core.dll", str(Path(sys.prefix) / "Lib" / "site-packages" / "PySide6" / "Qt6Core.dll"), "BINARY"),
        ("base_library.zip", str(work / "wholagged" / "base_library.zip"), "DATA"),  # PyInstaller makes it there
    ]
    planted = str(tmp_path / "on-the-path" / "IPHLPAPI.DLL")  # a PATH folder anyone could have written to
    assert foreign(inside, roots) == []
    assert foreign([*inside, ("IPHLPAPI.DLL", planted, "BINARY")], roots) == [planted]
    # and the build uses it; the one root outside Python is the app's own icon folder (WL-76), not all of src/
    assert "foreign(a.binaries + a.datas, [sys.base_prefix, sys.prefix, workpath, WINDOW_ICONS])" in SPEC
    assert 'WINDOW_ICONS = Path(wholagged.__file__).parent / "icons"' in SPEC


def test_both_programs_have_the_app_icon_and_a_version_resource():
    code = ast.unparse(ast.parse(SPEC))
    assert "ICON = HERE / 'wholagged.ico'" in code
    assert (WINDOWS / "wholagged.ico").is_file()
    # program() makes both exes, so both get them; without icon= PyInstaller puts its own icon on them
    assert "icon=str(ICON)" in code and "version=version_info(name)" in code
    assert "'ProductName': APP_NAME" in code and "'FileVersion': __version__" in code
    # the window's PNGs ship where gui.app_icon() looks for them: <package>/icons
    assert "datas=[(str(WINDOW_ICONS / '*.png'), 'wholagged/icons')]" in code


def test_build_leaves_out_qt_network():
    # Never used (HTTPS is Python's ssl); its TLS plugins sent PyInstaller looking for OpenSSL DLLs on PATH, and
    # from Git Bash it took Git's (WL-76)
    assert "excludes=['tkinter', 'PySide6.QtNetwork']" in ast.unparse(ast.parse(SPEC))
    assert "QtNetwork" not in (ROOT / "src" / "wholagged" / "gui.py").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("version", "numbers"),
    [
        ("0.8.0", (0, 8, 0, 0)),
        ("1.2.3.4", (1, 2, 3, 4)),
        ("1.0", (1, 0, 0, 0)),
        ("1.0.0rc1", (1, 0, 0, 0)),  # a pre-release keeps its leading digits
        ("2.0.0.dev3", (2, 0, 0, 0)),
        ("1.2.3.4.5", (1, 2, 3, 4)),  # a version resource holds four numbers
    ],
)
def test_version_resource_numbers_come_from_the_version(version, numbers):
    assert _spec_function("version_numbers")(version) == numbers


def test_build_is_one_folder_with_a_windowed_and_a_terminal_program_never_upx():
    code = ast.unparse(ast.parse(SPEC))  # without the comments, which say "never onefile"
    assert "onefile" not in code.lower()
    assert "exclude_binaries=True" in code  # the DLLs go next to the exes (COLLECT), not into them
    assert "COLLECT(" in code
    assert "program(APP_NAME, console=False)" in code
    assert "program(CLI_PROGRAM.removesuffix('.exe'), console=True)" in code
    assert "upx=True" not in code and code.count("upx=False") == 2


def test_pyinstaller_is_locked_in_the_build_group_and_left_out_of_a_plain_sync():
    assert [req.split(">=")[0] for req in MAIN["dependency-groups"]["build"]] == ["pyinstaller"]
    assert "pyinstaller" not in str(MAIN["project"]["dependencies"])
    # uv syncs only `dev` by default; a default-groups setting with `build` (or "all") would install PyInstaller
    # everywhere.
    default_groups = MAIN.get("tool", {}).get("uv", {}).get("default-groups", ["dev"])
    assert isinstance(default_groups, list) and "build" not in default_groups
    assert [package["version"] for package in LOCK["package"] if package["name"] == "pyinstaller"]

"""Packs the Windows build into an MSIX for the Microsoft Store (WL-82). From the repo root, after PyInstaller:

    uv run python packaging/windows/make_msix.py --app <dir>/dist/wholagged --out <dir>/msix

It builds `<out>/layout`: PyInstaller's folder (`wholagged.spec`), the logos (`msix/Assets/`, from
`packaging/icon/make_icons.py`), the manifest (`msix/AppxManifest.xml`, filled in) and `licenses/`: wholagged's
own license, the bundled Python's, and the GNU LGPL and GPL that Qt, PySide6 and Shiboken come under, which ask
for their text with every copy (WL-123). It indexes the logos and the description in the three languages into
`resources.pri` (makepri), then packs `<out>/wholagged-<version>-x64.msix` (makeappx), with the newest Windows
SDK's tools. It signs nothing: Partner Center signs the Store's copy, and the install test signs its own
throwaway copy (WL-115).

The Store identity comes from Partner Center and stays out of the repo (it can name the owner): give all three
of `--identity-name`, `--publisher` and `--publisher-display-name` for a Store build, or none of them for a
local test identity.

Everything in `--app` ships in a public package, so the folder may hold only the build's own kinds of files,
no links, nothing the spec leaves out (`NEVER_SHIPPED`) and no more than `APP_BUDGET_MB`: these catch what a
new PyInstaller or Qt would change unnoticed. `--out` must be outside the repo (a Store build carries the
identity, in forms the commit guard can't read), new or empty, or a folder this script made before: it clears
only its own folders there.
"""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path
from xml.sax.saxutils import escape

from wholagged import APP_NAME, CLI_PROGRAM, __version__
from wholagged.locales import en, hy, ru

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MSIX = HERE / "msix"
TEMPLATE = MSIX / "AppxManifest.xml"
PRICONFIG = MSIX / "priconfig.xml"
ASSETS = MSIX / "Assets"
SDK_BIN = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
MARKER = ".make_msix"  # written into --out, so a later run knows the folder is its own
# The license texts in the package's licenses/ folder, by the name each gets there. LGPL v3 §4 asks for the LGPL and
# the GPL with every copy of Qt, PySide6 and Shiboken; their wheels hold only Qt's commercial license, so the texts
# are committed here, verbatim from gnu.org. Python's is taken from the build (below).
LICENSES = {
    f"{APP_NAME}.txt": ROOT / "LICENSE",
    "LGPL-3.0.txt": HERE / "licenses" / "LGPL-3.0.txt",
    "GPL-3.0.txt": HERE / "licenses" / "GPL-3.0.txt",
}
# "Changing it is not allowed": the SHA-256 of gnu.org's lgpl-3.0.txt and gpl-3.0.txt (2026-12-06) with LF line ends
# (Git may check them out with CRLF). Checked here, not only in the tests: store.yml runs none before it packs.
VERBATIM = {
    "LGPL-3.0.txt": "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118",
    "GPL-3.0.txt": "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986",
}
PYTHON_LICENSE = "Python.txt"
# The Python running this script: `uv run` gives the project's venv, the same one PyInstaller ran in, whose base
# install holds the DLL PyInstaller bundled and the LICENSE.txt that goes with it. python.org's text is longer than
# uv's managed Python's (CI), so the text must be the build's own: python_license() checks the DLL is the same.
PYTHON_HOME = Path(sys.base_prefix)
PYTHON_DLL = f"python{sys.version_info.major}{sys.version_info.minor}.dll"
# The one file in the package from outside the repo, so nothing reviewed it: it must look like Python's license
# (python.org's is 35 KB, uv's 24 KB) and hold no control character but line ends, tabs and form feeds.
PYTHON_LICENSE_HEADING = b"PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2"
PYTHON_LICENSE_MAX = 256 * 1024
NOT_TEXT = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f�]")  # C0 and C1 controls but \t \n \f \r; not UTF-8
# What make_msix.py adds at the layout's top level: a build folder holding one of these would clash with it.
LAYOUT_NAMES = ("Assets", "licenses", "AppxManifest.xml", "resources.pri")

# The languages the manifest declares, each with its catalogue: the description is the window's subtitle.
LANGUAGES = {"en-US": en.MESSAGES, "hy-AM": hy.MESSAGES, "ru-RU": ru.MESSAGES}
TEST_IDENTITY = {
    "identity_name": f"{APP_NAME}.LocalTest",
    "publisher": f"CN={APP_NAME}-local-test",
    "publisher_display_name": APP_NAME,
}
# What PyInstaller's folder holds: programs, libraries, Python's zipped modules and the window's icons.
APP_FILE_TYPES = {".exe", ".dll", ".pyd", ".zip", ".png"}
# What wholagged.spec leaves out (`wanted()`, `excludes`), refused wherever it turns up in the folder. Matched on
# "/" + the file's path inside it, in lower case. The spec's tests pin its filters, not what a new PyInstaller or
# Qt actually ships, so a file that comes back another way stops the build here (WL-83).
NEVER_SHIPPED = {
    "*/opengl32sw.dll": "Qt's software OpenGL",
    "*/pyside6/translations/*": "one of Qt's own translations",
    "*/pyside6/plugins/tls/*": "a Qt TLS plugin (the app's HTTPS is Python's ssl)",
    "*/ucrtbase.dll": "an app-local Universal CRT",
    "*/api-ms-win-*.dll": "an app-local Universal CRT",
}
MB = 1024 * 1024
APP_BUDGET_MB = 80  # the folder is 70.7 MB (PySide6 6.12, PyInstaller 6); growing past this needs a look first
# Escapes for a value inside a "…" attribute (quoteattr would switch to '…' and leave a " raw).
ATTRIBUTE = {'"': "&quot;", "'": "&apos;", "\n": "&#10;", "\r": "&#13;", "\t": "&#9;"}
X64 = 0x8664  # IMAGE_FILE_MACHINE_AMD64: the manifest says ProcessorArchitecture="x64"


def msix_version(version: str) -> str:
    """`__version__` as an MSIX version: four numbers, the last 0 (the Store keeps it for itself).
    "0.9.2" → "0.9.2.0", "1.0.0rc1" → "1.0.0.0"; a part counts by its leading digits."""
    numbers = [int(re.match(r"\d*", part)[0] or 0) for part in version.split(".")[:3]]
    return ".".join(map(str, [*numbers, 0, 0, 0][:3] + [0]))


def manifest(identity: dict[str, str]) -> str:
    """The template with every `{name}` filled in, each value escaped for an XML attribute."""
    fields = {**identity, "version": msix_version(__version__), "app_name": APP_NAME, "cli_program": CLI_PROGRAM}
    text = TEMPLATE.read_text(encoding="utf-8")
    missing = set(re.findall(r"\{(\w+)\}", text)) - fields.keys()
    if missing:
        raise SystemExit(f"{TEMPLATE.name}: no value for {sorted(missing)}")
    return re.sub(r"\{(\w+)\}", lambda m: escape(fields[m[1]], ATTRIBUTE), text)


def resw(description: str) -> str:
    """A .resw (the resource format makepri reads) with the one string the manifest names: Description."""
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<root>\n'
        '  <resheader name="resmimetype"><value>text/microsoft-resx</value></resheader>\n'
        '  <resheader name="version"><value>2.0</value></resheader>\n'
        f'  <data name="Description" xml:space="preserve"><value>{escape(description)}</value></data>\n'
        "</root>\n"
    )


def identity_from(args: argparse.Namespace) -> dict[str, str]:
    """All three Store values, or none (the test identity): a half-set identity (an unset CI variable is "")
    would pack a Store name with the test publisher, which only Partner Center would notice."""
    given = {field: getattr(args, field) for field in TEST_IDENTITY if getattr(args, field) is not None}
    if not given:
        return dict(TEST_IDENTITY)
    empty = [field for field in TEST_IDENTITY if not (given.get(field) or "").strip()]
    if empty:
        raise SystemExit("give all of --identity-name, --publisher and --publisher-display-name, none empty "
                         f"(missing: {', '.join('--' + f.replace('_', '-') for f in empty)})")
    return given


def check_folders(app: Path, out: Path) -> None:
    if out.is_relative_to(ROOT):
        raise SystemExit(f"--out {out} is inside the repo: a Store build would sit next to files that get committed")
    if out.is_relative_to(app) or app.is_relative_to(out):
        raise SystemExit("--app and --out must not contain each other")
    if out.is_dir() and any(out.iterdir()) and not (out / MARKER).is_file():
        raise SystemExit(f"--out {out} has other files in it: give a new or empty folder")


def check_app(app: Path) -> None:
    """The folder ships whole in a public package: only the build's own file types, no links or junctions,
    nothing the spec leaves out, and no more than its size budget."""
    for program in (f"{APP_NAME}.exe", CLI_PROGRAM):
        if not (app / program).is_file():
            raise SystemExit(f"{app} has no {program}: build it with wholagged.spec first")
    reserved = {name.lower() for name in LAYOUT_NAMES}
    if clash := sorted(path.name for path in app.iterdir() if path.name.lower() in reserved):
        raise SystemExit(f"{app} has its own {', '.join(clash)}, which make_msix.py adds to the package: "
                         "rename it in the spec")
    size = 0
    for path in app.rglob("*"):  # rglob doesn't follow links, and every link is refused anyway
        info = path.lstat()
        attributes = getattr(info, "st_file_attributes", 0)
        if path.is_symlink() or path.is_junction() or attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            raise SystemExit(f"{path} is a link: copy real files into the build folder")
        if not stat.S_ISREG(info.st_mode):
            continue
        inside = "/" + path.relative_to(app).as_posix().lower()
        if why := next((why for pattern, why in NEVER_SHIPPED.items() if fnmatchcase(inside, pattern)), None):
            raise SystemExit(f"{path} is {why}, which wholagged.spec leaves out: a new PyInstaller or Qt brought it "
                             "back, so leave it out again in the spec")
        if path.suffix.lower() not in APP_FILE_TYPES:
            raise SystemExit(f"{path} isn't part of the build ({', '.join(sorted(APP_FILE_TYPES))}): remove it")
        size += info.st_size
    if size > APP_BUDGET_MB * MB:
        raise SystemExit(f"{app} holds {size / MB:.1f} MB, over its {APP_BUDGET_MB} MB budget: find what a new "
                         "PyInstaller or Qt added before shipping it, and raise APP_BUDGET_MB only for a reason")
    machine = pe_machine(app / f"{APP_NAME}.exe")
    if machine != X64:
        raise SystemExit(f"{APP_NAME}.exe is built for machine 0x{machine:04x}, not x64: build with an x64 Python")


def read_license(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f"{path} is missing or a link: the package must carry it as a real file")
    return path.read_bytes()


def python_license(app: Path) -> bytes:
    """The LICENSE.txt of the Python the build bundles. A build from another Python (another version, or
    python.org's instead of uv's) stops here rather than ship the wrong text, and so does a text that doesn't
    look like Python's license."""
    bundled, ours = app / "_internal" / PYTHON_DLL, PYTHON_HOME / PYTHON_DLL
    if not bundled.is_file() or not ours.is_file() or not filecmp.cmp(bundled, ours, shallow=False):
        raise SystemExit(f"{app} doesn't bundle this Python's {PYTHON_DLL} ({PYTHON_HOME}): pack with the Python "
                         "it was built with, so its license text is the right one")
    path = PYTHON_HOME / "LICENSE.txt"
    data = read_license(path)
    text = data.decode("utf-8", errors="replace")  # bytes that aren't UTF-8 become U+FFFD, refused below
    if len(data) > PYTHON_LICENSE_MAX or PYTHON_LICENSE_HEADING not in data or NOT_TEXT.search(text):
        raise SystemExit(f"{path} doesn't look like Python's license (UTF-8 text up to {PYTHON_LICENSE_MAX // 1024} "
                         "KB, no control characters, the PSF License): check that Python install")
    return data


def license_texts(app: Path) -> dict[str, bytes]:
    """`licenses/`'s files by name, read and checked before anything is written: the GNU texts as gnu.org gives
    them, and the bundled Python's own."""
    texts = {name: read_license(path) for name, path in LICENSES.items()}
    for name, digest in VERBATIM.items():
        if hashlib.sha256(texts[name].replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise SystemExit(f"{LICENSES[name]} isn't gnu.org's text, which must ship unchanged: restore it with git")
    return {**texts, PYTHON_LICENSE: python_license(app)}


def write_licenses(folder: Path, texts: dict[str, bytes]) -> None:
    folder.mkdir()
    for name, data in texts.items():
        (folder / name).write_bytes(data)


def pe_machine(exe: Path) -> int:
    """The `Machine` field of a Windows program's PE header (0x8664 = x64, 0xaa64 = ARM64)."""
    with exe.open("rb") as file:
        file.seek(0x3C)
        (offset,) = struct.unpack("<I", file.read(4))
        file.seek(offset)
        signature, machine = struct.unpack("<4sH", file.read(6))
    if signature != b"PE\0\0":
        raise SystemExit(f"{exe} is not a Windows program")
    return machine


def sdk_tool(name: str) -> Path:
    """The newest installed Windows SDK's x64 copy of a tool (makeappx, makepri)."""
    found = [p for p in SDK_BIN.glob(f"10.*/x64/{name}.exe") if re.fullmatch(r"10(\.\d+){3}", p.parts[-3])]
    if not found:
        raise SystemExit(f"{name}.exe not found under {SDK_BIN}: install the Windows SDK")
    return max(found, key=lambda p: tuple(map(int, p.parts[-3].split("."))))


def decode(output: bytes) -> str:
    """makepri writes UTF-16 into a pipe, makeappx plain bytes."""
    return output.decode("utf-16-le" if output[1:2] == b"\0" else "utf-8", errors="replace")


def run(*args: str | Path) -> None:
    """Run an SDK tool; its file-by-file log is shown only when it fails."""
    print(">", " ".join(map(str, args)), flush=True)
    proc = subprocess.run([str(a) for a in args], capture_output=True, check=False)  # noqa: S603 - SDK tools, fixed argv
    if proc.returncode != 0:
        sys.stdout.write(decode(proc.stdout) + decode(proc.stderr))
        raise SystemExit(f"{Path(args[0]).name} failed with exit code {proc.returncode}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--app", type=Path, required=True, help="PyInstaller's folder: <dir>/dist/wholagged")
    parser.add_argument("--out", type=Path, required=True, help="a new or empty folder outside the repo")
    for field in TEST_IDENTITY:
        parser.add_argument("--" + field.replace("_", "-"), dest=field)
    args = parser.parse_args(argv)
    identity = identity_from(args)
    app, out = args.app.resolve(), args.out.resolve()
    check_folders(app, out)
    check_app(app)
    licenses = license_texts(app)

    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text("Made by packaging/windows/make_msix.py, which clears layout/ and strings/ here.\n",
                              encoding="utf-8")
    layout, strings = out / "layout", out / "strings"
    for folder in (layout, strings):
        if folder.exists():
            shutil.rmtree(folder)
    shutil.copytree(app, layout)
    shutil.copytree(ASSETS, layout / "Assets")
    write_licenses(layout / "licenses", licenses)
    (layout / "AppxManifest.xml").write_text(manifest(identity), encoding="utf-8")

    # makepri reads the logos and the strings from one project folder; the strings go into resources.pri
    # only, so they live outside the layout and are never packed as files.
    shutil.copytree(ASSETS, strings / "Assets")
    for language, messages in LANGUAGES.items():
        folder = strings / "Strings" / language
        folder.mkdir(parents=True)
        (folder / "Resources.resw").write_text(resw(messages["app.subtitle"]), encoding="utf-8")
    run(sdk_tool("makepri"), "new", "/pr", strings, "/cf", PRICONFIG, "/mn", layout / "AppxManifest.xml",
        "/of", layout / "resources.pri", "/o")

    package = out / f"{APP_NAME}-{msix_version(__version__)}-x64.msix"
    run(sdk_tool("makeappx"), "pack", "/d", layout, "/p", package, "/o")
    print(package)
    return 0


if __name__ == "__main__":
    sys.exit(main())

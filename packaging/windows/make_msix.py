"""Packs the Windows build into an MSIX for the Microsoft Store (WL-82). From the repo root, after PyInstaller, in
the environment it built from (NOTICES.txt names PyInstaller's version):

    uv run --group build python packaging/windows/make_msix.py --app <dir>/dist/wholagged --out <dir>/msix

It builds `<out>/layout`: PyInstaller's folder (`wholagged.spec`), the logos (`msix/Assets/`, from
`packaging/icon/make_icons.py`), the manifest (`msix/AppxManifest.xml`, filled in) and `licenses/`: wholagged's
own license, the bundled Python's, the texts committed under `packaging/windows/licenses/` (the GNU LGPL and GPL
for Qt, PySide6 and Shiboken, WL-123; what Python incorporates, Apache 2.0, WL-124), each pinned in `VERBATIM`,
and NOTICES.txt, which names every part with its version, license, texts, source and files (WL-125). It indexes
the logos and the description in the three languages into
`resources.pri` (makepri), then packs `<out>/wholagged-<version>-x64.msix` (makeappx), with the newest Windows
SDK's tools. It signs nothing: Partner Center signs the Store's copy, and the install test signs its own
throwaway copy (WL-115).

The Store identity comes from Partner Center and stays out of the repo (it can name the owner): give all three
of `--identity-name`, `--publisher` and `--publisher-display-name` for a Store build, or none of them for a
local test identity.

Everything in `--app` ships in a public package, so the folder may hold only the build's own kinds of files,
no links, nothing the spec leaves out (`NEVER_SHIPPED`), no more than `APP_BUDGET_MB`, and no file that no part
in `COMPONENTS` claims: these catch what a new PyInstaller or Qt would change unnoticed. `--out` must be outside
the repo (a Store build carries the identity, in forms the commit guard can't read), new or empty, or a folder
this script made before: it clears only its own folders there.
"""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import importlib.metadata
import os
import platform
import re
import shutil
import stat
import struct
import subprocess
import sys
import textwrap
import unicodedata
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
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
# the GPL with every copy of Qt, PySide6 and Shiboken; their wheels hold only Qt's commercial license. Python's own is
# taken from the build (below), but uv's managed Python (CI) has none of the third-party texts python.org's carries.
# So the rest are committed under packaging/windows/licenses/, verbatim from these sources (downloaded 2026-12-06):
#   LGPL-3.0.txt, GPL-3.0.txt     https://www.gnu.org/licenses/lgpl-3.0.txt and gpl-3.0.txt
#   Python-incorporated.txt       https://github.com/python/cpython/blob/v3.15.2/Doc/license.rst: Python's history,
#                                 its licenses and the software it incorporates (libmpdec, mimalloc, HACL*, Unicode…)
#   expat.txt                     https://github.com/python/cpython/blob/v3.15.2/Modules/expat/COPYING, which
#                                 license.rst only includes by reference
#   Python-Windows.txt            python.org's Python 3.15.2 for Windows, LICENSE.txt from "Additional Conditions for
#                                 this Windows binary build" to the end: Microsoft Distributable Code, bzip2, libffi,
#                                 zstd, OpenSSL's Apache 2.0, Tcl/Tk
#   HACL.txt                      https://github.com/hacl-star/hacl-star/blob/8ba599b2f6c9701b3dc961db895b0856a2210f76/
#                                 dist/LICENSE.txt, the revision v3.15.2's Modules/_hacl/refresh.sh pins: HACL*
#                                 (hashlib's SHA-2/3, BLAKE2, MD5 in python3XX.dll), which license.rst leaves out
#   Apache-2.0.txt                https://www.apache.org/licenses/LICENSE-2.0.txt (OpenSSL, PyInstaller's
#                                 run-time hooks)
#
# The SHA-256 of each committed text with LF line ends (Git may check them out with CRLF): "changing it is not
# allowed" for the GNU texts, and the others are someone else's words too. Checked here, not only in the tests:
# store.yml runs none before it packs. The committed texts are the ones listed here, so none ships without a hash.
VERBATIM = {
    "LGPL-3.0.txt": "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118",
    "GPL-3.0.txt": "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986",
    "Python-incorporated.txt": "0d4c04850f7320219853c3c9d20cf9d2c6916524030e147f220f2b96b5ae8aeb",
    "expat.txt": "31b15de82aa19a845156169a17a5488bf597e561b2c318d159ed583139b25e87",
    "Python-Windows.txt": "f654ef80881a08fb013b6028f420ff14ce2dfb8f4503cccbd0a52e95af7589fc",
    "HACL.txt": "998ce04fb8ad9dedb0bc1b44938f8c3dcf1089780fa105ce1c8c30fb5554d78c",
    "Apache-2.0.txt": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
}
LICENSES = {f"{APP_NAME}.txt": ROOT / "LICENSE", **{name: HERE / "licenses" / name for name in VERBATIM}}
# The Python release the committed Python texts were taken from (the sources above). A build with another minor
# stops until they are taken again, since a minor changes what Python incorporates. A patch can change a text too (a
# copyright year, a library update), but store.yml takes uv's newest patch, so a patch gate would stop releases:
# update-deps compares the texts of each new patch instead.
PYTHON_TEXTS_RELEASE = "3.15.2"
PYTHON_TEXTS = tuple(map(int, PYTHON_TEXTS_RELEASE.split(".")[:2]))
PYTHON_VERSION = sys.version_info[:2]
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
# C0 and C1 controls but \t \n \f \r, and bytes that weren't UTF-8 (decoded to U+FFFD). Named, not escaped as
# \u: an editor or a tool can turn that escape into the raw, invisible character (.claude/rules/tests.md).
NOT_TEXT = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f\N{REPLACEMENT CHARACTER}]")
INVISIBLE = "Cf"  # Unicode's format characters: bidi controls, zero-width spaces and joiners, a BOM inside the text
# What make_msix.py adds at the layout's top level: a build folder holding one of these would clash with it.
LAYOUT_NAMES = ("Assets", "licenses", "AppxManifest.xml", "resources.pri")
NOTICES = "NOTICES.txt"
NOTICES_WIDTH = 110  # Notepad doesn't wrap by default


@dataclass(frozen=True)
class Component:
    """A part of the Windows build, as NOTICES.txt names it (WL-125)."""

    name: str
    license: str
    files: tuple[str, ...]  # its files in PyInstaller's folder: PurePath.full_match patterns, any case
    texts: tuple[str, ...] = ()  # its license texts in licenses/
    source: tuple[str, ...] = ()  # where its source is: {version}, and {series} for the first two numbers
    copyright: tuple[str, ...] = ()  # its copyright lines, where its texts don't hold them


LGPL = "GNU Lesser General Public License v3 (LGPL-3.0-only)"
OPENSSL_CRYPTO = ("_internal/libcrypto-3.dll", "_internal/libcrypto-3-x64.dll")  # the one its version is read from
# A version as NOTICES.txt may print it: the one free-form text from outside the repo that reaches the package.
VERSION = re.compile(r"\d+(\.\d+){1,3}")
LGPL_TEXTS = ("LGPL-3.0.txt", "GPL-3.0.txt")
PYSIDE_SOURCE = ("https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v{version}",)
PROGRAMS = (f"{APP_NAME}.exe", CLI_PROGRAM)  # by name: another program in the folder stays unclaimed
# Every file of PyInstaller's folder belongs to one part or more (the programs hold five): a file none claims stops the
# build, like a new file type, until someone finds whose it is and adds it here. A part without files stops it too.
# Python also claims each top-level .pyd its own DLLs folder ships (python_modules()), and only those.
# The source links were checked for the versions of 2026-12-06 (a wrong version gives 404 or no tag).
COMPONENTS = {
    "wholagged": Component(
        APP_NAME, "PolyForm Noncommercial License 1.0.0", (*PROGRAMS, "_internal/wholagged/icons/*.png"),
        (f"{APP_NAME}.txt",), ("https://github.com/cholakhyanerik/wholagged/tree/v{version}",),
    ),
    "python": Component(
        "Python",
        "PSF License Version 2; the code it incorporates (expat, libmpdec, mimalloc, HACL*, zstd, bzip2, the Unicode "
        "Character Database and more) under the licenses its texts give (expat.txt is the file the expat section of "
        "Python-incorporated.txt includes)",
        (*PROGRAMS, "_internal/python3*.dll", "_internal/base_library.zip"),
        (PYTHON_LICENSE, "Python-incorporated.txt", "expat.txt", "HACL.txt", "Python-Windows.txt"),
        ("https://www.python.org/ftp/python/{version}/",),
    ),
    "openssl": Component(  # python.org's names, then uv's managed Python's (store.yml), one by one: no wildcard
        "OpenSSL", "Apache License 2.0", (*OPENSSL_CRYPTO, "_internal/libssl-3.dll", "_internal/libssl-3-x64.dll"),
        ("Apache-2.0.txt",), ("https://github.com/openssl/openssl/releases/tag/openssl-{version}",),
        ("Copyright The OpenSSL Authors. All rights reserved.",),  # its DLL's LegalCopyright, without the years
    ),
    "libffi": Component(
        "libffi", "MIT License (in Python-Windows.txt)", ("_internal/libffi-*.dll",), ("Python-Windows.txt",),
        ("https://github.com/libffi/libffi",), ("Copyright (c) 1996-2022  Anthony Green, Red Hat, Inc and others.",),
    ),
    "qt": Component(
        "Qt", LGPL, ("_internal/PySide6/Qt6*.dll", "_internal/PySide6/plugins/**"), LGPL_TEXTS,
        ("https://download.qt.io/archive/qt/{series}/{version}/single/",
         "https://code.qt.io/cgit/qt/qt5.git/tag/?h=v{version}"),
    ),
    "pyside6": Component(
        "Qt for Python (PySide6)", LGPL,
        (*PROGRAMS, "_internal/PySide6/pyside6.abi3.dll", "_internal/PySide6/Qt*.pyd"), LGPL_TEXTS, PYSIDE_SOURCE,
    ),
    "shiboken6": Component(
        "Shiboken", LGPL, (*PROGRAMS, "_internal/shiboken6/shiboken6.abi3.dll", "_internal/shiboken6/Shiboken.pyd"),
        LGPL_TEXTS, PYSIDE_SOURCE,
    ),
    "pyinstaller": Component(  # the exception lets the programs ship under any terms: no GPL v2 text is owed
        "PyInstaller",
        "GNU GPL v2 or later with the Bootloader Exception (its bootloader); Apache License 2.0 (its run-time hooks)",
        PROGRAMS, ("Apache-2.0.txt",), ("https://github.com/pyinstaller/pyinstaller/tree/v{version}",),
        ("Copyright (c) 2010-2023, PyInstaller Development Team",  # its COPYING.txt
         "Copyright (c) 2005-2009, Giovanni Bajo",
         "Based on previous work under copyright (c) 2002 McMillan Enterprises, Inc."),
    ),
    "msvc": Component(
        "Microsoft Visual C++ Runtime",
        "Distributable Code under the Microsoft Software License Terms for Visual Studio (the conditions are in "
        "Python-Windows.txt)",
        ("**/msvcp140*.dll", "**/vcruntime140*.dll"), ("Python-Windows.txt",),
        copyright=("Copyright (c) Microsoft Corporation",),
    ),
}
VS_FIXEDFILEINFO = struct.pack("<I", 0xFEEF04BD)  # the signature of a version resource's fixed part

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
    for program in PROGRAMS:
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
    if len(data) > PYTHON_LICENSE_MAX or PYTHON_LICENSE_HEADING not in data or not_text(text):
        raise SystemExit(f"{path} doesn't look like Python's license (UTF-8 text up to {PYTHON_LICENSE_MAX // 1024} "
                         "KB, no control or invisible characters, the PSF License): check that Python install")
    return data


def not_text(text: str) -> bool:
    """Whether a license text holds a control character, a byte that wasn't UTF-8, or an invisible format character
    (a bidi control could make Notepad show words in another order than the file holds)."""
    return bool(NOT_TEXT.search(text)) or any(unicodedata.category(char) == INVISIBLE for char in text)


def license_texts(app: Path) -> dict[str, bytes]:
    """`licenses/`'s files by name, read and checked before anything is written: after the Python-minor check, the
    committed texts as their sources give them (`VERBATIM`), the bundled Python's own, and NOTICES.txt."""
    if PYTHON_VERSION != PYTHON_TEXTS:
        raise SystemExit(f"Python {'.'.join(map(str, PYTHON_VERSION))} packs here, but the Python texts in "
                         f"packaging/windows/licenses/ are {'.'.join(map(str, PYTHON_TEXTS))}'s: take them again from "
                         "the sources LICENSES names, then update VERBATIM and PYTHON_TEXTS")
    texts = {name: read_license(path) for name, path in LICENSES.items()}
    for name, digest in VERBATIM.items():
        if hashlib.sha256(texts[name].replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise SystemExit(f"{LICENSES[name]} isn't the text its source gives (VERBATIM), which must ship "
                             "unchanged: restore it with git")
    texts[PYTHON_LICENSE] = python_license(app)  # first: it proves the packing Python is the bundled one
    texts[NOTICES] = notices(app)
    return texts


def python_modules() -> set[str]:
    """`_internal/<name>.pyd`, in lower case, for each extension module the packing Python ships in its DLLs folder
    (python.org's and uv's alike): a top-level .pyd is Python's only if it is one of these. python_license() has
    proved this Python is the bundled one; another package's compiled module stays unclaimed."""
    return {f"_internal/{path.name}".lower() for path in (PYTHON_HOME / "DLLs").glob("*.pyd")}


def attribute(app: Path) -> dict[str, list[str]]:
    """Each component's files in PyInstaller's folder, as paths inside it."""
    found: dict[str, list[str]] = {key: [] for key in COMPONENTS}
    modules = python_modules()
    for path in sorted((p for p in app.rglob("*") if p.is_file()), key=lambda p: p.as_posix().lower()):
        inside = PurePosixPath(path.relative_to(app).as_posix())
        owners = [key for key, part in COMPONENTS.items()
                  if any(inside.full_match(pattern, case_sensitive=False) for pattern in part.files)
                  or key == "python" and inside.as_posix().lower() in modules]
        if not owners:
            raise SystemExit(f"{path} belongs to none of the parts NOTICES.txt names: find whose it is (a new "
                             "PyInstaller or Qt brought it) and add it to COMPONENTS, with its license")
        for key in owners:
            found[key].append(inside.as_posix())
    if gone := [COMPONENTS[key].name for key, files in found.items() if not files]:
        raise SystemExit(f"{app} holds no file of {', '.join(gone)}: take it out of COMPONENTS")
    return found


def file_version(path: Path) -> str:
    """The FileVersion of a Windows library's version resource, without a last ".0"; "" if it has none."""
    data = path.read_bytes()
    at = data.find(VS_FIXEDFILEINFO)
    while 0 <= at <= len(data) - 16:
        _, structure, high, low = struct.unpack_from("<4I", data, at)
        if structure == 0x00010000:  # VS_FIXEDFILEINFO's own version: not a stray match in the code
            numbers = [high >> 16, high & 0xFFFF, low >> 16, low & 0xFFFF]
            return ".".join(map(str, numbers[:3] if numbers[3] == 0 else numbers))
        at = data.find(VS_FIXEDFILEINFO, at + 1)
    return ""


def package_version(name: str) -> str:
    """A package's version where make_msix.py runs: `uv run` shares the environment PyInstaller built from."""
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        raise SystemExit(f"{name} isn't installed here: pack in the environment that built the folder "
                         "(uv run --group build)") from None


def component_versions(app: Path, files: dict[str, list[str]]) -> dict[str, str]:
    """Each component's version: from its shipped files where they carry one, else from the packing environment,
    checked against the shipped Qt."""
    def shipped(key: str, *only: str) -> str:
        versions = {file_version(app / f) for f in files[key] if not only or PurePosixPath(f).name.lower() in only}
        return ", ".join(sorted(versions - {""}, key=lambda v: tuple(map(int, v.split(".")))))

    python = platform.python_version()  # the bundled one: python_license() compared its DLL
    outside = {  # versions that aren't read from a shipped file's version resource (digits by construction)
        "python": python,
        "pyside6": package_version("pyside6-essentials"),
        "shiboken6": package_version("shiboken6"),
        "pyinstaller": package_version("pyinstaller"),
    }
    if odd := {key: version for key, version in outside.items() if not VERSION.fullmatch(version)}:
        raise SystemExit(f"versions that NOTICES.txt can't print: {odd}")
    found = {
        **outside,
        "wholagged": __version__,
        "openssl": shipped("openssl", *(PurePosixPath(name).name.lower() for name in OPENSSL_CRYPTO)),
        "libffi": f"(the version Python {python} ships)",  # its DLL carries no version
        "qt": shipped("qt", "qt6core.dll"),
        "msvc": shipped("msvc"),
    }
    if unknown := [COMPONENTS[key].name for key in COMPONENTS if not found[key]]:
        raise SystemExit(f"no version found for {', '.join(unknown)} in {app}")
    qt, pyside = found["qt"], found["pyside6"]
    if not (pyside == qt or pyside.startswith(qt + ".")) or found["shiboken6"] != pyside:  # 6.12.1.1 fits 6.12.1
        raise SystemExit(f"PySide6 {pyside} and Shiboken {found['shiboken6']} here, Qt {qt} in the build: pack in the "
                         "environment that built the folder")
    return {key: found[key] for key in COMPONENTS}


def wrap(text: str, indent: str = "", hanging: str | None = None) -> list[str]:
    """Lines of NOTICES.txt; never broken at a hyphen ("run-time")."""
    return textwrap.wrap(text, NOTICES_WIDTH, initial_indent=indent, subsequent_indent=indent if hanging is None
                         else hanging, break_on_hyphens=False, break_long_words=False)


def notices(app: Path) -> bytes:
    """NOTICES.txt: the LGPL's prominent notice, then every component with its version, license, source and files."""
    files = attribute(app)
    versions = component_versions(app, files)
    lgpl = [f"{COMPONENTS[key].name} {versions[key]}" for key in ("qt", "pyside6", "shiboken6")]
    lines = [
        f"{APP_NAME} {__version__} for Windows: the parts inside it and their licenses",
        "",
        *wrap(
            f"This program uses {', '.join(lgpl[:-1])} and {lgpl[-1]}, which are covered by the GNU Lesser General "
            "Public License version 3 (LGPL-3.0.txt, which adds to GPL-3.0.txt). Each part below keeps its own "
            "license; the license texts named are in this folder. Every program file is listed under the parts it "
            f"comes from (the package's own manifest, logos and resources.pri are {APP_NAME}'s): {APP_NAME}.exe and "
            f"{CLI_PROGRAM} are PyInstaller's bootloader with {APP_NAME}'s code and the Python modules it uses "
            "attached."),
    ]
    for key, part in COMPONENTS.items():
        version = versions[key]
        lines += ["", f"{part.name} {version}", *wrap(f"License: {part.license}", "  ", " " * len("  License: "))]
        if part.texts:
            lines += wrap(f"License text: {', '.join(part.texts)}", "  ", " " * len("  License text: "))
        lines += [f"  {line}" for line in part.copyright]
        series = ".".join(version.split(".")[:2])
        lines += [f"  Source: {url.format(version=version, series=series)}" for url in part.source]
        lines += ["  Files:", *(f"    {path}" for path in files[key])]
    lines += [
        "",
        "Using your own build of Qt, Qt for Python or Shiboken (GNU LGPL v3, section 4)",
        *wrap(
            f"{APP_NAME} uses them unmodified. Their libraries are separate files that it loads when it starts: to run "
            "it with your own build of them, copy the program's folder (the one that holds this licenses folder) to a "
            "folder of your own, replace those files there (the ones listed above, other than the two programs) with "
            f"interface-compatible builds of the same versions, and start {APP_NAME}.exe from it. Their Python modules "
            f"are inside {APP_NAME}.exe and {CLI_PROGRAM}: to change those, build the programs again from {APP_NAME}'s "
            "source (above) with packaging/windows/wholagged.spec, using your own build of them.", "  "),
    ]
    return "".join(line + "\r\n" for line in lines).encode("ascii")  # CRLF: Windows' own line ends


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

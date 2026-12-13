"""The MSIX package's inputs (WL-82), checked offline without the Windows SDK: the manifest template, the
resource config and `packaging/windows/make_msix.py`'s helpers. Packing itself needs makeappx (Windows)."""

from __future__ import annotations

import ast
import dataclasses
import fnmatch
import hashlib
import importlib.metadata
import importlib.util
import platform
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

import pytest

import wholagged
from wholagged.checks import CHECKS
from wholagged.locales import LANGUAGE_LABELS, en, hy, ru
from wholagged.report import MARKS

ROOT = Path(__file__).parents[1]
MSIX = ROOT / "packaging" / "windows" / "msix"
_spec = importlib.util.spec_from_file_location("make_msix", ROOT / "packaging" / "windows" / "make_msix.py")
make_msix = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_msix)

NS = {
    "m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
    "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
    "uap3": "http://schemas.microsoft.com/appx/manifest/uap/windows10/3",
    "desktop": "http://schemas.microsoft.com/appx/manifest/desktop/windows10",
    "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities",
}


def _manifest(**identity: str) -> ET.Element:
    return ET.fromstring(make_msix.manifest({**make_msix.TEST_IDENTITY, **identity}).encode("utf-8"))  # noqa: S314 - our template


def test_the_app_asks_only_for_the_internet():
    """internetClient, plus runFullTrust, which every packaged desktop program needs; nothing else."""
    caps = _manifest().find("m:Capabilities", NS)
    assert [(c.tag, c.get("Name")) for c in caps] == [
        (f"{{{NS['m']}}}Capability", "internetClient"),
        (f"{{{NS['rescap']}}}Capability", "runFullTrust"),
    ]


def test_the_start_menu_entry_runs_the_window_and_the_alias_the_terminal_program():
    app = _manifest().find("m:Applications/m:Application", NS)
    assert app.get("Executable") == f"{wholagged.APP_NAME}.exe"
    assert app.get("EntryPoint") == "Windows.FullTrustApplication"
    ext = app.find("m:Extensions/uap3:Extension", NS)
    assert ext.get("Category") == "windows.appExecutionAlias"
    assert ext.get("Executable") == wholagged.CLI_PROGRAM == "wholagged-cli.exe"
    aliases = [a.get("Alias") for a in ext.iterfind("uap3:AppExecutionAlias/desktop:ExecutionAlias", NS)]
    assert aliases == [wholagged.CLI_PROGRAM]


def test_the_tiles_are_transparent_because_the_icon_has_its_own_plate():
    visual = _manifest().find("m:Applications/m:Application/uap:VisualElements", NS)
    assert visual.get("BackgroundColor") == "transparent"
    assert visual.get("Description") == "ms-resource:Description"


def _logo_names() -> list[str]:
    root = _manifest()
    visual = root.find("m:Applications/m:Application/uap:VisualElements", NS)
    return [root.findtext("m:Properties/m:Logo", namespaces=NS), visual.get("Square150x150Logo"), visual.get("Square44x44Logo")]


@pytest.mark.parametrize("logo", _logo_names())
def test_every_logo_the_manifest_names_has_qualified_files(logo):
    """The manifest names `Assets\\X.png`; only `X.scale-100.png` and the like exist, which resources.pri maps."""
    folder, name = logo.split("\\")
    stem, suffix = name.rsplit(".", 1)
    files = sorted(p.name for p in (MSIX / folder).glob(f"{stem}.*.{suffix}"))
    assert f"{stem}.scale-100.{suffix}" in files and f"{stem}.scale-200.{suffix}" in files
    assert not (MSIX / folder / name).exists()  # an unqualified file would shadow the qualified ones


def test_the_declared_languages_are_the_apps_three():
    languages = [r.get("Language") for r in _manifest().iterfind("m:Resources/m:Resource", NS)]
    assert languages == [lang.lower() for lang in make_msix.LANGUAGES] == ["en-us", "hy-am", "ru-ru"]
    assert {tag.split("-")[0] for tag in make_msix.LANGUAGES} == set(LANGUAGE_LABELS)  # a new UI language too
    for messages in make_msix.LANGUAGES.values():
        assert messages["app.subtitle"].strip()


def test_the_package_runs_on_windows_10_1809_and_later():
    """Qt 6 supports Windows 10 1809 and later, and 1809 is the first with full MSIX support."""
    family = _manifest().find("m:Dependencies/m:TargetDeviceFamily", NS)
    assert family.get("Name") == "Windows.Desktop" and family.get("MinVersion") == "10.0.17763.0"


def test_identity_and_version():
    identity = _manifest().find("m:Identity", NS)
    assert identity.get("Name") == "wholagged.LocalTest" and identity.get("Publisher") == "CN=wholagged-local-test"
    assert identity.get("Version") == make_msix.msix_version(wholagged.__version__)
    assert identity.get("ProcessorArchitecture") == "x64"
    store = _manifest(identity_name="12345Pub.wholagged", publisher="CN=ABCD-1234", publisher_display_name="A & B")
    assert store.find("m:Identity", NS).get("Publisher") == "CN=ABCD-1234"
    assert store.findtext("m:Properties/m:PublisherDisplayName", namespaces=NS) == "A & B"  # escaped, then read back


@pytest.mark.parametrize("value", ['CN="Acme, LLC", C=AM', 'x" Version="9.9.9.9', "it's <ours>", "a\tb"])
def test_every_value_is_escaped_for_an_attribute(value):
    """A quoted CN is a normal certificate subject; nothing may break out of its attribute."""
    identity = _manifest(publisher=value, identity_name=value).find("m:Identity", NS)
    assert identity.get("Publisher") == identity.get("Name") == value
    assert identity.get("Version") == make_msix.msix_version(wholagged.__version__)


def test_the_store_identity_is_never_written_in_the_repo():
    """Partner Center's publisher names the owner (rule 9): the template keeps placeholders only."""
    text = (MSIX / "AppxManifest.xml").read_text(encoding="utf-8")
    assert re.search(r'<Identity Name="\{identity_name\}" Publisher="\{publisher\}"', text)
    assert "<PublisherDisplayName>{publisher_display_name}</PublisherDisplayName>" in text


@pytest.mark.parametrize(
    ("version", "expected"),
    [("0.9.2", "0.9.2.0"), ("1.0", "1.0.0.0"), ("1.0.0rc1", "1.0.0.0"), ("2.10.3.7", "2.10.3.0"), ("3", "3.0.0.0")],
)
def test_msix_version_has_four_numbers_and_a_zero_revision(version, expected):
    assert make_msix.msix_version(version) == expected


def test_a_placeholder_without_a_value_stops_the_build(monkeypatch, tmp_path):
    template = tmp_path / "AppxManifest.xml"
    template.write_text('<Package Name="{identity_name}" X="{typo}"/>', encoding="utf-8")
    monkeypatch.setattr(make_msix, "TEMPLATE", template)
    with pytest.raises(SystemExit, match="typo"):
        make_msix.manifest(make_msix.TEST_IDENTITY)


def test_resw_escapes_the_description():
    root = ET.fromstring(make_msix.resw("a < b & c").encode("utf-8"))  # noqa: S314 - text made here
    assert root.findtext("data[@name='Description']/value") == "a < b & c"


def test_priconfig_indexes_the_logos_and_the_strings_from_one_folder():
    index = ET.parse(MSIX / "priconfig.xml").getroot().findall("index")  # noqa: S314 - a file of this repo
    assert len(index) == 1 and index[0].get("root") == index[0].get("startIndexAt") == "\\"
    assert {c.get("type").lower() for c in index[0].iter("indexer-config")} == {"resw", "folder"}


# main() offline: a fake build folder, and the SDK tools replaced by a recorder.
def _version_resource(*numbers: int) -> bytes:
    """A library's bytes with a version resource's fixed part (VS_FIXEDFILEINFO) giving `numbers` (four), after a
    stray copy of its signature, as code can hold those four bytes too."""
    a, b, c, d = numbers
    return b"MZ code\xbd\x04\xef\xfe" + struct.pack("<4I", 0xFEEF04BD, 0x00010000, a << 16 | b, c << 16 | d) + b"rest"


# One file of each component NOTICES.txt names (a component without files stops the build), with the versions the
# real build carries; the versions the packing environment would give for the rest.
FAKE_FILES = {
    "_internal/wholagged/icons/wholagged-32.png": b"png",
    f"_internal/{make_msix.PYTHON_DLL}": b"MZ python",
    "_internal/base_library.zip": b"PK",
    "_internal/_ssl.pyd": b"MZ",  # Python's: its DLLs folder (python_home) ships one by that name
    "_internal/libcrypto-3.dll": _version_resource(3, 5, 9, 0),
    "_internal/libffi-8.dll": b"MZ",
    "_internal/VCRUNTIME140.dll": _version_resource(14, 51, 36247, 0),
    "_internal/PySide6/VCRUNTIME140.dll": _version_resource(14, 44, 35211, 0),
    "_internal/PySide6/Qt6Core.dll": _version_resource(6, 12, 1, 0),
    # the other Qt files that hold third-party code (QT_INSIDE), so check_inside() finds them (WL-127)
    "_internal/PySide6/Qt6Gui.dll": b"MZ",
    "_internal/PySide6/plugins/platforms/qwindows.dll": b"MZ",
    "_internal/PySide6/plugins/platforms/qdirect2d.dll": b"MZ",
    "_internal/PySide6/plugins/imageformats/qjpeg.dll": b"MZ",  # WL-128
    "_internal/PySide6/plugins/imageformats/qtiff.dll": b"MZ",
    "_internal/PySide6/plugins/imageformats/qwebp.dll": b"MZ",
    "_internal/PySide6/pyside6.abi3.dll": b"MZ",
    "_internal/shiboken6/shiboken6.abi3.dll": b"MZ",
}
PACKAGES = {"pyside6-essentials": "6.12.1", "shiboken6": "6.12.1", "pyinstaller": "6.22.3"}


def _fake_app(folder: Path, *, machine: int = make_msix.X64) -> Path:
    """Two programs with a PE header naming `machine`, and a file of every other component, like PyInstaller's
    folder."""
    header = bytearray(0x48)
    header[0x3C:0x40] = (0x40).to_bytes(4, "little")
    header[0x40:0x46] = b"PE\0\0" + machine.to_bytes(2, "little")
    files = {f"{wholagged.APP_NAME}.exe": bytes(header), wholagged.CLI_PROGRAM: bytes(header), **FAKE_FILES}
    for name, data in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
    return folder


PYTHON_TEXT = "The fake build's Python\r\n\fPYTHON SOFTWARE FOUNDATION LICENSE VERSION 2\r\n\t1. This LICENSE …\n"


@pytest.fixture
def python_home(monkeypatch, tmp_path) -> Path:
    """The Python the fake build was made with: the same DLL as `_fake_app`'s, and its license text."""
    home = tmp_path / "python home"
    (home / "DLLs").mkdir(parents=True)
    (home / "DLLs" / "_ssl.pyd").write_bytes(b"MZ")
    (home / make_msix.PYTHON_DLL).write_bytes(b"MZ python")
    (home / "LICENSE.txt").write_bytes(PYTHON_TEXT.encode())  # bytes: write_text would turn \n into \r\n
    monkeypatch.setattr(make_msix, "PYTHON_HOME", home)
    return home


@pytest.fixture
def sdk(monkeypatch, python_home):
    """The SDK tools replaced by a recorder; main() also needs the fake build's Python (`python_home`) and the
    packages it was built with (PyInstaller isn't in the test environment)."""
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(make_msix, "package_version", PACKAGES.__getitem__)
    monkeypatch.setattr(make_msix, "sdk_tool", lambda name: Path(f"{name}.exe"))
    monkeypatch.setattr(make_msix, "run", lambda *args: calls.append(tuple(map(str, args))))
    return calls


def test_main_builds_the_layout_and_keeps_the_strings_out_of_it(tmp_path, sdk):
    app, out = _fake_app(tmp_path / "dist" / "wholagged"), tmp_path / "msix out"
    assert make_msix.main(["--app", str(app), "--out", str(out)]) == 0
    layout = out / "layout"
    assert (layout / wholagged.CLI_PROGRAM).is_file() and (layout / "Assets" / "StoreLogo.scale-100.png").is_file()
    assert "{" not in (layout / "AppxManifest.xml").read_text(encoding="utf-8")
    assert not list(layout.rglob("*.resw"))  # the strings reach the package through resources.pri only
    assert sorted(p.parent.name for p in (out / "strings" / "Strings").rglob("Resources.resw")) == [
        "en-US", "hy-AM", "ru-RU",
    ]
    makepri, makeappx = sdk
    assert makepri[:2] == ("makepri.exe", "new") and makepri[makepri.index("/pr") + 1] == str(out / "strings")
    assert makeappx[:2] == ("makeappx.exe", "pack") and makeappx[makeappx.index("/d") + 1] == str(layout)
    # A second run clears its own folders: a file left from the first doesn't ship.
    (layout / "stale.txt").write_text("old", encoding="utf-8")
    assert make_msix.main(["--app", str(app), "--out", str(out)]) == 0
    assert not (layout / "stale.txt").exists()


def test_the_package_carries_every_license_text(tmp_path, sdk):
    """LGPL v3 §4 asks for the LGPL and the GPL with every copy of Qt, PySide6 and Shiboken; the PSF License for
    Python; and wholagged's own (WL-123)."""
    app, out = _fake_app(tmp_path / "app"), tmp_path / "out"
    assert make_msix.main(["--app", str(app), "--out", str(out)]) == 0
    licenses = out / "layout" / "licenses"
    names = {p.name for p in licenses.iterdir()}
    assert names >= {"Apache-2.0.txt", "expat.txt", "GPL-3.0.txt", "HACL.txt", "LGPL-3.0.txt", "NOTICES.txt",
                     "Python-incorporated.txt", "Python-Windows.txt", "Python.txt", "wholagged.txt"}
    assert names == {*COMMITTED_TEXTS, "NOTICES.txt", "Python.txt", f"{wholagged.APP_NAME}.txt"}
    for name in COMMITTED_TEXTS:
        assert (licenses / name).read_bytes() == (ROOT / "packaging" / "windows" / "licenses" / name).read_bytes()
    assert (licenses / f"{wholagged.APP_NAME}.txt").read_bytes() == (ROOT / "LICENSE").read_bytes()
    assert (licenses / "Python.txt").read_bytes() == PYTHON_TEXT.encode()  # line ends, tab and form feed kept
    makeappx = sdk[-1]
    assert makeappx[makeappx.index("/d") + 1] == str(out / "layout")  # packed with the rest of the layout


# sha256 of each committed text with LF line ends (sources in make_msix.LICENSES' comment, downloaded 2026-12-06),
# and a line it starts with. The GPL is Git for Windows' COPYING3 but for four links gnu.org has since updated
# (https://, and one page moved from /philosophy/ to /licenses/); Apache-2.0.txt is apache.org's well-known file;
# Python-Windows.txt is the tail of python.org's 3.15.2 LICENSE.txt, whose mixed line ends were made LF. Pinned
# here and in make_msix.VERBATIM: changing a text takes both.
COMMITTED_TEXTS = {
    "LGPL-3.0.txt": (
        "GNU LESSER GENERAL PUBLIC LICENSE", "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118",
    ),
    "GPL-3.0.txt": ("GNU GENERAL PUBLIC LICENSE", "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"),
    "Python-incorporated.txt": (
        ".. highlight:: none", "0d4c04850f7320219853c3c9d20cf9d2c6916524030e147f220f2b96b5ae8aeb",
    ),
    "expat.txt": (
        "Copyright (c) 1998-2000 Thai Open Source Software Center Ltd and Clark Cooper",
        "31b15de82aa19a845156169a17a5488bf597e561b2c318d159ed583139b25e87",
    ),
    "Python-Windows.txt": (
        "Additional Conditions for this Windows binary build",
        "f654ef80881a08fb013b6028f420ff14ce2dfb8f4503cccbd0a52e95af7589fc",
    ),
    "HACL.txt": ("/* MIT License", "998ce04fb8ad9dedb0bc1b44938f8c3dcf1089780fa105ce1c8c30fb5554d78c"),
    "Apache-2.0.txt": ("Apache License", "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"),
    # Qt's third-party code (WL-126), from code.qt.io at v6.12.1 (make_msix.QT_TEXT_SOURCES)
    "CC0-1.0.txt": ("Creative Commons Legal Code", "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499"),
    "Unicode-3.0.txt": ("UNICODE LICENSE V3", "80bb6294022d8764adb36a9d65ebb6bd94efb1865918a71e31e6c247607d7634"),
    "Qt-double-conversion.txt": (
        "Copyright 2006-2011, the V8 project authors.",
        "4af93c12062c58058378de2397dc1c92bbff9ddfb1d583a01c84127557ce97ca",
    ),
    "Qt-easing.txt": (
        "Copyright (c) 2001 Robert Penner", "92fac99458f1754b73edf50f9c9983e0efaa06ad96e2afd5e538c79f45b4b191",
    ),
    "Qt-PCRE2.txt": ("PCRE2 Licence", "197d8a73ffee0d6b09adba2f9c677b5f5aede24edf89258a68e48248d010d811"),
    "Qt-SLJIT.txt": ("/*\n *    Stack-less Just-In-Time compiler",
                     "5f216505c0f6ea3273caec89e766eef93cdeb7bbb0c429f9360116d7c938feeb"),
    "Qt-SHA1.txt": (
        "100% free public domain implementation of the SHA-1 algorithm",
        "65d86b8ec6b1cd8b8f6e64fd8710274ba00d6a3c520e00dfdcd1c3d2071f3305",
    ),
    "Qt-brg_endian.txt": (
        "Copyright (c) 1998-2013, Brian Gladman", "2fed6f252ca4a7e813811de3cd3cd08183edd4138bdee909410ef6eee394e82c",
    ),
    "Qt-RFC6234.txt": (
        "Copyright (c) 2011 IETF Trust", "7ccebd514aaabc86192f957d773cebf06577c12fe9f25ecd419c6cac5da7a14c",
    ),
    "Qt-TinyCBOR.txt": ("MIT License", "3c6ba0b5bfa7830505301ffb336a17b0748e0d61c4d34216e9dc98f10e40395e"),
    "Qt-zlib.txt": (
        "This software is provided 'as-is'", "d7e3139972874dc8abdbbfce27ec1e6f942b28279dd7d27453630a8b4610e080",
    ),
    # Qt GUI's and the Windows platform plugins' (WL-127), from the same tag
    "Qt-AGLFN.txt": (
        "Redistribution and use in source and binary forms",
        "40818155548ff41c67d3a40edf355e9658992b292c227f4c1147425cedc746c6",
    ),
    "Qt-FreeType.txt": ("FREETYPE LICENSES", "bf543cdda11864477b8d2ca2aa9afc2aaa8f9133461b4d962ed6ec73646256a1"),
    "Qt-D3D12MA.txt": (
        "Copyright (c) 2019-2026 Advanced Micro Devices",
        "5478a2f36b736e13dd3250b9c71a4ab521bc327fb9d112a92c647bf3e69ddb68",
    ),
    "Qt-FreeType-BDF.txt": (
        "Copyright (C) 2001-2002 by Francesco Zappa Nardelli",
        "e4e792f29e66750f2e410fd7b50a567652c180f6ee15e1a4dfa0bb5cde524537",
    ),
    "Qt-FreeType-PCF.txt": (
        "Copyright (C) 2000 by Francesco Zappa Nardelli",
        "6938597bfdeca0db191a8f9ede52eaf2482c2c71a0094c084747a1235f9958fe",
    ),
    "Qt-HarfBuzz.txt": (
        'HarfBuzz is licensed under the so-called "Old MIT" license.',
        "ba8f810f2455c2f08e2d56bb49b72f37fcf68f1f4fade38977cfd7372050ad64",
    ),
    "Qt-libpng.txt": (
        "COPYRIGHT NOTICE, DISCLAIMER, and LICENSE", "bdb0a645ea18c60507d0368379b1ac5474b92255fcc2d115e07486a7672ba526",
    ),
    "Qt-MD4C.txt": ("# The MIT License (MIT)", "e547c9a66c120b19f9838a1f7c2f51137f5c71ba27b70c3611b673f2cdb4e02e"),
    "Qt-MiniEngine.txt": ("The MIT License (MIT)", "cf248820bf1178370bb4f1670a59f8748d46bc96d0f64080cd631511c6046409"),
    "Qt-OpenGL.txt": (
        "Copyright (c) 2013-2014 The Khronos Group Inc.",
        "2e484f3c26ff5008c704a3ca9dd809d43f24a004a1abb6c202660fbff0d19715",
    ),
    "Qt-QImageTransform.txt": (
        "qimagetransform.cpp was contributed by Daniel M. Duley",
        "46b3cbfa2f2946b93291506351e9be1dd0a28d2a53260f5aa488abd36fbeca9d",
    ),
    "Qt-Vulkan.txt": (
        "Copyright (c) 2015-2020 The Khronos Group Inc.",
        "5f618873b0cdd1e84c611c5529212c2524bfc887bdfd7d1f3b568bad3c649612",
    ),
    "Qt-VMA.txt": (
        "Copyright (c) 2017-2019 Advanced Micro Devices",
        "846d97c8b74ccaa92b9ad031140a04363b3b3985f318094552f297b8bda1c68e",
    ),
    "Qt-WebGradients.txt": ("MIT License", "9be732e45b638c74f9c0e5248541dd54dc7e8e9a5545df96b5c4b7c9ac0c68ba"),
    "Qt-Wintab.txt": (
        "The text and information contained in this file may be freely used",
        "c10225ebbd5191bfdd761b0d7752c785f2453ab665d6c454473fb12d254668aa",
    ),
    "Qt-XConsortium.txt": (
        "Copyright (c) 1987, 1988  X Consortium", "a216b01291eb38fc1af93cfccf1fc67b48d9923612e517c2a695e95b3f03c22c",
    ),
    "Qt-XSVG.txt": (
        "Copyright  2002 USC/Information Sciences Institute",
        "3a946598a9f674d44df764279ca0b85b5d6faba08f3bc75d8e0fcf6cd729a9bd",
    ),
    "Qt-ICC.txt": ("For the file sRGB2014.icc:", "9e34ff47b3a44814e183342e7e198d127a6740e29d20e8381fba7688dafc79dd"),
    # the image plugins' (WL-128): qtbase's libjpeg-turbo, qtimageformats' libtiff and libwebp
    "Qt-libjpeg-turbo.txt": (
        "libjpeg-turbo Licenses", "ba6bceebcba0fdd35488477c2cca8c4632ce82c74dbfbc87d886ce6fc4433579",
    ),
    "Qt-IJG.txt": (
        "The authors make NO WARRANTY or representation",
        "1cb448f5e2e6d3aca60943f4eee1a04675628dc0266a074a42bc1560ebc28d61",
    ),
    "Qt-libtiff.txt": (
        "Copyright (c) 1988-1997 Sam Leffler", "fbd6fed7938541d2c809c0826225fc85e551fdbfa8732b10f0c87e0847acafd7",
    ),
    "Qt-libwebp.txt": (
        "Copyright (c) 2010, Google Inc.", "5aec868f669e384a22372a4e8a1a6cd7d44c64cd451f960ca69cc170d1e13acf",
    ),
    # comments in two of libtiff's sources (WL-128 audit): the lines QT_TEXT_SOURCES names, " * " taken off
    "Qt-libtiff-LZW.txt": (
        "Copyright (c) 1985, 1986 The Regents of the University of California.",
        "911327b43d609ddbfe91c634a3f67537801a6affa2ddb65e67cf45ae5a3be723",
    ),
    "Qt-libtiff-hash-set.txt": (
        "Copyright (c) 2008-2009, Even Rouault", "056d1d9e9cadfe02abb94bcedad32d3b75065605171a42a23c729dbcc61186ad",
    ),
}


@pytest.mark.parametrize("name", COMMITTED_TEXTS)
def test_the_committed_texts_are_verbatim(name):
    """"Changing it is not allowed": any edit, even a reflow, fails here. Git may check them out with CRLF."""
    data = (ROOT / "packaging" / "windows" / "licenses" / name).read_bytes().replace(b"\r\n", b"\n")
    first, digest = COMMITTED_TEXTS[name]
    assert data.lstrip().startswith(first.encode()) and not make_msix.not_text(data.decode("utf-8"))
    assert hashlib.sha256(data).hexdigest() == digest == make_msix.VERBATIM[name]
    assert make_msix.LICENSES[name] == ROOT / "packaging" / "windows" / "licenses" / name
    assert make_msix.VERBATIM.keys() == COMMITTED_TEXTS.keys()
    assert {p.name for p in (ROOT / "packaging" / "windows" / "licenses").iterdir()} == COMMITTED_TEXTS.keys()


def test_the_python_texts_hold_what_python_incorporates():
    """license.rst pulls expat's text in only by reference, hence expat.txt; python.org's Windows section adds the
    libraries its Windows build links (uv's managed Python ships none of them in its LICENSE.txt)."""
    folder = ROOT / "packaging" / "windows" / "licenses"
    incorporated = (folder / "Python-incorporated.txt").read_text(encoding="utf-8")
    assert ".. literalinclude:: ../Modules/expat/COPYING" in incorporated
    for section in ("libmpdec", "mimalloc", "Global Unbounded Sequences (GUS)", "Zstandard bindings",
                    "Unicode Character Database", "OpenSSL", "libffi"):
        assert f"\n{section}\n{'-' * len(section)}\n" in incorporated.replace("\r\n", "\n"), section
    windows = (folder / "Python-Windows.txt").read_text(encoding="ascii")
    assert "Microsoft Distributable Code" in windows and "Apache License" in windows
    # HACL* (hashlib, compiled into python3XX.dll) is in neither: license.rst has no section for it (WL-124 review)
    assert "HACL" not in incorporated and "HACL" not in windows
    assert "Copyright (c) 2016-2022 INRIA, CMU and Microsoft Corporation" in (folder / "HACL.txt").read_text(
        encoding="ascii")
    for line in ("bzip2/libbzip2 version 1.0.8", "For Zstandard software", *make_msix.COMPONENTS["libffi"].copyright):
        assert line in windows, line


def test_the_python_texts_are_this_pythons_minor():
    """A Python upgrade fails here first: take the texts again for the new minor (make_msix.LICENSES' sources)."""
    assert make_msix.PYTHON_TEXTS == sys.version_info[:2] == make_msix.PYTHON_VERSION
    source = (ROOT / "packaging" / "windows" / "make_msix.py").read_text(encoding="utf-8")
    release = make_msix.PYTHON_TEXTS_RELEASE  # the sources in the comment above VERBATIM name this tag
    assert make_msix.PYTHON_TEXTS == tuple(map(int, release.split(".")[:2]))
    assert source.count(f"/v{release}/") == 2 and f"v{release}'s Modules/_hacl/refresh.sh" in source
    assert f"python.org's Python {release} for Windows" in source


def test_another_python_minor_stops_the_build(tmp_path, sdk, monkeypatch):
    monkeypatch.setattr(make_msix, "PYTHON_VERSION", (3, 16))
    with pytest.raises(SystemExit, match=r"Python 3\.16 packs here, but the Python texts .* are 3\.15's"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


def _copy_of(name: str, folder: Path, change=lambda data: data) -> Path:
    folder.mkdir(exist_ok=True)
    (folder / name).write_bytes(change(make_msix.LICENSES[name].read_bytes()))
    return folder / name


def test_an_edited_gnu_text_never_ships(tmp_path, sdk, monkeypatch):
    """store.yml runs no tests before it packs, so make_msix.py checks the texts itself; CRLF line ends are fine."""
    app = _fake_app(tmp_path / "app")
    crlf = _copy_of("GPL-3.0.txt", tmp_path / "crlf", lambda d: d.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    monkeypatch.setitem(make_msix.LICENSES, "GPL-3.0.txt", crlf)
    assert make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")]) == 0
    reflowed = _copy_of("GPL-3.0.txt", tmp_path / "edited", lambda d: d.replace(b"  ", b" ", 1))
    monkeypatch.setitem(make_msix.LICENSES, "GPL-3.0.txt", reflowed)
    with pytest.raises(SystemExit, match=re.escape("isn't the text its source gives (VERBATIM)")):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert len(sdk) == 2  # the first run's makepri and makeappx only


def test_a_license_file_that_is_a_link_is_refused(tmp_path, sdk, monkeypatch):
    link = tmp_path / "LGPL-3.0.txt"
    try:
        link.symlink_to(make_msix.LICENSES["LGPL-3.0.txt"])
    except OSError:
        pytest.skip("this account may not create symbolic links")
    monkeypatch.setitem(make_msix.LICENSES, "LGPL-3.0.txt", link)
    with pytest.raises(SystemExit, match="missing or a link"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk


@pytest.mark.parametrize("bundled", [b"MZ another python", None])
def test_a_build_from_another_python_is_refused(tmp_path, sdk, bundled):
    """python.org's and uv's Python 3.15 differ in their license text: only the build's own may ship."""
    app = _fake_app(tmp_path / "app")
    dll = app / "_internal" / make_msix.PYTHON_DLL
    if bundled is None:
        dll.rename(dll.with_name("python314.dll"))  # another version
    else:
        dll.write_bytes(bundled)
    with pytest.raises(SystemExit, match=f"doesn't bundle this Python's {make_msix.PYTHON_DLL}"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


def test_a_python_without_its_license_text_is_refused(tmp_path, sdk, python_home):
    (python_home / "LICENSE.txt").unlink()
    with pytest.raises(SystemExit, match=r"LICENSE\.txt is missing"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "text",
    [
        b"A license, but not Python's\n",
        PYTHON_TEXT.encode() + b"\x1b[2J",  # a terminal escape
        PYTHON_TEXT.encode() + "\x85".encode(),  # a C1 control (NEL), valid UTF-8
        PYTHON_TEXT.encode() + b"\xff\xfe",  # not UTF-8
        PYTHON_TEXT.encode() + b"\0",
        PYTHON_TEXT.encode() + b"x" * make_msix.PYTHON_LICENSE_MAX,  # past the size limit
        # invisible format characters (WL-124 audit): a bidi override, a zero-width space, a BOM inside the text
        # (in "fake": the PSF heading stays whole, so only the character check can refuse them)
        *(PYTHON_TEXT.replace("fake", f"fa{chr(code)}ke").encode() for code in (0x202E, 0x200B, 0xFEFF)),
    ],
)
def test_a_python_license_that_doesnt_look_like_one_is_refused(tmp_path, sdk, python_home, text):
    """The one file in the package from outside the repo, so no review or commit guard ever read it."""
    (python_home / "LICENSE.txt").write_bytes(text)
    with pytest.raises(SystemExit, match="doesn't look like Python's license"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


@pytest.mark.parametrize("name", ["licenses/notes.dll", "LICENSES/x.png", "Assets/StoreLogo.png", "appxmanifest.xml"])
def test_a_build_folder_with_a_name_the_packer_adds_is_refused(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    with pytest.raises(SystemExit, match="which make_msix.py adds to the package"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk


def test_the_license_texts_come_from_the_python_running_the_packer():
    """`uv run` gives the venv PyInstaller ran in: its base install holds the bundled DLL and the license."""
    assert make_msix.PYTHON_HOME == Path(sys.base_prefix)
    assert make_msix.PYTHON_DLL == f"python{sys.version_info.major}{sys.version_info.minor}.dll"


def test_the_packer_has_no_invisible_characters():
    """NOT_TEXT once held a raw U+FFFD where `\\ufffd` was meant (an edit turned the escape into the character),
    and a sed fix turned it into `Fffd`, which would have refused every license holding an f or a d."""
    source = (ROOT / "packaging" / "windows" / "make_msix.py").read_text(encoding="utf-8")
    assert chr(0xFFFD) not in source and "Fffd" not in source
    assert make_msix.NOT_TEXT.search(chr(0xFFFD)) and make_msix.NOT_TEXT.search("\x85")
    assert not make_msix.NOT_TEXT.search("Fred's fdd: \t\r\n\f é … §")


# NOTICES.txt (WL-125). The real build's files (wholagged 0.9.8: PyInstaller 6.22.3, PySide6 6.12.1, Python 3.15.2):
# COMPONENTS must claim every one of them. A new PyInstaller, Qt or Python that changes the folder updates this list
# from a real build, and COMPONENTS where a file is new.
PYSIDE = "_internal/PySide6/"
PLUGINS = PYSIDE + "plugins/"
BUILD_FILES = [
    "wholagged.exe", "wholagged-cli.exe", "_internal/base_library.zip",
    *(f"_internal/{n}.pyd" for n in ("_bz2", "_ctypes", "_decimal", "_hashlib", "_lzma", "_multiprocessing", "_queue",
                                       "_socket", "_ssl", "_wmi", "_zstd", "pyexpat", "select", "unicodedata")),
    "_internal/libcrypto-3.dll", "_internal/libssl-3.dll", "_internal/libffi-8.dll",
    "_internal/python3.dll", "_internal/python315.dll", "_internal/VCRUNTIME140.dll", "_internal/VCRUNTIME140_1.dll",
    *(PYSIDE + n for n in ("MSVCP140.dll", "MSVCP140_1.dll", "MSVCP140_2.dll", "VCRUNTIME140.dll",
                           "VCRUNTIME140_1.dll", "pyside6.abi3.dll", "QtCore.pyd", "QtGui.pyd", "QtWidgets.pyd")),
    *(f"{PYSIDE}Qt6{n}.dll" for n in ("Core", "Gui", "Svg", "Widgets")),  # Network and the TUIO plugin: WL-128
    PLUGINS + "iconengines/qsvgicon.dll",
    *(f"{PLUGINS}imageformats/q{n}.dll" for n in ("gif", "icns", "ico", "jpeg", "svg", "tga", "tiff", "wbmp", "webp")),
    *(f"{PLUGINS}platforms/q{n}.dll" for n in ("direct2d", "minimal", "offscreen", "windows")),
    PLUGINS + "styles/qmodernwindowsstyle.dll",
    *(f"_internal/shiboken6/{n}" for n in ("MSVCP140.dll", "Shiboken.pyd", "shiboken6.abi3.dll", "VCRUNTIME140.dll",
                                            "VCRUNTIME140_1.dll")),
    *(f"_internal/wholagged/icons/wholagged-{px}.png" for px in (16, 20, 24, 32, 40, 48, 64, 128, 256)),
]


# store.yml builds with uv's managed Python, whose OpenSSL DLLs carry an -x64 suffix: the only difference between the
# two builds (compared on 2026-12-06; the WL-125 audit caught it from the v0.9.8 Store package).
UV_BUILD_FILES = [name.replace("-3.dll", "-3-x64.dll") for name in BUILD_FILES]
PYTHON_MODULES = [PurePosixPath(name).name for name in BUILD_FILES if name.count("/") == 1 and name.endswith(".pyd")]


@pytest.mark.parametrize("build", [BUILD_FILES, UV_BUILD_FILES], ids=["python.org", "uv"])
def test_every_file_of_the_real_build_belongs_to_its_parts(tmp_path, monkeypatch, build):
    assert len(build) == len(set(build)) == 66 and len(PYTHON_MODULES) == 14
    home, app = tmp_path / "python", tmp_path / "app"
    for name in [*build, *(f"DLLs/{module}" for module in PYTHON_MODULES)]:
        path = (home if name.startswith("DLLs/") else app) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    monkeypatch.setattr(make_msix, "PYTHON_HOME", home)  # both Pythons ship these modules in DLLs/
    files = make_msix.attribute(app)
    owners = {name: sorted(key for key, found in files.items() if name in found) for name in build}
    programs = ["pyinstaller", "pyside6", "python", "shiboken6", "wholagged"]
    assert owners["wholagged.exe"] == owners["wholagged-cli.exe"] == programs
    assert {name for name, keys in owners.items() if len(keys) > 1} == {"wholagged.exe", "wholagged-cli.exe"}
    crypto = next(name for name in build if "libcrypto" in name)
    assert crypto in make_msix.OPENSSL_CRYPTO  # the file the version is read from
    expected = {
        "_internal/_ssl.pyd": "python", crypto: "openssl", "_internal/libffi-8.dll": "libffi",
        PYSIDE + "Qt6Core.dll": "qt", PLUGINS + "imageformats/qjpeg.dll": "qt", PYSIDE + "QtCore.pyd": "pyside6",
        "_internal/shiboken6/Shiboken.pyd": "shiboken6", PYSIDE + "MSVCP140_2.dll": "msvc",
        "_internal/VCRUNTIME140.dll": "msvc", "_internal/wholagged/icons/wholagged-16.png": "wholagged",
    }
    assert {name: owners[name] for name in expected} == {name: [key] for name, key in expected.items()}


def test_notices_name_every_part_with_its_version_license_source_and_files(tmp_path, sdk):
    app, out = _fake_app(tmp_path / "app"), tmp_path / "out"
    assert make_msix.main(["--app", str(app), "--out", str(out)]) == 0
    data = (out / "layout" / "licenses" / "NOTICES.txt").read_bytes()
    assert data.count(b"\n") == data.count(b"\r\n")  # CRLF only, Windows' own line ends
    text = data.decode("utf-8")  # UTF-8: copyright lines keep their names' letters (WL-126)
    assert not make_msix.not_text(text) and not text.startswith(chr(0xFEFF)) and "Michaël Peeters" in text
    lines = text.splitlines()
    assert lines[0] == f"wholagged {wholagged.__version__} for Windows: the parts inside it and their licenses"
    assert max(map(len, lines)) <= make_msix.NOTICES_WIDTH
    assert not [line for line in lines if line.endswith("-")]  # never broken at a hyphen ("run-time")
    intro = " ".join(text.split("\r\n\r\n")[1].split())  # LGPL v3 §4(a): a prominent notice, first
    assert intro.startswith("This program uses Qt 6.12.1, Qt for Python (PySide6) 6.12.1 and Shiboken 6.12.1, "
                            "which are covered by the GNU Lesser General Public License version 3 (LGPL-3.0.txt")
    for heading in (f"wholagged {wholagged.__version__}", f"Python {platform.python_version()}", "OpenSSL 3.5.9",
                    f"libffi (the version Python {platform.python_version()} ships)", "Qt 6.12.1",
                    "Qt for Python (PySide6) 6.12.1", "Shiboken 6.12.1", "PyInstaller 6.22.3",
                    "Microsoft Visual C++ Runtime 14.44.35211, 14.51.36247"):
        assert heading in lines, heading
    for url in ("https://download.qt.io/archive/qt/6.12/6.12.1/single/",
                "https://code.qt.io/cgit/qt/qt5.git/tag/?h=v6.12.1",
                "https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1",
                f"https://github.com/cholakhyanerik/wholagged/tree/v{wholagged.__version__}"):
        assert f"  Source: {url}" in lines, url
    blocks = [block.split("\r\n  Files:\r\n")[1] for block in text.split("\r\n\r\n") if "\r\n  Files:\r\n" in block]
    listed = {line.strip() for block in blocks for line in block.splitlines()}
    assert len(blocks) == len(make_msix.COMPONENTS)
    assert listed == {p.relative_to(app).as_posix() for p in app.rglob("*") if p.is_file()}
    flat = " ".join(text.split())  # wrapped lines read as one
    for part in make_msix.COMPONENTS.values():  # WL-124: each part's texts and copyright lines
        assert f"License text: {', '.join(part.texts)}" in flat, part.name
        for line in part.copyright:
            assert f"  {line}" in lines, line
    assert "License text: Python.txt, Python-incorporated.txt, expat.txt, HACL.txt, Python-Windows.txt" in flat
    # WL-126: the third-party code inside Qt's files, in Qt's block before its files, each with its license, texts
    # and Qt's copyright lines
    qt = next(block for block in text.split("\r\n\r\n") if block.startswith("Qt 6.12.1\r\n"))
    inside = qt.split("\r\n  Third-party code built into its files, each under its own license:\r\n")[1]
    inside = " ".join(inside.split("\r\n  Files:\r\n")[0].split())
    for library in make_msix.QT_INSIDE:  # whitespace-blind on both sides: HarfBuzz's lines keep Qt's double spaces
        block = (f"{library.name} (in {', '.join(library.files)}) License: {library.license} "
                 f"License text: {', '.join(library.texts)} {' '.join((*library.copyright, *library.notice))}")
        assert " ".join(block.split()) in inside, library.name
    assert inside.startswith("Apache Tika MimeType Definitions (in Qt6Core.dll) License: Apache License 2.0 ")
    assert "Data Compression Library (zlib) (in Qt6Core.dll) License: zlib License License text: Qt-zlib.txt (C) " \
           "1995-2026 Jean-loup Gailly and Mark Adler" in inside
    # WL-127: Qt GUI's after Qt Core's, as on Qt's page; the FreeType License's binary-form disclaimer, in its entry
    assert inside.index("(in Qt6Core.dll)") < inside.index("Adobe Glyph List For New Fonts (in Qt6Gui.dll)")
    assert ("Freetype 2 (in Qt6Gui.dll) License: Freetype Project License or GNU General Public License v2.0 only "
            "License text: Qt-FreeType.txt Copyright (c) 2007-2014 Adobe Systems Incorporated") in inside
    assert ("Copyright (C) 2009, 2023 Red Hat, Inc. wholagged is based in part on the work of the FreeType Team "
            "(https://freetype.org). Portions of this software are copyright © 2026 The FreeType Project "
            "(www.freetype.org). All rights reserved. HarfBuzz-NG (in Qt6Gui.dll)") in inside
    assert "Wintab API (in qwindows.dll, qdirect2d.dll) License: LCS-Telegraphics License" in inside
    assert ("LibJPEG-turbo (in qjpeg.dll, qtiff.dll) License: Independent JPEG Group License and BSD 3-clause "
            '"New" or "Revised" License License text: Qt-libjpeg-turbo.txt, Qt-IJG.txt Copyright (C) 2009-2026 D. R. '
            "Commander") in inside
    assert inside.endswith("WebP (libwebp) (in qwebp.dll) License: BSD 3-clause \"New\" or \"Revised\" License License "
                           "text: Qt-libwebp.txt Copyright (c) 2010, Google Inc. All rights reserved.")
    assert "      Copyright © 2010-2022  Google, Inc." in lines  # verbatim, Qt's double space too
    assert text.count("Third-party code built into its files") == 1  # only Qt names any yet
    relink = " ".join(text.split("GNU LGPL v3, section 4)")[1].split())  # LGPL v3 §4(d): both ways to change them
    assert "replace those files there (the ones listed above, other than the two programs)" in relink
    assert f"start {wholagged.APP_NAME}.exe from it" in relink
    assert (f"Their Python modules are inside {wholagged.APP_NAME}.exe and {wholagged.CLI_PROGRAM}: to change those, "
            "build the programs again from wholagged's source (above) with packaging/windows/wholagged.spec") in relink
    assert (ROOT / "packaging" / "windows" / "wholagged.spec").is_file()


def test_every_part_names_a_text_that_ships_and_every_text_has_a_part():
    """WL-124: each part's license travels with it (the MSVC runtime's conditions too); no text ships for nobody."""
    shipped = {*make_msix.LICENSES, make_msix.PYTHON_LICENSE}
    libraries = [library for part in make_msix.COMPONENTS.values() for library in part.inside]
    for part in make_msix.COMPONENTS.values():
        assert part.texts and set(part.texts) <= shipped, part.name
    for library in libraries:  # WL-126: the code built into a part's files names its own
        assert library.texts and set(library.texts) <= shipped and library.copyright, library.name
    owned = {text for owner in [*make_msix.COMPONENTS.values(), *libraries] for text in owner.texts}
    assert owned == shipped
    assert {key for key, part in make_msix.COMPONENTS.items() if part.license == make_msix.LGPL} == {
        "qt", "pyside6", "shiboken6",
    }
    apache = {key for key, part in make_msix.COMPONENTS.items() if "Apache License 2.0" in part.license}
    assert apache == {"openssl", "pyinstaller"}
    assert all("Apache-2.0.txt" in make_msix.COMPONENTS[key].texts and make_msix.COMPONENTS[key].copyright
               for key in apache)  # Apache 2.0 names no holder: the copyright line comes with it


def test_qt_names_the_third_party_code_in_qt_core():
    """WL-126: qtbase's qt_attribution.json files at v6.12.1 list these for Qt Core; a Windows build has all but
    forkfd (Unix), the macOS event dispatcher and tl::expected (Android only)."""
    inside = make_msix.COMPONENTS["qt"].inside
    assert inside is make_msix.QT_INSIDE and len(inside) == len({library.name for library in inside}) == 43
    assert [library.files for library in inside[:17]] == [("Qt6Core.dll",)] * 17  # Qt Core's come first
    assert make_msix.CORE not in [library.files for library in inside[17:]]
    assert [library.name for library in inside if library.name.startswith(("PCRE2", "Unicode"))] == [
        "PCRE2 - Stack-less Just-In-Time Compiler", "PCRE2", "Unicode Character Database (UCD)",
        "Unicode Common Locale Data Repository (CLDR)",
    ]
    assert not {"forkfd", "tl::expected", "QEventDispatcher on macOS"} & {library.name for library in inside}
    qt_files = {PurePosixPath(name).name for name in make_msix.QT_FILES}  # equal to BUILD_FILES' Qt files (WL-129)
    for library in inside:
        assert set(library.files) <= qt_files, library.name  # files that ship as Qt's
        assert all(line.strip() == line and line for line in library.copyright), library.name
    # Every Qt text names where it came from, and only Apache 2.0 (apache.org's copy) is shared with another part.
    qt_texts = {text for library in inside for text in library.texts}
    assert make_msix.QT_TEXT_SOURCES.keys() == qt_texts - {"Apache-2.0.txt"}
    assert make_msix.QT_TEXT_SOURCES.keys() <= make_msix.VERBATIM.keys()
    source = re.compile(r"(qtbase|qtimageformats)/[\w./-]+(#L\d+-L\d+)?")  # a line range: an excerpt (WL-128)
    assert all(source.fullmatch(path) for path in make_msix.QT_TEXT_SOURCES.values())


def test_qt_names_the_third_party_code_in_qt_gui_and_the_plugins():
    """WL-127: Qt GUI's list on Qt's page at 6.12, in its order, less what a Windows x64 build lacks; XSVG's arc code
    is in Qt GUI too (the page leaves it out). WL-128: Qt Image Formats' after it. The shipped Qt6Gui.dll holds each
    of Qt GUI's but Wintab (two platform plugins) and LibJPEG-turbo (the JPEG and TIFF plugins)."""
    gui = [library for library in make_msix.QT_INSIDE if library.files != make_msix.CORE]
    assert [library.name for library in gui] == [
        "Adobe Glyph List For New Fonts", "Anti-aliasing rasterizer from FreeType 2", "D3D12 Memory Allocator",
        "Emoji Segmenter", "Freetype 2 - Bitmap Distribution Format (BDF) support",
        "Freetype 2 - Portable Compiled Format (PCF) support", "Freetype 2", "HarfBuzz-NG", "LibJPEG-turbo", "LibPNG",
        "MD4C", "Mipmap generator for D3D12", "OpenGL ES 2 Headers", "OpenGL Headers", "Smooth Scaling Algorithm",
        "Vulkan API Registry", "Vulkan Memory Allocator", "WebGradients", "Wintab API", "X Server helper", "XSVG",
        "sRGB color profile icc file",
        "TIFF Software Distribution (libtiff)", "TIFF Software Distribution (libtiff) - LZW compression",
        "TIFF Software Distribution (libtiff) - hash set", "WebP (libwebp)",  # Qt Image Formats
    ]
    files = {library.name: library.files for library in gui}
    assert files.pop("Wintab API") == ("qwindows.dll", "qdirect2d.dll")  # the platform plugins that load tablets
    assert files.pop("LibJPEG-turbo") == ("qjpeg.dll", "qtiff.dll")  # libtiff's JPEG compression has its own copy
    for part in ("", " - LZW compression", " - hash set"):  # libtiff's own licenses, beyond Qt's JSON (WL-128 audit)
        assert files.pop(f"TIFF Software Distribution (libtiff){part}") == ("qtiff.dll",)
    assert files.pop("WebP (libwebp)") == ("qwebp.dll",)
    assert set(files.values()) == {("Qt6Gui.dll",)}
    # Not in a Windows x64 build: macOS's and Android's code, Linux's XCB, ARM's Pixman, fonts (none ship), and
    # FreeType's own zlib (Qt's FreeType uses Qt Core's). Qt Network's are left out with it (WL-128).
    left_out = {"Cocoa Platform Plugin", "Native Style for Android", "XCB-XInput", "Pixman", "DejaVu Fonts",
                "Freetype 2 - zlib", "The Public Suffix List",
                "libpsl - C library to handle the Public Suffix List"}
    assert not left_out & {library.name for library in make_msix.QT_INSIDE}
    assert not {"qt6network.dll", "qtuiotouchplugin.dll"} & {PurePosixPath(name).name.lower() for name in BUILD_FILES}
    texts = {library.name: library.texts for library in gui}
    assert texts["Freetype 2"] == texts["Anti-aliasing rasterizer from FreeType 2"] == ("Qt-FreeType.txt",)
    assert texts["Emoji Segmenter"] == ("Apache-2.0.txt",)  # apache.org's copy: Qt's has no file of its own
    assert texts["OpenGL Headers"] == texts["OpenGL ES 2 Headers"] == ("Qt-OpenGL.txt",)
    assert make_msix.QT_TEXT_SOURCES["Qt-Wintab.txt"] == "qtbase/LICENSES/LicenseRef-Lcs-Telegraphics.txt"
    assert texts["LibJPEG-turbo"] == ("Qt-libjpeg-turbo.txt", "Qt-IJG.txt")  # the JSON's two LicenseFiles
    # The FTL: "Redistribution in binary form must provide a disclaimer that states that the software is based in
    # part of the work of the FreeType Team, in the distribution documentation." The IJG License: "If only executable
    # code is distributed, then the accompanying documentation must state that". Berkeley's LZW license asks one too.
    notices = {library.name: library.notice for library in make_msix.QT_INSIDE if library.notice}
    assert notices == {
        "Freetype 2": (
            f"{wholagged.APP_NAME} is based in part on the work of the FreeType Team (https://freetype.org).",
            ("Portions of this software are copyright © 2026 The FreeType Project (www.freetype.org). All rights "
             "reserved."),
        ),
        "LibJPEG-turbo": (f"{wholagged.APP_NAME} is based in part on the work of the Independent JPEG Group.",),
        # tif_lzw.c's: "documentation ... acknowledge that the software was developed by the University of California"
        "TIFF Software Distribution (libtiff) - LZW compression": (
            f"{wholagged.APP_NAME} includes software developed by the University of California, Berkeley.",
        ),
    }


def test_the_qt_list_is_the_installed_qts_release():
    """A Qt upgrade, a patch too, fails here first: take its qt_attribution.json files again (QT_TEXTS_RELEASE).
    uv.lock pins Qt, so the gate never stops a release that update-deps didn't start (WL-126 audit)."""
    installed, release = importlib.metadata.version("pyside6-essentials"), make_msix.QT_TEXTS_RELEASE
    assert installed == release or installed.startswith(release + ".")  # a PySide-only 6.12.1.1 ships Qt 6.12.1
    assert make_msix.VERSION.fullmatch(release) and release.count(".") == 2


@pytest.mark.parametrize("qt", [(6, 13, 0), (6, 12, 2)])
def test_another_qt_release_stops_the_build(tmp_path, sdk, monkeypatch, qt):
    app = _fake_app(tmp_path / "app")
    (app / "_internal" / "PySide6" / "Qt6Core.dll").write_bytes(_version_resource(*qt, 0))
    version = ".".join(map(str, qt))
    monkeypatch.setattr(make_msix, "package_version", {**PACKAGES, "pyside6-essentials": version,
                                                        "shiboken6": version}.__getitem__)
    with pytest.raises(SystemExit, match=rf"Qt {re.escape(version)} is in the build, but the third-party code .* is "
                                         r"Qt 6\.12\.1's"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "name",
    [f"_internal/PySide6/plugins/imageformats/q{chr(0x202E)}gnp.dll",  # a bidi override: Notepad shows "qpng.dll"
     f"_internal/PySide6/plugins/imageformats/q{chr(0x200B)}svg.dll", "_internal/qé.dll"],
)
def test_a_build_file_whose_name_isnt_plain_ascii_is_refused(tmp_path, sdk, name):
    """NOTICES.txt lists every path of the build folder, and it is UTF-8 since WL-126 (the audit planted these)."""
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    with pytest.raises(SystemExit, match="isn't named in plain ASCII"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


@pytest.mark.parametrize("code", [0x202E, 0x200B, 0x1B])
def test_notices_with_a_control_or_invisible_character_are_refused(tmp_path, sdk, monkeypatch, code):
    """Whatever brings it (a copyright line here), NOTICES.txt never shows one thing and holds another."""
    odd = make_msix.Library("libodd", "MIT License", ("Qt6Core.dll",), ("Qt-TinyCBOR.txt",), (f"Copy{chr(code)}right",))
    qt = make_msix.COMPONENTS["qt"]
    monkeypatch.setitem(make_msix.COMPONENTS, "qt", dataclasses.replace(qt, inside=(*qt.inside, odd)))
    with pytest.raises(SystemExit, match="NOTICES.txt would hold a control or invisible character"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


def test_code_built_into_a_file_that_doesnt_ship_stops_the_build(tmp_path, sdk, monkeypatch):
    """A Qt without a plugin would otherwise keep a notice for code the package no longer holds."""
    gone = make_msix.Library("libgone", "MIT License", ("qgone.dll",), ("Qt-TinyCBOR.txt",), ("Copyright gone",))
    qt = make_msix.COMPONENTS["qt"]
    monkeypatch.setitem(make_msix.COMPONENTS, "qt", dataclasses.replace(qt, inside=(*qt.inside, gone)))
    with pytest.raises(SystemExit, match=r"libgone is built into qgone\.dll, which the build doesn't hold as Qt's"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "name",
    [
        "_internal/newlib.dll",
        "helper.exe",  # the programs are claimed by name: a third one is nobody's
        "_internal/_cffi_backend.cp315-win_amd64.pyd",  # a top-level module the packing Python doesn't ship
        "_internal/PySide6/newlib.dll",  # in PySide6's folder, but not where Qt's files sit (QT_AREA)
    ],
)
def test_a_file_no_part_claims_stops_the_build(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).write_bytes(b"MZ")
    with pytest.raises(SystemExit, match=re.escape(PurePosixPath(name).name) + " belongs to none of the parts "
                       "NOTICES.txt names: find whose it is"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


def test_qt_claims_only_its_files_of_the_real_build_by_name():
    """WL-129: Qt's part names the 19 Qt files of the real build, the ones QT_INSIDE was checked against, so a new Qt
    module or plugin can't ship as Qt's with its third-party code unnamed."""
    qt = make_msix.COMPONENTS["qt"]
    assert qt.files is make_msix.QT_FILES and len(set(qt.files)) == len(qt.files) == 19
    assert not any(char in name for name in qt.files for char in "*?[")  # names, not patterns
    in_qt_area = [name for name in BUILD_FILES
                  if any(PurePosixPath(name).full_match(pattern, case_sensitive=False)
                         for pattern in make_msix.QT_AREA)]  # as the packer matches
    assert sorted(qt.files) == sorted(in_qt_area)
    names = {PurePosixPath(name).name for name in qt.files}
    assert {name for library in make_msix.QT_INSIDE for name in library.files} <= names


@pytest.mark.parametrize(
    "name",
    [
        "_internal/PySide6/Qt6Pdf.dll",  # a Qt module PySide6 ships but the build doesn't
        "_internal/PySide6/QT6MULTIMEDIA.DLL",
        "_internal/PySide6/plugins/imageformats/qpdf.dll",  # a plugin in a folder the build has
        "_internal/PySide6/plugins/multimedia/windowsmediaplugin.dll",  # and in a new one
        "_internal/PySide6/qml/QtQuick/qtquick2plugin.dll",  # where PyInstaller's QtQml hook puts QML plugins
        "_internal/Qt6Core5Compat.dll",  # a Qt module outside PySide6's folder
        "_internal/PySide6/plugins/imageformats/msvcp140_qt.dll",  # the MSVC part's pattern claims it: still stops
    ],
)
def test_a_qt_file_the_build_never_had_stops_it_until_its_code_is_reviewed(tmp_path, sdk, name):
    """WL-129: a new PyInstaller hook can bring a Qt module or plugin without a Qt upgrade. Where Qt's files go, only
    QT_FILES pass, until the module's qt_attribution.json files have been read, and the message says so."""
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    message = (re.escape(PurePosixPath(name).name) + " sits where Qt's modules and plugins go, but Qt's part claims "
               r"only the files in QT_FILES\..*qt_attribution\.json.*QT_INSIDE.*then add the file to QT_FILES")
    with pytest.raises(SystemExit, match=message):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


@pytest.mark.parametrize("name", ["_internal/libcrypto-3.dll", "_internal/PySide6/Qt6Core.dll"])
def test_a_part_whose_version_cant_be_read_stops_the_build(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).write_bytes(b"MZ no version resource")
    with pytest.raises(SystemExit, match="no version found for (OpenSSL|Qt) in"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk


def test_a_part_without_files_stops_the_build(tmp_path, sdk):
    app = _fake_app(tmp_path / "app")
    (app / "_internal" / "libffi-8.dll").unlink()
    with pytest.raises(SystemExit, match="holds no file of libffi"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk


@pytest.mark.parametrize(
    "packages",
    [
        {**PACKAGES, "pyside6-essentials": "6.13.0", "shiboken6": "6.13.0"},  # PySide6 upgraded after the build
        {**PACKAGES, "shiboken6": "6.12.2"},
    ],
)
def test_versions_from_another_environment_stop_the_build(tmp_path, sdk, monkeypatch, packages):
    monkeypatch.setattr(make_msix, "package_version", packages.__getitem__)
    with pytest.raises(SystemExit, match="pack in the environment that built the folder"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk


def test_pyside_versions_match_the_shipped_qt_exactly(tmp_path, sdk, monkeypatch):
    """6.12.10 isn't 6.12.1 (a bare prefix match took it); a PySide-only release 6.12.1.1 of Qt 6.12.1 is fine."""
    app = _fake_app(tmp_path / "app")
    monkeypatch.setattr(make_msix, "package_version", {**PACKAGES, "pyside6-essentials": "6.12.10",
                                                        "shiboken6": "6.12.10"}.__getitem__)
    with pytest.raises(SystemExit, match="PySide6 6.12.10 and Shiboken 6.12.10 here, Qt 6.12.1 in the build"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    monkeypatch.setattr(make_msix, "package_version", {**PACKAGES, "pyside6-essentials": "6.12.1.1",
                                                        "shiboken6": "6.12.1.1"}.__getitem__)
    assert make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")]) == 0
    assert "Qt for Python (PySide6) 6.12.1.1" in (tmp_path / "out" / "layout" / "licenses" / "NOTICES.txt").read_text(
        encoding="utf-8").splitlines()


@pytest.mark.parametrize("odd", ["6.22.3 C:/Users/someone/secret", "6.22.3\r\nInjected: line", "", "6.x"])
def test_a_version_notices_cant_print_stops_the_build(tmp_path, sdk, monkeypatch, odd):
    """A package's Version header is free text, and a planted .dist-info next to the script wins (WL-125 audit)."""
    monkeypatch.setattr(make_msix, "package_version", {**PACKAGES, "pyinstaller": odd}.__getitem__)
    with pytest.raises(SystemExit, match="versions that NOTICES.txt can't print"):
        make_msix.main(["--app", str(_fake_app(tmp_path / "app")), "--out", str(tmp_path / "out")])
    assert not sdk


def test_a_package_that_isnt_installed_stops_the_build():
    with pytest.raises(SystemExit, match="isn't installed here"):
        make_msix.package_version("wholagged-no-such-package")
    assert make_msix.package_version("pyside6-essentials")  # a runtime dependency: always there


@pytest.mark.parametrize(
    ("data", "version"),
    [
        (_version_resource(6, 12, 1, 0), "6.12.1"),
        (_version_resource(3, 15, 2150, 1013), "3.15.2150.1013"),
        (b"MZ no version resource", ""),
        (b"MZ" + struct.pack("<I", 0xFEEF04BD) + b"cut", ""),  # a signature too close to the end
    ],
)
def test_file_version_reads_the_version_resource(tmp_path, data, version):
    (tmp_path / "x.dll").write_bytes(data)
    assert make_msix.file_version(tmp_path / "x.dll") == version


@pytest.mark.parametrize(
    ("given", "error"),
    [
        (["--publisher", ""], "missing: --identity-name, --publisher, --publisher-display-name"),
        (["--identity-name", "1Pub.wholagged", "--publisher", "CN=X", "--publisher-display-name", " "], "display"),
        (["--identity-name", "1Pub.wholagged"], "--publisher"),
    ],
)
def test_the_store_identity_is_all_or_nothing(tmp_path, sdk, given, error):
    """An unset CI variable expands to "": the build must stop, not mix a Store name with the test publisher."""
    app = _fake_app(tmp_path / "app")
    with pytest.raises(SystemExit, match=error):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out"), *given])
    assert not sdk


def test_out_must_be_outside_the_repo_new_or_its_own(tmp_path, sdk):
    app = _fake_app(tmp_path / "app")
    with pytest.raises(SystemExit, match="inside the repo"):
        make_msix.main(["--app", str(app), "--out", str(ROOT / "msix-out")])
    with pytest.raises(SystemExit, match="contain each other"):
        make_msix.main(["--app", str(app), "--out", str(app / "out")])
    busy = tmp_path / "project"
    (busy / "strings").mkdir(parents=True)
    with pytest.raises(SystemExit, match="other files"):
        make_msix.main(["--app", str(app), "--out", str(busy)])
    assert (busy / "strings").is_dir() and not sdk and not (ROOT / "msix-out").exists()


@pytest.mark.parametrize("name", ["signing.pfx", ".env", "build.log", "_internal/notes.txt"])
def test_files_that_arent_the_builds_never_ship(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="isn't part of the build"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])


@pytest.mark.parametrize(
    "name",
    [
        "_internal/PySide6/opengl32sw.dll",
        "_internal/PySide6/OPENGL32SW.DLL",
        "opengl32sw.dll",  # anywhere, not only where the spec looks
        "_internal/PySide6/translations/qtbase_ru.qm",
        "_internal/PySide6/plugins/tls/qschannelbackend.dll",
        "_internal/ucrtbase.dll",
        "_internal/API-MS-WIN-CRT-RUNTIME-L1-1-0.DLL",
        "_internal/PySide6/api-ms-win-core-file-l1-1-0.dll",
        "_internal/PySide6/Qt6Network.dll",
        "_internal/PySide6/plugins/generic/qtuiotouchplugin.dll",
        "_internal/PySide6/plugins/imageformats/Qt6Network.dll",  # refused anywhere, not only where the spec looks
    ],
)
def test_what_the_spec_leaves_out_never_ships_even_if_it_comes_back(tmp_path, sdk, name):
    """A new PyInstaller or Qt could bring a file back past the spec's filters (WL-83)."""
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    with pytest.raises(SystemExit, match="wholagged.spec leaves out"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk


@pytest.mark.parametrize(
    "name",
    [
        "_internal/PySide6/plugins/platforms/qwindows.dll",
        "_internal/PySide6/plugins/styles/qmodernwindowsstyle.dll",
        "_internal/PySide6/Qt6Svg.dll",  # the SVG image and icon plugins link it
    ],
)
def test_the_rest_of_qt_still_ships(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    assert make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "layout" / name).is_file()


@pytest.mark.parametrize(
    "name",
    [
        "_internal/opengl32.dll",  # only Qt's software OpenGL is matched, by its full name
        "_internal/otherpackage/translations/strings.dll",  # only Qt's translations
    ],
)
def test_lookalikes_pass_the_spec_check_but_belong_to_no_one(tmp_path, sdk, name):
    """NEVER_SHIPPED matches only what the spec leaves out; a file no component claims stops the build anyway."""
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    make_msix.check_app(app)  # the spec's filters don't refuse it
    with pytest.raises(SystemExit, match="belongs to none of the parts NOTICES.txt names"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk and not (tmp_path / "out").exists()


def _spec_left_out() -> tuple[set[str], tuple[str, ...]]:
    """wholagged.spec's LEFT_OUT_FILES and LEFT_OUT_PREFIXES, read without running the spec."""
    spec = ast.parse((ROOT / "packaging" / "windows" / "wholagged.spec").read_text(encoding="utf-8"))
    values = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in spec.body
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "").startswith("LEFT_OUT")
    }
    return values["LEFT_OUT_FILES"], values["LEFT_OUT_PREFIXES"]


def test_everything_the_spec_leaves_out_is_refused_in_the_built_folder():
    """The spec matches PyInstaller's destinations; the built folder has them under `_internal/`."""
    files, prefixes = _spec_left_out()
    samples = [*files, *(prefix + "x.dll" for prefix in prefixes)]
    assert len(samples) == 6
    for sample in samples:
        inside = "/_internal/" + sample.lower()
        assert any(fnmatch.fnmatchcase(inside, pattern) for pattern in make_msix.NEVER_SHIPPED), sample


def test_a_build_past_its_size_budget_is_refused(tmp_path, sdk, monkeypatch):
    app = _fake_app(tmp_path / "app")
    size = sum(p.stat().st_size for p in app.rglob("*") if p.is_file())
    monkeypatch.setattr(make_msix, "APP_BUDGET_MB", size / make_msix.MB)  # exactly at the budget: fine
    assert make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")]) == 0
    monkeypatch.setattr(make_msix, "APP_BUDGET_MB", (size - 1) / make_msix.MB)
    with pytest.raises(SystemExit, match=r"over its .* MB budget"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert [call[0] for call in sdk] == ["makepri.exe", "makeappx.exe"]  # the first run's only: nothing was packed


def test_the_size_budget_leaves_room_but_not_much():
    """68.9 MB today (WL-128): room for a patch release of Qt, not for a new Qt module or a software renderer."""
    assert make_msix.APP_BUDGET_MB == 80 and make_msix.MB == 1024 * 1024


def test_links_in_the_build_folder_are_refused(tmp_path, sdk):
    app = _fake_app(tmp_path / "app")
    try:
        (app / "_internal" / "home").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("this account may not create symbolic links")
    with pytest.raises(SystemExit, match="is a link"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])


def test_only_an_x64_build_is_packed_as_x64(tmp_path, sdk):
    app = _fake_app(tmp_path / "app", machine=0xAA64)  # ARM64
    with pytest.raises(SystemExit, match="0xaa64, not x64"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])


def test_tool_output_is_readable_whatever_its_encoding():
    assert make_msix.decode("ERROR: x".encode("utf-16-le")) == "ERROR: x"
    assert make_msix.decode(b"MakeAppx : error: y") == "MakeAppx : error: y"
    assert make_msix.decode(b"") == ""


# packaging/windows/install_test.ps1 (WL-115): it runs only on a CI runner, so its names and patterns are checked here.
INSTALL_TEST = (ROOT / "packaging" / "windows" / "install_test.ps1").read_text(encoding="utf-8")


def _ps(name: str) -> str:
    """A `$Name = 'value'` or `$Name = 7` line of the script."""
    return re.search(rf"^\${name} = '?([^'\n]*)'?$", INSTALL_TEST, re.MULTILINE)[1]


def test_the_install_test_uses_the_test_identity_and_the_apps_names():
    assert _ps("Publisher") == make_msix.TEST_IDENTITY["publisher"]  # the throwaway certificate signs for it
    assert _ps("IdentityName") == make_msix.TEST_IDENTITY["identity_name"]
    assert _ps("AppId") == _manifest().find("m:Applications/m:Application", NS).get("Id")  # the Start menu entry
    assert _ps("AppName") == wholagged.APP_NAME  # the window's and the message box's title
    assert _ps("CliCommand") + ".exe" == wholagged.CLI_PROGRAM  # the app execution alias
    assert int(_ps("CheckCount")) == len(CHECKS)


def test_the_install_test_reads_what_the_terminal_program_prints():
    """Its patterns match the real marks, labels and wrong-language message, in each of the three languages."""
    marks = r"^\[(OK| ! |XX| - )\] "
    assert f"$_ -match '{marks}'" in INSTALL_TEST
    assert all(re.match(marks, f"{mark} title: summary") for mark in MARKS.values())
    for label in ("report.verdict", "report.side"):  # --lang en
        assert f"'{en.MESSAGES[label]}: '" in INSTALL_TEST
    wrong = _ps("WrongLanguage")
    for messages in (en.MESSAGES, hy.MESSAGES, ru.MESSAGES):  # in the runner's language, whichever it is
        message = messages["cli.lang_invalid"].format(value="xx", languages="hy, ru, en")
        assert re.search(wrong, message), message
        assert not re.search(wrong, messages["cli.lang_invalid"].format(value="xxl", languages="hy, ru, en"))


def test_the_install_test_never_exports_the_certificates_key():
    """No .pfx exists to leak: the key can't leave the runner's store, and only the public part is trusted."""
    assert "Export-PfxCertificate" not in INSTALL_TEST and ".Export(" not in INSTALL_TEST
    assert "-KeyExportPolicy NonExportable" in INSTALL_TEST  # the default, ExportableEncrypted, would allow it
    assert r"-CertStoreLocation Cert:\CurrentUser\My" in INSTALL_TEST and "/sha1 $cert.Thumbprint /s My" in INSTALL_TEST
    assert "X509Store]::new('TrustedPeople', 'LocalMachine')" in INSTALL_TEST
    assert "X509Certificate2]::new($cert.RawData)" in INSTALL_TEST  # the public part only
    assert "-NotAfter (Get-Date).AddDays(1)" in INSTALL_TEST


def test_the_install_test_installs_only_on_a_github_hosted_runner():
    """Its key and the machine-wide trust stay behind for a day: never on a PC of one's own or a self-hosted runner.
    Dot-sourced, it only defines its functions (WL-115 audit)."""
    main = INSTALL_TEST[INSTALL_TEST.index("if ($MyInvocation.InvocationName -ne '.') {") :]
    guard = "if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {"
    assert main.index(guard) < main.index("Install-TestPackage")
    assert "-File packaging/windows/install_test.ps1" not in INSTALL_TEST  # no ready-made command to run it locally


def test_the_install_test_finds_the_terminal_program_only_on_its_path():
    """cmd.exe looks in its current folder before PATH: a planted wholagged-cli.bat there would stand in for the
    alias (WL-115 audit)."""
    assert "$start.WorkingDirectory = (New-Item -ItemType Directory" in INSTALL_TEST  # a new, empty folder
    assert "$start.EnvironmentVariables['NoDefaultCurrentDirectoryInExePath'] = '1'" in INSTALL_TEST
    assert r'New-CleanStart "$env:SystemRoot\System32\cmd.exe" "/d /c $CommandLine"' in INSTALL_TEST  # no AutoRun
    # the window's own check with no PATH uses the same clean start
    assert "Test-Window ([Diagnostics.Process]::Start($start)) 'with no Python or uv on PATH'" in INSTALL_TEST


def test_the_install_test_is_plain_ascii_with_no_hidden_characters():
    """Windows PowerShell 5.1 reads a .ps1 without a BOM as ANSI, so a `«` or `—` in a pattern would quietly stop
    matching on the runner; so would a control character (an escape turned into a backspace). Read as bytes:
    read_text() would turn a stray carriage return into a newline."""
    data = (ROOT / "packaging" / "windows" / "install_test.ps1").read_bytes()
    assert data.isascii()
    assert not [hex(byte) for byte in data if byte < 32 and byte not in b"\t\r\n"]
    assert data.count(b"\r") == data.count(b"\r\n")  # a carriage return only as part of a line end

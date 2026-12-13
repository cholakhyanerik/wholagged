"""Packs the Windows build into an MSIX for the Microsoft Store (WL-82). From the repo root, after PyInstaller, in
the environment it built from (NOTICES.txt names PyInstaller's version):

    uv run --group build python packaging/windows/make_msix.py --app <dir>/dist/wholagged --out <dir>/msix

It builds `<out>/layout`: PyInstaller's folder (`wholagged.spec`), the logos (`msix/Assets/`, from
`packaging/icon/make_icons.py`), the manifest (`msix/AppxManifest.xml`, filled in) and `licenses/`: wholagged's
own license, the bundled Python's, the texts committed under `packaging/windows/licenses/` (the GNU LGPL and GPL
for Qt, PySide6 and Shiboken, WL-123; what Python incorporates, Apache 2.0, WL-124; the third-party code inside
Qt's files, WL-126), each pinned in `VERBATIM`, and NOTICES.txt, which names every part with its version, license,
texts, source and files (WL-125), and the third-party code built into them. It indexes the logos and the
description in the three languages into `resources.pri` (makepri), then packs `<out>/wholagged-<version>-x64.msix` (makeappx), with the newest Windows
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
#                                 run-time hooks, Qt's copy of Apache Tika's MIME types)
#   Qt-*.txt, CC0-1.0.txt,        the third-party code inside Qt's files (WL-126, WL-127), each from QT_TEXT_SOURCES
#   Unicode-3.0.txt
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
    "CC0-1.0.txt": "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499",
    "Unicode-3.0.txt": "80bb6294022d8764adb36a9d65ebb6bd94efb1865918a71e31e6c247607d7634",
    "Qt-double-conversion.txt": "4af93c12062c58058378de2397dc1c92bbff9ddfb1d583a01c84127557ce97ca",
    "Qt-easing.txt": "92fac99458f1754b73edf50f9c9983e0efaa06ad96e2afd5e538c79f45b4b191",
    "Qt-PCRE2.txt": "197d8a73ffee0d6b09adba2f9c677b5f5aede24edf89258a68e48248d010d811",
    "Qt-SLJIT.txt": "5f216505c0f6ea3273caec89e766eef93cdeb7bbb0c429f9360116d7c938feeb",
    "Qt-SHA1.txt": "65d86b8ec6b1cd8b8f6e64fd8710274ba00d6a3c520e00dfdcd1c3d2071f3305",
    "Qt-brg_endian.txt": "2fed6f252ca4a7e813811de3cd3cd08183edd4138bdee909410ef6eee394e82c",
    "Qt-RFC6234.txt": "7ccebd514aaabc86192f957d773cebf06577c12fe9f25ecd419c6cac5da7a14c",
    "Qt-TinyCBOR.txt": "3c6ba0b5bfa7830505301ffb336a17b0748e0d61c4d34216e9dc98f10e40395e",
    "Qt-zlib.txt": "d7e3139972874dc8abdbbfce27ec1e6f942b28279dd7d27453630a8b4610e080",
    "Qt-AGLFN.txt": "40818155548ff41c67d3a40edf355e9658992b292c227f4c1147425cedc746c6",
    "Qt-FreeType.txt": "bf543cdda11864477b8d2ca2aa9afc2aaa8f9133461b4d962ed6ec73646256a1",
    "Qt-D3D12MA.txt": "5478a2f36b736e13dd3250b9c71a4ab521bc327fb9d112a92c647bf3e69ddb68",
    "Qt-FreeType-BDF.txt": "e4e792f29e66750f2e410fd7b50a567652c180f6ee15e1a4dfa0bb5cde524537",
    "Qt-FreeType-PCF.txt": "6938597bfdeca0db191a8f9ede52eaf2482c2c71a0094c084747a1235f9958fe",
    "Qt-HarfBuzz.txt": "ba8f810f2455c2f08e2d56bb49b72f37fcf68f1f4fade38977cfd7372050ad64",
    "Qt-libpng.txt": "bdb0a645ea18c60507d0368379b1ac5474b92255fcc2d115e07486a7672ba526",
    "Qt-MD4C.txt": "e547c9a66c120b19f9838a1f7c2f51137f5c71ba27b70c3611b673f2cdb4e02e",
    "Qt-MiniEngine.txt": "cf248820bf1178370bb4f1670a59f8748d46bc96d0f64080cd631511c6046409",
    "Qt-OpenGL.txt": "2e484f3c26ff5008c704a3ca9dd809d43f24a004a1abb6c202660fbff0d19715",
    "Qt-QImageTransform.txt": "46b3cbfa2f2946b93291506351e9be1dd0a28d2a53260f5aa488abd36fbeca9d",
    "Qt-Vulkan.txt": "5f618873b0cdd1e84c611c5529212c2524bfc887bdfd7d1f3b568bad3c649612",
    "Qt-VMA.txt": "846d97c8b74ccaa92b9ad031140a04363b3b3985f318094552f297b8bda1c68e",
    "Qt-WebGradients.txt": "9be732e45b638c74f9c0e5248541dd54dc7e8e9a5545df96b5c4b7c9ac0c68ba",
    "Qt-Wintab.txt": "c10225ebbd5191bfdd761b0d7752c785f2453ab665d6c454473fb12d254668aa",
    "Qt-XConsortium.txt": "a216b01291eb38fc1af93cfccf1fc67b48d9923612e517c2a695e95b3f03c22c",
    "Qt-XSVG.txt": "3a946598a9f674d44df764279ca0b85b5d6faba08f3bc75d8e0fcf6cd729a9bd",
    "Qt-ICC.txt": "9e34ff47b3a44814e183342e7e198d127a6740e29d20e8381fba7688dafc79dd",
    "Qt-libjpeg-turbo.txt": "ba6bceebcba0fdd35488477c2cca8c4632ce82c74dbfbc87d886ce6fc4433579",
    "Qt-IJG.txt": "1cb448f5e2e6d3aca60943f4eee1a04675628dc0266a074a42bc1560ebc28d61",
    "Qt-libtiff.txt": "fbd6fed7938541d2c809c0826225fc85e551fdbfa8732b10f0c87e0847acafd7",
    "Qt-libwebp.txt": "5aec868f669e384a22372a4e8a1a6cd7d44c64cd451f960ca69cc170d1e13acf",
    "Qt-libtiff-LZW.txt": "911327b43d609ddbfe91c634a3f67537801a6affa2ddb65e67cf45ae5a3be723",
    "Qt-libtiff-hash-set.txt": "056d1d9e9cadfe02abb94bcedad32d3b75065605171a42a23c729dbcc61186ad",
}
LICENSES = {f"{APP_NAME}.txt": ROOT / "LICENSE", **{name: HERE / "licenses" / name for name in VERBATIM}}
# The third-party code inside Qt's files (QT_INSIDE), as the qt_attribution.json files of Qt's modules at this tag
# list it; Qt's "Third-Party Code Used in Qt" page for the same minor agrees. A shipped Qt of any other release stops
# the packer until the list is taken again: unlike Python, uv.lock pins Qt, so only update-deps ever moves it.
QT_TEXTS_RELEASE = "6.12.1"
# Where each Qt text was copied from: https://code.qt.io/cgit/qt/<module>.git/plain/<path>?h=v<QT_TEXTS_RELEASE> (the
# GitHub mirror gives the same bytes). The library's own license file where its qt_attribution.json names one that
# holds its license alone (FreeType's holds both of its licenses, the FTL and the GPL v2, and its rasterizer in Qt GUI
# names it too); a license several share as the module's REUSE copy (LICENSES/: CC0 for BLAKE2's and Keccak's own
# files, which say the same; Unicode), and so is one with no file of its own (Wintab's is only in its header); Apache
# 2.0 as apache.org's copy, which ships already.
QT_TEXT_SOURCES = {
    "CC0-1.0.txt": "qtbase/LICENSES/CC0-1.0.txt",
    "Unicode-3.0.txt": "qtbase/LICENSES/Unicode-3.0.txt",
    "Qt-double-conversion.txt": "qtbase/src/3rdparty/double-conversion/LICENSE",
    "Qt-easing.txt": "qtbase/src/3rdparty/easing/LICENSE",
    "Qt-PCRE2.txt": "qtbase/src/3rdparty/pcre2/LICENCE.md",
    "Qt-SLJIT.txt": "qtbase/src/3rdparty/pcre2/LICENSE-SLJIT",
    "Qt-SHA1.txt": "qtbase/LICENSES/LicenseRef-SHA1-Public-Domain.txt",
    "Qt-brg_endian.txt": "qtbase/src/3rdparty/sha3/BRG_ENDIAN_LICENSE",
    "Qt-RFC6234.txt": "qtbase/src/3rdparty/rfc6234/LICENSE",
    "Qt-TinyCBOR.txt": "qtbase/src/3rdparty/tinycbor/LICENSE",
    "Qt-zlib.txt": "qtbase/src/3rdparty/zlib/LICENSE",  # it has no copyright line: Qt's comes in NOTICES.txt
    "Qt-AGLFN.txt": "qtbase/src/gui/text/LICENSE.AGLFN.txt",
    "Qt-FreeType.txt": "qtbase/src/3rdparty/freetype/LICENSE.txt",
    "Qt-D3D12MA.txt": "qtbase/src/3rdparty/D3D12MemoryAllocator/LICENSE.txt",
    "Qt-FreeType-BDF.txt": "qtbase/src/3rdparty/freetype/BDF-LICENSE.txt",
    "Qt-FreeType-PCF.txt": "qtbase/src/3rdparty/freetype/PCF-LICENSE.txt",
    "Qt-HarfBuzz.txt": "qtbase/src/3rdparty/harfbuzz-ng/COPYING",
    "Qt-libpng.txt": "qtbase/src/3rdparty/libpng/LICENSE",
    "Qt-MD4C.txt": "qtbase/src/3rdparty/md4c/LICENSE.md",
    "Qt-MiniEngine.txt": "qtbase/src/gui/rhi/LICENSE.MiniEngine.txt",
    "Qt-OpenGL.txt": "qtbase/src/gui/opengl/LICENSE.KHRONOS.txt",
    "Qt-QImageTransform.txt": "qtbase/src/gui/painting/LICENSE.QIMAGETRANSFORM.txt",
    "Qt-Vulkan.txt": "qtbase/src/gui/vulkan/LICENSE.txt",  # MIT, then Apache 2.0: the registry is under either
    "Qt-VMA.txt": "qtbase/src/3rdparty/VulkanMemoryAllocator/LICENSE.txt",
    "Qt-WebGradients.txt": "qtbase/util/gradientgen/LICENSE.WEBGRADIENTS.txt",
    "Qt-Wintab.txt": "qtbase/LICENSES/LicenseRef-Lcs-Telegraphics.txt",
    "Qt-XConsortium.txt": "qtbase/src/gui/painting/LICENSE.XCONSORTIUM.txt",
    "Qt-XSVG.txt": "qtbase/src/gui/util/LICENSE.XSVG.txt",
    "Qt-ICC.txt": "qtbase/src/3rdparty/icc/LICENSE.txt",
    # the Modified BSD text, and which code the IJG's and the zlib License cover (zlib's: SIMD code Qt's copy lacks)
    "Qt-libjpeg-turbo.txt": "qtbase/src/3rdparty/libjpeg/LICENSE",
    "Qt-IJG.txt": "qtbase/src/3rdparty/libjpeg/ijg-license.txt",
    "Qt-libtiff.txt": "qtimageformats/src/3rdparty/libtiff/COPYRIGHT",
    "Qt-libwebp.txt": "qtimageformats/src/3rdparty/libwebp/COPYING",
    # Two of libtiff's files carry a license of their own, only in a comment: these lines of it, each one's leading
    # " * " (" *" when empty) taken off (WL-128 audit). Qt's qt_attribution.json and REUSE.toml name neither.
    "Qt-libtiff-LZW.txt": "qtimageformats/src/3rdparty/libtiff/libtiff/tif_lzw.c#L1463-L1480",
    "Qt-libtiff-hash-set.txt": "qtimageformats/src/3rdparty/libtiff/libtiff/tif_hash_set.c#L8-L26",
}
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
class Library:
    """Third-party code built into a part's files (WL-126), as the part's makers attribute it."""

    name: str
    license: str
    files: tuple[str, ...]  # the part's files that hold it, by name
    texts: tuple[str, ...]  # its license texts in licenses/
    copyright: tuple[str, ...]  # its makers' lines, verbatim
    notice: tuple[str, ...] = ()  # what its license asks a binary's documentation to say, beyond the lines above


@dataclass(frozen=True)
class Component:
    """A part of the Windows build, as NOTICES.txt names it (WL-125)."""

    name: str
    license: str
    files: tuple[str, ...]  # its files in PyInstaller's folder: PurePath.full_match patterns, any case
    texts: tuple[str, ...] = ()  # its license texts in licenses/
    source: tuple[str, ...] = ()  # where its source is: {version}, and {series} for the first two numbers
    copyright: tuple[str, ...] = ()  # its copyright lines, where its texts don't hold them
    inside: tuple[Library, ...] = ()  # third-party code built into its files


# Qt's third-party code in Qt Core (WL-126), Qt GUI (WL-127) and the image plugins (WL-128), in the order of Qt's
# "Third-Party Code Used in Qt" page (by module, then the page's own order), with the names, license labels and
# copyright lines of the qt_attribution.json files of qtbase and qtimageformats at QT_TEXTS_RELEASE (the UCD's label
# from its LicenseId, Unicode-3.0, the text shipped; BSD 3-Clause spelled one way). The shipped Qt6Core.dll holds each
# of Qt Core's: their strings or constants are in it, or QCryptographicHash runs them (BLAKE2). Left out, as a Windows
# build has none of them: forkfd (Unix), QEventDispatcher on macOS, tl::expected (only Qt's Android code uses it).
CORE = ("Qt6Core.dll",)
# Qt6Gui.dll holds each of Qt GUI's (its strings, class names, exports or a compiled shader; QRegion, QImage's smooth
# scaling and the raster engine's anti-aliasing always build). The platform plugins only call Qt GUI's FreeType, but
# qwindows.dll and qdirect2d.dll load Wintab tablets through its header. Left out: the Cocoa plugin (macOS), the
# Android style, XCB-XInput (Linux), Pixman (ARM NEON only), DejaVu Fonts (the build ships no fonts) and FreeType's own
# copy of zlib (Qt builds FreeType with FT_CONFIG_OPTION_SYSTEM_ZLIB: Qt6Gui.dll calls Qt Core's z_inflate instead).
# XSVG's arc code is in qtbase's Qt GUI (qguisvg.cpp, QGuiSvg::pathArc), though Qt's page leaves it out (its JSON
# says QDocModule qtsvg): it goes where the page's order would put it, and Qt6Svg.dll calls Qt GUI's. Qt Widgets,
# qminimal.dll, qoffscreen.dll and qmodernwindowsstyle.dll name none.
GUI = ("Qt6Gui.dll",)
WINDOWS_PLATFORMS = ("qwindows.dll", "qdirect2d.dll")
# The image plugins' (WL-128). LibJPEG-turbo is in the page's Qt GUI list, so it stands there: qtbase's copy, built
# into qjpeg.dll and also into qtiff.dll (libtiff's JPEG compression); its JSON names a CopyrightFile, whose lines are
# taken. Then Qt Image Formats' libtiff and libwebp. qtiff.dll calls Qt Core's zlib and has no LZMA, ZSTD or JBIG code
# (only libtiff's codec names). Qt's JSON names libtiff's COPYRIGHT alone, but the sources qtiff.dll compiles say more
# (WL-128 audit): their copyright lines beyond Qt's two (Pixar's PixarLog, Greg Ward Larson's LogLuv, Frank Cringle's
# fax decoder, Even Rouault's LZW changes), the LZW code's 1985 Berkeley license and the hash set's MIT License, each
# a part of its own, as Qt splits FreeType's. qgif, qico, qicns, qtga, qwbmp, qsvg and qsvgicon hold no third-party
# code, and Qt6Svg.dll's SVG arcs are Qt GUI's XSVG code (it imports QGuiSvg; qtsvg's REUSE.toml still names the USC
# notice for a file that no longer has it).
JPEG = ("qjpeg.dll", "qtiff.dll")
TIFF = ("qtiff.dll",)
BSD_2 = 'BSD 2-clause "Simplified" License'
BSD_3 = 'BSD 3-clause "New" or "Revised" License'
CC0 = "Creative Commons Zero v1.0 Universal"
FTL = "Freetype Project License or GNU General Public License v2.0 only"
MIT = "MIT License"
UNICODE = "Unicode License v3"
QT_INSIDE = (
    Library("Apache Tika MimeType Definitions", "Apache License 2.0", CORE, ("Apache-2.0.txt",),
            ("Copyright 2026 The Apache Software Foundation",)),
    Library("BLAKE2 (reference implementation)", f"{CC0} or Apache License 2.0", CORE,
            ("CC0-1.0.txt", "Apache-2.0.txt"), ("Copyright 2012, Samuel Neves <sneves@dei.uc.pt>",)),
    Library("Data Compression Library (zlib)", "zlib License", CORE, ("Qt-zlib.txt",),
            ("(C) 1995-2026 Jean-loup Gailly and Mark Adler",)),
    Library("Easing Equations by Robert Penner", BSD_3, CORE, ("Qt-easing.txt",),
            ("Copyright (c) 2001 Robert Penner",)),
    Library("Efficient Binary-Decimal and Decimal-Binary Conversion Routines for IEEE Doubles", BSD_3, CORE,
            ("Qt-double-conversion.txt",), ("Copyright 2006-2012, the V8 project authors",)),
    Library("MD4", "Public Domain", CORE, ("CC0-1.0.txt",),
            (("Written by Alexander Peslyak - better known as Solar Designer <solar@openwall.com> - in 2001, and "
              "placed in the public domain. There's absolutely no warranty."),)),
    Library("MD5", "Public Domain", CORE, ("CC0-1.0.txt",),
            ("Written by Colin Plumb in 1993, no copyright is claimed. Ian Jackson <ian@chiark.greenend.org.uk>.",)),
    Library("PCRE2 - Stack-less Just-In-Time Compiler", BSD_2, CORE, ("Qt-SLJIT.txt",), ("Copyright Zoltan Herczeg",)),
    Library("PCRE2", f"{BSD_3} with PCRE2 binary-like Packages Exception", CORE, ("Qt-PCRE2.txt",),
            ("Copyright (c) 1997-2007 University of Cambridge", "Copyright (c) 2007-2024 Philip Hazel",
             "Copyright (c) 2010-2024 Zoltan Herczeg")),
    Library("Secure Hash Algorithm SHA-1", "Public Domain", CORE, ("Qt-SHA1.txt",),
            ("Copyright (C) Dominik Reichl <dominik.reichl@t-online.de>", "Copyright (C) 2016 The Qt Company Ltd")),
    Library("Secure Hash Algorithm SHA-3 - Keccak", CC0, CORE, ("CC0-1.0.txt",),
            ("Guido Bertoni, Joan Daemen, Michaël Peeters and Gilles Van Assche.",
             "To the extent possible under law, the implementers have waived all copyright",
             "and related or neighboring rights to the source code in this file.")),
    Library("Secure Hash Algorithm SHA-3 - brg_endian", BSD_2, CORE, ("Qt-brg_endian.txt",),
            ("Copyright (c) 1998-2013, Brian Gladman, Worcester, UK. All rights reserved.",)),
    Library("Secure Hash Algorithms SHA-384 and SHA-512", BSD_3, CORE, ("Qt-RFC6234.txt",),
            ("Copyright (c) 2011 IETF Trust and the persons identified as authors of the code.",)),
    Library("SipHash Algorithm", CC0, CORE, ("CC0-1.0.txt",),
            ("Copyright (C) 2012-2014 Jean-Philippe Aumasson",
             "Copyright (C) 2012-2014 Daniel J. Bernstein <djb@cr.yp.to>", "Copyright (C) 2016 Intel Corporation")),
    Library("TinyCBOR", "MIT License", CORE, ("Qt-TinyCBOR.txt",), ("Copyright (C) 2015-2026 Intel Corporation",)),
    Library("Unicode Character Database (UCD)", UNICODE, CORE, ("Unicode-3.0.txt",),
            ("Copyright (C) 1991-2025 Unicode, Inc.",)),
    Library("Unicode Common Locale Data Repository (CLDR)", UNICODE, CORE, ("Unicode-3.0.txt",),
            ("Copyright (C) 2004-2025 Unicode, Inc.",)),
    Library("Adobe Glyph List For New Fonts", BSD_3, GUI, ("Qt-AGLFN.txt",),
            ("Copyright 2002, 2003, 2005, 2006, 2008, 2010, 2015 Adobe Systems",)),
    Library("Anti-aliasing rasterizer from FreeType 2", FTL, GUI, ("Qt-FreeType.txt",),
            ("Copyright 2000-2016 by David Turner, Robert Wilhelm, and Werner Lemberg.",)),
    Library("D3D12 Memory Allocator", MIT, GUI, ("Qt-D3D12MA.txt",),
            ("Copyright (c) 2019-2026 Advanced Micro Devices, Inc. All rights reserved.",)),
    Library("Emoji Segmenter", "Apache License 2.0", GUI, ("Apache-2.0.txt",), ("Copyright 2019 Google LLC",)),
    Library("Freetype 2 - Bitmap Distribution Format (BDF) support", MIT, GUI, ("Qt-FreeType-BDF.txt",),
            ("Copyright (c) 2000 Computing Research Labs, New Mexico State University",
             "Copyright (c) 2001-2014 Francesco Zappa Nardelli")),
    Library("Freetype 2 - Portable Compiled Format (PCF) support", "MIT License and MIT Open Group variant", GUI,
            ("Qt-FreeType-PCF.txt",),
            ("Copyright (c) 2001, 2012 David Turner, Robert Wilhelm, and Werner Lemberg",
             "Copyright (c) 2000-2014 Francesco Zappa Nardelli", "Copyright (c) 1990, 1994, 1998 The Open Group")),
    Library(
        "Freetype 2", FTL, GUI, ("Qt-FreeType.txt",),
        ("Copyright (c) 2007-2014 Adobe Systems Incorporated",
         "Copyright (c) 2004-2026 Albert Chin-A-Young",
         "Copyright (c) 2018-2026 Armin Hasitzka, David Turner, Robert Wilhelm, and Werner Lemberg",
         "Copyright (c) 2000 Computing Research Labs, New Mexico State University",
         "Copyright (c) 1996-2026 David Turner, Robert Wilhelm, Dominik Röttsches, and Werner Lemberg",
         "Copyright (c) 2004-2026 David Turner, Robert Wilhelm, Werner Lemberg and George Williams",
         "Copyright (c) 2022-2026 David Turner, Robert Wilhelm, Werner Lemberg, and Moazin Khatti",
         "Copyright (c) 2008-2026 David Turner, Robert Wilhelm, Werner Lemberg, and suzuki toshiya",
         "Copyright (c) 2003-2026 David Turner, Robert Wilhelm, and Werner Lemberg",
         "Copyright (c) 2005-2026 David Turner",
         "Copyright (c) 2007-2026 Derek Clegg and Michael Toftdal",
         "Copyright (c) 2007 Dmitry Timoshkov for Codeweavers",
         "Copyright (c) 2001-2015 Francesco Zappa Nardelli",
         "Copyright (c) 2005, 2007, 2008, 2013 George Williams",
         "Copyright (c) 2013-2026 Google, Inc. Google Author(s) Behdad Esfahbod and Stuart Gill",
         "Copyright (c) 2013-2022 Google, Inc.",
         "Copyright (c) 2003 Huw D M Davies for Codeweavers",
         "Copyright (c) 2010-2026 Joel Klinghed",
         "Copyright (c) 1996-2026 Just van Rossum, David Turner, Robert Wilhelm, and Werner Lemberg",
         "Copyright (c) 2003-2026 Masatake YAMATO and Redhat K.K.",
         "Copyright (c) 2004-2026 Masatake YAMATO, Redhat K.K, David Turner, Robert Wilhelm, and Werner Lemberg",
         "Copyright (c) 2019-2026 Nikhil Ramakrishnan, David Turner, Robert Wilhelm, and Werner Lemberg",
         "Copyright (c) 2009-2026 Oran Agra and Mickey Gabel",
         "Copyright (c) 2007-2026 Rahul Bhalerao <rahul.bhalerao@redhat.com>",
         "Copyright (c) 2002-2026 Roberto Alameda",
         "Copyright (c) 2015-2026 Werner Lemberg",
         ("Copyright (c) 2004-2026 suzuki toshiya, Masatake YAMATO, Red Hat K.K., David Turner, Robert Wilhelm, and "
          "Werner Lemberg"),
         "Copyright (c) 2019 nyorain",
         ("Copyright (c) 2022-2026 David Turner, Robert Wilhelm, Werner Lemberg, George Williams, and Dominik "
          "Röttsches"),
         "Copyright (C) 2009, 2023  Red Hat, Inc."),
        # The FreeType License's "Redistribution in binary form" clause, then the credit it encourages, with the year
        # of the release Qt bundles (2.15.0, 2026): it also covers the rasterizer above, which is derived from it.
        notice=(f"{APP_NAME} is based in part on the work of the FreeType Team (https://freetype.org).",
                ("Portions of this software are copyright © 2026 The FreeType Project (www.freetype.org). All rights "
                 "reserved.")),
    ),
    Library("HarfBuzz-NG", MIT, GUI, ("Qt-HarfBuzz.txt",),
            ("Copyright © 2010-2022  Google, Inc.",
             "Copyright © 2015-2020  Ebrahim Byagowi",
             "Copyright © 2019,2020  Facebook, Inc.",
             "Copyright © 2012,2015  Mozilla Foundation",
             "Copyright © 2011  Codethink Limited",
             "Copyright © 2008,2010  Nokia Corporation and/or its subsidiary(-ies)",
             "Copyright © 2009  Keith Stribley",
             "Copyright © 2011  Martin Hosken and SIL International",
             "Copyright © 2007  Chris Wilson",
             "Copyright © 2005,2006,2020,2021,2022,2023  Behdad Esfahbod",
             "Copyright © 2004,2007,2008,2009,2010,2013,2021,2022,2023  Red Hat, Inc.",
             "Copyright © 1998-2005  David Turner and Werner Lemberg",
             "Copyright © 2016  Igalia S.L.",
             "Copyright © 2022  Matthias Clasen",
             "Copyright © 2018,2021  Khaled Hosny",
             "Copyright © 2018,2019,2020  Adobe, Inc",
             "Copyright © 2013-2015  Alexei Podtelezhnikov")),
    Library(
        "LibJPEG-turbo", f"Independent JPEG Group License and {BSD_3}", JPEG, ("Qt-libjpeg-turbo.txt", "Qt-IJG.txt"),
        ("Copyright (C) 2009-2026 D. R. Commander",
         "Copyright (C) 1991-1998 Thomas G. Lane",
         "Copyright (C) 2009 Pierre Ossman for Cendio AB",
         "Copyright (C) 1999-2006 MIYASAKA Masaru",
         "Copyright (C) 1999 Ken Murchison",
         "Copyright (C) 2015-2016, 2018, 2022 Matthieu Darbois",
         "Copyright (C) 2018 Matthias Räncker",
         "Copyright (C) 2019-2020 Arm Limited",
         "Copyright (C) 2022 Felix Hanau",
         "Copyright (C) 1997-1998 Thomas G. Lane, Todd Newman",
         "Copyright (C) 2021 Alex Richardson",
         "Copyright (C) 2015, 2020 Google, Inc.",
         "Copyright (C) 2013 Linaro Limited",
         "Copyright (C) 2014 Olle Liljenzin",
         "Copyright (C) 1991-2020 Thomas G. Lane, Guido Vollbeding"),
        # The IJG License's condition (2), "If only executable code is distributed, then the accompanying
        # documentation must state that", which libjpeg-turbo's LICENSE repeats for "your product documentation".
        notice=(f"{APP_NAME} is based in part on the work of the Independent JPEG Group.",),
    ),
    Library("LibPNG", "libpng License and PNG Reference Library version 2", GUI, ("Qt-libpng.txt",),
            ("Copyright (c) 1995-2026 The PNG Reference Library Authors", "Copyright (c) 2000-2026 Cosmin Truta",
             "Copyright (c) 1998-2018 Glenn Randers-Pehrson", "Copyright (c) 1996-1997 Andreas Dilger",
             "Copyright (c) 1995-1996 Guy Eric Schalnat, Group 42, Inc.",
             "Copyright (c) 2000-2017 Simon-Pierre Cadieux", "Copyright (c) 2000-2017 Eric S. Raymond",
             "Copyright (c) 2000-2017 Mans Rullgard", "Copyright (c) 2000-2017 Gilles Vollant",
             "Copyright (c) 2000-2017 James Yu", "Copyright (c) 2000-2017 Mandar Sahastrabuddhe",
             "Copyright (c) 1998-2000 Tom Lane", "Copyright (c) 1998-2000 Willem van Schaik",
             "Copyright (c) 1996-1997 John Bowler", "Copyright (c) 1996-1997 Kevin Bracey",
             "Copyright (c) 1996-1997 Sam Bushell", "Copyright (c) 1996-1997 Magnus Holmgren",
             "Copyright (c) 1996-1997 Greg Roelofs", "Copyright (c) 1996-1997 Tom Tanner",
             "Copyright (c) 1995-1996 Dave Martindale", "Copyright (c) 1995-1996 Paul Schmidt",
             "Copyright (c) 1995-1996 Tim Wegner")),
    Library("MD4C", MIT, GUI, ("Qt-MD4C.txt",), ("Copyright © 2016-2026 Martin Mitáš",)),
    Library("Mipmap generator for D3D12", MIT, GUI, ("Qt-MiniEngine.txt",), ("Copyright (c) 2015 Microsoft",)),
    Library("OpenGL ES 2 Headers", MIT, GUI, ("Qt-OpenGL.txt",), ("Copyright (c) 2013-2014 The Khronos Group Inc.",)),
    Library("OpenGL Headers", MIT, GUI, ("Qt-OpenGL.txt",), ("Copyright (c) 2013-2014 The Khronos Group Inc.",)),
    Library("Smooth Scaling Algorithm", f"{BSD_2} and Imlib2 License", GUI, ("Qt-QImageTransform.txt",),
            ("Copyright (C) 2004, 2005 Daniel M. Duley.", "(C) Carsten Haitzler and various contributors.",
             "(C) Willem Monsuwe <willem@stack.nl>")),
    Library("Vulkan API Registry", "Apache License 2.0 or MIT License", GUI, ("Qt-Vulkan.txt",),
            ("Copyright (c) 2015-2025 The Khronos Group Inc.",)),
    Library("Vulkan Memory Allocator", MIT, GUI, ("Qt-VMA.txt",),
            ("Copyright (c) 2017-2025 Advanced Micro Devices, Inc. All rights reserved.",)),
    Library("WebGradients", MIT, GUI, ("Qt-WebGradients.txt",), ("Copyright (c) 2017 itmeo",)),
    Library("Wintab API", "LCS-Telegraphics License", WINDOWS_PLATFORMS, ("Qt-Wintab.txt",),
            ("Copyright 1991-1998 by LCS/Telegraphics.",)),
    Library("X Server helper", "X11 License and Historical Permission Notice and Disclaimer", GUI,
            ("Qt-XConsortium.txt",),
            ("Copyright (c) 1987, 1988 X Consortium",
             "Copyright 1987, 1988 by Digital Equipment Corporation, Maynard, Massachusetts.")),
    Library("XSVG", "Historical Permission Notice and Disclaimer - sell variant", GUI, ("Qt-XSVG.txt",),
            ("Copyright 2002 USC/Information Sciences Institute",)),
    Library("sRGB color profile icc file", "International Color Consortium License", GUI, ("Qt-ICC.txt",),
            ("Copyright International Color Consortium, 2015",)),
    Library("TIFF Software Distribution (libtiff)", "libtiff License", TIFF, ("Qt-libtiff.txt",),
            ("Copyright (c) 1988-1997 Sam Leffler", "Copyright (c) 1991-1997 Silicon Graphics, Inc.",
             # the compiled sources' own (tif_pixarlog.c, tif_luv.c, tif_fax3.c, tif_lzw.c), under the same license
             "Copyright (c) 1996 Pixar", "Copyright (c) 1997 Greg Ward Larson",
             "Copyright (C) 1990, 1995  Frank D. Cringle.", "Copyright (c) 2022 Even Rouault")),
    Library("TIFF Software Distribution (libtiff) - LZW compression", "University of California, Berkeley license",
            TIFF, ("Qt-libtiff-LZW.txt",), ("Copyright (c) 1985, 1986 The Regents of the University of California.",),
            # "any documentation ... related to such distribution and use acknowledge that the software was developed
            # by the University of California, Berkeley"
            notice=(f"{APP_NAME} includes software developed by the University of California, Berkeley.",)),
    Library("TIFF Software Distribution (libtiff) - hash set", MIT, TIFF, ("Qt-libtiff-hash-set.txt",),
            ("Copyright (c) 2008-2009, Even Rouault <even dot rouault at spatialys.com>",)),
    Library("WebP (libwebp)", BSD_3, ("qwebp.dll",), ("Qt-libwebp.txt",),
            ("Copyright (c) 2010, Google Inc. All rights reserved.",)),
)

LGPL = "GNU Lesser General Public License v3 (LGPL-3.0-only)"
OPENSSL_CRYPTO = ("_internal/libcrypto-3.dll", "_internal/libcrypto-3-x64.dll")  # the one its version is read from
# A version as NOTICES.txt may print it: with the paths in the build folder (PLAIN_NAME), the free-form text from
# outside the repo that reaches NOTICES.txt.
VERSION = re.compile(r"\d+(\.\d+){1,3}")
LGPL_TEXTS = ("LGPL-3.0.txt", "GPL-3.0.txt")
PYSIDE_SOURCE = ("https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v{version}",)
PROGRAMS = (f"{APP_NAME}.exe", CLI_PROGRAM)  # by name: another program in the folder stays unclaimed
QT = "_internal/PySide6/"
# Qt's files by name (WL-129): the ones QT_INSIDE was checked against for the third-party code built into them. Any
# other file in QT_AREA (a Qt module or plugin a new PyInstaller hook brings without a Qt upgrade) stops the packer,
# even one another part's pattern claims, until its module's qt_attribution.json files have been read for it.
QT_FILES = (
    *(f"{QT}Qt6{module}.dll" for module in ("Core", "Gui", "Svg", "Widgets")),
    f"{QT}plugins/iconengines/qsvgicon.dll",
    *(f"{QT}plugins/imageformats/q{name}.dll"
      for name in ("gif", "icns", "ico", "jpeg", "svg", "tga", "tiff", "wbmp", "webp")),
    *(f"{QT}plugins/platforms/q{name}.dll" for name in ("direct2d", "minimal", "offscreen", "windows")),
    f"{QT}plugins/styles/qmodernwindowsstyle.dll",
)
QT_AREA = ("**/Qt6*.dll", f"{QT}plugins/**", f"{QT}qml/**")  # where Qt's modules and plugins go: Qt's files only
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
        "Qt", LGPL, QT_FILES, LGPL_TEXTS,
        ("https://download.qt.io/archive/qt/{series}/{version}/single/",
         "https://code.qt.io/cgit/qt/qt5.git/tag/?h=v{version}"), inside=QT_INSIDE,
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
    # anywhere, not only in PySide6/: a copy in another plugin folder is just as unwanted (WL-128 audit)
    "*/qt6network.dll": "Qt Network (only Qt's TUIO touch plugin links it)",
    "*/plugins/generic/*": "a Qt generic input plugin (TUIO touch would listen on the network)",
    "*/ucrtbase.dll": "an app-local Universal CRT",
    "*/api-ms-win-*.dll": "an app-local Universal CRT",
}
MB = 1024 * 1024
APP_BUDGET_MB = 80  # the folder is 68.9 MB (PySide6 6.12, PyInstaller 6); growing past this needs a look first
# Escapes for a value inside a "…" attribute (quoteattr would switch to '…' and leave a " raw).
ATTRIBUTE = {'"': "&quot;", "'": "&apos;", "\n": "&#10;", "\r": "&#13;", "\t": "&#9;"}
# A path inside the build folder: NOTICES.txt lists every one (WL-126 audit). All of the real build's are ASCII.
PLAIN_NAME = re.compile(r"[ -~]+")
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
        if not PLAIN_NAME.fullmatch(path.relative_to(app).as_posix()):  # !a: the message shows it escaped
            raise SystemExit(f"{str(path)!a} isn't named in plain ASCII, as the build's own files are: "
                             "NOTICES.txt lists it, and a bidi control would show another name than it holds")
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
        if owners != ["qt"] and any(inside.full_match(pattern, case_sensitive=False) for pattern in QT_AREA):
            raise SystemExit(f"{path} sits where Qt's modules and plugins go, but Qt's part claims only the files in "
                             "QT_FILES. If the app needs it (else leave it out in wholagged.spec), first read the "
                             "qt_attribution.json files of the Qt module it comes from for third-party code built "
                             "into it and add that to QT_INSIDE with its texts, then add the file to QT_FILES")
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
    if qt != QT_TEXTS_RELEASE:
        raise SystemExit(f"Qt {qt} is in the build, but the third-party code NOTICES.txt names inside it is Qt "
                         f"{QT_TEXTS_RELEASE}'s: take it again from Qt {qt}'s qt_attribution.json files, then update "
                         "QT_INSIDE, QT_TEXT_SOURCES, VERBATIM and QT_TEXTS_RELEASE")
    return {key: found[key] for key in COMPONENTS}


def wrap(text: str, indent: str = "", hanging: str | None = None) -> list[str]:
    """Lines of NOTICES.txt; never broken at a hyphen ("run-time")."""
    return textwrap.wrap(text, NOTICES_WIDTH, initial_indent=indent, subsequent_indent=indent if hanging is None
                         else hanging, break_on_hyphens=False, break_long_words=False)


def check_inside(files: dict[str, list[str]]) -> None:
    """Each library built into a part names files that ship as that part's: a Qt without one would otherwise keep
    its notice for code the package no longer holds."""
    for key, part in COMPONENTS.items():
        shipped = {PurePosixPath(name).name.lower() for name in files[key]}
        for library in part.inside:
            if gone := [name for name in library.files if name.lower() not in shipped]:
                raise SystemExit(f"{library.name} is built into {', '.join(gone)}, which the build doesn't hold as "
                                 f"{part.name}'s: take it out of {part.name}'s list or fix its files")


def notices(app: Path) -> bytes:
    """NOTICES.txt: the LGPL's prominent notice, then every component with its version, license, source, the
    third-party code built into it and its files."""
    files = attribute(app)
    check_inside(files)
    versions = component_versions(app, files)
    lgpl = [f"{COMPONENTS[key].name} {versions[key]}" for key in ("qt", "pyside6", "shiboken6")]
    lines = [
        f"{APP_NAME} {__version__} for Windows: the parts inside it and their licenses",
        "",
        *wrap(
            f"This program uses {', '.join(lgpl[:-1])} and {lgpl[-1]}, which are covered by the GNU Lesser General "
            "Public License version 3 (LGPL-3.0.txt, which adds to GPL-3.0.txt). Each part below keeps its own "
            "license, and so does the third-party code built into its files; the license texts named are in this "
            "folder. Every program file is listed under the parts it "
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
        if part.inside:
            lines.append("  Third-party code built into its files, each under its own license:")
        for library in part.inside:
            lines += wrap(f"{library.name} (in {', '.join(library.files)})", "    ", "      ")
            lines += wrap(f"License: {library.license}", "      ", " " * len("      License: "))
            lines += wrap(f"License text: {', '.join(library.texts)}", "      ", " " * len("      License text: "))
            lines += [line for text in (*library.copyright, *library.notice)
                      for line in wrap(text, "      ", "        ")]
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
    text = "".join(line + "\r\n" for line in lines)  # CRLF, Windows' own line ends
    if not_text(text):  # what Notepad shows must be what the file holds, whichever part brought a character
        raise SystemExit("NOTICES.txt would hold a control or invisible character: find which part's lines bring it")
    return text.encode("utf-8")  # UTF-8, as copyright lines keep their names' letters (Michaël)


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

"""The app icon (WL-76): the files `packaging/icon/make_icons.py` makes from `packaging/icon/wholagged.svg`.

Read with the standard library only (no Qt: on the Linux runner Qt needs system libraries, WL-92).
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SVG = (ROOT / "packaging" / "icon" / "wholagged.svg").read_text(encoding="utf-8")
ICO = (ROOT / "packaging" / "windows" / "wholagged.ico").read_bytes()
WINDOW_ICONS = ROOT / "src" / "wholagged" / "icons"
STORE = ROOT / "packaging" / "windows" / "msix" / "Assets"
WEB = ROOT / "web" / "public"  # the website's favicons (WL-84)
GUI = (ROOT / "src" / "wholagged" / "gui.py").read_text(encoding="utf-8")
ACCENT = re.search(r'^ACCENT = "(#[0-9a-f]{6})"', GUI, re.MULTILINE)[1]

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_size(data: bytes) -> tuple[int, int]:
    """Width and height of an RGBA PNG (8 bits a channel), from its IHDR chunk."""
    assert data.startswith(PNG_SIGNATURE)
    length, kind, width, height, depth, colour = struct.unpack(">I4sIIBB", data[8:26])
    assert (length, kind, depth, colour) == (13, b"IHDR", 8, 6)  # colour type 6: RGBA
    return width, height


def ico_images() -> dict[int, bytes]:
    reserved, kind, count = struct.unpack("<HHH", ICO[:6])
    assert (reserved, kind) == (0, 1)
    images = {}
    for i in range(count):
        width, height, colours, _, planes, bits, size, offset = struct.unpack("<BBBBHHII", ICO[6 + 16 * i : 22 + 16 * i])
        assert width == height and (colours, planes, bits) == (0, 1, 32)
        assert offset + size <= len(ICO)
        images[width or 256] = ICO[offset : offset + size]
    return images


def bgra(bitmap: bytes, size: int, x: int, y: int) -> tuple[int, int, int, int]:
    """A pixel of a 32-bit icon bitmap (rows bottom-up)."""
    start = 40 + ((size - 1 - y) * size + x) * 4
    return tuple(bitmap[start : start + 4])


def test_ico_has_every_size_windows_asks_an_exe_for():
    assert sorted(ico_images()) == [16, 20, 24, 32, 40, 48, 64, 256]


@pytest.mark.parametrize("size", [16, 20, 24, 32, 40, 48, 64])
def test_ico_small_sizes_are_32_bit_bitmaps_with_alpha(size):
    bitmap = ico_images()[size]
    header = struct.unpack("<IiiHHI", bitmap[:20])
    assert header == (40, size, size * 2, 1, 32, 0)  # BITMAPINFOHEADER, height doubled for the mask, BI_RGB
    mask_stride = (size + 31) // 32 * 4
    assert len(bitmap) == 40 + size * size * 4 + mask_stride * size
    assert bgra(bitmap, size, 0, 0)[3] == 0  # a rounded corner: transparent
    assert bgra(bitmap, size, size // 2, size // 2)[3] == 255  # the middle: opaque

    def masked(x: int, y: int) -> bool:  # the AND mask follows the bitmap, also bottom-up
        start = 40 + size * size * 4 + (size - 1 - y) * mask_stride
        return bool(bitmap[start + x // 8] & (0x80 >> (x % 8)))

    # code that draws by the mask (16-bit colour over RDP, old image lists) sees the corner, not a black square
    assert masked(0, 0) and masked(size - 1, size - 1)
    assert not masked(size // 2, size // 2)


def test_ico_256_is_a_png():
    assert png_size(ico_images()[256]) == (256, 256)


def test_icon_is_the_accent_colour():
    assert f'fill="{ACCENT}"' in SVG
    red, green, blue = (int(ACCENT[i : i + 2], 16) for i in (1, 3, 5))
    # the plate above the "w" in the 48 px bitmap: exactly the window's accent, opaque
    assert bgra(ico_images()[48], 48, 24, 6) == (blue, green, red, 255)


def test_window_icons_are_named_by_their_size():
    # gui.app_icon() reads the size from the name; a file named otherwise would stop the window from opening
    names = sorted(path.name for path in WINDOW_ICONS.iterdir())
    sizes = sorted(int(name.removeprefix("wholagged-").removesuffix(".png")) for name in names)
    assert sizes == [16, 20, 24, 32, 40, 48, 64, 128, 256]  # title bar and taskbar at 100–250 %, and Alt+Tab
    assert names == sorted(f"wholagged-{px}.png" for px in sizes)
    for px in sizes:
        assert png_size((WINDOW_ICONS / f"wholagged-{px}.png").read_bytes()) == (px, px)


STORE_ASSETS = {
    "StoreLogo.scale-100.png": 50,
    "StoreLogo.scale-200.png": 100,
    "Square44x44Logo.scale-100.png": 44,
    "Square44x44Logo.scale-200.png": 88,
    "Square44x44Logo.targetsize-16.png": 16,
    "Square44x44Logo.targetsize-24.png": 24,
    "Square44x44Logo.targetsize-32.png": 32,
    "Square44x44Logo.targetsize-48.png": 48,
    "Square44x44Logo.targetsize-256.png": 256,
    "Square44x44Logo.altform-unplated_targetsize-16.png": 16,
    "Square44x44Logo.altform-unplated_targetsize-24.png": 24,
    "Square44x44Logo.altform-unplated_targetsize-32.png": 32,
    "Square44x44Logo.altform-unplated_targetsize-48.png": 48,
    "Square44x44Logo.altform-unplated_targetsize-256.png": 256,
    "Square150x150Logo.scale-100.png": 150,
    "Square150x150Logo.scale-200.png": 300,
}


def png_chunks(data: bytes) -> list[bytes]:
    """The chunk types of a PNG, in order; fails on anything after IEND."""
    kinds, at = [], len(PNG_SIGNATURE)
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at : at + 8])
        kinds.append(kind)
        at += 12 + length  # length, type, data, CRC
        if kind == b"IEND":
            assert at == len(data), "bytes after IEND"
    return kinds


def all_pngs() -> list[tuple[str, bytes]]:
    files = [*WINDOW_ICONS.glob("*.png"), *STORE.glob("*.png"), WEB / "favicon-32.png"]
    return [(path.name, path.read_bytes()) for path in files] + [("wholagged.ico 256 px", ico_images()[256])]


def test_icon_files_hold_image_data_only():
    # The repo is public and the PNGs ship to every player: no text, XMP or Exif chunk that an image editor could
    # fill with an author's name or a path from their computer (WL-76 audit).
    for name, data in all_pngs():
        kinds = png_chunks(data)
        assert kinds[0] == b"IHDR" and kinds[-1] == b"IEND", name
        assert set(kinds) <= {b"IHDR", b"pHYs", b"IDAT", b"IEND"}, f"{name}: {kinds}"
    for marker in ("<metadata", "sodipodi:", "inkscape:", "<image", "href", "<text"):
        assert marker not in SVG  # a re-save from an editor adds these; the source stays a hand-written SVG


def test_msix_logos_have_the_size_their_name_says():
    assert sorted(path.name for path in STORE.iterdir()) == sorted(STORE_ASSETS)
    for name, px in STORE_ASSETS.items():
        assert png_size((STORE / name).read_bytes()) == (px, px), name


def test_every_file_comes_from_one_run_of_the_generator():
    # The same SVG at the same size gives the same bytes, so a hand-edited file or a partial run shows up here.
    window = {px: (WINDOW_ICONS / f"wholagged-{px}.png").read_bytes() for px in (16, 24, 32, 48, 256)}
    assert ico_images()[256] == window[256]
    for px, data in window.items():
        assert (STORE / f"Square44x44Logo.targetsize-{px}.png").read_bytes() == data
        assert (STORE / f"Square44x44Logo.altform-unplated_targetsize-{px}.png").read_bytes() == data


def test_the_website_favicons_are_the_app_icon():
    """The SVG is the source itself; the PNG is the window's 32 px icon, from the same run."""
    assert (WEB / "favicon.svg").read_text(encoding="utf-8") == SVG
    assert (WEB / "favicon-32.png").read_bytes() == (WINDOW_ICONS / "wholagged-32.png").read_bytes()

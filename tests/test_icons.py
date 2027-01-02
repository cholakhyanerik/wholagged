"""The app icon (WL-76): the files `packaging/icon/make_icons.py` makes from `packaging/icon/wholagged.svg`.

Read with the standard library only (no Qt: on the Linux runner Qt needs system libraries, WL-92).
"""

from __future__ import annotations

import itertools
import math
import re
import struct
import zlib
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SVG = (ROOT / "packaging" / "icon" / "wholagged.svg").read_text(encoding="utf-8")
ICO = (ROOT / "packaging" / "windows" / "wholagged.ico").read_bytes()
WINDOW_ICONS = ROOT / "src" / "wholagged" / "icons"
STORE = ROOT / "packaging" / "windows" / "msix" / "Assets"
WEB = ROOT / "web" / "public"  # the website's favicons (WL-84)
LISTING = ROOT / "packaging" / "store"
TILE = LISTING / "AppTileIcon-300.png"  # the Store listing's app tile icon (WL-121)
# The listing's poster and box art (WL-131): width, height, and the pixels the icon's own square takes in the middle
ART = {"PosterArt-1440x2160.png": (1440, 2160, 1080), "BoxArt-2160x2160.png": (2160, 2160, 1440),
       "HeroArt-3840x2160.png": (3840, 2160, 1440)}  # the 16:9 hero art (WL-174)
GUI = (ROOT / "src" / "wholagged" / "gui.py").read_text(encoding="utf-8")
BACKGROUND = re.search(r'^BG = "(#[0-9a-f]{6})"', GUI, flags=re.MULTILINE)[1]
# The plate's colour goes from the first at its top edge to the second at its bottom edge: the main button's orange (WL-174)
PLATE = ("#ff7a4d", "#e5482f")
# The glows of the window's background as the design has them (gui.md), compared with gui.py and with the hero art: centre (share of
# the width and height), radii in px of a 1200 px wide window, colour, opacity in the centre
GLOWS = ((0.06, -0.08, 760, 520, "#7a1a3e", 0.55), (1.04, -0.04, 620, 460, "#3b1a63", 0.45), (1.02, 1.08, 760, 560, "#e5482f", 0.2))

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


def test_the_icon_is_the_main_buttons_orange():
    """One orange for the icon, the window's main button and the chosen language: a new one changes all of them."""
    assert re.findall(r'stop-color="(#[0-9a-f]{6})"', SVG) == [*PLATE]
    button = re.search(r"^QPushButton#primary \{\{\n\s*background: \{_vertical\((.+?)\)\};", GUI, flags=re.MULTILINE)
    chosen = re.search(r"^QPushButton#lang:checked \{\{ background: \{_vertical\((.+?)\)\};", GUI, flags=re.MULTILINE)
    assert button[1] == chosen[1] == ", ".join(f'"{colour}"' for colour in PLATE)
    # the plate above and below the "w" in the 48 px bitmap: lighter at the top, opaque
    above, below = bgra(ico_images()[48], 48, 24, 6), bgra(ico_images()[48], 48, 24, 41)
    assert above[3] == below[3] == 255
    assert all(top > bottom for top, bottom in zip(above[:3], below[:3], strict=True))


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
    files = [*WINDOW_ICONS.glob("*.png"), *STORE.glob("*.png"), WEB / "favicon-32.png", *LISTING.glob("*.png")]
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


def png_rgba(data: bytes) -> list[bytes]:
    """The rows of a non-interlaced 8-bit RGBA PNG, R, G, B, A a pixel, with the PNG row filters undone."""
    width, height = png_size(data)
    assert data[28] == 0, "interlaced"  # IHDR: compression, filter method, then interlace
    idat, at = b"", len(PNG_SIGNATURE)
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at : at + 8])
        if kind == b"IDAT":
            idat += data[at + 8 : at + 8 + length]
        at += 12 + length
    stride, rows = width * 4, []
    low, high = (int.from_bytes(bytes([bits]) * stride) for bits in (0x7F, 0x80))
    expected = height * (stride + 1)  # each row: its filter byte, then the pixels
    inflate = zlib.decompressobj()
    raw = inflate.decompress(idat, expected)  # never more than the image can hold
    assert len(raw) == expected and inflate.eof and not inflate.unconsumed_tail, "the image data has another size"
    previous = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1 : start + 1 + stride])
        assert kind <= 4, f"row {y}: filter {kind}"
        if kind == 1:  # each byte plus the one a pixel to its left: a running sum per channel
            for channel in range(4):
                line[channel::4] = bytes(total & 0xFF for total in itertools.accumulate(line[channel::4]))
        elif kind == 2:  # each byte plus the one above it: the whole row in one addition, no carry between bytes
            ours, above = int.from_bytes(line), int.from_bytes(previous)
            line = bytearray((((ours & low) + (above & low)) ^ ((ours ^ above) & high)).to_bytes(stride))
        for i in range(stride if kind >= 3 else 0):
            left = line[i - 4] if i >= 4 else 0
            up = previous[i]
            corner = previous[i - 4] if i >= 4 else 0
            if kind == 3:
                line[i] = (line[i] + (left + up) // 2) & 0xFF
            else:  # 4: Paeth; ties go to left, then up, then the corner
                guess = left + up - corner
                near = min((abs(guess - left), 0, left), (abs(guess - up), 1, up), (abs(guess - corner), 2, corner))
                line[i] = (line[i] + near[2]) & 0xFF
        rows.append(bytes(line))
        previous = line
    return rows


def test_the_store_tile_icon_is_300_px():
    # Partner Center's 1:1 app tile icon: 300 x 300
    assert png_size(TILE.read_bytes()) == (300, 300)


def _number(element: str, name: str) -> float:
    return float(re.search(rf'<{element}\b[^>]*\s{name}="(\d+)"', SVG)[1])


def _opaque(colour: str) -> tuple[int, ...]:
    return (*(int(colour[i : i + 2], 16) for i in (1, 3, 5)), 255)


def _near(pixel: tuple[int, ...], want: tuple[float, ...]) -> bool:
    """The same colour, give or take the rounding of Qt's gradients."""
    return all(abs(ours - theirs) <= 2 for ours, theirs in zip(pixel, want, strict=True))


def _plate_colour(y: float) -> tuple[float, ...]:
    """The plate's colour at a height of the view box, from the SVG's own gradient (straight down, two stops)."""
    x1, top, x2, bottom = (_number("linearGradient", name) for name in ("x1", "y1", "x2", "y2"))
    assert x1 == x2 and 'gradientUnits="userSpaceOnUse"' in SVG and re.findall(r'offset="(.+?)"', SVG) == ["0", "1"]
    share = min(1.0, max(0.0, (y - top) / (bottom - top)))
    first, last = (_opaque(colour) for colour in re.findall(r'stop-color="(#[0-9a-f]{6})"', SVG))
    return tuple(a + (b - a) * share for a, b in zip(first, last, strict=True))


def _backdrop(width: int, height: int) -> Callable[[int, int], tuple[float, ...]]:
    """The window's background with its glows, for a picture of this size: the colour of a pixel."""
    scale = width / 1200
    glows = [(x * width, y * height, rx * scale, ry * scale, _opaque(colour), alpha) for x, y, rx, ry, colour, alpha in GLOWS]

    def colour(column: int, row: int) -> tuple[float, ...]:
        seen: tuple[float, ...] = _opaque(BACKGROUND)
        for x, y, rx, ry, glow, alpha in glows:
            away = math.hypot((column + 0.5 - x) / rx, (row + 0.5 - y) / ry)
            share = alpha * max(0.0, 1 - away / 0.7)  # gone at 70 % of the radius
            seen = tuple(under + (over - under) * share for under, over in zip(seen, glow, strict=True))
        return seen

    return colour


def _shape_check(rows: list[bytes], inner: int | None = None,
                 background: Callable[[int, int], tuple[float, ...]] | None = None, step: int = 1) -> Counter[str]:
    """An icon's pixels against the SVG's own geometry: rendered over the whole image, or over a square of `inner`
    pixels in its middle, on nothing or on a `background` (a pixel's column and row → its colour). Every pixel, or one in
    `step` both ways.

    The plate is a rounded square and the "w" a polyline with round caps and joins, so the distance from a pixel's
    centre to each is plain geometry: a pixel well inside the stroke must be the stroke colour, one well inside the
    plate the gradient's colour at its height, and one outside both the background or fully transparent. Pixels within
    one image pixel of an edge are skipped (anti-aliasing). Returns how many pixels of each kind were checked; fails at
    the first wrong one.
    """
    view = float(re.search(r'viewBox="0 0 (\d+) \1"', SVG)[1])
    left, top, width, height, radius = (_number("rect", name) for name in ("x", "y", "width", "height", "rx"))
    points = [tuple(map(float, pair.split(","))) for pair in re.search(r'points="([^"]+)"', SVG)[1].split()]
    half_stroke = _number("polyline", "stroke-width") / 2
    stroke = _opaque(re.search(r'stroke="(#[0-9a-f]{6})"', SVG)[1])
    centre_x, centre_y = left + width / 2, top + height / 2
    segments = [(x1, y1, x2 - x1, y2 - y1, (x2 - x1) ** 2 + (y2 - y1) ** 2) for (x1, y1), (x2, y2) in itertools.pairwise(points)]
    columns = len(rows[0]) // 4
    inner = inner or len(rows)
    margin_x, margin_y = (columns - inner) // 2, (len(rows) - inner) // 2  # whole pixels, as the generator places it
    scale = inner / view
    edge = 1 / scale  # one image pixel, in the view box's units
    checked = Counter()
    for row in range(step // 2, len(rows), step):
        line, y = rows[row], (row - margin_y + 0.5) / scale
        plate_colour = _plate_colour(y)
        for column in range(step // 2, columns, step):
            x = (column - margin_x + 0.5) / scale
            # signed distance to the rounded square: negative inside
            dx, dy = abs(x - centre_x) - (width / 2 - radius), abs(y - centre_y) - (height / 2 - radius)
            plate = math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - radius
            # distance to the polyline's centre line
            to_line = math.inf
            for x1, y1, sx, sy, length2 in segments:
                t = min(1.0, max(0.0, ((x - x1) * sx + (y - y1) * sy) / length2))
                to_line = min(to_line, math.hypot(x - x1 - t * sx, y - y1 - t * sy))
            if abs(plate) < edge or abs(to_line - half_stroke) < edge:
                continue
            kind = "stroke" if to_line < half_stroke else "plate" if plate < 0 else "outside"
            pixel = tuple(line[column * 4 : column * 4 + 4])
            if kind == "stroke":
                right = pixel == stroke
            elif kind == "plate":
                right = _near(pixel, plate_colour)
            else:
                right = _near(pixel, background(column, row)) if background else pixel[3] == 0
            assert right, f"({column}, {row}) is {pixel}: {kind}"
            checked[kind] += 1
    return checked


def test_the_store_tile_icon_is_the_svg_as_it_is_now():
    """No other file is the icon at 300 px over the whole image, so its pixels are checked against the SVG's
    geometry: a changed colour, corner radius, stroke width or point without a new generator run fails here."""
    checked = _shape_check(png_rgba(TILE.read_bytes()))
    assert min(checked["stroke"], checked["plate"], checked["outside"]) > 1000  # every part of the icon is seen


@pytest.mark.parametrize("name", sorted(name for name in STORE_ASSETS if "targetsize" not in name))
def test_the_start_tile_and_the_logos_are_the_svg_as_it_is_now(name):
    """No window icon has these sizes, so no equal bytes vouch for them. Windows 10's medium tile keeps a margin."""
    px = STORE_ASSETS[name]
    inner = round(px * 0.66) if name.startswith("Square150x150") else px
    checked = _shape_check(png_rgba((STORE / name).read_bytes()), inner)
    assert min(checked["stroke"], checked["plate"], checked["outside"]) > 50


def test_the_glows_are_the_windows():
    """`gui.draw_glows()` paints the window and the hero art. A change there fails here, and then the hero art's own test until
    make_icons.py has run again."""
    colours = dict(re.findall(r'^(GLOW_\w+) = "(#[0-9a-f]{6})"', GUI, flags=re.MULTILINE))
    body = GUI.split("def draw_glows(", 1)[1].split("\n\n\n", 1)[0]
    drawn = re.findall(r"_draw_glow\(p, QPointF\((\S+) \* w, (\S+) \* h\), (\d+), (\d+), (\w+), (\S+)\)", body)
    assert body.count("_draw_glow(") == len(drawn)
    assert [(float(x), float(y), int(rx), int(ry), colours[name], float(alpha)) for x, y, rx, ry, name, alpha in drawn] == [*GLOWS]


@pytest.mark.parametrize("name", ART)
def test_the_store_art_is_the_svg_on_the_windows_background(name):
    """Poster, box and hero art: the size Partner Center takes, the icon in the middle, nothing else on the window's own
    background (the Store adds the name). One pixel in 7 both ways, as all of them would take about 20 s: still
    enough to see the icon move by a pixel. The hero art is twice as wide, and one in 13 is enough there."""
    width, height, inner = ART[name]
    data = (LISTING / name).read_bytes()
    assert png_size(data) == (width, height)
    hero = name.startswith("HeroArt")
    background = _backdrop(width, height) if hero else lambda column, row: _opaque(BACKGROUND)
    checked = _shape_check(png_rgba(data), inner, background, step=13 if hero else 7)
    assert min(checked["stroke"], checked["plate"], checked["outside"]) > 1000


@pytest.mark.parametrize("name", ART)
def test_the_store_arts_w_ends_above_the_bottom_third(name):
    # Microsoft Learn: the Store may lay text over the bottom third, so no key imagery there
    _, height, inner = ART[name]
    view = float(re.search(r'viewBox="0 0 (\d+) \1"', SVG)[1])
    lowest = max(float(pair.split(",")[1]) for pair in re.search(r'points="([^"]+)"', SVG)[1].split())
    bottom = (height - inner) / 2 + (lowest + _number("polyline", "stroke-width") / 2) * inner / view
    assert bottom < height * 2 / 3


@pytest.mark.parametrize("px", [16, 20, 24, 32, 40, 48, 64, 128, 256])
def test_the_window_icons_are_the_svg_as_it_is_now(px):
    # The 256 px one is also the .ico's and the MSIX's 256 px image (same bytes), so this ties that chain to the SVG.
    assert sum(_shape_check(png_rgba((WINDOW_ICONS / f"wholagged-{px}.png").read_bytes())).values()) > 0


@pytest.mark.parametrize("px", [16, 20, 24, 32, 40, 48, 64])
def test_the_png_reader_gives_the_pixels_the_ico_bitmap_holds(px):
    """The reader above against a format without filters or compression: the window's PNGs and the .ico's bitmaps
    come from the same rendering, so their pixels are equal (BGRA bottom-up in the bitmap)."""
    rows = png_rgba((WINDOW_ICONS / f"wholagged-{px}.png").read_bytes())
    bitmap = ico_images()[px]
    for y in range(px):
        for x in range(px):
            blue, green, red, alpha = bgra(bitmap, px, x, y)
            assert tuple(rows[y][x * 4 : x * 4 + 4]) == (red, green, blue, alpha), (x, y)

"""Makes every icon file from `wholagged.svg` (WL-76). Run it after changing the SVG, from the repo root:

    uv run python packaging/icon/make_icons.py

It writes, and commits nothing itself:
- `src/wholagged/icons/wholagged-<px>.png`: the window's and the taskbar's icon (`gui.app_icon()`);
- `packaging/windows/wholagged.ico`: the icon of both programs of the Windows build (`wholagged.spec`);
- `packaging/windows/msix/Assets/`: the MSIX logos for the Start menu, the taskbar and the Store (WL-82);
- `packaging/store/`: the Store listing's logos, `AppTileIcon-300.png` (WL-121), `PosterArt-1440x2160.png` and
  `BoxArt-2160x2160.png` (WL-131), and its wide picture `HeroArt-3840x2160.png` (WL-174), which `submit.py` sends with a
  release;
- `web/public/favicon.svg` (a copy of the source) and `favicon-32.png`: the website's icon (WL-84).

The same SVG always gives the same bytes, so running it again without a change leaves git clean.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from wholagged import gui

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name("wholagged.svg")

WINDOW = ROOT / "src" / "wholagged" / "icons"
# 100 % to 250 % scaling of the title bar (16 px at 100 %) and the taskbar (24 px), and the Alt+Tab view.
WINDOW_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

ICO = ROOT / "packaging" / "windows" / "wholagged.ico"
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 256)  # the sizes Explorer and the taskbar ask an exe for

STORE = ROOT / "packaging" / "windows" / "msix" / "Assets"
# Named with MRT qualifiers (scale-, targetsize-), so the MSIX needs a resources.pri (makepri, WL-82).
# Each name: (pixels, the share of the image the icon fills). Windows 10's medium tile gets a margin.
STORE_ASSETS = {
    "StoreLogo.scale-100.png": (50, 1.0),
    "StoreLogo.scale-200.png": (100, 1.0),
    "Square44x44Logo.scale-100.png": (44, 1.0),
    "Square44x44Logo.scale-200.png": (88, 1.0),
    **{f"Square44x44Logo.targetsize-{px}.png": (px, 1.0) for px in (16, 24, 32, 48, 256)},
    # The taskbar, title bar and app list take these; without them Windows 10 puts the icon on a padded backplate.
    # The icon has its own plate, so they are the same images.
    **{f"Square44x44Logo.altform-unplated_targetsize-{px}.png": (px, 1.0) for px in (16, 24, 32, 48, 256)},
    "Square150x150Logo.scale-100.png": (150, 0.66),
    "Square150x150Logo.scale-200.png": (300, 0.66),
}

# The Store listing's 1:1 app tile icon (WL-121): Partner Center shows it on Store pages in place of the package's
# StoreLogo, so it fills the image the same way (the plate has its own margin). Not packed: submit.py sends it.
LISTING = ROOT / "packaging" / "store"
STORE_TILE = LISTING / "AppTileIcon-300.png"
STORE_TILE_SIZE = 300
# The listing's poster and box art (WL-131): the icon in the middle of the window's background, no text. Each name:
# (width, height, the share of the width the icon fills). The Store may lay text over the bottom third, so the "w" ends
# above it.
STORE_ART = {
    "PosterArt-1440x2160.png": (1440, 2160, 3 / 4),
    "BoxArt-2160x2160.png": (2160, 2160, 2 / 3),
}
# The 16:9 hero art (WL-174), the wide picture at the top of the Store's page: the same with the window's glows, as if the
# window were this wide. The icon is as big as on the box art; the Store may cut the sides off.
STORE_HERO = "HeroArt-3840x2160.png"
HERO_SIZE, HERO_SHARE, HERO_WINDOW_WIDTH = (3840, 2160), 3 / 8, 1200
ART_BACKGROUND = QColor(gui.BG)

WEB = ROOT / "web" / "public"
# The website's favicon: the SVG itself, and a PNG for browsers without SVG icons.
WEB_SVG = WEB / "favicon.svg"
WEB_PNG = WEB / "favicon-32.png"


def render(svg: QSvgRenderer, width: int, share: float = 1.0, height: int | None = None,
           background: QColor | Qt.GlobalColor = Qt.GlobalColor.transparent) -> QImage:
    """The icon in the middle of an image (a square without `height`), over `share` of its width."""
    height = height or width
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(background)
    painter = QPainter(image)
    draw_icon(painter, svg, width, height, share)
    painter.end()
    return image


def draw_icon(painter: QPainter, svg: QSvgRenderer, width: int, height: int, share: float) -> None:
    inner = round(width * share)
    left, top = (width - inner) // 2, (height - inner) // 2  # whole pixels: a half-pixel offset blurs every edge
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    svg.render(painter, QRectF(left, top, inner, inner))


def hero_art(svg: QSvgRenderer) -> QImage:
    width, height = HERO_SIZE
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(ART_BACKGROUND)
    scale = width / HERO_WINDOW_WIDTH
    painter = QPainter(image)
    painter.save()
    painter.scale(scale, scale)
    gui.draw_glows(painter, width / scale, height / scale)
    painter.restore()
    draw_icon(painter, svg, width, height, HERO_SHARE)
    painter.end()
    return image


def png(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    # Quality 0 is the strongest compression (it is lossless). PySide6's stub wants bytes for the format, Qt takes a str.
    if not image.save(buffer, "PNG", 0):  # ty: ignore[no-matching-overload]
        raise SystemExit("Qt could not write a PNG")
    buffer.close()
    return bytes(data.data())


def dib(image: QImage) -> bytes:
    """An icon image the classic way: a 32-bit bottom-up bitmap with straight alpha, then its AND mask."""
    image = image.convertToFormat(QImage.Format.Format_ARGB32)  # straight alpha; B, G, R, A in memory
    size, stride = image.width(), image.bytesPerLine()
    pixels = bytes(image.constBits())
    bottom_up = [pixels[y * stride : y * stride + size * 4] for y in reversed(range(size))]
    rows = b"".join(bottom_up)
    # The AND mask: 1 bit a pixel, set where it is fully transparent, rows padded to 4 bytes. Windows draws by the
    # alpha; the mask is for code that still draws by it (16-bit colour over RDP, old image lists).
    mask_stride = (size + 31) // 32 * 4
    and_mask = bytearray(mask_stride * size)
    for row, line in enumerate(bottom_up):
        for x in range(size):
            if line[x * 4 + 3] == 0:
                and_mask[row * mask_stride + x // 8] |= 0x80 >> (x % 8)
    mask = bytes(and_mask)
    # BITMAPINFOHEADER: the height counts the bitmap and the mask together.
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(rows) + len(mask), 0, 0, 0, 0)
    return header + rows + mask


def ico(images: list[QImage]) -> bytes:
    """An .ico with one image a size: PNG for 256 px (as Windows' own icons have it), bitmaps below it."""
    blobs = [png(image) if image.width() >= 256 else dib(image) for image in images]
    offset = 6 + 16 * len(images)
    entries = []
    for image, blob in zip(images, blobs, strict=True):
        side = image.width() % 256  # 0 means 256
        entries.append(struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(blob), offset))
        offset += len(blob)
    return struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries) + b"".join(blobs)


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"{path.relative_to(ROOT).as_posix()}  {len(data)} bytes")


def main() -> int:
    if sys.byteorder != "little":  # dib() relies on Qt's ARGB32 being B, G, R, A in memory
        raise SystemExit("make_icons.py needs a little-endian machine")
    _app = QGuiApplication([sys.argv[0], "-platform", "offscreen"])  # kept in a name: Qt needs it alive
    svg = QSvgRenderer(str(SOURCE))
    if not svg.isValid():
        raise SystemExit(f"Qt could not read {SOURCE}")

    for stale in [*WINDOW.glob("*.png"), *STORE.glob("*.png")]:  # a size that was dropped must not linger
        stale.unlink()
    for px in WINDOW_SIZES:
        write(WINDOW / f"wholagged-{px}.png", png(render(svg, px)))
    write(ICO, ico([render(svg, px) for px in ICO_SIZES]))
    for name, (px, share) in STORE_ASSETS.items():
        write(STORE / name, png(render(svg, px, share)))
    write(STORE_TILE, png(render(svg, STORE_TILE_SIZE)))
    for name, (width, height, share) in STORE_ART.items():
        write(LISTING / name, png(render(svg, width, share, height, ART_BACKGROUND)))
    write(LISTING / STORE_HERO, png(hero_art(svg)))
    write(WEB_SVG, SOURCE.read_bytes())
    write(WEB_PNG, png(render(svg, 32)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The Microsoft Store listing (WL-119): `packaging/store/<language>.md`, one per language the MSIX manifest declares,
pasted into Partner Center field by field. Checked offline against Partner Center's limits and the Store policies."""

from __future__ import annotations

import importlib
import importlib.util
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import wholagged
from wholagged.checks import CHECKS

ROOT = Path(__file__).parents[1]
STORE = ROOT / "packaging" / "store"
MANIFEST = ROOT / "packaging" / "windows" / "msix" / "AppxManifest.xml"
LICENSE = ROOT / "LICENSE"
SCREENSHOTS = STORE / "screenshots"

# Partner Center's Store listing fields, in the order of its page; each file has them in this order.
FIELDS = (
    "Description",
    "What's new in this version",  # sent by store.yml's job submit with every release (WL-134)
    "Short description",
    "Product features",
    "Screenshot captions",
    "Search terms",
    "Copyright and trademark info",
    "Additional license terms",
)
DESCRIPTION_MAX = 10_000
WHATS_NEW_MAX = 1500
SHORT_DESCRIPTION_SHOWN = 270  # the field takes 1000, but some Store views cut it at 270
FEATURES_MAX, FEATURE_MAX = 20, 200
# Store policy 10.1.3 allows seven terms; the per-term and word limits are Partner Center's older documented ones,
# kept because they are the stricter reading.
SEARCH_TERMS_MAX, SEARCH_TERM_MAX, SEARCH_WORDS_MAX = 7, 30, 21
COPYRIGHT_MAX = 200
# Desktop screenshots: PNG, 1366 x 768 or larger, at most 10 per language and 50 MB each, captions of 200 characters.
SCREENSHOT_MIN = (1366, 768)
SCREENSHOTS_MAX, SCREENSHOT_BYTES_MAX, CAPTION_MAX = 10, 50_000_000, 200
LICENSE_TERMS_MAX = 10_000
BULLET = "• "
# Store policy 10.1.3: search terms name no other product (unless it is ours) and no price, in any of the scripts.
OTHER_PRODUCTS = re.compile(
    r"dota|steam|valve|counter-strike|\bcs\W?(?:2|go)\b|deadlock|windows"
    r"|\bдот[аеуы]|\bстим(?!ул)|\bвалв|\bкс\s?(?:2|го)\b"  # not a bare "кс": it starts ordinary words
    r"|դոտա|ստիմ|վալվ",
    re.IGNORECASE,
)
# Whole English words ("freeze" is fine), Russian and Armenian stems, currency signs.
PRICE_WORDS = re.compile(
    r"\b(?:free|price|cheap|sale|discount)\b"
    r"|\bбесплат|\bцен[аеуыо]?\b|\bскидк|\bдеш[её]в|\bруб"  # "цена", not "центр"
    r"|անվճար|\bգին|զեղչ|էժան|դրամ"
    r"|[$€£₽֏]",
    re.IGNORECASE,
)
# Partner Center takes plain text: no URL (the description rules say so), no HTML and no Markdown.
NOT_PLAIN = re.compile(
    r"://|www\.|<[a-z/!]|[*_`]|\[[^]]*\]\("
    r"|\b[\w-]+\.[^\W\d_]{2,}\b"  # a domain (steamstat.us, discord.gg) or a file name
    r"|^(?:#{1,6} |[-+] )",  # a Markdown heading or list (the description's own bullets are "• ")
    re.IGNORECASE | re.MULTILINE,
)


def _languages() -> list[str]:
    root = ET.parse(MANIFEST).getroot()  # noqa: S314 - our own template
    return [r.get("Language") for r in root.iter("{http://schemas.microsoft.com/appx/manifest/foundation/windows10}Resource")]


LANGUAGES = _languages()


def _fields(language: str) -> dict[str, str]:
    """Each `## Field` heading and the one ```text block under it (the text to paste)."""
    text = (STORE / f"{language}.md").read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)\n", text, flags=re.MULTILINE)
    fields = {}
    for heading, body in zip(parts[1::2], parts[2::2], strict=True):
        blocks = re.findall(r"^```text\n(.*?)\n```$", body, flags=re.MULTILINE | re.DOTALL)
        assert len(blocks) == 1, f"{language}.md: '{heading}' needs exactly one text block"
        fields[heading] = blocks[0]
    return fields


def _lines(text: str) -> list[str]:
    return text.split("\n")


def _messages(language: str) -> dict[str, str]:
    return importlib.import_module(f"wholagged.locales.{language.split('-')[0]}").MESSAGES


def _shape(description: str) -> list[str]:
    """The description's layout: a bullet, a blank line or a plain line, line by line."""
    return ["bullet" if line.startswith(BULLET) else "blank" if not line else "text" for line in _lines(description)]


def test_one_listing_for_each_language_of_the_package():
    """Partner Center asks for a listing in every language the package declares, and only those."""
    assert LANGUAGES == ["en-us", "hy-am", "ru-ru"]
    assert sorted(path.stem for path in STORE.glob("*.md")) == sorted(LANGUAGES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_listing_has_partner_centers_fields_in_order(language):
    assert tuple(_fields(language)) == FIELDS


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_texts_fit_partner_centers_limits(language):
    fields = _fields(language)
    assert 0 < len(fields["Description"]) <= DESCRIPTION_MAX
    assert 0 < len(fields["What's new in this version"]) <= WHATS_NEW_MAX
    assert 0 < len(fields["Short description"]) <= SHORT_DESCRIPTION_SHOWN
    assert "\n" not in fields["Short description"]
    features = _lines(fields["Product features"])
    assert 0 < len(features) <= FEATURES_MAX
    for feature in features:
        assert 0 < len(feature) <= FEATURE_MAX, feature
        assert feature == feature.strip() and not feature.startswith(("•", "-", "*")), feature  # the Store adds bullets
    terms = _lines(fields["Search terms"])
    assert 0 < len(terms) <= SEARCH_TERMS_MAX
    assert all(0 < len(term) <= SEARCH_TERM_MAX and term == term.strip() for term in terms), terms
    assert sum(len(term.split()) for term in terms) <= SEARCH_WORDS_MAX
    assert len({term.casefold() for term in terms}) == len(terms)
    assert 0 < len(fields["Copyright and trademark info"]) <= COPYRIGHT_MAX
    assert 0 < len(fields["Additional license terms"]) <= LICENSE_TERMS_MAX


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_texts_are_plain_text_without_links(language):
    fields = _fields(language)
    assert "What's new in this version" in fields  # sent without a person reading it first (WL-134)
    for field, text in fields.items():
        assert not NOT_PLAIN.search(text), f"{language}.md, {field}: {NOT_PLAIN.search(text).group()!r}"
        assert text == text.strip() and all(line == line.rstrip() for line in _lines(text)), field


@pytest.mark.parametrize("language", LANGUAGES)
def test_search_terms_name_no_other_product_and_no_price(language):
    for term in _lines(_fields(language)["Search terms"]):
        assert not OTHER_PRODUCTS.search(term) and not PRICE_WORDS.search(term), term


@pytest.mark.parametrize("term", ["Dota 2 lag", "дота лаги", "доту", "стим не работает", "դոտա 2", "ստիմ",
                                  "csgo", "cs:go", "CS2 ping", "кс 2", "Windows ping"])
def test_other_products_are_caught_in_every_script(term):
    assert OTHER_PRODUCTS.search(term)


@pytest.mark.parametrize("term", ["free ping test", "бесплатно", "цена", "дешёвый", "100 руб", "անվճար", "էժան", "$5"])
def test_prices_are_caught_in_every_script(term):
    assert PRICE_WORDS.search(term)


@pytest.mark.parametrize("term", ["game freeze", "дата-центр", "стимул", "команда", "թիմ", "ping test"])
def test_ordinary_words_pass(term):
    assert not OTHER_PRODUCTS.search(term) and not PRICE_WORDS.search(term)


@pytest.mark.parametrize("text", ["see discord.gg/x", "steamstat.us", "https://x", "<b>x</b>", "**x**", "*x*", "_x_",
                                  "`x`", "[x](y)", "# Title", "- item"])
def test_links_and_markup_are_caught(text):
    assert NOT_PLAIN.search(text)


@pytest.mark.parametrize("text", ["License 1.0.0", "Wi-Fi", "Տնային ցանց. ping", "т. е. пинг", "• bullet", "10–20"])
def test_plain_text_passes(text):
    assert not NOT_PLAIN.search(text)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_description_has_a_line_for_every_check(language):
    """The first bullet list walks through the checks: a new check needs its line in every language."""
    shape = _shape(_fields(language)["Description"])
    assert "bullet" in shape, language
    first = shape.index("bullet")
    end = shape.index("blank", first) if "blank" in shape[first:] else len(shape)
    assert shape[first:end] == ["bullet"] * len(CHECKS)


def test_the_translations_keep_the_english_layout():
    """The same paragraphs, bullets and features in every language, so no line is lost in translation."""
    english = _fields("en-us")
    for language in LANGUAGES:
        fields = _fields(language)
        assert _shape(fields["Description"]) == _shape(english["Description"]), language
        assert len(_lines(fields["Product features"])) == len(_lines(english["Product features"])), language


# The screenshots (WL-120): packaging/store/make_screenshots.py, loaded without Qt (it imports the window lazily).
_shots_spec = importlib.util.spec_from_file_location("make_screenshots", STORE / "make_screenshots.py")
shots = importlib.util.module_from_spec(_shots_spec)
_shots_spec.loader.exec_module(shots)


def _png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR", path.name
    return struct.unpack(">II", head[16:24])


def test_the_script_makes_screenshots_for_every_listing_language():
    assert sorted(shots.LANGUAGES) == sorted(LANGUAGES)
    assert set(shots.LANGUAGES.values()) <= set(wholagged.i18n.LANGUAGES)
    assert sorted(p.name for p in SCREENSHOTS.iterdir()) == sorted(LANGUAGES)  # no folder left from a renamed one
    assert 1 <= len(shots.file_names()) <= SCREENSHOTS_MAX


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_listing_has_its_screenshots_in_partner_centers_size(language):
    folder = SCREENSHOTS / language
    expected = [*shots.file_names(), *map(shots.texts_file, shots.file_names())]  # each image and its texts
    assert sorted(p.name for p in folder.iterdir()) == sorted(expected), "run make_screenshots.py"
    for name in shots.file_names():
        width, height = _png_size(folder / name)
        assert width >= SCREENSHOT_MIN[0] and height >= SCREENSHOT_MIN[1], name
        assert (folder / name).stat().st_size <= SCREENSHOT_BYTES_MAX, name


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_screenshots_hold_image_chunks_only(language):
    """No text, time or EXIF chunk that could carry a path or a machine name into the public repo and the Store
    (the guard reads diffs as text and skips images), and nothing after IEND."""
    for image in (SCREENSHOTS / language).glob("*.png"):
        data, kinds, at = image.read_bytes(), [], 8
        while at < len(data):
            length, kind = struct.unpack(">I4s", data[at : at + 8])
            kinds.append(kind)
            at += 12 + length  # length, type, data, CRC
            if kind == b"IEND":
                assert at == len(data), f"{image.name}: bytes after IEND"
        assert set(kinds) <= {b"IHDR", b"pHYs", b"IDAT", b"IEND"}, (image.name, kinds)
        assert kinds[0] == b"IHDR" and kinds[-1] == b"IEND", image.name


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_screenshots_show_the_current_texts(language):
    """The texts make_screenshots.py wrote next to each image against the same scenario run now on FakeNet: a changed
    verdict, advice, summary or window label without new screenshots fails here (WL-130). Read with universal line
    ends, as git checks text files out with CRLF on Windows."""
    for image, breaks in zip(shots.file_names(), shots.SCENARIOS.values(), strict=True):
        written = (SCREENSHOTS / language / shots.texts_file(image)).read_text(encoding="utf-8")
        now = shots.window_texts(shots.LANGUAGES[language], breaks)
        assert written.removesuffix("\n").split("\n") == now, f"{language}/{image}: run make_screenshots.py"


def test_the_screenshot_texts_follow_the_catalogue(monkeypatch):
    """The check above sees a changed text: one verdict word changed in the catalogue changes the texts."""
    monkeypatch.setattr(wholagged.i18n, "_catalogues", {})  # the cache is a module global, as in test_i18n.py
    monkeypatch.setattr(wholagged.i18n, "_language", "ru")  # neither the default nor the one asked for below
    breaks = shots.SCENARIOS["valve"]
    before = shots.window_texts("en", breaks)
    monkeypatch.setitem(_messages("en-us"), "verdict.valve.headline", "Changed")
    after = shots.window_texts("en", breaks)
    assert "Changed" in after and "Changed" not in before
    assert wholagged.i18n.get_language() == "ru"  # window_texts() puts the language back


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_screenshot_has_a_caption(language):
    """One caption per image, in the images' order, each within Partner Center's limit."""
    captions = _lines(_fields(language)["Screenshot captions"])
    assert len(captions) == len(shots.file_names()), language
    assert all(0 < len(caption) <= CAPTION_MAX for caption in captions), language


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_listing_names_the_app_as_it_is(language):
    """The app's name, the terminal program's command and the copy button's label as the app shows them."""
    description = _fields(language)["Description"]
    assert wholagged.APP_NAME in description
    assert wholagged.CLI_PROGRAM.removesuffix(".exe") in description
    assert _messages(language)["gui.copy_report"] in description


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_legal_lines_match_the_license(language):
    """The copyright notice is the LICENSE's Required Notice; the license terms name the LICENSE itself and the
    licenses of what the Windows build bundles (Python, Qt and PySide6, PyInstaller's start-up code, and OpenSSL
    among the libraries they bring), which keep their own terms, and where their texts are."""
    text = LICENSE.read_text(encoding="utf-8")
    notice = re.search(r"^Required Notice: (Copyright \(c\) \d{4} .+?) \(https://", text, flags=re.MULTILINE)
    name = re.search(r"^# (PolyForm .+)$", text, flags=re.MULTILINE)
    assert notice and name
    fields = _fields(language)
    assert fields["Copyright and trademark info"].startswith(f"{notice.group(1)}. ")
    terms = fields["Additional license terms"]
    assert name.group(1) in terms
    bundled = ("Python", "PSF License", "Qt", "PySide6", "GNU LGPL", "OpenSSL", "Apache License 2.0", "PyInstaller",
               "GNU GPL", "Bootloader Exception", "licenses")  # licenses: the package's folder of their texts (WL-124)
    assert all(part in terms for part in bundled), terms

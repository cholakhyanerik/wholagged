"""Translations: `t(key, **params)` looks a text up in the current language's catalogue.

The catalogues are plain Python modules, one per language, in `wholagged/locales/` (`MESSAGES` dicts). Only
the catalogues that are needed get imported, once. Lookup order: the current language, then English, then
the key itself, so a missing text shows up as its key instead of crashing the UI.

Texts use `str.format` syntax: `t("relay.ping", ms=42)` fills `{ms}`. Write a literal brace as `{{` / `}}`.
A field without a value stays visible as written (`{name}`, `{pops[0]}`, `{ms:.0f}`; an empty spec such as
`{ms:}` comes back as `{ms}`). A template that can't be filled is shown raw, with its `{{` escapes.

Texts that outlive the moment they are made (check results, made in the worker thread) are `Msg` objects:
strings that also keep their key and params, so `render()` can show them again after a language switch.

`system_language()` picks the language from the computer's settings; `main()` sets it once at start.
"""

from __future__ import annotations

import os
import re
import string
import sys
from collections.abc import Iterable, Mapping
from typing import Self

LANGUAGES = ("hy", "ru", "en")  # the app's languages (CLAUDE.md rule 14)
DEFAULT_LANGUAGE = "hy"  # until main() sets the computer's language; tests and library use keep this one
FALLBACK_LANGUAGE = "en"
# Locales whose speakers get Russian: Russian itself, and Belarusian, Kazakh and Kyrgyz, whose speakers
# mostly read Russian too. Any other locale gets English.
_RUSSIAN_READERS = frozenset({"ru", "be", "kk", "ky"})
_LOCALE_LANGUAGE = re.compile(r"[-_.@]")  # "hy-AM", "ru_RU.UTF-8", "be_BY@latin": the language comes first
_LOCALE_NAME_MAX_LENGTH = 85  # winnls.h
_LANGUAGE_CODE_MAX_LENGTH = 8  # BCP 47: a primary language subtag has 2-8 letters
_USER_LANGUAGES_SHOWN = 32  # Settings > Language rarely lists more than a few; bound the work anyway
# macOS keeps the language list (System Settings > General > Language & Region) in the user's global preferences; the
# second file is the whole computer's, for a user who never changed it.
_MACOS_PREFERENCES = (
    "~/Library/Preferences/.GlobalPreferences.plist",
    "/Library/Preferences/.GlobalPreferences.plist",
)
_MACOS_PREFERENCES_MAX_BYTES = 4 * 1024 * 1024  # usually some tens of KB
_LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800  # as in icmp.py; not imported, so i18n stays light

_language = DEFAULT_LANGUAGE
_catalogues: dict[str, Mapping[str, str]] = {}
_FORMATTER = string.Formatter()
_FIELD_ROOT = re.compile(r"[.\[]")  # `pops[0]` and `pop.name` both belong to the parameter before it
# Errors a template or an ordinary value (str, int, float, None) can raise while being formatted.
_FORMAT_ERRORS = (ValueError, LookupError, AttributeError, TypeError, ArithmeticError)


def get_language() -> str:
    return _language


def set_language(lang: str) -> None:
    """Switch the language. Raises ValueError for anything but one of LANGUAGES (case doesn't matter)."""
    global _language
    code = lang.strip().lower() if isinstance(lang, str) else ""
    if code not in LANGUAGES:
        raise ValueError(f"unknown language {lang!r}; use one of: {', '.join(LANGUAGES)}")
    _language = code


def language_for_locale(name: object) -> str | None:
    """The app language for one locale name ("hy-AM", "ru_RU.UTF-8", "en"), or None if it names no language."""
    if not isinstance(name, str):
        return None
    code = _LOCALE_LANGUAGE.split(name.strip(), maxsplit=1)[0]
    # ASCII is checked before lower(), which would turn the Kelvin sign U+212A into "k".
    if not (code.isascii() and code.isalpha() and len(code) <= _LANGUAGE_CODE_MAX_LENGTH):
        return None  # empty or garbage
    code = code.lower()
    if code in ("c", "posix"):
        return None  # the C locale says nothing about the user's language
    if code.startswith("hy"):  # hy, hye, hyw (Western Armenian)
        return "hy"
    return "ru" if code in _RUSSIAN_READERS else "en"


def language_from_locales(names: Iterable[object]) -> str:
    """Armenian if any of `names` is Armenian; otherwise the first one that names a language; else English.

    Armenian wins from any position: many Armenian players run Windows with a Russian or English display
    language but have Armenian in their regional format or their language list (Settings > Language), and
    they are the app's first audience.
    """
    found = [lang for name in names if (lang := language_for_locale(name))]
    if "hy" in found:
        return "hy"
    return found[0] if found else FALLBACK_LANGUAGE


def system_language(platform: str = sys.platform) -> str:
    """The app language for this computer's settings (one of LANGUAGES). Never raises."""
    try:
        if platform == "win32":
            names = _windows_locales()
        else:
            names = _posix_locales(os.environ)
            # An app started from Finder gets no LANG, and Terminal sets none for a language and region it has no
            # locale for.
            if platform == "darwin" and not any(language_for_locale(name) for name in names):
                names = _macos_user_languages()
    except Exception:  # noqa: BLE001 - no ctypes or kernel32, a missing export, anything: the app must start
        names = []
    return language_from_locales(names)


def _posix_locales(env: Mapping[str, str]) -> list[str]:
    """The message locales in gettext's order: the LANGUAGE list, then LC_ALL, LC_MESSAGES and LANG.

    Unlike gettext, a variable that names no language (`LC_ALL=C`) doesn't stop the search: the next one
    still counts, so a terminal's `C` doesn't hide the user's `LANG`.
    """
    return [*env.get("LANGUAGE", "").split(":"), env.get("LC_ALL", ""), env.get("LC_MESSAGES", ""), env.get("LANG", "")]


def _macos_user_languages() -> list[str]:
    """The user's language list in macOS's settings, the preferred one first, or [] when it can't be read."""
    import plistlib  # only here: a Mac without LANG is the one place that needs it

    for path in _MACOS_PREFERENCES:
        try:
            with open(os.path.expanduser(path), "rb") as f:
                data = f.read(_MACOS_PREFERENCES_MAX_BYTES + 1)
            preferences = plistlib.loads(data) if len(data) <= _MACOS_PREFERENCES_MAX_BYTES else None
        except Exception:  # noqa: BLE001 - no such file, or a damaged one (expat's errors too): the next may name it
            preferences = None
        languages = preferences.get("AppleLanguages") if isinstance(preferences, dict) else None
        if isinstance(languages, list) and languages:
            return [name for name in languages[:_USER_LANGUAGES_SHOWN] if isinstance(name, str)]
    return []


def _windows_locales() -> list[str]:
    """The Windows display language, the regional format, then the languages in Settings > Language.

    The two sources fail on their own: without kernel32's names the language list still counts.
    """
    try:
        names = _windows_ui_and_format()
    except Exception:  # noqa: BLE001 - no ctypes or kernel32, a missing export: the list may still name it
        names = []
    return [*names, *_windows_user_languages()]


def _windows_user_languages() -> list[str]:
    """The user's language list (Settings > Language, as `Get-WinUserLanguageList` shows it), or [].

    Many Armenian players keep an English or Russian display language and format, and Armenian is only in
    this list (with its keyboard). The "Country or region" setting is not used: Russian speakers who live
    in Armenia set it too.
    """
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International\User Profile") as key:
            value, kind = winreg.QueryValueEx(key, "Languages")
    except (ImportError, OSError):
        return []
    if kind != winreg.REG_MULTI_SZ or not isinstance(value, list):
        return []
    return [name for name in value[:_USER_LANGUAGES_SHOWN] if isinstance(name, str)]


def _windows_ui_and_format() -> list[str]:
    """The Windows display language, then the regional format ("Region" settings), as locale names."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", winmode=_LOAD_LIBRARY_SEARCH_SYSTEM32)
    kernel32.GetUserDefaultUILanguage.argtypes = []
    kernel32.GetUserDefaultUILanguage.restype = wintypes.WORD  # LANGID
    kernel32.LCIDToLocaleName.argtypes = [wintypes.DWORD, wintypes.LPWSTR, ctypes.c_int, wintypes.DWORD]
    kernel32.LCIDToLocaleName.restype = ctypes.c_int
    kernel32.GetUserDefaultLocaleName.argtypes = [wintypes.LPWSTR, ctypes.c_int]
    kernel32.GetUserDefaultLocaleName.restype = ctypes.c_int

    names = []
    buf = ctypes.create_unicode_buffer(_LOCALE_NAME_MAX_LENGTH)
    if kernel32.LCIDToLocaleName(kernel32.GetUserDefaultUILanguage(), buf, _LOCALE_NAME_MAX_LENGTH, 0):
        names.append(buf.value)
    if kernel32.GetUserDefaultLocaleName(buf, _LOCALE_NAME_MAX_LENGTH):
        names.append(buf.value)
    return names


def _load(lang: str) -> Mapping[str, str]:
    # Plain imports, not importlib with a computed name, so freezers (PyInstaller, Nuitka: WL-80/81) see and
    # bundle every catalogue. Still lazy: only the branch that runs imports its module.
    match lang:
        case "hy":
            from .locales import hy as module
        case "ru":
            from .locales import ru as module
        case _:
            from .locales import en as module
    return module.MESSAGES


def _catalogue(lang: str) -> Mapping[str, str]:
    cat = _catalogues.get(lang)
    if cat is None:
        cat = _catalogues[lang] = _load(lang)
    return cat


def _has_value(field: str, params: Mapping[str, object]) -> bool:
    return _FIELD_ROOT.split(field, maxsplit=1)[0] in params


def _render(text: str, params: Mapping[str, object]) -> str:
    """Fill the fields whose parameters are given; leave any other field as written."""
    out: list[str] = []
    for literal, field, spec, conversion in _FORMATTER.parse(text):
        out.append(literal)
        if field is None:
            continue
        nested = [f for _, f, _, _ in _FORMATTER.parse(spec)] if spec and "{" in spec else []
        if not _has_value(field, params) or not all(f is None or _has_value(f, params) for f in nested):
            out.append("{" + field + (f"!{conversion}" if conversion else "") + (f":{spec}" if spec else "") + "}")
            continue
        value, _ = _FORMATTER.get_field(field, (), params)
        spec = _render(spec or "", params) if nested else spec or ""  # a nested `{ms:{width}}` spec
        out.append(_FORMATTER.format_field(_FORMATTER.convert_field(value, conversion), spec))
    return "".join(out)


def t(key: str, /, **params: object) -> str:
    """The text for `key` in the current language, with `{placeholders}` filled from `params`."""
    lang = _language  # read once: another thread may switch the language meanwhile
    text = _catalogue(lang).get(key)
    if not text and lang != FALLBACK_LANGUAGE:  # missing or left empty: use English
        text = _catalogue(FALLBACK_LANGUAGE).get(key)
    if not text:
        return key
    try:
        return _render(text, params)
    except _FORMAT_ERRORS:
        return text  # a malformed template, or a value that doesn't fit its field: show the raw text


class Msg(str):
    """A translated text that remembers its key and parameters, so it can be shown again in another language.

    The checks run in a worker thread, so a result's texts are made in the language of that moment. A Msg
    is that text (a real `str`: f-strings, Qt labels, the report and `==` all see the rendered text) and
    also keeps `key` and `params`, so `render()` can give the same message in the current language. A
    parameter that is itself a Msg, such as the error word in a summary, is rendered again too.
    """

    key: str
    params: dict[str, object]

    def __new__(cls, key: str, /, **params: object) -> Self:
        self = super().__new__(cls, t(key, **params))
        self.key = key
        self.params = params
        return self

    def render(self) -> str:
        """This message in the current language."""
        return t(self.key, **{name: render(value) for name, value in self.params.items()})

    def __reduce__(self) -> tuple[object, ...]:
        # copy, deepcopy and pickle: keep the text as it was made. Without this, `str` rebuilds the copy with
        # `Msg(rendered text)`, looking the text up as if it were a key.
        return _restore, (str(self), self.key, self.params)


def _restore(text: str, key: str, params: dict[str, object]) -> Msg:
    msg = str.__new__(Msg, text)
    msg.key = key
    msg.params = params
    return msg


def render[T](text: T) -> T | str:
    """`text` in the current language if it is a Msg; anything else (plain text, numbers) as it is."""
    return text.render() if isinstance(text, Msg) else text

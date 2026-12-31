"""The i18n core: lookup, language switching, placeholders, fallback order and the catalogues themselves."""

from __future__ import annotations

import ast
import copy
import ctypes
import datetime as dt
import importlib
import pickle
import pkgutil
import plistlib
import re
import string
import sys
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

import wholagged
from wholagged import checks, i18n, locales, models, report, verdict
from wholagged.games import CS2, DEADLOCK, DOTA2, OWN_TEXTS, Game
from wholagged.i18n import Msg, render, t
from wholagged.models import Side, Status

from fakes import CM_LIST, FakeNet

ARMENIAN = re.compile(r"[Ա-և]")
CYRILLIC = re.compile(r"[Ѐ-ӿ]")


@pytest.fixture(autouse=True)
def _isolated_i18n_state(monkeypatch):
    """The language and the catalogue cache are module globals: each test gets its own, restored afterwards."""
    monkeypatch.setattr(i18n, "_language", i18n.get_language())
    monkeypatch.setattr(i18n, "_catalogues", {})


def _messages(lang: str) -> dict[str, str]:
    return importlib.import_module(f"wholagged.locales.{lang}").MESSAGES


def _use(monkeypatch, lang: str, messages: dict[str, str]) -> None:
    """Replace `lang`'s catalogue with test texts (the real locale files stay untouched) and switch to it."""
    monkeypatch.setitem(i18n._catalogues, lang, messages)
    i18n.set_language(lang)


# --- lookup and language switching ---------------------------------------------------------------


def test_default_language_is_armenian():
    assert i18n.DEFAULT_LANGUAGE == "hy"
    assert i18n.get_language() == "hy"
    text = t("app.subtitle")
    assert text == _messages("hy")["app.subtitle"]
    assert ARMENIAN.search(text)


@pytest.mark.parametrize(
    ("lang", "armenian", "cyrillic"),
    [("ru", False, True), ("en", False, False), ("hy", True, False)],
)
def test_set_language_switches_the_text(lang, armenian, cyrillic):
    i18n.set_language("en" if lang != "en" else "ru")  # start elsewhere, so the switch has to do something
    i18n.set_language(lang)
    assert i18n.get_language() == lang
    text = t("app.subtitle")
    assert text == _messages(lang)["app.subtitle"]
    assert bool(ARMENIAN.search(text)) is armenian
    assert bool(CYRILLIC.search(text)) is cyrillic


@pytest.mark.parametrize(("given", "expected"), [("RU", "ru"), (" en ", "en"), ("Hy", "hy"), ("\tRU\n", "ru")])
def test_set_language_ignores_case_and_surrounding_spaces(given, expected):
    i18n.set_language(given)
    assert i18n.get_language() == expected
    assert t("app.subtitle") == _messages(expected)["app.subtitle"]


@pytest.mark.parametrize("bad", ["de", "", "   ", "hy-AM", "ru_RU", "english", None, 7])
def test_unknown_language_is_refused_and_keeps_the_current_one(bad):
    i18n.set_language("ru")
    with pytest.raises(ValueError, match="unknown language") as info:
        i18n.set_language(bad)
    # Every allowed code is named, and not only because it is part of the rejected value ("hy" in "hy-AM").
    rest = str(info.value).replace(repr(bad), "")
    for code in i18n.LANGUAGES:
        assert re.search(rf"\b{code}\b", rest), f"{code!r} missing from {info.value}"
    assert i18n.get_language() == "ru"
    assert t("app.subtitle") == _messages("ru")["app.subtitle"]


def test_only_the_needed_catalogues_are_loaded():
    i18n.set_language("ru")
    t("app.subtitle")
    assert set(i18n._catalogues) == {"ru"}  # found in Russian: English is not even imported
    t("no.such.key")
    assert set(i18n._catalogues) == {"ru", "en"}  # the fallback is loaded on the first miss
    assert i18n._catalogues["ru"] is _messages("ru")  # cached as is, no copy


# --- the computer's language: system_language() and main() --------------------------------------

# Windows SDK values, written out here so the tests don't just repeat i18n's own constants.
LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800  # libloaderapi.h
LOCALE_NAME_MAX_LENGTH = 85  # winnls.h
LANGID_HY_AM = 0x042B
LANGID_EN_US = 0x0409
POSIX_LOCALE_VARS = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")


@pytest.mark.parametrize("name", ["hy", "hy-AM", "hy_AM.UTF-8", "HY-am", "hyw", "hye", " hy-AM\n", "hy_AM@latin"])
def test_armenian_locale_names_give_armenian(name):
    assert i18n.language_for_locale(name) == "hy"


@pytest.mark.parametrize("name", ["ru", "ru-RU", "ru_RU.UTF-8", "RU_ru", "be-BY", "be_BY@latin", "kk-KZ", "ky-KG"])
def test_russian_reader_locale_names_give_russian(name):
    assert i18n.language_for_locale(name) == "ru"


@pytest.mark.parametrize(
    "name",
    [
        "en",
        "en-US",
        "uk-UA",
        "de",
        "fr_FR",
        "tr-TR",
        "ka-GE",
        "az-Latn-AZ",
        "sr-Latn-RS",
        "zh-Hans-CN",
        "qps-ploc",
        "abcdefgh",  # 8 letters: the longest language subtag BCP 47 allows
        "abcdefgh-AM",
    ],
)
def test_any_other_locale_name_gives_english(name):
    assert i18n.language_for_locale(name) == "en"


@pytest.mark.parametrize(
    "name",
    [
        "",
        "  ",
        "C",
        "c",
        "C.UTF-8",
        "POSIX",
        "posix",
        ".UTF-8",  # a codeset without a language
        "-AM",  # a region without a language
        "123",
        "hy1",
        chr(0x570) + chr(0x575),  # the Armenian letters for "hy": not a locale code
        chr(0xFF48) + chr(0xFF59),  # full-width "hy"
        chr(0x212A) * 2,  # two Kelvin signs: lower() makes them ASCII "kk", which would read as Kazakh
        chr(0x212A) + "y",  # lower() makes it "ky", which would read as Kyrgyz
        "abcdefghi",  # 9 letters: longer than any language subtag
        "hy" * 50,  # starts with "hy", but far too long to be a language code
        None,
        5,
        b"hy",
        ["hy"],
    ],
    ids=repr,
)
def test_locale_name_that_names_no_language_gives_none(name):
    assert i18n.language_for_locale(name) is None


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["en-US", "hy-AM"], "hy"),  # Armenian wins from any position: an English Windows with an Armenian region
        (["ru-RU", "hy"], "hy"),
        (["ru-RU", "en-US", "", "hyw"], "hy"),
        (["ru-RU", "en-US"], "ru"),  # otherwise the first name that names a language decides
        (["en-US", "ru-RU"], "en"),
        (["", "C", "ru"], "ru"),
        ([None, 5, "POSIX", "kk-KZ", "en"], "ru"),
        ([], "en"),  # nothing to go by: English
        (["", "C.UTF-8", "POSIX", None], "en"),
    ],
)
def test_language_from_locales_prefers_armenian_then_the_first_usable_name(names, expected):
    assert i18n.language_from_locales(names) == expected


def test_language_from_locales_takes_any_iterable():
    assert i18n.language_from_locales(name for name in ("C", "en-US", "hy-AM")) == "hy"  # a generator
    assert i18n.language_from_locales(iter(["ru_RU.UTF-8"])) == "ru"
    assert i18n.language_from_locales(()) == "en"


def test_posix_locales_follow_gettexts_order():
    env = {"LANG": "d", "LC_MESSAGES": "c", "LC_ALL": "b", "LANGUAGE": "a1:a2", "LC_CTYPE": "x"}
    assert i18n._posix_locales(env) == ["a1", "a2", "b", "c", "d"]  # LC_CTYPE is not a message locale


def test_posix_locales_of_an_empty_environment_name_no_language():
    names = i18n._posix_locales({})  # no KeyError
    assert i18n.language_from_locales(names) == "en"


@pytest.fixture
def locale_env(monkeypatch):
    """None of the locale variables this machine has; call the result to set the ones a test needs."""
    for name in POSIX_LOCALE_VARS:
        monkeypatch.delenv(name, raising=False)

    def set_env(**values: str) -> None:
        for name, value in values.items():
            monkeypatch.setenv(name, value)

    return set_env


def _must_not_be_called(*args: object, **kwargs: object):
    pytest.fail("called where it must not be")  # a BaseException: system_language() catches every Exception


POSIX_ENV_CASES = {
    "lang-armenian": ({"LANG": "hy_AM.UTF-8"}, "hy"),
    "language-list-first": ({"LANGUAGE": "ru:en", "LANG": "en_US.UTF-8"}, "ru"),
    "armenian-in-lc-all-beats-language": ({"LANGUAGE": "en", "LC_ALL": "hy_AM.UTF-8"}, "hy"),
    "armenian-late-in-the-language-list": ({"LANGUAGE": "en_GB:hy", "LANG": "en_GB.UTF-8"}, "hy"),
    "lc-messages-over-a-c-lang": ({"LC_MESSAGES": "ru_RU.UTF-8", "LANG": "C"}, "ru"),
    "c-lc-all-names-nothing": ({"LC_ALL": "C", "LANG": "be_BY.UTF-8"}, "ru"),
    "first-usable-decides": ({"LANGUAGE": "de_DE:ru_RU", "LANG": "ru_RU.UTF-8"}, "en"),
    "nothing-set": ({}, "en"),
    "c-utf8": ({"LANG": "C.UTF-8"}, "en"),
    "posix": ({"LC_ALL": "POSIX"}, "en"),
}


@pytest.mark.parametrize("platform", ["linux", "darwin"])
@pytest.mark.parametrize(("env", "expected"), POSIX_ENV_CASES.values(), ids=POSIX_ENV_CASES.keys())
def test_posix_language_comes_from_the_locale_variables(monkeypatch, locale_env, platform, env, expected):
    monkeypatch.setattr(i18n, "_windows_locales", _must_not_be_called)  # kernel32 is never asked off Windows
    monkeypatch.setattr(i18n, "_MACOS_PREFERENCES", ())  # nor the settings of the Mac the tests may run on
    locale_env(**env)
    assert i18n.system_language(platform=platform) == expected


# macOS: the language list in System Settings, for an app started from Finder, which gets no locale variable.


@pytest.fixture
def mac(monkeypatch, locale_env, tmp_path):
    """A Mac without a locale variable. Its two preference files aren't there until a test writes them."""
    for name in ("HOME", "USERPROFILE"):  # where `~` leads on macOS and on Windows
        monkeypatch.setenv(name, str(tmp_path))
    user, computer = i18n._MACOS_PREFERENCES
    assert computer == "/Library/Preferences/.GlobalPreferences.plist"  # the real one is never opened here
    files = SimpleNamespace(
        user=tmp_path / "Library" / "Preferences" / ".GlobalPreferences.plist", computer=tmp_path / "computer.plist"
    )
    files.user.parent.mkdir(parents=True)
    monkeypatch.setattr(i18n, "_MACOS_PREFERENCES", (user, str(files.computer)))
    return files


def _mac_settings(*languages: object, fmt: plistlib.PlistFormat = plistlib.FMT_BINARY) -> bytes:
    """A preferences file with this language list, as macOS keeps it: in the binary format."""
    return plistlib.dumps({"AppleLocale": "en_AM", "AppleLanguages": list(languages)}, fmt=fmt)


@pytest.mark.parametrize("fmt", [plistlib.FMT_BINARY, plistlib.FMT_XML], ids=["binary", "xml"])
@pytest.mark.parametrize(
    ("languages", "expected"),
    [
        (["en-US", "ru-AM", "hy-AM"], "hy"),  # Armenian from any position, as on Windows
        (["ru-AM", "en-AM"], "ru"),
        (["en-AM", "ru-AM"], "en"),
        (["ka-GE", "ru-AM"], "en"),
    ],
)
def test_macos_language_comes_from_the_settings_when_no_variable_names_one(mac, languages, expected, fmt):
    mac.user.write_bytes(_mac_settings(*languages, fmt=fmt))
    assert i18n.system_language(platform="darwin") == expected


def test_macos_variables_that_name_no_language_leave_it_to_the_settings(mac, locale_env):
    mac.user.write_bytes(_mac_settings("hy-AM"))
    locale_env(LC_ALL="C", LANG="C.UTF-8")
    assert i18n.system_language(platform="darwin") == "hy"


@pytest.mark.parametrize(
    ("platform", "env", "expected"),
    [
        ("darwin", {"LANG": "ru_RU.UTF-8"}, "ru"),  # started from Terminal: the variable is the player's choice
        ("darwin", {"LANG": "en_US.UTF-8"}, "en"),
        ("linux", {}, "en"),
        ("freebsd14", {"LANG": "C"}, "en"),
    ],
)
def test_macos_settings_are_read_only_on_a_mac_without_a_language_in_its_variables(
    monkeypatch, locale_env, platform, env, expected
):
    monkeypatch.setattr(i18n, "_macos_user_languages", _must_not_be_called)
    locale_env(**env)
    assert i18n.system_language(platform=platform) == expected


def test_macos_users_own_list_comes_before_the_computers(mac):
    mac.user.write_bytes(_mac_settings("ru-AM"))
    mac.computer.write_bytes(_mac_settings("hy-AM"))
    assert i18n._macos_user_languages() == ["ru-AM"]  # one list, not both: Armenian in the other says nothing


UNUSABLE_MAC_SETTINGS = {
    "missing": None,
    "empty": b"",
    "not-a-plist": b"AppleLanguages = (ru);",
    "damaged-binary": _mac_settings("ru")[:-5],
    "damaged-xml": _mac_settings("ru", fmt=plistlib.FMT_XML)[:-20],
    "no-language-list": plistlib.dumps({"AppleLocale": "ru_RU"}),
    "empty-list": _mac_settings(),
    "one-string": plistlib.dumps({"AppleLanguages": "ru"}),
    "a-list-on-top": plistlib.dumps(["ru"]),
}


@pytest.mark.parametrize("settings", UNUSABLE_MAC_SETTINGS.values(), ids=UNUSABLE_MAC_SETTINGS.keys())
def test_macos_user_settings_that_say_nothing_leave_it_to_the_computers(mac, settings):
    if settings is not None:
        mac.user.write_bytes(settings)
    assert i18n.system_language(platform="darwin") == "en"  # neither file: English, no exception
    mac.computer.write_bytes(_mac_settings("hy-AM"))
    assert i18n.system_language(platform="darwin") == "hy"


@pytest.mark.parametrize(("room", "expected"), [(0, ["hy-AM"]), (-1, [])], ids=["at-the-limit", "past-the-limit"])
def test_macos_settings_past_the_size_limit_are_not_parsed(mac, monkeypatch, room, expected):
    settings = _mac_settings("hy-AM")
    mac.user.write_bytes(settings)
    monkeypatch.setattr(i18n, "_MACOS_PREFERENCES_MAX_BYTES", len(settings) + room)
    assert i18n._macos_user_languages() == expected


def test_macos_language_list_keeps_only_names_and_only_the_first_32(mac):
    mac.user.write_bytes(_mac_settings("ru", 5, b"hy", ["hy"], *["en-US"] * 28, "hy-AM"))
    assert i18n._macos_user_languages() == ["ru", *["en-US"] * 28]  # the 33rd is never looked at


@pytest.mark.skipif(sys.platform != "darwin", reason="reads this Mac's real language settings")
def test_real_macos_settings_are_a_list_of_names():
    # The shape only, and that reading them raises nothing: which names come back depends on the Mac.
    names = i18n._macos_user_languages()
    assert type(names) is list
    assert len(names) <= 32
    assert all(type(name) is str for name in names), names


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["en-US", "hy-AM"], "hy"),  # English Windows, Armenian regional format
        (["ru-RU", "hy-AM"], "hy"),
        (["hy-AM", "en-US"], "hy"),
        (["ru-RU", "en-US"], "ru"),
        (["en-US", "ru-RU"], "en"),  # the display language comes first
        (["", "ru-RU"], "ru"),
        ([], "en"),
    ],
)
def test_windows_language_comes_from_the_display_language_then_the_region(monkeypatch, names, expected):
    monkeypatch.setattr(i18n, "_windows_locales", lambda: names)
    assert i18n.system_language(platform="win32") == expected


@pytest.mark.parametrize(
    "error",
    [
        OSError(126, "The specified module could not be found"),
        AttributeError("function 'LCIDToLocaleName' not found"),
        ValueError("embedded null character"),
        TypeError("an integer is required"),
        RuntimeError("anything else"),
        ctypes.ArgumentError("argument 1: TypeError: wrong type"),
    ],
    ids=["no-kernel32", "missing-export", "value-error", "type-error", "runtime-error", "ctypes-argument-error"],
)
def test_windows_failure_gives_english_instead_of_raising(monkeypatch, error):
    def failing():
        raise error

    monkeypatch.setattr(i18n, "_windows_locales", failing)
    assert i18n.system_language(platform="win32") == "en"


def test_windows_never_reads_the_posix_locale_variables(monkeypatch, locale_env):
    locale_env(LANGUAGE="hy", LC_ALL="hy_AM.UTF-8", LANG="hy_AM.UTF-8")  # as Git Bash or MSYS may set them
    monkeypatch.setattr(i18n, "_windows_locales", lambda: ["en-US", "en-US"])
    assert i18n.system_language(platform="win32") == "en"


class _FakeExport:
    """One kernel32 function: callable, and holds the argtypes and restype the loader declares."""

    def __init__(self, func: Callable[..., int]) -> None:
        self._func = func
        self.argtypes = self.restype = None

    def __call__(self, *args: object) -> int:
        return self._func(*args)


class _FakeKernel32:
    """kernel32's three locale functions as winnls.h describes them: a name call writes into the caller's buffer.

    A name given as None makes its call fail: it writes nothing and returns 0.
    """

    def __init__(self, ui_name: str | None = "hy-AM", region_name: str | None = "ru-RU", ui_langid=LANGID_HY_AM):
        self.ui_name, self.region_name, self.ui_langid = ui_name, region_name, ui_langid
        self.calls: list[tuple[object, ...]] = []
        self.GetUserDefaultUILanguage = _FakeExport(lambda: self.ui_langid)
        self.LCIDToLocaleName = _FakeExport(self._lcid_to_locale_name)
        self.GetUserDefaultLocaleName = _FakeExport(self._user_default_locale_name)

    def _lcid_to_locale_name(self, lcid, buf, size, flags):
        self.calls.append(("LCIDToLocaleName", lcid, size, flags))
        return self._write(buf, size, self.ui_name if lcid == self.ui_langid else None)

    def _user_default_locale_name(self, buf, size):
        self.calls.append(("GetUserDefaultLocaleName", size))
        return self._write(buf, size, self.region_name)

    @staticmethod
    def _write(buf, size, name):
        assert isinstance(buf, ctypes.Array)
        assert size <= len(buf)  # never told to write past the end of the buffer
        if name is None:
            return 0
        buf.value = name
        return len(name) + 1  # the characters written, the terminating null included


def _load_kernel32(monkeypatch, kernel32) -> list[tuple[str, int | None]]:
    """Make `ctypes.WinDLL` give `kernel32`. Returns the (name, winmode) of every DLL load."""
    loads = []

    def fake_windll(name, mode=0, handle=None, use_errno=False, use_last_error=False, winmode=None):  # CDLL's
        loads.append((name, winmode))
        return kernel32

    monkeypatch.setattr(ctypes, "WinDLL", fake_windll, raising=False)  # there is no WinDLL off Windows
    return loads


def _set_language_list(monkeypatch, *names: str) -> None:
    """Make the Settings > Language list `names` (none: empty), so a test never reads this PC's registry."""
    monkeypatch.setattr(i18n, "_windows_user_languages", lambda: list(names))


def test_windows_ui_and_format_loads_kernel32_from_system32_only(monkeypatch):
    kernel32 = _FakeKernel32()
    loads = _load_kernel32(monkeypatch, kernel32)
    assert i18n._windows_ui_and_format() == ["hy-AM", "ru-RU"]  # the display language, then the regional format
    assert loads == [("kernel32", LOAD_LIBRARY_SEARCH_SYSTEM32)]
    assert kernel32.calls == [
        ("LCIDToLocaleName", LANGID_HY_AM, LOCALE_NAME_MAX_LENGTH, 0),  # the display language's LANGID as an LCID
        ("GetUserDefaultLocaleName", LOCALE_NAME_MAX_LENGTH),
    ]


def test_windows_ui_and_format_declares_each_kernel32_prototype(monkeypatch):
    # GetUserDefaultUILanguage returns a WORD: read as a whole int, its LANGID could carry garbage upper bits.
    from ctypes import wintypes

    kernel32 = _FakeKernel32()
    _load_kernel32(monkeypatch, kernel32)
    i18n._windows_ui_and_format()
    names = ("GetUserDefaultUILanguage", "LCIDToLocaleName", "GetUserDefaultLocaleName")
    prototypes = {name: (getattr(kernel32, name).argtypes, getattr(kernel32, name).restype) for name in names}
    assert prototypes == {
        "GetUserDefaultUILanguage": ([], wintypes.WORD),
        "LCIDToLocaleName": ([wintypes.DWORD, wintypes.LPWSTR, ctypes.c_int, wintypes.DWORD], ctypes.c_int),
        "GetUserDefaultLocaleName": ([wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
    }


@pytest.mark.parametrize(
    ("ui_name", "region_name", "expected"),
    [
        (None, None, []),
        (None, "ru-RU", ["ru-RU"]),
        ("hy-AM", None, ["hy-AM"]),  # the buffer still holds the display language: it isn't taken twice
    ],
    ids=["both-fail", "display-language-fails", "region-fails"],
)
def test_windows_ui_and_format_leaves_out_a_call_that_fails(monkeypatch, ui_name, region_name, expected):
    _load_kernel32(monkeypatch, _FakeKernel32(ui_name=ui_name, region_name=region_name))
    assert i18n._windows_ui_and_format() == expected


def test_system_language_on_windows_reads_kernel32(monkeypatch, locale_env):
    # The whole chain, on any OS: an English Windows with an Armenian regional format. No locale variable is set
    # and the language list is empty, so the Armenian can only come from kernel32.
    _load_kernel32(monkeypatch, _FakeKernel32(ui_name="en-US", region_name="hy-AM", ui_langid=LANGID_EN_US))
    _set_language_list(monkeypatch)
    assert i18n.system_language(platform="win32") == "hy"


def test_windows_without_windll_gives_english(monkeypatch):
    monkeypatch.delattr(ctypes, "WinDLL", raising=False)  # AttributeError, as on a ctypes without WinDLL
    _set_language_list(monkeypatch)
    assert i18n.system_language(platform="win32") == "en"


def test_windows_kernel32_that_does_not_load_gives_english(monkeypatch):
    def failing_windll(name, mode=0, handle=None, use_errno=False, use_last_error=False, winmode=None):
        raise OSError(126, "The specified module could not be found")

    monkeypatch.setattr(ctypes, "WinDLL", failing_windll, raising=False)
    _set_language_list(monkeypatch)
    assert i18n.system_language(platform="win32") == "en"


@pytest.mark.parametrize("missing", ["GetUserDefaultUILanguage", "LCIDToLocaleName", "GetUserDefaultLocaleName"])
def test_windows_kernel32_without_an_export_gives_english(monkeypatch, missing):
    kernel32 = _FakeKernel32(ui_name="hy-AM", region_name="hy-AM")
    delattr(kernel32, missing)  # what ctypes raises for an export the DLL doesn't have: AttributeError
    _load_kernel32(monkeypatch, kernel32)
    _set_language_list(monkeypatch)
    assert i18n.system_language(platform="win32") == "en"


def test_windows_without_ctypes_gives_english_instead_of_raising(monkeypatch):
    # main() asks before anything else, so a raise here stops the app from starting at all.
    monkeypatch.setitem(sys.modules, "ctypes", None)  # a Python without ctypes: `import ctypes` raises ImportError
    _set_language_list(monkeypatch)
    assert i18n.system_language(platform="win32") == "en"


# The Settings > Language list, read from the registry.
USER_PROFILE_KEY = r"Control Panel\International\User Profile"


class _FakeRegistryKey:
    """An open key: a context manager that counts how often it was closed."""

    def __init__(self, registry: _FakeWinreg) -> None:
        self.registry = registry

    def __enter__(self):
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.registry.closed += 1


class _FakeWinreg(ModuleType):
    """`winreg` with one value, `Languages`, as Windows stores it (REG_MULTI_SZ: a list of str).

    `open_error` / `query_error` are raised by OpenKey / QueryValueEx, as for a key or value that isn't there.
    """

    HKEY_CURRENT_USER = 0x80000001  # winreg's own values
    KEY_READ = 0x20019
    REG_SZ = 1
    REG_MULTI_SZ = 7

    def __init__(self, value=("en-US", "ru", "hy"), kind=REG_MULTI_SZ, open_error=None, query_error=None) -> None:
        super().__init__("winreg")
        self.value = list(value) if isinstance(value, tuple) else value
        self.kind, self.open_error, self.query_error = kind, open_error, query_error
        self.opened: list[tuple[int, str, int]] = []
        self.queried: list[tuple[_FakeRegistryKey, str]] = []
        self.closed = 0

    def OpenKey(self, key, sub_key, reserved=0, access=KEY_READ):  # winreg.OpenKey's signature
        self.opened.append((key, sub_key, access))
        if self.open_error:
            raise self.open_error
        return _FakeRegistryKey(self)

    def QueryValueEx(self, key, value_name):
        self.queried.append((key, value_name))
        if self.query_error:
            raise self.query_error
        return self.value, self.kind


def _use_winreg(monkeypatch, registry: _FakeWinreg | None) -> _FakeWinreg | None:
    """Put `registry` in place of winreg; None makes `import winreg` fail, as off Windows."""
    monkeypatch.setitem(sys.modules, "winreg", registry)
    return registry


def test_windows_user_languages_reads_the_language_list_from_the_users_profile(monkeypatch):
    registry = _use_winreg(monkeypatch, _FakeWinreg(value=["en-US", "ru", "hy"]))
    assert i18n._windows_user_languages() == ["en-US", "ru", "hy"]
    assert registry.opened == [(registry.HKEY_CURRENT_USER, USER_PROFILE_KEY, registry.KEY_READ)]  # read only
    [(key, value_name)] = registry.queried
    assert isinstance(key, _FakeRegistryKey)  # the key OpenKey gave
    assert value_name == "Languages"
    assert registry.closed == 1


def test_windows_user_languages_without_the_key_is_empty(monkeypatch):
    error = FileNotFoundError(2, "The system cannot find the file specified")
    registry = _use_winreg(monkeypatch, _FakeWinreg(open_error=error))
    assert i18n._windows_user_languages() == []
    assert registry.queried == []


def test_windows_user_languages_that_cannot_be_read_are_empty(monkeypatch):
    registry = _use_winreg(monkeypatch, _FakeWinreg(query_error=OSError(5, "Access is denied")))
    assert i18n._windows_user_languages() == []
    assert registry.closed == 1  # the key is closed although the read failed


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        ("hy-AM", _FakeWinreg.REG_SZ),  # one string, not a list
        (["hy-AM"], _FakeWinreg.REG_SZ),  # a list, but the wrong kind of value
        ("hy-AM", _FakeWinreg.REG_MULTI_SZ),  # the right kind, but not a list
        (None, _FakeWinreg.REG_MULTI_SZ),
    ],
    ids=["reg-sz", "list-as-reg-sz", "multi-sz-not-a-list", "multi-sz-none"],
)
def test_windows_user_languages_of_another_kind_are_empty(monkeypatch, value, kind):
    _use_winreg(monkeypatch, _FakeWinreg(value=value, kind=kind))
    assert i18n._windows_user_languages() == []


def test_windows_user_languages_drop_items_that_are_not_str(monkeypatch):
    _use_winreg(monkeypatch, _FakeWinreg(value=["hy", None, 5, b"ru", ["ru"], "ru-RU"]))
    assert i18n._windows_user_languages() == ["hy", "ru-RU"]


def test_windows_user_languages_keep_only_the_first_32(monkeypatch):
    _use_winreg(monkeypatch, _FakeWinreg(value=["en-US"] * 32 + ["hy-AM"]))
    assert i18n._windows_user_languages() == ["en-US"] * 32  # the 33rd is never looked at


def test_windows_user_languages_without_winreg_are_empty(monkeypatch):
    _use_winreg(monkeypatch, None)  # `import winreg` raises ImportError, as off Windows
    assert i18n._windows_user_languages() == []


# The display language and the format, then the language list.


def test_windows_locales_are_kernel32s_names_then_the_language_list(monkeypatch):
    monkeypatch.setattr(i18n, "_windows_ui_and_format", lambda: ["en-US", "ru-RU"])
    _set_language_list(monkeypatch, "ru", "hy")
    assert i18n._windows_locales() == ["en-US", "ru-RU", "ru", "hy"]


@pytest.mark.parametrize(
    ("ui_and_format", "language_list", "expected"),
    [
        (["en-US", "en-US"], ["en-US", "ru", "hy"], "hy"),  # Armenian only in the list: still Armenian
        (["en-US", "en-US"], ["ru-RU"], "en"),  # between ru and en, the display language still decides
        (["ru-RU", "en-US"], ["en-US"], "ru"),
        ([], ["ru-RU", "en-US"], "ru"),  # kernel32 gave nothing: the list's first usable name decides
    ],
)
def test_windows_language_list_adds_armenian_but_does_not_override_the_display_language(
    monkeypatch, ui_and_format, language_list, expected
):
    monkeypatch.setattr(i18n, "_windows_ui_and_format", lambda: ui_and_format)
    _set_language_list(monkeypatch, *language_list)
    assert i18n.system_language(platform="win32") == expected


@pytest.mark.parametrize(
    "registry",
    [_FakeWinreg(open_error=FileNotFoundError(2, "not found")), _FakeWinreg(query_error=OSError(5, "denied")), None],
    ids=["no-key", "unreadable", "no-winreg"],
)
def test_windows_registry_failure_keeps_kernel32s_names(monkeypatch, registry):
    _use_winreg(monkeypatch, registry)
    monkeypatch.setattr(i18n, "_windows_ui_and_format", lambda: ["ru-RU", "en-US"])
    assert i18n._windows_locales() == ["ru-RU", "en-US"]
    assert i18n.system_language(platform="win32") == "ru"


@pytest.mark.parametrize("error", [OSError(126, "no kernel32"), AttributeError("GetUserDefaultUILanguage"), ImportError("ctypes")])
def test_windows_kernel32_failure_keeps_the_language_list(monkeypatch, error):
    def fail():
        raise error

    monkeypatch.setattr(i18n, "_windows_ui_and_format", fail)
    _set_language_list(monkeypatch, "en-US", "ru", "hy")
    assert i18n._windows_locales() == ["en-US", "ru", "hy"]
    assert i18n.system_language(platform="win32") == "hy"


def test_system_language_on_windows_reads_kernel32_and_the_registry(monkeypatch, locale_env):
    # The whole chain, on any OS: English display language and format, Armenian only in the language list.
    _load_kernel32(monkeypatch, _FakeKernel32(ui_name="en-US", region_name="en-US", ui_langid=LANGID_EN_US))
    registry = _use_winreg(monkeypatch, _FakeWinreg(value=["en-US", "ru", "hy"]))
    assert i18n.system_language(platform="win32") == "hy"
    assert registry.closed == 1


windows_only = pytest.mark.skipif(sys.platform != "win32", reason="reads this PC's real language settings")


@windows_only
def test_real_windows_locales_are_kernel32s_names_then_the_language_list():
    # The shape only: which names come back depends on the machine.
    ui_and_format = i18n._windows_ui_and_format()
    language_list = i18n._windows_user_languages()
    names = i18n._windows_locales()
    assert type(names) is list
    assert all(type(name) is str for name in names), names
    assert len(ui_and_format) <= 2
    assert len(names) <= 2 + 32
    assert names[: len(ui_and_format)] == ui_and_format
    assert names[len(ui_and_format) :] == language_list
    for name in ui_and_format:
        assert name, names
        assert i18n.language_for_locale(name) in i18n.LANGUAGES, names  # a real locale name, not garbage


@windows_only
def test_real_windows_user_languages_are_a_list_of_names():
    names = i18n._windows_user_languages()
    assert type(names) is list
    assert len(names) <= 32
    for name in names:
        assert type(name) is str, names
        assert i18n.language_for_locale(name) in (*i18n.LANGUAGES, None), names


def test_real_system_language_is_one_of_the_app_languages():
    # Every OS: Windows asks kernel32 and the registry, elsewhere the locale variables are read. Which language
    # comes back depends on the machine.
    assert i18n.system_language() in i18n.LANGUAGES


def _import_time_calls(node: ast.AST, name: str) -> list[int]:
    """The lines where `name(...)` runs on import: anywhere but in the body of a function or a lambda."""
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
        decorators = getattr(node, "decorator_list", [])
        children = [*decorators, *node.args.defaults, *filter(None, node.args.kw_defaults)]  # these run on import
    else:
        children = list(ast.iter_child_nodes(node))
    func = node.func if isinstance(node, ast.Call) else None
    here = [node.lineno] if func is not None and getattr(func, "id", getattr(func, "attr", None)) == name else []
    return here + [line for child in children for line in _import_time_calls(child, name)]


def test_system_language_is_asked_only_when_the_app_starts():
    # Asked on import, the language would depend on the machine the tests (or a library user) run on.
    sample = "a = system_language()\ndef f(b=i18n.system_language()):\n    return system_language()\n"
    assert _import_time_calls(ast.parse(sample), "system_language") == [1, 2]  # the scan works
    trees = {_module_id(path): ast.parse(path.read_text(encoding="utf-8")) for path in _package_modules()}
    found = {where: lines for where, tree in trees.items() if (lines := _import_time_calls(tree, "system_language"))}
    assert found == {}
    in_main = [node for node in ast.walk(trees["__init__.py"]) if getattr(node, "id", None) == "system_language"]
    assert in_main  # main()'s call is in the scanned code


def test_main_sets_the_computers_language_before_the_cli_runs(monkeypatch):
    seen = []

    def fake_cli(screen=None, game=None):
        seen.append(i18n.get_language())
        return 0

    monkeypatch.setattr(i18n, "system_language", lambda: "ru")
    monkeypatch.setattr(wholagged, "run_cli", fake_cli)
    monkeypatch.setattr(sys, "argv", ["wholagged", "--cli"])
    assert i18n.get_language() == "hy"
    assert wholagged.main() == 0
    assert seen == ["ru"]


def _stand_in_gui(monkeypatch, run_gui: Callable[..., int]) -> None:
    """A stand-in for gui.py: importing the real one needs PySide6 and, on a Linux runner, Qt's system libraries."""
    gui = ModuleType("wholagged.gui")
    gui.run_gui = run_gui
    monkeypatch.setitem(sys.modules, "wholagged.gui", gui)


def test_main_sets_the_computers_language_before_the_window_opens(monkeypatch):
    seen = []
    _stand_in_gui(monkeypatch, lambda game, language: seen.append(i18n.get_language()) or 3)
    monkeypatch.setattr(i18n, "system_language", lambda: "en")
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged"])
    assert wholagged.main() == 3
    assert seen == ["en"]


# --- --lang hy|ru|en: the player's choice wins over the computer's language ----------------------

LANG_OPTION_CASES = {
    "no-arguments": ([], None),
    "cli-only": (["--cli"], None),
    "separate-value": (["--lang", "ru"], "ru"),
    "joined-value-as-typed": (["--lang=HY", "--cli"], "HY"),  # set_language() lowers it, lang_option() doesn't
    "nothing-after-it": (["--lang"], ""),
    "empty-joined-value": (["--lang="], ""),
    "last-one-wins": (["--lang", "ru", "--lang=en"], "en"),
    "last-one-wins-over-a-wrong-one": (["--lang", "xx", "--lang", "en"], "en"),
    "a-wrong-last-one-wins-too": (["--lang=en", "--lang", "xx"], "xx"),
    "next-option-taken-as-the-value": (["--lang", "--cli"], "--cli"),  # so main() reports it as invalid
    "only-the-exact-option": (["--language", "ru"], None),
    "no-lookalike-joined-option": (["--language=ru", "--langs=en", "--lang-ru"], None),
    "qt-options-around-it": (["-platform", "offscreen", "--lang", "en", "-style", "fusion"], "en"),
}


@pytest.mark.parametrize(("args", "expected"), LANG_OPTION_CASES.values(), ids=LANG_OPTION_CASES.keys())
def test_lang_option_reads_only_the_exact_option_and_leaves_the_arguments_alone(args, expected):
    given = list(args)
    assert wholagged.lang_option(given) == expected
    assert given == args  # Qt reads the same sys.argv: its options (and --lang) stay where they are


def _start(monkeypatch, system: str, *args: str) -> list[tuple[str, str]]:
    """main()'s surroundings: the computer is set to `system`, and `args` follow the command name.

    Returns where main() went and in which language, filled as it runs: ("cli", lang) or ("window", lang).
    """
    went = []
    monkeypatch.setattr(i18n, "system_language", lambda: system)
    monkeypatch.setattr(wholagged, "run_cli", lambda screen=None, game=None: went.append(("cli", i18n.get_language())) or 0)
    _stand_in_gui(monkeypatch, lambda game, language: went.append(("window", i18n.get_language())) or 3)
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    return went


def test_lang_option_sets_the_language_of_the_cli(monkeypatch, capsys):
    went = _start(monkeypatch, "hy", "--cli", "--lang", "ru")
    assert wholagged.main() == 0
    assert went == [("cli", "ru")]
    assert capsys.readouterr() == ("", "")  # main() itself prints nothing


def test_lang_option_sets_the_language_of_the_window(monkeypatch, capsys):
    went = _start(monkeypatch, "hy", "--lang=EN")
    assert wholagged.main() == 3
    assert went == [("window", "en")]
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    ("args", "path", "code"),
    [(["--lang", "hy", "--cli"], "cli", 0), (["--lang", "hy"], "window", 3)],
    ids=["cli", "window"],
)
def test_lang_option_wins_over_the_computers_language(monkeypatch, args, path, code):
    went = _start(monkeypatch, "ru", *args)
    assert wholagged.main() == code
    assert went == [(path, "hy")]  # Armenian back on a Russian computer: what WL-31 is for


def test_lang_option_leaves_qts_options_on_the_command_line(monkeypatch):
    args = ["-platform", "offscreen", "--lang", "en", "-style", "fusion"]
    monkeypatch.setattr(i18n, "system_language", lambda: "hy")
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    seen = []
    _stand_in_gui(monkeypatch, lambda game, language: seen.append((i18n.get_language(), list(sys.argv))) or 3)
    assert wholagged.main() == 3
    assert seen == [("en", ["wholagged", *args])]  # QApplication(sys.argv) still gets -platform and -style


INVALID_LANG_ARGS = {
    "unknown-code": (["--lang", "xx"], "xx"),
    "nothing-after-it": (["--lang"], ""),
    "empty-joined-value": (["--lang="], ""),
    "next-option-taken-as-the-value": (["--lang", "--cli"], "--cli"),
}


@pytest.mark.parametrize("system", ["hy", "ru", "en"])
@pytest.mark.parametrize(("args", "value"), INVALID_LANG_ARGS.values(), ids=INVALID_LANG_ARGS.keys())
def test_invalid_lang_is_reported_in_the_computers_language_and_nothing_runs(monkeypatch, capsys, system, args, value):
    monkeypatch.setattr(i18n, "system_language", lambda: system)
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    _stand_in_gui(monkeypatch, _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    assert wholagged.main() == 2  # a usage error
    out, err = capsys.readouterr()
    assert i18n.get_language() == system  # the wrong value changed nothing
    assert out == ""
    # The computer's language, not the module default: for ru and en the Armenian text would differ.
    assert err == t("cli.lang_invalid", value=value, languages="hy, ru, en") + "\n"
    # Both filled: a misspelt parameter would stay "{…}" in t()'s text as well as in main()'s.
    assert _placeholders(_messages(system)["cli.lang_invalid"]) == {"value", "languages"}
    assert "{" not in err and "hy, ru, en" in err


def test_invalid_lang_message_is_read_from_the_catalogue(monkeypatch, capsys):
    monkeypatch.setitem(i18n._catalogues, "en", RUN_EN)  # test English, defined with the run's texts below
    monkeypatch.setattr(i18n, "system_language", lambda: "en")
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    _stand_in_gui(monkeypatch, _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", "--cli", "--lang=de"])
    assert wholagged.main() == 2
    assert capsys.readouterr() == ("", 'No such language: "de". Pick one of hy, ru, en\n')


# --- --screen searching|logging-in|lag: what Dota shows, for the terminal program (WL-157) ----------------------

SCREEN_NAMES = "searching, logging-in, lag"  # what the error offers, in `models.Screen`'s order

SCREEN_OPTION_CASES = {
    "no-arguments": ([], None),
    "cli-only": (["--cli"], None),
    "separate-value": (["--screen", "lag"], "lag"),
    "joined-value-as-typed": (["--screen=LAG", "--cli"], "LAG"),  # screen_from_name() lowers it, screen_option() doesn't
    "nothing-after-it": (["--screen"], ""),
    "empty-joined-value": (["--screen="], ""),
    "last-one-wins": (["--screen", "lag", "--screen=searching"], "searching"),
    "next-option-taken-as-the-value": (["--screen", "--cli"], "--cli"),  # so main() reports it as invalid
    "only-the-exact-option": (["--screens", "lag", "--screen-lag", "--screen_lag=lag"], None),
    "lang-is-another-option": (["--lang", "ru", "--cli"], None),
}


@pytest.mark.parametrize(("args", "expected"), SCREEN_OPTION_CASES.values(), ids=SCREEN_OPTION_CASES.keys())
def test_screen_option_reads_only_the_exact_option_and_leaves_the_arguments_alone(args, expected):
    given = list(args)
    assert wholagged.screen_option(given) == expected
    assert given == args  # Qt reads the same sys.argv


def test_the_two_options_are_read_independently():
    args = ["--screen=lag", "--lang", "ru", "--cli"]
    assert (wholagged.lang_option(args), wholagged.screen_option(args)) == ("ru", "lag")


def test_every_screen_has_a_name_to_type():
    names = wholagged.screen_names()
    assert list(names) == ["searching", "logging-in", "lag"]
    assert list(names.values()) == list(models.Screen)  # a new `Screen` gets its name without touching the option
    assert ", ".join(names) == SCREEN_NAMES


@pytest.mark.parametrize(
    ("value", "screen"),
    [
        ("searching", models.Screen.SEARCHING),
        ("logging-in", models.Screen.LOGGING_IN),
        ("lag", models.Screen.LAG),
        ("LAG", models.Screen.LAG),  # case doesn't matter, as for --lang
        ("  Logging-In ", models.Screen.LOGGING_IN),
    ],
)
def test_screen_from_name_reads_what_the_option_offers(value, screen):
    assert wholagged.screen_from_name(value) is screen


@pytest.mark.parametrize(
    "value",
    ["", "  ", "xx", "--cli", "search", "lag now", "logging in", "logging_in", "Logging_In", "ｌａｇ", "lag" + chr(0x212A)],
    ids=["empty", "blank", "unknown", "an-option", "a-prefix", "two-words", "no-hyphen", "underscore", "underscore-cased",
         "fullwidth-letters", "kelvin-sign"],
)
def test_screen_from_name_refuses_anything_else(value):
    # "logging_in" is the `Screen` value a later change could start accepting: the option is spelt with a hyphen.
    with pytest.raises(ValueError, match="unknown screen"):
        wholagged.screen_from_name(value)


def test_screen_from_name_checks_ascii_before_lowering(monkeypatch):
    # No screen name has a "k" today, so the Kelvin sign (which lower() turns into "k") could not match one; with a name
    # that has one, the guard is what keeps `la<Kelvin>` from reading as "lak". ("deadlock" has one: test_games.py.)
    monkeypatch.setattr(wholagged, "screen_names", lambda game=None: {"lak": models.Screen.LAG})
    assert wholagged.screen_from_name("LAK") is models.Screen.LAG
    with pytest.raises(ValueError, match="unknown screen"):
        wholagged.screen_from_name("la" + chr(0x212A))


@pytest.mark.parametrize(
    ("args", "screen"),
    [
        (["--cli"], None),  # without the option the terminal program is what it was
        (["--cli", "--screen", "lag"], models.Screen.LAG),
        (["--screen=SEARCHING", "--cli"], models.Screen.SEARCHING),
        (["--cli", "--screen", "lag", "--screen=logging-in"], models.Screen.LOGGING_IN),  # the last one wins
        (["--lang", "ru", "--cli", "--screen", "lag"], models.Screen.LAG),
    ],
)
def test_screen_option_gives_the_terminal_program_the_answer(monkeypatch, capsys, args, screen):
    seen = []
    monkeypatch.setattr(i18n, "system_language", lambda: "en")
    monkeypatch.setattr(wholagged, "run_cli", lambda screen=None, game=None: seen.append(screen) or 0)
    _stand_in_gui(monkeypatch, _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    assert wholagged.main() == 0
    assert seen == [screen]
    assert capsys.readouterr() == ("", "")  # main() itself prints nothing


def test_screen_option_leaves_the_window_as_it_was(monkeypatch, capsys):
    # The window has its own menu for the answer (WL-148): a valid --screen is read, and changes nothing there.
    went = _start(monkeypatch, "en", "--screen", "lag")
    assert wholagged.main() == 3
    assert went == [("window", "en")]
    assert capsys.readouterr() == ("", "")


INVALID_SCREEN_ARGS = {
    "unknown-name": (["--screen", "xx"], "xx"),
    "typed-with-a-space": (["--screen", "logging in"], "logging in"),
    "nothing-after-it": (["--screen"], ""),
    "empty-joined-value": (["--screen="], ""),
    "next-option-taken-as-the-value": (["--screen", "--cli"], "--cli"),
    "a-wrong-last-one-wins": (["--screen=lag", "--screen", "xx"], "xx"),
}


@pytest.mark.parametrize("cli", [[], ["--cli"]], ids=["window", "cli"])  # a wrong value is never ignored, in either
@pytest.mark.parametrize("system", ["hy", "ru", "en"])
@pytest.mark.parametrize(("args", "value"), INVALID_SCREEN_ARGS.values(), ids=INVALID_SCREEN_ARGS.keys())
def test_invalid_screen_is_reported_and_nothing_runs(monkeypatch, capsys, system, args, value, cli):
    monkeypatch.setattr(i18n, "system_language", lambda: system)
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    _stand_in_gui(monkeypatch, _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", *cli, *args])
    assert wholagged.main() == 2  # a usage error, as for --lang
    out, err = capsys.readouterr()
    assert out == ""
    assert err == t("cli.screen_invalid", value=value, screens=SCREEN_NAMES) + "\n"
    # Both filled: a misspelt parameter would stay "{…}" in t()'s text as well as in main()'s.
    assert _placeholders(_messages(system)["cli.screen_invalid"]) == {"value", "screens"}
    assert "{" not in err and SCREEN_NAMES in err


def test_invalid_screen_is_reported_in_the_language_that_was_chosen(monkeypatch, capsys):
    # Unlike a wrong --lang, whose chosen language is the mistake, this one is already set and is read in it.
    monkeypatch.setattr(i18n, "system_language", lambda: "hy")
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", "--cli", "--lang=ru", "--screen", "xx"])
    assert wholagged.main() == 2
    assert capsys.readouterr() == ("", _messages("ru")["cli.screen_invalid"].format(value="xx", screens=SCREEN_NAMES) + "\n")


def test_invalid_screen_message_is_read_from_the_catalogue(monkeypatch, capsys):
    monkeypatch.setitem(i18n._catalogues, "en", RUN_EN)  # test English, defined with the run's texts below
    monkeypatch.setattr(i18n, "system_language", lambda: "en")
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", "--cli", "--screen=lagging"])
    assert wholagged.main() == 2
    assert capsys.readouterr() == ("", 'No such screen: "lagging". Pick one of searching, logging-in, lag\n')


def test_a_wrong_language_is_reported_before_a_wrong_screen(monkeypatch, capsys):
    monkeypatch.setattr(i18n, "system_language", lambda: "en")
    monkeypatch.setattr(wholagged, "run_cli", _must_not_be_called)
    monkeypatch.setattr(sys, "argv", ["wholagged", "--cli", "--screen", "yy", "--lang", "xx"])
    assert wholagged.main() == 2
    assert capsys.readouterr() == ("", t("cli.lang_invalid", value="xx", languages="hy, ru, en") + "\n")


# --- a windowed program (the Windows build's wholagged.exe, pythonw): no console to print to (WL-81) ---------


BUILD_WINDOW = "C:/Program Files/wholagged/wholagged.exe"  # the Windows build's two programs (WL-81)
BUILD_TERMINAL = "C:/Program Files/wholagged/wholagged-cli.exe"


def _windowed(monkeypatch, system: str, *args: str, frozen_as: str | None = BUILD_WINDOW,
              stdout: bool = False, stderr: bool = False) -> SimpleNamespace:
    """main() in a program without a console: `sys.stdout` / `sys.stderr` are None unless asked for.

    `frozen_as` is the frozen build's exe (`sys.executable`); None is a plain Python one, like pythonw.
    Returns what happened: the message boxes shown and the CLI runs, filled as main() runs.
    """
    went = SimpleNamespace(boxes=[], cli=[])
    monkeypatch.setattr(i18n, "system_language", lambda: system)
    monkeypatch.setattr(wholagged, "run_cli", lambda screen=None, game=None: went.cli.append(i18n.get_language()) or 0)
    gui = ModuleType("wholagged.gui")
    gui.run_gui = _must_not_be_called
    gui.show_error = went.boxes.append
    monkeypatch.setitem(sys.modules, "wholagged.gui", gui)
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    if frozen_as is not None:
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", frozen_as)
    else:
        monkeypatch.delattr(sys, "frozen", raising=False)
    if not stdout:
        monkeypatch.setattr(sys, "stdout", None)
    if not stderr:
        monkeypatch.setattr(sys, "stderr", None)
    return went


@pytest.mark.parametrize("frozen_as", [BUILD_WINDOW, None], ids=["build", "pythonw"])
@pytest.mark.parametrize("system", ["hy", "ru", "en"])
@pytest.mark.parametrize(("args", "value"), INVALID_LANG_ARGS.values(), ids=INVALID_LANG_ARGS.keys())
def test_invalid_lang_without_a_console_is_shown_in_a_message_box(monkeypatch, system, args, value, frozen_as):
    went = _windowed(monkeypatch, system, *args, frozen_as=frozen_as)
    assert wholagged.main() == 2  # the same usage error, no longer silent
    assert went.boxes == [t("cli.lang_invalid", value=value, languages="hy, ru, en")]
    assert went.cli == []
    assert i18n.get_language() == system  # in the computer's language, as on a console


@pytest.mark.parametrize("frozen_as", [BUILD_WINDOW, None], ids=["build", "pythonw"])
@pytest.mark.parametrize("system", ["hy", "ru", "en"])
def test_invalid_screen_without_a_console_is_shown_in_a_message_box(monkeypatch, system, frozen_as):
    went = _windowed(monkeypatch, system, "--screen", "xx", frozen_as=frozen_as)
    assert wholagged.main() == 2
    assert went.boxes == [t("cli.screen_invalid", value="xx", screens=SCREEN_NAMES)]
    assert went.cli == []


@pytest.mark.parametrize("system", ["hy", "ru", "en"])
def test_cli_in_the_windowed_build_names_the_terminal_program_and_runs_nothing(monkeypatch, system):
    went = _windowed(monkeypatch, system, "--cli")
    assert wholagged.main() == 2
    assert went.boxes == [t("cli.no_console", program="wholagged-cli.exe")]
    assert went.cli == []
    assert "wholagged-cli.exe" in went.boxes[0] and "{" not in went.boxes[0]
    assert _placeholders(_messages(system)["cli.no_console"]) == {"program"}


@pytest.mark.parametrize(
    "frozen_as",
    [None, BUILD_TERMINAL, BUILD_TERMINAL.upper()],
    ids=["pythonw", "terminal-program-without-a-console", "windows-names-ignore-case"],
)
def test_cli_without_a_console_outside_the_windowed_build_runs_as_before(monkeypatch, frozen_as):
    # No terminal program to point at (pythonw), or this is it (started detached): the checks run, as they did.
    went = _windowed(monkeypatch, "en", "--cli", frozen_as=frozen_as)
    assert wholagged.main() == 0
    assert (went.cli, went.boxes) == (["en"], [])


def test_cli_with_only_stderr_tells_it_there_and_shows_no_box(monkeypatch, capsys):
    went = _windowed(monkeypatch, "en", "--cli", stderr=True)  # wholagged.exe --cli 2> err.txt
    assert wholagged.main() == 2
    assert (went.cli, went.boxes) == ([], [])
    assert capsys.readouterr().err == t("cli.no_console", program="wholagged-cli.exe") + "\n"


def test_cli_with_only_stdout_runs(monkeypatch):
    went = _windowed(monkeypatch, "en", "--cli", stdout=True)  # wholagged.exe --cli > out.txt: the CLI writes there
    assert wholagged.main() == 0
    assert (went.cli, went.boxes) == (["en"], [])


def test_terminal_program_is_named_after_the_app():
    assert wholagged.CLI_PROGRAM == f"{wholagged.APP_NAME}-cli.exe"


def test_window_without_a_console_still_opens(monkeypatch):
    went = _windowed(monkeypatch, "en", "--lang", "ru")
    opened = []
    sys.modules["wholagged.gui"].run_gui = lambda game, language: opened.append(i18n.get_language()) or 3
    assert wholagged.main() == 3
    assert (opened, went.boxes, went.cli) == (["ru"], [], [])


def test_usage_error_prints_to_stderr_when_there_is_a_console(monkeypatch, capsys):
    _stand_in_gui(monkeypatch, _must_not_be_called)
    sys.modules["wholagged.gui"].show_error = _must_not_be_called
    assert wholagged.usage_error("bad") == 2
    assert capsys.readouterr() == ("", "bad\n")


def test_usage_error_without_a_console_or_qt_is_still_a_usage_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "wholagged.gui", None)  # importing it raises ImportError, as without PySide6
    monkeypatch.setattr(sys, "stderr", None)
    assert wholagged.usage_error("bad") == 2


# --- placeholders --------------------------------------------------------------------------------


def test_placeholder_is_filled(monkeypatch):
    _use(monkeypatch, "en", {"relay.ping": "{pop}: {ms} ms"})
    assert t("relay.ping", pop="fra", ms=42) == "fra: 42 ms"


def test_format_spec_is_applied_to_a_given_value(monkeypatch):
    _use(monkeypatch, "en", {"relay.ping": "{ms:.0f} ms"})
    assert t("relay.ping", ms=41.6) == "42 ms"


def test_missing_placeholder_stays_visible(monkeypatch):
    _use(monkeypatch, "en", {"relay.ping": "{pop}: {ms} ms"})
    assert t("relay.ping", pop="fra") == "fra: {ms} ms"
    assert t("relay.ping") == "{pop}: {ms} ms"


def test_extra_params_are_ignored(monkeypatch):
    _use(monkeypatch, "en", {"relay.ping": "{ms} ms", "app.title": "wholagged"})
    assert t("relay.ping", ms=7, pop="fra", loss=0.5) == "7 ms"
    assert t("app.title", ms=7) == "wholagged"


def test_double_braces_give_literal_braces(monkeypatch):
    _use(monkeypatch, "en", {"hint.braces": "{{ms}} is {ms}", "hint.literal": "set {{x}}"})
    assert t("hint.braces", ms=5) == "{ms} is 5"
    assert t("hint.literal") == "set {x}"  # unescaped even with no params at all


def test_placeholder_named_key_does_not_clash_with_the_lookup_key(monkeypatch):
    _use(monkeypatch, "en", {"gui.press": "Press {key}"})
    assert t("gui.press", key="Enter") == "Press Enter"


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("{pop}: {pops[0]}", "fra: {pops[0]}"),  # indexed
        ("{pop}: {pops[0].code}", "fra: {pops[0].code}"),  # indexed, then attribute
        ("{pop}: {relay.name}", "fra: {relay.name}"),  # attribute
        ("{pop}: {ms!r}", "fra: {ms!r}"),  # conversion
        ("{pop}: {ms!s:>6}", "fra: {ms!s:>6}"),  # conversion and format spec
        ("{pop}: {ms:.0f} ms", "fra: {ms:.0f} ms"),  # format spec
        ("{pop}: {0}", "fra: {0}"),  # positional
        ("{pop}: {}", "fra: {}"),  # auto-numbered
    ],
)
def test_field_without_a_value_stays_exactly_as_written(monkeypatch, template, expected):
    # `pop` is given and filled, so showing the whole raw template would fail: each field is rendered on its own.
    _use(monkeypatch, "en", {"relay.ping": template})
    assert t("relay.ping", pop="fra") == expected


@pytest.mark.parametrize("template", ["{pops[0]}", "{ms!r}", "{pop.name}", "{0} ms", "ping {ms:.0f} ms"])
def test_text_with_no_values_given_is_shown_as_written(monkeypatch, template):
    _use(monkeypatch, "en", {"relay.ping": template})
    assert t("relay.ping") == template


@pytest.mark.parametrize(
    ("template", "params"),
    [
        ("{ms:.0f} ms", {"ms": "fast"}),  # format spec that doesn't fit the value
        ("{pop}: {ms:.0f} ms", {"pop": "fra", "ms": "x"}),  # the fitting `pop` is not filled in either
        ("{pop}: {pops[5]}", {"pop": "fra", "pops": ["sto"]}),  # index past the end
        ("{pop}: {pops[x]}", {"pop": "fra", "pops": {}}),  # key the mapping doesn't have
        ("{pop}: {relay.name}", {"pop": "fra", "relay": "sto"}),  # attribute the value doesn't have
        ("{pop}: {ms:.0f} ms", {"pop": "fra", "ms": 10**400}),  # OverflowError: int too large for a float
        ("{ms:c}", {"ms": 2**40}),  # OverflowError: not a code point
    ],
)
def test_value_that_does_not_fit_its_field_returns_the_raw_template(monkeypatch, template, params):
    _use(monkeypatch, "en", {"relay.ping": template})
    assert t("relay.ping", **params) == template


@pytest.mark.parametrize(
    ("template", "params"),
    [
        ("ping {ms", {}),  # unbalanced brace
        ("ping ms}", {}),  # lone closing brace
        ("ping {ms", {"ms": 5}),  # unbalanced brace, value given
        ("{pop}: {ms!z}", {"pop": "fra", "ms": 1}),  # unknown conversion
    ],
)
def test_broken_template_returns_the_raw_text_instead_of_raising(monkeypatch, template, params):
    _use(monkeypatch, "en", {"relay.ping": template})
    assert t("relay.ping", **params) == template


# --- fallback order: current language -> en -> the key ------------------------------------------


@pytest.mark.parametrize("lang", ["ru", "hy"])
def test_key_only_in_english_shows_the_english_text(monkeypatch, lang):
    monkeypatch.setitem(i18n._catalogues, "en", {"check.new": "New check: {ms} ms"})
    _use(monkeypatch, lang, {"app.subtitle": "local"})
    assert t("check.new", ms=3) == "New check: 3 ms"  # placeholders are filled in the fallback text too
    assert t("app.subtitle") == "local"


@pytest.mark.parametrize("lang", ["ru", "hy"])
def test_current_language_wins_over_english(monkeypatch, lang):
    monkeypatch.setitem(i18n._catalogues, "en", {"check.dns": "English"})
    _use(monkeypatch, lang, {"check.dns": "local {ms}"})
    assert t("check.dns", ms=1) == "local 1"


@pytest.mark.parametrize("lang", ["ru", "hy"])
def test_empty_translation_falls_back_to_english(monkeypatch, lang):
    monkeypatch.setitem(i18n._catalogues, "en", {"check.new": "New check: {ms} ms"})
    _use(monkeypatch, lang, {"check.new": ""})
    assert t("check.new", ms=3) == "New check: 3 ms"


@pytest.mark.parametrize("lang", ["en", "ru"])
def test_empty_english_text_falls_back_to_the_key(monkeypatch, lang):
    monkeypatch.setitem(i18n._catalogues, "en", {"check.new": ""})
    _use(monkeypatch, lang, {"check.new": ""})  # for "en" this is the same empty English text
    assert t("check.new", ms=3) == "check.new"


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_unknown_key_returns_the_key(lang):
    i18n.set_language(lang)
    assert t("no.such.key") == "no.such.key"
    assert t("no.such.key", ms=1) == "no.such.key"


def test_key_missing_everywhere_returns_the_key_even_if_it_looks_like_a_template(monkeypatch):
    monkeypatch.setitem(i18n._catalogues, "en", {})
    _use(monkeypatch, "ru", {})
    assert t("{ms} ms", ms=5) == "{ms} ms"  # the key is never formatted


# --- the catalogues ------------------------------------------------------------------------------


def test_every_catalogue_module_is_a_known_language():
    modules = {m.name for m in pkgutil.iter_modules(locales.__path__)}
    assert modules == set(i18n.LANGUAGES)
    assert i18n.FALLBACK_LANGUAGE in i18n.LANGUAGES
    assert i18n.DEFAULT_LANGUAGE in i18n.LANGUAGES


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_catalogue_imports_and_maps_strings_to_strings(lang):
    messages = _messages(lang)
    assert type(messages) is dict
    assert messages
    for key, text in messages.items():
        assert type(key) is str and key, key
        assert type(text) is str and text, key


def _placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def _fields(text: str) -> set[tuple[str, str, str | None]]:
    """Each field with its format spec and conversion: `{loss:.0f}` is ("loss", ".0f", None)."""
    return {(name, spec, conv) for _, name, spec, conv in string.Formatter().parse(text) if name is not None}


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_translations_use_the_same_placeholders_as_armenian(lang):
    # locales/__init__.py: placeholders must be the same in every language. parse() also rejects broken templates.
    source = _messages("hy")
    for key, text in _messages(lang).items():
        if key in source:
            assert _placeholders(text) == _placeholders(source[key]), key


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_translations_keep_the_armenian_format_specs(lang):
    # A translation that drops `:.0f` from `{loss:.0f}%` would show "26.666666666666668%".
    source = _messages("hy")
    for key, text in _messages(lang).items():
        if key in source:
            assert _fields(text) == _fields(source[key]), key


# The translations that must have every key: all of them but the Armenian source, a new language too.
COMPLETE_TRANSLATIONS = [lang for lang in i18n.LANGUAGES if lang != "hy"]


@pytest.mark.parametrize("lang", COMPLETE_TRANSLATIONS)
def test_translation_has_exactly_the_armenian_keys(lang):
    source, messages = _messages("hy").keys(), _messages(lang).keys()
    assert sorted(source - messages) == []  # missing: shown in the fallback language, or as the key itself
    assert sorted(messages - source) == []  # extra: a misspelt key, or one the code no longer uses


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_report_advice_names_the_copy_button_as_the_window_shows_it(lang):
    # "Press «Copy report»": a reworded button would send the player looking for a button that isn't there. Read
    # with t(), as shown: a language with only one of the two texts would mix its button with English advice.
    i18n.set_language(lang)
    assert t("gui.copy_report") in t("advice.report_to_isp")


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_verdict_placeholder_names_the_main_button_as_the_window_shows_it(lang):
    i18n.set_language(lang)
    quoted = re.findall(r'["«](.+?)["»]', t("gui.verdict_placeholder"))
    assert quoted == [t("gui.run")]


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_region_advice_points_at_the_relay_check_by_its_title(lang):
    # Not "see above": in the window the verdict sits above the check rows, in the report and the CLI below them.
    i18n.set_language(lang)
    assert t("check.relays.title") in t("advice.nearest_region")


# The whole Armenian block (its full stop "։" too, which looks like a colon), Cyrillic, and the «» that hy and ru use.
NOT_ENGLISH = re.compile(r"[԰-֏Ѐ-ӿ«»]")


def test_english_has_no_armenian_or_cyrillic_characters():
    # English is every language's fallback: a stray character of another script would show up everywhere.
    lines = Path(locales.__file__).with_name("en.py").read_text(encoding="utf-8").splitlines()
    assert [f"{n}: {line.strip()}" for n, line in enumerate(lines, 1) if NOT_ENGLISH.search(line)] == []
    assert NOT_ENGLISH.search(chr(0x589)) and NOT_ENGLISH.search("«")  # the Armenian full stop, the quotes


# Parameters that hold a number of things. `t()` has no plural forms, so in ru and en a count never stands right
# before the noun it counts ("{count} servers" is wrong for 1): a label goes first ("servers: {count}"), or the count
# stands alone in brackets. In Russian a verb or a short adjective right before a count agrees with it too
# ("Ответили 1" is wrong): there the label ends with a colon ("Ответили: {ok} из {total}"). A word that doesn't agree
# with the number may stand next to it ("{ok} of {total}"). Armenian is not checked: its nouns stay singular after a
# number, and its verbs don't agree with it.
COUNTS = {"count", "ok", "total", "sent"}
COUNT_JOINERS = {"of", "из"}
_FIRST_WORD = re.compile(r"\s*([^\W\d_]+)")
_LAST_WORD = re.compile(r"([^\W\d_]+)\s*$")


def _counts_before_a_word(text: str) -> list[str]:
    """Each count field in `text` that is followed by a word, such as `{total} servers`."""
    found, previous = [], None
    for literal, name, _, _ in string.Formatter().parse(text):  # `literal` is the text between `previous` and `name`
        word = _FIRST_WORD.match(literal)
        if previous in COUNTS and word and word[1].lower() not in COUNT_JOINERS:
            found.append(f"{{{previous}}}{literal[: word.end()]}")
        previous = name
    return found


def _counts_after_a_word(text: str) -> list[str]:
    """Each count field in `text` that comes right after a word, such as `Ответили {ok}`."""
    found = []
    for literal, name, _, _ in string.Formatter().parse(text):  # `literal` is the text right before `name`
        word = _LAST_WORD.search(literal)
        if name in COUNTS and word and word[1].lower() not in COUNT_JOINERS:
            found.append(f"{literal[word.start() :]}{{{name}}}")
    return found


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Steam answered ({ms}, {count} login servers)", ["{count} login"]),
        ("Only {ok}/{total} servers reachable", ["{total} servers"]),
        ("{ok} of {total} relays", ["{total} relays"]),
        ("{pop}: {sent}\xa0pings", ["{sent}\xa0pings"]),  # any space, a no-break one too
        ("{ok} из {total} серверов", ["{total} серверов"]),
        ("{count}servers", ["{count}servers"]),
        ("Steam answered ({ms}, login servers: {count})", []),
        ("Internet works ({ok}/{total}, {ms})", []),
        ("{ok} of {total}", []),
        ("Ответили: {ok} из {total}", []),
        ("Median {ms} over the rest", []),  # not a count
        ("{count}", []),
        ("{count} — 5 ms", []),
    ],
)
def test_count_scan_finds_a_count_right_before_a_word(text, found):
    assert _counts_before_a_word(text) == found


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Ответили {ok} из {total}", ["Ответили {ok}"]),
        ("Проверено\xa0{count}", ["Проверено\xa0{count}"]),  # any space, a no-break one too
        ("Доступны только{ok}", ["только{ok}"]),
        ("Ответили: {ok} из {total}", []),
        ("Проверено релеев: {count}", []),
        ("Интернет работает ({ok}/{total}, {ms})", []),
        ("Медиана {ms}", []),  # not a count
        ("{count}", []),
    ],
)
def test_count_scan_finds_a_count_right_after_a_word(text, found):
    assert _counts_after_a_word(text) == found


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_no_count_right_before_a_word(lang):
    found = {key: words for key, text in _messages(lang).items() if (words := _counts_before_a_word(text))}
    assert found == {}


def test_no_russian_count_right_after_a_word():
    # English may: "pings sent {sent}" reads right for any number, a past-tense verb doesn't agree with it.
    found = {key: words for key, text in _messages("ru").items() if (words := _counts_after_a_word(text))}
    assert found == {}


def test_every_count_parameter_is_still_used_by_the_armenian_texts():
    # A count parameter renamed in the code and the catalogues would leave the check above looking for nothing.
    used = set().union(*(_placeholders(text) for text in _messages("hy").values()))
    assert used >= COUNTS


# --- texts moved out of the code -----------------------------------------------------------------


@pytest.mark.parametrize("spec", checks.CHECKS, ids=lambda s: s.key)
def test_check_title_and_hint_are_armenian_catalogue_entries(spec):
    hy = _messages("hy")
    assert (spec.title_key, spec.hint_key) == (f"check.{spec.key}.title", f"check.{spec.key}.hint")
    assert spec.title == hy[spec.title_key].format(title="Dota 2")  # `CHECKS` are the default game's
    assert spec.hint == hy[spec.hint_key]


def test_check_title_and_hint_follow_a_language_switch(monkeypatch):
    spec = checks.CHECKS[0]
    armenian = spec.title, spec.hint
    _use(monkeypatch, "en", {spec.title_key: "Internet", spec.hint_key: "Connects to Cloudflare"})
    assert (spec.title, spec.hint) == ("Internet", "Connects to Cloudflare")  # read when shown, not when built
    i18n.set_language("hy")
    assert (spec.title, spec.hint) == armenian


@pytest.mark.parametrize(
    ("template", "params", "expected"),
    [
        ("{ms:{width}}", {"ms": 5, "width": 4}, "   5"),  # a nested spec works like str.format
        ("{ms:>{width}.1f}", {"ms": 2.25, "width": 6}, "   2.2"),
        ("{ms:{width}}", {"ms": 5}, "{ms:{width}}"),  # the spec's value is missing: the raw template
    ],
)
def test_nested_format_spec(monkeypatch, template, params, expected):
    _use(monkeypatch, "hy", {"k": template})
    assert t("k", **params) == expected


def test_nested_spec_without_its_value_keeps_the_field_even_for_strftime_values(monkeypatch):
    # A date's __format__ accepts any spec, so a half-filled "{w}" spec must never reach it.
    import datetime

    _use(monkeypatch, "hy", {"k": "{day:{w}} / {pop}"})
    assert t("k", day=datetime.date(2026, 11, 22), pop="fra") == "{day:{w}} / fra"


PACKAGE_ROOT = Path(i18n.__file__).parent


def _package_modules() -> list[Path]:
    """Every `.py` file of the app, sub-packages included, except the catalogues in `locales/`.

    Read from disk as text, never imported: gui.py needs PySide6 (and Qt's system libraries on a CI runner).
    """
    paths = sorted(PACKAGE_ROOT.rglob("*.py"))
    return [path for path in paths if "locales" not in path.relative_to(PACKAGE_ROOT).parts]


def _module_id(path: Path) -> str:
    return path.relative_to(PACKAGE_ROOT).as_posix()


def _literal_key_calls() -> list[tuple[str, str, ast.Call]]:
    """Every `t("...")` / `Msg("...")` call with a literal key in the app's code: (where, key, call).

    The AST, not a regex over the text: a docstring example such as i18n's `t("relay.ping", ms=42)` is no call.
    A key built at run time (`t(f"status.{status}")`) is no literal either: a test per enum covers those.
    """
    calls = []
    for path in _package_modules():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
            if not (isinstance(node, ast.Call) and node.args):
                continue
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            first = node.args[0]
            if name in ("t", "Msg") and isinstance(first, ast.Constant) and isinstance(first.value, str):
                calls.append((f"{_module_id(path)}:{node.lineno}", first.value, node))
    return calls


def test_every_key_used_in_the_code_is_in_the_armenian_catalogue():
    calls = _literal_key_calls()
    assert {"check.dns.ok", "check.steam_api.ok", "error.timeout"} <= {key for _, key, _ in calls}  # the scan works
    hy = _messages("hy")
    assert [f"{where}: {key}" for where, key, _ in calls if key not in hy] == []


def test_every_key_used_in_the_code_gets_exactly_its_placeholders():
    # A misspelt parameter leaves "{ms}" on screen and fills nothing; an extra one is silently ignored.
    hy = _messages("hy")
    wrong = []
    for where, key, call in _literal_key_calls():
        if key not in hy or any(kw.arg is None for kw in call.keywords):  # missing (test above) or **params
            continue
        given, needed = {kw.arg for kw in call.keywords}, _placeholders(hy[key])
        if given != needed:
            wrong.append(f"{where}: {key} gets {sorted(given)}, its text uses {sorted(needed)}")
    assert wrong == []


# Every user-facing text of the app has moved to the catalogues (WL-21 … WL-26): not one Armenian letter is left
# in a module outside `locales/`, not even in a comment. The scan finds the modules on disk, so a new one is
# checked without being listed here.
@pytest.mark.parametrize("path", _package_modules(), ids=_module_id)
def test_package_module_has_no_inline_armenian(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert [f"{n}: {line.strip()}" for n, line in enumerate(lines, 1) if ARMENIAN.search(line)] == []


def test_armenian_scan_covers_every_module_of_the_package_and_no_catalogue():
    # An empty scan would pass silently: pytest only skips a test whose parameter list is empty.
    assert PACKAGE_ROOT == Path(wholagged.__file__).parent  # the package the tests import, not another copy
    scanned = {_module_id(path) for path in _package_modules()}
    expected = {"__init__.py", "checks.py", "gui.py", "i18n.py", "icmp.py", "models.py", "report.py", "verdict.py"}
    assert expected <= scanned
    assert [name for name in scanned if name.startswith("locales/")] == []


def test_armenian_scan_reads_the_package_init_and_skips_the_layout_punctuation():
    assert Path(wholagged.__file__).name == "__init__.py"  # the package itself: run_cli() lives in this file
    assert not ARMENIAN.search(f"{wholagged.APP_NAME} 0.3.6 · Dota 2 — [ ! ] → «» …")  # product line, CLI banner
    assert not ARMENIAN.search("▸ ▾ ✓")  # what gui.py adds after the window's words
    assert ARMENIAN.search("Ա") and ARMENIAN.search("և")  # both ends of the range are still found


# --- Msg: a text that can be shown again in another language ------------------------------------


def test_msg_is_the_text_t_gives_and_keeps_its_key_and_params(monkeypatch):
    _use(monkeypatch, "en", {"relay.ping": "{pop}: {ms:.0f} ms"})
    msg = Msg("relay.ping", pop="fra", ms=41.6)
    assert isinstance(msg, str)
    assert msg == t("relay.ping", pop="fra", ms=41.6) == "fra: 42 ms"
    assert msg.key == "relay.ping"
    assert msg.params == {"pop": "fra", "ms": 41.6}
    assert f"[{msg}]" == "[fra: 42 ms]"  # f-strings, joins, the report and Qt labels see the plain text
    details = [msg, "x"]
    assert "\n".join(details) == "fra: 42 ms\nx"  # how the window shows a result's details


def test_msg_param_named_key_does_not_clash_with_its_key(monkeypatch):
    _use(monkeypatch, "en", {"gui.press": "Press {key}"})
    msg = Msg("gui.press", key="Enter")
    assert msg == "Press Enter"
    assert (msg.key, msg.params) == ("gui.press", {"key": "Enter"})


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_msg_with_an_unknown_key_is_the_key_like_t(lang):
    i18n.set_language(lang)
    msg = Msg("no.such.key", ms=1)
    assert msg == t("no.such.key", ms=1) == "no.such.key"
    assert msg.key == "no.such.key"
    assert msg.render() == "no.such.key"


def test_msg_render_follows_a_language_switch_but_the_msg_stays_a_snapshot(monkeypatch):
    monkeypatch.setitem(i18n._catalogues, "en", {"relay.ping": "{pop}: {ms:.0f} ms"})
    _use(monkeypatch, "ru", {"relay.ping": "{pop}: {ms:.0f} мс"})
    msg = Msg("relay.ping", pop="fra", ms=41.6)
    assert msg == "fra: 42 мс"
    i18n.set_language("en")
    assert msg.render() == render(msg) == "fra: 42 ms"  # a number param keeps its format spec
    assert msg == "fra: 42 мс"  # the Msg itself is the text of the moment it was made
    i18n.set_language("ru")
    assert render(msg) == "fra: 42 мс"


PROBE_EN = {"dns": "DNS: {detail}", "probe": "{target} failed ({error})", "error.timeout": "timed out"}
PROBE_RU = {"dns": "DNS: {detail}", "probe": "{target}: ошибка ({error})", "error.timeout": "время вышло"}


def _use_russian_then_english(monkeypatch) -> None:
    monkeypatch.setitem(i18n._catalogues, "en", PROBE_EN)
    _use(monkeypatch, "ru", PROBE_RU)


def test_nested_msg_params_are_rendered_again_in_the_new_language(monkeypatch):
    _use_russian_then_english(monkeypatch)
    word = Msg("error.timeout")
    msg = Msg("dns", detail=Msg("probe", target="Cloudflare", error=word))  # two levels deep
    assert msg == "DNS: Cloudflare: ошибка (время вышло)"
    i18n.set_language("en")
    assert render(msg) == "DNS: Cloudflare failed (timed out)"
    assert msg.params["detail"] == "Cloudflare: ошибка (время вышло)"  # the params stay snapshots too
    assert word == "время вышло"


@pytest.mark.parametrize("value", ["plain text", "", "Բաց թողնվեց", 42, 4.5, None, ["a"]], ids=repr)
def test_render_passes_anything_but_a_msg_through_unchanged(monkeypatch, value):
    _use(monkeypatch, "en", {"plain text": "translated"})  # a plain str is never looked up, even if it is a key
    assert render(value) is value


def test_copied_msg_keeps_its_snapshot_and_can_still_be_rendered(monkeypatch):
    _use_russian_then_english(monkeypatch)
    msg = Msg("probe", target="Cloudflare", error=Msg("error.timeout"))
    i18n.set_language("en")
    copied = copy.deepcopy(msg)  # what dataclasses.asdict() does to a CheckResult's texts
    assert type(copied) is Msg
    assert copied == "Cloudflare: ошибка (время вышло)"  # copying doesn't render it again
    assert (copied.key, copied.params["error"].key) == ("probe", "error.timeout")
    assert copied.render() == "Cloudflare failed (timed out)"


@pytest.mark.parametrize(
    "duplicate",
    [copy.copy, copy.deepcopy, lambda m: pickle.loads(pickle.dumps(m))],  # noqa: S301 - our own bytes
    ids=["copy", "deepcopy", "pickle"],
)
def test_copying_a_msg_never_looks_its_text_up_as_a_key(monkeypatch, duplicate):
    # The text "check.b" is also a key: a copy rebuilt with Msg("check.b") would read "wrong".
    _use(monkeypatch, "en", {"check.a": "check.b", "check.b": "wrong"})
    msg = Msg("check.a", ms=5)
    copied = duplicate(msg)
    assert type(copied) is Msg
    assert copied == "check.b"
    assert (copied.key, copied.params) == ("check.a", {"ms": 5})


# --- a finished run, shown again after a language switch -----------------------------------------

# Test English for every key a run of the seven checks, the runner, the verdict, the report and the CLI use. Each text
# differs from the Armenian one, so a text that wasn't rendered again can't pass by accident.
RUN_EN = {
    "check.gateway.title": "Home network (router)",
    "check.gateway.hint": "Ping, packet loss and jitter to your router",
    "check.internet.title": "Internet connection",
    "check.dns.title": "Name lookup (DNS)",
    "check.steam_api.title": "Steam Web API reachability",
    "check.steam_cm.title": "Steam login servers",
    "check.dota_gc.title": "{title} Game Coordinator status",
    "check.relays.title": "Valve game network",
    "check.probe_failed": "{target} — failed ({error})",
    "check.gateway.not_found": "Couldn't find your router's address",
    "check.gateway.not_found_why": (
        "No default route through a router: the PC isn't connected, "
        "or it dials the internet itself (PPPoE) or through a VPN"
    ),
    "check.gateway.no_route_why": "There is no way to the internet in the routing table: no network, or the dial-up is down",
    "check.gateway.vpn_why": "Everything goes into a VPN; the router under it isn't visible",
    "check.gateway.dial_up": "No router: this PC dials the internet itself",
    "check.gateway.dial_up_why": "PPPoE, L2TP, a modem or a built-in VPN, with no router in between",
    "check.gateway.over_wifi": "The PC is on Wi-Fi",
    "check.gateway.over_cable": "The PC is on a cable",
    "check.gateway.over_vpn": "The traffic goes through a VPN",
    "check.gateway.address": "Router: {ip}",
    "check.gateway.address_hidden": (
        "The first hop isn't a home router: the PC is plugged straight into the provider or uses a VPN "
        "(its address isn't shown)"
    ),
    "check.gateway.no_reply": "The router doesn't answer ping, so the home network can't be measured",
    "check.gateway.quality": "Pings sent: {sent}, loss {loss:.0f}%, average {avg}, jitter {jitter}",
    "check.gateway.lossy": "Packet loss already on the way to the router: {loss:.0f}%",
    "check.gateway.high_ping": "The router answers slowly: usually {ms}",
    "check.gateway.jittery": "Ping to the router is unstable (jitter {jitter})",
    "check.gateway.ok": "Router answers: {ms}, loss {loss:.0f}%, jitter {jitter}",
    "check.gateway.first_hop_no_reply": "The first hop doesn't answer ping, so we can't measure it",
    "check.gateway.first_hop_lossy": "Packet loss already on the way to the first hop: {loss:.0f}%",
    "check.gateway.first_hop_high_ping": "The first hop answers slowly: usually {ms}",
    "check.gateway.first_hop_jittery": "The ping to the first hop jumps around (jitter {jitter})",
    "check.gateway.first_hop_ok": "The first hop answers: {ms}, loss {loss:.0f}%, jitter {jitter}",
    "check.internet.fail": "No internet: could not connect to any outside server",
    "check.internet.ok": "Internet works ({ok}/{total}, {ms})",
    "check.dns.name_failed": "{name} — did not resolve ({error})",
    "check.dns.fail": "DNS doesn't work: no name resolved",
    "check.dns.some_failed": "Some names did not resolve: {names}",
    "check.dns.ok": "All names resolved ({ms})",
    "check.steam_api.server_error": "Steam answered with an error ({error})",
    "check.steam_api.cert_error": "No secure (HTTPS) connection to Steam ({error})",
    "check.steam_api.certificate": "Certificate: {reason}",
    "check.steam_api.unreachable": "Could not reach the Steam Web API ({error})",
    "check.steam_api.empty": "Steam answered, but the login server list is empty",
    "check.steam_api.ok": "Steam Web API answered ({ms}, {count} login servers)",
    "check.steam_api.data_centers": "Nearest data centers: {dcs}",
    "check.steam_cm.fallback": "No login server list, so Steam's web servers are checked instead",
    "check.steam_cm.fail": "Could not connect to any Steam login server",
    "check.steam_cm.web_fail": "Could not connect to any Steam web server",
    "check.steam_cm.ok": "Steam login servers reachable ({ok}/{total}, median {ms})",
    "check.steam_cm.web_ok": "Steam web servers reachable ({ok}/{total}, median {ms})",
    "check.steam_cm.partial": "Only {ok}/{total} servers reachable",
    "check.dota_gc.note": 'Checked indirectly: even when the GC answers, {game} may hang on "{login}"; see steamstat.us',
    "check.dota_gc.down": "{game} GC is not answering ({error})",
    "check.dota_gc.unknown": "Could not check ({error})",
    "check.dota_gc.bad_answer": "Unexpected answer: can't judge",
    "check.dota_gc.ok": "{game} GC answers ({ms})",
    "check.dota_gc.ok_version": "{game} GC answers ({ms}, version {version})",
    "check.dota_gc.updating": "Valve moves the GC to another version ({active} → {deploy}, {ms}); logins may hang",
    "check.dota_gc.client_outdated": "This PC's {game} ({local}) is older than the GC lets in ({minimum}); logins fail",
    "check.relays.list_failed": "Could not get the relay list ({error})",
    "check.relays.empty": "The relay list is empty",
    "check.relays.routing": "Valve's relays don't answer ping, though the rest of the internet does",
    "check.relays.checked": "Relays checked: {count}",
    "check.relays.icmp_blocked": "ICMP ping looks blocked on this network, so the relays can't be checked",
    "check.relays.responded": "Relays that answered: {ok}/{total}",
    "check.relays.quality": "{pop}: {sent} pings, {loss:.0f}% loss, average {avg}, jitter {jitter}",
    "check.relays.lossy": "{loss:.0f}% packet loss: the connection is unstable",
    "check.relays.high_ping": "High ping: {ms} ({pop})",
    "check.relays.jittery": "Unsteady ping (jitter {ms})",
    "check.relays.ok": "Best: {pop}, {ms}, {loss:.0f}% loss",
    "check.skipped_no_internet": "Skipped: no internet",
    "check.internal_error": "Internal error in the check: {error}",
    "error.timeout": "timed out",
    "error.refused": "connection refused",
    "error.reset": "connection reset",
    "error.dns": "name not found",
    "error.local_address": "the name leads to a local address",
    "error.ssl": "TLS error",
    "error.too_big": "answer too big",
    "error.not_json": "answer is not JSON",
    # The verdict: `verdict.decide()` of a finished run.
    "verdict.no_internet.headline": "It's your internet",
    "verdict.no_internet.explanation": "Your PC can't reach any outside server, not just Valve's.",
    "verdict.dns.headline": "It's DNS",
    "verdict.dns.explanation": "The internet works, but Steam's names don't resolve, so {game} can't find Valve's servers.",
    "verdict.dns.explanation_local": "The internet works, but DNS leads Steam's servers into your own network.",
    "verdict.cert.headline": "HTTPS certificate checks fail",
    "verdict.cert.explanation": "The internet works, but the certificate check stops a secure (HTTPS) connection to Steam.",
    "verdict.valve.headline": "Most likely it's Valve's side",
    "verdict.valve.explanation": "You reach Valve's servers, but Valve answers with an error or the {game} GC is silent.",
    "verdict.unreachable.headline": "You can't reach Valve's servers",
    "verdict.unreachable.explanation": "The internet works, but no Steam server could be reached.",
    "verdict.partial.headline": "Some of Valve's servers are closed to you",
    "verdict.partial.explanation": "Some Steam servers answer and some don't: a firewall, a VPN or the provider's routing.",
    "verdict.routing.headline": "The route to Valve's game network is broken",
    "verdict.routing.explanation": "Steam and the internet answer, but Valve's relays don't answer ping.",
    "verdict.lossy.headline": "Connected, but unstable (packet loss)",
    "verdict.lossy.explanation": "Packet loss {loss:.0f}% on the way to Valve's relays: that is the lag and the disconnects.",
    "verdict.high_ping.headline": "Connected, but the ping is high",
    "verdict.high_ping.explanation": "Ping to Valve's nearest relay is {ms}: playable, but you'll feel the lag.",
    "verdict.jittery.headline": "Connected, but the ping jumps around",
    "verdict.jittery.explanation": "Jitter is {jitter}: in a game that feels like rubber-banding.",
    "verdict.pc.headline": "Your network is fine up to Valve",
    "verdict.pc.explanation": "Everything answers: a GC hang is most often Valve's; green on steamstat.us? Then the PC.",
    "verdict.pc.explanation.cs2": "Everything answers: a {game} that can't get on its network is most often Valve's GC.",
    "verdict.pc.explanation.deadlock": "Everything answers: a {game} without its network is most often Valve's GC.",
    # The same verdict for what the player says the game shows (WL-148).
    "verdict.pc.explanation_searching.cs2": "{game} isn't logged in yet: Valve's GC, or a stuck Steam.",
    "verdict.pc.explanation_searching.deadlock": "{game} has no network yet: Valve's GC, or a stuck Steam.",
    "verdict.pc.explanation_logging_in.deadlock": "{game} waits for the login: most often Valve's side.",
    "verdict.pc.explanation_searching": "Dota hasn't reached its GC through Steam yet: Valve's GC, or a stuck Steam.",
    "verdict.pc.explanation_logging_in": "Dota reached the GC and waits for the login: most often Valve's side.",
    "verdict.pc.explanation_lag": "Ping, loss and jitter were normal; a lag can be a short burst the check missed.",
    "verdict.pc.explanation_lag_unmeasured": "The relays weren't measured; a lag can be a short burst the check missed.",
    # Valve is switching the GC to another version (WL-145).
    "verdict.gc_updating.headline": "Valve is updating the {game} GC right now",
    "verdict.gc_updating.explanation": 'Steam answers, but the GC is changing versions: {game} can hang on "{login}".',
    # The Dota installed on this PC is older than the GC lets in (WL-155).
    "verdict.client_outdated.headline": "Your {game} is older than Valve accepts",
    "verdict.client_outdated.explanation": "The GC lets in only a newer Dota than this PC's: logins hang until it's updated.",
    "verdict.client_outdated.explanation.deadlock": "The GC lets in only a newer {game}: no matches until it's updated.",
    # Where the trouble starts, from the home network check (WL-52). {problem} is a relay verdict's whole explanation.
    "verdict.not_connected.headline": "Your PC isn't on any network",
    "verdict.not_connected.explanation": "No router to reach the internet through: no cable, no Wi-Fi, or the dial-up is down.",
    # What the routing table and the adapter tell about the link (WL-170).
    "verdict.no_route.headline": "Your PC has no network",
    "verdict.no_route.explanation": "There is no way out: the cable, the Wi-Fi or the dial-up connection is off.",
    "verdict.dial_up.headline": "The dial-up connection has no internet",
    "verdict.dial_up.explanation": "Your PC dials the internet itself, and nothing answers: that link, or the provider.",
    "verdict.vpn_down.headline": "Your VPN has no internet",
    "verdict.vpn_down.explanation": "Everything goes into a VPN, and nothing answers: the VPN, or the internet under it.",
    "verdict.isp_down.headline_vpn": "The internet stops in the VPN or at the provider",
    "verdict.isp_down.explanation_vpn": "Your router answers, but nothing does through the VPN: it, or the provider's line.",
    "verdict.home_network.headline_wifi": "It starts at home: the Wi-Fi",
    "verdict.home_network.explanation_wifi": "{problem} The router answers badly too, and you reach it over Wi-Fi.",
    "verdict.home_network.headline_cable": "It starts at home: the cable or the router",
    "verdict.home_network.explanation_cable": "{problem} The router answers badly too, although you're on a cable.",
    "verdict.past_router.headline_vpn": "It's past your home network, in the VPN or at the provider",
    "verdict.past_router.explanation_vpn": "{problem} Your router is fine, so it's the VPN or the line under it.",
    "verdict.router_uneven.explanation_cable": (
        "Routers answer their own pings last; lags now and then? The cable. A {game} that hangs is most often Valve's GC."
    ),
    "advice.wifi_to_cable": "You're on Wi-Fi: use a cable or sit closer to the router",
    "advice.redial": "Disconnect that connection and connect it again",
    "advice.call_isp_dialup": "Still nothing? Call your provider or mobile operator",
    "advice.report_if_still": "Still the same? {report_to_isp}",
    "advice.vpn_off_known": "Your traffic goes through a VPN: turn it off and check again",
    "verdict.isp_down.headline": "The internet stops at your provider",
    "verdict.isp_down.explanation": "Your router answers, but nothing past it does: the provider's line is down.",
    "verdict.isp_down.explanation_first_hop": "The first hop answers, but nothing past it does: the provider or a VPN.",
    "verdict.home_network.headline": "It starts at home, between the PC and the router",
    "verdict.home_network.explanation": "{problem} The router answers badly too, so it starts at home: often the Wi-Fi.",
    "verdict.first_hop.headline": "It starts at the provider's first hop",
    "verdict.first_hop.explanation": "{problem} The first hop answers badly too: the provider's or a VPN's equipment.",
    "verdict.past_router.headline": "It's past your home network, at the provider",
    "verdict.past_router.explanation": "{problem} Your router answers fast and loses nothing, so it starts past it.",
    "verdict.past_router.explanation_first_hop": "{problem} The first hop answers fast and loses nothing: it's further on.",
    "verdict.router_uneven.headline": "Valve answers fine; only your router answered unevenly",
    "verdict.router_uneven.headline_first_hop": "Valve answers fine; only the first hop answered unevenly",
    "verdict.router_uneven.explanation": "Routers answer their own pings last; a {game} that hangs is most often Valve's GC.",
    "verdict.router_uneven.explanation_first_hop": (
        "The first hop answered unevenly; a {game} that hangs is most often Valve's GC."
    ),
    "advice.hotspot": "Hotspot test: connect to your phone's mobile internet and check again",
    "advice.steamstat": "Open steamstat.us and look at the Dota 2 Game Coordinator line",
    "advice.steamstat.cs2": "Open steamstat.us and find {game}'s lines",
    "advice.steamstat.deadlock": "Open steamstat.us and find the lines of {game}",
    "advice.report_to_isp": 'Press "Copy report" and send it to your provider\'s support',
    "advice.router_power_cycle": "Switch the router off for 30 seconds and back on",
    "advice.wifi_try_cable": "On Wi-Fi, try a cable or sit closer to the router",
    "advice.call_isp": "Still down after the router restart? Call your provider",
    # The plain keys are Windows' texts; `.macos` and `.linux` are those systems' own (WL-169).
    "advice.dns_change": "Change DNS to 1.1.1.1 and 8.8.8.8",
    "advice.dns_change.macos": "Change DNS to 1.1.1.1 and 8.8.8.8 in System Settings",
    "advice.dns_change.linux": "Change DNS to 1.1.1.1 and 8.8.8.8 in the network settings",
    "advice.dns_flush": "In cmd, run: ipconfig /flushdns",
    "advice.dns_flush.macos": "In Terminal, run: sudo dscacheutil -flushcache",
    "advice.dns_flush.linux": "In a terminal, run: resolvectl flush-caches",
    "advice.dns_vpn_adblock": "Turn off a VPN or an ad-blocking DNS (AdGuard, Pi-hole)",
    "advice.dns_hosts_file": "Remove Steam's lines from the hosts file",
    "advice.dns_hosts_file.macos": "Remove Steam's lines from /etc/hosts in Terminal",
    "advice.dns_hosts_file.linux": "Remove Steam's lines from /etc/hosts as root",
    "advice.cert_clock": "Check the PC's time, date and time zone",
    "advice.cert_antivirus": "Turn off the antivirus's HTTPS scanning for a moment and check again",
    "advice.cert_captive_portal": "On hotel or café Wi-Fi, open a browser and sign in on the network's page",
    "advice.cert_macos_python": 'Python from python.org? Run "Install Certificates.command"',
    "advice.cert_linux_package": "Update the ca-certificates package",
    "advice.steamstat_wait": "{steamstat}; red there too? Just wait",
    "advice.valve_recovers": "Valve usually fixes it within minutes to an hour",
    "advice.after_patch": "This often happens in the first hour after a patch",
    "advice.gc_update_wait": 'Wait 10–15 minutes and start {game} again; in a match, press "Reconnect"',
    "advice.client_update": "Quit Steam completely and start it again: it updates {game} by itself",
    "advice.client_update.macos": "Choose Steam → Quit Steam and start it again: it updates {game} by itself",
    "advice.steamstat_all_red": "{steamstat}; all red? Then it's Valve",
    "advice.if_green_hotspot": "Green there? {hotspot}",
    "advice.vpn_firewall_off": "Turn off the VPN and, for a moment, the antivirus firewall",
    "advice.vpn_firewall_off.macos": "Turn off the VPN and, for a moment, your firewall app",
    "advice.vpn_firewall_off.linux": "Turn off the VPN and, for a moment, the firewall you set up",
    "advice.firewall_allow": "Allow steam.exe and {process} in Windows Firewall",
    "advice.firewall_allow.macos": "Allow Steam and {title} in your firewall app",
    "advice.firewall_allow.linux": "Check that the firewall you set up lets Steam and {title} through",
    "advice.vpn_proxy_off": "Turn off the VPN / proxy",
    "advice.gaming_vpn": "A gaming VPN (route optimizer) can get around a bad route",
    "advice.use_cable": "Use a cable instead of Wi-Fi",
    "advice.close_downloads_torrents": "Close downloads, torrents and streams",
    "advice.close_downloads": "Close downloads and streams",
    "advice.restart_router": "Restart the router",
    "advice.report_if_loss_on_cable": "Packets lost on a cable too? {report_to_isp}",
    "advice.nearest_region": "Pick the nearest region in Dota's matchmaking",
    "advice.nearest_region.cs2": "Lower the ping limit in {game}'s settings",
    "advice.nearest_region.deadlock": "Look which region {game} picked",
    "advice.network_hog": "Check that nobody else is loading the network",
    "advice.steam_restart": "Quit Steam completely (Steam → Exit) and start it again",
    "advice.steam_restart.macos": "Quit Steam completely (Steam → Quit Steam) and start it again",
    "advice.verify_files": "Steam → {title} → Properties → Installed Files → Verify integrity of game files",
    "advice.clear_launch_options": "{title} → Properties → clear the Launch options",
    "advice.vpn_off": "Turn off the VPN if it's on",
    "advice.steam_online": "Make sure Steam itself is online and signed in: {game} needs it",
    "advice.run_during_lag": "Run the check again while the lag is on",
    "advice.run_during_lag.macos": "Cmd+Tab out and run the check again while the lag is on",
    "advice.gc_unchecked": "The GC couldn't be checked directly: {steamstat}",
    "advice.gc_steamstat_first": "{steamstat}; not green there? It's Valve's GC: just wait",
    "advice.relays_icmp_blocked": "Relay ping wasn't checked (ICMP is blocked): packet loss unknown",
    "advice.relays_unchecked": "Relay ping wasn't checked: packet loss unknown",
    "advice.check_connected": "Check that the cable is in, or that the Wi-Fi is on and connected",
    "advice.reconnect_dialup": "Log in with PPPoE or a USB modem? Connect again",
    "advice.check_cable": "Check the network cable: firmly in at both ends, not bent",
    "advice.close_downloads_everywhere": "Close downloads and streams on every device at home",
    "advice.report_if_same_on_cable": "The same on a cable? {report_to_isp}",
    # Whose side it is (`report.side_label()`), the labels of the report and the --cli output (the code adds ": "),
    # the end of the CLI banner, and main()'s error for a wrong --lang.
    "side.you": "Your internet / connection",
    "side.isp": "The provider's route, a VPN or a firewall",
    "side.valve": "Valve's servers",
    "side.pc": "Valve's GC or the PC, not the network",
    "side.client": "Your game, too old for Valve's servers",
    "side.router": "Only the first hop, usually the router, answered unevenly",
    "side.unclear": "Valve or the provider (see the advice)",
    "report.time": "Time",
    "report.system": "System",
    "report.verdict": "VERDICT",
    "report.side": "Whose side",
    "report.advice": "What to do",
    "cli.checking": "checking...",
    "cli.lang_invalid": 'No such language: "{value}". Pick one of {languages}',
    "cli.screen_invalid": 'No such screen: "{value}". Pick one of {screens}',
    "cli.game_invalid": 'No such game: "{value}". Pick one of {games}',
    "cli.no_console": "Window only. For the terminal, run {program}",
    "cli.help.about": "Whose fault is the lag?",
    "cli.help.usage": "How: {program} [options]",
    "cli.help.cli": "No window",
    "cli.help.game": "Which game",
    "cli.help.screen": "What it shows",
    "cli.help.lang": "Which language",
    "cli.help.help": "This text",
    "cli.help.version": "Which version",
    "cli.press_enter": "Enter closes this",
}

# [title, summary, *details] of a check, as shown after the switch.
GATEWAY_TITLE = "Home network (router)"
ROUTER_SHOWN = "Router: 192.168.1.1"  # fakes.ROUTER
ADDRESS_HIDDEN = RUN_EN["check.gateway.address_hidden"]  # a CGNAT or public first hop: never its address
GATEWAY_OK = [
    GATEWAY_TITLE,
    "Router answers: 2 ms, loss 0%, jitter <1 ms",
    ROUTER_SHOWN,
    "Pings sent: 10, loss 0%, average 2 ms, jitter <1 ms",
]
INTERNET_OK = [
    "Internet connection",
    "Internet works (3/3, 12 ms)",
    "Cloudflare (1.1.1.1:443) — 12 ms",
    "Google (8.8.8.8:443) — 12 ms",
    "Quad9 (9.9.9.9:443) — 12 ms",
]
DNS_OK = [
    "Name lookup (DNS)",
    "All names resolved (4 ms)",
    "api.steampowered.com → 1.2.3.4 (4 ms)",
    "steamcommunity.com → 1.2.3.4 (4 ms)",
    "google.com → 1.2.3.4 (4 ms)",
]
STEAM_API_OK = [
    "Steam Web API reachability",
    "Steam Web API answered (120 ms, 5 login servers)",
    "Nearest data centers: fra1, sto1, vie1",
]
CM_LOGIN = [  # pick_cm_targets() of fakes.CM_LIST: the four websockets servers
    "ext1-fra1.steamserver.net:27019 [fra1]",
    "ext2-fra1.steamserver.net:27019 [fra1]",
    "ext1-sto1.steamserver.net:27019 [sto1]",
    "ext1-vie1.steamserver.net:443 [vie1]",
]
CM_WEB = ["store.steampowered.com:443 [web]", "steamcommunity.com:443 [web]", "api.steampowered.com:443 [web]"]
STEAM_CM_OK = [
    "Steam login servers",
    "Steam login servers reachable (4/4, median 35 ms)",
    *[f"{target} — 35 ms" for target in CM_LOGIN],
]
GC_NOTE = 'Checked indirectly: even when the GC answers, Dota may hang on "Logging in…"; see steamstat.us'
DOTA_GC_OK = ["Dota 2 Game Coordinator status", "Dota GC answers (120 ms, version 7001)", GC_NOTE]
RELAY_SITES = [  # fakes.RELAY_MS, fastest first
    "Vienna (vie) — 47 ms",
    "Frankfurt (fra) — 52 ms",
    "Stockholm (sto) — 58 ms",
    "Dubai (dxb) — 71 ms",
    "Singapore (sgp) — 160 ms",
]
RELAYS_OK = [
    "Valve game network",
    "Best: Vienna, 47 ms, 0% loss",
    *RELAY_SITES,
    "Relays that answered: 5/5",
    "Vienna: 10 pings, 0% loss, average 47 ms, jitter <1 ms",
    "Frankfurt: 10 pings, 0% loss, average 52 ms, jitter <1 ms",
    "Stockholm: 10 pings, 0% loss, average 58 ms, jitter <1 ms",
]


def _skipped(title):
    return [title, "Skipped: no internet"]


def _set(name, value):
    return lambda net: setattr(net, name, value)


def _installed(game, version):
    return lambda net: net.clients.update({game.id: version})


def _answer(url, value):
    return lambda net: net.http.update({url: value})


def _all(*breaks):
    def apply(net):
        for one in breaks:
            one(net)

    return apply


RERUN_CASES = {
    "all-ok": (
        lambda net: None,
        {
            "gateway": GATEWAY_OK,
            "internet": INTERNET_OK,
            "dns": DNS_OK,
            "steam_api": STEAM_API_OK,
            "steam_cm": STEAM_CM_OK,
            "dota_gc": DOTA_GC_OK,
            "relays": RELAYS_OK,
        },
    ),
    "no-internet": (
        _set("internet", False),
        {
            "gateway": GATEWAY_OK,  # the router runs first and still answers
            "internet": [
                "Internet connection",
                "No internet: could not connect to any outside server",
                "Cloudflare (1.1.1.1:443) — failed (timed out)",
                "Google (8.8.8.8:443) — failed (timed out)",
                "Quad9 (9.9.9.9:443) — failed (timed out)",
            ],
            "dns": _skipped("Name lookup (DNS)"),
            "steam_api": _skipped("Steam Web API reachability"),
            "steam_cm": _skipped("Steam login servers"),
            "dota_gc": _skipped("Dota 2 Game Coordinator status"),
            "relays": _skipped("Valve game network"),
        },
    ),
    # 0. Home network (the router)
    "router-silent": (
        _set("router_ok", False),
        {
            "gateway": [
                GATEWAY_TITLE,
                "The router doesn't answer ping, so the home network can't be measured",
                ROUTER_SHOWN,
            ],
            "internet": INTERNET_OK,
        },
    ),
    "no-router": (
        _set("gateway", None),
        {
            "gateway": [
                GATEWAY_TITLE,
                "Couldn't find your router's address",
                (
                    "No default route through a router: the PC isn't connected, "
                    "or it dials the internet itself (PPPoE) or through a VPN"
                ),
            ]
        },
    ),
    "router-address-hidden": (
        _set("gateway", "100.64.0.1"),  # CGNAT: the provider's equipment
        {
            "gateway": [
                GATEWAY_TITLE,
                "The first hop answers: 2 ms, loss 0%, jitter <1 ms",
                (
                    "The first hop isn't a home router: the PC is plugged straight into the provider or uses a VPN "
                    "(its address isn't shown)"
                ),
                "Pings sent: 10, loss 0%, average 2 ms, jitter <1 ms",
            ]
        },
    ),
    "first-hop-silent": (
        _all(_set("gateway", "203.0.113.7"), _set("router_ok", False)),
        {"gateway": [GATEWAY_TITLE, "The first hop doesn't answer ping, so we can't measure it", ADDRESS_HIDDEN]},
    ),
    "first-hop-lossy": (
        _all(_set("gateway", "100.64.0.1"), _set("router_loss_every", 4)),
        {
            "gateway": [
                GATEWAY_TITLE,
                "Packet loss already on the way to the first hop: 20%",
                ADDRESS_HIDDEN,
                "Pings sent: 10, loss 20%, average 2 ms, jitter <1 ms",
            ]
        },
    ),
    "first-hop-high-ping": (
        _all(_set("gateway", "100.64.0.1"), _set("router_extra_ms", 60.0)),
        {
            "gateway": [
                GATEWAY_TITLE,
                "The first hop answers slowly: usually 62 ms",
                ADDRESS_HIDDEN,
                "Pings sent: 10, loss 0%, average 62 ms, jitter <1 ms",
            ]
        },
    ),
    "first-hop-jittery": (
        _all(_set("gateway", "100.64.0.1"), _set("router_jitter_ms", 40.0)),
        {
            "gateway": [
                GATEWAY_TITLE,
                "The ping to the first hop jumps around (jitter 40 ms)",
                ADDRESS_HIDDEN,
                "Pings sent: 10, loss 0%, average 22 ms, jitter 40 ms",
            ]
        },
    ),
    "router-one-reply": (
        _set("router_rtts", [2.0]),  # then silence: the deadline stops the series after 5 pings
        {
            "gateway": [
                GATEWAY_TITLE,
                "Packet loss already on the way to the router: 80%",
                ROUTER_SHOWN,
                "Pings sent: 5, loss 80%, average 2 ms, jitter —",
            ]
        },
    ),
    "router-ping-crashes": (
        _set("router_error", RuntimeError("ping 192.168.1.1 failed")),  # only the type is shown
        {"gateway": [GATEWAY_TITLE, "Internal error in the check: RuntimeError", ROUTER_SHOWN]},
    ),
    "router-lossy": (
        _set("router_loss_every", 4),  # the 4th and 8th of 10 pings
        {
            "gateway": [
                GATEWAY_TITLE,
                "Packet loss already on the way to the router: 20%",
                ROUTER_SHOWN,
                "Pings sent: 10, loss 20%, average 2 ms, jitter <1 ms",
            ]
        },
    ),
    "router-high-ping": (
        _set("router_extra_ms", 60.0),
        {
            "gateway": [
                GATEWAY_TITLE,
                "The router answers slowly: usually 62 ms",
                ROUTER_SHOWN,
                "Pings sent: 10, loss 0%, average 62 ms, jitter <1 ms",
            ]
        },
    ),
    "router-jittery": (
        _set("router_jitter_ms", 40.0),  # 2, 42, 2, 42 ... ms
        {
            "gateway": [
                GATEWAY_TITLE,
                "Ping to the router is unstable (jitter 40 ms)",
                ROUTER_SHOWN,
                "Pings sent: 10, loss 0%, average 22 ms, jitter 40 ms",
            ]
        },
    ),
    "dns-broken": (
        _set("dns", False),
        {
            "internet": INTERNET_OK,
            "dns": [
                "Name lookup (DNS)",
                "DNS doesn't work: no name resolved",
                "api.steampowered.com — did not resolve (name not found)",
                "steamcommunity.com — did not resolve (name not found)",
                "google.com — did not resolve (name not found)",
            ],
            "steam_api": [
                "Steam Web API reachability",
                "Could not reach the Steam Web API (timed out)",
                checks.CM_LIST_URL,
            ],
        },
    ),
    "steam-api-name-missing": (
        _set("unresolved", {"api.steampowered.com"}),
        {
            "dns": [
                "Name lookup (DNS)",
                "Some names did not resolve: api.steampowered.com",
                "api.steampowered.com — did not resolve (name not found)",
                "steamcommunity.com → 1.2.3.4 (4 ms)",
                "google.com → 1.2.3.4 (4 ms)",
            ],
            "steam_api": [
                "Steam Web API reachability",
                "Could not reach the Steam Web API (name not found)",
                checks.CM_LIST_URL,
            ],
        },
    ),
    "bad-certificate": (
        _set("cert_ok", False),
        {
            "internet": INTERNET_OK,
            "dns": DNS_OK,
            "steam_api": [
                "Steam Web API reachability",
                "No secure (HTTPS) connection to Steam (TLS error)",
                checks.CM_LIST_URL,
                "Certificate: certificate has expired",
            ],
        },
    ),
    "valve-503": (
        _answer(checks.CM_LIST_URL, 503),
        {"steam_api": ["Steam Web API reachability", "Steam answered with an error (HTTP 503)", checks.CM_LIST_URL]},
    ),
    "empty-server-list": (
        _answer(checks.CM_LIST_URL, {"response": {"serverlist": []}}),
        {"steam_api": ["Steam Web API reachability", "Steam answered, but the login server list is empty"]},
    ),
    # 4. Steam login servers
    "valve-unreachable": (
        _set("tcp_ok", False),
        {
            "steam_cm": [
                "Steam login servers",
                "Could not connect to any Steam web server",
                "No login server list, so Steam's web servers are checked instead",
                *[f"{target} — failed (timed out)" for target in CM_WEB],
            ],
            "dota_gc": ["Dota 2 Game Coordinator status", "Could not check (timed out)", GC_NOTE],
            "relays": ["Valve game network", "Could not get the relay list (timed out)"],
        },
    ),
    "login-list-unusable": (
        _answer(checks.CM_LIST_URL, {"response": {"serverlist": [{"endpoint": "no-port", "dc": "fra1"}]}}),
        {
            "steam_cm": [
                "Steam login servers",
                "Steam web servers reachable (3/3, median 35 ms)",
                "No login server list, so Steam's web servers are checked instead",
                *[f"{target} — 35 ms" for target in CM_WEB],
            ]
        },
    ),
    "login-servers-partly-refused": (
        _set("refused_hosts", {"ext1-fra1.steamserver.net", "ext2-fra1.steamserver.net", "ext1-sto1.steamserver.net"}),
        {
            "steam_cm": [
                "Steam login servers",
                "Only 1/4 servers reachable",
                *[f"{target} — failed (connection refused)" for target in CM_LOGIN[:3]],
                f"{CM_LOGIN[3]} — 35 ms",
            ]
        },
    ),
    "login-servers-all-refused": (
        _set("refused_hosts", {target.split(":")[0] for target in CM_LOGIN}),
        {
            "steam_cm": [
                "Steam login servers",
                "Could not connect to any Steam login server",
                *[f"{target} — failed (connection refused)" for target in CM_LOGIN],
            ]
        },
    ),
    # 5. Dota 2 Game Coordinator
    "gc-without-version": (
        _answer(DOTA2.gc_version_url, {"result": {"success": True}}),
        {"dota_gc": ["Dota 2 Game Coordinator status", "Dota GC answers (120 ms)", GC_NOTE]},
    ),
    "gc-updating": (
        _answer(DOTA2.gc_version_url, {"result": {"success": True, "active_version": "7001", "deploy_version": 7002}}),
        {
            "dota_gc": [
                "Dota 2 Game Coordinator status",
                "Valve moves the GC to another version (7001 → 7002, 120 ms); logins may hang",
                GC_NOTE,
            ]
        },
    ),
    "gc-503": (
        _answer(DOTA2.gc_version_url, 503),
        {"dota_gc": ["Dota 2 Game Coordinator status", "Dota GC is not answering (HTTP 503)", GC_NOTE]},
    ),
    "gc-success-false": (
        _answer(DOTA2.gc_version_url, {"result": {"success": False}}),
        {"dota_gc": ["Dota 2 Game Coordinator status", "Dota GC is not answering (success = false)", GC_NOTE]},
    ),
    "gc-404": (
        _answer(DOTA2.gc_version_url, 404),
        {"dota_gc": ["Dota 2 Game Coordinator status", "Could not check (HTTP 404)", GC_NOTE]},
    ),
    "gc-bad-answer": (
        _answer(DOTA2.gc_version_url, {"result": ["success"]}),
        {"dota_gc": ["Dota 2 Game Coordinator status", "Unexpected answer: can't judge", GC_NOTE]},
    ),
    # 6. Valve's game network
    "relays-lossy": (
        _set("loss_every", 4),  # the 4th and 8th of each relay's 10 quality pings
        {
            "relays": [
                "Valve game network",
                "20% packet loss: the connection is unstable",
                *RELAY_SITES,
                "Relays that answered: 5/5",
                "Vienna: 10 pings, 20% loss, average 47 ms, jitter <1 ms",
                "Frankfurt: 10 pings, 20% loss, average 52 ms, jitter <1 ms",
                "Stockholm: 10 pings, 20% loss, average 58 ms, jitter <1 ms",
            ]
        },
    ),
    "relays-high-ping": (
        _set("relay_extra_ms", 140.0),
        {
            "relays": [
                "Valve game network",
                "High ping: 187 ms (Vienna)",
                "Vienna (vie) — 187 ms",
                "Frankfurt (fra) — 192 ms",
                "Stockholm (sto) — 198 ms",
                "Dubai (dxb) — 211 ms",
                "Singapore (sgp) — 300 ms",
                "Relays that answered: 5/5",
                "Vienna: 10 pings, 0% loss, average 187 ms, jitter <1 ms",
                "Frankfurt: 10 pings, 0% loss, average 192 ms, jitter <1 ms",
                "Stockholm: 10 pings, 0% loss, average 198 ms, jitter <1 ms",
            ]
        },
    ),
    "relays-jittery": (
        _set("relay_jitter_ms", 40.0),  # the first ping to each relay is the plain one
        {
            "relays": [
                "Valve game network",
                "Unsteady ping (jitter 40 ms)",
                *RELAY_SITES,
                "Relays that answered: 5/5",
                "Vienna: 10 pings, 0% loss, average 67 ms, jitter 40 ms",
                "Frankfurt: 10 pings, 0% loss, average 72 ms, jitter 40 ms",
                "Stockholm: 10 pings, 0% loss, average 78 ms, jitter 40 ms",
            ]
        },
    ),
    "relays-silent": (
        _set("relays_ok", False),
        {
            "relays": [
                "Valve game network",
                "Valve's relays don't answer ping, though the rest of the internet does",
                "Relays checked: 5",
            ]
        },
    ),
    "icmp-blocked": (
        _all(_set("relays_ok", False), _set("control_ok", False)),
        {"relays": ["Valve game network", "ICMP ping looks blocked on this network, so the relays can't be checked"]},
    ),
    "relay-list-empty": (
        _answer(DOTA2.relays_url, {"revision": 2, "pops": {}}),
        {"relays": ["Valve game network", "The relay list is empty"]},
    ),
    # The runner: a check that crashes. The error word is a Msg too, so it is rendered again.
    "check-crashes": (
        _answer(DOTA2.gc_version_url, ConnectionResetError()),
        {
            "dota_gc": ["Dota 2 Game Coordinator status", "Internal error in the check: connection reset"],
            "relays": RELAYS_OK,  # the run goes on
        },
    ),
}


@pytest.fixture
def net(monkeypatch):
    return FakeNet().install(monkeypatch)


def _texts(res) -> list[str]:
    return [res.title, res.summary, *res.details]


def test_test_english_uses_the_armenian_keys_and_placeholders():
    hy = _messages("hy")
    assert RUN_EN.keys() <= hy.keys()
    for key, text in RUN_EN.items():
        assert _placeholders(text) == _placeholders(hy[key]), key
        assert _fields(text) == _fields(hy[key]), key  # `{loss:.0f}` keeps its spec
        assert text != hy[key], key


@pytest.mark.parametrize(("breaks", "expected"), RERUN_CASES.values(), ids=RERUN_CASES.keys())
def test_finished_run_is_shown_again_in_the_new_language(net, monkeypatch, breaks, expected):
    breaks(net)
    results = checks.run_checks()  # made in Armenian, like a run that finished before the switch
    made = {key: _texts(results[key]) for key in expected}
    snapshot = {key: [str(text) for text in texts] for key, texts in made.items()}
    for key, (_, summary, *_) in snapshot.items():
        assert ARMENIAN.search(summary), key

    _use(monkeypatch, "en", RUN_EN)
    for key, texts in made.items():
        assert [render(text) for text in texts] == expected[key], key
        assert [str(text) for text in texts] == snapshot[key], key  # the result itself keeps the run's text

    i18n.set_language("hy")
    for key, texts in made.items():
        assert [render(text) for text in texts] == snapshot[key], key  # and back, word for word


def test_every_result_title_is_shown_again_in_the_new_language(net, monkeypatch):
    net.internet = False  # the skipped checks get their titles too
    results = checks.run_checks()
    hy = _messages("hy")
    _use(monkeypatch, "en", RUN_EN)
    for spec in checks.CHECKS:
        title = results[spec.key].title
        assert (title.key, str(title)) == (spec.title_key, hy[spec.title_key].format(title="Dota 2"))
        assert render(title) == RUN_EN[spec.title_key].format(title="Dota 2")


@pytest.mark.parametrize(
    ("breaks", "check", "key"),
    [
        (_set("internet", False), "internet", "error.timeout"),
        (_set("dns", False), "dns", "error.dns"),
        (_set("dns", False), "steam_api", "error.timeout"),
        (_set("unresolved", {"api.steampowered.com"}), "steam_api", "error.dns"),
        (_set("cert_ok", False), "steam_api", "error.ssl"),
        (_set("refused_hosts", {"api.steampowered.com"}), "steam_api", "error.refused"),
        (_set("tcp_ok", False), "steam_cm", "error.timeout"),
        (_set("refused_hosts", {"ext1-fra1.steamserver.net"}), "steam_cm", "error.refused"),
        (_set("unresolved", {"ext1-sto1.steamserver.net"}), "steam_cm", "error.dns"),
        (_set("local_hosts", {"ext1-sto1.steamserver.net"}), "steam_cm", "error.local_address"),
        (_set("tcp_ok", False), "dota_gc", "error.timeout"),
        (_set("tcp_ok", False), "relays", "error.timeout"),
    ],
    ids=[
        "probe-timeout",
        "dns-name",
        "api-timeout",
        "api-name",
        "api-certificate",
        "api-refused",
        "cm-fallback-timeout",
        "cm-refused",
        "cm-name",
        "cm-local-address",
        "gc-timeout",
        "relay-list-timeout",
    ],
)
def test_fake_network_gives_msg_error_words_like_the_real_helpers(net, breaks, check, key):
    breaks(net)
    res = checks.run_checks()[check]
    failed = next(text for text in [res.summary, *res.details] if isinstance(text, Msg) and "error" in text.params)
    word = failed.params["error"]
    assert isinstance(word, Msg)
    assert word.key == key


@pytest.mark.parametrize(
    ("breaks", "check", "summary", "error"),
    [
        (_set("tcp_ok", False), "dota_gc", "check.dota_gc.unknown", "error.timeout"),
        (_set("tcp_ok", False), "relays", "check.relays.list_failed", "error.timeout"),
        (_set("refused_hosts", {"api.steampowered.com"}), "dota_gc", "check.dota_gc.unknown", "error.refused"),
        (_set("refused_hosts", {"api.steampowered.com"}), "relays", "check.relays.list_failed", "error.refused"),
        (_set("cert_ok", False), "dota_gc", "check.dota_gc.unknown", "error.ssl"),
        (_set("cert_ok", False), "relays", "check.relays.list_failed", "error.ssl"),
    ],
    ids=["gc-timeout", "relays-timeout", "gc-refused", "relays-refused", "gc-certificate", "relays-certificate"],
)
def test_http_failure_word_reaches_the_summary_as_a_msg_not_flattened_by_str(net, breaks, check, summary, error):
    # `HttpFailure.message`, not `str(exc)`: a str would be the Armenian word forever.
    breaks(net)
    res = checks.run_checks()[check]
    assert res.summary.key == summary
    word = res.summary.params["error"]
    assert type(word) is Msg
    assert (word.key, word.params) == (error, {})


@pytest.mark.parametrize(
    ("answer", "summary", "error"),
    [(503, "check.dota_gc.down", "HTTP 503"), (404, "check.dota_gc.unknown", "HTTP 404")],
    ids=["503", "404"],
)
def test_http_status_in_a_gc_summary_is_plain_text(net, answer, summary, error):
    net.http[DOTA2.gc_version_url] = answer
    res = checks.run_checks()["dota_gc"]
    assert res.summary.key == summary
    assert res.summary.params["error"] == error
    assert type(res.summary.params["error"]) is str  # no words to translate: no key


@pytest.mark.parametrize(
    ("breaks", "failed", "error"),
    [
        (_set("tcp_ok", False), 3, "error.timeout"),  # the web fallback: no login server list
        (_set("refused_hosts", {"ext1-fra1.steamserver.net", "ext1-vie1.steamserver.net"}), 2, "error.refused"),
        (_set("unresolved", {"ext2-fra1.steamserver.net"}), 1, "error.dns"),
    ],
    ids=["fallback-timeout", "refused", "name"],
)
def test_every_steam_server_probe_failure_is_a_msg_with_a_msg_error_word(net, breaks, failed, error):
    breaks(net)
    res = checks.run_checks()["steam_cm"]
    probes = [d for d in res.details if isinstance(d, Msg) and d.key == "check.probe_failed"]
    assert len(probes) == failed
    for probe in probes:
        assert type(probe.params["error"]) is Msg
        assert probe.params["error"].key == error
    assert all(d.endswith(" ms") for d in res.details if type(d) is str)  # plain text only for "host — 35 ms"


@pytest.mark.parametrize(
    "exc",
    [
        RuntimeError("bug"),
        KeyError("result"),
        ValueError(),
        ConnectionResetError(),
        TimeoutError("timed out"),
        OSError(113, "No route to host"),
    ],
    ids=lambda exc: type(exc).__name__,
)
def test_internal_error_carries_short_error_of_the_exception(net, exc):
    net.http[DOTA2.gc_version_url] = exc  # an exception the check doesn't expect escapes it
    results = checks.run_checks()
    res = results["dota_gc"]
    assert res.status == models.Status.SKIP
    assert res.summary.key == "check.internal_error"
    word, expected = res.summary.params["error"], checks.short_error(exc)
    assert word == expected
    assert type(word) is type(expected)  # a Msg for the errors we have words for, else the system's own text
    if isinstance(expected, Msg):
        assert (word.key, word.params) == (expected.key, expected.params)
    assert results["relays"].status == models.Status.OK  # the run went on


# --- a finished verdict, shown again after a language switch -------------------------------------

STEAMSTAT_EN = RUN_EN["advice.steamstat"]
HOTSPOT_EN = RUN_EN["advice.hotspot"]
REPORT_EN = RUN_EN["advice.report_to_isp"]
PC_ADVICE = [
    "advice.steam_restart",
    "advice.verify_files",
    "advice.clear_launch_options",
    "advice.firewall_allow",
    "advice.vpn_off",
]
PC_ADVICE_EN = [
    "Quit Steam completely (Steam → Exit) and start it again",
    "Steam → Dota 2 → Properties → Installed Files → Verify integrity of game files",
    "Dota 2 → Properties → clear the Launch options",
    "Allow steam.exe and dota2.exe in Windows Firewall",
    "Turn off the VPN if it's on",
]
PC_EN = [
    "Your network is fine up to Valve",
    "Everything answers: a GC hang is most often Valve's; green on steamstat.us? Then the PC.",
]
# The PC verdicts' first tip (after the Wi-Fi one) when the GC answered: it doesn't prove logins work (WL-145).
GC_FIRST = "advice.gc_steamstat_first"
GC_FIRST_EN = f"{STEAMSTAT_EN}; not green there? It's Valve's GC: just wait"
GC_UNCHECKED_EN = f"The GC couldn't be checked directly: {STEAMSTAT_EN}"
CERT_ADVICE = ["advice.cert_clock", "advice.cert_antivirus", "advice.cert_captive_portal"]
CERT_EN = [
    "HTTPS certificate checks fail",
    "The internet works, but the certificate check stops a secure (HTTPS) connection to Steam.",
    "Check the PC's time, date and time zone",
    "Turn off the antivirus's HTTPS scanning for a moment and check again",
    "On hotel or café Wi-Fi, open a browser and sign in on the network's page",
]
VALVE_ADVICE = ["advice.steamstat_wait", "advice.valve_recovers", "advice.after_patch"]
VALVE_EN = [
    "Most likely it's Valve's side",
    "You reach Valve's servers, but Valve answers with an error or the Dota GC is silent.",
    f"{STEAMSTAT_EN}; red there too? Just wait",
    "Valve usually fixes it within minutes to an hour",
    "This often happens in the first hour after a patch",
]
SYSTEMS = {"darwin": "macos", "linux": "linux"}  # sys.platform -> the last part of that system's own keys
# A nested phrase, by the name of its param in the advice that uses it.
NESTED = {"steamstat": "advice.steamstat", "hotspot": "advice.hotspot", "report_to_isp": "advice.report_to_isp"}
WIFI_EN = RUN_EN["advice.wifi_try_cable"]
VPN_OFF_EN = RUN_EN["advice.vpn_off"]
VPN_KNOWN_EN = RUN_EN["advice.vpn_off_known"]
CLOSE_EVERYWHERE_EN = RUN_EN["advice.close_downloads_everywhere"]
POWER_CYCLE_EN = RUN_EN["advice.router_power_cycle"]
CALL_ISP_EN = RUN_EN["advice.call_isp"]
# The relays' problems, as their old verdicts explain them; the router's verdicts (WL-52) nest them whole.
LOSSY_EN = "Packet loss 20% on the way to Valve's relays: that is the lag and the disconnects."  # 20.0, no ".0"
LOSSY_30_EN = "Packet loss 30% on the way to Valve's relays: that is the lag and the disconnects."
HIGH_PING_EN = "Ping to Valve's nearest relay is 187 ms: playable, but you'll feel the lag."
JITTERY_EN = "Jitter is 40 ms: in a game that feels like rubber-banding."
# FakeNet's router answers cleanly by default, which moves no internet to the provider (isp_down) and the relays'
# problems past the router (past_router). The old verdicts are what a router that wasn't measured leaves.
SILENT_ROUTER = _set("router_ok", False)
LOSSY_ROUTER = _set("router_loss_every", 4)
PUBLIC_HOP = _set("gateway", "203.0.113.7")  # the provider's or a VPN's first hop: the verdict says "first hop"


@dataclass(frozen=True)
class VerdictCase:
    breaks: Callable[[FakeNet], None]
    side: Side
    rule: str  # the verdict.<rule>.* keys of the branch
    advice: list[str]  # the advice keys, in order
    english: list[str]  # headline, explanation and advice, rendered again with RUN_EN
    params: dict[str, object] = field(default_factory=dict)  # the explanation's: loss a raw float, times fmt_ms()
    platform: str = "win32"  # sys.platform while decide() runs: some advice is a system's own (WL-169)
    # The relays' problem the explanation nests whole as its `problem` param; `params` are then that Msg's.
    problem: str | None = None
    headline: str = "headline"  # the last part of the headline's and the explanation's keys: a first hop has its own
    explanation: str = "explanation"
    screen: models.Screen | None = None  # what the player says the game shows (WL-148): only the last rule reads it
    game: Game = DOTA2  # the keys above are the plain ones: `own()` gives this game's and this system's

    def own(self, key: str) -> str:
        if key in OWN_TEXTS:
            return self.game.own(key)
        system = SYSTEMS.get(self.platform)
        return f"{key}.{system}" if system in verdict.SYSTEM_TEXTS.get(key, ()) else key

    @property
    def words(self) -> dict[str, str]:
        """The game's words a text may take as params: ours, never Valve's."""
        return {"game": self.game.short, "title": self.game.name, "login": self.game.login, "process": self.game.process}

    def without_words(self, params: dict[str, object]) -> dict[str, object]:
        """A text's other params, after checking that the game's words in it are this game's."""
        assert {name: value for name, value in params.items() if name in self.words}.items() <= self.words.items()
        return {name: value for name, value in params.items() if name not in self.words}


VERDICT_CASES = {
    "no-internet": VerdictCase(
        _all(_set("internet", False), SILENT_ROUTER),  # a silent router can't tell home from the provider (rule 1c)
        Side.YOU,
        "no_internet",
        ["advice.router_power_cycle", "advice.wifi_try_cable", "advice.call_isp"],
        [
            "It's your internet",
            "Your PC can't reach any outside server, not just Valve's.",
            "Switch the router off for 30 seconds and back on",
            "On Wi-Fi, try a cable or sit closer to the router",
            "Still down after the router restart? Call your provider",
        ],
    ),
    "dns-broken": VerdictCase(
        _set("dns", False),
        Side.YOU,
        "dns",
        ["advice.dns_change", "advice.dns_flush", "advice.dns_vpn_adblock"],
        [
            "It's DNS",
            "The internet works, but Steam's names don't resolve, so Dota can't find Valve's servers.",
            "Change DNS to 1.1.1.1 and 8.8.8.8",
            "In cmd, run: ipconfig /flushdns",
            "Turn off a VPN or an ad-blocking DNS (AdGuard, Pi-hole)",
        ],
    ),
    "dns-leads-home": VerdictCase(
        _set("local_hosts", {host for host, _, _ in checks.pick_cm_targets(CM_LIST["response"]["serverlist"])}),
        Side.YOU,
        "dns",
        ["advice.dns_change", "advice.dns_vpn_adblock", "advice.dns_hosts_file", "advice.dns_flush"],
        [
            "It's DNS",
            "The internet works, but DNS leads Steam's servers into your own network.",
            RUN_EN["advice.dns_change"],
            RUN_EN["advice.dns_vpn_adblock"],
            RUN_EN["advice.dns_hosts_file"],
            RUN_EN["advice.dns_flush"],
        ],
        explanation="explanation_local",
    ),
    "bad-certificate": VerdictCase(_set("cert_ok", False), Side.YOU, "cert", CERT_ADVICE, CERT_EN),
    "bad-certificate-on-macos": VerdictCase(
        _set("cert_ok", False),
        Side.YOU,
        "cert",
        [*CERT_ADVICE, "advice.cert_macos_python"],
        [*CERT_EN, 'Python from python.org? Run "Install Certificates.command"'],
        platform="darwin",
    ),
    "valve-503": VerdictCase(_answer(checks.CM_LIST_URL, 503), Side.VALVE, "valve", VALVE_ADVICE, VALVE_EN),
    "gc-down": VerdictCase(
        _answer(DOTA2.gc_version_url, {"result": {"success": False}}), Side.VALVE, "valve", VALVE_ADVICE, VALVE_EN
    ),
    "valve-unreachable": VerdictCase(
        _set("tcp_ok", False),
        Side.UNCLEAR,
        "unreachable",
        ["advice.steamstat_all_red", "advice.if_green_hotspot", "advice.vpn_firewall_off"],
        [
            "You can't reach Valve's servers",
            "The internet works, but no Steam server could be reached.",
            f"{STEAMSTAT_EN}; all red? Then it's Valve",
            f"Green there? {HOTSPOT_EN}",
            "Turn off the VPN and, for a moment, the antivirus firewall",
        ],
    ),
    "login-servers-partly-refused": VerdictCase(
        _set("refused_hosts", {"ext1-fra1.steamserver.net", "ext2-fra1.steamserver.net", "ext1-sto1.steamserver.net"}),
        Side.ISP,
        "partial",
        ["advice.firewall_allow", "advice.vpn_proxy_off", "advice.hotspot", "advice.report_to_isp"],
        [
            "Some of Valve's servers are closed to you",
            "Some Steam servers answer and some don't: a firewall, a VPN or the provider's routing.",
            "Allow steam.exe and dota2.exe in Windows Firewall",
            "Turn off the VPN / proxy",
            HOTSPOT_EN,
            REPORT_EN,
        ],
    ),
    "relays-silent": VerdictCase(
        _set("relays_ok", False),
        Side.ISP,
        "routing",
        ["advice.hotspot", "advice.report_to_isp", "advice.gaming_vpn"],
        [
            "The route to Valve's game network is broken",
            "Steam and the internet answer, but Valve's relays don't answer ping.",
            HOTSPOT_EN,
            REPORT_EN,
            "A gaming VPN (route optimizer) can get around a bad route",
        ],
    ),
    "relays-lossy": VerdictCase(
        _all(_set("loss_every", 4), SILENT_ROUTER),  # can't tell where the loss starts (rule 8d)
        Side.YOU,
        "lossy",
        ["advice.use_cable", "advice.close_downloads_torrents", "advice.restart_router", "advice.report_if_loss_on_cable"],
        [
            "Connected, but unstable (packet loss)",
            "Packet loss 20% on the way to Valve's relays: that is the lag and the disconnects.",  # 20.0, no ".0"
            "Use a cable instead of Wi-Fi",
            "Close downloads, torrents and streams",
            "Restart the router",
            f"Packets lost on a cable too? {REPORT_EN}",
        ],
        params={"loss": 20.0},
    ),
    "relays-high-ping": VerdictCase(
        _all(_set("relay_extra_ms", 140.0), SILENT_ROUTER),
        Side.YOU,
        "high_ping",
        ["advice.nearest_region", "advice.network_hog", "advice.report_to_isp"],
        [
            "Connected, but the ping is high",
            "Ping to Valve's nearest relay is 187 ms: playable, but you'll feel the lag.",
            "Pick the nearest region in Dota's matchmaking",
            "Check that nobody else is loading the network",
            REPORT_EN,
        ],
        params={"ms": "187 ms"},
    ),
    "relays-jittery": VerdictCase(
        _all(_set("relay_jitter_ms", 40.0), SILENT_ROUTER),
        Side.YOU,
        "jittery",
        ["advice.use_cable", "advice.close_downloads", "advice.restart_router"],
        [
            "Connected, but the ping jumps around",
            "Jitter is 40 ms: in a game that feels like rubber-banding.",
            "Use a cable instead of Wi-Fi",
            "Close downloads and streams",
            "Restart the router",
        ],
        params={"jitter": "40 ms"},
    ),
    "gc-updating": VerdictCase(
        _answer(DOTA2.gc_version_url, {"result": {"success": True, "active_version": 7001, "deploy_version": 7002}}),
        Side.VALVE,
        "gc_updating",
        ["advice.gc_update_wait", "advice.valve_recovers", "advice.steamstat", "advice.steam_restart"],
        [
            "Valve is updating the Dota GC right now",
            'Steam answers, but the GC is changing versions: Dota can hang on "Logging in…".',
            'Wait 10–15 minutes and start Dota again; in a match, press "Reconnect"',
            "Valve usually fixes it within minutes to an hour",
            STEAMSTAT_EN,
            PC_ADVICE_EN[0],
        ],
    ),
    "client-outdated": VerdictCase(
        _installed(DOTA2, 7000),  # the PC's Dota is older than the 7001 the fake GC lets in
        Side.CLIENT,
        "client_outdated",
        ["advice.client_update", "advice.verify_files", GC_FIRST],  # steamstat.us last: the version is only a hint
        [
            "Your Dota is older than Valve accepts",
            "The GC lets in only a newer Dota than this PC's: logins hang until it's updated.",
            "Quit Steam completely and start it again: it updates Dota by itself",
            PC_ADVICE_EN[1],
            GC_FIRST_EN,
        ],
    ),
    "all-ok": VerdictCase(lambda net: None, Side.PC, "pc", [GC_FIRST, *PC_ADVICE], [*PC_EN, GC_FIRST_EN, *PC_ADVICE_EN]),
    # --- the same verdict for what the player says Dota shows (WL-148) ---
    "screen-searching": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        ["advice.steam_online", GC_FIRST, "advice.steam_restart", "advice.verify_files", "advice.firewall_allow",
         "advice.vpn_off"],
        [
            PC_EN[0],
            RUN_EN["verdict.pc.explanation_searching"],
            "Make sure Steam itself is online and signed in: Dota needs it",
            GC_FIRST_EN,
            PC_ADVICE_EN[0],
            PC_ADVICE_EN[1],
            PC_ADVICE_EN[3],
            PC_ADVICE_EN[4],
        ],
        explanation="explanation_searching",
        screen=models.Screen.SEARCHING,
    ),
    "screen-logging-in": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        [GC_FIRST, "advice.steam_restart", "advice.verify_files", "advice.vpn_off"],
        [PC_EN[0], RUN_EN["verdict.pc.explanation_logging_in"], GC_FIRST_EN, PC_ADVICE_EN[0], PC_ADVICE_EN[1],
         PC_ADVICE_EN[4]],
        explanation="explanation_logging_in",
        screen=models.Screen.LOGGING_IN,
    ),
    "screen-lag": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        ["advice.run_during_lag", "advice.nearest_region", "advice.close_downloads_everywhere", "advice.wifi_try_cable",
         "advice.vpn_off"],
        [
            PC_EN[0],
            RUN_EN["verdict.pc.explanation_lag"],
            RUN_EN["advice.run_during_lag"],
            RUN_EN["advice.nearest_region"],
            CLOSE_EVERYWHERE_EN,
            WIFI_EN,
            VPN_OFF_EN,
        ],
        explanation="explanation_lag",
        screen=models.Screen.LAG,
    ),
    "screen-lag-relays-unmeasured": VerdictCase(  # ping, loss and jitter aren't "normal" when nothing measured them
        _all(_set("relays_ok", False), _set("control_ok", False)),
        Side.PC,
        "pc",
        ["advice.run_during_lag", "advice.nearest_region", "advice.close_downloads_everywhere", "advice.wifi_try_cable",
         "advice.vpn_off", "advice.relays_icmp_blocked"],
        [
            PC_EN[0],
            RUN_EN["verdict.pc.explanation_lag_unmeasured"],
            RUN_EN["advice.run_during_lag"],
            RUN_EN["advice.nearest_region"],
            CLOSE_EVERYWHERE_EN,
            WIFI_EN,
            VPN_OFF_EN,
            "Relay ping wasn't checked (ICMP is blocked): packet loss unknown",
        ],
        explanation="explanation_lag_unmeasured",
        screen=models.Screen.LAG,
    ),
    "gc-unchecked": VerdictCase(
        _answer(DOTA2.gc_version_url, 404),
        Side.PC,
        "pc",
        ["advice.gc_unchecked", *PC_ADVICE],  # in place of the GC note: the GC wasn't checked at all
        [*PC_EN, GC_UNCHECKED_EN, *PC_ADVICE_EN],
    ),
    "icmp-blocked": VerdictCase(
        _all(_set("relays_ok", False), _set("control_ok", False)),
        Side.PC,
        "pc",
        [GC_FIRST, *PC_ADVICE, "advice.relays_icmp_blocked"],
        [*PC_EN, GC_FIRST_EN, *PC_ADVICE_EN, "Relay ping wasn't checked (ICMP is blocked): packet loss unknown"],
    ),
    "relay-list-empty": VerdictCase(
        _answer(DOTA2.relays_url, {"revision": 2, "pops": {}}),
        Side.PC,
        "pc",
        [GC_FIRST, *PC_ADVICE, "advice.relays_unchecked"],
        [*PC_EN, GC_FIRST_EN, *PC_ADVICE_EN, "Relay ping wasn't checked: packet loss unknown"],
    ),
    "gc-and-relays-unchecked": VerdictCase(
        _all(_answer(DOTA2.gc_version_url, 404), _answer(DOTA2.relays_url, 503)),
        Side.PC,
        "pc",
        ["advice.gc_unchecked", *PC_ADVICE, "advice.relays_unchecked"],
        [
            *PC_EN,
            GC_UNCHECKED_EN,
            *PC_ADVICE_EN,
            "Relay ping wasn't checked: packet loss unknown",
        ],
    ),
    # --- the router tells where the trouble starts (WL-52) ---
    "not-connected": VerdictCase(
        _all(_set("internet", False), _set("gateway", None)),
        Side.YOU,
        "not_connected",
        ["advice.check_connected", "advice.reconnect_dialup", "advice.vpn_off", "advice.router_power_cycle",
         "advice.call_isp"],
        [
            "Your PC isn't on any network",
            "No router to reach the internet through: no cable, no Wi-Fi, or the dial-up is down.",
            "Check that the cable is in, or that the Wi-Fi is on and connected",
            "Log in with PPPoE or a USB modem? Connect again",
            VPN_OFF_EN,
            POWER_CYCLE_EN,
            CALL_ISP_EN,
        ],
    ),
    "no-route": VerdictCase(
        _all(_set("internet", False), _set("gateway", None), _set("no_route", True)),
        Side.YOU,
        "no_route",
        ["advice.check_connected", "advice.reconnect_dialup", "advice.vpn_off", "advice.router_power_cycle",
         "advice.call_isp"],
        [
            "Your PC has no network",
            "There is no way out: the cable, the Wi-Fi or the dial-up connection is off.",
            "Check that the cable is in, or that the Wi-Fi is on and connected",
            "Log in with PPPoE or a USB modem? Connect again",
            VPN_OFF_EN,
            POWER_CYCLE_EN,
            CALL_ISP_EN,
        ],
    ),
    "dial-up-down": VerdictCase(
        _all(_set("internet", False), _set("gateway", None), _set("dial_up", True)),
        Side.YOU,
        "dial_up",
        ["advice.redial", "advice.vpn_off", "advice.call_isp_dialup"],
        [
            "The dial-up connection has no internet",
            "Your PC dials the internet itself, and nothing answers: that link, or the provider.",
            "Disconnect that connection and connect it again",
            VPN_OFF_EN,
            "Still nothing? Call your provider or mobile operator",
        ],
    ),
    "vpn-down": VerdictCase(
        _all(_set("internet", False), _set("gateway", None), _set("vpn", True)),
        Side.YOU,
        "vpn_down",
        ["advice.vpn_off_known", "advice.check_connected", "advice.router_power_cycle", "advice.call_isp"],
        [
            "Your VPN has no internet",
            "Everything goes into a VPN, and nothing answers: the VPN, or the internet under it.",
            VPN_KNOWN_EN,
            "Check that the cable is in, or that the Wi-Fi is on and connected",
            POWER_CYCLE_EN,
            CALL_ISP_EN,
        ],
    ),
    "isp-down-behind-a-vpn": VerdictCase(
        _all(_set("internet", False), _set("vpn", True)),
        Side.ISP,
        "isp_down",
        ["advice.vpn_off_known", "advice.router_power_cycle", "advice.call_isp"],
        [
            "The internet stops in the VPN or at the provider",
            "Your router answers, but nothing does through the VPN: it, or the provider's line.",
            VPN_KNOWN_EN,
            POWER_CYCLE_EN,
            CALL_ISP_EN,
        ],
        headline="headline_vpn",
        explanation="explanation_vpn",
    ),
    "home-wifi": VerdictCase(
        _all(_set("loss_every", 4), LOSSY_ROUTER, _set("wifi", True)),
        Side.YOU,
        "home_network",
        ["advice.wifi_to_cable", "advice.restart_router", "advice.close_downloads_torrents", "advice.vpn_off",
         "advice.report_if_same_on_cable"],
        [
            "It starts at home: the Wi-Fi",
            f"{LOSSY_EN} The router answers badly too, and you reach it over Wi-Fi.",
            "You're on Wi-Fi: use a cable or sit closer to the router",
            "Restart the router",
            "Close downloads, torrents and streams",
            VPN_OFF_EN,
            f"The same on a cable? {REPORT_EN}",
        ],
        params={"loss": 20.0},
        problem="lossy",
        headline="headline_wifi",
        explanation="explanation_wifi",
    ),
    "home-cable": VerdictCase(
        _all(_set("loss_every", 4), LOSSY_ROUTER, _set("wifi", False)),
        Side.YOU,
        "home_network",
        ["advice.check_cable", "advice.restart_router", "advice.close_downloads_torrents", "advice.vpn_off",
         "advice.report_if_still"],
        [
            "It starts at home: the cable or the router",
            f"{LOSSY_EN} The router answers badly too, although you're on a cable.",
            "Check the network cable: firmly in at both ends, not bent",
            "Restart the router",
            "Close downloads, torrents and streams",
            VPN_OFF_EN,
            f"Still the same? {REPORT_EN}",
        ],
        params={"loss": 20.0},
        problem="lossy",
        headline="headline_cable",
        explanation="explanation_cable",
    ),
    "past-router-in-a-vpn": VerdictCase(
        _all(_set("relay_jitter_ms", 40.0), _set("vpn", True), _set("wifi", False)),
        Side.ISP,
        "past_router",
        ["advice.vpn_off_known", "advice.close_downloads_everywhere", "advice.hotspot", "advice.report_to_isp"],
        [
            "It's past your home network, in the VPN or at the provider",
            f"{JITTERY_EN} Your router is fine, so it's the VPN or the line under it.",
            VPN_KNOWN_EN,
            CLOSE_EVERYWHERE_EN,
            HOTSPOT_EN,
            REPORT_EN,
        ],
        params={"jitter": "40 ms"},
        problem="jittery",
        headline="headline_vpn",
        explanation="explanation_vpn",
    ),
    "router-uneven-on-a-cable": VerdictCase(
        _all(LOSSY_ROUTER, _set("wifi", False)),
        Side.ROUTER,
        "router_uneven",
        ["advice.check_cable", GC_FIRST, *PC_ADVICE],
        [
            "Valve answers fine; only your router answered unevenly",
            "Routers answer their own pings last; lags now and then? The cable. A Dota that hangs is most often Valve's GC.",
            "Check the network cable: firmly in at both ends, not bent",
            GC_FIRST_EN,
            *PC_ADVICE_EN,
        ],
        explanation="explanation_cable",
    ),
    "isp-down": VerdictCase(
        _set("internet", False),  # the router still answers
        Side.ISP,
        "isp_down",
        ["advice.router_power_cycle", "advice.vpn_proxy_off", "advice.call_isp"],
        [
            "The internet stops at your provider",
            "Your router answers, but nothing past it does: the provider's line is down.",
            POWER_CYCLE_EN,
            "Turn off the VPN / proxy",
            CALL_ISP_EN,
        ],
    ),
    "isp-down-first-hop": VerdictCase(
        _all(_set("internet", False), PUBLIC_HOP),
        Side.ISP,
        "isp_down",
        ["advice.router_power_cycle", "advice.vpn_proxy_off", "advice.call_isp"],
        [
            "The internet stops at your provider",
            "The first hop answers, but nothing past it does: the provider or a VPN.",
            POWER_CYCLE_EN,
            "Turn off the VPN / proxy",
            CALL_ISP_EN,
        ],
        explanation="explanation_first_hop",
    ),
    "home-network": VerdictCase(
        _all(_set("loss_every", 4), LOSSY_ROUTER),
        Side.YOU,
        "home_network",
        ["advice.wifi_try_cable", "advice.restart_router", "advice.close_downloads_torrents", "advice.vpn_off",
         "advice.report_if_same_on_cable"],
        [
            "It starts at home, between the PC and the router",
            f"{LOSSY_EN} The router answers badly too, so it starts at home: often the Wi-Fi.",
            WIFI_EN,
            "Restart the router",
            "Close downloads, torrents and streams",
            VPN_OFF_EN,
            f"The same on a cable? {REPORT_EN}",
        ],
        params={"loss": 20.0},
        problem="lossy",
    ),
    "first-hop": VerdictCase(
        _all(_set("relay_jitter_ms", 40.0), LOSSY_ROUTER, PUBLIC_HOP),
        Side.ISP,
        "first_hop",
        ["advice.close_downloads_everywhere", "advice.vpn_off", "advice.check_cable", "advice.hotspot",
         "advice.report_to_isp"],
        [
            "It starts at the provider's first hop",
            f"{JITTERY_EN} The first hop answers badly too: the provider's or a VPN's equipment.",
            CLOSE_EVERYWHERE_EN,
            VPN_OFF_EN,
            "Check the network cable: firmly in at both ends, not bent",
            HOTSPOT_EN,
            REPORT_EN,
        ],
        params={"jitter": "40 ms"},
        problem="jittery",
    ),
    "past-router": VerdictCase(
        # The router answers every ping, and 30 % would have shown there (20 % could slip past 10 pings: rule 8d).
        _set("loss_every", 3),
        Side.ISP,
        "past_router",
        ["advice.close_downloads_everywhere", "advice.wifi_try_cable", "advice.vpn_off", "advice.hotspot",
         "advice.report_to_isp"],
        [
            "It's past your home network, at the provider",
            f"{LOSSY_30_EN} Your router answers fast and loses nothing, so it starts past it.",
            CLOSE_EVERYWHERE_EN,
            WIFI_EN,
            VPN_OFF_EN,
            HOTSPOT_EN,
            REPORT_EN,
        ],
        params={"loss": 30.0},
        problem="lossy",
    ),
    "past-first-hop-high-ping": VerdictCase(
        _all(_set("relay_extra_ms", 140.0), PUBLIC_HOP),
        Side.ISP,
        "past_router",
        ["advice.close_downloads_everywhere", "advice.nearest_region", "advice.wifi_try_cable", "advice.vpn_off",
         "advice.hotspot", "advice.report_to_isp"],
        [
            "It's past your home network, at the provider",
            f"{HIGH_PING_EN} The first hop answers fast and loses nothing: it's further on.",
            CLOSE_EVERYWHERE_EN,
            "Pick the nearest region in Dota's matchmaking",  # only for a high ping
            WIFI_EN,
            VPN_OFF_EN,
            HOTSPOT_EN,
            REPORT_EN,
        ],
        params={"ms": "187 ms"},
        problem="high_ping",
        explanation="explanation_first_hop",
    ),
    "router-uneven": VerdictCase(
        LOSSY_ROUTER,  # and nothing past it suffers
        Side.ROUTER,
        "router_uneven",
        ["advice.wifi_try_cable", GC_FIRST, *PC_ADVICE],
        [
            "Valve answers fine; only your router answered unevenly",
            "Routers answer their own pings last; a Dota that hangs is most often Valve's GC.",
            WIFI_EN,
            GC_FIRST_EN,
            *PC_ADVICE_EN,
        ],
    ),
    "router-uneven-first-hop": VerdictCase(
        _all(LOSSY_ROUTER, PUBLIC_HOP),
        Side.ROUTER,
        "router_uneven",
        [GC_FIRST, *PC_ADVICE],  # no Wi-Fi tip: a cable to the provider's own equipment is not the user's Wi-Fi
        [
            "Valve answers fine; only the first hop answered unevenly",
            "The first hop answered unevenly; a Dota that hangs is most often Valve's GC.",
            GC_FIRST_EN,
            *PC_ADVICE_EN,
        ],
        headline="headline_first_hop",
        explanation="explanation_first_hop",
    ),
    # --- the texts CS2 and Deadlock have of their own (WL-168), a case for each ---
    "cs2-all-ok": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        [GC_FIRST, *PC_ADVICE],
        [
            PC_EN[0],
            "Everything answers: a CS2 that can't get on its network is most often Valve's GC.",
            "Open steamstat.us and find CS2's lines; not green there? It's Valve's GC: just wait",
            PC_ADVICE_EN[0],
            "Steam → Counter-Strike 2 → Properties → Installed Files → Verify integrity of game files",
            "Counter-Strike 2 → Properties → clear the Launch options",
            "Allow steam.exe and cs2.exe in Windows Firewall",
            VPN_OFF_EN,
        ],
        game=CS2,
    ),
    "cs2-connecting": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        ["advice.steam_online", GC_FIRST, "advice.steam_restart", "advice.verify_files", "advice.firewall_allow",
         "advice.vpn_off"],
        [
            PC_EN[0],
            "CS2 isn't logged in yet: Valve's GC, or a stuck Steam.",
            "Make sure Steam itself is online and signed in: CS2 needs it",
            "Open steamstat.us and find CS2's lines; not green there? It's Valve's GC: just wait",
            PC_ADVICE_EN[0],
            "Steam → Counter-Strike 2 → Properties → Installed Files → Verify integrity of game files",
            "Allow steam.exe and cs2.exe in Windows Firewall",
            VPN_OFF_EN,
        ],
        explanation="explanation_searching",
        screen=models.Screen.SEARCHING,
        game=CS2,
    ),
    "cs2-high-ping": VerdictCase(
        _all(_set("relay_extra_ms", 140.0), SILENT_ROUTER),
        Side.YOU,
        "high_ping",
        ["advice.nearest_region", "advice.network_hog", "advice.report_to_isp"],
        [
            "Connected, but the ping is high",
            HIGH_PING_EN,
            "Lower the ping limit in CS2's settings",
            "Check that nobody else is loading the network",
            REPORT_EN,
        ],
        params={"ms": "187 ms"},
        game=CS2,
    ),
    "deadlock-all-ok": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        [GC_FIRST, *PC_ADVICE],
        [
            PC_EN[0],
            "Everything answers: a Deadlock without its network is most often Valve's GC.",
            "Open steamstat.us and find the lines of Deadlock; not green there? It's Valve's GC: just wait",
            PC_ADVICE_EN[0],
            "Steam → Deadlock → Properties → Installed Files → Verify integrity of game files",
            "Deadlock → Properties → clear the Launch options",
            "Allow steam.exe and deadlock.exe in Windows Firewall",
            VPN_OFF_EN,
        ],
        game=DEADLOCK,
    ),
    "deadlock-not-connected": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        ["advice.steam_online", GC_FIRST, "advice.steam_restart", "advice.verify_files", "advice.firewall_allow",
         "advice.vpn_off"],
        [
            PC_EN[0],
            "Deadlock has no network yet: Valve's GC, or a stuck Steam.",
            "Make sure Steam itself is online and signed in: Deadlock needs it",
            "Open steamstat.us and find the lines of Deadlock; not green there? It's Valve's GC: just wait",
            PC_ADVICE_EN[0],
            "Steam → Deadlock → Properties → Installed Files → Verify integrity of game files",
            "Allow steam.exe and deadlock.exe in Windows Firewall",
            VPN_OFF_EN,
        ],
        explanation="explanation_searching",
        screen=models.Screen.SEARCHING,
        game=DEADLOCK,
    ),
    "deadlock-logging-in": VerdictCase(
        lambda net: None,
        Side.PC,
        "pc",
        [GC_FIRST, "advice.steam_restart", "advice.verify_files", "advice.vpn_off"],
        [
            PC_EN[0],
            "Deadlock waits for the login: most often Valve's side.",
            "Open steamstat.us and find the lines of Deadlock; not green there? It's Valve's GC: just wait",
            PC_ADVICE_EN[0],
            "Steam → Deadlock → Properties → Installed Files → Verify integrity of game files",
            VPN_OFF_EN,
        ],
        explanation="explanation_logging_in",
        screen=models.Screen.LOGGING_IN,
        game=DEADLOCK,
    ),
    "deadlock-high-ping": VerdictCase(
        _all(_set("relay_extra_ms", 140.0), SILENT_ROUTER),
        Side.YOU,
        "high_ping",
        ["advice.nearest_region", "advice.network_hog", "advice.report_to_isp"],
        [
            "Connected, but the ping is high",
            HIGH_PING_EN,
            "Look which region Deadlock picked",
            "Check that nobody else is loading the network",
            REPORT_EN,
        ],
        params={"ms": "187 ms"},
        game=DEADLOCK,
    ),
    "deadlock-outdated": VerdictCase(
        _installed(DEADLOCK, 7000),
        Side.CLIENT,
        "client_outdated",
        ["advice.client_update", "advice.verify_files", GC_FIRST],
        [
            "Your Deadlock is older than Valve accepts",
            "The GC lets in only a newer Deadlock: no matches until it's updated.",
            "Quit Steam completely and start it again: it updates Deadlock by itself",
            "Steam → Deadlock → Properties → Installed Files → Verify integrity of game files",
            "Open steamstat.us and find the lines of Deadlock; not green there? It's Valve's GC: just wait",
        ],
        game=DEADLOCK,
    ),
}


def _on(platform: str, name: str) -> VerdictCase:
    """The case `name` on another system: the same rule and order of advice, in that system's own texts."""
    case = replace(VERDICT_CASES[name], platform=platform)
    advice = [
        RUN_EN[case.own(key)].format(**case.words) if key in verdict.SYSTEM_TEXTS else line
        for key, line in zip(case.advice, case.english[2:], strict=True)
    ]
    return replace(case, english=[*case.english[:2], *advice])


# Between them, these give every text that is macOS's or Linux's own (WL-169).
VERDICT_CASES |= {
    "bad-certificate-on-linux": VerdictCase(
        _set("cert_ok", False),
        Side.YOU,
        "cert",
        [*CERT_ADVICE, "advice.cert_linux_package"],
        [*CERT_EN, "Update the ca-certificates package"],
        platform="linux",
    ),
    "dns-leads-home-on-macos": _on("darwin", "dns-leads-home"),
    "dns-leads-home-on-linux": _on("linux", "dns-leads-home"),
    "valve-unreachable-on-macos": _on("darwin", "valve-unreachable"),
    "valve-unreachable-on-linux": _on("linux", "valve-unreachable"),
    "all-ok-on-macos": _on("darwin", "all-ok"),
    "cs2-all-ok-on-linux": _on("linux", "cs2-all-ok"),
    "client-outdated-on-macos": _on("darwin", "client-outdated"),
    "screen-lag-on-macos": _on("darwin", "screen-lag"),
}


def _run(net, case: VerdictCase) -> dict[str, models.CheckResult]:
    """The checks with the case's break, in the current language."""
    case.breaks(net)
    return checks.run_checks(game=case.game)


def _decide(monkeypatch, case: VerdictCase, results: dict[str, models.CheckResult]) -> models.Verdict:
    with monkeypatch.context() as patch:  # only decide() sees the case's platform; the checks don't depend on it
        patch.setattr(sys, "platform", case.platform)
        return verdict.decide(results, case.screen, case.game)


def _verdict_texts(made: models.Verdict) -> list[str]:
    return [made.headline, made.explanation, *made.advice]


def test_verdict_cases_cover_every_rule_and_every_piece_of_advice():
    hy = _messages("hy")
    rules = {key.split(".")[1] for key in hy if key.startswith("verdict.")}
    # 11, the GC switching versions (WL-145), an outdated Dota (WL-155), the router's six (WL-52), and what the routing
    # table says when there is no router (WL-170)
    assert len(rules) == 22
    assert {case.rule for case in VERDICT_CASES.values()} == rules
    shown = {case.own(f"verdict.{case.rule}.{part}") for case in VERDICT_CASES.values() for part in (case.headline, case.explanation)}
    assert shown == {key for key in hy if key.startswith("verdict.")}  # the first hop's own wordings too
    assert {case.problem for case in VERDICT_CASES.values()} - {None} == {"lossy", "high_ping", "jittery"}  # each nested
    given = {case.own(key) for case in VERDICT_CASES.values() for key in (*case.advice, *NESTED.values())}
    assert given == {key for key in hy if key.startswith("advice.")}
    assert {key for key in hy if key.startswith(("verdict.", "advice."))} <= RUN_EN.keys()  # test English for all


@pytest.mark.parametrize("case", VERDICT_CASES.values(), ids=VERDICT_CASES.keys())
def test_every_verdict_text_is_a_msg_with_the_key_of_its_rule(net, monkeypatch, case):
    made = _decide(monkeypatch, case, _run(net, case))
    hy = _messages("hy")
    assert made.side == case.side
    texts = _verdict_texts(made)
    assert [type(text) for text in texts] == [Msg] * len(texts)
    assert made.headline.key == f"verdict.{case.rule}.{case.headline}"
    assert made.explanation.key == case.own(f"verdict.{case.rule}.{case.explanation}")
    assert case.without_words(made.headline.params) == {}
    assert str(made.headline) == hy[made.headline.key].format(**case.words)
    explained = made.explanation
    if case.problem:  # the relays' problem, nested whole: a Msg kept with its key and params, never flattened
        assert list(explained.params) == ["problem"]
        explained = explained.params["problem"]
        assert type(explained) is Msg
        assert explained.key == f"verdict.{case.problem}.explanation"
        assert explained in made.explanation
    assert case.without_words(explained.params) == case.params
    for name, value in explained.params.items():  # loss raw for `{loss:.0f}`; times are fmt_ms() text
        assert type(value) is (float if name == "loss" else str), name
    assert [tip.key for tip in made.advice] == [case.own(key) for key in case.advice]
    for tip in made.advice:
        phrases = case.without_words(tip.params)
        for name, phrase in phrases.items():  # a phrase inside the advice is a Msg, never glued on with `+`
            assert type(phrase) is Msg, (tip.key, name)
            assert (phrase.key, case.without_words(phrase.params)) == (case.own(NESTED[name]), {}), (tip.key, name)
            assert phrase in tip
        if not phrases:
            assert str(tip) == hy[tip.key].format(**case.words)


@pytest.mark.parametrize("case", VERDICT_CASES.values(), ids=VERDICT_CASES.keys())
def test_finished_verdict_is_shown_again_in_the_new_language(net, monkeypatch, case):
    made = _decide(monkeypatch, case, _run(net, case))  # in Armenian, like a verdict shown before the switch
    texts = _verdict_texts(made)
    snapshot = [str(text) for text in texts]
    assert ARMENIAN.search(snapshot[0]) and ARMENIAN.search(snapshot[1])

    _use(monkeypatch, "en", RUN_EN)
    assert [render(text) for text in texts] == case.english
    assert [str(text) for text in texts] == snapshot  # the verdict itself keeps the text of its run

    i18n.set_language("hy")
    assert [render(text) for text in texts] == snapshot  # and back, word for word


@pytest.mark.parametrize("case", VERDICT_CASES.values(), ids=VERDICT_CASES.keys())
def test_verdict_made_after_a_switch_is_in_the_new_language_without_render(net, monkeypatch, case):
    # The shared phrases (steamstat, hotspot, report_to_isp) are made in decide(). Made once at import, they would
    # stay Armenian inside English advice; render() would hide that, so this reads the plain text.
    results = _run(net, case)  # the checks ran in Armenian
    _use(monkeypatch, "en", RUN_EN)
    made = _decide(monkeypatch, case, results)
    assert [str(text) for text in _verdict_texts(made)] == case.english


@pytest.mark.parametrize("case", VERDICT_CASES.values(), ids=VERDICT_CASES.keys())
def test_finished_verdict_reads_whole_in_every_real_language(net, monkeypatch, case):
    # The real catalogues, not the test English: each text, the nested problem and phrases too, is filled in.
    made = _decide(monkeypatch, case, _run(net, case))
    texts = _verdict_texts(made)
    for lang in i18n.LANGUAGES:
        i18n.set_language(lang)
        catalogue = _messages(lang)
        shown = [render(text) for text in texts]
        for text, line in zip(texts, shown, strict=True):
            assert catalogue.get(text.key), (lang, text.key)  # its own translation, not English's or the key
            assert line.strip() and len(line.splitlines()) == 1, (lang, text.key)
            assert "{" not in line and "}" not in line, (lang, text.key)
            assert text.key not in line, (lang, text.key)
        if lang != "hy":
            assert not ARMENIAN.search("\n".join(shown)), lang
        if lang == "en":
            assert not CYRILLIC.search("\n".join(shown))
        if case.problem:
            assert render(made.explanation.params["problem"]) in shown[1], lang  # in this language, not the run's


# The advice that is a system's own (WL-169): `verdict.SYSTEM_TEXTS` says which, the catalogues hold the texts.

WINDOWS_ONLY = re.compile(r"windows|ipconfig|\.exe|\bcmd\b(?!\+)", re.IGNORECASE)  # Cmd+Tab is the Mac's


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_the_catalogue_has_every_systems_own_text_and_no_other(lang):
    messages = _messages(lang)
    own = {f"{key}.{system}" for key, systems in verdict.SYSTEM_TEXTS.items() for system in systems}
    assert {key for key in messages if key.endswith((".macos", ".linux"))} == own
    assert messages.keys() >= verdict.SYSTEM_TEXTS.keys()  # the plain ones: Windows'
    assert not verdict.SYSTEM_TEXTS.keys() & OWN_TEXTS  # no text is chosen by the game and by the system
    # What the test below looks for is there in Windows' own texts.
    assert {key for key in verdict.SYSTEM_TEXTS if WINDOWS_ONLY.search(messages[key])} == {
        "advice.dns_change", "advice.dns_flush", "advice.dns_hosts_file", "advice.firewall_allow",
    }


@pytest.mark.parametrize(
    ("platform", "system"), [("win32", None), ("darwin", "macos"), ("linux", "linux"), ("freebsd14", "linux")]
)
def test_each_system_gets_its_own_text_where_there_is_one_and_windows_the_plain_key(monkeypatch, platform, system):
    monkeypatch.setattr(sys, "platform", platform)
    assert {key: verdict.for_system(key) for key in verdict.SYSTEM_TEXTS} == {
        key: f"{key}.{system}" if system in own else key for key, own in verdict.SYSTEM_TEXTS.items()
    }


WINDOWS_CASES = {name: case for name, case in VERDICT_CASES.items() if case.platform == "win32"}  # every network once


@pytest.mark.parametrize("case", WINDOWS_CASES.values(), ids=WINDOWS_CASES.keys())
def test_no_advice_on_macos_or_linux_names_what_only_windows_has(net, monkeypatch, case):
    results = _run(net, case)
    macos, linux, freebsd = (
        _decide(monkeypatch, replace(case, platform=platform), results) for platform in ("darwin", "linux", "freebsd14")
    )
    assert freebsd == linux
    for lang in i18n.LANGUAGES:
        i18n.set_language(lang)
        shown = [render(text) for made in (macos, linux) for text in _verdict_texts(made)]
        assert [text for text in shown if WINDOWS_ONLY.search(text)] == [], lang


PAST_ROUTER = "verdict.past_router.explanation"  # a clean router nests the relays' explanation whole (rule 8c)


@pytest.mark.parametrize(
    ("breaks", "nested_in", "params", "english", "number"),
    [
        # The relays' explanation itself (rule 8d: the router wasn't measured).
        pytest.param(_all(_set("loss_every", 4), SILENT_ROUTER), None, {"loss": 20.0},
                     "Packet loss 20% on the way to Valve's relays", "20", id="loss"),  # `{loss:.0f}`
        pytest.param(_all(_set("relay_extra_ms", 140.4), SILENT_ROUTER), None, {"ms": "187 ms"},
                     "Ping to Valve's nearest relay is 187 ms:", "187", id="ping"),  # 187.4
        pytest.param(_all(_set("relay_jitter_ms", 40.6), SILENT_ROUTER), None, {"jitter": "41 ms"},
                     "Jitter is 41 ms:", "41", id="jitter"),  # fmt_ms(40.6)
        # Nested in past_router's: 30 % loss, since 20 % could slip past the router's 10 pings.
        pytest.param(_set("loss_every", 3), PAST_ROUTER, {"loss": 30.0},
                     "Packet loss 30% on the way to Valve's relays", "30", id="loss-nested-past-a-clean-router"),
        pytest.param(_set("relay_extra_ms", 140.4), PAST_ROUTER, {"ms": "187 ms"},
                     "Ping to Valve's nearest relay is 187 ms:", "187", id="ping-nested-past-a-clean-router"),
        pytest.param(_set("relay_jitter_ms", 40.6), PAST_ROUTER, {"jitter": "41 ms"},
                     "Jitter is 41 ms:", "41", id="jitter-nested-past-a-clean-router"),
    ],
)
def test_verdict_numbers_have_no_decimals_in_any_language(net, monkeypatch, breaks, nested_in, params, english, number):
    breaks(net)
    made = verdict.decide(checks.run_checks())
    told = made.explanation
    if nested_in:  # WL-52 nests the relays' explanation whole: its numbers must read the same in there
        assert (made.explanation.key, list(made.explanation.params)) == (nested_in, ["problem"])
        told = made.explanation.params["problem"]
    assert told.params == params  # loss raw for the template's `:.0f`; times are fmt_ms() text
    assert [type(value) for value in told.params.values()] == [type(value) for value in params.values()]
    assert not re.search(r"\d[.,]\d", made.explanation)
    for lang in i18n.LANGUAGES:  # the real catalogues
        i18n.set_language(lang)
        text = render(made.explanation)
        assert number in text, lang
        assert not re.search(r"\d[.,]\d", text), lang
    _use(monkeypatch, "en", RUN_EN)
    text = render(made.explanation)
    assert text.startswith(english)
    assert not re.search(r"\d[.,]\d", text)


# --- the report and the --cli output: the labels are keys, the layout is code ---------------------

# What users paste to their provider (rule 4): a translation may change the words, never these.
REPORT_MARKS = {Status.OK: "[OK]", Status.WARN: "[ ! ]", Status.FAIL: "[XX]", Status.SKIP: "[ - ]"}
DETAIL_INDENT = " " * 7
_LAYOUT = re.compile(
    "|".join([*(re.escape(f"{mark} ") for mark in REPORT_MARKS.values()), r" {7}(?=\S)", r" {2}\d+\. "])
)
REPORT_TIME = "2026-11-27 18:30:05 AMT"
REPORT_SYSTEM = "Windows 11"
PRODUCT_LINE = f"{wholagged.APP_NAME} {wholagged.__version__} · Dota 2"


class _FixedNow(dt.datetime):
    """`report.datetime` at one moment: `now().astimezone()` is REPORT_TIME, whatever the PC's clock and zone."""

    @classmethod
    def now(cls, tz=None):
        return cls(2026, 11, 27, 18, 30, 5, tzinfo=dt.timezone(dt.timedelta(hours=4), "AMT"))

    def astimezone(self, tz=None):
        return self


def _fix_time_and_system(monkeypatch) -> None:
    monkeypatch.setattr(report, "datetime", _FixedNow)
    monkeypatch.setattr(report, "platform", SimpleNamespace(system=lambda: "Windows", release=lambda: "11"))


def _layout(lines: list[str]) -> list[str]:
    """Each line without its words: its mark, detail indent or advice number, else "text" (or "" if empty)."""
    return [m.group() if (m := _LAYOUT.match(line)) else "text" if line else "" for line in lines]


def _fresh_report(monkeypatch, case: VerdictCase) -> list[str]:
    """The case's report lines, from a run in the current language on a fresh FakeNet (ping counts start at 0)."""
    results = _run(FakeNet().install(monkeypatch), case)
    return report.build_report(results, _decide(monkeypatch, case, results)).split("\n")


def _fresh_cli(monkeypatch, capsys, case: VerdictCase) -> list[str]:
    """What `--cli` prints for the case, in the current language, on a fresh FakeNet of the case's system."""
    case.breaks(FakeNet(platform=case.platform).install(monkeypatch))
    assert wholagged.run_cli() == 0
    return capsys.readouterr().out.removesuffix("\n").split("\n")


def test_report_marks_are_unchanged_for_every_status():
    assert report.MARKS == REPORT_MARKS
    assert set(REPORT_MARKS) == set(Status)


def test_every_side_has_its_name_and_its_chip_in_the_armenian_catalogue():
    # side.<side> is the long name (report, CLI); side.<side>.chip is the window's badge, read as t(f"…{side}.chip").
    assert report.SIDE_KEYS == {side: f"side.{side}" for side in Side}
    chips = {f"side.{side}.chip" for side in Side}
    assert {key for key in _messages("hy") if key.startswith("side.")} == set(report.SIDE_KEYS.values()) | chips


@pytest.mark.parametrize("side", list(Side), ids=str)
def test_side_label_is_the_armenian_text_of_the_side(side):
    text = _messages("hy")[f"side.{side}"]
    assert ARMENIAN.search(text)
    assert report.side_label(side) == text
    assert report.side_label(side.value) == text  # a plain str works too, as the old SIDE_LABELS dict did


@pytest.mark.parametrize("side", ["martian", "", "YOU", "side.you"], ids=repr)
def test_side_label_of_an_unknown_side_is_the_side_as_it_is(monkeypatch, side):
    assert report.side_label(side) == side
    _use(monkeypatch, "en", RUN_EN)
    assert report.side_label(side) == side  # never looked up as a key, in any language


def test_side_label_is_read_in_the_language_shown_at_the_moment(monkeypatch):
    _use(monkeypatch, "en", RUN_EN)
    assert {side: report.side_label(side) for side in Side} == {side: RUN_EN[f"side.{side}"] for side in Side}
    i18n.set_language("hy")
    hy = _messages("hy")
    assert {side: report.side_label(side) for side in Side} == {side: hy[f"side.{side}"] for side in Side}


def test_every_report_and_cli_key_has_test_english():
    # The side chips are window-only (tested with the window's texts below): the report and the CLI never show them.
    hy = _messages("hy")
    chips = {f"side.{side}.chip" for side in Side}
    keys = {key for key in hy if key.startswith(("side.", "report.", "cli.")) and key not in chips}
    assert {"report.time", "report.system", "report.verdict", "report.side", "report.advice", "cli.checking"} <= keys
    assert set(report.SIDE_KEYS.values()) <= keys  # only the chips are left out, never a side's long name
    assert keys <= RUN_EN.keys()


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_report_and_cli_texts_carry_no_layout(lang):
    # The code writes the ": ", the line breaks and the indents; a text that brought its own would break the layout.
    texts = {key: text for key, text in _messages(lang).items() if key.startswith(("side.", "report.", "cli."))}
    assert [key for key, text in texts.items() if text != text.strip() or len(text.splitlines()) != 1] == []
    assert [key for key, text in texts.items() if key.startswith("report.") and text.endswith(":")] == []


@pytest.mark.parametrize("case", VERDICT_CASES.values(), ids=VERDICT_CASES.keys())
def test_report_labels_follow_the_language_and_the_layout_stays(monkeypatch, case):
    _fix_time_and_system(monkeypatch)
    armenian = _fresh_report(monkeypatch, case)
    _use(monkeypatch, "en", RUN_EN)
    english = _fresh_report(monkeypatch, case)

    assert not ARMENIAN.search("\n".join(english))  # not one label is left inline
    advice = case.english[2:]
    assert english[:4] == [PRODUCT_LINE, f"Time: {REPORT_TIME}", f"System: {REPORT_SYSTEM}", ""]
    assert english[-len(advice) - 6 :] == [
        "",
        f"VERDICT: {case.english[0]}",
        f"Whose side: {RUN_EN[f'side.{case.side}']}",
        case.english[1],
        "",
        "What to do:",
        *[f"  {n}. {tip}" for n, tip in enumerate(advice, 1)],
    ]
    rows = _layout(english[4 : -len(advice) - 6])
    marked = [row for row in rows if row != DETAIL_INDENT]
    assert rows[0] != DETAIL_INDENT and len(marked) == len(checks.CHECKS)  # one marked line per check, details under it
    assert set(marked) <= {f"{mark} " for mark in REPORT_MARKS.values()}
    assert armenian[0] == PRODUCT_LINE
    assert _layout(english) == _layout(armenian)  # the same lines, marks, indents and numbers: only the words differ


@pytest.mark.parametrize("case", VERDICT_CASES.values(), ids=VERDICT_CASES.keys())
def test_report_of_a_run_made_before_a_switch_is_in_the_language_shown(monkeypatch, case):
    # The window switches languages after a run (WL-32): the report copied then is all in the new language, not
    # the new labels around the run's old words.
    _fix_time_and_system(monkeypatch)
    results = _run(FakeNet().install(monkeypatch), case)  # made in Armenian
    made = _decide(monkeypatch, case, results)
    armenian = report.build_report(results, made)
    _use(monkeypatch, "en", RUN_EN)
    assert report.build_report(results, made).split("\n") == _fresh_report(monkeypatch, case)
    i18n.set_language("hy")
    assert report.build_report(results, made) == armenian  # and back, word for word


# One case per side; together they print every mark. Then one per system: `run_cli()` finds out the system by itself.
CLI_CASES = {
    name: VERDICT_CASES[name]
    for name in ("no-internet", "login-servers-partly-refused", "valve-503", "all-ok", "valve-unreachable",
                 "all-ok-on-macos", "dns-leads-home-on-linux")
}


@pytest.mark.parametrize("case", CLI_CASES.values(), ids=CLI_CASES.keys())
def test_cli_output_follows_the_language_and_reads_like_the_report(monkeypatch, capsys, case):
    printed = {}
    for lang, catalogue in [("hy", _messages("hy")), ("en", RUN_EN)]:
        _use(monkeypatch, lang, catalogue)
        lines = _fresh_cli(monkeypatch, capsys, case)
        assert lines[:2] == [f"{PRODUCT_LINE} — {catalogue['cli.checking']}", ""], lang
        rule = lines.index("=" * 60)
        assert lines.count("=" * 60) == 1, lang
        assert lines[rule - 1 : rule + 3] == [
            "",
            "=" * 60,
            f"{catalogue['report.verdict']}: {catalogue[f'verdict.{case.rule}.headline']}",
            f"{catalogue['report.side']}: {catalogue[f'side.{case.side}']}",
        ], lang
        assert lines[rule + 4 : rule + 6] == ["", f"{catalogue['report.advice']}:"], lang
        # Under its banner, the terminal prints the report's own lines: the same rows, labels and advice.
        assert [line for line in lines[2:] if line != "=" * 60] == _fresh_report(monkeypatch, case)[4:], lang
        printed[lang] = lines

    assert printed["en"][0] == f"{PRODUCT_LINE} — checking..."
    assert not ARMENIAN.search("\n".join(printed["en"]))
    assert _layout(printed["en"]) == _layout(printed["hy"])


def test_armenian_report_keeps_its_exact_layout(net, monkeypatch):
    # The text users send their provider, pinned line by line (rule 4). The words come from hy.py; the rest is layout.
    _fix_time_and_system(monkeypatch)
    net.internet = False
    results = checks.run_checks()
    made = verdict.decide(results)
    hy = _messages("hy")
    header = [
        f"wholagged {wholagged.__version__} · Dota 2",
        f"{hy['report.time']}: 2026-11-27 18:30:05 AMT",
        f"{hy['report.system']}: Windows 11",
        "",
    ]
    rows = [
        # The router runs first and still answers: the provider's side is what is down.
        f"[OK] {hy['check.gateway.title']}: {hy['check.gateway.ok'].format(ms='2 ms', loss=0.0, jitter='<1 ms')}",
        f"       {hy['check.gateway.address'].format(ip='192.168.1.1')}",
        f"       {hy['check.gateway.quality'].format(sent=10, loss=0.0, avg='2 ms', jitter='<1 ms')}",
        f"[XX] {hy['check.internet.title']}: {hy['check.internet.fail']}",
        *[
            f"       {hy['check.probe_failed'].format(target=target, error=hy['error.timeout'])}"
            for target in ("Cloudflare (1.1.1.1:443)", "Google (8.8.8.8:443)", "Quad9 (9.9.9.9:443)")
        ],
        *[
            f"[ - ] {hy[f'check.{key}.title'].format(title='Dota 2')}: {hy['check.skipped_no_internet']}"
            for key in ("dns", "steam_api", "steam_cm", "dota_gc", "relays")
        ],
    ]
    # The router answers, so the internet stops past it: the provider's side (rule 1b, WL-52; was no_internet).
    verdict_block = [
        "",
        f"{hy['report.verdict']}: {hy['verdict.isp_down.headline']}",
        f"{hy['report.side']}: {hy['side.isp']}",
        hy["verdict.isp_down.explanation"],
        "",
        f"{hy['report.advice']}:",
        f"  1. {hy['advice.router_power_cycle']}",
        f"  2. {hy['advice.vpn_proxy_off']}",
        f"  3. {hy['advice.call_isp']}",
    ]
    assert report.build_report(results, made) == "\n".join(header + rows + verdict_block)
    assert report.build_report(results, None) == "\n".join(header + rows)  # copied before the verdict is in


# --- the window: its words are keys, the ▸ / ▾ and the ✓ are code -------------------------------
# Read from the catalogues only: importing gui.py needs PySide6 and Qt's system libraries (the window is WL-92).

CHIP_KEYS = [f"side.{side}.chip" for side in Side]
STATUS_KEYS = [*(f"status.{status}" for status in Status), "status.running"]
WINDOW_MARKS = ("▸", "▾", "✓")  # gui.py adds " ▸" / " ▾" after gui.details and " ✓" after gui.copied
WORDS = re.compile(r"[A-Za-zԱ-և]{2,}")

# What the window showed before its texts moved to the catalogue (WL-26), copied from the old gui.py (and the chips that
# came later, pinned the same way): in Armenian it must look exactly the same (rule 4). The old labels also had the " ▸" / " ▾" and " ✓" the code adds now.
WINDOW_HY = {
    "side.you.chip": "ՔՈ ԿՈՂՄԻՑ",
    "side.isp.chip": "PROVIDER / ROUTE",
    "side.valve.chip": "VALVE-Ի ԿՈՂՄԻՑ",
    "side.pc.chip": "ՑԱՆՑԸ ԿԱՐԳԻՆ Է",
    "side.client.chip": "ՔՈ ԽԱՂԸ ՀԻՆ Է",  # new in WL-149, pinned like the old ones; "your game" since WL-168
    "side.router.chip": "ՄԻԱՅՆ ROUTER-Ը ԱՆԿԱՆՈՆ Է",  # new in WL-158
    "side.unclear.chip": "VALVE ԿԱՄ PROVIDER",
    "status.ok": "Կարգին է",
    "status.warn": "Ուշադրություն",
    "status.fail": "Չի աշխատում",
    "status.skip": "Բաց թողնվեց",
    "status.running": "Ստուգվում է…",
    "gui.run": "Սկսել ստուգումը",
    "gui.run_again": "Նորից ստուգել",
    "gui.running": "Ստուգվում է…",
    "gui.duration": "Մոտ 10–20 վայրկյան",
    "gui.ready": "Պատրաստ է",
    "gui.details": "Մանրամասներ",
    "gui.copy_report": "Պատճենել report-ը",
    "gui.copied": "Պատճենվեց",
    "gui.outage_reports": "Ուրիշների բողոքները",
    # The Dark Glass design's (WL-142)
    "gui.checks_title": "Ստուգումներ",
    "gui.route_title": "Որտեղ է խնդիրը",
    "gui.zone.pc": "Համակարգիչ",
    "gui.zone.home": "Տնային ցանց",
    "gui.zone.isp": "Provider",
    "gui.zone.valve": "Valve",
    "gui.metric.router": "Ping մինչև router",
    "gui.metric.valve": "Ping մինչև Valve",
    "gui.metric.loss": "Packet loss",
    "gui.metric.jitter": "Jitter",
    "gui.verdict_placeholder": "Սեղմիր «Սկսել ստուգումը», և 10–20 վայրկյանից այստեղ կհայտնվի եզրակացությունը",
    "gui.outcomes": "Հնարավոր պատասխաններ",
    "app.subtitle": "Ստուգում է Dota 2-ի կապը՝ խնդիրը քո internet-ի՞ց է, provider-ի՞ց, թե՞ Valve-ի սերվերներից",
    "report.advice": "Ինչ անել",  # the window's title above the advice, shared with the report
}


def _is_window_key(key: str) -> bool:
    """A text only the window shows: a button or a label (gui.), a row's state (status.) or the verdict's chip."""
    return key.startswith(("gui.", "status.")) or (key.startswith("side.") and key.endswith(".chip"))


def test_every_status_and_the_running_state_have_their_word_in_the_armenian_catalogue():
    # gui.py reads t(f"status.{res.status}"), a key built at run time: the literal key scan above never sees it.
    expected = {f"status.{status}" for status in Status} | {"status.running"}
    assert {key for key in _messages("hy") if key.startswith("status.")} == expected


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_every_route_node_and_metric_tile_has_its_name_in_every_catalogue(lang):
    # Built at run time too (t(f"gui.zone.{zone}")); test_gui.py checks these names against gui.py's own.
    names = {"gui.zone.": {"pc", "home", "isp", "valve"}, "gui.metric.": {"router", "valve", "loss", "jitter"}}
    for prefix, expected in names.items():
        assert {key.removeprefix(prefix) for key in _messages(lang) if key.startswith(prefix)} == expected


@pytest.mark.parametrize("key", CHIP_KEYS + STATUS_KEYS)
def test_chip_and_status_texts_are_one_line_of_words(key):
    text = _messages("hy")[key]
    assert WORDS.search(text), repr(text)
    assert text == text.strip(), repr(text)
    assert len(text.splitlines()) == 1, repr(text)


def test_window_shows_the_same_armenian_words_as_before():
    i18n.set_language("hy")
    assert {key: t(key, title="Dota 2") for key in WINDOW_HY} == WINDOW_HY
    assert {*CHIP_KEYS, *STATUS_KEYS} <= WINDOW_HY.keys()  # every chip and every row state is pinned


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_window_texts_carry_no_layout(lang):
    # A text that brought its own ▸ / ▾ / ✓ would show it twice, and a space or a line break would shift the label.
    texts = {key: text for key, text in _messages(lang).items() if _is_window_key(key)}
    assert {*CHIP_KEYS, *STATUS_KEYS, "gui.details", "gui.copied"} <= texts.keys()  # the scan works
    assert [key for key, text in texts.items() if any(mark in text for mark in WINDOW_MARKS)] == []
    assert [key for key, text in texts.items() if text != text.strip() or len(text.splitlines()) != 1] == []

"""What only the terminal has (`console.py`, WL-171): `--help`, `--version`, and the wait for Enter in a console window that a
double click opened."""

from __future__ import annotations

import builtins
import ctypes
import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

import wholagged
from wholagged import APP_NAME, console, i18n
from wholagged.locales import en, hy, ru

MESSAGES = {"hy": hy.MESSAGES, "ru": ru.MESSAGES, "en": en.MESSAGES}
WINDOW_PROGRAM = "C:/Program Files/wholagged/wholagged.exe"  # the Windows build's two programs
TERMINAL_PROGRAM = "C:/Program Files/wholagged/wholagged-cli.exe"
OPTIONS = {
    "cli": "  --cli",
    "game": "  --game dota2|cs2|deadlock",
    "screen": "  --screen searching|logging-in|lag",
    "lang": "  --lang hy|ru|en",
    "help": "  -h, --help",
    "version": "  --version",
}


@pytest.fixture(autouse=True)
def _isolated_i18n_state(monkeypatch):
    monkeypatch.setattr(i18n, "_language", i18n.DEFAULT_LANGUAGE)


def _must_not_run(*args, **kwargs):
    raise AssertionError("nothing may be checked and no window opened")


def _main(monkeypatch, *args: str, system: str = "en", frozen_as: str | None = None, console: bool = True) -> SimpleNamespace:
    """`main()` with `args`: its exit code and the message boxes it showed. `frozen_as`: the Windows build's program."""
    went = SimpleNamespace(code=None, boxes=[])
    gui = ModuleType("wholagged.gui")  # the real one needs PySide6 and, on a Linux runner, Qt's system libraries
    gui.run_gui = gui.show_error = _must_not_run
    gui.show_message = went.boxes.append
    monkeypatch.setitem(sys.modules, "wholagged.gui", gui)
    monkeypatch.setattr(wholagged, "run_cli", _must_not_run)
    monkeypatch.setattr(i18n, "system_language", lambda: system)
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    if frozen_as:
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", frozen_as)
    if not console:
        monkeypatch.setattr(sys, "stdout", None)
        monkeypatch.setattr(sys, "stderr", None)
    went.code = wholagged.main()
    return went


def _help(language: str, program: str, *options: str) -> str:
    texts = MESSAGES[language]
    lines = [f"{APP_NAME} {wholagged.__version__}", texts["cli.help.about"], "", texts["cli.help.usage"].format(program=program)]
    for option in options:
        lines += ["", OPTIONS[option], f"      {texts[f'cli.help.{option}']}"]
    return "\n".join(lines)


@pytest.mark.parametrize("language", i18n.LANGUAGES)
@pytest.mark.parametrize("option", ["-h", "--help"])
def test_help_is_printed_in_the_computers_language(monkeypatch, capsys, language, option):
    went = _main(monkeypatch, option, system=language)
    assert (went.code, went.boxes) == (0, [])
    assert capsys.readouterr() == (_help(language, "wholagged", *OPTIONS) + "\n", "")


def test_every_text_of_the_help_is_a_line_that_fits_a_terminal():
    for language, texts in MESSAGES.items():
        found = {key: text for key, text in texts.items() if key.startswith("cli.help.")}
        assert {key.removeprefix("cli.help.") for key in found} == {*OPTIONS, "about", "usage"}, language
        limits = {key: 160 if key == "cli.help.about" else 120 for key in found}  # the intro may take a second line
        assert [key for key, text in found.items() if "\n" in text or len(text) > limits[key]] == [], language


@pytest.mark.parametrize("args", [["--lang", "ru", "--help"], ["-h", "--lang=ru"], ["--cli", "--help", "--lang", "ru"]])
def test_help_follows_the_language_option(monkeypatch, capsys, args):
    _main(monkeypatch, *args)
    assert capsys.readouterr().out == _help("ru", "wholagged", *OPTIONS) + "\n"


@pytest.mark.parametrize("args", [["--game", "xx", "--help"], ["--screen", "--help"], ["--version", "-h"]])
def test_help_comes_before_what_else_was_typed(monkeypatch, capsys, args):
    assert _main(monkeypatch, *args).code == 0
    assert capsys.readouterr() == (_help("en", "wholagged", *OPTIONS) + "\n", "")


@pytest.mark.parametrize("option", ["--help", "--version"])
def test_a_wrong_language_is_still_a_mistake(monkeypatch, capsys, option):
    assert _main(monkeypatch, option, "--lang", "xx").code == 2
    assert capsys.readouterr() == ("", en.MESSAGES["cli.lang_invalid"].format(value="xx", languages="hy, ru, en") + "\n")


def test_the_terminal_programs_help_names_itself_and_not_the_window(monkeypatch, capsys):
    _main(monkeypatch, "--cli", "--help", frozen_as=TERMINAL_PROGRAM.upper())  # entry.py adds --cli
    assert capsys.readouterr().out == _help("en", "wholagged-cli", "game", "screen", "lang", "help", "version") + "\n"


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_the_window_programs_help_is_a_message_box(monkeypatch, language):
    went = _main(monkeypatch, "--help", system=language, frozen_as=WINDOW_PROGRAM, console=False)
    assert went.code == 0
    assert went.boxes == [_help(language, "wholagged", "game", "lang", "help", "version")]


def test_version_is_one_line(monkeypatch, capsys):
    assert _main(monkeypatch, "--version").code == 0
    assert capsys.readouterr() == (f"wholagged {wholagged.__version__}\n", "")
    went = _main(monkeypatch, "--version", frozen_as=WINDOW_PROGRAM, console=False)
    assert (went.code, went.boxes) == (0, [f"wholagged {wholagged.__version__}"])


def test_without_a_console_or_qt_help_still_ends_well(monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setitem(sys.modules, "wholagged.gui", None)  # importing it raises ImportError
    assert wholagged.say("text") == 0


# --- the wait for Enter ---------------------------------------------------------------------------


class _Stream:
    def __init__(self, tty: bool) -> None:
        self.tty = tty

    def isatty(self) -> bool:
        return self.tty


@pytest.fixture
def pc(monkeypatch) -> SimpleNamespace:
    """A Windows PC whose console holds `processes` of them; `asked` are the prompts shown."""
    state = SimpleNamespace(processes=1, window=0x1234, typed=[], asked=[], loads=[], answer="")

    def get_processes(buffer, size) -> int:
        assert len(buffer) == size
        return state.processes

    def windll(name, winmode=None):
        state.loads.append((name, winmode))
        if isinstance(state.processes, Exception):
            raise state.processes
        return SimpleNamespace(GetConsoleProcessList=get_processes, GetConsoleWindow=get_window)

    def get_window() -> int | None:
        return state.window

    def ask(prompt: str) -> str:
        assert state.typed == []  # else a key pressed during the checks would answer
        state.asked.append(prompt)
        if isinstance(state.answer, BaseException):
            raise state.answer
        return state.answer

    monkeypatch.setattr(ctypes, "WinDLL", windll, raising=False)  # Linux has none
    monkeypatch.setattr(builtins, "input", ask)
    keys = SimpleNamespace(kbhit=lambda: bool(state.typed), getwch=lambda: state.typed.pop(0))
    monkeypatch.setitem(sys.modules, "msvcrt", keys)  # Linux has none
    monkeypatch.setattr(sys, "platform", "win32")

    def wait(**streams) -> None:
        with monkeypatch.context() as mp:  # here, not in the fixture: pytest puts its own streams back before the test
            for name in ("stdin", "stdout"):
                mp.setattr(sys, name, streams.get(name, _Stream(True)))
            console.wait_for_enter()

    state.wait = wait
    return state


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_a_window_opened_by_a_double_click_waits_for_enter(pc, language):
    i18n.set_language(language)
    pc.wait()
    assert pc.asked == [f"\n{MESSAGES[language]['cli.press_enter']} "]
    assert pc.loads == [("kernel32", 0x800)]  # LOAD_LIBRARY_SEARCH_SYSTEM32


@pytest.mark.parametrize("processes", [2, 3, 0, OSError(126, "not found")], ids=["shell", "more", "failure", "no-dll"])
def test_a_terminal_gets_its_prompt_back_at_once(pc, processes):
    pc.processes = processes
    pc.wait()
    assert pc.asked == []


def test_a_program_without_a_window_never_waits(pc):
    pc.window = None  # CREATE_NO_WINDOW: alone in its console, and nobody sees it
    pc.wait()
    assert pc.asked == []


def test_a_key_pressed_during_the_checks_doesnt_close_the_window(pc):
    pc.typed = ["\r", "x", "\r"]
    pc.wait()
    assert pc.typed == [] and len(pc.asked) == 1


@pytest.mark.parametrize("name", ["stdin", "stdout"])
@pytest.mark.parametrize("stream", [_Stream(False), None], ids=["redirected", "none"])
def test_a_redirected_program_never_waits(pc, name, stream):
    pc.wait(**{name: stream})
    assert (pc.asked, pc.loads) == ([], [])


@pytest.mark.parametrize("platform", ["linux", "darwin"])
def test_only_windows_opens_a_console_window_for_a_program(pc, monkeypatch, platform):
    monkeypatch.setattr(sys, "platform", platform)
    pc.wait()
    assert (pc.asked, pc.loads) == ([], [])


@pytest.mark.parametrize("answer", [EOFError(), KeyboardInterrupt()], ids=["ctrl-z", "ctrl-c"])
def test_ctrl_z_and_ctrl_c_close_it_too(pc, answer):
    pc.answer = answer
    pc.wait()  # no exception
    assert len(pc.asked) == 1


def _entry() -> ModuleType:
    path = Path(__file__).parents[1] / "packaging" / "windows" / "entry.py"
    spec = importlib.util.spec_from_file_location("wholagged_windows_entry_waits", path)
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    return entry


def test_a_crash_is_printed_before_the_wait(monkeypatch, capsys):
    entry, printed = _entry(), []
    monkeypatch.setattr(sys, "executable", TERMINAL_PROGRAM)
    monkeypatch.setattr(sys, "argv", [TERMINAL_PROGRAM])
    monkeypatch.setattr(wholagged, "main", lambda: 1 / 0)
    monkeypatch.setattr(entry, "wait_for_enter", lambda: printed.append(capsys.readouterr().err))
    assert entry.run() == 1
    assert len(printed) == 1 and "ZeroDivisionError" in printed[0]


@pytest.mark.parametrize(("program", "waits"), [(TERMINAL_PROGRAM, 1), (WINDOW_PROGRAM, 0)], ids=["terminal", "window"])
def test_only_the_terminal_program_waits_and_after_the_verdict(monkeypatch, program, waits):
    entry, went = _entry(), []
    monkeypatch.setattr(sys, "executable", program)
    monkeypatch.setattr(sys, "argv", [program])
    monkeypatch.setattr(wholagged, "main", lambda: went.append("main") or 2)  # a usage error has to be read too
    monkeypatch.setattr(entry, "wait_for_enter", lambda: went.append("wait"))
    assert entry.run() == 2
    assert went == ["main"] + ["wait"] * waits

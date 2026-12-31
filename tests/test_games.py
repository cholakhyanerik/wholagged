"""The games (WL-168): one set of checks and rules, and each game's own addresses, words and program.

`test_scenarios.py` says what each broken network means, for Dota 2. Here the same networks are broken for every game, at
that game's addresses, and the outcome has to be Dota's in every way but the names. The texts are read in English.
"""

from __future__ import annotations

import re
import sys
from itertools import permutations, product
from types import ModuleType, SimpleNamespace

import pytest
from test_scenarios import EVIDENCE, PC_EXTRAS

import wholagged
from wholagged import checks, game_install, i18n
from wholagged.checks import run_checks
from wholagged.games import CS2, DEADLOCK, DOTA2, GAMES, OWN_TEXTS, Game
from wholagged.i18n import Msg, t
from wholagged.locales.en import MESSAGES as EN
from wholagged.models import Screen, Side, Status
from wholagged.report import build_report
from wholagged.verdict import decide

from fakes import CLIENT, FakeNet

EVERY_GAME = pytest.mark.parametrize("game", GAMES.values(), ids=GAMES)
OTHERS = [game for game in GAMES.values() if game is not DOTA2]
ADDRESSES = ("relays_url", "gc_version_url", "gc_client_url")
UNFILLED = re.compile(r"\{\w")  # a placeholder nobody gave a value for stays in the text as `{name}`
REAL_CLIENT_VERSION = game_install.client_version  # FakeNet replaces it


@pytest.fixture(autouse=True)
def _english(monkeypatch):
    """The language is a module global: a test that starts `main()` changes it, and gets it restored here."""
    monkeypatch.setattr(i18n, "_language", "en")


@pytest.fixture
def net(monkeypatch):
    return FakeNet().install(monkeypatch)


# --- the record ----------------------------------------------------------------------------------

API = "https://api.steampowered.com"
RECORDS = {  # the addresses written out, so a slip in how they are put together shows
    "dota2": (570, "dota2.exe", f"{API}/ISteamApps/GetSDRConfig/v1/?appid=570",
              f"{API}/IGCVersion_570/GetServerVersion/v1/", f"{API}/IGCVersion_570/GetClientVersion/v1/"),
    "cs2": (730, "cs2.exe", f"{API}/ISteamApps/GetSDRConfig/v1/?appid=730",
            f"{API}/IGCVersion_730/GetServerVersion/v1/", None),  # Valve has no GetClientVersion for it
    "deadlock": (1422450, "deadlock.exe", f"{API}/ISteamApps/GetSDRConfig/v1/?appid=1422450",
                 f"{API}/IGCVersion_1422450/GetServerVersion/v1/", f"{API}/IGCVersion_1422450/GetClientVersion/v1/"),
}


def test_each_game_has_its_own_app_id_program_and_addresses():
    assert list(GAMES) == ["dota2", "cs2", "deadlock"]  # what `--game` takes, in the order shown
    assert {
        key: (game.app_id, game.process, game.relays_url, game.gc_version_url,
              game.gc_client_url if game.version_folder else None)
        for key, game in GAMES.items()
    } == RECORDS
    assert [game.id for game in GAMES.values()] == list(GAMES)


@pytest.mark.parametrize("key", sorted(OWN_TEXTS))
def test_an_own_text_is_the_plain_key_for_dota_and_the_key_with_its_id_for_the_others(key):
    assert [game.own(key) for game in GAMES.values()] == [key, f"{key}.cs2", f"{key}.deadlock"]


@EVERY_GAME
@pytest.mark.parametrize("key", ["advice.hotspot", "gui.screen.lag", "advice.steamstat.cs2", ""])
def test_a_text_that_is_the_same_for_every_game_has_no_own_key(game, key):
    with pytest.raises(KeyError):  # else a missing text would show up as its key in the window
        game.own(key)


def _reachable(game: Game) -> set[str]:
    """The keys of the game's own texts it can show, by its record."""
    never = set() if game.version_folder else {"verdict.client_outdated.explanation"}
    if Screen.LOGGING_IN not in game.screens:
        never |= {key for key in OWN_TEXTS if key.endswith("logging_in")}
    return {game.own(key) for key in OWN_TEXTS - never}


def test_the_catalogue_has_every_own_text_a_game_can_reach_and_no_other():
    assert EN.keys() >= OWN_TEXTS  # the plain keys: Dota's
    of_a_game = {key for key in EN if key.rpartition(".")[2] in GAMES}
    assert of_a_game == set().union(*(_reachable(game) for game in OTHERS))
    assert {key for key in OWN_TEXTS if CS2.own(key) not in EN} == {
        "gui.screen.logging_in", "verdict.pc.explanation_logging_in", "verdict.client_outdated.explanation",
    }


# --- whole runs ----------------------------------------------------------------------------------

GC_DOWN = {"result": {"success": False}}
CLIENT_OUTDATED = "client-outdated (9)"
NETWORKS = {  # every rule, broken for Dota; `_break()` moves what is Dota's to the game that is checked
    "all-fine": lambda net: None,
    "gc-503": lambda net: net.http.update({DOTA2.gc_version_url: 503}),
    **EVIDENCE,
    **{name: breaks for name, (breaks, _, _) in PC_EXTRAS.items()},  # the GC's 404, no relay list, ICMP blocked
}


def _break(net: FakeNet, game: Game, breaks) -> None:
    """Breaks the network as `breaks` does for Dota, but for `game`: Valve's changed answers go to that game's addresses
    and the old version to its files. Dota's own are fine again, so a run that asks about the wrong game finds nothing."""
    before = dict(net.http)
    breaks(net)
    if game is DOTA2:
        return
    for name in ADDRESSES:
        dota, own = getattr(DOTA2, name), getattr(game, name)
        if net.http[dota] is not before[dota]:
            net.http[own], net.http[dota] = net.http[dota], before[dota]
    net.clients[game.id], net.clients["dota2"] = net.clients["dota2"], CLIENT


def _run(monkeypatch, game: Game, breaks=NETWORKS["all-fine"]) -> SimpleNamespace:
    net = FakeNet().install(monkeypatch)
    _break(net, game, breaks)
    results = run_checks(game=game)
    return SimpleNamespace(net=net, results=results, verdict=decide(results, game=game))


def _nested(text):
    """`text` and every text nested in its params."""
    yield text
    for value in getattr(text, "params", {}).values():
        yield from _nested(value)


def _keys(text) -> list[str]:
    return [part.key for part in _nested(text) if isinstance(part, Msg)]


def _rule(verdict, game: Game) -> tuple:
    """The rule a verdict comes from: its side and all its keys, `game`'s own texts under their plain keys."""
    plain = {game.own(key): key for key in OWN_TEXTS}
    texts = (verdict.headline, verdict.explanation, *verdict.advice)
    return verdict.side, [[plain.get(key, key) for key in _keys(text)] for text in texts]


@pytest.mark.parametrize("game", OTHERS, ids=lambda game: game.id)
@pytest.mark.parametrize("network", NETWORKS)
def test_the_same_broken_network_gives_the_same_flags_and_rule_as_for_dota(monkeypatch, network, game):
    # Without a version to compare (CS2), an old game is never seen: the run is the one where all is fine.
    unseen = network == CLIENT_OUTDATED and game.version_folder is None
    dota = _run(monkeypatch, DOTA2, NETWORKS["all-fine" if unseen else network])
    run = _run(monkeypatch, game, NETWORKS[network])
    assert list(run.results) == [spec.key for spec in checks.CHECKS]
    assert {key: (res.status, res.data) for key, res in run.results.items()} == {
        key: (res.status, res.data) for key, res in dota.results.items()
    }
    assert _rule(run.verdict, game) == _rule(dota.verdict, DOTA2)


@EVERY_GAME
@pytest.mark.parametrize("network", NETWORKS)
def test_a_run_asks_and_speaks_only_about_its_own_game(monkeypatch, network, game):
    run = _run(monkeypatch, game, NETWORKS[network])

    own = {checks.CM_LIST_URL, game.relays_url, game.gc_version_url}  # the login servers are the same for all games
    if game.version_folder:
        own.add(game.gc_client_url)
    asked = set(run.net.requested)
    assert asked == own if network == "all-fine" else asked <= own
    assert set(run.net.clients_read) <= {game.id}

    names = {"game": game.short, "title": game.name, "process": game.process, "login": game.login}
    foreign = [word.lower() for other in GAMES.values() if other is not game
               for word in (other.short, other.name, other.process)]
    for screen in (None, *Screen):  # rule 12 has a text for each; the other rules must not mind
        verdict = decide(run.results, screen, game)
        texts = [text for res in run.results.values() for text in (res.title, res.summary, *res.details)]
        for text in (*texts, verdict.headline, verdict.explanation, *verdict.advice):
            for part in _nested(text):
                params = getattr(part, "params", {})
                assert {name: params[name] for name in names if name in params}.items() <= names.items()
        report = build_report(run.results, verdict, game)
        assert report.splitlines()[0] == f"wholagged {wholagged.__version__} · {game.name}"
        assert not UNFILLED.search(report)
        assert [word for word in foreign if word in report.lower()] == []


@EVERY_GAME
def test_the_steps_name_the_games_own_program_and_its_title_in_steam(monkeypatch, game):
    run = _run(monkeypatch, game)
    tips = {tip.key: str(tip) for tip in run.verdict.advice}
    assert tips["advice.firewall_allow"] == f"Allow steam.exe and {game.process} through Windows Firewall"
    assert tips["advice.verify_files"].startswith(f"{game.name} → Properties → ")
    assert tips["advice.clear_launch_options"].startswith(f"{game.name} → Properties → ")
    assert run.results["dota_gc"].title == f"{game.name} Game Coordinator"
    assert game.login in run.results["dota_gc"].details[0]  # its own words for the hang


@pytest.mark.parametrize(
    ("answer", "status", "side"),
    [(GC_DOWN, Status.FAIL, Side.VALVE), (503, Status.FAIL, Side.VALVE), (404, Status.SKIP, Side.PC)],
    ids=["success-false", "503", "404-blames-nobody"],
)
@pytest.mark.parametrize(("broken", "chosen"), list(product(GAMES.values(), repeat=2)), ids=lambda game: game.id)
def test_only_the_chosen_games_coordinator_counts(net, broken, chosen, answer, status, side):
    net.http[broken.gc_version_url] = answer
    results = run_checks(game=chosen)
    verdict = decide(results, game=chosen)
    if broken is chosen:
        assert (results["dota_gc"].status, verdict.side) == (status, side)
    else:  # another game's servers say nothing about this one
        assert (results["dota_gc"].status, verdict.side) == (Status.OK, Side.PC)


# --- versions: CS2 has none to compare, Deadlock its own ---------------------------------------------


@pytest.mark.parametrize("versions", [(0, 0), (0, 5), (5, 0), ("0", 5)], ids=str)
def test_cs2s_version_of_zero_is_no_version_and_no_update(net, versions):
    net.http[CS2.gc_version_url] = {
        "result": {"success": True, "active_version": versions[0], "deploy_version": versions[1]}
    }
    results = run_checks(game=CS2)
    gc = results["dota_gc"]
    assert (gc.status, gc.data) == (Status.OK, {})
    assert decide(results, game=CS2).side == Side.PC


def test_cs2s_real_answer_is_a_row_without_a_version(net):
    gc = run_checks(game=CS2)["dota_gc"]
    assert (gc.status, gc.data, gc.summary.key) == (Status.OK, {}, "check.dota_gc.ok")
    assert gc.summary == "The CS2 GC is answering (120 ms)"  # "version 0" would look like a fault


@pytest.mark.parametrize("installed", [None, 1, CLIENT, 999_999_999])
def test_cs2s_installed_version_is_never_compared(net, installed):
    net.clients["cs2"] = installed
    results = run_checks(game=CS2)
    assert (results["dota_gc"].status, results["dota_gc"].data) == (Status.OK, {})
    assert decide(results, game=CS2).side == Side.PC
    assert [url for url in net.requested if "GetClientVersion" in url] == []  # Valve would answer 404


@EVERY_GAME
def test_steams_folder_is_looked_for_only_for_a_game_with_a_version_to_compare(net, monkeypatch, game):
    # The real reader in a whole run: FakeNet's only repeats what the reader should do.
    looked = []
    monkeypatch.setattr(game_install, "client_version", REAL_CLIENT_VERSION)
    monkeypatch.setattr(game_install, "steam_roots", lambda: looked.append(game.id) or [])
    assert run_checks(game=game)["dota_gc"].status == Status.OK
    assert looked == ([] if game is CS2 else [game.id])


def test_an_outdated_deadlock_is_told_in_its_own_words(net):
    net.clients["deadlock"] = CLIENT - 1
    results = run_checks(game=DEADLOCK)
    gc, verdict = results["dota_gc"], decide(results, game=DEADLOCK)
    assert (gc.status, gc.data) == (Status.WARN, {"client_outdated": True})
    assert gc.summary.params == {"game": "Deadlock", "local": CLIENT - 1, "minimum": CLIENT}
    assert verdict.side == Side.CLIENT
    assert verdict.headline == "Your Deadlock is older than Valve's servers accept"
    assert verdict.explanation.key == "verdict.client_outdated.explanation.deadlock"
    assert "Update Available" in verdict.explanation  # what its menu says, not Dota's "Logging in"


@pytest.mark.parametrize(("outdated", "chosen"), list(permutations(GAMES.values(), 2)), ids=lambda game: game.id)
def test_another_games_outdated_version_says_nothing(net, outdated, chosen):
    net.clients[outdated.id] = 1
    if outdated.version_folder:
        net.http[outdated.gc_client_url] = {"result": {"success": True, "min_allowed_version": 999_999}}
    results = run_checks(game=chosen)
    assert (results["dota_gc"].status, results["dota_gc"].data) == (Status.OK, {})
    assert decide(results, game=chosen).side == Side.PC


# --- what the game shows ----------------------------------------------------------------------------


@pytest.mark.parametrize(("game", "screen"), [(game, screen) for game in GAMES.values() for screen in game.screens],
                         ids=lambda value: getattr(value, "id", value))
def test_each_screen_of_a_game_has_its_own_explanation_and_dotas_steps(monkeypatch, game, screen):
    dota, run = _run(monkeypatch, DOTA2), _run(monkeypatch, game)
    verdict = decide(run.results, screen, game)
    plain = f"verdict.pc.explanation_{screen}"
    assert verdict.explanation.key == (plain if screen == Screen.LAG else game.own(plain))  # a lag is a lag everywhere
    assert _rule(verdict, game) == _rule(decide(dota.results, screen), DOTA2)


@pytest.mark.parametrize("network", ["all-fine", "router-uneven (11)", "gc-down (4)"])
def test_a_screen_the_game_doesnt_have_is_no_answer(monkeypatch, network):
    results = _run(monkeypatch, CS2, NETWORKS[network]).results
    assert decide(results, Screen.LOGGING_IN, CS2) == decide(results, None, CS2)


# --- the terminal and the command line --------------------------------------------------------------

GAME_NAMES = "dota2, cs2, deadlock"  # what the error offers


@EVERY_GAME
@pytest.mark.parametrize("screen", [None, Screen.SEARCHING])
def test_the_terminal_names_the_game_and_prints_its_verdict(net, capsys, game, screen):
    assert wholagged.run_cli(screen, game) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"wholagged {wholagged.__version__} · {game.name} — checking..."
    verdict = decide(run_checks(game=game), screen, game)
    assert all(text in out for text in (verdict.headline, verdict.explanation, *verdict.advice))
    assert not UNFILLED.search(out)
    assert game is DOTA2 or "dota" not in out.lower()


def _started(monkeypatch, *args: str, console: bool = True) -> SimpleNamespace:
    """`main()` with `args` on the command line, on an English computer: what it returned, what it ran and with what,
    and the message boxes. Without a `console` it is a windowed program (pythonw, the Windows build's exe)."""
    went = SimpleNamespace(code=None, ran=[], boxes=[])
    gui = ModuleType("wholagged.gui")  # the real one needs PySide6 and, on a Linux runner, Qt's system libraries
    gui.run_gui = lambda game, language: went.ran.append(("window", game)) or 0
    gui.show_error = went.boxes.append
    monkeypatch.setitem(sys.modules, "wholagged.gui", gui)
    monkeypatch.setattr(i18n, "system_language", lambda: "en")
    monkeypatch.setattr(wholagged, "run_cli", lambda screen, game: went.ran.append(("cli", game, screen)) or 0)
    monkeypatch.setattr(sys, "argv", ["wholagged", *args])
    if not console:
        monkeypatch.setattr(sys, "stdout", None)
        monkeypatch.setattr(sys, "stderr", None)
    went.code = wholagged.main()
    return went


GAME_ARGS = {
    "without-the-option": ([], DOTA2),
    "separate-value": (["--game", "cs2"], CS2),
    "joined-value": (["--game=deadlock"], DEADLOCK),
    "case-and-spaces": (["--game", "  CS2 "], CS2),
    "joined-case": (["--game=DeadLock"], DEADLOCK),
    "last-one-wins": (["--game", "cs2", "--game=deadlock"], DEADLOCK),
    "last-one-wins-over-a-wrong-one": (["--game=xx", "--game", "cs2"], CS2),
    "only-the-exact-option": (["--games", "cs2", "--game-cs2", "--game_id=cs2"], DOTA2),
    "beside-other-options": (["-platform", "offscreen", "--lang", "ru", "--game", "cs2"], CS2),
}


@pytest.mark.parametrize(("args", "game"), GAME_ARGS.values(), ids=GAME_ARGS.keys())
def test_the_game_option_chooses_the_game_for_the_terminal_and_the_window(monkeypatch, capsys, args, game):
    went = _started(monkeypatch, "--cli", *args)
    assert (went.code, went.ran) == (0, [("cli", game, None)])
    went = _started(monkeypatch, *args)
    typed = None if game is DOTA2 else game  # Dota is no case's typed game: the window is told that none was (WL-171)
    assert (went.code, went.ran) == (0, [("window", typed)])
    assert capsys.readouterr() == ("", "")  # main() itself prints nothing


def test_the_window_hears_of_dota_when_it_was_typed(monkeypatch):
    # Else `--game dota2` would open with the game that was picked last.
    assert _started(monkeypatch, "--game", "dota2").ran == [("window", DOTA2)]


INVALID_GAME_ARGS = {
    "unknown": (["--game", "xx"], "xx"),
    "the-name-in-steam": (["--game", "Counter-Strike 2"], "Counter-Strike 2"),
    "the-app-id": (["--game=730"], "730"),
    "nothing-after-it": (["--game"], ""),
    "empty-joined-value": (["--game="], ""),
    "next-option-taken-as-the-value": (["--game", "--lang=en"], "--lang=en"),
    "a-wrong-last-one-wins": (["--game=cs2", "--game", "xx"], "xx"),
    "kelvin-sign": (["--game", "deadloc" + chr(0x212A)], "deadloc" + chr(0x212A)),  # lower() makes it a plain "k"
}


@pytest.mark.parametrize("cli", [[], ["--cli"]], ids=["window", "cli"])  # a wrong value is never ignored, in either
@pytest.mark.parametrize(("args", "value"), INVALID_GAME_ARGS.values(), ids=INVALID_GAME_ARGS.keys())
def test_a_wrong_game_is_a_usage_error_that_lists_the_games(monkeypatch, capsys, args, value, cli):
    went = _started(monkeypatch, *cli, *args)
    assert (went.code, went.ran) == (2, [])
    assert capsys.readouterr() == ("", f'--game: unknown game "{value}". Use one of: {GAME_NAMES}\n')


def test_a_wrong_game_is_reported_in_the_language_that_was_chosen(monkeypatch, capsys):
    # A catalogue of its own: the message is shown as Russian has it, whatever the translation says today.
    monkeypatch.setitem(i18n._catalogues, "ru", {"cli.game_invalid": "ru: {value} / {games}"})
    went = _started(monkeypatch, "--cli", "--game", "xx", "--lang", "ru")  # the order on the line doesn't matter
    assert (went.code, went.ran) == (2, [])
    assert capsys.readouterr() == ("", f"ru: xx / {GAME_NAMES}\n")


def test_the_first_mistake_reported_is_the_one_the_others_depend_on(monkeypatch, capsys):
    # The language decides how the rest is read, and the game which screens there are.
    _started(monkeypatch, "--screen", "zz", "--game", "yy", "--lang", "xx")
    assert capsys.readouterr().err == t("cli.lang_invalid", value="xx", languages="hy, ru, en") + "\n"
    _started(monkeypatch, "--screen", "zz", "--game", "yy")
    assert capsys.readouterr().err == t("cli.game_invalid", value="yy", games=GAME_NAMES) + "\n"


@pytest.mark.parametrize("cli", [[], ["--cli"]], ids=["window", "cli"])
@pytest.mark.parametrize("args", [["--screen", "logging-in", "--game", "cs2"], ["--game=cs2", "--screen=logging-in"]],
                         ids=["screen-first", "game-first"])
def test_a_screen_the_game_doesnt_have_is_a_usage_error_that_lists_only_its_own(monkeypatch, capsys, args, cli):
    went = _started(monkeypatch, *cli, *args)
    assert (went.code, went.ran) == (2, [])
    assert capsys.readouterr() == ("", '--screen: unknown value "logging-in". Use one of: searching, lag\n')


@EVERY_GAME
def test_every_screen_a_game_has_can_be_typed_for_it(monkeypatch, game):
    typed = {screen: str(screen).replace("_", "-") for screen in game.screens}
    assert wholagged.screen_names(game) == {name: screen for screen, name in typed.items()}
    for screen, name in typed.items():
        went = _started(monkeypatch, "--cli", "--game", game.id, "--screen", name)
        assert (went.code, went.ran) == (0, [("cli", game, screen)])


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--game", "xx"], f'--game: unknown game "xx". Use one of: {GAME_NAMES}'),
        (["--game=cs2", "--screen=logging-in"], '--screen: unknown value "logging-in". Use one of: searching, lag'),
    ],
    ids=["game", "screen"],
)
def test_a_mistake_without_a_console_is_shown_in_a_message_box(monkeypatch, args, message):
    went = _started(monkeypatch, *args, console=False)
    assert (went.code, went.ran, went.boxes) == (2, [], [message])


def test_the_window_without_a_console_opens_with_the_game(monkeypatch):
    went = _started(monkeypatch, "--game", "deadlock", console=False)
    assert (went.code, went.ran, went.boxes) == (0, [("window", DEADLOCK)], [])

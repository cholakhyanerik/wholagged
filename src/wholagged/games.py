"""The games wholagged checks, and everything that differs between them: Valve's addresses, the words they show, the
program's name. A new game is one more `Game` here, its texts in the catalogues (`OWN_TEXTS`), and nothing else.

The router, the internet, DNS and Steam are the same for all of them. The names, folders and the games' own words come
from the games' files (SteamDB's GameTracking repositories, December 2026).
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import Screen

_API = "https://api.steampowered.com"

# The texts where the games differ in more than their name: what each shows when it is stuck, where its region is
# chosen, its line on steamstat.us. The plain key is Dota 2's; another game's text is under `<key>.<game id>`.
OWN_TEXTS = frozenset({
    "advice.nearest_region",
    "advice.steamstat",
    "gui.screen.logging_in",
    "gui.screen.searching",
    "verdict.client_outdated.explanation",
    "verdict.pc.explanation",
    "verdict.pc.explanation_logging_in",
    "verdict.pc.explanation_searching",
})


@dataclass(frozen=True)
class Game:
    id: str  # what `--game` takes
    name: str  # as in Steam's library
    short: str  # as players say it, for the middle of a sentence and the window's selector
    app_id: int
    process: str  # what the firewall has to let through, besides Steam
    login: str  # the game's own words while it logs in to its Game Coordinator, in English like its menus
    screens: tuple[Screen, ...]  # what it can show when it is stuck, as far as its own words tell these apart
    # `game/<folder>/steam.inf` holds the installed version. None: Valve doesn't publish the oldest version it accepts,
    # so there is nothing to compare with, and the game's files are never read.
    version_folder: str | None
    outages_url: str | None  # other players' outage reports; None: no page about this game is known

    @property
    def relays_url(self) -> str:
        return f"{_API}/ISteamApps/GetSDRConfig/v1/?appid={self.app_id}"

    @property
    def gc_version_url(self) -> str:
        return f"{_API}/IGCVersion_{self.app_id}/GetServerVersion/v1/"

    @property
    def gc_client_url(self) -> str:
        """The oldest version the Game Coordinator accepts; only for a game with a `version_folder`."""
        return f"{_API}/IGCVersion_{self.app_id}/GetClientVersion/v1/"

    def own(self, key: str) -> str:
        """The catalogue key of this game's text for `key`, one of `OWN_TEXTS`."""
        if key not in OWN_TEXTS:
            raise KeyError(key)
        return key if self is DOTA2 else f"{key}.{self.id}"


DOTA2 = Game(
    id="dota2",
    name="Dota 2",
    short="Dota",
    app_id=570,
    process="dota2.exe",
    login="Logging in…",
    screens=(Screen.SEARCHING, Screen.LOGGING_IN, Screen.LAG),
    version_folder="dota",
    outages_url="https://isdown.app/status/dota-2",
)
# Its menu says the same words while it connects and while it logs in, so there is no LOGGING_IN of its own. Valve
# answers its version request with zeros and has no GetClientVersion for it.
CS2 = Game(
    id="cs2",
    name="Counter-Strike 2",
    short="CS2",
    app_id=730,
    process="cs2.exe",
    login="Connecting to the Counter-Strike network…",
    screens=(Screen.SEARCHING, Screen.LAG),
    version_folder=None,
    outages_url="https://isdown.app/status/counter-strike-global-offensive",  # the page kept the game's old name
)
DEADLOCK = Game(
    id="deadlock",
    name="Deadlock",
    short="Deadlock",
    app_id=1422450,
    process="deadlock.exe",
    login="Logging in…",
    screens=(Screen.SEARCHING, Screen.LOGGING_IN, Screen.LAG),
    version_folder="citadel",  # the game's name inside its own files
    outages_url=None,
)
GAMES: dict[str, Game] = {game.id: game for game in (DOTA2, CS2, DEADLOCK)}  # in the order they are shown

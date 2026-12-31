from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Status(StrEnum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"
    SKIP = "skip"


@dataclass
class CheckResult:
    # summary, details and title are rendered in the language of the run. Most are `i18n.Msg` (a str that keeps
    # its key and params), so `i18n.render()` can show a finished result again in another language.
    key: str
    status: Status
    summary: str
    details: list[str] = field(default_factory=list)
    latency_ms: float | None = None
    # Machine-readable flags for the verdict engine (e.g. {"routing": True}).
    data: dict[str, Any] = field(default_factory=dict)
    title: str = ""


class Side(StrEnum):
    YOU = "you"  # your internet / connection quality
    ISP = "isp"  # the provider's route to Valve, VPN or firewall
    VALVE = "valve"  # Valve's servers
    PC = "pc"  # nothing found on the network: the PC / Steam client or Valve's GC; the window lights no zone for it
    CLIENT = "client"  # the game installed here is older than Valve's servers accept (WL-155); lights the PC
    ROUTER = "router"  # only the router (or the first hop) answered unevenly, nothing past it did (WL-158); lights home
    UNCLEAR = "unclear"


class Screen(StrEnum):
    """What the game shows when it is stuck: the player's own optional answer (WL-148), which the window can't see.
    Only `verdict.decide()` reads it, and only when no check found a problem (its last rule)."""

    SEARCHING = "searching"  # "Searching for…" or "Connecting to…" the Game Coordinator: no GC session yet
    LOGGING_IN = "logging_in"  # "Connected to…; logging in…": the GC answers but doesn't accept the login
    LAG = "lag"  # a match that lags, which isn't a stuck screen


@dataclass
class Verdict:
    # headline, explanation and advice are `i18n.Msg` made by `verdict.decide()`, like CheckResult's texts.
    side: Side
    headline: str
    explanation: str
    advice: list[str] = field(default_factory=list)

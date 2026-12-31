"""Turns check results into one verdict: whose side the problem is on.

`decide()` runs in the worker thread, so every text of a verdict is an `i18n.Msg`: the text of that moment,
which `i18n.render()` can show again in another language. Advice given by several verdicts has one
`advice.*` key, and a phrase used inside other advice (steamstat.us, the hotspot test, the report for the
provider) is a nested `Msg` param, never glued on with `+`.
"""

from __future__ import annotations

import sys

from .checks import GATEWAY_PINGS, fmt_ms
from .games import DOTA2, Game
from .i18n import Msg
from .models import CheckResult, Screen, Side, Status, Verdict

# A clean router clears the home network of the relays' packet loss only when a loss that big would almost surely
# have shown in its pings: the chance of all of them coming back anyway must be this small or less. At the relays'
# 7 % a clean series of 10 still happens half the time; from 21 % on, less than one time in ten.
CLEAN_ROUTER_MAX_CHANCE = 0.1

# The advice whose steps differ between the systems (menus, commands, firewalls), and the systems that have a text of
# their own for it, under `<key>.<system>`. The plain key is Windows', and every other system's where none is named.
SYSTEM_TEXTS: dict[str, frozenset[str]] = {
    "advice.client_update": frozenset({"macos"}),
    "advice.dns_change": frozenset({"linux", "macos"}),
    "advice.dns_flush": frozenset({"linux", "macos"}),
    "advice.dns_hosts_file": frozenset({"linux", "macos"}),
    "advice.firewall_allow": frozenset({"linux", "macos"}),
    "advice.run_during_lag": frozenset({"macos"}),
    "advice.steam_restart": frozenset({"macos"}),
    "advice.vpn_firewall_off": frozenset({"linux", "macos"}),
}


def for_system(key: str) -> str:
    """The catalogue key of `key`'s text for this computer's system; `key` is one of `SYSTEM_TEXTS`.

    `sys.platform` is read on every call, so the Store screenshots and the tests can choose the system.
    """
    own = SYSTEM_TEXTS[key]
    if sys.platform == "win32":
        return key
    system = "macos" if sys.platform == "darwin" else "linux"  # FreeBSD's commands and files are closest to Linux's
    return f"{key}.{system}" if system in own else key


def decide(results: dict[str, CheckResult], screen: Screen | None = None, game: Game = DOTA2) -> Verdict:
    """The verdict for a run about `game`, which only the texts depend on, never the rules. `screen` is what the player
    says the game shows (WL-148): only the last rule, where no check found a problem, reads it, so it can fit that rule's
    text and first steps to the moment, but never override what the checks found. One the game doesn't have is no
    answer."""
    if screen not in game.screens:
        screen = None

    def status(key: str) -> Status:
        res = results.get(key)
        return res.status if res else Status.SKIP

    def flag(key: str, name: str):
        res = results.get(key)
        return res.data.get(name) if res else None

    # Phrases used inside other advice. Made here, not at import, so they are in the language of the run.
    hotspot = Msg("advice.hotspot")
    steamstat = Msg(game.own("advice.steamstat"), game=game.short)
    report_to_isp = Msg("advice.report_to_isp")
    # Advice that names the game and is given by several rules.
    # A firewall on Windows lists programs; elsewhere the game's process may be Proton's, so its name says more.
    firewall_allow = Msg(for_system("advice.firewall_allow"), process=game.process, title=game.name)
    nearest_region = Msg(game.own("advice.nearest_region"), game=game.short)
    verify_files = Msg("advice.verify_files", title=game.name)
    # Advice whose steps depend on the computer's system.
    dns_change = Msg(for_system("advice.dns_change"))
    dns_flush = Msg(for_system("advice.dns_flush"))
    steam_restart = Msg(for_system("advice.steam_restart"))

    # The link to the router and a VPN on top of it, when the system names them. `wifi` is None when it doesn't: then the
    # texts and steps name every possibility, as they do for "if you're on Wi-Fi".
    wifi = flag("gateway", "wifi")
    vpn = bool(flag("gateway", "vpn"))
    check_cable = Msg("advice.check_cable")
    wifi_tip = [] if wifi is False else [Msg("advice.wifi_to_cable") if wifi else Msg("advice.wifi_try_cable")]
    link_tip = wifi_tip or [check_cable]
    vpn_off = Msg("advice.vpn_off_known") if vpn else Msg("advice.vpn_off")
    known_vpn = [vpn_off] if vpn else []  # the first step where it may be the cause and no advice about a VPN stands yet
    vpn_proxy_off = vpn_off if vpn else Msg("advice.vpn_proxy_off")

    # The home network (the `gateway` check): the router, or the first hop when it isn't private. A SKIP
    # (no router found, no reply, a crash) or a missing row leaves every rule as it was without the router.
    # A private next hop is most likely the home router; a public or CGNAT one is the provider's or a VPN's.
    private = bool(flag("gateway", "private"))
    router_answers = status("gateway") in (Status.OK, Status.WARN)
    router_uneven = status("gateway") == Status.WARN
    # Clean: no warning and every reply back. One lost reply of 10 isn't packet loss yet, nor proof of none.
    router_clean = status("gateway") == Status.OK and flag("gateway", "loss") == 0

    # 1. No internet at all.
    if status("internet") == Status.FAIL:
        # 1a. No router: not connected, or the PC dials the internet itself or sends everything into a VPN.
        if flag("gateway", "no_gateway"):
            return _offline_without_a_router(flag, vpn_off)
        # 1b. The router answers, without loss: the home network works, and the internet stops past it. A VPN on top of
        # it can be the one that stopped (many block all traffic when they lose their server), so it is tried first.
        if router_answers and not flag("gateway", "lossy"):
            explanation = Msg("verdict.isp_down.explanation_first_hop")
            if private:
                explanation = Msg("verdict.isp_down.explanation_vpn") if vpn else Msg("verdict.isp_down.explanation")
            advice = [Msg("advice.router_power_cycle"), Msg("advice.call_isp")]
            advice.insert(0 if vpn else 1, vpn_proxy_off)
            return Verdict(
                Side.ISP,
                Msg("verdict.isp_down.headline_vpn") if vpn else Msg("verdict.isp_down.headline"),
                explanation,
                advice,
            )
        # 1c. The router is silent or lossy: can't tell the home network from the provider. A VPN that lost its server
        # often blocks the way to the router too, so a known one is tried first.
        return Verdict(
            Side.YOU,
            Msg("verdict.no_internet.headline"),
            Msg("verdict.no_internet.explanation"),
            [*known_vpn, Msg("advice.router_power_cycle"), *link_tip, Msg("advice.call_isp")],
        )

    # 2. DNS.
    if status("dns") == Status.FAIL or flag("dns", "steam_dns_fail"):
        return Verdict(
            Side.YOU,
            Msg("verdict.dns.headline"),
            Msg("verdict.dns.explanation", game=game.short),
            [dns_change, dns_flush, Msg("advice.dns_vpn_adblock")],
        )
    # The names resolve, but most login servers' only to local addresses: an ad-blocking DNS, a hosts file or a
    # provider that blocks Steam by DNS does that. Changing the DNS helps against the first and the last, so it comes
    # first. A Wi-Fi login page does it too, and its certificate gives it away: rule 3 names that one.
    if flag("steam_cm", "local_dns") and not flag("steam_api", "cert_error"):
        return Verdict(
            Side.YOU,
            Msg("verdict.dns.headline"),
            Msg("verdict.dns.explanation_local"),
            [dns_change, Msg("advice.dns_vpn_adblock"), Msg(for_system("advice.dns_hosts_file")), dns_flush],
        )

    # 3. HTTPS to Valve fails the certificate check: a PC-side problem, not the route.
    if flag("steam_api", "cert_error"):
        advice = [Msg("advice.cert_clock"), Msg("advice.cert_antivirus"), Msg("advice.cert_captive_portal")]
        if sys.platform == "darwin":
            advice.append(Msg("advice.cert_macos_python"))
        elif sys.platform != "win32":  # the certificates come from a package there
            advice.append(Msg("advice.cert_linux_package"))
        return Verdict(Side.YOU, Msg("verdict.cert.headline"), Msg("verdict.cert.explanation"), advice)

    # 4. Valve answered, but with an error, or the GC is down.
    if (status("steam_api") == Status.WARN and flag("steam_api", "server_error")) or flag("dota_gc", "gc_down"):
        return Verdict(
            Side.VALVE,
            Msg("verdict.valve.headline"),
            Msg("verdict.valve.explanation", game=game.short),
            [Msg("advice.steamstat_wait", steamstat=steamstat), Msg("advice.valve_recovers"),
             Msg("advice.after_patch")],
        )

    # 5. Internet works, but no Steam server is reachable at all.
    if status("steam_api") == Status.FAIL and status("steam_cm") == Status.FAIL:
        return Verdict(
            Side.UNCLEAR,
            Msg("verdict.unreachable.headline"),
            Msg("verdict.unreachable.explanation"),
            [Msg("advice.steamstat_all_red", steamstat=steamstat), Msg("advice.if_green_hotspot", hotspot=hotspot),
             Msg(for_system("advice.vpn_firewall_off"))],
        )

    # 6. Part of Valve is reachable, part is blocked.
    if Status.FAIL in (status("steam_api"), status("steam_cm")) or status("steam_cm") == Status.WARN:
        return Verdict(
            Side.ISP,
            Msg("verdict.partial.headline"),
            Msg("verdict.partial.explanation"),
            [firewall_allow, vpn_proxy_off, hotspot, report_to_isp],
        )

    # 7. Steam is fine, but Valve's game relays don't answer.
    if flag("relays", "routing"):
        return Verdict(
            Side.ISP,
            Msg("verdict.routing.headline"),
            Msg("verdict.routing.explanation"),
            [*known_vpn, hotspot, report_to_isp, Msg("advice.gaming_vpn")],
        )

    # 8. Connected, but the connection quality is bad. The router tells where it starts.
    quality = _quality(flag, nearest_region, report_to_isp, on_cable=wifi is False)
    if quality is not None:
        headline, problem, advice = quality
        # 8a. The router warns too: the trouble starts on the first hop. A private one is most likely the home
        # network, but a cable straight from the provider can have a 10.x next hop too: the text says so, unless the
        # way there is Wi-Fi. A VPN whose adapter we can't tell shows its own next hop here, hence its advice.
        if router_uneven and private:
            headline = Msg("verdict.home_network.headline")
            explanation = Msg("verdict.home_network.explanation", problem=problem)
            if wifi:
                headline = Msg("verdict.home_network.headline_wifi")
                explanation = Msg("verdict.home_network.explanation_wifi", problem=problem)
            elif wifi is False:
                headline = Msg("verdict.home_network.headline_cable")
                explanation = Msg("verdict.home_network.explanation_cable", problem=problem)
            report = (Msg("advice.report_if_still", report_to_isp=report_to_isp) if wifi is False
                      else Msg("advice.report_if_same_on_cable", report_to_isp=report_to_isp))
            return Verdict(
                Side.YOU,
                headline,
                explanation,
                [*link_tip, Msg("advice.restart_router"), Msg("advice.close_downloads_torrents"), vpn_off, report],
            )
        # 8b. A public or CGNAT first hop warns: the provider's equipment (or a VPN's). The computer sits right on
        # the provider's line, so its own downloads fill it and look the same: closing them comes first.
        if router_uneven:
            return Verdict(
                Side.ISP,
                Msg("verdict.first_hop.headline"),
                Msg("verdict.first_hop.explanation", problem=problem),
                [Msg("advice.close_downloads_everywhere"), vpn_off, check_cable, hotspot, report_to_isp],
            )
        # 8c. The router answers cleanly: the trouble starts past it. Packet loss only when it is big enough to have
        # shown in the router's pings. A line filled from home looks the same, so closing downloads comes first;
        # and a short Wi-Fi burst can miss the router's pings, so a cable test comes before the call to the provider.
        # A VPN that is surely on comes before all of these: turning it off tells the two apart at once.
        if router_clean and _router_would_show(flag("relays", "loss") if flag("relays", "lossy") else None):
            explanation = Msg("verdict.past_router.explanation_first_hop", problem=problem)
            if private:
                explanation = (Msg("verdict.past_router.explanation_vpn", problem=problem) if vpn
                               else Msg("verdict.past_router.explanation", problem=problem))
            advice = [Msg("advice.close_downloads_everywhere"), *wifi_tip, hotspot, report_to_isp]
            if flag("relays", "high_ping"):
                advice.insert(1, nearest_region)
            advice.insert(0 if vpn else advice.index(hotspot), vpn_off)
            headline = Msg("verdict.past_router.headline_vpn") if vpn else Msg("verdict.past_router.headline")
            return Verdict(Side.ISP, headline, explanation, advice)
        # 8d. The router wasn't measured, lost one reply, or its pings were too few to rule out the relays' loss:
        # can't tell where it starts. On a Mac no router is seen under a VPN, so this is its usual rule there.
        return Verdict(Side.YOU, headline, problem, known_vpn + advice)

    # From here on nothing past the router failed, but the relays may not have been measured: say so.
    # Only a blocked ICMP is the network's doing; a bad relay list or a failed download is not.
    relays_note: list[str] = []
    if status("relays") == Status.SKIP:
        relays_note = [Msg("advice.relays_icmp_blocked") if flag("relays", "icmp_blocked")
                       else Msg("advice.relays_unchecked")]

    # 9. Nothing above matched, but the game installed on this computer is older than the GC accepts
    # (`client_outdated`): the GC refuses the login and Dota hangs on "Logging in" until Steam updates it. A network
    # problem found above is direct evidence and wins: this version comes from Steam's files, which any local user
    # may edit, so it is a hint. It comes before the GC's own switch below: restarting Steam is the sure step, waiting
    # isn't. The texts never call the network fine (the router may warn, the relays may be unmeasured).
    if flag("dota_gc", "client_outdated"):
        # The GC answered (an outdated client needs its answer), so its note is the one for an answering GC: the
        # version is a hint, and an overloaded GC refuses logins too, so steamstat.us stays the step after the update.
        advice = [Msg(for_system("advice.client_update"), game=game.short), verify_files,
                  Msg("advice.gc_steamstat_first", steamstat=steamstat)]
        if router_uneven and private:
            advice += link_tip
        return Verdict(Side.CLIENT, Msg("verdict.client_outdated.headline", game=game.short),
                       Msg(game.own("verdict.client_outdated.explanation"), game=game.short), advice + relays_note)

    # 10. Nothing above matched, but Valve is switching the GC to another version (`gc_updating`): while it restarts,
    # the game can hang while it logs in and matches drop to "Reconnect". A network problem found above is direct evidence
    # and wins over this one. The texts never call the network fine (the router may warn, the relays may be
    # unmeasured), and the signal isn't confirmed live yet: restarting Steam stays as the step after waiting.
    if flag("dota_gc", "gc_updating"):
        advice = [Msg("advice.gc_update_wait", game=game.short), Msg("advice.valve_recovers"), steamstat,
                  steam_restart]
        if router_uneven and private:
            advice += link_tip
        return Verdict(Side.VALVE, Msg("verdict.gc_updating.headline", game=game.short),
                       Msg("verdict.gc_updating.explanation", game=game.short, login=game.login), advice + relays_note)

    # 11 and 12. Everything past the router answers. Valve's GC can still refuse logins (overloaded or restarting)
    # while it answers the Web API, and that can't be seen from outside: steamstat.us comes first.
    gc_note = (Msg("advice.gc_unchecked", steamstat=steamstat) if status("dota_gc") == Status.SKIP
               else Msg("advice.gc_steamstat_first", steamstat=steamstat))
    advice = [
        gc_note,
        steam_restart,
        verify_files,
        Msg("advice.clear_launch_options", title=game.name),
        firewall_allow,
        vpn_off,
        *relays_note,
    ]

    # 11. Only the router warns. Routers often answer pings to themselves last, and nothing past it suffered, so
    # the network past it is fine, but the verdict mustn't say so under a yellow row without a word about it: its side
    # is the router's own (`Side.ROUTER`, WL-158), not `Side.PC`, whose chip and report line call the network fine.
    if router_uneven:
        if private:
            explanation = (Msg("verdict.router_uneven.explanation_cable", game=game.short) if wifi is False
                           else Msg("verdict.router_uneven.explanation", game=game.short))
            return Verdict(Side.ROUTER, Msg("verdict.router_uneven.headline"), explanation, link_tip + advice)
        return Verdict(Side.ROUTER, Msg("verdict.router_uneven.headline_first_hop"),
                       Msg("verdict.router_uneven.explanation_first_hop", game=game.short), advice)

    # 12. Everything answers. What the game shows (`screen`, if the player said) points at different places, so it picks
    # the explanation and the first steps; the headline stays, since the checks found the network fine either way.
    if screen == Screen.SEARCHING:
        # No GC session yet: it runs through Steam, so Steam comes first; the firewall and a VPN can block it.
        advice = [Msg("advice.steam_online", game=game.short), gc_note, steam_restart, verify_files,
                  firewall_allow, vpn_off, *relays_note]
        return Verdict(Side.PC, Msg("verdict.pc.headline"),
                       Msg(game.own("verdict.pc.explanation_searching"), game=game.short), advice)
    if screen == Screen.LOGGING_IN:
        # Connected, so a firewall isn't it: the GC's side first, then a Steam that has to start again.
        advice = [gc_note, steam_restart, verify_files, vpn_off, *relays_note]
        return Verdict(Side.PC, Msg("verdict.pc.headline"),
                       Msg(game.own("verdict.pc.explanation_logging_in"), game=game.short), advice)
    if screen == Screen.LAG:
        # A lag isn't a stuck login: no GC note. The check is one 10-20 s sample, so it is run again during the lag.
        advice = [Msg(for_system("advice.run_during_lag")), nearest_region, Msg("advice.close_downloads_everywhere"),
                  *wifi_tip, vpn_off, *relays_note]
        # Ping, loss and jitter are only "normal" when the relays were measured.
        explanation = (Msg("verdict.pc.explanation_lag_unmeasured") if status("relays") == Status.SKIP
                       else Msg("verdict.pc.explanation_lag"))
        return Verdict(Side.PC, Msg("verdict.pc.headline"), explanation, advice)
    return Verdict(Side.PC, Msg("verdict.pc.headline"), Msg(game.own("verdict.pc.explanation"), game=game.short), advice)


def _offline_without_a_router(flag, vpn_off: Msg) -> Verdict:
    """No internet, and no router to ask: the routing table tells a VPN, a dial-up link and a missing connection apart."""
    # A VPN first, even over a dial-up link: it is what the traffic enters, and turning it off takes a second.
    if flag("gateway", "vpn"):
        steps = ([Msg("advice.redial"), Msg("advice.call_isp_dialup")] if flag("gateway", "dial_up")
                 else [Msg("advice.check_connected"), Msg("advice.router_power_cycle"), Msg("advice.call_isp")])
        return Verdict(Side.YOU, Msg("verdict.vpn_down.headline"), Msg("verdict.vpn_down.explanation"), [vpn_off, *steps])
    # The dialled connection is up (a dropped one takes its route with it), but nothing answers through it. A stuck link
    # and a provider that is down look the same from here.
    if flag("gateway", "dial_up"):
        return Verdict(Side.YOU, Msg("verdict.dial_up.headline"), Msg("verdict.dial_up.explanation"),
                       [Msg("advice.redial"), vpn_off, Msg("advice.call_isp_dialup")])
    advice = [Msg("advice.check_connected"), Msg("advice.reconnect_dialup"), vpn_off, Msg("advice.router_power_cycle"),
              Msg("advice.call_isp")]
    if flag("gateway", "no_route"):
        return Verdict(Side.YOU, Msg("verdict.no_route.headline"), Msg("verdict.no_route.explanation"), advice)
    # The table couldn't be read, or it holds something we don't know: the text names every cause.
    return Verdict(Side.YOU, Msg("verdict.not_connected.headline"), Msg("verdict.not_connected.explanation"), advice)


def _router_would_show(loss_pct: float | None) -> bool:
    """Whether a clean router rules the home network out: always for ping and jitter, which every reply measures;
    for packet loss, only when that loss would almost surely have taken one of the router's replies too."""
    if loss_pct is None:
        return True
    return (1 - loss_pct / 100) ** GATEWAY_PINGS <= CLEAN_ROUTER_MAX_CHANCE


def _quality(
    flag, nearest_region: Msg, report_to_isp: Msg, *, on_cable: bool
) -> tuple[Msg, Msg, list[str]] | None:
    """The relays' quality problem, if any: its headline, explanation and advice when the router can't say more."""
    cable = Msg("advice.check_cable") if on_cable else Msg("advice.use_cable")
    if flag("relays", "lossy"):
        return (
            Msg("verdict.lossy.headline"),
            Msg("verdict.lossy.explanation", loss=flag("relays", "loss")),
            [cable, Msg("advice.close_downloads_torrents"), Msg("advice.restart_router"),
             Msg("advice.report_if_still", report_to_isp=report_to_isp) if on_cable
             else Msg("advice.report_if_loss_on_cable", report_to_isp=report_to_isp)],
        )
    if flag("relays", "high_ping"):
        return (
            Msg("verdict.high_ping.headline"),
            Msg("verdict.high_ping.explanation", ms=fmt_ms(flag("relays", "best_ms"))),
            [nearest_region, Msg("advice.network_hog"), report_to_isp],
        )
    if flag("relays", "jittery"):
        return (
            Msg("verdict.jittery.headline"),
            Msg("verdict.jittery.explanation", jitter=fmt_ms(flag("relays", "jitter"))),
            [cable, Msg("advice.close_downloads"), Msg("advice.restart_router")],
        )
    return None

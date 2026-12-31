"""English texts, also the fallback for a key that a language doesn't have yet."""

from __future__ import annotations

# The games (`wholagged.games`): {game} is the chosen game's short name ("Dota", "CS2", "Deadlock"), {title} its name in
# Steam's library ("Dota 2", "Counter-Strike 2", "Deadlock"), {login} its own words while it logs in ("Logging in…",
# "Connecting to the Counter-Strike network…"). A key that ends in .cs2 or .deadlock is that game's own text; the key
# without an ending is then Dota 2's (`games.OWN_TEXTS`).
MESSAGES: dict[str, str] = {
    "app.subtitle": "Checks your {title} connection: is the problem your internet, your provider, or Valve's servers?",
    # The seven checks (`checks.CHECKS`): the row title, and the hint shown before and while the check runs
    # (the window adds "…" after the hint while the check runs).
    "check.gateway.title": "Home network (router)",
    "check.gateway.hint": "Ping, packet loss and jitter to your router",
    "check.internet.title": "Internet connection",
    "check.internet.hint": "Connects to the Cloudflare, Google and Quad9 servers",
    "check.dns.title": "DNS",
    "check.dns.hint": "Resolves the Steam and Google addresses",
    "check.steam_api.title": "Steam Web API",
    "check.steam_api.hint": "Gets the list of login servers from Valve",
    "check.steam_cm.title": "Steam login servers",
    "check.steam_cm.hint": "Connects to the nearest Steam CM servers",
    "check.dota_gc.title": "{title} Game Coordinator",
    "check.dota_gc.hint": "Asks the Web API for the GC version",
    "check.relays.title": "Valve's game network",
    "check.relays.hint": "Ping, packet loss and jitter to Valve's relays",
    # Results of the checks, without a final full stop. {ms} is already formatted ("42 ms", "<1 ms"); {error} is
    # one of the error.* texts or the system's own words for the error. `t()` has no plural forms, so a count
    # ({count}, {ok}, {total}, {sent}) never stands right before the noun it counts: a label goes first
    # ("login servers: {count}"), or the fraction stands alone in brackets ("({ok}/{total})").
    "check.probe_failed": "{target} — failed ({error})",
    # Home network: the router (the default gateway). {ip} is only ever a private address like 192.168.1.1;
    # a public one is never shown (address_hidden). {loss} is a percentage, keep its ":.0f"; {ms}, {avg} and
    # {jitter} are formatted like "2 ms", or "—". {sent} is the number of pings sent to the router (10 by default).
    "check.gateway.not_found": "Couldn't find your router's address",
    "check.gateway.not_found_why": (
        "Your computer has no default route through a router: it isn't connected to a network, "
        "or it connects to the internet itself (PPPoE, a mobile modem) or through a VPN"
    ),
    # Why there is no router to measure, when the routing table says it.
    "check.gateway.no_route_why": (
        "Your computer's routing table has no way to the internet: it isn't connected to a network, "
        "the router gave it no address, or the connection it dials itself (PPPoE, a mobile modem) is down"
    ),
    "check.gateway.vpn_why": "All traffic goes into a VPN, and the router under it can't be seen",
    "check.gateway.dial_up": "Can't see a router: your computer dials its connection itself",
    "check.gateway.dial_up_why": "It's PPPoE, L2TP, a mobile modem or a built-in VPN; a router behind it, if any, can't be seen",
    "check.gateway.address": "Router: {ip}",
    # How the computer reaches the router. Each is a line of its own under the router's address.
    "check.gateway.over_wifi": "Your computer is on Wi-Fi",
    "check.gateway.over_cable": "Your computer is on a cable",
    "check.gateway.over_vpn": "Traffic to the internet goes through a VPN",
    "check.gateway.address_hidden": (
        "The first hop isn't a home router (its address isn't shown): "
        "your computer is connected straight to the provider or through a VPN"
    ),
    "check.gateway.no_reply": "The router doesn't answer ping, so we can't measure your home network",
    "check.gateway.quality": "Pings sent: {sent}, loss {loss:.0f}%, average {avg}, jitter {jitter}",
    "check.gateway.lossy": "Packet loss already on the way to the router: {loss:.0f}%",
    "check.gateway.high_ping": "The router answers slowly: usually {ms}",
    "check.gateway.jittery": "The ping to the router jumps around (jitter {jitter})",
    "check.gateway.ok": "The router answers: {ms}, loss {loss:.0f}%, jitter {jitter}",
    # The same results when the first hop is not a home router (a public or CGNAT address: the provider's or
    # a VPN's equipment). The detail line address_hidden says so.
    "check.gateway.first_hop_no_reply": "The first hop doesn't answer ping, so we can't measure it",
    "check.gateway.first_hop_lossy": "Packet loss already on the way to the first hop: {loss:.0f}%",
    "check.gateway.first_hop_high_ping": "The first hop answers slowly: usually {ms}",
    "check.gateway.first_hop_jittery": "The ping to the first hop jumps around (jitter {jitter})",
    "check.gateway.first_hop_ok": "The first hop answers: {ms}, loss {loss:.0f}%, jitter {jitter}",
    "check.internet.fail": "No internet: couldn't connect to any outside server",
    "check.internet.ok": "The internet works ({ok}/{total}, {ms})",
    "check.dns.name_failed": "{name} — didn't resolve ({error})",
    "check.dns.fail": "DNS isn't working: none of the addresses resolved",
    "check.dns.some_failed": "Addresses that didn't resolve: {names}",
    "check.dns.ok": "All addresses resolved ({ms})",
    "check.steam_api.server_error": "Steam answered with an error ({error})",
    "check.steam_api.cert_error": "Couldn't set up a secure (HTTPS) connection to Steam ({error})",
    "check.steam_api.certificate": "Certificate: {reason}",
    "check.steam_api.unreachable": "Couldn't reach the Steam Web API ({error})",
    "check.steam_api.empty": "Steam answered, but the login server list is empty",
    "check.steam_api.ok": "The Steam Web API answered ({ms}, login servers: {count})",
    "check.steam_api.data_centers": "Nearest data centers: {dcs}",
    # Steam login (CM) servers; the "web" texts are used when the CM list could not be fetched.
    # check.steam_cm.partial: fewer than half of the servers answered.
    "check.steam_cm.fallback": "Couldn't get the login server list, so Steam's web servers were checked instead",
    "check.steam_cm.fail": "Couldn't connect to any Steam login server",
    "check.steam_cm.web_fail": "Couldn't connect to any Steam web server",
    "check.steam_cm.ok": "Steam login servers are reachable ({ok}/{total}, median {ms})",
    "check.steam_cm.web_ok": "Steam web servers are reachable ({ok}/{total}, median {ms})",
    "check.steam_cm.partial": "Only some servers are reachable ({ok}/{total})",
    # The game's Game Coordinator. {version} is Valve's version number; in check.dota_gc.updating, {active} is the GC
    # version running now and {deploy} the one Valve is switching to; in check.dota_gc.client_outdated, {local} is the
    # game's version installed on this computer and {minimum} the oldest one the GC accepts (all version numbers, not
    # counts). check.dota_gc.note is the detail line under every GC result. The games' own messages ("Logging in…",
    # "Reconnect") stay in English.
    "check.dota_gc.note": (
        "Checked indirectly, through Valve's Web API: even when the GC answers here, an overloaded or restarting "
        'GC can keep {game} on "{login}". To be sure, look at steamstat.us'
    ),
    "check.dota_gc.down": "The {game} GC isn't answering ({error})",
    "check.dota_gc.unknown": "Couldn't check ({error})",
    "check.dota_gc.bad_answer": "The answer isn't what we expected, so we can't tell",
    "check.dota_gc.ok": "The {game} GC is answering ({ms})",
    "check.dota_gc.ok_version": "The {game} GC is answering ({ms}, version {version})",
    "check.dota_gc.updating": (
        "Valve is switching the GC to another version ({active} → {deploy}, {ms}): logins may hang until it's done"
    ),
    "check.dota_gc.client_outdated": (
        "The {game} on this computer (version {local}) is older than the GC accepts (version {minimum}): logins fail "
        "until Steam updates it"
    ),
    # Valve's game network (relays). {pop} is a relay site's name from Valve ("Frankfurt"); {loss} is a
    # percentage, keep its ":.0f" (no decimals); {avg} and {jitter} are formatted like {ms}, or "—".
    # {sent} is the number of pings sent to one relay (10 by default).
    "check.relays.list_failed": "Couldn't get the relay list ({error})",
    "check.relays.empty": "The relay list is empty",
    "check.relays.routing": "Valve's relays don't answer ping, though the rest of the internet does",
    "check.relays.checked": "Relays checked: {count}",
    "check.relays.icmp_blocked": "ICMP ping seems to be blocked on this network, so we can't check the relays",
    "check.relays.responded": "Relays that answered: {ok}/{total}",
    "check.relays.quality": "{pop}: pings sent {sent}, loss {loss:.0f}%, average {avg}, jitter {jitter}",
    "check.relays.lossy": "Packet loss {loss:.0f}%: the connection is unstable",
    "check.relays.high_ping": "High ping: {ms} ({pop})",
    "check.relays.jittery": "The ping jumps around (jitter {ms})",
    "check.relays.ok": "Best: {pop}, {ms}, loss {loss:.0f}%",
    # The runner: a check after a failed internet check, and a check that crashed (a bug in the app).
    "check.skipped_no_internet": "Skipped because there's no internet",
    "check.internal_error": "Internal error in the check: {error}",
    # The verdict (`verdict.decide()`): one headline and one explanation per rule. {loss} is a raw percentage,
    # keep its ":.0f" (no decimals); {ms} and {jitter} are already formatted like "187 ms". Headlines have no
    # final full stop; explanations are full sentences that end with one.
    "verdict.no_internet.headline": "The problem is your internet",
    "verdict.no_internet.explanation": "Your computer can't connect to any outside server, not just Valve's.",
    "verdict.not_connected.headline": "No router and no internet: check your connection",
    "verdict.not_connected.explanation": (
        "Your computer found no router and can't reach any server. Usually the cable is unplugged, or the Wi-Fi "
        "is off or not connected. If your computer dials the internet itself (PPPoE, a USB modem) or uses a VPN, "
        "that connection may be down, or the provider behind it."
    ),
    # The same, when the routing table tells which one it is.
    "verdict.no_route.headline": "Your computer isn't connected: it has no way out to the internet",
    "verdict.no_route.explanation": (
        "Usually the network cable is unplugged, or the Wi-Fi is off or not connected. It also happens when the router "
        "gave your computer no address, or when the connection your computer dials itself (PPPoE, a USB modem) is down."
    ),
    "verdict.dial_up.headline": "PPPoE, modem or VPN connected, but there's no internet",
    "verdict.dial_up.explanation": (
        "Your computer dials its connection itself (PPPoE, a mobile modem or a built-in VPN). That connection is up, "
        "but no server answers through it: it's stuck, or the provider (or the VPN) behind it is down."
    ),
    "verdict.vpn_down.headline": "No internet through your VPN",
    "verdict.vpn_down.explanation": (
        "All your traffic goes into a VPN, and no server answers through it. Either the VPN has lost its connection "
        "(many then block the internet on purpose), or there's no internet under it."
    ),
    "verdict.isp_down.headline": "The internet stops on the provider's side",
    "verdict.isp_down.headline_vpn": "The internet stops in your VPN or at the provider under it",
    "verdict.isp_down.explanation": (
        "Your router answers, so your home network works up to it. But no server past it answers: "
        "the connection breaks on the provider's line, between the router and the provider, or in a VPN if you "
        "use one."
    ),
    "verdict.isp_down.explanation_vpn": (
        "Your router answers, so your home network works up to it. But your traffic goes through a VPN, and no server "
        "answers: either the VPN has lost its connection (many then block the internet on purpose), or the "
        "connection breaks on the provider's line under it."
    ),
    "verdict.isp_down.explanation_first_hop": (
        "The first hop answers (the provider's equipment, or a VPN's), but no server past it does: "
        "the connection breaks on the provider's side or in the VPN."
    ),
    "verdict.dns.headline": "The problem is DNS",
    "verdict.dns.explanation": (
        "The internet works, but Steam's addresses don't resolve, so {game} can't find Valve's servers."
    ),
    "verdict.dns.explanation_local": (
        "The internet works, but for Steam's servers your DNS gives a local address instead of the real one, so Steam "
        "can't reach them. Usually it's an ad blocker, a changed hosts file or your provider's DNS."
    ),
    "verdict.cert.headline": "The problem is the HTTPS certificate check",
    "verdict.cert.explanation": (
        "The internet works, but a secure (HTTPS) connection to Steam can't be set up "
        "because the certificate check fails. This usually isn't a provider problem: "
        "the cause is on your computer or on the network's sign-in page."
    ),
    "verdict.valve.headline": "The problem is most likely on Valve's side",
    "verdict.valve.explanation": (
        "Your connection gets through to Valve's servers, but Valve returns an error "
        "or the {game} GC isn't answering. There's nothing to fix on your side."
    ),
    "verdict.unreachable.headline": "You can't reach Valve's servers",
    "verdict.unreachable.explanation": (
        "The internet works, but none of Steam's servers could be reached. "
        "Either Steam is completely down, or your provider, a VPN or a firewall is blocking the way to Valve."
    ),
    "verdict.partial.headline": "Some of Valve's servers are blocked for you",
    "verdict.partial.explanation": (
        "Some Steam servers answer and some don't. This is usually caused by a firewall, a VPN "
        "or your provider's routing."
    ),
    "verdict.routing.headline": "The route to Valve's game network is broken",
    "verdict.routing.explanation": (
        "Steam and the internet are reachable, but Valve's relay servers don't answer ping. "
        "This is usually a routing problem at your provider."
    ),
    "verdict.lossy.headline": "The connection works, but it's unstable (packet loss)",
    "verdict.lossy.explanation": (
        "About {loss:.0f}% of packets get lost on the way to Valve's relay servers. "
        "That's exactly what causes lag, disconnects and losing the connection to the GC."
    ),
    "verdict.high_ping.headline": "The connection works, but the ping is high",
    "verdict.high_ping.explanation": (
        "Your ping to Valve's nearest relay is {ms}. You can play, but you'll feel the lag."
    ),
    "verdict.jittery.headline": "The connection works, but the ping jumps around",
    "verdict.jittery.explanation": (
        "Jitter is {jitter}: the ping keeps jumping, and in the game that feels like rubber-banding."
    ),
    # Where a quality problem starts, from the home network check. {problem} is the whole explanation of the relays'
    # problem (verdict.lossy / high_ping / jittery .explanation): one or two full sentences.
    "verdict.home_network.headline": "The trouble starts at home: between your computer and the router",
    "verdict.home_network.explanation": (
        "{problem} Pings to your router show the trouble too, so it starts before the connection even leaves "
        "your home: most often it's the Wi-Fi, a cable or the router itself. If your computer is plugged straight "
        "into the provider's cable, without a router of your own, it's the provider's first hop."
    ),
    "verdict.first_hop.headline": "The trouble starts at the provider's first hop",
    "verdict.first_hop.explanation": (
        "{problem} Pings to the first hop (the provider's equipment, or a VPN's) show the trouble too, "
        "so it starts right where your computer connects to the provider. The one exception is a line filled "
        "from home: downloads, updates or streams on this or other devices."
    ),
    # The same, when the system says how the computer reaches the router.
    "verdict.home_network.headline_wifi": "The trouble starts at home: most likely it's your Wi-Fi",
    "verdict.home_network.explanation_wifi": (
        "{problem} Pings to your router show the trouble too, and your computer reaches it over Wi-Fi: a weak signal "
        "or too many networks around you cause this most often. Less often it's the router itself."
    ),
    "verdict.home_network.headline_cable": "The trouble starts at home: most likely it's the cable or the router",
    "verdict.home_network.explanation_cable": (
        "{problem} Pings to your router show the trouble too, although your computer is on a cable: so it's the "
        "cable, the port it's plugged into, the router itself or a device between them. If the cable comes straight from the provider, "
        "without a router of your own, it's the provider's first hop."
    ),
    "verdict.past_router.headline": "The trouble is on the provider's side, not in your home network",
    "verdict.past_router.headline_vpn": "The trouble is in your VPN or at the provider, not in your home network",
    "verdict.past_router.explanation": (
        "{problem} Your router answers quickly and without loss, so the trouble starts past it: on the "
        "provider's line, on its route to Valve, or in a VPN if you use one. The one exception is a line filled "
        "from home: downloads, updates or streams on other devices."
    ),
    "verdict.past_router.explanation_vpn": (
        "{problem} Your router answers quickly and without loss, so the trouble starts past it: in the VPN your "
        "traffic goes through, or on the provider's line under it. The one exception is a line filled from home: "
        "downloads, updates or streams on other devices."
    ),
    "verdict.past_router.explanation_first_hop": (
        "{problem} The first hop (the provider's equipment, or a VPN's) answers quickly and without loss, so the "
        "trouble starts further along the provider's route to Valve. The one exception is a line filled from "
        "home: downloads, updates or streams on other devices."
    ),
    # No network rule above matched, but Valve is switching the GC to another version (`gc_updating`). The games'
    # own messages ("Searching…", "Connecting…", "Logging in…", "Reconnect") are quoted in English in every language.
    "verdict.gc_updating.headline": "Valve is updating the {game} Game Coordinator right now",
    "verdict.gc_updating.explanation": (
        "Steam answers, but Valve is switching the GC to another version. While it restarts, {game} can hang on "
        '"{login}" and matches can drop to "Reconnect"; it usually passes on its own within minutes.'
    ),
    # No network rule above matched, but the game installed on this computer is older than the GC accepts
    # (`client_outdated`). It never says the network is fine: the router may warn, the relays may be unmeasured. Valve
    # doesn't publish CS2's oldest accepted version, so CS2 has no text of its own here.
    "verdict.client_outdated.headline": "Your {game} is older than Valve's servers accept",
    "verdict.client_outdated.explanation": (
        "Steam and Valve's servers answer, but the Game Coordinator only lets in a newer Dota than the one installed "
        'on this computer. It refuses the login, so Dota hangs on "Logging in…" until the game is updated. This '
        "usually happens right after a patch."
    ),
    "verdict.client_outdated.explanation.deadlock": (
        "Steam and Valve's servers answer, but the Game Coordinator only lets in a newer {game} than the one "
        'installed on this computer. Until the game is updated, matchmaking won\'t start and the menu says "Update '
        'Available". This usually happens right after a patch.'
    ),
    # Everything answers. A GC hang is then most often Valve's GC (overloaded or restarting), which looks fine
    # from outside, so these texts never blame the computer alone.
    "verdict.pc.headline": "Your network is fine all the way to Valve",
    "verdict.pc.explanation": (
        "The internet, DNS, Steam and Valve's game network all answer. If Dota is still stuck on the Game "
        'Coordinator ("Searching…", "Connecting…" or "Logging in…"), it\'s most often Valve\'s GC itself: '
        "overloaded or restarting, especially after a patch, while from outside it looks fine. If steamstat.us "
        "shows it green and the problem doesn't go away, it's probably on your computer or in the Steam client."
    ),
    "verdict.pc.explanation.cs2": (
        "The internet, DNS, Steam and Valve's game network all answer. If {game} still says \"Connecting to the "
        "Counter-Strike network…\", it's most often Valve's Game Coordinator (GC), the server behind that network: "
        "overloaded or restarting, especially after a patch, while from outside it looks fine. If steamstat.us shows "
        "it green and the problem doesn't go away, it's probably on your computer or in the Steam client."
    ),
    "verdict.pc.explanation.deadlock": (
        "The internet, DNS, Steam and Valve's game network all answer. If {game} still isn't connected (\"Network Not "
        "Connected\" or \"Logging in…\"), it's most often Valve's Game Coordinator (GC), the server its network runs "
        "on: overloaded or restarting, especially after a patch, while from outside it looks fine. If steamstat.us "
        "shows it green and the problem doesn't go away, it's probably on your computer or in the Steam client."
    ),
    # The same verdict when the player said what the game shows (the window's optional choice, `models.Screen`): only the
    # explanation differs, as the checks found the network fine either way. They never promise that the GC is at
    # fault: from outside it can't be seen.
    "verdict.pc.explanation_searching": (
        'The internet, DNS and Steam\'s servers answer. "Searching…" and "Connecting…" mean Dota hasn\'t reached '
        "its Game Coordinator through Steam yet. Most often that's Valve's GC itself (overloaded or restarting, "
        "especially after a patch), which looks fine from outside; next comes a Steam client on this computer that "
        "is stuck or offline."
    ),
    "verdict.pc.explanation_searching.cs2": (
        'The internet, DNS and Steam\'s servers answer. "Connecting to the Counter-Strike network…" means {game} '
        "isn't logged in to Valve's Game Coordinator (GC) yet, which it reaches through Steam. Most often that's the "
        "GC itself (overloaded or restarting, especially after a patch), which looks fine from outside; next comes a "
        "Steam client on this computer that is stuck or offline."
    ),
    "verdict.pc.explanation_searching.deadlock": (
        'The internet, DNS and Steam\'s servers answer. "Network Not Connected" means {game} has no connection to its '
        "Game Coordinator (GC), which it reaches through Steam. Most often that's Valve's GC itself (overloaded or "
        "restarting, especially after a patch), which looks fine from outside; next comes a Steam client on this "
        "computer that is stuck or offline."
    ),
    "verdict.pc.explanation_logging_in": (
        'The internet, DNS and Steam\'s servers answer. "Connected…; logging in…" means Dota reached the Game '
        "Coordinator and waits for it to accept the login. That wait is most often on Valve's side: an overloaded "
        "or restarting GC refuses logins, especially after a patch, while from outside it looks fine. If "
        "steamstat.us shows it green and the problem doesn't go away, it's probably the Steam client or an old "
        "Dota on this computer."
    ),
    "verdict.pc.explanation_logging_in.deadlock": (
        'The internet, DNS and Steam\'s servers answer. "Logging in…" means {game} waits for its Game Coordinator '
        "(GC) to let it in. That wait is most often on Valve's side: an overloaded or restarting GC refuses logins, "
        "especially after a patch, while from outside it looks fine. If steamstat.us shows it green and the problem "
        "doesn't go away, it's probably the Steam client or an old {game} on this computer."
    ),
    "verdict.pc.explanation_lag": (
        "The internet, DNS, Steam and Valve's game network all answered, and ping, packet loss and jitter to "
        "Valve's relays were normal. A lag in a match can come in short bursts that a check of 10–20 seconds "
        "misses, and not all of it is the network: a busy computer, other devices on your Wi-Fi or a far match "
        "server feel the same."
    ),
    "verdict.pc.explanation_lag_unmeasured": (
        "The internet, DNS and Steam answered, but Valve's relays weren't measured, so ping, packet loss and "
        "jitter are unknown. A lag in a match can come in short bursts that a check of 10–20 seconds misses, and "
        "not all of it is the network: a busy computer, other devices on your Wi-Fi or a far match server feel "
        "the same."
    ),
    # Only the home network check warns; everything past it answers.
    "verdict.router_uneven.headline": "Valve answers fine; only your router answered unevenly",
    "verdict.router_uneven.headline_first_hop": "Valve answers fine; only the first hop answered unevenly",
    "verdict.router_uneven.explanation": (
        "The internet, DNS, Steam and Valve's game network answer without trouble. Only pings to the router "
        "itself were uneven: many routers answer them last, so this alone may be nothing. If the game lags "
        "now and then, suspect the Wi-Fi first; if {game} is stuck while it connects, it's most often Valve's "
        "Game Coordinator (look at steamstat.us), otherwise your computer or the Steam client."
    ),
    "verdict.router_uneven.explanation_cable": (
        "The internet, DNS, Steam and Valve's game network answer without trouble. Only pings to the router itself "
        "were uneven: many routers answer them last, so this alone may be nothing. If the game lags now and then, "
        "suspect the cable or the router first; if {game} is stuck while it connects, it's most often Valve's Game "
        "Coordinator (look at steamstat.us), otherwise your computer or the Steam client."
    ),
    "verdict.router_uneven.explanation_first_hop": (
        "The internet, DNS, Steam and Valve's game network answer without trouble. Only pings to the first hop "
        "itself (the provider's equipment, or a VPN's) were uneven: such equipment often answers them last, so "
        "this alone isn't a problem. If {game} is still stuck while it connects, it's most often Valve's "
        "Game Coordinator (look at steamstat.us), otherwise your computer or the Steam client."
    ),
    # Advice: things the user can do now, without a final full stop. One key per piece of advice, shared by the
    # verdicts that give it. Phrases used inside other advice: {steamstat}, {hotspot} and {report_to_isp} are the
    # whole text of the advice of the same name (advice.steamstat, …). Those three start with a capital letter
    # and read on their own too, so the advice around them puts them at its start (followed by ";"), or after an
    # arrow, a colon or a question.
    # advice.report_to_isp quotes gui.copy_report exactly; quotes are straight double quotes throughout.
    "advice.hotspot": (
        "Hotspot test: connect your computer to your phone's mobile internet and check again. "
        "If it works over the hotspot, the problem is with your home provider"
    ),
    "advice.steamstat": "Open steamstat.us and look at the Dota 2 Game Coordinator line",
    "advice.steamstat.cs2": "Open steamstat.us and look at the lines about {game}",
    "advice.steamstat.deadlock": "Open steamstat.us and look at the lines about {game}",
    "advice.report_to_isp": 'Click "Copy report" and send it to your provider\'s support: it\'s evidence, not a complaint',
    "advice.router_power_cycle": "Check the router: turn it off for 30 seconds, then turn it back on",
    "advice.wifi_try_cable": "If you're on Wi-Fi, try a cable or move closer to the router",
    "advice.wifi_to_cable": "You're on Wi-Fi: connect with a cable or move closer to the router, then check again",
    "advice.call_isp": "If there's still no internet after restarting the router, call your provider",
    "advice.check_connected": "Check that the network cable is plugged in, or that the Wi-Fi is on and connected",
    "advice.redial": "Disconnect your internet connection and connect it again; unplug a USB modem and plug it back in",
    "advice.call_isp_dialup": "Still no internet after that? Call your provider or mobile operator",
    "advice.reconnect_dialup": (
        "If your computer connects with a login and password (PPPoE) or through a USB modem, connect again"
    ),
    # The plain key is Windows' text; `.macos` and `.linux` are the same step there (verdict.SYSTEM_TEXTS).
    "advice.dns_change": "Change your DNS to 1.1.1.1 and 8.8.8.8 (Windows → Network adapter → IPv4 → DNS)",
    "advice.dns_change.macos": (
        "Change your DNS to 1.1.1.1 and 8.8.8.8 (System Settings → Network → your connection → Details → DNS)"
    ),
    "advice.dns_change.linux": (
        "Change your DNS to 1.1.1.1 and 8.8.8.8 (network settings → your connection → IPv4 → DNS)"
    ),
    "advice.dns_flush": "In cmd, run: ipconfig /flushdns",
    "advice.dns_flush.macos": (
        "In Terminal, run: sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder"
    ),
    "advice.dns_flush.linux": (
        "In a terminal, run: resolvectl flush-caches (if it gives an error, skip this step: your system keeps no such "
        "cache)"
    ),
    "advice.dns_vpn_adblock": "If you use a VPN or an ad-blocking DNS (like AdGuard or Pi-hole), turn it off",
    "advice.dns_hosts_file": (
        "Open the hosts file (Windows: C:\\Windows\\System32\\drivers\\etc\\hosts) and remove any lines with Steam's "
        "addresses"
    ),
    "advice.dns_hosts_file.macos": (
        "Open the hosts file (in Terminal: sudo nano /etc/hosts) and remove any lines with Steam's addresses"
    ),
    "advice.dns_hosts_file.linux": (
        "Open the hosts file as root (for example: sudo nano /etc/hosts) and remove any lines with Steam's addresses"
    ),
    "advice.cert_clock": (
        "Check your computer's time, date and time zone: with the wrong time, certificates are rejected"
    ),
    "advice.cert_antivirus": (
        "Turn off HTTPS / SSL scanning (web shield) in your antivirus for now, then check again"
    ),
    "advice.cert_captive_portal": (
        "If you're on hotel or café Wi-Fi, open a browser and sign in on the network's page"
    ),
    "advice.cert_macos_python": 'If your Python is from python.org, run "Install Certificates.command"',
    "advice.cert_linux_package": "Make sure the ca-certificates package is installed and up to date",
    "advice.steamstat_wait": "{steamstat}; if it's red there too, just wait",
    "advice.valve_recovers": "Valve usually fixes it within a few minutes to an hour",
    "advice.after_patch": "This often happens in the first hour after a patch",
    "advice.gc_update_wait": 'Wait 10–15 minutes, then restart {game}; in a match, press "Reconnect"',
    "advice.steamstat_all_red": "{steamstat}; if everything is red, it's Valve's problem",
    "advice.if_green_hotspot": "If it's green there → {hotspot}",
    "advice.vpn_firewall_off": "Turn off your VPN and, for now, your antivirus firewall",
    "advice.vpn_firewall_off.macos": (
        "Turn off your VPN and, for now, your firewall app (like Little Snitch or LuLu), if you have one"
    ),
    "advice.vpn_firewall_off.linux": "Turn off your VPN and, for now, your firewall, if you've set one up",
    # {process} is the game's program: dota2.exe, cs2.exe or deadlock.exe.
    "advice.firewall_allow": "Allow steam.exe and {process} through Windows Firewall",
    "advice.firewall_allow.macos": (
        "If you have a firewall app (like Little Snitch or LuLu), allow Steam and {title} in it"
    ),
    "advice.firewall_allow.linux": (
        "If you've set up a firewall (like ufw or OpenSnitch), make sure it doesn't block Steam or {title}"
    ),
    "advice.vpn_proxy_off": "Turn off your VPN / proxy",
    "advice.gaming_vpn": "A gaming VPN (route optimizer) can sometimes get around a bad route",
    "advice.use_cable": "Connect with a cable instead of Wi-Fi",
    "advice.check_cable": "Check the network cable: firmly plugged in at both ends, not bent or damaged",
    "advice.close_downloads_torrents": "Close downloads, torrents and streams",
    "advice.close_downloads": "Close downloads and streams",
    "advice.close_downloads_everywhere": (
        "Close downloads, updates and streams on every device at home, then check again"
    ),
    "advice.restart_router": "Restart the router",
    "advice.report_if_loss_on_cable": "Packet loss on a cable too? {report_to_isp}",
    "advice.report_if_same_on_cable": "Same on a cable too? {report_to_isp}",
    "advice.report_if_still": "Still the same after that? {report_to_isp}",
    "advice.nearest_region": (
        "Pick the nearest region in Dota's matchmaking (see the relay list under Valve's game network)"
    ),
    # CS2 has no list of regions, only that setting (its name in the game's menu, in English). Deadlock has neither: it
    # picks the region by itself and shows it in a corner of the main menu.
    "advice.nearest_region.cs2": (
        'Lower "Max Acceptable Matchmaking Ping" in {game}\'s settings (Game), so it looks for matches on nearer servers '
        "(see the relay list under Valve's game network)"
    ),
    "advice.nearest_region.deadlock": (
        "Look at the region in {game}'s main menu: the game picks it by itself. If it isn't the nearest one (see the "
        "relay list under Valve's game network), turn off your VPN and restart the game"
    ),
    "advice.network_hog": "Check whether someone else is hogging the network",
    "advice.steam_restart": "Quit Steam completely (Steam → Exit) and open it again",
    "advice.steam_restart.macos": "Quit Steam completely (Steam → Quit Steam) and open it again",
    "advice.client_update": (
        "Quit Steam completely (Steam → Exit) and open it again: it updates {game} by itself. Wait for the update to "
        "finish, then start the game"
    ),
    "advice.client_update.macos": (
        "Quit Steam completely (Steam → Quit Steam) and open it again: it updates {game} by itself. Wait for the update "
        "to finish, then start the game"
    ),
    "advice.verify_files": "{title} → Properties → Installed Files → Verify integrity of game files",
    "advice.clear_launch_options": "{title} → Properties → clear the Launch Options",
    "advice.vpn_off": "Turn off your VPN if it's on",
    "advice.vpn_off_known": "Your traffic goes through a VPN: turn it off and check again",
    "advice.steam_online": "Make sure Steam itself is online and signed in: {game} reaches the Game Coordinator through it",
    "advice.run_during_lag": (
        "Run the check again while the lag is happening (Alt+Tab out of the game): a short burst may be over by "
        "the next check"
    ),
    "advice.run_during_lag.macos": (
        "Run the check again while the lag is happening (Cmd+Tab out of the game): a short burst may be over by "
        "the next check"
    ),
    "advice.gc_unchecked": "The GC couldn't be checked directly: {steamstat}",
    "advice.gc_steamstat_first": "{steamstat}; if it isn't green there, it's Valve's GC, so just wait",
    "advice.relays_icmp_blocked": "Relay ping wasn't checked (ICMP is blocked), so packet loss is unknown",
    "advice.relays_unchecked": "Relay ping wasn't checked, so packet loss is unknown",
    # Whose side the problem is on (`models.Side`), shown after report.side.
    "side.you": "Your internet / connection",
    "side.isp": "Your provider's route, a VPN or a firewall",
    "side.valve": "Valve's servers",
    "side.pc": "Valve's GC or your computer, not the network (see the advice)",
    "side.client": "Your game: its version is too old for Valve's servers (see the advice)",
    "side.router": (
        "Only the first hop, usually your router, answered unevenly; nothing past it showed a problem (see the advice)"
    ),
    "side.unclear": "Valve or your provider (see the advice)",
    # The window's short chip above the verdict, written in capitals as a badge.
    "side.you.chip": "YOUR SIDE",
    "side.isp.chip": "PROVIDER / ROUTE",
    "side.valve.chip": "VALVE'S SIDE",
    "side.pc.chip": "NETWORK IS FINE",
    "side.client.chip": "YOUR GAME IS OLD",
    "side.router.chip": "ONLY THE ROUTER WARNS",
    "side.unclear.chip": "VALVE OR PROVIDER",
    # The window: a check row's state (`models.Status`, and status.running while the check runs).
    "status.ok": "OK",
    "status.warn": "Warning",
    "status.fail": "Not working",
    "status.skip": "Skipped",
    "status.running": "Checking…",
    # The window's buttons and the line next to the main button (gui.duration before a run, gui.ready after it).
    # The code adds the ▸ / ▾ after gui.details and the ✓ after gui.copied; steamstat.us is a name and has no key.
    # gui.outage_reports opens other players' outage reports for the chosen game (isdown.app).
    "gui.run": "Start check",
    "gui.run_again": "Check again",
    "gui.running": "Checking…",
    "gui.duration": "About 10–20 seconds",
    "gui.ready": "Done",
    "gui.details": "Details",
    "gui.copy_report": "Copy report",
    "gui.copied": "Copied",
    "gui.outage_reports": "Outage reports",
    # Saving the report to a file: the button (also the title of the system's "Save as" window), its label for a moment after
    # it worked (the code adds the ✓), the kind of file in that window's list, and what is said when the file can't be written.
    "gui.save_report": "Save report",
    "gui.saved": "Saved",
    "gui.text_files": "Text files",
    "gui.save_failed": "The report couldn't be saved there. Choose another folder, or copy the report instead.",
    # How long the check has been running, after the hint of the current check.
    "gui.elapsed": "{seconds} s",
    # In the verdict card after a run whose verdict couldn't be made (a bug in the app); {about} is gui.about.
    "gui.verdict_failed": "The checks are done, but the verdict couldn't be made: that's a bug in the app. The results and the "
                          'report are still here. Please tell us on GitHub: press "{about}" at the top, the link is there.',
    # The About window. gui.about is also the button at the top that opens it; the parts' names, versions and licenses come
    # from the code. gui.about.license_texts opens the folder with the license texts, gui.about.sponsor GitHub Sponsors.
    "gui.about": "About",
    "gui.about.license": "Free for noncommercial use (PolyForm Noncommercial License 1.0.0). Using it in a business needs a "
                         "separate license from the author.",
    "gui.about.parts": "Open-source parts",
    "gui.about.license_texts": "Open the license texts folder",
    "gui.about.sponsor": "Sponsor",
    "gui.close": "Close",
    # The optional question above the main button: what the game shows (`models.Screen`; gui.screen.none = no answer). It
    # is for this window only: nothing is saved or sent. The games' own messages are quoted in English in every language.
    "gui.screen.title": "What does {game} show?",
    "gui.screen.none": "Not sure",
    "gui.screen.searching": '"Searching…" / "Connecting…"',
    "gui.screen.logging_in": '"Connected…; logging in…"',
    "gui.screen.searching.cs2": '"Connecting to the Counter-Strike network…"',
    "gui.screen.searching.deadlock": '"Network Not Connected"',
    "gui.screen.logging_in.deadlock": '"Connecting to Network" / "Logging in…"',
    "gui.screen.lag": "Lag in a match",
    # The window's cards: their titles, the short labels under the nodes of the "where the problem is" diagram
    # (gui.zone.*) and the captions of the small metric tiles (gui.metric.*). gui.verdict_placeholder fills the
    # verdict card before the first check and quotes gui.run exactly; the code shows gui.outcomes in capitals,
    # above the chips of the possible sides.
    "gui.checks_title": "Checks",
    "gui.route_title": "Where the problem is",
    "gui.zone.pc": "Your PC",
    "gui.zone.home": "Home network",
    "gui.zone.isp": "Provider",
    "gui.zone.valve": "Valve",
    "gui.metric.router": "Router ping",
    "gui.metric.valve": "Ping to Valve",
    "gui.metric.loss": "Packet loss",
    "gui.metric.jitter": "Jitter",
    "gui.verdict_placeholder": 'Press "Start check", and in 10–20 seconds the verdict appears here',
    "gui.outcomes": "Possible answers",
    # Labels of the copied report and the --cli output; the code adds ": " and the value after each.
    # report.verdict is written in capitals, as a heading. report.advice is also the window's title above the advice.
    "report.time": "Time",
    "report.system": "System",
    "report.verdict": "VERDICT",
    "report.side": "Whose side",
    "report.advice": "What to do",
    # --cli: shown after "wholagged <version> · <the game> — " while the checks run.
    "cli.checking": "checking...",
    # --lang and --cli mistakes; the app then exits. They go to stderr, or into a message box when the program has
    # no console. cli.lang_invalid is in the computer's language, since the chosen one is the mistake; {value} is
    # what was typed (empty when missing), {languages} is "hy, ru, en". cli.no_console (--cli in the Windows
    # build's windowed wholagged.exe) is in the chosen language; {program} is the terminal program, wholagged-cli.exe.
    "cli.lang_invalid": '--lang: unknown language "{value}". Use one of: {languages}',
    "cli.no_console": "This program only opens the window. To run the checks in the terminal, use {program}",
    # A wrong --screen (WL-157) is reported in the chosen language, which is already set; {value} is what was typed
    # (empty when missing), {screens} is "searching, logging-in, lag": the names are typed as they are, in any language.
    "cli.screen_invalid": '--screen: unknown value "{value}". Use one of: {screens}',
    # The same for a wrong --game; {games} is "dota2, cs2, deadlock".
    "cli.game_invalid": '--game: unknown game "{value}". Use one of: {games}',
    # --help: what the app is, how it is started, and a line under each option (the options themselves are in the code).
    # {program} is what was typed: wholagged or wholagged-cli.
    "cli.help.about": "Finds out why Dota 2, CS2 or Deadlock lags or can't connect: is it your internet, your provider, or "
                      "Valve's servers?",
    "cli.help.usage": "Usage: {program} [options]",
    "cli.help.cli": "Run the checks in the terminal, without a window",
    "cli.help.game": "The game to check. Without it: Dota 2, or in the window the one you picked last",
    "cli.help.screen": "What the game shows, so that the advice fits it. In the terminal only; CS2 has no logging-in",
    "cli.help.lang": "The language. Without it: your computer's, or in the window the one you picked last",
    "cli.help.help": "Show this help",
    "cli.help.version": "Show the version",
    # wholagged-cli.exe opened by a double click: its window would close at once.
    "cli.press_enter": "Press Enter to close this window",
    # Short error words, lowercase, shown in brackets after what failed.
    "error.timeout": "timed out",
    "error.refused": "connection refused",
    "error.reset": "connection reset",
    "error.dns": "DNS lookup failed",
    "error.local_address": "DNS gives a local address",
    "error.bad_address": "malformed address, check your proxy settings",
    "error.ssl": "SSL error",
    "error.too_big": "response too large",
    "error.not_json": "response isn't JSON",
}

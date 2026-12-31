"""Armenian texts: the source catalogue."""

from __future__ import annotations

# The games (`wholagged.games`): {game} is the chosen game's short name ("Dota", "CS2", "Deadlock"), {title} its name in
# Steam's library ("Dota 2", "Counter-Strike 2", "Deadlock"), {login} its own words while it logs in ("Logging in…",
# "Connecting to the Counter-Strike network…"). A key that ends in .cs2 or .deadlock is that game's own text; the key
# without an ending is then Dota 2's (`games.OWN_TEXTS`).
# The definite article depends on the name's last sound (Dota-ն, Deadlock-ը), so it never stands on a param: write
# "{game} խաղը". The endings -ի and -ում are the same after every name.
MESSAGES: dict[str, str] = {
    "app.subtitle": "Ստուգում է {title}-ի կապը՝ խնդիրը քո internet-ի՞ց է, provider-ի՞ց, թե՞ Valve-ի սերվերներից",
    # The seven checks (`checks.CHECKS`): the row title, and the hint shown before and while the check runs.
    "check.gateway.title": "Տնային ցանց (router)",
    "check.gateway.hint": "Ping, packet loss և jitter մինչև քո router-ը",
    "check.internet.title": "Internet կապ",
    "check.internet.hint": "Միանում է Cloudflare, Google, Quad9 սերվերներին",
    "check.dns.title": "DNS",
    "check.dns.hint": "Լուծում է Steam-ի և Google-ի հասցեները",
    "check.steam_api.title": "Steam Web API",
    "check.steam_api.hint": "Valve-ից ստանում է login սերվերների ցուցակը",
    "check.steam_cm.title": "Steam login սերվերներ",
    "check.steam_cm.hint": "Միանում է Steam-ի մոտակա CM սերվերներին",
    "check.dota_gc.title": "{title} Game Coordinator",
    "check.dota_gc.hint": "Հարցնում է GC-ի version-ը Web API-ից",
    "check.relays.title": "Valve-ի խաղային ցանց",
    "check.relays.hint": "Ping, packet loss և jitter Valve-ի relay-ներին",
    # Results of the checks. {ms} is already formatted ("42 ms", "<1 ms"); {error} is one of the error.* texts
    # or the system's own words for the error.
    "check.probe_failed": "{target} — չհաջողվեց ({error})",
    # Home network: the router (the default gateway). {ip} is only ever a private address like 192.168.1.1;
    # a public one is never shown (address_hidden). {loss} is a percentage, keep its ":.0f"; {ms}, {avg} and
    # {jitter} are formatted like "2 ms", or "—".
    "check.gateway.not_found": "Router-ի հասցեն չգտնվեց",
    "check.gateway.not_found_why": (
        "Համակարգիչը router-ով default route չունի. կամ ցանցին միացված չէ, "
        "կամ internet-ին միանում է ինքը (PPPoE, mobile internet-ի modem) կամ VPN-ով"
    ),
    # Why there is no router to measure, when the routing table says it.
    "check.gateway.no_route_why": (
        "Քո համակարգչի routing table-ում դեպի internet ճանապարհ չկա. կամ համակարգիչը ցանցին միացված չէ, "
        "կամ router-ը նրան հասցե չի տվել, կամ ընկած է այն կապը, որով ինքն է միանում internet-ին (PPPoE, mobile internet-ի modem)"
    ),
    "check.gateway.vpn_why": "Ամբողջ traffic-ն անցնում է VPN-ով, և դրա հետևում գտնվող router-ը չի երևում",
    "check.gateway.dial_up": "Router չի երևում. համակարգիչդ կապն ինքն է հաստատում",
    "check.gateway.dial_up_why": (
        "Դա PPPoE է, L2TP, mobile internet-ի modem կամ ներկառուցված VPN. եթե այդ կապի հետևում router կա, այն չի երևում"
    ),
    "check.gateway.address": "Router՝ {ip}",
    # How the computer reaches the router. Each is a line of its own under the router's address.
    "check.gateway.over_wifi": "Համակարգիչդ միացած է Wi-Fi-ով",
    "check.gateway.over_cable": "Համակարգիչդ միացած է cable-ով",
    "check.gateway.over_vpn": "Internet գնացող traffic-ն անցնում է VPN-ով",
    "check.gateway.address_hidden": (
        "Առաջին hop-ը տան router չէ. համակարգիչը միացած է անմիջապես provider-ին կամ VPN-ով (հասցեն չենք ցույց տալիս)"
    ),
    "check.gateway.no_reply": "Router-ը ping-ին չի պատասխանում. տնային ցանցը չենք կարող չափել",
    "check.gateway.quality": "{sent} ping, կորուստ {loss:.0f}%, միջինը {avg}, jitter {jitter}",
    "check.gateway.lossy": "Packet loss արդեն մինչև router-ը՝ {loss:.0f}%",
    "check.gateway.high_ping": "Router-ը դանդաղ է պատասխանում՝ սովորաբար {ms}",
    "check.gateway.jittery": "Ping-ը մինչև router-ը տատանվում է (jitter {jitter})",
    "check.gateway.ok": "Router-ը պատասխանում է՝ {ms}, կորուստ {loss:.0f}%, jitter {jitter}",
    # The same results when the first hop is not a home router (a public or CGNAT address: the provider's or
    # a VPN's equipment). The detail line address_hidden says so.
    "check.gateway.first_hop_no_reply": "Առաջին hop-ը ping-ին չի պատասխանում. այն չենք կարող չափել",
    "check.gateway.first_hop_lossy": "Packet loss արդեն մինչև առաջին hop-ը՝ {loss:.0f}%",
    "check.gateway.first_hop_high_ping": "Առաջին hop-ը դանդաղ է պատասխանում՝ սովորաբար {ms}",
    "check.gateway.first_hop_jittery": "Ping-ը մինչև առաջին hop-ը տատանվում է (jitter {jitter})",
    "check.gateway.first_hop_ok": "Առաջին hop-ը պատասխանում է՝ {ms}, կորուստ {loss:.0f}%, jitter {jitter}",
    "check.internet.fail": "Internet չկա. ոչ մի արտաքին սերվերի չհաջողվեց միանալ",
    "check.internet.ok": "Internet-ն աշխատում է ({ok}/{total}, {ms})",
    "check.dns.name_failed": "{name} — չլուծվեց ({error})",
    "check.dns.fail": "DNS-ը չի աշխատում. ոչ մի հասցե չլուծվեց",
    "check.dns.some_failed": "Որոշ հասցեներ չլուծվեցին՝ {names}",
    "check.dns.ok": "Բոլոր հասցեները լուծվեցին ({ms})",
    "check.steam_api.server_error": "Steam-ը պատասխանեց սխալով ({error})",
    "check.steam_api.cert_error": "Steam-ի հետ անվտանգ (HTTPS) կապը չհաստատվեց ({error})",
    "check.steam_api.certificate": "Սերտիֆիկատ՝ {reason}",
    "check.steam_api.unreachable": "Steam Web API-ին չհաջողվեց հասնել ({error})",
    "check.steam_api.empty": "Steam-ը պատասխանեց, բայց login սերվերների ցուցակը դատարկ է",
    "check.steam_api.ok": "Steam Web API-ն պատասխանեց ({ms}, {count} login սերվեր)",
    "check.steam_api.data_centers": "Ամենամոտ data center-ները՝ {dcs}",
    # Steam login (CM) servers; the "web" texts are used when the CM list could not be fetched.
    "check.steam_cm.fallback": "Login սերվերների ցուցակը չստացվեց, ստուգվում են Steam-ի web սերվերները",
    "check.steam_cm.fail": "Steam-ի login սերվերներից ոչ մեկին չհաջողվեց միանալ",
    "check.steam_cm.web_fail": "Steam-ի web սերվերներից ոչ մեկին չհաջողվեց միանալ",
    "check.steam_cm.ok": "Steam-ի login սերվերները հասանելի են ({ok}/{total}, մեդիան {ms})",
    "check.steam_cm.web_ok": "Steam-ի web սերվերները հասանելի են ({ok}/{total}, մեդիան {ms})",
    "check.steam_cm.partial": "Հասանելի է միայն {ok}/{total} սերվեր",
    # The game's Game Coordinator. {version} is Valve's version number; in check.dota_gc.updating, {active} is the GC
    # version running now and {deploy} the one Valve is switching to; in check.dota_gc.client_outdated, {local} is the
    # game's version installed on this computer and {minimum} the oldest one the GC accepts (all version numbers, not
    # counts). check.dota_gc.note is the detail line under every GC result. The games' own messages ("Logging in…",
    # "Reconnect") stay in English.
    "check.dota_gc.note": (
        "Ստուգվում է անուղղակի՝ Valve-ի Web API-ի միջոցով. նույնիսկ եթե GC-ն այստեղ պատասխանում է, երբ այն "
        "ծանրաբեռնված է կամ վերագործարկվում է, {game} խաղը կարող է անվերջ գրել «{login}»։ "
        "Վստահ լինելու համար նայիր steamstat.us"
    ),
    "check.dota_gc.down": "{game} GC-ն չի պատասխանում ({error})",
    "check.dota_gc.unknown": "Չհաջողվեց ստուգել ({error})",
    "check.dota_gc.bad_answer": "Պատասխանը սպասված ձևով չէ. չենք կարող գնահատել",
    "check.dota_gc.ok": "{game} GC-ն պատասխանում է ({ms})",
    "check.dota_gc.ok_version": "{game} GC-ն պատասխանում է ({ms}, version {version})",
    "check.dota_gc.updating": (
        "Valve-ը փոխում է GC-ի version-ը ({active} → {deploy}, {ms}). մինչև ավարտը login-ը կարող է կախվել"
    ),
    "check.dota_gc.client_outdated": (
        "Այս համակարգչում տեղադրված {game} խաղը (version {local}) ավելի հին է, քան GC-ն ընդունում է "
        "(version {minimum}). մինչև Steam-ը այն չթարմացնի, login-ը չի հաջողվի"
    ),
    # Valve's game network (relays). {pop} is a relay site's name from Valve ("Frankfurt"); {loss} is a
    # percentage, keep its ":.0f" (no decimals); {avg} and {jitter} are formatted like {ms}, or "—".
    "check.relays.list_failed": "Չհաջողվեց ստանալ relay-ների ցուցակը ({error})",
    "check.relays.empty": "Relay-ների ցուցակը դատարկ է",
    "check.relays.routing": "Valve-ի relay-ները ping-ին չեն պատասխանում, թեև մնացած internet-ը պատասխանում է",
    "check.relays.checked": "Ստուգված relay-ներ՝ {count}",
    "check.relays.icmp_blocked": "Այս ցանցում ICMP ping-ը կարծես փակ է. relay-ները չենք կարող ստուգել",
    "check.relays.responded": "Պատասխանեց {ok}/{total} relay",
    "check.relays.quality": "{pop}: {sent} ping, կորուստ {loss:.0f}%, միջինը {avg}, jitter {jitter}",
    "check.relays.lossy": "Packet loss {loss:.0f}%. կապն անկայուն է",
    "check.relays.high_ping": "Ping-ը բարձր է՝ {ms} ({pop})",
    "check.relays.jittery": "Ping-ը տատանվում է (jitter {ms})",
    "check.relays.ok": "Լավագույնը՝ {pop}, {ms}, կորուստ {loss:.0f}%",
    # The runner: a check after a failed internet check, and a check that crashed (a bug in the app).
    "check.skipped_no_internet": "Բաց թողնվեց, քանի որ internet չկա",
    "check.internal_error": "Ստուգման ներքին սխալ՝ {error}",
    # The verdict (`verdict.decide()`): one headline and one explanation per rule. {loss} is a raw percentage,
    # keep its ":.0f" (no decimals); {ms} and {jitter} are already formatted like "187 ms".
    "verdict.no_internet.headline": "Խնդիրը քո internet-ն է",
    "verdict.no_internet.explanation": "Համակարգիչը չի կարողանում միանալ ոչ մի արտաքին սերվերի, ոչ միայն Valve-ին։",
    "verdict.not_connected.headline": "Router չկա, internet էլ չկա. ստուգիր քո կապը",
    "verdict.not_connected.explanation": (
        "Քո համակարգիչը router չգտավ և ոչ մի սերվերի չի կարողանում հասնել։ Սովորաբար cable-ը միացված չէ, "
        "կամ Wi-Fi-ն անջատված է կամ ցանցին չի միացել։ Եթե համակարգիչդ internet-ին միանում է ինքը "
        "(PPPoE, USB modem) կամ VPN-ով, կարող է ընկած լինել այդ կապը կամ դրա հետևում գտնվող provider-ը։"
    ),
    # The same, when the routing table tells which one it is.
    "verdict.no_route.headline": "Քո համակարգիչը միացված չէ. դեպի internet ճանապարհ չունի",
    "verdict.no_route.explanation": (
        "Սովորաբար դա նշանակում է, որ ցանցի cable-ը միացված չէ, կամ Wi-Fi-ն անջատված է կամ ցանցին չի միացել։ Այդպես "
        "լինում է նաև, երբ router-ը համակարգչին հասցե չի տվել կամ ընկած է այն կապը, որով համակարգիչդ ինքն է "
        "միանում internet-ին (PPPoE, USB modem)։"
    ),
    "verdict.dial_up.headline": "PPPoE-ն, modem-ը կամ VPN-ը միացած է, բայց internet չկա",
    "verdict.dial_up.explanation": (
        "Քո համակարգիչը կապն ինքն է հաստատում (PPPoE, mobile internet-ի modem կամ ներկառուցված VPN)։ Այդ կապը "
        "հաստատված է, բայց դրանով ոչ մի սերվեր չի պատասխանում. կամ կապն է կախվել, կամ դրա հետևում գտնվող "
        "provider-ը (կամ VPN-ը) չի աշխատում։"
    ),
    "verdict.vpn_down.headline": "Քո VPN-ով internet չկա",
    "verdict.vpn_down.explanation": (
        "Քո ամբողջ traffic-ն անցնում է VPN-ով, և դրանով ոչ մի սերվեր չի պատասխանում։ Կամ VPN-ն է կորցրել կապը "
        "(այդ դեպքում շատ VPN-ներ դիտմամբ փակում են internet-ը), կամ internet առանց VPN-ի էլ չկա։"
    ),
    "verdict.isp_down.headline": "Internet-ը կտրվում է provider-ի մոտ",
    "verdict.isp_down.headline_vpn": "Internet-ը կտրվում է քո VPN-ում կամ provider-ի մոտ",
    "verdict.isp_down.explanation": (
        "Քո router-ը պատասխանում է, ուրեմն տնային ցանցը մինչև այն աշխատում է։ Բայց դրանից այն կողմ "
        "ոչ մի սերվեր չի պատասխանում. կապը կտրվում է provider-ի գծում, router-ի և provider-ի միջև "
        "կամ VPN-ում, եթե այն օգտագործում ես։"
    ),
    "verdict.isp_down.explanation_vpn": (
        "Քո router-ը պատասխանում է, ուրեմն տնային ցանցը մինչև այն աշխատում է։ Բայց քո traffic-ն անցնում է VPN-ով, "
        "և ոչ մի սերվեր չի պատասխանում. կամ VPN-ն է կորցրել կապը (այդ դեպքում շատ VPN-ներ դիտմամբ փակում են "
        "internet-ը), կամ կապը կտրվում է provider-ի գծում։"
    ),
    "verdict.isp_down.explanation_first_hop": (
        "Առաջին hop-ը (provider-ի կամ VPN-ի սարքավորումը) պատասխանում է, բայց դրանից այն կողմ "
        "ոչ մի սերվեր չի պատասխանում. կապը կտրվում է provider-ի մոտ կամ VPN-ում։"
    ),
    "verdict.dns.headline": "Խնդիրը DNS-ն է",
    "verdict.dns.explanation": (
        "Internet-ն աշխատում է, բայց Steam-ի հասցեները չեն լուծվում։ {game} խաղը չի գտնում Valve-ի սերվերները։"
    ),
    "verdict.dns.explanation_local": (
        "Internet-ն աշխատում է, բայց DNS-ը Steam-ի սերվերների համար իրական հասցեի փոխարեն local հասցե է տալիս, ուստի "
        "Steam-ը չի կարողանում դրանց միանալ։ Սովորաբար պատճառը ad-blocker-ն է, փոփոխված hosts ֆայլը կամ provider-ի DNS-ը։"
    ),
    "verdict.cert.headline": "Խնդիրը HTTPS սերտիֆիկատների ստուգումն է",
    "verdict.cert.explanation": (
        "Internet-ն աշխատում է, բայց Steam-ի հետ անվտանգ (HTTPS) կապը չի հաստատվում, "
        "որովհետև սերտիֆիկատի ստուգումը ձախողվում է։ Սովորաբար սա provider-ի խնդիր չէ. "
        "պատճառը համակարգչում է կամ ցանցի մուտքի էջում։"
    ),
    "verdict.valve.headline": "Խնդիրը, ամենայն հավանականությամբ, Valve-ի կողմից է",
    "verdict.valve.explanation": (
        "Քո կապը մինչև Valve-ի սերվերները հասնում է, բայց Valve-ը սխալ է վերադարձնում "
        "կամ {game} GC-ն չի պատասխանում։ Քո կողմից ուղղելու բան չկա։"
    ),
    "verdict.unreachable.headline": "Valve-ի սերվերներին չես հասնում",
    "verdict.unreachable.explanation": (
        "Internet-ն աշխատում է, բայց Steam-ի ոչ մի սերվերի չհաջողվեց միանալ։ "
        "Կամ Steam-ն է ամբողջությամբ ընկած, կամ provider-ը, VPN-ը կամ firewall-ը փակում է ճանապարհը դեպի Valve։"
    ),
    "verdict.partial.headline": "Valve-ի սերվերների մի մասը քեզ համար փակ է",
    "verdict.partial.explanation": (
        "Steam-ի որոշ սերվերներ պատասխանում են, որոշները՝ ոչ։ Սա սովորաբար firewall-ի, VPN-ի "
        "կամ provider-ի routing-ի խնդիր է։"
    ),
    "verdict.routing.headline": "Ճանապարհը դեպի Valve-ի խաղային ցանց խափանված է",
    "verdict.routing.explanation": (
        "Steam-ը և internet-ը հասանելի են, բայց Valve-ի relay սերվերները ping-ին չեն պատասխանում։ "
        "Սա սովորաբար provider-ի routing-ի խնդիր է։"
    ),
    "verdict.lossy.headline": "Կապը կա, բայց անկայուն է (packet loss)",
    "verdict.lossy.explanation": (
        "Մինչև Valve-ի relay սերվերները կորչում է փաթեթների մոտ {loss:.0f}%-ը։ "
        "Հենց սա է բերում lag-ի, disconnect-ի և GC-ի հետ կապի կորստի։"
    ),
    "verdict.high_ping.headline": "Կապը կա, բայց ping-ը բարձր է",
    "verdict.high_ping.explanation": (
        "Մինչև Valve-ի ամենամոտ relay-ը ping-ը {ms} է։ Խաղալ հնարավոր է, բայց կզգաս lag։"
    ),
    "verdict.jittery.headline": "Կապը կա, բայց ping-ը տատանվում է",
    "verdict.jittery.explanation": (
        "Jitter-ը {jitter} է. ping-ը ցատկում է, և խաղում դա զգացվում է որպես rubber-banding։"
    ),
    # Where a quality problem starts, from the home network check. {problem} is the whole explanation of the relays'
    # problem (verdict.lossy / high_ping / jittery .explanation): one or two full sentences.
    "verdict.home_network.headline": "Խնդիրը սկսվում է տանը՝ քո համակարգչի և router-ի միջև",
    "verdict.home_network.explanation": (
        "{problem} Ping-ը մինչև router-ը նույնպես վատ է, ուրեմն խնդիրը սկսվում է դեռ տանը. ամենից հաճախ "
        "պատճառը Wi-Fi-ն է, cable-ը կամ հենց router-ը։ Եթե համակարգիչդ միացված է անմիջապես provider-ի "
        "cable-ին, առանց քո router-ի, ապա պատճառը provider-ի առաջին hop-ն է։"
    ),
    "verdict.first_hop.headline": "Խնդիրը սկսվում է provider-ի առաջին hop-ից",
    "verdict.first_hop.explanation": (
        "{problem} Ping-ը մինչև առաջին hop-ը (provider-ի կամ VPN-ի սարքավորումը) նույնպես վատ է, ուրեմն "
        "խնդիրը սկսվում է հենց այնտեղ, որտեղ համակարգիչդ միանում է provider-ին։ Միակ բացառությունն այն է, "
        "երբ գիծը տնից է ծանրաբեռնված՝ այս կամ մյուս սարքերի download-ներով, update-ներով կամ stream-ներով։"
    ),
    # The same, when the system says how the computer reaches the router.
    "verdict.home_network.headline_wifi": "Խնդիրը սկսվում է տանը. հավանաբար պատճառը քո Wi-Fi-ն է",
    "verdict.home_network.explanation_wifi": (
        "{problem} Ping-ը մինչև router-ը նույնպես վատ է, իսկ համակարգիչդ դրան միացած է Wi-Fi-ով. ամենից հաճախ "
        "պատճառը թույլ ազդանշանն է կամ այն, որ շուրջդ չափազանց շատ ցանցեր կան։ Ավելի հազվադեպ պատճառը հենց "
        "router-ն է։"
    ),
    "verdict.home_network.headline_cable": "Խնդիրը սկսվում է տանը. հավանաբար պատճառը cable-ն է կամ router-ը",
    "verdict.home_network.explanation_cable": (
        "{problem} Ping-ը մինչև router-ը նույնպես վատ է, թեև համակարգիչդ միացած է cable-ով. ուրեմն պատճառը "
        "cable-ն է, port-ը, որին այն միացված է, հենց router-ը կամ դրանց միջև գտնվող սարքը։ Եթե համակարգիչդ միացված է անմիջապես "
        "provider-ի cable-ին, առանց քո router-ի, ապա պատճառը provider-ի առաջին hop-ն է։"
    ),
    "verdict.past_router.headline": "Խնդիրը provider-ի մոտ է, ոչ թե քո տնային ցանցում",
    "verdict.past_router.headline_vpn": "Խնդիրը քո VPN-ում է կամ provider-ի մոտ, ոչ թե տնային ցանցում",
    "verdict.past_router.explanation": (
        "{problem} Քո router-ը պատասխանում է արագ և առանց կորստի, ուրեմն խնդիրը սկսվում է դրանից այն կողմ՝ "
        "provider-ի գծում, դեպի Valve տանող նրա route-ում կամ VPN-ում, եթե այն օգտագործում ես։ Միակ "
        "բացառությունն այն է, երբ գիծը տնից է ծանրաբեռնված՝ մյուս սարքերի download-ներով, update-ներով "
        "կամ stream-ներով։"
    ),
    "verdict.past_router.explanation_vpn": (
        "{problem} Քո router-ը պատասխանում է արագ և առանց կորստի, ուրեմն խնդիրը սկսվում է դրանից այն կողմ՝ "
        "VPN-ում, որով անցնում է քո traffic-ը, կամ provider-ի գծում։ Միակ բացառությունն այն է, երբ գիծը տնից է "
        "ծանրաբեռնված՝ մյուս սարքերի download-ներով, update-ներով կամ stream-ներով։"
    ),
    "verdict.past_router.explanation_first_hop": (
        "{problem} Առաջին hop-ը (provider-ի կամ VPN-ի սարքավորումը) պատասխանում է արագ և առանց կորստի, ուրեմն "
        "խնդիրը սկսվում է ավելի հեռու՝ դեպի Valve տանող provider-ի route-ում։ Միակ բացառությունն այն է, "
        "երբ գիծը տնից է ծանրաբեռնված՝ մյուս սարքերի download-ներով, update-ներով կամ stream-ներով։"
    ),
    # No network rule above matched, but Valve is switching the GC to another version (`gc_updating`). The games'
    # own messages ("Searching…", "Connecting…", "Logging in…", "Reconnect") are quoted in English in every language.
    "verdict.gc_updating.headline": "Valve-ը հենց հիմա թարմացնում է {game} Game Coordinator-ը",
    "verdict.gc_updating.explanation": (
        "Steam-ը պատասխանում է, բայց Valve-ը փոխում է GC-ի version-ը։ Քանի դեռ GC-ն վերագործարկվում է, "
        "{game}-ում կարող է անվերջ երևալ «{login}», իսկ խաղի ընթացքում կարող է հայտնվել «Reconnect» կոճակը. "
        "սովորաբար դա մի քանի րոպեում ինքն իրեն անցնում է։"
    ),
    # No network rule above matched, but the game installed on this computer is older than the GC accepts
    # (`client_outdated`). It never says the network is fine: the router may warn, the relays may be unmeasured. Valve
    # doesn't publish CS2's oldest accepted version, so CS2 has no text of its own here.
    "verdict.client_outdated.headline": "Քո {game} խաղն ավելի հին է, քան Valve-ի սերվերներն ընդունում են",
    "verdict.client_outdated.explanation": (
        "Steam-ը և Valve-ի սերվերները պատասխանում են, բայց Game Coordinator-ը ներս է թողնում միայն ավելի նոր "
        "Dota, քան քո համակարգչում տեղադրվածը։ Այն մերժում է login-ը, ուստի Dota-ն անվերջ գրում է "
        "«Logging in…», մինչև խաղը չթարմացվի։ Սովորաբար դա պատահում է հենց patch-ից հետո։"
    ),
    "verdict.client_outdated.explanation.deadlock": (
        "Steam-ը և Valve-ի սերվերները պատասխանում են, բայց Game Coordinator-ը ներս է թողնում միայն ավելի նոր "
        "{game}, քան քո համակարգչում տեղադրվածը։ Մինչև խաղը չթարմացվի, matchmaking-ը չի սկսվի, իսկ մենյուում "
        "գրված կլինի «Update Available»։ Սովորաբար դա պատահում է հենց patch-ից հետո։"
    ),
    # Everything answers. A GC hang is then most often Valve's GC (overloaded or restarting), which looks fine
    # from outside, so these texts never blame the computer alone.
    "verdict.pc.headline": "Քո ցանցը կարգին է մինչև հենց Valve-ը",
    "verdict.pc.explanation": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանում են։ Եթե Dota-ն դեռ չի միանում "
        "Game Coordinator-ին («Searching…», «Connecting…» կամ «Logging in…»), ամենից հաճախ պատճառը Valve-ի "
        "GC-ն է, որը ծանրաբեռնված է կամ վերագործարկվում է (հատկապես patch-ից հետո), իսկ դրսից ամեն ինչ "
        "կարգին է թվում։ Եթե steamstat.us-ում GC-ն կանաչ է, իսկ խնդիրը չի անցնում, պատճառը հավանաբար "
        "համակարգչում կամ Steam client-ում է։"
    ),
    "verdict.pc.explanation.cs2": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանում են։ Եթե {game} խաղը դեռ գրում է "
        "«Connecting to the Counter-Strike network…», ամենից հաճախ պատճառը Valve-ի Game Coordinator (GC) սերվերն "
        "է, որի վրա աշխատում է այդ ցանցը. այն ծանրաբեռնված է կամ վերագործարկվում է (հատկապես patch-ից հետո), "
        "իսկ դրսից ամեն ինչ կարգին է թվում։ Եթե steamstat.us-ում GC-ն կանաչ է, իսկ խնդիրը չի անցնում, պատճառը "
        "հավանաբար համակարգչում կամ Steam client-ում է։"
    ),
    "verdict.pc.explanation.deadlock": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանում են։ Եթե {game} խաղը դեռ չի միանում իր "
        "ցանցին («Network Not Connected» կամ «Logging in…»), ամենից հաճախ պատճառը Valve-ի Game Coordinator (GC) "
        "սերվերն է, որի վրա աշխատում է այդ ցանցը. այն ծանրաբեռնված է կամ վերագործարկվում է (հատկապես patch-ից "
        "հետո), իսկ դրսից ամեն ինչ կարգին է թվում։ Եթե steamstat.us-ում GC-ն կանաչ է, իսկ խնդիրը չի անցնում, "
        "պատճառը հավանաբար համակարգչում կամ Steam client-ում է։"
    ),
    # The same verdict when the player said what the game shows (the window's optional choice, `models.Screen`): only the
    # explanation differs, as the checks found the network fine either way. They never promise that the GC is at
    # fault: from outside it can't be seen.
    "verdict.pc.explanation_searching": (
        "Internet-ը, DNS-ը և Steam-ի սերվերները պատասխանում են։ «Searching…» և «Connecting…» նշանակում են, որ "
        "Dota-ն դեռ չի միացել Game Coordinator-ին Steam-ի միջոցով։ Ամենից հաճախ պատճառը հենց Valve-ի GC-ն է. "
        "այն ծանրաբեռնված է կամ վերագործարկվում է (հատկապես patch-ից հետո), իսկ դրսից ամեն ինչ կարգին է "
        "թվում։ Հաջորդ հավանական պատճառը այս համակարգչի Steam client-ն է, որը կախվել է կամ offline է։"
    ),
    "verdict.pc.explanation_searching.cs2": (
        "Internet-ը, DNS-ը և Steam-ի սերվերները պատասխանում են։ «Connecting to the Counter-Strike network…» "
        "նշանակում է, որ {game} խաղը դեռ մուտք չի գործել Valve-ի Game Coordinator (GC) սերվեր, որին միանում է "
        "Steam-ի միջոցով։ Ամենից հաճախ պատճառը հենց GC-ն է. այն ծանրաբեռնված է կամ վերագործարկվում է (հատկապես "
        "patch-ից հետո), իսկ դրսից ամեն ինչ կարգին է թվում։ Հաջորդ հավանական պատճառը այս համակարգչի Steam "
        "client-ն է, որը կախվել է կամ offline է։"
    ),
    "verdict.pc.explanation_searching.deadlock": (
        "Internet-ը, DNS-ը և Steam-ի սերվերները պատասխանում են։ «Network Not Connected» նշանակում է, որ {game} "
        "խաղը կապ չունի իր Game Coordinator (GC) սերվերի հետ, որին միանում է Steam-ի միջոցով։ Ամենից հաճախ "
        "պատճառը հենց Valve-ի GC-ն է. այն ծանրաբեռնված է կամ վերագործարկվում է (հատկապես patch-ից հետո), իսկ "
        "դրսից ամեն ինչ կարգին է թվում։ Հաջորդ հավանական պատճառը այս համակարգչի Steam client-ն է, որը կախվել է "
        "կամ offline է։"
    ),
    "verdict.pc.explanation_logging_in": (
        "Internet-ը, DNS-ը և Steam-ի սերվերները պատասխանում են։ «Connected…; logging in…» նշանակում է, որ "
        "Dota-ն արդեն միացել է Game Coordinator-ին և սպասում է, որ այն login-ը ընդունի։ Այդ սպասման պատճառը "
        "ամենից հաճախ Valve-ի կողմն է. ծանրաբեռնված կամ վերագործարկվող GC-ն login-ները մերժում է (հատկապես "
        "patch-ից հետո), իսկ դրսից ամեն ինչ կարգին է թվում։ Եթե steamstat.us-ում GC-ն կանաչ է, իսկ խնդիրը "
        "չի անցնում, պատճառը հավանաբար այս համակարգչի Steam client-ն է կամ հին Dota-ն։"
    ),
    "verdict.pc.explanation_logging_in.deadlock": (
        "Internet-ը, DNS-ը և Steam-ի սերվերները պատասխանում են։ «Logging in…» նշանակում է, որ {game} խաղը "
        "սպասում է, մինչև Game Coordinator-ը (GC) ընդունի իր login-ը։ Այդ սպասման պատճառը ամենից հաճախ Valve-ի "
        "կողմն է. ծանրաբեռնված կամ վերագործարկվող GC-ն login-ները մերժում է (հատկապես patch-ից հետո), իսկ "
        "դրսից ամեն ինչ կարգին է թվում։ Եթե steamstat.us-ում GC-ն կանաչ է, իսկ խնդիրը չի անցնում, պատճառը "
        "հավանաբար այս համակարգչի Steam client-ն է կամ {game}-ի հին տարբերակը։"
    ),
    "verdict.pc.explanation_lag": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանեցին, իսկ ping-ը, packet loss-ը և jitter-ը "
        "մինչև Valve-ի relay-ները կարգին էին։ Խաղի ընթացքում lag-ը կարող է գալ կարճ պոռթկումներով, որոնք "
        "10–20 վայրկյան տևող ստուգումը բաց է թողնում, և ամեն ինչ ցանցի պատճառով չէ. նույն զգացողությունը "
        "տալիս են նաև ծանրաբեռնված համակարգիչը, քո Wi-Fi-ի մյուս սարքերը կամ հեռու խաղային սերվերը։"
    ),
    "verdict.pc.explanation_lag_unmeasured": (
        "Internet-ը, DNS-ը և Steam-ը պատասխանեցին, բայց Valve-ի relay-ները չստուգվեցին, ուստի ping-ը, "
        "packet loss-ը և jitter-ը հայտնի չեն։ Խաղի ընթացքում lag-ը կարող է գալ կարճ պոռթկումներով, որոնք "
        "10–20 վայրկյան տևող ստուգումը բաց է թողնում, և ամեն ինչ ցանցի պատճառով չէ. նույն զգացողությունը "
        "տալիս են նաև ծանրաբեռնված համակարգիչը, քո Wi-Fi-ի մյուս սարքերը կամ հեռու խաղային սերվերը։"
    ),
    # Only the home network check warns; everything past it answers.
    "verdict.router_uneven.headline": "Valve-ը կարգին է պատասխանում, անկանոն պատասխանեց միայն քո router-ը",
    "verdict.router_uneven.headline_first_hop": "Valve-ը կարգին է պատասխանում, անկանոն պատասխանեց միայն առաջին hop-ը",
    "verdict.router_uneven.explanation": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանում են առանց խնդիրների։ Անկանոն էր միայն "
        "ping-ը մինչև հենց router-ը. շատ router-ներ ping-ին պատասխանում են վերջին հերթին, ուստի ինքնին սա "
        "կարող է ոչինչ չնշանակել։ Եթե խաղում երբեմն lag ես զգում, առաջինը կասկածիր Wi-Fi-ին. իսկ եթե {game} "
        "խաղը չի միանում Game Coordinator-ին, ամենից հաճախ պատճառը Valve-ի GC-ն է (նայիր steamstat.us), "
        "հակառակ դեպքում՝ համակարգիչը կամ Steam client-ը։"
    ),
    "verdict.router_uneven.explanation_cable": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանում են առանց խնդիրների։ Անկանոն էր միայն "
        "ping-ը մինչև հենց router-ը. շատ router-ներ ping-ին պատասխանում են վերջին հերթին, ուստի ինքնին սա "
        "կարող է ոչինչ չնշանակել։ Եթե խաղում երբեմն lag ես զգում, առաջինը կասկածիր cable-ին կամ router-ին. իսկ "
        "եթե {game} խաղը չի միանում Game Coordinator-ին, ամենից հաճախ պատճառը Valve-ի GC-ն է (նայիր "
        "steamstat.us), հակառակ դեպքում՝ համակարգիչը կամ Steam client-ը։"
    ),
    "verdict.router_uneven.explanation_first_hop": (
        "Internet-ը, DNS-ը, Steam-ը և Valve-ի խաղային ցանցը պատասխանում են առանց խնդիրների։ Անկանոն էր միայն "
        "ping-ը մինչև հենց առաջին hop-ը (provider-ի կամ VPN-ի սարքավորումը). նման սարքավորումը հաճախ ping-ին "
        "պատասխանում է վերջին հերթին, ուստի ինքնին սա խնդիր չէ։ Եթե {game} խաղը դեռ չի միանում "
        "Game Coordinator-ին, ամենից հաճախ պատճառը Valve-ի GC-ն է (նայիր steamstat.us), հակառակ դեպքում՝ "
        "համակարգիչը կամ Steam client-ը։"
    ),
    # Advice: things the user can do now. One key per piece of advice, shared by the verdicts that give it.
    # Phrases used inside other advice: {steamstat}, {hotspot} and {report_to_isp} are the advice of the same
    # name (advice.steamstat, …), each already translated.
    "advice.hotspot": (
        "Hotspot թեստ. միացիր հեռախոսի mobile internet-ին և նորից ստուգիր։ "
        "Եթե hotspot-ով աշխատում է, խնդիրը տան provider-ի մոտ է"
    ),
    "advice.steamstat": "Բաց արա steamstat.us և նայիր Dota 2 Game Coordinator տողը",
    "advice.steamstat.cs2": "Բաց արա steamstat.us և նայիր {game}-ի տողերը",
    "advice.steamstat.deadlock": "Բաց արա steamstat.us և նայիր {game}-ի տողերը",
    "advice.report_to_isp": (
        "Սեղմիր «Պատճենել report-ը» և ուղարկիր provider-ի support-ին. դա փաստ է, ոչ թե գանգատ"
    ),
    "advice.router_power_cycle": "Ստուգիր router-ը. անջատիր 30 վայրկյանով և նորից միացրու",
    "advice.wifi_try_cable": "Եթե Wi-Fi ես, փորձիր cable-ով կամ ավելի մոտ router-ին",
    "advice.wifi_to_cable": "Դու Wi-Fi-ով ես միացած. միացիր cable-ով կամ մոտեցիր router-ին, հետո նորից ստուգիր",
    "advice.call_isp": "Եթե router-ը վերագործարկելուց հետո էլ չկա, զանգիր provider-ին",
    "advice.check_connected": "Ստուգիր, որ ցանցի cable-ը միացված է, կամ Wi-Fi-ը միացված է, և դու միացած ես ցանցին",
    "advice.redial": "Անջատիր internet կապը և նորից միացիր. եթե USB modem ունես, հանիր այն և նորից միացրու",
    "advice.call_isp_dialup": "Եթե դրանից հետո էլ internet չկա, զանգիր provider-ին կամ բջջային օպերատորին",
    "advice.reconnect_dialup": (
        "Եթե համակարգիչդ միանում է login-ով և գաղտնաբառով (PPPoE) կամ USB modem-ով, նորից միացիր"
    ),
    # The plain key is Windows' text; `.macos` and `.linux` are the same step there (verdict.SYSTEM_TEXTS).
    "advice.dns_change": "Փոխիր DNS-ը 1.1.1.1 և 8.8.8.8 (Windows → Network adapter → IPv4 → DNS)",
    "advice.dns_change.macos": (
        "Փոխիր DNS-ը 1.1.1.1 և 8.8.8.8 (System Settings → Network → քո կապը → Details → DNS)"
    ),
    "advice.dns_change.linux": "Փոխիր DNS-ը 1.1.1.1 և 8.8.8.8 (ցանցի կարգավորումներ → քո կապը → IPv4 → DNS)",
    "advice.dns_flush": "Cmd-ում գործարկիր՝ ipconfig /flushdns",
    "advice.dns_flush.macos": (
        "Terminal-ում գործարկիր՝ sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder"
    ),
    "advice.dns_flush.linux": (
        "Terminal-ում գործարկիր՝ resolvectl flush-caches (եթե սխալ տա, բաց թող այս քայլը. քո համակարգն այդպիսի "
        "cache չի պահում)"
    ),
    "advice.dns_vpn_adblock": "Անջատիր VPN-ը կամ ad-blocker DNS-ը (օր.՝ AdGuard, Pi-hole), եթե ունես",
    "advice.dns_hosts_file": (
        "Բացիր hosts ֆայլը (Windows՝ C:\\Windows\\System32\\drivers\\etc\\hosts) և ջնջիր Steam-ի հասցեներով "
        "տողերը, եթե կան"
    ),
    "advice.dns_hosts_file.macos": (
        "Բացիր hosts ֆայլը (Terminal-ում՝ sudo nano /etc/hosts) և ջնջիր Steam-ի հասցեներով տողերը, եթե կան"
    ),
    "advice.dns_hosts_file.linux": (
        "Բացիր hosts ֆայլը root իրավունքով (օրինակ՝ sudo nano /etc/hosts) և ջնջիր Steam-ի հասցեներով տողերը, եթե կան"
    ),
    "advice.cert_clock": (
        "Ստուգիր համակարգչի ժամը, ամսաթիվը և ժամային գոտին. սխալ ժամի դեպքում սերտիֆիկատները չեն ընդունվում"
    ),
    "advice.cert_antivirus": "Ժամանակավորապես անջատիր antivirus-ի HTTPS / SSL ստուգումը (web shield) և նորից ստուգիր",
    "advice.cert_captive_portal": "Եթե հյուրանոցի կամ սրճարանի Wi-Fi ես, բաց արա browser-ը և մուտք գործիր ցանցի էջով",
    "advice.cert_macos_python": "Եթե Python-ը python.org-ից է, գործարկիր «Install Certificates.command»-ը",
    "advice.cert_linux_package": "Համոզվիր, որ ca-certificates package-ը տեղադրված է և թարմացված",
    "advice.steamstat_wait": "{steamstat}. եթե այնտեղ էլ կարմիր է, ուղղակի սպասիր",
    "advice.valve_recovers": "Սովորաբար Valve-ը վերականգնում է րոպեներից մինչև մեկ ժամվա ընթացքում",
    "advice.after_patch": "Patch-ից հետո առաջին ժամին այսպիսի բան հաճախ է լինում",
    "advice.gc_update_wait": (
        "Սպասիր 10–15 րոպե, հետո փակիր {game} խաղը և նորից բաց արա. եթե խաղի մեջ ես, սեղմիր «Reconnect»"
    ),
    "advice.steamstat_all_red": "{steamstat}. եթե ամեն ինչ կարմիր է, խնդիրը Valve-ինն է",
    "advice.if_green_hotspot": "Եթե այնտեղ կանաչ է → {hotspot}",
    "advice.vpn_firewall_off": "Անջատիր VPN-ը և ժամանակավորապես antivirus-ի firewall-ը",
    "advice.vpn_firewall_off.macos": (
        "Անջատիր VPN-ը և ժամանակավորապես firewall ծրագիրը (օրինակ՝ Little Snitch կամ LuLu), եթե ունես"
    ),
    "advice.vpn_firewall_off.linux": "Անջատիր VPN-ը և ժամանակավորապես firewall-ը, եթե այն կարգավորել ես",
    # {process} is the game's program: dota2.exe, cs2.exe or deadlock.exe.
    "advice.firewall_allow": "Windows Firewall-ում թույլատրիր steam.exe և {process} ծրագրերը",
    "advice.firewall_allow.macos": (
        "Եթե firewall ծրագիր ունես (օրինակ՝ Little Snitch կամ LuLu), դրանում թույլատրիր Steam-ը և {title} խաղը"
    ),
    "advice.firewall_allow.linux": (
        "Եթե firewall ես կարգավորել (օրինակ՝ ufw կամ OpenSnitch), համոզվիր, որ այն չի արգելափակում Steam-ը կամ "
        "{title} խաղը"
    ),
    "advice.vpn_proxy_off": "Անջատիր VPN-ը / proxy-ն",
    "advice.gaming_vpn": "Gaming VPN-ը (route optimizer) երբեմն շրջանցում է վատ route-ը",
    "advice.use_cable": "Wi-Fi-ի փոխարեն միացիր cable-ով",
    "advice.check_cable": "Ստուգիր ցանցի cable-ը. երկու ծայրում էլ ամուր միացված լինի, ծալված կամ վնասված չլինի",
    "advice.close_downloads_torrents": "Փակիր download-ները, torrent-ները, stream-ները",
    "advice.close_downloads": "Փակիր download-ները և stream-ները",
    "advice.close_downloads_everywhere": (
        "Փակիր download-ները, update-ները և stream-ները տան բոլոր սարքերում, հետո նորից ստուգիր"
    ),
    "advice.restart_router": "Վերագործարկիր router-ը",
    "advice.report_if_loss_on_cable": "Եթե cable-ով էլ է կորուստ, {report_to_isp}",
    "advice.report_if_same_on_cable": "Եթե cable-ով էլ է նույնը, {report_to_isp}",
    "advice.report_if_still": "Եթե դրանից հետո էլ նույնն է, {report_to_isp}",
    "advice.nearest_region": (
        "Dota-ի matchmaking-ում ընտրիր ամենամոտ region-ը (relay-ների ցուցակը տես «Valve-ի խաղային ցանց» տողում)"
    ),
    # CS2 has no list of regions, only that setting (its name in the game's menu, in English). Deadlock has neither: it
    # picks the region by itself and shows it in a corner of the main menu.
    "advice.nearest_region.cs2": (
        "{game}-ի կարգավորումներում (Game բաժին) իջեցրու «Max Acceptable Matchmaking Ping»-ը, որ matchmaking-ը "
        "ավելի մոտ սերվերներ ընտրի (relay-ների ցուցակը տես «Valve-ի խաղային ցանց» տողում)"
    ),
    "advice.nearest_region.deadlock": (
        "Նայիր region-ը {game}-ի գլխավոր մենյուում. խաղն ինքն է այն ընտրում։ Եթե դա ամենամոտը չէ (relay-ների "
        "ցուցակը տես «Valve-ի խաղային ցանց» տողում), անջատիր VPN-ը և վերագործարկիր խաղը"
    ),
    "advice.network_hog": "Ստուգիր՝ արդյոք մեկ ուրիշը ցանցը չի ծանրաբեռնում",
    "advice.steam_restart": "Steam-ից ամբողջությամբ դուրս արի (Steam → Exit) և նորից մտիր",
    "advice.steam_restart.macos": "Steam-ից ամբողջությամբ դուրս արի (Steam → Quit Steam) և նորից մտիր",
    "advice.client_update": (
        "Steam-ից ամբողջությամբ դուրս արի (Steam → Exit) և նորից մտիր. Steam-ը ինքնուրույն կթարմացնի {game} "
        "խաղը։ Սպասիր թարմացման ավարտին, հետո նոր բաց արա խաղը"
    ),
    "advice.client_update.macos": (
        "Steam-ից ամբողջությամբ դուրս արի (Steam → Quit Steam) և նորից մտիր. Steam-ը ինքնուրույն կթարմացնի {game} "
        "խաղը։ Սպասիր թարմացման ավարտին, հետո նոր բաց արա խաղը"
    ),
    "advice.verify_files": "{title} → Properties → Installed Files → Verify integrity of game files",
    "advice.clear_launch_options": "{title} → Properties → ջնջիր Launch options-ը",
    "advice.vpn_off": "Անջատիր VPN-ը, եթե միացված է",
    "advice.vpn_off_known": "Քո traffic-ն անցնում է VPN-ով. անջատիր այն և նորից ստուգիր",
    "advice.steam_online": (
        "Համոզվիր, որ հենց Steam-ը online է և դու մուտք ես գործել. {game} խաղը Game Coordinator-ին միանում է "
        "դրա միջոցով"
    ),
    "advice.run_during_lag": (
        "Նորից ստուգիր հենց lag-ի պահին (Alt+Tab-ով դուրս արի խաղից). կարճ պոռթկումը մինչև հաջորդ ստուգումը "
        "կարող է արդեն անցած լինել"
    ),
    "advice.run_during_lag.macos": (
        "Նորից ստուգիր հենց lag-ի պահին (Cmd+Tab-ով դուրս արի խաղից). կարճ պոռթկումը մինչև հաջորդ ստուգումը "
        "կարող է արդեն անցած լինել"
    ),
    "advice.gc_unchecked": "GC-ն ուղղակիորեն ստուգել չհաջողվեց. {steamstat}",
    "advice.gc_steamstat_first": "{steamstat}. եթե այնտեղ կանաչ չէ, խնդիրը Valve-ի GC-ում է, ուղղակի սպասիր",
    "advice.relays_icmp_blocked": "Relay-ների ping-ը չստուգվեց (ICMP-ն փակ է), packet loss-ը հայտնի չէ",
    "advice.relays_unchecked": "Relay-ների ping-ը չստուգվեց, packet loss-ը հայտնի չէ",
    # Whose side the problem is on (`models.Side`), shown after report.side.
    "side.you": "Քո internet-ը / կապը",
    "side.isp": "Provider-ի route-ը, VPN-ը կամ firewall-ը",
    "side.valve": "Valve-ի սերվերները",
    "side.pc": "Valve-ի GC-ն կամ քո համակարգիչը, ոչ թե ցանցը (տես խորհուրդները)",
    "side.client": "Քո խաղի տարբերակը չափազանց հին է Valve-ի սերվերների համար (տես խորհուրդները)",
    "side.router": (
        "Անկանոն պատասխանեց միայն առաջին hop-ը, սովորաբար քո router-ը. դրանից այն կողմ խնդիր չերևաց (տես խորհուրդները)"
    ),
    "side.unclear": "Valve-ը կամ provider-ը (տես խորհուրդները)",
    # The window's short chip above the verdict, written in capitals as a badge.
    "side.you.chip": "ՔՈ ԿՈՂՄԻՑ",
    "side.isp.chip": "PROVIDER / ROUTE",
    "side.valve.chip": "VALVE-Ի ԿՈՂՄԻՑ",
    "side.pc.chip": "ՑԱՆՑԸ ԿԱՐԳԻՆ Է",
    "side.client.chip": "ՔՈ ԽԱՂԸ ՀԻՆ Է",
    "side.router.chip": "ՄԻԱՅՆ ROUTER-Ը ԱՆԿԱՆՈՆ Է",
    "side.unclear.chip": "VALVE ԿԱՄ PROVIDER",
    # The window: a check row's state (`models.Status`, and status.running while the check runs).
    "status.ok": "Կարգին է",
    "status.warn": "Ուշադրություն",
    "status.fail": "Չի աշխատում",
    "status.skip": "Բաց թողնվեց",
    "status.running": "Ստուգվում է…",
    # The window's buttons and the line next to the main button. The code adds the ▸ / ▾ after gui.details
    # and the ✓ after gui.copied; steamstat.us is a name and has no key.
    # gui.outage_reports opens other players' outage reports for the chosen game (isdown.app).
    "gui.run": "Սկսել ստուգումը",
    "gui.run_again": "Նորից ստուգել",
    "gui.running": "Ստուգվում է…",
    "gui.duration": "Մոտ 10–20 վայրկյան",
    "gui.ready": "Պատրաստ է",
    "gui.details": "Մանրամասներ",
    "gui.copy_report": "Պատճենել report-ը",
    "gui.copied": "Պատճենվեց",
    "gui.outage_reports": "Ուրիշների բողոքները",
    # Saving the report to a file: the button (also the title of the system's "Save as" window), its label for a moment after
    # it worked (the code adds the ✓), the kind of file in that window's list, and what is said when the file can't be written.
    "gui.save_report": "Պահպանել report-ը",
    "gui.saved": "Պահպանվեց",
    "gui.text_files": "Տեքստային ֆայլեր",
    "gui.save_failed": "Այդտեղ report-ը պահպանել չհաջողվեց։ Ընտրիր ուրիշ թղթապանակ կամ պատճենիր report-ը։",
    # How long the check has been running, after the hint of the current check.
    "gui.elapsed": "{seconds} վրկ",
    # In the verdict card after a run whose verdict couldn't be made (a bug in the app); {about} is gui.about.
    "gui.verdict_failed": "Ստուգումներն ավարտվեցին, բայց եզրակացություն անել չհաջողվեց. սա ծրագրի սխալ է։ Արդյունքներն ու "
                          "report-ը տեղում են։ Գրիր մեզ այս մասին GitHub-ում. հղումը կգտնես վերևի «{about}» կոճակը սեղմելով։",
    # The About window. gui.about is also the button at the top that opens it; the parts' names, versions and licenses come
    # from the code. gui.about.license_texts opens the folder with the license texts, gui.about.sponsor GitHub Sponsors.
    "gui.about": "Ծրագրի մասին",
    "gui.about.license": "Անվճար է ոչ առևտրային օգտագործման համար (PolyForm Noncommercial License 1.0.0)։ Բիզնեսում "
                         "օգտագործելու համար հեղինակից առանձին լիցենզիա է պետք։",
    "gui.about.parts": "Open-source բաղադրիչներ",
    "gui.about.license_texts": "Բացել լիցենզիաների թղթապանակը",
    "gui.about.sponsor": "Աջակցել",
    "gui.close": "Փակել",
    # The optional question above the main button: what the game shows (`models.Screen`; gui.screen.none = no answer).
    # gui.screen.title is the small label left of the dropdown button, which shows the chosen option. It is for this
    # window only: nothing is saved or sent. The games' own messages are quoted in English in every language, so
    # gui.screen.searching and .logging_in (each game's own too) are the same string in hy, ru and en.
    "gui.screen.title": "Ի՞նչ է երևում {game}-ում",
    "gui.screen.none": "Վստահ չեմ",
    "gui.screen.searching": '"Searching…" / "Connecting…"',
    "gui.screen.logging_in": '"Connected…; logging in…"',
    "gui.screen.searching.cs2": '"Connecting to the Counter-Strike network…"',
    "gui.screen.searching.deadlock": '"Network Not Connected"',
    "gui.screen.logging_in.deadlock": '"Connecting to Network" / "Logging in…"',
    "gui.screen.lag": "Lag խաղի ընթացքում",
    # The window's cards: their titles, the short labels under the nodes of the "where the problem is" diagram
    # (gui.zone.*) and the captions of the small metric tiles (gui.metric.*). gui.verdict_placeholder fills the
    # verdict card before the first check and quotes gui.run exactly; the code shows gui.outcomes in capitals,
    # above the chips of the possible sides.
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
    # Labels of the copied report and the --cli output; the code adds ": " and the value after each.
    # report.verdict is written in capitals, as a heading.
    "report.time": "Ժամանակ",
    "report.system": "Համակարգ",
    "report.verdict": "ԵԶՐԱԿԱՑՈՒԹՅՈՒՆ",
    "report.side": "Ում կողմից",
    "report.advice": "Ինչ անել",
    # --cli: shown after "wholagged <version> · <the game> — " while the checks run.
    "cli.checking": "ստուգում եմ...",
    # --lang and --cli mistakes; the app then exits. They go to stderr, or into a message box when the program has
    # no console. cli.lang_invalid is in the computer's language, since the chosen one is the mistake; {value} is
    # what was typed (empty when missing), {languages} is "hy, ru, en". cli.no_console (--cli in the Windows
    # build's windowed wholagged.exe) is in the chosen language; {program} is the terminal program, wholagged-cli.exe.
    "cli.lang_invalid": "--lang: անհայտ լեզու՝ «{value}»։ Ընտրիր սրանցից մեկը՝ {languages}",
    "cli.no_console": "Այս ծրագիրը միայն պատուհանն է բացում։ Ստուգումները terminal-ում անելու համար գործարկիր՝ {program}",
    # A wrong --screen (WL-157) is reported in the chosen language, which is already set; {value} is what was typed
    # (empty when missing), {screens} is "searching, logging-in, lag": the names are typed as they are, in any language.
    "cli.screen_invalid": "--screen: անհայտ արժեք՝ «{value}»։ Ընտրիր սրանցից մեկը՝ {screens}",
    # The same for a wrong --game; {games} is "dota2, cs2, deadlock".
    "cli.game_invalid": "--game: անհայտ խաղ՝ «{value}»։ Ընտրիր սրանցից մեկը՝ {games}",
    # --help: what the app is, how it is started, and a line under each option (the options themselves are in the code).
    # {program} is what was typed: wholagged or wholagged-cli.
    "cli.help.about": "Պարզում է, թե ինչու ես lag զգում Dota 2-ում, CS2-ում կամ Deadlock-ում, կամ ինչու խաղը չի միանում. "
                      "քո internet-ի՞ց է, provider-ի՞ց, թե՞ Valve-ի սերվերներից։",
    "cli.help.usage": "Գործարկում՝ {program} [պարամետրեր]",
    "cli.help.cli": "Կատարել ստուգումները terminal-ում՝ առանց պատուհանի",
    "cli.help.game": "Որ խաղը ստուգել։ Եթե չնշես՝ Dota 2, իսկ պատուհանում՝ վերջին ընտրածդ",
    "cli.help.screen": "Ինչ է երևում խաղում, որ խորհուրդները դրան համապատասխանեն։ Միայն terminal-ում։ CS2-ում logging-in չկա",
    "cli.help.lang": "Լեզուն։ Եթե չնշես՝ համակարգչինը, իսկ պատուհանում՝ վերջին ընտրածդ",
    "cli.help.help": "Ցույց տալ պարամետրերի այս ցուցակը",
    "cli.help.version": "Ցույց տալ տարբերակը",
    # wholagged-cli.exe opened by a double click: its window would close at once.
    "cli.press_enter": "Պատուհանը փակելու համար սեղմիր Enter",
    # Short error words, shown in brackets after what failed.
    "error.timeout": "timeout",
    "error.refused": "կապը մերժվեց",
    "error.reset": "կապը խզվեց",
    "error.dns": "DNS-ը չգտավ հասցեն",
    "error.local_address": "DNS-ը local հասցե է տալիս",
    "error.bad_address": "սխալ հասցե, ստուգիր proxy-ի կարգավորումները",
    "error.ssl": "SSL սխալ",
    "error.too_big": "պատասխանը չափազանց մեծ է",
    "error.not_json": "պատասխանը JSON չէ",
}

"""Russian texts (informal «ты»)."""

from __future__ import annotations

# The games (`wholagged.games`): {game} is the chosen game's short name ("Dota", "CS2", "Deadlock"), {title} its name in
# Steam's library ("Dota 2", "Counter-Strike 2", "Deadlock"), {login} its own words while it logs in ("Logging in…",
# "Connecting to the Counter-Strike network…"). A key that ends in .cs2 or .deadlock is that game's own text; the key
# without an ending is then Dota 2's (`games.OWN_TEXTS`).
# The names differ in gender (твоя Dota, твой Deadlock), so no adjective, pronoun or past-tense verb agrees with a
# param: write "твоя версия {game}".
MESSAGES: dict[str, str] = {
    "app.subtitle": "Проверяет соединение с {title}: проблема в твоём интернете, у провайдера или на серверах Valve?",
    # The seven checks (`checks.CHECKS`): the row title, and the hint shown before and while the check runs
    # (the window adds "…" after the hint while the check runs).
    "check.gateway.title": "Домашняя сеть (роутер)",
    "check.gateway.hint": "Пинг, потери пакетов и джиттер до твоего роутера",
    "check.internet.title": "Подключение к интернету",
    "check.internet.hint": "Подключается к серверам Cloudflare, Google и Quad9",
    "check.dns.title": "DNS",
    "check.dns.hint": "Определяет адреса Steam и Google",
    "check.steam_api.title": "Steam Web API",
    "check.steam_api.hint": "Получает у Valve список серверов входа",
    "check.steam_cm.title": "Серверы входа Steam",
    "check.steam_cm.hint": "Подключается к ближайшим CM-серверам Steam",
    "check.dota_gc.title": "{title} Game Coordinator",
    "check.dota_gc.hint": "Запрашивает версию GC через Web API",
    "check.relays.title": "Игровая сеть Valve",
    "check.relays.hint": "Пинг, потери пакетов и джиттер до релей-серверов Valve",
    # Results of the checks, without a final full stop. {ms} is already formatted ("42 ms", "<1 ms"); {error} is
    # one of the error.* texts or the system's own words for the error. `t()` has no plural forms, so a count
    # ({count}, {ok}, {total}, {sent}) never stands right before the noun it counts: a label goes first
    # ("login servers: {count}"), or the fraction stands alone in brackets ("({ok}/{total})").
    # In Russian a verb or a short adjective right before a count agrees with it too, so a count never stands
    # right after a word either: the label ends with a colon ("Проверено релей-серверов: {count}").
    "check.probe_failed": "{target} — ошибка ({error})",
    # Home network: the router (the default gateway). {ip} is only ever a private address like 192.168.1.1;
    # a public one is never shown (address_hidden). {loss} is a percentage, keep its ":.0f"; {ms}, {avg} and
    # {jitter} are formatted like "2 ms", or "—". {sent} is the number of pings sent to the router (10 by default).
    "check.gateway.not_found": "Не удалось найти адрес роутера",
    "check.gateway.not_found_why": (
        "У твоего компьютера нет маршрута по умолчанию через роутер: либо он не подключён к сети, "
        "либо подключается к интернету сам (PPPoE, мобильный модем) или через VPN"
    ),
    # Why there is no router to measure, when the routing table says it.
    "check.gateway.no_route_why": (
        "В таблице маршрутизации твоего компьютера нет пути в интернет: либо компьютер не подключён к сети, "
        "либо роутер не выдал ему адрес, либо не работает подключение, которое он устанавливает сам (PPPoE, мобильный модем)"
    ),
    "check.gateway.vpn_why": "Весь трафик уходит в VPN, и роутера за ним не видно",
    "check.gateway.dial_up": "Роутера не видно: твой компьютер сам устанавливает подключение",
    "check.gateway.dial_up_why": (
        "Это PPPoE, L2TP, мобильный модем или встроенный VPN; роутера за таким подключением, если он есть, не видно"
    ),
    "check.gateway.address": "Роутер: {ip}",
    # How the computer reaches the router. Each is a line of its own under the router's address.
    "check.gateway.over_wifi": "Твой компьютер подключён по Wi-Fi",
    "check.gateway.over_cable": "Твой компьютер подключён по кабелю",
    "check.gateway.over_vpn": "Трафик в интернет идёт через VPN",
    "check.gateway.address_hidden": (
        "Первый узел на пути в интернет — не домашний роутер (его адрес не показываем): "
        "твой компьютер подключён к провайдеру напрямую или через VPN"
    ),
    "check.gateway.no_reply": "Роутер не отвечает на пинг, поэтому измерить домашнюю сеть не получится",
    "check.gateway.quality": "Отправлено пингов: {sent}, потери {loss:.0f}%, в среднем {avg}, джиттер {jitter}",
    "check.gateway.lossy": "Потери пакетов уже на пути к роутеру: {loss:.0f}%",
    "check.gateway.high_ping": "Роутер отвечает медленно: обычно {ms}",
    "check.gateway.jittery": "Пинг до роутера скачет (джиттер {jitter})",
    "check.gateway.ok": "Роутер отвечает: {ms}, потери {loss:.0f}%, джиттер {jitter}",
    # The same results when the first hop is not a home router (a public or CGNAT address: the provider's or
    # a VPN's equipment). The detail line address_hidden says so.
    "check.gateway.first_hop_no_reply": "Первый узел не отвечает на пинг, поэтому измерить его не получится",
    "check.gateway.first_hop_lossy": "Потери пакетов уже на пути к первому узлу: {loss:.0f}%",
    "check.gateway.first_hop_high_ping": "Первый узел отвечает медленно: обычно {ms}",
    "check.gateway.first_hop_jittery": "Пинг до первого узла скачет (джиттер {jitter})",
    "check.gateway.first_hop_ok": "Первый узел отвечает: {ms}, потери {loss:.0f}%, джиттер {jitter}",
    "check.internet.fail": "Интернета нет: не удалось подключиться ни к одному внешнему серверу",
    "check.internet.ok": "Интернет работает ({ok}/{total}, {ms})",
    "check.dns.name_failed": "{name} — адрес не определён ({error})",
    "check.dns.fail": "DNS не работает: ни один адрес не определён",
    "check.dns.some_failed": "Некоторые адреса не определены: {names}",
    "check.dns.ok": "Все адреса определены ({ms})",
    "check.steam_api.server_error": "Steam ответил ошибкой ({error})",
    "check.steam_api.cert_error": "Не удалось установить защищённое (HTTPS) соединение со Steam ({error})",
    "check.steam_api.certificate": "Сертификат: {reason}",
    "check.steam_api.unreachable": "Не удалось подключиться к Steam Web API ({error})",
    "check.steam_api.empty": "Steam ответил, но список серверов входа пуст",
    "check.steam_api.ok": "Steam Web API ответил ({ms}, серверов входа: {count})",
    "check.steam_api.data_centers": "Ближайшие дата-центры: {dcs}",
    # Steam login (CM) servers; the "web" texts are used when the CM list could not be fetched.
    # check.steam_cm.partial: fewer than half of the servers answered.
    "check.steam_cm.fallback": "Список серверов входа не получен, поэтому проверены веб-серверы Steam",
    "check.steam_cm.fail": "Не удалось подключиться ни к одному серверу входа Steam",
    "check.steam_cm.web_fail": "Не удалось подключиться ни к одному веб-серверу Steam",
    "check.steam_cm.ok": "Серверы входа Steam доступны ({ok}/{total}, медиана {ms})",
    "check.steam_cm.web_ok": "Веб-серверы Steam доступны ({ok}/{total}, медиана {ms})",
    "check.steam_cm.partial": "Доступна только часть серверов ({ok}/{total})",
    # The game's Game Coordinator. {version} is Valve's version number; in check.dota_gc.updating, {active} is the GC
    # version running now and {deploy} the one Valve is switching to; in check.dota_gc.client_outdated, {local} is the
    # game's version installed on this computer and {minimum} the oldest one the GC accepts (all version numbers, not
    # counts). check.dota_gc.note is the detail line under every GC result. The games' own messages ("Logging in…",
    # "Reconnect") stay in English.
    "check.dota_gc.note": (
        "Проверка косвенная, через Web API Valve: даже если GC здесь отвечает, при перегрузке или перезапуске "
        "{game} может зависать на «{login}». Чтобы знать наверняка, загляни на steamstat.us"
    ),
    "check.dota_gc.down": "{game} GC не отвечает ({error})",
    "check.dota_gc.unknown": "Не удалось проверить ({error})",
    "check.dota_gc.bad_answer": "Ответ не такой, как ожидалось, поэтому оценить не получается",
    "check.dota_gc.ok": "{game} GC отвечает ({ms})",
    "check.dota_gc.ok_version": "{game} GC отвечает ({ms}, версия {version})",
    "check.dota_gc.updating": (
        "Valve переводит GC на другую версию ({active} → {deploy}, {ms}): пока переход не закончится, "
        "вход может зависать"
    ),
    "check.dota_gc.client_outdated": (
        "Версия {game} на этом компьютере ({local}) устарела: GC принимает версии от {minimum}, поэтому вход "
        "не пройдёт, пока Steam не обновит игру"
    ),
    # Valve's game network (relays). {pop} is a relay site's name from Valve ("Frankfurt"); {loss} is a
    # percentage, keep its ":.0f" (no decimals); {avg} and {jitter} are formatted like {ms}, or "—".
    # {sent} is the number of pings sent to one relay (10 by default).
    "check.relays.list_failed": "Не удалось получить список релей-серверов ({error})",
    "check.relays.empty": "Список релей-серверов пуст",
    "check.relays.routing": "Релей-серверы Valve не отвечают на пинг, хотя остальной интернет отвечает",
    "check.relays.checked": "Проверено релей-серверов: {count}",
    "check.relays.icmp_blocked": (
        "Похоже, в этой сети заблокирован ICMP-пинг, поэтому проверить релей-серверы не получится"
    ),
    "check.relays.responded": "Ответило релей-серверов: {ok}/{total}",
    "check.relays.quality": "{pop}: пингов — {sent}, потери {loss:.0f}%, в среднем {avg}, джиттер {jitter}",
    "check.relays.lossy": "Потери пакетов {loss:.0f}%: соединение нестабильно",
    "check.relays.high_ping": "Высокий пинг: {ms} ({pop})",
    "check.relays.jittery": "Пинг скачет (джиттер {ms})",
    "check.relays.ok": "Лучший: {pop}, {ms}, потери {loss:.0f}%",
    # The runner: a check after a failed internet check, and a check that crashed (a bug in the app).
    "check.skipped_no_internet": "Пропущено, потому что нет интернета",
    "check.internal_error": "Внутренняя ошибка проверки: {error}",
    # The verdict (`verdict.decide()`): one headline and one explanation per rule. {loss} is a raw percentage,
    # keep its ":.0f" (no decimals); {ms} and {jitter} are already formatted like "187 ms". Headlines have no
    # final full stop; explanations are full sentences that end with one.
    "verdict.no_internet.headline": "Проблема в твоём интернете",
    "verdict.no_internet.explanation": (
        "Твой компьютер не может подключиться ни к одному внешнему серверу, и дело не только в Valve."
    ),
    "verdict.not_connected.headline": "Ни роутера, ни интернета: проверь подключение",
    "verdict.not_connected.explanation": (
        "Твой компьютер не нашёл роутер и не может подключиться ни к одному серверу. Обычно кабель не вставлен "
        "или Wi-Fi выключен либо не подключён к сети. Если компьютер подключается к интернету сам (PPPoE, "
        "USB-модем) или через VPN, возможно, не работает это подключение или провайдер за ним."
    ),
    # The same, when the routing table tells which one it is.
    "verdict.no_route.headline": "Твой компьютер не подключён: у него нет выхода в интернет",
    "verdict.no_route.explanation": (
        "Обычно это значит, что сетевой кабель не вставлен либо Wi-Fi выключен или не подключён к сети. Так бывает и "
        "тогда, когда роутер не выдал компьютеру адрес или не работает подключение, которое компьютер "
        "устанавливает сам (PPPoE, USB-модем)."
    ),
    "verdict.dial_up.headline": "PPPoE, модем или VPN подключены, но интернета нет",
    "verdict.dial_up.explanation": (
        "Твой компьютер сам устанавливает подключение (PPPoE, мобильный модем или встроенный VPN). Оно установлено, "
        "но ни один сервер через него не отвечает: либо оно зависло, либо не работает провайдер (или VPN) за ним."
    ),
    "verdict.vpn_down.headline": "Через твой VPN нет интернета",
    "verdict.vpn_down.explanation": (
        "Весь твой трафик уходит в VPN, и ни один сервер через него не отвечает. Либо VPN потерял соединение "
        "(многие VPN тогда нарочно блокируют интернет), либо интернета нет и без VPN."
    ),
    "verdict.isp_down.headline": "Интернет обрывается на стороне провайдера",
    "verdict.isp_down.headline_vpn": "Интернет обрывается в твоём VPN или на стороне провайдера",
    "verdict.isp_down.explanation": (
        "Твой роутер отвечает, значит, домашняя сеть до него работает. Но ни один сервер за ним не отвечает: "
        "связь обрывается на линии провайдера, между роутером и провайдером или в VPN, если ты им пользуешься."
    ),
    "verdict.isp_down.explanation_vpn": (
        "Твой роутер отвечает, значит, домашняя сеть до него работает. Но твой трафик идёт через VPN, и ни один "
        "сервер не отвечает: либо VPN потерял соединение (многие VPN тогда нарочно блокируют интернет), либо "
        "связь обрывается на линии провайдера."
    ),
    "verdict.isp_down.explanation_first_hop": (
        "Первый узел (оборудование провайдера или VPN) отвечает, но ни один сервер за ним — нет: "
        "связь обрывается на стороне провайдера или в VPN."
    ),
    "verdict.dns.headline": "Проблема в DNS",
    "verdict.dns.explanation": (
        "Интернет работает, но адреса Steam не определяются, поэтому {game} не может найти серверы Valve."
    ),
    "verdict.dns.explanation_local": (
        "Интернет работает, но твой DNS выдаёт для серверов Steam локальный адрес вместо настоящего, поэтому Steam не "
        "может к ним подключиться. Обычно виноват блокировщик рекламы, изменённый файл hosts или DNS провайдера."
    ),
    "verdict.cert.headline": "Проблема в проверке HTTPS-сертификатов",
    "verdict.cert.explanation": (
        "Интернет работает, но защищённое (HTTPS) соединение со Steam не устанавливается, "
        "потому что проверка сертификата не проходит. Обычно это не проблема провайдера: "
        "причина на твоём компьютере или на странице авторизации сети."
    ),
    "verdict.valve.headline": "Проблема, скорее всего, на стороне Valve",
    "verdict.valve.explanation": (
        "Твоё соединение доходит до серверов Valve, но Valve возвращает ошибку "
        "или {game} GC не отвечает. С твоей стороны исправлять нечего."
    ),
    "verdict.unreachable.headline": "Серверы Valve для тебя недоступны",
    "verdict.unreachable.explanation": (
        "Интернет работает, но не удалось подключиться ни к одному серверу Steam. "
        "Либо Steam полностью лежит, либо провайдер, VPN или файрвол блокирует путь к Valve."
    ),
    "verdict.partial.headline": "Часть серверов Valve для тебя закрыта",
    "verdict.partial.explanation": (
        "Одни серверы Steam отвечают, другие — нет. Обычно это проблема файрвола, VPN "
        "или маршрутизации у провайдера."
    ),
    "verdict.routing.headline": "Маршрут к игровой сети Valve нарушен",
    "verdict.routing.explanation": (
        "Steam и интернет доступны, но релей-серверы Valve не отвечают на пинг. "
        "Обычно это проблема маршрутизации у провайдера."
    ),
    "verdict.lossy.headline": "Соединение есть, но оно нестабильно (потери пакетов)",
    "verdict.lossy.explanation": (
        "По пути к релей-серверам Valve теряется около {loss:.0f}% пакетов. "
        "Именно из-за этого бывают лаги, дисконнекты и потеря связи с GC."
    ),
    "verdict.high_ping.headline": "Соединение есть, но пинг высокий",
    "verdict.high_ping.explanation": (
        "Пинг до ближайшего релей-сервера Valve — {ms}. Играть можно, но лаг будет чувствоваться."
    ),
    "verdict.jittery.headline": "Соединение есть, но пинг скачет",
    "verdict.jittery.explanation": (
        "Джиттер — {jitter}: пинг постоянно скачет, и в игре это ощущается как рывки и откаты (rubber-banding)."
    ),
    # Where a quality problem starts, from the home network check. {problem} is the whole explanation of the relays'
    # problem (verdict.lossy / high_ping / jittery .explanation): one or two full sentences.
    "verdict.home_network.headline": "Проблема начинается дома: между твоим компьютером и роутером",
    "verdict.home_network.explanation": (
        "{problem} Проблема видна и в пинге до роутера, значит, она начинается ещё дома, до того как соединение "
        "уходит к провайдеру: чаще всего виноваты Wi-Fi, кабель или сам роутер. Если кабель провайдера "
        "подключён прямо к компьютеру, без своего роутера, то виноват первый узел провайдера."
    ),
    "verdict.first_hop.headline": "Проблема начинается на первом узле провайдера",
    "verdict.first_hop.explanation": (
        "{problem} Проблема видна и в пинге до первого узла (оборудование провайдера или VPN), значит, "
        "она начинается прямо там, где твой компьютер подключается к провайдеру. Единственное исключение — "
        "канал, забитый из дома: загрузки, обновления или стримы на этом или других устройствах."
    ),
    # The same, when the system says how the computer reaches the router.
    "verdict.home_network.headline_wifi": "Проблема начинается дома: скорее всего, дело в твоём Wi-Fi",
    "verdict.home_network.explanation_wifi": (
        "{problem} Проблема видна и в пинге до роутера, а твой компьютер подключён к нему по Wi-Fi: чаще всего "
        "дело в слабом сигнале или в том, что вокруг слишком много других сетей. Реже виноват сам роутер."
    ),
    "verdict.home_network.headline_cable": "Проблема начинается дома: скорее всего, дело в кабеле или роутере",
    "verdict.home_network.explanation_cable": (
        "{problem} Проблема видна и в пинге до роутера, хотя твой компьютер подключён по кабелю: значит, виноват "
        "кабель, порт, в который он вставлен, сам роутер или устройство между ними. Если кабель провайдера подключён прямо к "
        "компьютеру, без своего роутера, то виноват первый узел провайдера."
    ),
    "verdict.past_router.headline": "Проблема на стороне провайдера, а не в твоей домашней сети",
    "verdict.past_router.headline_vpn": "Проблема в твоём VPN или у провайдера, а не в домашней сети",
    "verdict.past_router.explanation": (
        "{problem} Твой роутер отвечает быстро и без потерь, значит, проблема начинается за ним: на линии "
        "провайдера, на его маршруте к Valve или в VPN, если ты им пользуешься. Единственное исключение — "
        "канал, забитый из дома: загрузки, обновления или стримы на других устройствах."
    ),
    "verdict.past_router.explanation_vpn": (
        "{problem} Твой роутер отвечает быстро и без потерь, значит, проблема начинается за ним: в VPN, через "
        "который идёт твой трафик, или на линии провайдера. Единственное исключение — канал, забитый из дома: "
        "загрузки, обновления или стримы на других устройствах."
    ),
    "verdict.past_router.explanation_first_hop": (
        "{problem} Первый узел (оборудование провайдера или VPN) отвечает быстро и без потерь, значит, проблема "
        "начинается дальше, на маршруте провайдера к Valve. Единственное исключение — канал, забитый из дома: "
        "загрузки, обновления или стримы на других устройствах."
    ),
    # No network rule above matched, but Valve is switching the GC to another version (`gc_updating`). The games'
    # own messages ("Searching…", "Connecting…", "Logging in…", "Reconnect") are quoted in English in every language.
    "verdict.gc_updating.headline": "Valve прямо сейчас обновляет {game} Game Coordinator",
    "verdict.gc_updating.explanation": (
        "Steam отвечает, но Valve переводит GC на другую версию. Пока он перезапускается, "
        "{game} может зависать на «{login}», а в матче может появиться кнопка «Reconnect»; "
        "обычно это проходит само за несколько минут."
    ),
    # No network rule above matched, but the game installed on this computer is older than the GC accepts
    # (`client_outdated`). It never says the network is fine: the router may warn, the relays may be unmeasured. Valve
    # doesn't publish CS2's oldest accepted version, so CS2 has no text of its own here.
    "verdict.client_outdated.headline": "Твоя версия {game} слишком старая для серверов Valve",
    "verdict.client_outdated.explanation": (
        "Steam и серверы Valve отвечают, но Game Coordinator пускает только более новую версию Dota, чем та, "
        "что установлена на этом компьютере. Вход он отклоняет, поэтому Dota зависает на «Logging in…», пока игра "
        "не обновится. Обычно так бывает сразу после патча."
    ),
    "verdict.client_outdated.explanation.deadlock": (
        "Steam и серверы Valve отвечают, но Game Coordinator пускает только более новую версию {game}, чем та, "
        "что установлена на этом компьютере. Пока игра не обновится, поиск матча не начнётся, а в меню будет "
        "написано «Update Available». Обычно так бывает сразу после патча."
    ),
    # Everything answers. A GC hang is then most often Valve's GC (overloaded or restarting), which looks fine
    # from outside, so these texts never blame the computer alone.
    "verdict.pc.headline": "Твоя сеть в порядке на всём пути до Valve",
    "verdict.pc.explanation": (
        "Интернет, DNS, Steam и игровая сеть Valve отвечают. Если Dota всё ещё висит на Game Coordinator "
        "(«Searching…», «Connecting…» или «Logging in…»), чаще всего дело в самом GC у Valve: он перегружен "
        "или перезапускается, особенно после патча, а снаружи всё выглядит нормально. Если на steamstat.us "
        "GC горит зелёным, а проблема не уходит, она, скорее всего, на твоём компьютере или в клиенте Steam."
    ),
    "verdict.pc.explanation.cs2": (
        "Интернет, DNS, Steam и игровая сеть Valve отвечают. Если {game} всё ещё пишет «Connecting to the "
        "Counter-Strike network…», чаще всего дело в Game Coordinator (GC) у Valve — сервере, на котором работает "
        "эта сеть: он перегружен или перезапускается, особенно после патча, а снаружи всё выглядит нормально. "
        "Если на steamstat.us GC горит зелёным, а проблема не уходит, она, скорее всего, на твоём компьютере или "
        "в клиенте Steam."
    ),
    "verdict.pc.explanation.deadlock": (
        "Интернет, DNS, Steam и игровая сеть Valve отвечают. Если {game} всё ещё не подключается к своей сети "
        "(«Network Not Connected» или «Logging in…»), чаще всего дело в Game Coordinator (GC) у Valve — сервере, "
        "на котором работает эта сеть: он перегружен или перезапускается, особенно после патча, а снаружи всё "
        "выглядит нормально. Если на steamstat.us GC горит зелёным, а проблема не уходит, она, скорее всего, на "
        "твоём компьютере или в клиенте Steam."
    ),
    # The same verdict when the player said what the game shows (the window's optional choice, `models.Screen`): only the
    # explanation differs, as the checks found the network fine either way. They never promise that the GC is at
    # fault: from outside it can't be seen.
    "verdict.pc.explanation_searching": (
        "Интернет, DNS и серверы Steam отвечают. «Searching…» и «Connecting…» означают, что Dota ещё не "
        "подключилась к своему Game Coordinator через Steam. Чаще всего дело в самом GC у Valve (он перегружен "
        "или перезапускается, особенно после патча), а снаружи всё выглядит нормально; на втором месте — клиент "
        "Steam на этом компьютере, который завис или не в сети."
    ),
    "verdict.pc.explanation_searching.cs2": (
        "Интернет, DNS и серверы Steam отвечают. «Connecting to the Counter-Strike network…» означает, что {game} "
        "пока не может войти в Game Coordinator (GC) у Valve, к которому подключается через Steam. Чаще всего дело "
        "в самом GC (он перегружен или перезапускается, особенно после патча), а снаружи всё выглядит нормально; "
        "на втором месте — клиент Steam на этом компьютере, который завис или не в сети."
    ),
    "verdict.pc.explanation_searching.deadlock": (
        "Интернет, DNS и серверы Steam отвечают. «Network Not Connected» означает, что у {game} нет связи с "
        "Game Coordinator (GC), к которому игра подключается через Steam. Чаще всего дело в самом GC у Valve (он "
        "перегружен или перезапускается, особенно после патча), а снаружи всё выглядит нормально; на втором "
        "месте — клиент Steam на этом компьютере, который завис или не в сети."
    ),
    "verdict.pc.explanation_logging_in": (
        "Интернет, DNS и серверы Steam отвечают. «Connected…; logging in…» означает, что Dota подключилась к "
        "Game Coordinator и ждёт, пока он примет вход. Чаще всего это ожидание на стороне Valve: GC, который "
        "перегружен или перезапускается, отклоняет вход, особенно после патча, а снаружи всё выглядит нормально. "
        "Если на steamstat.us GC горит зелёным, а проблема не уходит, дело, скорее всего, в клиенте Steam или в "
        "устаревшей Dota на этом компьютере."
    ),
    "verdict.pc.explanation_logging_in.deadlock": (
        "Интернет, DNS и серверы Steam отвечают. «Logging in…» означает, что {game} ждёт, пока Game Coordinator "
        "(GC) примет вход. Чаще всего это ожидание на стороне Valve: GC, который перегружен или перезапускается, "
        "отклоняет вход, особенно после патча, а снаружи всё выглядит нормально. Если на steamstat.us GC горит "
        "зелёным, а проблема не уходит, дело, скорее всего, в клиенте Steam или в устаревшей версии {game} на "
        "этом компьютере."
    ),
    "verdict.pc.explanation_lag": (
        "Интернет, DNS, Steam и игровая сеть Valve ответили нормально, а пинг, потери пакетов и джиттер до "
        "релей-серверов Valve были в порядке. Лаг в матче может приходить короткими всплесками, которые "
        "проверка на 10–20 секунд не ловит, и дело не всегда в сети: похожий лаг дают загруженный компьютер, "
        "другие устройства в твоём Wi-Fi или далёкий сервер матча."
    ),
    "verdict.pc.explanation_lag_unmeasured": (
        "Интернет, DNS и Steam ответили нормально, но релей-серверы Valve не проверялись, поэтому пинг, потери "
        "пакетов и джиттер неизвестны. Лаг в матче может приходить короткими всплесками, которые проверка на "
        "10–20 секунд не ловит, и дело не всегда в сети: похожий лаг дают загруженный компьютер, другие "
        "устройства в твоём Wi-Fi или далёкий сервер матча."
    ),
    # Only the home network check warns; everything past it answers.
    "verdict.router_uneven.headline": "Valve отвечает нормально, нестабильно отвечал только твой роутер",
    "verdict.router_uneven.headline_first_hop": "Valve отвечает нормально, нестабильно отвечал только первый узел",
    "verdict.router_uneven.explanation": (
        "Интернет, DNS, Steam и игровая сеть Valve отвечают без проблем. Нестабильно отвечал только сам "
        "роутер: многие роутеры отвечают на пинг в последнюю очередь, так что само по себе это может ничего "
        "не значить. Если игра время от времени лагает, сначала подозревай Wi-Fi; а если {game} зависает "
        "при подключении, чаще всего виноват Game Coordinator у Valve (загляни на steamstat.us), иначе — твой компьютер "
        "или клиент Steam."
    ),
    "verdict.router_uneven.explanation_cable": (
        "Интернет, DNS, Steam и игровая сеть Valve отвечают без проблем. Нестабильно отвечал только сам "
        "роутер: многие роутеры отвечают на пинг в последнюю очередь, так что само по себе это может ничего "
        "не значить. Если игра время от времени лагает, сначала подозревай кабель или роутер; а если {game} "
        "зависает при подключении, чаще всего виноват Game Coordinator у Valve (загляни на steamstat.us), иначе — "
        "твой компьютер или клиент Steam."
    ),
    "verdict.router_uneven.explanation_first_hop": (
        "Интернет, DNS, Steam и игровая сеть Valve отвечают без проблем. Нестабильно отвечал только сам "
        "первый узел (оборудование провайдера или VPN): такое оборудование часто отвечает на пинг в последнюю "
        "очередь, так что само по себе это не проблема. Если {game} всё ещё зависает при подключении, "
        "чаще всего виноват Game Coordinator у Valve (загляни на steamstat.us), иначе — твой компьютер или клиент Steam."
    ),
    # Advice: things the user can do now, without a final full stop. One key per piece of advice, shared by the
    # verdicts that give it. Phrases used inside other advice: {steamstat}, {hotspot} and {report_to_isp} are the
    # whole text of the advice of the same name (advice.steamstat, …). Those three start with a capital letter
    # and read on their own too, so the advice around them puts them at its start (followed by ";"), or after an
    # arrow, a full stop or a question. Not after a colon: in Russian a colon is not followed by a capital.
    # advice.report_to_isp quotes gui.copy_report exactly; quoted names use «» throughout.
    "advice.hotspot": (
        "Тест через точку доступа: раздай мобильный интернет с телефона, подключи к нему компьютер и проверь снова. "
        "Если так всё работает, проблема у домашнего провайдера"
    ),
    "advice.steamstat": "Открой steamstat.us и посмотри на строку Dota 2 Game Coordinator",
    "advice.steamstat.cs2": "Открой steamstat.us и посмотри на строки про {game}",
    "advice.steamstat.deadlock": "Открой steamstat.us и посмотри на строки про {game}",
    "advice.report_to_isp": (
        "Нажми «Копировать отчёт» и отправь его в поддержку провайдера: это факты, а не жалоба"
    ),
    "advice.router_power_cycle": "Проверь роутер: выключи его на 30 секунд и включи снова",
    "advice.wifi_try_cable": "Если ты на Wi-Fi, попробуй подключиться по кабелю или подойти ближе к роутеру",
    "advice.wifi_to_cable": "Ты на Wi-Fi: подключись по кабелю или подойди ближе к роутеру, затем проверь снова",
    "advice.call_isp": "Если и после перезагрузки роутера интернета нет, позвони провайдеру",
    "advice.check_connected": "Проверь, что сетевой кабель вставлен или что Wi-Fi включён и подключён к сети",
    "advice.redial": "Разорви подключение к интернету и подключись заново; USB-модем вынь и вставь снова",
    "advice.call_isp_dialup": "И после этого интернета нет? Позвони провайдеру или мобильному оператору",
    "advice.reconnect_dialup": (
        "Если компьютер подключается по логину и паролю (PPPoE) или через USB-модем, подключись заново"
    ),
    # The plain key is Windows' text; `.macos` and `.linux` are the same step there (verdict.SYSTEM_TEXTS).
    "advice.dns_change": "Смени DNS на 1.1.1.1 и 8.8.8.8 (Windows → Сетевой адаптер → IPv4 → DNS)",
    "advice.dns_change.macos": (
        "Смени DNS на 1.1.1.1 и 8.8.8.8 (Системные настройки → Сеть → твоё подключение → Подробнее → DNS)"
    ),
    "advice.dns_change.linux": "Смени DNS на 1.1.1.1 и 8.8.8.8 (настройки сети → твоё подключение → IPv4 → DNS)",
    "advice.dns_flush": "В cmd выполни: ipconfig /flushdns",
    "advice.dns_flush.macos": (
        "В Терминале выполни: sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder"
    ),
    "advice.dns_flush.linux": (
        "В терминале выполни: resolvectl flush-caches (если появится ошибка, пропусти этот шаг: в твоей системе "
        "такого кэша нет)"
    ),
    "advice.dns_vpn_adblock": (
        "Отключи VPN или DNS с блокировкой рекламы (например, AdGuard, Pi-hole), если пользуешься ими"
    ),
    "advice.dns_hosts_file": (
        "Открой файл hosts (Windows: C:\\Windows\\System32\\drivers\\etc\\hosts) и удали строки с адресами Steam, "
        "если они там есть"
    ),
    "advice.dns_hosts_file.macos": (
        "Открой файл hosts (в Терминале: sudo nano /etc/hosts) и удали строки с адресами Steam, если они там есть"
    ),
    "advice.dns_hosts_file.linux": (
        "Открой файл hosts с правами root (например: sudo nano /etc/hosts) и удали строки с адресами Steam, "
        "если они там есть"
    ),
    "advice.cert_clock": (
        "Проверь время, дату и часовой пояс на компьютере: при неправильном времени сертификаты не принимаются"
    ),
    "advice.cert_antivirus": (
        "Временно отключи в антивирусе сканирование HTTPS / SSL (веб-защиту) и проверь снова"
    ),
    "advice.cert_captive_portal": (
        "Если ты на Wi-Fi в отеле или кафе, открой браузер и авторизуйся на странице сети"
    ),
    "advice.cert_macos_python": "Если твой Python скачан с python.org, запусти «Install Certificates.command»",
    "advice.cert_linux_package": "Убедись, что пакет ca-certificates установлен и обновлён",
    "advice.steamstat_wait": "{steamstat}; если и там горит красным, просто подожди",
    "advice.valve_recovers": "Обычно Valve всё чинит за несколько минут, иногда — за час",
    "advice.after_patch": "В первый час после патча такое бывает часто",
    "advice.gc_update_wait": "Подожди 10–15 минут и перезапусти {game}; если ты в матче, нажми «Reconnect»",
    "advice.steamstat_all_red": "{steamstat}; если там всё красное, проблема у Valve",
    "advice.if_green_hotspot": "Если там всё зелёное → {hotspot}",
    "advice.vpn_firewall_off": "Отключи VPN и временно — файрвол антивируса",
    "advice.vpn_firewall_off.macos": (
        "Отключи VPN и временно — программу-файрвол (например, Little Snitch или LuLu), если она у тебя есть"
    ),
    "advice.vpn_firewall_off.linux": "Отключи VPN и временно — файрвол, если он у тебя настроен",
    # {process} is the game's program: dota2.exe, cs2.exe or deadlock.exe.
    "advice.firewall_allow": "Разреши steam.exe и {process} в брандмауэре Windows",
    "advice.firewall_allow.macos": (
        "Если у тебя есть программа-файрвол (например, Little Snitch или LuLu), разреши в ней Steam и {title}"
    ),
    "advice.firewall_allow.linux": (
        "Если у тебя настроен файрвол (например, ufw или OpenSnitch), убедись, что он не блокирует ни Steam, ни {title}"
    ),
    "advice.vpn_proxy_off": "Отключи VPN / прокси",
    "advice.gaming_vpn": "Игровой VPN (сервис для снижения пинга) иногда помогает обойти плохой маршрут",
    "advice.use_cable": "Подключись по кабелю вместо Wi-Fi",
    "advice.check_cable": (
        "Проверь сетевой кабель: он должен быть плотно вставлен с обеих сторон, без перегибов и повреждений"
    ),
    "advice.close_downloads_torrents": "Закрой загрузки, торренты и стримы",
    "advice.close_downloads": "Закрой загрузки и стримы",
    "advice.close_downloads_everywhere": (
        "Закрой загрузки, обновления и стримы на всех домашних устройствах, затем проверь снова"
    ),
    "advice.restart_router": "Перезагрузи роутер",
    "advice.report_if_loss_on_cable": "Потери пакетов есть и по кабелю? {report_to_isp}",
    "advice.report_if_same_on_cable": "И по кабелю то же самое? {report_to_isp}",
    "advice.report_if_still": "И после этого то же самое? {report_to_isp}",
    "advice.nearest_region": (
        "В поиске матча Dota выбери ближайший регион (список релей-серверов смотри в строке «Игровая сеть Valve»)"
    ),
    # CS2 has no list of regions, only that setting (its name in the game's menu, in English). Deadlock has neither: it
    # picks the region by itself and shows it in a corner of the main menu.
    "advice.nearest_region.cs2": (
        "Уменьши «Max Acceptable Matchmaking Ping» в настройках {game} (раздел Game), чтобы матчи искались на более "
        "близких серверах (список релей-серверов смотри в строке «Игровая сеть Valve»)"
    ),
    "advice.nearest_region.deadlock": (
        "Посмотри на регион в главном меню {game}: игра выбирает его сама. Если он не ближайший (список "
        "релей-серверов смотри в строке «Игровая сеть Valve»), отключи VPN и перезапусти игру"
    ),
    "advice.network_hog": "Проверь, не забивает ли кто-то ещё канал",
    "advice.steam_restart": "Полностью закрой Steam (Steam → Выход) и запусти его снова",
    "advice.steam_restart.macos": "Полностью закрой Steam (Steam → Выйти из Steam) и запусти его снова",
    "advice.client_update": (
        "Полностью закрой Steam (Steam → Выход) и запусти его снова: он сам обновит {game}. Дождись конца "
        "обновления и только потом запускай игру"
    ),
    "advice.client_update.macos": (
        "Полностью закрой Steam (Steam → Выйти из Steam) и запусти его снова: он сам обновит {game}. Дождись конца "
        "обновления и только потом запускай игру"
    ),
    "advice.verify_files": "{title} → Свойства → Установленные файлы → Проверить целостность файлов игры",
    "advice.clear_launch_options": "{title} → Свойства → очисти «Параметры запуска»",
    "advice.vpn_off": "Отключи VPN, если он включён",
    "advice.vpn_off_known": "Твой трафик идёт через VPN: отключи его и проверь снова",
    "advice.steam_online": (
        "Убедись, что сам Steam в сети и ты вошёл в аккаунт: {game} связывается с Game Coordinator через него"
    ),
    "advice.run_during_lag": (
        "Запусти проверку снова прямо во время лага (сверни игру через Alt+Tab): короткий всплеск может "
        "закончиться к следующей проверке"
    ),
    "advice.run_during_lag.macos": (
        "Запусти проверку снова прямо во время лага (переключись из игры через Cmd+Tab): короткий всплеск может "
        "закончиться к следующей проверке"
    ),
    "advice.gc_unchecked": "Напрямую проверить GC не удалось. {steamstat}",
    "advice.gc_steamstat_first": "{steamstat}; если там не горит зелёным, проблема в GC у Valve — просто подожди",
    "advice.relays_icmp_blocked": (
        "Пинг до релей-серверов не проверен (ICMP заблокирован), потери пакетов неизвестны"
    ),
    "advice.relays_unchecked": "Пинг до релей-серверов не проверен, потери пакетов неизвестны",
    # Whose side the problem is on (`models.Side`), shown after report.side.
    "side.you": "Твой интернет / соединение",
    "side.isp": "Маршрут провайдера, VPN или файрвол",
    "side.valve": "Серверы Valve",
    "side.pc": "GC у Valve или твой компьютер, а не сеть (смотри советы)",
    "side.client": "Твоя игра: версия слишком старая для серверов Valve (смотри советы)",
    "side.router": (
        "Нестабильно отвечал только первый узел, обычно твой роутер; за ним проблем не обнаружено (смотри советы)"
    ),
    "side.unclear": "Valve или провайдер (смотри советы)",
    # The window's short chip above the verdict, written in capitals as a badge.
    "side.you.chip": "НА ТВОЕЙ СТОРОНЕ",
    "side.isp.chip": "ПРОВАЙДЕР / МАРШРУТ",
    "side.valve.chip": "НА СТОРОНЕ VALVE",
    "side.pc.chip": "СЕТЬ В ПОРЯДКЕ",
    "side.client.chip": "ТВОЯ ИГРА УСТАРЕЛА",
    "side.router.chip": "ТОЛЬКО РОУТЕР НЕСТАБИЛЕН",
    "side.unclear.chip": "VALVE ИЛИ ПРОВАЙДЕР",
    # The window: a check row's state (`models.Status`, and status.running while the check runs).
    "status.ok": "В порядке",
    "status.warn": "Внимание",
    "status.fail": "Не работает",
    "status.skip": "Пропущено",
    "status.running": "Проверка…",
    # The window's buttons and the line next to the main button (gui.duration before a run, gui.ready after it).
    # The code adds the ▸ / ▾ after gui.details and the ✓ after gui.copied; steamstat.us is a name and has no key.
    # gui.outage_reports opens other players' outage reports for the chosen game (isdown.app).
    "gui.run": "Начать проверку",
    "gui.run_again": "Проверить снова",
    "gui.running": "Проверка…",
    "gui.duration": "Около 10–20 секунд",
    "gui.ready": "Готово",
    "gui.details": "Подробнее",
    "gui.copy_report": "Копировать отчёт",
    "gui.copied": "Скопировано",
    "gui.outage_reports": "Жалобы игроков",
    # Saving the report to a file: the button (also the title of the system's "Save as" window), its label for a moment after
    # it worked (the code adds the ✓), the kind of file in that window's list, and what is said when the file can't be written.
    "gui.save_report": "Сохранить отчёт",
    "gui.saved": "Сохранено",
    "gui.text_files": "Текстовые файлы",
    "gui.save_failed": "Не удалось сохранить отчёт в эту папку. Выбери другую или просто скопируй отчёт.",
    # How long the check has been running, after the hint of the current check.
    "gui.elapsed": "{seconds} с",
    # In the verdict card after a run whose verdict couldn't be made (a bug in the app); {about} is gui.about.
    "gui.verdict_failed": "Проверки закончены, но сделать вывод не удалось: это ошибка в программе. Результаты и отчёт на "
                          "месте. Пожалуйста, напиши нам об этом на GitHub: нажми «{about}» вверху окна, ссылка там.",
    # The About window. gui.about is also the button at the top that opens it; the parts' names, versions and licenses come
    # from the code. gui.about.license_texts opens the folder with the license texts, gui.about.sponsor GitHub Sponsors.
    "gui.about": "О программе",
    "gui.about.license": "Бесплатно для некоммерческого использования (PolyForm Noncommercial License 1.0.0). Для "
                         "использования в бизнесе нужна отдельная лицензия от автора.",
    "gui.about.parts": "Компоненты с открытым кодом",
    "gui.about.license_texts": "Открыть папку с лицензиями",
    "gui.about.sponsor": "Поддержать",
    "gui.close": "Закрыть",
    # The optional question above the main button: what the game shows (`models.Screen`; gui.screen.none = no answer).
    # gui.screen.title is the small label left of the dropdown button, which shows the chosen option. It is for this
    # window only: nothing is saved or sent. The games' own messages are quoted in English in every language, so
    # gui.screen.searching and .logging_in (each game's own too) are the same string in hy, ru and en.
    "gui.screen.title": "Что показывает {game}?",
    "gui.screen.none": "Не знаю",
    "gui.screen.searching": '"Searching…" / "Connecting…"',
    "gui.screen.logging_in": '"Connected…; logging in…"',
    "gui.screen.searching.cs2": '"Connecting to the Counter-Strike network…"',
    "gui.screen.searching.deadlock": '"Network Not Connected"',
    "gui.screen.logging_in.deadlock": '"Connecting to Network" / "Logging in…"',
    "gui.screen.lag": "Лаг в матче",
    # The window's cards: their titles, the short labels under the nodes of the "where the problem is" diagram
    # (gui.zone.*) and the captions of the small metric tiles (gui.metric.*). gui.verdict_placeholder fills the
    # verdict card before the first check and quotes gui.run exactly; the code shows gui.outcomes in capitals,
    # above the chips of the possible sides.
    "gui.checks_title": "Проверки",
    "gui.route_title": "Где проблема",
    "gui.zone.pc": "Твой ПК",
    "gui.zone.home": "Домашняя сеть",
    "gui.zone.isp": "Провайдер",
    "gui.zone.valve": "Valve",
    "gui.metric.router": "Пинг до роутера",
    "gui.metric.valve": "Пинг до Valve",
    "gui.metric.loss": "Потери пакетов",
    "gui.metric.jitter": "Джиттер",
    "gui.verdict_placeholder": "Нажми «Начать проверку»: через 10–20 секунд здесь появится вывод",
    "gui.outcomes": "Возможные ответы",
    # Labels of the copied report and the --cli output; the code adds ": " and the value after each.
    # report.verdict is written in capitals, as a heading. report.advice is also the window's title above the advice.
    "report.time": "Время",
    "report.system": "Система",
    "report.verdict": "ВЫВОД",
    "report.side": "На чьей стороне",
    "report.advice": "Что делать",
    # --cli: shown after "wholagged <version> · <the game> — " while the checks run.
    "cli.checking": "проверяю...",
    # --lang and --cli mistakes; the app then exits. They go to stderr, or into a message box when the program has
    # no console. cli.lang_invalid is in the computer's language, since the chosen one is the mistake; {value} is
    # what was typed (empty when missing), {languages} is "hy, ru, en". cli.no_console (--cli in the Windows
    # build's windowed wholagged.exe) is in the chosen language; {program} is the terminal program, wholagged-cli.exe.
    "cli.lang_invalid": "--lang: неизвестный язык «{value}». Выбери один из вариантов: {languages}",
    "cli.no_console": "Эта программа открывает только окно. Чтобы запустить проверки в терминале, используй {program}",
    # A wrong --screen (WL-157) is reported in the chosen language, which is already set; {value} is what was typed
    # (empty when missing), {screens} is "searching, logging-in, lag": the names are typed as they are, in any language.
    "cli.screen_invalid": "--screen: неизвестное значение «{value}». Выбери один из вариантов: {screens}",
    # The same for a wrong --game; {games} is "dota2, cs2, deadlock".
    "cli.game_invalid": "--game: неизвестная игра «{value}». Выбери один из вариантов: {games}",
    # --help: what the app is, how it is started, and a line under each option (the options themselves are in the code).
    # {program} is what was typed: wholagged or wholagged-cli.
    "cli.help.about": "Выясняет, почему Dota 2, CS2 или Deadlock лагает или не подключается: проблема в твоём интернете, у "
                      "провайдера или на серверах Valve?",
    "cli.help.usage": "Использование: {program} [параметры]",
    "cli.help.cli": "Запустить проверки в терминале, без окна",
    "cli.help.game": "Какую игру проверить. По умолчанию — Dota 2, а в окне — игра, выбранная последней",
    "cli.help.screen": "Что показывает игра: советы подстроятся под это. Только в терминале; у CS2 нет варианта logging-in",
    "cli.help.lang": "Язык. По умолчанию — как на компьютере, а в окне — тот, что был выбран последним",
    "cli.help.help": "Показать эту справку",
    "cli.help.version": "Показать версию",
    # wholagged-cli.exe opened by a double click: its window would close at once.
    "cli.press_enter": "Нажми Enter, чтобы закрыть окно",
    # Short error words, lowercase, shown in brackets after what failed.
    "error.timeout": "тайм-аут",
    "error.refused": "соединение отклонено",
    "error.reset": "соединение разорвано",
    "error.dns": "DNS не нашёл адрес",
    "error.local_address": "DNS выдаёт локальный адрес",
    "error.bad_address": "неправильный адрес, проверь настройки прокси",
    "error.ssl": "ошибка SSL",
    "error.too_big": "слишком большой ответ",
    "error.not_json": "ответ не в формате JSON",
}

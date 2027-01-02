[English](README.md) · **Հայերեն** · [Русский](README.ru.md)

# wholagged

[![CI](https://github.com/cholakhyanerik/wholagged/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/cholakhyanerik/wholagged/actions/workflows/ci.yml)
[![Microsoft Store](https://img.shields.io/badge/Microsoft%20Store-wholagged-0078D6)](https://apps.microsoft.com/detail/9PLC0R4HZM6S)
[![PyPI](https://img.shields.io/pypi/v/wholagged?logo=pypi&logoColor=white)](https://pypi.org/project/wholagged/)
[![Python 3.15+](https://img.shields.io/badge/python-3.15%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platforms: Windows, macOS, Linux](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20%7C%20Linux-0078D6)](#պահանջներ)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-blue)](LICENSE)
[![Sponsor](https://img.shields.io/badge/sponsor-GitHub%20Sponsors-EA4AAA?logo=githubsponsors&logoColor=white)](#աջակցիր-նախագծին)

**Dota 2-ը կախվել է «Searching for Game Coordinator»-ի վրա, կամ lag ես զգում CS2-ում կամ Deadlock-ում։ Խնդիրը քո internet-ի՞ց է, provider-ի՞ց, թե՞ Valve-ի սերվերներից։**

wholagged-ը փոքր desktop tool է, որը մոտ 10–20 վայրկյանում պատասխանում է այդ մեկ հարցին.

- դու ընտրում ես քո խաղը՝ Dota 2, Counter-Strike 2 կամ Deadlock.
- tool-ը կատարում է յոթ ցանցային ստուգում՝ քո router-ից մինչև Valve-ի խաղային relay-ների ping-ն ու packet loss-ը.
- ասում է, թե ում կողմից է խնդիրը.
- թվարկում է, թե ինչ անել այն ուղղելու համար։

Tool-ն աշխատում է Windows-ում ([ներբեռնիր այն Microsoft Store-ից](https://apps.microsoft.com/detail/9PLC0R4HZM6S)),
macOS-ում և Linux-ում ([PyPI-ից](#pypi-ից-windows-macos-linux))։

## Հնարավորություններ

- **Մեկ սեղմումով ստուգում։** Յոթ ստուգումները կատարվում են իրար հետևից, և պատուհանը թարմանում է ամեն մեկի ավարտին։
- **Երեք խաղ։** Խաղն ընտրում ես պատուհանի վերևի Dota / CS2 / Deadlock կոճակներով կամ գրելով `--game dota2`,
  `--game cs2`, `--game deadlock`.
  - relay-ները, Game Coordinator-ը, եզրակացությունը, խորհուրդները և report-ը հենց այդ խաղի մասին են.
  - երբ ուրիշ խաղ ես ընտրում, վերջին արդյունքը մաքրվում է, քանի որ այն նախորդ խաղի մասին էր։
- **Հստակ եզրակացություն.** ում կողմից է խնդիրը (քո, provider-ի, Valve-ի, թե համակարգչի / Steam client-ի) և ինչ անել հետո։
- **Ամբողջ պատկերը մեկ պատուհանում.**
  - եզրակացությունը միշտ աչքիդ առաջ է՝ ստուգումների կողքին (նեղ պատուհանում՝ դրանց վերևում).
  - չորս թիվ՝ ping մինչև router, ping մինչև Valve, packet loss և jitter.
  - «Որտեղ է խնդիրը»՝ քո համակարգչից մինչև Valve ընկած ճանապարհը, որի վրա լուսավորված է խնդրի տեղը
    (երբ ցանցը կարգին է, ոչինչ չի լուսավորվում)։
- **Քո Wi-Fi-ը, թե՞ provider-ը։** Ping-ը մինչև router-ը ցույց է տալիս՝ lag-ը սկսվում է տանը, թե՞ դրանից այն կողմ, իսկ
  եզրակացությունը նշում է հենց այն, ինչ դու օգտագործում ես (Wi-Fi, cable, PPPoE / modem կապ կամ VPN), եթե քո համակարգը
  դա հայտնում է։
- **Ասա, թե ինչ է ցույց տալիս խաղը (պարտադիր չէ)։** «Սկսել ստուգումը» կոճակի վերևում ընտրիր խաղի հաղորդագրությունը, օրինակ՝
  "Searching…" / "Connecting…" Dota 2-ում, կամ «Lag խաղի ընթացքում»։ Երբ բոլոր ստուգումներն անցնում են, բացատրությունը և առաջին
  քայլերը հարմարեցվում են այդ էկրանին։ Քո ընտրությունը երբեք չի պահվում կամ ուղարկվում և երբեք չի փոխում այն, ինչ գտել են
  ստուգումները։ Terminal-ում նույնը կարող ես ասել `--cli --screen searching`, `--screen logging-in` (բացի CS2-ից, որի մենյուն
  այս երկուսը չի տարբերում) կամ `--screen lag` գրելով։
- **Report, որը կարելի է պատճենել կամ պահպանել։** «Պատճենել report-ը» կոճակն ամբողջ արդյունքը պատճենում է clipboard-ում
  որպես text, որը սկսվում է app-ի անունով և տարբերակով, իսկ «Պահպանել report-ը» կոճակը նույն տեքստը գրում է ֆայլում։
  Դա ապացույց է provider-ի support-ի համար։
- **Admin իրավունք պետք չէ։** App-ը ping-ն ինքն է անում՝ Windows-ում `IcmpSendEcho` API-ով, իսկ macOS-ում և Linux-ում՝
  սովորական օգտատիրոջ ICMP socket-ով.
  - ո՛չ UAC-ի հարցում կա, ո՛չ էլ `sudo` է պետք.
  - console-ի պատուհան չի բացվում.
  - արդյունքը կախված չէ համակարգի լեզվից։
- **Խորհուրդներ հենց քո համակարգի համար։** DNS-ը փոխելու, firewall-ը ստուգելու և նման այլ քայլերը գրված են Windows-ի,
  macOS-ի կամ Linux-ի համար՝ նայած, թե որն ես օգտագործում։
- **Պատուհան կամ terminal։** Լռելյայն բացվում է PySide6 պատուհան, իսկ `--cli`-ով նույն ստուգումները տպվում են terminal-ում
  (Microsoft Store-ից տեղադրելիս՝ `wholagged-cli` հրամանով)։
- **Քո լեզվով։** Հայերեն, ռուսերեն կամ անգլերեն՝ ըստ քո համակարգչի լեզվի կարգավորումների.
  - հայերեն, եթե հայերենը քո Windows-ի ինտերֆեյսի լեզուն, տարածաշրջանային ձևաչափը կամ
    Settings → Language-ում նշված լեզուներից մեկն է (օրինակ՝ քանի որ գրում ես հայերեն ստեղնաշարով).
  - հակառակ դեպքում որոշում է քո համակարգի ինտերֆեյսի լեզուն. ռուսերեն՝ ռուսերենի, բելառուսերենի, ղազախերենի և ղրղզերենի դեպքում,
    անգլերեն՝ մնացած բոլոր դեպքերում.
  - macOS-ում և Linux-ում որոշում է terminal-ի լեզուն (`LANG`), իսկ եթե macOS-ում այն նշված չէ՝ System Settings →
    General → Language & Region-ի լեզուների ցուցակը, և այստեղ էլ առաջնությունը հայերենինն է.
  - պատուհանի վերևի ՀԱՅ / РУС / ENG կոճակներով լեզուն կարող ես փոխել ցանկացած պահի, նույնիսկ ստուգման ընթացքում.
    արդյունքները, եզրակացությունը և պատճենվող report-ը նույնպես անցնում են ընտրած լեզվին.
  - `--lang hy`, `--lang ru` կամ `--lang en`-ով լեզուն ընտրում ես գործարկելիս՝ և՛ պատուհանի, և՛ `--cli`-ի համար։
- **Հիշում է քո ընտրությունը։** Պատուհանը բացվում է այն լեզվով և այն խաղով, որոնք ընտրել ես վերջին անգամ։ Երկուսն էլ
  պահվում են միայն քո համակարգչում։
- **Աշխատում է ստեղնաշարով և screen reader-ով։** Enter-ը սկսում է ստուգումը, Ctrl+Shift+C-ն պատճենում է report-ը. տես
  [Պարամետրեր և ստեղներ](#պարամետրեր-և-ստեղներ)։
- **Արագ հղումներ** դեպի [steamstat.us](https://steamstat.us/), իսկ [Dota 2](https://isdown.app/status/dota-2)-ի և
  [CS2](https://isdown.app/status/counter-strike-global-offensive)-ի համար՝ նաև isdown.app, որ համեմատես, թե ինչ են տեսնում մյուս խաղացողները։
- **Ոչ մի տվյալ չի հավաքվում։** App-ը քո մասին ոչինչ ոչ մի տեղ չի ուղարկում և ստուգումների պատմություն չի պահում.
  տես [Գաղտնիության քաղաքականությունը](https://wholagged.cholakhyanerik.workers.dev/hy/privacy/)։

## Պահանջներ

- Windows 10 կամ 11 (macOS-ի և Linux-ի համար տես [Պլատֆորմների աջակցություն](#պլատֆորմների-աջակցություն))
- Microsoft Store-ից տեղադրելիս՝ ուրիշ ոչինչ պետք չէ։
- PyPI-ից կամ source code-ից գործարկելիս՝ Astral-ի [uv](https://docs.astral.sh/uv/)-ն։ **uv-ն պարտադիր է.**
  - Windows-ում տեղադրիր այն `winget install --id=astral-sh.uv -e -s winget` հրամանով, հետո բաց արա նոր terminal,
    կամ տես [uv-ի տեղադրման ուղեցույցը](https://docs.astral.sh/uv/getting-started/installation/).
  - նախագիծը կառավարվում է միայն uv-ով (`pyproject.toml` + `uv.lock`).
  - `requirements.txt` չկա, և `pip install`-ը չի աջակցվում.
  - եթե Python 3.15 չունես, uv-ն ինքը կներբեռնի այն։

## Գործարկում

### Microsoft Store-ից (Windows)

- [Ներբեռնիր wholagged-ը Microsoft Store-ից](https://apps.microsoft.com/detail/9PLC0R4HZM6S)։ Այն անվճար է, Python կամ uv
  պետք չեն, և Store-ն ինքն է այն թարմացնում։
- App-ը բացվում է Start menu-ից։ Terminal-ի համար այն ավելացնում է `wholagged-cli` հրամանը՝ նույն ստուգումները, առանց պատուհանի։
  Եթե այն գործարկում ես terminal-ից դուրս (օրինակ՝ Win+R-ով), փակվելուց առաջ այն սպասում է, որ սեղմես Enter։
- Կամ տեղադրիր այն terminal-ից՝ winget-ով.

```powershell
winget install --id=9PLC0R4HZM6S -e -s msstore
```

### PyPI-ից (Windows, macOS, Linux)

wholagged-ը հասանելի է [PyPI](https://pypi.org/project/wholagged/)-ում, այնպես որ ոչինչ clone անելու կարիք չկա։
Գործարկիր մեկ անգամ՝ առանց տեղադրելու.

```powershell
uvx wholagged                 # բացում է պատուհանը
uvx wholagged --cli           # terminal-ում, առանց պատուհանի
uvx wholagged --game cs2      # ստուգում է Counter-Strike 2-ի կապը (dota2, cs2 կամ deadlock)
uvx wholagged --lang hy       # հայերենով՝ անկախ համակարգչի կարգավորումներից (hy, ru կամ en)
```

Կամ տեղադրիր այն որպես հրաման.

```powershell
uv tool install wholagged     # տեղադրում է wholagged հրամանը
wholagged                     # բացում է պատուհանը
wholagged --cli               # terminal-ում, առանց պատուհանի
uv tool upgrade wholagged     # թարմացնում է մինչև վերջին տարբերակը
```

- uvx-ը շարունակում է օգտագործել առաջին անգամ ներբեռնած տարբերակը. `uvx wholagged@latest`-ը ստուգում է, թե կա՞ ավելի նորը։
- Հին անունը շարունակում է աշխատել. `uvx dota-netcheck`-ը գործարկում է նույն app-ը, իսկ `uv tool install`-ը տեղադրում է նաև
  `dota-netcheck` հրամանը։

### Source code-ից

Սա մասնակիցների համար է, կամ եթե ուզում ես գործարկել դեռ չթողարկված կոդ։ Եթե համակարգչում դեռ ոչինչ տեղադրված չէ,
սկսիր [Մաքուր համակարգիչ](#մաքուր-համակարգիչ) բաժնից։ Որևէ բան փոխելուց առաջ կարդա
[CONTRIBUTING.md](CONTRIBUTING.md)-ն (անգլերեն)։

```powershell
git clone https://github.com/cholakhyanerik/wholagged.git
cd wholagged
uv sync
uv run wholagged              # բացում է պատուհանը
```

Այլ հրամաններ.

```powershell
uv run wholagged --cli        # terminal-ում, առանց պատուհանի
uv run pytest                 # test-երը (առանց internet-ի, fake ցանցով)
uv run ruff check             # կոդի ստուգում (lint)
uv run ty check               # տիպերի ստուգում
```

Եթե repo-ն արդեն clone ես արել, թարմացրու այսպես.

```powershell
git pull
uv sync
```

### Պարամետրեր և ստեղներ

Պարամետրերը գործում են `wholagged` հրամանի համար, իսկ Store-ի `wholagged-cli`-ի համար՝ բոլորը, բացի `--cli`-ից.

| Պարամետր | Ինչ է անում |
|---|---|
| `--cli` | Կատարում է ստուգումները terminal-ում՝ առանց պատուհանի |
| `--game dota2`, `cs2` կամ `deadlock` | Որ խաղը ստուգել։ Եթե չնշես՝ Dota 2, իսկ պատուհանում՝ վերջին ընտրածդ |
| `--screen searching`, `logging-in` կամ `lag` | Ինչ է երևում խաղում, որ խորհուրդները դրան համապատասխանեն (միայն terminal-ում, CS2-ում `logging-in` չկա) |
| `--lang hy`, `ru` կամ `en` | Լեզուն։ Եթե չնշես՝ համակարգչինը, իսկ պատուհանում՝ վերջին ընտրածդ |
| `--help` կամ `-h` | Ցույց է տալիս պարամետրերի ցուցակը՝ քո լեզվով |
| `--version` | Ցույց է տալիս տարբերակը |

`--game`-ը և `--lang`-ը գործում են միայն այդ մեկ գործարկման համար. պատուհանը շարունակում է հիշել այն, ինչ ընտրել ես հենց դրանում։

Ստեղները պատուհանում.

| Ստեղներ | Ինչ են անում |
|---|---|
| Enter | Սկսում է ստուգումը կամ կատարում այն նորից։ Եթե Tab-ով անցել ես ուրիշ կոճակի, սեղմում է այդ կոճակը |
| Ctrl+Shift+C (Mac-ում՝ ⇧⌘C) | Պատճենում է report-ը |
| Tab, Shift+Tab | Անցնում է հաջորդ կամ նախորդ կոճակին |

### Խնդիրների լուծում

- Եթե `uv tool install`-ից հետո `wholagged` հրամանը չի գտնվում, մեկ անգամ գործարկիր `uv tool update-shell`, հետո բաց արա նոր terminal։
- Եթե `--lang`-ը ոչինչ չի փոխում, կամ app-ը քո համակարգչի լեզվով չէ, ուրեմն uvx-ը դեռ գործարկում է ավելի վաղ ներբեռնած
  տարբերակը։ Մեկ անգամ գործարկիր `uvx wholagged@latest` (կամ `uv tool upgrade wholagged`, եթե այն տեղադրել ես)։
- Եթե clone-ն արել ես v0.2.2-ից առաջ, երբ նախագիծը դեռ wholagged չէր կոչվում, և թարմացնելուց հետո հին `dota-netcheck` հրամանը
  գրում է «Failed to spawn», մեկ անգամ գործարկիր `uv sync --reinstall-package wholagged`։ `wholagged` հրամանն աշխատում է ամեն դեպքում։

## Ինչ է ստուգում

| # | Ստուգում | Ինչպես | Ինչ է ցույց տալիս |
|---|---|---|---|
| 1 | Տնային ցանց | Routing table-ում գտնում է քո router-ը և պարզում, թե համակարգիչդ ինչով է դրան միացած՝ Wi-Fi-ով, թե cable-ով, հետո 10 ping դրան | Ping, packet loss և jitter հենց քո Wi-Fi-ում կամ cable-ում. խնդիրը տանն է, թե՞ դրանից այն կողմ |
| 2 | Internet կապ | TCP կապ 443 port-ով դեպի 1.1.1.1, 8.8.8.8 և 9.9.9.9 (IP-ներով, առանց DNS-ի) | Internet ընդհանրապես կա՞ |
| 3 | DNS | Լուծում է `api.steampowered.com`, `steamcommunity.com` և `google.com` հասցեները | DNS-ը գտնո՞ւմ է Steam-ը |
| 4 | Steam Web API | `ISteamDirectory/GetCMListForConnect` | Valve-ին հասնո՞ւմ ես, և Valve-ը նորմալ պատասխանո՞ւմ է |
| 5 | Steam login սերվերներ | TCP կապ դեպի մոտակա 6 CM (connection manager) սերվեր | Steam client-ը կարո՞ղ է login լինել |
| 6 | Խաղի Game Coordinator-ը | `IGCVersion_<app id>/GetServerVersion`, իսկ Dota 2-ի և Deadlock-ի դեպքում նաև `GetClientVersion` և խաղի version-ը Steam-ի ֆայլերում՝ քո համակարգչում | GC-ն պատասխանո՞ւմ է, Valve-ը փոխո՞ւմ է դրա version-ը, և քո խաղը դրա համար չափազանց հի՞ն է (անուղղակի ստուգում) |
| 7 | Valve-ի խաղային ցանց | ICMP ping դեպի այն SDR relay-ները, որոնք Valve-ը նշում է այդ խաղի համար (`GetSDRConfig`), հետո 10-ական ping ամենաարագ 3-ին | Ping, packet loss, jitter և route-ի խնդիրներ |

- Եթե internet չկա, «Internet կապ» ստուգումից հետո եկող ստուգումները բաց են թողնվում։ Router-ի ստուգումը կատարվում է առաջինը,
  այնպես որ այդ դեպքում էլ ցույց է տալիս՝ քո router-ը պատասխանո՞ւմ է, թե ոչ։
- Router-ի հասցեն ցույց է տրվում միայն այն դեպքում, երբ այն private է (օրինակ՝ `192.168.1.1`)։ Public հասցեն
  կարող է քեզ մատնել, դրա համար այն երբեք ցույց չի տրվում և report-ում չի հայտնվում։
- Եթե router-ը ping-ին չի պատասխանում կամ router չի գտնվում, տնային ցանցի ստուգումը բաց է թողնվում,
  և եզրակացությունը նույնն է, ինչ առանց դրա։ Միակ բացառությունը. եթե ո՛չ internet կա, ո՛չ router,
  routing table-ից երևում է՝ համակարգիչդ ցանցին միացված չէ, թե internet չկա դրա PPPoE / modem կապով կամ VPN-ով։
- Եթե համակարգդ չի հայտնում՝ Wi-Fi-ով ես միացած, թե cable-ով, տեքստերում նշվում են երկուսն էլ։
- Եթե CM սերվերների ցուցակը չստացվի կամ դրանում պիտանի սերվեր չլինի, 5-րդ ստուգումը փոխարենը ստուգում է
  Steam-ի web սերվերները։
- Valve-ի այն տվյալները, որոնք ճիշտ չեն թվում (սխալ ձևաչափով հասցե, տարօրինակ անուն, հսկայական ցուցակ),
  բաց են թողնվում, և դրանց պատճառով tool-ը մեղքը երբեք չի գցում քո կամ provider-ի վրա։
- Եթե որևէ ստուգում crash լինի, այն նշվում է որպես «Բաց թողնվեց», իսկ մնացածները շարունակում են աշխատել։

## Ինչպես է որոշվում եզրակացությունը

[`verdict.py`](src/wholagged/verdict.py)-ի կանոնները ստուգվում են վերևից ներքև, և առաջին համընկնող կանոնն է որոշում եզրակացությունը.

1. Internet չկա.
   - router չի գտնվել → **քո կողմից**.
     - routing table-ում դեպի internet ճանապարհ չկա → համակարգիչդ միացված չէ (cable, Wi-Fi, router-ը հասցե չի տվել,
       կամ ընկած է PPPoE / modem կապը)
     - համակարգիչդ կապն ինքն է հաստատում (PPPoE, modem, ներկառուցված VPN) → այդ կապը կամ դրա հետևում գտնվող provider-ը
     - ամբողջ traffic-ն անցնում է VPN-ով → VPN-ը կամ այն internet կապը, որի վրա այն աշխատում է
     - համակարգը պատճառը չի հայտնում → խորհուրդները ներառում են այս բոլոր դեպքերը
   - router-ը պատասխանում է առանց կորստի → **քո provider-ը** (internet-ը կտրվում է քո router-ից այն կողմ) կամ քո VPN-ը,
     եթե traffic-ն անցնում է դրանով
   - router-ը չի պատասխանում կամ կորցնում է փաթեթներ → **քո կողմից** (ավելին ասել հնարավոր չէ)
2. DNS-ը չի լուծում Steam-ը կամ login սերվերների մեծ մասի համար իրական հասցեի փոխարեն local հասցե է տալիս
   (ad-blocker, փոփոխված hosts ֆայլ, provider-ի DNS) → **քո կողմից (DNS)**
3. Steam-ի հետ HTTPS կապում սերտիֆիկատի ստուգումը ձախողվում է → **քո կողմից** (համակարգչի սխալ ժամ, antivirus-ի HTTPS ստուգում, Wi-Fi-ի մուտքի էջ կամ բացակայող CA սերտիֆիկատներ, ոչ թե provider-ը)
4. Valve-ը պատասխանում է 5xx սխալով կամ դատարկ սերվերների ցուցակով, կամ GC-ն վերադարձնում է `success=false` → **Valve-ի կողմից**
5. Internet կա, բայց Steam-ի ոչ մի սերվեր հասանելի չէ → **Valve կամ provider** (նայիր steamstat.us-ը և փորձիր հեռախոսի hotspot-ով)
6. Steam-ի սերվերների միայն մի մասն է հասանելի → **provider, firewall կամ VPN**
7. Steam-ը հասանելի է, 1.1.1.1-ը պատասխանում է ping-ին, իսկ Valve-ի relay-ները՝ ոչ → **provider-ի route-ը դեպի Valve**
8. Packet loss > 5%, ping > 150 ms կամ jitter > 30 ms մինչև Valve-ի relay-ները.
   - router-ն էլ է ցույց տալիս կորուստ, դանդաղ ping կամ jitter → **քո տնային ցանցը**. քո Wi-Fi-ը, եթե համակարգիչդ դրանով
     է միացած, cable-ը կամ router-ը, եթե այն միացած է cable-ով (իսկ եթե համակարգիչդ միացված է անմիջապես provider-ի
     cable-ին՝ provider-ի առաջին hop-ը)
   - առաջին hop-ը տան router չէ (public կամ CGNAT հասցե) և նույնպես ցույց է տալիս դա → **քո provider-ը**
     (բացի այն դեպքից, երբ download-ները լցնում են գիծը)
   - router-ը պատասխանում է արագ և առանց կորստի → **քո provider-ը** կամ քո VPN-ը, եթե traffic-ն անցնում է դրանով (բացի
     այն դեպքից, երբ տան download-ները լցնում են գիծը. Wi-Fi-ի դեպքում դա կհաստատի cable-ով թեստը)։ Packet loss-ի
     դեպքում՝ միայն 21%-ից սկսած. ավելի փոքր կորուստը router-ի 10 ping-ը կարող է չնկատել
   - մնացած դեպքերում (router-ը չի չափվել կամ մեկ պատասխան է կորցրել) → **կապի որակը** (քո կողմից)
9. Վերևի ցանցային կանոններից ոչ մեկը չհամընկավ, բայց քո համակարգչում տեղադրված Dota 2-ը կամ Deadlock-ն ավելի հին է, քան GC-ն ընդունում է →
   **քո համակարգիչը** (GC-ն խաղը ներս չի թողնում, մինչև Steam-ը այն չթարմացնի. խորհուրդները սկսվում են Steam-ը վերագործարկելով)
10. Վերևի ցանցային կանոններից ոչ մեկը չհամընկավ, բայց GC-ի տեղադրված (deploy) version-ը տարբերվում է աշխատողից →
    **Valve-ի կողմից** (Valve-ը փոխում է GC-ի version-ը, և քանի դեռ GC-ն վերագործարկվում է, login-ը կարող է կախվել)
11. «Ուշադրություն» է միայն router-ի տողում → **միայն router-ը** (կամ առաջին hop-ը) անկանոն պատասխանեց, և դրանից այն կողմ
    խնդիր չերևաց (շատ router-ներ ping-ին պատասխանում են վերջին հերթին). տան router-ի դեպքում խորհուրդները սկսվում են Wi-Fi-ի կամ cable-ի
    խորհրդով
12. Ամեն ինչ կարգին է → **ցանցը կարգին է**։ Եթե խաղը դեռ չի միանում Game Coordinator-ին, ամենից հաճախ
    պատճառը Valve-ի GC-ն է (ծանրաբեռնված է կամ վերագործարկվում է, և դա դրսից չի երևում), դրա համար
    խորհուրդները սկսվում են steamstat.us-ով. եթե այնտեղ կանաչ է՝ համակարգիչը կամ Steam client-ը։
    Եթե ասել ես, թե ինչ է ցույց տալիս խաղը, դրան հարմարեցվում են միայն այս եզրակացության բացատրությունը և քայլերը.
    եթե խաղը դեռ միանում է, խորհուրդները սկսվում են Steam-ի online լինելը ստուգելով, եթե սպասում է login-ին,
    առաջինը մնում է steamstat.us-ը, իսկ lag-ի դեպքում դրանք սկսվում են հենց lag-ի պահին նորից ստուգելով

Կանոնները բոլոր խաղերի համար նույնն են։ Տարբերվում են միայն տեքստերը՝ խաղի սեփական հաղորդագրությունները, դրա ծրագիրը
և region-ի կարգավորումը։

Ամեն եզրակացության հետ կան գործնական խորհուրդներ, օրինակ.

- վերագործարկել router-ը.
- DNS-ը փոխել 1.1.1.1 / 8.8.8.8.
- firewall-ում թույլատրել `steam.exe`-ն և խաղը (`dota2.exe`, `cs2.exe` կամ `deadlock.exe`).
- ստուգել հեռախոսի hotspot-ով.
- ստուգել խաղի ֆայլերը։

## Սահմանափակումներ

- **Game Coordinator-ը ստուգվում է անուղղակի՝** Web API-ի միջոցով, քանի որ ուղղակի ստուգումը պահանջում է Steam account-ով login։
  Եթե endpoint-ը փոխվի, ստուգումը կնշվի որպես «Բաց թողնվեց», և tool-ը մեղքը Valve-ի վրա չի գցի։
- **Կանաչ GC տողը նշանակում է, որ GC-ն պատասխանում է, այլ ոչ թե այն, որ խաղացողներին ներս է թողնում։** Երբ այն
  ծանրաբեռնված է կամ վերագործարկվում է, խաղի login-ը չի հաջողվում, իսկ Web API-ն շարունակում է պատասխանել։
  Երևում է միայն GC-ի version-ի փոխվելը կամ նրա համար չափազանց հին խաղը։
- **CS2-ի version-ները չեն համեմատվում։** Valve-ը դրանք չի հրապարակում, այնպես որ ո՛չ հնացած CS2-ն է երևում, ո՛չ էլ
  դրա GC-ի version-ի փոխվելը։
- **Քո Dota 2-ի կամ Deadlock-ի version-ը վերցվում է Steam-ի ֆայլերից՝** միայն քո համակարգչում (թե ինչ է կարդացվում, գրված է
  գաղտնիության քաղաքականության մեջ)։ Դա միայն ակնարկ է. այդ ֆայլերը կարող է փոխել համակարգչի ցանկացած օգտատեր, ուստի այն
  երբեք չի փոխում այն, ինչ գտել են ցանցային ստուգումները։ Եթե խաղը կամ Steam-ը չգտնվեն, այդ մասը բաց է թողնվում։
- **steamstat.us-ը միայն բացվում է browser-ում։** Կայքի data endpoint-ը public API չէ, և տերերը խնդրում են այն չօգտագործել։
- **Եթե ցանցում ICMP-ն փակ է,** relay-ների ping-ը հնարավոր չէ չափել, և այդ ստուգումը կնշվի որպես «Բաց թողնվեց»։
- **Կապը կախվում է.** ամեն քայլի համար կա ժամանակի սահման, և երբ Steam-ի DNS-ը կամ Valve-ը դադարում է պատասխանել,
  հաջորդ հարցումներն ավելի քիչ են սպասում։ Այդ դեպքում ստուգումը սովորաբար տևում է կես րոպեից պակաս, իսկ շատ
  դանդաղ կապի վրա կարող է տևել մինչև մեկ րոպե։
- **Չափելու router չկա.** եթե համակարգիչն internet-ին միանում է ինքը (PPPoE, L2TP, mobile internet-ի modem)
  կամ Windows-ի ներկառուցված VPN-ով, app-ը router չի գտնում, և տնային ցանցի ստուգումը կնշվի որպես «Բաց թողնվեց»։
  Նույնն է նաև Mac-ում, եթե VPN-ն ամբողջ traffic-ը տանում է իր միջով։
- **VPN-ը միշտ չէ, որ երևում է.** որոշ VPN ծրագրեր, այդ թվում՝ WireGuard-ը Linux-ում, հիմնական routing table-ում չեն
  երևում։ Այդ դեպքում էլ եզրակացությունը VPN-ը նշում է որպես հնարավոր պատճառներից մեկը։

## Պլատֆորմների աջակցություն

Ստուգումները և եզրակացությունը բոլոր պլատֆորմներում նույնն են, իսկ խորհուրդները գրված են քո համակարգի համար։

| Պլատֆորմ | Վիճակ | Որտեղից ներբեռնել |
|---|---|---|
| Windows 10 / 11 | ✅ Աջակցվում է | Microsoft Store կամ PyPI |
| Linux | ✅ Աջակցվում է | PyPI |
| macOS | ✅ Աջակցվում է | PyPI |

### Հայտնի խնդիրներ (կուղղվեն)

- **Linux, որը սովորական օգտատերերին ping անել չի թողնում** (քո խումբը `net.ipv4.ping_group_range`-ի մեջ չէ). app-ը դրա
  փոխարեն օգտագործում է `ping` հրամանը, ուստի այն պետք է տեղադրված լինի։
- **macOS-ում test-երն ավելի հազվադեպ են գործարկվում։** Կոդի ամեն փոփոխություն ստուգվում է Windows-ում և Linux-ում,
  իսկ macOS-ում test-երը գործարկվում են միայն pull request-ների համար կամ ձեռքով։

### Համակարգի նվազագույն տարբերակներ

Սրանք վերցված են `uv.lock`-ի PySide6 wheel-երից։ PyPI-ից ներբեռնելիս էլ Qt-ի minor տարբերակը նույնն է մնում.

- macOS 14 Sonoma կամ ավելի նոր
- Linux x86_64՝ glibc 2.34+ (օրինակ՝ Ubuntu 22.04+, Debian 12+)
- Linux ARM64՝ glibc 2.39+ (օրինակ՝ Ubuntu 24.04+)
- X11-ով Linux-ում պատուհանին պետք են նաև մի քանի system package-ներ։ Սովորական desktop համակարգում դրանց մեծ մասն
  արդեն կա, իսկ մինիմալ համակարգում՝ ոչ մեկը։ Debian/Ubuntu-ում՝ `sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0 libegl1`

## Մաքուր համակարգիչ

Այստեղ ամբողջ ճանապարհն է՝ համակարգչից, որում դեռ ոչինչ տեղադրված չէ, մինչև source code-ից գործարկված app-ը։ Դրա համար
բավական են Git-ը և uv-ն, իսկ մյուս ծրագրերը պետք են միայն նախագծի առանձին մասերի համար։

| Ծրագիր | Տարբերակ | Ինչի համար է |
|---|---|---|
| [Git](https://git-scm.com/) | 2.31 կամ ավելի նոր | Կոդի համար։ Առաջին commit-ից առաջ Git-ը կխնդրի նշել քո անունն ու email-ը |
| [uv](https://docs.astral.sh/uv/) | 0.13 կամ ավելի նոր | Python-ի, package-ների և նախագծի բոլոր հրամանների համար |
| Python | 3.15 | Ոչինչ անել պետք չէ. եթե այս տարբերակը համակարգչում չկա, uv-ն ինքը կներբեռնի այն |
| [GitHub CLI](https://cli.github.com/) | 2.28 կամ ավելի նոր | Միայն push և release անելու համար. մեկ անգամ մուտք գործիր `gh auth login` հրամանով |
| [Node.js](https://nodejs.org/) | 22.19 կամ ավելի նոր | Միայն կայքը deploy անելու համար. [քայլերը](.claude/rules/web.md) (անգլերեն) |
| Windows SDK | 10.0.26100 կամ ավելի նոր | Միայն Microsoft Store-ի package-ը ձեռքով պատրաստելու համար. [քայլերը](.claude/rules/windows-build.md) (անգլերեն) |
| Google Drive | ցանկացած | Միայն հեղինակի համար. այն ֆայլերի private պատճենը, որոնք GitHub-ում չկան |

Հրամանները Windows 10-ի կամ 11-ի PowerShell-ի համար են.

- նոր տեղադրված Windows-ում winget-ը կարող է դեռ չլինել. ներբեռնիր
  [App Installer](https://apps.microsoft.com/detail/9nblggh4nns1)-ը Microsoft Store-ից.
- macOS-ում և Linux-ում Git-ը և uv-ն տեղադրիր դրանց կայքերից, իսկ մնացած հրամանները նույնն են, միայն թղթապանակն
  ընտրիր ինքդ.
- X11-ով Linux-ում պետք է նաև `libxcb-cursor0` package-ը, երբեմն՝ նաև ուրիշները
  (տես [Համակարգի նվազագույն տարբերակներ](#համակարգի-նվազագույն-տարբերակներ))։

1. Տեղադրիր ծրագրերը, հետո փակիր terminal-ը և բաց արա նորը (հինը դրանք չի գտնի).

```powershell
winget install --id=Git.Git -e -s winget
winget install --id=astral-sh.uv -e -s winget
winget install --id=GitHub.cli -e -s winget             # միայն push և release անելու համար
winget install --id=OpenJS.NodeJS.LTS -e -s winget      # միայն կայքի համար
winget install --id=Google.GoogleDrive -e -s winget     # միայն հեղինակի համար
```

2. Միայն հեղինակի համար. մուտք գործիր Google Drive և սպասիր, մինչև հայտնվի `G:\My Drive\dev` թղթապանակը
   (սկավառակի տառը կարող է ուրիշ լինել)։

3. Ներբեռնիր կոդը, վերականգնիր private ֆայլերը (միայն հեղինակի համար), տեղադրիր այն, ինչ պետք է նախագծին,
   և գործարկիր app-ը.

```powershell
git clone https://github.com/cholakhyanerik/wholagged.git C:/dev/wholagged
cd C:/dev/wholagged
uv run --no-project python "G:/My Drive/dev/private_sync.py" restore .    # միայն հեղինակի համար
uv sync                       # տեղադրում է ճիշտ այն, ինչ նշված է uv.lock-ում
uv run wholagged              # բացում է պատուհանը (շարունակելու համար փակիր այն)
```

4. Համոզվիր, որ ամեն ինչ աշխատում է.

```powershell
uv run ruff check             # "All checks passed!"
uv run ty check               # "All checks passed!"
uv run pytest                 # վերջին տողում կա "passed" և չկա "failed" (առանց internet-ի, մոտ մեկ րոպե)
uv run wholagged --cli        # յոթ ստուգում և եզրակացություն (internet է պետք)
```

App-ին, test-երին և build-ին `restore` հրամանը պետք չէ։ Այն միայն հեղինակի սեփական համակարգիչների համար է.

- հրամանի տպած վերջին տողում պետք է լինի `[OK]`.
- գործարկիր այն նախագծի թղթապանակում AI agent-ի առաջին session-ից առաջ. հրամանը վերականգնում է նաև agent-ների նշումները։

## Կառուցվածք

```text
src/wholagged/
  __init__.py   մուտքի կետը (լռելյայն՝ պատուհան, --cli՝ terminal, --game և --lang՝ խաղի և լեզվի ընտրություն,
                --screen՝ --cli-ի հետ)
  games.py      խաղերը՝ ինչով են տարբերվում Dota 2-ը, CS2-ն և Deadlock-ը (Valve-ի հասցեները, անունները, էկրանները)
  checks.py     յոթ ստուգումները (միայն standard library)
  icmp.py       ping-ը՝ Windows-ում IcmpSendEcho-ով (ctypes), macOS-ում և Linux-ում ICMP socket-ով
  gateway.py    routing table-ում գտնում է քո router-ը և պարզում, թե ինչ է օգտագործվում՝ Wi-Fi, cable, PPPoE / modem, թե VPN
  game_install.py գտնում է տեղադրված խաղի տարբերակը Steam-ի ֆայլերում (միայն կարդում է, ոչինչ չի ուղարկում)
  verdict.py    ստուգումների արդյունքից հանում է եզրակացությունը
  report.py     text report
  models.py     data class-ներ՝ CheckResult, Verdict, Status, Side
  gui.py        PySide6 պատուհան
  console.py    terminal-ի համար՝ --help-ի տեքստը և Enter-ի սպասումը, երբ ծրագիրը բացվել է կրկնակի սեղմումով
  i18n.py       թարգմանություններ՝ t(key) ընթացիկ լեզվով (hy / ru / en)
  locales/      տեքստերի catalogue-ները՝ hy.py (աղբյուրը), ru.py, en.py
  icons/        պատուհանի icon-ը բոլոր չափերով (ստեղծվում է packaging/icon/make_icons.py-ով)
tests/
  fakes.py            fake ցանց՝ ամեն մասը կոտրելու switch-երով
  test_scenarios.py   end-to-end սցենարներ. կոտրիր մի բան, սպասիր մեկ եզրակացություն
  test_games.py       նույնը ամեն խաղի համար՝ միայն իր հասցեները, տեքստերում միայն իր անունները, --game
  test_parsing.py     Valve-ի API պատասխանների parsing
  test_net_helpers.py HTTP սխալների մշակում, ping (echo փաթեթը, socket-ը, հրամանը), version-ի համաժամեցում
  test_net_limits.py  ժամանակի սահմաններ, redirect-ներ, կեսից կտրված պատասխաններ, DNS-ից ստացված local հասցեներ
  test_gateway.py     router-ի, Wi-Fi-ի, PPPoE / modem կապի և VPN-ի որոնում Windows-ում, Linux-ում և macOS-ում
  test_game_install.py խաղի տարբերակի որոնում Steam-ի նմուշային թղթապանակներում՝ առանց որևէ ցանցային ուղի բացելու
  test_docs.py        ստուգում է, որ README-ների, SECURITY.md-ի և կայքի հրամանները հաստատված ցուցակում են, իսկ լեզուների, բաժինների, ֆայլերի և private ձևի հղումները աշխատում են
  test_web.py         կայքը՝ security header-ներ, ոչ մի script, գաղտնիության քաղաքականությունը նշում է բոլոր host-երը
  test_alias.py       ստուգում է, որ dota-netcheck package-ը մնում է դատարկ alias
  test_packaging.py   dependency-ները մնում են Qt-ի ստուգված տարբերակի վրա
  test_windows_build.py Windows build-ը՝ նրա երկու ծրագրերը, ինչ է դուրս թողնում, build խումբը
  test_msix.py        Microsoft Store-ի package-ը՝ նրա manifest-ը, capability-ները, logo-ները, license-ների տեքստերը և NOTICES.txt-ը
  test_store_listing.py Microsoft Store-ի listing-ը՝ Store-ի սահմանափակումներն ու կանոնները, նույն կառուցվածքը բոլոր լեզուներով,
                      և screenshot-ները, որոնք ցույց են տալիս ընթացիկ տեքստերը
  test_store_submit.py  release-ի ուղարկումը Store, կեղծ Store API-ով (առանց ցանցի)
  test_workflows.py   GitHub Actions-ի workflow-ները՝ ամրագրված տարբերակով action-ներ, ոչ մի secret script-ում
  test_icons.py       icon-ի ֆայլերը՝ նրանց չափերը, ձևաչափերը և գույնը
  test_i18n.py        թարգմանությունների որոնում, placeholder-ներ և fallback-ներ
  test_console.py     --help-ը և --version-ը, և թե երբ է terminal-ի ծրագիրը սպասում Enter-ի
  test_gui.py         պատուհանը՝ լեզուն փոխելու և խաղն ընտրելու կոճակները, օղակը, թվերը, ճանապարհը, դասավորությունը
                      (Qt-ի offscreen պլատֆորմով)
  test_claude_hooks.py hook-երը, որոնք ստուգում են AI agent-ի աշխատանքն այս repo-ում
  test_antigravity.py նույն hook-երը՝ այն տեսքով, որով Gemini-ն դրանք ստանում է Antigravity-ում
  test_claude_md.py   ստուգում է, որ CLAUDE.md-ն կարճ է և նույնն է, ինչ AGENTS.md-ն ու GEMINI.md-ն, իսկ կանոնների ֆայլերը՝ ճիշտ կազմված
alias/dota-netcheck/  dota-netcheck package-ը (հին անունը) միայն տեղադրում է wholagged-ը
packaging/icon/       app-ի icon-ը՝ wholagged.svg (աղբյուրը) և make_icons.py (ստեղծում է բոլոր չափերը)
packaging/windows/    Windows build-ը (PyInstaller)՝ wholagged.exe և wholagged-cli.exe մեկ թղթապանակում,
                      նրանց .ico ֆայլը և make_msix.py-ը, որը դրանք փաթեթավորում է Microsoft Store-ի համար
                      (msix/-ում՝ manifest-ը և logo-ները; licenses/-ում՝ license-ների տեքստերը, որոնք
                      ներառված են package-ում); install_test.ps1-ը տեղադրում է package-ը CI-ի մեքենայում և
                      գործարկում այն
packaging/store/      Microsoft Store-ի listing-ը՝ անգլերենով, հայերենով և ռուսերենով, ինչպես նաև
                      դրա screenshot-ները (make_screenshots.py), logo-ներն ու լայն նկարը (ստեղծվում են
                      make_icons.py-ով) և submit.py-ը, որն ամեն release ուղարկում է Store
web/                  կայքը Cloudflare-ում՝ գաղտնիության քաղաքականությունը երեք լեզվով
.claude/, .agents/    AI agent-ների կանոնները, skill-երը և hook-երը՝ մեկ ընդհանուր հավաքածու Claude Code-ի և Gemini-ի համար
```

Մշակման նշումներ (անգլերեն).

- ինչպես մասնակցել նախագծին՝ [CONTRIBUTING.md](CONTRIBUTING.md) և
  [Contributor License Agreement](CLA.md), որին համաձայնում ես ամեն pull request-ում.
- նախատեսված աշխատանքը՝ [TASKS.md](TASKS.md).
- փոփոխությունների պատմությունը՝ [CHANGELOG.md](CHANGELOG.md).
- մասնակիցների և AI agent-ների կանոնները՝ [CLAUDE.md](CLAUDE.md), մանրամասները՝ [`.claude/rules/`](.claude/rules/)-ում։
  [AGENTS.md](AGENTS.md)-ն և [GEMINI.md](GEMINI.md)-ն նույն տեքստն են՝ մյուս agent-ների համար։

## Հետագա պլաններ

Tool-ն անձնական օգտագործման համար անվճար է, և նրա ամբողջ կոդը, ներառյալ ապագա Pro տարբերակը, կմնա public։

Պլանավորված է.

- **Ֆոնային մոնիթորինգ (վճարովի Pro տարբերակ).** ամբողջ օրը գրանցել ping-ն ու packet loss-ը, ցույց տալ գրաֆիկներ
  և պատրաստել PDF report, որը կարող ես ուղարկել provider-ին որպես ապացույց։

### Թափանցիկություն

Ապագայում app-ը կարող է առաջարկել երրորդ կողմի ծառայություն, օրինակ՝ gaming route optimizer, և այդ առաջարկներից
մի քանիսը կարող են լինել affiliate հղումներ։ Եթե դա լինի, այդ առաջարկները.

- միշտ հստակ նշված կլինեն որպես առաջարկ և որպես affiliate հղում.
- կհայտնվեն միայն այն ժամանակ, երբ եզրակացությունը ցույց է տալիս provider-ի route-ը կամ անկայուն կապը, որտեղ նման ծառայությունն իսկապես կարող է օգնել.
- երբեք չեն հայտնվի, երբ խնդիրը Valve-ի կողմից է, քո Wi-Fi-ում կամ համակարգչում.
- երբեք չեն փոխի եզրակացությունը։ Եզրակացության տրամաբանությունը public է [`verdict.py`](src/wholagged/verdict.py)-ում, և ցանկացած մարդ կարող է դա ստուգել։

## Աջակցիր նախագծին

Եթե այս tool-ը queue-ում սպասելիս քեզ մի քիչ նյարդեր խնայեց, կարող ես աջակցել նրա զարգացմանը GitHub Sponsors-ով.

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor-%E2%9D%A4-EA4AAA?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/cholakhyanerik)

## Անվտանգություն

Եթե app-ում, դրա թողարկումներում կամ կայքում խոցելիություն ես գտել, խնդրում եմ, public issue մի՛ բացիր.

- [հայտնիր դրա մասին GitHub-ում՝ private հաղորդագրությամբ](https://github.com/cholakhyanerik/wholagged/security/advisories/new).
- [SECURITY.md](SECURITY.md)-ում (անգլերեն) գրված է, թե ինչ նշել հաղորդագրության մեջ և ինչ խոցելիությունների մասին հայտնել։

## Լիցենզիա

wholagged-ը **source-available** է և տարածվում է [PolyForm Noncommercial License 1.0.0](LICENSE)-ով։
Կոդը public է, բայց OSI-ի իմաստով open source չէ։

- ✅ **Ոչ commercial օգտագործումն անվճար է.** անձնական օգտագործում, խաղ, hobby նախագծեր և ուսում, ինչպես նաև
  բարեգործական կազմակերպությունների, դպրոցների և այլ ոչ commercial կազմակերպությունների կողմից օգտագործում։
  Կարող ես փոխել կոդը և տարածել այն, եթե այն մնում է ոչ commercial և տարածվում է license-ի հետ միասին։
- ❌ **Commercial օգտագործման համար պետք է հեղինակից առանձին license։** Սա ներառում է software-ը կամ դրա
  հիման վրա ստեղծված ցանկացած բան վաճառելը, այն որպես վճարովի ծառայություն առաջարկելը և business-ի ներսում
  օգտագործելը (օրինակ՝ computer club-ում կամ գրասենյակում)։
- 📦 **Windows-ի համար app-ը ներառում է մասեր՝ իրենց սեփական license-ներով.** Python (PSF License), ինչպես նաև
  Qt և Qt for Python (GNU LGPL v3)։ Դրանց license-ների տեքստերը տեղադրվում են app-ի հետ՝ `licenses` թղթապանակում,
  որտեղ կա նաև `NOTICES.txt`-ը, որը թվարկում է ամեն մասը՝ իր տարբերակով, license-ով և աղբյուրով, ինչպես նաև
  Qt-ի ներսում եղած երրորդ կողմի կոդը (օրինակ՝ zlib, PCRE2, FreeType և HarfBuzz)՝ յուրաքանչյուրն իր license-ով։

Commercial license-ի համար [բաց արա issue](https://github.com/cholakhyanerik/wholagged/issues) կամ կապվիր հեղինակի հետ GitHub-ում։

## Իրավական նշում

Dota 2, Counter-Strike 2, Deadlock և Steam անուններն ու trademark-երը պատկանում են Valve Corporation-ին։ Այս նախագիծը կապված չէ Valve-ի հետ և Valve-ի կողմից հաստատված չէ։

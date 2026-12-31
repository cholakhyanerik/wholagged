# Microsoft Store listing: Armenian (hy-am)

The listing for Partner Center → wholagged → Store listings → Armenian: each block is the text of the field its
heading names. A release that changes the app sends them itself (`store.yml`, job `submit`): every text that differs
from the Store's, the screenshots with their captions, and the Store logos from this folder: `PosterArt-1440x2160.png`
(poster art), `BoxArt-2160x2160.png` (1:1 box art) and `AppTileIcon-300.png` (1:1 app tile icon), which
`packaging/icon/make_icons.py` makes. Change a text or an image here, never in Partner Center: the next such release
would put this one back.

## Description

```text
Dota 2-ը կախվե՞լ է «Searching for Game Coordinator»-ի վրա։ Counter-Strike 2-ում կամ Deadlock-ում lag ես զգո՞ւմ, թե՞ խաղը չի միանում։ Ընտրիր քո խաղը, և wholagged-ը 10–20 վայրկյանում կպատասխանի մեկ հարցի. խնդիրը քո տնային ցանցի՞ց է, internet provider-ի՞ց, թե՞ Valve-ի սերվերներից։

Սեղմիր մեկ կոճակ, և յոթ ստուգումները կկատարվեն իրար հետևից.
• Տնային ցանց. ping, packet loss և jitter մինչև քո router-ը
• Internet կապ. internet ընդհանրապես կա՞
• DNS. քո համակարգիչը գտնո՞ւմ է Steam-ի հասցեները
• Steam Web API. Valve-ը պատասխանո՞ւմ է, և նորմա՞լ է պատասխանում
• Steam login սերվերներ. Steam client-ը կարո՞ղ է հասնել դրանց
• Խաղի Game Coordinator-ը. պատասխանո՞ւմ է, և քո տեղադրված Dota 2-ը կամ Deadlock-ը բավականաչափ նո՞ր է դրա համար (ստուգվում է անուղղակի՝ Valve-ի Web API-ի միջոցով. խաղի version-ը կարդացվում է Steam-ի ֆայլերից՝ քո համակարգչում, և ոչ մի տեղ չի ուղարկվում)
• Valve-ի խաղային ցանց. ping, packet loss և jitter մինչև ամենամոտ relay-ները, որոնք Valve-ը նշում է քո խաղի համար

Հետո հստակ եզրակացությունն ասում է, թե ում կողմից է խնդիրը (քո, provider-ի, Valve-ի, թե համակարգչի և Steam client-ի), և առաջարկում է քայլեր, որոնք կարող ես փորձել. վերագործարկիր router-ը, փոխիր DNS-ը, Windows Firewall-ում թույլատրիր խաղը, փորձիր հեռախոսի hotspot-ով, ստուգիր խաղի ֆայլերը։

Պետք է զանգե՞ս provider-ին։ «Պատճենել report-ը» կոճակը բոլոր արդյունքները պատճենում է clipboard-ում որպես պարզ text, իսկ «Պահպանել report-ը» կոճակը դրանք գրում է տեքստային ֆայլում, որը կարող ես անմիջապես ուղարկել provider-ի support-ին որպես ապացույց։

• Հայերեն, ռուսերեն և անգլերեն. լեզուն ընտրվում է ըստ քո Windows-ի լեզվի կարգավորումների, և այն կարող ես փոխել ցանկացած պահի
• Հիշում է քո ընտրած լեզուն և խաղը՝ միայն քո համակարգչում
• Admin իրավունք և account պետք չեն, կարգավորելու էլ ոչինչ չկա
• Գովազդ և analytics չկան. app-ը քո մասին ոչինչ ոչ մեկին չի ուղարկում և ստուգումների պատմություն չի պահում
• Ներառված է նաև terminal-ի տարբերակը. գրիր wholagged-cli

Անվճար է ոչ առևտրային օգտագործման համար։ Dota 2, Counter-Strike 2, Deadlock և Steam անուններն ու ապրանքային նշանները պատկանում են Valve Corporation-ին։ wholagged-ը կապված չէ Valve-ի հետ և Valve-ի կողմից հաստատված չէ։
```

## What's new in this version

```text
Նոր. app-ը հիշում է քո ընտրած լեզուն և խաղը ու բացվում է դրանցով։ Երկուսն էլ պահվում են միայն քո համակարգչում։
Նոր. «Պահպանել report-ը» կոճակը, որը «Պատճենել report-ը» կոճակի կողքին է, report-ը գրում է տեքստային ֆայլում։
Նոր. արագ ստեղներ։ Enter-ը սկսում է ստուգումը, Ctrl+Shift+C-ն պատճենում է report-ը։ Screen reader-ներն այժմ ամեն ստուգումը և ամեն թիվը կարդում են որպես մեկ տող։
Նոր. ստուգման ընթացքում պատուհանը ցույց է տալիս, թե քանի վայրկյան է անցել։
Նոր. պատուհանի վերևում հայտնվել է «Ծրագրի մասին» կոճակը. այնտեղ կտեսնես տարբերակը, լիցենզիան և app-ի open-source բաղադրիչները։
Նոր. terminal-ում կարող ես գրել wholagged-cli --help և --version։ Իսկ Win+R-ով գործարկելիս դրա պատուհանն այժմ փակվելուց առաջ սպասում է, որ սեղմես Enter։
```

## Short description

```text
Dota 2-ը կախվե՞լ է «Searching for Game Coordinator»-ի վրա, թե՞ CS2-ում կամ Deadlock-ում lag ես զգում։ 10–20 վայրկյանում wholagged-ը ստուգում է քո router-ը, internet-ը, Steam-ը և Valve-ի խաղային relay-ները, հետո ասում է, թե ում կողմից է խնդիրը և ինչ անել։
```

## Product features

One feature per line.

```text
Ստուգում է Dota 2-ի, Counter-Strike 2-ի և Deadlock-ի կապը. ընտրիր քո խաղը պատուհանի վերևում
Յոթ ցանցային ստուգում 10–20 վայրկյանում՝ քո router-ից մինչև Valve-ի խաղային relay-ները
Հստակ եզրակացություն. քո տնային ցանցը, provider-ը, Valve-ի սերվերները կամ համակարգիչը և Steam client-ը
Տարբերում է Wi-Fi-ի կամ router-ի խնդիրը provider-ի խնդրից, երբ քո router-ը պատասխանում է ping-ին
Ping, packet loss և jitter Valve-ի ամենամոտ խաղային relay-ներին
Գործնական քայլեր ամեն եզրակացության համար. router, DNS, firewall, հեռախոսի hotspot, խաղի ֆայլեր
«Պատճենել report-ը» և «Պահպանել report-ը». բոլոր արդյունքները որպես պարզ text՝ provider-ի support-ին ուղարկելու համար
Հայերեն, ռուսերեն և անգլերեն. լեզուն կարող ես փոխել ցանկացած պահի
Admin իրավունք և account պետք չեն, ոչ մի տվյալ չի հավաքվում
Կա նաև terminal-ի տարբերակ՝ wholagged-cli
```

## Screenshot captions

One caption per line, for the images in `screenshots/hy-am/` in file order (`<n>-<scenario>.png`), which
`packaging/store/make_screenshots.py` makes.

```text
Քո router-ը պատասխանում է արագ և առանց կորստի, իսկ փաթեթները կորչում են դրանից այն կողմ. խնդիրը provider-ի մոտ է, և ահա թե ինչ կարող ես փորձել
Packet loss կա արդեն մինչև router-ը, իսկ համակարգիչը միացած է Wi-Fi-ով. խնդիրը սկսվում է տանը, և առաջին քայլը cable-ով փորձելն է
Ըստ Valve-ի Web API-ի՝ Dota 2 Game Coordinator-ը չի պատասխանում. խնդիրը, ամենայն հավանականությամբ, Valve-ի կողմից է, ոչ թե քո կապում
Բոլոր ստուգումներն անցան հաջողությամբ. քո ցանցը կարգին է մինչև հենց Valve-ը։ Եթե Deadlock-ը դեռ չի միանում, նախ նայիր Steam Status կայքը, հետո ստուգիր համակարգիչը և Steam client-ը
```

## Search terms

One search term per line.

```text
ping test
lag
packet loss
բարձր պինգ
լագ
ինտերնետի ստուգում
ցանցի ստուգում
```

## Copyright and trademark info

```text
Copyright (c) 2026 Erik Cholakhyan. Dota 2, Counter-Strike 2, Deadlock և Steam անուններն ու ապրանքային նշանները Valve Corporation-ինն են։ wholagged-ը կապված չէ Valve-ի հետ և նրա կողմից հաստատված չէ։
```

## Additional license terms

```text
wholagged-ը տարածվում է PolyForm Noncommercial License 1.0.0 լիցենզիայով։ Կարող ես այն անվճար օգտագործել ցանկացած ոչ առևտրային նպատակով. անձնական օգտագործում, խաղեր, հոբբի նախագծեր և ուսում, ինչպես նաև բարեգործական կազմակերպությունների, դպրոցների և այլ ոչ առևտրային կազմակերպությունների կողմից օգտագործում։ Առևտրային օգտագործման համար, օրինակ՝ բիզնեսի ներսում (այդ թվում՝ համակարգչային ակումբում կամ գրասենյակում), պետք է հեղինակից առանձին լիցենզիա։ Օրենքով թույլատրելի չափով wholagged-ը տրամադրվում է «ինչպես կա»՝ առանց որևէ երաշխիքի, և հեղինակը պատասխանատվություն չի կրում դրա օգտագործումից առաջացած որևէ վնասի համար։ Ծրագիրը ներառում է Python-ը՝ PSF License-ով, Qt-ն և Qt for Python-ը (PySide6)՝ GNU LGPL-ի 3-րդ տարբերակով, PyInstaller-ի գործարկման կոդը՝ GNU GPL-ի 2-րդ կամ ավելի նոր տարբերակով (իր Bootloader Exception-ով) և Apache License 2.0-ով, ինչպես նաև դրանց հետ եկող գրադարանները, օրինակ՝ OpenSSL-ը (Apache License 2.0)։ Այդ մասերից յուրաքանչյուրը պահպանում է իր սեփական լիցենզիան, իսկ դրանց լիցենզիաների տեքստերը տրամադրվում են ծրագրի հետ՝ դրա licenses թղթապանակում։
```

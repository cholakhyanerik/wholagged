# Microsoft Store listing: Armenian (hy-am)

The listing for Partner Center → wholagged → Store listings → Armenian. Paste each block, as it is, into the field
its heading names. A release sends "What's new in this version" and the screenshots with their captions itself
(`store.yml`, job `submit`); the other fields are pasted by hand when they change.
Under *Store logos*, upload `AppTileIcon-300.png` from this folder as the 1:1 app tile icon (`packaging/icon/make_icons.py`
makes it); box art and poster art are for games, so leave them empty.

## Description

```text
Dota 2-ը կախվե՞լ է «Searching for Game Coordinator»-ի վրա, թե՞ ամեն խաղում lag ես զգում։ wholagged-ը 10–20 վայրկյանում պատասխանում է մեկ հարցի. խնդիրը քո տնային ցանցի՞ց է, internet provider-ի՞ց, թե՞ Valve-ի սերվերներից։

Սեղմիր մեկ կոճակ, և յոթ ստուգումները կկատարվեն իրար հետևից.
• Տնային ցանց. ping, packet loss և jitter մինչև քո router-ը
• Internet կապ. internet ընդհանրապես կա՞
• DNS. քո համակարգիչը գտնո՞ւմ է Steam-ի հասցեները
• Steam Web API. Valve-ը պատասխանո՞ւմ է, և նորմա՞լ է պատասխանում
• Steam login սերվերներ. Steam client-ը կարո՞ղ է հասնել դրանց
• Dota 2 Game Coordinator. պատասխանո՞ւմ է, և քո տեղադրված Dota-ն բավականաչափ նո՞ր է դրա համար (ստուգվում է անուղղակի՝ Valve-ի Web API-ի միջոցով. Dota-ի version-ը կարդացվում է Steam-ի ֆայլերից՝ քո համակարգչում, և ոչ մի տեղ չի ուղարկվում)
• Valve-ի խաղային ցանց. ping, packet loss և jitter Valve-ի ամենամոտ խաղային relay-ներին

Հետո հստակ եզրակացությունն ասում է, թե ում կողմից է խնդիրը (քո, provider-ի, Valve-ի, թե համակարգչի և Steam client-ի), և առաջարկում է քայլեր, որոնք կարող ես փորձել. վերագործարկիր router-ը, փոխիր DNS-ը, Windows Firewall-ում թույլատրիր խաղը, փորձիր հեռախոսի hotspot-ով, ստուգիր խաղի ֆայլերը։

Պետք է զանգե՞ս provider-ին։ «Պատճենել report-ը» կոճակը բոլոր արդյունքները պատճենում է clipboard-ում որպես պարզ text, և դրանք անմիջապես կարող ես որպես ապացույց ուղարկել provider-ի support-ին։

• Հայերեն, ռուսերեն և անգլերեն. լեզուն ընտրվում է ըստ քո Windows-ի լեզվի կարգավորումների, և այն կարող ես փոխել ցանկացած պահի
• Admin իրավունք և account պետք չեն, կարգավորելու էլ ոչինչ չկա
• Գովազդ և analytics չկան. app-ը քո մասին ոչինչ ոչ մեկին չի ուղարկում և ստուգումների պատմություն չի պահում
• Ներառված է նաև terminal-ի տարբերակը. գրիր wholagged-cli

Անվճար է ոչ առևտրային օգտագործման համար։ Dota 2-ը և Steam-ը Valve Corporation-ի ապրանքային նշաններն են։ wholagged-ը կապված չէ Valve-ի հետ և Valve-ի կողմից հաստատված չէ։
```

## What's new in this version

```text
Նորություն. այժմ wholagged-ին կարող ես ասել, թե ինչ է ցույց տալիս քո Dota-ն։ «Սկսել ստուգումը» կոճակի վերևում ընտրիր "Searching…" / "Connecting…", "Connected…; logging in…" կամ «Lag խաղի ընթացքում» (պարտադիր չէ)։ Երբ բոլոր ստուգումներն անցնում են, եզրակացության բացատրությունը և առաջին քայլերը հարմարեցվում են այդ էկրանին. "Searching"-ի դեպքում՝ նախ Steam-ի online լինելը, "Logging in"-ի դեպքում՝ նախ Valve-ի status էջը, իսկ lag-ի դեպքում՝ նորից ստուգելը հենց lag-ի պահին։ Քո ընտրությունը մնում է պատուհանում. այն երբեք չի պահվում կամ ուղարկվում և երբեք չի փոխում այն, ինչ գտել են ստուգումները։
```

## Short description

```text
Dota 2-ը կախվե՞լ է «Searching for Game Coordinator»-ի վրա, թե՞ lag ես զգում։ 10–20 վայրկյանում wholagged-ը ստուգում է քո router-ը, internet-ը, Steam-ը և Valve-ի խաղային relay-ները, հետո ասում է, թե ում կողմից է խնդիրը և ինչ անել։
```

## Product features

One feature per line, each into its own box.

```text
Յոթ ցանցային ստուգում 10–20 վայրկյանում՝ քո router-ից մինչև Valve-ի խաղային relay-ները
Հստակ եզրակացություն. քո տնային ցանցը, provider-ը, Valve-ի սերվերները կամ համակարգիչը և Steam client-ը
Տարբերում է Wi-Fi-ի կամ router-ի խնդիրը provider-ի խնդրից, երբ քո router-ը պատասխանում է ping-ին
Ping, packet loss և jitter Valve-ի ամենամոտ խաղային relay-ներին
Գործնական քայլեր ամեն եզրակացության համար. router, DNS, firewall, հեռախոսի hotspot, խաղի ֆայլեր
«Պատճենել report-ը». բոլոր արդյունքները որպես պարզ text՝ provider-ի support-ին ուղարկելու համար
Հայերեն, ռուսերեն և անգլերեն. լեզուն կարող ես փոխել ցանկացած պահի
Admin իրավունք և account պետք չեն, ոչ մի տվյալ չի հավաքվում
Կա նաև terminal-ի տարբերակ՝ wholagged-cli
```

## Screenshot captions

One caption per line, for the images in `screenshots/hy-am/` in file order (`<n>-<scenario>.png`): upload each image and paste
its line into its caption box. `packaging/store/make_screenshots.py` makes the images.

```text
Քո router-ը պատասխանում է արագ և առանց կորստի, իսկ փաթեթները կորչում են դրանից այն կողմ. խնդիրը provider-ի մոտ է, և ահա թե ինչ կարող ես փորձել
Packet loss կա արդեն մինչև router-ը. խնդիրը սկսվում է տանը, և ամենից հաճախ պատճառը Wi-Fi-ն է, cable-ը կամ հենց router-ը
Ըստ Valve-ի Web API-ի՝ Dota 2 Game Coordinator-ը չի պատասխանում. խնդիրը, ամենայն հավանականությամբ, Valve-ի կողմից է, ոչ թե քո կապում
Բոլոր ստուգումներն անցան հաջողությամբ. քո ցանցը կարգին է մինչև հենց Valve-ը։ Եթե Dota-ն դեռ չի միանում Game Coordinator-ին, նախ նայիր Steam Status կայքը, հետո ստուգիր համակարգիչը և Steam client-ը
```

## Search terms

One search term per line, each into its own box.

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
Copyright (c) 2026 Erik Cholakhyan. Dota 2-ը և Steam-ը Valve Corporation-ի ապրանքային նշաններն են։ wholagged-ը կապված չէ Valve-ի հետ և Valve-ի կողմից հաստատված չէ։
```

## Additional license terms

```text
wholagged-ը տարածվում է PolyForm Noncommercial License 1.0.0 լիցենզիայով։ Կարող ես այն անվճար օգտագործել ցանկացած ոչ առևտրային նպատակով. անձնական օգտագործում, խաղեր, հոբբի նախագծեր և ուսում, ինչպես նաև բարեգործական կազմակերպությունների, դպրոցների և այլ ոչ առևտրային կազմակերպությունների կողմից օգտագործում։ Առևտրային օգտագործման համար, օրինակ՝ բիզնեսի ներսում (այդ թվում՝ համակարգչային ակումբում կամ գրասենյակում), պետք է հեղինակից առանձին լիցենզիա։ Օրենքով թույլատրելի չափով wholagged-ը տրամադրվում է «ինչպես կա»՝ առանց որևէ երաշխիքի, և հեղինակը պատասխանատվություն չի կրում դրա օգտագործումից առաջացած որևէ վնասի համար։ Ծրագիրը ներառում է Python-ը՝ PSF License-ով, Qt-ն և Qt for Python-ը (PySide6)՝ GNU LGPL-ի 3-րդ տարբերակով, PyInstaller-ի գործարկման կոդը՝ GNU GPL-ի 2-րդ կամ ավելի նոր տարբերակով (իր Bootloader Exception-ով) և Apache License 2.0-ով, ինչպես նաև դրանց հետ եկող գրադարանները, օրինակ՝ OpenSSL-ը (Apache License 2.0)։ Այդ մասերից յուրաքանչյուրը պահպանում է իր սեփական լիցենզիան, իսկ դրանց լիցենզիաների տեքստերը տրամադրվում են ծրագրի հետ՝ դրա licenses թղթապանակում։
```

# Microsoft Store listing: English (en-us)

The listing for Partner Center → wholagged → Store listings → English: each block is the text of the field its
heading names. A release that changes the app sends them itself (`store.yml`, job `submit`): every text that differs
from the Store's, the screenshots with their captions, and the Store logos from this folder: `PosterArt-1440x2160.png`
(poster art), `BoxArt-2160x2160.png` (1:1 box art) and `AppTileIcon-300.png` (1:1 app tile icon), which
`packaging/icon/make_icons.py` makes. Change a text or an image here, never in Partner Center: the next such release
would put this one back.

## Description

```text
Dota 2 stuck on "Searching for Game Coordinator"? Counter-Strike 2 or Deadlock lagging, or not connecting? Pick your game, and wholagged answers one question in 10 to 20 seconds: is the problem your home network, your internet provider, or Valve's servers?

Press one button, and seven checks run one after another:
• Home network: ping, packet loss and jitter to your router
• Internet connection: are you online at all?
• DNS: can your computer find Steam's addresses?
• Steam Web API: does Valve answer, and answer normally?
• Steam login servers: can the Steam client reach them?
• The game's Game Coordinator: is it answering, and is your installed Dota 2 or Deadlock new enough for it? (checked indirectly, through Valve's Web API; the game's version is read from Steam's files on your PC and never sent anywhere)
• Valve's game network: ping, packet loss and jitter to the nearest relays Valve lists for your game

Then a clear verdict tells you whose side the problem is on (yours, your provider's, Valve's, or your PC and the Steam client), with steps to try: restart the router, change your DNS, allow the game through Windows Firewall, test over a phone hotspot, verify the game files.

Need to call your provider? "Copy report" puts every result on your clipboard as plain text, and "Save report" writes it to a text file, ready to send to their support team as evidence.

• In Armenian, Russian and English: picked from your Windows language settings and switchable at any time
• Remembers the language and the game you picked, on your PC only
• No administrator rights, no account and nothing to set up
• No ads and no analytics: the app sends nothing about you to anyone and keeps no history of checks
• A terminal version comes with it: type wholagged-cli

Free for noncommercial use. Dota 2, Counter-Strike 2, Deadlock and Steam are names and trademarks of Valve Corporation. wholagged is not affiliated with or endorsed by Valve.
```

## What's new in this version

```text
New: the app remembers the language and the game you picked, and opens with them. Both are kept on your PC only.
New: "Save report" writes the report to a text file, next to "Copy report".
New: keyboard shortcuts. Enter starts the check, Ctrl+Shift+C copies the report. Screen readers now read each check and each number as one line.
New: while a check runs, the window shows how many seconds have passed.
New: "About" at the top of the window: the version, the license and the open-source parts inside.
New: in the terminal, wholagged-cli --help and --version. Started with Win+R, its window now waits for Enter before it closes.
```

## Short description

```text
Dota 2 stuck on "Searching for Game Coordinator", or CS2 or Deadlock lagging? In 10 to 20 seconds wholagged checks your router, your internet, Steam and Valve's game relays, then tells you whose side the problem is on and what to do about it.
```

## Product features

One feature per line.

```text
Checks Dota 2, Counter-Strike 2 and Deadlock: pick your game at the top of the window
Seven network checks in 10 to 20 seconds, from your router to Valve's game relays
A clear verdict: your home network, your provider, Valve's servers, or your PC and the Steam client
Tells a Wi-Fi or router problem apart from a provider problem, when your router answers ping
Ping, packet loss and jitter to Valve's nearest game relays
Practical steps for every verdict: router, DNS, firewall, phone hotspot, game files
"Copy report" and "Save report": every result as plain text, to send to your provider's support team
Armenian, Russian and English, switchable at any time
No administrator rights, no account, no data collected
A terminal version too: wholagged-cli
```

## Screenshot captions

One caption per line, for the images in `screenshots/en-us/` in file order (`<n>-<scenario>.png`), which
`packaging/store/make_screenshots.py` makes.

```text
Your router answers quickly and without loss, but packets get lost past it: the trouble is on the provider's side, and here is what to try
Packets get lost on the way to the router already, and the PC is on Wi-Fi: the trouble starts at home, and the first step is a cable test
Valve's Web API says Dota 2's Game Coordinator isn't answering: the problem is most likely on Valve's side, not in your connection
Every check passes: your network is fine all the way to Valve. If Deadlock still can't connect, check the Steam Status site first, then the PC and the Steam client
```

## Search terms

One search term per line.

```text
ping test
packet loss
high ping
lag
jitter
network diagnostics
internet connection test
```

## Copyright and trademark info

```text
Copyright (c) 2026 Erik Cholakhyan. Dota 2, Counter-Strike 2, Deadlock and Steam are names and trademarks of Valve Corporation; wholagged is not affiliated with or endorsed by Valve.
```

## Additional license terms

```text
wholagged is licensed under the PolyForm Noncommercial License 1.0.0. You may use it free of charge for any noncommercial purpose: personal use, gaming, hobby projects and study, and use by charities, schools and other noncommercial organizations. Commercial use, such as using it inside a business (for example a computer club or an office), needs a separate license from the author. As far as the law allows, it comes as is, without any warranty, and the author is not liable for any damages from its use. The app includes Python, under the PSF License; Qt and Qt for Python (PySide6), under the GNU LGPL version 3; PyInstaller's start-up code, under the GNU GPL version 2 or later with its Bootloader Exception and the Apache License 2.0; and the libraries those bring along, such as OpenSSL (Apache License 2.0). Each of those parts keeps its own license, and their license texts come with the app, in its licenses folder.
```

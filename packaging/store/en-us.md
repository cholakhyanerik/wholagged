# Microsoft Store listing: English (en-us)

The listing for Partner Center → wholagged → Store listings → English. Paste each block, as it is, into the field
its heading names. A release sends "What's new in this version" and the screenshots with their captions itself
(`store.yml`, job `submit`); the other fields are pasted by hand when they change.
Under *Store logos*, upload `AppTileIcon-300.png` from this folder as the 1:1 app tile icon (`packaging/icon/make_icons.py`
makes it); box art and poster art are for games, so leave them empty.

## Description

```text
Dota 2 stuck on "Searching for Game Coordinator", or lagging in every match? wholagged answers one question in 10 to 20 seconds: is the problem your home network, your internet provider, or Valve's servers?

Press one button, and seven checks run one after another:
• Home network: ping, packet loss and jitter to your router
• Internet connection: are you online at all?
• DNS: can your computer find Steam's addresses?
• Steam Web API: does Valve answer, and answer normally?
• Steam login servers: can the Steam client reach them?
• Dota 2 Game Coordinator: is it answering, and is your installed Dota new enough for it? (checked indirectly, through Valve's Web API; your Dota's version is read from Steam's files on your PC and never sent anywhere)
• Valve's game network: ping, packet loss and jitter to Valve's nearest game relays

Then a clear verdict tells you whose side the problem is on (yours, your provider's, Valve's, or your PC and the Steam client), with steps to try: restart the router, change your DNS, allow the game through Windows Firewall, test over a phone hotspot, verify the game files.

Need to call your provider? "Copy report" puts every result on your clipboard as plain text, ready to send to their support team as evidence.

• In Armenian, Russian and English: picked from your Windows language settings and switchable at any time
• No administrator rights, no account and nothing to set up
• No ads and no analytics: the app sends nothing about you to anyone and keeps no history of checks
• A terminal version comes with it: type wholagged-cli

Free for noncommercial use. Dota 2 and Steam are trademarks of Valve Corporation. wholagged is not affiliated with or endorsed by Valve.
```

## What's new in this version

```text
New: wholagged now tells you when your Dota is older than the version Valve's Game Coordinator accepts. The Game Coordinator refuses an old Dota, which then hangs on "Logging in" even though your network is fine. The Game Coordinator row turns yellow, and the verdict tells you to quit Steam completely and open it again, so that it updates Dota. For this, wholagged reads your Dota's version number from Steam's files on your PC. That version number is never sent anywhere, and the privacy policy says exactly what is read.
```

## Short description

```text
Dota 2 stuck on "Searching for Game Coordinator" or lagging? In 10 to 20 seconds wholagged checks your router, your internet, Steam and Valve's game relays, then tells you whose side the problem is on and what to do about it.
```

## Product features

One feature per line, each into its own box.

```text
Seven network checks in 10 to 20 seconds, from your router to Valve's game relays
A clear verdict: your home network, your provider, Valve's servers, or your PC and the Steam client
Tells a Wi-Fi or router problem apart from a provider problem, when your router answers ping
Ping, packet loss and jitter to Valve's nearest game relays
Practical steps for every verdict: router, DNS, firewall, phone hotspot, game files
"Copy report": every result as plain text, to send to your provider's support team
Armenian, Russian and English, switchable at any time
No administrator rights, no account, no data collected
A terminal version too: wholagged-cli
```

## Screenshot captions

One caption per line, for the images in `screenshots/en-us/` in file order (`<n>-<scenario>.png`): upload each image and paste
its line into its caption box. `packaging/store/make_screenshots.py` makes the images.

```text
Your router answers quickly and without loss, but packets get lost past it: the trouble is on the provider's side, and here is what to try
Packets get lost on the way to the router already: the trouble starts at home, most often with Wi-Fi, the cable or the router itself
Valve's Web API says Dota 2's Game Coordinator isn't answering: the problem is most likely on Valve's side, not in your connection
Every check passes: your network is fine all the way to Valve. If Dota still hangs on the Game Coordinator, check the Steam Status site first, then the PC and the Steam client
```

## Search terms

One search term per line, each into its own box.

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
Copyright (c) 2026 Erik Cholakhyan. Dota 2 and Steam are trademarks of Valve Corporation; wholagged is not affiliated with or endorsed by Valve.
```

## Additional license terms

```text
wholagged is licensed under the PolyForm Noncommercial License 1.0.0. You may use it free of charge for any noncommercial purpose: personal use, gaming, hobby projects and study, and use by charities, schools and other noncommercial organizations. Commercial use, such as using it inside a business (for example a computer club or an office), needs a separate license from the author. As far as the law allows, it comes as is, without any warranty, and the author is not liable for any damages from its use. The app includes Python, under the PSF License; Qt and Qt for Python (PySide6), under the GNU LGPL version 3; PyInstaller's start-up code, under the GNU GPL version 2 or later with its Bootloader Exception and the Apache License 2.0; and the libraries those bring along, such as OpenSSL (Apache License 2.0). Each of those parts keeps its own license, and their license texts come with the app, in its licenses folder.
```

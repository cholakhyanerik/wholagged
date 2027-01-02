---
paths:
  - "packaging/store/**"
  - "tests/test_store_listing.py"
  - "tests/test_store_submit.py"
trigger: model_decision
description: "The Microsoft Store: the listing's fields and limits, how a release reaches the Store, Partner Center, screenshots. Read before changing packaging/store/ or releasing a change of the app."
---

# The Microsoft Store: listing, updates, screenshots (`packaging/store/`)

## Store listing (WL-119)
- `packaging/store/<language>.md`: what Partner Center's *Store listings* page takes, one file per
  `<Resource Language>` of the manifest (Partner Center asks for exactly those). `en-us.md` is the source;
  `hy-am.md` and `ru-ru.md` mirror it (the `translator` subagent).
- Each `## Field` heading names a Partner Center field; its one ```` ```text ```` block goes there as it is, sent by
  `submit.py` (Store updates, below). Headings and notes stay English, like Partner Center's own labels.
- Plain text: no URL (Partner Center's rule for the description), HTML or Markdown in a block. The privacy
  policy's URL goes into *Properties* (WL-117), never into the listing.
- Store policy 10.1.3: at most 7 search terms, relevant, no price and no other product's title, so never
  Dota 2, Steam or Valve there (the description may name them, with the trademark line).
- Limits: description 10,000; short description 270 (the field takes 1,000, some views cut at 270); 20 features
  of 200 (the Store adds the bullets); search terms 30 characters, 21 words in all (the older docs' stricter
  reading); copyright 200; "What's new in this version" 1,500; license terms 10,000. `submit.py` has Partner Center's
  own limits (`TEXTS`, `LISTS`: short description 1,000, search terms 40). It stops before any call when a text is over
  its limit, a field is missing, empty or in the file twice, or a text holds a control or invisible character (bidi,
  zero-width, soft hyphen; `UNSEEN`), since nobody sees these texts in Partner Center any more. Only the test counts the
  21 words.
- Keep it true: the description repeats the privacy policy (no ads, no analytics, nothing sent about you) and
  the LICENSE (noncommercial). Change them together.
- The license terms are the only license a Store customer sees: the PolyForm grant, LICENSE's "as is" clause,
  and what the Windows build bundles under its own license (Python: PSF; Qt and PySide6: LGPL v3; PyInstaller's
  start-up code: GPL v2+ with the Bootloader Exception and Apache 2.0; the libraries they bring, such as OpenSSL:
  Apache 2.0), and that their texts come in the app's `licenses` folder. A new part in `make_msix.py`'s
  `COMPONENTS` under another license is named there too (`test_store_listing.py` lists the names).
- Name a limitation where a claim depends on it: the Game Coordinator line says "checked indirectly", the
  Wi-Fi-or-provider feature says "when your router answers ping" (Store policy 10.1).
- `tests/test_store_listing.py` checks the fields and their order, the limits, the layout across languages, a
  description bullet per check in `CHECKS`, `APP_NAME`, the alias and `gui.copy_report`'s label, and the legal
  lines against `LICENSE`. A new check, a renamed button or a new UI language updates the listings too.
- The Store's logos and its hero art are four PNGs in `packaging/store/` from `make_icons.py` (App icon, `packaging.md`). `submit.py` sends
  them in every listing with each release that changes the app (`LOGOS`: file name → the API's `imageType`; WL-131), so
  nothing under *Store logos → Store display images* is uploaded by hand.
  - `AppTileIcon-300.png` (`Icon`): shown in place of the package's `StoreLogo`, so it fills the image the same way
    (share 1.0, transparent around the plate).
  - `PosterArt-1440x2160.png` (`StoreLogo9x16`; 2:3 in truth) and `BoxArt-2160x2160.png` (`StoreLogoSquare`): Partner
    Center calls the poster the main logo on Windows 10/11 and the box art its fallback; Microsoft Learn says both
    are for games. The icon on the window's background, no text. The Store may lay text over the bottom third, so
    the "w" ends above it.
  - `HeroArt-3840x2160.png` (`PromotionalArt16x9`, WL-174): the "16:9 Super hero art", at the top of the Store's page and in its
    promotions; no trailer needed. 1920 × 1080 or 3840 × 2160, PNG, no title or other text; the sides may be cut off and the
    bottom third get a gradient, so the icon stands in the middle and the "w" ends above it.
  - Microsoft Learn (2026-12-24): PNG up to 50 MB, nothing on transparency or margins. Logos have no `description`
    (Microsoft's StoreBroker sends none).
  - A new logo or promotional image: its file from `make_icons.py`, and a line in `LOGOS` with its `imageType`; an
    image of a kind that isn't there stays in the Store as it is.

## Partner Center as it is (WL-117, 2026-12-13)
- The listing's field names differ from Microsoft Learn: search terms are *Additional information → Keywords*
  (7, 40 characters each, 21 words in all; the 30 in `test_store_listing.py` stays the stricter reading);
  *Copyright and trademark info*, *Additional license terms* and *Developed by* (left empty: the publisher name
  shows) sit there too. *Short description* is under *Supplemental fields*.
- Keywords: type one, press Enter. Text left in the box is added again on save (an 8th keyword stops the
  listing with "You cannot add more than 7 keywords"); read the field's `value`, not the chips, which can show
  each keyword twice.
- Screenshots: each image gets its caption in a small editor (*Add image caption*, 200 characters). Uploading
  onto an existing image replaces it and keeps its caption; new ones go into the empty `+` tile, in order.
- An update (WL-144): *Start update* makes a draft with everything from the last submission. Packages: upload the new
  `.msix`; the old one is struck out and goes on *Save*, and the `runFullTrust` warning is expected. Then each
  listing: the texts that changed ("What's new in this version": 1,500 characters), the four images, the logos if
  they changed (*Store logos*), *Save*. Before
  *Submit for certification* the overview says Updated for Packages and Store listings, Complete for Age ratings and
  Unchanged for the rest.
- *Submission options*: the runFullTrust justification takes at most **500 characters** (the current text: DECISIONS
  2026-12-28, WL-156). It names what the app reads on the PC: a new kind of file changes it too, like the privacy policy.
  - The field (*Restricted capabilities*) is there only when a package was uploaded in this same draft; a draft that
    carries the old package hides it, and *Save* on *Packages* doesn't bring it back. So it goes with an `.msix` newer
    than the Store's: the last release's `msix` artifact (kept 3 days), *Packages* → upload → *Save* → *Submission options*.
  - The overview keeps saying Unchanged for Submission options after the text is saved: reload the page and read it back.
- *Notes for certification* moved to *Supplemental info → Additional Testing Information* (6,000).
- *Properties*: the privacy URL field appears only after "Yes, my product uses personal information"; support
  info has Website and Support contact info (URLs), plus a phone and address that stay empty.
- *Pricing*: base price is a currency (USD - United States) and a retail price of 0, which is Free.
- *Age ratings*: the IARC questionnaire for "All Other App Types" is ten Yes/No questions; all No gives 3+,
  Everyone, PEGI 3, USK 0. Saving needs the owner's tick on the IARC Terms of Use (an agreement in their name,
  which the session leaves to them).
- The session drove a separate Edge profile over CDP (`--remote-debugging-port`, Playwright `connect_over_cdp`);
  the owner only logged in. The profile folder is deleted afterwards.
- Store updates (WL-134): every published release's `store.yml` sends its package to the Store itself (job `submit`,
  `packaging/store/submit.py`, `.claude/rules/ci.md`): a new submission from the last published one, this release's
  MSIX in place of the old, and in each listing the screenshots with their captions, the logos and every text of
  `packaging/store/<language>.md` that differs from the Store's (WL-151); then it commits and follows it until
  certification starts. Still by hand: *Properties*, *Pricing*, and *Submission options* (the API has no
  field for the runFullTrust justification, checked 2026-12-23).
  - The texts go under their names in the API's "Base listing resource" (Microsoft Learn; `TEXTS`, `LISTS`): Description
    `description`, What's new `releaseNotes`, Short description `shortDescription`, Copyright and trademark info
    `copyrightAndTrademarkInfo`, Additional license terms `licenseTerms`; Product features `features` and Search terms
    `keywords` are arrays, an item per line. A new `## Field` in the files needs its name there (a test says so).
  - The files win: a text changed in Partner Center goes back to the file's with the next app release.
  - A new listing language is added in Partner Center first: a submission without it stops the job ("the submission has no
    … listing").
  - The job's log names what it sends: "New listing texts: en-us (description, releaseNotes), …". Texts are compared
    line by line, without line ends and trailing blanks. Captions and images aren't compared: they go out with every
    submission.
  - A text named with every release is one the Store hands back altered (harmless, the same text goes out again) or one
    the API ignores: look at the public page once, and if it still shows the old text, that field needs another way.
  - What the Store shows now can be read without a login, in the public catalogue's answer (the `displaycatalog` address
    below, one `languages=` at a time): `LocalizedProperties[0]` holds `ProductDescription` and `ShortDescription`, the
    other texts are elsewhere in it. Its line ends are bare LF (2026-12-23).
  - A docs-only release sends no text either; its notice names those that wait ("Listing texts that wait for the next
    release that changes the app: …"). A text that can't wait (a claim that became wrong) needs a new "What's new" too,
    which sends the release to the Store.
  - Before a release that changes the app, update each listing's `## What's new in this version` (the translator
    subagent; 1,500 characters; it is what Store players read). That text decides: when the English one is what
    the Store already shows, the release changes nothing for Store players (docs, tooling) and the job sends nothing.
    A release that changes the app without a new text doesn't reach the Store: the job's notice says so, and only a
    new patch release with the text fixes it (the job runs the tag's files). The same while the last app release is
    still in certification: a pending submission whose English text is ours means "docs only, skip".
  - Skipped too when the Store already offers this or a newer version, or a pending submission holds it. Another
    pending submission (one started in Partner Center) stops the job: finish or delete it, then re-run the job.
    A submission the job made and couldn't commit is deleted.
  - The same stop meets a release made while the last app release is still in certification (a few hours at least,
    up to days): the job fails with "a submission is already in progress", and the repo is fine. Wait until the Store
    offers the earlier version (`displaycatalog.mp.microsoft.com/v7.0/products/9PLC0R4HZM6S?market=US&languages=en-us`,
    `PackageFullName`), then re-run the failed job while the `msix` artifact lasts (`retention-days: 3`); after that
    only a new patch release sends it. Two app releases within a day are best made one: the later one then reaches
    the Store by itself.
  - 1.0.0 was certified within minutes (2027-01-02). `winget upgrade` finds the new version on a PC only later; `winget install --id
    9PLC0R4HZM6S -s msstore --force` updates at once and keeps the app's settings (WL-174).
  - Partner Center doesn't show an API submission's changes before it is committed, and one edited in Partner
    Center can no longer be committed through the API: never touch a pending submission by hand.
  - The Store API's app is the Store ID; its token comes from Entra ID (memory and DECISIONS 2026-12-20 hold the
    setup: tenant "Default Directory", app "wholagged GitHub Store release" with the Developer role, federated
    credential for environment `store-submit`). If the API ever refuses Developer, Partner Center's docs ask for
    Manager: raise it there, then re-run the job.
  - Fallback by hand (WL-144's way above) only when the job can't run; it would block the next job until certified.

## Store screenshots (WL-120)
- `packaging/store/make_screenshots.py` (Windows only) writes `screenshots/<listing language>/<n>-<scenario>.png`:
  the real `MainWindow` after a FakeNet run (`SCENARIOS`: provider, home network, Valve, all fine; each with its game, so
  that every game is chosen in one image at least), drawn on Qt's offscreen platform. Run it after any visible change to the window or the verdict texts, and commit what it
  writes; the same code gives the same bytes, so a run without a change leaves git clean.
- `QT_SCALE_FACTOR=2` gives 2400 × 1720 from the 1200 × 860 window: Partner Center wants 1366 × 768 or larger.
  `QT_QPA_FONTDIR` points at Windows' fonts (offscreen has none), and `gui.style_app()` gives the app's own font
  and style sheet, the same call as `run_gui()`: without it the window is Qt's grey default. Qt variables from the
  shell that change the look (`QT_OVERRIDES`: style, DPI, scaling) are removed first, so the bytes stay the same.
- The images may carry image chunks only (IHDR, pHYs, IDAT, IEND): a text or EXIF chunk could put a path or a
  machine name into the public repo, and the guard reads diffs as text (`test_store_listing.py`).
- The verdict card stands beside the checks, its answer in the top two thirds the Store asks for. Nothing is drawn
  over the window: the Store forbids added logos and marketing text. `_shot()` hides the version beside the name, so a
  version bump alone doesn't need new screenshots.
- The `## Screenshot captions` field of each listing has one line per image, in file order (200 characters each).
  A new scenario needs its line in all three listings. `test_store_listing.py` loads the script without Qt (it
  imports `gui` inside its functions), and checks the folders, names, PNG sizes and captions.
- Stale images (WL-130): next to each PNG the script writes `<n>-<scenario>.txt`, the window's texts one per line
  (`_texts()`: top bar, hero with the ring's texts, tiles, route, every row with its open details, verdict, buttons;
  never the version).
  `test_the_screenshots_show_the_current_texts` makes them again without Qt (`window_texts()`) and says "run
  make_screenshots.py" when a verdict, advice, summary, label or FakeNet result changed. So a text change in
  `locales/` usually means running the script (Windows) in the same task; the PNGs of untouched scenarios stay
  byte-identical.
  - `_texts()` mirrors `gui.py` by hand, so it is compared with the real window's visible labels and buttons
    (`_widget_texts()`, with what the ring and the route paint: their `texts()`) by `_shot()`,
    which stops with "update _texts()", and by `test_gui.py` for every language and scenario (Windows), so a
    changed label in `gui.py` fails a test too. A new label in the window needs its line there. It lists
    scrolled-out widgets too (the last checks): their change asks for a run that leaves the PNGs as they were.
  - Never edit a `.txt` by hand to make the test pass: the PNG beside it would keep the old text.
  - Files of a removed scenario are deleted only after all of a listing's shots worked, so a stopped run leaves
    the old ones in place.
  - The run pins `sys.platform` to `win32` (`_run()`): the Store's screenshots are the Windows app, and the test
    runs on the Linux runner too. Per-platform advice reads `sys.platform` when it is made, so the pin holds. A
    module first imported inside the run that reads the platform at import would stay set up for Windows in that
    test process: import such modules at the top.
  - The `.txt` files are written with LF; git checks them out with CRLF on Windows (`core.autocrlf`), so the test
    reads them with universal line ends.

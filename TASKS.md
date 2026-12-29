# TASKS

The board for **wholagged**, kept like epics in Jira/Trello. It is updated and improved in every session
([CLAUDE.md](CLAUDE.md) rule 5): a finished epic is deleted (its history goes to [CHANGELOG.md](CHANGELOG.md)), and the order
of **To Do** is the priority order.

**An epic is one large, complete part of the project**, never a small chore:
- it holds everything that belongs to it: the goal, what to do, and when it is done;
- it is sized to be finished completely in one session. A session takes one epic and does all of it, never half;
- small new work joins the epic it belongs to. A new epic is added only for a new part of the project;
- bugs are never filed here: they are fixed in the session that finds them.

**Format:** `### WL-<id> · <title>`, then `priority · area · depends on · replaces` (the ids of the old small cards, which
DECISIONS.md and CHANGELOG.md still name), then **Goal**, **To do** and **Done when**.
Priority: `P1` 1.0 can't ship without it, `P2` should be in 1.0, `P3` nice to have.

## Milestone v1.0: wholagged 1.0 on the Microsoft Store

Definition of done:
- the app, the package and the command are called **wholagged**;
- the UI, the verdicts and the report are available in **Armenian, Russian and English**, picked from
  the OS and switchable;
- it tells a **Wi-Fi / router** problem apart from a **provider** problem (gateway ping);
- it covers **Dota 2, CS2 and Deadlock**;
- it runs on Windows 10/11, and on macOS/Linux with native ping and per-platform advice;
- CI runs on every code push (cheaply) and is green on Windows and Linux;
- it is published on the **Microsoft Store** with an AM/RU/EN listing and a privacy policy page.

---

## In Progress

_Nothing in progress._

---

## To Do

### WL-168 · CS2 and Deadlock next to Dota 2
`P1` · games, window, terminal · depends on: — · replaces WL-60, WL-61, WL-62, WL-63

**Goal.** A player of any of the three games picks theirs and gets a check, a verdict and advice about that game.

**To do**
- [ ] a `Game` record (name, appid 570 / 730 / 1422450, relay list and GC addresses); Dota 2 stays the default
- [ ] the relay list of the chosen game (`GetSDRConfig?appid=…`); the GC check, the installed-version hint and "What does
      Dota show?" are SKIP or hidden for a game without a public GC endpoint, and blame nobody
- [ ] a game selector in the window where the `DOTA 2` pill is now, and `--game dota2|cs2|deadlock` in the terminal
- [ ] verdict and advice texts per game in three languages: game files, process names, launch options, regions
- [ ] the report says which game was checked, with the old layout kept

**Done when**
- [ ] scenarios for each game pass offline; one live run per game gives sensible relays
- [ ] the READMEs, the Store listing (description, features, screenshots) and the privacy policy name the three games

### WL-169 · macOS and Linux as good as Windows
`P1` · platforms · depends on: — · replaces WL-40, WL-41, WL-42, WL-43, WL-107

**Goal.** A player on macOS or Linux gets the same measurements and advice that fits their system.

**To do**
- [ ] native unprivileged ICMP (`SOCK_DGRAM` + `IPPROTO_ICMP`) with a timeout, instead of the `ping` command and its
      output; the command stays as the fallback where the OS refuses (Linux `net.ipv4.ping_group_range`)
- [ ] unit tests for the echo packet: build, checksum, parse, replies of someone else's ping
- [ ] firewall, DNS-flush, hosts-file, adapter and process-name advice in macOS and Linux variants, chosen from `sys.platform` (the
      Store screenshots pin it to `win32`, `make_screenshots._run()`)
- [ ] macOS: the language from the system settings (`AppleLanguages`) when no `LANG` names one (an app started from Finder)

**Done when**
- [ ] tests for every platform's advice and language; the macOS and Linux CI jobs are green
- [ ] the README's platform table is updated, and the known issues about `ping` and Windows-only advice are gone

### WL-170 · The home network named exactly
`P2` · checks, verdict · depends on: — · replaces WL-54, WL-95, WL-109, WL-110, WL-111

**Goal.** The verdict says "your Wi-Fi", "your cable or router", "your dial-up connection" or "your VPN" where today it has
to list them all.

**To do**
- [ ] `data["wifi"]` from the default route's interface (Windows: `interface_type(luid) == 71`; Linux:
      `/sys/class/net/<if>/wireless`; macOS where possible): the `home_network` verdict names the Wi-Fi, and its advice
      starts with the cable test
- [ ] `data["dial_up"]` when the winning default route is a dial-up link: no internet + `dial_up` is "the dial-up connection
      or the provider behind it", and a true "no route" is "not connected"
- [ ] a full-tunnel VPN on a TAP adapter (type 6) isn't taken for the router: `GetIfEntry2`, `HardwareInterface` false and
      not Hyper-V's vEthernet
- [ ] Windows ping: one ICMP handle per thread instead of one per ping, and a loopback test of the real `IcmpSendEcho` on
      the Windows runner (a reply, a timeout, an unreachable address); a fake reply buffer if the runner blocks loopback ICMP

**Done when**
- [ ] sample routing tables for each case on all three systems; nothing raises, and old flags are unchanged
- [ ] the README's verdict rules and the TAP known issue are updated in three languages

### WL-171 · The window and the terminal finished for 1.0
`P2` · window, terminal · depends on: — · replaces WL-33, WL-70, WL-71, WL-72, WL-74, WL-75, WL-86, WL-108, WL-112, WL-113

**Goal.** Everything a player expects from a finished program is there, and nothing in the window can get stuck.

**To do**
- [ ] the window remembers the chosen language (`QSettings`; `--lang` wins), and the privacy policy says it is stored on
      the computer only (three languages, new date, site deployed)
- [ ] keyboard: Enter starts or restarts the check, Ctrl+Shift+C copies the report, both named in tooltips; accessible names
      for the check rows and the number tiles
- [ ] elapsed seconds while checking; "Save report" to a text file
- [ ] About dialog: version, license, GitHub and Sponsors links, the bundled open-source parts and the `licenses/` folder
- [ ] a crash in `decide()` never leaves the window on "Running…": the rows stay, the main button works, the report is
      copied without a verdict
- [ ] terminal: `--help` / `-h` in the current language, `--version`, and `wholagged-cli.exe` started by a double click
      waits for Enter (never in a terminal or with redirected output)

**Done when**
- [ ] window tests cover each item in three languages; the Store screenshots are made again
- [ ] the READMEs list the options and shortcuts

### WL-172 · Fast and complete quality checks
`P2` · tests, CI · depends on: — · replaces WL-4, WL-90, WL-91, WL-92, WL-97, WL-162

**Goal.** Every check runs in seconds, on every system it should, and notices what is only checked by hand today.

**To do**
- [ ] `uv run pytest -q` runs in parallel by itself, here and on CI (measured 2026-12-29: 1:56 in one process, 29 s in
      eight, the same 5,504 tests); the Stop hook still stops at the first failure and shows it
- [ ] the window tests run on the Linux runner too (`libegl1`, `libxkbcommon0`; the budget in `ci.md`)
- [ ] a test that `README.hy.md` and `README.ru.md` keep the structure and the code blocks of `README.md`
- [ ] type checking with `ty` in CI and the Stop hook; a decision on `ruff format`, carried out
- [ ] Dependabot for GitHub Actions: monthly, one grouped PR; merging one updates `ALLOWED_ACTIONS` and the setting first

**Done when**
- [ ] CI is green on Windows, Linux and macOS, and each job is faster than before, measured
- [ ] `tests.md`, `ci.md` and the test-engineer's brief describe it

### WL-173 · The guard closes its known gaps
`P2` · tooling, security · depends on: — · replaces WL-114, WL-164, WL-165

**Goal.** Neither agent can run unreviewed npm code or damage Armenian and Russian text by accident.

**To do**
- [ ] block `npx` and `npm i|install|ci|add|update` without `--ignore-scripts`, nested in other shells too (the website's
      Wrangler runs with the owner's Cloudflare login)
- [ ] block PowerShell writes to a text file in the repo (`Set-Content`, `Add-Content`, `Out-File`, `Tee-Object`, their
      aliases, `[IO.File]::Write…`, `>`): 5.1 breaks non-ASCII text. Files outside the repo, `$null` and `2>&1` pass
- [ ] one live run in Antigravity in a scratch clone on the cheapest model, if `agy usage` shows quota to spare: the session
      check is seen, a force push is denied, an edit of AGENTS.md reaches the other two files, several `Edits` in one call
      are judged

**Done when**
- [ ] tests in both agents' formats; a replay of past commands shows no false block
- [ ] `claude-tooling.md` is updated, and "Not seen live yet" in `antigravity.md` names only what is still unseen

### WL-174 · The 1.0 release
`P1` · Store, docs · depends on: WL-168, WL-169 (the other epics if they are done by then) · replaces WL-94, WL-122, WL-143

**Goal.** wholagged 1.0 is on the Microsoft Store and PyPI, looks finished, and is ready for other people's contributions.

**To do**
- [ ] the app icon in the window's orange (gradient `#ff7a4d` → `#e5482f`) everywhere at once: `wholagged.svg`,
      `make_icons.py`, `test_icons.py`, the Store's logos
- [ ] a 16:9 hero image for the Store from the same icon, without text (`PromotionalArt16x9` in `submit.py`)
- [ ] CONTRIBUTING.md: the rules (uv, tests, languages) and a CLA, so commercial licenses can still be sold; a checkbox in
      the PR template
- [ ] every point of the milestone's definition of done above checked in the released app, not only in the tests

**Done when**
- [ ] 1.0.0 is on PyPI and certified in the Store, with new texts and screenshots in three languages

---

## Later (after v1.0)

Ideas that become epics when they are pulled into a milestone.

- **PRO · Background monitoring (paid).** Ping and loss to relays and the router all day, local storage,
  graphs, and a PDF report for the provider.
- **AFF · Recommendations.** Optional third-party suggestion, only for provider-route or packet-loss
  verdicts, clearly marked as a recommendation and an affiliate link, with tests proving it never changes
  the verdict (README → Transparency).
- **IPv6** checks next to IPv4.
- **Cancel** button for a running check.
- **Custom domain** for the website (Cloudflare Registrar), when the owner decides to buy one: point the
  site at it, redirect the `workers.dev` address there, update the privacy-policy links in the READMEs and
  the Store listing, and revisit HSTS `preload`.

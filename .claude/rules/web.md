---
paths:
  - "web/**"
  - "tests/test_web.py"
trigger: model_decision
description: "The website on Cloudflare: hosting, deploy, security headers, pages, keeping the privacy policy true. Read before changing web/ or tests/test_web.py, or anything the privacy policy speaks about."
---

# The website (`web/`)

## Hosting (rule 16)
- One Cloudflare Worker, `wholagged`, with static assets only: `web/wrangler.json` has no `main`, so
  Cloudflare serves `web/public/` as it is and `web/public/_headers` applies to every response. A page that
  ever needs code gets a Worker script; its responses then need the headers set in the script.
- URL: `https://wholagged.cholakhyanerik.workers.dev` (no custom domain yet). The privacy policy is `/privacy/`
  (English, the one the Store listing names), `/hy/privacy/` and `/ru/privacy/`; `_redirects` sends `/`, `/hy`
  and `/ru` there (302). Version preview URLs are off (`preview_urls`).
- The privacy policy is the whole site, by the owner's decision (2026-12-16): no page that presents the app or
  points to where to get it, and no card for one. The READMEs and the Store listing do that.
- `send_metrics: false`: Wrangler sends no usage telemetry from this project; `observability` off: no
  request logs (the policy says the site keeps nothing). `test_web.py` asserts both.
- Keep Cloudflare's Bot Fight Mode, challenges and Web Analytics off for this site: they add cookies or a
  script, and the privacy policy says the page has neither.

## Wrangler
- The only tool, pinned exactly in `web/package.json` + `package-lock.json` (`test_web.py` checks the pin and
  that every locked package comes from registry.npmjs.org with a sha512 hash).
- `cf` (Cloudflare's newer CLI) keeps its own login and can't sign in unattended; Wrangler uses the owner's
  saved login and refreshes it by itself. Don't mix the two in this project.
- A new computer (README, "Clean computer"): Node, the install below, then once, from `web/`,
  `node node_modules/wrangler/bin/wrangler.js login`: a browser opens, and the owner signs in to Cloudflare. `deploy --dry-run` works
  without the login. PowerShell runs no scripts on a new Windows, and `npm` is one there (`npm.ps1`): type `npm.cmd`.
- Install exactly the lock, without install scripts (a static deploy needs none):
  `npm ci --ignore-scripts --prefix web`. The Node it needs (Wrangler's `engines`) is in README's "Clean computer", which
  `test_docs.py` compares with the lock.
- Deploy after every change to `web/` (finish-task), from `web/`:
  `node node_modules/wrangler/bin/wrangler.js deploy`, then check the live headers with
  `curl -sI https://wholagged.cholakhyanerik.workers.dev/privacy/`. CI never deploys: no Cloudflare token lives
  in GitHub (rule 11).
  - Never `npx wrangler`, not even `--no-install`: npx falls back to a global, cached or `C:\node_modules`
    Wrangler, which would run with the owner's login. The path above runs only the locked file. The guard blocks `npx`, and an
    npm install without `--ignore-scripts` (WL-173, `claude-tooling.md`).
  - Wrangler prints the owner's login email: never copy deploy output into the repo, an issue or a commit.
    Its account cache in `web/node_modules/.cache/` holds private details too (ignored; never `git add -f`).
- Update (`update-deps`; the SessionStart hook reports a newer Wrangler): in `web/`,
  `npm install --save-dev --save-exact --ignore-scripts wrangler@<version>`, then `npm audit` and
  `npm audit signatures`.
- `overrides` in `package.json` holds a fixed release of something Wrangler brings with a known vulnerability, pinned
  exactly: `ws` 8.23.4 since 2026-12-31 (Wrangler 4.177.0's miniflare pins 8.23.1). When a Wrangler update brings that
  version or a newer one by itself, drop the entry. Never `npm audit fix --force`: it goes back to Wrangler 3.
- Wrangler's warning about a missing `billing:write` OAuth scope is harmless for a deploy.

## Pages
- Plain HTML and `/style.css`, in the app's colours (`gui.py` tokens). No script, no inline `style`, no
  `<style>`, nothing loaded from another origin: the CSP is exactly `default-src 'none'` plus `'self'` styles
  and images. `test_web.py` checks the headers, that pages use only `ALLOWED_TAGS`, that outside links go
  only to `OUTSIDE_LINKS` (`_outside_link_allowed()`: the Store page exactly, the others or a page below them
  after a `/`, never a `\` or a dot segment, even percent-encoded: a browser resolves `wholagged/../../x` to
  another project), that site links lead to files and that every page has the favicon and stylesheet.
  A new tag or outside site is a reviewed change to those lists.
- Favicons are written by `packaging/icon/make_icons.py` (`favicon.svg` = the source, `favicon-32.png`);
  never edit them by hand.
- Three languages (rule 14): the English page is the source; `hy` and `ru` mirror it tag for tag
  (`test_translations_keep_the_english_structure`; the `translator` subagent). The language bar is
  English · Հայերեն · Русский on every page.
- Commands go only in code elements (`<pre>`, `<code>`, `<kbd>`, `<samp>`…), which go through the READMEs'
  reviewed list (`tests/test_docs.py`); prose isn't read, as in the READMEs.
- No owner's private details on any page (rule 9): contact goes through GitHub issues.
- The way to the app: each privacy page's footer links the Store page (`STORE` in `test_web.py`) first, then GitHub
  (`test_the_footer_links_the_store_first`). One Store URL in every language, without `?hl=`: the Store picks the
  listing language from the browser, and its website has no Armenian (it showed English for `hl=hy-am`).

## The privacy policy must stay true
- It names every host the app contacts (the constants in `checks.py`, the addresses in `games.py`, the URLs in `gui.py`), what the report
  holds (`report.py`), that nothing is sent, and the two choices the window keeps on the computer (`gui.md`, What the window
  remembers). A task that adds a network target, stores
  something, reads a new kind of file or setting (the Steam files for the game's version, WL-155; the language
  settings), adds an update check or sends any data updates the policy in all three languages, with a new
  date, in the same task and before the release.
- `test_the_privacy_policy_names_every_host_the_app_contacts` reads the hosts from the code (`checks.py`
  constants, every `*_url` of each `Game`, `gui.py`'s `*_URL` lines) and fails until each page names a new one.

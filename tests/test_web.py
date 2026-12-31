"""The website (WL-84): Cloudflare serves `web/public/` as it is (Workers static assets, `web/wrangler.json`).

Checked offline, without Wrangler: the security headers; that the pages run no script and load nothing from
elsewhere; that each language has the same page with the same structure; that every link inside the site leads
to a file; and that Wrangler, the one tool the site needs, is pinned and comes from the npm registry only.
The commands on the pages are checked with the READMEs' in `test_docs.py`.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from wholagged import checks
from wholagged.games import GAMES

ROOT = Path(__file__).parents[1]
WEB = ROOT / "web"
PUBLIC = WEB / "public"
PAGES = sorted(PUBLIC.rglob("*.html"))
PREFIXES = {"en": "/", "hy": "/hy/", "ru": "/ru/"}  # each language's URL prefix, in the language bar's order
PRIVACY = {lang: f"{prefix}privacy/" for lang, prefix in PREFIXES.items()}
# The only tags a page may use: plain text, links and the icon. Anything else (script, iframe, form, style,
# svg, meta refresh…) needs a reviewed change here first.
ALLOWED_TAGS = {
    "html", "head", "meta", "title", "link", "body", "header", "nav", "main", "footer",
    "h1", "h2", "h3", "p", "ul", "ol", "li", "a", "img", "strong", "em", "span", "br", "code", "pre", "kbd",
}
# wholagged's page in the Microsoft Store (Store ID 9PLC0R4HZM6S): where Windows players get the app.
STORE = "https://apps.microsoft.com/detail/9PLC0R4HZM6S"
# Where a link may lead outside the site: the project on GitHub and Cloudflare's privacy policy (each with the
# pages below it), and the Store page exactly.
OUTSIDE_LINKS = ("https://github.com/cholakhyanerik/wholagged", "https://www.cloudflare.com/privacypolicy/", STORE)


def _outside_link_allowed(url: str) -> bool:
    """`url` is an OUTSIDE_LINKS entry, or a page below one that isn't the Store's.

    A bare prefix let `…/wholagged-fork` or `…/9PLC0R4HZM6SX` through, and a browser resolves dot segments
    (`wholagged/../../someone-else`, also written `%2e%2e` or with `\\`, which it reads as `/`) to another project.
    """
    decoded = unquote(url)
    if "\\" in decoded or {".", ".."} & set(urlsplit(decoded).path.split("/")):
        return False
    return url == STORE or any(url == link or url.startswith(link.rstrip("/") + "/") for link in OUTSIDE_LINKS[:2])


class Page(HTMLParser):
    """The start tags of a page, with their attributes, in order."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, {name: value or "" for name, value in attrs}))

    def find(self, tag: str, **attrs: str) -> list[dict[str, str]]:
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in attrs.items())]


def _page(path: Path) -> Page:
    return Page(path.read_text(encoding="utf-8"))


def _file(url: str) -> Path:
    """The file Cloudflare serves for a site path (`html_handling: auto-trailing-slash`)."""
    path = PUBLIC / url.lstrip("/")
    return path / "index.html" if url.endswith("/") else path


def _name(path: Path) -> str:
    return path.relative_to(PUBLIC).as_posix()


def _headers() -> dict[str, dict[str, str]]:
    """`_headers`: a path pattern at the line start, then its indented `Name: value` lines."""
    rules: dict[str, dict[str, str]] = {}
    current: dict[str, str] = {}
    for line in (PUBLIC / "_headers").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            if line[0].isspace():
                name, value = line.strip().split(":", 1)
                current[name.lower()] = value.strip()
            else:
                current = rules.setdefault(line.strip(), {})
    return rules


def test_the_site_has_its_pages():
    assert {_name(_file(url)) for url in PRIVACY.values()} | {"404.html"} <= {_name(page) for page in PAGES}


def test_every_response_gets_the_security_headers():
    headers = _headers()["/*"]
    parts = [part.split() for part in headers["content-security-policy"].split(";") if part.strip()]
    # Exactly these: anything else (script-src-elem, connect-src, object-src…) would open a door default-src shut.
    assert {part[0]: part[1:] for part in parts} == {
        "default-src": ["'none'"],  # no script-src: no script runs, not even an inline one
        "style-src": ["'self'"],
        "img-src": ["'self'"],
        "base-uri": ["'none'"],
        "form-action": ["'none'"],
        "frame-ancestors": ["'none'"],
    }
    assert int(re.search(r"max-age=(\d+)", headers["strict-transport-security"])[1]) >= 31_536_000
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["cross-origin-opener-policy"] == "same-origin"
    assert "camera=()" in headers["permissions-policy"]


@pytest.mark.parametrize("page", PAGES, ids=_name)
def test_pages_run_no_script_and_load_nothing_from_elsewhere(page):
    tags = _page(page).tags
    assert not {tag for tag, _ in tags} - ALLOWED_TAGS
    for tag, attrs in tags:
        # `http-equiv`: a meta refresh would send the reader elsewhere, and the CSP doesn't stop it.
        forbidden = {"style", "srcset", "srcdoc", "http-equiv"}
        assert not [name for name in attrs if name.startswith("on") or name in forbidden], tag
        for name, url in attrs.items():
            if not name.endswith(("src", "href")):  # also xlink:href, data-src…
                continue
            if tag == "a" and name == "href" and not url.startswith("/"):
                assert _outside_link_allowed(url), url
            else:  # what the browser loads by itself: the site's own files only
                assert url.startswith("/") and not url.startswith("//"), url


@pytest.mark.parametrize("url", [
    *OUTSIDE_LINKS,
    "https://github.com/cholakhyanerik/wholagged/issues",
    "https://github.com/cholakhyanerik/wholagged/commits/main/web/public",
])
def test_the_real_outside_links_are_allowed(url):
    assert _outside_link_allowed(url)


@pytest.mark.parametrize("url", [
    STORE + "X",  # another Store product
    STORE + "/../9XXXXXXXXXXX",
    STORE + "?hl=hy-am",  # one Store URL in every language (web.md)
    "https://github.com/cholakhyanerik/wholagged-fork",
    "https://github.com/cholakhyanerik/wholagged/../../someone-else/wholagged",
    "https://github.com/cholakhyanerik/wholagged/%2e%2e/%2E%2E/someone-else/wholagged",
    "https://github.com/cholakhyanerik/wholagged\\..\\..\\someone-else\\wholagged",
    "https://github.com/cholakhyanerik/wholagged/./../someone-else",
    "https://www.cloudflare.com/privacypolicy/../anything",
    "https://evil.example/https://github.com/cholakhyanerik/wholagged",
])
def test_outside_links_cannot_lead_elsewhere(url):
    assert not _outside_link_allowed(url)


@pytest.mark.parametrize("page", PAGES, ids=_name)
def test_every_page_has_its_head(page):
    html = _page(page)
    assert html.tags[0][0] == "html" and html.tags[0][1].get("lang") in PREFIXES
    assert html.find("meta", charset="utf-8")
    assert html.find("meta", name="viewport")
    assert html.find("title")
    assert html.find("link", rel="icon", href="/favicon.svg", type="image/svg+xml")
    assert html.find("link", rel="icon", href="/favicon-32.png", type="image/png")
    assert html.find("link", rel="stylesheet", href="/style.css")


@pytest.mark.parametrize("page", PAGES, ids=_name)
def test_links_inside_the_site_lead_to_a_file(page):
    urls = {attrs[name] for _, attrs in _page(page).tags for name in ("src", "href") if attrs.get(name, "").startswith("/")}
    assert urls
    missing = [url for url in urls if not _file(url).is_file()]
    assert not missing


@pytest.mark.parametrize("lang", PREFIXES)
def test_the_privacy_policy_is_in_every_language(lang):
    html = _page(_file(PRIVACY[lang]))
    assert html.tags[0][1]["lang"] == lang
    bar = [(attrs["hreflang"], attrs["href"], "aria-current" in attrs) for tag, attrs in html.tags if tag == "a" and "hreflang" in attrs]
    assert bar == [(other, PRIVACY[other], other == lang) for other in PREFIXES]


@pytest.mark.parametrize("lang", PREFIXES)
def test_the_footer_links_the_store_first(lang):
    """Windows players install from the Microsoft Store, so it is the first way to the app under each policy."""
    tags = _page(_file(PRIVACY[lang])).tags
    start = next(i for i, (tag, _) in enumerate(tags) if tag == "footer")
    assert next(attrs["href"] for tag, attrs in tags[start:] if tag == "a") == STORE


def _shape(page: Page) -> list[tuple[str, str]]:
    """The tags in order, with the link of each `<a>` that leaves the language's own pages."""
    return [(tag, attrs["href"] if tag == "a" and attrs.get("href", "").startswith("https://") else "") for tag, attrs in page.tags]


@pytest.mark.parametrize("lang", ["hy", "ru"])
def test_translations_keep_the_english_structure(lang):
    """The same sections, lists, emphasis and outside links as the English source, in the same order."""
    assert _shape(_page(_file(PRIVACY[lang]))) == _shape(_page(_file(PRIVACY["en"])))


def test_redirects_lead_to_pages():
    for line in (PUBLIC / "_redirects").read_text(encoding="utf-8").splitlines():
        source, target, status = line.split()
        assert source.startswith("/") and status == "302", line  # 302: the root may get a page of its own later
        assert _file(target).is_file(), line


def test_wrangler_serves_static_files_only():
    config = json.loads((WEB / "wrangler.json").read_text(encoding="utf-8"))
    assert "main" not in config  # no Worker script: `_headers` applies to every response
    assert config["assets"]["directory"] == "./public"
    assert config["assets"]["not_found_handling"] == "404-page"
    assert config["assets"]["html_handling"] == "auto-trailing-slash"  # what `_file()` assumes
    assert config["workers_dev"] is True and config["preview_urls"] is False
    # The privacy policy says the site keeps nothing: no request logs, no telemetry from Wrangler.
    assert config["observability"] == {"enabled": False} and config["send_metrics"] is False
    assert not {"vars", "kv_namespaces", "d1_databases", "r2_buckets", "services", "logpush", "tail_consumers"} & (
        config.keys()
    )


def test_wrangler_is_pinned_and_comes_from_npm_only():
    package = json.loads((WEB / "package.json").read_text(encoding="utf-8"))
    assert package["private"] is True and "dependencies" not in package
    assert set(package["devDependencies"]) == {"wrangler"}
    version = package["devDependencies"]["wrangler"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), "pin the exact version (`npm install --save-exact`)"
    lock = json.loads((WEB / "package-lock.json").read_text(encoding="utf-8"))
    assert lock["lockfileVersion"] >= 3
    assert lock["packages"]["node_modules/wrangler"]["version"] == version
    # A fixed release of something Wrangler brings, pinned exactly and really the one that is locked (web.md, Wrangler).
    for name, fixed in package.get("overrides", {}).items():
        assert re.fullmatch(r"\d+\.\d+\.\d+", fixed), name
        locked = {entry["version"] for path, entry in lock["packages"].items() if path.endswith(f"node_modules/{name}")}
        assert locked == {fixed}, name
    for name, entry in lock["packages"].items():
        if name:  # "" is the project itself
            assert entry["resolved"].startswith("https://registry.npmjs.org/"), name
            assert entry["integrity"].startswith("sha512-"), name


def _contacted_hosts() -> set[str]:
    """Every host the app contacts or opens, read from the code itself (gui.py as text: it needs Qt): the constants, and
    every address of every game."""
    gui = (ROOT / "src" / "wholagged" / "gui.py").read_text(encoding="utf-8")
    hosts = {ip for ip, _, _ in checks.INTERNET_PROBES} | set(checks.CONTROL_PING_IPS)
    hosts |= set(checks.STEAM_DNS_NAMES) | set(checks.OTHER_DNS_NAMES)
    hosts |= {host for host, _, _ in checks.STEAM_FALLBACK_HOSTS}
    hosts |= {urlsplit(value).hostname for name, value in vars(checks).items() if name.endswith("_URL")}
    urls = {value for game in GAMES.values() for name in dir(game) if name.endswith("_url") and (value := getattr(game, name))}
    hosts |= {urlsplit(url).hostname for url in urls}
    hosts |= {urlsplit(url).hostname for url in re.findall(r'^[A-Z_]+_URL = "(https://[^"]+)"', gui, re.MULTILINE)}
    return hosts


@pytest.mark.parametrize("lang", PREFIXES)
def test_the_privacy_policy_names_every_game(lang):
    """Valve is told which game was picked, and some games' files are read: a translation left behind would say less than
    the app does, with the same tags and hosts as before."""
    text = _file(PRIVACY[lang]).read_text(encoding="utf-8")
    assert [game.name for game in GAMES.values() if game.name not in text] == []


@pytest.mark.parametrize("lang", PREFIXES)
def test_the_privacy_policy_names_every_host_the_app_contacts(lang):
    """A new check target or link in the code fails here until the policy names it (`.claude/rules/web.md`)."""
    hosts = _contacted_hosts()
    assert {"1.1.1.1", "api.steampowered.com", "store.steampowered.com", "steamstat.us", "isdown.app"} <= hosts
    text = _file(PRIVACY[lang]).read_text(encoding="utf-8")
    assert not sorted(host for host in hosts if host not in text)

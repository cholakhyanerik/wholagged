"""The Store submission (WL-134): `packaging/store/submit.py`, which job `submit` of `store.yml` runs with the Ubuntu
runner's own Python. Loaded with importlib and driven offline: its `request` is replaced by `FakeStore`, a scripted
GitHub OIDC endpoint, Entra ID token endpoint, Store submission API and Azure Blob upload URL that records every call.
`urlopen` itself is replaced too, so a call that slips past the fake fails instead of reaching the network."""

from __future__ import annotations

import ast
import copy
import functools
import http.client
import importlib.util
import io
import json
import re
import socket
import ssl
import tokenize
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from email.message import Message
from pathlib import Path
from types import SimpleNamespace

import pytest

import wholagged

ROOT = Path(__file__).parents[1]
STORE_FOLDER = ROOT / "packaging" / "store"
SCRIPT = STORE_FOLDER / "submit.py"
MANIFEST = ROOT / "packaging" / "windows" / "msix" / "AppxManifest.xml"

_spec = importlib.util.spec_from_file_location("store_submit", SCRIPT)
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)
_shots_spec = importlib.util.spec_from_file_location("store_submit_screenshots", STORE_FOLDER / "make_screenshots.py")
shots = importlib.util.module_from_spec(_shots_spec)
_shots_spec.loader.exec_module(shots)
LISTING, SUBMIT = script.listing, script.submit  # the originals, before a test replaces them

LANGUAGES = script.LANGUAGES
TENANT = "0b9c4e7a-1d2f-4a6b-8c3d-5e7f9a1b2c3d"
CLIENT = "F1E2D3C4-B5A6-4978-8A9B-0C1D2E3F4A5B"  # upper case is a GUID too
REF = "v0.10.2"
PACKAGE_NAME = "wholagged-0.10.2.0-x64.msix"
OIDC_URL = "https://oidc.actions.example/_apis/idtoken?api-version=2.0"  # GitHub's always carries a query
REQUEST_BEARER = "request-bearer-SECRET-1"
OIDC_TOKEN = "oidc-jwt-SECRET-2"  # noqa: S105 - a fake token, to find in what is printed
STORE_TOKEN = "store-access-SECRET-3"  # noqa: S105 - a fake token, to find in what is printed
UPLOAD = "https://blob.example/container/upload/submission.zip"
UPLOAD_QUERY = "sv=2026-01-01&sr=b&sp=rwl&sig=upload-grant-SECRET-4"
PUBLISHED_ID, NEW_ID, PENDING_ID = "1152921505690000001", "1152921505690000002", "1152921505690000003"

API = script.API
OIDC = OIDC_URL.split("?")[0]
TOKEN = f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/token"
PUBLISHED, PENDING = f"{API}/submissions/{PUBLISHED_ID}", f"{API}/submissions/{PENDING_ID}"
SUBMISSIONS, NEW = f"{API}/submissions", f"{API}/submissions/{NEW_ID}"
COMMIT, STATUS = f"{NEW}/commit", f"{NEW}/status"
OLD_NOTES = "Notes of the release the Store offers now."
PNGS = ("1-provider.png", "2-valve.png")
# The logos (WL-131): each one's `imageType` in the API (Microsoft Learn, "Image resource"; msstore-cli's
# SubmissionImageType). Written out like the texts' names below, and for the same reason.
LOGOS = {"PosterArt-1440x2160.png": "StoreLogo9x16", "BoxArt-2160x2160.png": "StoreLogoSquare",
         "AppTileIcon-300.png": "Icon", "HeroArt-3840x2160.png": "PromotionalArt16x9"}
WHATS_NEW, CAPTIONS = "What's new in this version", "Screenshot captions"
# A listing file's other headings: each one's name in the Store API's base listing (Microsoft Learn, "Base listing
# resource"; msstore-cli's BaseListing) and Partner Center's limits. Written out, not taken from the script: the fake
# Store takes any name, so nothing else here would notice a wrong one.
TEXTS = {  # one text: its name, the most characters
    "Description": ("description", 10_000),
    WHATS_NEW: ("releaseNotes", 1500),
    "Short description": ("shortDescription", 1000),
    "Copyright and trademark info": ("copyrightAndTrademarkInfo", 200),
    "Additional license terms": ("licenseTerms", 10_000),
}
LISTS = {  # one item per line: its name, the most items, the most characters of one
    "Product features": ("features", 20, 200),
    "Search terms": ("keywords", 7, 40),
}
API_NAMES = {heading: name for heading, (name, *_) in {**TEXTS, **LISTS}.items()}
# The log's first line when What's new is the only text the Store hasn't got, as in the fixtures
ONLY_WHATS_NEW = "New listing texts: en-us (releaseNotes), hy-am (releaseNotes), ru-ru (releaseNotes)."


# --------------------------------------------------------------------------------------------------------------- #
# The fake APIs
# --------------------------------------------------------------------------------------------------------------- #
@dataclass
class Call:
    method: str
    url: str  # without the query
    query: str
    token: str | None
    headers: dict
    body: object  # the JSON body as it would go out
    form: dict | None
    data: bytes | None
    timeout: float


@dataclass
class Http:
    """An HTTP error answer: the fake raises the script's own ApiError, made from the full URL as request() does."""

    status: int
    body: str = ""


@dataclass
class Down:
    """A network error (no HTTP answer): the fake raises SubmitError as request() words it, never the error's text
    (test_request_words_a_network_error_as_the_fake_does keeps the two the same)."""

    error: BaseException


class InTurn(list):
    """Answers given one per call; the last one repeats."""


class FakeStore:
    """Stands in for `submit.request`: records each call and answers from `answers[(method, url without query)]`."""

    def __init__(self, answers: dict) -> None:
        self.answers, self.calls = answers, []

    def __call__(self, method, url, *, token=None, body=None, form=None, data=None, headers=None,
                 timeout=script.HTTP_TIMEOUT_S):
        parts = urllib.parse.urlsplit(url)
        assert parts.scheme == "https", url
        base = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
        self.calls.append(Call(method, base, parts.query, token, dict(headers or {}),
                               None if body is None else json.loads(json.dumps(body)),
                               None if form is None else dict(form), data, timeout))
        assert (method, base) in self.answers, f"unexpected call: {method} {base}"
        answer = self.answers[(method, base)]
        if isinstance(answer, InTurn):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        if isinstance(answer, Http):
            raise script.ApiError(method, url, answer.status, answer.body)
        if isinstance(answer, Down):
            raise script.SubmitError(f"{method} {parts.path}: {script.error_words(answer.error)}")
        return copy.deepcopy(answer)

    def sent(self) -> list[tuple[str, str]]:
        return [(call.method, call.url) for call in self.calls]

    def to(self, method: str, url: str) -> list[Call]:
        return [call for call in self.calls if (call.method, call.url) == (method, url)]

    def store_methods(self) -> set[str]:
        return {call.method for call in self.calls if call.url.startswith(API)}


class Clock:
    """`follow()`'s clock and sleep: time passes only while it sleeps."""

    def __init__(self) -> None:
        self.seconds, self.sleeps = 1000.0, []

    def now(self) -> float:
        return self.seconds

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.seconds += seconds


def _whats_new(language: str) -> str:
    return f"What's new in {language}: the verdict reads better."


def _caption(language: str, n: int) -> str:
    return f"Caption {n} in {language}"


def _fields(language: str) -> dict[str, str | list[str]]:
    """The test's listing by heading, in the committed files' order: a text, or a list of one item per line."""
    return {
        "Description": f"About the app in {language}.\n\n• Home network\n• DNS\n\nFree for noncommercial use.",
        WHATS_NEW: _whats_new(language),
        "Short description": f"Whose side is it on? In {language}.",
        "Product features": [f"Seven checks in {language}", "A clear verdict", "Copy report"],
        CAPTIONS: [_caption(language, n) for n in range(1, len(PNGS) + 1)],
        "Search terms": [f"ping test {language}", "packet loss", "lag"],
        "Copyright and trademark info": f"Copyright line in {language}.",
        "Additional license terms": f"License terms in {language}.\nIt comes as is.",
    }


def _ours(language: str) -> dict[str, str | list[str]]:
    """The test listing's texts by their names in the Store API."""
    return {API_NAMES[heading]: value for heading, value in _fields(language).items() if heading in API_NAMES}


def _write_listing(folder: Path, language: str, changes: dict[str, str | list[str] | None] | None = None) -> None:
    """A listing file as packaging/store/<language>.md has it: every `## Field` heading, a note under some, and one
    ```text block each. `changes` puts other texts under their headings; None leaves the field out."""
    text = f"# Microsoft Store listing ({language})\n\nNotes for whoever changes it.\n\n"
    for heading, value in {**_fields(language), **(changes or {})}.items():
        if value is not None:
            note, block = ("One per line.\n\n", "\n".join(value)) if isinstance(value, list) else ("", value)
            text += f"## {heading}\n\n{note}```text\n{block}\n```\n\n"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{language}.md").write_text(text, encoding="utf-8", newline="\n")


def _app(pending: bool = False) -> dict:
    app = {"id": script.APP_ID, "primaryName": "wholagged",
           "lastPublishedApplicationSubmission": {"id": PUBLISHED_ID, "resourceLocation": f"submissions/{PUBLISHED_ID}"}}
    if pending:
        app["pendingApplicationSubmission"] = {"id": PENDING_ID, "resourceLocation": f"submissions/{PENDING_ID}"}
    return app


def _submission(submission_id: str, version: str = "0.10.1.0", notes: str = OLD_NOTES) -> dict:
    """A submission as the Store API gives it: a package, and a listing per language with the listing files' texts but
    `notes` for What's new, values the files have no text for, two screenshots, a logo and a hero image."""
    return {
        "id": submission_id,
        "applicationCategory": "UtilitiesAndTools",
        "applicationPackages": [{"fileName": f"wholagged-{version}-x64.msix", "fileStatus": "Uploaded", "id": "7",
                                 "version": version, "architecture": "X64"}],
        "listings": {language: {"baseListing": {
            **_ours(language),
            "releaseNotes": notes,
            "title": "wholagged", "privacyPolicy": "", "recommendedHardware": [],
            "images": [
                {"fileName": f"old/{language}-1.png", "fileStatus": "Uploaded", "id": f"{language}-1",
                 "description": "An old caption", "imageType": "Screenshot"},
                {"fileName": "tile.png", "fileStatus": "Uploaded", "id": f"{language}-tile",
                 "imageType": "Icon"},
                {"fileName": "promo.png", "fileStatus": "Uploaded", "id": f"{language}-promo",
                 "imageType": "PromotionalArtwork414X180"},
                {"fileName": f"old/{language}-2.png", "fileStatus": "Uploaded", "id": f"{language}-2",
                 "description": "Another old caption", "imageType": "Screenshot"},
            ],
        }, "platformOverrides": {}} for language in LANGUAGES},
        "status": "Published",
    }


def _new_submission() -> dict:
    new = _submission(NEW_ID)
    new["status"], new["fileUploadUrl"] = "PendingCommit", f"{UPLOAD}?{UPLOAD_QUERY}"
    return new


def _up_to_date(submission: dict) -> dict:
    """The submission with this release's What's new too: every text as the listing files have it."""
    for language in LANGUAGES:
        submission["listings"][language]["baseListing"]["releaseNotes"] = _whats_new(language)
    return submission


def _answers() -> dict:
    return {
        ("GET", OIDC): {"count": 1, "value": OIDC_TOKEN},
        ("POST", TOKEN): {"token_type": "Bearer", "expires_in": 3599, "access_token": STORE_TOKEN},
        ("GET", API): _app(),
        ("GET", PUBLISHED): _submission(PUBLISHED_ID),
        ("POST", SUBMISSIONS): _new_submission(),
        ("PUT", UPLOAD): None,
        ("PUT", NEW): {"id": NEW_ID, "status": "PendingCommit"},
        ("POST", COMMIT): {"status": "CommitStarted"},
        ("GET", STATUS): InTurn([{"status": "CommitStarted"}, {"status": "CommitStarted"},
                                 {"status": "PreProcessing", "statusDetails": {"errors": [], "warnings": []}}]),
        ("DELETE", NEW): None,
    }


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a test of submit.py reached urlopen")

    monkeypatch.setattr(script.OPENER, "open", refuse)


@pytest.fixture
def store(tmp_path, monkeypatch):
    """A release run: the listings and screenshots in a scratch folder, the package, the job's environment, and the
    fake APIs answering as for a release the Store doesn't have yet."""
    folder = tmp_path / "store"
    for language in LANGUAGES:
        _write_listing(folder, language)
        images = folder / "screenshots" / language
        images.mkdir(parents=True)
        for name in reversed(PNGS):  # the script sorts them
            (images / name).write_bytes(script.PNG_SIGNATURE + f"PNG {language}/{name}".encode())
            (images / name.replace(".png", ".txt")).write_text("texts: never sent", encoding="utf-8")
    for name in LOGOS:
        (folder / name).write_bytes(script.PNG_SIGNATURE + f"PNG {name}".encode())
    package = tmp_path / "msix" / PACKAGE_NAME
    package.parent.mkdir()
    package.write_bytes(b"MSIX: the release's package")
    for name, value in {"ENTRA_TENANT_ID": TENANT, "ENTRA_CLIENT_ID": CLIENT, "GITHUB_REF_NAME": REF,
                        "ACTIONS_ID_TOKEN_REQUEST_URL": OIDC_URL, "ACTIONS_ID_TOKEN_REQUEST_TOKEN": REQUEST_BEARER}.items():
        monkeypatch.setenv(name, value)
    api, clock = FakeStore(_answers()), Clock()
    monkeypatch.setattr(script, "request", api)
    monkeypatch.setattr(script, "listing", functools.partial(LISTING, folder=folder, screenshots=folder / "screenshots"))
    monkeypatch.setattr(script, "submit", functools.partial(SUBMIT, sleep=clock.sleep, clock=clock.now))
    return SimpleNamespace(api=api, clock=clock, folder=folder, package=package,
                           run=lambda path=package: script.main(["--package", str(path)]))


def _sent_image(store, language: str, name: str) -> dict:
    """The one image of a listing that goes out as `<language>/<name>`."""
    [update] = store.api.to("PUT", NEW)
    [image] = [image for image in update.body["listings"][language]["baseListing"]["images"]
               if image["fileName"] == f"{language}/{name}"]
    return image


def _printed(capsys) -> str:
    out, err = capsys.readouterr()
    return out + err


def _texts(submission: dict) -> dict[str, dict]:
    """A submission's base listing in every language, without the images."""
    return {language: {name: value for name, value in listing["baseListing"].items() if name != "images"}
            for language, listing in submission["listings"].items()}


def _sent_texts(store) -> dict[str, dict]:
    [update] = store.api.to("PUT", NEW)
    return _texts(update.body)


def _expected_texts(store, changes: dict[str, dict]) -> dict[str, dict]:
    """What should go back to the Store: everything as it gave it, but this release's What's new and `changes`, our
    texts as {language: {API name: text}}."""
    given = _texts(store.api.answers[("POST", SUBMISSIONS)])
    return {language: {**base, "releaseNotes": _whats_new(language), **changes.get(language, {})}
            for language, base in given.items()}


def _expected_line(changes: dict[str, dict]) -> str:
    """The log's first line for the same `changes`."""
    order, listings = list(API_NAMES.values()), []
    for language in LANGUAGES:
        names = sorted({"releaseNotes", *changes.get(language, {})}, key=order.index)
        listings.append(f"{language} ({', '.join(names)})")
    return f"New listing texts: {', '.join(listings)}."


# --------------------------------------------------------------------------------------------------------------- #
# A release, end to end
# --------------------------------------------------------------------------------------------------------------- #
def test_a_release_is_submitted_end_to_end(store):
    assert store.run() == 0
    api = store.api
    assert api.sent() == [
        ("GET", OIDC), ("POST", TOKEN), ("GET", API), ("GET", PUBLISHED), ("POST", SUBMISSIONS), ("PUT", UPLOAD),
        ("PUT", NEW), ("POST", COMMIT), ("GET", STATUS), ("GET", STATUS), ("GET", STATUS),
    ]
    oidc, token = api.calls[0], api.calls[1]
    # GitHub's OIDC token for Entra ID's audience, asked for with the job's request token
    assert oidc.query == "api-version=2.0&audience=api%3A%2F%2FAzureADTokenExchange"
    assert oidc.headers == {"Authorization": f"bearer {REQUEST_BEARER}"} and oidc.token is None
    # exchanged at the tenant's endpoint for a Store API token: a client assertion, no client secret
    assert token.form == {
        "client_id": CLIENT, "scope": "https://manage.devcenter.microsoft.com/.default",
        "grant_type": "client_credentials",
        "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
        "client_assertion": OIDC_TOKEN,
    }
    assert token.token is None and token.query == "" and token.body is None and token.headers == {}
    for call in api.calls[2:]:
        assert (call.token == STORE_TOKEN) == call.url.startswith(API)  # the Store's token goes to the Store only


def test_each_token_goes_only_where_it_belongs(store):
    """The request token to GitHub, the OIDC token to Entra ID, the access token to the Store API; none to the blob."""
    assert store.run() == 0
    for call in store.api.calls:
        sent = json.dumps([call.url, call.query, call.token, call.headers, call.body, call.form])
        assert (REQUEST_BEARER in sent) == (call.url == OIDC), call.url
        assert (OIDC_TOKEN in sent) == (call.url == TOKEN), call.url
        assert (STORE_TOKEN in sent) == call.url.startswith(API), call.url
    [upload] = store.api.to("PUT", UPLOAD)
    assert upload.token is None and "Authorization" not in upload.headers


def test_the_upload_is_one_zip_of_the_package_and_every_image(store):
    assert store.run() == 0
    [upload] = store.api.to("PUT", UPLOAD)
    assert upload.query == UPLOAD_QUERY  # the grant goes to the blob, and only there
    assert upload.headers == {"x-ms-blob-type": "BlockBlob", "Content-Type": "application/zip"}
    assert upload.timeout == script.UPLOAD_TIMEOUT_S and upload.body is None and upload.form is None
    with zipfile.ZipFile(io.BytesIO(upload.data)) as archive:
        names = archive.namelist()
        expected = [PACKAGE_NAME, *(f"{language}/{name}" for language in LANGUAGES for name in (*PNGS, *LOGOS))]
        assert sorted(names) == sorted(expected) and len(names) == len(set(names))  # no .txt, nothing twice
        assert archive.read(PACKAGE_NAME) == store.package.read_bytes()
        for language in LANGUAGES:
            for name in PNGS:
                assert archive.read(f"{language}/{name}") == script.PNG_SIGNATURE + f"PNG {language}/{name}".encode()
            for name in LOGOS:
                assert archive.read(f"{language}/{name}") == script.PNG_SIGNATURE + f"PNG {name}".encode()


def test_the_submission_gets_the_new_package_whats_new_and_images(store):
    assert store.run() == 0
    [update] = store.api.to("PUT", NEW)
    body = update.body
    assert "fileUploadUrl" not in body  # the write grant never goes back
    assert body["applicationPackages"] == [
        {"fileName": "wholagged-0.10.1.0-x64.msix", "fileStatus": "PendingDelete", "id": "7", "version": "0.10.1.0",
         "architecture": "X64"},
        {"fileName": PACKAGE_NAME, "fileStatus": "PendingUpload"},
    ]
    original = _new_submission()
    for language in LANGUAGES:
        listing, before = body["listings"][language], original["listings"][language]
        assert listing["platformOverrides"] == before["platformOverrides"]
        base, given = listing["baseListing"], before["baseListing"]
        assert base.pop("releaseNotes") == _whats_new(language) and given.pop("releaseNotes") == OLD_NOTES
        old_shot_1, tile, promo, old_shot_2 = given.pop("images")
        assert base.pop("images") == [
            {**old_shot_1, "fileStatus": "PendingDelete"},
            {**tile, "fileStatus": "PendingDelete"},  # a logo we send, uploaded by hand once
            promo,  # a kind we don't send: untouched
            {**old_shot_2, "fileStatus": "PendingDelete"},
            *({"fileName": f"{language}/{name}", "fileStatus": "PendingUpload", "imageType": "Screenshot",
               "description": _caption(language, n)} for n, name in enumerate(PNGS, 1)),
            # the logos have no caption, as in Microsoft's own StoreBroker
            *({"fileName": f"{language}/{name}", "fileStatus": "PendingUpload", "imageType": kind}
              for name, kind in LOGOS.items()),
        ]
        assert base == given  # the Store has every other text already: back exactly as it gave them
    # everything else as the Store gave it
    rest = {key: value for key, value in body.items() if key not in ("applicationPackages", "listings")}
    assert rest == {key: value for key, value in original.items()
                    if key not in ("applicationPackages", "listings", "fileUploadUrl")}


def test_the_commit_is_followed_until_it_leaves_commit_started(store, capsys):
    assert store.run() == 0
    assert len(store.api.to("GET", STATUS)) == 3
    assert store.clock.sleeps == [script.STATUS_EVERY_S] * 2
    lines = _printed(capsys).splitlines()
    assert lines[:2] == [ONLY_WHATS_NEW, f"Committed submission {NEW_ID}."]
    assert lines[-1].startswith(f"::notice::Submitted {PACKAGE_NAME} to the Microsoft Store; its status is PreProcessing.")
    assert len(lines) == 3


def test_a_commit_still_running_when_the_time_is_up_is_left_to_partner_center(store, capsys):
    """Certification takes hours: after STATUS_FOR_S the run ends well, Partner Center shows the rest."""
    store.api.answers[("GET", STATUS)] = {"status": "CommitStarted"}
    assert store.run() == 0
    assert sum(store.clock.sleeps) == script.STATUS_FOR_S
    assert set(store.clock.sleeps) == {script.STATUS_EVERY_S}
    assert len(store.api.to("GET", STATUS)) == len(store.clock.sleeps) + 1
    assert "its status is CommitStarted." in _printed(capsys)


def test_the_limits_themselves_are_accepted(store):
    """Every text of exactly its most characters, both lists of their most items, each of the most characters, and a
    caption of exactly 200 go out as they are."""
    full = {heading: "x" * most for heading, (_, most) in TEXTS.items()}
    full |= {heading: [f"{n}".ljust(longest, "x") for n in range(most)] for heading, (_, most, longest) in LISTS.items()}
    caption = "c" * 200
    _write_listing(store.folder, "hy-am", {**full, CAPTIONS: [caption, "Second"]})
    assert store.run() == 0
    assert _sent_texts(store) == _expected_texts(store, {"hy-am": {API_NAMES[heading]: full[heading] for heading in full}})
    assert _sent_image(store, "hy-am", PNGS[0])["description"] == caption


def test_a_listing_with_odd_images_still_gets_ours(store):
    """No image list at all, or entries that aren't images, or an `imageType` that is no text: ours go in after
    whatever is there, which goes back as it came."""
    odd = [None, "tile.png", {"fileName": "x.png", "fileStatus": "Uploaded", "imageType": ["Icon"]}, {}]
    listings = store.api.answers[("POST", SUBMISSIONS)]["listings"]
    listings["en-us"]["baseListing"]["images"] = None
    listings["ru-ru"]["baseListing"]["images"] = list(odd)
    assert store.run() == 0
    [update] = store.api.to("PUT", NEW)
    sent = {language: update.body["listings"][language]["baseListing"]["images"] for language in LANGUAGES}
    assert len(sent["en-us"]) == len(PNGS) + len(LOGOS)
    assert sent["ru-ru"][:len(odd)] == odd and len(sent["ru-ru"]) == len(odd) + len(PNGS) + len(LOGOS)


# --------------------------------------------------------------------------------------------------------------- #
# The listing's texts: each one sent where the Store's differs, and only there (WL-151)
# --------------------------------------------------------------------------------------------------------------- #
@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("heading", [heading for heading in API_NAMES if heading != WHATS_NEW])
def test_a_text_changed_in_one_language_is_sent_there_and_nowhere_else(store, capsys, heading, language):
    """Under the API's name for it, a list as a list; every other text goes back as the Store gave it. The log says
    which one it was."""
    changed = ["A new first item", "lag"] if heading in LISTS else "A new text.\n\n• With a list"
    _write_listing(store.folder, language, {heading: changed})
    assert store.run() == 0
    changes = {language: {API_NAMES[heading]: changed}}
    assert _sent_texts(store) == _expected_texts(store, changes)
    assert _printed(capsys).splitlines()[0] == _expected_line(changes)


# The same text, as the Store may hand it back
HANDED_BACK = {
    "crlf": lambda text: text.replace("\n", "\r\n"),
    "blanks at line ends": lambda text: text.replace("\n", " \t\n") + "  ",
    "a line end after it": lambda text: f"{text}\r\n",
}


@pytest.mark.parametrize("hand_back", HANDED_BACK.values(), ids=HANDED_BACK)
def test_the_same_text_with_other_line_ends_goes_back_byte_for_byte(store, capsys, hand_back):
    """Every text and list item of every language, and What's new in Armenian, which this Store has already: none is
    sent anew, none is named."""
    listings = store.api.answers[("POST", SUBMISSIONS)]["listings"]
    for language in LANGUAGES:
        base = listings[language]["baseListing"]
        for name, ours in _ours(language).items():
            if name != "releaseNotes" or language == "hy-am":
                base[name] = [hand_back(item) for item in ours] if isinstance(ours, list) else hand_back(ours)
    assert store.run() == 0
    whats_new = listings["hy-am"]["baseListing"]["releaseNotes"]
    assert _sent_texts(store) == _expected_texts(store, {"hy-am": {"releaseNotes": whats_new}})
    assert _printed(capsys).splitlines()[0] == "New listing texts: en-us (releaseNotes), ru-ru (releaseNotes)."


LAYOUTS = {  # the heading, what the Store has, what the file has now
    "a line break moved": ("Description", "One two\nthree", "One\ntwo three"),
    "a blank line added": ("Description", "• One\n• Two", "• One\n\n• Two"),
    "a blank line removed": ("Additional license terms", "One.\n\nTwo.", "One.\nTwo."),
    "two lines joined": ("Additional license terms", "One.\nTwo.", "One. Two."),
    "features in another order": ("Product features", ["One", "Two", "Three"], ["One", "Three", "Two"]),
    "a feature added": ("Product features", ["One", "Two"], ["One", "Two", "Three"]),
    "a feature removed": ("Product features", ["One", "Two", "Three"], ["One", "Two"]),
    "search terms in another order": ("Search terms", ["lag", "ping test"], ["ping test", "lag"]),
    "a search term split in two": ("Search terms", ["ping test"], ["ping", "test"]),
}


@pytest.mark.parametrize("heading, theirs, changed", LAYOUTS.values(), ids=LAYOUTS)
def test_the_same_words_in_another_layout_or_order_are_sent(store, capsys, heading, theirs, changed):
    store.api.answers[("POST", SUBMISSIONS)]["listings"]["ru-ru"]["baseListing"][API_NAMES[heading]] = theirs
    _write_listing(store.folder, "ru-ru", {heading: changed})
    assert store.run() == 0
    changes = {"ru-ru": {API_NAMES[heading]: changed}}
    assert _sent_texts(store) == _expected_texts(store, changes)
    assert _printed(capsys).splitlines()[0] == _expected_line(changes)


MISSING = object()


@pytest.mark.parametrize("theirs", [MISSING, None, "", " \r\n", [], [""], [None], 5, {}],
                         ids=["missing", "null", "empty", "blank", "empty-list", "empty-item", "null-item", "number",
                              "object"])
def test_a_text_the_store_hasnt_got_is_put_in(store, capsys, theirs):
    """No such value, null, nothing in it, or something that is no text: ours goes in, for a text and a list alike."""
    base = store.api.answers[("POST", SUBMISSIONS)]["listings"]["hy-am"]["baseListing"]
    for name in API_NAMES.values():
        if theirs is MISSING:
            del base[name]
        else:
            base[name] = theirs
    assert store.run() == 0
    assert _sent_texts(store) == _expected_texts(store, {"hy-am": _ours("hy-am")})
    assert _printed(capsys).splitlines()[0] == (
        "New listing texts: en-us (releaseNotes), hy-am (description, releaseNotes, shortDescription, "
        "copyrightAndTrademarkInfo, licenseTerms, features, keywords), ru-ru (releaseNotes).")


OTHER_TYPES = {  # the headings, and our own words for them as another type
    "a list for a text": (TEXTS, lambda text: text.split("\n")),
    "a text for a list": (LISTS, "\n".join),
    "a list for an item": (LISTS, lambda items: [[item] for item in items]),
}


@pytest.mark.parametrize("headings, retype", OTHER_TYPES.values(), ids=OTHER_TYPES)
def test_our_own_words_as_another_type_are_replaced(store, headings, retype):
    """The same words don't make it the same: the API has one type for each name, and ours has it."""
    ours = {API_NAMES[heading]: _fields("ru-ru")[heading] for heading in headings}
    base = store.api.answers[("POST", SUBMISSIONS)]["listings"]["ru-ru"]["baseListing"]
    base.update({name: retype(value) for name, value in ours.items()})
    assert store.run() == 0
    assert _sent_texts(store) == _expected_texts(store, {"ru-ru": ours})


def test_a_draft_that_holds_every_text_already_gets_none(store, capsys):
    """Nothing published yet, so What's new decides nothing: the package and the screenshots go out alone."""
    app = _app()
    del app["lastPublishedApplicationSubmission"]
    store.api.answers[("GET", API)] = app
    draft = store.api.answers[("POST", SUBMISSIONS)] = _up_to_date(_new_submission())
    assert store.run() == 0
    assert _sent_texts(store) == _texts(draft)
    assert _printed(capsys).splitlines()[0] == "New listing texts: none."


# --------------------------------------------------------------------------------------------------------------- #
# Nothing secret in the log
# --------------------------------------------------------------------------------------------------------------- #
def _fail_upload(api):
    api.answers[("PUT", UPLOAD)] = Http(500, "<Error><Code>ServerBusy</Code></Error>")


def _fail_upload_and_delete(api):
    _fail_upload(api)
    api.answers[("DELETE", NEW)] = Http(404, "gone")


def _fail_commit_status(api):
    api.answers[("GET", STATUS)] = {"status": "CommitFailed", "statusDetails": {"errors": [
        {"code": "InvalidParameterValue", "details": "The package is invalid."}]}}


def _fail_token(api):
    api.answers[("POST", TOKEN)] = Http(401, '{"error": "invalid_client"}')


def _fail_oidc(api):
    api.answers[("GET", OIDC)] = Http(500, "GitHub is down")


def _upload_url_refused(api):
    """http.client repeats the URL, query and all, in InvalidURL's text."""
    path = urllib.parse.urlsplit(UPLOAD).path
    api.answers[("PUT", UPLOAD)] = Down(http.client.InvalidURL(
        f"URL can't contain control characters. '{path}?{UPLOAD_QUERY}' (found at least ' ')"))


def _store_header_refused(api):
    """And a header, token and all, in ValueError's."""
    api.answers[("GET", API)] = Down(ValueError(f"Invalid header value b'Bearer {STORE_TOKEN}\\n'"))


def _oidc_header_refused(api):
    api.answers[("GET", OIDC)] = Down(ValueError(f"Invalid header value b'bearer {REQUEST_BEARER}\\n'"))


def _url_error_naming_the_grant(api):
    api.answers[("PUT", UPLOAD)] = Down(urllib.error.URLError(f"no host given in {UPLOAD}?{UPLOAD_QUERY}"))


def _polling_cut_off(api):
    api.answers[("GET", STATUS)] = Down(ConnectionResetError(104, "Connection reset by peer"))  # the OS's words


@pytest.mark.parametrize("breaks", [lambda api: None, _fail_upload, _fail_upload_and_delete, _fail_commit_status,
                                    _fail_token, _fail_oidc, _upload_url_refused, _store_header_refused,
                                    _oidc_header_refused, _url_error_naming_the_grant, _polling_cut_off],
                         ids=["release", "upload", "upload-and-delete", "commit-status", "token", "oidc",
                              "invalid-url", "store-header", "oidc-header", "url-error", "polling"])
def test_nothing_secret_is_ever_printed(store, capsys, breaks):
    """No token and no part of the upload URL's query (a write grant), whatever goes wrong: the log is public. Even
    an exception whose own text holds one: request() words it by its type (error_words())."""
    breaks(store.api)
    store.run()
    printed = _printed(capsys)
    assert printed
    assert "SECRET" not in printed and "sig=" not in printed and UPLOAD_QUERY not in printed, printed


# --------------------------------------------------------------------------------------------------------------- #
# Nothing to do
# --------------------------------------------------------------------------------------------------------------- #
@pytest.mark.parametrize("version", ["0.10.2.0", "0.10.10.0", "0.11.0.0", "1.0.0.0"])
def test_a_version_the_store_already_offers_is_not_submitted_again(store, capsys, version):
    """A re-run on the tag, or an older tag's run: compared as numbers (0.10.10 is newer than 0.10.2)."""
    store.api.answers[("GET", API)] = _app(pending=True)  # never even looked at
    store.api.answers[("GET", PUBLISHED)] = _submission(PUBLISHED_ID, version=version)
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}
    assert store.api.sent()[-1] == ("GET", PUBLISHED)
    assert f"::notice::Nothing to submit: the Store already offers {version.removesuffix('.0')}." in _printed(capsys)


@pytest.mark.parametrize("version", ["0.10.1.0", "0.9.10.0", "0.2.99.0"])
def test_an_older_published_version_is_replaced(store, version):
    store.api.answers[("GET", PUBLISHED)] = _submission(PUBLISHED_ID, version=version)
    assert store.run() == 0
    assert store.api.to("POST", COMMIT)


@pytest.mark.parametrize("notes", [_whats_new("en-us"), f"  {_whats_new('en-us')}\n"])
def test_a_release_whose_english_whats_new_the_store_shows_already_sends_nothing(store, capsys, notes):
    """A docs-only release keeps the last What's new, so the Store gets no new submission of the same app."""
    store.api.answers[("GET", API)] = _app(pending=True)  # the published one decided: the pending one isn't read
    store.api.answers[("GET", PUBLISHED)] = _submission(PUBLISHED_ID, notes=notes)
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}
    assert store.api.sent()[-1] == ("GET", PUBLISHED)
    printed = _printed(capsys)
    assert printed.startswith("::notice::Nothing to submit: 'What's new in this version' in en-us.md is what the Store")


def test_the_english_listing_is_found_whatever_case_the_store_gives(store):
    published = _submission(PUBLISHED_ID)
    published["listings"] = {"EN-US": {"baseListing": {"releaseNotes": _whats_new("en-us")}}}
    store.api.answers[("GET", PUBLISHED)] = published
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}


def test_another_languages_whats_new_alone_doesnt_stop_a_release(store):
    published = _submission(PUBLISHED_ID)
    for language in LANGUAGES[1:]:
        published["listings"][language]["baseListing"]["releaseNotes"] = _whats_new(language)
    store.api.answers[("GET", PUBLISHED)] = published
    assert store.run() == 0
    assert store.api.to("POST", COMMIT)


DOCS_ONLY = {  # the submission that has this English What's new already, and all the run says when no text waits
    "published": (PUBLISHED, (
        "::notice::Nothing to submit: 'What's new in this version' in en-us.md is what the Store already shows, so this "
        "release doesn't change the app; update it for a release that does")),
    "pending": (PENDING, (
        "::notice::Nothing to submit: the pending submission already carries this 'What's new in this version', so this "
        "release doesn't change the app")),
}
WAITING = ". Listing texts that wait for the next release that changes the app: "


def _docs_only(store, url: str) -> dict:
    """A docs-only release: the last one that changed the app, published or still in certification, has every text as
    the listing files have it. Gives its submission, for a test to change."""
    held = store.api.answers[("GET", url)] = _up_to_date(_submission(url.rsplit("/", 1)[1]))
    if url == PENDING:
        held["status"] = "Certification"
        store.api.answers[("GET", API)] = _app(pending=True)  # what is published has an older What's new
    return held


@pytest.mark.parametrize("url, notice", DOCS_ONLY.values(), ids=DOCS_ONLY)
def test_a_docs_only_release_that_changed_no_text_names_none(store, capsys, url, notice):
    _docs_only(store, url)
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"} and store.api.sent()[-1] == ("GET", url)
    assert _printed(capsys) == f"{notice}.\n"


@pytest.mark.parametrize("url, notice", DOCS_ONLY.values(), ids=DOCS_ONLY)
def test_a_docs_only_release_names_the_texts_that_wait_and_sends_none(store, capsys, url, notice):
    """A better Armenian What's new waits too: only the English one decides whether a release changed the app."""
    _docs_only(store, url)
    _write_listing(store.folder, "en-us", {"Description": "A better text."})
    _write_listing(store.folder, "hy-am", {"Search terms": ["lag"], WHATS_NEW: "A better translation."})
    _write_listing(store.folder, "ru-ru", {"Product features": ["Another feature"]})
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"} and store.api.sent()[-1] == ("GET", url)
    assert _printed(capsys) == (
        f"{notice}{WAITING}en-us (description), hy-am (releaseNotes, keywords), ru-ru (features).\n")


@pytest.mark.parametrize("url, notice", DOCS_ONLY.values(), ids=DOCS_ONLY)
def test_a_docs_only_release_names_every_text_of_a_listing_the_store_hasnt_got(store, capsys, url, notice):
    del _docs_only(store, url)["listings"]["ru-ru"]
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}
    assert _printed(capsys) == (f"{notice}{WAITING}ru-ru (description, releaseNotes, shortDescription, "
                                "copyrightAndTrademarkInfo, licenseTerms, features, keywords).\n")


@pytest.mark.parametrize("url", [PUBLISHED, PENDING], ids=["published", "pending"])
def test_a_whats_new_of_several_lines_that_the_store_has_already_sends_nothing(store, url):
    """Ours is read whole, whatever its lines: taken otherwise, every docs-only release would go to the Store."""
    notes = "New: one thing.\n\nFixed: another."
    _docs_only(store, url)["listings"]["en-us"]["baseListing"]["releaseNotes"] = notes.replace("\n", "\r\n")
    _write_listing(store.folder, "en-us", {WHATS_NEW: notes})
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}


def _no_listings(submission):
    del submission["listings"]


def _no_english_listing(submission):
    del submission["listings"]["en-us"]


def _no_notes(submission):
    del submission["listings"]["en-us"]["baseListing"]["releaseNotes"]


def _null_notes(submission):
    submission["listings"]["en-us"]["baseListing"]["releaseNotes"] = None


def _empty_notes(submission):
    submission["listings"]["en-us"]["baseListing"]["releaseNotes"] = ""


@pytest.mark.parametrize("change", [_no_listings, _no_english_listing, _no_notes, _null_notes, _empty_notes])
def test_a_published_submission_without_english_notes_doesnt_stop_a_release(store, change):
    published = _submission(PUBLISHED_ID)
    change(published)
    store.api.answers[("GET", PUBLISHED)] = published
    assert store.run() == 0
    assert store.api.to("POST", COMMIT)


@pytest.mark.parametrize("status", ["CommitStarted", "PreProcessing", "Certification", "Release", None])
def test_a_pending_submission_of_this_version_is_left_to_finish(store, capsys, status):
    pending = _submission(PENDING_ID, version="0.10.2.0", notes="Whatever")
    pending["status"] = status
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = pending
    assert store.run() == 0
    assert store.api.sent()[-2:] == [("GET", PUBLISHED), ("GET", PENDING)]
    assert store.api.store_methods() == {"GET"}
    assert "::notice::Nothing to submit: a pending submission already holds this version." in _printed(capsys)


@pytest.mark.parametrize("status", ["CommitFailed", "PreProcessingFailed", "CertificationFailed", "PublishFailed",
                                    "ReleaseFailed", "PendingCommit"])
@pytest.mark.parametrize("version", ["0.10.2.0", "0.10.1.0"])
def test_a_dead_pending_submission_stops_the_run_even_with_this_version(store, capsys, status, version):
    """A submission whose status ended in "Failed", or one never committed (a job GitHub stopped half-way), never
    reaches players: taking it for "already submitted" would end the run green with nothing on its way. Left for
    Partner Center, untouched."""
    pending = _submission(PENDING_ID, version=version)
    pending["status"] = status
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = pending
    assert store.run() == 1
    assert store.api.store_methods() == {"GET"}
    assert store.api.sent()[-1] == ("GET", PENDING)
    assert _printed(capsys).strip() == (f"::error::the pending submission {PENDING_ID} has status {status}: delete it "
                                        "in Partner Center, then re-run this job")


def test_a_pending_submission_without_a_published_one_is_checked_too(store):
    app = _app(pending=True)
    del app["lastPublishedApplicationSubmission"]
    store.api.answers[("GET", API)] = app
    store.api.answers[("GET", PENDING)] = _submission(PENDING_ID, version="0.10.2.0")
    assert store.run() == 0
    assert store.api.sent()[-2:] == [("GET", API), ("GET", PENDING)]


@pytest.mark.parametrize("version", ["0.10.1.0", "0.10.3.0"])
def test_a_pending_submission_of_another_version_stops_the_run_untouched(store, capsys, version):
    """It may be the owner's own work in Partner Center: no new submission, and nothing deleted. Read only because
    the published submission didn't end the run (different version, different What's new)."""
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = _submission(PENDING_ID, version=version)
    assert store.run() == 1
    assert store.api.store_methods() == {"GET"}
    assert store.api.sent()[-2:] == [("GET", PUBLISHED), ("GET", PENDING)]
    assert "::error::a submission is already in progress" in _printed(capsys)


def test_a_pending_submission_whose_package_goes_away_is_another_version(store):
    pending = _submission(PENDING_ID, version="0.10.2.0")
    pending["applicationPackages"][0]["fileStatus"] = "PendingDelete"
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = pending
    assert store.run() == 1
    assert store.api.store_methods() == {"GET"}


@pytest.mark.parametrize("answer", [None, [], "app"])
def test_an_app_answer_that_isnt_an_object_stops_the_run(store, answer):
    store.api.answers[("GET", API)] = answer
    assert store.run() == 1
    assert store.api.store_methods() == {"GET"}


# --------------------------------------------------------------------------------------------------------------- #
# Failures after the submission exists
# --------------------------------------------------------------------------------------------------------------- #
FAILURES = {
    "upload": (("PUT", UPLOAD), Http(500, "<Error><Code>ServerBusy</Code></Error>")),
    "update": (("PUT", NEW), Http(400, '{"code": "InvalidParameterValue"}')),
    "commit": (("POST", COMMIT), Http(409, '{"code": "InvalidState"}')),
}


@pytest.mark.parametrize("step", FAILURES)
def test_a_submission_that_fails_before_its_commit_is_deleted(store, capsys, step):
    """A half-made submission would stop every later run ("already in progress"), so it goes."""
    (method, url), answer = FAILURES[step]
    store.api.answers[(method, url)] = answer
    assert store.run() == 1
    sent = store.api.sent()
    assert sent[sent.index((method, url)) + 1 :] == [("DELETE", NEW)]  # nothing after the failed step but that
    assert all(call.token == STORE_TOKEN for call in store.api.to("DELETE", NEW))
    path = urllib.parse.urlsplit(url).path
    assert _printed(capsys).splitlines() == [ONLY_WHATS_NEW, f"Deleted the unfinished submission {NEW_ID}.",
                                             f"::error::{method} {path}: HTTP {answer.status} {answer.body}"]


def _without_upload_url(submission):
    del submission["fileUploadUrl"]


def _without_a_listing(submission):
    del submission["listings"]["ru-ru"]


def _without_packages(submission):
    submission["applicationPackages"] = None


@pytest.mark.parametrize("change", [_without_upload_url, _without_a_listing, _without_packages])
def test_a_submission_it_cant_fill_in_is_deleted_before_anything_is_uploaded(store, capsys, change):
    new = _new_submission()
    change(new)
    store.api.answers[("POST", SUBMISSIONS)] = new
    assert store.run() == 1
    assert store.api.sent()[-2:] == [("POST", SUBMISSIONS), ("DELETE", NEW)]
    assert not store.api.to("PUT", UPLOAD)
    assert _printed(capsys).splitlines()[-1].startswith("::error::the submission has no ")


def test_a_failed_delete_is_a_warning_and_the_run_still_fails(store, capsys):
    store.api.answers[("PUT", UPLOAD)] = Http(500, "busy")
    store.api.answers[("DELETE", NEW)] = Http(404, "gone")
    assert store.run() == 1
    delete, upload = urllib.parse.urlsplit(NEW).path, urllib.parse.urlsplit(UPLOAD).path
    assert _printed(capsys).splitlines() == [
        ONLY_WHATS_NEW,
        f"::warning::Couldn't delete the unfinished submission {NEW_ID}: DELETE {delete}: HTTP 404 gone",
        f"::error::PUT {upload}: HTTP 500 busy",
    ]


@pytest.mark.parametrize("answer", [None, [], {}, {"id": 5}, {"id": ""}, {"id": "../1"}, {"id": "1/commit"},
                                    {"id": "1?x=2"}, {"id": "x" * 65}, {"id": "1\n2"}])
def test_a_submission_the_api_didnt_make_properly_is_left_alone(store, answer):
    """No upload, and no DELETE to a URL made from an id it can't trust."""
    if isinstance(answer, dict) and answer:
        answer = {**_new_submission(), **answer}
    store.api.answers[("POST", SUBMISSIONS)] = answer
    assert store.run() == 1
    assert store.api.sent()[-1] == ("POST", SUBMISSIONS)


@pytest.mark.parametrize("status", ["CommitFailed", "PreProcessingFailed"])
def test_a_failed_commit_shows_microsofts_errors_and_is_deleted(store, capsys, status):
    """Microsoft's words go through shown(): a `::` or a line break in them can't start a workflow command. The dead
    submission goes: left behind, a re-run would take it for this version, already sent."""
    store.api.answers[("GET", STATUS)] = InTurn([{"status": "CommitStarted"}, {"status": status, "statusDetails": {
        "errors": [
            {"code": "InvalidParameterValue", "details": "The package is invalid."},
            {"code": "Code::x", "details": "line\n::warning::forged\r::add-mask::y" + chr(0x2028) + "::debug::z"},
            "not an object",
        ],
        "warnings": [{"code": "W", "details": "::notice::not shown"}],
    }}])
    assert store.run() == 1
    assert store.api.sent()[-3:] == [("GET", STATUS), ("GET", STATUS), ("DELETE", NEW)]
    assert _printed(capsys).splitlines() == [
        ONLY_WHATS_NEW,
        f"Committed submission {NEW_ID}.",
        "::error::InvalidParameterValue: The package is invalid.",
        "::error::Code: :x: line : :warning: :forged : :add-mask: :y : :debug: :z",
        f"Deleted the unfinished submission {NEW_ID}.",
        f"::error::the submission's status is {status}",
    ]


def test_a_failed_commit_whose_delete_fails_warns_and_still_fails(store, capsys):
    _fail_commit_status(store.api)
    store.api.answers[("DELETE", NEW)] = Http(409, "busy")
    assert store.run() == 1
    lines = _printed(capsys).splitlines()
    assert lines[-2].startswith(f"::warning::Couldn't delete the unfinished submission {NEW_ID}: DELETE ")
    assert lines[-1] == "::error::the submission's status is CommitFailed"


@pytest.mark.parametrize("error", [Down(ConnectionResetError(104, "Connection reset by peer")), Down(TimeoutError()),
                                   Http(503, "Service Unavailable")], ids=["reset", "timeout", "http-503"])
def test_a_network_error_while_polling_deletes_nothing(store, capsys, error):
    """The commit went out and may well be on its way: the submission stays, and the run fails so someone looks."""
    store.api.answers[("GET", STATUS)] = InTurn([{"status": "CommitStarted"}, error])
    assert store.run() == 1
    assert store.api.sent()[-3:] == [("POST", COMMIT), ("GET", STATUS), ("GET", STATUS)]
    assert not store.api.to("DELETE", NEW)
    lines = _printed(capsys).splitlines()
    assert lines[:2] == [ONLY_WHATS_NEW, f"Committed submission {NEW_ID}."]
    assert lines[-1].startswith(f"::error::GET {urllib.parse.urlsplit(STATUS).path}: ") and len(lines) == 3


@pytest.mark.parametrize("answers", [
    [None],
    [{}],
    [{"status": None}],
    [{"status": 5}],
    [[], "x", {"status": ["CommitFailed"]}],
], ids=["null", "empty", "null-status", "number", "mixed"])
def test_answers_without_a_status_are_polled_until_the_time_is_up(store, capsys, answers):
    """No string status is no news: it keeps asking, and at the deadline it hands over to Partner Center."""
    store.api.answers[("GET", STATUS)] = InTurn(answers)
    assert store.run() == 0
    assert sum(store.clock.sleeps) == script.STATUS_FOR_S
    assert not store.api.to("DELETE", NEW)
    assert _printed(capsys).splitlines()[-1].startswith(
        f"::notice::Submitted {PACKAGE_NAME} to the Microsoft Store; its status is unknown.")


def test_a_status_that_comes_after_answers_without_one_is_shown(store, capsys):
    store.api.answers[("GET", STATUS)] = InTurn([None, {"status": 5}, {"status": "PreProcessing"}])
    assert store.run() == 0
    assert len(store.api.to("GET", STATUS)) == 3
    assert "its status is PreProcessing." in _printed(capsys)


@pytest.mark.parametrize("text", ["::warning::x", "a\n::warning::x", "a\r::x", "a\r\n::x", "a\x85::x",
                                  "a" + chr(0x2028) + "::x", "a" + chr(0x2029) + "::x", "a\x0b::x", "a\x1c::x",
                                  ":::x", "::::", "\t::x", " ::x"])
def test_shown_text_cant_start_a_workflow_command(text):
    line = script.shown(text)
    assert len(f"::error::{line}".splitlines()) == 1  # one line, by any line break Python knows
    assert not line.startswith("::")


def test_shown_text_is_cut_to_a_short_line():
    assert script.shown("x" * 1000) == "x" * (script.SHOWN_MAX - 1) + "…"
    assert script.shown("x" * script.SHOWN_MAX) == "x" * script.SHOWN_MAX
    assert script.shown("  a \n\n b\t") == "a b" and script.shown(None) == "None"


# --------------------------------------------------------------------------------------------------------------- #
# Input checks: before any call
# --------------------------------------------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", [
    "wholagged-0.10.2-x64.msix",  # three numbers
    "wholagged-0.10.2.1-x64.msix",  # the Store keeps the fourth number
    "wholagged-0.10.2.0.0-x64.msix",
    "wholagged-0.10.2.0-arm64.msix",
    "wholagged-0.10.2.0-x64.msixbundle",
    "wholagged-0.10.2.0-x64.msix.zip",
    "wholagged-0.10.2.0-x64.MSIX",
    "Wholagged-0.10.2.0-x64.msix",
    "xwholagged-0.10.2.0-x64.msix",
    "dota-netcheck-0.10.2.0-x64.msix",
    "wholagged-0.10.12345.0-x64.msix",
    "wholagged-0.10.-2.0-x64.msix",
    "wholagged-0.10.+2.0-x64.msix",
    "wholagged-0.10. 2.0-x64.msix",
    "wholagged-0.1\N{ARABIC-INDIC DIGIT ZERO}.2.0-x64.msix",  # \d would take it, and int() reads it as 0
    "wholagged-0.10.\N{FULLWIDTH DIGIT TWO}.0-x64.msix",
    "wholagged-*-x64.msix",  # the job's glob matched nothing
    "wholagged-0.10.2.0-x64.msix\n",
    "wholagged-00.10.2.0-x64.msix",  # leading zeros: never a name make_msix.py writes, though int() reads 0.10.2
    "wholagged-0.010.2.0-x64.msix",
    "wholagged-0.10.02.0-x64.msix",
    "wholagged-0.10.2.00-x64.msix",
])
def test_a_package_name_that_isnt_make_msixs_stops_before_any_call(store, capsys, name):
    assert store.run(store.package.parent / name) == 1
    assert store.api.calls == []
    printed = _printed(capsys)
    assert printed.startswith("::error::not a wholagged package name: ") and len(printed.splitlines()) == 1


@pytest.mark.parametrize("ref", ["v0.10.1", "v0.10.20", "v0.1.2", "0.10.2", "V0.10.2", "v0.10.2.0", "v0.10.2-rc1",
                                 "refs/tags/v0.10.2", "main", "", None])
def test_a_ref_that_isnt_the_packages_tag_stops_before_any_call(store, monkeypatch, capsys, ref):
    if ref is None:
        monkeypatch.delenv("GITHUB_REF_NAME")
    else:
        monkeypatch.setenv("GITHUB_REF_NAME", ref)
    assert store.run() == 1
    assert store.api.calls == []
    assert f"::error::the package is {PACKAGE_NAME}, but the ref is " in _printed(capsys)


def test_a_missing_package_stops_before_any_call(store, capsys):
    store.package.unlink()
    assert store.run() == 1
    assert store.api.calls == []
    assert _printed(capsys).strip() == f"::error::no such file: {PACKAGE_NAME}"


NOT_GUIDS = ["", "common", "organizations", TENANT.replace("-", ""), "{" + TENANT + "}", TENANT + "\n", " " + TENANT,
             TENANT + "/oauth2/v2.0/token?x=", "../" + TENANT, TENANT + "/..", "https://evil.example/", "evil.example#",
             TENANT[:-1] + "g", TENANT + "0", TENANT[:-1] + "\N{FULLWIDTH DIGIT ONE}"]


@pytest.mark.parametrize("variable", ["ENTRA_TENANT_ID", "ENTRA_CLIENT_ID"])
@pytest.mark.parametrize("value", [*NOT_GUIDS, None])
def test_ids_that_arent_guids_stop_before_any_call(store, monkeypatch, capsys, variable, value):
    """The tenant goes into the token URL's path: a slash, `..` or a whole URL must never get there."""
    if value is None:
        monkeypatch.delenv(variable)
    else:
        monkeypatch.setenv(variable, value)
    assert store.run() == 1
    assert store.api.calls == []
    assert "::error::ENTRA_TENANT_ID and ENTRA_CLIENT_ID must be GUIDs" in _printed(capsys)


def _listing_problems() -> dict[str, tuple[dict[str, str | list[str] | None], str]]:
    """What can be wrong with a listing file: the changes that make it so, and what the error says after the language."""
    captions = ".md: every caption holds 1 to 200 characters"
    problems = {
        "fewer captions than screenshots": ({CAPTIONS: ["One"]}, ": 2 screenshots but 1 captions"),
        "more captions than screenshots": ({CAPTIONS: ["One", "Two", "Three"]}, ": 2 screenshots but 3 captions"),
        "a caption over 200 characters": ({CAPTIONS: ["One", "c" * 201]}, captions),
        "an empty caption": ({CAPTIONS: ["One", ""]}, captions),
        "a blank caption": ({CAPTIONS: ["One", "  "]}, captions),
    }
    one, other = "One\nTwo", "Three\nFour"  # either would do alone, as a text, as a list and as the two captions
    for heading in ("Description", "Search terms", CAPTIONS):
        error = f".md: '{heading}' needs exactly one text block"
        problems |= {
            f"{heading}: two text blocks": ({heading: f"{one}\n```\n\n```text\n{other}"}, error),
            f"{heading}: twice in the file": ({heading: f"{one}\n```\n\n## {heading}\n\n```text\n{other}"}, error),
        }
    for heading, (_, most) in TEXTS.items():
        error = f".md: '{heading}' must hold 1 to {most} characters"
        problems |= {
            f"{heading}: missing": ({heading: None}, error),
            f"{heading}: empty": ({heading: ""}, error),
            f"{heading}: blanks": ({heading: "  \n "}, error),
            f"{heading}: too long": ({heading: "x" * (most + 1)}, error),
        }
    for heading, (_, most, longest) in LISTS.items():
        error = f".md: '{heading}' must hold 1 to {most} lines of 1 to {longest} characters"
        problems |= {
            f"{heading}: missing": ({heading: None}, error),
            f"{heading}: empty": ({heading: ""}, error),
            f"{heading}: too many lines": ({heading: ["x"] * (most + 1)}, error),
            f"{heading}: an empty line between items": ({heading: ["One", "", "Two"]}, error),
            f"{heading}: a blank line between items": ({heading: ["One", "  ", "Two"]}, error),
            f"{heading}: an item too long": ({heading: ["One", "x" * (longest + 1)]}, error),
        }
    return problems


LISTING_PROBLEMS = _listing_problems()


@pytest.mark.parametrize("language", ["en-us", "ru-ru"])
@pytest.mark.parametrize("problem", LISTING_PROBLEMS)
def test_a_listing_problem_in_any_language_stops_before_any_call(store, capsys, problem, language):
    """Nothing in the Store is ever blanked, cut or guessed at: a field that is missing, empty, over Partner Center's
    limit or in the file twice is an error, which names the file and the field."""
    changes, error = LISTING_PROBLEMS[problem]
    _write_listing(store.folder, language, changes)
    assert store.run() == 1
    assert store.api.calls == []
    assert _printed(capsys) == f"::error::{language}{error}\n"


# A sample of every kind the script refuses but surrogates, which no UTF-8 file can hold. Written by name or number: none
# may hide in this file either.
UNSEEN = {
    "a tab": "\t",
    "an escape": chr(0x1B),
    "a C1 control": chr(0x85),
    "a bidi control": "\N{RIGHT-TO-LEFT OVERRIDE}",
    "a zero-width space": "\N{ZERO WIDTH SPACE}",
    "a soft hyphen": "\N{SOFT HYPHEN}",
    "a byte order mark": "\N{ZERO WIDTH NO-BREAK SPACE}",
    "a line separator": "\N{LINE SEPARATOR}",
    "a paragraph separator": "\N{PARAGRAPH SEPARATOR}",
    "a private-use character": chr(0xE000),
}
PLACES = {  # one field of each kind, and the character somewhere else in each
    "inside a text": ("Description", lambda character: f"One{character}two"),
    "after an item": ("Product features", lambda character: ["One", f"Two{character}"]),
    "before a caption": (CAPTIONS, lambda character: [f"{character}One", "Two"]),
}


@pytest.mark.parametrize("heading, put", PLACES.values(), ids=PLACES)
@pytest.mark.parametrize("character", UNSEEN.values(), ids=UNSEEN)
def test_a_control_or_invisible_character_stops_before_any_call(store, capsys, character, heading, put):
    """No review of the file would show it, and the Store page would carry it. The error doesn't repeat it either."""
    _write_listing(store.folder, "hy-am", {heading: put(character)})
    assert store.run() == 1
    assert store.api.calls == []
    assert _printed(capsys) == f"::error::hy-am.md: '{heading}' holds a control or an invisible character\n"


def test_the_letters_and_signs_of_the_three_languages_go_out_as_they_are(store):
    """A no-break space too: it is a blank, not a hidden character."""
    seen = "• 10–20\N{NO-BREAK SPACE}վայրկյան. «Ո՞ւմ կողմից է» — «Чья это сторона?», №1, “lag”…"
    _write_listing(store.folder, "hy-am", {"Description": f"{seen}\n\n{seen}", "Product features": [seen, "Two"],
                                           CAPTIONS: ["One", seen]})
    assert store.run() == 0
    changes = {"hy-am": {"description": f"{seen}\n\n{seen}", "features": [seen, "Two"]}}
    assert _sent_texts(store) == _expected_texts(store, changes)
    assert _sent_image(store, "hy-am", PNGS[-1])["description"] == seen


def test_a_language_without_screenshots_stops_before_any_call(store, capsys):
    for image in (store.folder / "screenshots" / "hy-am").glob("*.png"):
        image.unlink()
    assert store.run() == 1
    assert store.api.calls == []
    assert _printed(capsys).strip() == "::error::hy-am: 0 screenshots but 2 captions"


@pytest.mark.parametrize("variable", ["ACTIONS_ID_TOKEN_REQUEST_URL", "ACTIONS_ID_TOKEN_REQUEST_TOKEN"])
def test_a_job_without_id_token_write_stops_before_any_call(store, monkeypatch, capsys, variable):
    monkeypatch.delenv(variable)
    assert store.run() == 1
    assert store.api.calls == []
    assert "::error::no OIDC token: the job needs `permissions: id-token: write`" in _printed(capsys)


@pytest.mark.parametrize("answer", [None, {}, {"value": ""}, {"value": 5}, ["x"]])
def test_no_oidc_token_stops_before_entra_id(store, answer):
    store.api.answers[("GET", OIDC)] = answer
    assert store.run() == 1
    assert store.api.sent() == [("GET", OIDC)]


@pytest.mark.parametrize("answer", [None, {}, {"access_token": ""}, {"access_token": None}, {"error": "x"}])
def test_no_access_token_stops_before_the_store_api(store, answer):
    store.api.answers[("POST", TOKEN)] = answer
    assert store.run() == 1
    assert store.api.sent() == [("GET", OIDC), ("POST", TOKEN)]


# --------------------------------------------------------------------------------------------------------------- #
# The helpers
# --------------------------------------------------------------------------------------------------------------- #
@pytest.mark.parametrize("text, version", [
    ("0.10.0.0", (0, 10, 0)), ("1.2.3.4", (1, 2, 3)), ("123456789.0.0.0", (123456789, 0, 0)),
    ("0.10.0", None), ("0.10.0.0.0", None), ("", None), (None, None), (10, None), ("0.10.x.0", None),
    ("0.1\N{ARABIC-INDIC DIGIT ZERO}.0.0", None), ("\N{FULLWIDTH DIGIT ZERO}.10.0.0", None),
    ("0.10.0.\N{SUPERSCRIPT TWO}", None), ("+1.2.3.4", None), ("-1.2.3.4", None), (" 1.2.3.4", None),
    ("1.2.3.4 ", None), ("1..3.4", None), ("1234567890.0.0.0", None), ("1_0.2.3.4", None),
])
def test_store_version_reads_four_ascii_numbers_only(text, version):
    assert script.store_version(text) == version


@pytest.mark.parametrize("name, version", [
    ("wholagged-0.10.2.0-x64.msix", (0, 10, 2)), ("wholagged-1.0.0.0-x64.msix", (1, 0, 0)),
    ("wholagged-0.0.0.0-x64.msix", (0, 0, 0)), ("wholagged-1234.5678.9012.0-x64.msix", (1234, 5678, 9012)),
    ("wholagged-9999.10.100.0-x64.msix", (9999, 10, 100)),
])
def test_package_version_reads_make_msixs_file_name(tmp_path, name, version):
    assert script.package_version(tmp_path / "sub" / name) == version


@pytest.mark.parametrize("name", ["wholagged-0.10.2-x64.msix", "wholagged-0.10.2.0-x64.msi", "wholagged-.10.2.0-x64.msix",
                                  "wholagged-0.1\N{ARABIC-INDIC DIGIT ZERO}.2.0-x64.msix", "wholagged-01.0.0.0-x64.msix",
                                  "wholagged-0.10.10000.0-x64.msix", "wholagged-0.10.0010.0-x64.msix"])
def test_package_version_refuses_anything_else(name):
    with pytest.raises(script.SubmitError, match="not a wholagged package name"):
        script.package_version(Path(name))


@pytest.mark.parametrize("submission, notes", [
    (None, None), ([], None), ({}, None), ({"listings": []}, None), ({"listings": {"en-us": {}}}, None),
    ({"listings": {"en-us": {"baseListing": None}}}, None), ({"listings": {"en-us": {"baseListing": {}}}}, None),
    ({"listings": {"en-us": {"baseListing": {"releaseNotes": None}}}}, None),
    ({"listings": {"en-us": {"baseListing": {"releaseNotes": 5}}}}, None),
    ({"listings": {"hy-am": {"baseListing": {"releaseNotes": "x"}}}}, None),
    ({"listings": {"en-us": {"baseListing": {"releaseNotes": " Notes \n"}}}}, "Notes"),
    ({"listings": {"En-Us": {"baseListing": {"releaseNotes": "Notes"}}}}, "Notes"),
])
def test_release_notes_reads_a_listings_whats_new_or_nothing(submission, notes):
    assert script.release_notes(submission, "en-us") == notes


@pytest.mark.parametrize("theirs, ours, same", [
    ("One\n\n• Two", "One\n\n• Two", True),
    ("One\r\n\r\n• Two\r\n", "One\n\n• Two", True), ("One\r\r• Two", "One\n\n• Two", True),  # any line ends
    ("One \t\nTwo  ", "One\nTwo", True), ("\n One\nTwo\n\n", "One\nTwo", True),  # blanks at them and around the text
    (["One ", "Two\r\n"], ["One", "Two"], True),
    ("One\n  Two", "One\nTwo", False), ("One  two", "One two", False), ("one", "One", False),  # all else counts
    ("One\nTwo", "One Two", False), ("One\n\nTwo", "One\nTwo", False), ("One", "One\nTwo", False),
    (["Two", "One"], ["One", "Two"], False), (["One"], ["One", "Two"], False), (["One", "Two"], ["One"], False),
    (["One\nTwo"], ["One", "Two"], False), (["one"], ["One"], False),
])
def test_same_overlooks_line_ends_and_the_blanks_at_them_only(theirs, ours, same):
    assert script.same(theirs, ours) is same


def test_blanks_around_a_text_or_an_item_are_not_sent(store):
    _write_listing(store.folder, "en-us", {"Description": "  One\n  Two \n", "Search terms": ["  ping test ", "lag  "]})
    texts, _ = script.listing("en-us")
    assert texts == {**_ours("en-us"), "description": "One\n  Two", "keywords": ["ping test", "lag"]}


class Opened:
    """urlopen's stand-in: records each request and gives `answer` (bytes) or raises it."""

    def __init__(self, answer: bytes | BaseException = b"") -> None:
        self.answer, self.requests = answer, []

    def __call__(self, req, timeout=None):
        self.requests.append((req, timeout))
        if isinstance(self.answer, BaseException):
            raise self.answer
        return io.BytesIO(self.answer)


@pytest.mark.parametrize("url", ["http://manage.devcenter.microsoft.com/v1.0/my", "file:///etc/passwd",
                                 "ftp://blob.example/x", "//blob.example/x", "blob.example/x", "javascript:x", ""])
def test_request_refuses_anything_but_https(monkeypatch, url):
    opened = Opened()
    monkeypatch.setattr(script.OPENER, "open", opened)
    with pytest.raises(script.SubmitError, match="refusing a non-HTTPS URL"):
        script.request("GET", url, token="t")  # noqa: S106 - a fake token
    assert opened.requests == []


def test_request_sends_json_with_the_token_and_reads_json(monkeypatch):
    opened = Opened(b'{"id": "1"}')
    monkeypatch.setattr(script.OPENER, "open", opened)
    answer = script.request("PUT", f"{API}/submissions/1", token="tok", body={"a": "é"})  # noqa: S106 - a fake token
    assert answer == {"id": "1"}
    [(req, timeout)] = opened.requests
    assert req.get_method() == "PUT" and req.full_url == f"{API}/submissions/1" and timeout == script.HTTP_TIMEOUT_S
    assert json.loads(req.data) == {"a": "é"}
    assert dict(req.header_items()) == {"User-agent": script.USER_AGENT, "Accept": "application/json",
                                        "Authorization": "Bearer tok", "Content-type": "application/json"}


def test_request_sends_a_form_without_a_token(monkeypatch):
    opened = Opened(b'{"x": 1}')
    monkeypatch.setattr(script.OPENER, "open", opened)
    script.request("POST", TOKEN, form={"a": "b c", "d": "api://x"})
    [(req, _)] = opened.requests
    assert req.data == b"a=b+c&d=api%3A%2F%2Fx"
    assert dict(req.header_items()) == {"User-agent": script.USER_AGENT, "Accept": "application/json",
                                        "Content-type": "application/x-www-form-urlencoded"}


def test_request_sends_raw_data_with_its_own_headers(monkeypatch):
    opened = Opened(b"")
    monkeypatch.setattr(script.OPENER, "open", opened)
    assert script.request("PUT", f"{UPLOAD}?{UPLOAD_QUERY}", data=b"zip", timeout=7,
                          headers={"x-ms-blob-type": "BlockBlob"}) is None  # an empty answer
    [(req, timeout)] = opened.requests
    assert req.data == b"zip" and timeout == 7 and req.get_header("Authorization") is None
    assert req.get_header("X-ms-blob-type") == "BlockBlob"


@pytest.mark.parametrize("answer, result", [(b"", None), (b" \n", None), (b"[1]", [1]), (b'"x"', "x")])
def test_request_gives_the_answers_json(monkeypatch, answer, result):
    monkeypatch.setattr(script.OPENER, "open", Opened(answer))
    assert script.request("GET", API) == result


def test_request_refuses_an_answer_that_isnt_json(monkeypatch):
    monkeypatch.setattr(script.OPENER, "open", Opened(b"<html>"))
    with pytest.raises(script.SubmitError, match="the answer isn't JSON"):
        script.request("GET", API)


def test_an_http_error_names_the_path_but_never_the_query(monkeypatch):
    url = f"{UPLOAD}?{UPLOAD_QUERY}"
    error = urllib.error.HTTPError(url, 403, "Forbidden", Message(), io.BytesIO(b"AuthorizationFailure\n::warning::x"))
    monkeypatch.setattr(script.OPENER, "open", Opened(error))
    with pytest.raises(script.ApiError) as raised:
        script.request("PUT", url, data=b"zip")
    assert raised.value.status == 403
    assert str(raised.value) == f"PUT {urllib.parse.urlsplit(UPLOAD).path}: HTTP 403 AuthorizationFailure : :warning: :x"


@pytest.mark.parametrize("error", [urllib.error.URLError(ConnectionRefusedError(111, "refused")), TimeoutError("slow"),
                                   ConnectionResetError(104, "reset")])
def test_a_network_error_is_one_line_without_the_query(monkeypatch, error):
    monkeypatch.setattr(script.OPENER, "open", Opened(error))
    with pytest.raises(script.SubmitError) as raised:
        script.request("PUT", f"{UPLOAD}?{UPLOAD_QUERY}")
    assert not isinstance(raised.value, script.ApiError)
    message = str(raised.value)
    assert message.startswith(f"PUT {urllib.parse.urlsplit(UPLOAD).path}: ") and "sig=" not in message
    assert len(message.splitlines()) == 1


UPLOAD_PATH = urllib.parse.urlsplit(UPLOAD).path
# Errors whose own text holds a secret: http.client repeats a refused URL or header value in it.
LEAKY_ERRORS = {
    "invalid-url": http.client.InvalidURL(
        f"URL can't contain control characters. '{UPLOAD_PATH}?{UPLOAD_QUERY}' (found at least ' ')"),
    "header": ValueError(f"Invalid header value b'Bearer {STORE_TOKEN}\\n'"),
    "status-line": http.client.BadStatusLine(f"HTTP/1.1 {STORE_TOKEN}"),
    "incomplete": http.client.IncompleteRead(STORE_TOKEN.encode()),
    "disconnected": http.client.RemoteDisconnected(f"closed after {UPLOAD_QUERY}"),
    "url-error-os": urllib.error.URLError(OSError(f"no route for {UPLOAD}?{UPLOAD_QUERY}")),
}


@pytest.mark.parametrize("error", LEAKY_ERRORS.values(), ids=LEAKY_ERRORS)
def test_an_error_whose_text_holds_a_secret_is_named_by_its_type_only(monkeypatch, error):
    monkeypatch.setattr(script.OPENER, "open", Opened(error))
    with pytest.raises(script.SubmitError) as raised:
        script.request("PUT", f"{UPLOAD}?{UPLOAD_QUERY}", token=STORE_TOKEN, data=b"zip")
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    assert str(raised.value) == f"PUT {UPLOAD_PATH}: {type(reason).__name__}"


def test_a_url_error_with_words_of_its_own_hides_them(monkeypatch):
    """urllib's own reasons ("unknown url type: …", "no host given") can hold the URL."""
    monkeypatch.setattr(script.OPENER, "open", Opened(urllib.error.URLError(f"no host given {UPLOAD_QUERY}")))
    with pytest.raises(script.SubmitError) as raised:
        script.request("PUT", f"{UPLOAD}?{UPLOAD_QUERY}")
    assert str(raised.value).startswith(f"PUT {UPLOAD_PATH}: ") and "SECRET" not in str(raised.value)


@pytest.mark.parametrize("error, words", [
    (urllib.error.URLError(ConnectionRefusedError(111, "Connection refused")),
     "ConnectionRefusedError (Connection refused)"),
    (urllib.error.URLError(socket.gaierror(-2, "Name or service not known")), "gaierror (Name or service not known)"),
    (urllib.error.URLError(ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")),
     "SSLCertVerificationError ([SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed)"),
    (TimeoutError(), "TimeoutError"),
    (ConnectionResetError(104, "a\n::warning::b"), "ConnectionResetError (a : :warning: :b)"),
    (OSError(), "OSError"),
    (http.client.IncompleteRead(b"x"), "IncompleteRead"),
    (urllib.error.URLError("unknown url type: x"), "URLError"),  # urllib's own words: the URL's type, never "str"
])
def test_error_words_give_the_type_and_the_oss_own_words(error, words):
    assert script.error_words(error) == words


@pytest.mark.parametrize("error", [ConnectionResetError(104, "reset"), TimeoutError(), ValueError("x"),
                                   http.client.InvalidURL("x"), urllib.error.URLError(TimeoutError())])
def test_request_words_a_network_error_as_the_fake_does(monkeypatch, error):
    """FakeStore's Down stands in for request(): both must print the same line."""
    monkeypatch.setattr(script.OPENER, "open", Opened(error))
    with pytest.raises(script.SubmitError) as real:
        script.request("GET", STATUS)
    with pytest.raises(script.SubmitError) as fake:
        FakeStore({("GET", STATUS): Down(error)})("GET", STATUS)
    assert str(real.value) == str(fake.value) and not isinstance(real.value, script.ApiError)


def test_the_waits_leave_the_job_time_to_clean_up():
    """A job GitHub stops can't delete its half-made submission (it would block the next run): the upload, the
    polling and the calls around them (the update, the commit, a last poll, a delete) fit the job's timeout."""
    workflow = (ROOT / ".github" / "workflows" / "store.yml").read_text(encoding="utf-8")
    minutes = int(re.search(r"timeout-minutes: (\d+)", workflow[workflow.index("\n  submit:\n") :])[1])
    assert script.UPLOAD_TIMEOUT_S + script.STATUS_FOR_S + 4 * script.HTTP_TIMEOUT_S <= minutes * 60
    assert script.STATUS_EVERY_S < script.STATUS_FOR_S and script.HTTP_TIMEOUT_S < script.UPLOAD_TIMEOUT_S


# --------------------------------------------------------------------------------------------------------------- #
# The committed listings, and the script itself
# --------------------------------------------------------------------------------------------------------------- #
def _manifest_languages() -> list[str]:
    root = ET.parse(MANIFEST).getroot()  # noqa: S314 - our own template
    return [r.get("Language") for r in root.iter("{http://schemas.microsoft.com/appx/manifest/foundation/windows10}Resource")]


def test_it_submits_every_language_of_the_package_english_first():
    """English decides whether a release changed the app (already_there()), so it comes first."""
    assert list(LANGUAGES) == _manifest_languages()
    assert LANGUAGES[0] == "en-us"
    assert script.WHATS_NEW == "What's new in this version" and script.CAPTIONS == "Screenshot captions"


def test_the_texts_have_the_store_apis_names_and_partner_centers_limits():
    """The script's tables against the ones written out above: a wrong name would lose a text without an error here."""
    assert script.TEXTS == TEXTS and script.LISTS == LISTS


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_field_of_the_committed_listings_is_left_out(language):
    """A field added to the files needs its name in the script's TEXTS or LISTS, or it would never reach the Store."""
    text = (STORE_FOLDER / f"{language}.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+)$", text, flags=re.MULTILINE)
    assert sorted(headings) == sorted([*script.TEXTS, *script.LISTS, script.CAPTIONS])


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_committed_listings_are_ready_to_submit(language):
    """What the job will send from packaging/store/: every text exactly as its file has it, each screenshot with its
    caption, in the order make_screenshots.py names them (a tenth image, `10-…`, would sort before the second), and
    the logos make_icons.py makes (test_icons.py checks what they show)."""
    assert script.HERE == STORE_FOLDER.resolve()
    texts, images = LISTING(language)
    fields = script.listing_fields(language)
    assert texts == {name: fields[heading].split("\n") if heading in LISTS else fields[heading]
                     for heading, name in API_NAMES.items()}
    captions = fields["Screenshot captions"].split("\n")
    assert images == [
        *((script.SCREENSHOTS / language / name, "Screenshot", caption)
          for name, caption in zip(shots.file_names(), captions, strict=True)),
        *((script.HERE / name, kind, None) for name, kind in LOGOS.items()),
    ]
    # every logo in the folder goes out: a new one needs its imageType in the script
    assert sorted(path.name for path in STORE_FOLDER.glob("*.png")) == sorted(LOGOS)


def test_the_user_agent_names_the_app():
    assert script.USER_AGENT.startswith(wholagged.APP_NAME)


def _fstrings_newer_than_3_10(source: str) -> list[tuple[int, int]]:
    """Where an f-string needs Python 3.12 (PEP 701): its own quote, a backslash or a comment inside a replacement
    field, or a line break in one of a single-quoted f-string. ast.parse's feature_version doesn't check these."""
    found, quotes = [], []  # the quote of each open f-string, innermost last
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        # an f-string's own text is inside the fields of the f-strings around it only
        outer = quotes[:-1] if token.type in (tokenize.FSTRING_MIDDLE, tokenize.FSTRING_END) else quotes
        if outer and (any(quote in token.string for quote in outer) or "\\" in token.string
                      or token.type == tokenize.COMMENT
                      or (token.type == tokenize.NL and any(len(quote) == 1 for quote in outer))):
            found.append(token.start)
        if token.type == tokenize.FSTRING_START:
            quotes = [*quotes, token.string.lstrip("fFrRbBuU")]
        elif token.type == tokenize.FSTRING_END:
            quotes = quotes[:-1]
    return found


@pytest.mark.parametrize("source, newer", [
    ('x = f"{y["a"]}"\n', True),
    ("x = f'{y['a']}'\n", True),
    ('x = f"{f"{y}"}"\n', True),
    (r'x = f"{"\n".join(y)}"' + "\n", True),
    (r"x = f'{chr(92) + '\n'}'" + "\n", True),
    ('x = f"""{y # a comment\n}"""\n', True),
    ('x = f"{y\n}"\n', True),
    ("x = f\"{y['a']}\"\n", False),
    ('x = f"{y!r:>{w}}"\n', False),
    (r'x = f"a\nb{y}"' + "\n", False),
    ('x = f"""{y["a"]}"""\n', False),
    ('x = f"""{y\n}"""\n', False),
    ("x = f\"{f'{y}'}\"\n", False),
    ('x = f"{y:%Y-%m-%d}"\n', False),
])
def test_the_fstring_check_knows_what_3_10_cant_read(source, newer):
    assert bool(_fstrings_newer_than_3_10(source)) == newer


# Library names that came after Python 3.10: a sample of what a script like this might reach for.
NEWER_NAMES = {"UTC", "batched", "file_digest", "StrEnum", "TaskGroup", "ExceptionGroup", "add_note", "full_match",
               "Self", "chdir", "from_uri", "delete_on_close", "metadata_encoding", "tomllib", "override"}


def test_the_script_runs_on_the_runners_python_3_10():
    """Job submit runs `python3 -I` on ubuntu-latest, whatever its Python is (3.10 or newer): no newer syntax, the
    standard library only (nothing else is installed), and none of a sample of newer library names."""
    source = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source, feature_version=(3, 10))
    assert _fstrings_newer_than_3_10(source) == []
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported == {"__future__", "argparse", "http.client", "json", "os", "re", "sys", "tempfile", "time",
                        "unicodedata", "urllib.error", "urllib.parse", "urllib.request", "zipfile", "pathlib"}
    names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.arg for node in ast.walk(tree) if isinstance(node, ast.keyword) and node.arg}
    assert not names & NEWER_NAMES


# --- WL-134 audit: the tenant never reaches the log, no redirect, ids checked, sizes capped, files are PNGs ------- #



@pytest.mark.parametrize("text", [
    f"AADSTS700016: Application not found in the directory '{TENANT}'.",
    f"AADSTS700016: Application not found in the directory '{TENANT.upper()}'.",
    f"tenant {TENANT.replace('-', '')} refused",
    "AADSTS500011: not found in the tenant named owner.onmicrosoft.com. Ask someone@example.org",
])
def test_shown_text_hides_guids_tenant_domains_and_mail_addresses(text):
    """GitHub masks a secret only as stored; Entra repeats the tenant in other spellings (WL-134 audit)."""
    line = script.shown(text)
    assert "[hidden]" in line
    assert TENANT not in line.lower() and TENANT.replace("-", "") not in line.lower()
    assert "onmicrosoft" not in line and "@" not in line


def test_an_entra_error_names_no_tenant_in_the_log(store, capsys):
    store.api.answers[("POST", TOKEN)] = Http(400, json.dumps({
        "error": "unauthorized_client", "error_codes": [700016],
        "error_description": f"AADSTS700016: Application with identifier '{CLIENT.upper()}' was not found in the "
                             f"directory '{TENANT.upper()}' (owner.onmicrosoft.com).",
    }))
    assert store.run() == 1
    printed = _printed(capsys)
    assert "AADSTS700016" in printed
    assert TENANT not in printed.lower() and CLIENT.lower() not in printed.lower() and "onmicrosoft" not in printed


def test_no_call_is_ever_redirected():
    """urllib follows a 3xx to http:// with the Authorization header; this opener never follows one."""
    assert any(isinstance(handler, script.NoRedirect) for handler in script.OPENER.handlers)
    req = urllib.request.Request("https://manage.devcenter.microsoft.com/x", headers={"Authorization": "Bearer t"})
    assert script.NoRedirect().redirect_request(req, None, 302, "Found", Message(), "http://evil.example/") is None


@pytest.mark.parametrize("value", ["../applications/x", "x?y=1", "x/y", "", "a" * 65, None, 5, "ⅰ"])
def test_a_submission_id_from_the_store_must_be_one(value):
    with pytest.raises(script.SubmitError, match="submission id"):
        script.checked_id(value)


def test_a_published_submission_id_that_isnt_one_is_never_put_in_a_url(store):
    store.api.answers[("GET", API)] = {"id": "x", "lastPublishedApplicationSubmission": {"id": "../../x"}}
    assert store.run() == 1
    assert ("GET", f"{API}/submissions/../../x") not in store.api.sent()


def test_request_refuses_an_answer_bigger_than_its_cap(monkeypatch):
    monkeypatch.setattr(script.OPENER, "open", Opened(b"[" + b" " * script.MAX_ANSWER_BYTES + b"]"))
    with pytest.raises(script.SubmitError, match="too big"):
        script.request("GET", "https://manage.devcenter.microsoft.com/v1.0/my")


@pytest.mark.parametrize("name", [f"screenshots/ru-ru/{PNGS[0]}", *LOGOS])
@pytest.mark.parametrize("content", [b"GIF89a", b""], ids=["gif", "empty"])
def test_an_image_that_isnt_a_png_stops_before_any_call(store, capsys, name, content):
    """The log names the file as it lies in packaging/store/."""
    (store.folder / name).write_bytes(content)
    assert store.run() == 1
    assert store.api.sent() == []
    assert _printed(capsys).strip() == f"::error::{name} is missing, a link or no PNG file"


@pytest.mark.parametrize("name", LOGOS)
def test_a_missing_logo_stops_before_any_call(store, capsys, name):
    (store.folder / name).unlink()
    assert store.run() == 1
    assert store.api.sent() == []
    assert _printed(capsys).strip() == f"::error::{name} is missing, a link or no PNG file"


@pytest.mark.parametrize("name", [f"screenshots/en-us/{PNGS[1]}", "BoxArt-2160x2160.png", "ru-ru.md"],
                         ids=["screenshot", "logo", "listing"])
def test_a_linked_image_or_listing_stops_before_any_call(store, tmp_path, name):
    """A link could send any file the runner can read. This one leads to the right file, moved: nothing but the link
    itself can stop the run."""
    linked, target = store.folder / name, tmp_path / "elsewhere"
    linked.rename(target)
    try:
        linked.symlink_to(target)
    except OSError:
        pytest.skip("this account can't create symbolic links")
    assert store.run() == 1
    assert store.api.sent() == []


# --- WL-134 review: docs-only releases during certification, dead and late statuses, line ends ---------------- #

def test_a_docs_only_release_while_the_last_one_is_certified_sends_nothing(store, capsys):
    """0.10.2 waits in certification with its text; 0.10.3 keeps that text (docs only): no red run, no POST."""
    pending = _submission(PENDING_ID, version="0.10.1.0", notes=_whats_new("en-us"))
    pending["status"] = "Certification"
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = pending
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}
    assert "the pending submission already carries this" in _printed(capsys)


def test_an_app_release_while_another_is_certified_still_stops_red(store):
    pending = _submission(PENDING_ID, version="0.10.1.0", notes="Another text")
    pending["status"] = "Certification"
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = pending
    assert store.run() == 1
    assert store.api.store_methods() == {"GET"}


def test_a_canceled_pending_submission_stops_the_run(store, capsys):
    pending = _submission(PENDING_ID, version="0.10.2.0")
    pending["status"] = "Canceled"
    store.api.answers[("GET", API)] = _app(pending=True)
    store.api.answers[("GET", PENDING)] = pending
    assert store.run() == 1
    assert "has status Canceled" in _printed(capsys)


def test_the_published_text_is_compared_whatever_its_line_ends(store, capsys):
    """Partner Center may hand the text back with other line ends or spaces: still the same text."""
    text = _whats_new("en-us")
    store.api.answers[("GET", PUBLISHED)] = _submission(PUBLISHED_ID, notes="  " + text.replace(" ", "\r\n  ", 2))
    assert store.run() == 0
    assert store.api.store_methods() == {"GET"}
    assert "is what the Store already shows" in _printed(capsys)


def test_a_late_pending_commit_status_is_polled_on(store):
    store.api.answers[("GET", STATUS)] = InTurn([{"status": "PendingCommit"}, {"status": "CommitStarted"},
                                                 {"status": "PreProcessing"}])
    assert store.run() == 0
    assert [call for call in store.api.sent() if call == ("GET", STATUS)] == [("GET", STATUS)] * 3

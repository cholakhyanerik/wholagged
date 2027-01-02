"""Send a release's MSIX to the Microsoft Store as a new submission and commit it for certification (WL-134).

Runs in `.github/workflows/store.yml`, job `submit`, with the Ubuntu image's own Python (`/usr/bin/python3 -I -S`):
standard library only, nothing installed, and code that runs on Python 3.10 or newer. The workflow holds no secret: the job's
GitHub OIDC token (environment `store-submit`, which only `v*` tags may deploy to) is exchanged for an Entra ID token of
the app linked to Partner Center with the Developer role, whose federated credential trusts exactly that environment
of this repository (DECISIONS 2026-12-20). The tenant and client IDs are environment secrets only because the tenant
names the owner's mailbox.

What it does, through the Microsoft Store submission API:
1. stops without a change when the Store already has this version (published or in a pending submission), or when
   the English "What's new" is the text the Store already shows: a docs-only release, which changes nothing for
   Store players (its notice names the listing texts that wait for the next one that does);
2. creates a submission (a copy of the last published one);
3. replaces its package with this release's MSIX, and in every listing the screenshots with
   `packaging/store/screenshots/<language>/` and their captions, the logos with `LOGOS` from `packaging/store/`
   (WL-131), and each text that isn't the one in `packaging/store/<language>.md` yet: "What's new in this
   version", the description, the short description, the features, the search terms, the copyright line and the
   license terms (WL-151);
4. uploads the package and images in one zip, updates the submission, commits it, and follows it until certification
   starts. A submission it made and couldn't commit is deleted, so a re-run starts clean.

Usage: /usr/bin/python3 -I -S packaging/store/submit.py --package <dir>/wholagged-X.Y.Z.0-x64.msix
Environment: ENTRA_TENANT_ID, ENTRA_CLIENT_ID, GITHUB_REF_NAME (vX.Y.Z), ACTIONS_ID_TOKEN_REQUEST_URL and
ACTIONS_ID_TOKEN_REQUEST_TOKEN (GitHub sets them with `id-token: write`).
Never prints a token, the upload URL (a write grant) or anything else secret.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCREENSHOTS = HERE / "screenshots"
LANGUAGES = ("en-us", "hy-am", "ru-ru")  # the package's resource languages, one listing file each

APP_ID = "9PLC0R4HZM6S"  # the Store ID, public on the Store page
API = f"https://manage.devcenter.microsoft.com/v1.0/my/applications/{APP_ID}"
API_SCOPE = "https://manage.devcenter.microsoft.com/.default"
TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"  # noqa: S105 - a URL, no password
OIDC_AUDIENCE = "api://AzureADTokenExchange"  # what Entra ID expects in a federated token
JWT_BEARER = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"
USER_AGENT = "wholagged-store-submit"

GUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
# \d takes any script's digits; a leading zero isn't a version make_msix.py writes
_PART = r"(0|[1-9][0-9]{0,3})"
PACKAGE = re.compile(rf"wholagged-{_PART}\.{_PART}\.{_PART}\.0-x64\.msix")
WHATS_NEW, CAPTIONS = "What's new in this version", "Screenshot captions"
WHATS_NEW_MAX, CAPTION_MAX = 1500, 200  # Partner Center's limits
# Every text of a listing file, by its heading: the name in the API's base listing (Microsoft Learn, "Base listing
# resource") and Partner Center's limits.
TEXTS = {  # one text: its name, the most characters
    "Description": ("description", 10_000),
    WHATS_NEW: ("releaseNotes", WHATS_NEW_MAX),
    "Short description": ("shortDescription", 1000),
    "Copyright and trademark info": ("copyrightAndTrademarkInfo", 200),
    "Additional license terms": ("licenseTerms", 10_000),
}
LISTS = {  # one item per line: its name, the most items, the most characters of one
    "Product features": ("features", 20, 200),
    "Search terms": ("keywords", 7, 40),
}
SCREENSHOT = "Screenshot"  # the `imageType` of a desktop screenshot (Microsoft Learn, "Image resource")
# The Store's logos and its 16:9 hero art (WL-174), the same files in every language (packaging/icon/make_icons.py makes
# them): each one's `imageType`. They have no caption.
LOGOS = {
    "PosterArt-1440x2160.png": "StoreLogo9x16",  # 2:3, whatever the API calls it
    "BoxArt-2160x2160.png": "StoreLogoSquare",
    "AppTileIcon-300.png": "Icon",
    "HeroArt-3840x2160.png": "PromotionalArt16x9",  # at the top of the Store's page, and in its promotions
}
Image = tuple[Path, str, str | None]  # a PNG, its imageType, and its caption if it has one
# A language's listing as it goes out: its texts by their API names, and its images
Listing = tuple[dict[str, str | list[str]], list[Image]]
# Characters nobody would see in a text: control, format (bidi, zero-width), private use, surrogate, separators
UNSEEN = ("Cc", "Cf", "Co", "Cs", "Zl", "Zp")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DEAD = ("PendingCommit", "Canceled")  # a pending submission in these never reaches players (nor one ending "Failed")

# Waits are per socket operation, kept short so a run ends well inside the job's 10 minutes; a run GitHub stops
# gets SIGINT and deletes the submission it made when it can.
HTTP_TIMEOUT_S, UPLOAD_TIMEOUT_S = 30, 180  # the zip is about 50 MB
STATUS_EVERY_S, STATUS_FOR_S = 15, 240  # certification itself takes hours; this only waits for the commit
SHOWN_MAX = 400  # characters of Microsoft's own words shown in the log


class SubmitError(Exception):
    """Something the log should say in one line; the run fails."""


class FailedStatus(SubmitError):
    """The Store reports a status ending in "Failed": the submission is dead and only blocks the next one."""


class ApiError(SubmitError):
    def __init__(self, method: str, url: str, status: int, body: str) -> None:
        # The path only: never a query, which for the upload URL is a write grant.
        super().__init__(f"{method} {shown(urllib.parse.urlsplit(url).path)}: HTTP {status} {shown(body)}")
        self.status = status


def shown(text: object) -> str:
    """Someone else's words as one short line that can't start a GitHub workflow command (`::`), with every GUID,
    tenant domain and mail address taken out: Entra's errors repeat the tenant, which names the owner's mailbox, and
    GitHub masks a secret only when it is spelled exactly as stored."""
    line = " ".join("".join(c if c.isprintable() else " " for c in str(text)).split()).replace("::", ": :")
    line = PRIVATE.sub("[hidden]", line)
    return line if len(line) <= SHOWN_MAX else line[: SHOWN_MAX - 1] + "…"


PRIVATE = re.compile(
    r"[0-9a-fA-F]{8}-?(?:[0-9a-fA-F]{4}-?){3}[0-9a-fA-F]{12}"  # a GUID, with or without dashes
    r"|[\w.-]+\.onmicrosoft\.com|[\w.+-]+@[\w-]+(?:\.[\w-]+)+",  # a tenant's domain, a mail address
    re.IGNORECASE,
)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """None of these calls is ever redirected: urllib would follow one to http:// with the Authorization header."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # the 3xx then surfaces as an HTTPError


OPENER = urllib.request.build_opener(NoRedirect)
MAX_ANSWER_BYTES = 4_000_000  # the Store's answers are a few kB
SUBMISSION_ID = re.compile(r"[0-9A-Za-z-]{1,64}")


def checked_id(value: object) -> str:
    """A submission id from the Store's answer, fit to go into a URL path (never `../` or `?`)."""
    if not isinstance(value, str) or not SUBMISSION_ID.fullmatch(value):
        raise SubmitError("the Store API's submission id isn't one")
    return value


# --------------------------------------------------------------------------------------------------------------- #
# What to send: the listing files, the screenshots and the logos in this folder
# --------------------------------------------------------------------------------------------------------------- #
def listing_fields(language: str, folder: Path = HERE) -> dict[str, str]:
    """Each `## Field` heading of `<language>.md` and the one ```text block under it (tests/test_store_listing.py)."""
    path = folder / f"{language}.md"
    if path.is_symlink():  # a link could send any file the runner can read
        raise SubmitError(f"{language}.md is a link")
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)\n", text, flags=re.MULTILINE)
    fields = {}
    for heading, body in zip(parts[1::2], parts[2::2]):
        blocks = re.findall(r"^```text\n(.*?)\n```$", body, flags=re.MULTILINE | re.DOTALL)
        if len(blocks) != 1 or heading in fields:  # of two, the last would win unnoticed
            raise SubmitError(f"{language}.md: '{heading}' needs exactly one text block")
        if any(c != "\n" and unicodedata.category(c) in UNSEEN for c in blocks[0]):
            raise SubmitError(f"{language}.md: '{heading}' holds a control or an invisible character")
        fields[heading] = blocks[0]
    return fields


def listing(language: str, folder: Path = HERE, screenshots: Path = SCREENSHOTS) -> Listing:
    """A language's texts by their API names, and its images: the screenshots with their captions, in file order, then
    the logos. A field that is missing, empty or over Partner Center's limit stops the run, and so does an image that
    is missing or no PNG: nothing in the Store is ever blanked."""
    fields, texts = listing_fields(language, folder), {}
    for heading, (name, most) in TEXTS.items():
        text = fields.get(heading, "").strip()
        if not 0 < len(text) <= most:
            raise SubmitError(f"{language}.md: '{heading}' must hold 1 to {most} characters")
        texts[name] = text
    for heading, (name, most, longest) in LISTS.items():
        items = [item.strip() for item in fields.get(heading, "").split("\n")]
        if len(items) > most or not all(0 < len(item) <= longest for item in items):
            raise SubmitError(f"{language}.md: '{heading}' must hold 1 to {most} lines of 1 to {longest} characters")
        texts[name] = items
    captions = fields.get(CAPTIONS, "").split("\n")
    shots = sorted((screenshots / language).glob("*.png"))
    if not shots or len(shots) != len(captions):
        raise SubmitError(f"{language}: {len(shots)} screenshots but {len(captions)} captions")
    if any(not caption.strip() or len(caption) > CAPTION_MAX for caption in captions):
        raise SubmitError(f"{language}.md: every caption holds 1 to {CAPTION_MAX} characters")
    images: list[Image] = [(shot, SCREENSHOT, caption) for shot, caption in zip(shots, captions)]
    images += [(folder / name, kind, None) for name, kind in LOGOS.items()]
    for path, kind, _ in images:  # uploaded as they are: never a link (it could send any file the runner can read)
        if path.is_symlink() or not path.is_file() or first_bytes(path) != PNG_SIGNATURE:
            where = path.name if kind != SCREENSHOT else f"screenshots/{language}/{path.name}"
            raise SubmitError(f"{where} is missing, a link or no PNG file")
    return texts, images


def first_bytes(path: Path, count: int = 8) -> bytes:
    with path.open("rb") as file:
        return file.read(count)


def package_version(package: Path) -> tuple[int, int, int]:
    """X.Y.Z from make_msix.py's file name `wholagged-X.Y.Z.0-x64.msix`."""
    match = PACKAGE.fullmatch(package.name)
    if not match:
        raise SubmitError(f"not a wholagged package name: {shown(package.name)}")
    return int(match[1]), int(match[2]), int(match[3])


def store_version(text: object) -> tuple[int, int, int] | None:
    """The first three numbers of a package version the Store reports ("0.10.0.0"), or None."""
    parts = str(text).split(".")
    if len(parts) != 4 or not all(p.isascii() and p.isdigit() and len(p) <= 9 for p in parts):
        return None
    return int(parts[0]), int(parts[1]), int(parts[2])


# --------------------------------------------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------------------------------------------- #
def request(method: str, url: str, *, token: str | None = None, body: object = None, form: dict | None = None,
            data: bytes | None = None, headers: dict | None = None, timeout: float = HTTP_TIMEOUT_S) -> object:
    """One HTTPS call; the answer's JSON (None when empty). Any HTTP error raises ApiError."""
    if urllib.parse.urlsplit(url).scheme != "https":
        raise SubmitError(f"refusing a non-HTTPS URL for {method}")
    head = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
    if token:
        head["Authorization"] = f"Bearer {token}"
    if body is not None:
        data, head["Content-Type"] = json.dumps(body).encode(), "application/json"
    elif form is not None:
        data, head["Content-Type"] = urllib.parse.urlencode(form).encode(), "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=head, method=method)  # noqa: S310 - https only, checked above
    path = shown(urllib.parse.urlsplit(url).path)  # the token URL holds the tenant
    try:
        with OPENER.open(req, timeout=timeout) as resp:  # never redirected (NoRedirect)
            raw = resp.read(MAX_ANSWER_BYTES + 1)
    except urllib.error.HTTPError as exc:
        try:
            text = exc.read(4000).decode("utf-8", "replace")
        except (OSError, ValueError, http.client.HTTPException):
            text = ""
        raise ApiError(method, url, exc.code, text) from exc
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise SubmitError(f"{method} {path}: {error_words(exc)}") from exc
    if len(raw) > MAX_ANSWER_BYTES:
        raise SubmitError(f"{method} {path}: the answer is too big")
    if not raw.strip():
        return None
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise SubmitError(f"{method} {path}: the answer isn't JSON") from exc


def error_words(exc: BaseException) -> str:
    """What went wrong, without the exception's own text: http.client repeats a bad header (the token) or the URL
    (the upload grant) in it. The type, and the OS's own words for a network error."""
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    if not isinstance(reason, BaseException):  # urllib's own words ("unknown url type") may repeat the URL
        reason = exc
    words = reason.strerror if isinstance(reason, OSError) else None
    return type(reason).__name__ + (f" ({shown(words)})" if isinstance(words, str) and words else "")


def github_token() -> str:
    """This job's OIDC token for Entra ID: GitHub signs it for environment `store-submit` of this repository."""
    url, bearer = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not bearer:
        raise SubmitError("no OIDC token: the job needs `permissions: id-token: write`")
    answer = request("GET", f"{url}&audience={urllib.parse.quote(OIDC_AUDIENCE, safe='')}",
                     headers={"Authorization": f"bearer {bearer}"})
    value = answer.get("value") if isinstance(answer, dict) else None
    if not isinstance(value, str) or not value:
        raise SubmitError("GitHub gave no OIDC token")
    return value


def store_token(tenant: str, client: str, assertion: str) -> str:
    """An Entra ID token for the Store API, for the app that trusts this repository's OIDC token."""
    answer = request("POST", TOKEN_URL.format(tenant=tenant), form={
        "client_id": client, "scope": API_SCOPE, "grant_type": "client_credentials",
        "client_assertion_type": JWT_BEARER, "client_assertion": assertion,
    })
    value = answer.get("access_token") if isinstance(answer, dict) else None
    if not isinstance(value, str) or not value:
        raise SubmitError("Entra ID gave no access token")
    return value


# --------------------------------------------------------------------------------------------------------------- #
# The submission
# --------------------------------------------------------------------------------------------------------------- #
def packaged_versions(submission: object) -> set[tuple[int, int, int]]:
    """The versions of the packages a submission keeps (not those it deletes)."""
    packages = submission.get("applicationPackages") if isinstance(submission, dict) else None
    versions = set()
    for package in packages if isinstance(packages, list) else []:
        if isinstance(package, dict) and package.get("fileStatus") != "PendingDelete":
            version = store_version(package.get("version"))
            if version:
                versions.add(version)
    return versions


def release_notes(submission: object, language: str) -> str | None:
    """A listing's "What's new" in a submission the Store reports, or None."""
    if not isinstance(submission, dict):
        return None
    try:
        notes = listing_of(submission, language).get("releaseNotes")
    except SubmitError:
        return None
    return " ".join(notes.split()) if isinstance(notes, str) else None  # Partner Center may change line ends


def already_there(token: str, version: tuple[int, int, int], listings: dict[str, Listing]) -> str | None:
    """Why there's nothing to do, or None. The English "What's new" decides whether a release changed the app: a
    session updates it for every release that does (finish-task), so a release whose text is the one the Store
    already shows (a docs-only release) sends nothing, not even another text of the listing that changed: the reason
    names those. A pending submission of another version stops the run: it may be the owner's work in Partner Center,
    which the API must not touch."""
    whats_new = " ".join(str(listings[LANGUAGES[0]][0]["releaseNotes"]).split())
    app = request("GET", API, token=token)
    if not isinstance(app, dict):
        raise SubmitError("the Store API's answer about the app isn't an object")
    published, pending = app.get("lastPublishedApplicationSubmission"), app.get("pendingApplicationSubmission")
    if isinstance(published, dict) and isinstance(published.get("id"), str):
        last = request("GET", f"{API}/submissions/{checked_id(published['id'])}", token=token)
        newest = max(packaged_versions(last), default=None)
        if newest and newest >= version:
            return f"the Store already offers {'.'.join(map(str, newest))}"
        if release_notes(last, LANGUAGES[0]) == whats_new:
            return (f"'{WHATS_NEW}' in {LANGUAGES[0]}.md is what the Store already shows, so this release doesn't "
                    f"change the app; update it for a release that does{left_for_later(last, listings)}")
    if isinstance(pending, dict) and isinstance(pending.get("id"), str):
        holds = request("GET", f"{API}/submissions/{checked_id(pending['id'])}", token=token)
        status = holds.get("status") if isinstance(holds, dict) else None
        # A dead one, or one never committed (a job GitHub stopped half-way), would pass as "already submitted".
        if isinstance(status, str) and (status.endswith("Failed") or status in DEAD):
            raise SubmitError(f"the pending submission {shown(pending['id'])} has status {shown(status)}: delete it "
                              "in Partner Center, then re-run this job")
        if version in packaged_versions(holds):
            return "a pending submission already holds this version"
        if release_notes(holds, LANGUAGES[0]) == whats_new:  # docs only, the last one in certification
            return (f"the pending submission already carries this '{WHATS_NEW}', so this release doesn't change the app"
                    f"{left_for_later(holds, listings)}")
        raise SubmitError(f"a submission is already in progress (id {shown(pending['id'])}): finish or delete it in "
                          "Partner Center, then re-run this job")
    return None


def listing_of(submission: dict, language: str) -> dict:
    listings, base = submission.get("listings"), None
    if isinstance(listings, dict):
        key = next((k for k in listings if isinstance(k, str) and k.lower() == language), None)
        if key and isinstance(listings[key], dict):
            base = listings[key].get("baseListing")
    if not isinstance(base, dict):
        raise SubmitError(f"the submission has no {language} listing")
    return base


def lines(text: object) -> list[str] | None:
    """A text as its lines, without the blanks and line ends the Store may hand back otherwise (a moved line still
    counts as a change); None for anything that is no text."""
    return [line.rstrip() for line in text.strip().splitlines()] if isinstance(text, str) else None


def same(theirs: object, ours: str | list[str]) -> bool:
    """Does the Store already hold this text, or this list of them in this order?"""
    if isinstance(ours, str):
        return lines(theirs) == lines(ours)
    return isinstance(theirs, list) and [*map(lines, theirs)] == [*map(lines, ours)]


def changed(base: dict, texts: dict[str, str | list[str]]) -> list[str]:
    """The API names of our texts that a listing of the Store doesn't hold."""
    return [name for name, ours in texts.items() if not same(base.get(name), ours)]


def differences(submission: dict, listings: dict[str, Listing]) -> str:
    """Our listing texts that a submission doesn't hold, for the log: "en-us (description), ru-ru (keywords)"."""
    found = []
    for language, (texts, _) in listings.items():
        try:
            names = changed(listing_of(submission, language), texts)
        except SubmitError:  # no such listing: none of ours is there
            names = list(texts)
        if names:
            found.append(f"{language} ({', '.join(names)})")
    return ", ".join(found)


def left_for_later(submission: object, listings: dict[str, Listing]) -> str:
    """The end of a "nothing to submit" reason: the listing texts a docs-only release changed, or ""."""
    waiting = differences(submission, listings) if isinstance(submission, dict) else ""
    return f". Listing texts that wait for the next release that changes the app: {waiting}" if waiting else ""


def prepare(submission: dict, package: Path, listings: dict[str, Listing]) -> dict[str, Path]:
    """Point the submission at this release's files and put in our texts where the Store's differ; returns each
    file's name in the zip and where it is."""
    packages = submission.get("applicationPackages")
    if not isinstance(packages, list):
        raise SubmitError("the submission has no package list")
    for old in packages:
        if isinstance(old, dict):
            old["fileStatus"] = "PendingDelete"
    packages.append({"fileName": package.name, "fileStatus": "PendingUpload"})
    files = {package.name: package}
    for language, (texts, images) in listings.items():
        base = listing_of(submission, language)
        base.update({name: texts[name] for name in changed(base, texts)})
        theirs = base.get("images")
        if not isinstance(theirs, list):
            theirs = base["images"] = []
        kinds = [kind for _, kind, _ in images]
        for old in theirs:  # an image of a kind we don't send stays
            if isinstance(old, dict) and old.get("imageType") in kinds:
                old["fileStatus"] = "PendingDelete"
        for path, kind, caption in images:
            name = f"{language}/{path.name}"
            image = {"fileName": name, "fileStatus": "PendingUpload", "imageType": kind}
            if caption is not None:
                image["description"] = caption
            theirs.append(image)
            files[name] = path
    return files


def upload(url: str, files: dict[str, Path]) -> None:
    """The package and images in one zip, to the submission's Azure Blob URL (a write grant, never printed)."""
    with tempfile.TemporaryDirectory() as scratch:
        archive = Path(scratch) / "submission.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as zf:  # an MSIX and PNGs are compressed already
            for name, path in files.items():
                zf.write(path, name)
        request("PUT", url, data=archive.read_bytes(), timeout=UPLOAD_TIMEOUT_S,
                headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "application/zip"})


def follow(token: str, submission_id: str, sleep=time.sleep, clock=time.monotonic) -> str:
    """The commit's status, polled until it leaves CommitStarted or the time runs out ("unknown" when the answer
    holds none). A status ending in "Failed" prints Microsoft's errors and raises FailedStatus."""
    deadline = clock() + STATUS_FOR_S
    while True:
        answer = request("GET", f"{API}/submissions/{submission_id}/status", token=token)
        fields = answer if isinstance(answer, dict) else {}
        status = fields.get("status")
        if isinstance(status, str) and status.endswith("Failed"):
            details = fields.get("statusDetails")
            errors = details.get("errors") if isinstance(details, dict) else None
            for error in errors if isinstance(errors, list) else []:
                if isinstance(error, dict):
                    print(f"::error::{shown(error.get('code'))}: {shown(error.get('details'))}")
            raise FailedStatus(f"the submission's status is {shown(status)}")
        if isinstance(status, str) and status not in ("CommitStarted", "PendingCommit"):
            return shown(status)
        if clock() >= deadline:
            return shown(status) if isinstance(status, str) else "unknown"
        sleep(STATUS_EVERY_S)


def discard(token: str, submission_id: str) -> None:
    """Delete a submission this run made and couldn't finish: left behind, it would block the next run."""
    try:
        request("DELETE", f"{API}/submissions/{submission_id}", token=token)
        print(f"Deleted the unfinished submission {submission_id}.")
    except SubmitError as exc:
        print(f"::warning::Couldn't delete the unfinished submission {submission_id}: {exc}")


def submit(token: str, package: Path, listings: dict[str, Listing], sleep=time.sleep, clock=time.monotonic) -> str:
    submission = request("POST", f"{API}/submissions", token=token)
    if not isinstance(submission, dict) or not isinstance(submission.get("id"), str):
        raise SubmitError("the Store API made no submission")
    submission_id = checked_id(submission["id"])
    upload_url = submission.pop("fileUploadUrl", None)
    try:
        if not isinstance(upload_url, str):
            raise SubmitError("the submission has no upload URL")
        print(f"New listing texts: {differences(submission, listings) or 'none'}.")
        upload(upload_url, prepare(submission, package, listings))
        request("PUT", f"{API}/submissions/{submission_id}", token=token, body=submission)
        request("POST", f"{API}/submissions/{submission_id}/commit", token=token)
    except BaseException:
        discard(token, submission_id)
        raise
    print(f"Committed submission {submission_id}.")
    # A failed status is deleted (a re-run would take the dead submission for this version, already sent); a network
    # error while polling leaves it alone, as the commit may well be on its way.
    try:
        return follow(token, submission_id, sleep, clock)
    except FailedStatus:
        discard(token, submission_id)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--package", required=True, type=Path, help="the release's wholagged-X.Y.Z.0-x64.msix")
    args = parser.parse_args(argv)
    try:
        version = package_version(args.package)
        tag = os.environ.get("GITHUB_REF_NAME", "")
        if tag != "v" + ".".join(map(str, version)):
            raise SubmitError(f"the package is {args.package.name}, but the ref is {shown(tag) or 'unset'}")
        if not args.package.is_file():
            raise SubmitError(f"no such file: {args.package.name}")
        tenant, client = os.environ.get("ENTRA_TENANT_ID", ""), os.environ.get("ENTRA_CLIENT_ID", "")
        if not GUID.fullmatch(tenant) or not GUID.fullmatch(client):
            raise SubmitError("ENTRA_TENANT_ID and ENTRA_CLIENT_ID must be GUIDs (environment store-submit's secrets)")
        listings = {language: listing(language) for language in LANGUAGES}  # checked before anything is sent
        token = store_token(tenant, client, github_token())
        reason = already_there(token, version, listings)
        if reason:
            print(f"::notice::Nothing to submit: {reason}.")
            return 0
        status = submit(token, args.package, listings)
    except SubmitError as exc:
        print(f"::error::{exc}")
        return 1
    print(f"::notice::Submitted {args.package.name} to the Microsoft Store; its status is {status}. Certification "
          "takes a few hours; Partner Center shows its progress.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

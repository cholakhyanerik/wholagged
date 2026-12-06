"""The MSIX package's inputs (WL-82), checked offline without the Windows SDK: the manifest template, the
resource config and `packaging/windows/make_msix.py`'s helpers. Packing itself needs makeappx (Windows)."""

from __future__ import annotations

import ast
import fnmatch
import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import wholagged
from wholagged.checks import CHECKS
from wholagged.locales import LANGUAGE_LABELS, en, hy, ru
from wholagged.report import MARKS

ROOT = Path(__file__).parents[1]
MSIX = ROOT / "packaging" / "windows" / "msix"
_spec = importlib.util.spec_from_file_location("make_msix", ROOT / "packaging" / "windows" / "make_msix.py")
make_msix = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_msix)

NS = {
    "m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
    "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
    "uap3": "http://schemas.microsoft.com/appx/manifest/uap/windows10/3",
    "desktop": "http://schemas.microsoft.com/appx/manifest/desktop/windows10",
    "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities",
}


def _manifest(**identity: str) -> ET.Element:
    return ET.fromstring(make_msix.manifest({**make_msix.TEST_IDENTITY, **identity}).encode("utf-8"))  # noqa: S314 - our template


def test_the_app_asks_only_for_the_internet():
    """internetClient, plus runFullTrust, which every packaged desktop program needs; nothing else."""
    caps = _manifest().find("m:Capabilities", NS)
    assert [(c.tag, c.get("Name")) for c in caps] == [
        (f"{{{NS['m']}}}Capability", "internetClient"),
        (f"{{{NS['rescap']}}}Capability", "runFullTrust"),
    ]


def test_the_start_menu_entry_runs_the_window_and_the_alias_the_terminal_program():
    app = _manifest().find("m:Applications/m:Application", NS)
    assert app.get("Executable") == f"{wholagged.APP_NAME}.exe"
    assert app.get("EntryPoint") == "Windows.FullTrustApplication"
    ext = app.find("m:Extensions/uap3:Extension", NS)
    assert ext.get("Category") == "windows.appExecutionAlias"
    assert ext.get("Executable") == wholagged.CLI_PROGRAM == "wholagged-cli.exe"
    aliases = [a.get("Alias") for a in ext.iterfind("uap3:AppExecutionAlias/desktop:ExecutionAlias", NS)]
    assert aliases == [wholagged.CLI_PROGRAM]


def test_the_tiles_are_transparent_because_the_icon_has_its_own_plate():
    visual = _manifest().find("m:Applications/m:Application/uap:VisualElements", NS)
    assert visual.get("BackgroundColor") == "transparent"
    assert visual.get("Description") == "ms-resource:Description"


def _logo_names() -> list[str]:
    root = _manifest()
    visual = root.find("m:Applications/m:Application/uap:VisualElements", NS)
    return [root.findtext("m:Properties/m:Logo", namespaces=NS), visual.get("Square150x150Logo"), visual.get("Square44x44Logo")]


@pytest.mark.parametrize("logo", _logo_names())
def test_every_logo_the_manifest_names_has_qualified_files(logo):
    """The manifest names `Assets\\X.png`; only `X.scale-100.png` and the like exist, which resources.pri maps."""
    folder, name = logo.split("\\")
    stem, suffix = name.rsplit(".", 1)
    files = sorted(p.name for p in (MSIX / folder).glob(f"{stem}.*.{suffix}"))
    assert f"{stem}.scale-100.{suffix}" in files and f"{stem}.scale-200.{suffix}" in files
    assert not (MSIX / folder / name).exists()  # an unqualified file would shadow the qualified ones


def test_the_declared_languages_are_the_apps_three():
    languages = [r.get("Language") for r in _manifest().iterfind("m:Resources/m:Resource", NS)]
    assert languages == [lang.lower() for lang in make_msix.LANGUAGES] == ["en-us", "hy-am", "ru-ru"]
    assert {tag.split("-")[0] for tag in make_msix.LANGUAGES} == set(LANGUAGE_LABELS)  # a new UI language too
    for messages in make_msix.LANGUAGES.values():
        assert messages["app.subtitle"].strip()


def test_the_package_runs_on_windows_10_1809_and_later():
    """Qt 6 supports Windows 10 1809 and later, and 1809 is the first with full MSIX support."""
    family = _manifest().find("m:Dependencies/m:TargetDeviceFamily", NS)
    assert family.get("Name") == "Windows.Desktop" and family.get("MinVersion") == "10.0.17763.0"


def test_identity_and_version():
    identity = _manifest().find("m:Identity", NS)
    assert identity.get("Name") == "wholagged.LocalTest" and identity.get("Publisher") == "CN=wholagged-local-test"
    assert identity.get("Version") == make_msix.msix_version(wholagged.__version__)
    assert identity.get("ProcessorArchitecture") == "x64"
    store = _manifest(identity_name="12345Pub.wholagged", publisher="CN=ABCD-1234", publisher_display_name="A & B")
    assert store.find("m:Identity", NS).get("Publisher") == "CN=ABCD-1234"
    assert store.findtext("m:Properties/m:PublisherDisplayName", namespaces=NS) == "A & B"  # escaped, then read back


@pytest.mark.parametrize("value", ['CN="Acme, LLC", C=AM', 'x" Version="9.9.9.9', "it's <ours>", "a\tb"])
def test_every_value_is_escaped_for_an_attribute(value):
    """A quoted CN is a normal certificate subject; nothing may break out of its attribute."""
    identity = _manifest(publisher=value, identity_name=value).find("m:Identity", NS)
    assert identity.get("Publisher") == identity.get("Name") == value
    assert identity.get("Version") == make_msix.msix_version(wholagged.__version__)


def test_the_store_identity_is_never_written_in_the_repo():
    """Partner Center's publisher names the owner (rule 9): the template keeps placeholders only."""
    text = (MSIX / "AppxManifest.xml").read_text(encoding="utf-8")
    assert re.search(r'<Identity Name="\{identity_name\}" Publisher="\{publisher\}"', text)
    assert "<PublisherDisplayName>{publisher_display_name}</PublisherDisplayName>" in text


@pytest.mark.parametrize(
    ("version", "expected"),
    [("0.9.2", "0.9.2.0"), ("1.0", "1.0.0.0"), ("1.0.0rc1", "1.0.0.0"), ("2.10.3.7", "2.10.3.0"), ("3", "3.0.0.0")],
)
def test_msix_version_has_four_numbers_and_a_zero_revision(version, expected):
    assert make_msix.msix_version(version) == expected


def test_a_placeholder_without_a_value_stops_the_build(monkeypatch, tmp_path):
    template = tmp_path / "AppxManifest.xml"
    template.write_text('<Package Name="{identity_name}" X="{typo}"/>', encoding="utf-8")
    monkeypatch.setattr(make_msix, "TEMPLATE", template)
    with pytest.raises(SystemExit, match="typo"):
        make_msix.manifest(make_msix.TEST_IDENTITY)


def test_resw_escapes_the_description():
    root = ET.fromstring(make_msix.resw("a < b & c").encode("utf-8"))  # noqa: S314 - text made here
    assert root.findtext("data[@name='Description']/value") == "a < b & c"


def test_priconfig_indexes_the_logos_and_the_strings_from_one_folder():
    index = ET.parse(MSIX / "priconfig.xml").getroot().findall("index")  # noqa: S314 - a file of this repo
    assert len(index) == 1 and index[0].get("root") == index[0].get("startIndexAt") == "\\"
    assert {c.get("type").lower() for c in index[0].iter("indexer-config")} == {"resw", "folder"}


# main() offline: a fake build folder, and the SDK tools replaced by a recorder.
def _fake_app(folder: Path, *, machine: int = make_msix.X64) -> Path:
    """Two programs with a PE header naming `machine`, a library and an icon, like PyInstaller's folder."""
    header = bytearray(0x48)
    header[0x3C:0x40] = (0x40).to_bytes(4, "little")
    header[0x40:0x46] = b"PE\0\0" + machine.to_bytes(2, "little")
    for program in (f"{wholagged.APP_NAME}.exe", wholagged.CLI_PROGRAM):
        (folder / program).parent.mkdir(parents=True, exist_ok=True)
        (folder / program).write_bytes(bytes(header))
    (folder / "_internal" / "wholagged" / "icons").mkdir(parents=True)
    (folder / "_internal" / "python315.dll").write_bytes(b"MZ")
    (folder / "_internal" / "wholagged" / "icons" / "wholagged-32.png").write_bytes(b"png")
    return folder


@pytest.fixture
def sdk(monkeypatch):
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(make_msix, "sdk_tool", lambda name: Path(f"{name}.exe"))
    monkeypatch.setattr(make_msix, "run", lambda *args: calls.append(tuple(map(str, args))))
    return calls


def test_main_builds_the_layout_and_keeps_the_strings_out_of_it(tmp_path, sdk):
    app, out = _fake_app(tmp_path / "dist" / "wholagged"), tmp_path / "msix out"
    assert make_msix.main(["--app", str(app), "--out", str(out)]) == 0
    layout = out / "layout"
    assert (layout / wholagged.CLI_PROGRAM).is_file() and (layout / "Assets" / "StoreLogo.scale-100.png").is_file()
    assert "{" not in (layout / "AppxManifest.xml").read_text(encoding="utf-8")
    assert not list(layout.rglob("*.resw"))  # the strings reach the package through resources.pri only
    assert sorted(p.parent.name for p in (out / "strings" / "Strings").rglob("Resources.resw")) == [
        "en-US", "hy-AM", "ru-RU",
    ]
    makepri, makeappx = sdk
    assert makepri[:2] == ("makepri.exe", "new") and makepri[makepri.index("/pr") + 1] == str(out / "strings")
    assert makeappx[:2] == ("makeappx.exe", "pack") and makeappx[makeappx.index("/d") + 1] == str(layout)
    # A second run clears its own folders: a file left from the first doesn't ship.
    (layout / "stale.txt").write_text("old", encoding="utf-8")
    assert make_msix.main(["--app", str(app), "--out", str(out)]) == 0
    assert not (layout / "stale.txt").exists()


@pytest.mark.parametrize(
    ("given", "error"),
    [
        (["--publisher", ""], "missing: --identity-name, --publisher, --publisher-display-name"),
        (["--identity-name", "1Pub.wholagged", "--publisher", "CN=X", "--publisher-display-name", " "], "display"),
        (["--identity-name", "1Pub.wholagged"], "--publisher"),
    ],
)
def test_the_store_identity_is_all_or_nothing(tmp_path, sdk, given, error):
    """An unset CI variable expands to "": the build must stop, not mix a Store name with the test publisher."""
    app = _fake_app(tmp_path / "app")
    with pytest.raises(SystemExit, match=error):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out"), *given])
    assert not sdk


def test_out_must_be_outside_the_repo_new_or_its_own(tmp_path, sdk):
    app = _fake_app(tmp_path / "app")
    with pytest.raises(SystemExit, match="inside the repo"):
        make_msix.main(["--app", str(app), "--out", str(ROOT / "msix-out")])
    with pytest.raises(SystemExit, match="contain each other"):
        make_msix.main(["--app", str(app), "--out", str(app / "out")])
    busy = tmp_path / "project"
    (busy / "strings").mkdir(parents=True)
    with pytest.raises(SystemExit, match="other files"):
        make_msix.main(["--app", str(app), "--out", str(busy)])
    assert (busy / "strings").is_dir() and not sdk and not (ROOT / "msix-out").exists()


@pytest.mark.parametrize("name", ["signing.pfx", ".env", "build.log", "_internal/notes.txt"])
def test_files_that_arent_the_builds_never_ship(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="isn't part of the build"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])


@pytest.mark.parametrize(
    "name",
    [
        "_internal/PySide6/opengl32sw.dll",
        "_internal/PySide6/OPENGL32SW.DLL",
        "opengl32sw.dll",  # anywhere, not only where the spec looks
        "_internal/PySide6/translations/qtbase_ru.qm",
        "_internal/PySide6/plugins/tls/qschannelbackend.dll",
        "_internal/ucrtbase.dll",
        "_internal/API-MS-WIN-CRT-RUNTIME-L1-1-0.DLL",
        "_internal/PySide6/api-ms-win-core-file-l1-1-0.dll",
    ],
)
def test_what_the_spec_leaves_out_never_ships_even_if_it_comes_back(tmp_path, sdk, name):
    """A new PyInstaller or Qt could bring a file back past the spec's filters (WL-83)."""
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    with pytest.raises(SystemExit, match="wholagged.spec leaves out"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert not sdk


@pytest.mark.parametrize(
    "name",
    [
        "_internal/PySide6/plugins/platforms/qwindows.dll",
        "_internal/PySide6/plugins/styles/qmodernwindowsstyle.dll",
        "_internal/opengl32.dll",  # only Qt's software OpenGL is matched, by its full name
        "_internal/otherpackage/translations/strings.dll",  # only Qt's translations
        "_internal/PySide6/Qt6Network.dll",  # linked by nothing, but it comes with QtCore's package
    ],
)
def test_the_rest_of_qt_still_ships(tmp_path, sdk, name):
    app = _fake_app(tmp_path / "app")
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    (app / name).write_bytes(b"MZ")
    assert make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "layout" / name).is_file()


def _spec_left_out() -> tuple[set[str], tuple[str, ...]]:
    """wholagged.spec's LEFT_OUT_FILES and LEFT_OUT_PREFIXES, read without running the spec."""
    spec = ast.parse((ROOT / "packaging" / "windows" / "wholagged.spec").read_text(encoding="utf-8"))
    values = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in spec.body
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "").startswith("LEFT_OUT")
    }
    return values["LEFT_OUT_FILES"], values["LEFT_OUT_PREFIXES"]


def test_everything_the_spec_leaves_out_is_refused_in_the_built_folder():
    """The spec matches PyInstaller's destinations; the built folder has them under `_internal/`."""
    files, prefixes = _spec_left_out()
    samples = [*files, *(prefix + "x.dll" for prefix in prefixes)]
    assert len(samples) == 4
    for sample in samples:
        inside = "/_internal/" + sample.lower()
        assert any(fnmatch.fnmatchcase(inside, pattern) for pattern in make_msix.NEVER_SHIPPED), sample


def test_a_build_past_its_size_budget_is_refused(tmp_path, sdk, monkeypatch):
    app = _fake_app(tmp_path / "app")
    size = sum(p.stat().st_size for p in app.rglob("*") if p.is_file())
    monkeypatch.setattr(make_msix, "APP_BUDGET_MB", size / make_msix.MB)  # exactly at the budget: fine
    assert make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")]) == 0
    monkeypatch.setattr(make_msix, "APP_BUDGET_MB", (size - 1) / make_msix.MB)
    with pytest.raises(SystemExit, match=r"over its .* MB budget"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])
    assert [call[0] for call in sdk] == ["makepri.exe", "makeappx.exe"]  # the first run's only: nothing was packed


def test_the_size_budget_leaves_room_but_not_much():
    """70.7 MB today (WL-83): room for a patch release of Qt, not for a new Qt module or a software renderer."""
    assert make_msix.APP_BUDGET_MB == 80 and make_msix.MB == 1024 * 1024


def test_links_in_the_build_folder_are_refused(tmp_path, sdk):
    app = _fake_app(tmp_path / "app")
    try:
        (app / "_internal" / "home").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("this account may not create symbolic links")
    with pytest.raises(SystemExit, match="is a link"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])


def test_only_an_x64_build_is_packed_as_x64(tmp_path, sdk):
    app = _fake_app(tmp_path / "app", machine=0xAA64)  # ARM64
    with pytest.raises(SystemExit, match="0xaa64, not x64"):
        make_msix.main(["--app", str(app), "--out", str(tmp_path / "out")])


def test_tool_output_is_readable_whatever_its_encoding():
    assert make_msix.decode("ERROR: x".encode("utf-16-le")) == "ERROR: x"
    assert make_msix.decode(b"MakeAppx : error: y") == "MakeAppx : error: y"
    assert make_msix.decode(b"") == ""


# packaging/windows/install_test.ps1 (WL-115): it runs only on a CI runner, so its names and patterns are checked here.
INSTALL_TEST = (ROOT / "packaging" / "windows" / "install_test.ps1").read_text(encoding="utf-8")


def _ps(name: str) -> str:
    """A `$Name = 'value'` or `$Name = 7` line of the script."""
    return re.search(rf"^\${name} = '?([^'\n]*)'?$", INSTALL_TEST, re.MULTILINE)[1]


def test_the_install_test_uses_the_test_identity_and_the_apps_names():
    assert _ps("Publisher") == make_msix.TEST_IDENTITY["publisher"]  # the throwaway certificate signs for it
    assert _ps("IdentityName") == make_msix.TEST_IDENTITY["identity_name"]
    assert _ps("AppId") == _manifest().find("m:Applications/m:Application", NS).get("Id")  # the Start menu entry
    assert _ps("AppName") == wholagged.APP_NAME  # the window's and the message box's title
    assert _ps("CliCommand") + ".exe" == wholagged.CLI_PROGRAM  # the app execution alias
    assert int(_ps("CheckCount")) == len(CHECKS)


def test_the_install_test_reads_what_the_terminal_program_prints():
    """Its patterns match the real marks, labels and wrong-language message, in each of the three languages."""
    marks = r"^\[(OK| ! |XX| - )\] "
    assert f"$_ -match '{marks}'" in INSTALL_TEST
    assert all(re.match(marks, f"{mark} title: summary") for mark in MARKS.values())
    for label in ("report.verdict", "report.side"):  # --lang en
        assert f"'{en.MESSAGES[label]}: '" in INSTALL_TEST
    wrong = _ps("WrongLanguage")
    for messages in (en.MESSAGES, hy.MESSAGES, ru.MESSAGES):  # in the runner's language, whichever it is
        message = messages["cli.lang_invalid"].format(value="xx", languages="hy, ru, en")
        assert re.search(wrong, message), message
        assert not re.search(wrong, messages["cli.lang_invalid"].format(value="xxl", languages="hy, ru, en"))


def test_the_install_test_never_exports_the_certificates_key():
    """No .pfx exists to leak: the key can't leave the runner's store, and only the public part is trusted."""
    assert "Export-PfxCertificate" not in INSTALL_TEST and ".Export(" not in INSTALL_TEST
    assert "-KeyExportPolicy NonExportable" in INSTALL_TEST  # the default, ExportableEncrypted, would allow it
    assert r"-CertStoreLocation Cert:\CurrentUser\My" in INSTALL_TEST and "/sha1 $cert.Thumbprint /s My" in INSTALL_TEST
    assert "X509Store]::new('TrustedPeople', 'LocalMachine')" in INSTALL_TEST
    assert "X509Certificate2]::new($cert.RawData)" in INSTALL_TEST  # the public part only
    assert "-NotAfter (Get-Date).AddDays(1)" in INSTALL_TEST


def test_the_install_test_installs_only_on_a_github_hosted_runner():
    """Its key and the machine-wide trust stay behind for a day: never on a PC of one's own or a self-hosted runner.
    Dot-sourced, it only defines its functions (WL-115 audit)."""
    main = INSTALL_TEST[INSTALL_TEST.index("if ($MyInvocation.InvocationName -ne '.') {") :]
    guard = "if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {"
    assert main.index(guard) < main.index("Install-TestPackage")
    assert "-File packaging/windows/install_test.ps1" not in INSTALL_TEST  # no ready-made command to run it locally


def test_the_install_test_finds_the_terminal_program_only_on_its_path():
    """cmd.exe looks in its current folder before PATH: a planted wholagged-cli.bat there would stand in for the
    alias (WL-115 audit)."""
    assert "$start.WorkingDirectory = (New-Item -ItemType Directory" in INSTALL_TEST  # a new, empty folder
    assert "$start.EnvironmentVariables['NoDefaultCurrentDirectoryInExePath'] = '1'" in INSTALL_TEST
    assert r'New-CleanStart "$env:SystemRoot\System32\cmd.exe" "/d /c $CommandLine"' in INSTALL_TEST  # no AutoRun
    # the window's own check with no PATH uses the same clean start
    assert "Test-Window ([Diagnostics.Process]::Start($start)) 'with no Python or uv on PATH'" in INSTALL_TEST


def test_the_install_test_is_plain_ascii_with_no_hidden_characters():
    """Windows PowerShell 5.1 reads a .ps1 without a BOM as ANSI, so a `«` or `—` in a pattern would quietly stop
    matching on the runner; so would a control character (an escape turned into a backspace). Read as bytes:
    read_text() would turn a stray carriage return into a newline."""
    data = (ROOT / "packaging" / "windows" / "install_test.ps1").read_bytes()
    assert data.isascii()
    assert not [hex(byte) for byte in data if byte < 32 and byte not in b"\t\r\n"]
    assert data.count(b"\r") == data.count(b"\r\n")  # a carriage return only as part of a line end

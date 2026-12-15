"""The user manual inside the app: each screen's help page, the contents and the PDF."""

import base64
import re
import tomllib
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from markupsafe import escape
from pypdf import PdfReader

from labra import __version__
from labra.help import service

ROOT = Path(__file__).resolve().parent.parent


def _screens(app: FastAPI) -> set[str]:
    return {
        getattr(c.endpoint, "__manual_page__", None) or ""
        for c in iter_route_contexts(app.routes)
        if isinstance(c.original_route, APIRoute)
    } - {""}


@pytest.mark.item("M25.3")
def test_every_screen_has_its_help_page_in_the_app(app: FastAPI, client: TestClient) -> None:
    screens = _screens(app)
    assert len(screens) > 20
    for name in sorted(screens):
        response = client.get(f"/manual/{name}/")
        assert response.status_code == 200, name
        assert "<h1" in response.text, name
        # Signed out, the page gets the wide column, not the narrow sign-in one.
        assert 'class="app-alone app-alone-wide"' in response.text, name


@pytest.mark.item("M25.3")
def test_every_link_between_manual_pages_opens(client: TestClient) -> None:
    targets = set()
    for page in service.pages().values():
        for href in re.findall(r'href="(/manual/[^"#]*)', page.html):
            targets.add(href)
        assert not re.search(r'href="[^"#:]*\.md', page.html), page.name
    assert targets
    for href in sorted(targets):
        assert client.get(href).status_code == 200, href


@pytest.mark.item("M25.3")
@pytest.mark.item("M25.4")
def test_links_resolve_to_the_app_or_the_documentation_site() -> None:
    link = service._link
    # Between the manual and the runbooks: inside the app.
    assert link("manual/admin/system.md", "../../runbooks/restore-from-backup.md", "#x") == (
        "/manual/runbooks/restore-from-backup/#x"
    )
    assert link("manual/admin/system.md", "../lab/worklist.md", "") == "/manual/lab/worklist/"
    assert link("manual/admin/system.md", "alerts-and-checks.md", "") == (
        "/manual/admin/alerts-and-checks/"
    )
    assert link("runbooks/disk-full.md", "../manual/admin/system.md", "") == "/manual/admin/system/"
    assert (
        link("runbooks/disk-full.md", "laptop-dead.md", "#a") == "/manual/runbooks/laptop-dead/#a"
    )
    # Anything else the app doesn't carry: the documentation site.
    assert link("runbooks/disk-full.md", "../install/laptop.md", "#4-docker") == (
        "https://premdon009.github.io/labra/install/laptop/#4-docker"
    )
    assert link("manual/admin/system.md", "../../ENTERPRISE_CHECKLIST.md", "") == (
        "https://premdon009.github.io/labra/ENTERPRISE_CHECKLIST/"
    )


def _runbooks() -> list[str]:
    nav = tomllib.loads((ROOT / "zensical.toml").read_text())["project"]["nav"]
    paths = next(entry["Runbooks"] for entry in nav if "Runbooks" in entry)
    return [p.removesuffix(".md") for p in paths]


@pytest.mark.item("M25.4")
def test_every_runbook_opens_inside_the_app(client: TestClient) -> None:
    runbooks = _runbooks()
    assert len(runbooks) >= 6
    assert {p.name for p in service.pages().values() if p.section == "Runbooks"} == set(runbooks)
    for name in runbooks:
        response = client.get(f"/manual/{name}/")
        assert response.status_code == 200, name
        assert "<h1" in response.text, name
    restore = service.pages()["runbooks/restore-from-backup"]
    assert restore.title == "Restore from backup"
    assert 'href="/manual/admin/backups-and-restore/"' in restore.html


@pytest.mark.item("M25.4")
def test_the_contents_lists_the_runbooks(client: TestClient) -> None:
    html = client.get("/manual/").text
    assert "<h2>Runbooks</h2>" in html
    for name in _runbooks():
        assert f'href="/manual/{name}/"' in html, name


@pytest.mark.item("M25.3")
def test_the_contents_lists_every_page_in_the_site_order(client: TestClient) -> None:
    html = client.get("/manual/").text
    titles = [p.title for p in service.pages().values()]
    positions = [html.index(f">{escape(t)}</a>") for t in titles]
    assert positions == sorted(positions)
    assert 'href="/manual/labra-manual.pdf"' in html


@pytest.mark.item("M25.3")
@pytest.mark.parametrize("name", ["nowhere", "../../pyproject", "admin/../../README", "_template"])
def test_only_manual_pages_are_served(client: TestClient, name: str) -> None:
    assert client.get(f"/manual/{name}/").status_code == 404


def _png(path: Path) -> bytes:
    from PIL import Image

    Image.new("RGB", (4, 3), "white").save(path)
    return path.read_bytes()


@pytest.mark.item("M25.5")
def test_a_manual_picture_is_served_to_anyone(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "img").mkdir()
    data = _png(tmp_path / "img" / "admin-catalog.png")
    (tmp_path / "img" / "notes.txt").write_text("not a picture")
    (tmp_path / "secret.png").write_bytes(data)
    monkeypatch.setattr(service, "manual_dir", lambda: tmp_path)
    response = client.get("/manual/img/admin-catalog.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == data
    for name in ["notes.txt", "missing.png", "Admin-Catalog.png", "..%2Fsecret.png", "x.png.txt"]:
        assert client.get(f"/manual/img/{name}").status_code == 404, name
    assert service.image_path("../secret.png") is None


@pytest.mark.item("M25.5")
@pytest.mark.item("M25.6")
def test_pictures_in_a_page_point_at_the_apps_picture_route() -> None:
    _, html = service.render("manual/admin/catalog.md", "![The catalog](../img/admin-catalog.png)")
    assert 'src="/manual/img/admin-catalog.png"' in html
    _, html = service.render("runbooks/disk-full.md", "![x](../manual/img/admin-system.png)")
    assert 'src="/manual/img/admin-system.png"' in html
    # A picture outside the manual's img/ folder is left alone.
    _, html = service.render("manual/admin/catalog.md", "![x](../../img/other.png)")
    assert 'src="../../img/other.png"' in html
    # A link to a picture, as the list of every screen has, opens it from the app too.
    _, html = service.render("manual/screens.md", "[System](img/admin-system.png)")
    assert 'href="/manual/img/admin-system.png"' in html


IMAGE_REF = re.compile(r"!\[[^\]]*\]\(([^)\s]+\.png)\)")


@pytest.mark.item("M25.5")
def test_every_picture_named_in_the_manual_exists_and_every_picture_is_used() -> None:
    manual = ROOT / "docs" / "manual"
    named = set()
    for page in manual.rglob("*.md"):
        if page.name.startswith("_"):  # the page template, left out of the site
            continue
        for target in IMAGE_REF.findall(page.read_text()):
            path = (page.parent / target).resolve()
            assert path.is_file(), f"{page.relative_to(ROOT)}: {target}"
            assert path.parent == manual / "img", f"{page.relative_to(ROOT)}: {target}"
            assert service.IMAGE_NAME.fullmatch(path.name), path.name
            named.add(path.name)
    assert {p.name for p in (manual / "img").glob("*")} == named


@pytest.mark.item("M25.5")
def test_the_manual_pdf_carries_the_pictures_inside_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "img").mkdir()
    data = _png(tmp_path / "img" / "admin-catalog.png")
    monkeypatch.setattr(service, "manual_dir", lambda: tmp_path)
    uri = service._data_uri("admin-catalog.png")
    assert uri.startswith("data:image/png;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == data
    # One that isn't there stays a link, which the PDF refuses and reports.
    assert service._data_uri("missing.png") == "/manual/img/missing.png"


@pytest.mark.item("M25.3")
def test_the_help_button_and_alt_h_open_this_screens_page_inside_the_app(
    client: TestClient,
) -> None:
    html = client.get("/login").text
    assert re.search(
        r'<a [^>]*href="/manual/getting-started/login/"[^>]*data-shortcut="alt\+h"', html
    )


@pytest.mark.item("M25.3")
def test_the_manual_pdf_holds_every_page_and_fetches_nothing(client: TestClient) -> None:
    service.manual_pdf.cache_clear()
    response = client.get("/manual/labra-manual.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    text = " ".join(p.extract_text() or "" for p in PdfReader(BytesIO(response.content)).pages)
    text = re.sub(r"\s+", " ", text)
    assert __version__ in text
    for page in service.pages().values():
        assert page.title in text, page.title
    assert "Restore from backup" in text
    pictures = list((ROOT / "docs" / "manual" / "img").glob("*.png"))
    assert pictures
    reader = PdfReader(BytesIO(response.content))
    assert sum(len(p.images) for p in reader.pages) >= len(pictures)


SAMPLE_REF = re.compile(r"\]\(([^)\s]*files/[^)\s]+)\)")


@pytest.mark.item("W66")
def test_a_sample_pdf_is_served_to_anyone(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "files").mkdir()
    data = b"%PDF-1.7\n%synthetic\n%%EOF\n"
    (tmp_path / "files" / "sample-bill.pdf").write_bytes(data)
    (tmp_path / "files" / "notes.txt").write_text("not a sample")
    (tmp_path / "secret.pdf").write_bytes(data)
    monkeypatch.setattr(service, "manual_dir", lambda: tmp_path)
    response = client.get("/manual/files/sample-bill.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == data
    for name in ["notes.txt", "missing.pdf", "Sample-Bill.pdf", "..%2Fsecret.pdf", "x.pdf.txt"]:
        assert client.get(f"/manual/files/{name}").status_code == 404, name
    assert service.file_path("../secret.pdf") is None


@pytest.mark.item("W66")
def test_sample_links_point_at_the_app_and_the_printed_manual_at_the_site() -> None:
    _, html = service.render(
        "manual/reports/releasing.md", "[a report](../files/sample-report.pdf)"
    )
    assert 'href="/manual/files/sample-report.pdf"' in html
    _, html = service.render("manual/reports/releasing.md", "[x](../../files/other.pdf)")
    assert 'href="../../files/other.pdf"' in html
    linked = '<a href="/manual/files/sample-bill.pdf">a bill</a>'
    printed = service.SERVED_FILE.sub(lambda m: f'href="{service.SITE}manual/files/{m[1]}"', linked)
    assert printed == f'<a href="{service.SITE}manual/files/sample-bill.pdf">a bill</a>'


@pytest.mark.item("W66")
def test_every_sample_pdf_named_in_the_manual_exists_and_every_sample_is_used(
    client: TestClient,
) -> None:
    manual = ROOT / "docs" / "manual"
    named = set()
    for page in manual.rglob("*.md"):
        if page.name.startswith("_"):
            continue
        for target in SAMPLE_REF.findall(page.read_text()):
            path = (page.parent / target).resolve()
            assert path.is_file(), f"{page.relative_to(ROOT)}: {target}"
            assert path.parent == manual / "files", f"{page.relative_to(ROOT)}: {target}"
            assert path.read_bytes().startswith(b"%PDF-"), path.name
            assert path.stat().st_size < 200_000, f"{path.name} is too big for the manual"
            named.add(path.name)
    assert named and {p.name for p in (manual / "files").glob("*")} == named
    page = client.get("/manual/reports/releasing/").text
    assert 'href="/manual/files/sample-report-abnormal.pdf"' in page


@pytest.mark.item("W66")
def test_the_printed_manual_links_the_samples_on_the_site(client: TestClient) -> None:
    service.manual_pdf.cache_clear()
    reader = PdfReader(BytesIO(client.get("/manual/labra-manual.pdf").content))
    links = {
        str(annot.get_object().get("/A", {}).get("/URI", ""))
        for p in reader.pages
        for annot in p.get("/Annots", []) or []
    }
    assert f"{service.SITE}manual/files/sample-report.pdf" in links
    assert not any(link.startswith("/manual/files/") for link in links)

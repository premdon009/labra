"""The About page and the website's address at the foot of every screen."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from labra import SITE_URL, SOURCE_URL, __version__
from labra.core.registry import Platform
from tests.frontdesk import sign_in


@pytest.mark.item("W90")
@pytest.mark.parametrize("username", ["anil", "priya", "suresh", "meera", "b3desk"])
def test_everyone_signed_in_sees_the_version_and_where_labra_lives(
    seeded: Session, platform: Platform, db_client: TestClient, username: str
) -> None:
    sign_in(db_client, username)
    page = db_client.get("/about")
    assert page.status_code == 200
    html = page.text
    assert "<h1>About Labra</h1>" in html
    assert f"<dd>{__version__}</dd>" in html
    assert f'href="{SITE_URL}" target="_blank" rel="noopener"' in html
    assert f'href="{SOURCE_URL}" target="_blank" rel="noopener"' in html
    assert "MIT" in html
    assert 'href="/manual/labra-manual.pdf"' in html


@pytest.mark.item("W90")
def test_the_about_page_needs_signing_in(seeded: Session, db_client: TestClient) -> None:
    db_client.cookies.clear()
    page = db_client.get("/about", follow_redirects=False)
    assert page.status_code in {303, 401}
    assert __version__ not in page.text


@pytest.mark.item("W90")
def test_every_screen_links_to_about_and_the_website(
    seeded: Session, platform: Platform, db_client: TestClient
) -> None:
    sign_in(db_client, "priya")
    foot = db_client.get("/").text.split('<footer class="app-foot">', 1)[1].split("</footer>")[0]
    assert f"Labra {__version__}" in foot
    assert 'href="/about"' in foot
    assert f'href="{SITE_URL}" target="_blank" rel="noopener"' in foot

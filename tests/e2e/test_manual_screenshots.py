"""The screenshot script against the app in a real browser: two pictures that need no day's
work, at the size the manual uses, and how it frames a screen.

Needs Postgres and a Chromium installed with `uv run playwright install chromium`. Without
the browser the test is skipped with the reason "no browser for e2e tests".
"""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from PIL import Image
from sqlalchemy import Engine

from tests.e2e.conftest import NO_BROWSER, VIEWPORT, sign_in
from tests.test_manual_screenshots import shots

if TYPE_CHECKING:
    from playwright.sync_api import FloatRect, Page


@pytest.mark.e2e
@pytest.mark.item("M25.2")
def test_the_script_takes_pictures_at_the_manuals_size(
    live_url: str, committed_engine: Engine, tmp_path: Path
) -> None:
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as tools:
        try:
            tools.chromium.launch().close()
        except Error:
            pytest.skip(NO_BROWSER)
    names = {"getting-started-login", "admin-system"}
    taken = shots.take(live_url, committed_engine, tmp_path, names)
    assert {p.stem for p in taken} == names
    for path in taken:
        with Image.open(path) as picture:
            assert picture.size == (VIEWPORT["width"], VIEWPORT["height"])
            assert picture.mode == "P"  # saved in 256 colours


@pytest.mark.e2e
@pytest.mark.item("W59")
def test_the_new_visit_picture_shows_the_visit_fields(page: "Page") -> None:
    """At the manual's size the sticky foot covers the visit fields until the page is
    scrolled; the picture is framed so it shows them, and the phone above them. As in the
    day, a new number has been looked up, so its message sits above the fields."""
    from playwright.sync_api import expect

    sign_in(page)
    page.goto("/frontdesk/visits/new")
    # The number is looked up twice: once by Enter and once by the pause after typing. While a
    # lookup runs, "Searching…" pushes the fields down, so both have to be back before measuring.
    lookups: list[str] = []
    page.on(
        "requestfinished",
        lambda request: (
            lookups.append(request.url) if "/visits/new/patient" in request.url else None
        ),
    )
    page.locator("#f-phone").focus()
    page.keyboard.type("9000000099")
    page.keyboard.press("Enter")
    for _ in range(200):
        if len(lookups) >= 2:
            break
        page.wait_for_timeout(50)
    assert len(lookups) >= 2, lookups
    expect(page.locator("#phone-busy")).to_be_hidden()
    expect(page.locator("#patient-match")).to_contain_text("No patient here")
    shots.frame(page, shots.SHOTS["frontdesk-new-visit"].heading)

    def box(selector: str) -> "FloatRect":
        found = page.locator(selector).bounding_box()
        assert found is not None, selector
        return found

    foot = box(".visit-foot")
    for field in ("#referrer-open", "#f-collection_mode", "#f-promised_at"):
        assert box(field)["y"] + box(field)["height"] <= foot["y"], field
    assert box("#f-phone")["y"] >= 0

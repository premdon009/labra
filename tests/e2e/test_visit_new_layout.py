"""The New visit screen keeps still while a search runs, at the counter laptop's size.

Needs Postgres and a Chromium installed with `uv run playwright install chromium`; without the
browser the test is skipped.
"""

from typing import TYPE_CHECKING

import pytest

from tests.e2e.conftest import sign_in

if TYPE_CHECKING:
    from playwright.sync_api import Page

# Each "Searching…" indicator, and the element right below the row it sits in.
INDICATORS = [
    ("#phone-busy", "#patient-match"),
    ("#code-busy", "#code-match"),
    ("#referrer-busy", "#referrer-list"),
]


def _top(page: "Page", selector: str) -> float:
    found = page.locator(selector).bounding_box()
    assert found is not None, selector
    return found["y"]


@pytest.mark.e2e
@pytest.mark.item("W62")
@pytest.mark.parametrize(("indicator", "below"), INDICATORS)
def test_a_running_search_moves_nothing_below_it(page: "Page", indicator: str, below: str) -> None:
    sign_in(page)
    page.goto("/frontdesk/visits/new")
    if indicator == "#referrer-busy":
        page.click("#referrer-open")
        page.locator("#referrer-picker").wait_for(state="visible")
    before = _top(page, below)

    # htmx puts this class on the indicator while its request runs.
    page.evaluate(f"document.querySelector('{indicator}').classList.add('htmx-request')")
    assert page.locator(indicator).is_visible()
    assert _top(page, below) == pytest.approx(before, abs=0.5)

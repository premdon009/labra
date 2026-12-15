"""Screens that must line up and fit at the counter laptop's size, 1366 x 657.

Needs Postgres and a Chromium installed with `uv run playwright install chromium`; without the
browser the test is skipped.
"""

from typing import TYPE_CHECKING

import pytest

from tests.e2e.conftest import VIEWPORT, sign_in

if TYPE_CHECKING:
    from playwright.sync_api import FloatRect, Page


def _box(page: "Page", selector: str) -> "FloatRect":
    found = page.locator(selector).bounding_box()
    assert found is not None, selector
    return found


@pytest.mark.e2e
@pytest.mark.item("W58")
def test_the_collect_controls_share_a_top_and_a_height(page: "Page") -> None:
    sign_in(page)
    page.goto("/frontdesk/collect")
    who, number = _box(page, "#f-collected_by"), _box(page, "#f-sample_no")
    assert who["y"] == pytest.approx(number["y"], abs=0.5)
    assert who["height"] == pytest.approx(number["height"], abs=0.5)


@pytest.mark.e2e
@pytest.mark.item("W58")
@pytest.mark.parametrize("url", ["/admin/settings", "/admin/settings/currency"])
def test_the_settings_table_fits_the_screen(page: "Page", url: str) -> None:
    sign_in(page, "anil")
    page.goto(url)
    table = _box(page, "table:has(input[name=key])")
    assert table["x"] + table["width"] <= VIEWPORT["width"]
    assert page.evaluate("document.documentElement.scrollWidth") <= VIEWPORT["width"]
    # A long setting label wraps rather than squeezing the value fields to a sliver.
    widths = page.locator(".setting-rows :is(.input, .select)").evaluate_all(
        "els => els.map(e => e.getBoundingClientRect().width)"
    )
    assert widths
    assert min(widths) >= 320

"""The screenshot script against the app in a real browser: two pictures that need no day's
work, at the size the manual uses.

Needs Postgres and a Chromium installed with `uv run playwright install chromium`. Without
the browser the test is skipped with the reason "no browser for e2e tests".
"""

from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import Engine

from tests.e2e.conftest import NO_BROWSER, VIEWPORT
from tests.test_manual_screenshots import shots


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

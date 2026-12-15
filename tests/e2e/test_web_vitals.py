"""Web vitals on a slow counter laptop over a branch link: the main screens and the docs site.

Each page loads in Chromium at 1366 x 657 with the CPU slowed four times and the network cut to
a branch's link to the main lab (10 Mbit/s down, 5 up, 40 ms each way), then gets one click.
A page fails past Google's "good" lines: largest contentful paint 2.5 s, cumulative layout
shift 0.1, and interaction to next paint 200 ms (here the slowest interaction, as a page with a
handful of interactions counts it).

Each test records what it measured as the `vitals` property in the gate's JUnit report.
Marked serial: the gate runs it after the parallel tests, so other tests don't eat its CPU.
"""

import functools
import http.server
import json
import shutil
import subprocess
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from labra.seed import DEMO_PASSWORD
from tests.e2e.conftest import NO_BROWSER, VIEWPORT

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Page

ROOT = Path(__file__).resolve().parents[2]
CPU_SLOWDOWN = 4
BRANCH_LINK = {
    "offline": False,
    "latency": 40,
    "downloadThroughput": 10_000_000 / 8,
    "uploadThroughput": 5_000_000 / 8,
}
GOOD = {"lcp": 2500.0, "cls": 0.1, "inp": 200.0}

# Collected from the moment the page starts, before any of its own scripts.
OBSERVE = """
window.__vitals = {lcp: 0, cls: 0, inp: 0};
new PerformanceObserver((list) => {
  for (const e of list.getEntries()) __vitals.lcp = Math.max(__vitals.lcp, e.startTime);
}).observe({type: "largest-contentful-paint", buffered: true});
new PerformanceObserver((list) => {
  for (const e of list.getEntries()) if (!e.hadRecentInput) __vitals.cls += e.value;
}).observe({type: "layout-shift", buffered: true});
new PerformanceObserver((list) => {
  for (const e of list.getEntries()) {
    if (e.interactionId) __vitals.inp = Math.max(__vitals.inp, e.duration);
  }
}).observe({type: "event", buffered: true, durationThreshold: 16});
"""

# Who opens each screen: the front desk's, the bench's, the signatory's and the owner's.
SCREENS = {
    "priya": [
        "/",
        "/frontdesk/visits/new",
        "/frontdesk/patients",
        "/frontdesk/collect",
        "/frontdesk/bills",
    ],
    "suresh": ["/lab/receive", "/lab/worklist"],
    "meera": ["/reports"],
    "anil": ["/owner/daily", "/admin/catalog"],
}
DOCS = ["/", "/manual/", "/manual/frontdesk/new-visit/", "/manual/screens/"]


@pytest.fixture
def browser() -> Iterator["Browser"]:
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as tools:
        try:
            found = tools.chromium.launch()
        except Error:
            pytest.skip(NO_BROWSER)
        yield found
        found.close()


def slow_page(browser: "Browser", base_url: str) -> "Page":
    context = browser.new_context(viewport=VIEWPORT, base_url=base_url)  # type: ignore[arg-type]
    context.add_init_script(OBSERVE)
    context.set_default_timeout(30_000)
    page = context.new_page()
    cdp = context.new_cdp_session(page)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": CPU_SLOWDOWN})
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", BRANCH_LINK)
    return page


def measure(page: "Page", url: str) -> dict[str, float]:
    page.goto(url, wait_until="load")
    page.wait_for_timeout(300)
    page.locator("h1").first.click()
    # Event timings arrive after the next frame paints.
    page.wait_for_timeout(500)
    return page.evaluate("window.__vitals")


def over(measured: dict[str, dict[str, float]]) -> list[str]:
    return [
        f"{url}: {name} {value:g} > {GOOD[name]:g}"
        for url, vitals in measured.items()
        for name, value in vitals.items()
        if value > GOOD[name]
    ]


@pytest.mark.e2e
@pytest.mark.serial
@pytest.mark.item("W74")
def test_the_main_screens_are_fast_on_a_slow_laptop(
    browser: "Browser", live_url: str, record_testsuite_property: Callable[[str, object], None]
) -> None:
    measured: dict[str, dict[str, float]] = {}
    for user, urls in SCREENS.items():
        page = slow_page(browser, live_url)
        page.goto("/login")
        page.fill("[name=username]", user)
        page.fill("[name=password]", DEMO_PASSWORD)
        page.keyboard.press("Enter")
        page.wait_for_url("**/")
        for url in urls:
            measured[url] = measure(page, url)
        page.context.close()
    record_testsuite_property("vitals-app", json.dumps(measured))
    assert all(v["lcp"] > 0 for v in measured.values()), measured
    assert not over(measured), measured


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def docs_url() -> Iterator[str]:
    """The docs site, as the docs stage builds it, on a local port."""
    site = ROOT / "site"
    if not (site / "index.html").exists():
        uv = shutil.which("uv") or "uv"
        subprocess.run([uv, "run", "zensical", "build"], cwd=ROOT, check=True)
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(site))
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


@pytest.mark.e2e
@pytest.mark.serial
@pytest.mark.item("W74")
def test_the_docs_site_is_fast_on_a_slow_laptop(
    browser: "Browser", docs_url: str, record_testsuite_property: Callable[[str, object], None]
) -> None:
    page = slow_page(browser, docs_url)
    measured = {url: measure(page, url) for url in DOCS}
    record_testsuite_property("vitals-docs", json.dumps(measured))
    assert all(v["lcp"] > 0 for v in measured.values()), measured
    assert not over(measured), measured

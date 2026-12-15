"""Retake the screenshots in the user manual from a fresh demo lab.

Starts a throwaway Postgres (with testcontainers, as the tests do) or uses `--database-url`
(an empty database), loads the demo data, serves the app on a free local port and works
through a day at the lab in Chromium: three visits, samples collected and received, results
with a critical value, a test sent to an outside lab, reports released, handed over and
amended. It writes docs/manual/img/<name>.png at the counter laptop's size (1366 x 657).

    uv run python scripts/gen_manual_screenshots.py              # every picture
    uv run python scripts/gen_manual_screenshots.py --only admin-system lab-worklist
    uv run python scripts/gen_manual_screenshots.py --check      # SHOTS matches the pages
    uv run python scripts/gen_manual_screenshots.py --pdfs       # the sample PDFs instead

`--pdfs` seeds the demo day (`labra seed --with-day`) and saves a released report, an abnormal
one and a bill with money due as docs/manual/files/<name>.pdf, as their users download them.

Needs Docker (or `--database-url`) and `uv run playwright install chromium`. Only the demo
data is ever on screen: made-up people and numbers.
"""

import argparse
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from playwright.sync_api import Page

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "docs" / "manual"
IMG = MANUAL / "img"
FILES = MANUAL / "files"
# A common counter laptop: 1366x768 with the browser's own bars taken off.
VIEWPORT = {"width": 1366, "height": 657}
PASSWORD = "demo-password-1"  # noqa: S105  the demo seed's, synthetic
POSTGRES_IMAGE = os.environ.get("LABRA_TEST_POSTGRES_IMAGE", "docker.io/library/postgres:18")
# Where a page asks for its picture: the placeholder, or the picture once it is taken.
PLACEHOLDER = re.compile(r"<!-- screenshot: ([a-z0-9-]+)\.png")
PICTURE = re.compile(r"!\[[^\]]*\]\((?:\.\./)*img/([a-z0-9-]+)\.png\)")
# A sample PDF a page links to.
SAMPLE_LINK = re.compile(r"\]\((?:\.\./)*files/([a-z0-9-]+)\.pdf\)")


@dataclass(frozen=True)
class Shot:
    """One picture: the screen it shows (its route), who is signed in, and the address to
    open once the day is done. Without an address, the day's steps take it on the way."""

    route: str
    user: str | None
    url: str = ""
    heading: str = ""  # a heading to scroll to the top first
    day: bool = True  # False: the demo data alone is enough, no day needed
    press: str = ""  # a key to press once the screen is open, nothing focused


SHOTS: dict[str, Shot] = {
    # Getting started
    "getting-started-login": Shot("/login", None, "/login", day=False),
    "getting-started-screen-layout": Shot("/", "priya", "/"),
    "getting-started-change-password": Shot(
        "/account/password", "priya", "/account/password", day=False
    ),
    "getting-started-help": Shot("/manual/", None, "/manual/", day=False),
    "getting-started-about": Shot("/about", "priya", "/about", day=False),
    "getting-started-keyboard-shortcuts": Shot(
        "/frontdesk/visits/new", "priya", "/frontdesk/visits/new", day=False, press="?"
    ),
    "getting-started-a-day-at-the-lab": Shot(
        "/frontdesk/visits/{visit_id}", "priya", "/frontdesk/visits/{visit1}"
    ),
    # Front desk
    # Scrolled to the patient, so the visit fields sit above the sticky foot, not under it.
    "frontdesk-new-visit": Shot("/frontdesk/visits/new", "priya", heading="Patient"),
    "frontdesk-find-patient": Shot("/frontdesk/patients", "priya", "/frontdesk/patients"),
    "frontdesk-patient-history": Shot(
        "/reports/patients/{patient_id}", "priya", "/reports/patients/{patient2}"
    ),
    "frontdesk-bills-and-receipts": Shot("/frontdesk/bills", "priya", "/frontdesk/bills"),
    "frontdesk-dues-and-payments": Shot("/frontdesk/dues", "priya", "/frontdesk/dues"),
    "frontdesk-labels": Shot(
        "/frontdesk/visits/{visit_id}/labels", "priya", "/frontdesk/visits/{visit1}/labels"
    ),
    "frontdesk-referrers": Shot("/frontdesk/referrers", "priya", "/frontdesk/referrers"),
    # Lab
    "lab-receiving-samples": Shot("/lab/receive", "suresh"),
    "lab-worklist": Shot("/lab/worklist", "suresh"),
    "lab-entering-results": Shot("/lab/visits/{visit_id}", "suresh"),
    "lab-calculated-values": Shot("/lab/visits/{visit_id}", "suresh"),
    "lab-critical-values": Shot("/lab/critical", "meera", "/lab/critical"),
    "lab-outsourcing": Shot("/lab/outsourcing", "suresh", "/lab/outsourcing"),
    # Reports
    "reports-releasing": Shot("/reports/visits/{visit_id}", "meera"),
    "reports-options": Shot(
        "/reports/visits/{visit_id}", "meera", "/reports/visits/{visit1}", heading="Preview"
    ),
    "reports-print-vs-digital": Shot("/reports/{report_id}", "priya", "/reports/{report1}"),
    "reports-delivery": Shot(
        "/reports/{report_id}", "priya", "/reports/{report1}", heading="Hand over"
    ),
    "reports-amended": Shot("/reports/visits/{visit_id}", "meera", "/reports/visits/{visit2}"),
    # Owner
    "owner-daily-collection": Shot("/owner/daily", "anil", "/owner/daily"),
    "owner-dues-pending-outsourcing": Shot("/owner/dues", "anil", "/owner/dues"),
    # Admin
    "admin-branches": Shot("/admin/branches", "anil", "/admin/branches", day=False),
    "admin-catalog": Shot("/admin/catalog", "anil", "/admin/catalog"),
    "admin-currency": Shot(
        "/admin/settings/currency", "anil", "/admin/settings/currency", day=False
    ),
    "admin-external-labs": Shot("/admin/external-labs", "anil", "/admin/external-labs"),
    "admin-letterhead": Shot("/admin/letterheads", "anil", "/admin/letterheads", day=False),
    "admin-methods": Shot(
        "/admin/catalog/tests/{test_id}/methods", "anil", "/admin/catalog/tests/{lipid}/methods"
    ),
    "admin-prices": Shot("/admin/prices", "anil", "/admin/prices"),
    "admin-reference-ranges": Shot("/admin/catalog/ranges", "meera"),
    "admin-settings": Shot("/admin/settings", "anil", "/admin/settings", day=False),
    "admin-starter-catalog": Shot(
        "/admin/catalog/starter", "anil", "/admin/catalog/starter", day=False
    ),
    "admin-system": Shot("/admin/system", "anil", "/admin/system", day=False),
    "admin-users-and-roles": Shot("/admin/users", "anil", "/admin/users", day=False),
}

# The day's patients: phone, name, sex, age, test codes, paid now and how.
PATIENTS = [
    ("9000000050", "Asha Demo", "F", "34", ["fbs", "lipid", "urine", "vitd"], "1000", "upi"),
    ("9000000051", "Ravi Sample", "M", "58", ["fbs", "lipid"], "200", "cash"),
    ("9000000052", "Kiran Example", "M", "9", ["urine"], "", "cash"),
]
# Results by visit (1-based) and test code: the parameters typed, the rest worked out.
RESULTS = {
    1: {"fbs": {"GLUF": "112"}, "lipid": {"TC": "210", "TG": "160", "HDL": "42"}},
    2: {"fbs": {"GLUF": "450"}, "lipid": {"TC": "180", "TG": "150", "HDL": "45"}},
}
CRITICAL_GLUCOSE = "400"  # the lab's own limit, set on the day; the catalog ships none


@dataclass(frozen=True)
class Sample:
    """One sample PDF from the demo day (`labra seed --with-day`): who downloads it, the
    demo patient's phone, and whether it is the report or the bill of their visit."""

    user: str
    phone: str
    kind: str  # "report" or "bill"
    query: str = "output=digital"


SAMPLES = {
    "sample-report": Sample("meera", "9000000001", "report"),
    "sample-report-abnormal": Sample("meera", "9000000002", "report", "output=digital&dues=yes"),
    "sample-bill": Sample("priya", "9000000002", "bill"),
}


def linked_samples() -> dict[str, Path]:
    """Sample PDF name → the manual page that links to it."""
    found: dict[str, Path] = {}
    for page in sorted(MANUAL.rglob("*.md")):
        if not page.name.startswith("_"):
            for name in SAMPLE_LINK.findall(page.read_text(encoding="utf-8")):
                found[name] = page
    return found


def wanted_on_pages() -> dict[str, Path]:
    """Picture name → the manual page that asks for it."""
    found: dict[str, Path] = {}
    for page in sorted(MANUAL.rglob("*.md")):
        if page.name.startswith("_"):
            continue
        text = page.read_text(encoding="utf-8")
        for name in PLACEHOLDER.findall(text) + PICTURE.findall(text):
            found[name] = page
    return found


def check() -> list[str]:
    """Each picture a page asks for has a row in SHOTS, and each row is asked for."""
    wanted = wanted_on_pages()
    problems = [
        f"{page.relative_to(ROOT)}: no SHOTS row for {name}"
        for name, page in wanted.items()
        if name not in SHOTS
    ]
    problems += [f"SHOTS row {n}: no manual page asks for it" for n in SHOTS if n not in wanted]
    linked = linked_samples()
    problems += [
        f"{page.relative_to(ROOT)}: no SAMPLES row for {name}.pdf"
        for name, page in linked.items()
        if name not in SAMPLES
    ]
    problems += [f"SAMPLES row {n}: no manual page links to it" for n in SAMPLES if n not in linked]
    problems += [
        f"SAMPLES row {n}: docs/manual/files/{n}.pdf is missing (run --pdfs)"
        for n in SAMPLES
        if not (FILES / f"{n}.pdf").is_file()
    ]
    return problems


def optimise(path: Path) -> None:
    """A screen in 256 colours: the text stays sharp and the file a third of the size."""
    from PIL import Image

    with Image.open(path) as image:
        small = image.convert("RGB").quantize(colors=256)
    small.save(path, optimize=True)


def frame(page: "Page", heading: str = "", centre: str = "") -> None:
    """Scroll to put a heading at the top, or an element in the middle; with neither, the
    screen stays as it is."""
    if heading:
        found = page.get_by_role("heading", name=heading, exact=True).first
        found.evaluate(
            "e => { e.scrollIntoView({block: 'start', behavior: 'instant'});"
            " scrollBy({top: -24, behavior: 'instant'}); }"
        )
    if centre:
        page.locator(centre).first.evaluate(
            "e => e.scrollIntoView({block: 'center', behavior: 'instant'})"
        )


class Day:
    """The demo lab's day, driven in the browser, taking pictures on the way."""

    def __init__(self, page: "Page", engine: Engine, out: Path, names: set[str]) -> None:
        self.page = page
        self.engine = engine
        self.out = out
        self.names = names
        self.taken: list[Path] = []
        self.user: str | None = None

    # Pictures

    def snap(self, name: str, heading: str = "", centre: str = "") -> None:
        """The screen framed as its SHOTS row says, unless the step names its own heading or
        element to scroll to."""
        if name not in self.names:
            return
        shot = SHOTS[name]
        frame(self.page, heading or shot.heading, centre)
        path = self.out / f"{name}.png"
        self.page.screenshot(path=str(path))
        optimise(path)
        self.taken.append(path)

    def screens(self, ids: dict[str, str]) -> None:
        """The pictures taken by opening an address, grouped by who is signed in."""
        for name, shot in sorted(SHOTS.items(), key=lambda s: (s[1].user or "", s[0])):
            if name not in self.names or not shot.url:
                continue
            self.sign_in(shot.user)
            self.page.goto(shot.url.format(**ids))
            self.page.wait_for_load_state("networkidle")
            if shot.press:
                self.page.evaluate("document.activeElement && document.activeElement.blur()")
                self.page.keyboard.press(shot.press)
            self.snap(name)

    # People

    def sign_in(self, user: str | None) -> None:
        if user == self.user:
            return
        self.page.context.clear_cookies()
        self.user = user
        if user is None:
            return
        self.page.goto("/login")
        self.page.fill("[name=username]", user)
        self.page.fill("[name=password]", PASSWORD)
        self.page.keyboard.press("Enter")
        self.page.wait_for_url("**/")

    # Ids, for the addresses

    def ids(self) -> dict[str, str]:
        from labra.catalog.models import Test
        from labra.patients.models import Patient
        from labra.reports.models import Report
        from labra.visits.models import Visit

        found: dict[str, str] = {}
        with Session(self.engine) as db:
            test = db.scalars(select(Test.id).where(Test.code == "lipid")).first()
            if test is not None:
                found["lipid"] = str(test)
            for n, (phone, *_) in enumerate(PATIENTS, start=1):
                patient = db.scalars(select(Patient.id).where(Patient.phone == phone)).first()
                if patient is None:
                    continue
                found[f"patient{n}"] = str(patient)
                visit = db.scalars(select(Visit.id).where(Visit.patient_id == patient)).first()
                if visit is None:
                    continue
                found[f"visit{n}"] = str(visit)
                report = db.scalars(
                    select(Report.id).where(Report.visit_id == visit).order_by(Report.version)
                ).first()
                if report is not None:
                    found[f"report{n}"] = str(report)
        return found

    def order_tests(self, visit: int) -> dict[str, tuple[uuid.UUID, dict[str, uuid.UUID]]]:
        """Test code → (the visit's order line, its parameters by code)."""
        from labra.catalog.models import Test, TestParameter
        from labra.patients.models import Patient
        from labra.visits.models import OrderTest, Visit

        phone = PATIENTS[visit - 1][0]
        with Session(self.engine) as db:
            rows = db.execute(
                select(Test.code, OrderTest.id, TestParameter.code, TestParameter.id)
                .join(OrderTest, OrderTest.test_id == Test.id)
                .join(Visit, Visit.id == OrderTest.visit_id)
                .join(Patient, Patient.id == Visit.patient_id)
                .join(TestParameter, TestParameter.test_id == Test.id)
                .where(Patient.phone == phone)
            ).all()
        lines: dict[str, tuple[uuid.UUID, dict[str, uuid.UUID]]] = {}
        for test, line, parameter, parameter_id in rows:
            lines.setdefault(test, (line, {}))[1][parameter] = parameter_id
        return lines

    def samples(self) -> list[str]:
        from labra.visits.models import Sample

        with Session(self.engine) as db:
            return list(db.scalars(select(Sample.sample_no).order_by(Sample.sample_no)))

    def glucose_range(self) -> str:
        from labra.catalog.models import ReferenceRange, TestParameter

        with Session(self.engine) as db:
            found = db.scalars(
                select(ReferenceRange.id)
                .join(TestParameter, TestParameter.id == ReferenceRange.parameter_id)
                .where(TestParameter.code == "GLUF", ReferenceRange.is_active)
            ).first()
        if found is None:
            raise SystemExit("no fasting glucose range in the demo catalog")
        return str(found)

    # The day

    def run(self) -> None:
        self.catalog()
        self.visits()
        self.samples_in()
        self.results()
        self.outsource()
        self.release()
        self.amend()

    def catalog(self) -> None:
        """The lab sets a critical limit, and the signatory approves the waiting ranges."""
        self.sign_in("anil")
        self.page.goto(f"/admin/catalog/ranges/{self.glucose_range()}")
        self.page.locator("#f-critical_high").fill(CRITICAL_GLUCOSE)
        self.page.get_by_role("button", name="Save").click()
        self.page.wait_for_load_state("networkidle")
        self.sign_in("meera")
        self.page.goto("/admin/catalog/ranges")
        self.snap("admin-reference-ranges")
        for _ in range(500):
            button = self.page.get_by_role("button", name="Approve", exact=True).first
            if button.count() == 0:
                break
            button.click()
            self.page.wait_for_load_state("networkidle")

    def visits(self) -> None:
        from playwright.sync_api import expect

        self.sign_in("priya")
        page, keys = self.page, self.page.keyboard
        for n, (phone, name, sex, age, codes, paid, mode) in enumerate(PATIENTS):
            page.goto("/frontdesk/visits/new")
            page.locator("#f-phone").focus()
            keys.type(phone)
            keys.press("Enter")
            page.wait_for_load_state("networkidle")
            page.locator("#f-full_name").fill(name)
            page.locator("#f-full_name").focus()
            keys.press("Tab")
            keys.type(sex)
            page.locator("#f-age_years").fill(age)
            lines = page.locator("#visit-order .visit-lines tbody tr")
            for count, code in enumerate(codes, start=1):
                page.locator("#f-q").focus()
                keys.type(code)
                page.wait_for_load_state("networkidle")
                keys.press("Enter")
                expect(lines).to_have_count(count)
            page.locator("#f-pay_mode").select_option(mode)
            page.locator("#f-pay_amount").fill(paid)
            if mode == "upi":
                page.locator("#f-pay_reference").fill("426112345678")
            page.locator("[name=consent]").check()
            if n == 0:
                self.snap("frontdesk-new-visit")
            keys.press("Alt+KeyS")
            page.wait_for_url(re.compile(r"/frontdesk/bills/[^/]+/print"))
            page.evaluate("window.dispatchEvent(new Event('afterprint'))")
            page.wait_for_url(re.compile(r"/frontdesk/visits/[^/]+/labels"))
            page.evaluate("window.dispatchEvent(new Event('afterprint'))")
            page.wait_for_url(re.compile(r"/frontdesk/visits/[^/?]+$"))

    def samples_in(self) -> None:
        """The branch collects every sample but the last visit's; the main lab receives them."""
        from playwright.sync_api import expect

        page, keys = self.page, self.page.keyboard
        samples = self.samples()[:-1]
        self.sign_in("priya")
        page.goto("/frontdesk/collect")
        page.locator("#f-collected_by").select_option(index=1)
        for no in samples:
            page.locator("#f-sample_no").fill(no)
            keys.press("Enter")
            expect(page.locator("[role=status]").first).to_contain_text(f"Collected: {no}")
        self.sign_in("suresh")
        page.goto("/lab/receive")
        for no in samples:
            page.locator("#f-sample_no").fill(no)
            keys.press("Enter")
            page.wait_for_load_state("networkidle")
        self.snap("lab-receiving-samples")
        page.goto("/lab/worklist")
        self.snap("lab-worklist")

    def type_results(self, visit: int, tests: dict[str, dict[str, str]]) -> None:
        lines = self.order_tests(visit)
        for test, values in tests.items():
            line, parameters = lines[test]
            for parameter, value in values.items():
                self.page.locator(f"#v-{line}-{parameters[parameter]}").fill(value)
                self.page.keyboard.press("Enter")
                self.page.wait_for_load_state("networkidle")

    def inform(self, visit: int, test: str, parameter: str) -> None:
        """The critical value is phoned through, and the call recorded in its row."""
        line, parameters = self.order_tests(visit)[test]
        row = self.page.locator(f"#r-{line}-{parameters[parameter]}")
        form = row.locator("form.inform")
        form.locator("[name=informed_to]").fill("The referring doctor")
        form.locator("[name=phone]").fill("9000000099")
        form.get_by_role("button", name="Record").click()
        row.get_by_text("Informed").wait_for()

    def submit(self, visit: int, tests: list[str]) -> None:
        from playwright.sync_api import expect

        lines = self.order_tests(visit)
        for test in tests:
            foot = self.page.locator(f"#f-{lines[test][0]}")
            foot.get_by_role("button", name="Submit for verification").click()
            expect(foot).to_contain_text("Waiting for verification")

    def verify(self, visit: int, tests: list[str]) -> None:
        from playwright.sync_api import expect

        lines = self.order_tests(visit)
        self.page.goto(f"/lab/visits/{self.ids()[f'visit{visit}']}")
        for test in tests:
            foot = self.page.locator(f"#f-{lines[test][0]}")
            foot.get_by_role("button", name="Verify").click()
            expect(foot).to_contain_text("Verified by")

    def results(self) -> None:
        from playwright.sync_api import expect

        self.sign_in("suresh")
        for visit, tests in RESULTS.items():
            self.page.goto(f"/lab/visits/{self.ids()[f'visit{visit}']}")
            self.type_results(visit, tests)
            if visit == 1:
                line, parameters = self.order_tests(1)["lipid"]
                ldl = self.page.locator(f"#v-{line}-{parameters['LDL']}")
                expect(ldl).not_to_have_text("")
                self.page.evaluate("scrollTo(0, 0)")
                self.snap("lab-entering-results")
                self.snap("lab-calculated-values", centre=f"#r-{line}-{parameters['LDL']}")
            if visit == 2:
                self.inform(2, "fbs", "GLUF")
            self.submit(visit, list(tests))
        self.sign_in("meera")
        for visit, tests in RESULTS.items():
            self.verify(visit, list(tests))

    def outsource(self) -> None:
        """Vitamin D goes to an outside lab and is marked sent."""
        page = self.page
        self.sign_in("suresh")
        page.goto("/lab/outsourcing")
        line = page.locator(f"#o-{self.order_tests(1)['vitd'][0]}")
        choice = line.get_by_label("Done at")
        value = choice.locator("option", has_text="Demo Referral Lab B").get_attribute("value")
        choice.select_option(value)
        line.get_by_role("button", name="Move the test").click()
        page.wait_for_load_state("networkidle")
        line.get_by_label("Their number (optional)").fill("RL-2291")
        line.get_by_role("button", name="Mark sent").click()
        page.wait_for_load_state("networkidle")

    def release_visit(self, visit: int) -> None:
        page = self.page
        page.goto(f"/reports/visits/{self.ids()[f'visit{visit}']}")
        form = page.locator("form", has=page.locator("[name=confirm]")).first
        form.locator("[name=confirm]").check()
        form.locator("button[type=submit]").click()
        page.wait_for_load_state("networkidle")

    def release(self) -> None:
        """Both reports released; the front desk hands the second over with money due."""
        page = self.page
        self.sign_in("meera")
        page.goto(f"/reports/visits/{self.ids()['visit2']}")
        self.snap("reports-releasing")
        self.release_visit(2)
        self.release_visit(1)
        self.sign_in("priya")
        page.goto(f"/reports/{self.ids()['report2']}")
        page.fill("#delivered_to", "The patient")
        page.locator("#mode").select_option(index=1)
        page.locator("#staff_id").select_option(index=1)
        page.locator("form", has=page.locator("#delivered_to")).locator("[name=dues]").check()
        page.get_by_role("button", name="Record the hand-over").click()
        page.wait_for_load_state("networkidle")

    def amend(self) -> None:
        """A slip in the critical glucose, found after release: reopened, corrected, released
        again as an amended report."""
        page = self.page
        line = self.order_tests(2)["fbs"][0]
        self.sign_in("meera")
        page.goto(f"/lab/visits/{self.ids()['visit2']}")
        page.locator(f"#reopen-{line}").fill("Typing slip in fasting glucose")
        page.locator(f"#f-{line}").get_by_role("button", name="Reopen").click()
        page.wait_for_load_state("networkidle")
        self.sign_in("suresh")
        page.goto(f"/lab/visits/{self.ids()['visit2']}")
        self.type_results(2, {"fbs": {"GLUF": "405"}})
        self.inform(2, "fbs", "GLUF")
        self.submit(2, ["fbs"])
        self.sign_in("meera")
        self.verify(2, ["fbs"])
        self.release_visit(2)


def take(base_url: str, engine: Engine, out: Path, names: set[str]) -> list[Path]:
    """Take the named pictures from the app at `base_url` (signed out, demo data loaded),
    working through the day first when any of them needs it."""
    from playwright.sync_api import sync_playwright

    unknown = names - set(SHOTS)
    if unknown:
        raise SystemExit(f"no such picture: {', '.join(sorted(unknown))}")
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as tools:
        browser = tools.chromium.launch()
        context = browser.new_context(viewport=VIEWPORT, base_url=base_url)  # type: ignore[arg-type]
        context.add_init_script("window.print = function () {};")
        context.set_default_timeout(15_000)
        day = Day(context.new_page(), engine, out, names)
        if any(SHOTS[n].day for n in names):
            day.run()
        day.screens(day.ids())
        browser.close()
    return day.taken


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextmanager
def database(url: str | None) -> Iterator[str]:
    if url:
        yield url
        return
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer(POSTGRES_IMAGE, driver="psycopg") as pg:
        yield pg.get_connection_url()


def save_samples(base_url: str, engine: Engine, out: Path) -> list[Path]:
    """Download each sample PDF from the app at `base_url`, as its user would."""
    from playwright.sync_api import sync_playwright

    from labra.billing.models import Bill
    from labra.patients.models import Patient
    from labra.reports.models import Report
    from labra.visits.models import Visit

    out.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    with sync_playwright() as tools:
        browser = tools.chromium.launch()
        context = browser.new_context(viewport=VIEWPORT, base_url=base_url)  # type: ignore[arg-type]
        day = Day(context.new_page(), engine, out, set())
        for name, sample in SAMPLES.items():
            model = Report if sample.kind == "report" else Bill
            with Session(engine) as db:
                found = db.scalars(
                    select(model.id)
                    .join(Visit, Visit.id == model.visit_id)
                    .join(Patient, Patient.id == Visit.patient_id)
                    .where(Patient.phone == sample.phone)
                ).first()
            if found is None:
                raise SystemExit(f"{name}: the demo day has no {sample.kind} for {sample.phone}")
            day.sign_in(sample.user)
            where = "/reports" if sample.kind == "report" else "/frontdesk/bills"
            answer = context.request.get(f"{where}/{found}/pdf?{sample.query}")
            if answer.headers.get("content-type") != "application/pdf":
                raise SystemExit(f"{name}: got {answer.status} {answer.headers}")
            path = out / f"{name}.pdf"
            path.write_bytes(answer.body())
            saved.append(path)
        browser.close()
    return saved


@contextmanager
def demo_lab(url: str, with_day: bool = False) -> Iterator[str]:
    """The app on a free local port over plain HTTP, on `url` migrated and seeded, with the
    demo day when asked."""
    with tempfile.TemporaryDirectory(prefix="labra-shots-") as scratch:
        for folder in ("files", "exports"):
            Path(scratch, folder).mkdir()
        env = os.environ | {
            "LABRA_DATABASE_URL": url,
            "LABRA_COOKIE_SECURE": "false",
            "LABRA_FILES_DIR": f"{scratch}/files",
            "LABRA_EXPORT_DIR": f"{scratch}/exports",
        }
        labra = [str(Path(sys.executable).with_name("labra"))]
        subprocess.run([*labra, "migrate"], env=env, check=True)
        subprocess.run([*labra, "seed", *(["--with-day"] if with_day else [])], env=env, check=True)
        port = free_port()
        server = subprocess.Popen(
            [*labra, "serve", "--host", "127.0.0.1", "--port", str(port)], env=env
        )
        base = f"http://127.0.0.1:{port}"
        try:
            wait_for(lambda: urllib.request.urlopen(f"{base}/readyz").status == 200)  # noqa: S310  local http
            yield base
        finally:
            server.terminate()
            server.wait(timeout=20)


def wait_for(ready: Callable[[], bool], seconds: float = 60) -> None:
    deadline = time.monotonic() + seconds
    while True:
        try:
            if ready():
                return
        except OSError:
            pass
        if time.monotonic() > deadline:
            raise SystemExit("the app didn't start")
        time.sleep(0.25)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n", 1)[0])
    parser.add_argument("--only", nargs="+", metavar="NAME", help="these pictures only")
    parser.add_argument("--out", type=Path, default=IMG, help="folder (docs/manual/img)")
    parser.add_argument("--database-url", help="an empty database, instead of a container")
    parser.add_argument("--check", action="store_true", help="only check SHOTS against pages")
    parser.add_argument("--pdfs", action="store_true", help="the sample PDFs, not pictures")
    args = parser.parse_args(argv)
    if args.pdfs:
        with database(args.database_url) as url, demo_lab(url, with_day=True) as base:
            engine = create_engine(url)
            try:
                saved = save_samples(base, engine, FILES)
            finally:
                engine.dispose()
        for path in saved:
            print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")
        return 0
    problems = check()
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems or args.check:
        return 1 if problems else 0
    names = set(args.only or SHOTS)
    with database(args.database_url) as url, demo_lab(url) as base:
        engine = create_engine(url)
        try:
            taken = take(base, engine, args.out, names)
        finally:
            engine.dispose()
    for path in taken:
        print(f"wrote {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    missing = names - {p.stem for p in taken}
    if missing:
        print(f"not taken: {', '.join(sorted(missing))}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

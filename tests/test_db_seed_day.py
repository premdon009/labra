"""The demo day: visits taken to released reports through the services, once."""

import io
from datetime import date
from decimal import Decimal

import pdfplumber
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from labra.billing.models import Bill
from labra.core.errors import ConfigError
from labra.core.models import AuditLog
from labra.core.registry import Platform
from labra.reports.models import Report
from labra.results.models import CriticalNotification, Result
from labra.seed import seed
from labra.seed_day import DAY, outside_lab_pdf
from labra.visits.models import OrderTest, Visit

pytestmark = pytest.mark.item("W65")
DAY_ON = date(2026, 10, 9)


def _seed(db: Session, platform: Platform) -> int:
    return seed(
        db,
        platform.identity,
        DAY_ON,
        with_catalog=True,
        with_people=True,
        store=platform.filestore,
        with_day=True,
    )


def test_the_demo_day_releases_a_report_of_each_kind(seeded: Session, platform: Platform) -> None:
    db = seeded
    assert _seed(db, platform) == len(DAY)
    visits = db.scalars(select(Visit)).all()
    assert len(visits) == len(DAY)
    reports = db.scalars(select(Report)).all()
    assert len(reports) == len(DAY) and {r.visit_id for r in reports} == {v.id for v in visits}
    assert set(db.scalars(select(OrderTest.status))) == {"released"}

    assert {"N", "H", "L", "HH"} <= set(db.scalars(select(Result.flag)))
    assert db.scalar(select(func.count()).select_from(CriticalNotification)) == 1
    assert (
        db.scalar(
            select(func.count())
            .select_from(OrderTest)
            .where(OrderTest.external_lab_id.is_not(None))
        )
        == 1
    )

    bills = db.scalars(select(Bill)).all()
    dues = [b.net - b.paid for b in bills]
    assert sum(1 for d in dues if d > 0) == 1 and dues.count(Decimal(0)) == len(DAY) - 1
    # Through the services: the release and the payments left their audit rows.
    actions = set(db.scalars(select(AuditLog.action)))
    assert {
        "visit.create",
        "payment.receive",
        "sample.receive",
        "test.send",
        "result.document",
        "result.critical_inform",
        "result.verify",
        "report.release",
    } <= actions
    assert {b.status for b in bills} == {"paid", "open"}


def test_the_demo_day_is_made_once(seeded: Session, platform: Platform) -> None:
    _seed(seeded, platform)
    assert _seed(seeded, platform) == 0
    assert len(seeded.scalars(select(Visit)).all()) == len(DAY)


def test_the_day_needs_the_catalog_people_and_store(seeded: Session, platform: Platform) -> None:
    with pytest.raises(ConfigError):
        seed(seeded, platform.identity, DAY_ON, store=platform.filestore, with_day=True)
    with pytest.raises(ConfigError):
        seed(seeded, platform.identity, DAY_ON, with_catalog=True, with_people=True, with_day=True)


def test_the_outside_labs_sheet_is_marked_synthetic() -> None:
    with pdfplumber.open(io.BytesIO(outside_lab_pdf("B2/V/0001", "18.4"))) as doc:
        text = doc.pages[0].extract_text() or ""
    assert "18.4 ng/mL" in text and "Synthetic demo document" in text

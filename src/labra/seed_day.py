"""A demo day on top of the demo seed: four Branch 2 visits taken from the front desk to a
released report through the same services the screens use, so their audit trail, outbox
events and numbers are real. One report is normal, one abnormal, one has a critical value
that was phoned through, and one is a vitamin D done by an outside lab. One bill is left with
money due. Every value, reference and document here is made up.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from labra.auth.principal import Principal
from labra.billing import service as billing
from labra.billing.models import Bill
from labra.catalog import service as catalog
from labra.catalog.models import ReferenceRange, Test, TestParameter
from labra.core.ports import FileStore
from labra.extlabs.models import ExternalLab
from labra.patients.models import Patient
from labra.printing.pdf import BASE_CSS, render_pdf
from labra.reports import release as releasing
from labra.reports import service as reports
from labra.results import entry, outsourcing, signoff
from labra.results import service as results
from labra.results.models import Result
from labra.visits import service as visits
from labra.visits.models import OrderTest, Sample, Visit

# The lab's own critical limit for fasting glucose: the starter catalog ships none.
CRITICAL_GLUCOSE = Decimal(400)
OUTSIDE_LAB = "Demo Referral Lab B"


@dataclass
class DemoVisit:
    """One visit of the day: whose phone, which tests and the values typed for them, and
    what is paid at the desk (None: the whole bill)."""

    phone: str
    values: dict[str, dict[str, str]]
    paid: Decimal | None = None
    pay_mode: str = "cash"
    reference: str = ""
    critical: tuple[str, str] | None = None
    outsourced: list[str] = field(default_factory=list)


DAY = [
    # Normal: every value inside its range, paid in cash.
    DemoVisit(
        "9000000001", {"fbs": {"GLUF": "92"}, "lipid": {"TC": "172", "TG": "118", "HDL": "54"}}
    ),
    # Abnormal, with part of the bill paid by UPI and the rest due.
    DemoVisit(
        "9000000002",
        {"fbs": {"GLUF": "136"}, "lipid": {"TC": "248", "TG": "212", "HDL": "34"}},
        paid=Decimal(300),
        pay_mode="upi",
        reference="426100000001",
    ),
    # Critical: the glucose is phoned through to the doctor before release.
    DemoVisit("9000000004", {"fbs": {"GLUF": "452"}}, critical=("fbs", "GLUF")),
    # Outsourced: the vitamin D goes to an outside lab, whose PDF comes back with the value.
    DemoVisit("9000000003", {"vitd": {"VITD": "18.4"}}, outsourced=["vitd"]),
]


def _param(db: Session, test_code: str, code: str) -> TestParameter:
    return db.scalars(
        select(TestParameter)
        .join(Test, Test.id == TestParameter.test_id)
        .where(Test.code == test_code, TestParameter.code == code)
    ).one()


def _critical_limit(db: Session, admin: Principal, signatory: Principal) -> None:
    """The lab sets its critical limit on fasting glucose, and the signatory approves it."""
    gluf = _param(db, "fbs", "GLUF")
    ranges = db.scalars(
        select(ReferenceRange).where(
            ReferenceRange.parameter_id == gluf.id, ReferenceRange.is_active
        )
    ).all()
    for rng in ranges:
        if rng.critical_high is not None:
            continue
        data = catalog.RangeInput(
            sex=rng.sex,
            age_min_days=rng.age_min_days,
            age_max_days=rng.age_max_days,
            condition=rng.condition,
            low=rng.low,
            high=rng.high,
            critical_low=rng.critical_low,
            critical_high=CRITICAL_GLUCOSE,
            absurd_low=rng.absurd_low,
            absurd_high=rng.absurd_high,
            display_text=rng.display_text,
            source_citation=rng.source_citation,
        )
        saved = catalog.save_range(db, admin, gluf.id, data, rng.id, rng.row_version)
        catalog.approve_range(db, signatory, saved.id, saved.row_version)


def outside_lab_pdf(visit_no: str, value: str) -> bytes:
    """The result sheet an outside lab would send back: synthetic, and marked as such."""
    html = (
        "<html><body>"
        f"<h1>{OUTSIDE_LAB}</h1><p>Result sheet for referral {visit_no}</p>"
        f"<table><tr><th>Test</th><th>Result</th></tr>"
        f"<tr><td>Vitamin D (25-OH)</td><td>{value} ng/mL</td></tr></table>"
        "<p>Synthetic demo document.</p></body></html>"
    )
    return render_pdf(html, stylesheets=[BASE_CSS]).pdf


def _ordered(db: Session, visit: Visit) -> dict[str, OrderTest]:
    rows = db.execute(
        select(Test.code, OrderTest)
        .join(Test, Test.id == OrderTest.test_id)
        .where(OrderTest.visit_id == visit.id)
    ).all()
    return {str(code): ordered for code, ordered in rows}


def _type(
    db: Session, technician: Principal, ordered: OrderTest, test: str, values: dict[str, str]
) -> None:
    for code, raw in values.items():
        parameter = _param(db, test, code)
        current = db.scalar(
            select(Result.row_version).where(
                Result.order_test_id == ordered.id, Result.parameter_id == parameter.id
            )
        )
        entry.save_value(db, technician, ordered.id, parameter.id, raw, current or 0)


def _pay(db: Session, desk: Principal, visit: Visit, plan: DemoVisit, today: date) -> None:
    bill = db.scalars(select(Bill).where(Bill.visit_id == visit.id)).one()
    due = bill.net - bill.paid
    amount = due if plan.paid is None else min(plan.paid, due)
    payment = billing.PaymentInput(plan.pay_mode, amount, plan.reference)
    billing.take_payment(db, desk, bill.id, payment, uuid.uuid4(), today)


def demo_day(
    db: Session,
    store: FileStore,
    acting: dict[str, Principal],
    today: date,
) -> list[Visit]:
    """The day's visits, released. Runs once: a database with any visit is left alone."""
    if db.scalar(select(Visit.id).limit(1)) is not None:
        return []
    desk, technician = acting["priya"], acting["suresh"]
    signatory, admin = acting["meera"], acting["anil"]
    _critical_limit(db, admin, signatory)
    tests = dict(db.execute(select(Test.code, Test.id)).all())
    outside = db.scalars(select(ExternalLab).where(ExternalLab.name == OUTSIDE_LAB)).one()
    made = []
    for plan in DAY:
        patient = db.scalars(select(Patient).where(Patient.phone == plan.phone)).one()
        data = visits.VisitInput(
            client_ref=uuid.uuid4(),
            patient_id=patient.id,
            consent=True,
            items=[("test", tests[code]) for code in plan.values],
        )
        visit = visits.save_visit(db, desk, data, today)
        _pay(db, desk, visit, plan, today)
        ordered = _ordered(db, visit)
        for code in plan.outsourced:
            line = ordered[code]
            results.route_test(
                db, technician, line.id, line.row_version, external_lab_id=outside.id
            )
        for sample in db.scalars(select(Sample).where(Sample.visit_id == visit.id)).all():
            visits.collect_sample(db, desk, sample.sample_no, desk.user_id)
            if not plan.outsourced:
                results.receive_sample(db, technician, sample.sample_no)
        for code in plan.outsourced:
            line = ordered[code]
            outsourcing.mark_sent(db, technician, line.id, line.row_version, "RL-0001")
            value = plan.values[code]["VITD"]
            sheet = outside_lab_pdf(visit.visit_no, value)
            outsourcing.attach_result(db, store, technician, visit.id, outside.id, sheet, [line.id])
        for code, values in plan.values.items():
            _type(db, technician, ordered[code], code, values)
        if plan.critical is not None:
            test, parameter = plan.critical
            told = db.scalars(
                select(Result).where(
                    Result.order_test_id == ordered[test].id,
                    Result.parameter_id == _param(db, test, parameter).id,
                )
            ).one()
            signoff.log_critical(
                db, technician, told.id, informed_to="The referring doctor", mode="phone"
            )
        for line in ordered.values():
            signoff.submit(db, technician, line.id, line.row_version)
            signoff.verify(db, signatory, line.id, line.row_version)
        planned = reports.plan(db, signatory, visit.id)
        expected = {t.id for t in planned.new}
        releasing.release(db, store, signatory, visit.id, expected, confirm=True)
        made.append(visit)
    return made

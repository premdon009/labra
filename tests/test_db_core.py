"""Core tables against real Postgres: migrations, audit log, numbering, settings, files,
outbox and the seed."""

import gc
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, delete, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from labra.core import audit, lab_settings, outbox
from labra.core.db import Base
from labra.core.errors import ConfigError, NotFoundError, ValidationFailedError
from labra.core.files import read_file, save_file
from labra.core.migrate import current_revisions, head_revisions
from labra.core.models import AuditLog, NumberSeries
from labra.core.numbering import next_number, upcoming
from labra.core.registry import Platform
from labra.org.models import AppUser, Branch
from labra.seed import DEMO_PRICES, seed

# Migrations


@pytest.mark.item("W04")
def test_migrations_match_models(pg_engine: Engine) -> None:
    with pg_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert current_revisions(conn) == head_revisions()
    assert diff == []


# Audit log


@pytest.mark.item("M15")
def test_audit_chain_verifies(db: Session) -> None:
    for i in range(3):
        audit.record(db, "branch.update", "branch", str(i), {"step": i})
    result = audit.verify(db)
    assert result.ok
    assert result.checked >= 3


@pytest.mark.item("M15")
@pytest.mark.parametrize(
    "statement",
    [
        "update audit_log set action = 'changed'",
        "delete from audit_log",
        "truncate audit_log",
    ],
)
def test_audit_log_is_append_only(db: Session, statement: str) -> None:
    audit.record(db, "branch.create", "branch", "1")
    db.flush()
    with pytest.raises(DBAPIError, match="append-only"), db.begin_nested():
        db.execute(text(statement))


@pytest.mark.item("EC-C01")
@pytest.mark.parametrize(
    "statement",
    [
        "update consent_notice set body_text = 'changed'",
        "delete from consent_notice",
        "truncate consent_notice cascade",
    ],
)
def test_consent_notice_is_append_only(db: Session, statement: str) -> None:
    with pytest.raises(DBAPIError, match="append-only"), db.begin_nested():
        db.execute(text(statement))


@pytest.mark.item("M15")
def test_audit_tamper_detected(db: Session) -> None:
    audit.record(db, "setting.change", "setting", "a", {"value": 1})
    audit.record(db, "setting.change", "setting", "b", {"value": 2})
    db.flush()
    target = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert target is not None
    # Someone with superuser rights switches the guard off and edits a row.
    db.execute(text("alter table audit_log disable trigger audit_log_no_change"))
    db.execute(
        text("update audit_log set detail = '{\"value\": 99}' where id = :id"), {"id": target.id}
    )
    db.expire_all()
    result = audit.verify(db)
    assert not result.ok
    assert result.first_bad_id == target.id
    gc.collect()  # the walk stopped early; its server-side cursor must already be closed


# Numbering


def _series(db: Session, doc_type: str, fmt: str, fin_year: int, branch_id=None) -> None:
    db.add(NumberSeries(branch_id=branch_id, doc_type=doc_type, format=fmt, fin_year=fin_year))
    db.flush()


@pytest.mark.item("W04")
def test_numbers_are_sequential_and_reset_each_year(db: Session) -> None:
    _series(db, "visit", "{BR}/V/{FY2}/{SEQ:5}", 2026)
    day = date(2027, 3, 31)
    assert next_number(db, "visit", None, "B2", day) == "B2/V/2627/00001"
    assert next_number(db, "visit", None, "B2", day) == "B2/V/2627/00002"
    assert next_number(db, "visit", None, "B2", date(2027, 4, 1)) == "B2/V/2728/00001"


@pytest.mark.item("W04")
@pytest.mark.item("M03")
def test_patient_series_does_not_reset_on_1_april(db: Session) -> None:
    _series(db, "patient", "{BR}/P/{SEQ:6}", 2026)
    assert next_number(db, "patient", None, "B2", date(2027, 3, 31)) == "B2/P/000001"
    assert next_number(db, "patient", None, "B2", date(2027, 4, 1)) == "B2/P/000002"


@pytest.mark.item("W04")
def test_missing_series_refused(db: Session) -> None:
    with pytest.raises(NotFoundError):
        next_number(db, "refund", None, "B2", date(2026, 10, 9))
    with pytest.raises(NotFoundError):
        upcoming(db, "refund", None, "B2", date(2026, 10, 9))


@pytest.mark.item("M12")
def test_the_upcoming_number_is_shown_without_taking_it(db: Session) -> None:
    _series(db, "report", "{BR}/R/{FY2}/{SEQ:6}", 2026)
    _series(db, "patient", "{BR}/P/{SEQ:6}", 2026)
    day = date(2027, 3, 31)
    assert upcoming(db, "report", None, "B2", day) == "B2/R/2627/000001"
    assert upcoming(db, "report", None, "B2", day) == "B2/R/2627/000001"
    assert next_number(db, "report", None, "B2", day) == "B2/R/2627/000001"
    assert upcoming(db, "report", None, "B2", day) == "B2/R/2627/000002"
    # On 1 April a year format restarts; one without the year carries on.
    assert upcoming(db, "report", None, "B2", date(2027, 4, 1)) == "B2/R/2728/000001"
    next_number(db, "patient", None, "B2", day)
    assert upcoming(db, "patient", None, "B2", date(2027, 4, 1)) == "B2/P/000002"


@pytest.mark.item("W04")
def test_overlong_gst_number_refused(db: Session) -> None:
    _series(db, "bos", "{BR}/BS/{FY}/{SEQ:6}", 2026)
    with pytest.raises(ConfigError):
        next_number(db, "bos", None, "MAIN", date(2026, 10, 9))


@pytest.mark.item("W04")
def test_parallel_numbers_have_no_gaps_or_repeats(pg_engine: Engine) -> None:
    doc_type = f"test_{uuid.uuid4().hex[:8]}"
    day = date(2026, 10, 9)
    with Session(pg_engine) as s:
        _series(s, doc_type, "{SEQ:4}", 2026)
        s.commit()

    def issue(_: int) -> str:
        with Session(pg_engine) as s:
            number = next_number(s, doc_type, None, "B2", day)
            s.commit()
            return number

    try:
        with ThreadPoolExecutor(max_workers=20) as pool:
            numbers = list(pool.map(issue, range(20)))
        assert sorted(numbers) == [f"{n:04d}" for n in range(1, 21)]
    finally:
        with Session(pg_engine) as s:
            s.execute(delete(NumberSeries).where(NumberSeries.doc_type == doc_type))
            s.commit()


# Settings


@pytest.mark.item("W04")
def test_branch_setting_overrides_lab_setting(db: Session) -> None:
    branch = Branch(code="T1", name="Test Branch", kind="collection_centre")
    other = Branch(code="T2", name="Other Branch", kind="collection_centre")
    db.add_all([branch, other])
    db.flush()
    key = "visit.default_tat_hours"
    default = lab_settings.DEFINITIONS[key].default
    assert lab_settings.get_value(db, key, branch.id) == default
    lab_settings.set_value(db, key, "48", None)
    lab_settings.set_value(db, key, "6", None, branch.id)
    assert lab_settings.get_value(db, key) == 48
    assert lab_settings.get_value(db, key, branch.id) == 6
    assert lab_settings.get_value(db, key, other.id) == 48
    actions = db.scalars(select(AuditLog.action).where(AuditLog.entity == "setting")).all()
    assert actions.count("setting.change") >= 2


@pytest.mark.item("W04")
def test_lab_wide_setting_refuses_branch_value(db: Session) -> None:
    with pytest.raises(ValidationFailedError):
        lab_settings.set_value(db, "lab.display_name", "X", None, uuid.uuid4())


# Files


@pytest.mark.item("W04")
def test_file_round_trip_and_damage_detected(db: Session, platform: Platform) -> None:
    stored = save_file(
        db, platform.filestore, b"%PDF synthetic", "report.pdf", "application/pdf", None
    )
    meta, data = read_file(db, platform.filestore, stored.id)
    assert data == b"%PDF synthetic"
    assert meta.filename == "report.pdf"
    blobs = platform.filestore.blobs  # type: ignore[attr-defined]
    blobs[stored.storage_key] = b"changed on disk"
    with pytest.raises(NotFoundError):
        read_file(db, platform.filestore, stored.id)


# Outbox


@pytest.mark.item("W04")
def test_outbox_claim_done_and_retry(db: Session) -> None:
    done = outbox.emit(db, "test.done", {"id": "1"})
    failed = outbox.emit(db, "test.failed", {"id": "2"})
    claimed = {e.id for e in outbox.claim(db)}
    assert {done.id, failed.id} <= claimed
    outbox.mark_done(done)
    outbox.mark_failed(failed, "synthetic error")
    db.flush()
    again = {e.id for e in outbox.claim(db)}
    assert done.id not in again
    assert failed.id not in again  # waits before the retry
    assert failed.attempts == 1


# Seed


@pytest.mark.item("W05")
def test_seed_is_idempotent(seeded: Session, platform: Platform) -> None:
    count = len(seeded.scalars(select(AppUser)).all())
    seed(seeded, platform.identity, date(2026, 10, 9))
    assert len(seeded.scalars(select(AppUser)).all()) == count
    codes = set(seeded.scalars(select(Branch.code)))
    assert {"MAIN", "B2", "B3"} <= codes


@pytest.mark.item("W05")
def test_seed_refuses_a_real_database(db: Session, platform: Platform) -> None:
    db.add(AppUser(username="someone.real", full_name="Not In The Cast"))
    db.flush()
    with pytest.raises(ConfigError):
        seed(db, platform.identity, date(2026, 10, 9))


@pytest.mark.item("W26")
def test_no_seeded_persons_name_is_written_in_the_code(seeded: Session, platform: Platform) -> None:
    from labra.patients.models import Patient, Referrer

    seed(seeded, platform.identity, date(2026, 10, 9), with_catalog=True, with_people=True)
    names = {
        *seeded.scalars(select(AppUser.full_name)),
        *seeded.scalars(select(Referrer.name)),
        *seeded.scalars(select(Patient.full_name)),
    }
    assert len(names) > 10
    src = Path(__file__).resolve().parent.parent / "src" / "labra"
    code = "\n".join(f.read_text("utf-8") for f in src.rglob("*") if f.suffix in {".py", ".html"})
    assert [n for n in names if n.removeprefix("Dr ") in code] == []
    signatory = seeded.scalars(select(AppUser).where(AppUser.username == "meera")).one()
    assert signatory.full_name.startswith("Dr ")
    assert (signatory.qualification, signatory.council_reg_no) == ("MD (Pathology)", "XMC 00000")


@pytest.mark.item("W63")
def test_seed_publishes_the_demo_letterhead_once(seeded: Session, platform: Platform) -> None:
    from labra.printing import service as letterheads
    from labra.printing.models import DOC_KINDS, LetterheadLayout

    main = seeded.scalars(select(Branch).where(Branch.code == "MAIN")).one()
    assert letterheads.published(seeded, main.id, "report_a4") is None
    for _ in range(2):
        seed(
            seeded,
            platform.identity,
            date(2026, 10, 9),
            store=platform.filestore,
            with_letterhead=True,
        )
    for kind in DOC_KINDS:
        layout = letterheads.published(seeded, main.id, kind)
        assert layout is not None and (layout.version, layout.file_type) == (1, "svg")
        assert layout.letterhead_file_id is not None
        _, drawn = read_file(seeded, platform.filestore, layout.letterhead_file_id)
        assert b"<circle" in drawn and main.address.encode() in drawn
    assert len(seeded.scalars(select(LetterheadLayout)).all()) == len(DOC_KINDS)
    others = seeded.scalars(select(Branch).where(Branch.code != "MAIN")).all()
    assert all(letterheads.published(seeded, b.id, "report_a4") is None for b in others)


@pytest.mark.item("M18")
@pytest.mark.item("M04")
def test_seed_demo_day_is_synthetic_and_idempotent(seeded: Session, platform: Platform) -> None:
    from labra.catalog import service as catalog
    from labra.catalog.models import SpecimenType, Test
    from labra.patients.models import Patient, Referrer

    # The plain seed leaves the catalog and the front desk empty for the other tests.
    assert seeded.scalars(select(Patient)).first() is None
    assert seeded.scalars(select(Test)).first() is None

    def counts() -> tuple[int, ...]:
        return tuple(
            len(seeded.scalars(select(model)).all()) for model in (Referrer, Patient, Test)
        )

    seed(seeded, platform.identity, date(2026, 10, 9), with_catalog=True, with_people=True)
    first = counts()
    seed(seeded, platform.identity, date(2026, 10, 9), with_catalog=True, with_people=True)

    assert counts() == first and first[:2] == (3, 6)
    referrers = seeded.scalars(select(Referrer).order_by(Referrer.council_reg_no)).all()
    assert [r.council_reg_no for r in referrers] == ["DEMO-0001", "DEMO-0002", "DEMO-0003"]
    assert all(r.name.startswith("Dr ") and r.kind == "doctor" for r in referrers)
    people = seeded.scalars(select(Patient).order_by(Patient.phone)).all()
    assert [p.phone for p in people] == [f"90000000{i:02d}" for i in range(1, 7)]
    assert all(p.dob_is_estimated and not p.email and not p.address for p in people)
    homes = {b.id: b.code for b in seeded.scalars(select(Branch))}
    assert sorted(homes[p.registered_branch_id] for p in people) == ["B2"] * 4 + ["B3"] * 2

    tests = {t.code: t for t in seeded.scalars(select(Test))}
    vitd = tests["vitd"]
    assert not vitd.in_house_available and tests["fbs"].in_house_available
    assert seeded.get_one(SpecimenType, vitd.specimen_type_id).code == "SERUM"
    assert vitd.specimen_type_id == tests["lipid"].specimen_type_id
    prices = catalog.lab_prices(seeded, [tests[c].id for c in ("fbs", "lipid", "urine", "vitd")])
    assert sorted(prices.values()) == [80, 150, 500, 1200]
    # The demo order: 1,930 before the 10% discount of the worked example.
    assert sum(prices.values()) == 1930


@pytest.mark.item("W57")
def test_the_demo_seed_approves_every_range_and_prices_every_test(
    seeded: Session, platform: Platform
) -> None:
    from sqlalchemy import func

    from labra.catalog import service as catalog
    from labra.catalog.models import Price, ReferenceRange, Test

    seed(seeded, platform.identity, date(2026, 10, 9), with_catalog=True, with_people=True)

    ranges = seeded.scalars(select(ReferenceRange).where(ReferenceRange.is_active)).all()
    assert len(ranges) > 10
    meera = seeded.scalars(select(AppUser.id).where(AppUser.username == "meera")).one()
    assert {(r.approved_by, r.approved_at is not None) for r in ranges} == {(meera, True)}
    active = seeded.scalars(select(Test.id).where(Test.is_active)).all()
    prices = catalog.lab_prices(seeded, list(active))
    assert set(prices) == set(active)
    # The four tests of the demo order keep their amounts; every other test has one price.
    codes = dict(seeded.execute(select(Test.id, Test.code)).all())
    others = {amount for test_id, amount in prices.items() if codes[test_id] not in DEMO_PRICES}
    assert len(others) == 1

    def rows() -> tuple[int | None, ...]:
        return (
            seeded.scalar(select(func.count()).select_from(Price)),
            seeded.scalar(
                select(func.count()).where(AuditLog.action.in_(["range.approve", "price.set"]))
            ),
        )

    before = rows()
    seed(seeded, platform.identity, date(2026, 10, 9), with_catalog=True, with_people=True)
    assert rows() == before

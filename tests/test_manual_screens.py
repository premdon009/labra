"""The manual's list of every screen: generated from the app's routes, with the roles every
install starts with that can open each one, and kept current by the manual gate."""

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

from labra.org.permissions import SYSTEM_ROLES

ROOT = Path(__file__).resolve().parent.parent
ROW = re.compile(r"^\| `([^`]+)` \| \[[^\]]+\]\(([^)]+)\.md\) \| ([^|]+) \|", re.MULTILINE)


def _script() -> ModuleType:
    sys.path.insert(0, str(ROOT / "scripts"))  # it imports check_tracker beside it
    try:
        spec = importlib.util.spec_from_file_location(
            "check_manual", ROOT / "scripts" / "check_manual.py"
        )
        assert spec is not None
        assert spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT / "scripts"))


manual = _script()


@pytest.fixture(scope="module")
def page() -> str:
    return manual.screens_page()


def _rows(page: str) -> dict[str, tuple[str, str]]:
    """Address → (guide page, who can open it)."""
    found = ROW.findall(page)
    assert len(found) == len({path for path, *_ in found}), "an address is listed twice"
    return {path: (guide, who.strip()) for path, guide, who in found}


@pytest.mark.item("M25.6")
def test_every_screen_is_listed_once_with_its_guide_page(page: str) -> None:
    rows = _rows(page)
    screens = {
        path: guide
        for path, (guide, template) in manual.screens().items()
        if not (template or "").rpartition("/")[2].startswith("_")
    }
    assert {path: guide for path, (guide, _) in rows.items()} == screens
    # Parts of a screen, fetched into it, aren't screens.
    assert "/frontdesk/visits/new/tests" not in rows


@pytest.mark.item("M25.6")
@pytest.mark.parametrize(
    ("path", "who"),
    [
        ("/login", "Anyone"),
        ("/v/{token}", "Anyone"),
        ("/account/password", "Everyone signed in"),
        ("/admin/catalog", "Every role"),
        ("/admin/users", "Administrator"),
        ("/reports/visits/{visit_id}", "Signatory"),
        ("/lab/receive", "Phlebotomist, Technician"),
    ],
)
def test_who_can_open_a_screen_comes_from_its_guard_and_the_starting_roles(
    page: str, path: str, who: str
) -> None:
    assert _rows(page)[path][1] == who


@pytest.mark.item("M25.6")
def test_who_can_open_follows_the_roles_permissions() -> None:
    holders = [r.name for r in SYSTEM_ROLES.values() if "range.approve" in r.permissions]
    assert manual.who_can_open("/x", {"signed_in", "range.approve"}) == ", ".join(holders)
    assert manual.who_can_open("/x", {"no.such"}).startswith("No role")
    assert manual.who_can_open("/x", set()) == "Everyone signed in"


@pytest.mark.item("M25.6")
def test_a_screen_shows_its_pictures(page: str) -> None:
    line = next(row for row in page.splitlines() if row.startswith("| `/admin/system` |"))
    assert "(img/admin-system.png)" in line


@pytest.mark.item("M25.6")
def test_the_committed_page_is_current_and_the_gate_fails_on_a_stale_one(
    page: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert manual.SCREENS.read_text(encoding="utf-8") == page
    stale = tmp_path / "screens.md"
    stale.write_text(page.replace("Every role", "Nobody"), encoding="utf-8")
    monkeypatch.setattr(manual, "SCREENS", stale)
    monkeypatch.setattr(manual, "INDEX", tmp_path / "index.md")
    monkeypatch.setattr(manual, "check_staleness", lambda _registry: [])
    monkeypatch.setattr(sys, "argv", ["check_manual.py"])
    (tmp_path / "index.md").write_text(manual.overview({}), encoding="utf-8")
    assert manual.main() == 1
    assert "screens.md is stale" in capsys.readouterr().out

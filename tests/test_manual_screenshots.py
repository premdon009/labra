"""The script that retakes the manual's pictures agrees with the manual and with the app: each
picture a page links has a row, each row names a screen the app has, and opens it."""

import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute, iter_route_contexts

from labra.seed import CAST

ROOT = Path(__file__).resolve().parent.parent


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_manual_screenshots", ROOT / "scripts" / "gen_manual_screenshots.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


shots = _script()


def _get_routes(app: FastAPI) -> set[str]:
    return {
        c.path
        for c in iter_route_contexts(app.routes)
        if isinstance(c.original_route, APIRoute)
        and c.path is not None
        and "GET" in (c.methods or set())
    }


@pytest.mark.item("M25.2")
def test_every_picture_a_page_asks_for_has_a_row_and_every_row_is_asked_for() -> None:
    assert shots.SHOTS
    assert shots.check() == []


@pytest.mark.item("M25.2")
def test_check_names_a_page_without_a_row(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = dict(shots.SHOTS)
    rows.pop("admin-system")
    rows["admin-nowhere"] = shots.Shot("/admin/system", "anil", "/admin/system", day=False)
    monkeypatch.setattr(shots, "SHOTS", rows)
    problems = shots.check()
    assert any("admin/system.md" in p and "admin-system" in p for p in problems)
    assert any("admin-nowhere" in p for p in problems)


@pytest.mark.item("M25.1")
@pytest.mark.item("M25.2")
def test_every_picture_is_in_the_manual() -> None:
    on_disk = {p.stem for p in (ROOT / "docs" / "manual" / "img").glob("*.png")}
    assert set(shots.SHOTS) <= on_disk


@pytest.mark.item("M25.2")
def test_each_row_names_a_screen_the_app_has_and_opens_it(app: FastAPI) -> None:
    routes = _get_routes(app)
    users = {name for name, *_ in CAST}
    for name, shot in shots.SHOTS.items():
        assert shot.route in routes, name
        assert shot.user is None or shot.user in users, name
        if not shot.url:
            assert shot.day, f"{name}: no address, so it must be taken during the day"
            continue
        pattern = re.sub(r"\\\{[a-z_]+(?::path)?\\\}", "[^/]+", re.escape(shot.route))
        opened = shot.url.format_map(dict.fromkeys(re.findall(r"\{(\w+)\}", shot.url), "x"))
        assert re.fullmatch(pattern, opened.split("?")[0]), (name, shot.route, shot.url)


@pytest.mark.item("M25.2")
def test_the_day_brings_every_address_it_fills_in() -> None:
    """The ids an address uses are ones Day.ids() finds."""
    known = {"lipid"} | {
        f"{kind}{n}"
        for kind in ("patient", "visit", "report")
        for n in range(1, len(shots.PATIENTS) + 1)
    }
    for name, shot in shots.SHOTS.items():
        used = set(re.findall(r"\{(\w+)\}", shot.url))
        assert used <= known, name
        assert not used or shot.day, f"{name}: its address needs the day's data"

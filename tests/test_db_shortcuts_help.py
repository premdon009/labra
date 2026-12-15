"""The `?` list of keyboard shortcuts, drawn on every signed-in screen from one table."""

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape
from sqlalchemy.orm import Session

from labra.core.registry import Platform
from labra.web.shortcuts import SHORTCUTS
from tests.frontdesk import sign_in


def _dialog(text: str) -> str:
    return text.split('<dialog id="shortcuts-help"', 1)[1].split("</dialog>")[0]


@pytest.mark.item("M18.1")
@pytest.mark.parametrize(
    ("username", "path"),
    [
        ("priya", "/"),
        ("priya", "/frontdesk/visits/new"),
        ("suresh", "/lab/worklist"),
        ("anil", "/about"),
    ],
)
def test_every_signed_in_screen_lists_every_shortcut(
    seeded: Session, platform: Platform, db_client: TestClient, username: str, path: str
) -> None:
    sign_in(db_client, username)
    page = db_client.get(path)
    assert page.status_code == 200
    rows = _dialog(page.text)
    for s in SHORTCUTS.values():
        assert f"<td><kbd>{s.label}</kbd></td><td>{escape(s.action)}</td>" in rows, s.key
    assert "<td><kbd>?</kbd></td><td>Show this list</td>" in rows
    assert "data-close-dialog" in rows
    assert "Keys <kbd>?</kbd>" in page.text


@pytest.mark.item("M18.1")
def test_the_sign_in_screen_has_no_shortcut_list(seeded: Session, db_client: TestClient) -> None:
    db_client.cookies.clear()
    assert 'id="shortcuts-help"' not in db_client.get("/login").text

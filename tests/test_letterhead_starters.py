"""The ready letterhead backgrounds: clean SVG, the branch's own text, and printable."""

import base64
import io

import pytest
from pypdf import PdfReader

from labra.core.svg import sanitise_svg
from labra.printing.backgrounds import STARTERS, Header, starter_svg
from labra.printing.pdf import BASE_CSS, render_pdf

pytestmark = pytest.mark.item("W64")
HEADER = Header(
    "Demo Diagnostics & Co <Lab>", ["Branch 2", "12 Example Road, Demo Town", "Phone 9000000000"]
)


@pytest.mark.parametrize("style", list(STARTERS))
def test_each_background_passes_the_svg_sanitiser_untouched(style: str) -> None:
    clean = sanitise_svg(starter_svg(style, HEADER))
    assert clean.removed == {}


@pytest.mark.parametrize("style", list(STARTERS))
def test_the_branch_text_is_escaped_and_the_phone_joins_the_address(style: str) -> None:
    svg = starter_svg(style, HEADER).decode()
    assert "Demo Diagnostics &amp; Co &lt;Lab&gt;" in svg
    assert "<Lab>" not in svg
    assert "12 Example Road, Demo Town · Phone 9000000000" in svg


def test_a_long_name_is_drawn_smaller() -> None:
    short = starter_svg("plain", Header("Short Lab", [])).decode()
    long = starter_svg("plain", Header("A Very Long Diagnostic Laboratory Name Here", [])).decode()
    assert 'font-size="7"' in short
    assert 'font-size="7"' not in long


def test_only_the_demo_asks_for_the_logo_shape() -> None:
    assert "<circle" not in starter_svg("banded", HEADER).decode()
    assert "<circle" in starter_svg("banded", HEADER, logo=True).decode()
    with pytest.raises(KeyError):
        starter_svg("fancy", HEADER)


@pytest.mark.parametrize("style", list(STARTERS))
def test_the_name_prints_in_the_vendored_font(style: str) -> None:
    uri = "data:image/svg+xml;base64," + base64.b64encode(starter_svg(style, HEADER)).decode()
    html = (
        f'<html><head><style>@page {{ size: A4; margin: 0; background: url("{uri}")'
        " no-repeat 0 0 / 210mm 297mm; }</style></head><body><p>.</p></body></html>"
    )
    rendered = render_pdf(html, stylesheets=[BASE_CSS])
    assert rendered.refused == ()
    text = PdfReader(io.BytesIO(rendered.pdf)).pages[0].extract_text()
    assert "Demo Diagnostics & Co <Lab>" in text

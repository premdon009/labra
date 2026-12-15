"""Ready A4 letterhead backgrounds, for a lab that has no scanned letterhead yet.

Each one is an SVG drawn from the branch's own name, address and phone (the same lines the
built-in header prints), so the lab's name is on the page once the background replaces that
header. The text uses the PDF's vendored font ("Labra Sans"), so it prints the same on every
machine. The demo seed uses the banded one with a made-up logo shape.

The page is 210 by 297 mm in the SVG's own units. Everything sits inside the default margins
(40 mm top, 25 mm bottom), so the report's content never runs over it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape

# Style → the label on the Letterheads screen.
STARTERS: dict[str, str] = {
    "plain": "Plain: the name and address at the top, over a thin line",
    "banded": "Banded: the name in a coloured band, and a band at the foot of the page",
    "bordered": "Bordered: a thin frame round the page, the name centred at the top",
}
INK = "#1f2937"
ACCENT = "#0f766e"
FONT = "Labra Sans"
NAME_SIZE = 7.0  # mm
LINE_SIZE = 3.4  # mm
NAME_FITS = 34  # characters at NAME_SIZE across the page; longer names are drawn smaller


@dataclass(frozen=True)
class Header:
    name: str
    lines: Sequence[str]


def _text(x: float, y: float, value: str, size: float, fill: str, **attrs: str) -> str:
    extra = "".join(f' {k.replace("_", "-")}="{escape(v)}"' for k, v in attrs.items())
    return (
        f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size:g}"'
        f' fill="{fill}"{extra}>{escape(value)}</text>'
    )


def _name_size(name: str) -> float:
    return round(NAME_SIZE * min(1.0, NAME_FITS / max(len(name), 1)), 2)


def _logo(x: float, y: float) -> str:
    """A made-up mark for the demo: a ring with a cross, nobody's real logo."""
    return (
        f'<circle cx="{x + 8:g}" cy="{y + 8:g}" r="7.5" fill="#ffffff"/>'
        f'<circle cx="{x + 8:g}" cy="{y + 8:g}" r="6" fill="none" stroke="{ACCENT}"'
        ' stroke-width="1.2"/>'
        f'<rect x="{x + 6.8:g}" y="{y + 3.5:g}" width="2.4" height="9" fill="{ACCENT}"/>'
        f'<rect x="{x + 3.5:g}" y="{y + 6.8:g}" width="9" height="2.4" fill="{ACCENT}"/>'
    )


def _plain(h: Header) -> list[str]:
    parts = [_text(15, 18, h.name, _name_size(h.name), INK, font_weight="bold")]
    parts += [_text(15, 24 + 4.5 * i, line, LINE_SIZE, INK) for i, line in enumerate(h.lines)]
    parts.append(f'<rect x="15" y="34" width="180" height="0.4" fill="{ACCENT}"/>')
    return parts


def _banded(h: Header, logo: bool) -> list[str]:
    x = 36.0 if logo else 15.0
    parts = [f'<rect x="0" y="0" width="210" height="34" fill="{ACCENT}"/>']
    if logo:
        parts.append(_logo(15, 9))
    parts.append(_text(x, 16, h.name, _name_size(h.name), "#ffffff", font_weight="bold"))
    parts += [_text(x, 22 + 4.5 * i, line, LINE_SIZE, "#ffffff") for i, line in enumerate(h.lines)]
    parts.append(f'<rect x="0" y="285" width="210" height="12" fill="{ACCENT}"/>')
    parts.append(_text(105, 292.5, h.name, 3.2, "#ffffff", text_anchor="middle"))
    return parts


def _bordered(h: Header) -> list[str]:
    parts = [
        f'<rect x="6" y="6" width="198" height="285" fill="none" stroke="{ACCENT}"'
        ' stroke-width="0.8"/>',
        f'<rect x="8" y="8" width="194" height="281" fill="none" stroke="{ACCENT}"'
        ' stroke-width="0.25"/>',
        _text(105, 19, h.name, _name_size(h.name), INK, font_weight="bold", text_anchor="middle"),
    ]
    parts += [
        _text(105, 25 + 4.5 * i, line, LINE_SIZE, INK, text_anchor="middle")
        for i, line in enumerate(h.lines)
    ]
    parts.append(f'<rect x="40" y="35" width="130" height="0.3" fill="{ACCENT}"/>')
    return parts


def starter_svg(style: str, header: Header, *, logo: bool = False) -> bytes:
    """The background for `style` (a key of STARTERS), with this header's name and lines.
    At most two lines are drawn under the name, so the text stays above the top margin: a
    third (the phone) joins the second."""
    lines = list(header.lines)
    if len(lines) > 2:
        lines = [lines[0], " · ".join(lines[1:])]
    h = Header(header.name, lines)
    if style == "plain":
        parts = _plain(h)
    elif style == "banded":
        parts = _banded(h, logo)
    elif style == "bordered":
        parts = _bordered(h)
    else:
        raise KeyError(style)
    body = "".join(parts)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm"'
        f' viewBox="0 0 210 297">{body}</svg>'
    ).encode()

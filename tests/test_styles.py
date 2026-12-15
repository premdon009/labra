"""The templates only use the CSS classes and variants the stylesheets define."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src" / "labra" / "templates"
STATIC = ROOT / "src" / "labra" / "static"
COMPONENTS = ("btn", "badge", "alert")

# A class attribute, possibly built by Jinja, then any data-* attributes after it.
TAG = re.compile(r"<[a-z][^>]*>", re.S)
CLASS_ATTR = re.compile(r'class="([^"]*)"')
DATA_ATTR = re.compile(r'data-(variant|size)="([^"{]+)"')


def stylesheet() -> str:
    sheets = [*(STATIC / "vendor").glob("basecoat-*.css"), STATIC / "labra.css"]
    assert len(sheets) == 2, sheets
    return "\n".join(p.read_text() for p in sheets)


def tags() -> list[tuple[str, str]]:
    found = []
    for path in sorted(TEMPLATES.rglob("*.html")):
        for tag in TAG.findall(path.read_text()):
            found.append((path.relative_to(TEMPLATES).as_posix(), tag))
    return found


def class_tokens(tag: str) -> set[str]:
    match = CLASS_ATTR.search(tag)
    if match is None:
        return set()
    plain = re.sub(r"\{[{%].*?[}%]\}", " ", match.group(1))
    return set(plain.split())


@pytest.mark.item("W54")
def test_component_classes_exist_in_the_stylesheets() -> None:
    css = stylesheet()
    missing = set()
    for where, tag in tags():
        for token in class_tokens(tag):
            if token.split("-")[0] in COMPONENTS and f".{token}" not in css:
                missing.add(f"{where}: {token}")
            # Basecoat 0.x spelled variants as classes; Jinja may still glue one on.
            if re.search(r'class="(btn|badge|alert)\{', tag):
                missing.add(f"{where}: a class name built by Jinja")
    assert sorted(missing) == []


@pytest.mark.item("W54")
def test_component_variants_exist_in_the_stylesheets() -> None:
    css = stylesheet()
    missing = set()
    used = 0
    for where, tag in tags():
        components = class_tokens(tag) & set(COMPONENTS)
        for attr, value in DATA_ATTR.findall(tag):
            for component in components:
                used += 1
                if f".{component}[data-{attr}={value}]" not in css:
                    missing.add(f"{where}: .{component} data-{attr}={value}")
    assert used > 100
    assert sorted(missing) == []

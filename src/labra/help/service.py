"""The user manual and the runbooks, read from their Markdown pages and shown inside the app.

The pages are the ones the documentation site is built from (docs/manual and docs/runbooks),
with the same order (the site's nav in zensical.toml). The image carries them inside the
package; a checkout reads them from the repository. Nothing is fetched from the internet, so
help works in a lab whose line is down.
"""

import base64
import posixpath
import re
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import cast

import markdown

from labra import SITE_URL

PACKAGE = Path(__file__).resolve().parent.parent
# Pages the app doesn't carry (install guide, developer notes, the plan) link to the site.
SITE = SITE_URL
EXTENSIONS = ["admonition", "attr_list", "def_list", "footnotes", "md_in_html", "tables", "toc"]
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
TITLE = re.compile(r"^title:\s*(.+?)\s*$", re.MULTILINE)
HEADING = re.compile(r"^# (.+?)\s*$", re.MULTILINE)
HREF = re.compile(r'(href|src)="([^"#:]*\.md)(#[^"]*)?"')
# A screenshot in a page, shown or linked: a relative src or href ending in img/<name>.png.
IMG_SRC = re.compile(r'(src|href)="([^"#:?]*img/[a-z0-9-]+\.png)"')
# The names the app serves from the manual's img/ folder: no folders, no other files.
IMAGE_NAME = re.compile(r"[a-z0-9-]+\.png")
SERVED_IMG = re.compile(r'src="/manual/img/([a-z0-9-]+\.png)"')
# A sample document in a page (a report or bill made from the demo data): a relative href
# ending in files/<name>.pdf, served from the manual's files/ folder.
FILE_HREF = re.compile(r'href="([^"#:?]*files/[a-z0-9-]+\.pdf)"')
FILE_NAME = re.compile(r"[a-z0-9-]+\.pdf")
SERVED_FILE = re.compile(r'href="/manual/files/([a-z0-9-]+\.pdf)"')
# Folders under docs/ that the app serves, and where: the manual's pages at /manual/<page>/,
# the runbooks at /manual/runbooks/<page>/.
SERVED = {"manual/": "", "runbooks/": "runbooks/"}


@dataclass(frozen=True)
class Page:
    name: str  # "admin/system", "runbooks/disk-full"
    title: str
    section: str
    html: str


def manual_dir() -> Path:
    bundled = PACKAGE / "manual"
    return bundled if bundled.is_dir() else PACKAGE.parent.parent / "docs" / "manual"


def runbooks_dir() -> Path:
    bundled = PACKAGE / "runbooks"
    return bundled if bundled.is_dir() else PACKAGE.parent.parent / "docs" / "runbooks"


def site_config() -> Path:
    bundled = PACKAGE / "manual" / "_site.toml"
    return bundled if bundled.is_file() else PACKAGE.parent.parent / "zensical.toml"


def _nav() -> list[tuple[str, list[str]]]:
    """(section, [paths under docs/]) for the manual's sections and the runbooks, in the
    site's order."""
    sections: list[tuple[str, list[str]]] = []
    for entry in tomllib.loads(site_config().read_text(encoding="utf-8"))["project"]["nav"]:
        for section, paths in entry.items():
            if section == "User manual":
                sections += [
                    item
                    for s in paths
                    if isinstance(s, dict)
                    for item in cast(dict[str, list[str]], s).items()
                ]
            elif section == "Runbooks":
                sections.append((section, paths))
    return sections


def _served(path: str) -> str | None:
    """The app's name for a page under docs/, or None when the app doesn't carry it."""
    for folder, prefix in SERVED.items():
        if path.startswith(folder):
            return prefix + path.removeprefix(folder).removesuffix(".md")
    return None


def _link(source: str, target: str, fragment: str) -> str:
    """A relative .md link in `source` (a path under docs/) as the app serves it."""
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), target))
    name = _served(path)
    if name is None:  # not carried by the app: the documentation site
        return f"{SITE}{path.removesuffix('.md')}/{fragment}"
    return f"/manual/{name}/{fragment}"


def image_path(name: str) -> Path | None:
    """The file behind /manual/img/<name>, or None when there is no such picture."""
    if not IMAGE_NAME.fullmatch(name):
        return None
    path = manual_dir() / "img" / name
    return path if path.is_file() else None


def file_path(name: str) -> Path | None:
    """The file behind /manual/files/<name>, or None when there is no such sample."""
    if not FILE_NAME.fullmatch(name):
        return None
    path = manual_dir() / "files" / name
    return path if path.is_file() else None


def _file(source: str, target: str) -> str:
    """A relative sample document in `source` (a path under docs/) as the app serves it."""
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), target))
    folder, _, name = path.rpartition("/")
    return f"/manual/files/{name}" if folder == "manual/files" else target


def _image(source: str, target: str) -> str:
    """A relative picture in `source` (a path under docs/) as the app serves it."""
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), target))
    folder, _, name = path.rpartition("/")
    return f"/manual/img/{name}" if folder == "manual/img" else target


def render(source: str, text: str) -> tuple[str, str]:
    """(title, HTML) of one Markdown page; `source` is its path under docs/."""
    front = FRONT_MATTER.match(text)
    found = TITLE.search(front.group(1)) if front else None
    if front:
        text = text[front.end() :]
    found = found or HEADING.search(text)
    title = found.group(1) if found else source
    html = markdown.markdown(text, extensions=EXTENSIONS, output_format="html")
    html = HREF.sub(lambda m: f'{m[1]}="{_link(source, m[2], m[3] or "")}"', html)
    html = IMG_SRC.sub(lambda m: f'{m[1]}="{_image(source, m[2])}"', html)
    html = FILE_HREF.sub(lambda m: f'href="{_file(source, m[1])}"', html)
    return title, html


def _read(path: str) -> str:
    folder, rest = path.split("/", 1)
    return ((manual_dir() if folder == "manual" else runbooks_dir()) / rest).read_text(
        encoding="utf-8"
    )


@lru_cache
def pages() -> dict[str, Page]:
    """Every page in the site's order, by name."""
    found: dict[str, Page] = {}
    for section, paths in _nav():
        for path in paths:
            name = _served(path)
            if name is None:
                continue
            title, html = render(path, _read(path))
            found[name] = Page(name, title, section, html)
    return found


def sections() -> list[tuple[str, list[Page]]]:
    grouped: dict[str, list[Page]] = {}
    for page in pages().values():
        grouped.setdefault(page.section, []).append(page)
    return list(grouped.items())


def _data_uri(name: str) -> str:
    """A served picture inlined, so the PDF fetches nothing. A missing one stays a link,
    which the PDF refuses and reports."""
    path = image_path(name)
    if path is None:
        return f"/manual/img/{name}"
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


@lru_cache
def manual_pdf(version: str) -> bytes:
    """The whole manual as one printable PDF, with the vendored fonts and nothing fetched."""
    from labra.printing.pdf import BASE_CSS, render_pdf
    from labra.web.templating import templates

    html = templates.get_template("help/manual_pdf.html").render(
        sections=sections(), version=version
    )
    html = SERVED_IMG.sub(lambda m: f'src="{_data_uri(m[1])}"', html)
    # A printed manual can't carry the sample PDFs: it links to them on the site.
    html = SERVED_FILE.sub(lambda m: f'href="{SITE}manual/files/{m[1]}"', html)
    rendered = render_pdf(html, stylesheets=[BASE_CSS, "labra-asset:pdf/manual.css"])
    if rendered.refused:
        raise RuntimeError(f"the manual named files it may not fetch: {rendered.refused}")
    return rendered.pdf

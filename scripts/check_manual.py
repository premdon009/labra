"""Keep the user manual in step with the screens.

    check_manual.py           exit 1 on any problem
    check_manual.py --write   also regenerate the features overview (docs/manual/index.md)
                              and the list of every screen (docs/manual/screens.md)

Rules:
- Every page route names its manual page (`@page("area/screen", ...)`), and that page exists.
- Every manual page has `features: [IDs]` front matter, and every ID is in the tracker.
- On a branch, a changed screen template needs its manual page changed too, unless a commit
  on the branch says `Manual: no change — <reason>`.
- docs/manual/index.md is the overview generated from the front matter, and is current.
- docs/manual/screens.md lists every screen with who can open it, generated from the routes,
  their guards and the roles every install starts with, and is current.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "docs" / "manual"
INDEX = MANUAL / "index.md"
SCREENS = MANUAL / "screens.md"
TEMPLATES = "src/labra/templates/"
# GET routes nobody looks at as a screen: probes, metrics, and the manual's own pictures.
MACHINE_PATHS = {"/healthz", "/readyz", "/metrics", "/manual/img/{name}", "/manual/files/{name}"}
FEATURES_RE = re.compile(r"^features:\s*\[([^\]]*)\]\s*$", re.MULTILINE)
TITLE_RE = re.compile(r"^title:\s*(.+?)\s*$", re.MULTILINE)
NO_CHANGE_RE = re.compile(r"^Manual: no change\b", re.MULTILINE)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_tracker import CHECK_RE, CHECKLIST, TRACKER, parse_tracker  # noqa: E402  after the path

if TYPE_CHECKING:
    from fastapi.routing import RouteContext


def front_matter(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---", 4)
    return text[4:end] if end != -1 else ""


def features(path: Path) -> list[str]:
    m = FEATURES_RE.search(front_matter(path))
    return [f.strip() for f in m.group(1).split(",") if f.strip()] if m else []


def title(path: Path) -> str:
    m = TITLE_RE.search(front_matter(path))
    return m.group(1) if m else path.stem


def manual_pages() -> list[Path]:
    return sorted(p for p in MANUAL.rglob("*.md") if not p.name.startswith("_") and p != INDEX)


@lru_cache
def screen_routes() -> dict[str, RouteContext]:
    """Route path → route, for every GET route a person looks at."""
    from fastapi.routing import APIRoute, iter_route_contexts

    from labra.app import create_app

    found = {}
    for route in iter_route_contexts(create_app().routes):
        if not isinstance(route.original_route, APIRoute):
            continue
        if route.path is None or "GET" not in (route.methods or set()):
            continue
        if route.path in MACHINE_PATHS:
            continue
        found[route.path] = route
    return found


def screens() -> dict[str, tuple[str | None, str | None]]:
    """Route path → (manual page, template) for every GET route a person looks at."""
    return {
        path: (
            getattr(route.endpoint, "__manual_page__", None),
            getattr(route.endpoint, "__template__", None),
        )
        for path, route in screen_routes().items()
    }


def check_registry(registry: dict[str, tuple[str | None, str | None]]) -> list[str]:
    problems = []
    for path, (page, _) in sorted(registry.items()):
        if page is None:
            problems.append(f"route {path}: no manual page; decorate it with @page(...)")
        elif not (MANUAL / f"{page}.md").is_file():
            problems.append(f"route {path}: manual page docs/manual/{page}.md doesn't exist")
    return problems


def check_front_matter(known_ids: set[str]) -> list[str]:
    problems = []
    for p in manual_pages():
        rel = p.relative_to(ROOT).as_posix()
        ids = features(p)
        if not ids:
            problems.append(f"{rel}: front matter needs `features: [IDs]`")
        problems += [f"{rel}: unknown tracker ID {i}" for i in ids if i not in known_ids]
    return problems


def git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout


def changed_on_branch() -> tuple[set[str], str] | None:
    """Files changed since this branch left master (committed or not), and the branch's
    commit messages. None when there is no master to compare with."""
    base = next(
        (b.strip() for ref in ("origin/master", "master") if (b := git("merge-base", "HEAD", ref))),
        None,
    )
    if base is None:
        return None
    files = set((git("diff", "--name-only", base) or "").split())
    files |= set((git("ls-files", "--others", "--exclude-standard") or "").split())
    messages = git("log", "--format=%B", f"{base}..HEAD") or ""
    return files, messages


def check_staleness(registry: dict[str, tuple[str | None, str | None]]) -> list[str]:
    branch = changed_on_branch()
    if branch is None:
        print("staleness: no master branch to compare with; not checked")
        return []
    files, messages = branch
    if NO_CHANGE_RE.search(messages):
        return []
    problems = []
    for path, (page, template) in sorted(registry.items()):
        if page is None or template is None:
            continue
        page_file = f"docs/manual/{page}.md"
        if TEMPLATES + template in files and page_file not in files:
            problems.append(
                f"{TEMPLATES}{template} changed but {page_file} didn't (route {path}); update "
                "the page, or add 'Manual: no change — <reason>' to a commit message"
            )
    return problems


def overview(titles: dict[str, str]) -> str:
    rows = []
    for p in manual_pages():
        rel = p.relative_to(MANUAL).as_posix()
        for fid in features(p):
            rows.append((fid, titles.get(fid, ""), title(p), rel))
    rows.sort(key=lambda r: (_id_key(r[0]), r[3]))
    lines = [
        "# Features",
        "",
        "<!-- Generated by scripts/check_manual.py --write from the pages' front matter. -->",
        "",
        "Every feature Labra has, and the manual page that explains it.",
        "",
        "| ID | Feature | Page |",
        "|---|---|---|",
    ]
    lines += [f"| {i} | {t} | [{pt}]({rel}) |" for i, t, pt, rel in rows]
    return "\n".join(lines) + "\n"


def manual_sections() -> dict[str, str]:
    """Manual page ("admin/system") → its section in the site's nav, in the nav's order."""
    nav = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))["project"]["nav"]
    found = {}
    for entry in nav:
        for paths in entry.get("User manual", []):
            if not isinstance(paths, dict):
                continue
            for section, pages in paths.items():
                for page in pages:
                    found[page.removeprefix("manual/").removesuffix(".md")] = section
    return found


def who_can_open(path: str, guards: set[str]) -> str:
    """The roles every install starts with that may open a screen behind these guards."""
    from labra.auth.deps import PUBLIC_PATHS
    from labra.org.permissions import SYSTEM_ROLES

    needed = guards - {"signed_in"}
    if not guards and path in PUBLIC_PATHS:
        return "Anyone"
    if not needed:
        return "Everyone signed in"
    roles = [r.name for r in SYSTEM_ROLES.values() if needed <= r.permissions]
    if len(roles) == len(SYSTEM_ROLES):
        return "Every role"
    return ", ".join(roles) or "No role, until an administrator gives one the permission"


def screens_page() -> str:
    """docs/manual/screens.md: every screen, grouped as the manual is, with who can open it,
    its guide page and its pictures."""
    import gen_manual_screenshots as shots

    from labra.auth.deps import route_guards

    sections = manual_sections()
    order = {name: n for n, name in enumerate(sections)}
    pictures: dict[str, list[str]] = {}
    for name, shot in sorted(shots.SHOTS.items()):
        pictures.setdefault(shot.route, []).append(name)
    asked_by = shots.wanted_on_pages()

    grouped: dict[str, list[tuple[int, str, str]]] = {}
    for path, route in screen_routes().items():
        template = getattr(route.endpoint, "__template__", None) or ""
        if template.rpartition("/")[2].startswith("_"):  # a part of a screen, not a screen
            continue
        guide = getattr(route.endpoint, "__manual_page__", None) or ""
        section = sections.get(guide, "Other")
        link = f"[{title(MANUAL / f'{guide}.md')}]({guide}.md)"
        shown = " · ".join(
            f"[{title(asked_by[n])}](img/{n}.png)" for n in pictures.get(path, []) if n in asked_by
        )
        row = (
            f"| `{path}` | {link} | {who_can_open(path, route_guards(route.dependant))} | {shown} |"
        )
        grouped.setdefault(section, []).append((order.get(guide, len(order)), path, row))

    lines = [
        "---",
        "title: Every screen",
        "features: [M25.6]",
        "---",
        "",
        "# Every screen",
        "",
        "<!-- Generated by scripts/check_manual.py --write from the app's routes. -->",
        "",
        "Every screen in Labra: its address, the page of this manual that explains it, who can",
        "open it, and its picture when the manual has one. Parts of an address in braces, like",
        "`{visit_id}`, stand for one record.",
        "",
        "*Who can open it* lists the roles every install starts with. An administrator can",
        "give a person more than one role, in each branch, on",
        "[Staff and roles](admin/users-and-roles.md).",
        "",
    ]
    for section in [*dict.fromkeys(sections.values()), "Other"]:
        rows = sorted(grouped.get(section, []))
        if not rows:
            continue
        lines += [
            f"## {section}",
            "",
            "| Address | Screen | Who can open it | Picture |",
            "|---|---|---|---|",
            *(row for *_, row in rows),
            "",
        ]
    return "\n".join(lines)


def _id_key(fid: str) -> tuple[str, list[int]]:
    m = re.match(r"([A-Z-]+[A-O]?)(\d+(?:\.\d+)?)", fid)
    if not m:
        return fid, []
    return m.group(1), [int(n) for n in m.group(2).split(".")]


def _plain(title: str) -> str:
    return re.sub(r"\*\*|~~", "", title).strip()


def checklist_titles() -> dict[str, str]:
    """Enterprise checklist IDs, titled with their text up to the first `;` or `(`."""
    titles = {}
    for line in CHECKLIST.read_text(encoding="utf-8").splitlines():
        m = CHECK_RE.match(line)
        if m:
            text = line[m.end() :].strip()
            titles[m.group(3)] = _plain(re.split(r"[;(]", text, maxsplit=1)[0])
    return titles


def main() -> int:
    parser = argparse.ArgumentParser(description="Keep the user manual in step with the screens.")
    parser.add_argument(
        "--write", action="store_true", help="regenerate the overview and the screens"
    )
    args = parser.parse_args()

    rows = parse_tracker(TRACKER.read_text(encoding="utf-8"))
    titles = {r.id: _plain(r.title) for r in rows} | checklist_titles()
    registry = screens()
    problems = check_registry(registry)
    problems += check_front_matter(set(titles))
    problems += check_staleness(registry)

    # The screens page first: the overview lists it from its front matter.
    for generated, make in ((SCREENS, screens_page), (INDEX, lambda: overview(titles))):
        wanted = make()
        current = generated.read_text(encoding="utf-8") if generated.is_file() else ""
        if wanted == current:
            continue
        name = f"docs/manual/{generated.name}"
        if args.write:
            generated.write_text(wanted, encoding="utf-8")
            print(f"wrote {name}")
        else:
            problems.append(f"{name} is stale; run scripts/check_manual.py --write")

    for p in problems:
        print(p)
    if not problems:
        print(f"manual: {len(registry)} screens, {len(manual_pages())} pages, all current")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

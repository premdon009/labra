"""The documentation website on GitHub Pages and the manual PDF it offers."""

import importlib.util
import re
import sys
import tomllib
from io import BytesIO
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml
from pypdf import PdfReader

from labra import __version__
from labra.help import service

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "pages.yml"


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "build_manual_pdf", ROOT / "scripts" / "build_manual_pdf.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_manual_pdf"] = module
    spec.loader.exec_module(module)
    return module


def _workflow() -> dict[Any, Any]:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _runs(job: dict[str, Any]) -> list[str]:
    return [" ".join(step["run"].split()) for step in job["steps"] if "run" in step]


def _uses(job: dict[str, Any]) -> list[str]:
    return [step["uses"].partition("@")[0] for step in job["steps"] if "uses" in step]


def _apt_packages(command: str) -> set[str]:
    m = re.search(r"apt-get install (.*?)(?:&&|\Z)", command)
    return {w for w in m.group(1).split() if not w.startswith("-")} if m else set()


@pytest.mark.item("W86")
def test_the_site_goes_where_the_apps_manual_links() -> None:
    config = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))
    assert config["project"]["site_url"] == service.SITE
    assert config["project"]["site_dir"] == "site"


@pytest.mark.item("W86")
def test_master_is_built_strictly_with_the_manual_pdf_and_published() -> None:
    workflow = _workflow()
    # PyYAML reads the bare key `on` as True.
    trigger = workflow[True]
    assert trigger["push"] == {"branches": ["master"]}
    assert "pull_request" not in trigger
    assert workflow["concurrency"]["cancel-in-progress"] is False
    build, deploy = workflow["jobs"]["build"], workflow["jobs"]["deploy"]
    runs = _runs(build)
    strict = runs.index("uv run zensical build --clean --strict")
    pdf = next(i for i, r in enumerate(runs) if "scripts/build_manual_pdf.py" in r)
    # The PDF goes into the built site, after the build that would wipe it.
    assert pdf > strict
    assert f"site/{_script().SITE_PATH}" in runs[pdf]
    assert '--commit "$GITHUB_SHA"' in runs[pdf]
    upload = next(s for s in build["steps"] if "upload-pages-artifact" in s.get("uses", ""))
    assert upload["with"]["path"] == "site"
    assert deploy["needs"] == "build"
    assert _uses(deploy) == ["actions/deploy-pages"]
    # Only the deploy job may write to Pages.
    assert workflow["permissions"] == {"contents": "read"}
    assert deploy["permissions"] == {"pages": "write", "id-token": "write"}
    assert "permissions" not in build


@pytest.mark.item("W86")
def test_the_pages_build_gets_the_images_pdf_libraries() -> None:
    build = _workflow()["jobs"]["build"]
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8").replace("\\\n", " ")
    image = _apt_packages(dockerfile)
    assert {"libpango-1.0-0", "libharfbuzz-subset0", "fontconfig"} <= image
    apt = next(r for r in _runs(build) if "apt-get install" in r)
    assert _apt_packages(apt) == image
    assert build["runs-on"] == "ubuntu-26.04"


@pytest.mark.item("W86")
def test_the_home_page_says_development_and_links_the_pdf_where_the_build_puts_it() -> None:
    home = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    assert f"]({_script().SITE_PATH})" in home
    assert "development build" in home.lower()
    # The site keeps the file name the app serves the same PDF under.
    assert _script().SITE_PATH == "manual/labra-manual.pdf"


@pytest.mark.item("W86")
def test_the_script_writes_the_manual_pdf_marked_as_a_development_build(
    tmp_path: Path,
) -> None:
    out = tmp_path / "site" / "manual" / "labra-manual.pdf"
    assert _script().main([str(out), "--commit", "0123456789abcdef"]) == 0
    reader = PdfReader(BytesIO(out.read_bytes()))
    cover = re.sub(r"\s+", " ", reader.pages[0].extract_text() or "")
    assert f"Version {__version__}, development build from master (0123456)" in cover
    text = " ".join(p.extract_text() or "" for p in reader.pages)
    for page in service.pages().values():
        assert page.title in re.sub(r"\s+", " ", text), page.title


@pytest.mark.item("W86")
def test_a_release_pdf_carries_the_plain_version() -> None:
    assert _script().label(None) == __version__
    assert _script().label("") == __version__

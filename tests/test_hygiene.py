"""Checks on the source itself: lint waivers, import contracts, text encodings, secret rules."""

import ast
import io
import json
import re
import shutil
import subprocess
import tokenize
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "labra"
PYTHON_ROOTS = ("src", "scripts", "tests")

NOQA = re.compile(r"#\s*noqa\b(?::\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*)?(?P<rest>.*)", re.I)
WORDS = re.compile(r"[A-Za-z]{2,}")


def python_files(*roots: str) -> list[Path]:
    return sorted(p for root in roots for p in (ROOT / root).rglob("*.py"))


def unexplained_noqa(source: str) -> list[int]:
    """Line numbers of `# noqa` comments with no reason after the codes or on the line above."""
    comments: dict[int, str] = {}
    code_lines: set[int] = set()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            comments[token.start[0]] = token.string
        elif token.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            code_lines.add(token.start[0])
    missing = []
    for line, text in comments.items():
        match = NOQA.search(text)
        if match is None or WORDS.search(match["rest"]):
            continue
        above = comments.get(line - 1, "")
        if line - 1 not in code_lines and WORDS.search(above):
            continue
        missing.append(line)
    return missing


@pytest.mark.item("W67")
def test_every_noqa_says_why() -> None:
    missing = [
        f"{path.relative_to(ROOT)}:{line}"
        for path in python_files(*PYTHON_ROOTS)
        for line in unexplained_noqa(path.read_text(encoding="utf-8"))
    ]
    assert not missing, "a `# noqa` needs a reason after its codes or on the line above: " + (
        ", ".join(missing)
    )


@pytest.mark.item("W67")
@pytest.mark.parametrize(
    ("source", "flagged"),
    [
        ("x = 1  # noqa: E501\n", [1]),
        ("x = 1  # noqa\n", [1]),
        ("x = 1  # noqa: E501, S101 -\n", [1]),
        ("x = 1  # noqa: E501  the URL can't wrap\n", []),
        ("x = 1  # noqa: S310 - https only\n", []),
        ("# The URL can't wrap.\nx = 1  # noqa: E501\n", []),
        ("y = 2  # a comment on code\nx = 1  # noqa: E501\n", [2]),
        ("s = '# noqa: E501'\n", []),
    ],
)
def test_noqa_reason_rules(source: str, flagged: list[int]) -> None:
    assert unexplained_noqa(source) == flagged


def contract_modules() -> set[str]:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    named: set[str] = set()
    for contract in config["tool"]["importlinter"]["contracts"]:
        for key in ("source_modules", "forbidden_modules", "containers", "allowed_importers"):
            named.update(contract.get(key, []))
    return named


@pytest.mark.item("W68")
def test_every_package_is_in_an_import_contract() -> None:
    packages = sorted(p.parent.name for p in PACKAGE.glob("*/__init__.py"))
    assert len(packages) > 10, packages
    named = contract_modules()
    loose = [
        name
        for name in packages
        if not any(m == f"labra.{name}" or m.startswith(f"labra.{name}.") for m in named)
    ]
    assert not loose, (
        f"add these packages to the import-linter contracts in pyproject.toml: {loose}"
    )


TEXT_CALLS = {"open", "read_text", "write_text"}


def missing_encoding(source: str) -> list[int]:
    """Lines of text-mode open, read_text and write_text calls that don't pass an encoding."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
        if name not in TEXT_CALLS or any(k.arg == "encoding" for k in node.keywords):
            continue
        constants = [a.value for a in node.args if isinstance(a, ast.Constant)]
        modes = [*constants]
        modes += [
            k.value.value
            for k in node.keywords
            if k.arg == "mode" and isinstance(k.value, ast.Constant)
        ]
        if name == "read_text" and node.args:
            continue  # read_text(encoding) takes it first
        if name == "write_text" and len(node.args) > 1:
            continue
        if name == "open":
            if isinstance(func, ast.Attribute) and len(constants) != len(node.args):
                continue  # os.open(fd, flags), Image.open(file): not a text file
            if isinstance(func, ast.Name) and len(node.args) > 3:
                continue  # encoding given by position
            if any(isinstance(m, str) and "b" in m for m in modes):
                continue
        found.append(node.lineno)
    return found


@pytest.mark.item("W71")
def test_text_files_name_their_encoding() -> None:
    missing = [
        f"{path.relative_to(ROOT)}:{line}"
        for path in python_files("src", "scripts")
        for line in missing_encoding(path.read_text(encoding="utf-8"))
    ]
    assert not missing, 'pass encoding="utf-8" (the locale may not be UTF-8): ' + ", ".join(missing)


@pytest.mark.item("W71")
@pytest.mark.parametrize(
    ("source", "flagged"),
    [
        ("open(p)\n", [1]),
        ("open(p, 'w')\n", [1]),
        ("open(p, 'rb')\n", []),
        ("open(p, mode='wb')\n", []),
        ("open(p, encoding='utf-8')\n", []),
        ("path.open('a')\n", [1]),
        ("path.open()\n", [1]),
        ("path.open('rb')\n", []),
        ("os.open(part, flags, 0o600)\n", []),
        ("Image.open(io.BytesIO(data))\n", []),
        ("path.read_text()\n", [1]),
        ("path.read_text('utf-8')\n", []),
        ("path.write_text(text)\n", [1]),
        ("path.write_text(text, encoding='utf-8')\n", []),
    ],
)
def test_encoding_rules(source: str, flagged: list[int]) -> None:
    assert missing_encoding(source) == flagged


# Assembled at run time so the scan of this file finds nothing.
SAMPLES = {
    "labra-database-url": "postgresql+psycopg://labra:" + "Qz7pW2xR9kLm" + "@db/labra",
    "labra-smtp-url": "LABRA_SMTP_URL=smtps://desk:" + "Hv4nT8qY2wPa" + "@mail.example.test:465",
    "labra-setting": "LABRA_METRICS_" + "TOKEN=" + "Rb6xK1mZ9qWe3Tn",
    "labra-restic-password": "RESTIC_" + "PASSWORD=" + "Fw2kP9zQ7xMn",
    "labra-heartbeat-url": "https://hc-" + "ping.com/" + "3f2a9c1e-7b4d-4e8a-9c2f-1a6b8d0e5f47",
}


def gitleaks_rules(folder: Path) -> set[str]:
    report = folder / "report.json"
    subprocess.run(
        [
            shutil.which("gitleaks") or "gitleaks",
            "dir",
            "--config",
            str(ROOT / ".gitleaks.toml"),
            "--no-banner",
            "--report-format",
            "json",
            "--report-path",
            str(report),
            str(folder / "scan"),
        ],
        capture_output=True,
        check=False,
    )
    return {finding["RuleID"] for finding in json.loads(report.read_text(encoding="utf-8"))}


@pytest.mark.item("W70")
@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks isn't installed")
def test_gitleaks_finds_labras_own_secrets(tmp_path: Path) -> None:
    scan = tmp_path / "scan"
    scan.mkdir()
    (scan / "settings.env").write_text("\n".join(SAMPLES.values()) + "\n", encoding="utf-8")
    (scan / "rclone.conf").write_text(
        "[offsite]\ntype = s3\nsecret_access_key = " + "Lp3mX8vQ2nRt6Kw" + "\n", encoding="utf-8"
    )
    assert gitleaks_rules(tmp_path) >= {*SAMPLES, "labra-rclone-config"}


@pytest.mark.item("W70")
@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks isn't installed")
def test_gitleaks_lets_made_up_values_and_templates_pass(tmp_path: Path) -> None:
    scan = tmp_path / "scan"
    scan.mkdir()
    (scan / "test_x.py").write_text(
        'a = "postgresql+psycopg://labra:' + "not-a-real-pass" + '@db/labra"\n'
        'b = f"postgresql://{app.name}:' + "{app.password}" + '@db/labra"\n'
        'c = "LABRA_METRICS_' + "TOKEN=${LABRA_METRICS_TOKEN_FROM_VAULT}" + '"\n',
        encoding="utf-8",
    )
    assert gitleaks_rules(tmp_path) == set()


def test_check_secrets_uses_the_labra_rules() -> None:
    script = (ROOT / "scripts" / "check_secrets.sh").read_text(encoding="utf-8")
    assert script.count("--config .gitleaks.toml") == 2

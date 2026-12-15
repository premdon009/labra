---
items: [W01, W08, W23, W25, W32, W37, W46, W72, W82, W87]
---

# Developer setup

## Tools
| Tool | Needed for | Install |
|---|---|---|
| uv | Python, dependencies, running everything | <https://docs.astral.sh/uv/> |
| Docker with Compose | tests (throwaway Postgres) and the full stack | Docker Engine, or Docker Desktop with WSL integration on |
| gitleaks | secret scan in pre-commit and the gate | package manager or GitHub release |
| osv-scanner | vulnerability scan of `uv.lock` | package manager or GitHub release |
| shellcheck | lints `scripts/*.sh` in pre-commit and the gate | `sudo apt-get install shellcheck` or package manager |
| git-cliff | changelog drafts (releases only) | `uv tool install git-cliff==2.14.2` (puts it on `PATH`) |
| Pango, HarfBuzz (with its subset library) and fontconfig | PDFs: reports, bills, letterheads (WeasyPrint) | `sudo apt-get install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 fontconfig`, the Dockerfile's list |

`scripts/check_tools.sh` prints what's present and which versions. Missing required tools fail the gate; missing optional ones show as warnings. GitHub's runners get the optional tools from `scripts/install_ci_tools.sh` (gitleaks and osv-scanner pinned by version and SHA-256, git-cliff through uv, shellcheck from apt).

## First run
```bash
uv sync                                   # creates .venv from uv.lock
uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
scripts/ci_local.sh                       # all gates
uv run labra serve                        # http://127.0.0.1:8000
```

Run one stage with `scripts/ci_local.sh --only lint` (stages: preflight, hygiene, lint, types, imports, services, tests, tracker, manual, docs, audit, stack). `--dry-run` lists the stages without running them. `--strict` counts a `WARN` as a `FAIL`: GitHub CI and the release workflow run the gate that way, so a check that couldn't run there fails the run instead of passing unseen. Locally, without `--strict`, a missing tool or Docker still shows as `WARN`. The types, manual, docs and audit stages need nothing from the tests, so a run with the tests starts them in the background alongside the tests, each writing its own log, and prints their results afterwards in the usual order; the tests wait for them before the serial run. `LABRA_CI_SIDE=off` runs them one after another.

The hygiene stage's banned-terms check (AGENTS.md rule 2) reads its list from outside the
repository, `~/.config/labra/banned-terms.txt` or the file `LABRA_BANNED_TERMS` names, one
term per line; without one it shows as `WARN`. GitHub CI writes the list from the repository
secret `BANNED_TERMS`. A run without that secret, such as a fork's pull request, skips the
check (`LABRA_BANNED_TERMS_OPTIONAL=1`); the release workflow fails without it.

## Gate run logs
Every gate run keeps its logs in `.ci/runs/<UTC time>/`, and prints the directory at the end as `Logs: …`:

| File | What it holds |
|---|---|
| `<stage>.log` | everything the stage printed |
| `summary.txt` | the stage table, and the failed and flaky tests when the tests stage failed |
| `pytest.txt` | the test output, with the failed, errored, skipped and re-run tests named at the end |
| `failed-tests.txt` | one line per failed or flaky test |
| `flaky.txt` | the flaky tests' IDs, one per line (only when there are some) |
| `rerun-detail.txt` | the last 40 lines of each re-run test's first failure, flaky or not |
| `flaky-detail.txt` | the same for the flaky tests only: what went wrong the first time |
| `junit.xml` | the test results as JUnit XML, which GitLab, Forgejo, Jenkins, Allure, IDEs and most CI systems read; a re-run test is listed twice |
| `junit-serial.xml` | the same for the tests marked `serial`, which run after the others |
| `coverage.json` | coverage per file |
| `failed` | an empty marker: some stage failed |

The gate re-runs a failed test once. A test that fails both times fails the gate as before. A test that passes on its re-run is **flaky**: it still fails the gate, labelled `flaky (passed on re-run)` and listed in `flaky.txt`, and the end of its first failure is in `flaky-detail.txt` (`tests/conftest.py` writes it as the test runs). Fix it; don't re-run the gate until it goes green. A plain `uv run pytest` doesn't re-run anything.

Each tests stage also appends to `.ci/runs/history.tsv`, which the pruning never removes: one row per run, and one per failed or flaky test, with the run and the commit (`-dirty` when the tree had changes). It's tab-separated, so a spreadsheet, `awk` or pandas read it as it is. `uv run python scripts/flaky_report.py` lists the tests that went wrong, the most flaky first (`--last 20` for the newest runs only); delete the file to start again. In CI the history starts fresh each run (X45).

Every run also appends each stage's result and seconds to a ledger outside the repo, `~/.local/state/labra/ci-ledger.tsv` (set `LABRA_CI_LEDGER` to another file, or to `off`), with the run, the commit and the mode (`full`, `fast` or `only`). `uv run python scripts/ci_ledger.py` prints each stage's median time per week, from the runs where it passed (`--weeks 12` for more weeks), so a stage that slowly gets slower shows.

The newest 10 runs are kept, and so is the newest failed run, however old, so an intermittent failure can be found after a green run. `.ci/` is ignored by git and by the gate's own scans.

Another CI system sets `LABRA_CI_LOGS` to a directory outside the checkout and collects it as an artifact; GitHub CI does this and uploads it when the gate fails.

## Tests and Docker
Tests that need Postgres are marked `db` and start a `postgres:18` container through testcontainers. When Docker isn't reachable they're **skipped with a reason**, and the gate reports the test stage as `WARN`, never `PASS`.

The tests marked `e2e` drive a working day in a real browser with the keyboard: the front desk, the lab bench, and the report from release to hand-over and the owner's figures. Install the browser once with `uv run playwright install chromium`. Without it the test is skipped with the reason "no browser for e2e tests" and the test stage is `WARN`.

`tests/test_db_pdf_snapshots.py` keeps the words of a 3-page report and of a bill, with their positions, in `tests/goldens/`. After a deliberate change to a PDF template or its CSS, write them again with `LABRA_WRITE_GOLDENS=1 uv run pytest tests/test_db_pdf_snapshots.py` and review the JSON diff before committing it.

The goldens were written on Ubuntu 26.04 with its Pango and HarfBuzz, and GitHub CI runs the tests on `ubuntu-26.04` with the same libraries as the image (`tests/test_tooling.py` checks that the workflows' list matches the Dockerfile's). Another build of those libraries can move text by a fraction of a point, which the test's tolerance absorbs. If CI moves to a newer Ubuntu and the snapshots fail, write the goldens again on that release, check that only positions moved by small amounts, and commit them with the runner change. Without `libharfbuzz-subset0`, WeasyPrint warns that it is using fontTools instead of HarfBuzz-Subset for each font: the PDFs look the same, but fontTools is slower and WeasyPrint plans to drop it.

The gate runs the tests in parallel with pytest-xdist: one worker per CPU, at most 8, and all of a file's tests on the same worker. Each worker starts its own Postgres container, or, with `LABRA_TEST_DATABASE_URL`, uses its own database on that server (`labra_test` becomes `labra_gw0_test`, `labra_gw1_test`, …, created when missing, so the role needs `CREATEDB`). `LABRA_TEST_WORKERS=4 scripts/ci_local.sh` sets the number of workers. The tests that hold a time budget are marked `serial`; the gate runs them afterwards, on their own, so the other workers can't slow them down.

A plain `uv run pytest` runs everything one test at a time, which is the easiest way to debug. Add `-n auto` for the gate's parallel run, or `-n 0` to turn it off again in a command that has it.

On Windows with WSL: turn on *Settings ▸ Resources ▸ WSL integration* in Docker Desktop for your distribution, so `docker` inside WSL talks to the Docker Desktop engine.

## Settings
Process settings come from `LABRA_*` environment variables (`src/labra/core/config.py`). Any of them can instead be read from a file by setting `LABRA_<NAME>_FILE`, which is how Docker secrets are passed. Never commit `.env` files.

Platform services (login, files, errors, metrics, mail) are chosen by settings; see [ADR-0008](../adr/0008-platform-ports.md).

## Optional: agent tooling
- **Serena** (code navigation for AI agents): `uv tool install serena-agent`, once per machine. `.mcp.json` starts it per project.
- **rtk** (compresses shell output to save tokens): if installed, its `Read` output is compressed, so read exact bytes with `rtk proxy cat <file>` before editing.

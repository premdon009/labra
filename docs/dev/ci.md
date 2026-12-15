---
items: [W69, W73, W77, W79, W80, W81, W82, W83, W84, W85]
---

# CI and the gate

One script, `scripts/ci_local.sh`, is the gate. GitHub runs the same script, so a green run
on your machine is a green run there. This page covers its stages and what each one catches,
how the work is split into lanes, and where the time goes. How to write the tests themselves
is in [Testing](testing.md); the container runtimes and their portability rows are in
[Container runtimes](runtimes.md).

## Stages
Each stage ends PASS, FAIL, WARN or SKIP. WARN means "could not be checked" (a tool or Docker
is missing) and is never a pass; `--strict`, which GitHub runs, counts it as a FAIL.

| Stage | Runs | Catches |
|---|---|---|
| preflight | `uv lock --check`, `scripts/check_tools.sh` | a lock file out of step with `pyproject.toml`; a missing optional tool, reported so its check isn't silently skipped |
| hygiene | footprint, changelog dates, version gate, banned terms, shellcheck | a home path or hostname in a committed file; a changelog entry with a bad date; a version bump without its gate; a banned product name; a shell bug |
| lint | `ruff check`, `ruff format --check` | the rules in `pyproject.toml` (below), and unformatted code |
| types | `pyright` | type errors |
| imports | `lint-imports` | a layer importing one it mustn't, such as domain code using an adapter instead of a port (ADR-0008) |
| services | `scripts/check_services.py --check` | a port, setting or Compose service missing from the service register |
| tests | pytest, then `scripts/check_coverage.py` | failing or flaky tests; coverage below the floors |
| tracker | `scripts/check_tracker.py` | a malformed tracker row, or an ID used that doesn't exist |
| manual | `scripts/check_manual.py`, `gen_manual_screenshots.py --check` | a screen without its manual page, or a page older than its screen |
| docs | `check_docs_linked.py`, `zensical build --strict` | a page outside the navigation, a broken link, a build warning |
| audit | `audit_deps.py --check`, pip-audit, osv-scanner, gitleaks | a dependency without its row, an unpinned action, a known vulnerability, a committed secret |
| stack | image build, `check_image.sh`, `stack_smoke.sh` | an image or Compose stack that doesn't start; only with `--only stack` |

`scripts/ci_local.sh --help` lists the options. Each run keeps its logs in `.ci/runs/<time>/`.

### Ruff rules measured and rejected
Ruff runs `E F I B UP S SIM RUF PTH BLE DTZ T20 C4 RET N C90 TRY400`. On 2026-12-15 these
families were measured against the whole repository and left out:

| Family | Hits | Why it stays out |
|---|---|---|
| `D` docstrings | 2317 | mostly a docstring on every test function, which the test name already says |
| `PL` pylint | 977 | 557 are magic numbers (`PLR2004`), mostly expected values in tests; 142 argument counts are FastAPI routes' form fields |
| `PT` pytest style | 355 | 319 are `PT018`, splitting `assert a and b`, which costs more lines than it gains |
| `FBT` boolean arguments | 174 | keyword-only flags would touch every route and service signature for no bug found |
| `ANN` annotations | 138 | pyright already checks types where they're written |
| `TRY`, `EM` exception messages | 121, 114 | the house style is a plain message in the `raise` |
| `ARG` unused arguments | 80 | 71 are FastAPI dependencies and pytest fixtures used for their effect |
| `FURB`, `ISC`, `INP`, `SLF`, `PERF`, `TC`, `A`, `ERA` | 28, 21, 21, 10, 9, 5, 4, 1 | few hits, and none a bug |

`G`, `PIE`, `LOG` and `ASYNC` had no hits; adding them would cost nothing today.

## Lanes
Work is checked in four lanes, from fastest to slowest:

1. **While you work:** the tests your edits reach, with pytest-testmon ([Testing](testing.md#the-affected-tests-loop)).
2. **Before each commit:** `scripts/ci_local.sh`, every stage but `stack`, about 5½ minutes on
   an 8-thread laptop (the tests 311 s of it). types, manual, docs and audit run in the background alongside the tests
   (`LABRA_CI_SIDE=off` runs them one after another).
3. **Before a push:** `scripts/ci_local.sh --only stack` when the image, Compose or scripts
   changed, and `scripts/ci_portability.sh --if-needed`, which runs only the portability rows
   the branch's changes affect ([Container runtimes](runtimes.md)).
4. **On GitHub,** for each pull request into master:
    - `ci`: `checks` (every stage but the tests), `tests` (three shards), `gate` (all passed,
      coverage combined) and `image` (amd64 and arm64). The ruleset requires `gate` and `image`.
    - `portability`: every row, only for pull requests into master.

## Where the time goes
Measured on 2026-12-15, before the cuts below (W73).

**GitHub `ci` workflow** (4-CPU runner): the `gate` job took 465–472 s.

| Step | Time |
|---|---|
| `scripts/ci_local.sh --strict` | 431–435 s |
| — of which the tests stage | 391–395 s (parallel 358–361 s, serial 28–29 s) |
| — preflight, types, audit, docs, manual | 10, 18–19, 3–4, 2, 2 s |
| `playwright install --with-deps chromium` | 16–18 s |
| apt packages | 8–9 s |
| `install_ci_tools.sh` | 3 s |

The `image` job took 22–106 s: its build is 5 s when the buildx cache has the layers (a pull
request) and 78 s when it hasn't (master).

**GitHub `portability` workflow:** nine rows in parallel, the longest incus at 474 s, then
podman-compose 426 s, podman 422 s, podman-nginx 366 s, outside-postgres 344 s, nerdctl
303 s, docker-caddy 286 s, docker-nginx 209 s, builders 175 s.

**Local gate** (8 threads): 1198 tests passed in 256 s of wall time on 8 workers. Summed over
all tests, setup took 1053 s and the test bodies 805 s:

- 70 setups took 5 s or more (543 s together), mostly the first test of a file in
  `test_db_lab_entry`, `test_db_report_release` and the browser tests, which start a database
  or a browser and server.
- The slowest files: `test_db_report_release` 132 s, `test_db_lab_entry` 114 s,
  `test_db_catalog_web` 98 s.
- The slowest tests: the whole-manual PDF in `test_help` (29 s) and `test_docs_site` (24 s),
  and the browser's report day (20 s).
- The serial tests: 6 tests, 46 s (web vitals 26 s, the worklist budget 15 s).

**Local stack stage:** 211 s, of which the stack takes 20 s to answer after its images are
built. **Local portability:** all rows 25–35 minutes, the builders row 13 of them.

## The cuts
Each cut was measured against the numbers above.

| Row | Cut | Saving |
|---|---|---|
| W82 | types, manual, docs and audit run alongside the tests | local gate about 345 s → 314 s |
| W84 | `ci_portability.sh --if-needed` runs only the rows a change affects; the builders row skips Kaniko unless its inputs changed | a branch that changes only what the workflow doesn't watch (docs, most tests) runs no row; a migration runs only outside-postgres; a Compose change runs the seven stack rows without builders. Kaniko, most of the builders row's 13 minutes, runs only when its inputs change |
| W77 | `portability` runs only for pull requests into master | a pull request stacked on another branch no longer starts nine jobs |
| W79 | the fast `checks` job, apart from the tests | a lint, tracker, manual or docs failure shows in about a minute instead of 7½ |
| W80 | the tests in three shards balanced by `tests/durations.json` | locally each shard took 104–143 s against 256 s for the whole run; on GitHub an estimate of the tests' 6½ minutes falling to about 2½ per shard plus setup, to be measured on the first pull request |
| W78 | a newer push to a pull request cancels the run it supersedes | (already in place; checked) |
| W79 | every job in every workflow has a `timeout-minutes` well past its usual time, and the tests' browser install is stopped and tried again after 4 minutes | a stalled Ubuntu mirror held a test shard for over 10 minutes on this change's first runs; without a limit GitHub waits 6 hours |

Two cuts were measured and dropped:

- **W83, a template database.** Migrating a fresh database takes 0.22 s and seeding it
  0.33 s, against 0.04 s to clone a template. About 30 tests use a database of their own
  (`committed_engine`), spread over 8 workers, so the template would save about 1 s of wall
  time, not worth a second database to keep in step.
- **W81, caching the apt packages.** The apt step takes 8–9 s, not the 31 s first noted, about
  what restoring a cache would take. The `image` job already reuses the buildx layer cache
  (`cache-from: type=gha`), which is why its build is 5 s on a pull request.

## Splitting the tests on GitHub
The `tests` job runs three times, each with `LABRA_TEST_SHARD=1/3`, `2/3` or `3/3`. The split
and how to refresh `tests/durations.json` are in [Testing](testing.md#splitting-the-tests).
Each shard runs `scripts/ci_local.sh --strict --only tests`, which skips the coverage floors in
shard mode and keeps the coverage data in `COVERAGE_FILE`. Each shard uploads that file; the
`gate` job downloads the three, combines them with `coverage combine`, and runs
`scripts/check_coverage.py` on the result. A failing shard uploads its logs as
`ci-logs-tests-<n>`, and a failing `checks` job as `ci-logs-checks`.

`gate` runs even when a job it needs failed, and then fails itself: a required check that is
skipped counts as passed, so it must never be skipped.

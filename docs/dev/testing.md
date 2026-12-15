---
items: [W69, W80, W85]
---

# Testing

What to test when you change Labra, how the suite is laid out, and the checks that fail when
code and its records drift apart. The gate that runs all of this is described in
[CI and the gate](ci.md).

## What a change needs
Every change ships its tests in the same pull request (AGENTS.md, rule 4). As a rule of thumb:

- **A rule or a calculation** (money, ages, flags, formulas, numbering): unit tests with the
  edge cases written out, no database. `tests/test_money.py` and `tests/test_flags.py` are the
  pattern.
- **A service** that reads or writes the database: a `test_db_*.py` test using the `db` or
  `seeded` fixture, checking the rows *and* the audit and outbox rows it should leave.
- **A screen**: a `db_client` test that the route answers for the roles that may use it and
  refuses the others, and that the page shows what it should. Its manual page changes in the
  same commit (`scripts/check_manual.py` checks).
- **Keyboard, focus, layout or timing**: a browser test under `tests/e2e/`.
- **A script under `scripts/`**: a test that runs it, usually against a fake (`tests/fakes.py`
  or a stub binary on `PATH`), as `tests/test_tooling.py` does.

Label each test with the tracker row it proves: `@pytest.mark.item("W80")`. A test may carry
several labels. Use synthetic data only: made-up names, numbers and results (AGENTS.md, rule 1).

## Layout and fixtures
| Where | What |
|---|---|
| `tests/test_*.py` | unit tests, no database |
| `tests/test_db_*.py` | tests that need Postgres |
| `tests/e2e/` | Chromium through Playwright, against a live server (`live_url`) |
| `tests/goldens/` | recorded PDF outputs (below) |
| `tests/fakes.py` | in-memory adapters for the platform ports (files, errors, heartbeats, mail), each passing the same contract tests as the real one |
| `tests/durations.json` | each test file's time, for splitting the tests on GitHub |

The fixtures in `tests/conftest.py`:

- `pg_engine`: one migrated Postgres database per pytest-xdist worker, started with
  testcontainers, or the server in `LABRA_TEST_DATABASE_URL`.
- `db`: a session inside a transaction that is rolled back after the test. Fast; use it by
  default.
- `seeded`: `db` with the starter catalog, people and ranges.
- `committed_engine`: a fresh database of its own, for code that commits or opens its own
  connections (sign-in, background jobs, the browser tests).
- `db_client`: a `TestClient` on `db`.

## Markers
- `db`: added for you when a test uses a database fixture. Without Docker and without
  `LABRA_TEST_DATABASE_URL` these tests skip with a reason, and the gate reports the tests
  stage as WARN (unchecked), never as passed.
- `e2e`: needs Chromium (`uv run playwright install chromium`); skipped with a reason without
  it.
- `serial`: a test that holds a time budget, so the gate runs it after the parallel tests,
  on an idle machine.
- `item(id)`: the tracker row the test proves.

## Golden outputs
`tests/test_db_pdf_snapshots.py` keeps the words of a 3-page report and of a bill, and where
each sits on the page, in `tests/goldens/`. A template, CSS or PDF-engine change that moves
text fails it and shows a diff. Positions are compared with a small tolerance, so a different
build of the text shaping library passes while a moved column fails. After a deliberate
change:

```bash
LABRA_WRITE_GOLDENS=1 uv run pytest tests/test_db_pdf_snapshots.py
git diff tests/goldens/   # review it before committing
```

The goldens were written on Ubuntu 26.04, the release GitHub's runners use.

## Drift checks
These fail when code and the records that describe it drift apart. Each runs in the gate.

| Check | Fails when |
|---|---|
| `scripts/check_manual.py` | a screen has no manual page, or its page is older than the screen |
| `scripts/gen_manual_screenshots.py --check` | a page names a picture or sample PDF with no generator row or no file |
| `scripts/check_docs_linked.py` | a page is missing from the site's navigation, a navigation entry has no page, or a relative link doesn't resolve |
| `scripts/check_tracker.py` | a tracker row is malformed, a done row has no date and commit, or an ID used in docs, tests or commits doesn't exist |
| `scripts/check_services.py --check` | the service register (`docs/dev/services.md`) misses a port, setting or Compose service, or names a proof that doesn't exist |
| `scripts/audit_deps.py --check` | a package, image or action has no row in `docs/DEPENDENCIES.md`, a row's version differs from the lock, or an action or image isn't pinned by digest |
| `tests/test_hygiene.py` | a `# noqa` has no reason, a package is in no import contract, a file is opened without `encoding=`, or the secret rules lose a Labra shape |
| `tests/test_tooling.py` | the workflows, the Dockerfile's packages and the gate's own scripts disagree with each other |

## The affected-tests loop
While a change is in progress you can run only the tests its edits can reach, with
[pytest-testmon](https://testmon.org). Testmon records which lines each test executes and,
on the next run, picks the tests whose lines changed:

```bash
uv run --with 'pytest-testmon==2.4.1' pytest --testmon tests/test_money.py   # the first run records
uv run --with 'pytest-testmon==2.4.1' pytest --testmon tests/test_money.py   # then: only what your edits reach
```

`uv run --with` adds it for that run only. It is not in the lock file and the gate never
uses it ([row in DEPENDENCIES](../DEPENDENCIES.md)). Its record is `.testmondata` in the
checkout, which git ignores. The first full run records every test and takes as long as the
suite run one at a time, so start with the files you're working on. Testmon can miss a change
it can't see in Python lines, such as a template, a migration, a fixture file or an
environment variable, so **the full gate (`scripts/ci_local.sh`) still runs before every
commit**.

## Splitting the tests
GitHub runs the tests as three jobs. `LABRA_TEST_SHARD=K/N` makes pytest keep only the K-th of
N shares of the test files: the files are sorted longest first by `tests/durations.json` and
each goes to the share with the least time so far, so every job computes the same split and
the shares take about as long each. A file not in the record counts as 1 second. Refresh the
record from a full local gate run when the split drifts (a share more than a minute longer
than the others on GitHub):

```bash
uv run python scripts/test_durations.py .ci/runs/<run>/junit*.xml
```

Try a share locally with `LABRA_TEST_SHARD=2/3 scripts/ci_local.sh --only tests`.

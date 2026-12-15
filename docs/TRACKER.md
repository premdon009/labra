# Labra tracker
Every feature, work item and checklist item has a **permanent ID**. This table is the one place to see what's left. It's committed to the repo as `docs/TRACKER.md` and updated in the same PR that finishes an item.

**ID scheme:**
| Prefix | Meaning | Defined in |
|---|---|---|
| `W01`… | Project / infrastructure work (repo, CI, install, pilot) | this tracker |
| `M01`… | Minimal-version features | §1a feature table |
| `X01`… | Next expansion (0.x after the pilot) | §1b, §1c |
| `LT01`… | Later (1.x / 2.x) | §1b, §1c, §2 |
| `R01`… | Rejected, kept with the reason so it isn't proposed again without reading why | §1b, §1c |
| `EC-A01`… | Enterprise checklist items (letter = checklist section) | §14a |
| `M17.1` | Sub-item (dotted), used when one item is split | wherever split |

**Rules:**
- IDs are never renumbered or reused. A dropped item stays in the table, struck through, with status `dropped` and the reason.
- A new idea takes the next free number in its prefix. It's added here in the same change that adds it to the docs.
- **Status** goes `todo` → `doing` → `done`, or `blocked` / `dropped` (each with a reason). On `done`, strike through the ID and title, then fill in the date and the branch's main commit, in the work PR itself ([workflow step 7](dev/workflow.md) — never a status-only PR). Example: `| ~~M08~~ | ~~Barcode sample labels~~ | P | done | 2026-11-02 · 1a2b3c4 |`. Older rows cite a PR number instead (`· #14`).
- Branches, commits and PRs carry the ID, e.g. `feat/m07-billing` and `feat(billing): M07 part payment and dues`. Then `git log --grep M07` shows an item's whole history.
- Manual pages list the IDs they document (`features: [M07]` front matter). That keeps the manual's features overview (§13a) linked to this table.
- **Each item is ticked in one place only.** Features are ticked here. Checklist items are ticked in `docs/ENTERPRISE_CHECKLIST.md`; this table only shows their counts per section, filled in by a script, so the two can't disagree.

**Tracker tooling (adopted by the owner 2026-10-08; built as W08.1, mirror deferred as X34):**
1. **Status column plus strike-through,** not strike-through alone. The strike makes done items stand out; the status, date and commit make each one auditable and searchable.
2. **`scripts/check_tracker.py` in CI and pre-commit.** It fails on:
   - a duplicate ID
   - an ID used in docs or commits but missing here
   - a `done` row without a date and a commit hash (or PR number)
   - an old ID that was removed or renumbered
   - a status row or progress line in any other doc (statuses live only in `docs/TRACKER.md`)

   It also rewrites the progress line and the checklist counts, so nobody counts by hand.
3. **Release gate:** the pilot tag can't be created while any `W`, `M` or gate-P `EC` item is still open. The script checks this. A pilot candidate (`v0.1.0rcN`) skips W09, W11, W12 and EC-G02, which can only close on or after it (W47).
4. **Later, mirror to GitHub Issues + Projects (X34).** While it's a one-person project, the markdown table is faster, works offline and gets reviewed in PRs. When outside contributors arrive, open one issue per open ID (e.g. `[X15] Culture & sensitivity`) on a Projects board, and decide in an ADR whether the issues or this file is the source of truth. Not now.

**Progress** (maintained by the script): Work 48/55 · Minimal 44/44 · After pilot (P2) 40/46 · Checklist gate P 53/61 · gate 1 0/31

**Gate `P2`** (owner, 2026-10-08, pilot-first cut, §18.2): the item is part of the minimal version but is built in the first release *after* the pilot. The pilot tag is checked against gate `P` only. `P2` items must be done before the first tagged release after the pilot.

## Work and minimal version (gate P, all must be done before the pilot)
| ID | Item | Gate | Status | Done (date · PR) |
|---|---|---|---|---|
| ~~W01~~ | ~~Repo scaffold: README, licence, community files, CI, pre-commit, gitleaks (§13)~~ | P | done | 2026-10-09 · af39ae4 |
| ~~W02~~ | ~~Research and compliance docs from the zip; ADR-0001 to 0008 (§13, §17.1, §17.6)~~ | P | done | 2026-10-09 · af39ae4 |
| ~~W03~~ | ~~Docker Compose stack: web, postgres, caddy, cloudflared (§1a)~~ | P | done | 2026-10-09 · f5ec4d0 |
| ~~W04~~ | ~~Foundation: settings, number series, file store~~ | P | done | 2026-10-09 · 662312a |
| ~~W05~~ | ~~Synthetic seed data and dummy datasets~~ | P | done | 2026-10-09 · 144d19c |
| W06 | Laptop install guide and hardening: SSD, OS, LUKS, UPS (§1a) | P | doing | Guide written and rehearsed in a Debian 13 VM (2026-10-21 · b86cc8c); stays doing until someone follows it on the real laptop (BIOS, LUKS/TPM, UPS can't be rehearsed in a VM) |
| ~~W07~~ | ~~Restore-drill script and runbooks~~ | P | done | 2026-10-21 · 11e180f, b86cc8c |
| ~~W08~~ | ~~Local gate script matching CI (`scripts/ci_local.sh`)~~ | P | done | 2026-10-09 · c0b6258 |
| ~~W08.1~~ | ~~Tracker tooling (§0 items 1–3): status column + strike-through, `scripts/check_tracker.py` rules and progress rewrite, pilot/release tag gate~~ | P | done | 2026-10-09 · c0b6258 |
| W09 | Pilot: one week running in parallel with the current system (§1a build order 5) | P | todo | |
| W10 | Cold standby: cold-restore runbook + `failover.sh` / `failback.sh`, rehearsed once on a rented India-region VPS (§17.4) | P | todo | not in Run 6 (owner, 2026-10-16); before the pilot tag |
| W10.1 | Warm standby: VPS restores the newest snapshot nightly (§17.4) | P2 | todo | |
| W11 | Multi-arch Docker images (amd64 + arm64), no provider-specific services (§17) | P | doing | amd64 image built locally; arm64 needs QEMU, unrun until CI |
| W12 | Release pipeline: git-cliff changelog, GHCR images with version tags, `rc` tag for the pilot, `docs/dev/releasing.md` (§18.3) | P | doing | release workflow unrun until the first tag |
| ~~W13~~ | ~~Dependency register `docs/DEPENDENCIES.md` + `scripts/audit_deps.py` + weekly scheduled check + "no dependency without a row" gate (§19)~~ | P | done | 2026-10-09 · d954bd5 |
| ~~W14~~ | ~~Supply-chain pinning: GitHub Actions by commit SHA, images by digest, vendored JS/CSS with recorded SHA-256 (§19.1)~~ | P | done | 2026-10-09 · d954bd5 |
| ~~W15~~ | ~~Platform ports: `labra.core.ports`, built-in adapters chosen from settings with fail-fast startup, one contract test suite per port, import-linter "core imports ports only", ADR-0008 (§17.6)~~ | P | done | 2026-10-09 · 662312a |
| ~~W16~~ | ~~Observability endpoints: `/readyz`, `/metrics` (Prometheus, internal or token only), request and job metrics without personal labels, job heartbeat pings (§17.6)~~ | P | done | 2026-10-16 · 05ed7dc (backup heartbeat; readyz verified under Compose earlier) |
| W17 | Container runtimes: same image and Compose file on Docker, Podman and Podman Desktop, containerd (nerdctl) and Incus; `scripts/stack_smoke.sh`, `scripts/compare_runtimes.sh`, tests on any Postgres, ADR-0009 (§19.2) | P | doing | verified in nested labs; the weekly portability matrix passes (2026-11-16); Incus full stack and Podman Desktop need a real host |
| ~~W18~~ | ~~Image builders: Docker BuildKit, Podman, Buildah and Kaniko (fork) build the same image; `scripts/build_image.sh`, `scripts/check_image.sh` (§19.2)~~ | P | done | 2026-11-19 · a3ff652 |
| W19 | Edge alternatives: nginx for Caddy, Tailscale/Headscale and NetBird profiles for Cloudflare Tunnel, WireGuard documented (§19.2) | P | doing | nginx 16/16 checks, and in the weekly portability matrix (2026-11-16); tunnel logins need real keys |
| ~~W20~~ | ~~Service swap register, gate and database seam: `docs/dev/services.md` lists every replaceable part (database server and driver, identity, files, errors, heartbeats, mail, logs, metrics, health, web proxy, remote access, container runtime, image builder, backups, PDF engine, UI assets, barcode, money formatting) with its default, alternatives, the setting that selects it and the test that proves the swap, or a tracker row or ADR; `scripts/check_services.py` fails when a port, entry point, setting, Compose service or vendored asset has no row, a row has no proof, or Postgres-only code sits outside `labra.core.dialect`; PostgreSQL family supported, second engine X40, second driver X44 (ADR-0008, §17.6, §19.2)~~ | P2 | done | 2026-10-14 · 34004e4 |
| ~~W21~~ | ~~Minimum release age: no dependency version younger than 7 days (uv `exclude-newer`), `scripts/audit_deps.py --check` fails on a younger Python package, Action, image or vendored file unless an Age exceptions row names a published advisory (§19.1)~~ | P | done | 2026-10-14 · a5a1e67 |
| ~~W22~~ | ~~One status copy: plan §0 keeps the ID scheme and rules, its stale status tables and progress line are removed, and `scripts/check_tracker.py` fails on a status row or progress line in any doc other than `docs/TRACKER.md`~~ | P | done | 2026-10-14 · d119e52 |
| ~~W23~~ | ~~CI's test jobs install the image's PDF libraries (Pango, HarfBuzz with its subset library, fontconfig) and run on Ubuntu 26.04, the OS the PDF snapshot goldens were written on; a test keeps the workflows' package list equal to the Dockerfile's~~ | P | done | 2026-10-15 · 9de6a44 |
| ~~W24~~ | ~~Uploaded SVG is parsed with the standard library's expat, refusing any DTD, entity declaration or external reference, and `defusedxml` leaves the runtime dependencies; an import contract keeps `xml` imports in the SVG sanitiser; the register defines Watch (ADR-0011)~~ | P | done | 2026-10-15 · a9bd74a |
| ~~W25~~ | ~~Shell scripts are linted: `scripts/check_shell.sh` runs shellcheck in the gate's hygiene stage and in pre-commit (unchecked when shellcheck is missing), the scripts are clean, and setup puts git-cliff on `PATH`~~ | P | done | 2026-10-16 · fa12193 |
| ~~W26~~ | ~~No person's name is written in the shipped code: the demo seed draws every name from Faker (the signatory gets "Dr"), the letterhead preview samples show role labels, tests look seeded names up, and a test fails when a seeded name appears in `src/`~~ | P | done | 2026-10-16 · 06bdcb6 |
| ~~W27~~ | ~~Every long-running container rotates its own logs: an `x-logging` anchor in `compose.yaml` (json-file, five 10 MB files) on every service, so the install guide needs no `daemon.json`; a test checks each service has it and the stack smoke reads web's log settings~~ | P | done | 2026-10-21 · 40584c2 |
| ~~W28~~ | ~~The System page counts the HTTPS certificate as renewed by the proxy only when Caddy's own authority issued it (the issuer's common name, read from the DER bytes); any other certificate warns 30 days before it runs out, however short its life~~ | P | done | 2026-10-21 · 7aabe64 |
| ~~W29~~ | ~~Restore on a new server: the backup image owns `/data/files`, so a new files volume is writable; the row counts are checked inside the restore's transaction; stored files that fail after the database loaded exit 4, leave Labra stopped and say how to finish~~ | P | done | 2026-10-21 · 17b0ced |
| ~~W30~~ | ~~Portability workflow: rootless nerdctl gets an AppArmor profile for RootlessKit; a smoke test that fails prints each container's health checks and the whole log, and a hung drill, restore or upgrade is stopped after 10 minutes with the commands still running; Podman 5 health checks without spaces in their arguments (`python -m labra.probe`); nerdctl gets the backup image, and the smoke test commits its upgrade images there instead of building them (BuildKit looks a `FROM` image up in a registry); containers started under podman-compose no longer inherit the job lock (the restore and drill hang); jobs run through `scripts/compose_run.sh`, which reads a job's own exit status on nerdctl (no `-T`), and the database is started again after web stops (nerdctl's `compose stop` also stops what web depends on); scripts find containers by their Compose labels (podman-compose's `ps` takes no service name); upgrades run the migrations as a job first, with `--no-deps`, and time-limit the stack start (podman-compose waited for ever after a failed migration; nerdctl's `compose run` started a second database); nginx looks web up again after it is recreated; the drill reads results from stdout only~~ | P | done | 2026-10-23 · 5582824 |
| ~~W31~~ | ~~Portability jobs run locally: each row of the portability workflow is a function in `scripts/portability_job.sh`, which GitHub and `scripts/ci_portability.sh` both call; the local runner starts each row in its own lab container (`deploy/ci-lab/`) with the images built once on the host, prints a PASS/FAIL/SKIP table, and with `--if-needed` runs only when the workflow's paths changed; the paths list covers every script the stack smoke runs~~ | P | done | 2026-10-26 · fd0d2e6 |
| ~~W32~~ | ~~Tests run in parallel (pytest-xdist): the gate uses one worker per CPU (at most 8) and keeps a file's tests on one worker; each worker has its own Postgres container, or its own database on an outside server; the time-budget tests run afterwards on their own~~ | P | done | 2026-10-26 · 6021aff |
| ~~W33~~ | ~~Dependency register checks the build tools: Kaniko's image digest in `scripts/build_image.sh` and the Dockerfile frontend are `dev-image` rows, the nerdctl tarball `scripts/portability_job.sh` downloads is a `binary` row with its version and checksum; `--refresh` no longer suggests Active for a pre-1.0 package; the pillow age exception is dropped~~ | P | done | 2026-10-26 · 50bc6fb |
| ~~W34~~ | ~~Dockerfile frontend pinned: the `# syntax=` line of the app and backup images names `docker/dockerfile` by version and digest, and the local CI lab preloads it~~ | P | done | 2026-10-26 · 50bc6fb |
| ~~W35~~ | ~~Stack smoke waits for the app through the proxy after the upgrade's rollback, as it does after a restore, before signing in~~ | P | done | 2026-10-26 · 64085cf |
| ~~W36~~ | ~~Upgrade says which step failed (the migrations, or the app not starting in time), and the stack smoke checks that a failed migration stops the upgrade before the app starts~~ | P | done | 2026-10-26 · 7482b16 |
| ~~W37~~ | ~~Secret and vulnerability scans run in GitHub CI: the gate jobs install pinned gitleaks, osv-scanner and git-cliff (`scripts/install_ci_tools.sh`, checked by SHA-256) and run `scripts/ci_local.sh --strict`, where a WARN stage counts as FAIL; locally WARN stays unchecked~~ | P | done | 2026-10-27 · d5986c2 |
| ~~W38~~ | ~~Release gate runs the stack smoke (build, restore, upgrade, rollback) on the tagged commit before any image is pushed~~ | P | done | 2026-10-27 · d5986c2 |
| ~~W39~~ | ~~Portability workflow watches every script the stack smoke reaches (`scripts/backup.sh` was missing), and a test fails when a new one is left out of its paths~~ | P | done | 2026-10-27 · d5986c2 |
| ~~W40~~ | ~~The test fixtures' container-runtime probe no longer leaks a socket when Docker is unreachable; the leak failed one test per worker, so a machine without Docker showed the tests stage as FAIL instead of WARN~~ | P | done | 2026-10-27 · 3466e88 |
| ~~W41~~ | ~~The database runs with least privilege: the app connects as `labra_app` (data only: no DDL, not a superuser) and the backup job as `labra_backup` (read-only); `labra migrate` creates and updates both roles every run; the owner `labra` is used only by migrate, restore and upgrade~~ | P | done | 2026-10-27 · 57a1356 |
| ~~W42~~ | ~~Containers run with limits and hardening by default: memory, CPU and process caps (overridable), no new privileges, every capability dropped where none is needed, and a read-only root with a tmpfs `/tmp` for web~~ | P | done | 2026-10-27 · abb3f0d |
| ~~W43~~ | ~~Web has no internet access: it sits on internal networks only, and the timers' wrapper hands the audit-check and disk-check results to the backup job, which sends the heartbeats~~ | P | done | 2026-10-27 · dedb2bc |
| ~~W44~~ | ~~nerdctl: make the `db` and `edge` networks internal there too. nerdctl compose ignores `internal: true`; networks made with `nerdctl network create --internal` and named as external ones in an override file do hold~~ | P2 | done | 2026-12-15 · 7276bb4 |
| ~~W45~~ | ~~The audit stage checks the locked Python packages by their hashes in `uv.lock` (`pip-audit --require-hashes`) instead of `--no-deps`, which made pip-audit print two warnings on every run~~ | P | done | 2026-10-27 · a116256 |
| ~~W46~~ | ~~GitHub CI runs the banned-terms check with the list from the `BANNED_TERMS` secret; without it (a fork's pull request) the check skips instead of failing the `--strict` gate, and a release fails~~ | P | done | 2026-10-27 · 8bf5472 |
| ~~W47~~ | ~~A pilot release candidate (`v0.1.0rcN`) may be tagged with W09, W11, W12 and EC-G02 still open, since each needs the tag first; the final pilot tag checks them~~ | P | done | 2026-11-19 · 398dd4b |
| ~~W48~~ | ~~The gate's "tool missing" test hides only that tool from PATH, so it also runs where one directory holds the tool and the shell (a merged `/usr`, as on Arch) instead of failing with `env: bash` not found~~ | P | done | 2026-11-19 · 6cbc2cc |
| ~~W49~~ | ~~The three-page report render test holds the documented 3 s report PDF budget instead of 2 s, which a 2015 dual-core laptop of the kind the pilot runs on missed by half a second~~ | P | done | 2026-11-19 · 6cbc2cc |
| ~~W50~~ | ~~The log scrubber no longer cuts a 10-digit run out of a request ID's hex as if it were a phone, which left some request IDs in the logs unmatchable to the error page~~ | P | done | 2026-11-19 · 6ba4c5f |
| ~~W51~~ | ~~On the new-visit screen the consent tick box stays a tick box: it was stretched to the full width of its column, which squeezed the consent text to a word a line and grew the foot until it covered the patient's sex and date of birth at 1366 x 768~~ | P | done | 2026-11-19 · 88fbc0b |
| ~~W52~~ | ~~filelock 4.3.3 in the lock: 4.2.4 had thirty published advisories (fixed in 4.3.0), which failed the audit stage once W21's pypdf and opentelemetry-api fixes were in~~ | P | done | 2026-12-14 · dd45e49 |
| ~~W53~~ | ~~The 50 × 25 mm sample label stacks barcode, sample number, patient, container and tests: it no longer takes Basecoat's `.label` (a flex row for form labels), which cut the sample number to a few characters on paper~~ | P | done | 2026-12-15 · 4182cc8 |
| ~~W54~~ | ~~Buttons, badges and alerts use Basecoat 1.0's `data-variant` and `data-size` attributes instead of the 0.x class names (`btn-outline`, `alert-destructive`, …) that 1.0.2 no longer has, so secondary and destructive buttons and error alerts are styled again; a test fails on any component class or variant the stylesheets don't define~~ | P | done | 2026-12-15 · 4182cc8 |
| ~~W55~~ | ~~The app's pages have base type (headings, `<dl>` labels, underlined links, smaller field hints), and the test catalog's menu is a row of buttons like the owner tabs instead of a column of links with stray dots~~ | P | done | 2026-12-15 · 4182cc8 |
| ~~W56~~ | ~~New visit: the sticky footer stays short over the patient and visit fields: the consent line spans the footer (its tick box stays a tick box since W51, radios too) and the payment hint is shorter~~ | P | done | 2026-12-15 · 4182cc8 |
| ~~W57~~ | ~~The demo seed approves its reference ranges and prices every seeded test, so a demo can release a report; the release page is today the first place that says a range is unapproved~~ | P2 | done | 2026-12-15 · c81bc7b |
| ~~W58~~ | ~~Small layout fixes from the 2026-12-14 walkthrough: Collect samples' two fields at one height, the Settings table fits 1366 px, and the report visit page doesn't show "Holds: Every test" beside a Partial badge~~ | P2 | done | 2026-12-15 · 542b88b |
| ~~W59~~ | ~~The manual's New visit picture shows the Referred by and Collection fields: at the counter laptop's 1366 × 657 the sticky footer covers them, so the picture has their labels with no fields under them~~ | P2 | done | 2026-12-15 · 86cb66d |
| ~~W60~~ | ~~The portability run's builders row retries Kaniko's base-image pulls: Docker Desktop's proxy now and then answers "server gave HTTP response to HTTPS client", which failed Kaniko's first build on 2026-12-15 though the rebuild passed, and the row counts only the first build~~ | P2 | done | 2026-12-15 · 84b8c37 |
| ~~W61~~ | ~~Two portability runs started in the same second each get a lab of their own: the lab's container name is only the UTC second and the row, so the second run can't start and the first run's cleanup removes the other's lab~~ | P2 | done | 2026-12-15 · 84b8c37 |
| ~~W62~~ | ~~New visit: looking up a phone number no longer makes the form jump: while a lookup runs, "Searching…" wraps under the Look up button at 1366 px and pushes every field below it 22 px down, then back; the Referred by picker's search moved its list 32 px the same way~~ | P2 | done | 2026-12-15 · fae5dc8 |
| ~~W63~~ | ~~Demo letterhead backgrounds: synthetic A4 backgrounds (a made-up lab name, a logo shape, a footer band) that the demo seed publishes as the `report_a4` and `bill_a4` letterhead layouts, so demo printouts look like stationery~~ | P2 | done | 2026-12-15 · a48d7a1 6a04b73 |
| ~~W64~~ | ~~Starter letterhead backgrounds: a few ready A4 backgrounds (plain, banded, bordered) that a lab can pick on the **Letterheads** screen before it has its own scanned~~ | P2 | done | 2026-12-15 · d8f0403 |
| ~~W65~~ | ~~More sample results in the demo: the seed releases normal, abnormal, critical and outsourced reports, so a demo has reports to open and print straight away (builds on W57)~~ | P2 | done | 2026-12-15 · dd98bf7 |
| ~~W66~~ | ~~Sample report and bill PDFs in the manual, generated from the demo data alongside the screenshot generator and shown on the reports, bills and letterhead pages~~ | P2 | done | 2026-12-15 · 6a04b73 |
| ~~W67~~ | ~~A test fails when a `# noqa` has no written reason, trailing or on the line above (about 33 in `src` and `scripts` today)~~ | P2 | done | 2026-12-15 · e40d3e3 |
| ~~W68~~ | ~~A test checks that every `src/labra/*` package is named in the import-linter contracts: `pyproject.toml` lists the modules by hand, so a new package escapes every contract~~ | P2 | done | 2026-12-15 · e40d3e3 |
| ~~W69~~ | ~~Developer pages `docs/dev/ci.md` (gate stages, lanes, timings, what each check catches) and `docs/dev/testing.md` (what to test, golden outputs, drift gates), plus a short note of the ruff rules measured and rejected~~ | P2 | done | 2026-12-15 · 39c6b03 |
| ~~W70~~ | ~~`.gitleaks.toml` extends the default rules with Labra's own secret shapes and a scoped allowlist for test fixtures; `scripts/check_secrets.sh` runs the defaults only~~ | P2 | done | 2026-12-15 · e40d3e3 |
| ~~W71~~ | ~~An AST test that every `open`, `read_text` and `write_text` in `src` passes `encoding=` (about 16 calls don't): an old laptop's locale may not be UTF-8 (PEP 686)~~ | P2 | done | 2026-12-15 · e40d3e3 |
| ~~W72~~ | ~~`scripts/ci_local.sh` appends each full run's stage times to a ledger outside the repo, so a slow drift shows over weeks~~ | P2 | done | 2026-12-15 · b21df1b |
| ~~W73~~ | ~~Where development time goes, measured and cut: the slowest tests and fixture setup (testcontainers, the browser start), which portability rows a change needs, image-build cache reuse and Kaniko's rebuild check, stack start-up, GitHub job steps. A report in `docs/dev/ci.md` gives each cut's measured saving; each cut gets its own row, and nothing a gate depends on is dropped~~ | P2 | done | 2026-12-15 · 39c6b03 |
| ~~W74~~ | ~~A web vitals check for the app and the docs site, in the existing Playwright Chromium at 1366 × 657 with a CPU slowdown and a branch-link network profile: LCP, CLS and event timing (for INP) on the main screens and the local docs build; a screen over Google's "good" lines (LCP ≤ 2.5 s, CLS ≤ 0.1, INP ≤ 200 ms) fails an e2e test~~ | P2 | done | 2026-12-15 · 96e9239 |
| ~~W75~~ | ~~The portability run's builders row retries the docker builder's base-image pulls as W60 does Kaniko's: on 2026-12-15 ghcr.io answered "not found" for the pinned uv image on docker's first build though the rebuild pulled it, and the row counts only the first build~~ | P2 | done | 2026-12-15 · 85ffc54 |
| ~~W76~~ | ~~The nerdctl portability row starts its stack every time: on 2026-12-15 it failed twice in a row because the CNI portmap plugin raced to create its iptables chain when the proxy started ("CHAIN_USER_ADD failed (File exists)"), though it had passed that morning with nothing in deploy or scripts changed~~ | P2 | done | 2026-12-15 · 85ffc54 |
| ~~W77~~ | ~~The portability workflow runs on pull requests into `master` and pushes to `master` only, not on a pull request stacked on another branch: on 2026-12-15 a stacked pull request re-ran all nine rows for commits its base had just tested. A cut under W73~~ | P2 | done | 2026-12-15 · cc3e133 |
| ~~W78~~ | ~~The CI and portability workflows get a concurrency group with cancel-in-progress, so a new push to a branch stops the run it supersedes. A cut under W73~~ | P2 | done | 2026-12-15 · cc3e133 |
| ~~W79~~ | ~~The GitHub gate splits into a fast job (lint, types, imports, services, tracker, manual, docs, audit; about a minute) and the test job, so a docs or lint failure shows in a minute instead of after the tests. A cut under W73~~ | P2 | done | 2026-12-15 · 39c6b03 |
| ~~W80~~ | ~~The GitHub test job is split across two or three jobs by recorded test durations: the gate took 6½–7¾ min on 2026-12-15, most of it pytest. A new dev dependency gets its `docs/DEPENDENCIES.md` row. A cut under W73~~ | P2 | done | 2026-12-15 · 39c6b03 |
| ~~W81~~ | ~~The GitHub gate's apt packages are cached or baked into its runner image (31 s on 2026-12-15), and the image job reuses a buildx layer cache (its build took about 2¾ min). A cut under W73~~ | P2 | dropped | measured: the apt step takes 8–9 s, about what restoring a cache would take, and the image job already reuses the buildx cache; see docs/dev/ci.md |
| ~~W82~~ | ~~`scripts/ci_local.sh` runs its independent stages (types, docs, audit, manual) alongside the tests instead of one after another, keeping each stage's own pass or fail line. A cut under W73~~ | P2 | done | 2026-12-15 · cc3e133 |
| ~~W83~~ | ~~Each pytest-xdist worker's test database is cloned from one migrated template database (`CREATE DATABASE … TEMPLATE`) instead of running every migration again. A cut under W73~~ | P2 | dropped | measured: a template saves about 1 s of wall time (30 tests over 8 workers), not worth a second database to keep in step; see docs/dev/ci.md |
| ~~W84~~ | ~~`scripts/ci_portability.sh --if-needed` maps the watched paths to the rows they affect instead of running all or none, and the builders row skips Kaniko unless the Containerfile or its inputs change: a local run took 25–35 min on 2026-12-15, the builders row 13 min. A cut under W73~~ | P2 | done | 2026-12-15 · cc3e133 |
| ~~W85~~ | ~~An affected-tests loop for work in progress (pytest-testmon or similar) is documented in `docs/dev/`, with the full gate unchanged before every commit. A new dev dependency gets its `docs/DEPENDENCIES.md` row. A cut under W73~~ | P2 | done | 2026-12-15 · 39c6b03 |
| ~~W86~~ | ~~The documentation site is published on GitHub Pages at the address the app's manual already links to, built from `master` until the first release with a note saying so, and the whole user manual can be downloaded from it as the same PDF the app prints~~ | P2 | done | 2026-12-15 · 98660ab |
| ~~W87~~ | ~~`scripts/ci_local.sh` keeps the first failure's detail (test IDs and the end of the traceback) in the run folder when a test fails and then passes on a rerun, so a flaky test can be traced: on 2026-12-15 `test_frontdesk_lists_paginate` failed once in 96 runs and left nothing to look at~~ | P2 | done | 2026-12-15 · b21df1b |
| W88 | After the first release, the documentation site is published from release tags instead of `master`, its "development build" note is dropped, and each GitHub release carries the manual PDF for that version | P2 | todo | |
| ~~W89~~ | ~~The SHA-pinned GitHub Actions are bumped to their current releases (checkout v5.1.0 → v7, setup-uv v7.6.0 → v10, docker/login-action v4.6.0 → v4.8.0, upload-artifact v7.0.1 → v7.0.2, from the 2026-12-03 audit), each major bump's breaking changes read first, with the 7-day age rule and the `docs/DEPENDENCIES.md` rows updated~~ | P2 | done | 2026-12-15 · 39c6b03 |
| ~~W90~~ | ~~An **About** page (version, licence, website, source code, manual), the website's address in the footer of every screen, on the **System** screen and in the README, and the GitHub repository's About box pointing at the website~~ | P2 | done | 2026-12-15 · 8ca5e7f |
| ~~M01~~ | ~~Login and roles~~ | P | done | 2026-10-09 · 635a0db |
| ~~M01.1~~ | ~~Permission switches per role (`role_permission`)~~ | P | done | 2026-10-09 · 635a0db |
| ~~M01.2~~ | ~~Staff without login (collected/delivered by)~~ | P | done | 2026-10-09 · 635a0db |
| ~~M02~~ | ~~Branches~~ | P | done | 2026-10-09 · 0a85c84 |
| ~~M02.1~~ | ~~A changed branch code is checked against the branch's number formats; an upgrade adds the number series older branches lack~~ | P | done | 2026-10-13 · 06ef21f |
| ~~M03~~ | ~~Patients~~ | P | done | 2026-10-13 · 0050998 |
| ~~M04~~ | ~~Referrers~~ | P | done | 2026-10-13 · 0050998 |
| ~~M05~~ | ~~Catalog (calculated parameters, preset comments)~~ | P | done | 2026-10-12 · 00f924d |
| ~~M05.1~~ | ~~Test short codes + aliases; code-first search with confirm line (§1d)~~ | P | done | 2026-10-12 · 00f924d |
| ~~M05.2~~ | ~~Reference ranges by sex/age with critical + absurd limits, interpretation bands, abnormal flag on options (§1d)~~ | P | done | 2026-10-12 · 00f924d |
| ~~M06~~ | ~~Prices: branch override and history~~ | P | done | 2026-10-12 · 00f924d |
| ~~M07~~ | ~~Visit and billing: bill of supply, payments, dues~~ | P | done | 2026-10-13 · 21d84e9 |
| ~~M08~~ | ~~Barcode sample labels~~ | P | done | 2026-10-13 · 42dc5a9 |
| ~~M09~~ | ~~Manual routing, in-house or external, showing cost and margin~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M10~~ | ~~External labs and result PDF upload~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M11~~ | ~~Results: worklist, flags, previous value, critical-value log, verification~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M11.1~~ | ~~Result grid: keyboard entry, server-computed flags, colour states (screen only) (§1d)~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M11.2~~ | ~~Absurd-value guard and Friedewald/formula validity checks (§1d)~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M11.3~~ | ~~Samples from another branch are scanned in at the lab before they appear on the worklist~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M12~~ | ~~Reports: combined/separate, signature image, release, amendments, QR~~ | P | done | 2026-10-14 · b9c9860 |
| ~~M12.1~~ | ~~Report layout v2: ISO 15189 §7.4.1.6 items on every report, panel/page-break rules, compact tiered ranges (§7.0)~~ | P | done | 2026-10-14 · 7fd5366 |
| ~~M13~~ | ~~Reports for the owner~~ | P | done | 2026-10-14 · 7863dc8 |
| ~~M07.1~~ | ~~Bill of supply Rule 49 field check; 16-character number-format validation (§8). Rule 46 (tax invoice) comes with X27~~ | P | done | 2026-10-13 · 5c5912e |
| ~~M07.2~~ | ~~UPI reference must have a digit in it; the audit log records a new visit before its bill~~ | P | done | 2026-10-13 · 6bdf904 |
| ~~M07.3~~ | ~~A UPI reference already on another receipt is refused until the desk confirms one payment covers both bills~~ | P | done | 2026-10-13 · ba826bb |
| ~~M07.4~~ | ~~A bill can't be cancelled once a test on it is sent out, resulted, verified or released~~ | P | done | 2026-10-13 · 2c9bb8a |
| ~~M07.5~~ | ~~The branch and settings screens warn when bills from an open branch would print no place of supply (no branch or main-lab state code); the main lab's code must be two digits or empty; the demo seed sets one. The bill itself stays blank when unset (owner, 2026-10-15)~~ | P | done | 2026-10-15 · d598dc1 |
| ~~M20.1~~ | ~~Optional "abnormal results at a glance" box at the top of page 1 (§7.0)~~ | P2 | done | 2026-12-15 · 62b08bb |
| ~~M14~~ | ~~Admin screens (own HTMX, ADR-0010)~~ | P | done | 2026-10-12 · 00f924d |
| ~~M14.1~~ | ~~Admin lists: a page number that isn't a number shows the first page, a row saved on a later page stays on that page, and package and preset forms take tests by code instead of listing every test~~ | P | done | 2026-10-13 · 9123107 |
| ~~M14.2~~ | ~~A row version that isn't a number counts as out of date; pager links on the setup screen work after a refused save~~ | P | done | 2026-10-13 · ba826bb |
| ~~M15~~ | ~~Compliance floor: hash-chained audit log, consent, no fetal-sex fields~~ | P | done | 2026-10-09 · 662312a |
| ~~M16~~ | ~~Backups: Google Drive + USB via restic~~ | P | done | 2026-10-16 · db3dc83, ea03637, 05ed7dc |
| ~~M17~~ | ~~Letterhead and margin calibration (§7.2)~~ | P | done | 2026-10-14 · cd556ef |
| M17.1 | Convert-to-SVG suggestion (§7.2) | P2 | todo | |
| ~~M18~~ | ~~Fast front desk: one-screen visit~~ | P | done | 2026-10-13 · 21d84e9 |
| ~~M18.1~~ | ~~Keyboard shortcuts and `?` overlay (§1c); the shortcuts themselves ship in M18, the overlay waits~~ | P2 | done | 2026-12-15 · 1d7ab5f |
| ~~M18.2~~ | ~~Visit screen keeps codes typed while the last test is still being added, and drops test searches that are out of date~~ | P | done | 2026-10-13 · 6bdf904 |
| ~~M19~~ | ~~Patient history and cumulative results~~ | P | done | 2026-10-14 · fa44780 |
| ~~M20~~ | ~~Report options: selected tests, reference column, A4/A5, methods, barcode~~ | P | done | 2026-10-14 · fa44780 |
| ~~M21~~ | ~~Delivery tracking and outsourcing timeline~~ | P | done | 2026-10-14 · df01219 (outsourcing timeline 2026-10-13) |
| M22 | Lab status board (TV) | P2 | todo | |
| ~~M23~~ | ~~Currency display settings (§8)~~ | P | done | 2026-10-13 · 4b99be5 |
| ~~M23.1~~ | ~~Admin price headings use the currency symbol from settings~~ | P | done | 2026-10-13 · 9123107 |
| ~~M24~~ | ~~Starter catalog import: the tests the lab already reports (Appendix A), ranges cited (§1c)~~ | P | done | 2026-10-12 · 00f924d |
| M24.1 | Rest of the ~300-test starter set | P2 | todo | |
| ~~M25~~ | ~~User manual, in-app help, screenshot generator (§13a); done when M25.1–M25.3 are done~~ | P / P2 | done | 2026-12-15 · f0ebf59 |
| ~~M25.1~~ | ~~Manual site (Zensical, reads `mkdocs.yml`; §19.3), page template, `manual_page=` registry gate, staleness gate (§16.1)~~ | P | done | 2026-12-15 · f0ebf59 (screenshots taken by the M25.2 generator) |
| ~~M25.2~~ | ~~Playwright screenshot generator; until then manual pages carry hand-taken screenshots of seed data~~ | P2 | done | 2026-12-15 · f0ebf59 |
| ~~M25.3~~ | ~~In-app `?` help and printable manual PDF~~ | P2 | done | 2026-10-21 · ea7847a (help key is Alt+H) |
| ~~M25.4~~ | ~~The runbooks inside the app's manual and its PDF: a Runbooks section in the contents at `/manual/runbooks/<page>/`, links between the manual and the runbooks stay in the app, the image carries `docs/runbooks`~~ | P2 | done | 2026-10-21 · c6c0255 |
| ~~M25.5~~ | ~~Pictures in the manual inside the app and its PDF: the pages' screenshots in `docs/manual/img/` shown at `/manual/img/<name>.png` (open to anyone, like the manual), and inlined in the printable PDF so it fetches nothing~~ | P2 | done | 2026-12-15 · 7e3f432 |
| ~~M25.6~~ | ~~Every screen in the manual: `docs/manual/screens.md`, generated by `check_manual.py --write` from the routes, lists each screen's address, guide page, the starting roles that can open it (from its guards and `SYSTEM_ROLES`) and its pictures; the manual gate fails when it is stale~~ | P2 | done | 2026-12-15 · 5b8b3c4 |
| ~~M26~~ | ~~Integration seam: event outbox + daily accounting export + full data export (CSV + Parquet) (§17)~~ | P | done | 2026-10-14 · 0585060 (outsourcing events 2026-10-13) |
| M26.1 | Monthly Parquet archive of closed months into the restic repository (§17.3) | P2 | todo | |
| ~~M27~~ | ~~Change my own password: the current one, then a new one twice; a wrong current password counts towards the sign-in lockout; other sessions end; audited~~ | P | done | 2026-10-21 · 4667930 |

## Next expansion (0.x, after the pilot)
| ID | Item | Note | Status | Done (date · PR) |
|---|---|---|---|---|
| X01 | WhatsApp report delivery + SMS fallback | | todo | |
| X02 | Report download via QR / link | | todo | |
| X03 | Smart report layout | | todo | |
| X04 | Referring-doctor portal | | todo | |
| X05 | Inventory: purchases, kit opening, automatic deduction per test, expiry | | todo | |
| X06 | Home collection with reminders | | todo | |
| X07 | Internal QC (Levey-Jennings + Westgard) | needed for NABL | todo | |
| X08 | Non-conformance log and EQA records | | todo | |
| X09 | Reflex test suggestions | | todo | |
| X10 | Rule-based autoverification (off by default) | | todo | |
| X11 | Turnaround (TAT) dashboard | | todo | |
| X12 | Regional-language report headings | | todo | |
| X13 | Patient card with QR | | todo | |
| X14 | B2B price list for labs sending samples to us | | todo | |
| X15 | Culture & sensitivity | **priority 1**; move to minimal if culture is done in-house | todo | |
| X16 | Special report layouts (CBC histograms, thyroid, HbA1c) | | todo | |
| X17 | Email reports + message log | | todo | |
| X18 | In-app notification panel | | todo | |
| X19 | Contacts phone book | | todo | |
| X20 | Expenses, supplier/external-lab payments and ledgers | **priority 2** | todo | |
| X21 | Remaining statements, with Excel/PDF export | | todo | |
| X22 | Owner analytics dashboard | | todo | |
| X23 | Owner phone dashboard (PWA) | | todo | |
| X24 | Opt-in update check, no telemetry | gate 1 | todo | |
| X25 | Branch offline counter (§9 Layer 3) | first, if outages are frequent | todo | |
| X26 | Organisation-certificate PAdES signing (§7.1 B) | | todo | |
| X27 | Tax invoice and GST split | | todo | |
| X28 | Refunds and credit notes | | todo | |
| X29 | Discount approvals | | todo | |
| X30 | Day close | | todo | |
| X31 | Price CSV import with preview | | todo | |
| X32 | Two-level verification | | todo | |
| X33 | `/api/v1` token auth + read endpoints, added only when a real consumer exists (§17) | | todo | |
| X34 | Mirror the tracker to GitHub Issues + Projects; ADR on which is the source of truth (§0 item 4) | when outside contributors arrive | todo | |
| X35 | OpenTelemetry export (traces, metrics, logs over OTLP) as the optional extra `labra[otel]` (§17.6) | when a lab runs a collector | todo | |
| X36 | Database guard against overlapping reference ranges (exclusion constraint; needs the `btree_gist` extension and a register row). Today the service check alone can let two simultaneous saves overlap | if several administrators edit ranges | todo | |
| X37 | Outsourcing: mark every waiting test of one outside lab as sent in one step | | todo | |
| X38 | Outsourcing: record a result as received from the outside lab before its PDF is in hand | | todo | |
| X39 | Audit row each time an outside lab's result PDF is downloaded | | todo | |
| X40 | Second database engine (MariaDB first) on top of the `labra.core.dialect` seam, with its own migrations for the append-only and money guards | only for an install that can't run PostgreSQL | todo | |
| X41 | S3-compatible file store adapter for the `FileStore` port, optional extra `labra[s3]` (ADR-0008, §17.6) | when files outgrow the server's disk, or a group runs object storage | todo | |
| X42 | Sign-in through any OIDC provider, mapped to `app_user` by issuer and subject, one local break-glass admin kept; widens the `IdentityProvider` port (ADR-0008) | when a group with its own identity provider asks | todo | |
| X43 | Error reports to GlitchTip or Sentry by DSN, names and phones scrubbed, optional extra `labra[sentry]` (ADR-0008, EC-C03) | if the maintainer can't be at the lab during the pilot | todo | |
| X44 | Prove a second PostgreSQL driver (pg8000): dev dependency with its register row, one migrate-and-round-trip test | if psycopg's licence or wheels become a problem | todo | |
| X45 | Carry the gate's flaky and failed test history between CI runs (an Actions cache or a results branch), so `scripts/flaky_report.py` covers CI as well as local runs | if CI shows flaky tests the local history misses | todo | |
| X46 | Fetch the release dates of pinned Actions, images and vendored files in `scripts/audit_deps.py --refresh` (GitHub, the image registry, npm) instead of entering them by hand | if a hand-entered date turns out wrong | todo | |
| X47 | Outbox reader and retention: `event_outbox` is written and never read, and `claim`/`mark_done` have no caller, while §17.2 says readers track their own cursor; before the first consumer, choose a per-reader cursor or `processed_at`, and how long delivered events are kept | before the first outbox consumer | todo | |

## Later (1.x / 2.x)
| ID | Item | Release | Status | Done (date · PR) |
|---|---|---|---|---|
| LT01 | AI "explain my report" (advisory) | 2.x | todo | |
| LT02 | AI value extraction from external PDFs | 2.x | todo | |
| LT03 | Analyser bridge: HL7 v2 / ASTM, data log | 2.x | todo | |
| LT04 | ABDM M1–M3 | 2.x | todo | |
| LT05 | Multi-site analytics | 2.x | todo | |
| LT06 | Full sample tracking with manifests | 1.x | todo | |
| LT07 | Email-inbox auto-match of external results | 1.x | todo | |
| LT08 | Custom fields and template editor in the UI | 1.x | todo | |
| LT09 | Credit accounts and statements | 1.x | todo | |
| LT10 | External-lab invoice reconciliation | 1.x | todo | |
| LT11 | Permission matrix UI and per-user override | 1.x | todo | |
| LT12 | FHIR export | 1.x | todo | |
| LT13 | Tally export | 1.x | todo | |
| LT14 | Labra Signer agent (personal DSC) | 1.x | todo | |
| LT15 | Aadhaar eSign / DocuSeal link-out plugins | 1.x | todo | |
| LT16 | Result trend charts | 1.x | todo | |
| LT17 | Continuation-page letterhead; A5/thermal bill layouts | 1.x | todo | |
| LT18 | Thermal-printer (ZPL) labels | 1.x | todo | |

## Rejected (kept as a record)
| ID | Item | Reason |
|---|---|---|
| R01 | Referral doctor commission | NMC fee-splitting rules (§1b) |
| R02 | ML / "AI" autoverification | Moves Labra toward a medical device (§1b) |
| R03 | White-label native mobile apps | Cost; a PWA covers it (§1b) |
| R04 | Digital pathology | Out of scope (§1b) |
| R05 | Year-end "reset / switch database" | Breaks the audit trail and NABL retention (§1c) |

## Enterprise checklist (counts only; tick the items in §14a)
| Section | IDs | Gate P | Gate 1 | Gate L |
|---|---|---|---|---|
| A Security | EC-A01–A16 | 11/12 | 0/3 | 0/1 |
| B Data integrity and money | EC-B01–B08 | 7/7 | 0/1 | — |
| C Privacy and compliance | EC-C01–C09 | 5/5 | 0/3 | 0/1 |
| D Reliability, backup, DR | EC-D01–D09 | 4/7 | 0/1 | 0/1 |
| E Observability and support | EC-E01–E06 | 4/4 | 0/2 | — |
| F Performance | EC-F01–F04 | 2/3 | 0/1 | — |
| G Upgrades and migrations | EC-G01–G06 | 3/4 | 0/2 | — |
| H Code quality and testing | EC-H01–H07 | 5/5 | 0/2 | — |
| I Supply chain | EC-I01–I07 | 4/5 | 0/2 | — |
| J Usability | EC-J01–J05 | 3/3 | 0/2 | — |
| K Configuration safety | EC-K01–K05 | 3/3 | 0/2 | — |
| L Documentation | EC-L01–L05 | 2/3 | 0/2 | — |
| O Open-source health | EC-O01–O08 | — | 0/8 | — |

The release checklist (§14a M) repeats every release, so it has no IDs; each release PR carries its own ticked copy.

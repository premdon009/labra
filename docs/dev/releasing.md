---
items: [W12, W11, EC-G03, W38, W46, W47, W86, EC-I04, W89]
---

# Releasing

Anyone with write access can cut a release by following this page. Nothing depends on one
person's machine.

## Versions and tags
- Labra stays on `0.x` until the maintainers agree on 1.0 ([Workflow](workflow.md#versions)).
- Every minor release starts as a candidate, `vX.Y.0rc1`, which runs at a pilot lab for about a
  week before the final tag. The first pilot is `v0.1.0rc1`.
- `scripts/check_tracker.py --tag <tag>` decides whether a tag may be created. The pilot tag
  is refused while any `W`, `M` or gate-P checklist item is still open. A pilot candidate
  (`v0.1.0rcN`) skips the four items that can only close on or after it: the pilot week (W09),
  the arm64 image (W11), the release pipeline's first run (W12) and the upgrade test from the
  last tag (EC-G02). The final `v0.1.0` checks them too (W47).

## Steps
1. On `master`, with `scripts/ci_local.sh` green and no WARN on the tests stage (Docker must
   be running, so the database tests ran):
   ```sh
   uv run python scripts/check_tracker.py --tag v0.1.0rc1
   ```
   Then review the [dependency register](../DEPENDENCIES.md): run
   `uv run python scripts/audit_deps.py --refresh`, confirm the status changes it prints, look
   again at every Watch and Replace row, and set **Reviewed** on the rows looked at.
2. Draft the changelog section, then rewrite it for lab owners: what changed for them, not
   which files changed.
   ```sh
   git cliff --unreleased --tag v0.1.0rc1
   ```
3. In one commit (`chore(release): W12 v0.1.0rc1`):
   - `version` in `pyproject.toml`, then `uv lock` so `uv.lock` matches
   - `CHANGELOG.md`: rename `[Unreleased]` to `## [0.1.0rc1] - YYYY-MM-DD` and start a new
     empty `[Unreleased]`
   - for a final release, the default images in `compose.yaml`
     (`ghcr.io/premdon009/labra:<version>` and `ghcr.io/premdon009/labra-backup:<version>`)
4. Tag and push the tag:
   ```sh
   git tag -a v0.1.0rc1 -m "v0.1.0rc1"
   git push origin master v0.1.0rc1
   ```
5. The `release` workflow checks that the tag matches `pyproject.toml`, runs the tag gate,
   the full local gate with `--strict` (a `WARN` fails the release, so the repository secret
   `BANNED_TERMS` must hold the banned-terms list) and the stack smoke test
   (`scripts/ci_local.sh --strict --only stack`: the tagged commit's image through a restore,
   an upgrade and a rollback), then builds amd64 and arm64 images on GHCR, `labra` and
   `labra-backup`, with the same tags:

   | Tag | Image tags |
   |---|---|
   | `v0.1.0rc1` | `0.1.0rc1` |
   | `v0.1.0` | `0.1.0`, `0.1`, `release` |

   Each image carries two attestations on GHCR: an SBOM of everything in it, OS packages
   included, and a provenance record of how and from which commit it was built
   (`provenance: mode=max`). Both images are then signed with cosign, keylessly: the signature
   names this repository's release workflow and the tag, so nobody holds a signing key.
   Anyone can check an image before running it:

   ```sh
   cosign verify ghcr.io/premdon009/labra:0.1.0 \
     --certificate-oidc-issuer https://token.actions.githubusercontent.com \
     --certificate-identity-regexp '^https://github.com/premdon009/labra/\.github/workflows/release\.yml@refs/tags/v'
   docker buildx imagetools inspect ghcr.io/premdon009/labra:0.1.0 --format '{{ json .SBOM }}'
   ```

6. The workflow drafts the GitHub release with `compose.yaml`, `Caddyfile` and
   `labra-<version>.cdx.json`, a CycloneDX SBOM of the Python packages written by
   `uv export --format cyclonedx1.5`; a tag with letters in it (`rc1`) is marked a
   pre-release. Paste the changelog section into the draft and publish it.

## The documentation website
`.github/workflows/pages.yml` publishes the docs site at
<https://premdon009.github.io/labra/> on every push to `master`: the strict Zensical build,
plus the whole user manual as one PDF at `manual/labra-manual.pdf`, written by
`scripts/build_manual_pdf.py` with the same code the app prints it with. Until the first
release the site's home page and the PDF's cover say it is a development build of `master`.
After the first release, switch the workflow to publish from the release tag and drop the
note, so the site matches what labs run.

GitHub Pages must be on once, by a maintainer: **Settings ▸ Pages ▸ Source: GitHub Actions**.
Pages can't rate-limit downloads; the PDF is about 3 MB, well inside its soft limit of
100 GB of traffic a month.

## Labs install from a release
Labs use the `compose.yaml` attached to a release, never the one on `master`, and it names an
exact image version. Postgres is pinned by digest and never on a rolling tag.

## Labs upgrade with one command
`scripts/upgrade.sh 0.2.0` moves a running lab to another release and rolls back by itself
when the new version doesn't come up ([System](../manual/admin/system.md) has the steps for
labs):

1. Pulls the image and checks the disk. If either fails, nothing has changed.
2. Stops the web app, then takes a backup tagged `pre-upgrade`. Nothing is written after it,
   so a rollback loses no work.
3. Starts the stack on the new image: migrations, then the app, which must answer `/readyz`
   within `LABRA_UPGRADE_WAIT` seconds (default 180).
4. If that fails, restores the backup over the database (`restore --replace`, the whole
   schema in one transaction), starts the old image and checks the audit log. Exit 4.
5. If the rollback fails too, exit 5, naming the snapshot for
   [Restore from backup](../runbooks/restore-from-backup.md#the-same-server).

The image in use is written to `LABRA_IMAGE` in `.env`, so a later `docker compose up -d`
keeps it. Every upgrade, good or rolled back, is a row in the run log. A release whose
`compose.yaml` changed beyond the image tags says so in its changelog: the lab copies the
new `compose.yaml` and `scripts/` first, keeping `.env` and the secrets, then runs the
upgrade. The rollback never runs down-migrations: putting the pre-upgrade backup back is
the way back, whatever the migrations did.

`scripts/ci_local.sh --only stack` proves it: an upgrade to a rebuilt image, then one to an
image with a migration that fails, which must roll back with the data intact.

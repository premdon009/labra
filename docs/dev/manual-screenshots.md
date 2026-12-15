---
items: [M25.1, M25.2, M25.5]
---

# Retaking the manual screenshots

The pictures in the user manual are in `docs/manual/img/`. The pages link them as
`![<Title> with the demo data](../img/<name>.png)`. The in-app help serves them at
`/manual/img/<name>.png`, and the manual PDF carries them inside it.

Every picture is made by one script, from a demo lab that the script sets up itself, so
all of them show the same synthetic patients on the same day. Never take one by hand or
from a real lab's server.

## Retake them all

```sh
uv run python scripts/gen_manual_screenshots.py
```

The script needs Docker, for a throwaway Postgres, and Playwright's Chromium
(`uv run playwright install chromium`). It takes a few minutes. It:

1. starts an empty Postgres in a container, then runs `labra migrate` and `labra seed` (without
   `--with-day`: the script makes its own day in the browser);
2. serves the app on a free local port, with its files in a temporary folder;
3. works through a day at the lab in a browser, as the seed's demo staff: three visits
   with bills, samples collected and received, results with a critical value and a call
   on record, an outsourced test, released reports, a hand-over and an amended report;
4. takes each picture at 1366 × 657 when its screen is in the right state, and saves it
   in 256 colours, about 30 KB each.

Look at every picture before you commit it: the script can't tell a broken screen from a
good one.

## Options

| Option | What it does |
|---|---|
| `--only NAME …` | retake only these pictures, for example `--only admin-system lab-worklist` |
| `--out FOLDER` | write somewhere else than `docs/manual/img/`, to compare first |
| `--database-url URL` | use this empty database instead of starting a container |
| `--check` | only check that the pages and the script agree; no browser, no database |

## Adding a picture to a page

1. On the page, add `![<Title> with the demo data](../img/<area>-<screen>.png)`.
2. In `SHOTS` in `scripts/gen_manual_screenshots.py`, add a row for `<area>-<screen>`: the
   route it shows, who is signed in, and the address to open. Leave the address empty when
   the picture is taken during the day (`Day.snap` in the step that reaches that state).
3. Run the script with `--only <area>-<screen>` and look at the picture.

`tests/test_manual_screenshots.py` fails when a page asks for a picture that has no row in
`SHOTS`, when a row is used by no page, or when a row names a route the app doesn't have.
`tests/test_help.py` fails when a page links a picture that isn't in `docs/manual/img/`,
or when a picture there is used by no page.

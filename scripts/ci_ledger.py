#!/usr/bin/env python3
"""Show how long each gate stage has taken, week by week, from the stage-time ledger.

Usage: ci_ledger.py [LEDGER] [--weeks N]

scripts/ci_local.sh appends a row per stage to the ledger after every run (LABRA_CI_LEDGER,
by default ~/.local/state/labra/ci-ledger.tsv; columns: time, run, commit, mode (full, fast
or only), stage, result, seconds). This prints the median seconds of each stage's passing
runs per ISO week, oldest first, so a stage that is slowly getting slower shows.
"""

import argparse
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HEADER = "time\trun\tcommit\tmode\tstage\tresult\tseconds\n"


def default_ledger() -> Path:
    if os.environ.get("LABRA_CI_LEDGER"):
        return Path(os.environ["LABRA_CI_LEDGER"])
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "labra" / "ci-ledger.tsv"


def weekly(text: str, weeks: int) -> tuple[list[str], dict[str, dict[str, float]]]:
    """(weeks oldest first, {stage: {week: median seconds}}) over the stages that passed."""
    seconds: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for line in text.splitlines()[1:]:
        row = line.split("\t")
        if len(row) != 7 or row[5] != "PASS" or not row[6].isdigit():
            continue
        year, week, _ = datetime.fromisoformat(row[0]).isocalendar()
        seconds[row[4]][f"{year}-W{week:02d}"].append(int(row[6]))
    shown = sorted({w for by_week in seconds.values() for w in by_week})[-weeks:]
    medians = {
        stage: {w: statistics.median(by_week[w]) for w in shown if w in by_week}
        for stage, by_week in seconds.items()
    }
    return shown, medians


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate stage times, week by week.")
    parser.add_argument("ledger", nargs="?", type=Path, default=None)
    parser.add_argument("--weeks", type=int, default=8)
    args = parser.parse_args(argv)
    ledger = args.ledger or default_ledger()
    if not ledger.exists():
        print(f"No ledger at {ledger} yet: scripts/ci_local.sh writes it after a full run.")
        return 0
    shown, medians = weekly(ledger.read_text(encoding="utf-8"), args.weeks)
    if not shown:
        print("No passing runs in the ledger yet.")
        return 0
    print("median seconds of passing runs, by ISO week")
    print(f"{'stage':<10}" + "".join(f"{w:>10}" for w in shown))
    for stage, by_week in medians.items():
        cells = "".join(f"{by_week[w]:>10g}" if w in by_week else f"{'':>10}" for w in shown)
        print(f"{stage:<10}{cells}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

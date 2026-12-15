"""Write tests/durations.json, each test file's time in seconds, from a gate run's JUnit reports.

    uv run python scripts/test_durations.py .ci/runs/<run>/junit.xml .ci/runs/<run>/junit-serial.xml

GitHub's test jobs split the test files between them by these times (tests/conftest.py,
LABRA_TEST_SHARD), so each job takes about as long as the others. A file missing from the list
counts as one second; rerun this after adding or moving a slow file.
"""

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "durations.json"


def file_times(reports: list[Path]) -> dict[str, float]:
    """Seconds per test file, summed over every report's test cases."""
    times: defaultdict[str, float] = defaultdict(float)
    for report in reports:
        root = ET.parse(report).getroot()  # noqa: S314 -- our own pytest output
        for case in root.iter("testcase"):
            module = case.get("classname", "")
            if not module:
                continue
            # tests.e2e.test_x, or tests.test_x.TestClass for a test in a class.
            parts = module.split(".")
            last = max((i for i, part in enumerate(parts) if part.startswith("test_")), default=-1)
            times["/".join(parts[: last + 1] or parts) + ".py"] += float(case.get("time", 0))
    return {name: round(seconds, 1) for name, seconds in sorted(times.items())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    times = file_times(args.reports)
    if not times:
        print("no test cases in the reports", file=sys.stderr)
        return 1
    args.out.write_text(json.dumps(times, indent=1) + "\n", encoding="utf-8")
    print(f"{args.out.name}: {len(times)} files, {sum(times.values()):.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

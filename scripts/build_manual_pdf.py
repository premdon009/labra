"""Write the whole user manual as one PDF, the same file the app serves at
/manual/labra-manual.pdf, so the documentation site can offer it for download.

    uv run python scripts/build_manual_pdf.py site/manual/labra-manual.pdf --commit <sha>

With --commit the PDF says it is a development build of that commit on master, as the site is
until the first release; without it, it carries the plain version.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from labra import __version__
from labra.help.service import manual_pdf

# Where the site serves it: next to the manual's pages, as the app does.
SITE_PATH = "manual/labra-manual.pdf"


def label(commit: str | None) -> str:
    """The version line the PDF prints on its cover."""
    if not commit:
        return __version__
    return f"{__version__}, development build from master ({commit[:7]})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the user manual as one PDF.")
    parser.add_argument("out", type=Path, help="where to write the PDF")
    parser.add_argument("--commit", help="the master commit the site is built from")
    args = parser.parse_args(argv)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(manual_pdf(label(args.commit)))
    print(f"{args.out}: {args.out.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

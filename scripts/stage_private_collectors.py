"""Copy only GuruMap collection code and its tests into a private checkout."""

import argparse
import shutil
from pathlib import Path

COLLECTORS = (
    "scripts/audit_sec.py",
    "scripts/fetch_13f.py",
    "scripts/fetch_media.py",
    "scripts/fetch_returns.py",
    "scripts/fetch_signals.py",
    "scripts/news_parser.py",
    "scripts/news_translation.py",
    "scripts/setup_translation.py",
    "scripts/test_audit_sec.py",
    "tests/test_13f_quarter.py",
    "tests/test_activity.py",
    "tests/test_news_modules.py",
)


def stage(source: Path, destination: Path) -> None:
    source = source.resolve()
    destination = destination.resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Use separate source and destination checkouts.")
    for path in COLLECTORS:
        if not (source / path).is_file():
            raise FileNotFoundError(source / path)
        if (destination / path).exists():
            raise FileExistsError(destination / path)
    for path in COLLECTORS:
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / path, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    stage(args.source, args.destination)

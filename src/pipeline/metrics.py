"""Small helpers for measuring time and memory and writing CSV files."""

import csv
import resource
import sys
import time
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def timed(timings: dict, name: str):
    """Store the wall-clock duration of the block in timings[name]."""
    start = time.perf_counter()
    yield
    timings[name] = time.perf_counter() - start


def peak_rss_mib() -> float:
    """Peak resident memory of this Python process."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    divisor = 1024 * 1024 if sys.platform == "darwin" else 1024  # bytes vs KiB
    return peak / divisor


def write_csv(path: Path, header: list[str], rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)

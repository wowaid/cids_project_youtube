"""Step 3 (PROCESS): run every registered query and save each result as CSV."""

import psycopg

from pipeline import db
from pipeline.config import Settings
from pipeline.metrics import timed, write_csv
from pipeline.queries import QUERIES


def process(connection: psycopg.Connection, settings: Settings) -> tuple[dict, dict]:
    """Return ({query name: (columns, rows)}, {query name: seconds})."""
    results: dict = {}
    timings: dict[str, float] = {}

    for query in QUERIES:
        text = (settings.sql_dir / "queries" / f"{query.name}.sql").read_text(encoding="utf-8")
        with timed(timings, query.name):
            columns, rows = db.fetch(connection, text)
        write_csv(settings.results_dir / f"{query.name}.csv", columns, rows)
        results[query.name] = (columns, rows)
        print(f"{query.name}: {len(rows)} rows in {timings[query.name]:.3f} s")

    return results, timings

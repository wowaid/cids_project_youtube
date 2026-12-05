"""Step 5 (MEASURE): time and disk space for 25%, 50% and 100% of the data.

Works in a temporary schema "bench" (dropped at the end), so the real tables are
never touched. It runs exactly the same load and query code as the pipeline.
"""

import tempfile
from pathlib import Path

import psycopg

from pipeline import db
from pipeline.config import Settings
from pipeline.extract import get_dataset
from pipeline.load import add_constraints, analyze, load
from pipeline.metrics import timed, write_csv
from pipeline.queries import QUERIES

SCHEMA = "bench"
FRACTIONS = (25, 50, 100)
REPEATS = 3
MIB = 1024 * 1024
TABLES = ("categories", "videos", "trending")


def count_data_lines(path: Path) -> int:
    with path.open("rb") as handle:
        return sum(1 for _ in handle) - 1


def write_sample(source: Path, target: Path, percent: int, total: int) -> int:
    """Write the header and the first `percent` of the rows (the file is pre-shuffled).

    One line is one record: the dataset has no line breaks inside fields.
    """
    rows = total * percent // 100
    with source.open("rb") as src, target.open("wb") as dst:
        dst.write(src.readline())
        for _ in range(rows):
            dst.write(src.readline())
    return rows


def run_queries(connection: psycopg.Connection, settings: Settings, suffix: str) -> dict:
    files = {query.name: settings.sql_dir / "queries" / f"{query.name}.sql" for query in QUERIES}
    for name in ("q1_subquery", "q6_per_character"):
        files[name] = settings.sql_dir / "experiments" / f"{name}.sql"

    timings: dict[str, float] = {}
    for name, path in files.items():
        text = path.read_text(encoding="utf-8")
        with timed(timings, f"query:{name}:{suffix}"):
            db.fetch(connection, text)
    return timings


def run_once(connection: psycopg.Connection, settings: Settings, sample: Path) -> dict:
    """One load plus all queries, without and then with keys/indexes."""
    metrics = load(connection, settings, sample, with_constraints=False)
    analyze(connection)
    metrics.update(run_queries(connection, settings, "no_index"))

    with timed(metrics, "constraints_indexes"):
        add_constraints(connection, settings)
    analyze(connection)
    metrics.update(run_queries(connection, settings, "indexed"))

    metrics["load_total"] = sum(
        metrics[step] for step in ("copy_to_staging", "transform", "constraints_indexes")
    )
    for table in TABLES:
        size = connection.execute(
            "SELECT pg_total_relation_size(%s::regclass)", (table,)
        ).fetchone()[0]
        metrics[f"size_mib:{table}"] = size / MIB
    return metrics


def benchmark(settings: Settings) -> None:
    source = get_dataset(settings)
    total = count_data_lines(source)
    runs: list[tuple] = []

    with db.connect(settings) as connection:
        database_bytes = connection.execute(
            "SELECT pg_database_size(current_database())"
        ).fetchone()[0]

    with db.connect(settings, schema=SCHEMA) as connection, tempfile.TemporaryDirectory() as tmp:
        connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        connection.execute(f"CREATE SCHEMA {SCHEMA}")
        try:
            for percent in FRACTIONS:
                sample = Path(tmp) / f"sample_{percent}.csv"
                rows = write_sample(source, sample, percent, total)
                csv_mib = sample.stat().st_size / MIB
                for run in range(1, REPEATS + 1):
                    print(f"{percent}% ({rows} rows), run {run}/{REPEATS}", flush=True)
                    metrics = run_once(connection, settings, sample)
                    metrics["rows"] = rows
                    metrics["size_mib:source_csv"] = csv_mib
                    runs.extend(
                        (percent, run, name, round(value, 4)) for name, value in metrics.items()
                    )
        finally:
            connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")

    runs.append((100, 1, "size_mib:database", round(database_bytes / MIB, 4)))
    write_csv(
        settings.results_dir / "benchmark_runs.csv",
        ["percent", "run", "metric", "value"],
        runs,
    )
    print("Benchmark finished: results/benchmark_runs.csv")

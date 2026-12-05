"""
Scaling benchmark for the YouTube trending pipeline.

What it does
------------
For 25%, 50% and 100% of the dataset it:
  1. loads the sample into PostgreSQL and measures the load time;
  2. runs the SAME six SQL files that the pipeline runs (sql/*.sql) and times each one;
  3. measures the table size on disk and compares it with the CSV size of the same rows.
Every experiment is repeated REPEATS times and the average is reported.

Before running
--------------
  1. docker compose up --build        (PostgreSQL must be running and public.categories must exist)
  2. pip install -r requirements.txt
  3. python3 src/benchmark.py

The samples are loaded into a temporary schema called "bench", which is dropped at the end.
The real tables (public.videos, public.categories) are never modified, so the database
size reported at the end is not inflated by benchmark leftovers.

Outputs (in results/)
---------------------
  benchmark_results.csv      one row per data size (averages)
  benchmark_queries.csv      average time of each of the six queries per data size
  disk_usage.csv             real database size, videos table size, source CSV size
  benchmark_environment.txt  machine and software used
"""

import os
import platform
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text


DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "youtube")
DB_USER = os.getenv("DB_USER", "youtube")
DB_PASSWORD = os.getenv("DB_PASSWORD", "youtube")

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "youtube_trending.csv"
SQL_DIR = ROOT / "sql"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

SCHEMA = "bench"
REPEATS = 3
MB = 1024 * 1024

FRACTIONS = [("25%", 0.25), ("50%", 0.50), ("100%", 1.00)]

QUERIES = [
    "01_country_uniqueness.sql",
    "02_music_gaming.sql",
    "03_drama_score.sql",
    "04_longest_trending.sql",
    "05_time_to_trend.sql",
    "06_shouty_titles.sql",
]


def make_engine(options=None):
    url = (
        f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    if options:
        return create_engine(url, connect_args={"options": options})
    return create_engine(url)


def scalar(engine, sql):
    with engine.connect() as connection:
        return connection.execute(text(sql)).scalar()


def prepare_schema(admin):
    """Create the temporary schema and copy the real categories table into it."""
    try:
        with admin.begin() as connection:
            connection.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
            connection.execute(text(f"CREATE SCHEMA {SCHEMA}"))
            connection.execute(
                text(f"CREATE TABLE {SCHEMA}.categories AS SELECT * FROM public.categories")
            )
    except Exception as error:
        raise SystemExit(
            "Could not prepare the benchmark schema. Is PostgreSQL running on "
            f"{DB_HOST}:{DB_PORT} and has 'docker compose up' finished at least once?\n"
            f"Original error: {error}"
        )


def csv_size_mb(sample):
    """Size of the same rows written as a CSV file (the 'original files' to compare with)."""
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as handle:
        path = handle.name
    sample.to_csv(path, index=False)
    size = os.path.getsize(path) / MB
    os.remove(path)
    return size


def run_once(admin, bench, sample):
    """One load + six queries. Returns (load_seconds, {query: seconds}, table_mb)."""
    with admin.begin() as connection:
        connection.execute(text(f"DROP TABLE IF EXISTS {SCHEMA}.videos"))

    start = time.perf_counter()
    sample.to_sql(
        "videos",
        bench,
        schema=SCHEMA,
        if_exists="replace",
        index=False,
        method="multi",
        chunksize=5000,
    )
    load_seconds = time.perf_counter() - start

    # Refresh planner statistics so every run uses a normal query plan.
    # This is deliberately outside the timed load.
    with admin.begin() as connection:
        connection.execute(text(f"ANALYZE {SCHEMA}.videos"))

    query_seconds = {}
    with bench.connect() as connection:
        for name in QUERIES:
            sql = (SQL_DIR / name).read_text()
            start = time.perf_counter()
            pd.read_sql(sql, connection)
            query_seconds[name] = time.perf_counter() - start

    table_mb = scalar(admin, f"SELECT pg_total_relation_size('{SCHEMA}.videos')") / MB
    return load_seconds, query_seconds, table_mb


def run_experiment(admin, bench, dataframe, label, fraction):
    rows = int(len(dataframe) * fraction)
    sample = dataframe.head(rows)  # the file is already shuffled, so this is a random sample
    source_csv_mb = csv_size_mb(sample)

    print("\n" + "-" * 60)
    print(f"Experiment {label}: {rows:,} rows, CSV of these rows = {source_csv_mb:.2f} MB")

    run_rows = []
    query_rows = []

    for run in range(1, REPEATS + 1):
        load_seconds, query_seconds, table_mb = run_once(admin, bench, sample)
        processing_seconds = sum(query_seconds.values())
        total_seconds = load_seconds + processing_seconds

        print(
            f"  run {run}/{REPEATS}: load {load_seconds:.2f} s | "
            f"6 queries {processing_seconds:.2f} s | total {total_seconds:.2f} s | "
            f"table {table_mb:.2f} MB"
        )

        run_rows.append({
            "load": load_seconds,
            "processing": processing_seconds,
            "total": total_seconds,
            "table_mb": table_mb,
        })
        for name, seconds in query_seconds.items():
            query_rows.append({"query": name, "data_size": label, "seconds": seconds})

    runs = pd.DataFrame(run_rows)
    avg_table_mb = runs["table_mb"].mean()

    summary = {
        "data_size": label,
        "rows": rows,
        "avg_load_time_seconds": round(runs["load"].mean(), 4),
        "avg_processing_time_seconds": round(runs["processing"].mean(), 4),
        "avg_total_time_seconds": round(runs["total"].mean(), 4),
        "avg_table_size_mb": round(avg_table_mb, 2),
        "source_csv_mb": round(source_csv_mb, 2),
        "table_to_csv_ratio": round(avg_table_mb / source_csv_mb, 2),
    }
    return summary, query_rows


def write_environment(admin):
    version = scalar(admin, "SELECT version()")
    lines = [
        f"platform: {platform.platform()}",
        f"machine: {platform.machine()}",
        f"python: {sys.version.split()[0]}",
        f"pandas: {pd.__version__}",
        f"cpu_count: {os.cpu_count()}",
        f"postgres: {version}",
        f"repeats: {REPEATS}",
        "RAM: fill in manually (e.g. 8 GB)",
    ]
    (RESULTS_DIR / "benchmark_environment.txt").write_text("\n".join(lines) + "\n")


def main():
    print("=" * 60)
    print("CIDS - Pipeline benchmark (six real SQL queries)")
    print("=" * 60)

    dataframe = pd.read_csv(DATA_PATH)
    print(f"Dataset: {DATA_PATH.name}, {len(dataframe):,} rows")

    admin = make_engine()
    bench = make_engine(options=f"-c search_path={SCHEMA}")

    prepare_schema(admin)

    summaries = []
    all_query_rows = []

    try:
        for label, fraction in FRACTIONS:
            summary, query_rows = run_experiment(admin, bench, dataframe, label, fraction)
            summaries.append(summary)
            all_query_rows.extend(query_rows)
    finally:
        with admin.begin() as connection:
            connection.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))

    results = pd.DataFrame(summaries)
    results.to_csv(RESULTS_DIR / "benchmark_results.csv", index=False)

    per_query = (
        pd.DataFrame(all_query_rows)
        .groupby(["query", "data_size"], sort=False)["seconds"]
        .mean()
        .unstack("data_size")
        .round(4)
    )
    per_query = per_query[[label for label, _ in FRACTIONS]]
    per_query.to_csv(RESULTS_DIR / "benchmark_queries.csv")

    # Real database, after the temporary schema is gone.
    disk = pd.DataFrame([{
        "source_csv_mb": round(DATA_PATH.stat().st_size / MB, 2),
        "videos_table_mb": round(scalar(admin, "SELECT pg_total_relation_size('public.videos')") / MB, 2),
        "database_size_mb": round(scalar(admin, "SELECT pg_database_size(current_database())") / MB, 2),
    }])
    disk.to_csv(RESULTS_DIR / "disk_usage.csv", index=False)

    write_environment(admin)

    print("\n" + "=" * 60)
    print("Benchmark results")
    print("=" * 60)
    print(results.to_string(index=False))
    print("\nAverage time per query (seconds):")
    print(per_query.to_string())
    print("\nDisk usage (MB):")
    print(disk.to_string(index=False))

    first, last = results.iloc[0], results.iloc[-1]
    print("\nScaling from the smallest to the largest sample:")
    print(f"  data      x{last['rows'] / first['rows']:.2f}")
    print(f"  load      x{last['avg_load_time_seconds'] / first['avg_load_time_seconds']:.2f}")
    print(f"  queries   x{last['avg_processing_time_seconds'] / first['avg_processing_time_seconds']:.2f}")
    print(f"  table     x{last['avg_table_size_mb'] / first['avg_table_size_mb']:.2f}")


if __name__ == "__main__":
    main()
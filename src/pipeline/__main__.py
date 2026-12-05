"""Command line entry point: python -m pipeline {load|process|benchmark}."""

import argparse

from pipeline import db
from pipeline.benchmark import benchmark
from pipeline.config import Settings
from pipeline.extract import get_dataset
from pipeline.load import analyze, load
from pipeline.metrics import peak_rss_mib, timed, write_csv
from pipeline.process import process
from pipeline.report import build_report


def save_step_metrics(settings: Settings, name: str, timings: dict) -> None:
    rows = [(step, round(seconds, 4)) for step, seconds in timings.items()]
    rows.append(("peak_rss_mib", round(peak_rss_mib(), 1)))
    write_csv(settings.results_dir / f"{name}_metrics.csv", ["metric", "value"], rows)


def run_load(settings: Settings) -> None:
    timings: dict[str, float] = {}
    with timed(timings, "download_and_verify"):
        csv_path = get_dataset(settings)
    with db.connect(settings) as connection:
        timings.update(load(connection, settings, csv_path))
        analyze(connection)
        for _, measure, rows in connection.execute("SELECT * FROM load_audit ORDER BY step"):
            print(f"{measure}: {rows:,}")
    save_step_metrics(settings, "load", timings)


def run_process(settings: Settings) -> None:
    with db.connect(settings) as connection:
        results, timings = process(connection, settings)
        audit = db.fetch(connection, "SELECT measure, row_count FROM load_audit ORDER BY step")
    build_report(settings.results_dir / "report.html", results, audit)
    save_step_metrics(settings, "process", timings)
    print("Report written to results/report.html")


COMMANDS = {"load": run_load, "process": run_process, "benchmark": benchmark}


def main() -> None:
    parser = argparse.ArgumentParser(prog="pipeline", description=__doc__)
    parser.add_argument("command", choices=COMMANDS)
    arguments = parser.parse_args()
    COMMANDS[arguments.command](Settings())


if __name__ == "__main__":
    main()

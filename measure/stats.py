"""Pure functions: turn raw measurement values into numbers and Markdown."""

import re
import sys
from pathlib import Path
from statistics import mean

# The query registry is shared with the pipeline (standard library only).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline.queries import QUERIES  # noqa: E402

START = "<!-- measurements:start -->"
END = "<!-- measurements:end -->"

_MEMORY = re.compile(r"([\d.]+)\s*([A-Za-z]+)")
_TO_MIB = {
    "B": 1 / 2**20, "KIB": 1 / 1024, "MIB": 1.0, "GIB": 1024.0,
    "KB": 1e3 / 2**20, "MB": 1e6 / 2**20, "GB": 1e9 / 2**20,
}
SIZES = (25, 50, 100)
PIPELINE_QUERIES = tuple(query.name for query in QUERIES)


def memory_to_mib(text: str) -> float | None:
    """'135.4MiB / 7.653GiB' -> 135.4 (only the usage part)."""
    match = _MEMORY.search(text.split("/")[0])
    if not match or match.group(2).upper() not in _TO_MIB:
        return None
    return float(match.group(1)) * _TO_MIB[match.group(2).upper()]


def average(rows: list[dict]) -> dict:
    """[{percent, metric, value}] -> {(percent, metric): mean value}."""
    groups: dict[tuple, list[float]] = {}
    for row in rows:
        groups.setdefault((int(row["percent"]), row["metric"]), []).append(float(row["value"]))
    return {key: mean(values) for key, values in groups.items()}


def markdown_table(header: list[str], rows: list[list]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def replace_section(document: str, content: str) -> str:
    """Replace the text between the START and END markers."""
    if START not in document or END not in document:
        raise ValueError("README is missing the measurement markers")
    before, rest = document.split(START, 1)
    after = rest.split(END, 1)[1]
    return f"{before}{START}\n{content}\n{END}{after}"


def render(bench: dict, full_runs: list[dict], memory: list[dict], environment: dict) -> str:
    """Build the whole measurements section of the README."""

    def value(percent: int, metric: str) -> float:
        return bench[(percent, metric)]

    def queries_total(percent: int) -> float:
        return sum(value(percent, f"query:{name}:indexed") for name in PIPELINE_QUERIES)

    def tables_size(percent: int) -> float:
        return sum(value(percent, f"size_mib:{t}") for t in ("categories", "videos", "trending"))

    def row(label: str, getter, digits: int = 2) -> list:
        return [label, *(f"{getter(p):.{digits}f}" for p in SIZES)]

    header = ["Measurement", "25% data", "50% data", "100% data"]
    scaling = markdown_table(header, [
        row("COPY into staging, s", lambda p: value(p, "copy_to_staging")),
        row("Transform (clean + normalise), s", lambda p: value(p, "transform")),
        row("Keys and indexes, s", lambda p: value(p, "constraints_indexes")),
        row("**Load total, s**", lambda p: value(p, "load_total")),
        row("**Six queries, s**", queries_total),
        row("Source CSV, MiB", lambda p: value(p, "size_mib:source_csv"), 1),
        row("Tables + indexes in the database, MiB", tables_size, 1),
    ])
    per_query = markdown_table(header, [
        row(name, lambda p, n=name: value(p, f"query:{n}:indexed"), 3)
        for name in PIPELINE_QUERIES
    ])

    experiments = []
    for label, name in (
        ("Q1: subquery evaluated twice", "q1_subquery"),
        ("Q1: window function (used)", "01_country_uniqueness"),
        ("Q6: one regex replacement per character", "q6_per_character"),
        ("Q6: replacement of whole runs (used)", "06_shouty_titles"),
    ):
        experiments.append([
            label,
            f"{value(100, f'query:{name}:no_index'):.3f}",
            f"{value(100, f'query:{name}:indexed'):.3f}",
        ])
    optimisation = markdown_table(
        ["Query at 100% of the data", "without keys, s", "with keys, s"], experiments
    )

    full_keys = list(full_runs[0])
    full = markdown_table(
        ["Step", "average of runs"],
        [[key, f"{mean(float(run[key]) for run in full_runs):.2f}"] for key in full_keys],
    )
    peaks = markdown_table(
        ["Container", "peak, MiB", "how measured"],
        [[m["container"], f"{float(m['peak_mib']):.0f}", m["method"]] for m in memory],
    )

    def ratio(getter) -> float:
        return getter(100) / getter(25)

    def speedup(slow: str, fast: str) -> float:
        return value(100, f"query:{slow}:indexed") / value(100, f"query:{fast}:indexed")

    meaning = "\n".join([
        f"- 4x the data took {ratio(lambda p: value(p, 'load_total')):.1f}x the load time "
        f"and {ratio(queries_total):.1f}x the query time.",
        f"- Disk space grew {ratio(tables_size):.1f}x; at 100% the tables with indexes take "
        f"{tables_size(100) / value(100, 'size_mib:source_csv'):.2f}x the size of the CSV file.",
        f"- The window function makes Q1 {speedup('q1_subquery', '01_country_uniqueness'):.1f}x "
        f"faster; replacing whole runs makes Q6 "
        f"{speedup('q6_per_character', '06_shouty_titles'):.1f}x faster.",
    ])

    machine = ", ".join(f"{key}: {val}" for key, val in environment.items())
    return "\n\n".join([
        f"Test machine. {machine}.",
        "Every benchmark value is the average of 3 runs.",
        "### Growth with data size", scaling,
        "### Time per query (seconds, with keys)", per_query,
        "### Optimisation experiments", optimisation,
        "### Full run, from `docker compose up` on an empty database (seconds)", full,
        "### Peak memory", peaks,
        f"Whole database on disk at 100%: {value(100, 'size_mib:database'):.1f} MiB "
        f"(`pg_database_size`), source CSV: {value(100, 'size_mib:source_csv'):.1f} MiB.",
        "### What the numbers mean", meaning,
    ])

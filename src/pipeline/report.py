"""Step 4 (SHOW): one static HTML page with the answers, rebuilt on every run."""

from html import escape
from pathlib import Path

from pipeline.queries import QUERIES

STYLE = (
    "body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:60rem;padding:0 1rem}"
    "table{border-collapse:collapse;margin-bottom:2rem;font-size:.9rem}"
    "th,td{border:1px solid #ccc;padding:.3rem .6rem;text-align:left}"
)


def table(columns: list[str], rows: list) -> str:
    head = "".join(f"<th>{escape(str(column))}</th>" for column in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return f"<table><tr>{head}</tr>{body}</table>"


def build_report(path: Path, results: dict, audit: tuple[list, list]) -> None:
    parts = [
        "<!doctype html><meta charset='utf-8'><title>YouTube Trending report</title>",
        f"<style>{STYLE}</style><h1>YouTube Trending: results</h1>",
        "<h2>Data cleaning</h2>",
        table(*audit),
    ]
    for query in QUERIES:
        parts.append(f"<h2>{escape(query.title)}</h2>")
        parts.append(table(*results[query.name]))
    path.write_text("".join(parts), encoding="utf-8")

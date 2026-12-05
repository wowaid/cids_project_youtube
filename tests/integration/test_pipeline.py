"""Load a tiny hand-written dataset into a temporary schema and check the answers."""

from pathlib import Path

import psycopg
import pytest

from pipeline import db
from pipeline.config import Settings
from pipeline.load import load
from pipeline.process import process

pytestmark = pytest.mark.integration

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sample.csv"
SCHEMA = "pytest_tmp"


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    settings = Settings(results_dir=tmp_path_factory.mktemp("results"))
    try:
        connection = db.connect(settings, schema=SCHEMA)
    except psycopg.OperationalError as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    with connection:
        connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        connection.execute(f"CREATE SCHEMA {SCHEMA}")
        load(connection, settings, FIXTURE)
        load(connection, settings, FIXTURE)  # running twice must not duplicate rows
        queries, _ = process(connection, settings)
        audit = dict(connection.execute("SELECT measure, row_count FROM load_audit"))
        yield {
            "audit": audit,
            **{
                name: [dict(zip(columns, row)) for row in rows]
                for name, (columns, rows) in queries.items()
            },
        }
        connection.execute(f"DROP SCHEMA {SCHEMA} CASCADE")


def test_cleaning_rules(results):
    assert results["audit"] == {
        "rows in source file": 7,
        "removed: broken video_id": 1,
        "removed: duplicate (video, country, date)": 1,
        "rows in trending": 5,
        "distinct videos": 3,
    }


def test_uniqueness(results):
    shares = {r["country"]: float(r["unique_share_percent"]) for r in results["01_country_uniqueness"]}
    assert shares == {"US": 50.0, "GB": 50.0}  # "aaa" trends in both countries


def test_longest_trending_uses_dates(results):
    top = results["04_longest_trending"][0]
    assert (top["video_id"], top["span_days"], top["countries"]) == ("aaa", 2, 2)


def test_time_to_trend_uses_first_day(results):
    us = next(r for r in results["05_time_to_trend"] if r["country"] == "US")
    assert (us["min_days"], us["max_days"]) == (1, 2)


def test_shouty_titles(results):
    kinds = {(r["country"], r["title_type"]): r["videos"] for r in results["06_shouty_titles"]}
    assert kinds == {("US", "Shouty"): 1, ("US", "Normal"): 1,
                     ("GB", "Shouty"): 2}

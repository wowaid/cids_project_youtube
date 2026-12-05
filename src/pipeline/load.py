"""Step 2 (STORE): CSV -> staging table -> cleaned, normalised tables -> constraints.

The whole load runs in one transaction: either the new data is complete or the
previous state stays. Running it twice gives the same database (idempotent).
"""

from pathlib import Path

import psycopg

from pipeline import db
from pipeline.config import Settings
from pipeline.metrics import timed


def load(
    connection: psycopg.Connection,
    settings: Settings,
    csv_path: Path,
    with_constraints: bool = True,
) -> dict[str, float]:
    """Build all tables in the connection's current schema and return step timings."""
    schema_dir = settings.sql_dir / "schema"
    timings: dict[str, float] = {}

    with connection.transaction():
        db.run_script(connection, schema_dir / "01_staging.sql")
        db.run_script(connection, schema_dir / "02_core.sql")
        db.copy_csv(connection, "categories", settings.categories_file)

        with timed(timings, "copy_to_staging"):
            db.copy_csv(connection, "staging_videos", csv_path)
        with timed(timings, "transform"):
            db.run_script(connection, schema_dir / "03_transform.sql")
        if with_constraints:
            with timed(timings, "constraints_indexes"):
                add_constraints(connection, settings)

    return timings


def add_constraints(connection: psycopg.Connection, settings: Settings) -> None:
    db.run_script(connection, settings.sql_dir / "schema" / "04_constraints_indexes.sql")


def analyze(connection: psycopg.Connection) -> None:
    """Refresh planner statistics so queries get a normal plan right after loading."""
    for table in ("categories", "videos", "trending"):
        connection.execute(f"ANALYZE {table}")

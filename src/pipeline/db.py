"""The only module that knows how to talk to PostgreSQL."""

from pathlib import Path

import psycopg
from psycopg import sql

from pipeline.config import Settings


def connect(settings: Settings, schema: str = "public") -> psycopg.Connection:
    """Open an autocommit connection whose unqualified table names resolve to `schema`.

    Docker Compose starts our containers only after the database healthcheck passes,
    so no retry loop is needed here.
    """
    connection = psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        autocommit=True,
    )
    connection.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
    return connection


def run_script(connection: psycopg.Connection, path: Path) -> None:
    """Execute a .sql file that may contain several statements."""
    connection.execute(path.read_text(encoding="utf-8"))


def fetch(connection: psycopg.Connection, query: str) -> tuple[list[str], list[tuple]]:
    """Run one SELECT and return (column names, rows)."""
    cursor = connection.execute(query)
    return [column.name for column in cursor.description], cursor.fetchall()


def copy_csv(connection: psycopg.Connection, table: str, path: Path) -> None:
    """Stream a CSV file (with header) into a table using COPY."""
    with path.open("rb") as handle:
        header = handle.readline().decode("utf-8").strip().split(",")
        statement = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT csv)").format(
            sql.Identifier(table),
            sql.SQL(", ").join(map(sql.Identifier, header)),
        )
        with connection.cursor().copy(statement) as copy:
            while chunk := handle.read(1 << 16):
                copy.write(chunk)

"""All settings of the pipeline, read from environment variables in one place."""

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_DATA_URL = (
    "https://raw.githubusercontent.com/wowaid/cids_project_youtube/main/"
    "data/youtube_trending.csv"
)
DEFAULT_DATA_SHA256 = "91549436c5fdc49f9e77642d47e991ce3ed5b91ca4aa19551cfe9725cd771ed5"


def _env(name: str, default: str) -> str:
    # An empty variable (e.g. a blank line in .env) counts as "not set".
    return os.getenv(name) or default


@dataclass(frozen=True)
class Settings:
    db_host: str = field(default_factory=lambda: _env("DB_HOST", "localhost"))
    db_port: int = field(default_factory=lambda: int(_env("DB_PORT", "5432")))
    db_name: str = field(default_factory=lambda: _env("POSTGRES_DB", "youtube"))
    db_user: str = field(default_factory=lambda: _env("POSTGRES_USER", "youtube"))
    db_password: str = field(default_factory=lambda: _env("POSTGRES_PASSWORD", "youtube"))

    data_url: str = field(default_factory=lambda: _env("DATA_URL", DEFAULT_DATA_URL))
    data_sha256: str = field(default_factory=lambda: _env("DATA_SHA256", DEFAULT_DATA_SHA256))
    # If set, this local file is used instead of downloading (offline runs and tests).
    data_file: str = field(default_factory=lambda: _env("DATA_FILE", ""))

    sql_dir: Path = field(default_factory=lambda: Path(_env("SQL_DIR", str(PROJECT_ROOT / "sql"))))
    categories_file: Path = field(
        default_factory=lambda: Path(
            _env("CATEGORIES_FILE", str(PROJECT_ROOT / "data" / "reference" / "categories.csv"))
        )
    )
    results_dir: Path = field(
        default_factory=lambda: Path(_env("RESULTS_DIR", str(PROJECT_ROOT / "results")))
    )

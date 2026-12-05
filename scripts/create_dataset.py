"""One-off preparation of the files in data/ from the original Kaggle download.

Not part of `docker compose up`; it documents how the committed files were made.
Put *videos.csv and *_category_id.json from Kaggle into data/raw/, then run:
    pip install -r requirements-dev.txt
    python scripts/create_dataset.py
"""

import json
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
COUNTRIES = ["CA", "DE", "FR", "GB", "IN", "JP", "KR", "MX", "RU", "US"]
COLUMNS = [
    "video_id", "trending_date", "title", "channel_title", "category_id",
    "publish_time", "views", "likes", "dislikes", "comment_count",
]
ROWS_PER_COUNTRY = 20000
SEED = 42


def build_dataset() -> None:
    samples = []
    for country in COUNTRIES:
        frame = pd.read_csv(
            RAW_DIR / f"{country}videos.csv", encoding="utf-8", encoding_errors="replace"
        )[COLUMNS].copy()
        frame["country"] = country
        samples.append(frame.sample(n=min(ROWS_PER_COUNTRY, len(frame)), random_state=SEED))

    result = pd.concat(samples, ignore_index=True)
    result = result.sample(frac=1, random_state=SEED).reset_index(drop=True)
    result.to_csv(DATA_DIR / "youtube_trending.csv", index=False)
    print(f"youtube_trending.csv: {len(result):,} rows")


def build_categories() -> None:
    names: dict[int, str] = {}
    for country in COUNTRIES:
        content = json.loads((RAW_DIR / f"{country}_category_id.json").read_text("utf-8"))
        for item in content["items"]:
            names.setdefault(int(item["id"]), item["snippet"]["title"])

    frame = pd.DataFrame(sorted(names.items()), columns=["category_id", "name"])
    frame.to_csv(DATA_DIR / "reference" / "categories.csv", index=False)
    print(f"reference/categories.csv: {len(frame)} categories")


if __name__ == "__main__":
    build_dataset()
    build_categories()

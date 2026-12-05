"""The registry of analytical queries, shared by processing, report and benchmark."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Query:
    name: str  # file name in sql/queries without ".sql"
    title: str


QUERIES = (
    Query("01_country_uniqueness", "Which country has the most unique Trending chart?"),
    Query("02_music_gaming", "Which countries are the most music- and gaming-obsessed?"),
    Query("03_drama_score", "What is the most dramatic trending video?"),
    Query("04_longest_trending", "Which video stayed on the Trending chart the longest?"),
    Query("05_time_to_trend", "How many days pass between publishing and trending?"),
    Query("06_shouty_titles", "Do shouty titles get more views?"),
)

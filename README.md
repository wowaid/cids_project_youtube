# YouTube Trending: a small data system

What trends on YouTube in ten countries, and how do those countries differ?
A pipeline downloads the data, stores it in PostgreSQL, answers six questions with SQL
and measures its own time, memory and disk use.

![CI](https://github.com/wowaid/cids_project_youtube/actions/workflows/ci.yml/badge.svg)

## Team
Aidana, individual project (Computational Infrastructures for Data Science, LUISS).

## How to run
Requirements: Git and Docker Desktop (with Docker Compose v2).

```bash
git clone https://github.com/wowaid/cids_project_youtube.git
cd cids_project_youtube
cp .env.example .env
docker compose up --build
```

Wait for the line `processor-1 exited with code 0`, then open `results/report.html` in a
browser. PostgreSQL keeps running: press Ctrl+C, then `docker compose down`
(add `-v` to delete the database).

## Data
| | |
|---|---|
| Source | [Trending YouTube Video Statistics](https://www.kaggle.com/datasets/datasnaek/youtube-new), Mitchell J., 2017-2018 |
| Licence | CC0: Public Domain (see the dataset page) |
| Used here | `data/youtube_trending.csv`: 200,000 rows, 11 columns, 30 MiB |
| How it was made | up to 20,000 random rows per country (seed 42), `scripts/create_dataset.py` |
| Download | the loader fetches it from this repository (Kaggle needs a login) and checks its SHA-256 |

Cleaning removes 1,348 rows with a broken `video_id` and 7,799 duplicates, leaving
190,853 daily records of 118,837 videos.

## Architecture
![Architecture](docs/architecture.png)

| Step | What happens | Code |
|---|---|---|
| Get | download and verify the CSV | `src/pipeline/extract.py` |
| Store | `COPY` to staging, clean, normalise, add keys | `src/pipeline/load.py`, `sql/schema/` |
| Process | six SQL queries | `src/pipeline/process.py`, `sql/queries/` |
| Show | CSV files and an HTML report | `src/pipeline/report.py` |
| Package | one image, three services, one command | `Dockerfile`, `docker-compose.yml` |
| Measure | time, memory, disk, growth | `src/pipeline/benchmark.py`, `measure/` |

**Database:** PostgreSQL, because every record has the same columns, the data splits
into related tables (categories, videos, daily statistics) and the questions need
joins, grouping, window functions and medians.
More in [docs/decisions.md](docs/decisions.md), including limitations.

## Results
| Question | Answer |
|---|---|
| Most unique Trending chart? | Russia: 95% of its videos trend in no other country (Great Britain: 56%) |
| Music and gaming? | Great Britain leads both: 27% music, 5.2% gaming (share of videos) |
| Most dramatic video (100k+ views)? | "Подарил Афоне DUCATI Panigale V4": 541 comments per 1,000 views |
| Longest on the chart? | *Jurassic World* trailer #2 and the Super Bowl halftime show: 37 days from first to last appearance |
| Days from publishing to trending? | median 1 day in eight countries, 2 in the US, 3 in Great Britain |
| Do shouty titles get more views? | Mixed: higher median in 7 of 10 countries, lower average in all 10 |

These describe a sample, so treat them as estimates.

## Measurements
Reproduce everything and rewrite this section. Needs Python 3.10+ on the host (standard
library only) and deletes this project's database volume:

```bash
python3 measure/run_all.py
```

<!-- measurements:start -->
Test machine. CPU: Apple M2, CPU cores: 8, RAM: 8 GiB, memory available to Docker: 3.8 GiB, OS: Darwin 25.3.0, Docker: 29.9.2.

Every benchmark value is the average of 3 runs.

### Growth with data size

| Measurement | 25% data | 50% data | 100% data |
| --- | --- | --- | --- |
| COPY into staging, s | 0.10 | 0.15 | 0.34 |
| Transform (clean + normalise), s | 0.38 | 0.76 | 1.89 |
| Keys and indexes, s | 0.08 | 0.14 | 0.24 |
| **Load total, s** | 0.55 | 1.06 | 2.47 |
| **Six queries, s** | 0.69 | 1.22 | 2.30 |
| Source CSV, MiB | 7.5 | 15.1 | 30.2 |
| Tables + indexes in the database, MiB | 12.8 | 23.8 | 43.3 |

### Time per query (seconds, with keys)

| Measurement | 25% data | 50% data | 100% data |
| --- | --- | --- | --- |
| 01_country_uniqueness | 0.023 | 0.043 | 0.156 |
| 02_music_gaming | 0.030 | 0.053 | 0.130 |
| 03_drama_score | 0.035 | 0.054 | 0.136 |
| 04_longest_trending | 0.043 | 0.085 | 0.162 |
| 05_time_to_trend | 0.044 | 0.092 | 0.147 |
| 06_shouty_titles | 0.515 | 0.897 | 1.564 |

### Optimisation experiments

| Query at 100% of the data | without keys, s | with keys, s |
| --- | --- | --- |
| Q1: subquery evaluated twice | 0.492 | 0.547 |
| Q1: window function (used) | 0.206 | 0.156 |
| Q6: one regex replacement per character | 6.851 | 6.877 |
| Q6: replacement of whole runs (used) | 1.609 | 1.564 |

### Full run, from `docker compose up` on an empty database (seconds)

| Step | average of runs |
| --- | --- |
| total (database start-up included) | 18.53 |
| loader: download and verify | 6.85 |
| loader: COPY | 0.33 |
| loader: transform | 2.01 |
| loader: keys and indexes | 0.27 |
| processor: six queries | 2.63 |

### Peak memory

| Container | peak, MiB | how measured |
| --- | --- | --- |
| loader | 41 | docker stats, 1 sample/s |
| loader (RSS) | 43 | process peak RSS |
| postgres | 120 | docker stats, 1 sample/s |
| postgres (during benchmark) | 200 | docker stats, 1 sample/s |
| processor | 24 | docker stats, 1 sample/s |
| processor (RSS) | 39 | process peak RSS |

Whole database on disk at 100%: 50.8 MiB (`pg_database_size`), source CSV: 30.2 MiB.

### What the numbers mean

- 4x the data took 4.5x the load time and 3.3x the query time.
- Disk space grew 3.4x; at 100% the tables with indexes take 1.44x the size of the CSV file.
- The window function makes Q1 3.5x faster; replacing whole runs makes Q6 4.4x faster.
<!-- measurements:end -->

Measurements of the first version, for comparison: [docs/baseline.md](docs/baseline.md).

## Development
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -rs      # the database test is skipped if PostgreSQL is not reachable
```

## Who did what
Individual project by Aidana. An AI assistant (Claude) was used to review and
refactor the code.

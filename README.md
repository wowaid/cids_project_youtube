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
*Not measured yet: run the command above.*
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

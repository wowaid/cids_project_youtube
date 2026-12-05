# Design decisions

## Layers
| Where | Responsibility |
|---|---|
| `src/pipeline/config.py` | every setting, read from environment variables once |
| `src/pipeline/db.py` | the only code that talks to PostgreSQL |
| `src/pipeline/extract.py` | download the file and verify its checksum |
| `src/pipeline/load.py` + `sql/schema/` | staging, cleaning, normalised tables, keys |
| `src/pipeline/process.py` + `sql/queries/` | the six analytical queries |
| `src/pipeline/report.py` | static HTML page |
| `src/pipeline/benchmark.py` | timings and sizes, reusing the same load and query code |
| `measure/` | runs on the laptop: needs the Docker CLI (full runs, memory) |

Dependencies point one way: steps use `db` and `config`; those two know nothing about
the steps. The list of queries exists once (`queries.py`).

## ELT: transform inside the database
The CSV is copied as text into `staging_videos`, then SQL casts, cleans and splits it.
- `COPY` streams the file, so the loader never holds the dataset in memory.
- Cleaning rules are readable SQL, and `load_audit` records what each one removed.
- Python does not need pandas in the containers; the only dependency is `psycopg`.

## Data model
`categories` 1--* `videos` 1--* `trending`. A video's title, channel and publication
time are stored once; daily statistics per country are rows of `trending` with the
primary key `(video_id, country, trending_date)`. The view `video_country` gives the
per-video, per-country summary used by several queries.

Why PostgreSQL and not MongoDB: every record has the same columns, the entities are
related, and the questions are joins, grouping, window functions and medians.

## Reliability
- The load is one transaction and can be repeated.
- Compose starts the loader after a healthcheck and the processor after the loader
  succeeded.
- The database port is not published, so it cannot clash with a local PostgreSQL.
- Tests: unit tests, plus a pipeline test on a seven-row dataset. GitHub Actions runs
  them and `docker compose up` on a clean machine.

## Performance
- Q1: a window function replaces a subquery that was evaluated twice.
- Q6: replacing runs of characters (`[^...]+`) instead of single characters, and no
  regular expression for counting exclamation marks.
- Keys are built after the bulk insert. The queries aggregate whole tables, so indexes
  are not expected to speed up all of them; the benchmark times each query with and
  without keys.

The slower versions are kept in `sql/experiments/` so the comparison can be repeated.

## Limitations
- The dataset is a random sample of 20,000 rows per country. A video can be missing
  from a country's sample, so uniqueness (Q1) is overestimated: by roughly 1 to 6
  percentage points compared with the full Kaggle files, with the same country order.
- The sample also affects first-seen dates (Q5) and time spans (Q4).
- 1,348 rows with a spreadsheet error instead of `video_id` are dropped.
- A video's category and title are taken from its latest observation.
- Upper-case detection (Q6) says little about Japanese and Korean titles.
- 25% and 50% samples are the first rows of an already shuffled file.
- Container memory sampled by `docker stats` can miss short peaks.

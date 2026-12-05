# Baseline: measurements of the first version

Measured on the author's laptop (Apple M2, 8 GB RAM) with the first version of the
pipeline (commit `06b769a`): `pandas.to_sql` into one untyped table, no keys, no
cleaning. Kept to compare with the current design (see the README).

| Data | Rows | Load, s | Six queries, s | Table, MB | Source CSV, MB |
|---|---:|---:|---:|---:|---:|
| 25% | 50,000 | 5.41 | 2.43 | 10.64 | 7.54 |
| 50% | 100,000 | 9.72 | 4.56 | 21.23 | 15.09 |
| 100% | 200,000 | 19.48 | 7.19 | 42.43 | 30.16 |

Peak memory: loader 268.5 MiB, postgres 127.6 MiB, processor 72.4 MiB.
Full run from `docker compose up`: 43.0 s (average of 3).

The two versions do not do identical work: the new load also cleans, normalises and
builds keys, and some queries now count per video instead of per row.

# Dagster's event log is 90% superseded events

Created 2026-12-23 · Found when `muffin-dagster-storage-large` fired · Status: **built and proven
(muffin-ingest#284, rolled 22:58); the first delete waits for the user's go-ahead**

## Why

The user decided on 2026-11-04 to accept the growth, chart it, alert at 20 GB, and build the prune when
the alert fires ([that note](2026-11-02-the-sec-lane-materialises-every-visited-filer.md)). It fires now.

Measured 2026-12-23 (`dagster` database, 19 GB; `event_logs` 17 GB, 10.7 M rows):

| Event | Rows | Newest per (asset, partition) | Superseded |
|---|---|---|---|
| `ASSET_MATERIALIZATION` | 4,202,088 | 405,364 | 3,796,724 (90.4%) |
| `ASSET_MATERIALIZATION_PLANNED` | 4,306,730 | 405,389 | 3,901,341 (90.6%) |

A materialization averages 3.9 KB of JSON and a planned event 0.8 KB, so the two are most of the table.

## What must survive

- **The newest materialization per (asset, partition).** `get_materialized_partitions` reads
  `event_logs` itself, so deleting it deletes partition status. An age cut did exactly that and was
  retired on 2026-09-20 (CLAUDE.md, "PRUNING DAGSTER'S EVENT LOG DELETES THE PARTITION GRID").
- **A recent window of everything.** Our sensors read forward from a storage id
  (`defs/sec/automation.py`, `defs/prices/derived.py`), and automation conditions compare a
  partition's newest event with its parents'.
- Every other event type and `asset_check_executions` (Grafana reads it).
- `asset_event_tags` rows go with their event.

## Built and proven, 2026-12-23

`dagster_event_log` (muffin-ingest, `defs/platform/event_log.py`): deletes a materialization or planned
event once a later one of the same partition replaced it and it is older than `keep_days` (14). "Newest"
is asked of Dagster's own reader. A launch by hand only counts; the daily schedule deletes and ships
STOPPED.

Run over a full copy of production's 8,508,729 asset events in a throwaway Postgres:

| | |
|---|---|
| Deleted at 14 days | 6,139,003 in 875 s (7 days: 7.19 M, 30 days: 3.87 M) |
| Assets whose state moved | **0 of 101** (405,340 partitions, both newest ids, 18,382 unfinished attempts, tags) |
| Orphaned tags | 0 |
| Second pass | 2 events, 76 s |
| `vacuum full event_logs` | 38 s with event bodies blanked; longer on production |

What it found on the way: looking for an asset's partitionless events read a partitioned asset's whole
history (93 s a pass over the state, before the change), so it is asked only of an asset with none.

**A safety copy exists:** `/mnt/data/dagster-db-copies/dagster-2026-12-23.dump` (`pg_dump -Fc`, 599 MB).
Delete it a week after the first delete.

## What to do

1. **Show the user the production count, then run the first delete**, outside 00:00-03:30.
2. Deleted rows free space for reuse, not on disk. `vacuum full event_logs` gives it back under an
   exclusive lock (Dagster waits for minutes); otherwise the file stops growing at ~19 GB and the
   alert's 20 GB line has to move.
3. Start `dagster_event_log_daily` in code, and rewrite the alert's text, which still says "build it".

## Done when

The database stops growing, the grid check holds after a scheduled run, and the alert is quiet.

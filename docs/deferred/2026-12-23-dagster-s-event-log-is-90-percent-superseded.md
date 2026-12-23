# Dagster's event log is 90% superseded events

Created 2026-12-23 · Found when `muffin-dagster-storage-large` fired · Status: **to build; the first
delete waits for the user's go-ahead on the measured count**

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

## What to do

1. Read Dagster 1.13.22's readers of older materializations and of planned events
   (`sql_event_log.py`), and choose the window.
2. Build it as SQL in small batches, with a dry-run mode that only counts, and a guard: the set of
   materialized partitions per asset is identical before and after.
3. Prove it on a copy: restore the nightly dump into a throwaway Postgres, prune, and compare
   `get_materialized_partitions` for every asset.
4. **Show the user the count, then run the first delete**, right after a backup and outside 00:00-03:30.
5. Deleted rows free space for reuse, not on disk. Giving it back needs `VACUUM FULL` (an exclusive
   lock on the event log, so with the daemon stopped) or accept a file that stops growing.
6. Schedule it, and keep the alert.

## Done when

The database stops growing, the grid check holds after a scheduled run, and the alert is quiet.

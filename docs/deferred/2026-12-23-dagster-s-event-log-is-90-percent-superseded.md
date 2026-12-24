# Dagster's event log is 90% superseded events

Created 2026-12-23 · Found when `muffin-dagster-storage-large` fired · Status: **built and proven
(muffin-ingest#284, rolled 22:58); first delete and compaction done 2026-12-24; closes once the
daily schedule has run (muffin-ingest#289) and the safety copy is deleted (2026-12-31)**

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

## Done on 2026-12-24 (the user's decision the day before: 14 days, and shrink the file)

After the 03:00 dump, which holds Dagster's database since 2026-12-23, and after the price night:

| Pass | Deleted | Seconds |
|---|---|---|
| `e339877d` | 3,439,820 | 1,111 |
| `c081baeb` | 1,915,471 | 1,093 |
| `452b273f` | 870,485 (`finished=True`) | 604 |

Then `vacuum full event_logs`: 6 min 9 s, 11:32 to 11:38 UTC, with Dagster's writes waiting. The database
went from 20.49 GB to 9.31 GB, the table from 18.43 GB to 7.25 GB. Compared before and after, by asset and event
type: 407,658 partitions with a materialization then, 407,661 now; no asset lost a partition and none
has an older newest event. Sensors and the SEC wave carried on; no run failed.

- Three launches died on the webserver's stale database connection (CLAUDE.md, 2026-10-26). Two of them
  left a run record that was never queued (`NOT_STARTED`), which was reported as canceled.
- What is left is 5.6 M events: 1.18 M materializations, 1.23 M planned events, and ~3.2 M of step and engine
  events nothing prunes. They average 0.6 KB, so they are the smaller half.

## What to do

1. Merge and roll muffin-ingest#289, which starts `dagster_event_log_daily` (04:40 UTC), and read its first
   scheduled run on 2026-12-25: `deleted` near one day's events (~200,000) and `finished=True`.
2. The alert's limit is 15 GB and its text says what to check (muffin-deployment#624).
3. Delete `/mnt/data/dagster-db-copies/` on 2026-12-31.
4. Prove a restore from the nightly dump
   ([note](2026-12-23-dagster-s-database-is-in-no-backup.md)).

## Done when

The database stays under the alert after a week of scheduled runs, and the safety copy is gone.

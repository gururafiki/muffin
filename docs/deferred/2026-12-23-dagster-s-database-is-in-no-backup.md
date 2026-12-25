# Dagster's own database is in no backup

Created 2026-12-23 · Found while building the event-log prune · Status: **CLOSED 2026-12-25: dumped
nightly since 2026-12-24, and a restore is proven**

## Why

`muffin-deployment/stack/muffin-db-backup.sh` dumps the cluster roles and the `postgres` database.
`dagster`, a separate database on the same server, has never been dumped. It holds:

- every partition's status (which filer, security or day has been collected): 405,364 partitions;
- the 13 dynamic grids (46,273 keys), sensor cursors and which schedules and sensors are on;
- run history and every counter the check-ins read.

Losing it loses no market data. Every lane would read as never collected, so the sensors would ask
every provider again: weeks of paced fetching for the SEC, EDINET, CNINFO, MOPS and price grids.
Stage 1 lanes that read their raw files first would skip some of that.

It was too large to dump nightly: 19 GB, 90% of it superseded events
([the prune](2026-12-23-dagster-s-event-log-is-90-percent-superseded.md)).

## Measured, 2026-12-23

- `pg_dump -Fc -Z zstd:3` of the whole database: **599 MB in 2 min 40 s**, before any prune. After it,
  roughly a third of that.
- **The bucket holds 60 GB**: 33 nightly dumps of ~2 GB. OCI's free allowance is 20 GB, so ~40 GB is
  billed (~$1 a month at $0.0255 a GB). 30 more dumps of 200 MB add ~6 GB; 7 add ~1.4 GB.

## Done

The nightly script dumps `dagster` as its own object (muffin-deployment#622). The first, taken before the
prune, is `dagster/dagster-2026-12-24T03-00-01Z.dump`: 573 MB, uploaded 03:09:37 UTC.

## Proven, 2026-12-25

The night's dump (`dagster-2026-12-25T03-00-01Z.dump`, 337 MB) was downloaded from the bucket and restored
into a throwaway `postgres:17-alpine` on the node: `pg_restore` exit 0, 7,856 MB, in 10 min 36 s at low
priority. Counted the same way on both sides, **421 of 422 lines are identical**: every asset's
materializations by partition (409,790 partitions over 107 assets), the grids (46,796 keys), finished
runs (49,434), asset keys, instigators and checks. The one that differs is a check that finished
after the snapshot (27 evaluations against 26).

Restored with `-O -x` (no owners, no grants), since the throwaway server has none of the roles. A real
restore uses the command in `muffin-db-backup.sh`, with the Dagster services stopped.

## What was to do

Prove a restore, from 2026-12-25 on, when the dump holds the pruned 9 GB: download it from the bucket on the
node, `pg_restore` it into a throwaway Postgres (`docker rm -fv` afterwards), and compare partition counts
by asset with production's (`select asset_key, dagster_event_type, count(distinct partition), max(id)`).

## Done when

One nightly dump has been restored from the bucket and its counts match.

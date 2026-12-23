# Dagster's own database is in no backup

Created 2026-12-23 · Found while building the event-log prune · Status: **open**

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

## What to do

1. After the first prune, add `dagster` to the nightly script as its own object, kept 7 days: it is
   operational state, and an old copy of it is worth little.
2. Prove a restore: load a dump into a throwaway Postgres and read partition counts through Dagster.

## Done when

A nightly or weekly dump of `dagster` lands in the bucket, and one has been restored.

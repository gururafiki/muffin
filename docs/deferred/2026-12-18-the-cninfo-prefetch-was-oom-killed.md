# The CNINFO prefetch was OOM-killed beside SEC pass 5

**Why.** On 2026-12-14 between 19:49 and 20:13 UTC, the code location's memory cgroup (2.5 GB)
killed six Python processes holding 0.8–1.5 GB of anonymous memory each (`journalctl -k`, "Memory
cgroup out of memory"). Two backfills were running:
- `krimwdjf`, the CNINFO stage-1 prefetch for parser version 25: 3 of its 88 runs failed;
- `uhtdqtyv`, SEC history pass 5: 7 of its 78 runs failed.

All ten failed with `ChildProcessCrashException`. The first, `ecacdf68`, died in
`raw_cninfo_filings`. None has been killed since `krimwdjf` ended at 20:25.

A CNINFO stage-1 run holds up to 300 MB of new PDFs (its byte budget) and merges them into each
filer's partition file. Whether that merge holds the whole stored file as well, which is what the
1.5 GB suggests, is **unconfirmed**. Three such runs at once exceed the cgroup.

**Context.** The SEC raw merge's row-group fix (muffin-ingest#177, "a row group is the unit Parquet
decodes"), and `max_concurrent_runs: 3` in `stack/dagster/dagster.yaml`.

**What to do.**
1. Re-execute the 10 failed runs, one backfill at a time, and watch `journalctl -k` while they run.
2. Measure one CNINFO stage-1 run's peak RSS on a filer whose stored file is large, as was done for
   SEC.
3. If the merge reads the whole file, fix it as SEC's was. If it does not, lower the run's byte
   budget, or keep the prefetch's pool from running beside another heavy lane.

**Done when** a CNINFO prefetch backfill runs beside another lane's backfill with no OOM kill.

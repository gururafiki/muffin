# The CNINFO prefetch was OOM-killed beside SEC pass 5

Status: **done 2026-12-19** (see the end).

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

## Read 2026-12-18

- **The merge does not read the whole file.** The I/O manager copies the stored file one row group
  at a time (`_merge_by_group`, muffin-ingest#177). Its one exception is a file written before
  the asset named `row_group_rows`: that file is a single group, so its first merge decodes it
  whole.
- **No such file is left.** All 2,177 CNINFO files, 1,867 DART, 3,080 EDINET and 864 ESEF hold
  one row per group (metadata read 2026-12-18). Only NSE's are single-group, and they are all under
  1 MB. The prefetch of 12-14 was the pass that rewrote every CNINFO file at version 25, so its
  first merges are the likeliest source of the 1.5 GB processes. That is **unconfirmed**: nothing
  recorded which files those runs were merging.
- **What a run still holds** is what it fetched, up to its byte budget (CNINFO 300 MB, SEC
  400 MB): as Python bytes, then as an Arrow table. Two such runs plus the code server can still
  approach the 2.5 GB cgroup, so step 1 stands: re-execute the three CNINFO runs and watch
  `journalctl -k`.

## Done (2026-12-19)

The three killed CNINFO runs were re-executed (`a5b570ad`, `fd4542ea`, `096441c6`, 10:54-11:00 UTC)
while the MOPS drain's first stage-1 run (`f339dcbe`, from 10:43) was fetching beside them. All
three succeeded: 0, 31 and 36 reports answered (0, 32.8 and 93.9 MB), none unasked. `journalctl -k`
recorded no OOM kill. SEC pass 5's seven killed runs were re-executed on 12-18 and also succeeded.

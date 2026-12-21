# Every SEC filing is read again

Created 2026-12-06 · Step 3 of [every segment figure is kept](../specs/2026-12-06-every-segment-figure-is-kept.md) · Status: **raw re-reads done 2026-12-07; SEC history pass 1 done, pass 2 (`tplreptm`) launched 2026-12-12; DART and NSE draining by their floors**

## Why

muffin-ingest#237 keeps every dimensioned figure of a segment metric (the user's rule, 2026-12-06), and
muffin-deployment#581 adds the 14 filer axes and the bank GrossProfit row. A filing gains them only
when it is read again, so #581 moved SEC's parser from 20 to 21: every SEC accounts filing is due.

Decided (the user, 2026-12-06): **raw now, history paced.**
- Raw holds 44,837 SEC instances. They are re-read at once, with no request.
- The rest of SEC's history, ~190,000 filings read by the edge or before raw kept instances, is
  fetched again as a low-priority backfill: ~380,000 requests and ~25 GB of raw.

## What to do

1. **The raw re-read.** A backfill of `raw_sec_instance` + `sec_segment` over `grid:sec_filer` with
   `raw_sec_instance.budget_bytes=0`. Stage 1 asks nothing: the first filing it does not hold already
   spends the budget. Stage 2 reads every held filing that is due. Priority −1, so scheduled runs go
   first. About 75 runs of 50 filers.
2. **The history, in passes.** The same backfill with the default budget (400 MB a run, ~235
   instances at the 1.7 MB median), still at priority −1 on the `sec` pool. One pass over the grid
   fetches ~17,000 filings, so ~11 passes, about two weeks of pool time. Launch the next pass when
   the last one ends. Read each pass's counters: `instance_answered` plus the refusals should sum to
   `named`.
3. **Below 2,000 due, stop launching.** `sec_instances_due` then drains the rest itself, since it
   serves every due filer once the queue is under `MAX_DUE_PER_TICK`. Above that, it asks only
   filers with a filing from the last 14 days, so the daily filings are never held up.

## Watch while it drains

- **Disk:** `/mnt/data` had 89 GB free on 2026-12-06. The drain adds ~25 GB of raw.
- **Table size:** in the gate, the held SEC documents stored 1,745,057 rows where they had stored
  1,095,814 (+59%). Across SEC's whole history that is roughly another 2–3 million rows on a 2.76 M
  row, 1.2 GB table.
- **`refresh_segment_spine` and `muffin-coverage`** read that table and sit near their pg_cron
  bounds (`market.cron_job_headroom()`). Re-measure after each pass.
- **DART grows the most.** Its 11,430 held reports went from 34,378 rows to 478,173. Korean reports
  state each segment metric twice, for the consolidated group and for the parent alone, on
  `ConsolidatedAndSeparateFinancialStatementsAxis`, and both are kept. DART's re-read waits on the
  decision below.

## Decided the same evening (the user, 2026-12-06)

- **DART and NSE histories are fetched again too.** Raw holds 11,432 of DART's 18,752 reports and
  only 14 of NSE's 6,504 instances: the edge function read nearly all of India. Both parsers go to
  21, so their monthly floor visits re-read what raw holds and fetch the rest. DART: ~6,900 reports,
  ~1.3 GB (the drain measured ~2,000 a day). NSE: ~6,490 instances at 1 s a request.
- **SEC's instance lane takes CNINFO's rule for a document's 5xx** (decided for CNINFO on 12-04,
  [note](2026-12-04-a-pdf-cninfo-no-longer-serves-stops-its-run.md)). Since the bump, each of the
  first three runs stopped at its first 504, after 22 to 113 fetches. Two of the three documents
  answered when asked again. Flowserve's `index.json` for 0000030625-20-000100 gets SEC's own 504
  from its Akamai edge every time, so its chunk would stop there on every visit. Now:
  - stage 1 keeps going past one document's 5xx and stops after three server errors in a row;
  - any 403 or 429 still stops the run;
  - a filing that answered 5xx on three separate days is stamped unreachable.

## Also found the same evening

- **The first sensor wave after the bump held `sql` at priority 0**: 58 runs created at 20:30,
  tying with `nightly_prices` in creation order. The queued runs were moved to −1 by hand, and
  muffin-ingest#240 (rolled 20:46) makes every above-the-bound wave carry `FLOOR_LANE`.

## Check-in 2026-12-07

- **The price night was not held up:** `nightly_prices` ran 00:00–02:28, 148 min against 143–150
  the four nights before. `daily_indices` started 00:06 and `daily_fx` 00:07.
- **The raw re-reads finished, with no failed read and no request:**
  - SEC (`qvxhjpev`): 78 runs, 23:41–03:23. It read 10,397 filings; 98,477 remain due and are not
    in raw.
  - DART (`xwcbjupv`): 148 runs, 03:23–06:00. It read 11,430 reports (789 have no instance, 2 are
    too large); 6,220 are not held. The 08:12 DART floor began fetching them.
- **The first sensor wave** ran 55 of its 57 runs; the two failures are the runs the rolls
  interrupted.
- **#241 holds:** across 121 SEC runs since 21:19 it fetched 6,958 instances (17.1 GB as
  downloaded) and went past 20 server errors, with 0 refusals and 1 transport failure. Nothing is
  unreachable yet, since that takes three separate days.
- **The sensor now skips, as designed:** 98,477 filings of 2,819 filers are due and none was filed
  in the last 14 days.
- **Size and headroom:**
  - `security_segment` is 3,578,740 rows (400,073 qualified) and 1,647 MB, from 2.76 M and 1.2 GB.
  - SEC raw is 6.5 GB on disk, and `/mnt/data` has 86 GB free.
  - `muffin-coverage` took 105 s of its 300 s bound, from 78 s; the segment spine takes 62–87 s of
    600.
- **History pass 1** is `oqsiebnu`: the whole grid at priority −1, default budget. A sensor-wave
  run fetched ~238 instances in ~3.5 min, so a pass is ~75 runs, ~4–5 h of `sec` pool time and
  ~18,000 filings. About 6 passes remain. Measure raw growth after this one before planning the
  rest.
- **Pass 1 waits its turn.** At 12:07 its 78 runs were queued at −1 behind:
  - the SEC wave (29 runs of ~68 s);
  - the DART floor (34 runs of ~282 s, created 08:05 at −1, so ahead in creation order);
  - NSE (17 of ~26 s) and ESEF (39 of ~24 s).

  It should start around 16:00 UTC. Every lane holds `sql` for the whole run, so the lanes take
  turns rather than share the pool. The 00:00 price night outranks it (0 against −1).

## Check-in 2026-12-12

- **Pass 1 (`oqsiebnu`) ran 2026-12-07 16:20–19:25**, 78 of 78 runs SUCCESS. Its counters sum to
  `named`: 11,257 instances answered, 24 server errors, 6 absent, 87,190 left unasked (98,477).
  - It downloaded 28.3 GB, stored as 7.7 GB of raw on disk.
  - Stage 2 read the 11,257, with 205,973 placed rows and 197,870 unplaced, 0 failed.
  - 19 instances were found under a predecessor's CIK (#194).
- **Nothing launched pass 2 for four and a half days.** The plan was "launch the next pass when the
  last one ends", and the session meant to do it sat idle from 12-07 to 12-12. Pass 2 is
  `tplreptm`, launched 2026-12-12 11:11 at −1. At ~11,000 instances a pass, about eight passes
  remain. Each check-in launches the next pass, and the dated `todos.md` line records which one.
- **Behind the parser** (every SEC accounts filing, not only those holding an instance): 173,240 of
  239,079.
- **Size and headroom:**
  - `security_segment` is 3,655,261 rows and 1,762 MB;
  - `/mnt/data` has 81 GB free;
  - `muffin-coverage` took 98 s of its 300 s bound;
  - the segment spine took 140 s of 600, up from 62–87 s.

## Check-in 2026-12-12, evening

- **Pass 2 (`tplreptm`, 11:11–~16:40)**, 78 of 78 SUCCESS: 9,410 instances answered, 32 server
  errors, 6 absent, 2 transport faults, 77,764 left unasked (87,214 named; the counters sum).
- **Pass 3 (`rutrpamj`, 16:41–22:02)**, 78 of 78 SUCCESS: 8,823 answered, 7 server errors, 1
  absent, 2 too large, 7 found under a predecessor's CIK, 68,965 left (77,798 named).
- A run's metadata is repeated on each of the 50 partitions it covers, so summing the
  materializations gives fifty times the counts. Divide by the partitions a run covers, or read one
  materialization a run.
- Raw on disk: `raw_sec_instance` is 10 GB after three passes and the raw re-read, so the remaining
  ~8 passes add ~20-25 GB, not the 60 GB a per-pass download figure suggests.
- **Pass 4 is `nqgvzoyu`**, launched 22:03 at −1.
- **2026-12-13 06:02:** pass 4 had 76 of 78 runs done. Its last two are re-executions of runs the
  rolls failed; created later, they queue behind the ESEF re-read `hhtdpnvy` at the same priority.
  Pass 5 (`uhtdqtyv`) was launched then, so no check-in has to start it, and it queues behind them.
  A backfill queue is creation order within a priority, so the passes still run in sequence.

- **Pass 5 (`uhtdqtyv`)**, 78 of 78 SUCCESS once the seven runs killed by the OOM of 12-14 were
  re-executed: 6,163 instances answered, 24 server errors, 2 absent, 56 already held, 37,014 left
  unasked (43,259 named; the counters sum). About six passes remain at ~6,000 a pass.
- **Pass 6 is `xbpjquiv`**, launched 2026-12-19 11:18 at −2, so the floors and EDINET waves (−1)
  run first. 78 of 78 SUCCESS by ~16:30: 6,256 answered, 4 absent, 23 server errors, 21,915 left
  unasked (28,198 named; the counters sum). About four passes remain.
- **Pass 7 is `wazqnfkw`**, launched 2026-12-19 16:37 at −2. The first two launches failed on the
  webserver's stale connection and created nothing (checked in `bulk_actions` before each retry).
  It ran 16:37–21:44: 4,268 answered, 17,411 left; its one roll-killed run re-executed.
- **Pass 8 (`pynxbdfz`, 12-19 21:44–12-20 03:12)**, 78 of 78 SUCCESS: 3,525 answered, 13,891 left.
- **Pass 9 (`bcpuhhqa`, 12-20 06:31–~18:00)**, 78 of 78 SUCCESS: 13,895 named = 2,856 answered +
  11,034 unasked + 3 server errors + 1 transport + 1 absent (the counters sum). Stage 2 read 2,856,
  placed 59,726 facts, stamped 2,923, retracted 34. The answered count falls each pass because the
  newest filings were read first: what is left is older and larger per filer (8.8 GB this pass).
- **Pass 10 (`vjxdnicf`, 12-20 18:12–~21:00)**, 77 of 78 SUCCESS: 10,296 named = 2,132 answered +
  8,164 unasked. Stage 2 read 2,132, placed 31,915, stamped 2,133, retracted 30. One run
  (`874837d1`) was OOM-killed in its write (1.63 GB RSS for a 400 MB byte budget) while Taiwan's
  pass-2 stage 1 held its own 300 MB in the same 2.5 GB container; re-executed as `1d22aada`.
- **Pass 11 waits for the reader-gap roll** (8,932 filings still at v20), so the targeted re-queue
  of the concentration-qualifier fix covers every filing the old reader read.

## Done when

`sec_segments.due_by_filer` returns no filing behind version 21, and the reconcile guard is green
on SEC's sample.

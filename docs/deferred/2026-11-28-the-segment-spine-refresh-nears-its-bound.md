# The segment-spine refresh nears its bound

Created 2026-11-28 · Found reading `market.cron_job_headroom()` · Status: **bound raised to 600 s,
deployed 2026-11-29 02:45 UTC** (muffin-deployment#568, decided by the user the same day); redesign
only if the 7-day peak keeps climbing after Japan

## Why

`muffin-segment-spine` refreshes `market.security_segment_spine` from pg_cron with a 300 s bound.
Its slowest run in the 24 hours to 2026-11-28 23:15 UTC took **190.1 s**. The cron-headroom alert
fires at two-thirds of the bound (200 s). Japan's ten-year read is about to add EDINET's segment
rows, and the refresh cost grows with the table. When the refresh times out, the spine freezes, and
`derive_segment_classification`, the coverage segment facets and the Business lines dashboard
all read a stale snapshot (CLAUDE.md, 2026-10-03: ten days frozen). Each run still reports
success.

**Seven days to 2026-11-29 (`cron.job_run_details`):**
- the spine **timed out once**, 11-23 21:16 (300.0 s), and ran over the 200 s alert line on 11-23
  (242 s), 11-26 (209 s) and 11-27 (223 s, during the CNINFO and EDINET loads);
- `muffin-coverage` failed 3 of 14 runs at 300 s, all on 11-22..24, before muffin-deployment#541's
  autovacuum thresholds; since then under 200 s (94.8 s at most in the 24 hours to 11-28 23:15);
- `muffin-universe` peaked at 256.5 s (11-24).

So the spine is over its alert line now, before Japan's read lands.

## Context

- Same day: `muffin-coverage` 94.8 s, `muffin-universe` 79.5 s, `muffin-quality` 28.6 s,
  `muffin-facets` 10.4 s, all against 300 s.
- The spine is `select *` over `security_segment_current`, whose cost is intrinsic
  (`security_segment_latest` dense-ranks the whole table; CLAUDE.md, 2026-09-08).
- The bound is ours: a pg_cron job has no PostgREST ceiling.

## What to do

1. After the `edinet_segment` backfill
   ([the Japan note](2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md)), read
   `cron_job_headroom()` and `cron.job_run_details` for the spine over a day.
2. If the slowest run passes 200 s, choose between two options with the user:
   - **raise the bound** (for example to 600 s). It is cheap, and `refresh … concurrently` does not
     block readers, but it leaves the cost growing;
   - **make the refresh cheaper.** Consolidate the dense-rank into an incremental table written by
     the lanes, or partition the spine by regulator. That means a migration and serving views on
     the new object.
3. Whichever is chosen, keep the headroom alert. A number walking toward a hard limit needs an
   alert, or the limit has to go.

## Decided (the user, 2026-11-29)

Raise it to 600 s now, keep the alert (it moves to 400 s with the bound), and redesign only if
the seven-day peak keeps climbing after Japan's read. Built as muffin-deployment#568.

## Watched, 2026-12-23

The alert fired again: one run took 458 s at 12:16, over its 400 s line (the next longest, 331 s
at 17:16, was under it). No timeout at 600 s. The median over
three days is 116 s, and every run over 220 s since 12-19 fell in an hour when a drain or a reader gate
loaded the node, so the cost is contention, not growth. Left at 600 s under the 2026-11-29 decision.

## The cost was the view's shape, 2026-12-25

The seven-day peak is not climbing (482 s in the week to 12-18, 458 s since), but the median nearly
doubled in three weeks, 82 s to 155 s, so 12-23's "contention, not growth" was half the answer. Profiled
on production, 149.7 s for the whole read:
- **115 s in three lookups per served row** (assets, long-lived assets, goodwill), 217,000 of them;
- 27 s ranking the table by filing twice.

muffin-deployment#631 reads the table once: **26.7 s, and the same 72,355 rows** (none gone, none added).
It is a change to the view alone, not the redesign (an incremental table) that stays on hold.
`muffin-universe` had the same trouble: 68-93 s of its ~130 were one `count(distinct …)` over every
segment row, now asked by key.

## Done when

The spine's slowest daily run sits under two-thirds of its bound with Japan loaded, or the bound or
the design has changed by decision.

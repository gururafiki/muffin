# Europe's lane after it was enabled

Created 2026-11-28 · Planned in [the Phase 6c spec](../specs/2026-11-26-more-segment-sources.md),
step 7 · Status: **open** (first scheduled tick on 2026-11-29)

## Why

`esef` was enabled on 2026-11-28 at 23:01 UTC (muffin-deployment#564, 10 coverage countries), and
its registry and floor schedules went RUNNING at 23:06 (muffin-ingest#216). Nothing scheduled has
run yet. A lane is proven by its first scheduled runs, not by its backfills.

## Context

- Reader version 5 (muffin-ingest#218, muffin-deployment#566), re-read by `ugbscsac`: 172 runs, 0
  failed, 3,895 filings stamped.
- After the re-read:
  - identical-axis pairs went from 9 to 5. The 5 left are OVHcloud's (its product lines are its
    segments, so legitimate) and Halma's 2022 one-member zero split;
  - no geography split of 1,068 since FY2022 is a list of divisions. 18 single-member fragments
    remain (`US`, `UAE`, `Other`), each the part of a split an older filing kept;
  - 529 securities hold an ESEF split, 518 of them for FY2023 or later.
- **Yield, 2026-11-29:** large equities (over $2 bn) with no revenue split for FY2023+ went from
  2,846 ($46.0 T, after China) to **2,501 ($37.37 T)** of 5,815. In the ten ESEF countries, 226 of
  609 have none ($3.68 T).
- **Re-filed reports, measured 2026-11-28:** no filer holds two reports for one period
  (`security_filing`, `xbrl-org`), so the dedupe the spec planned has nothing to do yet.
- The reader's open misses are in
  [what Europe's reader cannot read yet](2026-11-28-what-europe-s-segment-note-reader-cannot-read-yet.md).

## What to do

1. **2026-11-29 09:15 UTC, the first `esef_filers_floor` tick** (dry run: 24 runs). Each run's
   counters should show no list fetched (every list is from 2026-11-28, younger than
   `LIST_MAX_AGE_DAYS`) and no report fetched unless one is new. A fetch here means the age check
   is not working.
2. **2026-11-30 07:55 UTC, the first `esef_registry` tick** (Monday). Read what it adds and drops.
3. Render Novo Nordisk's (DK, positioned page) and Lagercrantz's (SE) stock pages against live
   data. Check that Novo's regions and segments both show, and that Lagercrantz shows divisions as
   segments only.
4. Delete or demote Halma's 2022 zero split if a later read does not retract it.
5. Re-measure the yield after Japan is read, and record both rows.

## Done when

Both schedules have run once with counters as expected, the two pages render correctly, and the
yield is recorded after Japan.

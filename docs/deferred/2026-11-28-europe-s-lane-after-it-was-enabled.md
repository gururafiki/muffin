# Europe's lane after it was enabled

Created 2026-11-28 · Planned in [the Phase 6c spec](../specs/2026-11-26-more-segment-sources.md),
step 7 · Status: **closed 2026-12-06**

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

## Checked 2026-12-06

1. **The floor fetches only what is new.** It has run every day since 11-29: 24-30 runs a day,
   all SUCCESS. On 11-29 every one of its 600 filers' lists was fresh, and nothing was fetched. On
   11-30 it fetched 5 lists and their 64 reports; all 5 were filers never listed before, added by
   that morning's registry. It has fetched nothing since. **Do not sum a run's counters over its
   materializations**: Dagster attaches a run's metadata to every partition it materialized, so a
   first sum read 19 lists fetched on 11-30 where raw holds 5.
2. **The registry's first run** (11-30 07:55): 984 securities, 910 mapped to 863 filers, 74 the
   SEC's, 7 rows changed, 0 released.
3. **Rendered against live data** (local export of muffin-ui `c4efe3e`, `/supabase` proxied):
   - Lagercrantz shows its five divisions for FY2025 as segments only, with no geography.
   - Novo Nordisk is served its SEC 20-F split, not ESEF's, because the registry skips SEC
     filers. It shows its two segments with margins and its regions on a second tab.
   - The only console errors are the harness's unproxied `/api/threads/search`.
   - **Lagercrantz's FY2026 report places nothing.** Its note is a `div` layout positioned by CSS
     classes, so the page pairs FY2025's divisions with FY2026 financials. This is recorded in
     [the reader note](2026-11-28-what-europe-s-segment-note-reader-cannot-read-yet.md).
4. **Halma's 2022 zero split is gone.** Halma holds no ESEF segment row before 2023.
5. **The yield after Japan** was recorded on 2026-12-04 in `todos.md`: 2,185 of 5,935 large
   equities ($36.35 T) with no FY2023+ split.

## Done when

Both schedules have run once with counters as expected, the two pages render correctly, and the
yield is recorded after Japan.

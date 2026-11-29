# Japan's history loads, then EDINET is enabled

Created 2026-11-28 · Planned in [the Phase 6c spec](../specs/2026-11-26-more-segment-sources.md),
step 5 · Status: **open, draining** (the archive backfill `ntiipgwg`)

## Why

The user decided on 2026-11-27 to load EDINET's full ten years before enabling it. Discovery is
done: day backfill `okspcmdd` filed 21,348 annual reports for 2,339 securities (2016-11-28 to
2026-11-26). The archives are still downloading. Until they are read, Japan has no split for 462
of its 473 large equities ($5.74 T, measured 2026-11-29).

## Context

- Lane: `raw_edinet_filings` (pool `edinet`) → `edinet_segment` (`sql`), grid `edinet_filer`
  (2,349 keys), parser version 2 (`連結合計`, rounding-bounded match: muffin-ingest#211,
  muffin-deployment#555).
- Archive backfill `ntiipgwg`, launched 2026-11-27 20:00 UTC: `raw_edinet_filings` alone over the
  grid, priority −1, ~240 runs of ~9 minutes. At 2026-11-28 22:04 UTC: 172 SUCCESS, 62 queued,
  6 FAILURE. Every failure was a run killed by a roll and re-executed. Raw holds 13 GB on a disk
  at 65% (63 GB free). At 2026-11-29 01:20 UTC: 195 SUCCESS, 39 queued, 1 started, 7 FAILURE
  (the newest, `8bf9223a`, ended at 23:06 on 11-28 with no message: a deploy or roll). So step 1
  counts the materialised `raw_edinet_filings` partitions against the grid rather than trusting
  which failures were re-executed.
- **Archives complete 2026-11-29 ~04:50 UTC:** `ntiipgwg` ended COMPLETED_SUCCESS (235 runs, 8
  killed and re-executed), and `raw_edinet_filings` holds **2,349 of 2,349** grid partitions.
  **Step 2 launched 04:55 UTC: `edinet_segment` backfill `rqnemqlt`** over the grid, priority −1,
  max runtime 1800 (CNINFO pass 12's queued runs moved to −2 so it goes first).
- `new_edinet_filers` and the registry are running; `edinet_daily`, `edinet_code_list` and
  `edinet_reports_due` are not, and `market.disclosure_source.enabled` is false for `edinet`.
- Europe's version 4 and 5 defects passed every gate, and were found only by reading served
  rows (CLAUDE.md, "A gate that counts 'places a split'…"). Run the same signature queries here.

## What to do

1. When `ntiipgwg` completes, re-execute any run a roll killed, and count runs against the grid.
2. Backfill `edinet_segment` over `grid:edinet_filer` (no provider request), priority −1,
   max-runtime 1800. Sum its counters (`read`, `no_note`, `no_anchor`, `no_kind`, `placed`) and
   read disk.
3. Signature queries over the result:
   - identical members on two axes from one filing;
   - a geography split with not one known place;
   - a business split whose members are mostly places;
   - splits over coverage (sum above `reconciled_to`).
   Read the rows each returns, never only the count.
4. Time `muffin-segment-spine` after the read
   ([the spine note](2026-11-28-the-segment-spine-refresh-nears-its-bound.md)).
5. Parity against Sony, MUFG and Honda's SEC 20-F splits, read in a gate (decision 2 excludes them
   from production), member by member.
6. One ingest PR declaring `edinet_daily`, `edinet_code_list` and `edinet_reports_due` RUNNING,
   after a dry run of each; one deployment PR setting `enabled` and the `JP` coverage row.
7. Render Toyota's stock page against live data.
8. Measure the yield again (large equities with no FY2023+ split), Japan's row first.

Known issues to carry into the read:
- Tokio Marine's four business lines sit on the revenue split's axis with depreciation only,
  so two member sets share one axis.
- MUFG's split is 業務粗利益, a bank's total income, never revenue
  ([the bank note](2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).
- Amendments (docType 130) are not read. Measure how many restate the segment note before
  deciding whether to read them.
- Members need curation before they classify industries
  ([the curation note](2026-11-26-the-new-segment-namespaces-need-curation.md)).

## Done when

`edinet` is enabled with its three schedules RUNNING, `every_edinet_filing_was_read` reports
nothing behind the parser, the signature queries return nothing unexplained, parity is recorded,
and the yield is measured.

# Japan's history loads, then EDINET is enabled

Created 2026-11-28 · Planned in [the Phase 6c spec](../specs/2026-11-26-more-segment-sources.md),
step 5 · Status: **enabled 2026-11-29; the version-5 read `dnrfpybs` is draining**, then steps 3, 4,
7 and 8 are re-run on its result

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
- **Step 2's first 27 runs (2,687 reports, version 2)**: `read` 2,687, `no_note` 42, `no_segments`
  361, `placed` 83,043 rows. Tables: 20,318, of which 8,738 read, 8,652 skipped by kind, 2,207 no
  anchor, 705 no unit, 16 no kind. **`rqnemqlt` was cancelled at 05:40 UTC** (41 SUCCESS, 3 roll
  failures re-executed) because the parity below makes every report due again at version 3.
- **Parity (step 5), 2026-11-29**, 30 reports of Sony, Honda and MUFG read with production's
  reader against their 20-F splits (`/tmp/claude-parity` on the node):
  - **Regions match member by member.** Sony FY2022 and FY2026 equal SEC's geography to the yen.
    Sony FY2023-25 differ only in 日本, by exactly the financial-services revenue the newer 20-F
    restated out as discontinued (FY2023: ¥2,692 bn against ¥2,127 bn, a ¥565 bn gap equal to the
    targets' gap). That is a restatement, not a reader defect.
  - **Honda's and Sony's business segments and products were never read**, as `no_kind`: the
    heading rules knew only JGAAP's 報告セグメント and 製品及びサービス. Honda heads 「(1) 事業の
    種類別セグメント情報」 and 「(2) 製品およびサービスに関する情報」 (hiragana); Sony 「ビジネス
    セグメント情報」 and 「セグメント別損益」. With wider headings Honda's FY2025 products match its
    20-F to the billion (四輪車 ¥15,819 bn, 二輪 ¥3,627 bn, 金融 ¥1,858 bn, パワー ¥285 bn,
    その他 ¥100 bn). Most large Japanese companies report under IFRS.
  - **Two region tables for one year were stored as one split.** Honda FY2019-23 states revenue by
    the customer's region and again by its subsidiaries'; both reconcile, and on one axis they
    summed to 1.85× the company. The first table now keeps the year, as Europe's reader did.
  - **Sony's row-wise segment tables still place nothing** (`no_anchor`): the 項目 | 2023年度 |
    2024年度 layout with nested 外部顧客/セグメント間 rows. Sony is excluded by decision 2; whether
    any production filer shares the layout is for the gate to say.
  - **Older IFRS and US GAAP reports have no segment block** (Honda before FY2019, Sony before
    FY2022): the notes are one `NotesToConsolidatedFinancialStatements(IFRS|USGAAP)TextBlock`.
    In production that is `no_note` 42 of 2,687 reports (1.6%), all history.
- **Signature queries on the first 2,687 reports**: no split over its target within a filing, and
  14 served groups over it, all explained by a total read as a member at partition 2 (not served):
  「連結財務諸表 計上額 (注)3,4」 kept 「,4」 after the footnote was stripped (Toyo Suisan,
  Tokushu Tokai), and 「合計額」 (Nippon Beet) and 「報告セグメント合計」 (Coca-Cola Bottlers Japan)
  were not total spellings. Zenrin's year-paired reconciliation table fused 「前連結会計年度」 into a
  member name (「その他前連結会計年度」).
- **Version 3 is live (2026-11-29 10:29 UTC)**: muffin-ingest#221 (footnote lists; the first table
  keeps a split; a fiscal-year column is no member; a figure of zero anchors nothing; a line of nil
  members states no split), rolled 10:15, and muffin-deployment#571 (the headings `事業の種類別`,
  `事業別`, `および`; totals `合計額`, `報告セグメント合計`; parser version 3), deployed 10:29.
  - **The gate over every held report** (21,286, production's reader and rules against v3): no
    split that reconciled is lost; over-covered revenue splits 413 (in 341 reports) → 4, the four
    identical in both readings (an older dating or anchor; Tocalo FY2025's segment table dated a
    year early, E34238's target of ¥9 m); revenue splits 48,427 → 48,642, with 296 new reconciling
    splits and 409 that reconcile now and did not. Tokio Marine's 損害保険/生命保険 table and Japan
    Lifeline's products moved to the product axis, which settles the Tokio Marine issue below.
  - **Each heading alternative is load-bearing**, measured over the 1,134 reports the rules touch:
    `事業別` 7 (Kubota), `事業の種類別` 2 (SUBARU, Ricoh), `および` 60 (Daicel, Nichiban). Sony's
    `ビジネスセグメント`/`セグメント別` and a `製品・サービス` form changed none and were left out.
  - **Read at version 3: backfill `bemqbadx`** over `grid:edinet_filer`, stage 2 only, priority −1,
    launched 10:29 UTC, 235 of 235 runs SUCCESS.
- **The signature queries over the version-3 read found business lines on the geography axis**
  for three served companies (Nissan, Dainichiseika, Nagase): a table under no heading of its own
  took the kind of the table before it. Version 4 refuses a geography table with not one place in
  any reading (Europe's rule, now wherever the vocabulary holds `member` rules), and skips Nagase's
  `構成比` share column. Re-kinding a table by its members stays Europe-only, so a company whose
  reportable segments are regions keeps them on `報告セグメント`.
  - **Gate** (21,286 reports, version 3 against 4): 29 reports change, none loses a split it had
    reconciled. Every change removes a business table from the geography axis (Nissan ×10,
    Dainichiseika ×5, Nagase ×5, E34720 ×3, E03555 ×3, E03492 ×2, Rakuten ×1); in 11 the real
    region table takes its place. Over-covered revenue splits unchanged at 4, all predating
    version 3. One debatable loss: E03492's long-lived assets by 国内事業/海外事業.
  - **Live 2026-11-29:** muffin-ingest#223 rolled 15:59 (with #222, which declares `edinet_daily`,
    `edinet_code_list` and `edinet_reports_due` RUNNING); muffin-deployment#573 (`edinet`
    enabled) and #574 (the place rules, `構成比`, version 4) deployed 16:09. The deploy left the
    Dagster containers at their 15:58 start. The roll killed three CNINFO pass-12 runs, re-executed.
  - **Read at version 4: backfill `hevktsnm`**, `edinet_segment` over the grid, priority −1,
    launched 16:12 UTC.
- `edinet_reports_due`'s first tick started at 15:58:45 in the daemon the roll was replacing, and
  resumed at 16:28: with every report due (above its 1,000 cap) it asked only for filers with a
  report filed in the last 14 days, which sit in 38 of the grid's 47 chunks. Those 38 runs re-read
  their whole chunks at version 4, ahead of `hevktsnm` at priority 0.
- **Version 5 superseded the version-4 read** (`hevktsnm` cancelled at 60 of 235 runs,
  2026-11-29 ~17:30). Measured while planning the bank step: the filing tags the total of its own
  split on the segment-total contexts, and a 151-character list in Musashino Bank's note was read as
  a heading ([the EDINET tags note](2026-11-29-edinet-tags-its-business-segments.md)).
  muffin-ingest#225 lets a table that places no revenue against a consolidated figure anchor on
  that tagged total, and bounds a heading at 60 characters; muffin-deployment#575 raises the
  version to 5.
  - **Live 2026-11-29:** muffin-ingest#225 (with #224, the floors at priority −1) rolled 17:36
    (one CNINFO pass-12 run killed, re-executed); muffin-deployment#575 deployed 17:46, the
    Dagster containers left at their 17:35 start. **Read at version 5: backfill `dnrfpybs`**,
    priority −1, launched 17:46 UTC.
  - **Gate** (21,286 reports, version 4 against 5): 1,060 revenue splits gained, none lost, 153
    replaced; over-covered revenue splits unchanged at 4.
  - **Scored against the per-segment revenue each filing tags** (`OperatingSegmentsAxis`,
    reconciling members excluded): agreeing report-years 22,933 → 23,854, disagreeing 1,309 →
    1,209, none from agreeing to disagreeing; 781 from no split to an agreeing one, 140 from a wrong
    split to the right one (Bank of Iwate's services table had held the business axis). Of 40 from
    none to a disagreeing split, the one real error is J-Oil Mills FY2026 (its segment table's
    header is a separate HTML table, so product rows read as the business axis); the rest are
    artifacts of the check (zero-valued members, a ¥8 m segment, parent members in the tags).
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
7. Render Kubota's (6326.T) and Nissan's (7201.T) stock pages against live data. Toyota files a
   20-F, so decision 2 serves its SEC split, not this lane's.
8. Measure the yield again (large equities with no FY2023+ split), Japan's row first.

Known issues to carry into the read:
- ~~Tokio Marine's four business lines sit on the revenue split's axis with depreciation only~~:
  settled at version 3; its 損害保険/生命保険 revenue table is read on the product axis.
- Older IFRS and US GAAP reports file the notes as one block (`no_note`, 1.6% of reports), and
  Sony's row-wise segment tables place nothing. Both are history only; recorded, not built.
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

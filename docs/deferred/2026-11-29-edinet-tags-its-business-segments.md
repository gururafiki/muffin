# EDINET tags its business segments

Created 2026-11-29 · Found during Phase 6c step 5 (Japan), while planning step 2b (banks) ·
Status: **A built 2026-11-29; B built 2026-12-06; C not recommended**

## Why

Phase 6c built Japan on the HTML segment note, because on 2026-11-27 an EDINET instance showed
"8 dimensions and zero segment axes". That instance was Nintendo's, and Nintendo reports one
segment. Measured 2026-11-29 on production's held archives (read-only, the production reader):

- **Most filers tag the business split.** Of 60 sampled filers, 44 newest reports and 39 of the
  oldest held ones (back to 2016) carry two or more extension members on
  `jpcrp_cor:OperatingSegmentsAxis`, most with `jpcrp_cor:RevenuesFromExternalCustomers` per
  member. 12 newest reports carry none (single-segment companies among them).
- **The tagged values equal what the note reader stored**, member by member and to the million yen,
  for all four filers compared: Riken Technos (E00838: 42,842 / 36,474 / 26,333 / 25,693 / 35),
  Futaba Industrial's regional segments (E02195: 日本 308,505, 北米 177,761, 欧州 68,058,
  中国 62,630, アジア 60,963), Ichigo (E05314) and Sumitomo Heavy Industries (E01533).
- **The filing tags the split's own total on standard contexts**, `ReportableSegmentsMember` and
  `TotalOfReportableSegmentsAndOthersMember`, even where no consolidated figure matches it:
  - the gross-profit banks tag it as a filer extension: SMFG `ConsolidatedGrossProfit`
    (¥4,844,693 m), Resona `GrossOperatingProfit` (¥816,627 m), SM Trust
    `SubstantialGrossBusinessProfit` (¥960,250 m), SBI Shinsei `RevenueSegmentInformation`
    (¥334,661 m), Aozora `BusinessRevenue` (¥105,434 m);
  - Musashino Bank tags `RevenuesFromExternalCustomers` on the segment total (¥105,863 m) apart
    from its consolidated 経常収益 (¥105,684 m). The reader anchors only on consolidated facts,
    so it places nothing.
- Products and geography are not tagged on a dimension in this sample: the note stays the only
  source for those two axes.

Probe scripts: `bank_scan.py`, `bank_tagged.py`, `ed_dims.py`, `ed_dim_parity.py` in the session
scratchpad of 2026-11-29 (throwaway containers from the production image, raw volume read-only).

## Options

- **A. Segment-total anchors in the note reader.** A fact on `ReportableSegmentsMember` or
  `TotalOfReportableSegmentsAndOthersMember` anchors a table line too. Its metric comes from the
  line's label: a `粗利益` line is `total_income` (the user's bank decision of 2026-11-27, which
  asked for the split to be reconciled against the filing's own total-income figure); a
  `RevenuesFromExternalCustomers` total is revenue. It reaches the five gross-profit banks and the
  Musashino shape, and possibly non-banks whose segment total differs from consolidated revenue.
  Size it by a gate over every held report before building.
- **B. A guard: the tagged split against the stored one.** Per filing, the business-axis revenue
  split we serve must equal the tagged `OperatingSegmentsAxis` split where the filing tags one. It
  would have caught Nissan's business lines on the geography axis from the other side (a business
  axis missing what the filing tags), and it needs no vocabulary.
- **C. Read business segments from the tags** (as SEC and DART are read), the note only for
  products and geography. Not recommended: the note reader already matches the tags exactly, covers
  all three axes, and is gated over 21,286 reports; a second reader for one axis adds a precedence
  rule and buys nothing measured.

## A, built and gated (2026-11-29)

Built more widely than the banks, because the gate showed it is a general Japan defect:
muffin-ingest#225 and muffin-deployment#575 (EDINET version 5), with the `total_income` label left
for the bank step. Over every held report, scored against the tags themselves (B's check, run once
by hand): no report-year from agreeing to disagreeing, 781 from no split to an agreeing one, 140
from a wrong split to the right one, one real new error (J-Oil Mills FY2026, a segment table whose
header is a separate HTML table). Version 4 itself disagrees with the tags in 1,309 report-years,
which is what B will report on.

The check's lessons, for building B: exclude `ReconcilingItemsMember` and other adjustment members
by name, but not by a loose word ("Corporate" matched "Logistics, Business and Corporate
Facilities"); some filers tag parent members (Kyushu FG's "Total Bank", Hasegawa's groups) beside
their children; a split anchored on `ReportableSegmentsMember` leaves out the other-segments member.

## What to do

1. ~~Gate A over every held report.~~ Done, above.
2. The bank step: the `total_income` label row, the serving views, the UI
   ([the bank note](2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).
3. ~~Build B as a market-verify check (or an asset check on `edinet_segment`), sampled per filer, with
   the exclusions above. Its first read lists the 1,209 report-years the tags dispute. A known case
   for it: Nissan (7201) stores no business split for FY2026, only its regions, although it reports
   自動車 and 販売金融 (found rendering its page, 2026-12-04).~~ Built 2026-12-06, above.

## B, built (2026-12-06)

muffin-ingest#234, with #235 reading partition 1 only.
- `tagged_business_split` reads the newest annual `RevenuesFromExternalCustomers` split on
  `OperatingSegmentsAxis`. `ReportableSegmentsMember`, `TotalOfReportableSegmentsAndOthersMember`
  and `ReconcilingItemsMember` are excluded by name: they were the only standard members tagged
  beside a split in 440 newest reports.
- `compare_business_split` matches stored and tagged lines one for one, within one 百万円 unit.
- The check `tagged_business_splits_agree` covers a seventh of the filers a day, in the daily
  `edinet_read_check` job. It fails as an ERROR above 10% disputed and names every disputed
  report.

Baseline over every filer's newest report: 1,660 tag a split, 82 are disputed (4.9%). Live on
2026-12-06 at 10:45: 364 filers, 247 compared, 12 disputed, passed, 34 s. What it names:
[reports the tagged-split check disputes](2026-12-06-reports-the-tagged-split-check-disputes.md).
Nissan (7201) was not in that day's slice; its week comes round within seven days.

## Done when

The five banks serve a total-income split on their stock pages, the gate's other gains are served
or explained, and the tagged-against-stored check runs on every market-verify.

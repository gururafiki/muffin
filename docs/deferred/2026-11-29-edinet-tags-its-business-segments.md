# EDINET tags its business segments

Created 2026-11-29 · Found during Phase 6c step 5 (Japan), while planning step 2b (banks) ·
Status: **measured; A and B go into step 2b, C is not recommended**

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

## What to do

1. Gate A over every held report: how many reports and served companies gain a split, by metric.
2. Build A with step 2b ([the bank note](2026-11-28-a-bank-s-segment-split-is-its-total-income.md)),
   a parser-version bump for EDINET, and a re-read (no request).
3. Build B as a market-verify check (or an asset check on `edinet_segment`), sampled per filer.

## Done when

The five banks serve a total-income split on their stock pages, the gate's other gains are served
or explained, and the tagged-against-stored check runs on every market-verify.

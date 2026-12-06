# A bank's segment split is its total income

Created 2026-11-28 · Decided 2026-11-27 (the user) in Phase 6c step 2 · Status: **built for Japan 2026-12-04; SEC (Santander) left. Was: decided, not
built**

## Why

Some banks state their business split as total income, not revenue. Today they serve nothing:
- **Santander:** three 20-Fs are read at parser v20 and no segment row is written. The split is
  `ifrs-full:GrossProfit`: 69 facts on `SegmentsAxis` contexts, consolidated €58.67 bn in FY2025.
  No revenue concept sits on a segment context. The revenue we serve for Santander (€66.09 bn,
  SEC) is a different line, so the split can never reconcile against it.
- **MUFG:** 業務粗利益 on EDINET.

Storing either as revenue would mislabel it.

## Decisions (the user, 2026-11-27)

- **Its own metric, `total_income`.** Reconciled against the filing's own total-income figure. The
  stock page labels the split "Total income" and takes shares of it. Classification reads it like
  revenue. Nothing that is not revenue is stored as revenue.
- **Scope: follow the filing.** `total_income` applies only where the filing does not call the
  line revenue:
  - Santander's `GrossProfit`, and only a bank's, by industry, since an industrial's GrossProfit is
    gross profit;
  - MUFG's 業務粗利益.

  The 146 banks already serving a split their filing calls revenue (JPM, BAC, HSBC, HDFC Bank,
  SBI…) stay revenue. China's banks are read as revenue from 营业收入 (ICBC ¥838,270 m).
  Cross-GAAP bank comparison stays a curation question.

## Measured 2026-11-29: MUFG has no tagged figure to reconcile against

MUFG's FY2026 report (`S100YJQO`), read in the parity gate:
- The business table states **粗利益** by business group (リテール・デジタル, 法人・ウェルス,
  コーポレートバンキング, グローバルコマーシャル, 受託財産, グローバルCIB, 顧客部門小計, 市場,
  その他), summing to its own 合計: ¥5,991,251 m (FY2025 ¥4,808,291 m). The rows beneath are
  銀信単体 2行合算, 金利収支 and 非金利収支, a parent-bank sub-split.
- **No consolidated 業務粗利益 is tagged in the instance.** The only income figure tagged for the
  year is 経常収益 (`jppfs_cor:OrdinaryIncomeBNK` ¥14,620,843 m), which the region table already
  reconciles to and which the reader stores as revenue.
- So for EDINET the "filing's own total-income figure" can only be the table's own 合計 column, a
  management-basis total, as China's note is anchored on its own total column. That is a new
  anchor kind for EDINET, not a vocabulary row. Decide it when this step is planned: anchor on the
  table's own total for a bank's `粗利益` table only, or leave MUFG's business lines out.

## Corrected 2026-11-29: the total IS tagged, on the segment-total context

The search above looked only at consolidated contexts. On the segment-total contexts
(`ReportableSegmentsMember`, `TotalOfReportableSegmentsAndOthersMember`) each gross-profit bank tags
its total as a filer extension ([the EDINET tags note](2026-11-29-edinet-tags-its-business-segments.md)):

| Bank | Line | Tagged as | FY2026 total |
|---|---|---|---|
| SMFG (8316.T) | 連結粗利益 | `ConsolidatedGrossProfit` | ¥4,844,693 m |
| Sumitomo Mitsui Trust | 実質業務粗利益 | `SubstantialGrossBusinessProfit` | ¥960,250 m |
| Resona (8308.T) | 業務粗利益 | `GrossOperatingProfit` | ¥816,627 m |
| SBI Shinsei | 業務粗利益 | `RevenueSegmentInformation` | ¥334,661 m |
| Aozora | 連結粗利益 / ビジネス収益 | `BusinessRevenue` | ¥105,434 m |

So the open question goes away: the anchor is a figure the filing tags, as the decision asked.
Scope, measured over all 144 financial EDINET filers' newest reports:
- these five are the only gross-profit tables; no non-bank financial uses the label;
- MUFG and Mizuho serve SEC revenue splits (decision 2), so EDINET never reads them;
- 43 of 70 regional banks already serve a 経常収益 split, stored as revenue;
- Japan Post Bank, Chiba and Fukuoka FG report one segment and correctly serve none.

Aozora's table states both 連結粗利益 and ビジネス収益, and its tag is on ビジネス収益, the line its
filing calls revenue. Under "follow the filing" that line is revenue; decide it from the gate.

## What to do

1. Schema (muffin-deployment):
   - a `total_income` row in the segment metric vocabulary;
   - `segment_total_concept` rows for `sec` (`GrossProfit`, scoped to banks by SIC 6000-6299, or
     by the issuer's sector) and for `edinet` (業務粗利益);
   - serving views and the reconcile guard treating `total_income` as revenue's peer for shares;
   - `derive_segment_classification` reading it like revenue.

   A guard test makes an industrial's GrossProfit stay out.
2. Library (muffin-ingest): the SEC and EDINET partition step learns the split from `total_income`
   when the filing has no revenue split. A fixture where both rules exist (a bank with GrossProfit
   segments and an industrial with GrossProfit segments) must disagree.
3. UI (muffin-ui): the business-lines section labels the metric and computes shares against it.
4. Targeted re-read of the affected SEC and EDINET filings (not a parser-version bump: SEC's
   history is mostly not in raw).
5. Measure: Santander and MUFG serve total-income splits; no split of the 146 banks changes; the
   yield moves.

## Built for Japan, 2026-12-04

- **Schema:** muffin-deployment#576, deployed 22:04 UTC. `total_income` (category `segment`), the
  EDINET label rule for 業務粗利益 / 連結粗利益 / 実質業務粗利益, the serving column and its share,
  classification reading it like revenue where no revenue split exists, EDINET version 6. The
  library half shipped with version 5 (muffin-ingest#225: `LEARNS_FROM` includes `total_income`).
- **Read:** the four held banks first (`niydfzse`), then the whole grid at stage 2 (`cptkfitl`).
  Each total matches the filing's own figure: SMFG ¥4,844,693 m, Resona ¥816,627 m, Sumitomo Mitsui
  Trust ¥960,250 m. Aozora states both 業務収益 (revenue) and 業務粗利益, so it serves revenue, as
  decided. SBI Shinsei has no EDINET filer row here.
- **UI:** muffin-ui#146, merged. A split's measure is revenue where any line states it, otherwise
  total income, and a total-income split is never checked against reported revenue. Its shares
  reconcile on the signed sum, because SMFG's head-office line (−¥213 bn) is what makes the lines
  add up to the filed total (retail 32.1%, as served). Rendered against live data: SMFG, Resona,
  and Apple unchanged. The same PR stops drawing an empty "Where the money goes" card for a filer
  with no gross profit (every bank).
- **Found, not caused by this:** SMFG's annual revenue reads −¥2.30 T and −¥1.83 T for FY2025 and
  FY2024. That is openbb's SEC `total_revenue` in the edge's `sec` statements, which outrank
  Yahoo. Those rows go in Phase 5 step 11 (2026-12-07); re-read SMFG's revenue after the drop.

Left for this note: Santander's SEC `GrossProfit` (steps 1, 2 and 4 above, for SEC), and the
measure in step 5.

## Measured for SEC, 2026-12-06: only Santander, and it needs more than a concept

Offered `GrossProfit` as a `total_income` fallback (the production reader otherwise unchanged)
over every held instance of the 453 SEC filers with a bank SIC (6000-6299) and 150 non-bank
controls, 9,390 filings in all:
- **No bank filing gains a split.** In 6000-6099 (depository institutions), none. In 6100-6299,
  none either. Some 6199 filers are not banks at all (Soluna Holdings mines cryptocurrency,
  Forward Industries is a design firm) and tag a real gross profit by segment; they already serve
  revenue splits, so the fallback never reaches them. Of the controls, one REIT (Hudson Pacific,
  SIC 6500) would gain a GrossProfit split. A bank scope must therefore be 6000-6099, not
  6000-6299.
- **Santander gains nothing either.** Its 69 segment `GrossProfit` facts all carry its own
  qualifier `san:SegmentItemsAxis = san:UnderlyingProfitItemsMember`, an axis the vocabulary does
  not know, so every one is disqualified. Their total is the underlying figure, €62.39 bn: the
  statutory €58.67 bn plus €3.72 bn of Santander Bank Polska, which is discontinued.
- **With that axis added as a qualifier pinned to the underlying member** (tried in memory, not
  shipped):
  - FY2022-FY2024 place the six business lines exactly (FY2024 €62,211 m);
  - FY2019-FY2021 place operating income only;
  - FY2025 places a 13-member mixture: seven countries, five business lines, the corporate centre,
    DCB Europe and the rest of the group. It sums to €62,223 m, within 0.27% of €62,390 m, and is
    wrong. The country split and the business split share `ifrs-full:SegmentsAxis`, and the
    partition search keeps whichever reconciling subset has the most members.
- **That defect is not Santander's alone.** 97 served SEC revenue splits (23 companies, 17 since
  2023) mix two or more country members with two or more others on a non-geography axis. Most
  are genuine geographic segments that name regions too (FactSet, Edwards Lifesciences, America
  Movil, Prudential). A few are mixtures of products and regions: Apple FY2013, NVIDIA FY2018,
  NXP FY2012, Grainger FY2019, RF Industries FY2012.

So building Santander as decided takes a partition rule for every SEC filer, not a concept row.
Put back to the user.

## Done when

Santander and MUFG render a total-income split on their stock pages, the 146 revenue-serving
banks are unchanged, and nothing non-bank carries `total_income`.

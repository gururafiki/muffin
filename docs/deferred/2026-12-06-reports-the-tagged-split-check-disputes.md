# Reports the tagged-split check disputes

Created 2026-12-06 · Found by the guard built in Phase 6c's close-out (item 3) · Status: **open,
measured, not decided**

## Why

`tagged_business_splits_agree` (muffin-ingest#234, #235) compares the business split we serve
from each Japanese filer's newest report with the split the report tags on
`OperatingSegmentsAxis`. It is the guard; this note is about what it found.

Measured on 2026-12-06 over every filer's newest report, read-only: 1,660 reports tag a
business split.
- **1,578 agree** with what we serve (partition 1, the one a page shows).
- **44 serve nothing** for the tagged year. Examples: `E00143 S100XZ22`, `E00183 S100YCPQ`,
  `E00263 S100XC79`, `E00406 S100YCBJ`.
- **26 serve only the prior year's columns**:
  - Daiwa House FY2026 (`E00048 S100YAZ5`). The reader reads 12 tables, places the FY2025
    business split, and counts one table `no_anchor`, which is the FY2026 one. FY2026 has seven
    segments where FY2025 has six.
  - Taisei (`E00052 S100YBGF`) and Furukawa (`E00032 S100YIDC`), same shape.
- **12 serve a different split**, for example `E00246 S100ZII1` and `E00434 S100YFUT`. Some may be
  a product table read onto the business axis. Unclassified.

A separate, harmless shape surfaced while measuring: in 14 reports a 連結財務諸表計上額 column
is read as a member and placed alone in partition 2. Nothing serves partition 2, so no page shows
it. It is still a table column stored as a segment.

## What to do

1. Classify the 70 `missing`: anchor failures, kind refusals, unread tables, or a new segment
   count. Use `edinet.read_report`'s `no_anchor`/`skipped_kind` counters per report, starting
   with Daiwa House, whose FY2026 table is `no_anchor`.
2. Classify the 12 `disagree` by comparing the stored members with the tagged ones.
3. Fix the reader rules that account for most of them, gate the change over every held report
   (`gate_reader.sh`), and bump EDINET's parser version.
4. Decide whether a column labelled 連結財務諸表計上額 is a total (`segment_member_class` or a
   label rule), so it is never stored as a member.

## Done when

The check's daily disputed rate is down to the reports whose tags and note genuinely differ, and
each remaining shape is named here.

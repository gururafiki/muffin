# Reports the tagged-split check disputes

Created 2026-12-06 · Found by the guard built in Phase 6c's close-out (item 3) · Status: **open,
measured; 13 of 27 fixed on a branch (2026-12-19)**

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

## Classified 2026-12-12: a piece of a footnote read as a heading

Daiwa House (`E00048 S100YAZ5`) and Taisei (`E00052 S100YBGF`) set their footnotes' amounts in
elements of their own, so the sentence under the prior year's table arrives in pieces. One piece
names goodwill and does not end in `。`: Daiwa's 「、のれんの償却額等」 and Taisei's
「には、セグメント間取引消去等△4,053百万円、のれんの償却額」. Read as headings, each matched the
`のれん` skip rule, and the current year's business table was skipped. A heading neither starts with
a comma nor carries an amount in yen, so `_is_heading` now refuses both (muffin-ingest#244). Daiwa
House's FY2026 split is then placed and agrees with its tags.
The gate then found a third piece: E31640's 「には、のれんの償却額」, a particle and a comma ahead of the
goodwill. With the comma-led piece refused, it became the last heading before the FY2026 table and
skipped it. A heading never opens with 1-3 hiragana and 、 (#244).

Of the other seven reports this note names, the tables read as `skip` are genuine skips (major
customers, impairment, goodwill). Their disputes lie in `no_anchor` tables.

## Classified 2026-12-12: a table split over two HTML tables

The `no_anchor` tables of every report looked at are one table, split by a page break into two
consecutive HTML tables with no text between them. Neither half adds up to a tag alone:
- Sekisui House (`E00143 S100XZ22`): six segments, then 国際事業, 計, その他, 合計, 調整額 and
  連結財務諸表計上額;
- Suntory Beverage & Food (`E00406 S100YCBJ`): the four regions of its beverage segment, then
  その他事業, 調整額 and 連結財務諸表計上額;
- J-Oil Mills (`E00434 S100YFUT`) and Daiwa House's FY2025, the same shape;
- `E00183 S100YCPQ`: its geography table, seven regions then その他 and 合計.

Built in muffin-ingest#246, stacked on #244. A table is joined with the next when all of these
hold:
- nothing but a unit line stands between them, since a period line can head a separate table;
- both have a header, and their deepest header names are disjoint (E04768 prints two whole tables
  of one shape, which share their names);
- their data rows line up: equal counts, and the same labels or none in either.

The second half's repeated label column is dropped. A footnote mark may hold spaces (`( 注 3 )`),
so Daiwa House's `連結財務諸表計上額(注3)` is the consolidated column rather than a member. EDINET
only: ESEF reads its tables inline. Still to do: gate it over every held EDINET report against
#244, then bump EDINET's parser version once more.

## Re-measured 2026-12-19, over every filer's newest report

Read-only, the check's own comparison run over all 3,181 filers rather than its daily seventh:
1,966 agree, 21 missing, 6 disagree, 1,188 untagged. **27 of 1,993 compared are disputed (1.35%)**,
from 82 of 1,660 (4.9%) on 12-06. By shape:

| Shape | Reports | Status |
|---|---|---|
| A footnote piece read as a heading names a skipped kind, and the current year's business table is skipped: `(4)減損損失の調整額`, `との差は、のれん等の償却費`, `の主なものは、…`, `のれん` alone, `及びのれん償却額`, `(1)…の主な内容は、のれんの償却額` | 8: E00218, E01163, E01354, E02089, E02394, E02521, E05617, E32069 | fixed, muffin-ingest#264 |
| An impairment item closes the prior year's footnotes, and the current table opens with its period line right after the prior one's | 3: E01083, E05700, E27043 | fixed, #264: a year pair keeps its kind |
| The served split carries the その他 column, which the tags omit | 2: E03176, E05607 | fixed, #264: the check allows it |
| A product breakdown within the segments is served on the business axis, because the segment table itself is refused | 4: E00434, E01652, E04329, E31216 | fixed, muffin-ingest#267: a line labelled as the metric decides the reading; a table cut above its figures is one table |
| The business tables state no unit | 2: E03693, E33868 | E03693 fixed, #264 (a unit under each column in its fourth header row); E33868 open |
| The business tables anchor on nothing (segments nested in groups, or a total no tag matches) | 5: E01138, E01670, E02344, E02805, E02946 | fixed: #265 joins the four split tables, #605 makes 「セグメント計」 a total |
| A regions-as-segments table reads and places no revenue, though it sums to the company's revenue (E01545: ¥78,645 m both ways) | 3: E01545, E02213, E32486 | E01545 and E02213 fixed, #265 (a 小計 under a section label); E32486 open (rows packed into one cell) |

## Keys holding two values (found 2026-12-19)

Counted by `note_gate_classify.py` once Taiwan's gate showed the shape: 11 reports of 5 filers hold
two values under one (axis, member, metric, year) in the running reader. The writer keeps the
last. Not caused by the branch above (base 11, new 11). Classified from each report's tables:

| Filer | Reports | Cause | Served today |
|---|---|---|---|
| E02344 | 5 | regions nested under two businesses, one HTML table per business; the halves share 日本, 米州… so were never joined, and each region was read twice | wrong: one business's region figure. **Fixed in muffin-ingest#265** |
| E34960 (Sansan) | 4 | segment profit (the company's measure) in the segment table, and 営業利益 per segment in a reconciliation table below it, both read as operating income | the later line: 営業利益, placed where it reconciles. Acceptable: both are the filing's figures, one key holds one |
| E02542 | 1 | a table of the revenue-recognition change's effect (「以下の金額が減少しております」) read as revenue | right: the segment table comes after it and is kept |
| E25665 | 1 | a single-segment company's PP&E by region totals ¥7 m in both years, so the prior year's table took the current year's date | right for the current year; the prior year is the previous report's |

**The fix for E02344 (muffin-ingest#265, rolled 2026-12-19 18:14).** A wide table
split by a page break repeats a region or a subtotal under its next group, so `_continues` now
names each column by its whole header path (a unit or a period left out) rather than its deepest
cell. It also joins the halves of four of the five "anchor on nothing" filers above: read with the
branch, no_anchor goes 2 → 0 (E01670, E01138, E02805) and 3 → 1 (E02344), duplicates 16 → 0. E02946
is a different shape (its tables still anchor on nothing).

**The regions-as-segments shape is two shapes.** E01545 and E02213 (a ¥2.9 T automaker and
finance company) state external revenue as a `小計` line under a figure-less section label
「外部顧客に対する売上高」, with product or contract-revenue lines between them. A subtotal names
no metric, so neither business table placed revenue. **Fixed on the same branch** (muffin-ingest#265):
a row labelled only as a subtotal takes the label of the figure-less row nearest above it when
that row names a metric; a figure-less row naming none (「その他の項目」) closes the section. Both
now place their segment revenue. E32486 is different: its rows are packed into one cell each
(「売上高 外部顧客への売上高 セグメント間の内」 with two figures per cell), so its external
revenue arrives only as the `計` row. Open.

## Done when

The check's daily disputed rate is down to the reports whose tags and note genuinely differ, and
each remaining shape is named here.

## Shipped (2026-12-19)

- muffin-ingest#264 and #265 rolled at 18:14, and muffin-deployment#605 deployed at 18:45:
  「セグメント計」 became a total and EDINET went to parser version 12. 28,616 held reports are
  queued for the re-read, which drains through the EDINET waves.
- Three gates ran over all 28,712 reports, each against the one before. Revenue splits gained:
  10, 6 and 4, with none lost in any gate. Reports with a key holding two values went from 11
  to 6. In the second gate, 849 facts left their keys and every value is still read (832 renamed,
  and 17 「セグメント計」 cells that are no longer stored as members).
- Still open: E32486 (its rows are packed into one cell) and E02946's older reports.
- **muffin-ingest#267** (rolled 2026-12-20 06:29) and **muffin-deployment#606** (EDINET → 13):
  the product-breakdown shape. Two gates over 28,712 reports, each against the one before: no split
  gained or lost; 276 product figures in 18 reports leave the business axis. They were the
  product rows the old reading served as the split, and they stay stored and shown as printed in
  `market.segment_note_table`. The v12 re-read had read 12,236 of 28,717 reports when v13
  re-queued them all.
- **Done when:** the disputes are re-measured over every filer's newest report once the re-read
  has landed. **Done 2026-12-22:** with all 30,655 EDINET reports at version 13, the check's own
  comparison over all 3,423 filers (3,399 newest reports): 2,131 agree, 2 missing, 0 disagree,
  1,266 untagged. **2 of 2,133 compared are disputed (0.09%)**, from 27 of 1,993. The two are the
  shapes still open above: E32486 (rows packed into one cell) and E33868 (no unit stated), both
  carried in the reader-gap list (EDINET).

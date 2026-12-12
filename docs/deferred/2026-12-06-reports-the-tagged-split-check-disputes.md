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

## Done when

The check's daily disputed rate is down to the reports whose tags and note genuinely differ, and
each remaining shape is named here.

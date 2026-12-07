# The note readers keep every table

Created 2026-12-07 · Step 5 of [every segment figure is kept](../specs/2026-12-06-every-segment-figure-is-kept.md) · Status: **decided; the reader gaps are being measured**

## Why

The XBRL lanes now keep every dimensioned figure (steps 1–4). The note readers (EDINET, ESEF,
CNINFO's note stage) already keep the lines they read and cannot place: those rows sit at partition
0 and show in "More from the filing". What they lose is **whole tables**. Summed once per run at the
current parsers:

| Lane | Reports read | Tables in segment notes | Tables read | Skipped by kind | No tagged figure matched | No unit | Kind unknown |
|---|---|---|---|---|---|---|---|
| EDINET (parser 6) | 23,937 | 150,834 | 64,791 | 62,195 | 18,523 | 4,506 | 819 |
| ESEF (parser 5) | 3,697 | 19,742 | 2,539 | 332 | 16,817 | 0 | 54 |

What those tables are, read from a sample of 30 EDINET and 29 ESEF reports (each filer's newest
held report, 327 tables):
- **Segment figures skipped on purpose:** goodwill and impairment by segment, major customers,
  reconciliation items, non-current assets by region, capital employed by segment.
- **Real splits the reader fails on:**
  - Orkla's whole segment table (468 numbers, Norwegian labels) matched no tagged figure;
  - Grifols' split by activity and area failed the same way;
  - a Japanese table (67 numbers) was dropped for no unit, because its unit line is printed as a
    separate table.
- **Text tables:** each segment's products and services.
- **Other content inside a segment note:** SCOR's insurance contract analyses and loss triangles.

In the sample, ESEF's tables that matched nothing held 6,926 numbers, against 2,829 in the tables
read.

## Decided (the user, 2026-12-07)

- **Both:**
  - where the reader can tell a figure's metric, unit and year, it is stored as a figure and joins
    "More from the filing";
  - every other table is stored as the filing printed it, and shown under the same section.
- **Every table** in the segment note is kept, text tables included.
- **The reader gaps are fixed first**, measured across every held report and gated, so a table that
  is really a split becomes one rather than a printed table.

## What to do

1. **Measure the gaps:** each filer's newest held report, every dropped table that has a segment
   kind, at least two members and figures. Group them by cause, and read examples.
2. **Fix the reader** for the largest causes. Gate the fix over every held report (before against
   after) and read every difference. Then PR, roll, and bump the EDINET and ESEF parser versions.
   Raw holds every report whole, so the re-read fetches nothing.
3. **Storage:**
   - figures from the tables the reader can interpret go into `security_segment` at partition 0;
   - a new table holds the rest as printed (filing, position in the note, heading, unit line,
     cells).

   Schema first, then the library, then the UI.
4. **CNINFO:** measure what its reader skips (the `cninfo:skipped` groups, such as a second product
   split or a sales mode, and any table beyond the mandated one) and apply the same rule.

## Done when

No table in a held segment note is dropped silently: each is read as a split, stored as figures, or
stored as printed. The stock page shows all three.

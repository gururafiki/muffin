# China's stored reports: a wrong year, a wrong unit, or nothing read

Found 2026-12-26 by holding every stored split against a figure from outside its table. Fixed in
muffin-ingest#316 (the reader) and muffin-deployment#649 (`cninfo` version 28: every report read again).

## Why

| What was wrong in production | How many | What the reader does now |
|---|---|---|
| Nothing read from a full report | about 2,600 reports, most of FY2012-14 | Finds a table by its figures and reads its header top to bottom (`cn_columns`). Traditional script, four banks' notes, tables run over two pages |
| Filed under the wrong year | about 640 reports | Holds the year against the day of publication (`fiscal_year_end_of`) |
| Figures a thousand or more times off | 346 company-years, 257 companies | Takes the revenue the report's own key figures state as the yardstick, in both directions |
| Twice the revenue | China Coal every year; two lists printed as one | A last row that adds up the others is the total. A second list is a second split |
| A stray line, or customers, served as the whole | some in a hundred | Kept, and no longer a split |

**Measured (2026-12-27)** over 4,062 stored reports read by both versions: all that looked wrong in production,
those published late, and a sample of those read into nothing.
- 228 wrong splits are now right, 107 wrong ones are no longer served, 6,222 are the same, 1,250 are new.
- Of the new ones whose report states its revenue in its key figures, 98% come to 0.6 to 1.05 of it.
- No correct split is lost or made worse. No report raises an error.

**Every report is read again, rather than a list.** `security_segment` has no accession in its key, and a
report never takes a newer filing's rows. So a misdated report holds the year another should have. A newer
filing blocks an older one only while it was read at the current version (muffin-ingest#311), so raising the
version frees those years, and no row is deleted first.

## What to do

1. The re-read: `cninfo_segment` over `grid:cninfo_filer`, stage 2 alone. 38,617 of the 54,847 reports are
   held, so it asks CNINFO for nothing.
2. Then hold every stored total against its company's median again (it named the 346), and look at China Coal,
   SF Holding and Yili.
3. **Ask the user before fetching the 16,200 reports never asked for** (2007-2020): about 40 GB, on a disk at
   73% of 374 GB.

## Done when

No stored Chinese total is a hundred times off its company's median without a reason read from the report, and
no full report is filed two years before its publication unless it is a correction.

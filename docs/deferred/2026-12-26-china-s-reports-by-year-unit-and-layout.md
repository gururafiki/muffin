# China's stored reports: a wrong year, a wrong unit, or nothing read

Found 2026-12-26 by holding every stored split against a figure from outside its table. Branch
`china-s-reports-by-year` of muffin-ingest; not merged yet.

## Why

| What is wrong in production | How many | What the branch does |
|---|---|---|
| Nothing read from a full report | 9,110 reports store no row (some because a newer report restates the year) | Finds a table by its figures and reads its header top to bottom (`cn_columns`). Traditional script, four banks' notes, tables run over two pages |
| Filed under the wrong year | about 640 reports hold nothing newer than two years before publication | Holds the year against the day of publication (`fiscal_year_end_of`) |
| Figures a thousand or ten thousand times off | 346 company-years, 257 companies | Takes the revenue the report itself states as the yardstick, in both directions |
| A stray line served as the whole | a few in a hundred of those | Kept, and no longer a split |

In a first sample of 71 gained splits that something else states, 65 agree within half a percent; the
others are restatements, or the unit slip above.

## What to do

1. Read the comparison on the node (`/tmp/claude-cny/gate`: `base`, `basenone`, `newA`, `new`) with
   `cngcmp.py`, `cnagree.py` and `cnunit.py` (this session's scratchpad). Nothing correct may be lost.
2. PR, merge, roll.
3. A migration, after the roll: delete the rows filed under a wrong year FIRST (the key leaves the
   accession out, and a newer filing's rows are never taken, so the right report would find its year
   held), then re-queue those reports, their company's neighbours, the wrong-unit ones, and the
   reports with no row. Most are held; the ones that are not cost a fetch each.
4. Ask the user before fetching what is not held: about 40 GB, and the data disk is at 73% of 374 GB.

## Done when

No stored Chinese total is a hundred times off its company's median without a reason read from the
report, and no full report is filed two years before its publication unless it is a correction.

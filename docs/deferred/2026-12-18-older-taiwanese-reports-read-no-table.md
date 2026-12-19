# Older Taiwanese reports read no table

Created 2026-12-18 · Found by the live tiny subset of Phase 6c step 8b
([spec](../specs/2026-12-13-taiwan-segments.md) § step 3) · Status: **decided** (the user, 2026-12-19); the reader fix ships, the scans wait for OCR

## Why

The user decided to drain FY2013 onward (2026-12-13), on a reader gated over FY2025 reports only.
On the first three companies, most reports before FY2021 placed nothing:

| Company | Years with no rows |
|---|---|
| Formosa Plastics (1301) | FY2013-2019, FY2021 |
| Delta (2308) | FY2013-2015, FY2017-2018 |
| Hon Hai (2317) | FY2013-2020 |

## Causes, on those three

- **Scanned pages, no text layer.** Formosa FY2016 and FY2021: 66 of 67 pages carry no text.
  Without OCR nothing can read them.
- **Fonts with no Unicode map.** Hon Hai FY2013-2020 (Acrobat Distiller 9): the fonts are Type 1
  subsets of TrueType fonts (`TT261o00`, `TT2B6o01`) with no `ToUnicode` entry, so the text layer
  holds glyph codes, not characters (`Ӝᆀ ሽॶ`). This is not a mapping we can invert from a table;
  it needs OCR or glyph matching.
- **No unit in the first 40 pages.** Delta FY2015, FY2017 and FY2018: the note is found and its
  tables are read, but each is refused for want of a unit. The statements' unit headings are
  outside the text layer, and the reader took the report's unit from the first 40 pages alone. The
  first unit line is a schedule's (`附表一單位:新台幣仟元`), at page 101-113. Delta FY2013 and FY2014
  state no unit in text anywhere, so they stay refused.

## The sample

Two samples of 30 companies drawn at random from the 529 (seeded), fetched from MOPS directly at the
lane's 7 s pacing, 2026-12-18. A report counts as scanned when 80% of its pages carry no text.

| | FY2016 | FY2019 | FY2020 | FY2021 | FY2022 | FY2023 |
|---|---|---|---|---|---|---|
| Scanned, no text layer | 15 of 26 | 15 of 27 | 2 of 28 | 1 of 28 | 0 of 30 | 0 of 30 |
| Text, a split read (production reader) | 4 | 6 | — | — | — | 23 |
| Text, nothing read | 7 | 6 | — | — | — | 7 |

- **The switch from scans to text is FY2020.** 11 of the 30 companies have text back to FY2016; 14
  begin at FY2020.
- **Size**, from the lists' own file sizes: 46.6 MB per company for FY2013-FY2025, so ~24.7 GB for
  529. FY2013-2020 is 17.0 GB of that (scans are larger) and FY2021 onward 7.6 GB.
- **The reports with text that read nothing** are table shapes the reader does not know yet: regions
  as segments with revenue and profit columns each split by year (6605), a year line not
  recognised (3715), a revenue note's segment columns not placed (6548). Their raw is kept, so they
  are a re-read, not a re-fetch.
- **The unit fallback** (muffin-ingest#260), gated over the 83 sampled reports and the 39 held:
  51 -> 58 placing a split, none lost. Gains read by eye: Delta FY2015/2017/2018, Sinon (1712)
  FY2016/2019, 2505 FY2019, Hon Hai FY2020 (regions sum to its NT$5.36 T revenue).

## What to do

**The user, 2026-12-19: drain FY2013 onward as decided, and grow the disk first.** The scanned years
are kept whole for a future OCR reader. Grown 300 -> 340 GB (muffin-deployment#601, paid, about
$1.70 a month). Options declined: FY2020 onward only (~9.6 GB); walking each company back and
stopping at its first scan (~15 GB, estimated).

1. Ship the unit fallback (muffin-ingest#260), then bump `mops` to version 2 after its roll.
2. Grow the volume, then launch the drain over the 529 filers.
3. After the drain, gate the reader over every held report with text, and fix the shapes it misses,
   as the 30-company gate did for FY2025.
4. OCR for the scans is a separate decision; nothing reads them until then.

## The first gate over held reports (2026-12-19)

Run while the drain was fetching: 41 filers, 247 reports, the running reader against a branch.

- **Read:** 172 of 198 FY2020+ reports with text placed a split. 24 reports were scans and 4 had
  unmapped fonts, all before FY2020 bar one scan.
- **A defect worse than a miss.** 21 of the 171 reports that place facts carried two values for one
  key. Asia Cement, Taiwan Cement and Far Eastern New Century print 部門收入 and 部門損益 over one
  years line, and the profit was filed as revenue beside it. Allis Electric's non-current assets,
  headed `114.12.31`, ran on as a second revenue split. The writer keeps the last value, so profit
  would have been served as revenue. Nothing wrong was live: stage 2 had read only 1301, 2308 and
  2317.
- **Every FY2022 miss** set `111年` and `度` as two items, so the years header was refused.
- **Fixed in muffin-ingest#263** (rolled 16:03 UTC), with `mops` version 3 (muffin-deployment#604).
  The gate: 15 splits gained, 20 corrected, one wrong split removed, none lost.
- **Still unread:**
  - Far Eastern New Century FY2020-22 nests external sales, internal transfers and a subtotal
    under each segment. Its operating income is read; its revenue rows are filed as members at
    partition 0, which nothing serves.
  - Allis Electric's segment table sets two years per segment across the page.
  - The three shapes the sample found (6605, 3715, 6548).

## Done when

The drain has fetched FY2013 onward for the 529 filers, the reader has been gated over every held
report with a text layer, and the scanned reports are counted (by year) for the OCR decision.

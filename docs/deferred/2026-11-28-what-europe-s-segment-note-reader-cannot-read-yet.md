# What Europe's segment-note reader cannot read yet

**Why.** Phase 6c step 7 (muffin-ingest#213, muffin-deployment#560) reads the IFRS 8 note's HTML
tables in ESEF reports from filings.xbrl.org. It was gated on 2026-11-28 over nine captured reports
and driven read-only on the node over three filers' 17 annual reports. Eight of the nine place a
split that adds up to the report's tagged revenue. These are the misses, each found by reading the
report's tables; none is a reason to have held the step back.

**Context.**
- Spec: `docs/specs/2026-11-26-more-segment-sources.md`, step 7.
- Fixtures and tests: muffin-ingest `libs/muffin-ingest-lib/tests/fixtures/esef/`,
  `tests/unit/test_esef.py`.
- Probes used: a per-table dump of kind, column names and row roles over a report's block
  (`segment_note._column_names`, `_lines`, `_member_kind`).

## The misses, measured

1. **Schneider's FY2022-FY2024 notes read nothing**, while its FY2025 note reads both axes. Not yet
   investigated; the FY2025 report's comparatives cover FY2024, so the newest year is served.
2. **FY2020 and FY2021 reports carry no note block** (L'Oréal, Inditex, Schneider: 108-185 KB
   reports). ESEF required block tagging of the notes from FY2022, so these years can only come
   from a later report's comparatives. Not a defect.
3. **Atlas Copco's geography table** lists countries inside regions with two value columns per
   year (`Intäkter`, `Anläggningstillgångar`) in one grid; its business split reads, its geography
   does not.
4. **Enel's geography split reconciles within tolerance, not exactly** (78,873 against 78,947 €m in
   2024; 95,831 against 95,565 in 2023): `Rest of the World` is a subtotal column of the countries
   after it, and the derived target (total less adjustments) is offered only when the members'
   own sum equals it, which the subtotal column prevents. The finer split is placed.
5. **ASML** files one segment; its net-system-sales-by-technology table is a breakdown of system
   sales, not of revenue, and anchors nothing.
6. **Airbus** prints its note as positioned `<div>`s, not a `<table>`. Not read, by design.
7. **Germany and Switzerland are not indexed** by filings.xbrl.org, so no row covers them.

## After the first stage-2 reads: version 2 (muffin-ingest#214, muffin-deployment#561)

The drain's first stage-2 reads placed a split for **44 of 207** reports since FY2022 in a 59-filer
sample, against eight of nine in the gate. The nine-report gate had not seen the common shapes.
Version 2 was gated over every report production held on 2026-11-28 (2,593, no provider request):

- FY2022+ reports placing a split: **492 -> 806** of 2,146; 942 splits gained.
- Splits flagged as broken-looking (a member near the total, a fragment, a year in a name): 16.2%
  -> 10.9%.
- By country: GB 180 -> 319 of 777, SE 96 -> 169 of 500, NL 60 -> 105, NO 27 -> 52 of 226, DK 16
  of 117, FR 60 -> 73 of 94.
- Lost against version 1: 6, each read and none a split that was right: EQT's income statement,
  Picanol's balance sheet, two with years as members, OCI's double count, one 2024 comparative.

**Fixing the joining exposed reads version 1 got right by accident.** Schroders' skip came from a
sentence about another note, and VBG's `Koncernen` total earned its metric only because the
letter-spacing broke the name. Each loss in the gate was read with every rule toggled off in turn
(`toggle.py`) before deciding whether it was a regression.

## Still missed after version 2, each read in its report

8. **Keller**: an `Underlying` subtotal sits between its segments and the total.
9. **5493002TF62S16D67T17**: the header row is offset by one cell from the figures.
10. **5493002HQHWN5JQHKQ51**: a `Sub total` member between the segments.
11. **Enagás**: `Ingresos de explotación` has no tagged figure to anchor on.
12. **Bonheur**: one table is split across two HTML tables.
13. **KBC and the banks**: revenue is `total_income`, which is not yet read (Phase 6c bank work).
14. **KONE**: the first member is read as `ratkaisut`, one word of a longer Finnish name. Not yet
    traced.
15. **Footnote digits in names** (`UK and Ireland 1`): stored as written.

**A NOTE WITH NO `<table>` IS AS COMMON AS ONE WHOSE TABLES ARE NOT READ, AND IT IS THREE SHAPES.**
Every report production held on 2026-11-28 (2,366 since FY2022), by what its note block holds:

| Block | All | GB | SE | NO | DK | FI | NL | BE | FR | IT | ES |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a `<table>` | 1,211 | 425 | 237 | 89 | 17 | 61 | 147 | 47 | 78 | 56 | 46 |
| positioned spans | 221 | 12 | 43 | 45 | 46 | 8 | 14 | 24 | 2 | 23 | 2 |
| neither | 706 | 205 | 182 | 79 | 46 | 41 | 31 | 28 | 11 | 66 | 14 |
| no note block | 228 | 135 | 38 | 13 | 8 | 16 | 5 | 5 | 3 | 2 | 1 |

- **Positioned spans (221)** are Novo Nordisk's shape, and Airbus's (cause 6). Each line of the page
  is one absolutely positioned span (`left`, `top` inline), and its cells are runs separated by
  spacer spans of stated width (`Net sales` · 289,456 · 271,764 · 215,098 · 19,608 …). The rows and
  their order can be recovered, and columns follow from the run order and the header lines. These
  are most of Denmark's and Norway's misses.
- **Neither (706)** is mixed. A sample of ten held:
  - single-segment prose with nothing to read (a North Sea producer, an Italian group);
  - tables tagged as bare text with the layout gone. Cloetta, Lundbeck and a Swedish property
    company read `Hyresintäkter 2 890 2 597 - - …`, where a space is both the thousands separator
    and the cell break, so the figures are ambiguous;
  - `div` layouts with no positions (Smiths Group, a Norwegian group).
  - **`div` layouts whose positions are CSS classes**, the pdf2htmlEX form (`<div class="t_4 m0_4
    h4_4 …">`), where the stylesheet giving each class its position is not inside the text block.
    Found 2026-12-06: **Lagercrantz's FY2026 report** (year to 2026-03-31) is filed this way. So
    are its FY2023 and FY2024 reports, and the reader places nothing from any of them. Its page
    therefore serves FY2025's five divisions beside financials for FY2026. The block alone cannot
    say where a cell sits; it would need the report's stylesheet, which the xBRL-JSON does not
    carry.
- A first count read this as 876 positioned blocks. That counted every block with no `<table>`,
  not every positioned one.

**The per-country skip audit (2026-11-28, version 3, 2,983 reports since FY2022).** By outcome:

| | GB | SE | FR | NO | NL | ES | IT | FI | DK | BE |
|---|---|---|---|---|---|---|---|---|---|---|
| reports | 812 | 512 | 417 | 233 | 218 | 211 | 210 | 126 | 124 | 104 |
| place a split | 339 | 197 | 250 | 72 | 116 | 80 | 44 | 55 | 53 | 37 |
| no note block | 141 | 38 | 18 | 13 | 5 | 3 | 7 | 16 | 8 | 5 |
| a block with no table left | 213 | 185 | 68 | 84 | 34 | 60 | 96 | 41 | 49 | 29 |
| every table skipped by kind | 25 | 1 | 9 | 6 | 10 | 11 | 7 | 0 | 3 | 3 |
| tables, none anchored | 94 | 91 | 72 | 58 | 53 | 57 | 56 | 14 | 11 | 30 |

Of the 75 reports whose every table was skipped, 10 place a split when the one `skip` heading is
switched off. About seven are right: WH Smith's four segments, Senior's Aerospace and Flexonics,
Arcadis's four divisions, JDE Peet's five regions, and Coloplast's FY2025 regions. Three are
wrong: Demant's product lines read as geography, a regions table mixing levels, and a French
cash-flow table. So the skip errs in both directions at about the same rate, on ~0.3% of reports.
The fix would be to scope the skip to the table the sentence introduces, not to drop it.

**Parity against the SEC (2026-11-28), read from this machine:**
- Shell FY2024-FY2025: segments (6) and regions (4) equal SEC's to the million, member by member
  (FY2025 266,886m). Shell's 8-line product split (257,352m, contract revenue only) is not read.
- TotalEnergies FY2024-FY2025: segments (6) and regions (5) equal SEC's, member by member
  (FY2025 201,196m).
- Novo Nordisk: nothing read (its block has no table, above).
- Sanofi, which holds no SEC split and so is ESEF's: one segment (`Biopharma`) and three regions
  summing to revenue (FY2025 43,626m).

## Version 15 (2026-12-29): nine more countries, and the revenue note

muffin-ingest#335, #336 and #337, muffin-deployment#672. Compared over the 3,697 reports on
disk, old reader against new: **1,075 splits gained, 71 changed, 5 no longer shown**.

- **Countries.** The index holds nine more that it still collects: Austria, Greece, Portugal, Ireland,
  Hungary, Luxembourg, Iceland, Lithuania and Cyprus. **Poland and Romania stop at 2022, Czechia at 2020**,
  and Malta, Germany and Switzerland are not in it at all.
- **The revenue note is read beside the segment note** (it was only a last resort) and gives the kinds of
  split the segment note leaves out. 210 companies gain a kind; a split by product goes from 82 companies to 235.
- **Countries under the segments' heading** no longer stand for the divisions (Sandvik, Holmen, Alleima,
  Cellnex): the note is read once more with every country's name known.
- Causes fixed on the way: names wrapped over several header lines (JD's `and Outdoors`), one table set as
  two (Bonheur, cause 12), the short list of country names (Swedish, Spanish, German, Greek, Hungarian).

**Of 229 sample reports of these countries, 143 place a split** (45 of 56 Austrian, 39 of 53 Greek, 13 of 26
Portuguese, 11 of 26 Icelandic). Still missed, each read in its report:

- OTP: the total of its segments is stated nowhere else;
- REN: tags no revenue, and its total row reads `GRUPO`;
- Altri: two markets over a total with no name;
- Sonae, Reitir and Arion: figures and headers sit in different columns;
- Eurofins, Kerry's 2024 report, Kingspan's 2022 one, Reinet, Cairn: not traced;
- Erste's older reports, set in a layout of their own;
- most reports of 2022: running text with no table at all.

## Version 16 (2026-12-30): notes printed as running text, and pages with text beside the table

Compared over the 3,697 reports on disk, old reader against new: **546 splits gained, 42 changed, 22 no
longer shown**, each of the 64 read by name. Reports with a split: 1,799 -> 1,975. Of 817 companies, 679 have
one in their newest report (652 before).

- **Running text.** A converted page can keep no mark of where a line ends. Its cells are counted out into rows
  under the header, and the figures judge the header: where the rows end in their total and no name says
  "total", a name begins with a figure, or a name breaks off (`Pohjois- ja`), every name is one column off and
  the table is left unread. Neste, Indutrade and Acciona added up perfectly with each region's figures under its
  neighbour's name.
- **Text beside the table** (Bavarian Nordic, Ambu, NTG, ALK): the page is parted into its columns first.
- **A header printed again** under a title or a new year begins the next table (Alfa Laval's orders, then its
  sales; Vicat's 2023, then 2022). With neither, it is the same table going on (Hikma).
- **A table taken for regions, of which nothing came**, is read as what the note is about: Hexpol's two divisions
  over its markets, Hydro's and Boliden's products. Only for a kind or a year the note does not state otherwise.
- Finnish headings and places; `25/26` as a year; a flow is never held to a balance-sheet figure (KBC 2022).

**Known, and left:** DFDS 2023 (`Division` for Logistics Division), Frasers 2023 (`(£’m)` for Oceania),
Matas (`sales` for Retail sales), Systemair and Scandic (names cut at a line's end), RCS 2024, Diös 2025 (its own
rounding is out by more than the bound), Tokmanni (one coarser list of countries). Joining columns until there are
as many as the header names was tried for Frasers, and broke three reports of 33 to mend one.

## Version 17 (2026-12-30): landlords, insurers, savings banks, and a year over two calendar ones

muffin-ingest#344, muffin-deployment#676. Compared over the 3,829 reports on disk: **303 splits gained, 47
changed, 18 no longer shown**, each of the last two read by name. Companies with no split in their two newest
reports: 115 -> 91 of 860.

- **What a company calls its top line.** A landlord tags its rents and an insurer its premiums. A split may now be
  held to either where no revenue is tagged that it comes to (never a bank's premiums: they are its insurance arm's).
- **A total nobody printed.** Norway's savings banks set net interest, net fees and net trading for each division and
  go on to the costs. The first rows are added up only where they come to the figure the report tags.
- **A revenue row over its parts** (Clas Ohlson, Thule), **two years side by side** under the same names (Jyske), a year
  with its own names over it (Sparebanken Vest's 2024 had stood one name off), `Year ended` or a unit over every column.
- **What rounding explains.** A table's own printed total may miss its parts by three standard deviations of one
  rounding a part. The old bound, 0.05%, refused any split of 500 m that missed by one.
- **`2023/24` is the year ending in 2024.** It was read as 2023: Colruyt's 2023/24 figures were served as the year
  before.
- **A split must be of the company's size.** Each total was set against the largest top line its report tags, over
  6,800 splits: every one under a tenth was wrong (PostNL's other income, Renault's, Balfour Beatty's), one of Aegon's
  was a million times too large, and the smallest right one stood at 0.17. Limits: 0.15 to 1,000; 0.3 in the revenue note.
- **In the revenue note only a tagged total counts**, table by table: Hydro's sales before its price hedges are no
  figure of its accounts, and read first they left the note with no split.
  (muffin-ingest#345: a year the report tags no top line for is held to the nearest that it does.)
- No parts of a company: how long leases still run, what insurance revenue is recognised for, opening balances, a
  figure and what was added to it, rents beside their own discounts.

**Known, and left** (each opened): Unicaja (one segment), SEB (its rows stand one label off), Almirall (its columns
have lost their names), British Land and Landsec's newer reports (rents by share of joint ventures), Hufvudstaden (three
revenue rows, one a business), SOL (percentages between the columns), Nord-Norge (the names stand in a line over the
table), IG Group, TBC, Mediolanum. Most of the other 80 tag no note a machine can read (Intesa, Aviva, Industrivärden,
Sofina), or the index stopped at 2022.

## What to do

- Read Schneider's FY2024 block with the per-table dump to see which rule misses (cause 1).
- Cause 3 would need a region-then-country reading of one grid; only worth it if the first drain
  shows the shape is common.
- Cause 4: offer the derived target whenever a line holds an adjustment, and let the partition
  search choose; gate over the drained reports first.
- Causes 8 and 10: a subtotal member between segments and the total. Measure how many reports
  carry one before writing the rule, since `segment_member_class` already names subtotals for SEC.
- ~~A positioned-line reader for the 221 positioned blocks.~~ **Built 2026-11-28** (version 3,
  muffin-ingest#215, muffin-deployment#563), as the user decided. Gate over 3,681 held reports:
  FY2022+ reports placing a split 1,111 -> 1,249, 288 gained, none lost or changed; DK 16 -> 53 of
  124, SE 168 -> 196, NO 52 -> 71. Of the 221 positioned blocks, about half now place a split.
  Still missed among them: wrapped header stacks a column off (Rockwool's `segment`, JD's
  `and Outdoors`), and Airbus, whose rebuilt tables anchor nothing. The bare-text tables are
  ambiguous where a space is the thousands separator; leave them unless a rule can be proven on
  the figures adding up.
- ~~A label set in its own taller row beside unlabelled figures~~ (GN Store Nord's regions, filed as
  geography with the divisions' values). **Fixed 2026-11-28** in version 4 (muffin-ingest#217,
  muffin-deployment#565): a label-only line pairs with the nearer adjacent unlabelled figure row
  within one line height. Gate: placing unchanged at 1,249, 3 gained, 1 lost (an Italian 2023
  geography read right by accident), 5 changed.
- ~~Business divisions filed as geography~~ (66 of 1,231 FY2022+ geography splits held not one place:
  Lagercrantz, SSAB, Saab, Addtech, Essity…). **Fixed 2026-11-28** in version 5 (muffin-ingest#218,
  muffin-deployment#566): a geography table with not one place in any reading is refused. Gate: 41
  removed, 24 replaced by real geography, 19 gained, 41 regional segments moved to geography,
  placing 1,249 -> 1,242. Still open from it: in two filers a regional-segments table takes the
  geography axis ahead of a finer country table, and the place vocabulary names few countries in
  Swedish and Spanish (`Frankrike`, `Tyskland`, `Kanada`), which matters wherever a rule needs MOST
  members to be places.
- After the drain, count `no_anchor`, `no_kind` and `no_note` by country and language before
  writing any other new rule.
- Footnote digits: strip a trailing ` 1`..` 9` only where the table carries a matching footnote.

## Done when

Each cause is either fixed and gated over the drained reports, or recorded as a decision not to.

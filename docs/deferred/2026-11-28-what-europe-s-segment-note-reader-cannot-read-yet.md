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

**THE LARGEST REMAINING CAUSE IS A NOTE WITH NO `<table>`, not a table rule.** Split by outcome, the
2,280 FY2022+ reports in the v2 gate read:

| | Reports | GB | SE | NO | DK | BE | IT |
|---|---|---|---|---|---|---|---|
| place a split | 878 | 321 | 172 | 58 | 16 | 29 | 10 |
| no note block | 227 | 135 | 38 | 13 | 8 | 5 | 1 |
| **a block with no `<table>`** | **876** | 217 | 225 | 124 | 92 | 52 | 42 |
| tables, none read | 299 | 104 | 65 | 31 | 1 | 18 | 12 |

(The placed count comes from this split's own predicate, so it reads 878 where the PR counted 806
of 2,146.) Novo Nordisk is the example: its block is 2,212 `<span>`s. Each line of the page is one
absolutely positioned span (`left`, `top` inline), and its cells are runs separated by spacer spans
of stated width (`Net sales` · 289,456 · 271,764 · 215,098 · 19,608 …). The rows and their order can
be recovered; a column follows from the run order and the header lines. This is Airbus's shape,
which cause 6 recorded as "not read, by design". At 876 reports it is the main reason Denmark and
Norway read so little.

**Parity against the SEC (2026-11-28), read from this machine:**
- Shell FY2024-FY2025: segments (6) and regions (4) equal SEC's to the million, member by member
  (FY2025 266,886m). Shell's 8-line product split (257,352m, contract revenue only) is not read.
- TotalEnergies FY2024-FY2025: segments (6) and regions (5) equal SEC's, member by member
  (FY2025 201,196m).
- Novo Nordisk: nothing read (its block has no table, above).
- Sanofi, which holds no SEC split and so is ESEF's: one segment (`Biopharma`) and three regions
  summing to revenue (FY2025 43,626m).

## What to do

- Read Schneider's FY2024 block with the per-table dump to see which rule misses (cause 1).
- Cause 3 would need a region-then-country reading of one grid; only worth it if the first drain
  shows the shape is common.
- Cause 4: offer the derived target whenever a line holds an adjustment, and let the partition
  search choose; gate over the drained reports first.
- Causes 8 and 10: a subtotal member between segments and the total. Measure how many reports
  carry one before writing the rule, since `segment_member_class` already names subtotals for SEC.
- A positioned-line reader for blocks with no `<table>` (876 reports): one row per absolutely
  positioned span, cells as the runs between spacers. The user decides whether to build it.
- After the drain, count `no_anchor`, `no_kind` and `no_note` by country and language before
  writing any other new rule.
- Footnote digits: strip a trailing ` 1`..` 9` only where the table carries a matching footnote.

## Done when

Each cause is either fixed and gated over the drained reports, or recorded as a decision not to.

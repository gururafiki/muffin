# Every segment figure is kept and shown

Planned 2026-12-06. Extends Phase 6c ([more segment sources](2026-11-26-more-segment-sources.md)).
Follows from the bank note's SEC half ([bank note](../deferred/2026-11-28-a-bank-s-segment-split-is-its-total-income.md))
and [filer-defined segment axes](../deferred/2026-12-06-filer-defined-segment-axes.md).

## Why

The segment readers decide what a served split is, and today they also decide what is kept. A
figure that does not fit a split is dropped, and nothing ever shows a figure that was kept but not
placed. The user's rule (2026-12-06): every figure that may carry relevant information is stored
and displayed, even when it does not add up and even when the reader cannot work out what it is.
A rule may decide the split; it never decides what is kept or seen.

## Decisions (the user, 2026-12-06)

| # | Topic | Decided |
|---|---|---|
| 1 | Filer-defined axes | Curate axis by axis. Adopt all 14 measured rows: Santander, SAP, Pearson, Braskem, BAT, Wipro, Hexcel, Becton Dickinson, TE, Huntington Ingalls, Wheaton, Energy Fuels, Osisko, BeOne |
| 2 | Basis | The reported basis where a filer tags several (SAP actual currency, BAT reported, Hexcel by customer location) |
| 3 | What is kept | Every dimensioned figure of a segment metric, including those with no segment axis (major customers, acquisitions, legal entities, related parties, equity investees) |
| 4 | Storage | Widen `market.security_segment` with the figure's other dimensions in its key |
| 5 | Display | A collapsed "More from the filing" table under Business lines, per year, marked as not part of the split |
| 6 | Regulators | The XBRL lanes first (SEC, DART, NSE); the note readers' unplaced tables (EDINET, ESEF, CNINFO) next |

The straddle (Santander FY2025) is still resolved for the split: when a one-kind subset reconciles,
it is preferred over a larger mixed one. Everything else of that year is kept and shown (decision 3).

## Measured (2026-12-06)

Over each SEC filer's newest held annual instance, read-only (2,385 filers):

| Figures of a segment metric with a dimension | Count | Filers |
|---|---|---|
| Considered by the reader | 105,055 | 1,818 |
| — served-eligible (partition > 0) | 81,463 | 1,687 |
| — stored at partition 0, shown nowhere | 15,007 | 1,108 |
| Never stored: a segment axis plus an unknown standard axis | 15,804 | 642 |
| Never stored: a segment axis plus a filer-defined axis | 2,264 | 61 |
| Never stored: a pinned qualifier on another member | 705 | 46 |
| Never stored: three or more segment axes | 769 | 22 |
| Never stored: no segment axis (customers, acquisitions, entities…) | 28,018 | 1,853 |
| Qualifier-only totals (eliminations and the like) | 8,759 | 830 |

So keeping everything adds about 66,000 rows to the newest reports' ~96,500 (+68%). Across all
regulators, 323,203 unplaced rows are already stored and shown nowhere. `security_segment` holds
2.76 M rows in 1.2 GB; its primary key is
`(security_id, axis, member_code, parent_key, metric_code, period_type, period_ending)`.
17 views depend on it. `/mnt/data` has 89 GB free.

Raw holds about 44,800 SEC instances, against ~233,000 SEC accounts filings already read.
It also holds 12,905 DART documents and 656 NSE documents.

## Data model (muffin-deployment)

Expand only; today's meaning is kept for every existing reader.

- `security_segment.qualifiers text not null default ''`: the figure's dimensions beyond its axis
  and parent, as sorted `axis=member` pairs joined by `;`. `''` is today's row.
- The primary key gains `qualifiers` as its last column. The new unique index is built in its own
  migration (a SHARE lock: writes wait, reads do not; 15.4 s measured), then the constraint is
  swapped with `add constraint … primary key using index` (a catalogue change once every column is
  NOT NULL, as `security_statement`'s provider key was on 2026-10-25).
- **Every served reader filters `qualifiers = ''`**:
  - `security_segment_latest`, `_current`, `_detail` and `_spine`;
  - `derive_segment_classification`, coverage, the reconcile guard, and the Grafana segment panels.

  A guard test inserts a qualified row and asserts that no served view changes. The test is
  mutation-proven per view.
- A qualified row is never placed: `partition_id = 0`, and `reconciled_to` is null.
- New serving view `market.security_segment_other`: per security, the figures not part of a served
  split (qualified, or unplaced at partition 0), for the newest three fiscal years, with readable
  labels:
  - each axis's kind where known;
  - `segment_member`'s label;
  - otherwise the member's local name.

  Timed as anon against the 2,000 ms budget. A materialised twin follows if it cannot meet it.
- The 14 filer-axis rows in `segment_axis`, and Santander's GrossProfit fallback in
  `segment_total_concept`. The fallback is scoped to banks through new columns `sic_from` and
  `sic_to` (null means every filer), set to 6000-6099.

## Library (muffin-ingest)

- `SegmentFact` gains `qualifiers: str = ""`.
- `segment_facts_from` keeps every dimensioned fact of a known concept:
  - **Unchanged:** facts on one or two segment axes with no other dimension, which are partitioned
    as today.
  - **Kept with qualifiers:** facts with an unknown axis, or a pinned qualifier on another member.
    Their segment axis (or axes) is the row's axis and parent; the rest become the qualifiers.
  - **Three or more segment axes:** the finest is the axis and the next the parent; the rest become
    qualifiers.
  - **No segment axis:** the dimension that sorts first becomes the axis; the rest become
    qualifiers.
  - **Qualifier-only totals:** the qualifier axis becomes the axis.

  None of these take part in partitioning, so no split we serve today changes because of them.
- The partition search prefers a one-kind subset when one reconciles. The kinds are `country:`
  and resolved geography members on one side, the rest on the other. Mixed subsets remain the
  fallback.
- `segment_facts` accepts a `total_income` split from a fallback. A fallback concept applies only
  inside its SIC scope; the filer's SIC is passed from stage 2.
- `segment_tables.file_filing` keys on `qualifiers` too, in the conflict key, the dedupe key and
  `HELD_BY_NEWER`. Retraction per accession is unchanged, so a re-read drops what it no longer
  produces.
- DART and NSE use the same `segment_facts`, so they gain the same behaviour.

## Back-fill

A filing gains its qualified figures only when it is read again from raw. **Decided (the user,
2026-12-06): raw now, history paced.**
- First, re-read everything raw holds: SEC, DART and NSE, with no request.
- Then re-fetch the rest of SEC's history (~190,000 filings, ~380,000 requests, ~25 GB of raw)
  as a low-priority backfill on the `sec` pool that yields to the daily waves. That is about two
  weeks at a paced rate, with a deferred note to follow the drain.

## UI (muffin-ui)

A collapsed "More from the filing" table under Business lines, read from
`security_segment_other`:
- one block per fiscal year, newest first;
- rows grouped by axis;
- each row shows its member labels and qualifiers, the metric and the value in the filing's
  currency;
- a line says these figures are not part of the split above.

Nothing renders when there are none. Rendered against live data for Santander (its countries and
basis), Toyota (intersegment), TE (end markets) and Apple (a company with few such figures).

## Verification

- Gate over every held SEC instance, before and after. Every served split must be unchanged,
  except for:
  - the adopted filers' gains;
  - the one-kind preference's changes, each read by eye.
- Replay on the node, with mutations, for each served view's filter.
- Measure `refresh_segment_spine` and `coverage` against their bounds, since the table grows.
- Anon latency for the new view.

## Rollout

1. Schema expand: the column, the key swap, the readers' filters, the 14 axis rows, the scoped
   fallback and the new view. Deploy before the library ships, so the column exists and
   defaults to `''`.
2. Library and project: keep every figure, the one-kind preference, the total-income fallback.
   Gate, PR, roll.
3. Back-fill, as decided.
4. UI: the table, rendered against live data.
5. Notes readers next: EDINET, ESEF and CNINFO's unplaced tables.
6. Docs, skills, memory.

## As built — step 1 (2026-12-06)

**The key swap needed the live writer to change first.** `on conflict (seven columns)` matches no
index once the key has eight, so the writer then running would have failed on every segment write
between the deploy and the next roll. muffin-ingest#236 makes `writers.upsert` accept
`constraint=` and the segment writer name `security_segment_pkey`, which matches before and after.
Rolled 13:12 UTC, before the deploy. Order: #236 roll → schema deploy → library roll → axis rows.

**muffin-deployment, three files:**
- `…130000`: the column (0.38 s), the check `security_segment_qualified_is_never_placed`
  (`qualifiers = '' or (partition_id = 0 and reconciled_to is null)`, `not valid`), and
  `segment_total_concept.sic_from`/`sic_to`. The check makes every reader of `partition_id = 1`,
  and of `reconciled_to`, free of qualified rows by construction, so only the readers of every
  partition need a filter.
- `…130100`: the eight-column unique index (15.4 s under SHARE), the check validated (4.0 s), and
  `analyze` of the new column. Without statistics the planner estimates `qualifiers = ''` at 0.5%
  of rows rather than 100%, which is how a filter once flipped `price_series`' plan.
- `…130200`: the swap; `security_segment_latest` filtered INSIDE its ranking (every served view
  reads it); `sample_universe`'s company count and the Grafana panel "Companies with a business-line
  breakdown" keep their meaning; the new `security_segment_other`.

**`security_segment_other`** ranks the filing over every row of the period, placed or not, and
only then drops the placed ones. Ranking only the unplaced rows would surface an older filing's
unplaced member for a period a newer filing restated, beside the split that replaced it. It also
shows the alternative splits at partition 2+ (44,175 rows), which no page serves. Measured on
production with a stand-in column, rolled back: 1–12 ms per security through
`security_segment_lookup_idx`; Apple 8 rows, Toyota 7, Santander 12, TE 12 before any back-fill.

**The 14 axis rows and the scoped GrossProfit row wait for the library.** The live library reads
`segment_axis` whole and `segment_total_concept` without the SIC scope, so shipping the rows first
would apply them unscoped and ungated. They ship after the library rolls, once the gate has read
them.

**Guard:** `tests/a-qualified-segment-figure-is-kept-and-never-served.sql`. Ten mutations, each
caught for its own reason: latest unfiltered, filtered after ranking, the check dropped, `_other`
ranking only the unplaced rows, without the three-year bound, unranked, dropping partition 2+,
ranking without `qualifiers`, the company count including qualified-only companies, and the old
key. The first replay failed on the fixture itself (two rows sharing a key the accession is not
part of), and every mutation then read "caught" for that reason; the clean run is read first.

## As built — step 2 (2026-12-06)

**muffin-ingest#237, rolled 19:59 UTC.** Every dimensioned figure of a segment metric is kept,
with its other dimensions in `qualifiers`, at partition 0. The split itself is placed as before,
apart from the one-kind preference.

**The gate caught the first one-kind rule.** It was run over every instance raw holds (44,837
SEC, 11,430 DART, 10 NSE), with the running library against the branch.
- **The first rule changed 42 documents, 35 of them by replacing an EXACT mixture.** Grainger's
  reportable segments (U.S., Canada and Other businesses, the first two resolving to countries)
  became "U.S. and Canada" and Other. Hyster-Yale's regional segments became its business lines.
  ConocoPhillips' became a half-percent accident (Lower 48 without Alaska).
- **The rule as shipped:**
  - it replaces a mixed split only when the mixture misses its total;
  - only with a one-kind subset that states the total to a hundredth of a percent;
  - business lines first, since they are what the axis is for and what other metrics follow
    (Zebra's two segments carry its operating income, its four regions revenue alone).
- **Re-gated, 4 documents move, each read by eye:**
  - Plexus FY2019: the old split counted "Americas" twice; now its three regions, exact.
  - Zebra Q3 2018: a mixture 0.46% off becomes its two segments, exact.
  - Zebra's FY2014 report (2012–13): a mixture becomes its four regions, exact.
  - NXP's FY2012 report (2010–12): one inexact mixture becomes a partial country split, in years
    later filings restate.

**muffin-deployment#581, deployed 20:14 UTC.**
- The 14 axis rows and SEC's bank GrossProfit row.
- `security_segment_other` per fiscal year: annual figures, and instants dated on one of the
  company's annual period ends, within 35 months. Rendered against production, Chevron's 10-Q
  assets had made one year four blocks, and Apple showed a fourth year.
- SEC's parser to 21.
- With and without the 14 rows: 91 documents move, all the 14 filers', placing 3,310 more rows and
  losing none. Wipro's two operating-income lines keep their values and reconcile to the
  reported-basis total.
- Replay: 147/147 tests and 7/7 mutations. Three existing tests had assumed a SEC version, the
  metric's only referrer, and a revenue-only fallback list.
- `security_segment_other` reads 55 ms as anon.

**What the gate counted.** The held SEC documents store 1,745,057 rows where they stored 1,095,814.
DART's store 478,173 where they stored 34,378: Korean reports state each segment metric for the
consolidated group and for the parent alone, on `ConsolidatedAndSeparateFinancialStatementsAxis`,
and both are kept.

## As built — step 3, under way (2026-12-06)

- **The first sensor wave after the bump held `sql` at priority 0**: 58 runs at 20:30, tying with
  `nightly_prices` in creation order. They were re-tagged −1 by hand, and muffin-ingest#240
  (rolled 20:46) makes every above-the-bound wave carry `FLOOR_LANE`.
- **The raw re-read** is backfill `qvxhjpev`: 3,853 filers, `budget_bytes=0`, priority −1.
- **Decided the same evening (the user):**
  - DART's and NSE's histories are fetched again too: muffin-deployment#582, both parsers to 21.
    Raw held only 14 of NSE's 6,504 instances.
  - SEC's instance lane takes CNINFO's 5xx rule: muffin-ingest#241. Each of the first three runs
    had stopped at its first 504, and Flowserve's `index.json` draws SEC's own 504 every time.
- The drain is followed in
  [every SEC filing is read again](../deferred/2026-12-06-every-sec-filing-is-read-again.md).

## As built — step 4 (2026-12-07)

muffin-ui#148 (merged as 6c288c6, live 12:26 UTC). The rule lives in a pure module, `segment-other.ts`, which groups
figures by fiscal year and dimension and never totals them. `scripts/segment-other-check.ts` drives
it offline. The section is collapsed and renders nothing when a company has no such figures.

Rendered against live data before the merge:

| Company | Figures | What the table holds |
|---|---|---|
| Santander | 292 | the split stays its six business lines; under it, countries, legal entities, currencies, goodwill by cash-generating unit, liquidity-risk and collateral breakdowns |
| Toyota | 70 | each segment's intersegment revenue, the elimination, external revenue by country and by customer location, unallocated assets |
| TE | 24 | the end markets are the split; the regions show as another split the filing states, beside the Richards Manufacturing acquisition and two scenario adjustments |
| Apple | 15 | corporate non-segment figures, and the Product subtotal of the split's own lines |

- **The render found one defect, fixed in the same PR.** `us-gaap:CorporateNonSegmentMember`, which
  most US filers state, read "Corporate Non", because `memberLabel` strips a trailing `Segment`. It
  now keeps it after `Non`. The added check fails when the fix is reverted.
- **Left as it is:** a member code with an uppercase run (`IFRSUncollateralized` in Santander's
  qualifiers) stays joined. `dimensionLabel` splits such runs; `memberLabel` cannot, because that
  rule turns `IPhone` into "I Phone".
- **Santander's table is long** (292 figures over its three years). That follows the user's rule
  that every relevant figure is shown, and the table stays collapsed until opened.

## Step 5, decided (2026-12-07)

The note readers already keep the lines they read and cannot place. They drop whole tables: EDINET
about 86,000 of 150,834 in its segment notes, ESEF about 17,000 of 19,742. Decided (the user):
- figures whose metric, unit and year the reader can tell are stored as figures;
- every other table is stored as the filing printed it, text tables included;
- the reader gaps the measurement found are fixed first.

Followed in [the note readers keep every table](../deferred/2026-12-07-the-note-readers-keep-every-table.md).

## As built — step 5 (2026-12-07 to 12-12)

**First pass (2026-12-07):** muffin-ingest#242, muffin-deployment#583 and #584, muffin-ui#149.
- Two reader gaps were fixed: a unit stated in the header (Japan Tobacco, Sumitomo, ANA), and a
  total found by the tag of the line's own metric (Orkla), read only after every other table.
- Every table of a note is stored as printed, in `market.segment_note_table`.
- The stock page shows the newest note's tables in "Tables from the segment note".

**Second pass (2026-12-12):** muffin-ingest#243, muffin-deployment#585, muffin-ui#150. The first
week of keeping every table, and the user's decision that a read table's other lines are kept too
([note](../deferred/2026-12-12-a-read-table-s-other-lines-are-not-shown.md)), gave:
- **A Japanese table whose own header names 報告セグメント is no geography table.** Japan
  Tobacco's FY2025 split was refused: a cluster definition above it, 「Western Europe:西欧地域」,
  read as a region heading. A product heading and a skip keep their tables (the first version cost
  three filers their product splits in the gate).
- **A revenue or total-income split of a total of zero or less is kept but not placed.** SEC's
  reader has had this rule since 2026-11-21. Quilter's FY2022 split of −3,527 m failed
  market-verify on 12-10.
- **A line's printed total names its figure before the members' sum does.** Kansai Paint's FY2018
  depreciation was dated FY2019 through an unrelated tax figure of 13,172. The rule needs the
  members to reconcile to that figure too, and it is skipped in a line of side-by-side periods,
  where the last total is another year's.
- **Every adjustment column or row, and every line whose metric is known but that matches no tag,
  is kept as an unplaced figure.** The second kind is dated by its table. These figures never decide
  which way a table is read.
- **Read tables are served as printed too**, labelled "Read into the figures above", so rows with
  no metric code (intersegment revenue, impairment) are on the page.
- **Capex is read with 「および」 as well as 「及び」.**

The gate over every held report (29,688) against the running reader:
- **Changed:** EDINET 17,701 reports changed and 8 gained a split; ESEF 230 changed and 1 lost
  (Quilter's, kept as printed).
- **Added:** 2,266 figures newly placed in 182 reports, and 197,601 kept unplaced, 132,957 of them
  調整額 columns.
- **Removed:** 26 figures, all explained.
- **Year moves:** 148 figures change year. The same filer's other reports corroborate the new date
  165 times and the old one 4 times, and those 4 are the old reader's repeated error.

It took three gate rounds. Each round found something the tests could not:
- the product tables;
- the side-by-side periods;
- the kept figures voting on orientation.

**Left:** E00250 (Daiichi Kensetsu) is read as a product split of its construction segment, with
不動産賃貸 at 0, because a nil cell counts as a member when the two readings are compared. That is
the running reader's behaviour and stays so; whether a nil cell should count is for the next reader
round. Next for step 5: the Nordic vocabulary (`elimine- ringar`, `konsern`, `yhteensä`), now that
an elimination keeps its figure, then CNINFO's skipped groups.

## As built — the second revenue line (2026-12-13)

**The user's decision: "Separate metric".** Some note tables print revenue twice per segment, once
from external customers and once with sales to the other segments included. Examples are Toyota's
計, and Mondi's and Aena's segment revenue before eliminations. The reader serves one line per
(metric, period), so the other line was lost. It is now stored as
`revenue_including_intersegment`.

- **Model:** the metric row (muffin-deployment#591). The facts sit at partition 0, so they never
  compete with the served split, and they reach "More from the filing" through
  `security_segment_other`. The label is "Revenue incl. intersegment sales" (muffin-ui#151).
- **Reader (muffin-ingest#250):** a line counts as the served line's total only when:
  - it has the same members, none smaller and one larger; or
  - for Toyota's rows, it equals the two lines above it added, to the unit.

  One second line is kept per period, with its adjustments.
- **Gate over every held report:**
  - EDINET 25,991: 14,232 gain the metric (128,046 facts), and no served fact changes.
  - ESEF 3,697: 226 gain it (1,959 facts).
- **Two defects found by the first gate run, both fixed in #250:**
  - A second line from a table the first-table rule drops (Seven & i's segments by location) now
    leaves with that table's revenue.
  - A list of note numbers no longer sets a table's number convention. Aker Solutions' operating
    income had been served at 931 bn NOK for 931 m.
- **Re-read:** EDINET → 10 and ESEF → 9 (muffin-deployment#592), after the roll at 12:44 UTC.
- **Left:** Aker's FY2022 report, and EDINET splits served from a mostly-zero line. See the note's
  § Third pass, Aena.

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
- The primary key gains `qualifiers` as its last column. The new unique index is built
  `concurrently` in its own migration, then the constraint is swapped with
  `add constraint … primary key using index` (a catalogue change once every column is NOT NULL,
  as `security_statement`'s provider key was on 2026-10-25).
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

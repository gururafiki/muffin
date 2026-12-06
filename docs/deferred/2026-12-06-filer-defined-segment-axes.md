# Filer-defined segment axes

Created 2026-12-06 · Found while measuring Santander for the bank note · Status: **decided 2026-12-06, not built** (curate the family axis by axis; all 14 adopted, reported
basis; keep and show everything else)

## Why

The SEC segment reader keeps a fact only when every axis on its context is in
`market.segment_axis`. An axis the filer defined itself blocks the fact. Santander's segment
`GrossProfit` all carries `san:SegmentItemsAxis = UnderlyingProfitItemsMember`, so its business lines
are never read ([bank note](2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).

Asked whether that generalises (the user, 2026-12-06), I measured each SEC filer's newest held
annual instance, read-only: 2,385 filers of 3,404 (1,019 hold no annual instance in raw).
- **60 filers, 66 axes**: segment facts of a concept the reader knows are blocked only by a
  filer-defined axis. Santander is not counted, because GrossProfit is not a concept the reader
  reads, so the family is at least 61.
- **Standard axes block facts too** (239 axis-filer pairs, led by `srt:MajorCustomersAxis`), and
  most of them must stay blocked: a major customer's revenue is not the company's. Not in scope.
- **No single treatment is safe.** Open qualifiers for every unknown axis would gain 16 filers and
  change 58 existing splits. Pinning each filer axis automatically gains 32 revenue splits, many of
  them wrong: external-versus-intersegment pseudo-splits (Toyota, BCE), and one metal's streams
  (Wheaton). 21 trials would also change a split we already serve.
- **Santander's FY2025 straddle**, countries mixed into its business split on one axis, appears in
  no other filer.

So each axis gets its own row in `segment_axis`: a qualifier pinned to a member, a segment axis of a
kind, or nothing. A filer's prefix makes the row effectively its own. That is the mechanism the
standard axes already use.

## Proposal: adopt 14 (13 of the 66 measured, plus Santander), each with the gain it showed

Only rows that change something measured. A row no filing reads differently with is decorative.
"Gain" is the newest year's revenue split the trial added with no existing split changing. Each
row is re-measured in the gate before shipping, with its final kind and priority.

| Filer | Axis | Proposed row | Gain shown | Check before shipping |
|---|---|---|---|---|
| Santander | `san:SegmentItemsAxis` | qualifier, pinned `san:UnderlyingProfitItemsMember` | business lines as `total_income`, FY2022-24 exact; FY2025 straddles | needs the GrossProfit fallback scoped to SIC 6000-6099, and a partition preference for a reconciling single-kind subset (below) |
| SAP | `sap:IfrsScenarioAxis` | qualifier, pinned `sap:ActualCurrencyMember` (constant currency is a restatement) | FY2025 segments: Applications, Technology & Support €32,847 m, Services €3,953 m | the split reconciles to reported revenue |
| Pearson | `pso:ContinuingAndDiscontinuedOperationAxis` | qualifier, pinned `pso:ContinuingOperationMember` | FY2025 geography: US $2,400 m, UK $510 m, Asia Pacific $354 m… | |
| Braskem | `bak:SegmentConsolidationItemAxis` | qualifier, pinned `bak:ReportingSegmentsMember` (as `SegmentConsolidationItemsAxis` is pinned) | a FY2025 business split | read the revenue values, not only the gain |
| BAT | `bti:OperatingSegmentBreakdownAxis` | qualifier, pinned `bti:ReportedMember` (the reported basis; adjusted is the company's measure) | regional segments (the held instance is FY2021) | newer filings |
| Wipro | `wit:SegmentConsolidationAxis` | qualifier, pinned `ifrs-full:OperatingSegmentsMember` | geography FY2022 | pinning `ITServicesMember` instead changes existing splits: refused |
| Hexcel | `hxl:NetSalesAxis` | qualifier, pinned `hxl:SalesByPlaceProductDeliveredMember` (customer location, the convention) | geography FY2023 | |
| Becton Dickinson | `bdx:OrganizationalUnitAxis` | business, nested under its segments | 8 units FY2026 (Medication Delivery $4,711 m…) | |
| TE Connectivity | `tel:IndustryEndMarketAxis` | product, nested under its segments | 8 end markets FY2026 (Automotive $7,523 m…) | |
| Huntington Ingalls | `hii:MajorProgramsAxis` | product | 7 programs FY2025 (aircraft carriers $3,390 m…) | |
| Wheaton Precious Metals | `wpm:MineralStreamInterestsAxis` | product (by metal), never pinned | revenue by metal FY2025 | pinning one metal reads gold alone as the company: refused |
| Energy Fuels | `efr:RevenueTypeAxis` | product | uranium $48.2 m, heavy mineral sands $15.8 m… FY2025 | |
| Osisko Gold Royalties | `or:CategoriesOfRoyaltyStreamsAndInterestsAxis` | product | royalties $177.3 m, streams $100.1 m FY2025 | |
| BeOne Medicines | `bgne:ProductNameAxis` | product (by drug) | Brukinsa, Tislelizumab… (the held instance is FY2020) | newer filings |

## A family decision: external versus intersegment revenue

Toyota (`tm:RevenueFlowAxis`), BCE, Ecopetrol, Miniso, Zegna and Auna tag each segment's revenue
twice, from external customers and from other segments. Pinning "external" would replace splits
served today (every trial changed 2-3). Which one a page should show is a question of its own:
today's splits mostly reconcile through an elimination line.
**Proposed: leave these six blocked for now**, with this note as the record.

## Skip (47 axes), by reason

- **Not a split of the company** (revenue by contract or accounting type, or a partial line):
  HII contract type, SAIC contractor, STAAR consignment, Solid Power, Okeanis lease components,
  Peoples Bancorp fee types, MillerKnoll performance obligations, Sinopec Shanghai timing.
- **Assets, projects, mines, CGUs and grants** (no revenue split): Pan American Silver, AngloGold
  (two axes), Woodside, ATN grants, South Bow, CCC, ICL segment assets, Ecolab fixed-currency
  adjustments, Marriott Vacations, Manulife.
- **Milestones, collaborations, related parties**: Incyte, LENZ, Nanobiotix, EHang, Red Rock.
- **Expense and adjustment axes**: Dr Reddy's, IHG exceptional items, Adecoagro (four axes),
  ONEOK and Sturm Ruger intersegment, RPM's non-US member, SES's year members (a member per year
  cannot be pinned).
- **Segment-like, but nothing measured changes**: BMO, CIBC, Fairfax, Lufax, GM, Fortive,
  TransDigm, F5, Full Truck Alliance, Thomson Reuters, GSK, China Southern, Zegna's countries.
  They would be rows no filing reads differently with today. GSK and Full Truck Alliance serve no
  split at all, but for another reason than this axis; each is worth its own look.

## Santander's straddle

With its axis pinned, Santander's FY2025 partition search keeps a 13-member mixture of seven
countries, five business lines and three others. It sums within 0.27% of the total, while the six
business lines alone reconcile exactly. The narrow fix is a preference inside `assign_partitions`.
When a subset whose members are all of one kind also reconciles, prefer it over a larger mixed
one. The kinds are `country:` and resolved geography on one side, the rest on the other. Gate it
over every held SEC instance: a split changes only where such a subset exists.

## Decided (the user, 2026-12-06)

- **All 14 rows** are adopted, each re-measured in the gate.
- **The reported basis** wherever a filer tags several: SAP actual currency, BAT reported, Hexcel by
  customer location. Santander has only its underlying basis.
- **Nothing is dropped.** On the straddle and on external versus intersegment revenue, the user
  answered that every row which may carry relevant information is kept and displayed, even when it
  does not add up and even when the reader cannot work out what it is. So the six external and
  intersegment filers are not left blocked: both figures are stored and shown. Santander's countries
  are shown beside its business lines, not lost to the split. How that is stored and shown is
  being decided next, sized by a measurement of what the reader drops today.

## What to do

1. The user reviews this list.
2. Migration: the adopted `segment_axis` rows, plus the scoped GrossProfit row for Santander, with
   a guard test.
3. Library: `segment_facts` accepts a `total_income` split from a fallback, and applies a fallback
   concept only to filers inside its SIC scope. Add the single-kind preference.
4. Gate over every held SEC instance, before and after. Every changed split is read by eye.
5. A targeted re-read of the adopted filers' filings.
6. Measure: each adopted filer's served split, and nothing else changed.

## Done when

The adopted filers serve their splits, the gate shows no other change, and the skipped axes are
recorded here with their reasons.

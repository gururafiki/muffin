# Business lines: what a split is

Read this before working on: the XBRL segment parser, reconciling a split, the segment views, comparing lines across companies.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **ONE OVERSIZED DOCUMENT WEDGED A RESOURCE FOR TWO DAYS, AND A KILLED WORKER IS NOT A FAILED
  ONE.** `security-segments` parsed nothing from 2026-08-30 08:22 to 09-01: the supervisor killed
  the worker on every firing in under two seconds, **even with a page of ONE**. The filing at the
  head was American Electric Power's 2015 10-K — `aep-20151231.xml`, **127.72 MB**. A JS string is
  UTF-16, so the text alone is ~256 MB against a 256 MB worker before parsing. Utilities tag every
  subsidiary and sit far outside the measured range (AAPL 0.74 MB, AMZN 1.98, Cemex 6.53, Diageo's
  20-F 10.92 — the largest known to parse). **It was a PERMANENT head-of-line block**: a filing is
  stamped `segments_parsed_at` only after a successful parse, and a killed worker does not throw,
  it DIES, so nothing is stamped and the same document returns at the head for ever. Second
  head-of-line block in this resource after the depth-first ordering. The size was in `index.json`,
  which `findInstanceUrl` already fetches and was discarding — gated at 32 MB, with a second
  `Content-Length` gate for the HTML-index fallback that carries no size, and counted as
  `tooLarge` rather than `noInstance` because a refusal and an absence are different facts.
- **CAPABILITY IS NOT A PROPERTY OF COUNTRY, AND "HAS A CIK" IS NOT "CAN HAVE SEGMENTS".** The
  coverage model keyed on the CIK, which is the same question only while SEC is the sole source —
  and DART is measured viable through the same parser. Measured 2026-08-29, the reach is:
  **China 2,325 equities / 14 SEC-reachable · Europe 1,438 / 260 · Japan 1,368 / 103 · India 645 /
  0 · Taiwan 535 / 2 · Korea 466 / 0.** TSMC is Taiwanese and files with SEC (787 non-US securities
  file a 20-F or 40-F), so "country → source" is wrong: capability is HOLDING A REGISTRATION, which
  is what `cik` was. `market.disclosure_source` / `security_filer` / `disclosure_coverage` /
  `filing_form` make a regulator a ROW, and SEC deliberately has NO rows in `disclosure_coverage`.
  **Three states, not two**: `held`, `resolvable` (jurisdiction has an ENABLED source, id
  unresolved — the addressable backlog) and `none`. The old yes/no could not tell a Korean company
  from a Cayman shell. `enabled` defaults to FALSE, or a source with no resource advertises work
  nothing can do.
- **AND THE NORMALISER GENERALISES PAST `INDAS_`, WHICH WAS UNVERIFIED WHEN IT SHIPPED.** Indian
  filers use at least three taxonomies — `INDAS_*`, `BANKING_*` and `NBFC_INDAS_*` — and the first
  real run parsed Axis Bank's BANKING instance into Corporate/Wholesale Banking, Retail Banking,
  Treasury and Other Banking Business. Nothing had tested that; it happens to work because the
  normaliser keys on the segment axes rather than the taxonomy prefix.
- **A MEMBER'S KIND IS NOT ITS AXIS'S KIND.** A company whose reportable segments are GEOGRAPHIC
  files countries on `us-gaap:StatementBusinessSegmentsAxis`, because that is what it reports.
  Measured there: `country:TW` 299.4bn, `srt:NorthAmericaMember` 178.2bn, `srt:AsiaPacificMember`
  53.8bn. Reading the kind off the axis put **41 of 113** unmapped members in a curation queue
  asking a human to give Taiwan a *product* concept — a wrong answer waiting to be curated rather
  than a missing one — and left a latent bug: `derive_segment_classification` picks the axis with
  the most MAPPED members, so mapping one region member would write WHERE a company earns into
  `security_taxonomy` as WHAT it does. `market.segment_member` resolves the published members and
  the ISO ones are **DERIVED from `market.countries`**, never authored; `country_iso2` stays null
  for a region, because `us-gaap:NonUsMember` is everywhere-except-the-US and
  `ifrs-full:CountryOfDomicileMember` resolves per filer.
- **THE XBRL REST API STRIPS DIMENSIONS; THE FILING'S OWN INSTANCE KEEPS THEM AND IS 100x SMALLER
  THAN THE BULK DATASET.** Measured 2026-08-28: `companyconcept` for AAPL revenue returns keys
  `accn,end,filed,form,fp,frame,fy,start,val` — no dimension field — and exactly ONE value per
  period ($416.16bn FY2025). There is no iPhone in it and no paging will produce one, so
  `security-xbrl` can never yield a segment. SEC's quarterly bulk datasets DO carry a `segments`
  column (verified to 2015q1, and every expected value in the tests was proven against them) but
  are 122 MB zipped / **542 MB** unpacked — they need a second scheduler or executor, which is why
  the GitHub-Actions design was dropped. **Every filing publishes its instance as a separate file**:
  AAPL 10-Q **0.74 MB**, AMZN 10-K 1.98 MB, Diageo's 20-F **10.92 MB** (0.37 s to fetch, 40 ms to
  parse, 15 MB heap). Pre-2019 filings carry a standalone instance under a different name
  (`aapl-20150926.xml`, no `_htm`), and an annual filing carries 2-3 years of comparatives.
- **AN XBRL AXIS CAN CARRY SEVERAL OVERLAPPING SPLITS THAT EACH SUM TO THE CONSOLIDATED TOTAL, SO
  `sum(value)` IS WRONG BY AN INTEGER MULTIPLE.** Amazon's FY2025 10-K: the `ProductOrService` axis
  holds a SEVEN-line split summing to **716,924,000,000** *and* a Product/Service split summing to
  716,924,000,000, while `StatementBusinessSegments` holds a THREE-line split summing to it again —
  and AWS appears under two axes with two different values (128,725 of revenue, 10,160 of quarterly
  operating income). Summing an axis DOUBLES the revenue, summing the table TRIPLES it, with every
  individual number still correct and no error anywhere. Apple shows the third shape: its product
  members decompose `ProductMember` only, so the split that reconciles is
  {iPhone, iPad, Mac, Wearables, **Service**} — a mix of company extensions and a standard member,
  which defeats both "prefer extension members" and "take the deepest". Hence
  `security_segment.partition_id`: **aggregate within ONE partition or not at all**, never
  partition 0. The partition is found locally — the filing states its own undimensioned total for
  the same concept and period — as the maximal subset summing to it, and the target is chosen by
  **`xbrl_concept.priority`, not document order** (a filing can tag `Revenues` and
  `RevenueFromContractWithCustomerExcludingAssessedTax` for one period with different values).
- **SEGMENT PROFIT DOES NOT RECONCILE AND NEVER WILL — THE SPLIT MUST BE LEARNED FROM REVENUE.**
  ASC 280 and IFRS 8 require a *reconciliation*, not an identity: shared costs are deliberately
  unallocated, so Apple's segment operating income sums to ~38.9bn against a consolidated ~28.2bn.
  A rule demanding every metric reconcile marks ALL profit unaggregatable — which is exactly the
  number the feature exists to serve. The split is a property of the axis and the filing, so it is
  inferred from the metric that does reconcile and applied to the rest. The market-verify guard
  asserts revenue only, for the same reason.
- **Nothing downstream needed to change, which is the test of the segment architecture.**
  `cn-pdf.ts` produces `SegmentFact[]`, so `assignPartitions`, the reconciliation, the
  per-accession retraction, the dedupe and the serving layer are reused unaltered — LONGi's
  geography split lands at partition 0 unaided, because it covers 118.4bn of 129.5bn and is a
  partial disclosure rather than a split of the whole. **The heading still VARIES**: CATL publishes
  the same facts under `营业收入构成` with percentage columns instead of cost, and that variant is
  not read yet.
- **A WEIGHT MUST BE CLAMPED AT ZERO AT BOTH ENDS OF THE FRACTION, OR IT EXCEEDS 1.** Deriving a
  classification from segment profit, a loss-making line makes the DENOMINATOR smaller than the
  numerator: with cloud +48 and retail −8, an unclamped share is 48/40 = **1.2**. Clamping only the
  numerator is not enough. A negative weight also sorts a loss-making division above a profitable
  one under `order by weight desc`. And several members can map to one node, so they must be
  collapsed BEFORE the share is computed — otherwise the insert carries the same conflict key twice
  and fails the whole statement with SQLSTATE 21000 (fourth instance of that shape here).
- **A FILER RENAMES ITS OWN MEMBER CODES, AND AN ANNUAL REPORT CARRIES THREE YEARS — SO ONE PERIOD
  ARRIVES FROM SEVERAL FILINGS AND THEY DO NOT AGREE ON NAMES.** Found by the reconciliation guard
  on its FIRST production read. ASML's FY2022 segment split summed to **34,114,800,000** against a
  filed **21,173,400,000**, and neither the parser nor the filings were wrong: FY2022 appears in
  both the FY2022 and FY2023 20-Fs, and between them `asml:EuvMember` became `asml:NXEMember`,
  `asml:ArfImmersionMember` became `asml:ArfiMember`, and `Metrologyandinspection` became
  `MetrologyAndInspection` — **differing only in case**. Keyed on the member code those are
  different rows, both survive, and reading them together unions two complete splits of one period.
  Each filing's own split reconciles perfectly, which is why nothing else can see it.
  `security_segment_latest` picks ONE filing per (security, axis, metric, period) with
  **`dense_rank`, not `row_number`** — ranking rows individually takes the newest row per MEMBER and
  reassembles a split no filing ever reported. The raw table keeps both deliberately: an upsert
  cannot retract and a restatement must stay visible, so the choice belongs in the view.
- **`PGRST_DB_MAX_ROWS` HAS NOW COST FOUR DEFECTS, AND THE FOURTH WAS INSIDE A GUARD.** The segment
  reconciliation check asked for `limit=4000`, silently got 1000, and reported ASML's FY2021 split
  at 7,226,500,000 against a filed 18,611,000,000 — ratio 0.39, a pure false alarm, because half
  the split lay past the end of a page whose end it could not see. **A partial split can never
  reconcile**, so the check was meaningless on everything it truncated. A guard that cries wolf is
  a guard someone disables. Page with `Range` until a short page arrives.
- **THE SAME GUARD ALSO COMPARED ACROSS SOURCES AND CURRENCIES.** A segment split comes from the
  filing's own instance; the consolidated figure it was checked against was whatever
  `security_metric` held — for Credicorp a **yfinance** number carrying **no currency at all**,
  against a geography split correctly summing to 28,555,000,000 **PEN**. Two different measurements
  of two different things in two different currencies, reported as a 1.19 discrepancy. Restrict a
  reconciliation target to a FILING source and a MATCHING currency, and count the skips.
- **TWO SEGMENT AXES ON ONE FACT IS A CROSS-TAB CELL, AND REJECTING IT LOSES REAL DATA.** Alphabet
  tags Search, YouTube, Network and Subscriptions with the product axis AND
  `StatementBusinessSegments = GoogleServices` at once. Requiring exactly one axis was right while
  there was nowhere to put them — mislabelling a cell as a flat member is the double count the
  partition design exists to prevent — and it meant **YouTube's revenue was not in the database at
  all**. The nested level has the same shape as the top: the four sum to 342,721,000,000, which is
  Google Services exactly, and `GoogleAdvertising` (294,691,000,000) is a subtotal of three of them.
  Only the TARGET changes — the parent member's value, not the company's 402,836,000,000.
- **SEGMENT ASSETS ARE AN INSTANT AND NEVER RECONCILE, SO THEY MUST INHERIT THEIR SPLIT.** Corporate
  assets and eliminations sit outside the segments exactly as unallocated cost does for profit, so
  no instant bucket can earn a partition on its own and every one would be unusable. Learn the split
  per (metric, period type, span) and APPLY it per (axis, period end). An instant at a date with no
  duration bucket — a balance-sheet comparative — stays unplaced, which is honest.
- **A GUARD MUST ASSERT AGAINST WHAT THE WRITER USED, NOT AGAINST A SECOND DERIVATION OF THE SAME
  THING.** The segment reconciliation check compared a stored split against `security_metric`,
  which companyfacts derives by merging EVERY filing and resolving a concept across all of them,
  while the parser reads ONE document. Five of 380 splits "failed" on that alone — a quarterly
  Product+Service split of 3,186,000,000 judged against a companyfacts 2,165,000,000, though those
  two members are the whole company by construction. Storing `reconciled_to` — the figure the
  parser actually accepted the split against — makes the assertion exact and sourceless. Drift
  between the two totals is still worth reporting; it is a SOURCE-AGREEMENT observation, not a
  defect in the split.
- **OVER-COUNTING AND UNDER-COUNTING ARE DIFFERENT FACTS AND MUST NOT SHARE A VERDICT.** A split
  exceeding the company's own revenue is usually a member counted twice — that is a defect and
  fails. **CORRECTION, measured 2026-09-05: "can only be" was wrong.** Segment revenue INCLUDES
  intersegment sales that consolidation removes, so a correct split legitimately exceeds the
  consolidated figure by exactly the elimination — Southern Copper FY2018 states segments of
  7,176,000,000, an `IntersegmentEliminationMember` of -79,300,000 and a consolidated 7,096,700,000,
  which reconciles exactly. Reconciled against the consolidated figure it reads as a 1.01x
  over-count on data that is right. The target for such a split is the consolidated figure LESS the
  elimination, derived by the parser; see the derived-column-total rule below. A split falling SHORT is the filer choosing how much of itself to disaggregate: Novo
  Nordisk discloses geographies covering 37% of revenue and segment revenue at 93%. Failing on that
  makes the guard cry wolf on correct data, which is how a guard gets disabled.
- **AND THE SAME GUARD SUMMED TWO LEVELS AS ONE.** Its group key omitted `parent_member`, so
  cross-tab cells — which reconcile to their PARENT — were added to the flat split that reconciles
  to the company. Novo's `DiabetesAndObesityCareMember` appears once per parent and produced a
  ratio of 2.97 for six consecutive years, a signature so regular it looked like a units error.
  55 -> 11 -> 5 -> 0 across three fixes, none of which weakened what the check asserts.

- **A QUALIFIER AXIS CAN CARRY THE TWO COLUMNS OF ONE TABLE, AND LEAVING IT OPEN PICKS THE WRONG
  ONE.** Korean filers tag both the operating segments and the intersegment ELIMINATIONS on
  `ifrs-full:SegmentConsolidationItemsAxis`; the two differ by exactly the consolidated figure
  (Hyundai Mobis FY2025: 76,544,947,000,000 − 15,426,820,000,000 = 61,118,127,000,000). With the
  qualifier unpinned both are admitted and the parser stored the ELIMINATION column — a served split
  of **minus 15.4 trillion won** for a company with 61 trillion of revenue, and a geography split
  silently mixing one elimination member into four operating ones. Every individual number was
  correct and correctly attributed; the wrong COLUMN was chosen, which is why nothing but the
  reconciliation guard could see it — and that was inside its tripwire, so CI was green. Migration
  155 had asserted in writing that this axis "narrows a fact without changing what it measures, so
  it is open"; it does change what it measures. **Do not generalise the fix**: the us-gaap
  equivalents carry legitimately negative lines (Visa's client incentives, Coca-Cola's eliminations)
  that make those splits reconcile, so pinning there would delete the line that makes the arithmetic
  work. A negative value is not the defect; a split that does not reconcile is.
**A PR WITH MERGE CONFLICTS RUNS NO `pull_request` WORKFLOWS AT ALL, AND READS AS ALL-GREEN.**
Measured 2026-08-28 on muffin-deployment#245: `gh pr checks` reported **4 passing and nothing
pending** — three CodeQL `Analyze` jobs plus the CodeQL umbrella — while `Quality`, the repo's
REQUIRED check, never appeared. A `pull_request` workflow runs against the computed merge commit
(`refs/pull/N/merge`), and GitHub cannot compute one for a conflicting PR, so the run is never
created. CodeQL still reported because it fires on the `dynamic` event against the head commit,
which needs no merge. So the tell is not a red check, it is a MISSING one — `mergeStateStatus:
DIRTY` / `mergeable: CONFLICTING` beside a check list shorter than usual. Rebasing took it from 4
checks to 10, all passing, without touching a line of the code. **Count the checks against a
known-good PR on the same repo; never read "no failures" as "the suite ran."**

Note on hardening: **`gh pr merge` merged a workflow-only PR fine** (muffin-deployment#24,
2026-08-10). The "OAuth App … without `workflow` scope" dead end recorded above did not reproduce —
try the merge before assuming it needs a human click.

- **A SERVING VIEW THAT PICKS THE LATEST PERIOD *PER MEMBER* UNIONS EVERY YEAR THE FILER EVER
  REPORTED.** `security_segment_current` did exactly that (`distinct on (…, member_code) order by
  period_ending desc`), so every member spelling a company had ever used survived at its own newest
  year and the view served a split no filing ever made. Measured 2026-09-02, the day the stock page
  first read it: Apple's business-segments axis returned **25 members spanning 2008..2025 summing
  627.3bn** against a filed FY2025 **416.2bn**, and Shell's product split reached **1,201bn against
  a revenue of 266.9bn**. **129 of 216 (security, axis) groups spanned more than one period — 83 of
  the 104 securities that have segments at all.** The `partition_id` filter was already correct;
  this is a level above it, and every individual number was right, which is why nothing downstream
  could see it. It is **migration 150's ASML lesson one level up** — there two FILINGS of one period
  disagreed about member names and `dense_rank` fixed it by choosing a whole filing; here it is two
  PERIODS, and the rule is the same: **choose the period first, then take its members.**
  `security_segment_detail` had it too, where a stale denominator makes a child's "share of its
  parent" a percentage of a figure the parent never reported. Fixed in 157 and 150; guarded by
  `tests/a-split-is-one-period-s-statement.sql`. Reconciling splits went **6 -> 175 of 209**.
- **THE REMAINING 32 ARE A WRONG RECONCILIATION TARGET, NOT A WRONG SPLIT.** GE Vernova's three
  segments sum to a correct **$30.1bn** against a recorded `reconciled_to` of **$487m** — the parser
  matched the wrong consolidated figure. So a consumer must check a split against the company's own
  `revenue` metric rather than trusting `reconciled_to`, and **over- and under-coverage are
  different facts**: over the trunk is a defect (draw nothing), under it is the filer's choice
  (Novo Nordisk discloses geographies covering 37% of revenue) and gets an explicit remainder.
- **`reconciled_to` IS PER (SECURITY, AXIS, PERIOD), NOT PER METRIC, AND ASSERTING OTHERWISE COST
  2,724 FALSE FAILURES.** Measured: 82 of 83 multi-metric groups carry ONE value, the revenue total.
  That is deliberate — a split is learned from the metric that reconciles and applied to the rest,
  because ASC 280 and IFRS 8 require a reconciliation rather than an identity. So Apple's
  `cost_of_revenue` (220,960m) and `operating_income` (175,677m) were being failed against a revenue
  total of 416,161m. Revenue-only, as the neighbouring check already was: 2,724 -> 729.
- **A RESIDUAL ALONE IS NOT A SPLIT, AND THE TWO OBVIOUS REPAIRS ARE BOTH DISPROVED BY THE SAME
  FILING.** `bestMap` — which members belong together — is learned from the bucket that places the
  most members and applied to every metric on the axis, deliberately, because segment ASSETS and
  PROFIT never reconcile and could not otherwise be placed at all. The cost: a bucket holding only
  SOME of those members inherits the partition anyway. Chevron FY2025 served
  `AllOtherSegments 581m` as its revenue breakdown against a consolidated **231,370,000,000** —
  0.25% of the company — because revenue's bucket inherited partition 1 from `depreciation`
  (283m + 18,445m + 1,404m = 20,132m, which reconciles exactly). Every number was individually
  correct, which is why nothing downstream could see it. Requiring the inherited partition to be
  COMPLETE breaks the same filing's `total_assets`, which reconciles exactly on Upstream +
  Downstream with **no** residual; requiring it to RECONCILE rejects segment profit everywhere,
  since ASC 280 and IFRS 8 mandate a reconciliation rather than an identity. The rule that survives
  is narrower than either: **a partition must contain at least one member that is not a residual.**
  Measured across the served table — 45 residual-only splits, median **2.82%** of their own target,
  27 under 10%, against 23,802 splits holding a real member that the rule does not touch. Seeded
  from the data, not from memory: exactly three member codes account for all 45, while four further
  plausible ones (`CorporateNonSegment`, `MaterialReconcilingItems`, `SegmentReconcilingItems`,
  `OtherSegments`) account for **zero** and are deliberately absent — a new one is a row in
  `market.segment_member_class`. Note a residual reaching ratio **1.000** is still not a breakdown,
  and a SINGLE-member split is not the signal: `us-gaap:ServiceMember` (127) and `ProductMember`
  (50) are ordinary partial disclosures.
- **A SEGMENT COLUMN OFTEN HAS NO STATED TOTAL, AND THE ONE ADJUSTMENT CAN WEAR TWO MEMBER NAMES.**
  Southern Copper publishes consolidated revenue and an intersegment elimination and nothing in
  between, so the operating-segments total has to be DERIVED. Two things defeated the narrow
  derivation, both measured: its segment facts carry **no qualifier axis** (the filer tags the plain
  `StatementBusinessSegmentsAxis` facts beside the qualified ones), so a derivation keyed on the
  candidates' own qualifier never ran; and the same **-79,300,000 is tagged under BOTH**
  `us-gaap:IntersegmentEliminationMember` **and** `scco:CorporateAndEliminationsMember` — one line,
  stated once in the segment table and once in the geography table — so summing every member of the
  axis double-counts it and derives 7,255,300,000, matching nothing. The parser now walks every
  qualifier axis with totals for the metric and period and OFFERS both the every-member and the
  distinct-VALUE sum. **Offering rather than choosing is what makes a derived target safe**: a
  candidate is accepted only if the members' own sum already matches it, so it can never select a
  wrong target, only rescue a split that would otherwise fall back to one — and the FALLBACK stays
  the old narrow form, so a split that reconciles to nothing is described exactly as before.
- **A PARSER RULE THAT STOPS EMITTING A FACT CAN NEVER RETRACT IT, AND TWO RULES SHIPPED TOGETHER
  HAD OPPOSITE FATES.** `security_segment` is written by upsert, so the parser only ever ADDS or
  OVERWRITES. A member it DEMOTES self-heals — it is still emitted, at partition 0, and overwrites
  its own row on the next read of that filing. A member it DROPS is never seen again, so the last
  row written survives for ever in a SERVED partition, looking freshly written. Measured the moment
  the subtotal rule merged: 33 rows of `ReportableSegmentAggregationBeforeOtherOperatingSegmentMember`
  and 8 of `OperatingSegmentsMember` sat at partition 1 — a subtotal counted beside its own
  children, i.e. the exact double count the new rule existed to prevent, made permanent BY the fix.
  **A rule that removes rows needs a retraction in the same change**, per ACCESSION (a filing's rows
  are its own statement of itself) and never on the upsert's conflict target, which omits the
  accession deliberately so a newer filing restating a period keeps ownership. Retract even when the
  parse yields nothing — a filing that now discloses no segments must withdraw what it used to — and
  never on a throw, or an outage retracts the universe.
- **A ONE-SHOT REPAIR MUST MIRROR WHAT A RE-READ NOW PRODUCES, OR IT AND THE DRAIN DISAGREE.** The
  subtotal is DELETED (the parser would never write that row in any partition, so leaving it at 0
  keeps a row no re-read can produce) while the residual-only split is DEMOTED (those members are
  still emitted at 0, so deleting discards a fact the filing genuinely states). The same distinction
  decides the test: the shape that must be UNTOUCHED is a residual sitting beside real segments —
  Chevron's `depreciation`, which only reconciles with it — and a repair that cannot tell that from
  a residual-only split is worse than no repair.
- **ONE CONTROL TABLE, TWO ROLES, BECAUSE THE TREATMENTS ARE OPPOSITE.** A `subtotal` is dropped
  before partitioning (a split containing one double-counts by construction); a `residual` is KEPT
  — Chevron's `depreciation` partition needs it to reconcile — and only barred from being the whole
  of a split. Listing both in one exclusion set silently deletes correct data, which the fixture
  proves by mutation.

- **A CROSS-TAB IS ALSO A FLAT SPLIT, SUMMED THE OTHER WAY — AND RECONCILIATION IS THE ONLY RULE
  THAT SEPARATES A GOOD ONE FROM A DOUBLE COUNT.** A cell reconciles to its PARENT's value, so a
  filer publishing the grid without stating that parent's total leaves every cell unplaceable:
  Chevron FY2025 discloses US/non-US x upstream/downstream revenue and no flat regional revenue, so
  a complete, exactly-reconciling business-line split sat at partition 0 and appeared on no page —
  19,990 such cells across 153 securities, 93 with nothing served. Summing across the parent axis
  recovers it (Upstream 88,379 + Downstream 142,410 + the FILED AllOther 581 = 231,370, the
  filing's own total). The marginal is offered to the ORDINARY partition search as a flat candidate
  and survives only if it reconciles. **Novo Nordisk is why nothing weaker works**: its members
  NEST — Ozempic inside TotalGLP1 inside TotalDiabetesCare, and EUCAN/CN/APAC/Emerging Markets all
  inside International Operations — so flat its cells reach DKK 1,307,626m against revenue of
  309,064m, **4.2x**. `assignPartitions` finds the disjoint level unaided (US + International
  Operations = 309,064). Three guards fell out, each mutation-proven: a FLATLY STATED member is
  never replaced by our sum; the marginal KEEPS the grid's qualifier (Chevron tags
  `ConsolidationItemsAxis`, whose total is 231,370m against a bare 184,432m — blanking it
  reconciled against the wrong total and served nothing); and a marginal earning NO partition is
  DROPPED rather than stored at 0, since an unplaced marginal is ours and merely duplicates its
  cells.
- **A SHARE IS A SHARE OF SOMETHING THE READER CAN NAME, AND THERE ARE THREE BASES.** Chevron's
  page rendered **77.2% + 47.9% + 0.3% = 125.4%** under a caption correctly saying the shares were
  of the $231.37B the filing totals those lines to — the caption right, the arithmetic using
  reported revenue. The rule's own comment described the correct behaviour and the code did the
  opposite: `revenue > 0 && !overCovered ? revenue : disclosed` takes revenue whenever the split
  reconciles, because reconciling is exactly what makes `overCovered` false. The bases are
  **filed** (the lines add to a published total, which may EXCEED revenue because segments are
  disclosed before intersegment eliminations), **revenue** (a partial disclosure — Novo covers 37%
  by geography — so the gap can be named), and **none** (over revenue and reconciling to nothing;
  show figures, withhold every percentage). `security_segment_current.revenue_share_pct` was
  correct all along at 61.55/38.20/0.25; the UI recomputed it against a different denominator.
- **SEGMENT COLLECTION FINISHING IS NOT SEGMENT DATA BEING USABLE, AND THE GAP IS A VOCABULARY.**
  Measured 2026-09-07: 357,732 segment rows over 2,418 securities from four regulators, and
  `segments.comparable_concepts` — concepts held by 2+ issuers — sampled at **7**, the largest
  being `digital-advertising` at **four**. 11,123 of 11,170 served members (99.6%) carried no
  concept. That is structural, not neglect: migration 162 measured 380 members of which 320 were
  filer-namespaced and **zero shared by two issuers**, so members never collide by construction and
  comparability can only come from MAPPING, never from collecting another market. **Commodities are
  the one cluster where the mapping is sound rather than editorial** — copper is copper whoever
  mines it, which is not true of "Services" or "Solutions". Migrations 200/202 took it 7 -> ~24.
- **KEYWORD GENERATES, SECTOR FILTERS, REVIEW ADOPTS — a keyword rule can never BE the mapping.**
  Matching commodity names over unmapped members finds `mbuu:CobaltMember` (**Cobalt is a BOAT
  BRAND**, Malibu Boats), `hood:GoldSubscriptionRevenuesMember` (Robinhood Gold, a subscription
  tier), `nse:GoldLoanAndOtherMember` (gold-backed *lending*), `samg:SilvercrestFundsMember` (an
  asset manager), `cp:CoalRevenueMember` and `csx:CoalServicesMember` (railroads **hauling** coal),
  `cnx:CoalbedMethaneMember` (natural gas), `form:DRAMProductGroupMember` (test probes FOR DRAM).
  The raw tally said 17 gold issuers; the honest number is 12. Every false positive sat outside the
  concept's sector and every true one inside it, so the issuer's own sector is the filter — the
  same rule as `security-symbol-repair`: generate candidates, verify each, never pattern-match and
  rewrite. **Read the matched ROWS, never the count.**
- **…BUT THAT SECTOR RULE IS A CURATION FILTER AND NOT AN INVARIANT, WHICH ONLY MEASURING SHOWED.**
  The plan called for shipping it as a standing plausibility tripwire. Run against production
  BEFORE writing it, it returns **twelve groups and every one is innocent** — Amazon's cloud and
  physical retail, Alphabet's cloud, Microsoft's gaming and advertising, Meta's wearables, Tesla's
  energy storage. A diversified company reporting a segment outside its own sector is the entire
  reason segment data exists. It was deliberately NOT shipped: a guard that is ~100% false
  positives on correct data gets disabled, and then hides the true positive behind it. **The same
  measurement did find a real defect in the seed** — `coal` pinned to `energy` disagreed with four
  of its own five issuers (BHP, Vale, Sasol, Alpha are `materials`; only Peabody is `energy`).
- **A STANDARD MEMBER NAMING A SUBSTANCE MAY BE GENERIC; ONE NAMING A ROLE MUST BE SCOPED.**
  `us-gaap:GoldMember` means the metal for SSR Mining, Royal Gold, Freeport and Coeur alike, so one
  unscoped alias covers all four and every future filer. `us-gaap:ProductMember` (142 issuers) and
  `ServiceMember` (127) mean Apple Services in one filing and Cisco support contracts in another,
  and migration 145 correctly scopes those per CIK. The distinction is substance versus role.
- **A SHARED TAXONOMY IS COMPARABILITY FOR FREE, AND `nse:` IS NOT FILER-NAMESPACED.** India's NSE
  vocabulary is shared, so `nse:CopperMember` is filed by both Hindalco and Vedanta and
  `nse:IronOreMember` by both Vedanta and NMDC. Likewise `srt:` and `us-gaap:`: six generic aliases
  in migration 202 reach ~30 issuers where 200 needed 67 rows for ~60. **When looking for cheap
  comparability, rank unmapped members by how many ISSUERS file them and start with the shared
  prefixes** — but exclude the baskets (`us-gaap:OilAndGasMember` is two substances with different
  prices), the transport (`...MidstreamMember` — moving gas is not selling gas), the services and
  the regulatory qualifiers (`...UsRegulatedMember`), all on the same rule that rejected
  `rio:CopperAndDiamondsMember`.
- **A COUNTRY-NAME MATCHING RULE IS UNSAFE, SO THE 43 ARE LITERAL ROWS.** Migration 157 resolves
  the PUBLISHED geography members; it cannot see a country a filer names in its own namespace, and
  43 of the queue's 9,020 business rows are exactly that — MercadoLibre's Argentina/Brazil/Mexico
  at 20.3% fund weight, Apple's Japan at 13.6, Costco's US and Canada at 9.6, all being offered for
  a *product* concept. Deriving them from `market.countries` at migration time is the obvious shape
  and is wrong: **`Georgia` is a US state far more often than a country in an American filing,
  `Jordan` is a Nike brand, `Turkey` is a bird.** None appears in the 43 — but a standing rule
  would adopt them the moment a poultry producer or a US regional bank filed one. Note this is a
  DATA change: `segment_member` is a control table whose row overrides its axis's kind, so nothing
  needed a new view definer. A looser "contains a place word" test suggests several hundred and is
  a different mechanism — `scco:PeruvianOperationsMember` is an adjective and `bud:EMEAMember` a
  region, and inventing a rule for those would be guessing.
- **AND THAT BROKE A GUARD THAT WAS RIGHT: TWO POPULATIONS, ONLY ONE DERIVED.**
  `a-country-is-not-a-business-line.sql` asserts country members are derived from
  `market.countries` rather than typed out, counted as `country_iso2 is not null` — so 43 authored
  members took it from 229 to 272 and it failed on correct data. The fix counts the `country:%`
  PREFIX, which still fails the mutation it exists to catch (replacing the derivation with a
  literal list drops the count) where loosening it to `>=` would not, plus a second assertion that
  an authored member may never wear the `country:` prefix so the two populations cannot blur.
  Proven necessary AND sufficient against production rather than merely green: old form 271 vs 228
  countries (fails), new form 228 (passes).

## Phase 6 step 3: the SEC segment lane goes live (2026-11-14)

(The day's main subject is in [dagster.md](dagster.md#phase-6-step-3-the-sec-segment-lane-goes-live-2026-11-14).)

- **`changed` COUNTS A MOVE OF OWNER.** The segment key leaves the accession out, so a newer filing
  restating a period takes the row even with every value equal. All 68 were Equinor's 2024
  comparatives moving from its FY2024 20-F to its FY2025 one, because the edge had read the two in
  the other order. **Classify the changed rows before calling a parity run clean or dirty.**

## The China reader, fixed against the edge (2026-11-15 and 11-16)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-china-reader-fixed-against-the-edge-2026-11-15-and-11-16).)

- **`segment_parser.version` WAS SHARED BY EVERY REGULATOR until 2026-11-26** (muffin-deployment#548
  keys it by regulator). A bump still re-queues that regulator's whole history: for SEC that is
  ~148,000 filings, most no longer in raw, so SEC fixes stay targeted one-shots.

## The historical segment backlog, amendments, and pg_cron headroom (2026-11-21)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#the-historical-segment-backlog-amendments-and-pg_cron-headroom-2026-11-21).)

- **MOST OF WHAT A RECONCILE CHECK CALLS A DISAGREEMENT CAN BE BY DESIGN.** 85% were partial
  splits: an inherited partition, or a filer disclosing part of itself. They are served on purpose,
  and the UI names the remainder. Only over-coverage and non-positive splits are defects.
  Classify before setting a tripwire, or it measures the design.
- **A REVENUE TOTAL OF ZERO OR LESS IS NOT A TOTAL.** 7,334 revenue groups were reconciled to a
  target of zero or less, and 11,080 summed to zero or less (8,098 to exactly zero, all-zero members).
  They sat in 6,593 filings. The parser now refuses both; segment profit is exempt. The re-queue is
  one-shot.

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **A SERVING VIEW THAT PIVOTS ONE ROW PER MEMBER TAKES `max()` ACROSS METRICS.**
  `security_segment_current.reconciled_to` is the largest target among a member's metrics, so a
  negative operating-income total can stand in for a missing revenue one. My first count of
  "non-positive served splits" read it as revenue's target and reported four that were not. Read a
  split's target from `security_segment` with `metric_code = 'revenue'`.

## China's older reports, and a year read from the wrong line (2026-11-23)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-older-reports-and-a-year-read-from-the-wrong-line-2026-11-23).)

- **A SPLIT CAN BE RIGHT WHILE ITS STORED TARGET IS WRONG, NOW IN DART TOO.** Re-running the guard
  found five FY2025 Korean splits over their `reconciled_to` by up to 16×: HL Mando's regions sum to
  9.45 T won, its revenue, against a stored 1.02 T. That is GE Vernova's shape (recorded above) in a
  second regulator ([note](../deferred/2026-11-23-some-dart-splits-carry-a-wrong-reconciliation-target.md)).

## A customer's revenue read as a total, and units drawn in pieces (2026-11-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-customers-revenue-read-as-a-total-and-units-drawn-in-pieces-2026-11-26).)

- **A QUALIFIER AXIS MUST NARROW A FACT WITHOUT CHANGING WHAT IT MEASURES, AND
  `MajorCustomersAxis` DOES NOT.** Legacy migration 155 made it a qualifier so its facts would not
  be disqualified as unknown, so a `Revenue` fact under `MajorCustomersAxis =
  GroupOfCustomersMember` was read as the company's total. HL Mando's correct 9.45 T won geography
  split was stored against 1.02 T, its largest customer group. Removing the axis from the
  vocabulary took reconciling splits from 97 to 125 on the 30 held misses and from 225 to 237 on 66
  random DART filings, with SEC's IFRS filers unchanged (320). This is the
  `SegmentConsolidationItemsAxis` lesson of 2026-09-05 met again: before adding an axis as a
  qualifier, check that every member measures the same thing as the total.
- **`xbrl_concept` HOLDS LOCAL NAMES (`Revenue`), not prefixed ones.** A probe that added
  `us-gaap:RevenuesNetOfInterestExpense` matched nothing and nearly concluded that banks' segments
  are unreadable; with `RevenuesNetOfInterestExpense`, Goldman, Morgan Stanley and UBS place splits.

## Banks' total income, and two queues that stopped by design (2026-12-04)

(The day's main subject is in [dagster.md](dagster.md#banks-total-income-and-two-queues-that-stopped-by-design-2026-12-04).)

- **A NEGATIVE LINE CAN BE WHAT MAKES A SPLIT ADD UP.** SMFG's head office (−¥213 bn) brings its
  five lines exactly to the filed total. The breakdown tested the positive lines alone, so every
  share was of ¥5.06 T: retail read 30.8% against the filing's 32.1%. Fixed for total income only,
  because a revenue split must agree with the Sankey, which cannot draw a negative stream. 289
  revenue splits share the shape (Visa, Toyota, Petrobras) and have their own note.

## Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)


muffin-ingest#278 to #280, muffin-deployment#616 to #618. Records: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*) and `todos.md`
Phase 6c, DART.

- **AN INHERITED PARTITION SERVES A COMPUTED FIGURE THAT DOES NOT ADD UP.** Shinhan's rebuilt
  income for five of six segments inherited operating profit's partition and would have been
  served as a partial split. A computed figure is kept only in a group whose own members reconcile.
- **A CELL MISSING A PINNED QUALIFIER IS OFFERED THE COLUMN CARRYING IT, LAST.** Woori tags its
  segment cells without `SegmentConsolidationItemsAxis=OperatingSegmentsMember` while its column
  total carries it, so nothing matched. Offered last, the column can rescue a split and never
  displace an earlier target; gated over SEC, DART and NSE with no placed row lost.
- **A SUBSTRING FILTER ON MEMBER NAMES DROPPED EVERY REAL SEGMENT.** A probe excluding totals by
  `"ReportableSegmentsMember" in name` matched inside the filers' extension names
  (`…MemberOfReportableSegmentsMemberOf…`). Compare whole member names.

## A segment split reads the column that adds up (2026-12-24)


muffin-ingest#288 (SEC, DART and NSE share the parser), #287 (Hong Kong), #289 (the event-log prune);
muffin-deployment#623, #624, #625. Record: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*).

- **THE FIRST FIGURE FILED FOR A LINE IS A COLUMN OF A TABLE, NOT THE LINE'S VALUE.** The SEC reader
  took the first figure in document order for each segment. Aon, Abbott, 3M, State Street and Nike
  file their eliminations just before their external sales, so those were stored and served as the
  segments' revenue (3M's US region: 47 m of 3,404 m) and the real figures were dropped. The table
  held the evidence all along: a column is a concept under one set of qualifiers, and the right
  one's lines add up to that concept's own total.
- **"NO SPLIT LOST" WAS TRUE OF EVERY VERSION, AND SIX OF THEM WERE WRONG.** The counts said gained 394,
  lost 1. The list of splits that lost a LINE held GE's products as a chance mix with a subtotal, IBM's
  and PepsiCo's the same, Intel without its foundry, KeyCorp's 6.2 bn of segment revenue replaced by
  1.3 bn of fee contracts, CNH's cost of sales down to one line, and five companies whose assets,
  goodwill or capital expenditure lost complete splits. Read that list after every round.
- **AMONG FOURTEEN FIGURES SOME PART ADDS UP TO ALMOST ANY TOTAL.** 2^14 subsets against a 0.5%
  tolerance always hit, and against 0.01% often do. So an exact statement outranks a near one, then
  the split that accounts for more lines, and a near one never displaces a split already there.
- **A NEW ANSWER FOR ONE METRIC MUST NOT MOVE THE OTHERS.** One split is shared by every metric on an
  axis. Finding revenue's pulled the others off the complete ones they had.
- **READ ONE RESULT PER VOCABULARY ROW BEFORE SHIPPING THE ROW.** The gate said each of 20 labels gained
  splits. Printing one split per label and company showed single lines served as "100%" (Kimco), Itau's
  fee income as its revenue, Novartis's royalties (52 m of 54,532 m), and a line of 23 m placed against
  4,923 m. A fallback now needs two lines that state something, measured by their sum.
- **A REFUSED READING STILL HOLDS FIGURES.** Refusing the fallback dropped what only it had read
  (NextEra's one tagged segment, 7,542 m). A rule decides the split, never what is kept.

## Half a percent is a whole line, and a year end that was a signing date (2026-12-24 night)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#half-a-percent-is-a-whole-line-and-a-year-end-that-was-a-signing-date-2026-12-24-night).)

- **HALF A PERCENT OF A LARGE TOTAL IS A WHOLE LINE OF IT.** The segment parser took the largest set of
  lines within 0.5% of the filing's total, and the first among equals. Tesla's 2025 revenue was served
  without `Services and other` (12,530 m): a second count of its energy sales came within 0.25%. HP's
  regions held the US in EMEA's place. An exact sum now decides, and a line too many is dropped only
  where rounding cannot explain it. Over 3,598 SEC filings, 3,261 revenue splits add up that did not.
- **THE SAME RULE HAD FOUR PLACES, AND FIXING ONE SHOWED THE NEXT.** Which lines, which of several
  stated totals (Commercial Metals' four lines are its revenue exactly, and near its three segments'
  total, offered first), revenue against a split another metric gave it, and the other metrics.
- **A BETTER ANSWER FOR ONE METRIC BROKE 186 OTHERS.** Cost, assets and profit follow revenue's split,
  so a line revenue dropped left them too. Splitting the gate's result by metric showed it; "revenue
  improved, nothing lost" did not. Letting any metric that adds up keep its own split then moved 10% of
  the filings that should not move, Apple's among them. The rule that holds is narrow: only where
  exactness changed revenue's split.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **A SUM OF A GRID MUST ADD UP BY ITSELF, AND TWO GRIDS ARE NEVER ADDED.** Where a filer tags sales by region
  within each segment, the reader sums each region across the segments. The filer often tags the same sales
  again by product, or states a subtotal as a row, and both went into one sum: Gentex's US sales were served
  as 1,421 m for 733 m, and National Fuel Gas, ADM and Suzano likewise. Found only by comparing Suzano's
  Brazilian filing with its American one. **A second regulator's copy of the same company is the best test
  there is.**
- **A VALUE IS NOT AN ADDRESS.** Looking a line's parts up by the line's value gave 2007 the parts of 2008,
  because both years came to 890. Find a cell again by its row, its year and its figure; use the value only to
  check. The comparison over real reports showed it, not the tests.
- **"IT ADDS UP EXACTLY" IS NO PROOF WHEN OUR OWN SUMS MAY STAND IN FOR A LINE.** Teva states its FY2025
  revenue in four lines. Three of its medicines, summed over some of its segments, came to 678 m, which is
  also its licences, so the split served was products, distribution, other and three medicines. Among dozens
  of sums one always fits.
- **AND THE FIRST RULE FOR IT WAS RIGHT FOR TEVA AND WRONG FOR TEN OTHERS.** "Some of our sums are left out" took
  H&R Block from ten lines to two, and Trinity, Newpark and Walmart likewise. What separates them is the row:
  Teva's generics stand in the same row as the medicines and are more than the licences, so those are no part
  of them. The way to find out: re-read the filings the rule CHANGED with the version before it, and read each.
- **READ A TABLE'S TOTAL ROWS OFF THE TABLE, NOT OFF THE REVENUE.** The first rule looked for rows that came to
  the revenue, and broke on companies whose segments do not (National Fuel Gas, after hedges). The rows that
  add up others, line by line, say so themselves, and need several more digits of agreement than lines to
  rule out chance.
- **A FILING CAN BE SERVED AT TWICE ITS REVENUE FOR YEARS WITH NOTHING FAILING.** Coeur Mining and Hecla cross
  their mines with metals and state the total as a row. Both read exactly double, and the reconcile check
  counts over-coverage only as a share of thousands of splits.

## Read and not shown, and a symbol asked again under the same wrong name (2026-12-30)


muffin-ingest#338 and #339, muffin-deployment#673 and #674, muffin-ui#166.

- **"NO BUSINESS LINES" CAN MEAN "NONE FOR A FULL YEAR".** SpaceX, $2.1 T, had 84 revenue figures read, placed and adding
  up, and an empty page, because the view serves years and it has no annual report yet. 55 companies were like it. When a
  large company lacks something, look for its rows in the raw table before looking at the reader.
- **A SHORTER PERIOD GETS A VIEW OF ITS OWN** (`security_segment_quarter`), as premiums did. In the yearly view a quarter
  would read as a company that discloses a quarter of itself, and the income chart would draw it so.

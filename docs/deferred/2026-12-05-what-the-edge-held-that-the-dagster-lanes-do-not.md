# What the edge held that the Dagster lanes do not

Created 2026-12-05 · Found preparing Phase 5 step 11 · Status: **open; step 11 postponed until the lanes reproduce this data (the user, 2026-12-05). Calendar fix and stale-page fix built and rolled; earlier CIKs next**

## Why

Phase 5's step 11 was going to delete the edge's frozen SEC rows on 2026-12-07 (decision 12 of
`docs/specs/2026-10-24-sec-family.md`: "deleted at contract once company facts cover their
periods"). The coverage condition was not met, and the drop was still scheduled.

The user, 2026-12-05: *"I expected that you don't drop data during rewrite of ingestion to
Dagster"* and *"let's maybe work on adding ingestion of these missing rows before proceeding?
Edge functions integration was written less than half a year ago."*

So nothing the edge wrote is dropped until a Dagster lane reproduces it, and the gaps are lane
defects to fix.

The same day the user ranked the frozen `sec` source below every live source
(muffin-deployment#577). A frozen row then serves only a period no live
source states.

## What the lanes do not reproduce (measured 2026-12-05, read-only)

### 1. Statement periods only the frozen `sec` rows hold: 271 keys, 51 companies

| Cause | Keys | Companies | Examples |
|---|---|---|---|
| a. The live lane holds the year at a date 1-10 days away | 16 | 4 | TSN, TAP, J, JCI (openbb dated a 52/53-week year at the month end) |
| b. The live lane holds nothing for the company | 39 | 1 | XOM |
| c. Before the live lane's first period | 103 | 10 | BLK, DIS, GOOG; FTS.TO, IONQ, NAUT, RKLB, SLND, SRZN, VICI |
| d. Inside the span, year not on the fiscal calendar | 59 | 22 | SOFI, BBY, TTWO, LIN, VTRS, VAL, SDRL, EXE … |
| e. On the calendar, never filed | 54 | 17 | EOG, TER, RACE, CIEN, ACM, HST, MAA, NE, TRU, VRT … |

Row a is reproduced already. The rest point to three lane defects.

**A company that re-registered under a new CIK loses its history.** Confirmed from SEC's company
facts:

| Company | Current CIK | Its annual facts | Old CIK | Its annual facts |
|---|---|---|---|---|
| ExxonMobil | 2115436 (holding company, first filing an 8-K12B on 2026-07-01) | none | 34088 | 2007-2025 |
| BlackRock | 2012383 | 2022-2025 | 1364742 ("BlackRock Finance, Inc.") | 2007-2023 |
| Disney | 1744489 | 2017-2025 | 1001039 | 2007-2018 |
| Alphabet | 1652044 | 2013-2025 | 1288776 ("Google Inc.") | 2007-2014 |

ExxonMobil is the sharpest case: the live lane holds no SEC statement for it at all, current years
included, because its new registrant has not filed a 10-K yet. Noble, Valaris, Seadrill, Linde,
Viatris and Johnson Controls also re-registered and are probably the same (not yet checked).

**A year missing from the fiscal calendar is refused.** SoFi's calendar holds FY2019 and FY2021 but
not FY2020, the year before its first own 10-K, so the FY2020 comparatives in that 10-K are
refused as off the calendar.

**A calendar date a day or two from the filing's own period end loses the whole year.** EOG's
calendar ends FY2011 on 2011-12-30, while its facts end on 2011-12-31; the lane files nothing for
that year. Teradyne, Ferrari, Ciena and AECOM show the same.

Beyond the frozen rows, 1,597 of 44,942 fiscal years on SEC filers' calendars (596 companies) have
no annual income statement in the live lane (fiscal years 2009-06 to four months ago, ±10 days).
**Correction, measured the same day: the calendar defect is a small part of that.** Over every
filer's raw, 1,217 of the 1,482 gap years the gate counts sit BEFORE the filer's first annual
statement (268 in 2009, 182 in 2010, 151 in 2011). Those look like years before the company filed
XBRL, which company facts cannot supply (unconfirmed). The calendar fix closes about a hundred.

### 2. Unlabelled `sec-xbrl` metrics with no statement behind them: 38,103, 2,403 companies

Written by the edge's `security-xbrl` straight from company facts. No statement of any kind exists
at their date.

| Where | Metrics |
|---|---|
| Company with no live SEC rows at all | 147 |
| All before the live lane's first period | 2,840 |
| All inside the live lane's span | 14,428 |
| Straddling the first period | 20,688 |

- 29,697 are quarterly and 8,406 annual. Their dates run 1967-2023, most 2008-2021.
- A labelled metric for the same company, metric and period type within 10 days: 1,149 annual and
  1,730 quarterly. With the same value: 637 and 1,074. Those are reproduced.
- Many of the rest are instants at dates that are not period ends. Synaptics' goodwill is stated
  at 2023-06-25, the day after its fiscal year end (2023-06-24), for example. The lane refuses
  such facts by design, so whether they are data worth keeping needs a classification first.

### 3. Legacy insider trades with no accession: 71,497

**70,937 (99.2%) are reproduced** by the live lanes: a row with the same security, transaction day
and shares. 68,044 match the owner's name too. 560 are not; 72 sit in securities the live lanes hold
nothing for. Filing dates 2025-06-25 to 2026-11-03, the window both live lanes cover.

### 4. Market caps only the legacy column holds: 12 equities

All small (Waskita Karya, 082640.KS, BIRET …, the largest about $0.35 bn).

## Decided (the user, 2026-12-05)

1. **Earlier CIKs: detect, then verify by figures.** Every filer whose submissions hold an 8-K12B
   or 8-K12G3 is a candidate successor (252 of 3,802 grid filers on 2026-12-05, read from raw with
   no SEC request; 17 filed in 2026). Candidate predecessors come from SEC's name search (and from
   a predecessor's Commission File Number where the 8-K12B states it, as ExxonMobil's does:
   001-02256). A candidate is adopted only when its company facts end where the successor's begin
   and the overlapping years carry the same figures. Adopted links are rows in a control table; the
   lane reads every CIK in a company's chain and prefers the current one where both state a period.
2. **The fiscal calendar: both fixes, then re-read every filer from raw.** A fact matches a calendar
   period within 7 days rather than by exact date, and the year before a filer's first own 10-K joins
   the calendar when that 10-K states it as a full-year comparative. Then every SEC filer is re-parsed
   from raw (no SEC request) and the 1,597 missing years are re-measured.

Order: the calendar first (no new requests, the larger yield), then earlier CIKs, then the orphan
metrics and the 560 insider rows are classified on what is left.

## What to do

1. Decide how the SEC lane learns a company's earlier CIKs, then read company facts for each and
   prefer the current CIK where both state a period.
2. Fix the fiscal calendar: admit a filing's comparative years before its first own annual report,
   and match a period end within a few days rather than exactly.
3. Classify the 38,103 orphan metrics (stray instants versus real periods) and the 560 insider
   rows, and decide each.
4. Re-measure every family; step 11 drops only what is shown reproduced, with the user's yes.

## Built 2026-12-05

- **The calendar** (muffin-ingest#229). A period ends on SEC's `reportDate` wherever any filing
  states a figure ending on it; otherwise where most of the report's own facts end, within 7 days. A
  report with no facts of its own takes the end its later reports state (Ferrari 2016). A filer's
  first report, when it is a transition, becomes the full year its later reports state (SoFi's
  FY2020). Gated over all 3,802 filers' raw against the image's library: 137 filers change, +292
  annual and +718 quarterly statement keys; 106 periods re-dated to the figures' end, 85 SPAC years.
  A first version moved periods to the majority of the report's own facts and re-dated Tyson's 2010
  (really 2010-10-02); replaced before review.
- **A stale older submissions page deleted quarters in production** (muffin-ingest#228). SEC rewrites
  a filer's older submissions pages as filings leave the main document's newest thousand; stage 1
  never asked again for a page it held. Filings between the stale page and the main document were in
  neither, so a re-parse built a calendar without their 10-Qs and retracted those quarters: Arista's
  Q1 2022 and Paylocity's Q1 FY2020, gone by 2026-12-05. Stage 1 now asks a page again when SEC
  lists it differently; stage 2 reads no calendar and retracts nothing for a filer whose pages do
  not match.
- **#228 compared the wrong field, and #230 fixed it the same afternoon.** It judged a page by its
  count and SEC's `filingTo`, which is not the page's newest filing date: on 384 pages fetched
  seconds after their listing, `filingTo` matched on 227 and `filingFrom` matched the earliest date
  on all 384. So a freshly fetched page read as stale, and stage 2 held back 53 of the first 100
  filers the re-read reached (nothing retracted, nothing restored). Backfill `vqoafpuu` was
  cancelled at 16:32. The rule is now the count and the earliest date. Over all 1,806 grid filers
  with older pages it agrees with an accession count (do the filer's distinct accessions add up to
  what SEC lists?) on every filer: **1,016 held a stale page** after the first ~350 filers had been
  refreshed. The 1,732 first written here was counted by `filingTo` and was wrong.

## Earlier CIKs: measured and decided 2026-12-05

**Who.** 252 of the 3,802 grid filers have filed an 8-K12B or 8-K12G3, the successor-issuer forms.
132 of those had no annual report under their CIK before it, so their earlier history sits under
another CIK. 91 of the 132 succeeded since 2010, which is when XBRL begins; for the other 41 there
is nothing to recover. The 91 include Alphabet, Disney, BlackRock, Broadcom, Medtronic, Eaton,
Cigna, ICE, UBS, Marvell, APA and ExxonMobil.

**Where the predecessor is named.** Not in our own rows: `security_filing` names another CIK for 2
of the 132, Navient and Real Brokerage, which were recovered from the HTML index by #194. Not in the
8-K12B either: all 91 are filed by the successor alone, and 82 name the predecessor only by a
defined term ("successor issuer to Old Disney"). **The predecessor's own deregistration names it by
CIK**: SEC's full-text search (`forms=15-12B,15-12G,15-15D,25-NSE,25`, from 5 days before the
8-K12B to 35 after, 130-260 hits) lists Google Inc. (1288776) filing on the day of Alphabet's 8-K12B,
and Exxon Mobil Corp (34088) the day after. A hit is a candidate when its name, with suffixes
dropped, appears in the 8-K12B's text, or its ticker matches the successor's: 66 of the 91 have one.

**Verification by figures** compares the successor's company facts with the candidate's, keyed on
(concept, unit, start, end), counting only values that end before the 8-K12B. Counting all periods
mistook predecessors that kept filing as subsidiaries: APA and Apache read 0.60 and Dow 0.39; before
the succession they read 0.99 and 0.88.

| Agreement before the succession | Candidates |
|---|---|
| Wrong (an acquiree, a party to the merger, an exchange, a bank) | 0.00 to 0.07 |
| Genuine, typical | 0.81 to 1.00: Disney 1,159/1,179, BlackRock 619/632, Medtronic 578/603, ExxonMobil 230/230 |
| Genuine, lower | 0.32 to 0.74: Cyberonics for LivaNova 0.32 (a changed fiscal year), Pinnacle 0.40, Lionsgate 0.53, Colony for DigitalBridge 0.73, Liberty Global 0.74 |

With at least 20 shared values and at least 30% equal, 53 of the 91 have a verified predecessor
(13 have candidates and none passes; 25 have no candidate: UBS, AB InBev, Bunge, HF Sinclair, Apollo,
Six Flags, Ferrari, TIM, Pembina, Weatherford and 15 smaller). Two have two verified: Broadcom (Broadcom
Ltd 0.93 and its co-registrant Broadcom Cayman L.P. 0.96) and DigitalBridge (Colony Capital 0.73 and
NorthStar Asset Management 0.44, a three-way merger). Years gained, counting any predecessor fact
before the succession in a year the successor states nothing: ExxonMobil 18, Paramount 16 (for
Paramount Skydance), BlackRock 15, AngloGold 14, Expro 14, NorthWestern 13, Navient 13, Disney 9.

**Decided (the user, 2026-12-05):** verified means at least 20 shared values before the
succession and at least 30% of them equal; where two candidates verify, the one with more equal
values is the predecessor and the other stays in the table, verified and unused; the 25 with no
candidate wait for a second source
([note](2026-12-05-successors-the-deregistration-search-cannot-name.md)).

**The design:**

- `market.sec_predecessor (successor_cik, predecessor_cik, succession_date, k12b_accession, shared,
  agreeing, verified, checked_at)`, written by the lane, so a rejected candidate and its numbers
  stay visible.
- A succession asset over `grid:sec_filer`. Stage 1 fetches, for a filer whose submissions show the
  form before its first annual report, the 8-K12B document, the deregistration search and each
  candidate's company facts. Stage 2 verifies and writes the table.
- A verified predecessor joins `grid:sec_filer`. Its own stage 2 maps to no security and writes
  nothing, and its own 8-K12B is found the same way, so a chain (Broadcom Inc ← Broadcom Ltd ←
  Avago) is followed.
- The successor's stage 2 reads each verified predecessor's raw company facts and submissions. It
  takes only periods ending before the succession that the successor does not state itself, with
  `source_code` `sec-xbrl`.

## Earlier CIKs, built 2026-12-05

muffin-deployment#579 (`market.sec_predecessor`, deployed 18:30) and muffin-ingest#231.

- `raw_sec_succession` and `sec_predecessor` run in the filer job after `sec_filing`. A successor
  is a filer whose `security_filing` holds an 8-K12B or 8-K12G3 filed under its own CIK before any
  annual report under it. A non-successor asks nothing.
- An adopted predecessor joins the CIK grid and is fetched like a filer. Its partition parses its
  head, and the head's parse reads the predecessor's filings, labels, spans and facts filed before
  the succession.
- **Read-only drive on production before the merge** (the branch's assets, every write
  intercepted):
  - West Fraser/Norbord 3 of 102, rejected;
  - Alphabet/Google 720 of 804, adopted;
  - Disney/TWDC Enterprises 18 1,159 of 1,179, adopted, and 21st Century Fox 0 of 41;
  - ExxonMobil/Exxon Mobil Corp 230 of 230, adopted.
- **What the chains reproduce.** ExxonMobil gains annual statements for every year 2006 to 2025,
  459 of the predecessor's filings, and revenue equal to the frozen edge `sec` rows' operating
  revenue in 2009 to 2014, 2016, 2017 and 2018 to 2020. The 2015 figure differs (239.9 bn against
  259.5 bn), a different revenue line chosen. Disney gains 2007 to 2019 and 342 filings, its revenue
  equal to the edge's in every year.

### The first live parse took 57 statements away, and the fix (muffin-ingest#233)

The backfill of the 52 adopted chains (`imnhizsb`, 2026-12-05 23:36 UTC) gained 5,574 statements
and **retracted 57 in six successors**. That breaks the rule this note exists for, so the cause was
found before anything else was decided:
- **Nutrien, Biglari, Sohu, Finance of America, Noble, Paramount Skydance** were affected. One
  calendar was built from both companies' reports, and the predecessor's reports changed the
  successor's own years.
- **Sohu's** predecessor filed 10-Qs, so its 20-F years lost the quarters and halves computed for a
  filer with no 10-Q.
- **Paramount Skydance's** first report, a stub, stopped being its first and became a transition,
  which hosts no quarter.

The fix builds the successor's calendar and statements alone, exactly as before it had a
predecessor. The chain only adds:
- the predecessor's whole years before the successor's first period;
- its quarters in the successor's years before the succession, where the successor's calendar has
  none of that label (Alphabet's first 10-Q was Q3 2015, so Google's Q1/Q2 2015 had no period);
- its rows only where the merged calendar can label them, and no own row of the same statement and
  type lies within 20 days.

Measured over production's raw, read-only, all 52 chains:
- **0 lost**;
- 5,517 gained, every one with a period to label it;
- no calendar key or canonical-label conflict.

**20 rows are not added, all Biglari's.** Its own calendar holds a 2014 calendar year and no 2015,
so the predecessor's 2014–2015 periods have nowhere to sit. The chain parse had written them, so
the re-parse retracts them.

**A CHAIN MUST ONLY ADD, AND THE TEST HAS TO MAKE THE TWO CALENDARS DISAGREE.** The project test
that covers the merge (#231's) passed with the defect in place, because the trimmed AAPL fixture
holds no 10-Q before the synthetic succession, so the chained calendar never turned quarterly.
Giving the predecessor two 10-Qs makes the shipped code lose three quarter rows. That is the case
the loss check reported, and the fixture never built it.

### Live, 2026-12-06

muffin-ingest#233 rolled at 08:36. Backfill `dzddtgqc` re-parsed the 51 predecessor keys at stage
2, in 2 runs that succeeded by 10:17:
- `chain_rows` 4,663, of which `chain_row_held_by_successor` 809 and `chain_row_off_calendar` 20
  (Biglari's, as measured);
- `statement_changed` 373;
- `statement_retracted` 57. These are the rows the bad parse added that #233 does not produce
  (5,574 against 5,517), not a loss.

Then, read-only against production: every statement each of the 52 successors produces with no
chain is held, 5,764 of 5,764. So nothing the successor states alone is missing, and that covers
the 57 lost on 12-05.

## Done when

Every family above is either reproduced by a Dagster lane (shown by a query) or kept by the user's
decision, and step 11's drop list names only rows a lane reproduces.

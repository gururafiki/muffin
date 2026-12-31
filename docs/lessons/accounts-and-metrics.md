# Accounts, metrics and earnings

Read this before working on: statements, SEC company facts, metrics, TTM, fiscal calendars, ratios, earnings, insider trades.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **SEC throttling looks like absence.** A 39-fund pass reported "no filing found" for EPP and ILF;
  both ingested perfectly alone. A non-ok response turned into `null` reads as "this fund does not
  file" — a permanent condition inferred from a transient one. Retry, and never let a fetch failure
  return the same value as an empty result.
- **Units can be MIXED inside one provider response.** In `equity/fundamental/metrics`,
  `profit_margin` (0.62966) and `return_on_equity` (1.14288) are FRACTIONS while `dividend_yield`
  is already a PERCENT (NVDA 0.46, Samsung 0.65) — and `dividend_yield_5y_avg` is a fraction again
  (0.0005), in the same object. One shared `pct()` rendered NVIDIA at a 46% dividend yield on the
  deployed page: wrong by two orders of magnitude and entirely plausible-looking. Format per
  field, and read the rendered page, not the diff.
- **THE TWO STATEMENT PROVIDERS SHARE ALMOST NO FIELD NAMES, so a metric's provider spelling is
  DATA.** Measured 2026-08-20 on the deployed openbb-api (AAPL, annual): `sec` and `yfinance`
  income statements share **4 of 40** field names and one of the four is `period_ending`, which is
  not data. Balance sheets share 14 of 52/70, cash flows 8 of 45/54. Pre-tax income is
  `total_pretax_income` on one and `total_pre_tax_income` on the other — **one character**, so it
  reads as a typo and "correcting" it silently empties the series for that provider. SEC reports no
  free cash flow line and no total debt at all; both are derived. Since migration 88 made SEC the
  preferred provider, `security_statement.data` genuinely holds two vocabularies, and
  `data->>'free_cash_flow'` returns null for every SEC period — **the better half of the data** —
  with no error. Hence `market.metric` + `market.metric_source_field` (migration 89): the metric and
  each provider's spelling are rows, so a third provider is a row. Every seeded field name was
  verified present in the measured wire response; none was transcribed from memory.
- **SEC's STATEMENTS ARE GENUINELY MULTI-CURRENCY, which is why the label could never be guessed.**
  Of the first 522 rows: USD 333, **EUR 111, DKK 30, PEN 24, TWD 24** — foreign private issuers
  file 20-F in their own currency. 36% would have been wrong under a USD default. Depth landed as
  measured too: **2008-12-31 .. 2026-01-25**, 13.4 periods per security (min 8, max 18) against
  yfinance's 4. Note `security_statement_current` exposes the new `currency` only via `st.*`; the
  app still labels from `security.currency_code` (the QUOTE currency), so the view needs an
  effective `reporting_currency` before the UI can use it — correct data nothing consumes.
- **DERIVING NEEDS NO PROVIDER, so it is SQL — and that changes what the backlog MEANS.**
  `market.derive_security_metrics` turns 105,927 statement periods into a metric series in one
  statement: no worker limit, no rate limit, no batching, no negative cache, because it has none of
  those problems. Consequently `pending_metrics` is a DRIFT COUNTER (statement periods that produced
  no metric — i.e. the catalogue's field names no longer matching the provider), not a work queue:
  the function re-derives everything every run, so a queue would always be empty and say nothing.
  Expected non-zero and stable; the TREND is the signal.
- **CAPEX SIGN DIFFERS BY PROVIDER, and the wrong sign is not obviously wrong.** yfinance sends
  capital expenditure NEGATIVE (a cash outflow), SEC POSITIVE (a purchase). Free cash flow must use
  `abs()`: subtracting a negative ADDS the capex and reports free cash flow ABOVE operating cash
  flow — impossible, and it reads as merely optimistic. Likewise **a computed row must say so**:
  derived rows carry `source_code = 'derived'`, because `metric.is_derived` cannot answer the
  per-row question (free cash flow is REPORTED by yfinance and COMPUTED for SEC), and without a
  distinguishable marker a re-run cannot tell its own output from a provider's figure and replaces
  the provider's answer with arithmetic.
- **A DERIVATION'S BACKLOG MUST BE "NOT DONE **OR** RE-FETCHED SINCE", AS ONE PREDICATE SHARED WITH
  THE WORK.** `pending_metrics` first asked "has no metric at all", which would call a re-fetched
  statement done and keep the number derived from the old one — live risk, since
  `security-statements` is rewriting rows across the universe as SEC supersedes yfinance. The
  condition that covers both halves is "no metric for that (security, period) whose `fetched_at` is
  at least as new as the statement", and the VIEW and the FUNCTION now share it rather than being
  two descriptions free to disagree.
- **A TIME WINDOW IS NOT A SCOPE — right after a drain, EVERYTHING is inside it.** The derived
  passes (free cash flow, total debt) were scoped `where fetched_at > now() - interval '10 minutes'`
  to stop them walking the whole table. Measured in production the moment the backlog settled:
  `{"written":576828,"pages":21,"remaining":28}` — 576,828 upserts with **28** statements left to
  derive, because the previous run had written those ~750,000 rows minutes earlier. On a 10-minute
  cron that is ~600k upserts and the matching WAL every ten minutes for ever, on one Always-Free
  node, while `written` and `pages` both read as throughput. **A pass that follows another must be
  scoped to what that one TOUCHED** — capture the keys with `returning` into a temp table and join
  them. Exact, no clock, and it cannot drift with how often the resource runs.
- **AN ANTI-JOIN MUST BE KEYED AT THE GRAIN OF THE WORK, NOT THE GRAIN OF THE ENTITY.**
  `derive_security_metrics` asked "does this security have any metric for this period" — and all
  three of a period's statements (income, balance, cash) share that key, so deriving the income
  statement marked the other two done **for ever**. Production did not show it, by luck: the first
  drain ran against an empty table so all three kinds sat in one page and were derived together. It
  bites at every PAGE BOUNDARY and whenever `security-statements` rewrites only some of a period's
  rows — which is precisely what SEC superseding yfinance does. Ask the question through the table
  that defines the grain (`metric_source_field` says which metrics a statement kind can produce)
  rather than inventing a key.
- **HALF THE SEC FILERS REPORT IN IFRS, AND `companyfacts` PUTS THEM UNDER A DIFFERENT TAXONOMY.**
  The first real `security-xbrl` run returned `noFacts: 10` of 20 — every one a foreign private
  issuer (AB InBev, Ryanair, Equinor, Santander, Novo Nordisk, TSMC, BHP, Nokia). They file 20-F
  under IFRS, and AB InBev's taxonomies are exactly `['dei', 'ifrs-full']` — **no `us-gaap` node at
  all**. Reading one taxonomy marked ten good filers absent for 30 days with no error while the
  resource reported success. Concept names differ per taxonomy (`Revenue` vs
  `RevenueFromContractWithCustomer…`, `Equity` vs `StockholdersEquity`), measured across five
  filers at 14-15 of 15 metrics each. **AND THE UNIT KEY IS THE REPORTING CURRENCY** — Novo
  Nordisk's facts sit under `DKK`, Nokia's under `EUR`, TSMC's under `TWD` *and* `USD` (a
  convenience translation). So the currency arrives free and per filer; where several exist the one
  with the MOST data points wins, because picking USD by habit relabels kroner as dollars. Verified
  live: Banco Santander revenue €66,088,000,000, annual and quarterly.
- **`market.security_officer` / `security_eps_history` / `security_filing` / `earnings_calendar` /
  `insider_trade` / `security_profile` all landed 2026-08-21..22** with backlogs bounded by fund
  weight and cursors rather than negative caches — boards, filings and earnings dates all change, so
  an absence is never permanent for any of them.
- **A COMPANY EXPECTED TO LOSE 0.10 THAT LOSES 0.05 HAS BEATEN THE ESTIMATE.** Dividing a surprise
  by the SIGNED consensus rather than its magnitude reports that as -50% and flips the sign for
  every loss-making security. And `earnings_calendar.period_ending` is a MONTH while a metric's
  `as_of` is a DATE: a 52/53-week fiscal calendar closes on the Saturday nearest the month end,
  landing in the FOLLOWING month about half the time, so an exact month match silently drops most of
  US retail and tech. Widen by a week each side — and make the fixture's quarter end OUTSIDE the
  named month, or the mutation passes clean.
- **`form_type` FILTERS AND `form_group` DOES NOT.** Unfiltered, `filings` is dominated by Form 4s
  and 144s. `form_type=10-K,10-Q` returns exactly those two (comma separated, measured).
  `form_group=annual` returns Form 4s regardless — a no-op that reads as a working filter returning
  honest results, which is the worst kind of wrong.
- **A FOREIGN PRIVATE ISSUER FILES 20-F AND 6-K *INSTEAD OF* 10-K AND 10-Q**, never as well — BABA
  returns twelve 6-Ks and no 10-Q. Any rule classifying filings must know both vocabularies, or
  every foreign annual report is labelled an "event": the same shape as the binary-conditional-over-
  three-values bug already recorded here.
- **THE SPLIT IS THE FEATURE IN A FILING LIST.** A company files dozens of 8-Ks a year and one
  annual report, so a date-ordered list buries the 10-K under press releases. The fixture proves it
  by making the 10-K the OLDEST row — a panel that merely sorts by date puts it last, and flattening
  the groups fails both the ordering and the grouping check.
- **A NET SHARE FIGURE MISREPRESENTS INSIDER ACTIVITY, AND THE ARITHMETIC IS RIGHT.** One officer
  exercising a large option grant outweighs a dozen colleagues buying, so a summary reporting only
  net shares says "insiders sold" about a company four of them were buying.
  `security_insider_summary` therefore counts distinct PEOPLE on each side as well, and the UI leads
  with the people. The fixture has to make the two DISAGREE — four buyers against one much larger
  seller — and must give one buyer TWO trades, or `count(*)` and `count(distinct owner)` return the
  same number and dropping the people count passes clean. It did, until that was fixed.
  **No buy/sell verdict is offered**: selling is often a scheduled 10b5-1 plan, tax withholding on
  vesting or diversification, and only buying carries a conventional signal — a bullish/bearish
  badge would be an interpretation the data does not support. Asserted both ways.
- **`insider_fetched_at` IS A CURSOR AND IS DELIBERATELY NOT NAMED `%_missing_at`.** Insiders keep
  trading, so "no Form 4 this week" is never a permanent fact about a company — a negative cache
  here would be a claim about the future. The cursor is also NOT advanced when a fetch fails: a
  security we could not ask about must come back next run, not wait a week because the attempt
  errored. Contrast every `%_missing_at` column, which records a settled absence.
- **THE REPORTING CURRENCY WAS ALREADY FETCHED AND STORED — fifth instance of "the answer is
  already in a response you fetch".** Quarterly statements for foreign filers produced metrics and
  TTM and STILL no P/E, because the income/balance/cash endpoints carry no currency field, so every
  yfinance-derived metric has `currency_code` null and the gate correctly declined to divide.
  Samsung showed a net margin of 21.46% beside an empty P/E. `equity/fundamental/metrics` carries
  it and `security_fundamentals.raw->>'currency'` had held it all along. **It is the REPORTING
  currency, not the quote currency, and that was settled by probing the securities expected to
  DISAGREE**: BHP.AX quotes AUD and answers **USD**, SHEL.L quotes GBP and answers **USD**, while
  005930.KS and 7203.T answer their own KRW and JPY. Had it been the quote currency, using it would
  have made every ratio pass the gate that exists to stop dividing dollars by kroner. It is a
  FALLBACK and never an override — a metric that states its own currency states it from the filing.
- **A PRICE-BASED RATIO WAS A US-ONLY FEATURE AND NOTHING SAID SO.** Measured 2026-08-21 against
  the deployed `security_ratio_series`: AAPL/MSFT/NVDA return a P/E; **SAP.DE, 7203.T, 005930.KS,
  ASML.AS, TSM and BABA return NO ROWS AT ALL**. SAP.DE has price bars and statements back to 2016
  and only ANNUAL metrics — `derive_ttm` needs four consecutive quarters, and quarters came only
  from SEC XBRL `companyfacts`, which needs a CIK. **3,516 securities have one against 12,350
  equities**, so 72% of the universe could not show a valuation ratio and the section simply did
  not render. The fix was one parameter: `equity/fundamental/{income,balance,cash}
  ?provider=yfinance&period=quarter` returns 5 quarterly periods for all of them (Nestlé excepted —
  Swiss issuers report SEMI-ANNUALLY, a fact, not a failure). **The SEC path is annual-only
  (`period=quarter` answers 422) and the yfinance statement call passed `limit=4` with no `period`
  at all**, so nobody had checked what fraction of the universe the feature could serve. Ask that
  question of any feature built on a provider-specific key.
- **A FISCAL-YEAR END IS BOTH AN ANNUAL PERIOD AND A FOURTH-QUARTER ONE.** `security_statement` was
  keyed `(security_id, statement, period_ending)`, so SAP's 2025-12-31 arriving twice would have
  silently replaced the annual revenue with three months of it — **wrong by a factor of four, in
  the right units, with no error and an identical row count**. `period_type` had to join the key,
  and with it BOTH writers' `onConflict` **and both dedupe keys**: a stale dedupe key drops the
  quarterly row as a duplicate of the annual one before the upsert ever sees it.
- **A WHOLE-UNIVERSE PASS IS NOT A STATEMENT, AND IT PASSES UNTIL THE DATA GROWS.**
  `derive_ttm(null)` recomputed everything in one statement: 83,247 rows in ~14s when
  `security_metric` held 55,390 quarterly rows. The XBRL rebuild took that to **1,390,700** and
  every call began returning `canceling statement due to statement timeout` — and because
  `security-metrics` calls it last, the whole resource reported `ok: false` and the metric layer
  stopped. Found by driving the new resource and READING THE RESPONSE (`written: 103, ttm: 0`
  beside a timeout), not by a row count. I blamed the primary-key change from the previous PR
  first; the counts disproved it, and `security_statement` answered reads in 95ms throughout, so
  nothing was lock-blocked. **The input grew; the statement did not change.**
- **A RATIO IS COMPUTED PER BAR, AND MIXING PERIOD TYPES IN ONE SPAN PARTITION IS A BUG THAT
  TYPE-CHECKS.** financecharts stores `ADJ close` + `DILUTED EPS TTM` and divides; storing P/E
  would be a row per security per day per ratio, all stale the moment a restatement lands. So
  `market.security_ratio_series` joins each metric to the bars in the range it governs
  (`[as_of, next as_of)`) — a metric is STEPWISE, and a P/E that drifted between reports would be
  market movement that never happened. The trap: selecting `ttm` AND `quarter` for one metric puts
  both in the same `lead()` partition, so they cut each other's spans into fragments and the
  pivot's `max()` silently takes whichever number is BIGGER — a P/E four times off, on a chart,
  with nothing to indicate it. A **flow** takes `ttm` and a **stock** takes the latest `quarter`,
  selected by joining `metric.is_flow` (the same column `derive_ttm` sums on) rather than by a
  local list that can drift from it. Two further rules the mutations forced out: **EPS must FALL
  across reports in the fixture**, because with a rising series an unbounded span still yields the
  newer value through `max()` and the bug is invisible; and **two unknown currencies are not a
  match** — `null = null` is not true, but writing the test as `is distinct from` makes them equal
  and a metric of unknown currency gets divided into a price of unknown currency.
- **`security-xbrl` IS BOUNDED BY MEMORY, NOT BY THE 90s BUDGET, AND THE PRESSURE IS CUMULATIVE.**
  Measured 2026-08-21: 40 filers = 13s of the 90s budget and 0 failures; 100 filers is killed by
  the supervisor at 15s (`WorkerRequestCancelled`) — companyfacts payloads are 3-7MB each, so the
  page is a memory budget wearing a time budget's clothes. Raising it is the obvious optimisation
  and it is the wrong one. Worse, three runs 31s apart AT the safe page still got the third worker
  killed, so the GAP between runs is as load-bearing as the page size (45s holds). And a killed
  worker never calls `finish_refresh`, so it holds the in-flight lock for ~2 minutes — hammering
  through that costs more than waiting it out, and the `skipped: fresh or in flight` it returns
  reads as a TTL skip rather than as the wreckage of the previous call.
- **A KEY WIDENED IN THE SCHEMA MUST BE WIDENED IN EVERY READER, AND THE VERIFY SCRIPT IS THE ONE
  THAT GETS FORGOTTEN.** `market-verify` failed with *27 derived metrics disagree with the filing
  they came from* and **the data was right in every case**. `check_derived_metrics` indexed
  statements on `(statement, period_ending)`, so a security holding BOTH an annual and a quarterly
  filing for 2025-12-31 kept whichever row the dict saw last and compared an annual metric against
  three months of revenue. **The arithmetic named it before the code did**: every disagreement had a
  served/filing ratio of 2.9-4.8, which is a year over a quarter, not drift. Verified directly —
  annual metric 595,965,682,000 against annual filing 595,965,682,000, quarterly 150,188,010,000
  against quarterly 150,188,010,000, both correct and paired crosswise. Migration 106 had already
  put `period_type` into the primary key, both writers' `onConflict` and both dedupe keys for
  exactly this reason; the verify script was the one place it never reached. **When a fiscal-year
  end can also be a Q4, grep for every reader keyed on `(security, period_ending)` before believing
  any of them.**
- **A GUARD CAN FIRE ON ITS OWN BLIND SPOT, AND THAT IS NOT DRIFT.** `check_derived_metrics` began
  reporting `compared 0 values` the day `security-xbrl` started: it samples `security_metric` by
  recency, the newest rows were all `sec-xbrl`, and those are written straight from company facts
  with no `security_statement` to compare against. Failing loudly was correct — a check that
  verified nothing must never read as one that passed — but the fix is to scope the sample to what
  the check is ABOUT, and to derive that scope from the mapping table rather than "everything except
  X", so the next non-statement source cannot silently empty it again.

- **THE FILING INDEX WAS SHALLOW BECAUSE OF A `limit=40`, NOT BECAUSE SEC IS.** `security_filing`
  held 126,312 rows and looked healthy while the accounts forms by year ran **2026: 8,450 · 2024:
  8,070 · 2021: 27 · 2018: 1 · 2015: 4** — a recent-filings table wearing a filing index's name, and
  segment depth is exactly filing depth. SEC's submissions API returns the COMPLETE history in one
  keyless request (Amazon: 114 accounts filings back to 1997), **carries `sic` in the same payload**
  (sixth instance of "the answer is already in a response you fetch"), and states `isXBRL` per
  filing so the segment resource never spends two requests on a 1998 filing to learn there is
  nothing to read. Two shapes to handle: the main document nests its parallel arrays under
  `filings.recent`, an older page is the SAME arrays at the TOP level with no wrapper — reading only
  the first returns nothing for every historical page, which looks exactly like a filer with no
  history. And `isXBRL` is 1/0: `Boolean("0")` is TRUE.
- **`index.json` IS NOT A RELIABLE FILE LISTING.** Diageo's and Infosys's 20-F directories report
  **4 items** (the xbrl zip and three zero-length index files) while the HTML index for the same
  directory lists the full set including the instance. Trusting it concludes "this filing has no
  XBRL" for exactly the foreign private issuers the feature exists to reach — and records it as
  permanent. There is an HTML fallback for this reason.

## Observability (added 2026-08-27)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#observability-added-2026-08-27).)

- **AN ESTIMATE IS NOT IN A FILING, WHICH IS WHY SURPRISE HISTORY CANNOT BE DERIVED.** Actual EPS
  is computed from statements for **8,923 securities over 20 years**; the consensus that existed
  BEFORE a 2019 report is a fact only someone recording it at the time holds. Checked and rejected
  as sources: FMP `estimates/historical` is per-SYMBOL gated (AAPL/MSFT return 10 rows; SAP.DE,
  005930.KS and BHP.AX all 402, and its 502 was masking that 402); yfinance
  `estimates/consensus` is global and free but returns PRICE TARGETS, not EPS estimates;
  seeking_alpha `forward_eps` answers "No estimates data was returned".

## The two nights that judged four decisions, and the workspace move (2026-09-19)

(The day's main subject is in [dagster.md](dagster.md#the-two-nights-that-judged-four-decisions-and-the-workspace-move-2026-09-19).)

- **SEC PUBLISHES A DAILY INDEX, SO "REFRESH WHEN A NEW REPORT LANDS" COSTS ONE REQUEST A DAY.**
  `Archives/edgar/daily-index/<yyyy>/QTR<n>/form.<yyyymmdd>.idx` measured **780 KB in 0.35 s** with
  form type, company, CIK and path per filing — 172 accounts forms on 09-18. One
  `@observable_source_asset` over it covers ~3,516 issuers; polling each issuer's submissions would
  be 3,516 requests to save a fetch. **Observe at the grain the provider PUBLISHES, not per
  subject** — an observation that costs more than the work it gates is not an optimisation.

## Phase 4 step 5: the schema, and a TTM wrong for 3,439 companies (2026-10-10)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#phase-4-step-5-the-schema-and-a-ttm-wrong-for-3439-companies-2026-10-10).)

- **A WINDOW RULE THAT COUNTS ROWS ADMITS ONE MISSING PERIOD.** `derive_ttm` summed any four
  quarters within 370 days. Four consecutive quarters span ~273 days, so 370 also admitted Q1, Q2,
  Q3 and the NEXT Q1. SEC's XBRL resource writes Q1–Q3 only, because the 10-K carries the fourth,
  so that was most of the table:
  - 81,515 TTM revenue rows in 3,439 securities spanned 341–370 days;
  - 2,819 rows were consecutive;
  - Apple's TTM revenue at 2025-12-27 was 457.45bn, against a true 435.62bn.

  Every TTM ratio inherited it. It was found by measuring the window SPANS of stored TTM rows while
  designing something else, not by any guard. The fix:
  - derive the fiscal Q4 as the year less its three quarters (source `derived-q4`);
  - require 240–300 days;
  - retract what the rule no longer produces.

  **Bound a window by the span of consecutive periods, not by a year.**
- **Yahoo's own quarterly series already carries the fiscal Q4.** Apple 2025-09-30 = 102.466bn,
  exactly FY − Q1 − Q2 − Q3. Only the SEC path lacks it.

## Phase 4 step 6: the company lane (2026-10-11..13)


muffin-ingest#107 (library, rolled 10-11) and #110 (defs, waits on #428's deploy). Spec:
[docs/specs/2026-10-10-yahoo-company-data.md](../specs/2026-10-10-yahoo-company-data.md), *As built*.

- **A RATIO A PROVIDER COMPUTES ACROSS TWO UNITS IS WRONG BY EXACTLY THE UNIT FACTOR.** Yahoo
  converts `bookValue` to the quote's MAJOR unit, then divides a price still in pence, cents, agorot
  or fils by it: VOD.L's P/B reads 62.9 for 0.63, NBK.KW's 1,664 for 1.66. BHP.AX and 0992.HK
  quote in one currency and report in another and are RIGHT, so "convert when the currencies
  differ" would have broken the correct ones. `defaultKeyStatistics.forwardPE` divides the price as
  quoted by EPS in the reporting currency (VOD.L 1,001 for 11.8). Measured on 18 listings in 13
  currencies before writing a rule.
- **YAHOO'S STATEMENT WINDOW ROLLS PER LINE, NOT PER PERIOD.** Samsung's 2025-03-31 quarter keeps ten
  of the ~180 lines the edge stored in August. A newer document covering a period with fewer lines
  is a narrower window, not a retraction, so stage 2 takes the newest value any document carries for
  each (period, line) and the writer merges into the stored jsonb (`merge_json`).
- **THE EARNINGS DATE NAMES THE NEXT REPORT**, so it cannot say "fetch, the company has reported":
  the moment it would, it has moved on. `defaultKeyStatistics.mostRecentQuarter` and
  `lastFiscalYearEnd` name the newest period reported, and equalled the timeseries' newest period on
  all 17 listings measured, half-yearly reporters included.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

- **A QUARTER TWO SOURCES REPORT ARRIVES TWICE, DAYS APART, AND A TTM THAT COUNTS ROWS REFUSES THE
  YEAR. MY LIVE SUBSET BROKE APPLE'S P/E TO FIND IT.** SEC dates a quarter by its last day and Yahoo
  by the month end. For a 52/53-week filer (Apple, much of retail and tech) the two differ by days.
  - **The failure.** `derive_ttm`'s window counted rows, so four rows held two quarters, the window
    spanned under 240 days, and the rule refused it. Its retraction then removed the TTMs that had
    been right. Apple's P/E went from 39.15 to 51.74, on a TTM EPS from mid-2025.
  - **Already present.** ATROB, WOLF and MMED had been frozen the same way for a year by the edge's
    own Yahoo quarters, and nothing reported it.
  - **The fix (muffin-deployment#439).** Within ten days, the higher-priority source's quarter stands
    for the quarter.
  - **Its cost.** Comparing `source_priority()` on every probed row made the read 4.4x slower.
    Comparing only cross-source pairs keeps it flat (1.05 s against 1.17 s per 1,000 securities).
  - **A refusal rule's retraction needs checking against the case it refuses.** Declining to publish
    a wrong number is right. Retracting a right one because a second source arrived is not.
  - **A local subset over a database with no SEC quarters cannot see an interaction with them.**
    Compare a live subset's SERVED numbers before and after, not only the rows it wrote.
- **ONE DATE PER METRIC STILL SPLITS A PERIOD, BECAUSE A TABLE PIVOTS ON THE DATE.**
  `security_metric_series` collapsed a quarter's two dates per metric, so SEC's revenue sat on
  06-27 and Yahoo-only R&D on 06-30, and Apple's quarterly tab showed four "2026" columns with
  alternating blanks. muffin-deployment#441 clusters across all of a period's metrics.
  - **A tie must go to where the rows sit, not to the later date.** SEC states IFRS 9/15/16 opening
    balances on the day AFTER a year end, so "later" would have moved SAP's FY2016 to 2017-01-01.
    That was found by running the new view as a temporary view against production and comparing
    every row before shipping. The fixture had no such row, so the replay could not have found it.

## The company lane's first day, and two TTM rules it exposed (2026-10-18)


The first scheduled `yahoo_companies` day: 18 of 18 runs SUCCESS, every counter summing, `throttled
0`. Measurements in `docs/deferred/2026-10-17-the-company-lane-s-first-rotation.md`. Three defects
were fixed the same day and a fourth is open, each found by reading production rather than by any
check.

- **A TTM's FOURTH-QUARTER BOUNDS WERE WRITTEN FOR A 13-WEEK CALENDAR.** `derive_ttm` derived SEC's
  missing Q4 only when Q1 to Q3 spanned 170–200 days and Q3 to the year end 80–100.
  - Costco, PepsiCo, AutoZone and Domino's file 12/12/12/16 weeks: 168 and 112 days, 119 in a 53-week
    year. They had no TTM at all, and their P/E stood on the fiscal year (COST 54.32 against 49.75 on
    the TTM).
  - Found by spot-checking COST's P/E, not by any count.
  - **Measure every gap shape over the whole table before choosing bounds, then read every year the
    new bounds admit:** 18 securities, all legitimate or refused by another guard.
- **A QUARTER COUNTED TWICE WITH ANOTHER MISSING STILL SPANS A YEAR.** The window tested only that
  four rows spanned 240–300 days, so one quarter under two dates plus one quarter absent passed.
  Sources of such pairs:
  - SEC re-dates a 52/53-week quarter (ATI 2023-09-30 and 10-01);
  - restatements file a quarter twice (YUM 2016 Q1 as 03-19 and 03-31);
  - a fiscal-year change makes Yahoo serve both calendars (Greif's newest TTM EPS of 7.845 counted a
    summer twice).

  797 of 1,004,396 accepted windows were affected. **The threshold came from the distribution of the
  smallest gap**: 783 windows at 0–32 days and 14 at 33–44, against 198 at 55–64, where genuine
  years live. Jack in the Box's 12-week quarter is dated by Yahoo 59 days after the one before. So the
  threshold is 45, half a quarter, and 60 would have removed real years: one fixture keeps each
  side honest (muffin-deployment#443).

## Phase 5 step 2a, and a stall that was waiting for the label pass (2026-10-25)

(The day's main subject is in [database.md](database.md#phase-5-step-2a-and-a-stall-that-was-waiting-for-the-label-pass-2026-10-25).)

- **TWO ROWS OF ONE PAGE FOR ONE UPSERT KEY FAIL THE WHOLE PAGE, AND THE DERIVATION HAD IT.**
  `derive_security_metrics` maps a statement's `FY` and `annual` period types to one `annual`
  metric. The 2,259 `FY` rows (`sec`) have yfinance `annual` twins on 4,694 metric keys across 57
  securities. A page holding both raises `ON CONFLICT DO UPDATE command cannot affect row a second
  time`, which fails that page and every page after it, the TRL stall's shape. It is latent only
  because the twins are never underived together, and the step-8 label pass re-queues every
  statement of a security at once. Found by re-deriving three companies with the CURRENT function
  in a rolled-back transaction as a control for the new one: the control failed before it compared
  anything. This file's own rule ("the same conflict key twice fails the whole upsert") had never
  been applied to a derivation, only to writers fed by a provider. The page now keeps one statement
  per key, by priority then `as_of`.

## Tiingo retires, Arca stops vouching, and the statement key carries the provider (2026-10-25 evening)

(The day's main subject is in [database.md](database.md#tiingo-retires-arca-stops-vouching-and-the-statement-key-carries-the-provider-2026-10-25-evening).)

- **A SPLIT VOCABULARY HAD THE APP SERVING TWO ROWS FOR ONE YEAR.** `security_statement_current`
  chooses one row per period type and period. SEC's `FY` and yfinance's `annual` were different period types,
  so for 47 year-statements on ten probe symbols (MSFT 14, SAP.DE 14, JPM 13) the app served SEC's
  and Yahoo's rows side by side. Converting `FY` to `annual` under the provider key serves them once,
  by priority. Read the rows a change removes, not the count: 344 before against 297 after looked
  like lost data and was a duplicate going away.

## Phase 5 step 4, and a week of red market-verify (2026-10-29)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#phase-5-step-4-and-a-week-of-red-market-verify-2026-10-29).)

- **A RETRACTION OVER AN EMPTY ANSWER DELETES EVERYTHING, SO GUARD WHAT MAKES IT EMPTY.** With no
  fiscal calendar, every company fact is refused as off the calendar, and `retract_unproduced`
  would then delete every statement the filer has. No calendar means no statement write and no
  retraction.

## Phase 5 steps 6-7a: parity, and two things not to turn on yet (2026-10-30)

(The day's main subject is in [dagster.md](dagster.md#phase-5-steps-6-7a-parity-and-two-things-not-to-turn-on-yet-2026-10-30).)

- **A LABEL REACHES A METRIC ONLY THROUGH THE DERIVATION.** `label_fiscal_periods` labels statements,
  and the derivation copies the labels into the metrics it writes. The edge's `security-xbrl` wrote
  `sec-xbrl` metrics straight into `security_metric`, so those are never labelled: 658 annual ones
  for SAP, Toyota and Vodafone, even in the years their calendar covers, and Vodafone's 55
  quarterly balance-sheet metrics with no quarterly statement anywhere. They are replaced as the
  filer lane derives each period. Anything it does not reproduce is listed at the contract.
- **A RELABEL RE-QUEUES THE DERIVATION, BUT ONLY A DEPENDENCY RUNS IT.** The derivation is eager on
  `yahoo_statement` and `sec_statement`, not on the calendar, so labels written by hand sat
  underived (175 statements, exactly the relabelled rows) until the derivation was launched. In the
  company job the calendar runs in the same run as `yahoo_statement`, which is what triggers it.

## The CIK grid (2026-11-01)

(The day's main subject is in [dagster.md](dagster.md#the-cik-grid-2026-11-01).)

- **A REPORT DATE EQUAL TO THE FILING DATE IS NOT A PERIOD END.** SEC fills `reportDate` with the
  filing date where the filer gave none. Seventeen of Equinor's 20-Fs of 2003-2018 carry one, so the
  calendar built a March year beside its real December one. Two of them, 25 days apart, made a
  25-day year whose computed H2 ended before it started, and `fiscal_period_check` failed all 50
  filers in that run. 233 annual reports in ~100 securities carry such a date, and 215 grid filers
  do counting 10-Qs. The rule already caught a LONE one (Walmart's 2009 10-K) as a stray, which is
  why a run of them went unseen. **A pure builder must never emit a row the table's check refuses:**
  one bad filer failing 49 good ones is the batching lesson again, met in a database constraint.
- **A REPORT DATED DAYS BEFORE ITS FILING IS NOT A YEAR END EITHER, BUT A QUARTER CAN BE.** Some
  filings carry a signing date: Forward Air's 10-Ks for 2007 and 2008 are dated 8 and 2 days before
  filing and made a February calendar. Over 55,000 annual reports, real month ends begin at 15-21
  days, so an annual report within 14 days names no year end (#160). The same window on 10-Qs would
  have dropped real quarters: 91 month-end quarter ends sit at 8-14 days. Measure each population
  before carrying a threshold from one to the other.
- **A DERIVATION'S COST IS THE ROWS IT WRITES, SO A PAGE SIZED BY ENTITIES DRIFTS AS HISTORIES
  GROW.** `derive_ttm` took 1,000 securities a call, measured at ~5 s when most held five Yahoo
  quarters. A SEC filer from the grid writes ~480 TTM rows, so one call wrote a whole batch's
  re-queue (237,035 rows in 222 s) and twice passed `ingest_rw`'s 120 s timeout. Timing a page with
  nothing to write (27 s for 1,000, rolled back) cannot show it; the runs' own `ttm_written`
  metadata did. Now 100 (#161).

## Building the seven decisions on Phase 5's notes (2026-11-04)


muffin-deployment#489-#491, muffin-ingest#162-#163. Three of the decisions met a fact the decision had
not seen, and each was measured before it was built.

- **AN AMENDMENT RESTATES THE LINES IT CORRECTS, NOT THE WHOLE FILING.** A Form 4/A can restate one
  derivative grant and leave the same day's open-market purchase standing. Keying "superseded" on
  owner and day dropped 81 real lines in the 90-day window. The key is the amendment's own grain:
  owner, day, derivative flag and transaction code. SEC's insider data sets mark an amendment the
  same way the XML does: its own accession, nothing naming the original.
- **THE TWO TERMS OF A DIFFERENCE MUST SHARE A VINTAGE.** Computing Q2 = H1 - Q1 from each term's
  latest filing paired a Q1 restated in 2023 with a half year never restated, giving +7.0 m against
  a restated -0.5 m. The subtrahend is the figure as it stood when the minuend was filed. Even
  then, 4% of computed quarters differ from SEC's own stated ones, through restatements and recasts
  (a Q3 10-Q's nine months on a new basis, less a half year on the old). **An external benchmark
  settles accuracy where the internal one cannot:** 627 of 636 computed quarters are within 1% of
  Yahoo's stated figures. So the computed figure fills only what nothing states, and ranks below
  any stated one.
- **A stated Q2/Q3 SEC cash row is usually one line.** 1.4 lines on average, operating cash flow in
  956 of 17,247. That is why computed quarters are their own rows under their own source (the
  derivation chooses per metric by `source_priority`), not lines merged into the stated row.
- **A DERIVATION THAT GROUPS BY SOURCE MUST KNOW WHICH SOURCES ARE COMPUTED FROM WHICH.** The
  computed quarters went live, TTM free cash flow for SEC filers doubled (10,382 -> 21,703), and TTM
  operating cash flow barely moved (11,746 -> 12,372). `derive_ttm` derives the fiscal Q4 as the year
  less its three quarters, and required those quarters to share the year's source. The year is
  `sec-xbrl` while Q2 and Q3 are now `sec-xbrl-ytd`, so no Q4 and no TTM formed. Free cash flow
  escaped only because all of its rows are `derived`. `data_source.computed_from` now names the
  source a computed one comes from (#493). **The five-filer live subset had looked complete because I
  read free cash flow, the metric that happened to work.** Read every metric a change feeds, not the
  one you set out to fix.

## The calendars rebuilt, and a retraction the derivation never saw (2026-11-08)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#the-calendars-rebuilt-and-a-retraction-the-derivation-never-saw-2026-11-08).)

- **A DERIVATION THAT ONLY UPSERTS CANNOT FOLLOW ITS INPUT'S DELETES.** The SEC filer lane retracts a
  statement a re-parse no longer produces, and `derive_security_metrics` left the metric derived
  from it standing, label and all. Its source-priority guard then kept the lower-priority yfinance
  statement at the same key from replacing it. So #164 fixed both calendars it was written for, and
  `check_one_period_one_point` still failed on exactly those two companies. 1,286 labelled metrics
  had outlived their statements. Fixed by an AFTER DELETE trigger on `security_statement` (#499),
  the other half of the BEFORE UPDATE requeue trigger beside it. **When adding a derived table,
  ask what deletes its inputs**: "an upsert cannot retract" again, one table downstream of the
  rule that already covers the writer.

## Step 10, a narrower gate, and analyst actions from Yahoo (2026-11-08 evening)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#step-10-a-narrower-gate-and-analyst-actions-from-yahoo-2026-11-08-evening).)

- **An action Yahoo states twice in a day needs the timestamp in the key.** AAPL's 971 analyst
  actions hold two same-firm, same-day pairs, at different seconds. `security_price_target` is keyed
  on `(security_id, source_code, published_at, analyst_company)`.
- **TWO PROVIDERS DO NOT NAME ONE EVENT THE SAME WAY, SO PRECEDENCE IS PER ENTITY, NOT PER ROW.** The
  first view hid a finviz action only where Yahoo stated the same firm, ignoring case, on the same
  day. On the live run, 29 of the 42 finviz rows still shown were Yahoo actions under another
  spelling ("BofA Securities" against "B of A Securities", "Robert W. Baird" against "Baird"), some
  a day apart. Since #505, `security_analyst_action` serves each company from its best source
  alone. Before matching events across providers, read the overlapping rows: the fixture had
  matching names, so the test passed.

## An outflow is stored negative (2026-11-08 night)


muffin-deployment#507. Found by investigating a unit-flip alert that had fired once, on 11-07 at
03:06, and cleared within the hour.

- **A PROVIDER'S SIGN CONVENTION IS PART OF ITS SPELLING, AND IT CHANGES WHEN THE PREFERRED SOURCE
  DOES.** SEC company facts tag capex, buybacks and dividends paid as positive payments, while Yahoo
  and openbb state them negative, as a cash-flow statement does. Measured share of rows above zero:
  0.98 against 0.00 (capex), 0.74 against 0.01 (buybacks), 0.94 against 0.01 (dividends). No other
  cash-flow metric differs. The difference had been there all along; it surfaced when the 11-07 SEC
  history made company facts the preferred source for ~3,700 filers. The user decided outflows are
  negative. `metric_source_field.sign` carries the provider's convention, and the derivation
  multiplies by it. `-abs()` would also hide a filer that tagged a payment negative.
- **A SUM OVER TWO SIGN CONVENTIONS IS WRONG, NOT MERELY INCONSISTENT.** A TTM takes the best source
  per quarter, so a SEC filer's window mixed SEC's positive quarters with Yahoo's negative ones.
  Apple's TTM capex read **+189 m** for the year to 2026-09-26, against −9.04 bn.
- **A GUARD WRITTEN ON A SIGN ASSUMES THE SIGN.** The fourth-quarter guard ("a non-negative series
  cannot leave a negative remainder") would silently stop applying to capex once capex is stored
  negative. A mirror for every metric would refuse a loss-making company's profitable Q4.
  `metric.is_outflow` makes the guard judge each metric in its natural orientation. When a change
  flips a stored sign, grep the derivations for comparisons with zero.
- **AN IN-PLACE REPAIR IS THE ATOMIC WAY TO MIRROR A RE-DERIVATION.** Re-queueing 192,371 cash
  statements would have left about an hour of half-flipped companies, and it could not reach 3,356
  rows the edge wrote with no statement behind them. Negating in place took 117.6 s for 249,501
  rows: `fetched_at` is in two of `security_metric`'s six indexes, so no update is HOT. Moving
  `fetched_at` re-listed 3,358 securities in `pending_ttm`. The 23:17 floor run of the derivation
  drained them in 836 s: 34 pages, 217,339 TTM and fourth-quarter rows. Afterwards 271,437 backed
  rows equal sign × statement, 0 differ.

## The historical segment backlog, amendments, and pg_cron headroom (2026-11-21)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#the-historical-segment-backlog-amendments-and-pg_cron-headroom-2026-11-21).)

- **AMENDMENTS ARE MOSTLY NOT RE-FILINGS.** Measured on 30: every 10-K/A and 40-F/A sampled (10 of 10)
  was a cover page or Part III, carrying no segment fact. 10-Q/A, 20-F/A, 10-KT and 10-QT carried them
  1–4 times in 4–6, each as a full re-filing of the period: a sign corrected, or the only XBRL for its
  year. **Measure a form by fetching it before marking it.** Six instances of eight under 40 KB told
  the story before any parse.

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)


muffin-deployment#531-#533, muffin-ingest#187-#192, muffin-ui#144. Record: the Phase 6b spec's
*Steps as built*.

- **EDGAR LISTS A FILING'S DIRECTORY UNDER ANY CIK AND SERVES ITS DOCUMENTS ONLY UNDER A FILER'S.**
  `index.json` answered 200 under the security's current CIK and named the instance, while the
  instance itself answered 404. Checked directly: Supernus's 2021 Q1 instance answers 200 under
  1356576 and 404 under 1625297; Navient's 2025 Q2 instance answers 200 under 1593538 and 404 under
  2152623. A company that changes CIK (a merger, a new holding company, a redomicile) therefore has
  its older filings recorded as "no instance" and stamped at the current parser version, so nothing
  re-asks. That is "a wrong name is not a missing security", in a new lane. Measured over every
  filer's newest raw answer: 116 SEC filings unreadable now, 42 of them filed under a predecessor
  CIK (Navient, Supernus, Real Brokerage), 60 over the 32 MB gate, 14 with no instance listed.
  `index.json` echoes whatever CIK the path names, so it cannot reveal the right one.
  [note](../deferred/2026-10-04-the-historical-segment-backlog-is-rising.md), step 5.
- **YAHOO'S `calendarEvents` PAIRS THE LAST REPORT'S DATE WITH THE NEXT QUARTER'S ESTIMATE.** The
  date stays until the company sets the next one; `earningsAverage`, `Low`, `High` and
  `revenueAverage` are always the current, unreported quarter's. SAP's answer of 11-19: date
  2026-10-21, average 1.98 = `earningsTrend` `0q`, against the October report's own 1.83. Found by
  rendering the stock page against production ("Last earnings 21 Oct · Was expected 1.98"), not by
  any test. muffin-ingest#192 drops the estimate when the date is past on the day Yahoo answered,
  in the exchange's zone. Validation had measured 61% of Yahoo's dates as past at fetch time and
  drawn the right conclusion for the date ("nasdaq stays the source for US dates"), but never asked
  what the estimate beside it was for.

## Reading what the readers got wrong (2026-11-22)

(The day's main subject is in [reading-reports.md](reading-reports.md#reading-what-the-readers-got-wrong-2026-11-22).)

- **THE FILER IS NAMED ON THE HTML INDEX, AND ONLY THERE.** EDGAR answers `index.json` and
  `<accession>-index.htm` under any CIK, and serves the documents only under a filer's (the bullet
  of 11-22 above). `index.json` echoes the CIK the path names. The HTML index prints
  `<company> (Filer) … CIK=<n>` for each filer, so on a 404 the lane reads it and asks once more
  under that CIK (#194). It recovered all 42 predecessor-CIK filings: Supernus, Navient, Real
  Brokerage. Only `Filer` counts: a `Subject` or `Filed by` company holds no documents.

## What the edge held, and a stale page that deleted quarters (2026-12-05)


muffin-deployment#577, muffin-ingest#228 and #229. Note:
`docs/deferred/2026-12-05-what-the-edge-held-that-the-dagster-lanes-do-not.md`.

- **A FROZEN SOURCE KEEPS ITS OLD RANK, AND A RANK CHANGE DOES NOT MOVE A DERIVED METRIC.** `sec`
  sat at 250 above Yahoo, so SMFG served openbb's −¥2.30 T "revenue". Lowering it changes
  `security_statement_current` at once, but `derive_security_metrics` keeps an existing metric
  unless the new row ranks at least as high, and nothing re-derives a statement that lost its key:
  the losers must be re-queued. Measured rolled back: 11,348 values in 1,127 companies move.
- **SEC REWRITES A FILER'S OLDER SUBMISSIONS PAGES, AND A STALE ONE DELETED QUARTERS.** The main
  document holds the newest thousand filings; the older pages are rewritten as filings leave it.
  Stage 1 held "an older page never changes", so filings between a stale page and the main document
  were in neither, and every re-parse retracted their quarters (Arista Q1 2022, Paylocity Q1 FY2020,
  measured gone). 1,016 of the 1,806 filers with older pages still held a stale one after the first
  ~350 were refreshed. Found by a gate whose baseline and branch had read raw an hour apart, which is
  the other lesson: **a gate over raw that production is still writing must run both sides at the
  same moment**, or it measures the writes.
- **A LISTING'S FIELD IS NOT A PROPERTY OF WHAT IT LISTS UNTIL MEASURED ON A FRESH PAIR, AND THE
  FIRST FIX ASSUMED IT WAS.** #228 judged a page current by SEC's `filingCount` and `filingTo`. On
  384 pages fetched seconds after their listing, `filingTo` equalled the page's newest filing date
  on only 227 (AMD: listed to 2018-02-21, newest filing 2018-02-20), while `filingFrom` equalled its
  earliest on all 384. So every page read stale the moment it was fetched, and stage 2's new guard
  held back 53 of the first 100 filers the re-read reached. The fix (muffin-ingest#230) compares the
  count and the earliest date, and was checked against an independent test over all 1,806 filers
  (distinct accessions against what SEC lists): no disagreement. The count alone misses 62 pages
  holding the listed count over a shifted range. **Before comparing a stored object with a listing
  of it, compare a freshly fetched pair field by field**: one query, and it would have caught this
  before the roll.
- **SEC'S `reportDate` CAN BE A DAY OFF THE FIGURES** (EOG's 2011 10-K: 12-30 against facts ending
  12-31, a Saturday), and the lane matched facts to the calendar by exact end. Keep SEC's date
  wherever any filing states a figure on it: moving to the report's own majority re-dated Tyson's
  2010, which really ended 10-02 while its own 10-K tags 09-30.
- **A SPAC'S CIK BEGINS WITH THE SHELL'S STUB YEAR**, held as a transition, so the operating
  company's full year before its first 10-K (SoFi, IonQ, Rocket Lab: FY2020) was refused.
- **A RE-REGISTERED COMPANY LOSES EVERYTHING UNDER ITS OLD CIK.** ExxonMobil's new holding company
  (CIK 2115436, first filing an 8-K12B on 2026-07-01) has filed one 10-Q and no annual report, so
  the lane builds it no calendar and holds no SEC statement for Exxon at all; the old CIK 34088
  holds 2006 to 2026-Q1. (Corrected 2026-12-05: I first wrote it had no company facts. It has 510,
  and 230 of them overlap the old CIK's, all equal.) 252 of 3,802 filers have filed an 8-K12B,
  and 132 of those had no annual report under their CIK before it. **The 8-K12B is filed by the
  successor alone and names the predecessor only by a defined term** ("successor issuer to Old
  Disney"). **The predecessor's own deregistration names it by CIK**: SEC's full-text search
  (`forms=15-12B,15-12G,25-NSE,25`, a date window) lists Google Inc. (1288776) filing on the day
  of Alphabet's 8-K12B, and Exxon Mobil Corp (34088) the day after.
- **THE PREDECESSOR IS VERIFIED BY ITS FIGURES, AND ONLY VALUES BEFORE THE SUCCESSION COUNT.**
  Comparing two CIKs' company facts on (concept, unit, start, end): wrong candidates (an acquiree,
  a merger partner, an exchange) agree on at most 7% of shared values, genuine ones on 32 to 100%.
  Counting later periods too mistook predecessors that kept filing as subsidiaries (Apache under
  APA 0.60, Dow under DowDuPont 0.39; before the succession 0.99 and 0.88). The same rule decides
  which facts the chain reads: only those the predecessor FILED before the succession, or a
  subsidiary's later restatement would be read as the company's history (muffin-ingest#231, whose
  test plants one).
- **A HISTORY ADDED TO A COMPANY MUST ONLY ADD. MERGING ITS INPUTS TOOK 57 STATEMENTS AWAY.**
  #231 built one calendar from a successor's and its predecessor's reports, and the first live parse
  retracted 57 statements in six successors:
  - Sohu's predecessor filed 10-Qs, which made its 20-F years quarterly, so their computed halves
    went;
  - Paramount Skydance's first report stopped being its first and became a transition.

  muffin-ingest#233 builds the successor alone and adds the predecessor's whole years before it,
  its quarters where the successor has none, and its rows only where a period labels them:
  0 lost, 5,517 gained over all 52 chains. Two rules:
  - **Measure a history merge as with-versus-without per company, keyed on the row, before it goes
    live.** The count of rows gained says nothing about rows lost.
  - **The project test passed with the defect in place**: the trimmed AAPL fixture holds no 10-Q
    before the synthetic succession, so the two calendars never disagreed. The fixture has to build
    the case the loss check names.

## US earnings after Nasdaq (2026-12-22)

(The day's main subject is in [dagster.md](dagster.md#us-earnings-after-nasdaq-2026-12-22).)

- **AN EARNINGS ORDER IS NOT A STATEMENT ORDER.** `data_source.priority` ranks `alpha-vantage` (90)
  above `nasdaq` (60), so the edge's 79 retired Alpha Vantage histories would have displaced Nasdaq's
  quarters, and re-ranking it would reorder statements too. `market.eps_history_precedence` holds the
  earnings order; a source with no row ranks last rather than vanishing. The list chooses each quarter
  from one provider (decision 5), and the providers' share bases differ: 75 of 1,212 shared quarters
  differ by an exact split ratio
  ([note](../deferred/2026-12-22-earnings-quarters-sit-on-different-share-bases.md)).
- **A LAG LEARNED FROM ONE REPORT IS WORSE THAN A FIXED GUESS.** Dating Yahoo's frozen reports to
  quarters, the learned lag scored 195 of 249 against 220 for a fixed 7 days, because the test learned
  from a single report. Leave-one-out over 1,282 Nasdaq-dated reports of 30 companies chose
  `min(7, min(lags) − 3)`: 1,282 of 1,282, against 1,259 for a fixed 7 (every miss Costco's, whose
  12-week quarters move the gap). Score a rule the way it will be used.

## A segment split reads the column that adds up (2026-12-24)

(The day's main subject is in [business-lines.md](business-lines.md#a-segment-split-reads-the-column-that-adds-up-2026-12-24).)

- **A FORM MARKED "CARRIES NOTHING" WAS NEVER SAMPLED.** 3,394 tagged 6-Ks of 346 foreign companies were
  never read. Canadian National files its whole year on one, and its 40-F holds no figure at all; BP,
  Toronto-Dominion and Scotiabank file their quarters there. 45 fetched and parsed settled it in two
  minutes. (The untagged 226,340 stay out: the queue takes only `is_xbrl`.)

## Hong Kong's reader, and a worker that ran out of memory (2026-12-24 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#hong-kongs-reader-and-a-worker-that-ran-out-of-memory-2026-12-24-evening).)

- **ONE YAHOO DOCUMENT CAN STATE TWO CURRENCIES.** A company that changed its reporting currency has
  older periods labelled with the old one and converted to the new; the newest period's currency is
  the document's.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)


muffin-ingest#317 to #329, muffin-deployment#651 to #663, muffin-ui#160 to #163. Record:
`docs/specs/2026-12-27-finishing-the-ingestion-move.md`, *As built*.

- **ONE ODD QUARTER IN A FIFTY-COMPANY TEST LED TO 450 COMPANIES SHOWING PART OF THEIR REVENUE.** Reading more SEC
  names gave American Express one quarter 60% above its neighbours. The new name was right; the old ones were its fees.
  Where a filer states both its whole revenue and its contract revenue, the list ranked the contract figure first, for
  years. **When two names for one line disagree, count which of them an outside source agrees with, over everything
  held**: 723 against 128 settled in a minute what no check inside a filing could show.
- **WHAT A NAME MEANS IS A PROPERTY OF THE COMPANY, NOT OF THE PERIOD.** Of 307 filers whose two figures differ, only
  two go both ways. So it is settled once per company, and the answer holds for the years nobody else covers. A choice
  per period, or a better order for everyone, breaks the companies that use the name differently (General Mills,
  Hasbro, Chevron).
- **MOST US BANKS TAG NO REVENUE AT ALL.** Fees stood in for it, or nothing did. Net interest income plus non-interest
  income is what they publish, and where a stated total differs from that sum the sum is right 95% of the time.
- **A PROVIDER LEAVES A FIGURE OUT OF SOME ANSWERS, AND THAT IS NOT "IT HAS NONE".** Yahoo omitted the market value of
  94 companies in one week, Moutai and TCS among them. The lane wrote the empty answer over last week's figure, and the
  page fell back to August's. Keep the held figure and its date.
- **A PRICE IS ON TODAY'S SHARES AND A FILING IS ON THE SHARES OF ITS DAY.** NVIDIA's earnings per share read 6.63,
  1.13, 3.85 and 0.17 in four years, all as filed. Store the day a figure was stated, and restate it when deriving.
  Found by drawing one company's price-to-earnings over ten years, not by any check: each figure matched its filing.
- **WHOSE SHARE IS IT?** A receipt stands for 2 to 2,000 of the shares its company reports, and the SEC's figures are
  per share while the price is per receipt (43 companies, TSMC and Alibaba among them). The SEC's and Yahoo's share
  counts for the same periods give the number.
- **A STEADY DISAGREEMENT DOES NOT SAY WHO IS WRONG, SO ASK A THIRD FIGURE.** Digital Realty's two counts also stand at
  a steady four, and there Yahoo is the one split four ways too often. Yahoo's count of priced units settles it. I had
  the rule written for "foreign receipts" when three American names in the list of matches showed it was not enough.
- **A SHARE COUNT CAN BE STATED IN MILLIONS WITHOUT SAYING SO** (McDonald's 716.4). Net income over earnings per share
  says what it should come to.
- **"THE NEWEST FILING WINS" NEEDS TO ASK WHAT KIND OF FILING.** SEC's company facts include proxy statements, whose pay
  table repeats five years of net income tagged by hand. Filed after the annual report, it won: Medtronic's 3,676 million
  became 3,676 dollars, and Kymera's loss a profit, in about 90 companies (FedEx, Schwab, PG&E). `sec_facts` skips forms
  ending in 14A or 14C.
- **COMPARE EVERY LINE WITH THE OTHER PROVIDER, NOT ONLY THE ONE YOU CAME FOR.** One query over 265,095 pairs of yearly
  figures, sorted by how many are 15% apart, took a minute and found the proxies, the insurers' missing medical costs
  (UnitedHealth 51 of 365 billion) and the foreign filers' missing bonds (TSMC 32 of 958 billion). Then ask of each
  difference whether it is a definition: ours equalled Yahoo's "as reported" operating income in 99% of cases.
- **A FALLBACK THAT IS ALL OR NOTHING VANISHES WHEN THE BETTER FIGURE FIRST APPEARS.** The ratio view used yearly
  earnings only for a company with no trailing figure at all. Yahoo's first trailing ones are of 2026, so SAP's and
  TSMC's price-to-earnings charts lost every year before. Fall back per period.
- **BEFORE KEEPING OLD ROWS BECAUSE "NOTHING ELSE HOLDS THEM", LOOK EACH VALUE UP IN THE SOURCE.** 28,035 figures came only
  from the retired SEC rows. Matching each to the company's own filing said which names they came from: most were lines
  filed in parts, which the new reader could put together for everyone, and many were a different line altogether.
- **A NAME THAT IS RIGHT FOR FOUR COMPANIES IN FIVE IS RIGHT FOR 98% ONCE EACH COMPANY'S OTHER YEARS ARE ASKED.** The same
  answer then holds for the years nobody else covers. The rule that applied one answer to everyone (depreciation without
  its amortisation, right two times in three) was dropped instead.
- **ASK WHAT SHARE OF COMPANIES HOLDS EACH LINE.** Outside the SEC all had a net income, 93% a gross profit and 88% a
  revenue. That one table found 1,478 companies with no revenue and 2,700 with no total debt. Every check until then
  compared the figures we hold, and none looked at the ones we don't. It is sampled daily now
  (`market.sample_line_shares`, the coverage dashboard, the alert `muffin-line-share-fell`).
- **A PROVIDER LEAVES A TOTAL OUT AND STATES ITS PARTS, OR LEAVES A LINE OUT BECAUSE IT IS ZERO.** Its other lines say
  which. Measure the rule on the companies that state everything, and use only the part that holds: debt fully
  accounted for means no long-term debt; a remainder is long-term debt only 83% of the time, so it is not read.
- **ONE ROW STOPPED EVERY COMPANY'S FIGURES FOR THE THIRD TIME** (a currency nobody listed, two rows for one key, a share
  factor of zero), because a page is one statement. The page is now worked out one company at a time when it fails; the
  one that fails is set aside with its error and raises the data alert (muffin-deployment#668). Do the same for any
  derivation that takes a page of companies in one statement.
- **TEN DECIMALS ARE NOT TEN FIGURES.** Meridian's five reverse splits multiply to 0.0000000000012, which `round(x, 10)`
  makes zero. Round by the size of the number.

## The names a company uses, and three checks that were wrong (2026-12-29)


muffin-ingest#331 and #332, muffin-deployment#669.

- **7,700 FIGURES PUT RIGHT AND 214 PUT WRONG IS NOT DONE UNTIL THE 214 ARE LOOKED UP.** In the companies' own answers
  they were five shapes: one debt under two names added up (GE HealthCare, Costco), a loss filed without its sign, a late
  report with a typing slip (Nutanix's 1,507m profit for a 255m loss), a part read as the whole, a total with a part added
  again. One ranking of names cannot be right for everyone; the company's other years say which name it means.
- **A RULE WRITTEN FOR ONE COMPANY UNDID INTEL'S.** "The other name states less, so this one is the whole" was Carter's.
  Asking that the parts ADD UP to it kept Carter's and gave Intel its 13.0 bn back. Only the run over all 3,808 filers
  showed it, after 868 had come out clean.
- **YAHOO'S FIGURE IS NOT ALWAYS THE LINE.** It gives Kinetik the profit it shares with its partners, and utilities their
  depreciation without the rest. Net income stays the owners' share, and depreciation is never the smaller name.
- **MEASURE BEFORE LOOSENING A RULE THAT LOOKS TOO STRICT.** SEC's evening index names the day it was built, and we wait a
  day for it. The next evening's file held 12 to 51 more filings for that day, five times of six. The wait is right.
- **TOTAL NON-CURRENT ASSETS ARE NOT LONG-LIVED ASSETS.** A line's label was wrong for 870 companies for months, and every
  number under it was right. Compare a line with the total it belongs to: Disney's was 88% of everything it owns.

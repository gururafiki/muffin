# Finishing the ingestion move (Phases 7 and 8)

Planned 2026-12-27, after the user chose it as the next step. It covers the last two rows of
[the rework design](../superpowers/specs/2026-09-09-ingestion-rework-design.md) § 8: *Derived + serving* and
*Retirement*. Status: **decided and being built**.

## Why now, and what it gives

Every provider but one is collected by Dagster. The old system still runs for four small jobs, and keeps with it
two services, a scheduler of its own, 11 dashboard panels and 6 alerts that describe an ingestion which no longer
exists. Ending it gives:
- one place that says what ran, what failed and why;
- about 750 MB of memory back (`openbb-api` 619 MB, `supabase-functions` 131 MB), under limits of 2.5 GB;
- the hourly rebuild of the business-lines table, which was months from its limit, replaced by an update of what
  changed. **Correction, 2026-12-27:** this said business lines would reach a page sooner. They already do at once:
  a stock page reads `security_segment_current`, and only the dashboards, coverage and classification read the table.

## What is left, measured 2026-12-27

| What | How it runs today | Measured |
|---|---|---|
| Industry labels from Wikidata | the edge function, every 5 minutes | 2,929 of 12,873 equities have one. 0 waiting, about 10 new companies a month |
| One-stock refresh (the button) | the edge function calls Dagster | **pressed 0 times in 60 days** |
| Backlog counts | the edge function, hourly | 4 queues left of 26, one of them Wikidata's |
| Screener table (`security_facets`) | the database's timer, hourly | 11 s on average, 65 at most |
| Business-lines table (`security_segment_spine`) | the database's timer, hourly, rebuilt whole | **118 s on average, 458 at most, of 600 allowed**; 7.5 s in September |
| Monitoring samples (universe, coverage, quality) | the database's timer | 88, 94 and 17 s |
| `openbb-api` | a service | no request in 72 hours |
| Old data | tables and columns nothing writes | 44,542 statements and 30,578 metrics (`sec`), 71,497 insider rows without a filing number, 11 columns, `refresh_run` |

## The shape at the end

1. **Dagster runs everything that changes data.** The edge function, its scheduler (`cron_tick`,
   `cron_resource`, `cron_post`, `cron_sample`), the `supabase-functions` service and `openbb-api` are gone.
2. **The business-lines table is updated for the companies whose filings changed**, in the run after the lane that
   read them. A quiet hour changes 70 companies, and 500 take 6.6 s, against 118 s for all 10,853. A full rebuild
   compares both once a night, and says if they differ.
3. **The database's timer keeps only what watches the pipeline:** the three samples and its own clean-up. A
   monitor should not depend on what it monitors.
4. **The alerts ask Dagster.** "A resource stopped succeeding" becomes "a lane is past its freshness deadline",
   which most assets already declare and nothing reads. The run, tick and check alerts exist.

## Decisions

The user took the recommended option of each on 2026-12-27.

| # | Question | Options | Decided |
|---|---|---|---|
| 1 | The refresh button on a stock page | a. remove it; b. keep it, as a request row in the database that Dagster picks up within a minute | a |
| 2 | The business-lines table | a. update changed companies, check the whole nightly; b. rebuild it whole every hour, in Dagster | a |
| 3 | Wikidata's industry labels | a. move them to Dagster, every company asked again each quarter; b. keep what we have and stop asking; c. remove them | a |
| 4 | The old system's data | a. show what no new lane reproduces, then drop the rest 30 days after; b. drop on that proof at once; c. keep it for good | a |

**Proposed without asking, open to objection:**
- **No separate `api` schema.** The design meant to move the app's ~40 reads from `market` to `api`. Every table is
  already guarded by row-level policies and explicit grants, so it would change every read and nothing a reader
  sees.
- **`market.listing` becomes the derived view here** (postponed to this phase on 2026-11-29). **Correction,
  2026-12-27:** this said 50 companies would lose their symbol, which is what the old check counted. Compared by
  what a page shows, none does, so there is no list to decide on.
- **The legacy migrations folder goes**, with the CI steps that build the baseline from it. The baseline has
  rebuilt the database on its own since October.

## Steps, each ending live

| # | Repo | Change | Proof before the next |
|---|---|---|---|
| 1 | ingest | `raw_wikidata_industry` and `security_wikidata_industry` (decision 3), from the edge's query | same companies and labels as stored, over all 12,873 |
| 2 | deployment, ingest | The business-lines table and its per-company update; `serving_facets`; both in a pool of their own, so an hourly refresh never holds the lanes' database slot | equal to a full rebuild, row for row; the app's reads timed |
| 3 | ui | The button (decision 1) | rendered against live data |
| 4 | deployment | Alerts and panels on Dagster's freshness; the 4 queue counts join the universe sample; the 6 old alerts go | each new alert replayed on production, and made to fire |
| 5 | deployment | The edge function answers 410 for everything for a week, then goes with its service, its CI job, `openbb-api` and the cache's `/openbb/`. The guard that every provider is cached reads the ingest library's list | no call in a week |
| 6 | deployment | `market.listing` as the view | 0 companies lose a symbol but by the rule |
| 7 | deployment | The drops (decision 4), columns first | nothing reads them; what is not reproduced was shown |
| 8 | umbrella | CLAUDE.md, README and the market skills describe one system | — |

## Risks

- **A company whose rows were deleted changes nothing that is newer.** A re-read that finds no split withdraws the
  rows, so the update is keyed on the filings read since the last one (`segments_parsed_at`), not on the rows.
- **The nightly comparison is what makes the partial update safe.** It writes a count, and a difference is an ERROR
  check, not a silent repair.
- **Losing data by a drop.** Nothing goes until its rows are compared with the new lane's, by key, and the ones
  only the old system holds are listed (the rule of 2026-12-05).

## Left out

New data sources, comparing business lines across companies, and reading scanned reports. Each was offered on
2026-12-27 and comes after this.

## As built

**Step 1, Wikidata (muffin-ingest#317).** Thirteen buckets of companies, one asked a week, so every company is asked
again each quarter; the question goes by ISIN, by LEI and by SEC number. Compared over all equities before it
shipped: 2,816 of the 2,929 labelled companies read the same, 105 gained labels, 60 lost one that Wikidata has since
renamed or removed, and 652 more companies have one.

**Step 2, the served tables (muffin-deployment#651, muffin-ingest#318).** `security_segment_spine` is a table.
Triggers on the segment figures and their vocabulary list the companies to update, and `serving_tables` updates them
hourly with the screener table, in a pool of their own. `segment_spine_rebuild` computes the whole at 14:40 UTC and
compares: a difference warns, and a hundred fail. Two older lanes gained the freshness deadline they lacked, the
nightly price lane among them.

**Step 3, the button (muffin-ui#160).** Gone, with the code that called the edge function.

**Step 6, the listings (muffin-deployment#654, muffin-ingest#319).** Measured on production, old table against the view:

| | Result |
|---|---|
| Companies losing their symbol, currency or regulator code | none |
| Companies found at Hong Kong's exchange | 13 more (HSBC, Prudential, Manulife) |
| Old or foreign symbols that lead to a company's page | 4,973, now about 21,800 |
| Shown symbols that change | Storage King, to `SKG.AX`; three companies that had none get one |

The old table stays as `listing_legacy` until step 7.

**Found on the way.**
- **Capital expenditure was missing from 2,347 of 10,261 annual SEC reports**, and free cash flow with it: filers
  state it under names we did not read. Twelve names added (muffin-deployment#653), each checked against Yahoo's
  figure for the same company and year.
- **About 450 companies showed a part of their revenue as all of it** (muffin-ingest#322). Where a filer states both
  its whole revenue and its revenue from contracts with customers, the reader took the contract figure. For a
  landlord, a lender or a company with leases that is a part: American Express read 24.8 bn for 2017 against 33.5 bn.
  It is now settled once per company, by Yahoo's figures where they exist: of 307 filers whose two figures differ and
  whom Yahoo covers, 249 agree with it only through the whole, 56 only through the contract figure, two both ways.
  Tested over 3,257 filers' stored answers: 723 yearly and 746 quarterly figures become right, 4 become wrong, and
  about 7,600 periods change. Found by reading one odd quarter in the fifty-filer test of the names above.
- **Most US banks showed their fees as revenue, or no revenue** (muffin-ingest#323, muffin-deployment#659). They tag no
  total. Net interest income plus non-interest income is added per filing, and both lines are kept. Over 302 banks'
  stored answers: 499 yearly and 1,332 quarterly fee figures replaced, none of them right, and 3,066 yearly and 10,513
  quarterly periods filled. The sum is a median 2% from Yahoo's figure.
- **Long-term debt was read as total debt** where a filer states a broader non-current name beside it
  (muffin-deployment#658): 244 yearly and 197 quarterly figures become right.
- **94 companies showed August's market cap** (muffin-deployment#655, muffin-ingest#320): Yahoo leaves the figure out
  of some weekly answers, and the lane then erased the one it held. The sector page read August's for every company.
- **Earnings per share stood on the shares of the day they were filed, prices on today's** (muffin-deployment#661,
  muffin-ingest#324). About 1,070 SEC filers have split their shares since 2009; NVIDIA read 6.63 for fiscal 2019 and
  0.17 for 2023, and its page showed a price of 0.45 times earnings for 2018. `security_statement.share_basis` is the
  day a figure was stated, and the derivation restates it for every split since. Of the figures filed before a split
  that Yahoo also states, 78 agree only once restated and 18 only as filed, those mostly for splits of the last weeks.
  A spin-off's price adjustment, which Yahoo files under the same kind, changes no share count and is left out.
- **A receipt stands for several shares** (muffin-deployment#662). TSMC reports per ordinary share and is priced by a
  receipt for five; Alibaba by one for eight. 43 companies. The number is learned from the share counts the SEC and
  Yahoo state for the same periods, and from Yahoo's count of priced units, which says whose count is the odd one: for
  Digital Realty and FirstEnergy it is Yahoo's. Every number found is the published one.
- **Share counts stated in thousands or millions** (same change): McDonald's 716.4. About 15 filers, whose
  price-to-sales was up to a million times off.
- **Depreciation left out amortisation, and current debt left out loans and commercial paper** (muffin-deployment#661,
  muffin-ingest#324). Yearly figures that agree with Yahoo: depreciation 1,702, now about 5,300; current debt 1,581,
  now 3,278.
- **A ratio used a figure nobody stated any more.** NVIDIA stopped stating the line its free cash flow was computed
  from, so its 2020 figure priced the shares at 7,736 times cash flow in 2025. A figure now ends 18 months after its
  period.
- **The stock page's income statement put quarters beside years and credited Yahoo for the SEC's figures**
  (muffin-ui#161).
- **A pay table overwrote net income** (muffin-ingest#325). A proxy statement repeats five years of it, tagged by hand
  and filed after the annual report: 75 companies off by a thousand or a million (Medtronic, FedEx, Schwab), 12 with
  the wrong sign.
- **Two lines were read in part** (muffin-ingest#325, muffin-deployment#663). A health insurer's cost left out the care
  it pays for (UnitedHealth 50.7 of 364.7 bn). Long-term debt left out bonds for foreign filers (TSMC 32 of 958 bn), and
  was empty for companies that name only convertible notes or a credit line: 326 of the 400 figures now added are
  Yahoo's. About 150 filers' cost of revenue, stated without depreciation, was not read.
- **Price-to-earnings and price-to-book charts of foreign companies began in 2026** (muffin-deployment#663,
  muffin-ui#162). The yearly figure now counts until the first trailing one: SAP 13 weekly points, now 573.
- **A "whole" that states less than another of the filer's own lines is no whole** (muffin-ingest#326). 106 companies'
  figures change; it is read last instead of first.
- **Profit included the minority owners' share, and one debt was counted twice** (muffin-ingest#327), both found by
  reading what moved AWAY from Yahoo's figures in the re-read. Leaving proxy statements out (#325) had also removed the
  only place some companies name their own net income; it is now the shared profit less the others' share (Texas
  Roadhouse, Welltower). T-Mobile, Devon and AMD file one debt under two names. 327 companies. Over 611 filers, net
  income: 133 yearly figures become Yahoo's and 1 stops being; current debt: 44 and none. A third rule, for totals of
  depreciation that leave out amortisation, was right 95 times and wrong 47, so it was dropped.
- **Earnings per share were shown without cents** in the financial statements (muffin-ui#163): UnitedHealth's 13.23
  read "$13". Found by opening four pages on live data.
- **Lines a filer names in parts were missing** (muffin-ingest#329), found by asking what the old SEC rows still
  supply: 28,035 yearly figures in 1,116 companies. Each was looked for in the company's own filing.
  - The valid ones are mostly lines stated in parts. The new reader now puts them together for every filer: selling,
    general and administrative cost (shown for 1,421 of 3,422 before), total liabilities, gross profit, share-based
    pay, and revenue and cost under the names retired in 2018. Over 789 filers: 31,171 more figures, none lost, 1,910
    equal to Yahoo's and 22 not.
  - Whether a line put together is the company's line is settled per company by Yahoo's figures for its other years.
    That takes administrative cost alone from right 81% of the time to 98%.
  - Many of the old figures are wrong: `goodwill` with other intangibles in it, `operating income` that is revenue,
    `total equity` that is a reserve. For 2021 and later they agree with Yahoo 32% (current debt), 50% (operating
    income), 60% (administrative cost) and 74% (net income) of the time. Where old and new differ and Yahoo can say,
    the new one is right 14 times and the old one never.
- **Names that are a line for some companies only** (muffin-ingest#330), found from the other side: every figure Yahoo
  states for 789 filers and the reader did not was looked up in the filers' own answers. 9% of companies name their cash
  only together with what is restricted, and one that owes no tax states no profit before it. Two dozen names, each
  read only where Yahoo's figures for the company's other years confirm it: 15,687 more figures over the 789, 903 equal
  to Yahoo's and 25 not.
- **Two more companies were held twice** after a change of ISIN: Storage King and Public Property Invest
  (muffin-deployment#664).
- **1,478 companies had no revenue** (muffin-deployment#665), 1,436 of them small ones in Japan and Korea. Found by asking
  what share of companies holds each yearly line: outside the SEC all have a net income, 93% a gross profit, 88% a
  revenue. Yahoo leaves its
  total out for them and states the parts, which come to the total in 51,734 of the 51,782 statements that state both.
- **About 2,700 companies had no total debt** (muffin-deployment#666): it is worked out from the long-term line, which
  Yahoo leaves out where there is none. Where leases and short-term debt account for all of it, the long-term part is
  zero. Where something is left over, nothing is read.
- **Earnings per share are missing for 1,816 Japanese and Korean companies** at Yahoo, and their own reports on our disk
  state them, with ten to fifteen years of accounts: [note](../deferred/2026-12-27-asia-s-accounts-are-in-the-reports-we-hold.md).
- **Yahoo's frozen earnings history is loaded** (approved 2026-12-22, run 2026-12-27): 3,105 companies asked, 2,787 answered,
  188 it has nothing for, 130 without a US ticker, none refused. 172,508 quarters of 2,711 companies, back to 1992. The page
  showed eight quarters and no way to the rest, so it gained "Show earlier quarters" (muffin-ui#164).
- **"Revenue ¥0"** stood on the pages of about 1,500 companies: the app read an empty figure as zero (muffin-ui#164).
- **No company's figures were worked out from 18:56 to about 20:35** on 2026-12-27: one company with five reverse splits had
  a share factor that rounded to zero (muffin-deployment#668).
- **After both were worked out** (20:40): 99.5% of companies outside the SEC hold a revenue (88% before) and 89% a total debt
  (76%); of SEC filers, 98% a total debt (83%).
- **The statements table** listed its lines in the order the rows came in and named four quarters "2026" (muffin-ui#165).

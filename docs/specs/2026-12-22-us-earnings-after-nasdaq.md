# US earnings after Nasdaq

Planned 2026-12-22. Replaces the `nasdaq_earnings_window` lane, which has failed daily since
2026-12-18 because Nasdaq's Akamai front refuses non-browser TLS fingerprints
(`docs/deferred/2026-12-22-nasdaq-refuses-non-browser-clients.md`).

## Decisions (the user, 2026-12-22)

| # | Topic | Decided | Rejected |
|---|---|---|---|
| 1 | Nasdaq | Stop the lane and find another source | Asking with a browser's TLS fingerprint (`curl_cffi`), which routes around a protection Nasdaq put up |
| 2 | Upcoming US dates and consensus | **Alpha Vantage `EARNINGS_CALENDAR`**, one request a day | Yahoo's calendar alone (61% of its dates are past at fetch time); FMP free tier (nearly empty) |
| 3 | Actuals and surprises | **A visit after each report**: the companies that reported the day before have Yahoo's `earningsHistory` collected the next morning, with the report date taken from the stored calendar row | Calendar only (surprise up to 7 days late at the weekly company visit); the Yahoo per-ticker history lane as the ongoing source (it stops in mid-2025) |
| 4 | Yahoo's per-ticker earnings history (1993 to mid-2025) | **Load it once**, under its own source code, beside Nasdaq's rows | Not loading it |
| 5 | The stock page's "Recent quarters" | **Per quarter, as each provider states it**: the best provider for each quarter, each row self-consistent, every provider named in the footer | Per quarter split-adjusted; one provider per company (Phase 6b decision 3, superseded) |
| 6 | The Nasdaq lane | Retired with its schedule; its stored rows and raw files stay | — |

Decision 3 was first worded as "the 03:30 company schedule also visits each company that reported".
Measured: up to 437 US reports on a peak day (2026-11-05), p90 141. The company job is partitioned by
security, and Dagster runs only contiguous partition ranges, so scattered reporters would be one run
each (~218 s a company run). The visit is therefore its own lane, partitioned by report day: one run
asks each of that day's reporters. The outcome is the one decided.

## What was measured (2026-12-22, from the node)

- **Alpha Vantage `EARNINGS_CALENDAR`** (`horizon=3month`, CSV, `application/x-download`):
  - **Size:** 101 KB, 1,689 rows, 2026-12-22..2027-03-22.
  - **Columns:** `symbol,name,reportDate,fiscalDateEnding,estimate,currency,timeOfTheDay`.
  - **Coverage:** every currency USD; 336 rows without an estimate; peak 316 reports a day (2027-02-04).
  - **Report time:** blank on 1,641 rows, `pre-market` on 33, `post-market` on 15.
  - **Share classes:** written with a dot (`MOG.A`, `UHAL.B`); our symbols use a hyphen (`MOG-A`).
  - **Matching:** 1,243 of 1,689 symbols match `market.symbol_security`.
  - **Key:** the free key allows 25 requests a day and is already on muffin-ingest
    (`ALPHA_VANTAGE_API_KEY`).
- **Yahoo `v1/finance/visualization`** (the endpoint `yfinance.get_earnings_dates` uses; cookie and
  crumb as for quoteSummary):
  - **Stops in mid-2025 for every company.** The newest report found was 2025-04..06 for all 30
    checked (AAPL 2025-05-01, ORCL 2025-06-11). It reaches back to 1993 (AAPL 127 reports, JPM 138).
  - **Fields accepted:** `ticker companyshortname eventname eventtype startdatetime
    startdatetimetype epsestimate epsactual epssurprisepct timeZoneShortName gmtOffsetMilliSeconds
    quarter fiscalyear dateisestimate eventid isin intradaymarketcap`.
  - **Fields refused** with 400 "include field is not a field": `fiscalquarter`, `periodenddate`,
    `revenueestimate`.
  - **No usable period field.** `quarter` reads `1` on every earnings row, so the fiscal period must
    be derived from the report moment.
  - **Event types:** `eventtype` `2` is an earnings report, `11` a shareholder meeting.
- **Deriving the period from the report date**, judged on 2,230 reports that Nasdaq dates in the
  overlap. The rule takes the latest month end, in the company's quarter-month cycle, at least 7 days
  before the report.
  - It is right 2,206 times (98.9%).
  - The misses are 52/53-week reporters such as COST, whose report date falls before the month end
    Nasdaq labels its quarter with.
- **The bases differ** (Yahoo against Nasdaq, same quarter, 1,212 compared):
  - 682 equal and 111 within 5 cents;
  - 75 differ by an exact split ratio, because Nasdaq keeps EPS as reported (AAPL ×4, NVDA ×4);
  - the rest differ by definition.

  The frozen Yahoo history is a third basis. It is adjusted only for splits up to some point
  (REX 1.38 where Yahoo today says 0.69, after the 2025-09-16 2:1 split), and inconsistently: its
  2025 NVDA rows omit the 2024 split.
- **Yahoo's `earningsHistory` already covers recent quarters.** The company lane collects it at each
  weekly visit, for 10,008 securities. For calendar Q3 2026 it holds 2,790 US companies against
  Nasdaq's 2,847, with an estimate on 2,779. It carries no report date.
- **Quarter keys align.** Of 12,377 Yahoo quarters inside Nasdaq's span, 11,976 sit on the same
  `period_ending`, none sit on a nearby but different date, and 401 have no Nasdaq quarter near them.
- **Report dates in the calendar:**
  - Yahoo's confirmed dates: 1,428 over the next 95 days, peak 88 a day;
  - Yahoo's estimated dates: 5,404, peak 426 a day.

## Design

### A. Alpha Vantage calendar (`defs/earnings`)

- **Provider `providers/alpha_vantage.py`:** `calendar(horizon)` makes one GET through http-cache's
  new `/alphavantage/` location. The stored URL redacts `apikey`. `classify(body)` returns:
  - `answered`: the CSV header is present;
  - `throttled`: JSON with `Information` or `Note`, Alpha Vantage's 200-with-a-message for an
    exhausted quota;
  - `refused`: JSON with `Error Message`;
  - `unreadable`: anything else.

  Only `answered` is a day held.
- **Partitions:** `alpha_vantage_days`, daily UTC from 2026-12-22 with `end_offset=1`. The partition is
  the day asked: Alpha Vantage serves no past snapshot, so no backfill exists.
- **Stage 1 `raw_alpha_vantage_calendar`:** pool `alphavantage`. Every answer is kept
  (`merge_on: [day, fetched_at]`). A day not answered fails the run.
- **Stage 2 `alpha_vantage_earnings`:** pool `sql`. It reads the run's newest day only, into
  `market.earnings_calendar` under `alpha-vantage`:
  - `symbol` is Alpha Vantage's spelling; the security is matched with the dot read as a hyphen;
  - `period_ending` = `fiscalDateEnding` as `YYYY-MM` (the form the UI renders);
  - report time `pre-market` stays as is, `post-market` becomes `after-hours`, and blank becomes
    `not-supplied`;
  - **retraction:** within the answer's window (its day to its last date), the rows the answer no
    longer lists are deleted. Rows dated before the day are kept: they are the report dates the
    history reads;
  - the 90-day prune of every source moves here from `nasdaq_earnings`.
- **Schedule `alpha_vantage_calendar`** at 07:10 UTC, Nasdaq's former slot. It ships STOPPED until the
  live run, then is declared RUNNING.
- **Check `alpha_vantage_calendar_is_current`** (WARN): rows dated ahead, written in the last
  36 hours. Freshness 36 h.

### B. The visit after a report (`defs/earnings`)

- **Partitions:** `report_days`, daily UTC. Partition D is the day the companies reported.
- **Who is asked:** securities with a calendar row dated D from Alpha Vantage, or from Yahoo with
  `is_date_estimate` false, that the price lane can ask (`prices.askable_subjects`). Yahoo's
  estimated dates are left out: a guess costs a request that usually finds nothing new, and the
  weekly visit still reaches the company. At most ~350 a day.
- **Stage 1 `raw_yahoo_after_report`:**
  - one quoteSummary request per company, for the modules `quoteType`, `calendarEvents`, `earnings`
    and `earningsHistory` only (`yahoo_summary.fetch(..., modules=…)`), paced like the company lane;
  - pool `yfinance`; documents kept whole, with `security_id` and the report day;
  - a throttle or a stopped session fails the run, with every company not asked counted `unasked`.
- **Stage 2 `yahoo_earnings_after_report`:**
  - reads the documents with `earnings.normalise_yahoo` and writes only the history to
    `market.security_eps_history` under `yfinance`. The calendar stays the company lane's;
  - report dates come from `report_dates` (D below).
- **Schedule `yahoo_after_report`** at 03:20 UTC, for yesterday and any of the three days before it
  that is not materialised; the run key carries the tick's day. It runs after the price night,
  before the company lane (03:30), on the same pool. It ships STOPPED, then is declared RUNNING after
  the live run.
- **Metadata:**
  - outcomes summing to `requested`;
  - `quarters_new`: history rows inserted, the yield.

### C. Yahoo's frozen history, loaded once (`defs/earnings`)

- **Provider `providers/yahoo_earnings.py`:**
  - one POST through the new `/yahoo/v1/finance/visualization` location (cache off, logged without
    the query string), with every accepted field, `size` 250, paging by `offset` while short of
    `total`;
  - the crumb is redacted from the stored URL, and the request body is kept beside the answer.
- **Partitions:** a new dynamic grid `us_earnings_history` keyed by `security_id`, holding US
  equities only (3,104 today), so a backfill is contiguous: ~16 runs of 200. The sensor
  `us_earnings_history_keys` (RUNNING) adds keys and requests nothing. The assets carry no
  automation; the load is one backfill at priority −1.
- **Stage 1 `raw_yahoo_earnings_history`:** pool `yfinance`.
- **Stage 2 `yahoo_earnings_history`:** writes `market.security_eps_history` under the new source
  `yfinance-history` (priority 55, below Nasdaq's 60). For each earnings row (`eventtype` 2):
  - `reported_date` is the report moment in the exchange's zone (`gmtOffsetMilliSeconds`);
  - `period_ending` is the period of the Nasdaq report of the same company dated within 3 days.
    Without one, it is the latest month end in the company's quarter-month cycle that falls at least
    L days before the report:
    - the cycle comes from Nasdaq's quarters for the company, else Yahoo's, else calendar quarters;
    - L is the company's smallest report lag in the matched rows less 3 days, else 7;
  - EPS values are as stated; `surprise_pct` is Yahoo's (already a percent);
  - a quarter reached by two reports keeps the newer report, and the collapse is counted.

### D. Report dates for Yahoo's quarters (library)

`earnings.report_dates(cur, rows, *, extra)` gives a history row its report date from the stored
calendar of the same security. In order:
1. an Alpha Vantage or Nasdaq row whose `period_ending` month equals the quarter's month;
2. otherwise the earliest Yahoo confirmed date, or a run-supplied date (the after-report day D),
   within 1–100 days after the quarter end.

Only past dates count. `writers.upsert` gains `keep_when_null`, so a later read with no date
(the company lane's weekly visit, after the 90-day prune) never erases a date already stored. The
company lane's `yahoo_earnings` uses the same helper.

### E. The serving view (muffin-deployment)

`market.security_earnings_history` chooses **per quarter**: for each `(security_id, period_ending)`,
the row of the highest-priority source:
- `yfinance` 100;
- `alpha-vantage` 90;
- `nasdaq` 60;
- `yfinance-history` 55.

`reported_date` falls back to another source's date for the same quarter. The columns are unchanged.
The guard test's fixture makes the per-company rule and the per-quarter rule disagree.

### F. Retiring Nasdaq

- **Removed:**
  - the job, schedule, assets and check;
  - `providers/nasdaq.py`;
  - the `/nasdaq/` cache location, its `origins.ts` entry and its `CACHE_LOCATIONS` entry.
- **Kept:**
  - the `nasdaq` data source and its rows;
  - the raw files on `/mnt/data`;
  - `earnings.normalise_nasdaq` and its fixtures, for a replay.
- **Updated:** the edge's `RETIRED` messages for `earnings-calendar`, `earnings-history` and
  `security-eps-history`.

### G. UI (muffin-ui)

- **Labels:** `SOURCES` gains `yfinance-history` ("Yahoo Finance") and `alpha-vantage`
  ("Alpha Vantage").
- **Comments:** the ones saying "one source per company, never mixed" are corrected.
- **No data-shape change.** Each row already carries its source, and the footer lists every provider
  shown.

### H. Observability

- **Grafana:** the provider panels group by `provider`, so `alphavantage` and `yahoo-earnings`
  appear on their own.
- **Dagster row:** the new jobs and checks appear on the pipeline dashboard's Dagster row by
  themselves.
- **market-verify:** unchanged; it checks no earnings data.

## Rollout

| # | Repo | Change | Gate |
|---|---|---|---|
| 1 | deployment | `yfinance-history` source; per-quarter view; `/alphavantage/` and visualization locations, `apikey` redaction; `/nasdaq/` removed; origins.ts; RETIRED messages | node replay with mutations; the view against production rows, rolled back; `openresty -t` on the rendered config |
| 2 | ingest | library (providers, facets, `keep_when_null`); defs (A–C); Nasdaq defs removed | unit tests over captured fixtures; local tiny run; read-only drive against production |
| 3 | ops | deploy 1, roll 2; live tiny runs of A, B (yesterday's reporters) and C (five companies) | counters sum to `requested`; rows read back |
| 4 | ingest | schedules A and B declared RUNNING; C backfilled | first scheduled runs read |
| 5 | muffin-ui | labels, comments | `npm run check`; live render of a company with quarters from two providers |
| 6 | umbrella | docs, skills, CLAUDE.md, deferred notes | — |

## Deferred

- Split-adjusting the per-quarter series (rejected for now in decision 5). The stored split history
  is complete, but the frozen Yahoo rows' basis cannot be inferred.
- Yahoo's estimated dates are left out of the after-report visit; revisit if surprises for companies
  with only estimated dates arrive late.

# Accounts from the reports of Japan, Korea and India — design

Status: APPROVED in scope by the user 2026-12-31 ("Asian company accounts"). Extends
[the SEC family](2026-10-24-sec-family.md) and [Yahoo company data](2026-10-10-yahoo-company-data.md).

## Context

Outside the SEC every company's accounts come from Yahoo: four or five years, and gaps. The yearly reports the
business-lines lanes already hold for 6,139 companies state the whole accounts, tagged. Reading them a second time gives
two to three times the years, and earnings per share for companies Yahoo gives none for. **No provider is asked for
anything new.** Brazil's audited accounts are in its files too ([note](../deferred/2026-12-26-brazil-s-audited-statements-are-in-the-same-files.md));
the same reader can take them later.

**Done when** a Japanese, Korean or Indian company's page shows every year its reports hold, its price-to-earnings chart
reaches back as far, and nothing shown today is lost.

## Current state (measured 2026-12-31)

| | Companies | Reports held | Yahoo's years | No trailing earnings per share |
|---|---|---|---|---|
| Japan (`raw_edinet_filings`, 20.2 GB) | 3,423 | 30,703 | 4.5 | 3,418 |
| Korea (`raw_dart_filings`, 4.9 GB) | 2,251 | 25,533 | 4.5 | 1,229 |
| India (`raw_nse_filings`, 0.03 GB) | 656 | 7,963 | 4.5 | 29 |

Readers of the accounts: `security_metric_series` (the accounts table and income chart), `security_ratio_series` (P/E and
the other ratios), `security_statement_current`, `sample_line_shares`, `market-verify`'s derived-metric checks. All read
through `metric_source_field` and `source_priority`, where `dart` (250), `nse` (240) and `edinet` (220) already rank above
`yfinance` (100). So a statement row under one of those sources is served without changing a reader.

## Measured on a sample (68 Japanese, 77 Korean and all 646 Indian filers)

- **Years a company's reports cover, median:** Japan 14 (each report restates five), Korea 11 (three each), India 8 (one each).
- **Agreement with Yahoo, same company and year, within 0.2%:** total assets 94-99%, equity 87-94%, net income 83-98%,
  cash from operations 85-99%, capital spending 87-95%, Japanese revenue 98%, Korean revenue 93%, yearly earnings per share 83-88%.
- **What does not agree, and why:**
  - earnings per share by exactly 5 or 10: a split since the report (the derivation restates it, by `share_basis`);
  - Indian revenue about 1% above Yahoo's, which leaves out "other operating income". The filing's own line is kept;
  - Korean and Japanese selling and administrative costs: Yahoo shows a part. The filing's line is kept;
  - Infosys: Yahoo states dollars, the filing rupees.
- **Several lines are sums:** Japanese capital spending is equipment plus software (187 of 196), depreciation is with
  goodwill's (234 of 240), debt is loans plus bonds plus commercial paper (177 of 194), equity is shareholders' equity plus
  valuation adjustments (220 of 248).

What shaped the design:

- **Half of India's files declare no period.** 4,225 of 7,867 refer to `OneD` and `FourD` without defining them, and the newer
  files define `FourD` with the quarter's start. The period is stated in `DateOfStartOfReportingPeriod` and
  `DateOfEndOfReportingPeriod`, which every file has.
- **India's form fills unknown boxes with 0.00**, so a zero there states nothing.
- **A few Indian files are typed in lakhs or crores as if they were rupees** (VISL, VOGL): every line is off by one factor.
- **Japan's five-year table does not restate earnings per share for a split beyond the previous year.**
- **1,038 Korean companies have a fourth quarter only because `derive_ttm` takes Yahoo's three quarters from Yahoo's year.** It
  requires one source for both, so a filed year would have removed their trailing figures.

## Decisions

1. **The filing wins over Yahoo for a year both state**, line by line, as for the SEC. A line the filing does not state
   (Indian gross profit) stays Yahoo's.
2. **Yearly figures only.** Quarters stay Yahoo's: the reports held are annual.
3. **Consolidated, or the company's own where it consolidates nothing for that year.** Never both.
4. **The names are data:** `market.accounts_line`, one row per way of stating a line, so a new name is a row. Rejected: more
   rows in `xbrl_concept`, which has no way to say "loans plus bonds"; and lists in code, as the SEC reader's sums are.
5. **A bank's revenue is what it keeps:** interest earned less interest paid, plus fees and trading, as for US and Korean banks.
6. **A company's own years settle a name:** where two ways are possible, the one Yahoo's years confirm goes first.
7. **A figure ten times off Yahoo's for the same year, or a whole report off by one factor, is not read.** Yahoo's stays.
8. **The whole filer is read again at each visit,** since a new report restates old years. No per-report cursor.

## Data model

```sql
create table market.accounts_line (          -- one way a regulator's reports state a line
  source_code text references market.data_source, metric_code text references market.metric,
  priority    smallint not null,             -- the higher first
  needs       text[] not null default '{}',  -- all of these must be stated
  adds        text[] not null default '{}',  -- added where stated; at least one if `needs` is empty
  less        text[] not null default '{}',  -- taken away where stated
  primary key (source_code, metric_code, priority));
create table market.accounts_reader (source_code text primary key, version integer not null);
alter table market.security_filer add accounts_version integer, add accounts_read_at timestamptz;
```

- `security_statement` is unchanged: rows under `edinet`, `dart` and `nse`, `period_type = 'annual'`, `share_basis` = the day
  the figures per share were filed. About 230,000 rows beside today's 1.13 million.
- `metric_source_field`: the metric's own code as the field, as for `sec-xbrl`; `sign = -1` for outflows Korea and India state
  as payments.
- `derive_ttm`: a fourth quarter is the **quarters' own source's** year less its three quarters, whoever's year is served.
- A company's calendar (`yahoo_fiscal_calendar`) is built from the year ends of Yahoo **and** its regulator, or the older
  years could not be labelled.
- `accounts_line` and `accounts_reader` are read-only for the worker; the two new columns get a column grant.

## Architecture

| asset | stage | partitions | pool | runs | writes |
|---|---|---|---|---|---|
| `edinet_statement` | core | `edinet_filer` | `sql` | in the jobs that run `edinet_segment` | `security_statement`, calendar, labels |
| `dart_statement` | core | `dart_filer` | `sql` | with `dart_segment` | the same |
| `nse_statement` | core | `nse_filer` | `sql` | with `nse_segment` | the same |
| `derived_security_metrics` | derived | — | `sql` | eager, now on these three as well | `security_metric` |

A visit reads a filer only when a report was fetched since `accounts_read_at` or the reader's version rose. The first load is
one backfill of the three assets over files on disk.

## Low-level design

- `facets/filed_accounts.py` (library, no Dagster): `Figure`, `Line`, `lines(conn)`; `figures_of_edinet/dart/nse(instance)`;
  `accounts(reports, lines, yahoo, splits)` → rows and counts.
- Per year: consolidated figures if any report states them; per line the first way that applies, on the newest report in which
  it does, every part from that one report.
- Earnings per share: from the year's own report or the next one; from an older year of Japan's five-year table only where no
  split lies between the year end and the filing.
- Retraction: `retract_unproduced` per filer and source, never on a failure or when nothing was read.
- Counts: reports read, years, rows, lines refuted, reports refused for their scale, agreement with Yahoo per line.

## Checks

- `filed_accounts_agree_with_yahoo` (ERROR): of the companies read in the last week, the share of figures equal to Yahoo's
  per source for total assets, net income and operating cash, against a floor set from the first load.
- `every_filer_s_accounts_were_read` (ERROR): a filer whose newest report was fetched over 7 days ago and not read.
- `sample_line_shares` already watches how many companies hold each line.

## App

- The accounts table shows four columns. It needs to show every year, scrolling sideways, or the new years cannot be seen.
- `statement-source.ts` names the three regulators.

## Rollout

1. Schema and vocabulary (muffin-deployment), with the change to `derive_ttm` and its guard.
2. The reader, compared with Yahoo over the sample, then over every filer on disk.
3. The assets, checks and jobs; five filers of each country live; every served figure of theirs read before and after.
4. The full load, then the figures that moved: listed by line and size, not only counted.
5. The app; docs, dashboards, lessons.

## Risks and rollback

A wrong name replaces a right Yahoo figure for many companies at once: hence the comparison over everything held before
the load. Rollback is deleting one source's statement rows; the delete trigger re-derives Yahoo's figures.

## Deferred

Brazil's audited accounts, half-year and quarterly reports of Japan and Korea (not held), share counts.

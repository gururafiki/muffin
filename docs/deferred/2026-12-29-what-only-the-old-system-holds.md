# What only the old system holds

Created 2026-12-29 · Decided 2026-12-31 · Drops on or after 2027-01-26 · Status: open

Step 7 of [finishing the ingestion move](../specs/2026-12-27-finishing-the-ingestion-move.md). The old system stopped
writing on 2026-12-27. The user's rule (2026-12-05) is that a row goes only once a new lane reproduces it, so each
group of old rows was compared with the new lanes' by company and period. Counted 2026-12-29.

| Old rows | How many | Held by nothing else | What they are |
|---|---|---|---|
| US earnings against estimates, from Nasdaq | 141,957 | **31,159 quarters, 3,111 companies** (24,798 of them before June 2025) | Nasdaq has refused us since 2026-12-18; Yahoo's history covers 2,714 companies |
| The same, from Alpha Vantage | 4,835 | **806 quarters, 42 companies** | one test in August |
| SEC statements read by the old reader | 44,542 | **7,431 figures, 615 companies**, 70 whole statements of 24 companies | mostly pay in shares, administrative cost and operating income of 2008 to 2021, under names the new reader does not trust |
| SEC figures the old system wrote with no statement behind them | about 39,000, in some 2,700 companies (counted in a sixteenth) | **most of them** | balances at dates that end no period, years before a company's first annual report, companies listed this year |
| Analyst actions from Finviz | 49,025 | **96 actions, 17 companies** | Yahoo covers the other 2,826 companies |
| Dividends and splits from Tiingo | 132 | all of them, in 52 companies | the days Yahoo states nothing for |
| Insider trades without a filing number | 71,497 | **477 trades** | the new lane reads the filings themselves |
| The old listings table | 12,482 | nothing | replaced by the directory of exchanges |
| The old system's own records (`refresh_run`, `refresh_log`, `backlog_sample`, `backlog_negative_cache`, `cron_resource`) | 68 MB | its history of runs | of no use to the app |
| Eleven columns on the companies table (`*_missing_at`, `*_fetched_at`, `nse_history_walked_at`) | — | nothing | the old system's notes on whom it had asked |

## Decided (the user, 2026-12-31)

**Keep only the unique rows.** What exists nowhere else stays under its old source name, and the app keeps showing it where
it does today. Duplicates, the old system's own logs and its leftover columns go. No figure is lost.

## What to do

1. One migration on or after **2027-01-26**: columns and system tables first, then the duplicated rows of each group.
2. Recount each group the same day: later SEC re-reads lower the third and fourth.
3. For each group, the rows to delete are selected by "a new lane holds this company, line and period", never by source
   alone. A guard test keeps one unique row beside one duplicate in every group.

## Done when

The rows the user chose to drop are gone, and the counts of the served figures before and after differ by nothing else.

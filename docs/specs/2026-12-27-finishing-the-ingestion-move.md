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
- **`market.listing` becomes the derived view here** (postponed to this phase on 2026-11-29). 50 companies would
  lose their symbol, against 36 then. The list comes to you with a rule for them before the switch.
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

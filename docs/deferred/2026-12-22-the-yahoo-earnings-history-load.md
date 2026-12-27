# Yahoo's frozen earnings history is loaded once, by backfill

**Status: done 2026-12-27** (result at the end). Shipped 2026-12-22 (muffin-ingest#273, muffin-deployment#613). The load is an
operator backfill; nothing schedules it. Spec: `docs/specs/2026-12-22-us-earnings-after-nasdaq.md`,
design C and decision 4.

## Why it is a backfill and not a lane

Yahoo's per-ticker earnings history (`v1/finance/visualization`) stops at 2025-04..06 for every
company checked (30, measured 2026-12-22). It reaches back to 1993, so it is worth loading for its
depth, but it will never gain a quarter. The user chose to load it once, under its own source
`yfinance-history`, ranked last in `market.eps_history_precedence`, so it fills only quarters no
other provider states.

## What to do

1. The sensor `us_earnings_history_keys` (RUNNING, every 24 h) adds one `us_earnings_history` key
   per US equity in `market.security_current`. It requests nothing. Confirm it has seeded the grid
   (about 3,100 keys).
2. Backfill `raw_yahoo_earnings_history` and `yahoo_earnings_history` over every key at
   `--priority -1`, so every scheduled `yfinance` run goes first. `multi_run(200)`, so about 16
   runs; one Yahoo request per company page (most companies fit one page of 250).
3. Read each run's counters: `answered + empty + unreadable + transport + unasked` must equal the
   companies asked (`requested` less `limited_out`). A run with any `unasked` fails by design;
   re-execute it once the cause is understood.
4. When the grid is materialised, re-run step 2 for keys the sensor added after the backfill was
   launched (new promotions), or leave them: their quarters come from the current lanes.

## Done when

- every `us_earnings_history` key is materialised;
- `security_eps_history` holds `yfinance-history` rows for most US equities (count per company,
  read the ones with none: ETFs mistyped as equities, or Yahoo's `total: 0`, as for ETRA);
- the stock page of a company whose oldest quarters come only from this source renders them,
  labelled "Yahoo Finance".

## Result, 2026-12-27

- Backfill `ariubspt`, 16 runs of 200 companies: 3,105 asked, 2,787 answered, 188 Yahoo has nothing for, 130 without a US
  ticker to ask by, none refused or unasked. The counters of every run add up.
- 172,508 quarters of 2,711 companies, 1992-02 to 2025-05. The other 76 that answered hold only calls and events, with no
  figures.
- On live data, Costco's page lists 137 quarters back to November 1992. The page showed eight and had no way to the rest,
  so it gained "Show earlier quarters" (muffin-ui#164).
- Three companies added after the launch are loaded by a backfill of their own the same evening. Companies added later get
  their quarters from the current lanes.

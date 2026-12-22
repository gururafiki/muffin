# Nasdaq's earnings calendar refuses non-browser clients

**Status: decided 2026-12-22, being built.** The user chose another source, then, once the
options were measured: Alpha Vantage's daily calendar for upcoming dates and consensus; a visit the
morning after each report for the surprise (Yahoo's `earningsHistory`, which the weekly company lane
already reads for 10,008 securities); Yahoo's per-ticker history, which stops in mid-2025, loaded
once for its depth; the stock page's earnings list merged per quarter; the Nasdaq lane retired. The
`nasdaq_earnings_window` schedule was stopped by hand the same day (instance state: the code still
declares it RUNNING until the retirement ships). Spec: `docs/specs/2026-12-22-us-earnings-after-nasdaq.md`.

## What happened

`nasdaq_earnings_window` has failed every day since 2026-12-18 07:10 UTC with
`29 of 29 days unanswered; last error: http://http-cache:8080/nasdaq/api/calendar/earnings?date=…:
ReadTimeout`. The last Nasdaq rows in `market.earnings_calendar` are as of 2026-12-17 07:15
(4,898 rows, 57 upcoming). The 12-18 check-in called it transient; it is not.

## Measured 2026-12-22

- From the node, `curl` to `https://api.nasdaq.com/api/calendar/earnings?date=2026-12-18` ends in
  60 ms with `HTTP/2 stream 1 was not closed cleanly: INTERNAL_ERROR`, with or without browser
  headers; over HTTP/1.1 (`--http1.1`, IPv4 or IPv6) it hangs to the 20 s timeout. So does
  `https://www.nasdaq.com/`.
- **The same from the user's own machine** (a different network): curl's HTTP/2 stream is reset and
  `httpx` times out. So it is not the node's address.
- `curl_cffi` impersonating Chrome or Safari (present in the `openbb-api` container through
  yfinance) gets **200** with the day's calendar, from the node.
- So Nasdaq's Akamai front now refuses clients by their TLS/HTTP-2 fingerprint. nginx's own TLS
  (OpenSSL) is refused too, which is why requests through `http-cache` time out; the cache still
  answers days it stored before 12-18.

## What it costs

- Upcoming US earnings dates and consensus come from Nasdaq; `market.earnings_calendar` holds 57
  upcoming Nasdaq rows (frozen) against 6,832 upcoming Yahoo rows (current, from the company lane).
- The recent-actuals window (actual EPS against consensus, the surprise) stopped on 12-17.

## Options (the user's decision)

1. **Retire Nasdaq as an earnings source** and serve Yahoo's calendar for US companies too; take
   surprise history from Yahoo's `earningsHistory` (last four quarters). Yahoo keeps the last
   report's date until the company sets the next one (measured in Phase 6b: 61% of its dates were
   past at fetch time), so US upcoming dates would be thinner.
2. **Ask Nasdaq with a browser's TLS fingerprint** (`curl_cffi`, as yfinance does for Yahoo),
   directly, since nginx cannot be in the path. This deliberately gets around a protection Nasdaq
   put up and may conflict with its terms; it can also stop working when the fingerprinting
   changes.
3. Another source for US dates (none keyless measured yet).

## Other sources, measured 2026-12-22 from the node

| Source | What one request gives | Verdict |
|---|---|---|
| **Alpha Vantage `EARNINGS_CALENDAR`** (`horizon=3month`, CSV; key `ALPHA_VANTAGE_API_KEY` already on muffin-ingest) | **1,689 upcoming US reports**, 2026-12-22..2027-03-22, **1,353 with an EPS estimate**, fiscal period end, time of day | upcoming dates and consensus for the whole US market at **1 request a day** of the free key's 25 |
| **Yahoo `v1/finance/visualization`, by ticker** (the endpoint `yfinance.get_earnings_dates` uses; crumb as for quoteSummary) | a company's whole earnings history: AAPL 127 reports since 1993. Over 25 random US companies Nasdaq covered: 20 have rows, **median 84 past reports**, nearly all with estimate, actual and surprise; **0 carry an upcoming date** on 12-22 | the surprise history, deeper than Nasdaq's (~45 quarters); one request a company |
| Yahoo `visualization`, by date range | 0 rows for 2026-12-15..19; 22 for 2027-01-19..30, none with an estimate | not a calendar |
| openbb `fmp` calendar (free key) | 2 rows for 2026-12-15..19, 24 for 2027-01-19..30 | the free tier is nearly empty |
| openbb `seeking_alpha` | 400: a PerimeterX bot wall | refused |

## Done when

The decided path is live, `nasdaq_earnings_window` either succeeds or is retired with its schedule,
and the stalled-lane alert no longer fires for it.

# Nasdaq's earnings calendar refuses non-browser clients

**Status: open, waiting on the user's decision (asked 2026-12-22).**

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

## Done when

The decided path is live, `nasdaq_earnings_window` either succeeds or is retired with its schedule,
and the stalled-lane alert no longer fires for it.

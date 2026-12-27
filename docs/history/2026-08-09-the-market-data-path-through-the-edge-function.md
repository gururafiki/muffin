# The market-data path while an edge function collected it

**History.** This is the section of the umbrella's CLAUDE.md that described how market data was collected from
2026-08-09 until Dagster took over every part of it (2026-12-27). Kept because the later lessons refer to it: the
edge function `market-refresh`, `refresh_log`, `begin_refresh`, the pg_cron rotation and `openbb-api`. None of it
collects anything now. What runs today is in [CLAUDE.md](../../CLAUDE.md), *The market-data path*.

## The market-data path (UI ← Supabase ← OpenBB)

Added 2026-08-09. muffin-ui's Globe/Markets numbers were authored constants in the JS bundle;
sector performance is now real. The chain, and why each hop exists:

```
muffin-ui  ──supabase.schema('market').select()──►  PostgREST (supabase-rest)  ──►  market.performance
           ──supabase.functions.invoke()────────►  edge fn market-refresh  ──fetch──►  openbb-api:6900
```

- **Reads have no API server in the path.** `market.*` is a Postgres schema exposed through PostgREST
  — the same component `user_backups` already used. Adding an endpoint is adding a table, not code.
  **PostgREST *is* `supabase-rest`**; it is not a separate thing to install.
- **`openbb-api` is a second service from the `openbb-mcp-docker` image**, not a new repo:
  `openbb-core` hard-depends on fastapi/uvicorn, so the REST app is already installed. This is why
  no Deno MCP client was needed. Route convention `obb.x.y.z` → `/api/v1/x/y/z` is **not perfectly
  regular** (`/equity/price/performance` vs `/etf/price_performance`) — check `/openapi.json`.
- **finviz + yfinance are keyless**, which is what makes this free. `equity/compare/groups`
  (sectors) is finviz-only and **US-listed only** — do not relabel it as global.
- **Per-symbol performance has no ready-made endpoint here.** finviz's `price_performance` is
  **broken upstream** (mangles the symbol: `AAPL` → `'AAAPL' is not in list`, 422) and fmp's
  `etf/price_performance` is a **premium** endpoint that 402s on this deployment's free key. So
  country returns are computed from `etf/historical` (yfinance, keyless) — ~5.2y of daily closes
  for all 19 country ETFs in ONE batched call (~4 MB, ~5 s; the provider adds a `symbol` column
  only when several are requested). That is also why countries offer 3Y/5Y and sectors do not.
  They are **price** returns — dividends excluded.
- **Classification data is server-owned and editable.** Memberships upsert `do nothing` so a
  redeploy cannot revert a Studio correction; schemes/groups/countries upsert `do update`.
  `WorldMap` takes a resolved `Scheme`, not an id.
- **Hong Kong has no SVG path in `world-geo.ts`** despite being modelled and drillable, so
  anything iterating `WORLD_GEO` alone silently drops it — the seed generator unions the map ISOs
  with `COUNTRIES`.
- **`with_fileglob` does NOT sort.** The first deploy of this ran the migrations `04, 01, 05,
  02, 03` and failed (`schema "market" does not exist`) — Ansible returns filesystem order, so
  the numeric prefixes meant nothing until the glob was piped through `| sort`.
- **An instrument's provider symbol is not always its ticker.** `market.instruments.price_symbol`
  carries the difference (NESN → `NESN.SW` on yfinance; the bare ticker returns an **empty 200**,
  which makes `res.json()` throw a `SyntaxError` naming neither call nor symbol). Every other
  seeded name has a US listing or ADR, which is why exactly one row failed.
- **`force: true` bypasses the TTL — SERVICE-ROLE ONLY.** `begin_refresh` correctly skips inside
  the TTL, which gets in the way when data is fresh and *wrong*. `force` also clears the error
  backoff but NOT the in-flight lock, so concurrent forced refreshes still collapse into one
  upstream fetch. The role check is load-bearing: the anon key is public, and a public
  cache-buster is a free way to hammer the provider.
- **The price refresh is BATCHED (12 symbols at a time) and that is load-bearing.** Doing the
  whole universe at once returned Kong's *bare* 502 — the worker died rather than answering, so
  the function's try/catch reported nothing. Ruled out by measurement: the fetch (a LARGER one
  succeeds), the write (real rows upsert in ~0.1s), and the code (identical run returns 200 on the
  same edge-runtime image locally). Never reproduced off the node. Batching bounds peak memory to
  one batch and makes any recurrence name the batch. **A bare 502 from an edge function means the
  worker died — look at memory, not at your error handling.**
  **That rule was only true again from 2026-08-13.** Until then `market-refresh` ALSO answered 502
  on an ordinary application failure, and the JSON body naming the reason never arrived: something
  in Cloudflare/Traefik/Kong owns that status and substitutes its own 16-byte `error code: 502`.
  Measured — a 400 from the same function arrives with its full 482-byte body, so it is the 502
  specifically that is synthesized. It cost four probes on a `security-profiles` failure whose
  cause (`profile provider returned nothing for all 30 batches`, i.e. the rate limit) was sitting
  in `refresh_log` the whole time, and it had been making the warm-up log
  `::warning::… failed (HTTP 502): error code: 502` — a monitoring line with no content. An
  application failure is now **200 with `"ok": false`**: the invocation succeeded and is reporting
  a failed outcome. Keep 5xx for genuine crashes, or the bare-502 rule stops meaning anything.
- **`market.prices` is deliberately a ~400-day window**, daily for the recent 90 days and weekly
  before that (~107 bars/symbol). It exists because the
  performance refresh already downloads full daily history and discards it. The chart offers
  1M/3M/6M/1Y only — it never offers a range it cannot draw, while the 3Y/5Y *numbers* still come
  from `market.performance`.
- **Chart windows anchor on the LAST BAR, not `Date.now()`.** Wall-clock in render is impure and
  React Compiler rejects it; anchoring on the data also means a stale series draws a full month
  instead of shrinking toward empty.
- **Sub-sectors come from `equity/profile.industry_category`, NOT `.industry`** — the latter is
  present on the yfinance response and always null. `equity/screener` cannot do this job at all:
  yfinance's returns no sector/industry/country columns and orders by day change, and index
  constituents are gated on both providers (fmp premium/402, cboe has no `^GSPC`).
- **`market.instruments.sector_id` is a CURATED placement, kept next to the fetched
  `provider_sector`** rather than overwritten — yfinance says "Financial Services" where muffin
  says "financials". Same reason memberships upsert `do nothing`: editorial choices live in the
  DB and a redeploy must not revert them.
- **OpenBB returns performance as a FRACTION** (`-0.0366` = −3.66%) while the UI wants percent.
  Guarded by `functions/market-refresh/check.ts`, which drives the real provider.
- **A quoted `numeric` would drop every row.** PostgREST v14.12 sends `numeric` as a JSON number
  (measured, including at high precision), so `z.coerce` in the client schema is a guard, not a
  fix for a live bug — but without it a driver that quoted the value would make `parseArray` drop
  every row and the UI would silently show authored data. `smoke-market.mjs` feeds quoted values
  to keep the guard honest.
- **Anything not live stays badged SAMPLE**, and live values show age + source. A list never mixes
  the two — a sector with no server row shows no number rather than an authored one.
- **`priced = false` is not the same as "no data".** Cash and bond yields have no meaningful price
  return, so they are excluded from the refresh and render with no number. Showing a 10Y yield
  move as "+4.1%" would read as a gain.
- **FMP's free tier is per-SYMBOL, not just per-endpoint.** Measured 2026-08-09 on
  `equity/fundamental/metrics`: AAPL/MSFT/NVDA/JPM/XOM/PFE/KO/NKE/TSLA return 200 while NEE, PLD,
  BHP and SAP return **402** — including every non-US name tested. So "the endpoint works" proved
  nothing; a 3-symbol probe that all happened to be covered led me to build a fundamentals feature
  that could never serve the universe, and it was reverted. **Probe an endpoint with symbols you
  expect to FAIL, not just the obvious mega-caps.**
- **The sector donut weights are BLOCKED, not deferred**: `etf/sectors` is FMP-premium (402) and
  `index/sectors` is TMX-only. Deriving weights from muffin's own 35 curated tickers would be a
  different number wearing the index's name — the SAMPLE badge stays until there is a real source.

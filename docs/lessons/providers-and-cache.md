# Data providers and the HTTP cache

Read this before working on: asking any outside source for data; rate limits, refusals, `http-cache`.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## The HTTP cache (added 2026-08-23)


Every external provider call now goes through **`http-cache`**, an OpenResty read-through cache on
`muffin-net` (`stack/proxy/nginx.conf`). Callers reach a provider through a base URL, so no calling
code knows a cache exists: `settings.CACHE_LOCATIONS` in muffin-ingest names each location and the host
behind it, and `OPENBB_MCP_URL` is the agent's MCP hop. **Every default is the real origin**, which is
what makes the cache removable without an outage. (DART is the exception that needed it: the edge
runtime could not speak its TLS. Python can.)

Things here that are easy to get wrong, all measured 2026-08-23:

- **`$request_body` IS THE WRONG CACHE KEY FOR A POST, IN TWO SEPARATE SILENT WAYS.** It is EMPTY
  once the body spills past `client_body_buffer_size` to a temp file — measured, a 62 KB body then
  keyed on the URL alone and the second request was served the FIRST one's answer, which is exactly
  the defect that disqualified Squid (it treats POST as GET) reproduced inside nginx. And because
  the key CONTAINS the body, the key itself can exceed `proxy_buffer_size` (default 4k), at which
  point nginx logs `... is not enough for cache key` and **silently stops caching** while still
  answering correctly. Raising the buffer only moves the cliff. The key is an **MD5 computed in
  Lua**, which reads the spilled temp file and can never overflow.
- **`inactive=` EVICTS BY LAST ACCESS, NOT BY TTL, AND DEFAULTS TO 10 MINUTES.** A
  `proxy_cache_valid 30d` caches nothing without it, while looking perfectly correct.
  **And a restart counts as an access.** The cache loader gives every entry on disk a fresh
  `expire = now + inactive` (`ngx_http_file_cache_add`), and any config change restarts
  http-cache. So shortening `inactive` frees nothing until that long has passed with no restart;
  `max_size` is the bound that acts at once. Read 2026-11-01, when the cache was 29.45 GB on a
  disk at 75% (`docs/deferred/2026-11-01-the-http-cache-is-bounded-only-by-a-40-gb-cap.md`).
- **A LITERAL HOSTNAME IN `proxy_pass` IS RESOLVED AT STARTUP**, so http-cache would fail to boot
  whenever openbb-api is down, and would pin a provider's IP for the container's lifetime. Every
  upstream goes through a `set $up` variable plus `rewrite ... break`, which defers resolution to
  `resolver`.
- **MCP IS CACHEABLE, BUT ONLY IN JSON MODE, AND THE CLIENT CANNOT OPT IN.** Streamable HTTP answers
  `text/event-stream` by default and a client sending `Accept: application/json` alone gets **406
  Not Acceptable** — the *server* chooses. `openbb-mcp` exposes `--transport` but no
  `json_response` flag; **`FASTMCP_JSON_RESPONSE=true` (a FastMCP setting) flips it**, and
  langchain-mcp-adapters loads all 219 tools identically either way.
- **A JSON-RPC RESPONSE ECHOES THE REQUEST ID, so a cached body carries the id of whoever missed
  first** and the client cannot correlate it — it hangs rather than erroring, which is worse than a
  miss. The id is rewritten on the way out. **And the rewrite must drop `Content-Length`**: `7` ->
  `99999` is four bytes longer, the stale header makes the client truncate, and the JSON is then
  invalid. That failure is INVISIBLE to a test whose ids happen to be the same width — which is
  exactly what a fresh-client-per-call test produces, since each session restarts its id counter.
  Mutation-test it with ids of deliberately different widths.
- **Only `tools/call` is cached.** `initialize` and `tools/list` are session-scoped and pass through;
  caching either corrupts the session rather than degrading. `tools/list` is also 1.9 MB.
- **The key is the tool name plus SORTED arguments**, not the raw body: the body carries an
  incrementing `"id"`, so hashing it gives a unique key per call and a 0% hit rate. cjson does not
  sort keys, so the canonicaliser sorts objects and preserves array order (OpenFIGI reads its
  response positionally).
- **A provider with no `location` keeps working and silently bypasses the cache for ever**, and nothing in
  production can report it. CI compares muffin-ingest's `CACHE_LOCATIONS` with `nginx.conf` in both
  directions: a location the reader names and the proxy lacks, and one no caller uses
  (`check_cache_locations.py`, from muffin-deployment#657; until it merges the job still reads the edge
  function's `origins.ts`).
- **Never cache a non-2xx.** A cached 429 is poison. Note `proxy_cache_use_stale ... http_429` is
  the OPPOSITE and is correct — it serves the last GOOD response when a provider starts throttling.

- **A HEALTHCHECK MUST USE `127.0.0.1`, NEVER `localhost` — and getting it wrong produces NO
  DIAGNOSTIC ANYWHERE.** The container's `/etc/hosts` maps `localhost` to both `127.0.0.1` and
  `::1`; wget tries the IPv6 entry first and `listen 8080` binds IPv4 only, so the probe gets
  "connection refused" while nginx is healthy and listening on `0.0.0.0:8080`. Swarm then stops the
  task, nginx exits **0** on SIGTERM, and Swarm reports a clean exit as **`Complete`** — so the
  service sits at `0/1` restart-looping every ~65s (`start_period` + retries x interval) with an
  EMPTY `Error` field and ZERO container logs. It reads as a crash loop and is a probe bug. Docker
  Desktop on macOS resolves this differently, so no amount of local testing catches it. Found by
  dark-launching; had the cache been in the traffic path, every provider call would have failed.

**An nginx `proxy_cache` keeps exactly ONE entry per key and overwrites it on refresh**, so it can
never serve a point-in-time / as-of query. That needs a different store alongside; see
`todos.md` § HTTP cache — deferred scope.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **Bound a rate-limited loop by WALL CLOCK, not request count.** 15 anonymous OpenFIGI requests
  took ~40 s on a laptop and blew the 60 s worker on the Oracle node
  (`WorkerRequestCancelled: request has been cancelled by supervisor`). On an incremental
  resource, stopping early is free; overrunning loses the batch including what was already done.
- **One dead symbol kills a batched provider call.** `group-performance` returned a bare 502 every
  time because its five symbols include FM, liquidated in 2025 — while `country-performance` was
  fine with 45 live ones. Batch, catch per batch, and skip funds already `enabled = false`.
- **A missing upstream timeout is a DEAD WORKER, not a slow response.** `openbbFetcher` had none,
  so `security-profiles` ran past the 60s limit the moment its symbols became foreign listings and
  returned a bare 502 — a resource that catches provider errors per batch never got the chance.
  Bound every upstream call; a timeout turns a hang into a skipped batch.
- **A provider that is REFUSING you says so — read the message, do not infer it from counts.**
  `fetchWithIsolation` decided by tally: if every symbol in a batch failed alone, blame the
  provider; otherwise blame the symbols. yfinance throttles PROGRESSIVELY, refusing some symbols
  while answering others, so `rows.length > 0`, the rule never fires, and the refused ones are
  negative-cached as permanently unanswerable — the same mechanism that once cost 1,369 ordinary
  tickers. The wire text said `YFRateLimitError: Too Many Requests` throughout. Classify on it.
- **THE BINDING CONSTRAINT IS REQUESTS PER UNIT TIME, so throughput improves only by cutting
  requests PER SECURITY — never by raising the page size.** The worker budget is not what limits
  these resources: `security-industries` uses 30 calls of its 90 seconds and `security-profiles` the
  same, so the pages look like they have room. They do not. Measured 2026-08-13, `security-fundamentals`
  at 60 calls a run tripped yfinance's limit while industries at 30 only partly did — raising a page
  raises calls per run and trips it sooner, buying nothing. The one optimisation that IS a win is
  the opposite shape: `security-statements` fetched one security at a time (3 calls each, 180 per
  run for 60 securities), and batching it to ten symbols a call made the same 90 requests cover five
  times the securities. Fewer requests per security, not more requests per run.
- **Draining faster than the provider allows drains LESS, and corrupts the backlog on the way.**
  Six resources back to back tripped the limit within three cycles. The drain loop now paces 45s
  between resources, 90s between cycles, and backs off 6 minutes on any throttle signature.
- **OpenBB answers 204 NO CONTENT when the provider has nothing** — a legitimate answer, not a
  fault. Treating it as an error failed whole batches (22 of 24) over a few listings yfinance does
  not carry, losing the symbols alongside them. Strictness belongs at the caller that requires
  rows, not in the fetcher.
- **A THROTTLED PROVIDER ANSWERS 200-WITH-NO-ROWS, WHICH EVERY OUTAGE RULE HERE WAS BLIND TO.**
  `fetchWithIsolation`'s outage rule, `security-prices`' "only when the batch did not fail", and
  `security-statements`' `failed === 0` are all THROW checks. yfinance under rate limit does not
  throw — it returns an empty 200 — so nothing failed, nothing answered, and six separate marking
  sites recorded "the provider has nothing for this security" when the truth was "the provider is
  not talking to us". Measured 2026-08-13 after one afternoon's over-eager drain: **industry 1,414
  (INTC, PEP, XOM, TXN, EA, SCCO), statements 5,613 (EQH, TOST, CRBG, ACM, RKT), performance 1,205
  (EMR, TPL, REGN, UPS), fundamentals 122, prices 40** — ~8,300 securities, silently, while
  `pending_industry` went to 0 and read as drained. **A backlog that empties by MARKING looks
  exactly like one that empties by WORKING**; compare the two populations, never one count. Every
  site now gates on a success counter proving the endpoint answered for someone in the run.
- **THE ANSWER IS USUALLY ALREADY IN A RESPONSE YOU FETCH — check what it CONTAINS before concluding
  a field needs a provider or a paid key.** Four times now: market cap and the operating country
  both ride on `equity/profile`, and the currency and *another* market cap both ride on
  `equity/fundamental/metrics`. The last one was the starkest — `security.market_cap` sat at 8,163
  of 12,348 (66%) because `equity/profile` carries no cap for most non-US listings, while **2,871 of
  the 2,952 missing caps were already in `security_fundamentals.raw.market_cap`**, fetched and
  written to jsonb and never promoted to the column the app reads. Coverage went to ~89% with no new
  upstream call. When promoting out of provider jsonb, gate on `jsonb_typeof(...) = 'number'`: a
  numeric-looking string casts cleanly and writes a wrong type silently, while `"n/a"` raises and
  **aborts the whole deploy**, since migrations apply `--single-transaction`.
- **THE SAME DEFECT IN THREE PROVIDERS IN ONE DAY, AND A SWEEP FINDS THEM FASTER THAN A BUG
  REPORT.** "A request that FAILED and a request that ANSWERED NOTHING are different facts" is the
  most-repeated rule in this file, and on 2026-09-06 it was live in three resources at once, each
  stalling a weight-ordered backlog on its own head:
  `security-dividends` (yfinance: `'NoneType' object has no attribute 'empty'`, 9,221 pending,
  `failed: 60, written: 0` every run), `security-statements` (SEC via openbb:
  `ContentTypeError -> 404` and `Could not find CIK for symbol`, 5,972 pending, and
  `statement_currency_missing_at` set on **0 securities ever** — the marking branch was unreachable
  in practice), and `security-kr-segments` (DART: `<status>014</status>`, 6,393 pending,
  **143 byte-identical runs** over twelve hours). **The provider states the absence in whatever
  wording AND WHATEVER FORMAT it likes** — DART answers `.json` endpoints in JSON and
  `document.xml` in XML, so a classifier matching only `"status":"014"` misses
  `<status>014</status>` entirely.
  **The sweep is the reusable part**: group `refresh_run.report` (minus the timing keys) by
  resource and count consecutive identical values. Most hits are legitimately idle at
  `remaining: 0`, which is exactly what makes a non-zero failure count next to an identical report
  stand out. It found two of the three in one query, after the first had cost an afternoon.
- **WHEN NOTHING ANSWERS, BLAME THE PROVIDER, NOT THE UNIVERSE — and do not drain a backlog by
  hammering it.** Isolating bad symbols (above) is right until it is applied to an outage. Draining
  `security-industries` aggressively tripped yfinance's rate limit; every batch then failed; every
  symbol also failed when retried alone; and the isolation pass concluded that **1,369 securities
  were permanently unanswerable and negative-cached them for 30 days** — including `HTHT` (H World)
  and `LEGN` (Legend Biotech), ordinary Nasdaq tickers. It reported `classified: 0, noIndustry: 200`
  per run while doing it, which reads as progress; the only tell was `classified: 0` for four
  consecutive runs against a backlog that kept shrinking. Cleared by hand with a `PATCH … set
  industry_missing_at = null`. The rule now lives in `fetchWithIsolation`: a bad symbol is rare and
  isolated, so if EVERY symbol fails alone, mark nothing and let the next run try.
  **`security-performance` already carried this exact rule in a comment** — "if the whole batch
  fails, the provider is down or rate-limiting, mark nothing, or a single outage would
  negative-cache thousands of perfectly answerable securities for a month" — at one call site, where
  it did not travel to the helper that later generalised the batching. **A rule written at one call
  site is not a rule.** Pace a manual drain (the warm-up cron does ~4 runs/day for a reason), and
  treat a run that negative-caches more than it classifies as a red flag, not as throughput.
- **ECONDB IS FREE, AND THE 204 IS ONE IP-BLOCKED ENDPOINT — not a paywall. I asserted the paywall
  from a 204 and was wrong; the correction came from reading the provider rather than the status
  code.** Measured 2026-08-19 against the deployed
  openbb-api: `economy/available_indicators?provider=econdb` returns **4,506 rows** (172 distinct
  indicator types, with `symbol_root`, `country`, `iso`, `frequency`, `scale`, `first_date`,
  `last_date`), while `economy/indicators` returns **204 NO CONTENT for every symbol tried** — with
  and without a date range, single- and multi-country, and with no `ECONDB` key configured on the
  container. An earlier session recorded "4,506 indicators / 192 countries / 174 types — all
  keyless and working" in the plan; what had been verified was the CATALOGUE. The same trap as
  probing an endpoint with symbols you expect to succeed.
  **What is actually happening** (traced 2026-08-19): `openbb_econdb` declares an `econdb_api_key`
  credential but SELF-PROVISIONS when none is set — `helpers.create_token()` fetches a free
  temporary token (24h, no account) from `econdb.com/user/create_token/`. From the Oracle node that
  call returns **403 on every User-Agent**, `create_token` swallows the failure and returns an
  EMPTY string, the data request then goes out with `token=`, and the whole thing surfaces as a
  bare 204. Measured from a different IP the same endpoint returns
  `{"api_key": "...", "expires": "<24h>"}` — HTTP 200.
  **The block is one ENDPOINT, not the domain, and not the data.** From the node:
  `econdb.com/` → 200, `/user/create_token/` → **403**, and
  `api/series/?token=<a token minted elsewhere>` → **200 with `count: 5170`**. So supplying
  `ECONDB_API_KEY` unblocks the full catalogue — the node can talk to econdb perfectly well, it
  just cannot mint its own credential. A free econdb account yields a permanent key; the temporary
  token works but expires daily and is not a deployment strategy.
  **The lesson is the inference, not econdb.** A 204 plus "no key configured" is not evidence of a
  paywall — it was two hypotheses stacked (needs a key, and the catalogue's 200 proves the data is
  free) and both were wrong. A UA workaround was tried next and also wrong. Reading the provider's
  own code answered it in one step.
  Two parameter facts worth not re-deriving: the query takes **`symbol_root` + `country`**, not the
  composite `symbol` (`RGDPUS` 400s with *"No valid combination of indicator symbols and countries
  were supplied"* — a genuinely informative error, unlike the 204), and `country` is the
  **lower-underscore** form (`united_states`), so passing the catalogue's own `"United States"`
  produces an unencoded space and curl fails before the request leaves.
  **What IS keyless, measured the same hour** (rows returned, not just a 200):
  `economy/cpi` oecd (multi-country works — 84 rows for 4 countries) · `economy/gdp/real` ·
  `economy/gdp/nominal` · `economy/unemployment` oecd · `fixedincome/government/yield_curve`
  federal_reserve (11 maturities) · `fixedincome/rate/effr` and `/sofr` (400+ rows) ·
  `derivatives/futures/historical` yfinance (`GC=F`, `CL=F`) · `crypto/price/historical` yfinance ·
  `index/price/historical` yfinance (`^GSPC`). **Confirmed NOT working:** econdb indicator data,
  and `yield_curve?provider=ecb` (500). A macro layer is buildable on OECD + the Fed + yfinance
  TODAY with no credential at all, and gains econdb's 4,506 indicators the moment `ECONDB_API_KEY`
  is set — those are two increments, not two designs.
- **`economy/available_indicators?provider=imf` OOM-KILLS openbb-api — I took the service down with
  one probe.** Measured 2026-08-19: the container `Exited (137)` (SIGKILL, i.e. OOM) against its
  **1 GB** limit, and every subsequent request got `Connection refused` until Swarm restarted it
  ~15s later. The IMF provider materialises its whole dataflow catalogue in memory. openbb-api is
  a SHARED production service — the agent's market tools and every `market-refresh` resource use
  it — so an exploratory call is not free. Probe unfamiliar catalogue endpoints with a bounded
  query (`?query=`/`limit=`) or against a local container, never bare against the node.
- **ECONDB HAS NO FREE PROGRAMMATIC TIER, so the token endpoint is not the way in.** The provider
  self-provisions a free 24h token, which is why the block looks like a bug — but a permanent key
  is paid, and the 403 from this node is a deliberate signal even if it is blanket cloud-IP
  blocking. Do not route around it. **FRED is the replacement and the key is ALREADY CONFIGURED**
  on openbb-api (`FRED_API_KEY`, verified set): `economy/fred_series` serves international macro by
  explicit series id — `LRHUTTTTDEM156S` (Germany harmonised unemployment) returns 42 rows, latest
  3.9 for 2026-06; `IRLTLT01DEM156N` (Germany long rate) 2.97. **`economy/fred_search` returns 204
  here**, so there is no working auto-discovery — a FRED catalogue must be CURATED series by
  series, which is precisely what `market.macro_indicator` being a control table makes cheap. Note
  FRED retires series: `JPNCPIALLMINMEI` returns 0 rows and is discontinued, so a seeded id needs
  its coverage checked rather than assumed.
- **"DOES IT RETURN ROWS" IS NOT "IS IT STILL PUBLISHED" — a series can answer and be a year
  stale.** Migration 83 drove all 42 FRED candidates before seeding, precisely so a retired id could
  not ship blind, and still shipped three defects that only the FIRST REAL RUN exposed. Ten CPI
  series (`CPALTT01*M659N`) end at **2025-04-01**: the probe used `start_date=2025-01-01`, saw 4
  rows and `latest 2.311289`, and that was read as current when it was April 2025. The resource's
  400-day window starts after the last observation, so it correctly got zero.
  `us-unemployment-fred` was worse — it ANSWERED, with data eleven months old, beside a current
  OECD series. **Check the DATE of the newest observation, not the row count.**
- **TWO SERIES FOR ONE FACT IS WORSE THAN NONE.** The FRED seed duplicated what migration 82 already
  had (US and German CPI, US unemployment), so a country panel would show two rows labelled the
  same thing, disagreeing, with no way to tell which to believe. Guarded by
  `one-fact-one-series.sql` on (country, category) — but NOT for `rates`, where a 10y yield, EFFR,
  SOFR and a yield curve are four INSTRUMENTS rather than four answers.
- **A UNIT IS A MEASUREMENT, NOT A GUESS.** `us-gdp-real` was catalogued `index`; OECD's
  `gdp/real` actually returns **25,575,729,500,000** (and `gdp/nominal` 32,475,210,000,000) — USD
  LEVELS at the right magnitude for US GDP. The panel prints a value it cannot name as a bare
  number, so the deployed US page read `25575729500000`. `macro_indicator.unit` now holds a
  THREE-LETTER CURRENCY CODE where the value is money, because OECD returns GDP in each country's
  NATIONAL currency — a boolean "is money" cannot carry that, and defaulting to dollars is how the
  currency bug started.
- **A PER-SYMBOL 402 BELONGS TO AN ENDPOINT, NOT TO A PROVIDER — I carried one across and it was
  wrong.** Measured 2026-08-22 with a live FMP key: `equity/fundamental/revenue_per_geography`
  answers for AAPL/MSFT/NVDA/JPM/TSM and returns **402 for NEE, PLD, BHP, SAP.DE, 7203.T,
  005930.KS, SHEL.L** — while `equity/compare/peers` answered 8-10 rows for **every one** of those
  thirteen. Migration 119 justified computing peers partly on that 402 and the justification was
  false. The DECISION was still right, for a better reason: FMP's peers for AAPL run from NVDA at
  $5.20T down to **Algorhythm Holdings at $852,000**, so it is a sector grab-bag rather than a
  size-proximate set. **Check the endpoint you are actually calling.**
- **A RATE LIMIT THAT ARRIVES AS A 200 BECOMES AN INDISTINGUISHABLE 204 THROUGH openbb.**
  Alpha Vantage's free key allows 25 requests a DAY and answers exhaustion with **200 plus an
  `Information` field**, no error status. openbb turns that into an empty 204 — byte-identical to a
  symbol it genuinely has nothing for. Measured 2026-08-22: MSFT returned full quarterly data from
  the raw API in the same minute openbb reported 204 for it. Any resource marking an empty answer as
  "this security has no data" would negative-cache real companies every time the quota ran out. So
  `security-eps-history` calls the provider DIRECTLY, exactly as `fetchUsdPerUnit` calls Yahoo:
  **when the wrapper hides the one field that carries the meaning, go around it.**
- **A QUOTA A DOZEN EXPLORATORY CALLS CAN EXHAUST WILL BE EXHAUSTED IN PRODUCTION ROUTINELY.** I
  burnt alpha_vantage's whole day probing coverage, which is itself the finding — the resource has
  to treat exhaustion as the normal case, not the exception: `rateLimited` stops the run and marks
  NOTHING, an unrecognised shape is reported rather than treated as absence, and only a genuine
  answer with no rows marks.
- **THE SAME NUMBER HAS TWO UNITS DEPENDING ON WHO YOU ASK.** openbb sends
  `surprise_percent: 0.125891`; the raw provider sends `surprisePercentage: 12.5891`. Reading the
  provider directly means reading ITS units — no `* 100` — and both readings are plausible enough to
  survive a glance, so it is pinned in `logic-check` rather than left to a comment. **Open item:**
  the raw `quarterlyEarnings` payload has not been read directly (the quota went), so the first real
  run must be checked against a known beat before that figure reaches a page.
- **`historical_eps` HAS EXACTLY ONE WORKING PROVIDER AND IT ALLOWS 25 CALLS A DAY.** alpha_vantage
  returns 122 quarters of actual/estimate/surprise; FMP's copy of the same endpoint is **402 premium
  even for AAPL**, so there is no second source and no way to widen it. That makes it a TRICKLE, not
  a backlog: 3 securities a run x 8 runs = 24 a day, scoped to holdings above 1% with a 90-day
  cursor — ~2,000 calls a year against a ~9,000 budget. **When a quota is the binding constraint,
  the population bound and the cursor ARE the feature**, and both are tighter here than anywhere
  else in the schema on purpose.
- **`surprise_percent` IS A FRACTION.** MSFT's Q2 2026 beat arrives as `surprise: 0.53` on
  `eps_estimated: 4.21` with `surprise_percent: 0.125891` — 12.59%. Storing that raw in a column
  named `_pct` is the third instance of the fraction/percent confusion here, after OpenBB's
  performance fractions and the shared `pct()` that put NVIDIA at a 46% dividend yield. Convert at
  the boundary; `logic-check` fails if the `* 100` is removed.
- **STILL GENUINELY UNAVAILABLE, measured with keys rather than assumed:** `equity/ownership/form_13f`
  returns an empty **204** from SEC and accepts no other provider (`fmp` is rejected by the schema);
  `revenue_per_geography` is per-symbol premium. News sentiment needs Benzinga, for which there is
  no key.
- **TWO OF THE PLAN'S THREE REMAINING FETCHES WERE BETTER COMPUTED THAN BOUGHT.**
  `equity/compare/peers` (FMP) returns SECTOR PLUS MARKET-CAP PROXIMITY — SAP.DE beside Micron and
  SK hynix — which is a computation this schema can do from `security_current.sector_id` and
  `security_market_cap_usd`. FMP's free tier is per-SYMBOL (402s on NEE, PLD, BHP, SAP), so a bought
  peer list could not serve most of the universe anyway. And
  `equity/fundamental/historical_eps` (alpha_vantage, **25 calls a DAY**, US only) asks for a
  surprise both halves of which are already stored — 98,333 quarterly `eps_diluted` actuals and
  `earnings_calendar.eps_consensus`. **Before building a fetch, check whether the vendor is selling
  a join over data you hold.**
- **`management` COSTS ONE YFINANCE CALL PER SECURITY AND DOES NOT BATCH**, on the budget four other
  backlogs already share — 12,350 equities is ~50 days of it for a list of names. Bounded to
  securities that are >=0.5% of a tracked fund (~2,300) with a page of 15, because this is the least
  urgent thing on that budget. **Scoping the population is what makes an expensive resource
  affordable rather than skipped.** Its serving view flags the CEO by TITLE: ordering by pay puts
  whoever received the largest grant that year first, which is not who runs the company.
- **TWO ENDPOINTS FROM THE SAME PROVIDER CAN HAVE OPPOSITE CONTRACTS.**
  `equity/fundamental/filings` accepts `cik` directly; `equity/ownership/insider_trading` REQUIRES
  `symbol` and rejects a CIK. So the filings resource needs no symbol resolution at all while the
  insider one needed the US ticker and failed 12 of 26 on the display symbol. Check the parameter
  list (`/openapi.json`) rather than assuming a provider is consistent with itself.
- **`not-supplied` IS AN ABSENCE WEARING A VALUE.** nasdaq sends it in `reporting_time` for
  companies that have not said which side of the bell they report on, and rendering "26 Aug 2026 ·
  not supplied" is worse than the missing field it actually is — a missing field gets dropped
  silently, this one looks like information. Found by reading live rows, not the fixture. Proving
  the guard needed BOTH halves mutated: changing only the fixture turned a different assertion red
  and said nothing about this one.
- **NEITHER `management` NOR `insider_trading` BATCHES** (two symbols return zero rows), so both are
  one call per security — and the choice between them is WHOSE BUDGET. `management` is yfinance,
  the provider every other backlog is queued behind, where 12,350 equities is ~50 days of the shared
  limit. Insider trading is SEC: 10 req/s documented, ~0.17s each, scoped to the 3,516 securities
  with a CIK. When two endpoints cost the same per call, pick the uncontended provider.
- **A RUN-LEVEL TALLY STACKED ON TOP OF PER-BATCH EVIDENCE IS STRICTLY WORSE THAN THE EVIDENCE.**
  `fetchWithIsolation` only populates `dead` after asking each symbol ALONE and then proving the
  provider is up with a CONTROL symbol — on a throttle or an outage it returns an empty `dead` by
  construction. `security-profile-detail` required `anyAnswer && iso.dead.length > 0` on top of
  that, which looks safer and guarantees a stall: once a weight-ordered backlog drains its
  answerable head, EVERY batch in a page is uncovered, no batch returns rows, the tally never
  becomes true and the page can never be marked. Measured 2026-08-21 —
  `written: 0, batchesFailed: 15, remaining: 10894`, identical five runs running, on Philippine,
  Emirati and Vietnamese listings that answer **204 NO CONTENT** individually. Diagnosed by ruling
  out the obvious: I had over-driven the resource, so a rate limit was the natural explanation, and
  a two-minute pause with a page of 40 failing identically disproved it. **When a mechanism already
  carries evidence, do not add a tally in front of it.**
- **`equity/calendar/earnings` TAKES A DATE RANGE, NOT A SYMBOL** — one three-day window returns
  ~116 companies with `report_date`, `eps_consensus`, `eps_previous` and `reporting_time`, making it
  the cheapest thing in this pipeline per fact delivered. A FIVE-day window times out, so the chunk
  size is part of the contract. It is also **not a backlog**: the horizon moves and dates are
  rescheduled, so each run re-reads the whole forward window and the newest answer wins — a
  `pending_*` view here would freeze a date that later changed. `security_next_earnings` therefore
  has to CHOOSE (next scheduled, else most recent past) and say which via `upcoming`, because a page
  rendering "reports 26 Aug" for a date that has passed is worse than showing nothing.
- **`equity/fundamental/management` WORKS GLOBALLY** (SAP, Samsung, BHP all return 10 officers),
  while `filings?provider=sec` needs a CIK and errors `CIK not found` for a non-filer like SAP.DE —
  so it is scoped to the 3,516 securities that have one. Probe both kinds before assuming an
  endpoint's reach.
- **`equity/profile` CARRIES A COMPANY'S WHOLE IDENTITY AND `security-profiles` DISCARDED IT** —
  `long_description`, `employees`, `company_url`, `hq_address_*`, `beta`. Sixth instance of "the
  answer is already in a response you fetch". But it is **NOT "zero new calls"**: `pending_profile`
  asks about the SECTOR and is drained, so widening that handler fetches nothing and the columns sit
  empty — migration 56's exact failure. A new field filled by an existing resource needs its own
  backlog. It goes in `market.security_profile`, not on `security`: a description is a paragraph and
  that table is joined by the spine matview and every serving view.
- **QUARTERLY DOES NOT BATCH — two symbols in one request return ZERO rows**, which is the same
  reason `STMT_BATCH` is already 1. Three calls per security against a rate-limited provider makes
  `security-quarters` the most expensive backlog per security in the system, hence a scoped
  `pending_quarters`: SEC filers excluded (paying to overwrite a 17-year record with a 5-quarter
  one), securities with no annual statements excluded (nothing shows the provider answers for that
  symbol), ordered by FUND WEIGHT rather than market cap.
- **A RATE LIMIT AT CALL TWO OVERWRITES THE REAL FAILURE AT CALL ONE.** The first production run
  reported a quota problem while an unanswerable symbol was the actual story, because only
  `lastError` was kept. Report both ends of a run. And pace to the rate the provider NAMES — "1
  request per second" was sitting in its own throttle text, and three calls back to back tripped it
  on the second, which marks nothing and wastes the page.
- **A GUARD THAT CHECKS TWO LISTS AGAINST EACH OTHER CANNOT SEE A THIRD THING IN NEITHER.**
  `http-cache-covers-every-provider` compares `origins.ts` with `nginx.conf` in BOTH directions —
  every origin has a location, every location has a caller — and passed while `wikidata.ts`
  hardcoded `https://query.wikidata.org/sparql` and went straight out on every run. A provider that
  never entered `origins.ts` is in neither list. Same shape as `exchange-listings` being deployed,
  reachable and absent from the cron: the guard asked "is everything declared wired up?", which
  cannot see something never declared. The guard now also fails on any `https://` host named
  outside `origins.ts` (`esm.sh` exempt — a module import is not a provider call). **And its first
  version reported a deliberately reintroduced defect as CLEAN**: it stripped trailing comments
  with `line.split('//')[0]`, which truncates `https://host` at `https:`, so the detector destroyed
  the thing it detects. Whenever a check parses code, mutate the code and watch it go red.
- **THE CACHE STORES RESPONSES ONLY; THE REQUEST SURVIVES AS THE KEY AND NOTHING ELSE.** A file is
  a binary header, a plaintext `KEY:` line, then the upstream status line, headers and body. The
  key is `"$request_method|$proxy_host|$request_uri|$body_key"` — so a **GET's full URI including
  the query string is recoverable** (that is what the §9c inventory recipe reads), a **POST keeps
  only an MD5 of its body** (you cannot learn which OpenFIGI job array or which SPARQL query
  produced an entry), and **request headers are in neither**. Two consequences worth not
  re-deriving: a query-string credential is part of the key, so rotating an Alpha Vantage or Tiingo
  key silently invalidates that provider's whole cache; and SEC's mandatory User-Agent, being a
  header, means two callers differing only by it share an entry.
- **FMP CANNOT SERVE SEGMENTS AT ANY TIER THAT MATTERS, AND THE v4 ENDPOINT IS RETIRED.** Measured
  2026-08-29 on the `stable` API: `revenue-product-segmentation` answers for AAPL/MSFT/GOOGL/NVDA/
  JPM/XOM/TSM/BABA and **402s** for NEE, PLD, SAP.DE, **ASML — even the US ADR** — SHEL.L, NESN.SW,
  005930.KS, BHP.AX and 7203.T. It returns **revenue only, never profit**. `data-coverage.md`
  already said "do NOT build `security_revenue_segment` on this"; it was right.
- **A PROVIDER CAN BE UNREACHABLE FROM DENO AND FINE FROM EVERYTHING ELSE, AND THE CACHE IS THEN A
  CORRECTNESS DEPENDENCY.** Measured 2026-09-05: DART serves **TLS 1.2 only** (a forced 1.3
  handshake is refused with `tlsv1 alert protocol version`) and offers only the **static-RSA** suite
  `AES128-GCM-SHA256`, rejecting every ECDHE suite tried. Deno's TLS is **rustls, which implements
  forward-secret key exchange ONLY** and has never supported static RSA — so a direct `fetch` fails
  with `received fatal alert: HandshakeFailure` on every platform, naming neither cause nor fix,
  while `curl`, `openssl s_client` and the OpenResty container all answer 200. This breaks the rule
  recorded above that "every default is the real origin, which is what makes the cache removable
  without an outage": for DART the default **cannot work**, so `http_cache_enabled: false` does not
  degrade Korea, it disables it. The proxy hop is what makes it reachable — the function speaks
  plain HTTP to nginx and OpenSSL does the TLS. **Diagnose a "fetch failed" against a provider by
  trying curl from the same host before believing the network**, and where a runtime cannot reach a
  provider at all, say so in the error rather than passing the alert through.
- **A WINDOWED SWEEP MUST RESUME INSIDE THE WINDOW, OR IT ADVANCES PAST PAGES IT NEVER READ.**
  DART's `list.json` is capped at a three-month window without a `corp_code`, so discovery walks
  windows — one window is ~35 calls and DART answers in **~3.5 s from the node** (3.45/3.51/3.45
  measured), so a 70 s run affords ~15 and **cannot finish one**. The first version advanced
  `window_end` when the deadline cut the page loop short, recording a window as swept with two
  thirds of it unread, and a sweep never returns to a window: the `exchange-listings` 429 defect
  again — **a refused sweep must not read as a finished one**. The cursor now carries `(cls, page)`,
  a window advances only when both share classes reach their last page, a fetch error stops the run
  *at* that page, and the "mapping complete" flag is gated on having exhausted a window so running
  out of budget cannot declare discovery done. Report the POSITION, not just the tally —
  `windows: 0` is the normal case for a run that made real progress, and without `at` it reads as a
  stall.
- **CHECK WHAT YOU ALREADY STORE BEFORE BUILDING A FETCH — SEVENTH INSTANCE, and this time the
  answer was a whole feature.** `equity/estimates/price_target` was carried as an open Phase 4 item
  reading *"measured working for US listings and is not captured"*. `market.security_estimate` has
  held consensus price targets since migration 110 and is GLOBAL: measured 2026-09-07, **26,676
  rows over 9,009 securities** (US 2,652, CN 1,244, JP 927, IN 567, KR 340, HK 333, AU 289, GB
  254). So the honest description was never "we have no price targets" — it is "we have no
  per-ANALYST actions". Both are worth having and they are different GRAINS: a daily consensus
  LEVEL versus the event stream behind it. Say which one is missing before costing the work.
- **`adj_price_target` IS THE NEW TARGET AND `price_target` IS THE PREVIOUS ONE, which is the
  opposite of what the names say.** Measured over 160 rows across eight symbols: both present 90,
  **`adj_price_target` alone 55** (Initiated/Resumed actions, which have no prior target),
  **`price_target` alone ZERO**, neither 15 — and where both appear they **always differ** (48 of
  48), which is what rules out `adj` meaning split-adjusted. Storing `price_target` as "the price
  target" persists the SUPERSEDED number and is null 40% of the time, while looking entirely
  ordinary on a page. Columns are `target_from` / `target_to`, pinned in `logic-check.ts` the way
  `surprise_percent`'s `* 100` is — third field-semantics trap in this schema after the
  fraction/percent pair and mixed units inside one response.
  **CONFIRMED IN PRODUCTION, not left as an inference.** The first live run wrote 654 actions from
  40 securities: both targets 240, **only `target_to` 323, only `target_from` ZERO**, neither 91.
  A zero there at 654 rows is the whole proof — if the mapping were backwards that column would be
  the populated one. Checked against a named action too: Apple's 2026-08-17 Rothschild upgrade
  stores `target_from` null, `target_to` 400, status `Upgrade`, exactly as the provider shows it.
  The status vocabulary held at the five measured values (Upgrade 178, Reiterated 173, Downgrade
  156, Initiated 115, Resumed 32).
- **finviz IS US-LISTINGS-ONLY AND THE OTC FOREIGN-ORDINARY LINES FAIL TOO.** Probed with symbols
  expected to FAIL: `SAP.DE`, `005930.KS`, `BHP.AX`, `7203.T`, `SHEL.L`, `NESN.SW` all **400**, and
  so do `ASMLF`, `BUDFF`, `TSMWF`, `SAPGF` — the very symbols OpenFIGI's US lookup returns for a
  foreign company. Every genuine US line answers, including ADRs (`TSM`, `NVO`) and mid-caps (`EXC`
  $46bn, `ESS` $19bn). Scope on **a US listing in `market.listing`**, never the symbol's shape:
  verified that filter already excludes all four OTC lines while keeping the TSM ADR, which is
  exactly what `pending_eps_history` needed after 621 of its 1,015 rows turned out to be OTC lines
  burning a 25-a-day quota. Live backlog 3,265 of 12,350 equities.
- **finviz IS DELIBERATELY NOT IN `origins.ts`.** Its calls happen INSIDE openbb-api, which
  `stack/proxy/nginx.conf` already records as a known blind spot; the edge function's hop is
  `OPENBB_API_URL`, which is cached. Adding a finviz origin would fail
  `http-cache-covers-every-provider` in the other direction — an origin no caller uses.

## Observability (added 2026-08-27)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#observability-added-2026-08-27).)

- **`$provider` IS AN EXPLICIT nginx VARIABLE PER LOCATION, NEVER `$proxy_host`.** Two locations
  share `query2.finance.yahoo.com` (a 30-day ISIN lookup and a 1-hour price cache), so deriving the
  label would merge them into one meaningless series. Third instance of "measure an identifier
  before keying on it" in this file.
- **http-cache CANNOT SEE openbb-api's OWN EGRESS.** It sees the seven origins in `origins.ts` plus
  the `OPENBB_API_URL` and `OPENBB_MCP_URL` hops — but yfinance/finviz/FMP calls made *inside*
  openbb-api go straight out. That is the rate limit that matters most, and its only signal remains
  `refresh_run.error` / `report`. The two layers do not substitute for each other.
- **THE ENDPOINT YOU ALREADY CALL MAY ANSWER WHAT YOU ARE BUYING ELSEWHERE — ask it a different
  question before adding a provider.** `security-eps-history` bought actual-vs-estimate from
  alpha_vantage at **25 calls a DAY**, one symbol per call, reaching 79 securities in weeks — all
  of which already had derived EPS. `equity/calendar/earnings?provider=nasdaq` is the endpoint the
  FORWARD calendar already uses, and nobody had asked it for a PAST range: measured 2026-08-28, one
  3-day window returns **643 companies** with `eps_actual`, `eps_consensus` and `surprise_percent`,
  and 2018 answers as readily as 2024. Its `surprise_percent` is a FRACTION through the wrapper
  (XOM `-0.0435` against a computed `-4.35%`) — fourth instance of that confusion. Predominantly
  US plus ADRs, stated rather than assumed: of 643 symbols only 3 carried an exchange suffix.
- **openbb's `use_cache` DOES NOT CACHE PROVIDER DATA.** It defaults to True already and covers
  SEC/cboe symbol DIRECTORIES — the parameter's own description says "the results of the function
  are not cached", which is why the only sqlite files are `sec_*`. So caching yfinance through
  openbb needs TLS interception, and the measured case for it is currently weak: the openbb-layer
  cache hit ratio is **0%** (ingestion requests are unique) and openbb-api opened ONE external
  connection in the first observation window. `/root/OpenBBUserData/cache` is now a volume —
  measured correction, it is NOT lost per deploy (openbb-api ran 42 hours across many, because
  `docker stack deploy` only replaces a service whose SPEC changed), only on an image bump, reboot
  or OOM kill.

## Four days of failed runs that no gauge reported (2026-09-16)

(The day's main subject is in [dagster.md](dagster.md#four-days-of-failed-runs-that-no-gauge-reported-2026-09-16).)

- **http-cache HANDS THE FIRST REQUEST AFTER EXPIRY THE STALE ENTRY.** `proxy_cache_use_stale …
  updating` with `proxy_cache_background_update on` serves the old body while refreshing in the
  background. The FX spot backfill at 12:12:04Z was logged `STALE` and received Friday's chart
  (`regularMarketTime` 2026-09-11 21:29Z), so `fx_rate` refused every point and **materialized four
  partitions with 0 rows**. A lane that fetches each URL once per period therefore always reads the
  previous period — `docs/deferred/2026-09-16-http-cache-serves-stale-to-daily-lanes.md`. Read
  `docker service logs muffin_http-cache`: the log format leads with `$upstream_cache_status`.

## The universe lanes were built, deployed, and switched off (2026-09-20/21)

(The day's main subject is in [dagster.md](dagster.md#the-universe-lanes-were-built-deployed-and-switched-off-2026-09-2021).)

- **OPENFIGI'S `/v3/filter` ALLOWS ~5 REQUESTS A MINUTE ANONYMOUSLY, NOT 25.** The 25/min in this
  file was measured on `/v3/mapping`. Measured 2026-09-20 after 65 s of silence each time: paced
  2.5 s, **5 pages then 429 on request 6** (reproduced three times, including a run refused on its
  FIRST request 35 s after the previous one); paced 12 s, **7 pages in 74.3 s with no 429**. So a
  59-venue pass is **~5 hours of provider time**, not the ~62 minutes estimated from 25/min, and
  `SWEEP_PACING` is 12 s. An API key raises the allowance and is a credential decision.

## The universe loaded, and a key that had been in the environment all along (2026-09-21)


The discovery lane went live and the venue directory was swept end to end: **59 of 59 venues,
1,028 raw pages, `venue_sweep_reached_its_last_page` PASSING with 0 unfinished**, `venue_listing`
**99,459** rows and `market.untracked_listing` **0 -> 84,220**. That is 98.6% of the old table's
100,923 common stocks, with 59 FIGIs it never had and ~1,464 delistings it never retracted.
Re-measured as ANON afterwards, because the view's base went from 0 to 99,459 rows: name search
**107 ms**, symbol search **14 ms**, best of three, against a 2,000 ms budget.

- **`OPENFIGI_API_KEY` WAS A GITHUB SECRET, WAS RENDERED INTO THIS SERVICE'S ENVIRONMENT, AND WAS
  NEVER SENT.** `providers/openfigi.py` sent only a `Content-Type`, behind a module docstring
  calling it "the free, KEYLESS symbology API". So **every OpenFIGI budget this file records was
  the ANONYMOUS budget, measured while holding a key** — including the ~5 requests a minute
  measured the day before, which set `SWEEP_PACING` to 12 s. Measured 2026-09-21 on the same key:
  `/v3/filter` anonymous refused on request 6 at 2.5 s pacing, keyed sustained 15 pages at 0.3 s;
  `/v3/mapping` anonymous **413 at 11 jobs** ("Request may only contain 10 mapping jobs"), keyed
  **100 jobs, 413 at 101**. The provider states both ceilings in its own 413, so they are two
  constants and the caller CHOOSES — one number is wrong in one configuration, and wrong upward is
  a 413 that fails the run. The backfill went from 39 venues in 58 minutes to 56 in about five.
  **Before measuring a provider's limit, check what credentials the container already has** — the
  environment is part of the measurement.
- **AND THE FIRST KEYED CONSTANT WAS STILL TOO FAST, BECAUSE A MEASUREMENT TAKEN JUST UNDER A
  CLIFF READS AS HEADROOM.** `SWEEP_PACING_KEYED = 0.3` shipped on a probe that stopped at 15
  pages. The provider named the real ceiling during the US sweep: `openfigi throttled US after 20
  pages`, then `after 0 pages` on the pass relaunched immediately after. So passes alternate 20/0
  and the honest sustained figure is nearer 2-3 s. The LANE was correct throughout — it filed what
  it fetched, stayed resumable, and the check named the venue — which is the difference between a
  wrong constant and a defect. **Probe until the provider refuses, not until you are satisfied.**
- **AN ERROR WEARING AN HTTP 200 IS CACHED, AND HERE THAT IS FOR NINETY DAYS.** Two venues failed
  the backfill twice, identically — which a transient cannot do. Both walked cleanly when asked
  directly; through http-cache the node got `cache: HIT` and
  `{"error":"There was an error while processing this request."}`. OpenFIGI answers a transient
  server fault with a **200**, `proxy_cache_valid 200 90d` stores it, and
  `proxy_ignore_headers Cache-Control` removes the provider's own chance to prevent it.
  `nginx.conf`'s header already says *"anything that is not a 200 is not cached — a cached 429 or
  5xx is poison"*: correct, and blind to poison that arrives as a 200. **One second of provider
  trouble becomes three months of a request that cannot succeed.** Contained by luck at two
  entries; the same hiccup on the US request would have frozen the largest venue until December.
  See `docs/deferred/2026-09-21-an-error-wearing-a-200-is-cached-for-90-days.md`.
- **THE SCAN THAT SAID "0 POISONED OF 268,314" WAS THE DETECTOR DESTROYING WHAT IT DETECTS —
  twice over.** OpenFIGI answers **gzipped**, so the body is not plaintext on disk; and the
  gzip check matched `Content-Encoding` with a capital C while **nginx stores headers lowercase**.
  The honest scan (decompressing, lowercase-aware) found **1,582 OpenFIGI entries of 268,358 and
  exactly 2 holding an error**. Same family as the `http-cache-covers-every-provider` guard that
  truncated `https://host` at `https:`. **A cache entry is also LOCATABLE without scanning**: the
  key is `"$request_method|$proxy_host|$request_uri|$body_key"` with
  `$body_key = ngx.md5(<raw request body>)`, and the filename is `md5(key)` at `levels=1:2` — it
  found the file first try, which is the right way to purge one rather than grepping 268k files.

## The symbology lane, able to fire at last, and two outages in lanes already live (2026-09-22..25)

(The day's main subject is in [dagster.md](dagster.md#the-symbology-lane-able-to-fire-at-last-and-two-outages-in-lanes-already-live-2026-09-2225).)

- **A PROBE THAT STOPS WHILE SATISFIED STOPS JUST SHORT OF THE LIMIT.** `SWEEP_PACING_KEYED = 0.3 s`
  came from a 15-page probe. Production then refused the US sweep after 20 pages, and after 0 pages
  on the pass relaunched behind it. Re-measured by walking a 44-page venue UNTIL REFUSED: 1.0 s and
  2.0 s both refused at page **21**, while 3.0 s ran all 44 pages. That is a ~20-request bucket
  refilling at 17-25 a minute, so the pacing is now **3 s** (#69).
- **AN ERROR WEARING A 200 IS EITHER OURS OR THEIRS, AND THE CODE SAID IT WAS ALWAYS OURS.**
  `parse_filter` asserted that a 200-with-error was "a shape problem in OUR request". Measured:
  `Invalid key '…'` is ours and permanent; `There was an error while processing this request.` is
  theirs and transient, and http-cache had stored it for 90 days. Theirs is now re-asked ONCE with
  `X-Muffin-Cache-Bypass: 1` (#69), which nginx maps to **`proxy_cache_bypass`**
  (muffin-deployment#385). That skips the stored entry AND stores the fresh answer over it, so one
  retry un-poisons the entry for every later caller; `proxy_no_cache` would leave the poison in
  place. An unrecognised error is treated as theirs on purpose: a transient read as ours pages a
  human at 3am, while ours read as a transient only leaves a venue unfinished on a dashboard.

## The two nights that judged four decisions, and the workspace move (2026-09-19)

(The day's main subject is in [dagster.md](dagster.md#the-two-nights-that-judged-four-decisions-and-the-workspace-move-2026-09-19).)

- **A RATE YOU CONTROL CANNOT BUY A BUDGET THE OTHER SIDE HAS WITHDRAWN.** Pacing yfinance to 4 s a
  call (~15/min) was decided on a measurement — 601 calls unthrottled — and the 09-18 night proved
  it: **602 calls, `answered=11282 empty=739 throttled=0 unasked=0`** against 12,021 subjects. The
  very next night the provider refused at **call 138**, and the 10:42 recovery run refused at **call
  138 again**, ten hours later at the same pace. Same number twice rules out the hour, the night's
  cumulative volume and our own pacing: the allowance itself fell from ~600 calls to ~138 (~1,650
  symbols) between two consecutive days. `market.price_bar` therefore holds **2,460 rows for Friday
  2026-09-18** against 11,282 for 09-17. A second recovery was deliberately NOT launched — this file
  already records that draining faster than a provider allows drains less.
- **A BATCH OF 20 SYMBOLS IS TWENTY UPSTREAM REQUESTS, AND EVERY BUDGET DECISION HERE WAS SIZED ON
  OUR CALL COUNT INSTEAD.** openbb's yfinance adapter calls `yf.download(..., threads=False)`, which
  loops `for ticker in tickers` and issues `/v8/finance/chart/{ticker}` for each. Counted on the wire
  2026-09-19 by hooking `YfData`: **4 symbols asked, 6 chart requests** — AAPL, MSFT, KO, and
  `SAP.DE` **three times**, a suffixed foreign symbol costing extra round trips. So the 09-18 night
  reported as 602 calls really asked the vendor ~12,021 times, the 09-19 refusal at "call 138" was
  ~2,740, and a nightly cross-section needs ~12,021 requests against an allowance measured at
  ~2,740. Pacing, the counter fix, the throttle options and the recovery backfill each improved the
  REPORT rather than the spend. **Count URLs, not calls** — and note this file already said "the
  vendor is asked ONCE PER SYMBOL whatever we do" without anything acting on it, because the
  partition grid encoded the opposite.

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

- **A REFRESH ASKED THROUGH http-cache IS A REPLAY.** The `/openfigi/` location keeps a 200 for 90
  days keyed on the request body, and a directory re-walk sends last month's bodies: page one has no
  cursor, and each later cursor follows from it. The monthly refresh would have replayed old pages
  for three months while reporting fresh walks. Every `/v3/filter` page now sends
  `X-Muffin-Cache-Bypass`. **Before scheduling a refresh, check what the cache does with the
  question.**

## The price lane reads the quote currency (Phase 4 Stage 0, 2026-10-10)

(The day's main subject is in [prices-and-fx.md](prices-and-fx.md#the-price-lane-reads-the-quote-currency-phase-4-stage-0-2026-10-10).)

- **A `/` IN A SYMBOL IS A SECOND PATH SEGMENT, AND http-cache UNDOES THE ENCODING.**
  - `3BBIF/F.BK` sent as it is gets an HTML 404, which states nothing about the symbol, so the lane
    counts it as `transport` and never records a miss.
  - `%2F` sent directly gets Yahoo's JSON absence. `%2F` sent through http-cache gets the HTML 404
    again, because the location's `rewrite` works on the decoded URI.
  - 18 symbols carry a `/`. Each is asked every rotation and can never be marked or repaired
    ([note](../deferred/2026-10-11-a-slash-in-a-symbol-is-a-second-path-segment.md)).
  - **Fixed in two halves (decision 18).** The lane encodes `/` and nothing else (muffin-ingest#106),
    so FX URLs and their cache keys do not change. The chart, quoteSummary and timeseries locations
    take the upstream path from `$request_uri`, which nginx never decodes, through a `map`
    (muffin-deployment#430). A `proxy_pass` built from variables sends that URI exactly as written,
    query string included, and appends nothing. The cache key was already `$request_uri`, so stored
    entries stay valid. Each half alone changes nothing, so their order does not matter.

## Phase 4 step 5: the schema, and a TTM wrong for 3,439 companies (2026-10-10)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#phase-4-step-5-the-schema-and-a-ttm-wrong-for-3439-companies-2026-10-10).)

- **"upstream sent too big header" can be OUR cache key, not their header.** With caching on, nginx
  writes the cache KEY into `proxy_buffer_size` beside the response header. A 12 KB URL overflows
  the 4 KB default while Yahoo's header is 618 bytes, measured. `proxy_cache off` removes the key;
  `proxy_no_cache` does not, because it still looks the key up. Above 8 KB of request line, nginx
  answers 414 itself until `large_client_header_buffers` is raised.
- **A cookie jar is scoped to its domain, so a cookie sent to the cache host goes nowhere.** An
  httpx jar holding Yahoo's `A3` cookie sends nothing to `http-cache:8080`, and getcrumb answers
  401 `Invalid Cookie` through the cache while working direct. Send it as a `Cookie` header.
- **A credential in a URL is printed by the access log.** quoteSummary takes its crumb as `?crumb=`,
  and http-cache's log format prints `$request_uri`. Those locations log `$uri` instead
  (`cache_path`).

## Phase 4 step 6: the company lane (2026-10-11..13)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-4-step-6-the-company-lane-2026-10-1113).)

- **A REFUSAL RAISED INSIDE `metrics.request` IS COUNTED AS TRANSPORT**, which is the block's rule for
  an exception escaping it. `yahoo_chart.fetch` and `documents._get` did that for every refusal, and
  the chart's message named the symbol, which `vocab.throttled` reads: `HTTP 404 for 4290.T`
  matched `429`. Refusals are now raised after the block and named by status.

## The company lane's first day, and two TTM rules it exposed (2026-10-18)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-company-lanes-first-day-and-two-ttm-rules-it-exposed-2026-10-18).)

- **YAHOO WORDS AN ABSENCE TWO WAYS, AND A SLASH IN THE SYMBOL PICKS THE OTHER ONE.**
  - quoteSummary answers `Quote not found for symbol: ZZQQXX` for most symbols.
  - It answers `Quote not found for ticker symbol: KEY/R.TO` for every symbol containing a `/`
    (measured over seven symbols, both ways).
  - The lane matched only the first, so `3BBIF/F.BK` counted as a transport fault. Three such
    symbols in a row at the start of a run would have tripped its "three transport failures and
    nothing answered" stop.
  - muffin-ingest#115 lists both wordings. Fifth instance of this file's "a provider states 'no
    data' in more than one wording".

## Three alerts nobody read, and the stalls behind them (2026-10-20)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#three-alerts-nobody-read-and-the-stalls-behind-them-2026-10-20).)

- **A CLIENT LIBRARY'S USER-AGENT AGES OUT, AND ONE CONTAINER'S FAILURE IS NOT THE NODE'S.**
  finviz refused every request from openbb-api with 403 from about 2026-09-30. openbb-api's image
  dates from 2026-08-10 and carries finvizfinance 1.3.0, whose User-Agent is a 2020 Chrome/81;
  1.5.0 replaced it because "a trivially-outdated client string is an easy flag for anti-bot
  heuristics". muffin-ingest, on 1.5.0, got 11 sector rows and 20 AAPL price targets from the same
  node in the same minute, and finviz answered this laptop. **Compare a second client on the same
  address before blaming the address.** The image installed `openbb[all]` unpinned, so a rebuild
  would also have moved yfinance 1.5.2 -> 1.7.0 under the agent: openbb-mcp-docker#5 pins the
  running image's own `pip freeze` and takes only finvizfinance forward.
- **http-cache SERVES A FAILING PROVIDER'S LAST 200 FOR AS LONG AS IT FAILS.** `use_stale updating`
  plus `background_update on` hands every request the expired entry while a background refresh
  runs, and a refresh that gets a status nginx does not store (openbb's 400 for finviz's 403)
  leaves it there. `/openbb/` has a 1-hour TTL and served AAPL's price targets `STALE … -> 200`
  for three weeks. The 2026-09-16 bullet above says the FIRST request after expiry gets the stale
  entry; while the provider keeps failing, every request does.
  `docs/deferred/2026-10-20-the-cache-serves-a-failing-provider-s-last-answer-for-ever.md`.
- **A CONTROL ANSWERED BY A CACHE PROVES NOTHING.** That stale 200 was `fetchWithIsolation`'s
  control, so it reported "control AAPL answered — the provider is up and these symbols are
  unanswerable" about a provider that answered nobody. `security-price-targets` marks nothing, so
  no security was mislabelled, but it re-wrote AAPL's cached rows with a fresh `fetched_at` and
  reported `ok` for three weeks. The SEC control filer I added in #449 two days earlier had the
  same path. Both now send `X-Muffin-Cache-Bypass` (#454), and the isolation test's stub behaves
  like the cache.
- **YAHOO ALREADY HOLDS THE ANALYST ACTIONS** finviz was being asked for: the company lane's
  quoteSummary requests `upgradeDowngradeHistory`, and AAPL's stored document carries 969 entries
  with firm, grades and prior and current target, against finviz's 20. Ninth instance of "the
  answer is already in a response you fetch".
  `docs/deferred/2026-10-20-the-price-target-lane-trusted-a-cached-control.md`.

## The SEC history loaded (2026-11-07)

(The day's main subject is in [database.md](database.md#the-sec-history-loaded-2026-11-07).)

- **SEC's 503 rate on Form 4 documents was ~1 in 1,650 requests** (26 in ~43,000). Each 503 stops that
  day's run, as decided. Two re-asks of the short days finished the 122 days, and the second hit no
  refusal. A partition-scoped schedule re-asks only recent days, so a backfill's short days are
  re-asked by hand, read off each day's newest `raw_sec_form4` counters.

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

(The day's main subject is in [reading-reports.md](reading-reports.md#shenzhen-korea-and-india-and-the-edges-segment-code-leaves-2026-11-16-to-11-20).)

- **AN API KEY IN A QUERY STRING IS IN THE ACCESS LOG.** DART's `?crtfc_key=` was printed by
  http-cache's default log format on every request since 2026-09-05 (781 lines in 48 hours); the
  `/dart/` location now logs a redacted copy of the URI. Rotating the key is the user's call.

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **A PROVIDER'S EXCEPTION CAN QUOTE THE URL IT ASKED FOR, AND FRED PUTS ITS KEY IN THE URL.** The
  macro lane passes every logged error through `openbb.redacted()`. A test asserting a secret never
  reaches the logs must read `instance.all_logs(run_id)`: a run result's events hold no log lines,
  so the first version passed with the redaction deleted.
- **OECD'S NEWEST MONTH CAN COME AND GO.** `us-unemployment` 2026-10-01 was absent from OECD's
  answer in the afternoon and present again by 22:00. The macro lane retracts within each answer's
  window, so that point now disappears on a day OECD omits it. The edge kept a point for ever once
  it had seen it.

## Phase 6b's contract, and two more ways a cover misdates a report (2026-11-25)


muffin-deployment#541 and #542 (deployed 11:33), muffin-ingest#200 (rolled 10:47), #201 (21:35)
and #202 (22:38), muffin-deployment#543, #544 and #545.

- **A FALLING ANSWER RATE THROUGH A ROTATION CAN BE THE POPULATION, NOT THE PROVIDER.** Over the
  company rotation's first four days, the share of companies answered fell from 80% (11-22) to 27%
  (11-25) for news, and from 68% to 13% for Yahoo earnings dates. That reads like throttling. But
  the 11-24 and 11-25 slices walk the grid's tail (positions 9,026-13,125 of 14,348): 3-11% US, and
  newly promoted. The stored answers for those companies show the same shares (news 21%, calendar
  12-15%). A throttle would have shown as refusals, and there were 2-3 a day. **Compare an answer
  rate with the same population's stored shares before calling it a decline.**
- **A SERIES THAT NEVER ANSWERS IS NOT NECESSARILY A RETIRED ID: READ THE CATALOGUE ROW.** I
  wrote "the retired FRED id" about `jp-cpi` for four days. The row asks OECD's `economy/cpi`, and
  OECD's Japan series ends at 2021-06 while other countries are current. BIS's `WS_LONG_CPI` fills
  it (muffin-ingest#202, muffin-deployment#545): keyless, monthly, equal to OECD's change for
  Germany, Korea and the US to six decimals, in percent. **BIS states an absence as a 404 carrying
  SDMX error code 100**, for an unknown country, an unknown unit and a window past the newest month
  alike.

## Europe's segment note (2026-11-28)

(The day's main subject is in [reading-reports.md](reading-reports.md#europes-segment-note-2026-11-28).)

- **filings.xbrl.org at 8 s a request held for the whole drain**: 575 lists and 2,456 reports with
  no 429. Its xBRL-JSON compresses ~16× as zstd Parquet (9.1 GB held as 579 MB).

## Banks' total income, and two queues that stopped by design (2026-12-04)

(The day's main subject is in [dagster.md](dagster.md#banks-total-income-and-two-queues-that-stopped-by-design-2026-12-04).)

- **A DOCUMENT THE SOURCE HAS LOST IS A PERMANENT HEAD-OF-LINE BLOCK IF A 5xx STOPS THE RUN.**
  CNINFO's static host answers two 2002-03 PDFs with its own 504 after ~31 s, on every visit, and
  the lane stops its run on any 5xx (correct for an incident). The floor reached the same PDF daily
  and left 59 reports behind it unasked. Before concluding the proxy failed, ask the origin directly
  from the node; here the origin itself said 504.

## US earnings after Nasdaq (2026-12-22)

(The day's main subject is in [dagster.md](dagster.md#us-earnings-after-nasdaq-2026-12-22).)

- **CHECK THE NEWEST ROW BEFORE CALLING A SOURCE CURRENT.** I put "load Yahoo's per-ticker earnings
  history and keep it fresh" to the user before reading its newest row. `v1/finance/visualization`
  stops at 2025-04..06 for every company checked (30), while reaching back to 1993. The decision had
  to be re-asked, with the measurement: it is now a one-time load under its own source,
  `yfinance-history`, ranked last. This is "measure what an option depends on before putting it to
  the user" (2026-10-10) again.
- **ALPHA VANTAGE'S `EARNINGS_CALENDAR` ANSWERS ANY KEY.** An invalid key and `demo` return a
  byte-identical 101 KB body, so a 200 there proves nothing about the key. The key is still redacted
  (`apikey=` in the access-log map), because the next endpoint may care.

## China's brokers and older forms, Japan's US GAAP notes, and what two gates found (2026-12-23)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-brokers-and-older-forms-japans-us-gaap-notes-and-what-two-gates-found-2026-12-23).)

- **SAUDI EXCHANGE REFUSES NON-BROWSER CLIENTS** (Akamai 403 from this machine and the node, on its
  XBRL renderings and its PDFs alike). Getting past that is the user's decision, as Nasdaq's was.
- **filings.xbrl.org's filtered count times out for a large country; ask per LEI**, as the lane does.
  At 8 s pacing 42 of 96 requests ended in SSL resets; at 20 s none did.

## Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)

(The day's main subject is in [dagster.md](dagster.md#tickers-slots-premiums-and-a-site-whose-terms-nobody-had-read-2026-12-25).)

- **READ A SITE'S TERMS BEFORE MEASURING IT, AND PUT THEM IN THE OPTION.** I recommended Australia as "no key, back
  to 1998" and the user chose it. Every ASX document opens behind a page that allows private use only and
  names collecting and redistributing as commercial. HKEX's terms forbid scripted access and databases,
  and 5,946 reports were already downloaded. "It answers without a key" says nothing about permission.
  Pressing "Agree" is the user's to do.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **WIKIDATA REFUSES A SECOND LARGE QUESTION ASKED STRAIGHT AFTER THE FIRST** (504, 502, then 429). Ten minutes apart
  they all answer.

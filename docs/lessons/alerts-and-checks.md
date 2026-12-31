# Alerts, dashboards, checks and queues

Read this before working on: Grafana, `market-verify`, an asset check, a backlog or its negative cache.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)


The stock universe comes from **fund holdings**, not a screener: the tracked ETFs file SEC N-PORT
quarterly, which is public, keyless, and carries name/LEI/CUSIP/ISIN/country/weight per holding.
`market.tracked_fund` is the control surface (adding an ETF is a row in Studio, never a migration),
`market.ingest_run` is the log. **38 of 39 funds → 9,786 securities / 16,424 holdings in ~25 s**,
against the 35 hand-authored tickers it replaces.

Things here that are easy to get wrong, all measured 2026-08-10:

- **A TTL expresses "the answer is still good" — which is false for an INCREMENTAL resource.**
  `security-tickers` deliberately does a slice per run, so the 7-day reference TTL meant one run
  resolved a page and the next week of runs were told the data was fresh; the backlog could never
  drain. Size a TTL by the resource's own behaviour, not by how often the underlying data changes.
- **A `.limit(n)` above `PGRST_DB_MAX_ROWS` is not an error, just a shorter answer.** The stack sets
  it to 1000, so a request for 4,000 silently got 1,000. Page explicitly when you need more.
  **Third instance, 2026-08-14: a `market-verify` guard asked for `limit=5000`, got exactly 1000,
  and would have reported "1000" for ever however bad things got — as a measurement.** Count with
  `Prefer: count=exact` + `Range: 0-0` and read `content-range`, which returns the true total
  without fetching rows and works through an `!inner` embed. **Never size a guard by measuring a
  page whose end you cannot see.**
- **A TTL'd resource cannot be a hook for anything else.** Classification lived inside the
  fund-holdings handler, which correctly self-skipped on its 7-day TTL — so production had
  holdings, no sectors, and no way to ask for them short of waiting a week. Anything an operator
  might need on demand gets its own resource.
- **Every backlog resource needs a NEGATIVE cache, and a failure must not look like an empty
  backlog.** `pending_profile` asked "has a ticker, has no sector", so securities yfinance cannot
  answer for were re-asked forever: run after run of `classified: 0, unmapped: 0, remaining: 1000`,
  indistinguishable from a provider outage because the fetch error was swallowed by
  `.catch(() => [])`. A throw and an empty answer are different facts. (Same defect as
  `figi_missing_at`, reintroduced two days later in a new resource — check for it whenever adding
  one.)
- **A backlog view defined as "wants X and does not have X" re-asks FOREVER for the things that
  can never have X**, and they crowd out the ones that would resolve. Four columns exist for this
  (`figi_missing_at`, `profile_missing_at`, `local_symbol_missing_at`, `performance_missing_at`)
  because it was rediscovered four times. Every new backlog resource needs one.
- **…and a CORRECTED SYMBOL must clear every symbol-keyed one, which is now enforced rather than
  remembered.** Those flags record "we asked and got nothing" — but we asked under the wrong name,
  so leaving them set fixes the spelling and still excludes the security for 30 days.
  `security-yahoo-symbols` knew this and cleared a hand-written list of five columns;
  `prices_missing_at` arrived later (migration 42) and never joined it, locking **4,801 of 12,348
  equities** out of `pending_prices` with no error and `ok: true` throughout. Fifth instance. The
  list now lives in `market.clear_symbol_caches` next to the columns, `market.symbol_cache_
  classification` says which of the nine a new symbol invalidates and why, and
  `tests/negative-caches-are-classified.sql` fails CI on a `%_missing_at` column nobody classified.
  Do **not** "clear everything matching `%_missing_at`": `figi_missing_at` and
  `local_symbol_missing_at` are keyed on the ISIN, so a new symbol says nothing about them and
  clearing them re-asks a rate-limited provider for an answer already held.
- **An EMPTY answer counted as a FAILURE will kill a backlog the moment its answerable work is
  done.** `security-fundamentals` and `security-industries` both died this way: an empty batch
  incremented `batchesFailed` instead of negative-caching, so those securities came back every run
  until the guard failed the resource on them. It looks exactly like the provider breaking at the
  moment the good work finished. Fourth instance of throw-vs-empty in this file — and it cost five
  wrong theories, because `catch (_e)` gave one message to a timeout, a refused connection, a bad
  URL and an empty answer alike. Every backlog catch needs `lastError`.
- **THE FIX FOR THAT HAS ITS OWN VERSION OF IT: `written > 0` KILLS A BACKLOG THE SAME WAY.** The
  gate added to stop a throttled 200-with-no-rows marking a whole page — proof the endpoint produced
  something for SOMEONE in the run — is correct and, once every security left is one the provider
  does not carry, can never fire. `security-prices` reached exactly that state: measured 2026-08-14,
  `written: 0, emptySeries: 300, batchesFailed: 0, remaining: 393`, identical run after run, 301
  never priced at all. Confirmed rather than assumed — `security-refresh` at `ICT.PS` and `FAB.AE`
  returns `returns: 0, "not covered"`, the Philippines and the UAE being outside keyless yfinance.
  Nothing is wrongly marked and no data is wrong; it is pure waste against a rate-limited provider,
  eight times a day, forever. **A run-wide tally can only ever be a floor on the provider's health,
  never evidence about a symbol** — so marking takes per-symbol ISOLATION (as
  `security-performance` now does), bounded by the deadline so a throttled run marks nothing. And
  **isolation must KEEP what it recovers**: a batch is often empty because ONE member is bad, and
  discarding the others' bars turns the fix into a slower version of the bug.
- **…and `security-profiles` still had it, which is why the shape is now checked against the
  SOURCE.** Those two were fixed and this third call site was not: `if (providerFailed ||
  rows.length === 0)`, behind a comment calling the two "indistinguishable". They never are —
  `providerFailed` is the flag that distinguishes them, and OpenBB answers 204 when a provider
  genuinely has nothing. Measured 2026-08-13: `pending_profile` fell 2,665 → 2,437 and FROZE, while
  `security-industries`, `security-statements` and `security-fundamentals` — same `equity/profile`
  endpoint, same hour — all reported ok. I spent the afternoon treating it as a rate limit;
  `refresh_log` had already ruled that out. `logic-check.ts` now fails on any branch ORing a failure
  flag with an empty result, because a behavioural test cannot reach a decision inlined in a
  200-line handler and it is the SHAPE that keeps recurring.
- **A backlog's exit condition must be an ANTI-JOIN OVER THE ENTITY, not a `where … is null` over
  rows.** `pending_industry` asked "has a level-1 sector, has no level-2 industry" and expressed the
  second half as an unrestricted `left join security_taxonomy` plus a level-2-restricted
  `left join taxonomy_node` and `where ind_n.node_id is null`. The security's own level-1 rows join
  the second table as NULL and survive the filter, so **a `where` filters rows, not securities** and
  one qualifying row cannot suppress another. Every security with a sector was queued forever.
  Measured 2026-08-11: AMZN classified at 21:41:39 and still returned by the backlog in the same
  minute; 7,911 rows before a run and 7,911 after one reporting `classified: 282`; **345** securities
  with an industry against 8,412 with a sector — the resource re-fetched the same top-300 by weight
  on every run since migration 23 and never reached row 301. `security.market_cap` was frozen at
  **386 of 10,060** because the cap rides along on the same `equity/profile` response. Nothing
  errored; it reported success and progress forever. The signature to recognise is a predicate on a
  **SECOND** table reached through an unrestricted first join — every backlog view that drains
  (`pending_profile`, `pending_fundamentals`, `pending_local_symbol`, `pending_performance`)
  null-checks the FIRST left-joined table. Guarded offline by
  `stack/supabase/tests/backlogs-are-satisfiable.sql` (quality.yml) and in production by
  `market-verify.yml` check 7b.
- **A REQUEST THAT FAILED AND A REQUEST THAT ANSWERED NOTHING ARE DIFFERENT FACTS — at EVERY branch
  that acts on an empty result, not just the first one.** This shape appeared FOUR times on
  2026-08-12 alone: `fetchWithIsolation` missing `security-performance`'s outage rule (1,369
  securities wrongly negative-cached); `security-yahoo-symbols` shipping unreachable because a
  resource must be registered in two places; the currency lookup learned in `ingest.ts` and not in
  the fundamentals path; and finally the isolation fix itself, which correctly judged a failed batch
  an outage and returned no dead symbols — and then let the empty-answer branch one level down
  negative-cache all 600 anyway (`written: 0, missing: 600`). Each fix was correct and none
  generalised. **When you fix one of these, grep for the other call sites before shipping.**
- **SIX call sites, four spellings — find them all before fixing any.** The empty-result test was
  written as `rows.length === 0`, `priceRows.length === 0`, `fetched` empty and
  `anyAnswer || failed === 0`; fixing the ones that matched a single grep certified the rest as
  safe. Three consecutive PRs each fixed a subset because each grep found only its own spelling.
- **A 200 FROM `market-refresh` IS NOT PROOF THE WORK HAPPENED.** `begin_refresh` answers
  `{ skipped: true, reason: 'fresh or in flight' }` when the TTL has not elapsed or another
  invocation holds the lock, and `promote-listing` answers `{ promoted: false }` when it resolves a
  FIGI it cannot build a security from. Both are 200s with no `error`, so a caller checking only for
  a thrown error reports success. Tolerable for a background warm-up; **wrong for an action a person
  took and is watching** — which is why `triggerRefresh` returns the body and the Track button
  requires `promoted === true`. Related: every early return AFTER `begin_refresh` must call
  `finish_refresh`, or a malformed request costs the resource a two-minute outage on top of its own
  400 (measured — a `promote-listing` call with no `figi` refused the next valid call 45s later).
- **A RESOURCE THAT IS NEVER INVOKED CANNOT FAIL, AND AN UNREAD VIEW CANNOT BE WRONG.** Two
  absences found 2026-08-14, both invisible to every count in the system. `exchange-listings` — the
  ONLY resource that grows the universe beyond what the tracked funds hold — was written, deployed,
  reachable and **absent from the cron**, so it ran when a human remembered: 16 venues had never
  been enumerated (Australia, Japan, China, Indonesia). The guard asked "does everything the cron
  calls exist?", which cannot see the reverse; the new one checks that every backlog resource is
  actually SCHEDULED, with on-demand ones named explicitly. It immediately caught a second defect in
  the cron PARSER — the list's last entry ends with `)` not `\`, so `derive-classifications` had
  never been verified. Separately, `untracked_listing` excluded only on a `figi` identifier that
  **547 of 27,628 securities have**, so it called 9,976 tracked companies untracked — Samsung
  Electronics included — and nothing noticed for weeks because nothing read it. **When a feature
  finally reads a view, re-measure what the view claims.**
- **A NEW COLUMN FILLED BY AN EXISTING RESOURCE NEEDS ITS BACKLOG WIDENED IN THE SAME CHANGE, OR IT
  IS INERT.** Migration 56 added `provider_country_iso2`, the resource wrote it correctly, the
  typecheck passed, three migration passes passed — and production sat at **0 rows populated**.
  `security-profiles` fills it and is driven by `pending_profile`, which asks for securities with no
  SECTOR; that backlog was drained, so the resource answered `every security has a sector` and
  returned success having fetched nothing. True, and useless. **Nothing could report this — the
  resource was succeeding.** Found by measuring the column after the deploy. The counterpart trap is
  over-correcting: re-queueing all 11,395 securities to collect one field would have spent eighteen
  runs of the rate limit to change nothing for securities already on a country page, and starved
  `security-statements`. Scope a backlog to the population the field actually serves — here 384.
- **A TALLY IS NOT EVIDENCE ABOUT A SYMBOL, AND A NEGATIVE CACHE FREEZES THE DATA IT EXCLUDES.**
  Two defects, one cause, both measured 2026-08-14 and both invisible in every count.
  `security-performance` marked every symbol absent from a batched response, gated on
  `fetched.length > 0` — "if any of the 40 answered, blame the rest". yfinance defeats that by
  throttling **progressively**: it omits symbols from a 200 rather than erroring, so nothing throws
  and `fetchWithIsolation` — which only engages on a throw — never runs. **2,548 of 3,045
  securities carried `performance_missing_at` while `security-prices` was writing them daily bars
  off THE SAME endpoint**; MediaTek, Tapestry, Ferguson, Royalty Pharma, ACS. 2,297 in one pass.
  The second half is the one to remember: **marking excluded them from the backlog, and the
  retraction that deletes periods a run stops producing only runs for symbols a run ANSWERS** — so
  REA.AX, 1803.T and MRP.JO kept serving `1d/1w/1m = 0.00%` written four days earlier while their
  prices moved daily. The guard that stopped PRODUCING a number could never REMOVE it. Marking now
  requires the symbol to be asked ALONE, and marking retracts.
- **A MARK CONTRADICTED BY OUR OWN BARS IS NOT NECESSARILY A WRONG MARK, AND I SPENT AN AFTERNOON
  ASSUMING IT WAS.** `data_defect.contradicted_negative_cache` reported 10-12 for two days and
  every one was INNOCENT. I diagnosed it as yfinance throttling PROGRESSIVELY — some symbols
  answered, so the control probe gated on `isolatedAnswered === 0` never fired — shipped that fix,
  and **it did not work**: a forced run re-marked the same ten Thai securities and the counter went
  0 → 10. Only then did I drive the real code against a captured payload. `SCCC-R.BK` returns 272
  bars and **ONE distinct close** (146.5 for 400 days), `loadEquityReturns` produces ZERO rows, and
  the mark is honest — migration 055's money-market case exactly. Our own `security_price` for the
  same security holds bars that MOVE, written when the provider still served them. **Two correct
  records that disagree, because the guard reads STORED bars while the mark records a FRESH
  fetch.** No threshold reconciles that: excluding the newest bar left all ten firing, and
  excluding two sessions disabled the check outright (its own moving fixture caught that). It is a
  GAUGE now, recorded and not asserted. The lesson is the order: I theorised, fixed, and shipped
  before reproducing — and the reproduction took one captured payload and ten minutes.
- **A PROVIDER STATES "THIS SYMBOL HAS NO DATA" IN MORE THAN ONE WORDING, AND CLASSIFYING ONLY THE
  TIDY ONE STALLS A BACKLOG FOR EVER.** `security-dividends` returned `ok: false, failed: 60,
  written: 0` on every run from 2026-09-05, against a backlog of 9,221 — and it is NOT batched, so
  all 60 were failing individually and the same 60 returned every run. openbb's yfinance adapter
  says `No dividend data found for TSLA` for a US non-payer (classified) and
  `'NoneType' object has no attribute 'empty'` for a venue it does not cover (NOT classified) —
  the adapter dereferencing a frame it never received, which reads like a bug in our code and is a
  statement about the SYMBOL. The head of the weight-ordered backlog was ICT.PS, FAB.AE, BDO.PS,
  WARBABAN.KW, ANDINAB.SN — the Philippines, the UAE, Kuwait, Chile, all already recorded here as
  outside keyless yfinance. Measured before fixing: AAPL and KO return full dividend histories in
  the same seconds those five fail, so the provider is healthy and the symbols are not. The
  vocabulary now lives in `noDataForSymbol` beside `throttled`, with a guard asserting the two
  **share no vocabulary** — marking a throttled symbol absent is the 1,369-security incident. And
  **no run-level tally is stacked on the per-symbol evidence**: each call is already isolated to
  one symbol, so gating on `anyAnswer` would reproduce the `security-profile-detail` stall where,
  once the answerable head drains, the tally can never become true.
- **AND FIXING ONE CAN BREAK ANOTHER: CHECK THE SPELLING BEFORE RECORDING AN ABSENCE.** Teaching
  `security-statements` that a SEC 404 is an absence was correct AND would have negative-cached
  Berkshire for 30 days, because the resource asks with `security_identifier.ticker` — OpenFIGI's
  `BRK/B`, which SEC has never used. Measured: `symbol=BRK/B` returns *Could not find CIK*,
  `symbol=BRK-B` returns full statements, and a CIK is refused outright. Two individually correct
  changes that together record our typo as the company's absence, on the security whose SEC data
  had been restored that same morning. Caught by re-reading the fix before it deployed, not by a
  failure. **The order is: rule out the name, then record the absence** — this file already says a
  wrong name is not a missing security, and that rule has to run FIRST.
- **A BURST IS A PROVIDER EVENT — compare a rate against its own steady state.** The same incident
  hit `statements_missing_at`, where no contradiction is available (a security with no statements
  has none, so holding the data cannot disprove the mark). The RATE settles it: 518 + 725 + 1,032
  marks in three single hours against **~15/hour** either side. Re-driving ISRG, EXC and MLM
  returned 12 rows of statements each. Over-clearing such a window is the cheap direction — an
  honest mark is re-set on the next run, a false one costs 30 days.
- **MARKET CAP IS THE WRONG LENS ON THIS UNIVERSE, and the mega-cap canary has three blind spots.**
  It read `statements_missing_at = 0 of 213` on the morning 85 of the 221 securities that are a
  ≥1.5% sector-fund holding were marked. `country_iso2 = 'US' and market_cap > 50e9` cannot see:
  securities with **no market cap at all** (ISRG had none; 34% of the universe still does not),
  securities **below $50bn** (EXC $46bn, MLM $33bn, ESS $19bn), and **every non-US security**
  (Chubb is Swiss). It is US-only because `market_cap` is denominated in each security's own
  currency, and that constraint is real. **Fund WEIGHT has neither problem** — a percentage is free
  of currency, cap and country — so `check_significant_holdings.py` checks by weight instead. Keep
  both; they fail on different things.
- **`market-verify.yml` asserts shape, not exceptions**, because every one of the above returned
  HTTP 200. Both guard types were proven by injecting the failure (one all-zero CUSIP → exit 1;
  deleting 6,000 securities → three floors breached). Keep it that way: a guard that cannot fail
  reads as protection without being it.
- **A GUARD'S FIRST PRODUCTION READ IS PART OF WRITING IT, AND MINE FOUND TWO FALSE POSITIVES IN
  ITSELF.** `market.data_defect` shipped green in CI and immediately reported two non-zero asserted
  invariants that would have failed market-verify on correct data. (1) **A flat price does not
  contradict a `performance_missing_at` mark** — migration 055's own header had predicted the exact
  rule I wrote, warning that a money-market line "has a bar every day and a single distinct close
  forever, so it legitimately yields no return, earns its mark honestly"; **15 of 29** flagged
  securities were that shape. Holding BARS is not evidence, holding bars that MOVE is. (2) **A
  country whose securities carry tickers is not silently dropped** — the fetch key is
  `coalesce(provider_symbol, ticker)`, and testing only `security_provider_symbol` flagged Bermuda,
  whose 56 equities all have tickers. **The first fix was worse than the bug**: rewriting it as
  "20+ individually unaddressable securities" flagged US, CN and FR, because 334 equities lack both
  keys as ordinary residue — the SHAPE ("not ONE security in the country is addressable") was the
  part that was right. Read the offending ROWS before believing a count, and assert a guard stays
  SILENT on the innocent shape, not only that it fires on the defect.
- **`remaining` MUST MEAN THE SAME THING IN EVERY RESOURCE, AND PAGE-SCOPED IS THE WRONG ONE.**
  `security-statements` reported `remaining: 0` on a run that had asked 20 of **8,633** — correct
  as "what is left of this page", indistinguishable from a drained backlog, and a different unit
  from `security-industries`' `remaining`, so comparing two runs was misleading by construction.
  Now counted with `Prefer: count=exact` + `head: true` (never a page — a limit above
  `PGRST_DB_MAX_ROWS` silently returns 1,000), with the page-scoped number kept as `unanswered`.
  The existing units guard was **extended, not weakened**: the exemption matches only
  `backlogSize(market, 'pending_*')`, and both a different helper and a bare page size still fail it.
- **A `LIMIT` WITHOUT AN ANTI-JOIN IS NOT A PAGE — I SHIPPED THIS FILE'S OWN HEADLINE BUG.**
  `derive_security_metrics(p_limit)` selected `order by security_id, period_ending desc limit N`,
  which is the SAME first N rows on every call. Two production invocations returned byte-identical
  results (`written: 7386, remaining: 104925`), i.e. thousands of rows of "progress" and the same
  work for ever — exactly what `pending_industry` did for months. **The tell is a `written` that
  looks like throughput and never moves**, and the fix is that a page's source set must be an
  anti-join over what is already done, not an ordering. Note the ordering was the part that LOOKED
  deliberate. Unlimited was no better: 105,927 statements exceeded the statement timeout on the role
  PostgREST uses, so it correctly reported `ok: false` and did nothing. Guarded by
  `tests/a-page-must-advance.sql`, whose fixture uses three securities and a page of ONE so a
  non-advancing select is arithmetically unable to finish.
- **A GUARD ANCHORED ON "THE FIRST MATCH IN THE FILE" IS ANCHORED ON NOTHING.** logic-check's sweep
  deadline guard matched the first `while (Date.now()...)` in `index.ts` — the sweep's only by
  accident of ordering. Adding a paged loop to an earlier resource made it read the wrong loop and
  fail for a reason unrelated to what it tests. Slice to the owning handler
  (`index.slice(index.indexOf('resource === X_RESOURCE'))`) first, the way the per-resource guards
  do. Its own comment already warned about this one level down, which is the point: the fix for
  "the pattern matched somewhere else" is not a better pattern.
- **A WEIGHT-ORDERED BACKLOG STALLS ON ITS OWN HEAD IF A BATCH IS NOT ISOLATED — fourth instance.**
  `security-share-stats` reported `stats: 0, estimates: 0, remaining: 11136` on eight consecutive
  runs. One symbol: `openbb 400 on /equity/estimates/consensus?symbol=HUMANSFT.KW,ROST,…` took all
  40 with it, and because the backlog orders by fund weight the SAME poisoned head returned every
  run. "One dead symbol kills a batched provider call" was already recorded three times
  (`group-performance`, `security-profiles`, `security-industries`) and `fetchWithIsolation` exists
  for exactly this — I wrote a new batched resource without it. **Any new batched resource uses
  `fetchWithIsolation`, and a symbol the provider rejects ALONE gets marked so the head can advance.**
- **A DEFECT THAT IS SYSTEMATIC MUST BE MEASURED SYSTEMATICALLY — a per-company ratio cried wolf
  three times.** `check_quarter_is_a_quarter` failed market-verify with 13 "contaminated" figures
  and NONE was contaminated: Teads Holding 2021 filed +10.7m, +15.2m and **-53.9m** against a +11.0m
  year, so both positive quarters exceed the annual NET and nothing is wrong. The check's own
  `value=gt.0` filter made it worse — dropping the loss quarter before comparing manufactures the
  exact signature of YTD stacking. Three repairs each failed: largest-annual (13 innocent), summing
  the year's quarters (**compared ZERO years — a SEC filer has THREE quarterly filings, not four**,
  since the 10-K covers Q4), and a materiality gate (46 innocent). The fix is that **YTD stacking is
  an INGEST defect, so it happens to everyone at once**: within a year the values become `a, a+b,
  a+b+c`, making the last quarter ~3x the first across company after company, while discrete
  quarters give a MEDIAN near 1. A volatile company moves its own ratio and cannot move a median.
  Live: 0.98 across 261 fiscal years.
- **A TABLE THAT ONLY GROWS LOOKS EXACTLY LIKE A HEALTHY ONE.** Every other market-verify check
  asserts data EXISTS; none can see a retention rule that stopped running. `earnings_calendar` and
  `security_news` both prune at 90 days from TypeScript inside their resource, so a failing resource
  or an edited cutoff turns a bounded table unbounded in silence. `check_retention_is_enforced`
  watches them at 120 days — deliberately looser, because a few days over means the cron is late
  (which `check_resource_health` reports better) and a month over means the delete is not happening.
  Verified in production first: a row seeded 200 days back was pruned on the next run and a 30-day
  row survived.
- **A 400 THAT NAMES THE ABSENCE IS AN ANSWER — read the message, not the status.**
  `No Form 4 data was returned for BBVXF` arrives as HTTP 400; BBVXF is a thin OTC
  foreign-ordinary line whose company is not a US registrant, so there is no Form 4 and never will
  be. Counting it as a failure left the cursor unadvanced and brought the same securities back every
  run — 8 of 30 on the run that surfaced it. The TRANSPORT branch is deliberately kept separate: a
  deploy restarted openbb-api and every call returned `client error (Connect): tcp connection
  refused` for about a minute, and advancing on that would make a thirty-second restart cost a week
  of staleness. Three outcomes, not two: answered with data, answered with nothing, and did not
  answer.
- **A CURRENCY WITH NO HISTORY MUST NOT BE RE-ASKED — fifth instance of the negative-cache rule.**
  Yahoo carries exactly ONE bar for `GELUSD=X`, so the FX history backfill SUCCEEDS, writes a single
  recent row, and "has a rate older than 90 days" stays false: the lari was re-fetched eight times a
  day for ever. Nothing errored and no count showed it — the tell was the same currency appearing in
  `historyFor` on consecutive runs. `market.currency.history_missing_at`, 30 days not never, because
  a pair not quoted today may be quoted next quarter. Report "the provider has none" separately from
  "we could not fetch": only the second suggests something is broken.
- **A BACKLOG PROBE MUST NOT BE A PAGE — I shipped this file's own headline bug again, one day
  later.** The FX history backlog asked "which currencies have a row older than 90 days" by
  SELECTING those rows; `PGRST_DB_MAX_ROWS` caps that at 1,000 and the backfill writes ~520 rows per
  currency, so after two currencies the probe could not see past its own page and re-fetched the
  same four for ever. Three consecutive production runs returned an identical `historyFor` with no
  failures, which reads as throughput. Every other backlog here is a VIEW for exactly this reason.
  A count (`Prefer: count=exact` + `Range: 0-0`) would also have been sound but needs one request
  per entity; the anti-join is one request total.
- **ADDING A FACET TO A VIEW IS HALF THE JOB — THE PANELS THAT ENUMERATE FACETS CLAIM TO BE
  EXHAUSTIVE.** Migration 160 added four and left `Every facet for this scope`, `Independent
  facets`, `Country × facet` and `Sector × facet` showing 19 of 23. A panel titled "every facet"
  showing nineteen is read as complete, which is worse than not adding them. **And adding them
  naively is also wrong**: the four are SEC-only, so `with_segments / securities` for a country
  measures how many of its companies file with SEC rather than how well covered they are — 75.0%
  against `sec_filers` and 22.5% against `securities`, measured. The denominator therefore has to
  be a COLUMN in every dimension, not just a dimension of its own. The FUNNEL is the one place they
  correctly do not appear: it shows stages that GATE one another, and no CIK is an absence rather
  than a blocked stage.
- **A GUARD THAT ENFORCES UNITS IS BLIND TO SCOPE, AND PAGE ARITHMETIC PASSES IT.** Nine resources
  computed `remaining` as `wanted.length` minus what the page covered — perfectly good SECURITY
  counts, so `logic-check`'s per-resource identifier whitelist was satisfied — and the number reads
  ~0 after any successful run however deep the queue is. Measured 2026-09-01: `security-prices`
  reported `remaining: 0` against a `pending_prices` of **9,013**, `security-corporate-actions` 60
  against **2,533**. The other seven agreed ONLY because their backlogs happened to be drained, so
  the defect was invisible until one of them had real work. CLAUDE.md had carried the rule since
  `security-statements` was fixed and it was never propagated. Each now reports
  `backlogSize(market, 'pending_x')` with the page figure kept as `unanswered`, and the new guard
  asks a structural question instead of an arithmetic one — **a resource that READS a `pending_*`
  view must report THAT view's size** — so a cursor-driven resource is untouched and there is no
  exemption list to rot.
- **A RESOURCE THAT DIES ON EVERY RUN LOOKS PERPETUALLY JUST-STARTED.** `check_resource_health.py`
  read `refresh_log`, which holds ONE ROW PER RESOURCE, overwritten every run, and flagged a null
  `finished_at` only once `started_at` was an hour old. A five-minute cron restarts it every five
  minutes, so `started_at` is always fresh and the check reported "every resource has succeeded"
  throughout a two-day outage. `refresh_log` can only ever catch a worker that died and was NEVER
  RETRIED. The question belongs to `refresh_run`, via `market.resource_health.last_worked`.
- **A GATE THAT GOES RED FOR A DAY AFTER EVERY DEPLOY IS A GATE NOBODY READS — and the fix is a
  BETTER DISCRIMINATOR, not a looser threshold.** `check_spine_refresh_succeeds` failed if ANY of
  the last 12 `facets-refresh` runs carried a `segment_spine_error`, while its own comment on
  `SAMPLE` said "enough rows to see a run of failures rather than a single blip" — a different rule
  from the one it implemented. Measured 2026-09-06: 1 of 24 runs in a day, at 2026-09-05 22:14, in
  the gap between a **failed** deploy that ended 22:06 and the successful one that restored the
  spine at 22:39. **A mid-chain migration failure is not atomic**, so a failed deploy leaves a
  dropped matview until the next pass, and the very next refresh corrected it. The check is now
  "failing NOW, or twice in the window", which still catches a spine that stops refreshing (the
  newest run fails), an intermittent one (two failures), a stale one (age) and no runs at all —
  only the already-corrected blip is downgraded, and it is REPORTED as a notice rather than
  swallowed. This matters here more than the individual check: market-verify had already sat red
  for six days on an assertion this file had reclassified as a GAUGE, and a four-day
  `derive-classifications` outage went unseen behind it. **The cost of a red gate is never the
  ignored check; it is the next true positive.** Guarded by a `--self-test` over six synthetic
  histories, wired into `quality.yml` so it needs no database — and it caught a defect in ITSELF on
  its first run, because `main()`'s new BASE/SRV guard made the two passing cases fail for a reason
  unrelated to the rule.
- **A SKIP IS RECORDED AS A SUCCESS, AND INVESTIGATING AN ALERT MUST NOT BE ABLE TO CLEAR IT.**
  `{"skipped": true, "reason": "fresh or in flight"}` is a 200 and is stored `ok = true` — correctly,
  the invocation succeeded. But a killed worker holds the in-flight lock ~2 minutes, so poking a
  dead resource returns a skip, and the stalled-resource alert asked `max(finished_at) filter (where
  ok)`. Measured 2026-09-01: the alert was correctly firing on a `last_ok` of 08-30, and three
  diagnostic calls — all skips — moved `last_ok` to the current minute. `refresh_run.skipped` has
  existed since migration 127 and **nothing read it**; I first wrote a migration to ADD the column
  and `add column if not exists` silently did nothing, which my own behaviour test caught.
- **`draining_by_marking` IS A SHAPE, NOT A VERDICT — CHECK THE MARKS BEFORE BELIEVING IT.**
  `pending_wikidata` reported it at 678 negative-caches a day against 1,158 of drain, i.e. 59% of
  its progress. Measured by asking Wikidata directly for six marked ISINs: **zero rows** — it holds
  no `P946` statement for any of them, so every mark was earned. Wikidata's ISIN coverage is simply
  thin for Korean, Indian, Philippine, Peruvian and Thai names. The signal is doing its job; only a
  probe of the offending rows can say whether the marks are honest.
- **A COMPLETENESS LABEL THAT OVER-CLAIMS IS WORSE THAN A MISSING ONE.** `complete %` read as "we
  have everything about this" and meant "holds the nine facets in `required_facet`" — a country
  could read **100%** while not one of its companies had a business line. The gate was right and
  only the LABEL was wrong, so it keeps its meaning as `core %` and a second number carries breadth
  (`present_facets / applicable_facets` over 23 facets). Applicable EXCLUDES the four
  regulator-sourced facets where no regulator can serve the security — charging a Cayman shell for
  a segment it can never have is the ETF/`price` miscalibration that made 74 funds read 0%.
- **A PANEL THAT CANNOT RENDER IS INVISIBLE, AND NOTHING REPORTS IT.** Three defects of one family:
  `Sector × facet` selected `bucket as "sector"` AND `with_sector … as "sector"` and rendered
  **"No Data"** — Postgres permits duplicate output names, Grafana's dataframe conversion does not,
  and that panel had never worked since PR #261 created it; a panel titled *"Every facet"* showed
  19 of 23 after four were added; and those four rendered as plain numbers because the gauge
  colouring was a `byRegexp` ENUMERATING facet names. Each is config that enumerates something and
  goes stale. `check_dashboards_can_render.py` fails on all three and **parses its facet list out
  of the migration** — a hardcoded list would be the very bug it guards. It found a fourth on its
  first run. **A duplicate-alias check must run PER UNION ARM**: a `UNION ALL` repeats every alias
  once per arm and still yields one set of columns, so a whole-query count cries wolf on every
  union panel.
- **A COLUMN ADDED TO A SAMPLE TABLE IS NULL IN EVERY ROW THAT CAME BEFORE IT.** The coverage
  panels read `max(sampled_at)`, so a new column renders BLANK — no error, nothing on screen saying
  why — until the next scheduled sample, which is up to twelve hours. Measured on `sec_filers` the
  day migration 161 shipped. The deploy now takes one sample at the end, non-fatally.
- **A BACKLOG ORDERED BY A PROPERTY OF THE *ENTITY* IS DEPTH-FIRST, AND EVERY COUNTER SAYS
  HEALTHY WHILE IT IS.** `pending_segments` shipped `order by best_weight desc, accession_number`.
  Fund weight belongs to the SECURITY, so every one of a company's filings carries the same sort
  key and the accession tiebreak walks that company's entire history before the next company is
  touched. Measured 2026-08-29: **440 filings parsed, belonging to 14 securities** (69, 69, 69, 65,
  61, 57, 39, 15, 10, 9, 9, 9, 8, 5 each) out of ~3,500 SEC filers — a day spent on Amazon's 1998
  10-Q while Microsoft, Alphabet and Meta had no segment row at all. `written` read as 240-450 rows
  a run, `remaining` fell, `ok` was true every run and the reconciliation guard passed, **because
  the rows being written were correct — they were the wrong rows first.** The consequence was that
  exactly ONE concept had two companies on it, so "compare AWS to Google Cloud" was blocked on an
  ORDERING, not on a provider, a vocabulary or a schema. The fix is a per-entity `row_number()` as
  the FIRST sort key (`round`), the entity's importance second; annuals before quarterlies within a
  company, because the serving view is annual. Reproduce offline before changing it — at 245,000
  filings a page of 20 returned twenty filings of one company and now returns twenty companies, and
  the window function cost 323 → 489 ms.
- **…AND THAT FIX ONLY HELD FOR ONE PAGE, BECAUSE A `row_number()` IS COMPUTED AFTER THE `where`
  THAT SHRINKS ITS INPUT.** `round` sat in the SAME subquery as `pending_segments`' "not yet parsed
  at the current parser version" predicate. SQL applies `where` BEFORE window functions, so the
  window saw only OUTSTANDING filings — and as a company drained, its remaining ones RENUMBERED.
  Parse its round 1 and the old round 2 becomes round 1 on the very next query, putting it straight
  back at the head where `best_weight desc` hands it the page again. `round` was a moving target,
  not a position in a round-robin. Measured 2026-09-06 mid-drain at parser v20: **106 securities of
  3,967 had had any filing re-read, median 15.5 each, Procter & Gamble at 131 of its 164**, while
  3,861 companies had had none — so the parser corrections a version bump exists to deliver were
  reaching **3%** of companies, at a month per drain. Every counter read healthy again (~240
  filings/hour, thousands of rows written, `ok` true, `remaining` falling) for the same reason as
  the first time: **the rows being written were correct — they were the wrong rows first.**
  Fixed in migration 189 by computing the window over every ELIGIBLE filing and applying the work
  predicate AFTER it. The live head went from repeated filings of a few large caps to **200 distinct
  companies in the first 200 rows**. So: **anything in that `where` clause describing the STATE OF
  OUR WORK rather than the nature of the row will renumber the round.**
- **A QUEUE TEST THAT INSPECTS ONE PAGE CANNOT SEE A QUEUE THAT FAILS TO ADVANCE.**
  `a-queue-must-reach-every-company.sql` asserted that a page of three spans three companies — and
  passed throughout the above, because its fixture has NOTHING PARSED. At t=0 the renumbering has
  nothing to renumber and the broken view is genuinely breadth-first; the defect exists only ACROSS
  SUCCESSIVE PAGES. The test now drives the loop the resource runs — a page of one, three times,
  marking each filing parsed exactly as the handler does — and fails on the shipped view with
  *"covered 1 companies rather than 3 (T96 Heavy, T96 Heavy, T96 Heavy)"*. Same family as
  `a-page-must-advance.sql`, and the generalisation is: **a backlog guard must simulate the DRAIN,
  not photograph the queue.** Ask what the fixture's state is after one page, and whether any
  assertion would notice if the answer were "identical".
- **A COMPLETENESS NUMBER THAT IS STRUCTURALLY UNREACHABLE GETS IGNORED WITHIN A WEEK, AND TAKES
  THE REAL REGRESSIONS WITH IT.** Segment disclosure is SEC-only, so 8,834 of 12,350 equities can
  never have one; putting `segments` in `required_facet` would report ~71% of the universe
  permanently broken against correct data — the ETF/`price` miscalibration at four times the scale.
  The fix is a **DIMENSION, not a required facet**: `sec_filer` splits the population, so segment
  coverage is measured against companies that can have it. Measured on the fixture — SEC filers
  75%, non-filers 0%, whole universe 22.5%, that last being exactly the misleading figure the split
  exists to correct.
- **A FILED DOCUMENT IS IMMUTABLE, SO ITS BACKLOG NEEDS A CURSOR RATHER THAN A 30-DAY NEGATIVE
  CACHE.** Every other backlog here carries `%_missing_at` because a provider's "no data" may
  become data next month; a 10-Q that disclosed no segments in 2019 will still disclose none in
  2030. `security_filing.segments_parsed_at` records that we LOOKED, permanently. What DOES change
  is our own understanding, so re-reading is driven by `market.segment_parser.version` — bump it and
  every filing re-queues, with no deploy and no hand-written UPDATE.
- **A TTL AND A SCHEDULE THAT DISAGREE PRODUCE A HEALTHY-LOOKING HALF-SPEED RESOURCE — TWICE IN ONE
  DAY.** `security-segments` was given its own five-minute pg_cron job and the shared
  `BACKLOG_TTL_MINUTES` of 10, so every other firing returned
  `{"skipped": true, "reason": "fresh or in flight"}` with `ok: true` and its 30,000-filing backlog
  would have taken twice as long. Worse, `derive-classifications` has carried a **30-day** TTL and
  a **daily** cron since migration 137 — it self-skips 29 days in 30, which was tolerable for
  quarterly fund holdings and is not now that the weighted segment classification hangs off it. The
  only tell is a `written` of null on alternate runs. **Size a TTL against the schedule that calls
  it**, and shorter than the interval, because a TTL exactly equal to it is a coin flip on jitter.
- **A GUARD THAT EXITS ON ITS OWN SAMPLE SIZE ASSERTS NOTHING, AND IT FAILS SILENTLY BECAUSE THE JOB
  WAS ALREADY RED.** `check_segments_reconcile` read the whole of `security_segment_latest` against
  a 60,000-row cap and had been exiting 1 on truncation for at least a day — 105,166 flat rows on
  2026-09-04 with ~33,000 filings still queued. Two obvious fixes are wrong: a **date filter does
  not bound it**, because `segment_parser.version` re-queues every filing when bumped (measured, the
  last 7 days contained all 105,166 rows), and a **row cap manufactures the very failure it
  reports**, since a half-fetched split can never reconcile. Scope by ENTITY — the 80
  most-recently-written securities, each fetched whole — so every split stays complete.
- **A PERMANENTLY RED GATE IS ONE NOBODY READS, so a known backlog gets a TRIPWIRE and the live
  half gets zero tolerance.** Of the 729 remaining, 707 are historical and 23 are SERVED (the newest
  annual period per security and axis — the only split a reader ever sees). Both are counted, both
  tripwired, and only growth fails. Proven by lowering each.
- **AN ALERT THAT CANNOT TELL A LONG TTL FROM A DYING WORKER HIDES THE DYING ONES.** The
  stalled-resource check judged every resource against a flat 12 hours and flagged eight, of which
  `fund-holdings` (7-day TTL over quarterly filings) and `derive-classifications` (30-day) were
  behaving exactly as designed — while `security-eps-history` (170h on a short TTL) was genuinely
  stuck and invisible among them. `begin_refresh` is already handed the interval, so it now RECORDS
  it and `resource_health` exposes `ttl_hours`; a resource is late only by its own schedule. The
  alternative was a second copy of `EXTRA_TTL_MINUTES` in SQL or in the checker.
- **A LATENCY GUARD NEEDS BEST-OF-N, BECAUSE ONE READING MEASURES A MOMENT.** `stock statements`
  reported 2,166 ms on 2026-09-02 and a hard `57014` on 09-04, both immediately after a deploy, and
  both re-measured 0.34-0.65 s across five runs and three symbols. The node runs matview refreshes,
  a PostgREST reload and eight ingestion resources; contention is normal. The failure the guard
  exists for — a plan flip, a lost index, a view that grew a lateral — is slow EVERY time, so
  best-of-three still catches it and stops the guard crying wolf.
- **A CURSOR MUST ADVANCE ON A SUCCESSFUL ASK, NOT ON ROWS — the sixth version of the head-of-line
  stall.** A US small cap with no analyst coverage legitimately returns nothing; advancing only for
  symbols that answered leaves it at the head of a weight-ordered backlog for ever, which is the
  shape that has already cost `security-profile-detail`, `security-prices`, `security-dividends`,
  `security-share-stats` and `security-industries`. `fetchWithIsolation` returns a null error only
  when the provider demonstrably answered — with rows, or after isolating each symbol and proving
  the provider healthy with a control — so it is the honest gate, and a transport failure advances
  nothing because a thirty-second outage must not cost a week of staleness.

## Observability (added 2026-08-27)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#observability-added-2026-08-27).)

- **`market.refresh_log` HAS NO HISTORY BY CONSTRUCTION** — it is keyed `resource text PRIMARY KEY`,
  one row per resource, overwritten every run, because it is the mutex `begin_refresh` claims.
  Measured 2026-08-27: it held one row per resource from the 23:xx sweep, all `ok: true`, and **not
  one number about what any of them did**. `market.refresh_run` is the append-only history; do not
  "fix" `refresh_log` by adding rows to it.
- **GRAFANA READS SAMPLES, NEVER THE LIVE `pending_*` VIEWS.** Counting all 26 costs **~8,400 ms**
  (measured; `pending_prices` alone is **5,380 ms**, above the 8s statement timeout the PostgREST
  role carries), so a dashboard on a 30s refresh would run that continuously against the database
  the app reads — and a runaway query here has already stalled a deploy for 22 minutes.
  `market.backlog_sample` is written 16x/day and every panel reads it. By contrast `count(*)` over
  every market TABLE is **771 ms for all 63**, `security_price` at 10.9M rows included — the tables
  are cheap and the views are not, which is why only `sample_backlogs` needs a deadline and
  per-item isolation.
- **THE RUN RECORD IS TAKEN FROM THE RESPONSE, IN ONE WRAPPER.** `market-refresh/index.ts` has ~40
  `return json(...)` sites in 5,400 lines; recording at each one means the next resource added
  below one is silently unrecorded. `Deno.serve` wraps a named `handle()` and `recordRun` reads a
  clone of the response. It is **awaited** (bounded by `abortSignal`) rather than fire-and-forget —
  a dropped record defeats the point and the worker can be torn down under a floating promise.
  `written`/`remaining`/`failed` are **GENERATED** columns over the report jsonb, gated on
  `jsonb_typeof(...) = 'number'`: proven by mutation, without that gate `"3000"` stores silently as
  3000 and `"n/a"` **raises and aborts the whole deploy**.
- **AN ALERT CANNOT JUDGE A RESOURCE IT HAS ONLY JUST MET.** The resource-stalled rule fired on
  its first day and was a TRUE POSITIVE — three resources had failed with
  `relation "market.pending_*" does not exist` inside a deploy window, a failure previously
  INVISIBLE because `refresh_log` holds one row per resource and overwrites it on the next run. It
  then kept firing after the condition healed, because "has this succeeded in 12 hours" cannot be
  satisfied by 73 minutes of history: the rule could not tell BROKEN FOR TWELVE HOURS from
  RECORDING FOR ONE, so every fresh deployment would fire it for half a day — which is how the
  first alert anyone sees becomes one they ignore. A resource is now judged only once it has been
  RECORDED for longer than the threshold. Proven against LIVE data with the cases made to disagree:
  0 against production (was 3), 1 with a resource injected at three days old and never ok.
- **A GAUGE SAMPLED 16 TIMES A DAY IS NOT A LINE CHART.** The Pipeline and Universe panels had
  real data (4 rows, 20 rows, verified by running the panel queries) and rendered as nothing: a
  `timeseries` panel draws a LINE, and one sample is a zero-length line at the far edge of a 30-day
  window — indistinguishable from no data, and it cost a round of "why is it empty". The
  Postgres-backed panels set `showPoints: always` and default to 7d/2d. Prometheus panels are left
  alone; they scrape every 30s.
- **`written` IS NOT A DRAIN SIGNAL, AND TWO LIVE STALLS WERE FOUND BY EYE BECAUSE NOTHING
  COMPUTED A RATE.** `security-statements` returned `written: 240, remaining: 8668`
  **byte-identical on five consecutive runs** while the head of its backlog already held 15-27
  statements each; `security-eps-history` sat at 300 re-asking an exhausted quota. Both reported
  `ok: true` and both were invisible to every count. `backlog_sample` had the depth all along —
  `market.backlog_drain` now computes the DERIVATIVE (a 7-day `regr_slope`, because a two-point
  delta across an outage reports an absurd rate), and `FLAT` with a non-zero depth is an alert.
  **A growing backlog gets NULL rather than a negative ETA**: several legitimately grow, and a
  forecast for a queue moving away from empty reads as reassurance.
- **AND A DRAINING BACKLOG IS NOT NECESSARILY GOOD NEWS — the drain rate is meaningless without
  the negative cache beside it.** On 2026-08-13 `pending_industry` reached zero while ~8,300
  securities were marked permanently unanswerable, and the depth curve of that is IDENTICAL to a
  healthy drain. `backlog_drain` reports `draining_by_marking` when depth falls while the matching
  `%_missing_at` population rises at a comparable rate. The pairing is a CONTROL TABLE
  (`market.backlog_negative_cache`), not string surgery: `pending_metrics` has no negative cache
  at all, `pending_ticker` pairs with `figi_missing_at`, and this schema has been bitten three
  times keying on an identifier that merely looked regular.
- **A RULE THAT LIVES IN THE RESOURCE AND NOT IN THE VIEW MAKES A BACKLOG REPORT WORK NOBODY CAN
  DO.** `pending_local_symbol` listed 281 securities while `security-local-symbols` reported
  `no addressable securities pending` on every run — both correct, because the resource filters by
  `hasLocalExchange(country)` in TypeScript. Measured: all 281 sit in countries with no
  `market.exchange` row (Cayman 118, Bermuda 56, Luxembourg 20, Russia 16). Same-fact-in-two-places,
  which this file already records as certain to drift.
- **GRAFANA'S SQL DATABASE NAME BELONGS IN `jsonData`, AND THE WRONG PLACE STILL CONNECTS.**
  Grafana 11+ moved it there; the deprecated top-level `database:` connects perfectly — health says
  `Database Connection OK` and every panel returns rows — but the settings UI reads
  `jsonData.database` for its form field, so the field renders EMPTY and the page asks you to
  configure the database. It reads as a broken dashboard and is not one. **It is not cosmetic:**
  anyone who opens that page and presses Save writes the empty field back and takes every Postgres
  panel down — a working system one click from broken. Verified before moving it by creating a
  throwaway datasource carrying the name ONLY in jsonData: its health check reached PASSWORD
  AUTHENTICATION, which it could not have done without resolving the database first. Guarded in
  `quality.yml`, mutation-proven both ways.
- **VERIFY A DASHBOARD BY QUERYING EVERY PANEL THROUGH `/api/ds/query`, NOT BY LOOKING AT IT.**
  Reported "No Data" across three dashboards was diagnosed without a browser by replaying each
  panel's own SQL, with its own `datasource` block, at its own default time window — all 20
  returned rows. That ruled out, in order: `metrics_ro` grants and RLS, datasource health, the
  legacy `postgres` type string the panels declare, frame shape (`timeseries-wide`), loaded-vs-disk
  dashboard drift, target-level datasource overrides, org/user/replica ambiguity. **The real causes
  were both about DENSITY, not correctness:** Universe and Pipeline had 3 sample points across 7
  days because the pipeline was stopped, and `coverage_sample` has 2 points in a 30-day window
  because it samples twice daily behind an 11-hour gate. A `timeseries` panel draws a LINE, so a
  handful of points at the right-hand edge is indistinguishable from nothing — hence the
  current-value panel beside the trend.
- **EVERY DEPLOY RESTARTS GRAFANA, AND A DASHBOARD OPEN ACROSS THE RESTART SHOWS "No Data" ON EVERY
  PANEL.** That is the config-hash label working as intended, but with `refresh=5m` the browser can
  sit in that state for minutes after Grafana is healthy again. Before investigating an empty
  dashboard, check `docker inspect` for the task's `StartedAt` and hard-refresh.
- **A PANEL MUST NOT FILTER AWAY THE STATE IT EXISTS TO REVEAL — three instances, one shape, all
  found by a person looking at a dashboard and asking why something they knew was there was not.**
  The cross table carried `limit 60` over a WORST-FIRST sort: 106 buckets cleared the size floor,
  the United States ranked 90-98 of them **because it is well covered**, and the only US row that
  survived was `US | unknown` at 0% — so the best-covered country in the universe appeared as the
  worst. `Rows written per resource` filtered `written > 0`, hiding **53 runs across 7 resources**
  including `security-corporate-actions` at written=0 for seven consecutive runs: a throughput
  chart that cannot draw a zero cannot show a resource that STOPPED, which is the only thing it is
  for. `Backlog depth by resource` filtered `depth > 0`, so a queue draining to completion looked
  identical to one that never existed. A cutoff is sound when it bounds an UNBOUNDED stream (a log
  tail, `topk` over hostname cardinality); it is a bug on a BOUNDED set the panel claims to
  summarise, because the dropped rows are data the reader believes they are seeing. Where a floor
  is genuinely wanted it becomes a VARIABLE (`$minsize`, default 20, selectable to 1 — 106 buckets
  against 538), so the exclusion is the reader's choice rather than an invisible one.
  **The guard for it had the same bug twice over**: it exempted by PANEL, so the exemption held for
  the cross table would have silently re-blessed a `limit 60` added beside it (exemptions are keyed
  on the EXPRESSION now), and it skipped floors of ZERO as harmless when `written > 0` is the
  defect's commonest form — it reads as "ignore the empty rows" and means "never draw a resource
  that stopped". **And the first mutation run scored 3 of 4 "caught" on mutations that were
  NO-OPS** (the panel's SQL had no `group by` to replace), which is this file's most-repeated trap:
  assert the mutation changed the artifact before believing the result.
- **A CHART CAN BE MEASURING SOMETHING OTHER THAN ITS TITLE, AND THE DIPS ARE THE TELL.** "Cache
  size on disk" plotted `node_filesystem_size - node_filesystem_avail` for `/mnt/data` — the WHOLE
  FILESYSTEM. Measured 2026-08-28: 9.4 GB, of which the http-cache is 0.6 and
  **`muffin_supabase-db-data` is 8.4** — so the line falling from time to time was Postgres
  recycling WAL and vacuuming, and the panel was ~90% a Postgres chart wearing a cache's name.
  Two more defects sat underneath, each invisible because of the one above it.
  **`muffin-cache-size.sh` HARDCODED `/var/lib/docker/volumes`** while docker's data-root here is
  `/mnt/data/docker`, so it measured the STALE pre-migration copy: frozen at 202 MB / 1,031 entries
  since 2026-08-26 while the live volume reached **596 MB / 3,206**. A gauge that stops moving looks
  exactly like a cache that stopped growing. And **no panel plotted the correct metric at all**,
  which is why nobody noticed — *an unplotted metric cannot be seen to be wrong*, the same shape as
  `exchange-listings` never being scheduled and `untracked_listing` never being read. Resolve the
  root from `docker info --format '{{.DockerRootDir}}'`, never assume it. Two lanes, because the
  costs differ by two orders of magnitude: every named volume is **0.17s** (per minute), `du` over
  the 21 GB `/var/lib/containerd` is **1.5-3.7s** (every 15 min). Guarded by
  `check_collector_metrics_are_plotted.py` — a metric nothing plots, a panel nothing feeds, and a
  hardcoded docker volumes path all fail CI. **Running that guard found two false positives in
  itself**: it missed `nginx.conf` as an emitter (reporting three working provider panels as unfed)
  and matched metric names inside panel DESCRIPTIONS (`muffin_supabase`, out of
  `muffin_supabase-db-data` in prose) — a guard that cries wolf on prose is a guard someone
  disables. Plot bytes AND ENTRIES for a cache: bytes alone cannot distinguish four enormous SEC
  companyfacts payloads from forty thousand small OpenFIGI answers.
- **A ZERO-WIDTH `relativeTimeRange` MAKES GRAFANA REFUSE TO START.** `{from: 0, to: 0}` on an
  alert query is rejected outright (`invalid relative time range`) and the container exits 1 — not
  a warning, and not visible until you actually run it. Found by running Grafana against the real
  provisioning files rather than by reading them.

## Phase 0 of the ingestion rework, and the third worker limit (2026-09-09)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#phase-0-of-the-ingestion-rework-and-the-third-worker-limit-2026-09-09).)

- **`sample_universe` WRITES ONE SWEEP UNDER TWO TIMESTAMPS**, so a query pinned to
  `max(sampled_at)` OVER THE WHOLE TABLE reads the wrong group. Measured: an hourly sweep lands
  **239 rows at 20:05:33 and 49 at 20:05:34**, the later group holding `defect.*` and
  `provenance.*`. The scheduler alert asked for `scheduler.minutes_since_tick` at the newest
  instant, found none, and `coalesce(..., 9999)` turned that absence into 9999 > 30 — so **the one
  alarm that says INGESTION HAS STOPPED cried wolf continuously while the scheduler ticked 65 times
  an hour** (old query 9999, corrected query 0.6). `backlog_sample` is immune because
  `sample_backlog` takes one `p_sampled_at` per sweep, and `coverage_sample` is fine (1,120 rows,
  12 dimensions, one timestamp). **`universe_sample` is the only one, and three alert rules read
  it.**
- **THE GAUGE SETS DRIFTED BETWEEN `market-verify.yml` AND THE GRAFANA RULE.**
  `contradicted_negative_cache` was reclassified as a gauge in the workflow on 2026-09-05 and not in
  `rules.yml`, so the data-quality alert went red that day against correct data — 65 marks against
  the workflow's own tripwire of 200, with migration 134's comment already saying it "is not
  evidence of a defect". The same fact in two places drifts, and the second copy was an alert nobody
  could act on.
- **"THREE WINDOWS AT 0.00%" WAS A PROXY FOR "FLAT ON EVERY WINDOW", AND AN ILLIQUID LINE REACHED
  THREE.** `PTSB.IR` (Permanent TSB, Euronext Dublin) reports 1w, 1m and 3m at exactly zero while 6m
  reads −4.84%, ytd +3.15% and 1y +29.39% — **98 stored bars carrying fourteen distinct closes**,
  a stock resting on one price for a quarter rather than a dead one. The check now asks what it
  meant, floor of three kept. Proven both ways before changing it: the tightened predicate returns
  nothing for PTSB, and an instrument seeded flat on all seven periods is still caught.

## Verifying Phase 0, and what the deploy actually spends its time on (2026-09-10)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#verifying-phase-0-and-what-the-deploy-actually-spends-its-time-on-2026-09-10).)

- **VERIFY AN ALERT BY RUNNING ITS OWN QUERY, AND RUN IT VERBATIM — A PARAPHRASE IS A DIFFERENT
  RULE.** All twelve Grafana rules were checked against production by extracting each `rawSql`/`expr`
  and evaluating it, rather than by looking at a dashboard. Writing the stalled-resource condition
  out by hand first dropped its `greatest(12, ttl_hours * 2.5)` FLOOR, and reported **twenty**
  stalled resources: a rotation resource has a 10-minute TTL but gets a slot every ~4 hours, so
  2.5x its TTL is 25 minutes and every one of them looks late. The shipped rule returns **0**. The
  floor was the whole point and was invisible in the summary of the rule.
- **A CONTROL TABLE READ DURING A DEPLOY IS A TRANSIENT.** The same rule returned 1 at 00:19 and 0
  at 00:22, naming `security-eps-history` as scheduled while `cron_resource` holds no row for it —
  migrations re-run in full on every deploy, so a control table is momentarily mid-rebuild. Take a
  reading that decides something after the deploy finishes, or you will chase a row that no longer
  exists.
- **A SINGLE DURATION IS NOT A DISTRIBUTION.** `security-performance` was carried as an open item
  at "~89 s of its 90 s worker". Over 24 hours of `refresh_run` it is p50 **58.6 s**, p95 60.6 s,
  max 60.9 s — and its handler self-bounds at `Date.now() + 60_000`, so it is not near the worker
  limit at all, it is draining to its own deadline and stopping. The resources genuinely closest to
  their budget are `security-statements` (p50 69.4 s against its own 70 s deadline) and
  `security-kr-segments` (66.3 s), and both are the same non-problem. Shrinking a page on the
  strength of one observation would have cost throughput for nothing.

## Coverage metrics (added 2026-08-27)


`market.coverage_current` is a VIEW over the `security_facets` matview joined to the per-facet
timestamp columns on `security`; `market.coverage_sample` is a twice-daily SNAPSHOT of it, so the
two cannot disagree. Ten dimensions: country, sector, industry, cap band, style, MSCI tier and
region, income group, currency, security type. 469 buckets, **743 ms**.

- **COMPLETENESS MUST BE TYPED: 15,159 of 27,629 securities are BONDS.** A bond arrives from an
  N-PORT filing and that is all it will ever be. One flat definition reports 55% of the universe
  permanently broken for facets that can never apply, and the number gets ignored within a week.
  `market.required_facet` decides per type and is a CONTROL TABLE — retyping what a type owes is a
  row in Studio, not a migration.
- **FIRST REAL SAMPLE, 2026-08-27:** equities **39.9% complete** (4,927 of 12,350) with
  **`industry` the bottleneck at 7,712** against symbol 12,016 / price 11,711 / profile 11,799;
  statements 8,841 and metrics 8,947 next. By country: **CN 12.8%, JP 15.2%, TW 17.0%** against the
  39.9% average — Asian markets are far behind. That is where provider budget should go.
- **ETFs READ 0% COMPLETE AND THE SEED IS WHAT IS WRONG.** All 74 have a symbol and performance and
  **none has a row in `security_price`** — ETF returns come from `performance` computed off
  `etf/historical`, and bars were never stored. Requiring `price` of an ETF asks for something this
  pipeline has never produced. Fix is one row in `required_facet`, no deploy.
- **`market-verify` NOW RECORDS THE ~30 NUMBERS IT COMPUTES** as `verify.<slug>` in
  `universe_sample` — third instance of "computed and thrown away" after `refresh_log` and the run
  reports. Recorded from inside `check_min`/`check_zero`, so a check added later is captured
  without anyone remembering to. **`Content-Profile`, not `Accept-Profile`** — the latter selects a
  schema for a READ and is silently ignored on a write.

## The D2 serving cutover, and four things verifying it found (2026-09-12)


Phase 2 of the rework: `market.performance` became a VIEW over `security_return` + `index_return`,
`price_series` moved onto `price_bar`, and the ten old price/performance/FX resources were disabled
in one migration. Every item below was found by verifying the cutover, not by a failure report.

- **A RETIREMENT THAT DISABLES RATHER THAN DELETES FIRES THE STALLED-RESOURCE ALERT, BECAUSE
  `scheduled` TESTS THAT THE ROW EXISTS.** `resource_health.scheduled` was
  `exists (select 1 from cron_resource where resource = r.resource)`. The alert's own comment
  explains the exemption and cites `security-eps-history`, which migration 138 **removed** — the row
  was deleted, so `exists` went false. D2 sets `enabled = false` and KEEPS the row on purpose (a
  retirement should be re-assertable every deploy, and rollback is then one update), so `exists`
  stayed true, `last_worked` froze at the cutover, and `greatest(12, ttl_hours * 2.5)` would have
  named all ten within twelve hours. Third time this schema has paid for a gate left red for a
  reason nobody would act on. Fixed with `and cr.enabled`; `check_resource_health.py` reads the same
  column and inherits it.
- **market-verify HAD BEEN RED FOR FOUR DAYS AND WAS HIDING AN ACTIVE OUTAGE — the same pattern as
  2026-09-05, recurring.** Last success 09-07; since 09-08 it fails on `data_defect` as anon
  (57014), `sector_constituents` as anon (57014), the significant-holding check (HTTP 500) and
  **`segment spine refresh failed in 5 of the last 12 facets-refresh runs`**, whose own message says
  *"`derive_segment_classification` reads that spine, so its output freezes while every run still
  reports success"*. None is related to the price family, so Phase 2's gate had to be evaluated by
  running the price invariants directly. **A cutover landing into a red gate cannot be verified by
  that gate**, and anything it broke would have been equally invisible.
- **AND I NEARLY REPORTED THAT AS MY OWN REGRESSION, TWICE OVER.** `data_defect` measures 53 s and
  reads `performance` — so "the cutover made it a view, and it is referenced 11 times" was the
  obvious story. Both halves were wrong: the whole `performance` view is **313 ms** (so 11 × it is
  ~3 s, not 53), and the `defect.*` sample last landed **2026-09-09**, three days before the
  cutover. The cutover contributes ~480 ms. **Check whether the thing you are about to own predates
  you** — the timestamp of the last successful sample answered it in one query.

## Raw is the vendor's answer, whole (2026-09-12)

(The day's main subject is in [dagster.md](dagster.md#raw-is-the-vendors-answer-whole-2026-09-12).)

- **A METRIC LABELLED BY URL HOST IS LABELLED BY THE CACHE ONCE A CACHE IS IN FRONT — the nginx
  `$provider` lesson, reproduced in Python.** `documents._get` took its `provider` label from the
  URL's host; in production every base URL is `http://http-cache:8080/<location>`, so the first SEC
  request driven after the roll counted as `provider="http-cache:8080"`, and NSE would have joined it
  in the same series. Every test passed, because none routed through the cache — against the real
  origins host and provider AGREE, so no fixture could tell the rules apart. Found only by driving
  one real request in production and reading the exporter. The label is now passed explicitly, as
  `yahoo_chart` and the openbb routes already did, and the test routes through the cache so the two
  rules give different answers.

## Four days of failed runs that no gauge reported (2026-09-16)

(The day's main subject is in [dagster.md](dagster.md#four-days-of-failed-runs-that-no-gauge-reported-2026-09-16).)

- **WHY NOTHING SAID SO.** The exporter's Prometheus target stayed UP; the unit tests called
  `start_exporter` once per process, so a second caller never existed in them; Grafana has no panel
  or alert over `dagster.runs` yet (Phase 3 step 3b); and Dagster OSS freshness policies do not
  alert. **Checking that a new component serves is not checking that the runs around it still
  succeed.** After any roll, launch the heartbeat and read its status.

## Retiring for real, and a boot volume that grows in place (2026-09-25)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#retiring-for-real-and-a-boot-volume-that-grows-in-place-2026-09-25).)

- **A DISABLED CRON ROW RETIRES A SCHEDULE, NOT A RESOURCE.** D2 disabled ten rotation rows and kept
  their handlers. The app went on asking for three of them on every Markets load (a 403 and a failed
  `refresh_run` row per non-admin visit), and an admin's call would have run the handler — `fx-rates`
  writing `market.fx_rate` beside the Dagster lane that owns it. `market-refresh` now answers **410**
  for all ten before the admin gate, naming the replacing lane, and `logic-check.ts` holds that list
  equal to the `-- RETIRES:` markers in both directions (muffin-deployment#389, muffin-ui#133).
  Retiring something means refusing it where it is served, not only where it is scheduled.

## Three statements past the 8-second ceiling, and an alert that could see none of them (2026-10-03)


The session that scheduled the 10-01 check sat idle until 10-03. Reading production then found three
edge statements failing at the PostgREST role's 8 s timeout, a week-old outage no alert had reported,
and a deploy that cancelled a 303-run backfill.

- **THE STALLED-RESOURCE ALERT COULD NOT SEE A RESOURCE ON ITS OWN pg_cron JOB, AND COULD NOT READ
  ITS OWN INPUT.**
  - `resource_health.scheduled` counted only enabled `cron_resource` rows. Every resource moved onto
    its own job keeps a disabled rotation row, so nine read as unscheduled, and the alert skips
    anything unscheduled. `cron_scheduled_resources()` now reads `cron.job`. It is SECURITY
    DEFINER because `metrics_ro` and `anon` both get `permission denied for schema cron`, and it
    returns nothing where pg_cron is absent.
  - `metrics_ro`, Grafana's role, had never been granted `resource_health` or 14 relations the
    Business lines dashboard reads. The alert errored on every evaluation, and with
    `execErrState: Alerting` an alert in error is indistinguishable from one firing.
  - The migration tests run as a superuser, so nothing in CI could see a missing grant.
    `check_grafana_reads_are_granted.py` now parses every provisioned query and asks
    `has_table_privilege('metrics_ro', …)` against CI's database, which carries production's grant
    history. Run against production's grants, it named exactly those 15. The CI step also revokes a
    grant and requires the guard to fail, so every run proves it can (muffin-deployment#400).
- **A SUB-CALL THAT TIMES OUT INSIDE A RESOURCE THAT CATCHES IT RECORDS `ok: true` FOR A WEEK.**
  - `observability-sample` called `market.sample_universe()` as one PostgREST RPC. From 2026-09-26
    22:04, every hourly call was cancelled at the 8 s ceiling: it measured **17.6 s** for 371
    metrics on 10-03. Its `max(trade_date)` over `price_bar` alone takes 2.3 s. The 09-26
    price-reader fix added that read, and the failures began the next hour.
  - The handler caught the error into `universeError` and still recorded `ok: true`, because `ok`
    counted backlog samples. Twelve families stopped, and most of the Universe dashboard froze on
    09-26. `scheduler.minutes_since_tick` stopped with them, so "The scheduler has stopped firing"
    read 9999 for a week while the scheduler ticked normally.
  - It now runs from its own pg_cron job, `muffin-universe` at :05, as `postgres`:
    `set statement_timeout = '60s'; select market.sample_universe()`. The leading `SET` bounds the
    next statement in the same command; measured, `set statement_timeout = '1s'; select
    pg_sleep(3)` is cancelled (muffin-deployment#405).
  - This is its second timeout. On 2026-08-27 it died counting tables exactly (see "A WARM CACHE IS
    NOT A MEASUREMENT"). **A sample that grows with the data does not belong under a fixed RPC
    ceiling.**
- **AND I SHIPPED THE UNIVERSE FIX WITHOUT MEASURING ITS SIBLINGS, IN A COMMENT THAT SAID I HAD.**
  #405 left the handler saying the coverage and quality samples "each fit the ceiling". Measured
  afterwards, rolled back: `sample_coverage` **8.6 s cold**, 3.3 s warm. It straddled the ceiling,
  so the twice-daily RPC failed whenever the cache was cold: every hourly retry on 09-28 (24 of
  them), every one on 10-03 from 01:04 to 09:04. The samples that did land came from deploys, which
  run it as `postgres`. `sample_quality` was 4.4 s, the next one. Both moved to pg_cron
  (muffin-deployment#408). A pg_cron job writes no `refresh_run` row, so nothing would see one
  stop, and "a data-correctness invariant is broken" reads the newest `defect.*` group, so a
  stopped sample would freeze it on stale data. The rule "An observability sample has stopped
  arriving" watches the samples' own age. **This file already says: when you fix one of these, grep
  for the other call sites before shipping.** A comment asserting a measurement is a claim, and
  this one was untested.
- **AN ALERT FILED AS "KNOWN" WITHOUT READING ITS CAUSE WAS A TRUE POSITIVE FOR EIGHT DAYS.** "A
  non-empty backlog has been FLAT for a week" fired on `pending_in_history` (381) from 2026-09-25,
  and the Phase 3 plan deferred it to the regulators family. The run's own report named the fault:
  `failed: 6, walked: 0` with `nse results 502` on the same six symbols every run. **The 502 was
  ours.** `http-cache` logged `upstream sent too big header while reading response header from
  upstream` 1,143 times in 48 hours. Measured from the node directly, NSE answered 200 with the
  data and **4,226 bytes of response headers** (one Akamai `Set-Cookie` line is 2,050), over
  nginx's default 4 KB `proxy_buffer_size`. Fixed with `proxy_buffer_size 16k` plus
  `proxy_buffers 8 16k`, since nginx refuses to start when `proxy_busy_buffers_size` is not below
  all the buffers but one (muffin-deployment#409). Two rules:
  - **A 502 through `http-cache` is a question about the proxy first.** Its log names the cause in
    one line, and a direct request from the node separates the proxy from the provider.
  - **`stack/proxy/nginx.conf` is a Jinja template**, so `openresty -t` on the repo file fails
    (`proxy_cache_path` not terminated, line 40). Validate the RENDERED file
    (`/home/ubuntu/proxy/nginx.conf`) in the image `http-cache` runs, unchanged as the control and
    edited as the test.
- **A CHART OF A WALK TOWARD A HARD CEILING IS NOT A WARNING. NOBODY READ IT, AND THE SPINE FROZE
  FOR TEN DAYS.** `refresh_segment_spine` was kept as its own RPC so "the walk toward that ceiling
  is a chart rather than a surprise" (2026-09-08, above). The chart showed it: 7,748 ms, then
  7,992 ms on 09-23. Then 148 consecutive timeouts, while `facets-refresh` recorded ok as designed.
  `market-verify` failed on it every night from 09-30, and Grafana alerts on a `market-verify` that
  does not RUN, not on one that FAILS. So `derive_segment_classification` (Stage 5's first Dagster
  run included), the coverage segment facets and the Business lines dashboard all read a 09-23
  snapshot. Measured 2026-10-03: 11.7 s cold, 7.6 s warm. It now runs from pg_cron with a 300 s
  bound, and records itself in `universe_sample`, where the staleness alert reads it
  (muffin-deployment#410). Fifth statement at the ceiling in one day. Two rules:
  - **A number trending toward a hard limit gets an alert, or the limit goes.** A chart is read only
    when someone is already looking.
  - **Any whole-table refresh or sample on an RPC is a timeout waiting for the data to grow.**
    `refresh_facets()` measured 5.2 s cold the same day, the next candidate.

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

**market-verify was red on its own guards, not the data** (muffin-deployment#420, 2026-10-04). It
had failed every run since at least 09-30, and each fix exposed the next cause:

- **A WHOLE-VIEW SORT IN A GUARD'S SAMPLING STEP CROSSED THE 8 s CEILING.**
  `check_segments_reconcile.py` ordered `security_segment_latest` by `as_of` to find recent
  securities. That view dense-ranks all 1.44M rows before it can sort: 6.4 s a page, over several
  pages, HTTP 500 before any split was checked. The raw table answers the same question in 0.22 s,
  and on the node both gave the same 80 securities.
- **A COUNT TRIPWIRE OVER A ROTATING SAMPLE MEASURES THE SAMPLE.** The served tripwire (35) fired
  at 36 on a sample of 5,245 splits checked, the largest yet; earlier samples ran 880 to 3,895. The
  served rate was 0.69%, inside its 0.27–0.91% range, and the parser had not changed since 09-06.
  Both tripwires are now rates over the splits checked.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

- **THE METRIC THAT WOULD HAVE SAID SO WAS SCRAPED FOR WEEKS AND READ BY NOTHING.** Prometheus held
  `traefik_tls_certs_not_after` for each certificate throughout the 27-day decline. An unplotted
  metric cannot be seen to be wrong. muffin-deployment#435 alerts when a name's NEWEST certificate
  has fewer than 25 days left (Traefik renews at 30 and retries daily). It also fires on no data,
  because the guard is then blind. **It shipped as `min by (cn)` and cried wolf from its first
  hour:** Traefik kept a gauge for the certificate it had replaced, so supabase. read -1.6 days
  while the origin served one valid to 2027-01-14. `max by (cn)` since #452 (2026-10-20).

## Step 9: the Yahoo company family leaves the edge (2026-10-18)


muffin-deployment#445 (ten resources retired, `muffin-metrics` unscheduled, the Refresh shim), #446
(`security-statements` SEC-only), #447 (the statements read on `symbol_security`), #449 (a control
filer for empty SEC answers), muffin-ui#140. Docs and skills: #448. Recorded in the spec's *Step 9*.

- **MEASURE WHAT A FALLBACK STILL SERVES BEFORE KEEPING IT.** The yfinance half of the statements
  queue held 26 securities when it retired: 19 Philippine and 5 Emirati lines, a misspelled Chilean
  one and a money-market fund. 25 were already marked absent, and all 26 were dead in the price
  lane. It had become a 30-day re-ask of answers already held. Dropping it moved the queue 29 → 5
  and the handler's reads from 230 to 90 ms.
- **A QUEUE OF ONLY UNANSWERABLE COMPANIES CAN NEVER PROVE ITS OWN PROVIDER HEALTHY.**
  `security-statements` marks an empty SEC answer only when some security in the run got rows
  (`secOk`). After #446 its queue held five, all absent at SEC, and a forced run reported
  `unanswered: 3` while REAX, OCTLF and CIB answered 204 and AAPL answered in the same seconds.
  They would have been asked on every run for ever. #449 holds empty answers until the run ends,
  and when nothing else answered it asks a control filer (AAPL, the control `fetchWithIsolation`
  uses). It is the same rule as "a run-level tally stacked on per-batch evidence", met from the
  other end: here the tally is missing, not stacked.
- **A VERIFICATION CALL TO A RETIRED RESOURCE IS A FAILED RUN IN `refresh_run`.** Ten 410s at 19:42
  are ten `ok = false` rows. The stalled-resource alert skips them, since nothing schedules those
  resources, but a raw failure count includes them.

## Three alerts nobody read, and the stalls behind them (2026-10-20)


Found by reading Grafana's log while verifying #450, not by any check-in. Three alerts had fired
since at least 2026-10-16, and the check-ins of 10-17 and 10-18 read the pipeline, never the
alerts. Two were real stalls, three weeks and two weeks old; the third was a guard I had shipped.

- **READ THE FIRING ALERTS FIRST, IN EVERY CHECK-IN.** No API password is needed: Grafana logs
  `rule_uid=<uid> … msg="Sending alerts to local notifier"` for each firing rule on every
  evaluation, so `docker service logs muffin_grafana --since 2h | grep "Sending alerts"` lists
  them. Then replay each rule's own SQL or PromQL to see what it is counting.
- **AN UPDATE THAT MATCHES NO ROW IS NOT AN ERROR — a seventh head-of-line stall.** `in-filings`
  stamped a walk on a `security_filer` row it created only when NSE listed something, so six
  companies NSE lists nothing for (five REITs/InvITs, and TD Power asked as `TDPS`) headed
  `pending_in_history` every 15 minutes from at least 2026-10-06, with 289 behind them unreached.
  A stamp must check what it matched. #453 records the miss on a 90-day cursor,
  `security.nse_history_walked_at`, read only while no filer row exists: a filer row means NSE
  lists the company and the coverage model counts it as `held`.
- **THE 03:00 BACKUP MAKES ALERT QUERIES TIME OUT.** `muffin-resource-stalled` hit `metrics_ro`'s
  10-second timeout at 03:00:40 on 10-19 and 10-20, during the nightly `pg_dump` (03:00:01 to
  03:04). Off-peak the same query takes 31 ms. A retry succeeded both nights, so no alert fired.
- **AN ALERT CANNOT SEE A RESOURCE THAT FAILS ON THE SAME SUBJECT AND REPORTS `ok`.** Closing out
  Phase 4, the identical-report sweep (above) found two:
  - `earnings-history` has asked for the window ending 2016-06-30 every hour since 2026-09-06;
  - `security-segments` has failed on one 2014 10-Q every five minutes since 2026-09-30, 5,504 runs.

  Both report `ok: true` with `failed: 1`, so `resource_health.last_worked` counts them as working.
  Their queues sit under the backlog alerts' deliberate floors (100 and 500), or have no view at
  all. Decided the same day (the user): no alert. Each is fixed in its own phase, and
  `market-diagnose` carries the sweep:
  `docs/deferred/2026-10-20-a-resource-can-repeat-the-same-failure-for-weeks.md`.

## The company family's handlers leave (2026-10-24)


muffin-deployment#461, Phase 4 step 10: ten handlers, `fundamentals.ts`, `check.ts` and eight
`pending_*` views.

- **A DROPPED VIEW TAKES ITS GUARDS WITH IT, AND THEY LIVE IN FOUR PLACES.** `pending_industry`
  was read by a `data_defect` arm (found through `pg_depend`), by market-verify check 7b, by
  `tests/backlogs-are-satisfiable.sql`, and by three skills' example commands. Only the first can
  block the `drop`; the other three would have failed later or, for the skills, sent a reader to a
  404. Grep the workflows, the tests and `.agents/skills` as well as the catalogue.
- **A NEGATIVE-CACHE COLUMN WITH NO WRITER LOOKS EXACTLY LIKE A LIVE ONE.** I re-pointed three skill
  checks from `industry_missing_at` to `statements_missing_at`, writing that "the edge still sets
  it". Nothing has written it since #446 made `security-statements` SEC-only; the SEC half marks
  `statement_currency_missing_at`. A check on a frozen column passes for ever. Before pointing a
  check at a column, grep the handlers for a write, or run the column query in
  `docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md`.

## Phase 5 step 4, and a week of red market-verify (2026-10-29)


muffin-ingest#145-#147, muffin-deployment#475-#477. Spec: `docs/specs/2026-10-24-sec-family.md`,
*Step 4*.

- **MARKET-VERIFY FAILED EVERY DAY FROM AT LEAST 2026-10-23 TO 10-29, AND NO CHECK-IN READ IT.**
  - `check_one_period_one_point` paged `security_metric` by OFFSET. An offset page re-reads every
    row before it, so the guard slowed as the table grew until a page crossed the 8 s ceiling:
    measured, offset 70,000 took 12.3 s, and the same page from `security_id > x` took 6 ms.
  - Grafana alerts when market-verify does not RUN, never when it FAILS, so the only signal was
    the workflow's own red, and it was found because a deploy check happened to dispatch it.
  - Behind the timeout, the guard's real assertion read 120 pairs against 113 known. All fiscal-
    period cases (Korean REITs' six-month years, SIG.AX's year-end change), now named in #477.
  - Third week-long red gate (09-05, 09-12, 10-23). **A check-in reads
    `gh run list --workflow "Market data verify" --limit 7`, and a red gate is fixed the day it
    goes red.**

## Phase 5 steps 6-7a: parity, and two things not to turn on yet (2026-10-30)

(The day's main subject is in [dagster.md](dagster.md#phase-5-steps-6-7a-parity-and-two-things-not-to-turn-on-yet-2026-10-30).)

- **A VIEW OVER SAMPLES OUTLIVES THE THING SAMPLED.** `backlog_drain` fits seven days of
  `backlog_sample`, so ten `pending_*` views dropped on 10-24/10-25 stayed in it, and two read as
  FLAT. "A non-empty backlog has been FLAT for a week" fired from 10-29 02:00 on queues nothing
  drains, and the 10-30 check-in, which was meant to read firing alerts first, did not. A derived
  view over samples must drop a subject that is no longer sampled (muffin-deployment#480). Step 9
  retires four more backlogs, so this had to land first.
- **A HIT RATIO MEASURES REPEAT TRAFFIC, AND THE REWORK REMOVED MOST OF IT.** On Saturday 10-31 the
  cache hit-ratio alert fired while a repeated SEC request logged MISS then HIT. Lanes that ask once,
  bypass, or are cache-off leave the ratio to whoever repeats a question within a TTL, and on a quiet
  day nobody does ([note](../deferred/2026-10-31-the-cache-hit-ratio-alert-measures-the-traffic-mix.md)).
  **Before trusting a ratio alert, test the thing it guards directly.** It is now an hourly canary
  (muffin-deployment#483): http-cache's own `/canary`, asked twice, the second must be a HIT.

## A gate that runs whenever GitHub gets to it (2026-11-03..04)

(The day's main subject is in [database.md](database.md#a-gate-that-runs-whenever-github-gets-to-it-2026-11-0304).)

- **A GUARD CAN BE DRIVEN AGAINST PRODUCTION FROM THE NODE WITHOUT THE KEY EVER BEING SHOWN.** Read
  it into a variable on the node and pass it to the container by NAME, which takes the value from
  the client's environment rather than from argv:
  `export SRV="$(docker exec $F printenv SUPABASE_SERVICE_ROLE_KEY)"; export BASE="$(docker exec
  $F printenv SUPABASE_URL)"; docker exec -i -e SRV -e BASE <muffin-ingest> python - < guard.py`,
  where `$F` is the `supabase-functions` container. That is how #487 was run before it merged.

## The SEC history loaded (2026-11-07)

(The day's main subject is in [database.md](database.md#the-sec-history-loaded-2026-11-07).)

- **The coverage sample is at its bound, and the alert only sees it stop.** `muffin-coverage` took
  119 s of its 120 s `statement_timeout` at 05:23 on 11-07, before that load. On 10-03 it took 8.6 s
  ([note](../deferred/2026-11-07-the-coverage-sample-reaches-its-120-second-bound.md)).
  `cron.job_run_details` holds each pg_cron job's duration. Read it whenever a sample's input grows.

## The calendars rebuilt, and a retraction the derivation never saw (2026-11-08)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#the-calendars-rebuilt-and-a-retraction-the-derivation-never-saw-2026-11-08).)

- **THE SAME DAY, THE SIBLING SAMPLE FAILED THE SAME WAY, AND I HAD NOT LOOKED.** Raising
  `muffin-coverage`'s bound fixed one pg_cron sample; `muffin-universe`, beside it, was already
  failing 13 hours in 23 at its 60 s bound, and "The scheduler has stopped firing" went red on a
  healthy scheduler (#500). 33.4 s of its ~52 s was one `max(as_of)` over `insider_trade`, a
  sequential scan, because no index led on the column. **A bulk load grows every whole-table read
  of that table, not only the one you are looking at: list the samples and checks that read it, and
  time each one.** Timing the function part by part (a `do` block raising a notice per query, in a
  read-only session) found it in one call; the error's `CONTEXT` named only where the timeout
  happened to land (`price_bar`).

## Step 10, a narrower gate, and analyst actions from Yahoo (2026-11-08 evening)


muffin-deployment#501-#504, muffin-ingest#166, muffin-ui#143. Record: the SEC spec's *Step 10* and
*Step 12*, and `docs/specs/2026-11-07-analyst-actions-from-yahoo.md` § *As built*.

- **market-verify checks only what the Dagster lanes write** (the user's decision). Checks over
  edge-written data and the frozen `*_missing_at` marks left it; Grafana's alerts judge the edge
  resources. Before adding a check to market-verify, ask which writer produced the data it reads.
- **A HANDLER'S RETIRED ENTRY OUTLIVES THE HANDLER.** Deleting a retired handler keeps its `RETIRED`
  line, so the resource still answers 410 naming its replacement, and logic-check still holds the
  list equal to the migrations' `-- RETIRES:` markers. Deleting the handler also orphans the
  guards that pinned it: run every `*-check.ts` and remove what only covered the deleted code.

## An outflow is stored negative (2026-11-08 night)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#an-outflow-is-stored-negative-2026-11-08-night).)

- **A HEAVY MIGRATION STARVES THE METRICS SCRAPE.** During the repair and the `pg_dump` every deploy
  ends with, the `pg_database_size` series went missing for two evaluations. "Dagster's run storage
  passed 20 GB" then sent its NoData notice (5.69 GB actual). This is transient; read the rule's
  `noDataState` before chasing it.
- **AN ALERT THAT FIRES ONCE AND CLEARS IS INVISIBLE TO A CHECK-IN READING WHAT FIRES NOW.** The
  unit-flip alert compares one hourly sample with the one before, so it fires for at most an hour.
  The 11-07 check-in read the last 30 minutes of Grafana's log. A check-in reads the log since the
  previous check-in (`--since 24h` or more). The same alert fired again at 00:06 on 11-09 as the
  medians flipped back. That firing is this change landing, not a defect.

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

(The day's main subject is in [reading-reports.md](reading-reports.md#shenzhen-korea-and-india-and-the-edges-segment-code-leaves-2026-11-16-to-11-20).)

- **A DASHBOARD QUERY THAT PATTERN-MATCHES `event_logs` SCANS 1.5 M MATERIALIZATIONS.** Match the
  pattern on Dagster's small `asset_keys` table and feed `asset_key = any(array(…))` to the indexed
  lookup: 95 ms against a timeout.
- **A RETIRED RESOURCE'S QUEUE VIEW KEEPS AN ALERT RED.** `backlogs_to_sample` samples every
  `pending_%` view, so the edge's segment queues, unread since their resources retired, sat FLAT and
  fired "A non-empty backlog has been FLAT for a week" from 11-16 until the contract step dropped
  them. Retire the view with the resource, or expect the alert.

## The historical segment backlog, amendments, and pg_cron headroom (2026-11-21)


muffin-ingest#185; muffin-deployment#526, #527, #529. Records:
`docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md` and
`docs/deferred/2026-11-09-segment-parsing-is-ported-as-is-and-widened-later.md`.

- **A GUARD THAT SAMPLES "THE MOST RECENTLY WRITTEN" MEASURES WHICHEVER LANE WROTE LAST.** The
  segment reconcile check read 0 of 6,367 splits disagreeing on 11-21, because every sampled company
  was Chinese, from that morning's CNINFO drain. Its historical rate had "risen" from 4% to 21%
  because the edge's drain had moved to older filings, which disagree more (2.1% over-coverage before
  2016 against 1.0% from 2024, over the whole table). The parser had not changed. It now samples
  each regulator separately and judges each year band against its own tripwire. **Before believing a
  rate trend, ask whether the sample's population moved.**
- **A PG_CRON JOB'S DURATION WALKS TOWARD ITS BOUND, AND GRAFANA CANNOT SEE IT.** `metrics_ro` gets
  `permission denied for schema cron`, so the only signal was a sample going stale after a timeout.
  Measured over 7 days with no failures: quality 58 s of 60, coverage 177 of 300, universe 143,
  segment spine 126 (11 s through October). `market.cron_job_headroom()` (SECURITY DEFINER, Grafana's
  role only) reports each job's slowest run in 24 hours against its bound, and an alert fires past
  two-thirds. **A sample's input grows with the data, so its bound is a date, not a constant.**
- **`facets-refresh` WAS THE "NEXT CANDIDATE" CLAUDE.md NAMED ON 10-03, AND IT HAD BEEN FAILING FOR
  THREE WEEKS.** It averaged 6.8–7.2 s against the 8 s RPC ceiling and failed 1–10 times a day from
  11-01, each failure leaving the screener on the previous hour's spine. Nothing alerted, because
  the stalled-resource rule needs 12 hours of failure. It now runs from pg_cron and records
  `facets.duration_ms`. **A named candidate gets a dated check, or it is found by accident.**

## China's older reports, and a year read from the wrong line (2026-11-23)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-older-reports-and-a-year-read-from-the-wrong-line-2026-11-23).)

- **A GUARD THAT FILTERS ON A NON-LEADING KEY COLUMN BECOMES A FULL SCAN AS THE TABLE GROWS.**
  `check_segments_reconcile.py` read parser versions with `security_filing?accession_number=in.(…)`.
  No index leads on the accession, so at 1,240,755 rows (the SEC CIK grid) one chunk of 60 took
  7.2 s cold, and market-verify failed at 13:26 on `57014`. The rows the guard holds carry
  `security_id`, so it now asks through the primary key: exit 0 in 15 s. Fourth form of "a guard's
  read must be cheap by construction", after offset paging (10-29), `order=fetched_at` (11-03) and
  the sample walk by recency. Its sample walk (`order=as_of.desc` with offset over 2.2 M segment
  rows, 262 ms a page warm) was the next candidate, and failed market-verify on 11-24. Since
  muffin-deployment#544 (11-25) each regulator's sample is drawn from `security_filer` on a daily
  rotation and kept to securities the segment spine holds: ~10 s for the whole guard.

## Banks' total income, and two queues that stopped by design (2026-12-04)

(The day's main subject is in [dagster.md](dagster.md#banks-total-income-and-two-queues-that-stopped-by-design-2026-12-04).)

- **A CHECK THAT RUNS ONLY WHEN ITS ASSET MATERIALISES CANNOT SEE ITS ASSET STOP.**
  `every_edinet_report_was_read` last evaluated on 11-30, when the queue was still under its 7-day
  threshold, because nothing materialised `edinet_segment` after that. It was also still a WARN,
  whose docstring promised an ERROR once the first history was read (it was read on 11-29). Read
  the checks' last-evaluation times in a check-in, not only their results.

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

(The day's main subject is in [reading-reports.md](reading-reports.md#taiwans-first-rows-a-classification-past-its-ceiling-and-a-worker-that-writes-only-its-lanes-tables-2026-12-1419).)

- **FOUR LANES' QUEUES COULD STOP WITHOUT AN ALERT.** CNINFO's, DART's, NSE's and ESEF's read checks
  reported a never-read report as a WARN, which no alert reads. They report it as an ERROR now, as
  SEC's and EDINET's do, and run daily in `segment_read_checks` (muffin-ingest#261). A check on an
  asset is evaluated only when the asset materialises, so a lane whose floor stops is no longer
  judged by its own runs alone.

## Two hourly jobs, one slot, and three savings that were cache (2026-12-25)

(The day's main subject is in [database.md](database.md#two-hourly-jobs-one-slot-and-three-savings-that-were-cache-2026-12-25).)

- **A NOTE THAT SAYS "CONTENTION, NOT GROWTH" WAS HALF RIGHT.** The peaks were contention; the MEDIAN had
  doubled in three weeks. Read both before leaving a job at its limit.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **A DASHBOARD THAT EXPLAINS ITSELF GOES STALE IN ITS EXPLANATION.** The coverage page said for two months that
  business lines come "from SEC filings and nowhere else", and labelled eight other regulators' companies "no
  segment source exists". Search the dashboards' TEXT when a source is added, not only their queries.

## The names a company uses, and three checks that were wrong (2026-12-29)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-names-a-company-uses-and-three-checks-that-were-wrong-2026-12-29).)

- **A CHECK CAN GO RED BECAUSE THE DATA GOT BETTER.** Share counts are restated for splits, receipts and thousands since
  12-27, and the check still wanted the filing's own number (Banco Macro). When a derivation starts to change a figure on
  purpose, change the check that compares it in the same pull request.

## Nine more European countries, and what a revenue note adds (2026-12-29)

(The day's main subject is in [reading-reports.md](reading-reports.md#nine-more-european-countries-and-what-a-revenue-note-adds-2026-12-29).)

- **TWO DAYS OF EUROPE'S VISITS FAILED AND NOTHING SAID SO** (77 of 87 requests). The index took 20 seconds to open a
  connection, the cache gave it 10, and the first failure ended the run as a success. There is an alarm now for a source
  that leaves over half of its requests unanswered, and a run goes on after one failure.

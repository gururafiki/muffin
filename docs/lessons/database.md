# The database

Read this before working on: a migration, view, index, grant, trigger or slow query.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## The HTTP cache (added 2026-08-23)

(The day's main subject is in [providers-and-cache.md](providers-and-cache.md#the-http-cache-added-2026-08-23).)

**A new table is INVISIBLE over the API until PostgREST rebuilds its schema cache**, and
`notify pgrst, 'reload schema'` at the end of a migration is NOT reliable — 15 tables 404'd with
`PGRST205` after two successful deploys. Earlier migrations only ever appeared because their deploy
also changed `supabase-rest`'s config and restarted it, masking the problem. The deploy now sends
**SIGUSR1** (PostgREST's documented reload signal) after applying migrations. If a brand-new table
404s, that is the first thing to check — not your grants.

**Every `market` table has RLS with an explicit policy** (`09-market-rls.sql`), not grants alone:
public `select` policy on the 9 data tables, and `refresh_log` has RLS with **no policy at all**
(which denies every role that does not BYPASSRLS). Grants alone were restrictive but left
`rls_disabled_in_public` on the advisor and were one stray `grant` from being wrong. **Verify RLS
by BEHAVIOUR, not by the `relrowsecurity` flag** — the flag cannot tell you whether you have
locked out the edge function. **LangGraph's `public` tables are deliberately left without RLS**:
they are already unreachable via the grant revoke, and enabling it depends on langgraph-api's role
having BYPASSRLS, which is unverified — get that wrong and every agent run breaks.

**The self-hosted Supabase MCP server has NO authentication** and Supabase's own docs say it "is
not intended to be exposed to the Internet". It proxies Studio's admin API. `supabase.<domain>` is
PUBLIC (no Cloudflare Access), so adding the `/mcp` Kong route there would publish an
unauthenticated admin endpoint — and if it inherited Kong's `key-auth`, the anon key is in
`runtime-config.js`. Route it via the Access-protected `supabase-studio.<domain>` or leave it off.

**Supabase's default grants exposed LangGraph's tables to the public anon key** (measured
2026-08-09: `GET /rest/v1/thread` and `/checkpoint_blobs` returned real rows). LangGraph keeps its
tables in `public` deliberately — a dedicated schema was tried and abandoned because langgraph-api
recreates them there. `03-security.sql` revokes `public` from `anon`/`authenticated`, re-grants only
the app's own tables, and revokes the **default privileges** so tables created later don't
re-acquire it; being re-applied every deploy is what makes it self-healing. New app tables therefore
go in their own schema (like `market`) with explicit grants, never in `public`.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **A PostgREST `in.()` filter is a URL, so its chunk size is a LENGTH budget, not a row budget.**
  500 ISINs is a ~6.5 KB URL and the proxy answers a **bare 502** with nothing pointing at the cause.
  Keep `in.()` chunks ~100; write chunks (POST bodies) can stay at 500.
- **Two PostgREST traps worth knowing before writing a query against `market`.** An embed can be
  AMBIGUOUS: `security?select=...,sector_constituents!inner(weight)` fails `PGRST201` because both
  are reachable through `fund_holding` as a many-to-many, and every disambiguation offered is that
  fund join rather than the direct `security_id` match — fetch the two sets and intersect instead
  (`.github/scripts/check_significant_holdings.py`). And **`urllib`'s default User-Agent gets a 403
  from Cloudflare** on `supabase.<domain>`, which reads exactly like an auth failure and is not;
  curl works, so set a User-Agent.
- **A many-to-many-over-SOURCES table needs the SERVING VIEW to pick.** `security_taxonomy` keeps
  a filing's classification and a provider's side by side on purpose. The views did not choose
  between them, so the moment yfinance profiles landed every US large cap appeared TWICE on the
  sector page and was counted twice in the donut. The donut percentages still looked right —
  renormalising cancels a uniform double count — which is luck, not correctness, and is exactly
  how this survives review. `distinct on (…) order by ds.priority desc`, before anything is listed
  or summed.
- **`create or replace view` can only APPEND columns** — it cannot rename, reorder or drop them.
  Two deploys died on this (`cannot change name of view column`, then `cannot drop columns from
  view`) because migrations re-run in order every deploy, so an earlier file kept trying to shrink
  a later file's definition back. Drop the view first; the later file wins.
- **Migrations are re-applied on EVERY deploy, so "works on an empty database" is half the
  contract.** `quality.yml`'s `migrations` job applies the whole set against a throwaway Postgres
  TWICE. All three migration failures that reached production — unsorted `with_fileglob`, a view
  column rename, a foreign key rejecting an ISO code — would have been caught by it.
- **ANON HAS A 3-SECOND STATEMENT TIMEOUT AND `service_role` DOES NOT, so a slow view fails for the
  APP while looking fine to you.** `fund_sector_weight` answered `service_role` in 7.2s and gave anon
  `57014 canceling statement due to statement timeout` — and `muffin-ui` reads it with the anon key,
  so the Markets donut had been failing in the deployed app while every service-role probe said it
  was healthy. It was correct at 10,060 securities and too slow at 27,627. **Time a view as ANON
  before believing it works**, and treat a role difference as a timeout question before reaching for
  RLS — I asserted RLS first here and it was wrong. The fix was not an index: restricting it to
  equity holdings (a *sector* weight over bonds is meaningless) and to level-1 taxonomy nodes cut it
  to 0.46s, and both halves were correctness fixes independently. The level filter also closed a
  latent wrong-answer bug — with 5,673 industries classified, `distinct on … order by ds.priority`
  could return an INDUSTRY as a security's sector.
- **Admin is `app_metadata.role`, never `user_metadata`** — a user can write their own
  `user_metadata` through the ordinary auth API, so a role kept there is self-assignable. Refresh
  is admin-only, which is why the warm-up cron uses the service-role key rather than anon.
- **The same conflict key twice fails the WHOLE upsert.** Postgres rejects an
  `INSERT … ON CONFLICT DO UPDATE` whose statement carries a key twice —
  `ON CONFLICT DO UPDATE command cannot affect row a second time` (SQLSTATE 21000) — and fails the
  statement, so the batch and the resource go with it. `pending_industry` yields one row per
  (security, level-1 sector), so a security in two sectors arrived twice; `security-industries`
  therefore returned a bare 502 on any page large enough to contain one, which is why `limit` 10 and
  20 succeeded and 40/100/300 did not. **It looked exactly like a size or timeout problem and was
  neither** — both black-box theories (the per-security market-cap write loop, slow foreign
  lookups) were wrong. The edge-runtime logs on the node named it in one line: when a bare 502 is
  reproducible, `docker service logs muffin_supabase-functions` first, bisecting second. Third
  instance of this shape (fund holdings dedupe lots; the sector views `distinct on`), so it is now a
  shared `dedupeBy` at every `DO UPDATE` upsert fed by a provider, a backlog or a filing.
  `ignoreDuplicates` (DO NOTHING) is exempt.
- **An upsert cannot retract.** A period the refresh stops producing keeps whatever was written last
  time, forever, looking freshly written. Any cache keyed on (entity, period) must DELETE what a
  successful run deliberately did not produce, or a number that is now known to be untrustworthy
  outlives the fix that stopped generating it.
- **Migrations re-run in full, so a view's DEPENDENTS must be dropped before it — and a
  hand-maintained list of them is wrong within hours.** Three views built on `security_symbol`
  (`pending_performance`, `instrument_current`, `price_series`) each broke every re-run until added
  to migration 35's drop list. The failure lands on the SECOND pass, after the first has already
  succeeded. Migration 35 now discovers dependents via `pg_depend` instead. Verify by applying the
  whole set **four times**, not twice.
- **"APPLIES TWICE ON AN EMPTY DATABASE" IS NOT "APPLIES TWICE ON THIS DATABASE".** Migration 38's
  backfill inserts a PRIMARY listing with `on conflict (security_id, exch_code) do nothing` — which
  names the primary key and NOT the partial unique index `listing_one_primary_idx`. On a fresh
  database that is fine, because nothing else has written a primary. In production
  `security-yahoo-symbols` had recorded securities' other venues, so the backfill tried to add a
  second primary on a different exchange and the statement errored, **failing the deploy on
  2026-08-13**. The three-pass migration test could not see it: the state that breaks it only exists
  after a resource has run. When a migration writes rows a RESOURCE also writes, reproduce the
  resource's rows in the test before believing it. The blast radius is the real lesson — migration
  35 drops the dependent views before 38 runs, so a failure there left production without
  `pending_prices` until the next successful pass; a mid-chain migration failure is not atomic.
- **A partial unique index is not covered by `on conflict`.** `upsert(..., { onConflict: 'a,b',
  ignoreDuplicates: true })` silences conflicts on `(a,b)` and nothing else, so a `unique … where
  is_primary` still throws and fails the whole statement. To move such a flag, insert non-primary
  and then demote-and-promote in two statements — an upsert cannot express "move this flag".
- **The migration tests run as SUPERUSER, so they prove nothing about grants.** A table can be
  created, apply cleanly four times, pass every check, and be unreachable in production:
  `security_price upsert failed: permission denied for table security_price` — migration 42 granted
  the two views and forgot the table they read. Same shape as the PGRST205 schema-cache incident.
  `stack/supabase/tests/every-table-is-reachable.sql` asserts `service_role` can read AND write
  every `market` table and `anon` can read every serving view; it found two more the moment it was
  written, including `listing`, which the ISIN resolver writes on every run.
- **`create or replace function` PRESERVES THE EXISTING ACL, so a grant in a re-run migration can
  only ever ADD a privilege.** A line tightening permissions applies cleanly, reports success, and
  changes nothing. Measured 2026-08-19 on `aggregate_performance`: with the anon grant deleted the
  function still showed `anon=X/postgres` and `has_function_privilege('anon', …)` still returned
  true, because an earlier apply had granted it. Functions are therefore **drop-then-create**, for
  the same reason `03-security.sql` re-applies its revokes — that is what makes them self-healing.
  The same measurement showed the grant was **decorative anyway**: Postgres grants `execute` to
  PUBLIC by default and `03-security.sql` revokes only TABLES in `public`, so every role could
  already execute it. An explicit `revoke … from public` is what makes the grant load-bearing.
- **THE ANON TIMEOUT BITES ON THE CONJUNCTION, NOT ON ANY SINGLE PREDICATE — and that is why a view
  can pass every probe and still be broken.** `security_facets` answered anon in 0.72s filtered by
  country, 0.33s by sector and 0.58s by tier, and returned
  `57014 canceling statement due to statement timeout` for **tier AND sector together**: two filters
  collapse the planner's row estimate to 1, it switches to nested loops, and `security_current`'s
  per-row sector lookup runs **59,076 times** behind a `Seq Scan on security` costed at 538,553.
  Second occurrence of this shape after `fund_sector_weight`. **Probe the CONJUNCTIONS, not one
  filter at a time** — and note the plan was not what I predicted (I blamed `security_style`'s
  `percent_rank`, which costs real time but was not the binding constraint; the lens pivot I also
  suspected costs 21). Fixed by MATERIALISING the spine (migration 80): the failing query went
  2993ms → 0.47ms, a 3-way filter to 0.6ms, and — the actual point — the cost became BOUNDED for any
  combination, which plan-tuning one query never is.
- **`IF EXISTS` DOES NOT PROTECT AGAINST A RELKIND MISMATCH.** Measured: `drop view if exists` on a
  materialized view raises `"x" is not a view`, and `drop materialized view if exists` on a plain
  view raises `"x" is not a materialized view` — so **neither ordering of the two is safe** and the
  object survives both. Any migration that may meet either form needs a `relkind`-aware `do` block.
  Migration 13's `pg_depend` loop needed the same fix: a matview HAS a `pg_rewrite` entry, so it is
  discovered as a dependent and the plain `drop view` fails the deploy on pass 2. The four-pass test
  passed before that fix **only because migration 13 happened to run first and remove it** —
  accidental safety, and exactly the kind that stops being true when files are reordered.
- **`information_schema` OMITS MATERIALIZED VIEWS ENTIRELY** — it reports **0 columns** for one, so
  any check written against `information_schema.columns` fails for a reason unrelated to what it
  tests. Use `pg_attribute`. (Cost one false "the column is missing" while it was plainly there.)
- **A MATERIALIZED VIEW MAKES EVERY FIXTURE-BASED TEST A SNAPSHOT TEST.** Rows inserted in the test
  transaction are invisible until the view is rebuilt, so three existing tests began failing for a
  reason that had nothing to do with their subject. They now `refresh materialized view` after
  inserting — the **non-concurrent** form deliberately, because `refresh … concurrently` cannot run
  inside a transaction block and a test that cannot roll back is not a test.
- **psql DOES NOT INTERPOLATE `:'var'` INSIDE A DOLLAR-QUOTED BLOCK, so the obvious upsert shape
  cannot take a variable.** Substitution happens in psql's LEXER, which treats `$$ ... $$` as
  opaque text — a `do $$ ... perform vault.create_secret(:'key', ...) ... $$` fails with
  `syntax error at or near ":"`, naming the colon rather than the quoting. Ansible's `| to_json`
  is NOT the way round it: JSON double quotes are an SQL **identifier**, so the key arrives as
  `column "eyJhbG..." does not exist`. Use plain statements where `:'key'` works —
  delete-then-create rather than an upsert in a block. Verified on the node before deploying,
  which is the only reason it was not a third failed deploy in a row.
- **A ONE-SHOT REPAIR'S HEADER IS A DESIGN DOCUMENT FOR THE GUARD THAT COMES LATER.** 055 said
  "recurrence is prevented in the resource, not here" and explained precisely which recurring rule
  would be wrong. Reading it turned a cry-wolf guard into a correct one and settled which 15 of 29
  rows to leave alone. **Before writing an invariant, read the migration that repaired that defect.**
- **A RESOURCE THAT WRITES A NEW `source_code` MUST SEED IT IN THE SAME MIGRATION, AND NOTHING
  DOWNSTREAM CAN CATCH THE OMISSION.** Migration 88 made `security-statements` write
  `source_code: 'sec'` and never created the row — only `sec-nport` existed, which is a different
  filing (fund holdings, not company accounts). `security_statement.source_code` is a foreign key,
  so the FIRST REAL RUN in production died with `violates foreign key constraint
  "security_statement_source_code_fkey"` and took the whole resource with it, **including the
  yfinance rows batched alongside**. The migration tests apply to a database where no resource ever
  runs, so the constraint is never exercised and all four passes were green; `deno check` and every
  behaviour test passed too. Migration 67 had done it right for Tiingo a year earlier — seeding the
  source beside the resource — so this was a habit, not a rule. It is a rule now: `logic-check.ts`
  fails on any `source_code: '<x>'` literal in the functions that no migration seeds. (CLAUDE.md
  previously said `data_source` rows are "LEARNED by the ingest at runtime". They are **not** —
  nothing in the edge functions inserts one; migrations 10, 13 and 67 seed them all.)
- **THE FALSY-NULL GATE HAS A SQL TWIN: `x <> 'US'` IS *NULL*, NOT TRUE, WHEN `x` IS NULL.** The
  currency-labelling rule failed open once in the caller (`USD AND country !== 'US'`, and BABA's
  filed country is NULL, so it declined to fire on the security it was built for). Moving it into
  `security_statement_current.reporting_currency` would have reproduced the bug exactly if written
  as the same negation — a security with no country at all falls through `currency_code = 'USD' and
  country <> 'US'` because the conjunction is NULL rather than true, and gets labelled USD. Write
  such a rule in the POSITIVE form (`<> 'USD' → label`, `= 'US' → label`, `else null`) so an unknown
  country falls through to WITHHELD. And put the rule in the view: one expression, using the same
  EFFECTIVE country `security_current` answers with, is what stops a caller re-deriving it wrongly.
- **ADDING A FILTER TO A VIEW CHANGES ITS PLAN, AND I BROKE THE CHART THIS WAY — third occurrence
  of the anon-timeout shape.** Migration 94 gave `price_series` a `grain` column so the app could
  ask for one resolution. Measured as ANON immediately after deploying: `symbol=eq.AAPL` **696 ms**,
  `symbol=eq.AAPL & grain=eq.daily` **57014 statement timeout**. The chart was broken by the filter
  it had just been given, and only for anon — every service-role probe was healthy.
  `EXPLAIN` named it: with `grain` fixed to a constant it folds out of the `distinct on` sort key,
  the row estimate changes, and the planner flips from hash-joining `security_symbol` ONCE to a
  nested loop evaluating that view's laterals **per row** — `Nested Loop Left Join (actual
  rows=3056435)` to answer a question about one symbol. **The fix is `with … as materialized`**,
  which forces the symbol resolution to be evaluated a single time: 3,056,435 → 27,629 rows,
  timeout → **258 ms**, row-identical. Reordering the `distinct on` was tried FIRST and changed
  nothing — "the filter changed the sort key" is the obvious story and is not the cause. Guarded by
  `check_anon_read_latency.py` (market-verify check 10), which times the CONJUNCTIONS the app
  actually sends, as anon, against a 2,000 ms budget rather than the 3,000 ms ceiling — a query
  that has crept to 2.9s is already broken for a user, and a guard that fires only at the ceiling
  reports an outage instead of a regression.
- **SEQUENCE A SCHEMA CHANGE AND ITS READER SO NEITHER HALF CAN BE ALONE AND BROKEN.** The backend
  (`grain` + the column) shipped BEFORE the app that filters on it, deliberately: until the app
  deploys, every bar is `daily` and the old query is unaffected. That ordering is what kept the
  above from being a user-visible outage — the regression existed in production for the length of
  one deploy and was found by probing as anon rather than by a user finding it.
- **RESOLVING A SYMBOL THROUGH `security_symbol` COSTS A SCAN OF THE WHOLE UNIVERSE.** It is a view
  over two LATERAL subqueries per security, so a query filtered to ONE symbol still evaluates all
  27,629 — `Seq Scan on security (actual rows=27629)` with a `Limit` subplan per row. Measured after
  the weekly backfill: daily chart 260 ms, weekly **1,382 ms**, and anon timed out under ordinary
  load. `market.symbol_security` is the materialised map with an index on the symbol, refreshed
  inside `refresh_facets` beside the spine — a matview with no scheduled refresh is a stale view
  nobody notices. Note this is the SECOND fix to the same view: migration 096 removed the per-ROW
  cost, 102 the per-QUERY one.
- **`PGRST_DB_MAX_ROWS` HAS NOW COST THREE DEFECTS, SO IT IS A GUARD RATHER THAN A THIRD FIX.**
  The earnings resource loaded `symbol_security` (12,090 rows) in ONE select, got 1,000, and matched
  **22 of 753** companies with NVDA and CRM unresolved — `matched: 22` reading as a fact about
  coverage rather than about paging. `logic-check` now fails on any SELECT from a large table left
  unnarrowed by `.in(`, `.eq(`, `.limit(`, a range filter or a `head: true` count. **The first
  version matched any `.from(` and reported eight offenders, all upserts** — a guard that cries wolf
  on writes is a guard someone deletes, so it requires `.select(` in the statement. Proven by
  reintroducing the defect, not by reading it.
- **WHEN A COST IS FLAT IN THE PAGE SIZE, THE PAGE IS NOT WHAT YOU ARE PAYING FOR — and I ignored
  that for three attempts.** `derive_security_metrics` measured 8.13s at `p_limit` 25 (timeout),
  6.86s at 50, 6.17s at 100 and 6.12s at 200. A page of 25 costing MORE than a page of 200 can only
  mean the page is irrelevant, and that was in the very first table. I tuned the page twice
  (2,000 → 200) and then added an index on `security_statement (as_of)` reasoning that a LIMIT after
  a SORT pays for the whole sort — true in general, and **it changed nothing** (8.67/6.68/6.60/6.10).
  The real cause: **97 statements of 107,784 qualify**, found by a `NOT EXISTS` against 3.29M metric
  rows, so nearly the whole table is scanned to find 25 needles. `security_statement.derived_at`
  turns it into an indexed `is null` lookup. **An index is a hypothesis until the number moves** —
  re-time the same calls before and after, and believe the second table.
- **AN INVARIANT THAT EVERY WRITER MUST REMEMBER IS A TRIGGER.** `derived_at` has to be cleared when
  a statement is re-fetched. "Every upsert nulls it" is three call sites today and the next resource
  forgets — the same shape as `fetchWithIsolation`'s outage rule living in a comment at one handler.
  A `BEFORE UPDATE` trigger on `security_statement` re-queues any row whose `data` or `as_of`
  changes; `a-page-must-advance.sql` then passes UNCHANGED, and it FAILED while the rule lived in
  the writers. When a test that simulates the real event fails, the invariant is in the wrong place.
- **`pg_isready` AND `psql -c 'select 1'` ARE BOTH USELESS AS READINESS CHECKS for a postgres
  container** — it runs a TEMPORARY server on the same socket during init, so both succeed before
  the real server is up. The symptom is the entire behaviour suite failing with
  `relation "market.security" does not exist`, which reads as a catastrophic migration break and is
  a container race. Retry the thing you actually need (creating the roles) until it sticks.
- **`pending_%` IS A LOAD-BEARING NAMING CONVENTION.** `every-table-is-reachable` classifies a view
  as a service-role work queue by that prefix and requires anon to read everything else, so naming a
  backlog `fx_pending_history` fails CI as an unreadable serving view. Name it `pending_fx_history`.
- **`market.currency` IS POPULATED BY THE INGEST AT RUNTIME, NOT BY A MIGRATION.** So USD does not
  exist on a fresh database, and a test asserting "USD is never queued for its own exchange rate"
  passes for the wrong reason — certifying an exclusion that may not be there. Seed it in the
  fixture. Same family as `data_source` and `asset_category`.
- **`pg_isready` REPORTS TRUE DURING POSTGRES INIT**, before the server accepts real connections. A
  local harness that waits on it races the container: role creation fails, and the entire suite then
  fails with `relation "market.security" does not exist`, which looks like a catastrophic migration
  break. Wait on an actual query (`psql -tAc 'select 1'`).
- **A `\i` PATH RESOLVES AGAINST THE CLIENT'S WORKING DIRECTORY.** A test that runs a real
  migration with `\i /repo/stack/...` passes in the local container (repo mounted at `/repo`) and
  fails in CI, which runs psql from the checkout root. Use a repo-relative path — an absolute one
  fails only in the one place you cannot iterate quickly.
- **THE PostgREST ROLE'S STATEMENT TIMEOUT IS EIGHT SECONDS, and it is a THIRD limit distinct from
  the 90s worker budget and the 3s anon ceiling.** Measured 2026-08-21 on `derive_ttm`: 100
  securities 2.7s, 200 4.1s, **400 8.1s and cancelled**. The cost is SUB-LINEAR (a fixed ~1.2s plus
  ~0.015s per security), so a bigger page looks tempting right up to the cliff. Size a page against
  the timeout that actually applies, and LOOP it to the worker deadline rather than enlarging it —
  looping drains more per run and cannot fall off the cliff as the data grows.
- **`create or replace view` MEANS THE LAST FILE WINS OUTRIGHT — copy the CURRENT definition, not
  the one that introduced it.** Migration 106 rebuilt `symbol_cache_classification` from migration
  **050**'s nine entries, silently deleting the eight added by 059/067/087/088/094/095/097.
  `tests/negative-caches-are-classified.sql` named all eight; without it every negative cache added
  in three weeks would have stopped being cleared by a corrected symbol, invisibly.
- **A CONTROL TABLE THAT NOTHING READS IS DECORATION, AND CREATING IT IS ONLY HALF THE CHANGE.**
  Migration 163 created `market.filing_form` explicitly to retire the hardcoded
  `report_type in ('10-K','10-Q','20-F','40-F')` in `pending_segments` — and left the list in
  place, so the table shipped and was read by nothing for a release. Same blind spot as
  `exchange-listings` being deployed, reachable and absent from the cron, and `untracked_listing`
  calling 9,976 tracked companies untracked. **And a vocabulary is usually carried in more than one
  clause**: the form list appeared BOTH in the eligibility filter and in the annuals-first sort key,
  so replacing only the obvious one leaves a second copy free to drift.
- **A LATERAL IS EVALUATED PER ROW; `as materialized` IS THE DIFFERENCE BETWEEN 15 ms AND 204 ms.**
  `security_disclosure` shipped as two LATERAL lookups and ran two nested loops **27,600 times
  each**, taking `coverage_current` from 228 ms to 596 ms (+160%) against a view that must stay
  under the role's 8-second timeout. Rewritten as materialised CTEs over small sets (one row per
  security holding a filer id, one per covered country) it is 15 ms and the view is 326 ms (+43%).
  PostgreSQL 12+ INLINES a CTE by default, which reintroduces the per-row evaluation — the same
  reason `coverage_current`'s own `base` is materialised.
- **TWO ACCESS PATTERNS NEED TWO OBJECTS, AND A SINGLE-SECURITY PROBE CANNOT SEE THE PROBLEM.**
  Measured at 1.92M qualifying rows: `security_segment_current` filtered to ONE security **3.8 ms**,
  whole view **6,108 ms**, `pending_segment_alias` **7,508 ms** against the role's 8s timeout. So
  the app was fine and every dashboard query was a few hundred thousand rows from `57014` — fourth
  occurrence after `fund_sector_weight`, `security_facets` and `price_series`. **An index was the
  first hypothesis and the number did not move** (6,225 vs 6,108); the cost is intrinsic, since
  `security_segment_latest` dense-ranks the whole table. Materialised as `security_segment_spine`,
  defined **`select *` over the view** so the two cannot drift in definition, only in freshness:
  7,508 → **28 ms**, 6,077 → **0.4 ms**. Its refresh is its OWN RPC because it measured 7,242 ms
  and a PostgREST RPC is one statement — folding it into `refresh_facets` would have taken the
  screener's spine down with it — and it returns `duration_ms` so the walk toward that ceiling is a
  chart rather than a surprise.
- **AND WHEN A FACET IS ADDED TO A VIEW WITH A CEILING, READ IT OFF THE BOUNDED RELATION.**
  `distinct security_id from security_segment` is 56 ms at 612,000 facts and **grows with history
  depth** (~180 rows per company per filing, 33,000 filings queued); the same question off the
  spine is **5.8 ms** and bounded by companies × members. That one substitution took
  `coverage_current`'s regression from +42% to +20%. Exactly why `price_history_from` is a column
  and not a 7.9 s scan of `security_price`.
- **A MEASUREMENT INSIDE A `DO` BLOCK IS NOT A MEASUREMENT OF THE STATEMENT.** Testing whether a
  function-level `SET statement_timeout` re-arms the timer, a `DO` block reported that it DOES —
  because `perform f()` inside it is a nested statement that gets the new value. At statement
  level, a plain function, a `SET`-decorated function and `set_config` in the body are all
  cancelled identically. CLAUDE.md was right and the first measurement was the artifact; the escape
  from the 8-second RPC ceiling is a second RPC or pg_cron, never a `SET`.
- **A MIGRATION THAT DROPS A VIEW MUST DROP ITS OWN DEPENDENTS, OR IT ONLY WORKS BY ACCIDENT OF
  ORDERING.** Migration 157 passed four full passes and could not be re-applied ALONE: every
  mutation returned `cannot drop view ... because other objects depend on it`, so four "guarded"
  verdicts would have been four no-ops. It survived the chain only because migration 141 happened
  to run earlier and clear them — the same accidental safety recorded for migration 13's matview.
  A named list is right for a file's OWN views; `pg_depend` is right for whatever a LATER migration
  may build on yours, and it must handle `relkind in ('v','m')` separately, since `drop view` on a
  matview raises and so does the converse.
- **FOUR MIGRATIONS DEFINING ONE VIEW WITH FOUR COLUMN LISTS MEANS IT IS DROPPED ON EVERY DEPLOY.**
  `create or replace view` can only APPEND, so the earliest definer can never replace the latest
  one's shape and must drop — a real window, every deploy, in which the view and its dependents do
  not exist. Tolerable only while nothing user-facing reads them. Consolidating the definitions is
  the fix; adding a fifth definer is not.
- **A ONE-SHOT REPAIR THAT RUNS BEFORE THE CODE IT DEPENDS ON REPAIRS NOTHING, AND SPENDS ITS OWN
  KEY DOING SO.** Migration 193 re-queued the CNINFO companies already walked so a re-walk would
  retype their documents; the classifier that does the retyping shipped in the same PR. I applied
  the migration BY HAND hours before that function deployed, and `cn-filings` kept running on its
  cron throughout — walking company after company with the OLD code and stamping
  `history_walked_at` as it went. The re-queue was spent on walks that could not classify, and
  because a one-shot records its key, it could not simply be run again. Measured 2026-09-07 with
  the classifier live since 15:15 UTC: **77 filers walked before it, carrying 1,879 filings all
  typed `年度报告`, against 22 walked since and correctly split** — and those 22 were exactly the 22
  companies holding both a full report and a summary. **Applying a migration ahead of its own
  deploy breaks the ordering the deploy exists to guarantee**; if you do it, the repair half has to
  wait for the code, and the scope has to be re-derivable (here: which filers were walked before
  the deploy timestamp, since nothing records which code classified a row).
- **A SERVING VIEW WRITTEN WHEN THERE WAS ONE SOURCE WILL SILENTLY EXCLUDE THE NEXT ONE.**
  `security_industries` — the view whose entire purpose is "every classification a security
  carries" — filtered `taxonomy_id = 'muffin'`, because muffin was the only populated taxonomy the
  day it was written. SIC and Wikidata then landed, stored correctly (36 rows, Amazon as
  RETAIL-CATALOG & MAIL-ORDER HOUSES), and the view returned none of them. A taxonomy is a COLUMN,
  not a filter. Same family as `untracked_listing` calling 9,976 tracked companies untracked.
- **A VIEW ANSWERS 400 FOR A COLUMN IT OMITS, NOT NULL — AND `select *` DOES NOT SAVE YOU.**
  Postgres freezes a view's column set at CREATION time, so a column added to the table later is
  absent from the view either way. `security_segment.reconciled_to` was declared in migration 154
  while `security_segment_latest` is defined in 150 and lists its columns explicitly, so every read
  of the new column failed with `HTTP 400` and the guard it existed for could not run at all. The
  declaration has to live in the migration that runs BEFORE the view — here 141, which owns the
  table. And the obvious alternative is worse: re-declaring the view in 154 needs
  `drop ... cascade`, which takes the two dependent serving views with it, and 154 would not have
  recreated them — every deploy would have created the app's views in 150 and deleted them four
  files later. Count the `create view` statements before committing a cascade.
- **THE SAME COLUMN NAME CAN HOLD TWO VOCABULARIES, AND THE PLAUSIBLE FIX SILENTLY EMPTIES A
  BACKLOG.** `security_filing.source_code` holds the RESOURCE that wrote the row (`sec-submissions`
  984, `sec-filings` 16); `filing_form.source_code` holds the REGULATOR (`sec`). Scoping
  `pending_segments` on the filing's own `source_code = 'sec'` — which is what "scope it to SEC"
  naturally means — matches **zero rows** and disables the entire SEC segment pipeline while
  reading as a tightening. The honest key is the regulator on the FORM, and it has to go in the
  eligibility clause **and** the sort key, since a vocabulary carried in two clauses drifts
  (migration 163 left exactly that second copy). Found only because the guard's fixture kept an
  ordinary SEC filing as a CONTROL — an over-tight scope fails there, and nothing else could see it.
- **THE APP'S OWN QUERY IS THE ONE THAT MATTERS, AND A WHOLE-VIEW SCAN IS NOT IT.** After the
  segment fix, `security_segment_current` filtered to one security answers anon in **80 ms**, while
  an unfiltered `ORDER BY` over the whole view exceeds the 3 s anon ceiling. Nothing consumes the
  latter — whole-table access goes through `security_segment_spine` at **166 ms**, which is what the
  matview exists for. Measure the conjunction the app sends before calling a view slow.

- **A WHOLE-UNIVERSE DERIVATION IS NOT A STATEMENT, AND A DAILY RESOURCE THAT DIES LOOKS EXACTLY
  LIKE ONE THAT HAS NOT RUN YET.** `derive-classifications` failed on EVERY daily run from
  2026-09-02 to 09-05 with `canceling statement due to statement timeout`, having last succeeded on
  09-01. **The guard DID catch it — `check_resource_health` reported
  `derive-classifications: no work in Nh` in every market-verify run back to 09-04 — and nobody saw
  it, because market-verify was ALREADY RED on an unrelated assertion and had been for six days.**
  That is this file's own "a permanently red gate is one nobody reads", demonstrated: the gate was
  failing on `contradicted_negative_cache`, which CLAUDE.md had already reclassified as a GAUGE
  while the workflow still asserted it, so a genuine four-day outage sat inside a job that was red
  for a reason nobody was acting on. **The cost of leaving a gate red is not the ignored check; it
  is every real failure that lands behind it.** Fix a red gate the day it goes red, or the next
  true positive is invisible. Nothing in the function changed; the segment backlog began
  draining on 08-29 and its input grew past the PostgREST role's 8-second ceiling. Measured:
  the function **> 45,000 ms**, `security_segment_current` **2,586 ms**, `security_segment_spine`
  **2.8 ms** — and the function joined the VIEW three times (twice in the CTE chain, once in the
  retraction `not exists`), paying the whole-table cost three times in one statement, when
  migration 158 had already materialised the spine because "whole-table access goes through the
  spine". It also carried a correlated `max(period_ending)` PER ROW over 191,098 rows where one
  aggregate CTE answers it once. Together **> 45,000 ms -> 102 ms**. Both rewrites were PROVEN
  equivalent on live data before shipping — spine vs view is 0 rows in either direction of an
  `EXCEPT`, and the two period selections return 29 rows with 0 disagreeing. **When a serving view
  has a materialised twin, every whole-table reader must use the twin**, and the guard for it is
  structural (it reads `pg_get_functiondef`): on a fixture the table is tiny, both forms complete
  instantly, and a behavioural test cannot tell them apart.
- **A MATERIALISED TWIN MAKES ITS READERS' TESTS SNAPSHOT TESTS, AND THE REFRESH GOES AFTER THE
  MUTATION, NOT BEFORE.** Switching that function to the spine broke an existing behaviour test,
  correctly. Adding `refresh materialized view` before each derivation fixed five assertions and
  not the sixth: that one UNMAPS a member by deleting a `segment_alias` row, and an alias decides
  the member's `concept_code`, which the spine SNAPSHOTS — so a refresh placed before the delete
  leaves the derivation still seeing the mapping it is being asked to forget. Refresh after the
  change the test is making, not merely before the call.

## Observability (added 2026-08-27)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#observability-added-2026-08-27).)

- **A STATEMENT TIMEOUT CANNOT BE ESCAPED FROM INSIDE THE STATEMENT.** PostgreSQL arms the
  statement timer ONCE, at statement start; assigning `statement_timeout` afterwards does not
  re-arm it for the statement already running. A PostgREST RPC is a SINGLE statement, so the role's
  8-second limit bounds the WHOLE function — including any per-item `set_config(...)` and any
  exception handler meant to record the failure. Migration 127 shipped exactly that mitigation for
  a cost measured at ~8,400 ms and it died at **8,068 ms** on its first production call, with the
  handler that would have recorded which backlog failed dying with it. **A loop that must outlive
  the role's timeout belongs in the CALLER**, one RPC per item — and the error row must be written
  by the caller too, because a timeout aborts its transaction and a row inserted by the function's
  own handler dies with it.
- **A WARM CACHE IS NOT A MEASUREMENT.** `count(*)` over every `market` table measured **771 ms**
  on the node and was used to justify counting all 63 exactly, 16 times a day. In production
  `sample_universe` then timed out, and the honest number is **10,252 ms** — the 771 ms reading
  came off a warm buffer cache, and a full scan of `security_price` (10.9M rows) is 266 ms from
  shared buffers and seconds off disk. Nothing had grown; the deploy had evicted the cache. For a
  GAUGE the exactness bought nothing anyway: `pg_class.reltuples` is a catalogue lookup, accurate
  to a few percent, invisible on a chart of ten million — so the series is named `rows_estimate.*`
  rather than `rows.*`, because a number that is not what its name says is the failure mode this
  file is mostly about. `reltuples` is **-1** for a never-analysed relation and must be skipped
  rather than recorded.

## Phase 0 of the ingestion rework, and the third worker limit (2026-09-09)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#phase-0-of-the-ingestion-rework-and-the-third-worker-limit-2026-09-09).)

- **A REDUNDANT INDEX CAN BE HEAVILY USED, so "drop what nothing scans" will never find it.**
  `security_price_grain_date_idx (security_id, grain, date DESC)` had **7,079,656 scans** and was
  the planner's choice — and it is the primary key's own columns with the last reversed, which a
  btree scans backwards anyway. Proven by dropping it inside a rolled-back transaction and
  re-planning the query the app actually sends, warmed, best of four: daily **0.580 → 0.311 ms**,
  weekly **0.849 → 0.572 ms**. It cost **1.54 GB** and write amplification on a table taking 25.8
  million inserts, and the queries are FASTER without it.
- **A DEDICATED pg_cron JOB PLUS A ROTATION ROW SCHEDULES THE SAME RESOURCE TWICE.**
  `security-in-segments` had both since migration 186, so the rotation slot arrived to find its own
  TTL fresh and returned `skipped`, spending one of 49 slots for nothing. Every resource moved onto
  its own job from migration 142 onward had its row disabled; this one was missed.

## Verifying Phase 0, and what the deploy actually spends its time on (2026-09-10)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#verifying-phase-0-and-what-the-deploy-actually-spends-its-time-on-2026-09-10).)

- **`copy:` NEVER DELETES, SO THE NODE HELD 304 MIGRATION FILES AGAINST THE REPO'S 206.** 98
  renamed or deleted migrations, lying around since whenever. Harmless ONLY because the apply loop
  globs the CONTROLLER (`query('fileglob', playbook_dir + …)`), not the node — anything that ever
  globbed the node would apply migrations this repo no longer has. `delete: true` on the rsync
  fixes it; nothing else could.
- **`psql -c` DOES NOT INTERPOLATE `:'var'`, AND THAT IS THE THIRD DEPLOY THIS FAMILY HAS COST.**
  psql substitutes in its LEXER, on input read from a file or stdin; `-c` hands its string straight
  to the server. So `-v pw=… -c "create role dagster login password :'pw'"` dies with
  `syntax error at or near ":"` — **the same message the dollar-quoted `do $$ … $$` form gives**,
  which is why it reads as the already-documented problem rather than a new one. The comment
  explaining that older trap sat three lines above the task committing this one. Measured on the
  node, two commands apart: `psql -tA -v x=hello -c "select :'x'"` errors, `echo "select :'x'" |
  psql -tA -v x=hello` prints `hello`. Pipe the statement in — and that is the ONE place
  `docker exec -i` is required, the exact opposite of the trap below.
- **A CONTROL TABLE EXECUTED BY A `SECURITY DEFINER` FUNCTION MUST NOT BE WRITABLE BY THE CALLER.**
  Migration 206 gave `ingest_rw` "insert, update, delete on all tables in schema ingest" and
  `mark_absent` — running as `postgres` — does `execute f.retract_sql`, where `retract_sql` is a
  COLUMN of `ingest.facet`. The ingestion worker could therefore write any statement into a control
  column and have it run as a superuser. The same grant also reduced the ledger's headline
  invariant to a convention: `mark_absent` refuses an absence without an isolated attempt and a
  healthy control, and a role holding `update` on `ingest.task` simply sets `status = 'absent'`
  itself. **A guard the guarded party can walk around is documentation.** Migration 207 revokes DML
  on everything in `ingest` except `attempt` (which the worker must append to, since that append is
  what makes a killed run visible) — and the revoke is DERIVED, not a list of three table names,
  because a list is the shape that rots: the next control table would arrive writable, exactly as
  `clear_symbol_caches` carried a column list a tenth column never joined.
- **A NOT NULL COLUMN HOLDING SQL THAT NOTHING EXECUTES IS A STRING, NOT A CONTRACT.**
  `ingest.facet.population_sql` shipped in 206 with a NOT NULL constraint, a test fixture and no
  function that ran it — so its shape was never checked, and the fixture's two-column query would
  have failed on first use. The ledger could be claimed, completed and reaped while being
  permanently empty.

## The repeatable bundle, and four things dropping an object loses (2026-09-10)


- **36 OF 84 VIEWS AND 10 OF 40 FUNCTIONS ARE DEFINED MORE THAN ONCE** — twelve times for
  `symbol_cache_classification`, nine for `clear_symbol_caches`, seven for `sector_constituents`.
  `create or replace view` can only APPEND columns, so the earliest definer can never replace the
  latest one's shape and must `drop` first: a real window, every deploy, in which a view and its
  dependents do not exist. `stack/supabase/schemas/` (first written as `repeatable/`; renamed
  since) now holds ONE definition per object, extracted from the database by
  `.github/scripts/extract_repeatable.py` and checked in CI both ways — the bundle must equal what
  the migrations produce, and applying it must re-extract identically. **So a migration that
  changes a view also changes its file here**: CI's `migrations` job fails with "the repeatable
  bundle no longer matches the migrations", and its `repeatable-bundle` artifact IS the regenerated
  bundle (`gh run download <run> -n repeatable-bundle`), so copy the changed file from it.
- **`drop view` LOSES THE ACL, and the first run of that check said so: `anon cannot read 40
  serving view(s)`** — the app's entire read path. `create or replace function` is the opposite
  (it PRESERVES the ACL, which is why a grant in a re-run migration can only ever ADD a privilege),
  so functions need no grant re-issue and views need all 262 of them. Emitted from `relacl`, never
  a list of expected roles: `metrics_ro`, `service_role`, `anon`, `authenticated` and `ingest_rw`
  do not hold the same privileges on the same objects.
- **`drop materialized view` ALSO LOSES ITS INDEXES, AND ONE OF THEM IS LOAD-BEARING.**
  `security_facets` without its UNIQUE index makes `refresh materialized view concurrently`
  REJECTED, so every refresh takes ACCESS EXCLUSIVE on the relation every aggregate reads. The
  matview would have come back correct, populated, and quietly blocking readers on every refresh.
- **`pg_get_viewdef` IS NOT ROUND-TRIP STABLE.** A `union all` arm carrying an unaliased literal
  renders as `'sector'::text`; recreating from that text makes Postgres assign the default alias,
  so it re-renders as `'sector'::text AS text`. `coverage_current` does it eleven times, and an
  extract/apply/extract loop oscillates for ever without normalising it. The difference is cosmetic
  by construction — a union's column names come from its FIRST arm — so stripping an alias that
  merely repeats its own cast's type is information-preserving.
- **DO NOT ROUND-TRIP `oid::regprocedure::text`.** Re-parsing a rendered signature fails with
  `expected a right parenthesis` on real functions. Pass the OID; it is an integer and cannot be
  misread. The rendered name is for the FILENAME only.
- **ONE BIG TRANSACTION FOR THE MIGRATIONS IS NOT THE SHORTCUT IT LOOKS LIKE.** It would give
  atomicity and the ~110s apply for free — and it is WORSE for the app: the first view dropped
  holds ACCESS EXCLUSIVE for the whole run, so anon reads block past their 3-second timeout and
  FAIL, where today they meet a short window per file. A short bundle transaction is the shape that
  fixes it, which is why §7 pairs the bundle with baselining rather than just wrapping the loop.

## Coverage metrics (added 2026-08-27)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#coverage-metrics-added-2026-08-27).)

- **A MEASUREMENT THAT DOES NOT CONSUME ITS OWN RESULT MEASURES NOTHING.** The first timing of the
  coverage query was **15 ms** and was fiction: the outer query selected only `count(*)`, so
  PostgreSQL ELIMINATED every unused LEFT JOIN — they are on unique keys and no column was
  referenced. Consuming every facet column gives the honest 743 ms. Sibling of the warm-cache
  error in `sample_universe`, on the same day.

## The D2 serving cutover, and four things verifying it found (2026-09-12)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#the-d2-serving-cutover-and-four-things-verifying-it-found-2026-09-12).)

- **`drop table … cascade` LOSES EVERY DEPENDENT'S ACL, AND A BUNDLE REGENERATED FROM THE BROKEN
  DATABASE CERTIFIES THE BREAKAGE.** The migration captured `pg_get_viewdef` before the cascade and
  rebuilt all five dependents — definitions only. They came back correct and unreadable by the app;
  CI said `anon cannot read 4 serving view(s)`. The fix captures `relacl` too and replays it through
  `aclexplode`, never a list of expected roles: `data_defect` also grants `metrics_ro` and
  `pending_performance` grants anon nothing, so `grant select … to anon, authenticated,
  service_role` would have been wrong in both directions. **The second half is the lesson**: the
  repeatable bundle had already been regenerated from a database where the cascade had dropped
  those grants, so `9999-grants.sql` recorded the ACL loss as the expected state. Extraction is
  faithful by construction, so nothing comparing the bundle to itself can ever see it —
  `every-table-is-reachable`, which asks the database a question it can answer wrongly, is what
  caught it. Also `distinct on`: pg_depend carries a row per referenced COLUMN, so five dependents
  arrived as eighteen and the notice claimed eighteen rebuilds.
- **MOVING A SERVING VIEW ONTO A DEEPER TABLE SILENTLY REMOVES ITS WINDOW.** `price_series`' daily
  arm had been fed by `security_price`, which the old resource only ever filled with a rolling
  ~400-day window. On `price_bar` it returns everything back to 1980: measured on AAPL the morning
  after, **275 rows → 11,528**, median 273 across every security. Nothing truncates — the app pages
  at 1000 and stops on a short page — it just makes **twelve sequential round trips to draw at most
  365 days**. Bounded on the clock, as a measured trade: a per-security anchor needs either a
  `group by` over 58 M rows per chart load or a `price_history_to` column, and buys **13 securities
  of 11,716** whose last bar predates the window. They keep the WEEKLY arm, which stays unbounded
  because it is what a 3Y/5Y chart reads.

## The universe lanes were built, deployed, and switched off (2026-09-20/21)

(The day's main subject is in [dagster.md](dagster.md#the-universe-lanes-were-built-deployed-and-switched-off-2026-09-2021).)

- **A SERVING VIEW WAS RE-POINTED ONTO A BASE NO RUNNING LANE FILLS, AND NOTHING REPORTED IT FOR
  THREE DAYS.** Migration `20260913100000` moved `market.untracked_listing` from `exchange_listing`
  (148,782 rows) onto `market.venue_listing`, which only the OpenFIGI sweep fills. The sweep had
  never run, so the view returned **0 rows**, the Markets search was dead, and `promote_listing`
  answered `unknown figi` for everything. A migration can only see that the table EXISTS. Before
  switching a view, check the lane's materializations, not its code — and note the whole failure is
  invisible to CI, to the migration tests, and to every count in the system.
- **FOUR CONTROL TABLES A REBUILT DATABASE HAS NONE OF**, up from two: `data_source` (24 in
  production), `index_scope` (73), `identifier_kind` (7) and `exchange` (59). `identifier_kind` is
  the sharp one — `security_identifier.kind_code` is a foreign key to it — and `exchange` is the
  quiet one: with no row the sweep's stage 2 falls back to an empty suffix and writes the BARE
  ticker as `provider_symbol`, filing an Australian listing as `BHP` rather than `BHP.AX`. All
  carry NOT NULL `name` columns.

## The symbology lane, able to fire at last, and two outages in lanes already live (2026-09-22..25)

(The day's main subject is in [dagster.md](dagster.md#the-symbology-lane-able-to-fire-at-last-and-two-outages-in-lanes-already-live-2026-09-2225).)

- **ENUMERATE A GROWING TABLE BY PROBING IT, NOT AGGREGATING IT — AND A SEMI-JOIN IS NOT A PROBE.**
  `security_return` was cancelled at `ingest_rw`'s **120 s** `statement_timeout` on 09-23 and 09-24,
  before one return was computed. `securities_with_bars` was a `group by` over `market.price_bar` —
  57.5M rows, 10 GB, 61 yearly partitions, and growing every night. `where exists` measured > 110 s,
  because the planner flattens it into a **Parallel Hash Semi Join over every partition**.
  `cross join lateral (… limit 1)` cannot be flattened, so it stays one primary-key probe per
  security, and bounding it by the window the run READS prunes 55 of the 61 partitions: **26 s** for
  11,760 securities (#72). The window is passed once to both queries, so excluding a security with
  no bar in it changes nothing. That was proven on a sixteenth of the universe: 733 securities in
  the same positions, 0 differing. Live: 246 s, 11,711 securities with returns, 103,338 periods,
  `collapsed 0`.

## Retiring for real, and a boot volume that grows in place (2026-09-25)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#retiring-for-real-and-a-boot-volume-that-grows-in-place-2026-09-25).)

- **A write into a view that became a view is dead code that still costs a provider call.**
  `security-refresh` recomputed one symbol's returns and upserted them into `market.performance`,
  which D2 made a view. The upsert could only fail, after a full history fetch. Grep the handlers
  for writes to every relation a cutover turns into a view.
- **THE SECTOR PAGE'S STOCK LIST WAS EMPTY FOR ABOUT TWO WEEKS, AND EVERY LATENCY PROBE PASSED.**
  `sector_constituents` answered `57014` to the app's own query: 14.2 s for Information Technology
  against anon's 3 s, so the page fell back to "No stocks yet".
  - **Cause:** a per-constituent `LATERAL` over `fund_holding_current`, whose per-fund `max(as_of)`
    aggregate over all of `fund_holding` the planner re-ran for each of 1,691 constituents (75M index
    reads). The N-PORT lane's growing history pushed it over; nothing in the view changed.
  - **Fix:** a `materialized` CTE, hash-joined: 129 ms, 0 rows different (muffin-deployment#391).
    This is the fifth occurrence of the lateral-per-row shape.
  - **The guard could not see it:** `check_anon_read_latency.py` timed eighteen reads and not this
    one, so it stayed green throughout. It was found by opening the page in a browser to verify
    something else.
  - **Rule:** a new page read gets a probe in that list in the same change.
  - **It also explained `data_defect`'s 53 s**, which reads this view whole: 0.68 s afterwards.
    The 09-12 note above guessed `performance` and ruled itself out without finding the real cause.

## The remainder of Phase 3, first night: a lane that had never run (2026-09-26)

(The day's main subject is in [dagster.md](dagster.md#the-remainder-of-phase-3-first-night-a-lane-that-had-never-run-2026-09-26).)

- **A migration touching `cron.job` must guard on `to_regclass('cron.job')`**, not with
  `exception when others`: the migration tests run on plain Postgres with no pg_cron, where even
  PLANNING a query that names it fails, and a swallow-everything handler would also hide a real
  failure on the node.

## Three statements past the 8-second ceiling, and an alert that could see none of them (2026-10-03)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#three-statements-past-the-8-second-ceiling-and-an-alert-that-could-see-none-of-them-2026-10-03).)

- **A TABLE THAT GROWS PAST A CEILING FAILS A STATEMENT THAT DID NOT CHANGE, AND THREE DID AT ONCE.**
  - `pending_statements` failed almost every `security-statements` run from 09-24. It counted all
    192,951 statement rows (354 MB) to learn two booleans per security, one aggregate run 12,055
    times. EXISTS plus a partial index returns the same 55 rows in 122 ms (muffin-deployment#398).
    **Ask a backlog question with EXISTS, never with a per-row aggregate over a growing table.**
  - `derive_segment_classification` has failed every daily `derive-classifications` run since
    09-27. That fix is Stage 5: from Dagster it runs as `ingest_rw`, with a 120 s timeout.
  - `derive_ttm` fails only at night (7 of 8 runs between 00:24 and 04:24 UTC), while the price
    sweep loads the database.

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

- **`market` STILL GRANTS `ingest_rw` DML ON EVERY NEW TABLE.** Legacy 206 set the default privilege
  for both schemas, and 207 revoked it for `ingest` only ("the worker may not rewrite its own
  instructions"). A new control table the worker reads needs an explicit revoke, which
  `the-directory-asks-each-question-once.sql` asserts. **No longer true since 2026-12-19:** `market`
  grants `ingest_rw` no write by default, and the tables a lane writes are listed in
  `market.worker_writes()` (§ "Taiwan's first rows…", below).
- **A WARM RE-RUN IS NOT A MEASUREMENT OF WHAT FAILED; `pg_stat_statements` IS.** The one-period
  check's query ran in 0.6 s from psql, yet failed through PostgREST. `pg_stat_statements` held
  PostgREST's own statement at **6,372 ms**: a cold cache, probing ~49,000 rows to return 1,000. It
  does not record cancelled statements, so its max is a floor. Now a rotating sixteenth of
  securities, 1.25 s cold.
- **PRINT POSTGREST'S ERROR BODY.** Both checks raised a bare `HTTP Error 500` for days. The body
  names the SQLSTATE in one line (`57014`), and a traceback drops it.

- **AN UPSERT WITHOUT A `where … is distinct from` REWRITES EVERY ROW IT IS GIVEN.** Stage 2 of the
  price lane publishes each partition from its whole raw file, which is right, and `writers.upsert`
  updates unconditionally, which made that a rewrite. The 10-06 night upserted **11.6 M bars for ~170
  k changes** (1,558 s of a 5,060 s night). `price_bar` had taken **202.6 M updates, 8.0 M HOT,
  against 59.5 M inserts** in 26 days: each row rewritten ~3.4 times to the same values, with the
  dead tuples and WAL that follow. No count reported it, because `written` counts rows sent, not
  rows changed ([note](../deferred/2026-10-06-every-night-rewrites-millions-of-unchanged-bars.md)).
  Since muffin-ingest#101 (rolled 2026-10-06 21:12 UTC) every `do update` carries
  `where (stored_row.…) is distinct from (excluded.…)`, and the I/O manager reports `changed`
  beside `rows`. **First night, 10-07:** `changed` 98,226 of 11.1 M rows sent, exactly the night's
  inserts plus updates (49,627 + 48,599), and no autovacuum on `price_bar` since. **The step time
  fell only 13%** (1,558 -> 1,352 s): the guard removes the write, not the reading, so stage 2
  still reads, normalises and sends every row.

## A database rebuilt from the repo (Stage 6, 2026-10-06)


muffin-deployment#422. Until then a node rebuild would have come back with a schema and nothing
else. Spec: [docs/specs/2026-09-26-finishing-the-universe-family.md](../specs/2026-09-26-finishing-the-universe-family.md).

- **A DUMP OF THREE SCHEMAS LOSES EVERYTHING THAT LIVES OUTSIDE THEM, AND SIX THINGS DID.** The
  2026-09-10 baseline was `pg_dump --schema-only --no-privileges --schema=market --schema=api
  --schema=ingest`. A database built from it lacked:
  - the two roles the legacy set created (cluster-wide), with their statement timeouts and
    `metrics_ro`'s `pg_monitor` membership (settings and memberships are on the role, not in any
    schema);
  - `pg_cron` (an extension), so every migration that schedules a job, guarded on `cron.job`,
    skipped without an error;
  - the 12 pg_cron jobs the legacy set scheduled (rows in the `cron` schema);
  - all 2,557 seeded control rows (`--schema-only`);
  - every privilege (`--no-privileges`), so anon read nothing and every function was executable by
    PUBLIC;
  - `index_scope`'s 73 rows, which a post-baseline migration had derived from the old
    `market.performance` table, empty on any new database. Its comment said "the assets re-assert
    them"; nothing does.

  **CI compared the baseline against the legacy reference with `--no-privileges` on the schema
  only, so every one of these passed for a month.** Each comparison saw only what it dumped.
- **AN "IS IT RECORDED?" GUARD IS ALSO TRUE OF AN EMPTY DATABASE.** Ansible marked the baseline
  applied whenever its history row was absent, which on a new node would have skipped the schema
  entirely. It now marks only when `market.security` exists.
- **CI's Postgres IS NOT PRODUCTION'S.** In `postgres:17-alpine` the `postgres` role is a superuser
  and there is no pg_cron, so CI cannot see a non-superuser failure or a skipped schedule. The
  faithful rebuild runs on the node in a throwaway `supabase/postgres:17.6.1.136` started with
  `-c config_file=/etc/postgresql/postgresql.conf`. The pinned CLI runs in a `debian:12-slim`
  container with `--network container:<db>`, as `run-cli.sh` does, against `127.0.0.1`, which the
  image's `pg_hba` trusts. Its `.temp/` is root-owned afterwards, so clean up with `sudo`.
- **Two builds of the same migrations differ in exactly eleven columns.** They hold the clock
  (`now()`, `current_date`) or a random id. This was measured by diffing the dumps of two CI builds
  eight days apart, and `compare_databases.py` excludes exactly those. The legacy set is frozen, so
  the list cannot grow.

## Phase 4 step 5: the schema, and a TTM wrong for 3,439 companies (2026-10-10)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#phase-4-step-5-the-schema-and-a-ttm-wrong-for-3439-companies-2026-10-10).)

- **A grant to run a function must also cover the functions it CALLS.** `ingest_rw` needed EXECUTE on
  `source_priority`, which both derive functions call inside their upserts. Granting the two alone
  would fail on the first conflict. Found by reading the bodies; proven by a test that runs both as
  `ingest_rw`.

## Phase 4 step 6: the company lane (2026-10-11..13)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-4-step-6-the-company-lane-2026-10-1113).)

- **psycopg 3.3.6 SENDS A `str` UNTYPED**, so `INSERT … VALUES` coerces it to the target column
  (no `::jsonb` needed), while `UPDATE … FROM (VALUES …)` has no target and types it `text`:
  `uuid = text` then has no operator. `writers.update_existing` casts every value.

## Stage 0's reader switch, and what a pending deploy changes (2026-10-16)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#stage-0s-reader-switch-and-what-a-pending-deploy-changes-2026-10-16).)

- **Count who a switch moves before shipping it.** Over the 12,006 securities with a recent bar:
  11,109 unchanged, 493 change quote currency (Hong Kong lines labelled CNY or USD, Kuwait in fils,
  Tel Aviv in agorot), 150 gain one, 248 lose it (238 London). The newest bar's label against
  `security.currency_code`, one primary-key probe per security, answers it in seconds.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

- **EVERY P/E CHART TIMED OUT FOR ANON FROM THAT DEPLOY UNTIL THE NEXT DAY.** `security_ratio_series`
  computed its metric spans with `lead()` over all of `security_metric`. A filter cannot pass a
  window that does not partition by its column, so drawing AAPL's 271 bars meant reading 1,316,977
  metric rows and sorting 738,608 to disk: 6.4 s warm and 15 s cold, against anon's 3 s.
  - The shape was as old as the view. #428's fiscal-year fallback (an anti-join probed 616,179 times
    a read) and the night's TTM re-derivation (~250,000 rows) took it past the ceiling.
  - My post-deploy latency probe found it 25 minutes after the deploy, and market-verify failed on it
    the next morning, its only failure.
  - **The fix (muffin-deployment#437):** the spans join `symbol_security` (one row per security) and
    partition by the symbol too, and the join to the bars matches on it. Postgres then pushes the
    filter below the window: 71 ms daily, 153–346 ms weekly.
  - A LATERAL per security was tried first. It was right for daily, but took 4.6 s weekly: a
    misestimate re-ran the window once per weekly bar.
  - **A key a serving view is read by must be in every window's `PARTITION BY` on the path, AND in
    the join that carries the filter to it.** Mutations proved each half is needed on its own.

## The company lane's first day, and two TTM rules it exposed (2026-10-18)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-company-lanes-first-day-and-two-ttm-rules-it-exposed-2026-10-18).)

- **THE STATEMENTS READ IS THE LAST SERVING VIEW STILL ON `security_symbol`, AND IT GROWS WITH THE
  ROTATION.** `security_statement_current` joins the LATERAL view rather than the indexed
  `symbol_security`, so one symbol's income statement scans every income row (80,619) and every
  security (27,977). 407 ms on the server warm, 0.65–0.85 s as anon, 1,993 ms in the guard right
  after a deploy, while the company lane adds ~44,600 statement rows a day until 10-24. The fix is
  #437's and migration 102's: muffin-deployment#447, the same evening. **Correction: the swap changes
  no rows.** `security_symbol` already excludes a security with no symbol, and `symbol_security` is
  its rows with a symbol, one per security (12,402 = 12,402, 0 differing). Only freshness differs.

## Step 9: the Yahoo company family leaves the edge (2026-10-18)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#step-9-the-yahoo-company-family-leaves-the-edge-2026-10-18).)

- **MOVING A VIEW ONTO A MATVIEW TURNS ITS TESTS INTO SNAPSHOT TESTS, AND ONE OF THEM PASSED ON
  NOTHING.** Rows a test inserts are invisible to `symbol_security` until it is refreshed.
  `a-figure-is-labelled-by-the-filing.sql` failed loudly. `the-gate-must-see-the-effective-country.sql`
  kept passing, because it asserts that no row disagrees, and an empty view has no row to disagree.
  **A check phrased as "no row is wrong" needs a floor ("the rows I expect are there")**, proven by
  running it against the empty case. Both now refresh, and the second has the floor.

## The company family's handlers leave (2026-10-24)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#the-company-familys-handlers-leave-2026-10-24).)

- **The extractor numbers bundle files in dependency order**, so dropping eight views renamed 49
  files after 0077. Compare an old and new bundle by object name (strip the `NNNN-` prefix) to see
  the real change.
- **A contract migration can be dry-run on production**: `begin`, `set local lock_timeout = '5s'`,
  the migration, the proving queries, `rollback`. It found that `pending_management` never had a
  `backlog_negative_cache` row, which a fixture database could not have said.

## Phase 5 step 2a, and a stall that was waiting for the label pass (2026-10-25)


muffin-deployment#463. Spec: [docs/specs/2026-10-24-sec-family.md](../specs/2026-10-24-sec-family.md), *As built*.

- **A `do update` GUARDED BY `is distinct from` ALSO HIDES THE ABOVE.** The new function got through
  the same page because the twins' values were equal, so the first update changed nothing and the
  second found no modified row. A guard that removes a failure by accident is not a fix. The fixture
  gives the twins different values.
- **A DRY RUN OF AN INDEX BUILD TIMES IT FOR THE DEPLOY.** `security_statement_provider_key` took
  8,075 ms under a SHARE lock (it holds writes, not reads), so it has its own migration. In the file
  that adds columns, it would have held ACCESS EXCLUSIVE, which blocks the app's statement reads,
  for those 8 seconds.

## Tiingo retires, Arca stops vouching, and the statement key carries the provider (2026-10-25 evening)


muffin-deployment#464 (Tiingo), #465 (Arca), #466 (Phase 5 step 2b); muffin-ingest#126, #127, #128.

- **THE FIRST REPLAY PASS RE-CREATES A VIEW YOUR MIGRATION DROPS, SO TESTS THAT READ IT PASS THERE.**
  The bundle step re-applies the stale `schemas/` files, and the dropped view is one of them. Two
  tests reading `pending_statements` passed on the first pass and failed only on the second, after
  the regenerated bundle was copied back. When a migration drops an object, grep `tests/` for it
  before trusting a first pass, and always run the second.
- **`add constraint … primary key using index` IS A CATALOGUE CHANGE ONLY WHEN EVERY COLUMN IS ALREADY
  NOT NULL.** Measured on production, rolled back: 0.4 s for the swap, against 11.3 s to validate the
  new CHECK. The validate therefore has its own file, where it holds only SHARE UPDATE EXCLUSIVE.

## Promotion waves: the directory names lines, Yahoo decides which are companies (2026-10-26)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#promotion-waves-the-directory-names-lines-yahoo-decides-which-are-companies-2026-10-26).)

- **THE PLANNER'S ESTIMATE OF A FILTERED GROUP-BY CAN BE OFF BY 100x, AND THEN A JOIN BACK TO THE
  ROWS IS A NESTED LOOP OVER ALL OF THEM.** The candidate view first aggregated the lines per class
  (`bool_or`, `count(distinct …) filter`) and joined the classes back to the lines. The planner
  estimated 120 classes past the filter where there were ~12,500, and scanned 115,141 lines once per
  class: over 180 s, cancelled. Window aggregates over the share class read the lines once, in
  0.48 s. A window cannot count distinct values, so "one country" is `min(country) = max(country)`.
- **A TEMP TABLE IN A FUNCTION BELONGS TO THE ROLE THAT CREATED IT.** The wave staged its rows in
  `create temp table … on commit drop` and dropped any left over at the start. A guard calling it
  as a superuser and then as `ingest_rw` in one transaction failed with `must be owner of table
  wave`. Data-modifying CTEs do it in one statement and need no table: each runs to completion
  whether the outer query reads it or not, and foreign keys are checked at the end of the statement.

## Phase 5 step 4, and a week of red market-verify (2026-10-29)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#phase-5-step-4-and-a-week-of-red-market-verify-2026-10-29).)

- **A COLUMN THAT RECORDS WHEN, NOT WHAT, MUST NOT DECIDE AN UPDATE.** Company facts are a filer's
  whole history re-read whenever it files; an `as_of` compared like a value would rewrite every
  unchanged statement on each re-read, and `security_statement`'s trigger re-queues a row for the
  derivation whenever `as_of` moves. `writers.upsert(compare=[...])` names what decides.

## Phase 5 steps 6-7a: parity, and two things not to turn on yet (2026-10-30)

(The day's main subject is in [dagster.md](dagster.md#phase-5-steps-6-7a-parity-and-two-things-not-to-turn-on-yet-2026-10-30).)

- **A SECOND WRITER BESIDE THE FIRST NEEDS THE SERVING VIEW TO PICK BEFORE IT WRITES — the sectors'
  lesson, met again.** The Form 4 lane writes `insider_trade` beside the edge, and
  `security_insider_summary` counted every row, so step 6's three live days had already doubled
  Park National's 90-day buys (20 for 10) in the app, and the backfill would have doubled 1,514
  securities. The view now counts an edge row only on a filing day the lane has collected none
  of, judged across ALL securities: openbb can date a filing the day before SEC's index does, so
  a per-security test counts that filing twice (muffin-deployment#478). **Before a lane writes a
  table another writer fills, read every view that counts it.**

## The CIK grid (2026-11-01)

(The day's main subject is in [dagster.md](dagster.md#the-cik-grid-2026-11-01).)

- **A TABLE ONE LANE GROWS CAN BREAK A QUEUE IT DOES NOT WRITE.** The grid took `security_filing`
  from ~250,000 rows to 1,175,000 and wrote no DART or NSE filing. Even so, the planner's estimate
  for the 6,518 DART filings fell to 15, and `pending_kr_segments` switched to a nested-loop join
  over fund holdings: 260 M rows filtered, 19.5 s against the 8 s PostgREST ceiling, for an EMPTY
  queue. Two edge resources failed every run from that afternoon. Before a backfill multiplies a
  shared table, time every view that reads it.

## A gate that runs whenever GitHub gets to it (2026-11-03..04)


market-verify failed on 11-02, 11-03 and 11-04, with four causes, three of them consequences of the
CIK grid. Fixed in muffin-deployment#487 and the `sector_constituents` migration that followed.

- **AN `order=` ON A COLUMN NO INDEX SERVES IS A FULL SCAN, AND IT GROWS WITH THE TABLE.** Two
  guards read "the newest rows" of `security_metric` by `fetched_at`. The grid took the table to
  6.8 M rows, so each read became a parallel sequential scan (0.77 s warm) and answered HTTP 500 at
  `service_role`'s 8 s ceiling under load. Sampling by lower bounds on `security_id` reads through
  the primary key in 3-52 ms and still rotates by day (#487). The same rule as offset paging
  (10-29): **a guard's read must be cheap by construction, not by the table being small**.
- **A WHOLE-VIEW READ PAYS FOR EVERY PER-ROW LOOKUP THE PAGE READ HIDES.** `data_defect` reads
  `sector_constituents` whole. Its per-constituent industry `LATERAL` cost 390 ms there (13,058
  loops) while the sector page, filtered to one sector, read in 153 ms. Same shape as #391, in the
  same view: 1,323 -> 218 ms whole, 0 rows different, once the industry was one hash-joined CTE.

## The SEC history loaded (2026-11-07)


The whole grid was re-parsed for computed quarters, all 81 insider quarters were loaded, and every
Form 4 day since 04-01 was collected. Records: the SEC spec's *Step 8* sections of 11-07.

- **A BULK LOAD INTO A TABLE SLOWS ITS INDEX-ONLY SCANS FOR MONTHS.** Autovacuum's insert trigger is
  1,000 + 0.2 × reltuples, so the threshold rises with the load itself. `insider_trade` went from 0.75 M
  to 5.41 M rows. 926,730 rows inserted after the last autovacuum have no visibility-map bits, and the
  next autovacuum needs ~1.08 M more. The daily lane adds 1,000-2,000 rows a day. Every index-only scan
  then reads the heap for those rows. `coverage_current`'s `select distinct security_id from insider_trade`
  went from 0.6 s to the largest node in a 25-68 s plan. Before a load that multiplies a table, set
  `autovacuum_vacuum_insert_scale_factor` on it, or plan the vacuum.

## Step 10, a narrower gate, and analyst actions from Yahoo (2026-11-08 evening)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#step-10-a-narrower-gate-and-analyst-actions-from-yahoo-2026-11-08-evening).)

- **"NO BETTER ROW EXISTS" AS AN ANTI-JOIN IS QUADRATIC WITHIN AN ENTITY; AS A WINDOW IT IS LINEAR.**
  `not exists (… same company, higher priority)` checked every pair of a company's rows and called
  `source_priority()` for each: AAPL took 147-168 ms as anon. `max(priority) over (partition by
  security_id)`, with `data_source` joined, took 1.1-1.8 ms, and the filter still reached the
  primary key below the window.

## An outflow is stored negative (2026-11-08 night)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#an-outflow-is-stored-negative-2026-11-08-night).)

- **A FILTER THE VIEW CANNOT PUSH DOWN COSTS WHAT THE VIEW READS, NOT WHAT THE QUERY RETURNS.**
  market-verify failed inside the SEC tick on 11-09 (`57014`). `security_metric_series` clusters a
  fiscal period across all of a security's metrics, so `metric_code=eq.revenue` stays above its
  windows. A sixteenth of ids read 128,739 annual rows to return 1,000 revenue points (4.1 s cold,
  over 8 s under load). Only the `security_id` range pushes down, so the sample is now a 256th
  (muffin-deployment#509). Size a guard's slice by the rows behind the view's windows.

## The SEC re-read, a row group, and the half-year repair (2026-11-14 evening)

(The day's main subject is in [dagster.md](dagster.md#the-sec-re-read-a-row-group-and-the-half-year-repair-2026-11-14-evening).)

- **A REPAIR MUST USE THE RULE THE LANE WILL APPLY NEXT, NOT THE RULE THE MEASUREMENT USED.** The
  half-year note measured classes per statement; the lane's `cadence` reads a company's period ends
  across all its statements. For 8 securities they disagree, and a per-statement repair would have
  been undone at the lane's next visit. Before writing a one-shot, read the lane code that will
  write those rows next.
- **RE-FILE BY INSERT AND DELETE WHEN A TRIGGER WATCHES THE DELETE.** Changing `period_type` by
  update fires neither `security_statement_retract` (delete) nor the requeue trigger (which watches
  `data` and `as_of`), so the quarter metrics would have stood beside a row that no longer says
  quarter. Insert the new row and delete the old one, so both triggers do their work.
- **A WHOLE-VIEW JOIN ON `security_statement_current` HUNG PAST 120 s; THE APP'S OWN FILTER TAKES
  MILLISECONDS.** Joining the view to `symbol_security` for four symbols never returned, while
  `where symbol = '…'` returned at once. Read a serving view the way the app reads it.

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **`EXPLAIN` IN A READ-ONLY TRANSACTION CHECKS A WRITER'S SQL AGAINST THE REAL TABLE.** It plans a
  DML statement without running it. The macro lane's upsert and windowed retraction were checked
  that way, beside a parity that counted what stage 2 would write: 2,146 of 2,147 points identical,
  no inserts, 18 retractions of weekend bars Yahoo no longer returns.

## Phase 6b's contract, and two more ways a cover misdates a report (2026-11-25)

(The day's main subject is in [providers-and-cache.md](providers-and-cache.md#phase-6bs-contract-and-two-more-ways-a-cover-misdates-a-report-2026-11-25).)

- **A DATABASE COMPARISON BUILT FROM AN OLDER POINT STILL HAS THE TABLES YOU DROPPED.**
  `compare_databases.py` compares the legacy build with the baseline build, both from before the
  later migrations. So a table those migrations drop still exists on both sides, with its
  clock-valued columns. Removing `earnings_history_cursor` from its `VOLATILE` list (because the
  table was gone) failed #542's migrations job. The entry stays for as long as the frozen builds
  hold the table.
- **A STALE VISIBILITY MAP MAKES AN INDEX-ONLY SCAN READ THE HEAP.** `muffin-coverage` passed its
  300 s bound on two evenings. Its presence flags are index-only scans over update-heavy tables,
  and `security_filing` made 610,736 heap fetches in 1.24 M rows: 122.8 s cold. After a hand
  `VACUUM` (11 s) the same scan made 71 heap fetches and took 0.26 s. Autovacuum's default 20%
  scale factor waits for 250,000 dead tuples on a table that size. #541 sets 2% on five tables.
  Before rewriting a slow presence scan, read `Heap Fetches` in its plan.

## EDINET goes live, and one regulator per company (2026-11-27)

(The day's main subject is in [reading-reports.md](reading-reports.md#edinet-goes-live-and-one-regulator-per-company-2026-11-27).)

- **`could not resize shared memory segment … No space left on device` IS `/dev/shm`, NOT THE
  DISK.** The database container's `/dev/shm` is 256 MB, and a parallel hash join keeps its table
  there. A whole read of a view holding three concurrent parallel hashes of `security_filing`
  failed with it; the disk was not involved.
- **A VIEW JOINED INTO A CTE CAN COLLAPSE THE ROW ESTIMATE AND FLIP THE JOIN, SO FILTER AFTER THE
  WINDOWS.** Choosing each company's regulator through a shared view joined into
  `security_segment_current`'s `newest` made the planner estimate `newest` at 1 row and put the
  whole of `security_segment_latest` on the inner side of a nested loop. The plan was found by an
  EXPLAIN of the whole read, which is the spine's refresh. A window over the pivoted rows with the
  filter applied last kept the old plan's shape (cost 757k against 752k) and the per-security
  pushdown (6.4 ms). **EXPLAIN the whole read of a serving view as well as the app's
  per-security one**: they are different plans, and only the first breaks the spine.

## Europe's segment note (2026-11-28)

(The day's main subject is in [reading-reports.md](reading-reports.md#europes-segment-note-2026-11-28).)

- **POSTGRES READS `\b` AS A BACKSPACE, NOT A WORD BOUNDARY** (`\y` is the boundary). The reader's
  member patterns are Python regexes, so a SQL count of "members matching a place pattern" over
  `segment_note_rule` returned nonsense. Measure Python patterns in Python, over the gate's output.

## What the edge held, and a stale page that deleted quarters (2026-12-05)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#what-the-edge-held-and-a-stale-page-that-deleted-quarters-2026-12-05).)

- **A CONTRACT'S COVERAGE CONDITION MUST BLOCK THE DROP, NOT BE LISTED BESIDE IT.** Phase 5's
  decision 12 deleted the edge's frozen `sec` rows "once company facts cover their periods". On
  12-04 they did not (255 periods; BlackRock 2008-2021), and the 12-07 drop stayed scheduled. The
  user's rule since: nothing the edge wrote goes until a Dagster lane is shown to reproduce it.

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

(The day's main subject is in [reading-reports.md](reading-reports.md#taiwans-first-rows-a-classification-past-its-ceiling-and-a-worker-that-writes-only-its-lanes-tables-2026-12-1419).)

- **A DERIVATION THAT CAN CHOOSE FEW AXES MUST NOT READ THEM ALL.** `derive_segment_classification`
  grouped all 1.2 M partition-1 annual rows to find each axis's newest period. It then kept 213 of
  24,461 groups: an axis is chosen only if it holds a member mapped to a node. That took 62 s
  against `ingest_rw`'s 120 s, and it failed once, on 12-17. Starting from the mapped pairs takes
  3.8 s and writes the same rows (muffin-deployment#600). **The guard counts the rows the function
  reads** (`pg_stat_xact_user_tables`, with sequential scans off), since on a fixture both forms
  finish in milliseconds.
- **DENY BY DEFAULT: THE INGEST WORKER WRITES ONLY WHAT A MIGRATION GRANTS IT** (the user's
  decision, 2026-12-19, muffin-deployment#602).
  - Until then `ingest_rw` could write 153 `market` tables. They included `segment_parser`, so a
    lane could raise its own version and stamp old reads as current, and the segment vocabulary.
  - `market.worker_writes()` names the 46 tables the lanes write. Every other write is revoked,
    and so is the default privilege legacy 206 set.
  - **A lane that writes a new table needs a row in `worker_writes()` and its grant, in the same
    migration.** Otherwise its first write fails with `permission denied`.
  - The list was enumerated from the code: writer calls (by AST), the I/O manager's asset tables,
    raw SQL, and the invoker functions and trigger the worker reaches. `pg_stat_statements` could
    not settle it: it had evicted entries 39,817 times, and held no write by `ingest_rw` to
    `security_filer`, which the registries do write.

## The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-reader-gap-fixes-and-four-ways-a-gate-misleads-2026-12-2021).)

- **`supabase db push` REFUSES A MIGRATION DATED BEFORE THE NEWEST ONE APPLIED, AND CI CANNOT SEE
  IT.** The ESEF and China migrations were written on 12-20 before #608's `20261220200000`
  deployed; the deploy of 12-22 failed with nothing applied (`Found local migration files to be
  inserted before the last migration on remote database`). CI applies the set in order on a fresh
  database, where the order is fine. Renamed past it (muffin-deployment#612), and `quality.yml` now
  fails a PR adding a migration not dated after the base branch's newest. **Date a migration when
  its PR is opened, not when the branch is started.**

## Two hourly jobs, one slot, and three savings that were cache (2026-12-25)


muffin-deployment#631, muffin-ingest#299. Notes: `docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md`
and `docs/deferred/2026-09-16-sql-pool-run-granularity-blocks-every-lane.md`.

- **RUN A TIMING TWICE, BOTH WAYS ROUND, BEFORE CALLING IT A SAVING.** Three candidates looked good and
  were the cache: the second of two queries over one index took 0.7 s because the first had just read it
  (17 s cold), and a probe per security was no faster than the read it replaced once both were warm.
  `explain (analyze, buffers)` settles it: compare pages read, not milliseconds. The two that held read
  12 and 14 times fewer.
- **A LOOKUP PER SERVED ROW IS THE FIRST THING TO SEEK IN A SLOW WHOLE-VIEW READ, a sixth time.** Three
  LATERALs over 72,355 rows were 115 s of 150. Folding them into the pivot (`array_agg … filter`) kept
  every row and column, and the single-company read got faster too.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **TIME THE EXACT TEXT OF A QUERY.** A rewrite of the two-regulators check was fast when I ran its core and
  slow as shipped, because the outer `order by` changed the plan. It had been pushed before being timed.

## The names a company uses, and three checks that were wrong (2026-12-29)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-names-a-company-uses-and-three-checks-that-were-wrong-2026-12-29).)

- **SWAPPING A TABLE FOR A VIEW CHANGES THE PLAN OF EVERY FUNCTION THAT READS IT.** `apply_cik_map` gets SEC's map as one
  jsonb value, which Postgres takes for one row, so over the new `market.listing` it compared 10,317 tickers with 19,853
  lines one by one. No test is large enough to show it. After such a swap, time each weekly job that joins it.

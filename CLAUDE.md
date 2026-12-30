# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

This is the **umbrella repo** for **Muffin** — a multi-agent stock-analysis system built on LangGraph
(a council of investor personas, criteria-driven analysis, deep research, and a trading-decision
pipeline). It contains almost no code of its own: its job is to **pin the eight component repos
together as git submodules** and ship the cross-cutting deploy runbook ([README.md](README.md)).

Deployed on **Oracle Cloud Always-Free** (single ARM `A1.Flex` node, single-node Docker Swarm) behind
**Traefik** (Let's Encrypt via Cloudflare DNS-01) + **Cloudflare Access**. Live: Expo app →
`muffin.rafiki.guru`, legacy chat UI → `muffin-chat.rafiki.guru`, API → `muffin-api.rafiki.guru`
(all behind Access).

## Submodules

Each submodule is its own GitHub repo and the source of truth for its own area. **Read the linked
docs before working inside a submodule** — do not re-derive that detail here.

| Submodule | What it is | Image | Where to read |
|---|---|---|---|
| `muffin-agent` | The LangGraph agent — 4 deployed graphs + persona council, criteria analysis, deep research, trading-decision pipeline | `ghcr.io/gururafiki/muffin-agent` | **[muffin-agent/CLAUDE.md](muffin-agent/CLAUDE.md)** (exhaustive) + `muffin-agent/docs/`, `muffin-agent/.claude/skills/` |
| `muffin-deployment` | Terraform + Ansible + Swarm stack + service configs + deploy CI + local-dev compose | — | [muffin-deployment/README.md](muffin-deployment/README.md) |
| `openbb-mcp-docker` | OpenBB MCP server (market data), arm64 build | `ghcr.io/gururafiki/openbb-mcp-docker` | [openbb-mcp-docker/README.md](openbb-mcp-docker/README.md) |
| `muffin-ui` | Expo/React Native client (Web/iOS/Android), Expo-web static SPA + nginx `/api` proxy, arm64 build — served at `muffin.*` | `ghcr.io/gururafiki/muffin-ui` | [muffin-ui/README.md](muffin-ui/README.md), [muffin-ui/ROADMAP.md](muffin-ui/ROADMAP.md) |
| `agent-chat-ui-docker` | Legacy chat UI (Next.js, same-origin `/api` proxy), arm64 build — served at `muffin-chat.*` | `ghcr.io/gururafiki/agent-chat-ui-docker` | [agent-chat-ui-docker/README.md](agent-chat-ui-docker/README.md) |
| `nuq-postgres-docker` | arm64 rebuild of Firecrawl's `nuq-postgres` queue DB | `ghcr.io/gururafiki/nuq-postgres-docker` | [nuq-postgres-docker/README.md](nuq-postgres-docker/README.md) |
| `langchain-opensandbox` | OpenSandbox backend for LangChain deep agents (MIT) — extracted from `muffin-agent` 2026-08-08 and shared with the community. **A library, not a service**: no image, no deployment, nothing in the Swarm stack. `muffin-agent` depends on it. | — (PyPI) | [langchain-opensandbox/README.md](langchain-opensandbox/README.md) |
| `muffin-ingest` | Everything that collects and refreshes market data: the ingestion library and the Dagster project over it (providers, parsers, facets, assets). **AGPL-3.0**, not GPLv3, because `openbb-core` is AGPL and is imported in-process rather than called over HTTP. One image runs all three Swarm services (code location, daemon, webserver). Added 2026-09-09. | `ghcr.io/gururafiki/muffin-ingest` | [muffin-ingest/README.md](muffin-ingest/README.md) |

**The detailed agent architecture (MuffinAgentBuilder, middleware stack, the persona/criteria/research/
trading-decision graphs, memory routes, testing rules) lives in [muffin-agent/CLAUDE.md](muffin-agent/CLAUDE.md).**
This umbrella file only covers the cross-submodule picture.

## Runtime architecture (cross-submodule)

- **Image supply chain:** each `*-docker` submodule builds its **own arm64 image in CI** and pushes to
  GHCR. `muffin-deployment` references those `ghcr.io/gururafiki/*` tags in its Swarm stack — it builds
  nothing itself. ARM64 is mandatory (the Oracle node is aarch64); upstream amd64-only images can't
  schedule there, which is why `nuq-postgres-docker` exists at all.
- **Request path:** Cloudflare (DNS + Access) → Traefik → a UI that proxies `/api` → `langgraph-api`
  (the `muffin-agent` image). Two UIs are exposed: the Expo app (`muffin.*`, `muffin-ui`) and the
  legacy chat UI (`muffin-chat.*`, `agent-chat-ui`); plus the LangGraph API (`muffin-api.*`).
- **Private overlay (none externally exposed):** `openbb-mcp` (the agent's market tools), Firecrawl
  (api/mcp/playwright/redis/rabbitmq + `firecrawl-postgres` = `nuq-postgres`), `searxng`, `opensandbox`,
  `langgraph-redis`, `http-cache`, and `muffin-ingest` with Dagster's daemon and web server. See `muffin-deployment/stack/docker-compose.yaml` for the
  full stack + per-service memory budget.
- **`langgraph-postgres` is no longer rendered post-cutover.** It is wrapped in
  `{% if not use_supabase_db %}` (the stack template's only Jinja control block); with
  `USE_SUPABASE_DB=true` it simply isn't in the stack, freeing 1 GB. Its `langgraph-data` volume is
  still declared on purpose, so flipping the flag back is a real rollback.

## The market-data path (providers → Dagster → Postgres → the app)

```
providers ──http-cache──► muffin-ingest (Dagster) ──► raw Parquet: the provider's answer, kept whole
                                                 └──► market.* tables ──► views ──► PostgREST ──► muffin-ui
```

**One system collects and refreshes everything: Dagster, in `muffin-ingest`** (since 2026-12-27). Until then a Supabase
edge function did (`market-refresh`, with `refresh_log`, a pg_cron rotation and `openbb-api` behind it). Nothing calls
it now, and it leaves the stack from 2027-01-03
([note](docs/deferred/2026-12-27-the-edge-function-leaves-after-a-quiet-week.md)). **Many lessons below were learned on
it and name its parts; the rule usually still holds, the part does not exist.** What it looked like is kept in
[docs/history](docs/history/2026-08-09-the-market-data-path-through-the-edge-function.md).

- **A family is a folder** under `muffin-ingest/projects/muffin-ingest/src/muffin_ingest_dagster/defs/`: `prices`,
  `indices`, `fx`, `companies` (Yahoo), `sec`, `segments` with one regulator each in `registries`, `edinet`, `esef`,
  `mops`, `hkex` and `cvm`, `discovery` (funds and exchanges), `symbology`, `promotion`, `earnings`, `news`, `macro`,
  `industries` (Wikidata) and `serving` (the tables the app reads that are computed ahead). To add or change one, load
  `dagster-ingestion-best-practices`; to run one, `muffin-dagster-operations`.
- **Reads have no API server in the path.** `market.*` is a Postgres schema exposed through PostgREST, which *is*
  `supabase-rest`. Adding an endpoint is adding a table or a view, not code. The app reads with the public key, which has
  a 3-second limit: time a new read as that role (`muffin-schema-change`).
- **What pg_cron still runs is only the sampling of numbers for Grafana**, and its clean-up. No data comes from it.
- **finviz and yfinance need no key.** `equity/compare/groups` (sectors) is finviz-only and **US-listed only**: do not
  relabel it as global.
- **FMP's free tier is per SYMBOL, not just per endpoint.** AAPL and MSFT answer while NEE, PLD, BHP and SAP get 402.
  **Probe an endpoint with symbols you expect to FAIL, not just the obvious mega-caps.**
- **Classification data is server-owned and editable.** Memberships upsert `do nothing` so a redeploy cannot revert a
  Studio correction; schemes, groups and countries upsert `do update`. `market.instruments.sector_id` is a CURATED
  placement kept next to the fetched `provider_sector`, for the same reason. `WorldMap` takes a resolved `Scheme`, not
  an id.
- **Hong Kong has no SVG path in `world-geo.ts`** despite being modelled and drillable, so anything iterating
  `WORLD_GEO` alone silently drops it: the seed generator unions the map ISOs with `COUNTRIES`.
- **A security's symbol at a provider is not always its ticker** (NESN is `NESN.SW` at Yahoo), and Yahoo answers a wrong
  one with an empty 200. `security_provider_symbol` holds the difference; `symbology` fills it.
- **Chart windows anchor on the LAST BAR, not `Date.now()`.** Wall-clock in render is impure and React Compiler rejects
  it; anchoring on the data also means a stale series draws a full month instead of shrinking toward empty.
- **A quoted `numeric` would drop every row.** PostgREST sends `numeric` as a JSON number (measured), so `z.coerce` in
  the client schema is a guard, not a fix for a live bug. `smoke-market.mjs` feeds quoted values to keep it honest.
- **Anything not live stays badged SAMPLE**, and live values show age and source. A list never mixes the two: a sector
  with no server row shows no number rather than an authored one.
- **`priced = false` is not the same as "no data".** Cash and bond yields have no meaningful price return, so they render
  with no number. Showing a 10Y yield move as "+4.1%" would read as a gain.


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

## Working with submodules (the umbrella's core workflow)

```bash
# Clone everything (the --recurse-submodules is required)
git clone --recurse-submodules git@github.com:gururafiki/muffin.git

# Pull latest of every submodule
git submodule update --remote --merge

# Make a change INSIDE a submodule: commit + push it in the submodule's own repo FIRST,
# then return to the umbrella and pin the new commit:
git -C muffin-agent checkout main           # submodules can land in detached HEAD after clone/update
#   ... edit, commit, push inside muffin-agent ...
git add muffin-agent && git commit -m "bump muffin-agent"   # pins the new submodule commit here
```

Gotchas: a fresh checkout leaves submodules in **detached HEAD** — `git checkout main` inside the
submodule before committing. A change isn't live until it's (1) committed/pushed in the submodule,
(2) its image is rebuilt by CI (for the `*-docker` repos / `muffin-agent`), and (3) the new commit is
pinned here and deployed. The umbrella tracks a specific commit per submodule, not a branch.

## Commands

### Deploy — `muffin-deployment` (one `terraform apply` provisions infra AND runs Ansible)

```bash
cd muffin-deployment/stack
cp config.example.yml config.yml && cp secrets.example.yaml secrets.yaml   # domain, image refs, models, secrets
cd ../terraform && cp muffin.tfvars.example terraform.tfvars               # OCI + Cloudflare + key paths
pip install ansible-core && ansible-galaxy collection install cloud.terraform
terraform init && terraform apply        # VM + Cloudflare DNS/Access + Swarm + the full stack
# then in Cloudflare: SSL/TLS -> Full (strict)
```

Terraform itself runs Ansible (via the `ansible/ansible` provider + `cloud.terraform` dynamic
inventory — there is **no** `generate_inventory.sh`). State lives in OCI Object Storage via the
S3-compatible backend, so CI and local runs share state. CI deploy: the `Deploy to Oracle Cloud`
workflow (`workflow_dispatch`). Full runbook + remote-state env vars: [muffin-deployment/README.md](muffin-deployment/README.md).

### Local development — agent + infra

```bash
# One-time: compose reads env_file at PARSE time, so a missing .env breaks every
# command — including the three services below, which need no secrets.
cd muffin-deployment
cp compose/.env.example compose/.env
cp config/firecrawl/.env.example config/firecrawl/.env

# Infra services the agent depends on (run from muffin-deployment/compose):
docker compose up -d openbb-mcp firecrawl-mcp searxng

# Then develop the agent. Easiest path (VSCode): press F5 on "LangGraph Dev Server (Debug)" —
# docker compose brings up infra + chat UI, `langgraph dev` runs on the host under debugpy,
# UI at http://localhost:3000 routes to it, breakpoints fire in muffin-agent/src on every request.
```

Set `MEMORY_DEBUG_USER_ID` in the dev stack so agents that need `/memories/` don't raise
`MemoryUnavailableError` against clients (like agent-chat-ui) that don't populate `user_id`.

### Agent build / test / lint — run inside `muffin-agent`

These are documented in [muffin-agent/CLAUDE.md](muffin-agent/CLAUDE.md); the essentials:

```bash
cd muffin-agent
pip install -e ".[dev]"            # runtime + dev deps
pytest                             # all tests   (pytest -m unit | -m integration | <path> for subsets)
ruff check src/ tests/ && ruff format src/ tests/
mypy src/
```

CLI entrypoints (`muffin = muffin_cli.main:main`): `muffin decide`, `muffin criteria-analyze`,
`muffin research`, `muffin persona`, plus the specialist signals — all require the local MCP/infra
stack above.

## Deployed LangGraph graphs

`muffin-agent/langgraph.json` registers the graphs LangGraph Platform serves (Python 3.13, auth via
`auth.py`): `stock_evaluation`, `criteria_analysis`, `research`, `council`, `trading_decision`. Adding/changing a
deployable graph is a `muffin-agent` concern — see its CLAUDE.md (every registered graph requires an
integration test, enforced by the suite).

## Calling the deployed API

Full runbook (auth layers, token recipe, gotchas): **[README.md → Calling the deployed API](README.md#calling-the-deployed-api)**.
The three facts worth not re-deriving:

- **The API reference is `muffin-api.<domain>/docs`, never `muffin.<domain>/api/docs`.** The latter
  renders but cannot execute anything: langgraph-api inlines a spec with **no `servers` key**, so the
  client resolves against the page origin and misses the `/api` prefix nginx strips. It fails
  *silently* — the wrong URL returns `200 text/html` (the SPA shell). Patching it was designed and
  deliberately dropped (`muffin-ui/docs/superpowers/specs/2026-08-03-api-docs-base-url-design.md`);
  don't re-propose it without reading that spec.
- **Two auth layers, distinguishable by status code.** Cloudflare Access is the perimeter (SSO cookie
  or `CF-Access-Client-Id`/`-Secret`); `muffin-agent/auth.py` is the identity. Reads are open;
  create-thread / start-run need `Authorization: Bearer <Supabase **user** access token>`.
  **403 = no credential sent** (anonymous is read-only); **401 = a credential was sent and failed**.
- **Only real user sessions authenticate.** The anon and service_role keys both 401 (the
  `aud=authenticated` check), and a locally minted JWT 401s (`iss` is verified against the server's
  `SUPABASE_URL`) — use the GoTrue password grant against the *public* `supabase.<domain>` host.
  `MUFFIN_API_TOKEN` and `CF_ACCESS_TEAM_DOMAIN`/`CF_ACCESS_AUD` are all **unset** in this deployment.

Note: `muffin-agent/docs/deployment.md` § Authentication predates the Supabase JWT mode and describes
only the `MUFFIN_API_TOKEN` / CF-Access-JWT modes — neither of which is enabled. Trust the umbrella
README over it until that doc is corrected.

## Agent skills (`.agents/skills` + `.claude/skills`)

Skills follow the [Agent Skills](https://agentskills.io/) `SKILL.md` format. In every repo that has
them, the pattern is identical: real, git-tracked content lives in `.agents/skills/<name>/`, and
`.claude/skills/<name>` is a relative symlink to it (`../../.agents/skills/<name>`) — Claude Code
only reads `SKILL.md` files under `.claude/skills/`, so the symlink is what makes a skill discoverable.

- **Canonical home = the submodule the skill concerns.** LangChain/LangGraph/Deep Agents/LangSmith/
  Langfuse/`financial-prompt-engineering` skills are committed inside `muffin-agent`; React Native /
  web-design/React-architecture skills (`react-native-skills`, `web-design-guidelines`,
  `react-best-practices`, `composition-patterns`) are committed inside `muffin-ui`. This keeps each
  submodule self-sufficient if it's ever opened or cloned on its own.
- **Mirrored at the umbrella root.** Claude Code resolves `.claude/skills/` relative to the directory
  you opened, not recursively into nested submodules — and this repo is always opened with
  `muffin-umbrella` as root. So every skill's real content + symlink is duplicated here too
  (`muffin-umbrella/.agents/skills/<name>` + `muffin-umbrella/.claude/skills/<name>`), keeping the two
  copies byte-identical.
- **Adding a new skill:** commit it into the owning submodule first (`<submodule>/.agents/skills/<name>`
  + symlink), then copy the same folder + symlink into the umbrella root and commit there too.
- **Ingestion on Dagster loads three skills, and they divide the work.** `dagster-expert` is Dagster's
  official skill (dagster-io/skills, Apache-2.0), vendored **verbatim** into `muffin-ingest` and pinned
  to the Dagster version the project runs: `skills-lock.json` records source, tag and hash, and it is
  re-vendored at the matching tag on every Dagster upgrade, never edited. It owns the generic API.
  `dagster-ingestion-best-practices` (canonical in `muffin-ingest`) is muffin's layer on top — the
  rules, the planning and implementation stages, raw, modelling, isolation, structure, pitfalls — and
  wins where they differ (this deployment is OSS, so `dg api`, `dg plus` and the Dagster+ MCP server
  do not apply). `dagster-pipeline-local-test` (canonical in `muffin-ingest`, added 2026-09-19) is
  the third: implementation stage 3, a lane driven against **Postgres in Docker** — never a host
  install — with the committed migrations applied and one partition of a tiny subset materialised.
  Its `scripts/local_stack.sh` is the harness.
- **Vendoring with the `skills` CLI has three traps.** It needs Node ≥ 22.20 while nvm here has 20.9,
  and `skills@1.5.18` claims Node 18 but calls `util.styleText`, which arrived in 20.12 — run
  `npx -p node@22.20.0 -p skills@<v> -- skills add …`. It sends telemetry unless `DO_NOT_TRACK=1`. And
  `-a claude-code` alone **copies** into `.claude/skills`; `-a universal -a claude-code` gives this
  repo's shape (content in `.agents/skills`, a Claude symlink).

## Repo hardening baseline (every repo, set 2026-08-08)

All nine repos are public and carry Dependabot (version + security updates), secret scanning +
push protection, CodeQL, and a branch ruleset. Protection is **tiered on purpose** — full parity
everywhere would turn every one-line Dockerfile bump and every umbrella submodule re-pin into a PR:

- **Tier 1 — `muffin-agent`, `muffin-ui`, `muffin-deployment`, `muffin-ingest`:** PR required
  (0 approvals) + Copilot review on push + code-quality + CodeQL gate + **a required status check**
  from the repo's own `quality.yml`. No deletion, no force-push.
- **Tier 2 — `openbb-mcp-docker`, `agent-chat-ui-docker`, `nuq-postgres-docker`,
  `langchain-opensandbox`:** no deletion, no force-push, CodeQL gate.

  **"Direct push preserved" is not actually true for these four, and that was measured on
  2026-08-08.** The `code_scanning` rule in the ruleset blocks a direct push to `main` with
  `Code scanning is waiting for results from CodeQL for the commit <sha>` — results can only exist
  for a commit already on the remote, so a push of a new commit can never satisfy it. They are
  therefore PR-only in practice, exactly like Tier 1 minus the required status check. Either accept
  that (open a PR, CodeQL runs on it, merge) or drop the `code_scanning` rule from the Tier 2
  ruleset. Do not keep asserting direct push works.

- **Tier 3 — `muffin` (umbrella): direct push to `main` DOES work.** Measured 2026-08-09 by pushing
  the muffin-agent re-pin straight to `main`. Its ruleset ("Main branch guardrails", id 20584837)
  carries only `deletion` + `non_fast_forward` — **no `code_scanning` rule**, because the umbrella
  cannot have CodeQL at all (GitHub reports `languages: []` for it). No CodeQL rule means nothing to
  wait on, so the block that catches the other four never applies here. This file previously listed
  the umbrella inside Tier 2 and declared all of Tier 2 PR-only; that was wrong for the umbrella
  specifically. Verify with
  `gh api repos/gururafiki/<repo>/rulesets/<id> --jq '.rules[].type'` before assuming either way —
  a submodule re-pin does not need a PR.

  A fast-forward IS accepted where a merge commit is not: pushing the PR branch's own head advances
  `main` to a commit CodeQL has already reported on. `git merge --ff-only origin/<branch> && git push`
  lands a green PR without the API, and GitHub marks the PR merged. It only works while `main` has not
  moved since the branch was cut.

  Second gotcha, same session: **`gh pr merge` fails on any PR touching `.github/workflows/`** with
  `refusing to allow an OAuth App to create or update workflow ... without 'workflow' scope`. Merging
  such a PR needs a token carrying `workflow`, or a human clicking merge.

  **Those two combine into a genuine dead end.** A workflow-only PR (e.g. a Dependabot action bump)
  cannot be merged by the API for lack of scope, and cannot be fast-forwarded either, because CodeQL
  reports `skipping` on a change with nothing analyzable in it — so `code_scanning` waits forever for
  results that will never exist. GitHub's own merge button treats `skipping` as satisfied; nothing
  else does. Such a PR needs a human click or a `workflow`-scoped token. `langchain-opensandbox#2` sat
  in exactly this state.

  **NARROWER THAN IT READS, MEASURED 2026-09-19 ON muffin-ingest#49.** A PR touching ONLY a skill
  folder (markdown and a shell script — nothing in either analysed language) showed
  `CodeQL=NEUTRAL` with both `Analyze` jobs still pending, i.e. exactly the signature above, and
  then resolved to `Analyze (actions)=SUCCESS`, `Analyze (python)=SUCCESS`, `CodeQL=SUCCESS` and a
  CLEAN merge state. Default setup analyses the REPOSITORY at the merge commit, not the diff, so
  with `actions` in the language set there is something to analyse on every PR. **Read a NEUTRAL as
  pending until the `Analyze` jobs finish** — it is a transient here, and the dead end belongs to
  repos whose only language has nothing to look at.

- **`muffin-ingest` JOINED TIER 1 ON 2026-09-19; until then nothing on GitHub gated its `main`.**
  Measured 2026-09-16, `gh api repos/gururafiki/muffin-ingest/rules/branches/main` returned `[]` and
  the branch-protection API said "Branch not protected" — the repo was created 2026-09-09, after this
  baseline, so "PR → checks → merge" held there by discipline alone. Ruleset **23699949** was built
  FROM muffin-agent's live ruleset rather than retyped, and a normalised diff of the two is empty
  apart from the required contexts, which are this repo's own `checks`, `definitions` and `image`.
  CodeQL default setup (`actions`, `python`, weekly) and Dependabot came with it.
  **`image` is required only because it stopped being `main`-only that same week** — requiring a
  `main`-only job would have blocked every PR on a check that never reports, which is the
  paths-filter trap wearing different clothes.
- **THE ORDER OF THOSE FOUR STEPS IS LOAD-BEARING, AND TWO OF THEM DEADLOCK IF SWAPPED.** The
  `dependabot.yml` PR goes in BEFORE the ruleset: once the ruleset is live, a PR whose diff is
  config-only gets `skipping` from CodeQL and `code_scanning` waits forever for a result that will
  never exist — the dead end recorded above, reached from the other side. And CodeQL default setup
  must be enabled AND have finished a run before the rule exists, or the first PR blocks on results
  for a commit nothing ever analysed. Enable `vulnerability-alerts` before `automated-security-fixes`
  as always. Sequence: config PR → alerts → CodeQL → ruleset.

The umbrella repo cannot have CodeQL — GitHub reports `languages: []` for it, so default setup is
unavailable. It gets guardrails only. Don't keep re-trying it.

Things that are easy to get wrong here:

- **Never add a `paths` / `paths-ignore` filter to a workflow that is a required status check.** A
  filtered workflow simply never reports on a PR that misses the filter, and the PR is then blocked
  forever on a check that will never arrive.
- **Enable `PUT /repos/{o}/{r}/vulnerability-alerts` before `automated-security-fixes`** — the latter
  returns 204 and silently does nothing without it. A `PATCH` of `security_and_analysis` also returns
  200 while changing nothing.
- **Land a quality workflow on `main` before making it a required check**, or every PR blocks.
- **A Dependabot version bound can be a safety guard, and Dependabot does not know that.** It widened
  muffin-agent's deliberate `mcp<2` to `<3` in #145 and it merged unverified. Deliberate caps get an
  `ignore` entry plus a comment saying why — that is why the Expo SDK family is excluded in
  `muffin-ui` (`expo install` picks those as a set) and both git-URL fork pins in `muffin-agent`.
- **…but first check the bound does anything at all.** The `mcp` cap turned out to be a no-op:
  `langchain-mcp-adapters` already declares `mcp<2.0.0`, which is strictly stronger, and `mcp<3`
  *permitted* mcp 2.0.0 — the exact version that caused the outage. It was deleted rather than
  guarded. **A bound that cannot block the thing it names is worse than no bound**, because reviewers
  read it as protection. When a cap is inherited transitively, pin the *floor of the package that
  carries it* and say so; don't restate the cap locally where it can drift or mislead.
- **Don't cancel `main` builds.** `cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}`, not
  `true` — two merges seconds apart used to kill the first one's verification run.
- **AN npm OVERRIDE'S TARGET IS SET BY THE ADVISORY'S *CURRENT* RANGE, NOT BY THE CVE YOU
  REMEMBER — and I twice concluded a necessary override was decorative.** `muffin-ui` pins
  `decode-uri-component` to `^0.5.0`. `query-string@7` asks for `^0.2.2`, and the DoS advisory I
  had in mind was fixed in 0.2.2, so the override read as a pointless four-version jump. It is
  not: the LIVE advisory is *"DoS via exponential decoding of malformed percent-encoded input"*
  with a vulnerable range of **`<= 0.4.2`**, so **0.5.0 is the only fixed version there is**.
  Measured the only way that settles it — removing the override and re-auditing took the tree from
  **5 advisories to 8**. Read `npm audit --json`'s `range`, never reason from the fix version of a
  half-remembered GHSA.
- **AND THAT OVERRIDE IS BOTH NECESSARY AND HAZARDOUS, WHICH IS A STATE WORTH NAMING.** 0.5.0 is
  **ESM-only** (`type: module`, and its `exports` map has no `require` condition) while its consumer
  `query-string` loads it with `require()` — so `node -e "require('query-string')"` throws
  `ERR_REQUIRE_ESM` today. It is safe here only because **Metro transpiles it**, verified across
  every path this app actually uses: the web static render of **27 pre-rendered pages** (which runs
  app code in Node), the web bundle, and the iOS bundle. That is a property of the bundler, not a
  given, which is why `quality.yml` now exports the iOS bundle rather than trusting it. **The
  hazard is not `type: module`** — `uuid@11` is also `type: module` and loads fine under `require`,
  because it is dual-published with a `require` condition. Check the `exports` map, not the type.
- **NO PULL-REQUEST CHECK IN `muffin-ui` HAD EVER EXERCISED A NATIVE PATH.** `quality.yml` builds
  and renders the WEB bundle — added precisely so a PR could not make the app unbuildable — while
  the only native build lives in `build.yml`, which runs on **push-to-main** and whose android job
  *"never gates the deploy"* by design. So iOS and Android could break completely and every PR
  check stayed green. Three of the five npm overrides are reachable ONLY through native tooling
  (`uuid` via `xcode`, which writes `project.pbxproj`; `@xmldom/xmldom` twice via `plist`, which
  writes `Info.plist`), so the web build cannot see a bad bump in any of them. Both halves of the
  fix run on **Linux** — `expo prebuild` only writes files and `expo export` runs Metro, so neither
  needs Xcode, a Mac, a device or a secret, which is what makes it gate material rather than a
  nightly. **A prebuild that writes garbage still exits 0**, so the config assertion is a separate
  step and is mutation-proven three ways.
- **AN iOS BUNDLE IDENTIFIER LEFT UNSET IS INVENTED BY WHOEVER RUNS `prebuild`.** `android.package`
  was explicit in `app.json` and `ios.bundleIdentifier` was not, so prebuild DERIVED one from the
  account — it happened to match, and it is the app's permanent identity: the App Store record, the
  keychain group, and whether an update replaces the installed app or installs a second copy beside
  it. A fork or a transferred repo would silently mint a different one. The tell that the pin works
  is that prebuild stops rewriting `app.json`, because it no longer has to invent anything.

Full rationale, the per-repo ecosystem table, and the #145 post-mortem:
[docs/superpowers/specs/2026-08-08-repo-hardening-and-typing-design.md](docs/superpowers/specs/2026-08-08-repo-hardening-and-typing-design.md).

## Extracting a piece of muffin as a LangChain integration

`langchain-opensandbox` is the first of these; the conventions cost nothing to follow and a lot to
retrofit.

- **Independent PyPI package, `langchain-<provider>`.** LangChain's
  [integrations guide](https://docs.langchain.com/oss/python/contributing/integrations-langchain) is
  explicit that new integrations are **not** merged into langchain-ai repos — they are published
  independently and then listed. Listing is a row in `integration_external_docs.yaml`; a hosted MDX
  page is reserved for 50k+ monthly downloads.
- **Class name follows `<Provider>Sandbox`** (`E2BSandbox`, `ModalSandbox`, `DaytonaSandbox`), even
  when it reads worse than the internal name did. Reviewer familiarity is worth more than the stutter.
- **License MIT, not GPLv3.** The muffin components are GPLv3; a library meant for other people's
  agents cannot be.
- **Open an alignment issue before a PR** that adds a dependency or touches more than one package —
  that is what [deepagents#1739](https://github.com/langchain-ai/deepagents/issues/1739) did for E2B.
- **A live run finds what mocks cannot.** The extraction surfaced a bug that had been in muffin since
  the sandbox was written: OpenSandbox emits one message per output line with the newline stripped,
  the backend joined them on `""`, and `ls` therefore returned zero entries — `error=None`, so it
  read as an empty directory — for any directory with 2+ files. Every test passed, because the
  fixtures embedded newlines the real protocol never sends. Stand the real dependency up and drive the
  actual wire before trusting a port — see below for how to get an OpenSandbox server.

## Market reference data (SEC N-PORT → `market` schema)

The stock universe comes from **fund holdings**, not a screener: the tracked ETFs file SEC N-PORT
quarterly, which is public, keyless, and carries name/LEI/CUSIP/ISIN/country/weight per holding.
`market.tracked_fund` is the control surface (adding an ETF is a row in Studio, never a migration),
`market.ingest_run` is the log. **38 of 39 funds → 9,786 securities / 16,424 holdings in ~25 s**,
against the 35 hand-authored tickers it replaces.

Things here that are easy to get wrong, all measured 2026-08-10:

- **`<cusip>000000000</cusip>` is SEC's placeholder for "no CUSIP", not a value — and 72% of
  holdings carry it** (EWJ: 176 of 182). Because `security_identifier` is `PRIMARY KEY (kind, value)`,
  treating it as real collapses every one of them into a SINGLE security — Accenture, Seagate, TE
  Connectivity and NXP all became one row, with no error anywhere. Reject placeholder and
  malformed identifiers; the only symptom you get otherwise is a weight total slightly off 100.
- **An LEI identifies the ISSUER, not the security.** GOOG and GOOGL share one, as do two share
  classes in one filing, so resolving on it merges distinct securities the same way. Resolution is
  **ISIN → CUSIP → FIGI/`<other>`**; the LEI populates `market.issuer` (whose `lei` is UNIQUE).
- **Find a fund's filing with EDGAR full-text search**
  (`efts.sec.gov/LATEST/search-index?q="<seriesId>"&forms=NPORT-P`), not by walking the trust's
  submissions. A trust files one N-PORT per series per quarter, so iShares' 1,433-filing CIK buries
  a given fund deeper than any sane probe budget — a 24-probe walk could not reach MCHI or EWU at all.
- **SEC throttling looks like absence.** A 39-fund pass reported "no filing found" for EPP and ILF;
  both ingested perfectly alone. A non-ok response turned into `null` reads as "this fund does not
  file" — a permanent condition inferred from a transient one. Retry, and never let a fetch failure
  return the same value as an empty result.
- **Weights do NOT sum to 100** — EWT's own filing sums to 110.38. Anything drawing a donut must
  normalise. Every fund's stored total matches its filing exactly; the funds are simply like that.
- **A PostgREST `in.()` filter is a URL, so its chunk size is a LENGTH budget, not a row budget.**
  500 ISINs is a ~6.5 KB URL and the proxy answers a **bare 502** with nothing pointing at the cause.
  Keep `in.()` chunks ~100; write chunks (POST bodies) can stay at 500.
- **N-PORT uses `XX` for "country unknown"**, which is not a country and aborts a whole 584-holding
  fund on a foreign-key violation. Validate against `market.countries` and null the rest.
- **Classification needs no provider.** A sector SPDR's holdings ARE that sector's constituents,
  so sector/country membership is a join over `fund_holding` with the filing as provenance —
  not 9,786 per-security lookups returning one vendor's opinion each. Which fund means what is a
  column (`tracked_fund.represents_code`), so a new sector ETF stays a row.
- **Nothing in the stack bridges an ISIN to a ticker** — `equity/search` returns ZERO hits for an
  ISIN and `equity/profile` does not return one either, so it cannot be joined from either side.
  **OpenFIGI** does it, free and in bulk. Its rate limit (anon 25 req/min x 10) makes the resource
  incremental, so the ORDER matters: resolve by weight in a sector fund, not arbitrarily.
- **Bound a rate-limited loop by WALL CLOCK, not request count.** 15 anonymous OpenFIGI requests
  took ~40 s on a laptop and blew the 60 s worker on the Oracle node
  (`WorkerRequestCancelled: request has been cancelled by supervisor`). On an incremental
  resource, stopping early is free; overrunning loses the batch including what was already done.
- **A TTL expresses "the answer is still good" — which is false for an INCREMENTAL resource.**
  `security-tickers` deliberately does a slice per run, so the 7-day reference TTL meant one run
  resolved a page and the next week of runs were told the data was fresh; the backlog could never
  drain. Size a TTL by the resource's own behaviour, not by how often the underlying data changes.
- **A negative result is a result — cache it.** Ticker resolution asks OpenFIGI for the US line, so
  ~80% of a Japan or emerging-markets fund can never resolve. Without `security.figi_missing_at`
  those rows stayed in the backlog and would be re-sent four times a day forever, hammering a free
  API for a known answer AND starving the securities that could resolve. 30 days, not never — a
  security can gain a US listing.
- **A `.limit(n)` above `PGRST_DB_MAX_ROWS` is not an error, just a shorter answer.** The stack sets
  it to 1000, so a request for 4,000 silently got 1,000. Page explicitly when you need more.
  **Third instance, 2026-08-14: a `market-verify` guard asked for `limit=5000`, got exactly 1000,
  and would have reported "1000" for ever however bad things got — as a measurement.** Count with
  `Prefer: count=exact` + `Range: 0-0` and read `content-range`, which returns the true total
  without fetching rows and works through an `!inner` embed. **Never size a guard by measuring a
  page whose end you cannot see.**
- **Two PostgREST traps worth knowing before writing a query against `market`.** An embed can be
  AMBIGUOUS: `security?select=...,sector_constituents!inner(weight)` fails `PGRST201` because both
  are reachable through `fund_holding` as a many-to-many, and every disambiguation offered is that
  fund join rather than the direct `security_id` match — fetch the two sets and intersect instead
  (`.github/scripts/check_significant_holdings.py`). And **`urllib`'s default User-Agent gets a 403
  from Cloudflare** on `supabase.<domain>`, which reads exactly like an auth failure and is not;
  curl works, so set a User-Agent.
- **A TTL'd resource cannot be a hook for anything else.** Classification lived inside the
  fund-holdings handler, which correctly self-skipped on its 7-day TTL — so production had
  holdings, no sectors, and no way to ask for them short of waiting a week. Anything an operator
  might need on demand gets its own resource.
- **A many-to-many-over-SOURCES table needs the SERVING VIEW to pick.** `security_taxonomy` keeps
  a filing's classification and a provider's side by side on purpose. The views did not choose
  between them, so the moment yfinance profiles landed every US large cap appeared TWICE on the
  sector page and was counted twice in the donut. The donut percentages still looked right —
  renormalising cancels a uniform double count — which is luck, not correctness, and is exactly
  how this survives review. `distinct on (…) order by ds.priority desc`, before anything is listed
  or summed.
- **One dead symbol kills a batched provider call.** `group-performance` returned a bare 502 every
  time because its five symbols include FM, liquidated in 2025 — while `country-performance` was
  fine with 45 live ones. Batch, catch per batch, and skip funds already `enabled = false`.
- **Every backlog resource needs a NEGATIVE cache, and a failure must not look like an empty
  backlog.** `pending_profile` asked "has a ticker, has no sector", so securities yfinance cannot
  answer for were re-asked forever: run after run of `classified: 0, unmapped: 0, remaining: 1000`,
  indistinguishable from a provider outage because the fetch error was swallowed by
  `.catch(() => [])`. A throw and an empty answer are different facts. (Same defect as
  `figi_missing_at`, reintroduced two days later in a new resource — check for it whenever adding
  one.)
- **Country display metadata is DERIVED, not authored.** Flag is a pure function of the ISO-2 code
  (a regional-indicator pair); region comes from the **World Bank** lens because MSCI's regions are
  *investment* regions and file Poland under `em-emea` (Middle East & Africa); tier comes from
  MSCI's tier lens. `drillable` means "has a price series", not a hand-maintained boolean.
- **A binary conditional over a three-value type is a bug that type-checks.** Three call sites read
  `market === 'developed' ? 'Developed market' : 'Emerging market'`, so adding `frontier` would
  have labelled Vietnam and Nigeria "Emerging market". Use a lookup, not a ternary.
- **A registry populated by a hook does not survive a DEEP LINK.** Moving countries server-side
  made `/country/poland` render "Unknown country" on a cold load: `getCountry` reads a registry
  only a screen already running `useCountries` has filled. Any page resolving a route param must
  mount the query — and must distinguish PENDING from MISSING, or it calls a real thing
  nonexistent while still loading.
- **`create or replace view` can only APPEND columns** — it cannot rename, reorder or drop them.
  Two deploys died on this (`cannot change name of view column`, then `cannot drop columns from
  view`) because migrations re-run in order every deploy, so an earlier file kept trying to shrink
  a later file's definition back. Drop the view first; the later file wins.
- **Migrations are re-applied on EVERY deploy, so "works on an empty database" is half the
  contract.** `quality.yml`'s `migrations` job applies the whole set against a throwaway Postgres
  TWICE. All three migration failures that reached production — unsorted `with_fileglob`, a view
  column rename, a foreign key rejecting an ISO code — would have been caught by it.
- **A missing upstream timeout is a DEAD WORKER, not a slow response.** `openbbFetcher` had none,
  so `security-profiles` ran past the 60s limit the moment its symbols became foreign listings and
  returned a bare 502 — a resource that catches provider errors per batch never got the chance.
  Bound every upstream call; a timeout turns a hang into a skipped batch.
- **OpenFIGI `/v3/filter` enumerates a whole exchange** (London 4,346, Tokyo 3,948, KOSPI 2,803
  common stocks), which is how the universe stops being "whatever the tracked funds hold". Its join
  key is **FIGI, not ISIN** — the endpoint returns no ISIN at all — so the composite FIGI is
  captured while resolving local symbols. `securityType2: 'Common Stock'` is mandatory: unfiltered,
  "Samsung Electronics" returns 8,725 hits that are nearly all options.
- **Units can be MIXED inside one provider response.** In `equity/fundamental/metrics`,
  `profit_margin` (0.62966) and `return_on_equity` (1.14288) are FRACTIONS while `dividend_yield`
  is already a PERCENT (NVDA 0.46, Samsung 0.65) — and `dividend_yield_5y_avg` is a fraction again
  (0.0005), in the same object. One shared `pct()` rendered NVIDIA at a 46% dividend yield on the
  deployed page: wrong by two orders of magnitude and entirely plausible-looking. Format per
  field, and read the rendered page, not the diff.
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
- **A DATA REPAIR inside this migration set runs on every deploy — use `market.one_shot`.** Schema
  statements are idempotent by construction; a repair is not. Clearing `prices_missing_at` on every
  deploy would permanently defeat the negative cache — reintroducing the exact failure the flag
  prevents, as the fix for it.
- **N-PORT's `assetCat` types a security, and reading it is reading the filing, not guessing.**
  `ingest.ts` typed from `units` alone (`NS` → equity, everything else → `other`) behind a comment
  claiming `assetCat` "would be a fiction". It is a REQUIRED field with a closed vocabulary
  (`EC EP DBT ABS-MBS ABS-O LON DE DFE STIV RA`), it was already stored on
  `fund_holding.asset_category_code`, and `market.security_type` already had bond/cash/derivative —
  both vocabularies existed and only the ingest ignored them. 15,205 securities shared one type, so
  a futures contract and a sovereign bond were indistinguishable. Fixed at ingest + migration 49;
  `other` went 15,205 → 0.
- **Applying migrations to an EMPTY database proves nothing about a BACKFILL.** Its `update` matches
  zero rows there, so every guard inside it goes unexercised — which is exactly how migration 38
  reached production and broke the deploy. Seed the production shape and `\i` the real migration
  over it (`tests/securities-are-typed-from-the-filing.sql`). Note `data_source` and
  `asset_category` rows are LEARNED by the ingest at runtime, so no migration seeds them and a test
  that needs them must create them itself.
- **A provider that is REFUSING you says so — read the message, do not infer it from counts.**
  `fetchWithIsolation` decided by tally: if every symbol in a batch failed alone, blame the
  provider; otherwise blame the symbols. yfinance throttles PROGRESSIVELY, refusing some symbols
  while answering others, so `rows.length > 0`, the rule never fires, and the refused ones are
  negative-cached as permanently unanswerable — the same mechanism that once cost 1,369 ordinary
  tickers. The wire text said `YFRateLimitError: Too Many Requests` throughout. Classify on it.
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
- **A truncated error message is not evidence — get the whole thing.** `Error getting data for
  ITGR -> YFR…` reads as an ordinary symbol failure; the full text was `YFRateLimitError`. On that
  misreading I designed a rule to blame the symbols whenever the provider had answered earlier in
  the run, which would have negative-cached innocent securities in exactly the 1,369 situation.
  Disproved by measurement: once the throttling stopped, `security-industries` reported
  `remaining: 0, note: every security has an industry` — the "permanently stuck" batches had drained.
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
- **OpenBB answers 204 NO CONTENT when the provider has nothing** — a legitimate answer, not a
  fault. Treating it as an error failed whole batches (22 of 24) over a few listings yfinance does
  not carry, losing the symbols alongside them. Strictness belongs at the caller that requires
  rows, not in the fetcher.
- **The 60s/150MB worker limits are OURS**, hardcoded in `functions/main/index.ts` — not a platform
  ceiling. Now 90s/256MB. The real ceiling is Cloudflare, which cuts a proxied request at ~100s, so
  going higher only moves where the failure happens. A per-call timeout must be bounded by the
  REMAINING budget, not a fixed value: a deadline that only gates whether to START a call lets one
  begin at 34.9s of a 35s budget and run 20s past it.
- **Admin is `app_metadata.role`, never `user_metadata`** — a user can write their own
  `user_metadata` through the ordinary auth API, so a role kept there is self-assignable. Refresh
  is admin-only, which is why the warm-up cron uses the service-role key rather than anon.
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
- **Money must carry its currency, and the symbol comes from CLDR.** The stock page hardcoded `$`,
  so Alibaba's CNY 1,023,670,000,000 revenue rendered as **"$1.02T"** — the largest company on earth
  by revenue, against a true ~$141B. `$` is ambiguous even where it is right: USD/CAD/AUD/HKD/SGD/
  MXN/CLP all print as `$` and all are held by tracked funds (of 1,000 securities with a currency,
  337 are non-USD). `muffin-ui/src/features/markets/money.ts` asks `Intl` — which knows KRW is ₩ and
  that MXN is `MX$` for an en-US reader — rather than an authored table. **Its locale is PINNED and
  that is load-bearing**: the function appends the scale suffix itself, and `de-DE` puts the symbol
  last (`215,94 $` → `215,94 $B`), `fr-FR` gives `215,94 $USB`. An unrecognised code makes `Intl`
  throw, which during render takes a native build down. With no currency the figure is left
  UNLABELLED — defaulting to dollars is how the bug started. `security_statement.currency` is null
  for every row (the income/balance/cash endpoints carry no currency field; `reported_currency` was
  a wrong guess), so the label comes from `security.currency_code` — N-PORT `curCd` first, the
  yfinance metrics response second.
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
- **A DISCONTINUITY IN A PRICE SERIES IS NOT A MARKET MOVE, and a big number is not by itself
  wrong.** Measured 2026-08-12 across all 40 securities returning ≥ +300%, by re-fetching each
  series: the largest legitimate one-day move was **2.04x** and the smallest illegitimate one
  **6.0x**, with nothing between. AMRM.TA and ISHO.TA jump ~100x on the SAME day (2026-05-18), both
  quoted in `ILA` — Yahoo switched Tel Aviv quotes from shekels to agorot; the USD outliers are OTC
  lines with an unadjusted ratio change, which a reverse split would mimic exactly. `returnsFor`
  omits any period whose anchor predates the most recent >5x move, **per period**, so the short
  windows survive a break. The other 34 are left alone: SNDK really is up ~2,700%, and capping it
  would swap a right number for a different wrong one — which is why the guard is a tripwire on the
  count, not a ceiling on the value.
- **An upsert cannot retract.** A period the refresh stops producing keeps whatever was written last
  time, forever, looking freshly written. Any cache keyed on (entity, period) must DELETE what a
  successful run deliberately did not produce, or a number that is now known to be untrustworthy
  outlives the fix that stopped generating it.
- **Symbols are not URL-safe, and the silent one is `&`.** Batched calls interpolated `join(',')`
  raw. `BRK/B` (and the UK form `BP/.L`, `RR/.L`) 400s and takes its whole batch of 20 with it —
  noisy but survivable. `PE&OLES*.MX` unencoded **ends the `symbol` parameter and starts a new
  one**, so the provider answers 200 for a truncated list and every symbol after it vanishes with no
  error. Encode each symbol and keep the comma literal. `*` (`WALMEX*.MX`) is URL-legal and
  therefore untouched by encoding — that is a symbol-FORMAT problem: OpenFIGI's `ticker` is the
  Bloomberg spelling and yfinance wants its own. Yahoo's public search takes an ISIN
  (`query2.finance.yahoo.com/v1/finance/search?q=<ISIN>`) and gives the right answer, but its index
  is inconsistent — Televisa returns its local `.MX` line while Walmex returns ONLY a Frankfurt one,
  so any use of it must require the exchange to match the security's country rather than take the
  first hit.
- **A BAD SYMBOL RATE IS AMPLIFIED BY THE BATCH SIZE — 2.6% of symbols blocked 28% of the work.**
  Measured 2026-08-12 on the live `pending_industry` head: 26 of 1,000 symbols carry a Bloomberg
  spelling (`BRK/B`, `WALMEX*.MX`, `PE&OLES*.MX`), and because one 400 fails its whole batch of 20,
  **14 of 50 batches** were poisoned on the real ordering. It gets worse as a backlog drains,
  because the answerable securities leave and the unanswerable ones concentrate — consecutive drain
  runs went `batchesFailed` 1 → 10 → 15 of 15 and `classified` 241 → 77 → 0, which looks exactly
  like a provider outage or a rate limit and is neither. So: on a batch failure, retry the symbols
  individually and let the PROVIDER name the bad one (`fetchWithIsolation`), negative-cache only
  what fails alone, and never mark a symbol dead that the deadline stopped you asking about.
  "One dead symbol kills a batched provider call" had already appeared for `group-performance` (FM,
  liquidated 2025) and `security-profiles` (foreign listings); this is the generic fix.
- **A REQUEST THAT FAILED AND A REQUEST THAT ANSWERED NOTHING ARE DIFFERENT FACTS — at EVERY branch
  that acts on an empty result, not just the first one.** This shape appeared FOUR times on
  2026-08-12 alone: `fetchWithIsolation` missing `security-performance`'s outage rule (1,369
  securities wrongly negative-cached); `security-yahoo-symbols` shipping unreachable because a
  resource must be registered in two places; the currency lookup learned in `ingest.ts` and not in
  the fundamentals path; and finally the isolation fix itself, which correctly judged a failed batch
  an outage and returned no dead symbols — and then let the empty-answer branch one level down
  negative-cache all 600 anyway (`written: 0, missing: 600`). Each fix was correct and none
  generalised. **When you fix one of these, grep for the other call sites before shipping.**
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
- **SIX call sites, four spellings — find them all before fixing any.** The empty-result test was
  written as `rows.length === 0`, `priceRows.length === 0`, `fetched` empty and
  `anyAnswer || failed === 0`; fixing the ones that matched a single grep certified the rest as
  safe. Three consecutive PRs each fixed a subset because each grep found only its own spelling.
- **A GUARD MUST BE PROVEN BY DELETING WHAT IT GUARDS, AND THE MUTATION MUST BE VERIFIED TO APPLY.**
  The first source check for the above walked from each empty-answer branch to its closing brace and
  looked for a gate inside. It caught **one of four** deleted gates: brace depth counts braces in
  comments and template literals, so most blocks ended early and the write fell outside the window
  — it printed `all six marking sites gated` while three were not. It was nearly shipped described
  as proven, because the first mutation run used `sed` with mis-escaped `&&` and silently changed
  nothing, so four "ok"s meant four no-ops. Replaced by a named list of the six exact gate
  expressions: brittle to refactoring on purpose, since rewording fails loudly while DELETING can
  never pass silently.
- **A GUARD THAT FAILS OPEN ON ITS OWN HEADLINE CASE IS WORSE THAN NO GUARD, BECAUSE IT IS NOW
  BELIEVED.** The statements view was given `country_iso2` so the app could withhold a currency
  label for a non-US company quoted in USD — Alibaba's CNY revenue was rendering as **$1.02
  TRILLION**. It exposed the FILED country, and BABA has none: promoted from the exchange directory,
  it has `provider_country_iso2 = CN` and `country_iso2 = NULL`. The caller's test is
  `USD AND country !== 'US'`; **NULL is falsy**, so the gate declined to fire on the exact security
  it was built for. Two rules fall out. Expose the EFFECTIVE value (`coalesce(provider, filed)`, the
  same one `security_current` answers with) so two views cannot disagree about where a company is —
  21 securities have statements, are quoted in USD and have no filed country, all of them promoted
  rather than ingested. And **write the test against the CALLER'S RULE, not the column**: asserting
  `country_iso2 is not null` would have passed while the UI mislabelled, whereas asserting "this
  security's label is withheld" fails for the reason the user would see.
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
- **MEASURE AN IDENTIFIER BEFORE KEYING ON IT — the two obvious ones here are both something else.**
  In `exchange_listing`, `country_iso2` is the **VENUE's** country, not the company's (TOYOTA BOSHOKU
  is JP/JP, GR/DE, JT/JP, US/US), and `composite_figi` is per **country of listing**, not per company
  (`BBG000BBRS83` for the two Japanese venues, `BBG000BS1B63` for Frankfurt, `BBG000C0L6P1` for the
  US line). A "is this the local line" test written on `country_iso2` is **true for every row while
  reading as logic** — which is worse than no test. Dedupe listings by NAME and prefer the
  suffix-bearing local symbol over a bare US OTC one.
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
- **AN EXACTLY-0.00% RETURN IS ARITHMETIC, NOT A DEFECT, ONCE THE UNIVERSE IS BIG.** `market-verify`
  cried wolf at 12 rows with "a delisted instrument is being priced off its final bars" — for
  Austrian Post, SpareBank 1 SMN and Bank Rakyat Indonesia, all trading normally. Most quotes sit
  on a coarse tick grid (Tokyo and Shenzhen in whole units, Seoul in won), so a price returning to
  exactly its anchor is ordinary: **10 of 18 were a provable exact round-trip**. "Vanishingly
  unlikely" was true for 35 curated instruments and false for 12,348 equities. The discriminator is
  **per symbol, not per row** — a frozen series is flat on EVERY window at once (Egypt, Nigeria and
  Portugal were flat on all nine) and coincidence cannot land on three. Measured: 36 symbols had
  one fresh zero, 2 had two, none had three.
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
- **SEVERAL EXCHANGES NEED A SPELLING THIS PIPELINE DOES NOT PRODUCE, and they are not all
  obvious.** Beyond the `*` / `/` Bloomberg forms, measured 2026-08-12 against Yahoo directly:
  `6.HK` and `27.HK` return "No data found" because Hong Kong tickers are **zero-padded to four
  digits** (`0006.HK`), and `ESSITYB.ST` fails because Stockholm share classes take a **hyphen**
  (`ESSITY-B.ST`). So "the provider has no data for this security" is frequently "we asked using the
  wrong name" — do not read a `*_missing_at` population as a statement about the securities until
  the spelling has been ruled out.
- **A SYMBOL IS NOT A STABLE KEY, and the display symbol was the wrong one.** The app named a
  security `coalesce(ticker, provider_symbol)` — ticker FIRST — but that identifier is OpenFIGI's
  *US* lookup, which for a foreign company is a thin OTC foreign-ordinary line. Measured 2026-08-12:
  **365 of 900 sampled non-US securities (41%)** were displayed as `SAABF`/`HXGBF`/`SAPGF` while
  being priced off `SAAB-B.ST`/`HEXA-B.ST`/`SAP.DE`. The prices were never wrong — the FETCH key was
  always `coalesce(provider_symbol, ticker)` — only the label. `market.listing.is_primary` now
  decides it per security, because "local always wins" is wrong for a company whose ADR really is
  the primary market. Re-keying `performance.scope_id` needed a hand-written migration; anything
  keyed on `security_id` needed nothing, which is why `market.security_price` is.
- **`market.instruments` is a curated OVERLAY, not a redundant universe.** It was going to be
  retired; measuring first showed 8 of its rows are editorial ADR picks (`TSM`, `SAP`, `RIO`, where
  the fund-derived universe knows only `TSMWF`, `SAPGF`) and 12 are not securities at all (`USD`,
  `US10Y`, `BTC`, `WTI`, `GLD`). `priced = false` is what makes cash and a bond yield render NO
  number rather than "+0.0%". It now carries a nullable `security_id` and `instrument_current`
  merges the two: curated columns win for editorial fields, the security supplies provider-refreshed
  ones.
- **The same fact in two places WILL drift.** The venue map (exchange code → country → provider
  suffix) lived in `exchanges.ts` AND in `exchange_cursor`'s seed; measured 2026-08-12 they had
  drifted to **54 rows against 38**, so `security-local-symbols` resolved symbols on sixteen venues
  (China, Canada, Australia, Brazil, UAE, Colombia) that `exchange-listings` never swept.
  `market.exchange` is now the source and the functions read it. Where a rule genuinely must exist
  twice — suffix→venue is both SQL (the `listing` backfill) and TypeScript (`venueForSymbol`) —
  assert both.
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
- **CI never touched the edge functions until 2026-08-12** — every job was Postgres, Terraform or
  Ansible, so a Deno file could not even be typechecked. `quality.yml` now runs `deno check` plus a
  network-free `logic-check.ts` on every PR; `check.ts` still covers the same ground against a live
  openbb-api but needs one, so it only ran when someone remembered. The pure check caught a real gap
  the same hour it was written.
- **`market-verify.yml` asserts shape, not exceptions**, because every one of the above returned
  HTTP 200. Both guard types were proven by injecting the failure (one all-zero CUSIP → exit 1;
  deleting 6,000 securities → three floors breached). Keep it that way: a guard that cannot fail
  reads as protection without being it.
- **`create or replace function` PRESERVES THE EXISTING ACL, so a grant in a re-run migration can
  only ever ADD a privilege.** A line tightening permissions applies cleanly, reports success, and
  changes nothing. Measured 2026-08-19 on `aggregate_performance`: with the anon grant deleted the
  function still showed `anon=X/postgres` and `has_function_privilege('anon', …)` still returned
  true, because an earlier apply had granted it. Functions are therefore **drop-then-create**, for
  the same reason `03-security.sql` re-applies its revokes — that is what makes them self-healing.
  The same measurement showed the grant was **decorative anyway**: Postgres grants `execute` to
  PUBLIC by default and `03-security.sql` revokes only TABLES in `public`, so every role could
  already execute it. An explicit `revoke … from public` is what makes the grant load-bearing.
- **A MUTATION HARNESS CAN BE CONTAMINATED BY THE STATE IT MUTATES.** Seven guards on migration 78
  reported `MISSED` in one run: applying that migration alone fails at its own first `drop view`
  because `security_facets` depends on `security_style`, so the mutated file never applied and
  every "miss" was a no-op. This is the third form of "verify the mutation applied" (after `sed`
  mis-escaping and a pattern with the wrong indentation) — assert the mutated artifact actually
  reached the database, not just that the file changed.
- **A MUTATION THAT CHANGES NO BEHAVIOUR IS NOT AN UNPROVEN GUARD — measure before believing
  either.** Turning an `inner join` into a `left join` looked like a missed guard until the row
  counts were compared under both: identical, because the `where … > 0` predicate rejects the NULL
  the left join admits. The predicate is the guard and it *is* proven. But the first comparison ran
  against an EMPTY database and returned `0|0|0` for both — a vacuous measurement that would have
  "proved" anything.
- **A PERCENTILE IS MEANINGLESS WITHOUT A PEER GROUP, AND ACCURACY CANNOT TELL YOU SO.** The first
  `security_style` ranked book-to-price globally; the median Russell 1000 name sat at the **0.299**
  percentile of the world, because 70% of global equities are cheaper than the median US large cap
  — so a threshold that splits the Russell 1000 sensibly labelled **89% of all securities "value"**.
  Every candidate cohort scored ~0.71 accuracy, because the calibration set is 63% one class and
  accuracy is saturated by it. What discriminated was growth recall (0.55 → 0.70) and whether the
  labelled set sat mid-cohort (0.299 → 0.430). **When one class dominates, optimise for the error a
  user actually sees** — here matching the index's own proportions halved outright growth↔value
  swaps (4.5% → 2.5%) while *lowering* accuracy, and that is the version that shipped.
- **A CALIBRATION MEASURED ON A DIFFERENT SCALE THAN THE CODE COMPUTES IS FICTION.** The shipped
  thresholds scored 0.658, not the 0.709 written in the migration header, because the fit had
  percentiled over the calibration set while the view percentiles universe-wide. The header's
  confusion matrix was real, honest, and described nothing that existed. Re-derive the metric by
  running the SHIPPED expression, not the notebook's.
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
- **COVERAGE AND CONCENTRATION ARE DIFFERENT QUESTIONS, AND A HIGH COVERAGE ACTIVELY IMPLIES THE
  WRONG ANSWER TO THE SECOND.** `aggregate_performance` returned developed/large-cap/value
  information technology at **+327.40%** with `constituents 77/80` and `weight_covered 0.98` — every
  completeness guard satisfied, the arithmetic correct, and **240 of those 327 points from two
  companies** (MU +670.8% at $1,088.7bn; SNDK +3,471.6% at $185.6bn). The returns were REAL, which
  was checked rather than assumed: MU has 276 smooth bars, largest single-bar move ×1.19, SNDK
  ×1.28 — far under this pipeline's ×6-in-one-bar corruption threshold. **Weight share alone does
  not detect it**: MU is 19% of the bucket by cap and SNDK only 3.2%, yet SNDK supplies a third of
  the answer. Concentration in a weighted mean lives in `weight × return`, so the measure is the
  largest single **|w·r|** over the summed **|w·r|**, absolute so a big faller cannot hide behind
  the risers. The 2.5× gap between the cap-weighted and equal-weighted means was the first hint —
  which is why both are returned.
- **A FIXTURE WHERE TWO RANKINGS AGREE CANNOT TELL THEM APART, AND THE MUTATION WILL PASS CLEAN.**
  The concentration test's top contributor was also its largest holding, so "rank by market cap" and
  "rank by influence" produced the same answer and a mutation swapping them was undetectable. The
  replacement makes all three plausible rankings pick **different** securities — WHALE ($100bn, +1%)
  by weight, RISER (+300) by signed contribution, CRASH (−1,000) by absolute influence. When a guard
  distinguishes between candidate rules, the fixture has to make those rules disagree.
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
- **PROMOTING BY POOL SIZE SPENDS A FIFTH OF THE BUDGET ON COMPANIES ALREADY HELD.** 92,826 of
  108,105 exchange listings are untracked across 59 venues, and every downstream backlog shares one
  rate-limited provider budget — so promotion is not "add securities", it is "decide what the next
  month of a fixed API budget buys", and the ORDER is the feature. Ranking by untracked count puts
  Frankfurt first (15,711, ahead of the US at 10,160). Measured 2026-08-19, 400 listings per venue
  matched by name against securities already held: **GR 18.3%**, IB 6.0%, LN 5.3%, HK 4.8%,
  **US 0.5%, JP 0.3%**. `untracked_listing` cannot see it because it excludes by composite FIGI and
  **`composite_figi` is per COUNTRY OF LISTING, not per company** — so the listing is genuinely
  untracked while the COMPANY is not, and promoting it mints a duplicate that then consumes profile,
  price and statement calls of its own. 18.3% is a LOWER BOUND (exact name matches only). Hence
  `market.exchange.promotion_tier` ranks home markets first, the name dedupe lives in the VIEW (a
  resource that fetched a listing and discarded it has already spent the call), and
  `promotion_enabled` is FALSE for every venue so a deploy can never start spending on its own.
- **`exchange_listing` CARRIES NO LIQUIDITY OR CAP SIGNAL — only identity.** So "promote by
  liquidity tier" cannot be gated on liquidity: you must promote a security to learn its cap, which
  is the chicken-and-egg the venue tier exists to sidestep. A cap floor can only PRUNE after
  promotion, never gate before it. Do not design a promotion order that assumes otherwise.
- **KILLING THE CLIENT DOES NOT KILL THE QUERY — I STALLED A PRODUCTION DEPLOY FOR 22 MINUTES THIS
  WAY.** An exploratory analysis over `untracked_listing` hit the 2-minute tool timeout, which
  killed `ssh`/`psql` and looked like the query had been abandoned. The SERVER kept executing it.
  It held locks for **1,375 seconds**, and the deploy that started 20 minutes later sat behind it:
  `insert into market.identifier_kind` blocked 567s, `create view market.security_current` 308s.
  The run showed only "Terraform apply, in progress" — nothing in CI says "blocked on a lock", so
  it read as a slow deploy. **Diagnose a slow deploy with `pg_blocking_pids`, not by waiting**, and
  set `statement_timeout` on any exploratory query against the node — a client timeout is not a
  server timeout.
  Two smaller traps in the cleanup: `pg_terminate_backend` filtered by `query like '%...%'` matches
  **its own text**, so without `pid <> pg_backend_pid()` the killer terminates itself and the target
  survives (measured — the first attempt died with `terminating connection due to administrator
  command` and the blocker lived). And one logical query occupied **two** backends, so the fix is to
  terminate the matched SET rather than a single pid.
  **`pgrep -f` HAS THE SAME SELF-MATCH, and it reports the OPPOSITE of the truth.** Run over ssh,
  `pgrep -f /tmp/drive.sh` matches the shell executing that very command, so a stopped process reads
  as running — measured 2026-09-11, where it said a paused load driver was still going and the
  honest check (`pgrep -f drive.sh` from a script whose own command line does not contain the path)
  returned nothing. A self-matching killer fails loudly; a self-matching CHECK just lies. And
  `setsid nohup` detaches into its own process group, so killing the pid leaves the `sleep` — kill
  the group.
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
- **A TERM STRUCTURE IS ONE FACT, NOT ELEVEN ROWS.** `us-yield-curve` returns a point per maturity,
  so the first country panel rendered the US with **18 rows, 11 of them the curve**, against 2-3 for
  every other country. Anything rendering `macro_current` must collapse per SERIES, not per
  observation. Guarded offline in `macro-format.ts` + `scripts/macro-panel-check.ts` — the panel
  component itself imports react-native, which `tsx` cannot transform, so testable logic has to
  live outside it (the same split `money.ts` uses).
- **psql DOES NOT INTERPOLATE `:'var'` INSIDE A DOLLAR-QUOTED BLOCK, so the obvious upsert shape
  cannot take a variable.** Substitution happens in psql's LEXER, which treats `$$ ... $$` as
  opaque text — a `do $$ ... perform vault.create_secret(:'key', ...) ... $$` fails with
  `syntax error at or near ":"`, naming the colon rather than the quoting. Ansible's `| to_json`
  is NOT the way round it: JSON double quotes are an SQL **identifier**, so the key arrives as
  `column "eyJhbG..." does not exist`. Use plain statements where `:'key'` works —
  delete-then-create rather than an upsert in a block. Verified on the node before deploying,
  which is the only reason it was not a third failed deploy in a row.
- **`no_log: true` ON THE WHOLE TASK HIDES THE ERROR THAT DIAGNOSES IT.** The failing deploy above
  reported exactly `{"censored": "the output has been hidden due to the fact that 'no_log: true'
  was specified"}` and nothing else, so the cause had to be reproduced by hand on the node. Put
  `no_log` on a task whose ONLY job is to stage the secret (a root-only file), and leave the task
  that uses it — which now contains no secret — loggable.
- **ANSIBLE'S `shell:` RUNS UNDER DASH, AND VERIFYING BY HAND OVER ssh LANDS IN BASH.**
  `set -euo pipefail` dies with `/bin/sh: 1: set: Illegal option -o pipefail` before the task's
  first real command, so the SQL I had carefully verified on the node never executed and the deploy
  failed a third time. **The shell was never the thing under test** — an interactive ssh gives you
  bash, and only Ansible uses `/bin/sh`. The playbook already knew: both other `pipefail` tasks
  declare `args: executable: /bin/bash` and the new one did not, which is "a rule written at one
  call site is not a rule" again. Now guarded in `quality.yml` on any bash-only syntax (`pipefail`,
  `<(`, `[[ `, `declare -A`, `${!`), with task blocks bounded by the `- name:` markers because the
  neighbouring Jinja guard's first version ran past the boundary and blamed the wrong task.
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
- **A ONE-SHOT REPAIR'S HEADER IS A DESIGN DOCUMENT FOR THE GUARD THAT COMES LATER.** 055 said
  "recurrence is prevented in the resource, not here" and explained precisely which recurring rule
  would be wrong. Reading it turned a cry-wolf guard into a correct one and settled which 15 of 29
  rows to leave alone. **Before writing an invariant, read the migration that repaired that defect.**
- **A DEAD APT MIRROR LOOKS LIKE A FLAKY NETWORK AND IS PERMANENT.** Two deploys failed with
  `Failed to update apt cache after 5 retries: ` — no cause in the message, and "after 5 retries"
  reads as transient, so the second deploy was run purely on that assumption. Oracle's cloud-init
  pins a REGIONAL Ubuntu mirror and Canonical retired those names: `uk-london-1-ad-3.clouds.ports.
  ubuntu.com` and the bare `uk-london-1.clouds.ports.ubuntu.com` both NXDOMAIN while
  `ports.ubuntu.com` resolves. **DNS itself was fine** (`download.docker.com` resolved from the same
  box), so no connectivity test could find it — only reading what apt said on the node. Repaired in
  `muffin_stack.yml`'s `pre_tasks`, keyed on "does the configured mirror resolve" rather than on the
  one hostname we know about, so a node replacement and the next retirement are both covered.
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
- **THE TWO STATEMENT PROVIDERS SHARE ALMOST NO FIELD NAMES, so a metric's provider spelling is
  DATA.** Measured 2026-08-20 on the deployed openbb-api (AAPL, annual): `sec` and `yfinance`
  income statements share **4 of 40** field names and one of the four is `period_ending`, which is
  not data. Balance sheets share 14 of 52/70, cash flows 8 of 45/54. Pre-tax income is
  `total_pretax_income` on one and `total_pre_tax_income` on the other — **one character**, so it
  reads as a typo and "correcting" it silently empties the series for that provider. SEC reports no
  free cash flow line and no total debt at all; both are derived. Since migration 88 made SEC the
  preferred provider, `security_statement.data` genuinely holds two vocabularies, and
  `data->>'free_cash_flow'` returns null for every SEC period — **the better half of the data** —
  with no error. Hence `market.metric` + `market.metric_source_field` (migration 89): the metric and
  each provider's spelling are rows, so a third provider is a row. Every seeded field name was
  verified present in the measured wire response; none was transcribed from memory.
- **`remaining` MUST MEAN THE SAME THING IN EVERY RESOURCE, AND PAGE-SCOPED IS THE WRONG ONE.**
  `security-statements` reported `remaining: 0` on a run that had asked 20 of **8,633** — correct
  as "what is left of this page", indistinguishable from a drained backlog, and a different unit
  from `security-industries`' `remaining`, so comparing two runs was misleading by construction.
  Now counted with `Prefer: count=exact` + `head: true` (never a page — a limit above
  `PGRST_DB_MAX_ROWS` silently returns 1,000), with the page-scoped number kept as `unanswered`.
  The existing units guard was **extended, not weakened**: the exemption matches only
  `backlogSize(market, 'pending_*')`, and both a different helper and a bare page size still fail it.
- **SEC's STATEMENTS ARE GENUINELY MULTI-CURRENCY, which is why the label could never be guessed.**
  Of the first 522 rows: USD 333, **EUR 111, DKK 30, PEN 24, TWD 24** — foreign private issuers
  file 20-F in their own currency. 36% would have been wrong under a USD default. Depth landed as
  measured too: **2008-12-31 .. 2026-01-25**, 13.4 periods per security (min 8, max 18) against
  yfinance's 4. Note `security_statement_current` exposes the new `currency` only via `st.*`; the
  app still labels from `security.currency_code` (the QUOTE currency), so the view needs an
  effective `reporting_currency` before the UI can use it — correct data nothing consumes.
- **A MUTATION HARNESS'S FINGERPRINT MUST COVER WHAT THE MUTATION CHANGES.** Two of migration 89's
  guards were certified vacuous by my own harness: the fingerprint hashed `metric_source_field` and
  `security_metric`'s columns but not `metric.is_derived`, so flipping that flag registered as "no
  schema change, mutation proves nothing"; and a "10 or more spellings differ" floor could not see a
  SINGLE spelling being tidied into agreement — which is the realistic regression. Both were only
  visible because the harness reports a no-op mutation as loudly as a missed one.
- **THE FALSY-NULL GATE HAS A SQL TWIN: `x <> 'US'` IS *NULL*, NOT TRUE, WHEN `x` IS NULL.** The
  currency-labelling rule failed open once in the caller (`USD AND country !== 'US'`, and BABA's
  filed country is NULL, so it declined to fire on the security it was built for). Moving it into
  `security_statement_current.reporting_currency` would have reproduced the bug exactly if written
  as the same negation — a security with no country at all falls through `currency_code = 'USD' and
  country <> 'US'` because the conjunction is NULL rather than true, and gets labelled USD. Write
  such a rule in the POSITIVE form (`<> 'USD' → label`, `= 'US' → label`, `else null`) so an unknown
  country falls through to WITHHELD. And put the rule in the view: one expression, using the same
  EFFECTIVE country `security_current` answers with, is what stops a caller re-deriving it wrongly.
- **DERIVING NEEDS NO PROVIDER, so it is SQL — and that changes what the backlog MEANS.**
  `market.derive_security_metrics` turns 105,927 statement periods into a metric series in one
  statement: no worker limit, no rate limit, no batching, no negative cache, because it has none of
  those problems. Consequently `pending_metrics` is a DRIFT COUNTER (statement periods that produced
  no metric — i.e. the catalogue's field names no longer matching the provider), not a work queue:
  the function re-derives everything every run, so a queue would always be empty and say nothing.
  Expected non-zero and stable; the TREND is the signal.
- **CAPEX SIGN DIFFERS BY PROVIDER, and the wrong sign is not obviously wrong.** yfinance sends
  capital expenditure NEGATIVE (a cash outflow), SEC POSITIVE (a purchase). Free cash flow must use
  `abs()`: subtracting a negative ADDS the capex and reports free cash flow ABOVE operating cash
  flow — impossible, and it reads as merely optimistic. Likewise **a computed row must say so**:
  derived rows carry `source_code = 'derived'`, because `metric.is_derived` cannot answer the
  per-row question (free cash flow is REPORTED by yfinance and COMPUTED for SEC), and without a
  distinguishable marker a re-run cannot tell its own output from a provider's figure and replaces
  the provider's answer with arithmetic.
- **A FIXTURE WHERE THE CANDIDATE RULES AGREE CANNOT TELL THEM APART — THREE TIMES IN ONE DAY.**
  Every one was caught only because the harness reports a mutation that changes nothing as loudly
  as one that is missed. (1) Dropping `abs()` from the free-cash-flow derivation passed clean: the
  SEC fixture's capex was positive and the yfinance fixture reported its own FCF, so both agreed
  under either rule — a third period (yfinance spellings, negative capex, no reported figure) was
  needed. (2) Swapping the EFFECTIVE country for the FILED one passed clean, because no fixture row
  had them differ — a promoted American company (filed NULL, operating US) was needed. (3) A "10 or
  more spellings differ" floor could not see a SINGLE spelling being tidied into agreement, which is
  the realistic regression. **When a guard distinguishes between candidate rules, the fixture has to
  make those rules disagree** — and the fingerprint has to cover what the mutation changes, or the
  no-op is silently certified.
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
- **A DERIVATION'S BACKLOG MUST BE "NOT DONE **OR** RE-FETCHED SINCE", AS ONE PREDICATE SHARED WITH
  THE WORK.** `pending_metrics` first asked "has no metric at all", which would call a re-fetched
  statement done and keep the number derived from the old one — live risk, since
  `security-statements` is rewriting rows across the universe as SEC supersedes yfinance. The
  condition that covers both halves is "no metric for that (security, period) whose `fetched_at` is
  at least as new as the statement", and the VIEW and the FUNCTION now share it rather than being
  two descriptions free to disagree.
- **`now()` IS TRANSACTION TIME, so a test that writes and then "re-fetches" inside one transaction
  cannot tell them apart** — both get the same timestamp and the row reads as already processed for
  a reason unrelated to the rule under test. Say so explicitly in the fixture (`now() + interval
  '1 second'`) rather than reaching for `clock_timestamp()`, which makes the difference look like an
  accident of timing rather than the point.
- **A GUARD ANCHORED ON "THE FIRST MATCH IN THE FILE" IS ANCHORED ON NOTHING.** logic-check's sweep
  deadline guard matched the first `while (Date.now()...)` in `index.ts` — the sweep's only by
  accident of ordering. Adding a paged loop to an earlier resource made it read the wrong loop and
  fail for a reason unrelated to what it tests. Slice to the owning handler
  (`index.slice(index.indexOf('resource === X_RESOURCE'))`) first, the way the per-resource guards
  do. Its own comment already warned about this one level down, which is the point: the fix for
  "the pattern matched somewhere else" is not a better pattern.
- **A TIME WINDOW IS NOT A SCOPE — right after a drain, EVERYTHING is inside it.** The derived
  passes (free cash flow, total debt) were scoped `where fetched_at > now() - interval '10 minutes'`
  to stop them walking the whole table. Measured in production the moment the backlog settled:
  `{"written":576828,"pages":21,"remaining":28}` — 576,828 upserts with **28** statements left to
  derive, because the previous run had written those ~750,000 rows minutes earlier. On a 10-minute
  cron that is ~600k upserts and the matching WAL every ten minutes for ever, on one Always-Free
  node, while `written` and `pages` both read as throughput. **A pass that follows another must be
  scoped to what that one TOUCHED** — capture the keys with `returning` into a temp table and join
  them. Exact, no clock, and it cannot drift with how often the resource runs.
- **AN ANTI-JOIN MUST BE KEYED AT THE GRAIN OF THE WORK, NOT THE GRAIN OF THE ENTITY.**
  `derive_security_metrics` asked "does this security have any metric for this period" — and all
  three of a period's statements (income, balance, cash) share that key, so deriving the income
  statement marked the other two done **for ever**. Production did not show it, by luck: the first
  drain ran against an empty table so all three kinds sat in one page and were derived together. It
  bites at every PAGE BOUNDARY and whenever `security-statements` rewrites only some of a period's
  rows — which is precisely what SEC superseding yfinance does. Ask the question through the table
  that defines the grain (`metric_source_field` says which metrics a statement kind can produce)
  rather than inventing a key.
- **TIED SORT KEYS MAKE A PAGED TEST FLAKY, AND A FLAKY TEST IS WORSE THAN NO TEST.** The fixture
  gave several statements the same `as_of`, and the function pages with `order by st.as_of limit N`
  — so which rows a page of ONE picks is an arbitrary tie-break. Two identical mutation runs
  disagreed about which guard caught which mutation, which reads as a real difference and is noise.
  Make the ordering TOTAL in any fixture that exercises paging.
- **A FIXTURE MUST REACH EVERY BRANCH THE MUTATIONS TARGET — fifth instance.** The same fixture had
  only income statements, so the free-cash-flow and total-debt passes had nothing to compute and
  mutations unscoping them passed clean. Adding cash and balance rows is what made the two rules
  disagree. The pattern across all five: **before believing a guard, ask which fixture row would
  behave differently if the rule were wrong** — if the answer is "none", the guard is decorative.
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
- **HALF THE SEC FILERS REPORT IN IFRS, AND `companyfacts` PUTS THEM UNDER A DIFFERENT TAXONOMY.**
  The first real `security-xbrl` run returned `noFacts: 10` of 20 — every one a foreign private
  issuer (AB InBev, Ryanair, Equinor, Santander, Novo Nordisk, TSMC, BHP, Nokia). They file 20-F
  under IFRS, and AB InBev's taxonomies are exactly `['dei', 'ifrs-full']` — **no `us-gaap` node at
  all**. Reading one taxonomy marked ten good filers absent for 30 days with no error while the
  resource reported success. Concept names differ per taxonomy (`Revenue` vs
  `RevenueFromContractWithCustomer…`, `Equity` vs `StockholdersEquity`), measured across five
  filers at 14-15 of 15 metrics each. **AND THE UNIT KEY IS THE REPORTING CURRENCY** — Novo
  Nordisk's facts sit under `DKK`, Nokia's under `EUR`, TSMC's under `TWD` *and* `USD` (a
  convenience translation). So the currency arrives free and per filer; where several exist the one
  with the MOST data points wins, because picking USD by habit relabels kroner as dollars. Verified
  live: Banco Santander revenue €66,088,000,000, annual and quarterly.
- **A WRONG NAME IS NOT A MISSING SECURITY, AND ONLY THE PROVIDER CAN TELL YOU WHICH.** Measured:
  `ATCOA.ST`, `6.HK`, `BRK/B`, `WALMEX*.MX` and `RR/.L` all return ZERO bars while `ATCO-A.ST`,
  `0006.HK`, `BRK-B`, `WALMEX.MX` and `RR.L` return 190 — an empty response and a wrong spelling
  are indistinguishable from the caller, so the negative cache hides an ordinary company for 30
  days. `security-symbol-repair` generates candidates and **verifies each against the provider
  before adopting it**, because pattern-matching alone rewrites WORKING symbols: the Nordic rule
  matches `SAND.ST` (Sandvik), `ALFA.ST` (Alfa Laval) and `TELIA.ST`, which are complete company
  names ending in a letter the rule reads as a share class. `SAND.ST` therefore does generate
  `SAN-D.ST`; the provider refuses it and nothing is written. Never pattern-match and rewrite.
- **A WEIGHT-ORDERED BACKLOG STALLS ON ITS OWN HEAD IF A BATCH IS NOT ISOLATED — fourth instance.**
  `security-share-stats` reported `stats: 0, estimates: 0, remaining: 11136` on eight consecutive
  runs. One symbol: `openbb 400 on /equity/estimates/consensus?symbol=HUMANSFT.KW,ROST,…` took all
  40 with it, and because the backlog orders by fund weight the SAME poisoned head returned every
  run. "One dead symbol kills a batched provider call" was already recorded three times
  (`group-performance`, `security-profiles`, `security-industries`) and `fetchWithIsolation` exists
  for exactly this — I wrote a new batched resource without it. **Any new batched resource uses
  `fetchWithIsolation`, and a symbol the provider rejects ALONE gets marked so the head can advance.**
- **RESOLVING A SYMBOL THROUGH `security_symbol` COSTS A SCAN OF THE WHOLE UNIVERSE.** It is a view
  over two LATERAL subqueries per security, so a query filtered to ONE symbol still evaluates all
  27,629 — `Seq Scan on security (actual rows=27629)` with a `Limit` subplan per row. Measured after
  the weekly backfill: daily chart 260 ms, weekly **1,382 ms**, and anon timed out under ordinary
  load. `market.symbol_security` is the materialised map with an index on the symbol, refreshed
  inside `refresh_facets` beside the spine — a matview with no scheduled refresh is a stale view
  nobody notices. Note this is the SECOND fix to the same view: migration 096 removed the per-ROW
  cost, 102 the per-QUERY one.
- **`cmd | head` REPORTS HEAD'S EXIT CODE, AND I BELIEVED IT TWICE IN ONE DAY.**
  `npx tsc --noEmit 2>&1 | head -4; echo "tsc=$?"` always prints 0, so a genuine type error read as
  clean and CI caught what I had called verified. The same shape in a mutation harness —
  `echo "$(basename $f) exit=$?"`, where the command substitution runs first and resets `$?` —
  briefly convinced me a working guard was broken. **Redirect to a file and test the command's own
  status**, never a pipeline's tail.
- **A RATIO ACROSS CURRENCIES NEEDS A RATE PER BAR, AND `fx_rate` HELD THREE DAYS.** BHP and Shell
  report in USD and trade in AUD and GBP, so they had no P/E at all — correct, but not the last
  word: the conversion is arithmetic and the rates are free. Spot is enough to reprice a market cap
  TODAY and useless for a SERIES, because converting a 2021 bar with today's rate is wrong by every
  intervening move and looks ordinary. `fx-rates` now backfills ten years of WEEKLY rates (Yahoo's
  chart endpoint, `range=10y&interval=1wk`, ~520 bars) and the view joins each bar to the most
  recent rate AT OR BEFORE it — nothing interpolated, because a rate we did not observe is not a
  rate. It converts the METRIC, not the price: re-denominating the price would make this view
  disagree with `price_series` about what a share costs. `fx_converted` is its own column because
  "comparable" and "made comparable" are different facts. Subunits (ILA, ZAC, KWF) get history
  derived from the parent in the SAME pass, or a subunit whose parent has ten years and which has
  three days silently falls back to spot for every historical bar.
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
- **`market.security_officer` / `security_eps_history` / `security_filing` / `earnings_calendar` /
  `insider_trade` / `security_profile` all landed 2026-08-21..22** with backlogs bounded by fund
  weight and cursors rather than negative caches — boards, filings and earnings dates all change, so
  an absence is never permanent for any of them.
- **alpha_vantage SERVES US LISTINGS, AND A SUFFIXED SYMBOL HANGS RATHER THAN ERRORING.**
  `historical_eps?symbol=ASML.AS` produced `error sending request` after the 20s timeout while
  `security-management` wrote 30 officers in the same minute — which is what ruled out the service
  and pointed at the symbol. On a 25-call-a-day budget a timeout is not slowness, it is the whole
  day's quota. The backlog therefore takes the **US ticker** (not `coalesce(provider_symbol,
  ticker)`) and requires **no exchange suffix** — a dot is how every venue is spelled here, a US
  listing never has one, and an ADR like TSM has a bare ticker BECAUSE it is a US listing, which is
  why the test is on the symbol rather than the company's country. **Fourth time provider-symbol
  versus US-ticker has decided a resource.**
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
- **A MARKET CAP IS IN THE COMPANY'S OWN CURRENCY, so ranking on it is not ranking by size.**
  `security_peers` uses `security_market_cap_usd` (migration 73); the raw column would put a
  ¥3,000,000,000,000 company beside a $3,000,000,000 one. The fixture makes the two rankings
  DISAGREE — a ¥1.5tn company is ~$10.05bn against a $10bn subject, so converted it is the NEAREST
  peer and raw it ranks last. Distance is a LOG RATIO: a $40bn gap means one thing between two
  $50bn companies and nothing between two $2tn ones.
- **A COMPANY EXPECTED TO LOSE 0.10 THAT LOSES 0.05 HAS BEATEN THE ESTIMATE.** Dividing a surprise
  by the SIGNED consensus rather than its magnitude reports that as -50% and flips the sign for
  every loss-making security. And `earnings_calendar.period_ending` is a MONTH while a metric's
  `as_of` is a DATE: a 52/53-week fiscal calendar closes on the Saturday nearest the month end,
  landing in the FOLLOWING month about half the time, so an exact month match silently drops most of
  US retail and tech. Widen by a week each side — and make the fixture's quarter end OUTSIDE the
  named month, or the mutation passes clean.
- **`management` COSTS ONE YFINANCE CALL PER SECURITY AND DOES NOT BATCH**, on the budget four other
  backlogs already share — 12,350 equities is ~50 days of it for a list of names. Bounded to
  securities that are >=0.5% of a tracked fund (~2,300) with a page of 15, because this is the least
  urgent thing on that budget. **Scoping the population is what makes an expensive resource
  affordable rather than skipped.** Its serving view flags the CEO by TITLE: ordering by pay puts
  whoever received the largest grant that year first, which is not who runs the company.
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
- **A THRESHOLD NOBODY HAS WATCHED FIRE IS AN ASSUMPTION.** Three versions of that check shipped on
  a claimed number. It now has `--self-test`, which runs the real statistic over synthetic discrete
  and cumulative series (0.93 vs 3.10 against a ceiling of 2.0) and fails if they stop separating —
  no database, so `quality.yml` runs it on every PR. Note the env lookup had to move to
  `os.environ.get`: read at import, it killed the offline mode on a missing variable before argv
  was parsed.
- **A TABLE THAT ONLY GROWS LOOKS EXACTLY LIKE A HEALTHY ONE.** Every other market-verify check
  asserts data EXISTS; none can see a retention rule that stopped running. `earnings_calendar` and
  `security_news` both prune at 90 days from TypeScript inside their resource, so a failing resource
  or an edited cutoff turns a bounded table unbounded in silence. `check_retention_is_enforced`
  watches them at 120 days — deliberately looser, because a few days over means the cron is late
  (which `check_resource_health` reports better) and a month over means the delete is not happening.
  Verified in production first: a row seeded 200 days back was pruned on the next run and a 30-day
  row survived.
- **TWO ENDPOINTS FROM THE SAME PROVIDER CAN HAVE OPPOSITE CONTRACTS.**
  `equity/fundamental/filings` accepts `cik` directly; `equity/ownership/insider_trading` REQUIRES
  `symbol` and rejects a CIK. So the filings resource needs no symbol resolution at all while the
  insider one needed the US ticker and failed 12 of 26 on the display symbol. Check the parameter
  list (`/openapi.json`) rather than assuming a provider is consistent with itself.
- **`form_type` FILTERS AND `form_group` DOES NOT.** Unfiltered, `filings` is dominated by Form 4s
  and 144s. `form_type=10-K,10-Q` returns exactly those two (comma separated, measured).
  `form_group=annual` returns Form 4s regardless — a no-op that reads as a working filter returning
  honest results, which is the worst kind of wrong.
- **A FOREIGN PRIVATE ISSUER FILES 20-F AND 6-K *INSTEAD OF* 10-K AND 10-Q**, never as well — BABA
  returns twelve 6-Ks and no 10-Q. Any rule classifying filings must know both vocabularies, or
  every foreign annual report is labelled an "event": the same shape as the binary-conditional-over-
  three-values bug already recorded here.
- **THE SPLIT IS THE FEATURE IN A FILING LIST.** A company files dozens of 8-Ks a year and one
  annual report, so a date-ordered list buries the 10-K under press releases. The fixture proves it
  by making the 10-K the OLDEST row — a panel that merely sorts by date puts it last, and flattening
  the groups fails both the ordering and the grouping check.
- **A 400 THAT NAMES THE ABSENCE IS AN ANSWER — read the message, not the status.**
  `No Form 4 data was returned for BBVXF` arrives as HTTP 400; BBVXF is a thin OTC
  foreign-ordinary line whose company is not a US registrant, so there is no Form 4 and never will
  be. Counting it as a failure left the cursor unadvanced and brought the same securities back every
  run — 8 of 30 on the run that surfaced it. The TRANSPORT branch is deliberately kept separate: a
  deploy restarted openbb-api and every call returned `client error (Connect): tcp connection
  refused` for about a minute, and advancing on that would make a thirty-second restart cost a week
  of staleness. Three outcomes, not two: answered with data, answered with nothing, and did not
  answer.
- **`not-supplied` IS AN ABSENCE WEARING A VALUE.** nasdaq sends it in `reporting_time` for
  companies that have not said which side of the bell they report on, and rendering "26 Aug 2026 ·
  not supplied" is worse than the missing field it actually is — a missing field gets dropped
  silently, this one looks like information. Found by reading live rows, not the fixture. Proving
  the guard needed BOTH halves mutated: changing only the fixture turned a different assertion red
  and said nothing about this one.
- **SEC ONLY KNOWS US REGISTRANTS, SO ASK IT BY THE US TICKER — the mirror of migration 39.**
  `equity/ownership/insider_trading` requires `symbol` and rejects a CIK outright (`cik=` answers
  *Field required: symbol*, `symbol=<cik>` answers *CIK not found*), so the CIK this schema holds
  cannot be passed to the thing that needs it. And the DISPLAY symbol is wrong here: Bunge's primary
  listing is `BG.VI`, SEC has no CIK for a Vienna line, and the first real run failed 12 of 26 on
  exactly that while `BG` works. `security_identifier`'s `ticker` is OpenFIGI's US lookup — the
  WRONG symbol for prices (migration 39: a thin OTC foreign-ordinary line for 365 of 900 sampled
  securities) and the RIGHT one for SEC. **Same company, two correct answers, different questions**,
  which is why neither can be "the symbol". Found by reading `failed: 12` beside `written: 586`,
  not by the counts.
- **`PGRST_DB_MAX_ROWS` HAS NOW COST THREE DEFECTS, SO IT IS A GUARD RATHER THAN A THIRD FIX.**
  The earnings resource loaded `symbol_security` (12,090 rows) in ONE select, got 1,000, and matched
  **22 of 753** companies with NVDA and CRM unresolved — `matched: 22` reading as a fact about
  coverage rather than about paging. `logic-check` now fails on any SELECT from a large table left
  unnarrowed by `.in(`, `.eq(`, `.limit(`, a range filter or a `head: true` count. **The first
  version matched any `.from(` and reported eight offenders, all upserts** — a guard that cries wolf
  on writes is a guard someone deletes, so it requires `.select(` in the statement. Proven by
  reintroducing the defect, not by reading it.
- **A NET SHARE FIGURE MISREPRESENTS INSIDER ACTIVITY, AND THE ARITHMETIC IS RIGHT.** One officer
  exercising a large option grant outweighs a dozen colleagues buying, so a summary reporting only
  net shares says "insiders sold" about a company four of them were buying.
  `security_insider_summary` therefore counts distinct PEOPLE on each side as well, and the UI leads
  with the people. The fixture has to make the two DISAGREE — four buyers against one much larger
  seller — and must give one buyer TWO trades, or `count(*)` and `count(distinct owner)` return the
  same number and dropping the people count passes clean. It did, until that was fixed.
  **No buy/sell verdict is offered**: selling is often a scheduled 10b5-1 plan, tax withholding on
  vesting or diversification, and only buying carries a conventional signal — a bullish/bearish
  badge would be an interpretation the data does not support. Asserted both ways.
- **`insider_fetched_at` IS A CURSOR AND IS DELIBERATELY NOT NAMED `%_missing_at`.** Insiders keep
  trading, so "no Form 4 this week" is never a permanent fact about a company — a negative cache
  here would be a claim about the future. The cursor is also NOT advanced when a fetch fails: a
  security we could not ask about must come back next run, not wait a week because the attempt
  errored. Contrast every `%_missing_at` column, which records a settled absence.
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
- **`equity/profile` CARRIES A COMPANY'S WHOLE IDENTITY AND `security-profiles` DISCARDED IT** —
  `long_description`, `employees`, `company_url`, `hq_address_*`, `beta`. Sixth instance of "the
  answer is already in a response you fetch". But it is **NOT "zero new calls"**: `pending_profile`
  asks about the SECTOR and is drained, so widening that handler fetches nothing and the columns sit
  empty — migration 56's exact failure. A new field filled by an existing resource needs its own
  backlog. It goes in `market.security_profile`, not on `security`: a description is a paragraph and
  that table is joined by the spine matview and every serving view.
- **A CURRENCY WITH NO HISTORY MUST NOT BE RE-ASKED — fifth instance of the negative-cache rule.**
  Yahoo carries exactly ONE bar for `GELUSD=X`, so the FX history backfill SUCCEEDS, writes a single
  recent row, and "has a rate older than 90 days" stays false: the lari was re-fetched eight times a
  day for ever. Nothing errored and no count showed it — the tell was the same currency appearing in
  `historyFor` on consecutive runs. `market.currency.history_missing_at`, 30 days not never, because
  a pair not quoted today may be quoted next quarter. Report "the provider has none" separately from
  "we could not fetch": only the second suggests something is broken.
- **`pg_isready` AND `psql -c 'select 1'` ARE BOTH USELESS AS READINESS CHECKS for a postgres
  container** — it runs a TEMPORARY server on the same socket during init, so both succeed before
  the real server is up. The symptom is the entire behaviour suite failing with
  `relation "market.security" does not exist`, which reads as a catastrophic migration break and is
  a container race. Retry the thing you actually need (creating the roles) until it sticks.
- **A BACKLOG PROBE MUST NOT BE A PAGE — I shipped this file's own headline bug again, one day
  later.** The FX history backlog asked "which currencies have a row older than 90 days" by
  SELECTING those rows; `PGRST_DB_MAX_ROWS` caps that at 1,000 and the backfill writes ~520 rows per
  currency, so after two currencies the probe could not see past its own page and re-fetched the
  same four for ever. Three consecutive production runs returned an identical `historyFor` with no
  failures, which reads as throughput. Every other backlog here is a VIEW for exactly this reason.
  A count (`Prefer: count=exact` + `Range: 0-0`) would also have been sound but needs one request
  per entity; the anti-join is one request total.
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
- **THE REPORTING CURRENCY WAS ALREADY FETCHED AND STORED — fifth instance of "the answer is
  already in a response you fetch".** Quarterly statements for foreign filers produced metrics and
  TTM and STILL no P/E, because the income/balance/cash endpoints carry no currency field, so every
  yfinance-derived metric has `currency_code` null and the gate correctly declined to divide.
  Samsung showed a net margin of 21.46% beside an empty P/E. `equity/fundamental/metrics` carries
  it and `security_fundamentals.raw->>'currency'` had held it all along. **It is the REPORTING
  currency, not the quote currency, and that was settled by probing the securities expected to
  DISAGREE**: BHP.AX quotes AUD and answers **USD**, SHEL.L quotes GBP and answers **USD**, while
  005930.KS and 7203.T answer their own KRW and JPY. Had it been the quote currency, using it would
  have made every ratio pass the gate that exists to stop dividing dollars by kroner. It is a
  FALLBACK and never an override — a metric that states its own currency states it from the filing.
- **A `\i` PATH RESOLVES AGAINST THE CLIENT'S WORKING DIRECTORY.** A test that runs a real
  migration with `\i /repo/stack/...` passes in the local container (repo mounted at `/repo`) and
  fails in CI, which runs psql from the checkout root. Use a repo-relative path — an absolute one
  fails only in the one place you cannot iterate quickly.
- **A MUTATION HARNESS THAT PIPES SQL THROUGH STDIN CANNOT REACH A TEST THAT READS THE FILE.**
  `a-promoted-currency-must-be-a-currency.sql` runs the migration with `\i`, so every mutation of
  the promotion statement was certified as guarded while the clean file was what actually ran. Write
  the mutated file to disk. Fifth form of "verify the mutation reached the thing under test", after
  `sed` mis-escaping, wrong indentation, a migration that never applied, and a fingerprint that
  returned an empty string.
- **A PYTHON MUTATION THAT KEEPS THE FILE'S SIZE CAN OUTLIVE ITS RESTORE AS BYTECODE.** Python
  trusts a `.pyc` whose recorded source SIZE and mtime IN WHOLE SECONDS match the file. Mutating `>`
  to `<`, running the tests and restoring the file within one second leaves the mutated bytecode
  valid, so every later run executes the mutation from the restored file. Measured 2026-10-27 on
  `facets/fiscal.py`: the suite failed under every hash seed while the source was correct and the
  import editable, and one earlier failure "did not reproduce" for the same reason. It also makes a
  LATER mutation look caught. Run Python mutation harnesses with `PYTHONDONTWRITEBYTECODE=1` and
  clear `__pycache__` first. Sixth form of "verify the mutation reached the thing under test".
- **THE PostgREST ROLE'S STATEMENT TIMEOUT IS EIGHT SECONDS, and it is a THIRD limit distinct from
  the 90s worker budget and the 3s anon ceiling.** Measured 2026-08-21 on `derive_ttm`: 100
  securities 2.7s, 200 4.1s, **400 8.1s and cancelled**. The cost is SUB-LINEAR (a fixed ~1.2s plus
  ~0.015s per security), so a bigger page looks tempting right up to the cliff. Size a page against
  the timeout that actually applies, and LOOP it to the worker deadline rather than enlarging it —
  looping drains more per run and cannot fall off the cliff as the data grows.
- **A PRICE-BASED RATIO WAS A US-ONLY FEATURE AND NOTHING SAID SO.** Measured 2026-08-21 against
  the deployed `security_ratio_series`: AAPL/MSFT/NVDA return a P/E; **SAP.DE, 7203.T, 005930.KS,
  ASML.AS, TSM and BABA return NO ROWS AT ALL**. SAP.DE has price bars and statements back to 2016
  and only ANNUAL metrics — `derive_ttm` needs four consecutive quarters, and quarters came only
  from SEC XBRL `companyfacts`, which needs a CIK. **3,516 securities have one against 12,350
  equities**, so 72% of the universe could not show a valuation ratio and the section simply did
  not render. The fix was one parameter: `equity/fundamental/{income,balance,cash}
  ?provider=yfinance&period=quarter` returns 5 quarterly periods for all of them (Nestlé excepted —
  Swiss issuers report SEMI-ANNUALLY, a fact, not a failure). **The SEC path is annual-only
  (`period=quarter` answers 422) and the yfinance statement call passed `limit=4` with no `period`
  at all**, so nobody had checked what fraction of the universe the feature could serve. Ask that
  question of any feature built on a provider-specific key.
- **QUARTERLY DOES NOT BATCH — two symbols in one request return ZERO rows**, which is the same
  reason `STMT_BATCH` is already 1. Three calls per security against a rate-limited provider makes
  `security-quarters` the most expensive backlog per security in the system, hence a scoped
  `pending_quarters`: SEC filers excluded (paying to overwrite a 17-year record with a 5-quarter
  one), securities with no annual statements excluded (nothing shows the provider answers for that
  symbol), ordered by FUND WEIGHT rather than market cap.
- **A FISCAL-YEAR END IS BOTH AN ANNUAL PERIOD AND A FOURTH-QUARTER ONE.** `security_statement` was
  keyed `(security_id, statement, period_ending)`, so SAP's 2025-12-31 arriving twice would have
  silently replaced the annual revenue with three months of it — **wrong by a factor of four, in
  the right units, with no error and an identical row count**. `period_type` had to join the key,
  and with it BOTH writers' `onConflict` **and both dedupe keys**: a stale dedupe key drops the
  quarterly row as a duplicate of the annual one before the upsert ever sees it.
- **A WHOLE-UNIVERSE PASS IS NOT A STATEMENT, AND IT PASSES UNTIL THE DATA GROWS.**
  `derive_ttm(null)` recomputed everything in one statement: 83,247 rows in ~14s when
  `security_metric` held 55,390 quarterly rows. The XBRL rebuild took that to **1,390,700** and
  every call began returning `canceling statement due to statement timeout` — and because
  `security-metrics` calls it last, the whole resource reported `ok: false` and the metric layer
  stopped. Found by driving the new resource and READING THE RESPONSE (`written: 103, ttm: 0`
  beside a timeout), not by a row count. I blamed the primary-key change from the previous PR
  first; the counts disproved it, and `security_statement` answered reads in 95ms throughout, so
  nothing was lock-blocked. **The input grew; the statement did not change.**
- **A PAGE OVER AN ANTI-JOIN ADVANCES HOWEVER IT IS ORDERED, WHICH MAKES THE OBVIOUS MUTATION
  USELESS.** Mutating `derive_ttm`'s page to `order by security_id limit 1` still PASSED — a
  derived security leaves `pending_ttm`, so any ordering terminates. The defect being guarded is a
  source set that never SHRINKS, so the mutation has to select straight from the metrics table.
  A mutation that changes the code without changing the behaviour certifies the guard falsely.
- **A FINGERPRINT READ THROUGH `psql -c` INSIDE A SHELL STRING RETURNED EMPTY, AND CERTIFIED FIVE
  MUTATIONS AS NO-OPS.** Every comparison was `'' == ''`. Read the fingerprint from a FILE
  (`psql -tAf`) and assert its length before using it — a fingerprint that cannot fail certifies
  everything. Fourth form of "verify the mutation actually reached the database", after `sed`
  mis-escaping, a pattern with the wrong indentation, and a migration that never applied.
- **`create or replace view` MEANS THE LAST FILE WINS OUTRIGHT — copy the CURRENT definition, not
  the one that introduced it.** Migration 106 rebuilt `symbol_cache_classification` from migration
  **050**'s nine entries, silently deleting the eight added by 059/067/087/088/094/095/097.
  `tests/negative-caches-are-classified.sql` named all eight; without it every negative cache added
  in three weeks would have stopped being cleared by a corrected symbol, invisibly.
- **A RATIO IS COMPUTED PER BAR, AND MIXING PERIOD TYPES IN ONE SPAN PARTITION IS A BUG THAT
  TYPE-CHECKS.** financecharts stores `ADJ close` + `DILUTED EPS TTM` and divides; storing P/E
  would be a row per security per day per ratio, all stale the moment a restatement lands. So
  `market.security_ratio_series` joins each metric to the bars in the range it governs
  (`[as_of, next as_of)`) — a metric is STEPWISE, and a P/E that drifted between reports would be
  market movement that never happened. The trap: selecting `ttm` AND `quarter` for one metric puts
  both in the same `lead()` partition, so they cut each other's spans into fragments and the
  pivot's `max()` silently takes whichever number is BIGGER — a P/E four times off, on a chart,
  with nothing to indicate it. A **flow** takes `ttm` and a **stock** takes the latest `quarter`,
  selected by joining `metric.is_flow` (the same column `derive_ttm` sums on) rather than by a
  local list that can drift from it. Two further rules the mutations forced out: **EPS must FALL
  across reports in the fixture**, because with a rising series an unbounded span still yields the
  newer value through `max()` and the bug is invisible; and **two unknown currencies are not a
  match** — `null = null` is not true, but writing the test as `is distinct from` makes them equal
  and a metric of unknown currency gets divided into a price of unknown currency.
- **`security-xbrl` IS BOUNDED BY MEMORY, NOT BY THE 90s BUDGET, AND THE PRESSURE IS CUMULATIVE.**
  Measured 2026-08-21: 40 filers = 13s of the 90s budget and 0 failures; 100 filers is killed by
  the supervisor at 15s (`WorkerRequestCancelled`) — companyfacts payloads are 3-7MB each, so the
  page is a memory budget wearing a time budget's clothes. Raising it is the obvious optimisation
  and it is the wrong one. Worse, three runs 31s apart AT the safe page still got the third worker
  killed, so the GAP between runs is as load-bearing as the page size (45s holds). And a killed
  worker never calls `finish_refresh`, so it holds the in-flight lock for ~2 minutes — hammering
  through that costs more than waiting it out, and the `skipped: fresh or in flight` it returns
  reads as a TTL skip rather than as the wreckage of the previous call.
- **A ONE-OFF TIMEOUT RIGHT AFTER A DEPLOY IS CONTENTION, NOT A PAGE SIZE — RE-MEASURE BEFORE
  FIXING.** `security-metrics` answered `canceling statement due to statement timeout` on its
  first post-deploy call at the default 4,000-row page, which reads exactly like the documented
  "unlimited exceeded the statement timeout" failure, and I reported it as a defect that would
  leave TTM permanently underived. Three subsequent runs at 4,000 and 2,000 completed in ~12s. The
  first call was competing with the deploy's own tail (matview refresh, PostgREST reload). One
  observation of a timeout is a measurement of that moment, not of the page.
- **AN EMPTY RESPONSE BODY IS AN ANSWER ABOUT THE SYMBOL, AND A BARE TICKER IS NOT A US LISTING.**
  Measured 2026-08-22 on one alpha_vantage key seconds apart: `ASMLF` returns `{}` — an object with
  **zero keys**, not even `symbol` — while `ASML` returns 108 quarters and `MSFT` 122. So the empty
  object is about the SYMBOL, not the quota and not the endpoint, and that key count is the whole
  discriminator: a renamed field would still leave `symbol` and `annualEarnings` behind, so it can
  never be mistaken for a symbol the provider does not carry. Without a way to record "asked, not
  carried", the weight-ordered backlog re-asked the same head every run for ever — **fifth instance
  of that stall**. The deeper cause is upstream: migration 123 had stopped feeding suffixed symbols
  (`ASML.AS`) by taking the US ticker and rejecting dots, but **OpenFIGI's US lookup returns the
  thin OTC foreign-ordinary line** for most foreign companies — `ASMLF`, `BUDFF`, `ICTEF`, `TSMWF` —
  which carry no suffix and are not US listings either. **621 of 1,015 backlog rows**, i.e. 62%, at
  three calls a run against a 25-a-DAY quota: twenty-six days of budget to learn, one call at a
  time, that an OTC line is an OTC line. The filter is the **venue already in `market.listing`**,
  never the shape of the symbol (`security-symbol-repair` records why pattern-matching a ticker
  rewrites working ones), and it takes **ANY** US listing rather than the primary one so an ADR
  survives — only 10 of 394 differ, but the inclusive test stays right when `is_primary` is wrong.
  **I first wrote that each excluded company is separately held under the row carrying its US
  listing, having checked `ASMLF`/`ASML` and `TSMWF`/`TSM`. Measured properly: only 2 of the top 40
  excluded by weight have a US-listed sibling** — the two I checked were the exception. Same
  "probe with symbols you expect to FAIL" rule this file already records, ignored while writing a
  rule down. The decision is unchanged (AB InBev is held only as `BUDFF` — its US rows are BONDS
  with no symbol — and `{}` is the answer either way, so the filter spends no call to learn it),
  but the GAP is real: ~610 large holdings have no symbol this pipeline holds that alpha_vantage
  can serve, and closing it means resolving the ADR (`NVO`, `BUD`) — a symbol-resolution problem,
  not an EPS one.
- **A FIXTURE MUST KEEP THE OLDER RULE LOAD-BEARING WHEN A NEWER ONE WOULD ALSO EXCLUDE THE ROW.**
  The existing quota test's suffixed security had no listing at all, so once "must have a US
  listing" shipped, the suffix assertion would have passed under EITHER rule and migration 123's
  filter could have been deleted unnoticed. Giving that fixture row a US listing on purpose is what
  keeps the suffix rule the only thing excluding it — the same "make the candidate rules disagree"
  discipline, applied to a rule that already existed rather than the one being added.
- **A RATE LIMIT AT CALL TWO OVERWRITES THE REAL FAILURE AT CALL ONE.** The first production run
  reported a quota problem while an unanswerable symbol was the actual story, because only
  `lastError` was kept. Report both ends of a run. And pace to the rate the provider NAMES — "1
  request per second" was sitting in its own throttle text, and three calls back to back tripped it
  on the second, which marks nothing and wastes the page.
- **A KEY WIDENED IN THE SCHEMA MUST BE WIDENED IN EVERY READER, AND THE VERIFY SCRIPT IS THE ONE
  THAT GETS FORGOTTEN.** `market-verify` failed with *27 derived metrics disagree with the filing
  they came from* and **the data was right in every case**. `check_derived_metrics` indexed
  statements on `(statement, period_ending)`, so a security holding BOTH an annual and a quarterly
  filing for 2025-12-31 kept whichever row the dict saw last and compared an annual metric against
  three months of revenue. **The arithmetic named it before the code did**: every disagreement had a
  served/filing ratio of 2.9-4.8, which is a year over a quarter, not drift. Verified directly —
  annual metric 595,965,682,000 against annual filing 595,965,682,000, quarterly 150,188,010,000
  against quarterly 150,188,010,000, both correct and paired crosswise. Migration 106 had already
  put `period_type` into the primary key, both writers' `onConflict` and both dedupe keys for
  exactly this reason; the verify script was the one place it never reached. **When a fiscal-year
  end can also be a Q4, grep for every reader keyed on `(security, period_ending)` before believing
  any of them.**
- **A HALF-MUTATION THAT BREAKS THE HARNESS PROVES NOTHING — it fails for the wrong reason.**
  Reverting only the index key, or only the lookup, makes the two tuples different lengths, so
  nothing matches and the check fails via its own `checked == 0` guard. Both "caught" the mutation
  and neither tested the rule. Only reverting BOTH — the exact pre-fix state — reproduces the real
  failure. Ask what the mutation makes the code DO, not merely whether the guard went red.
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
- **A CONTROL TABLE THAT NOTHING READS IS DECORATION, AND CREATING IT IS ONLY HALF THE CHANGE.**
  Migration 163 created `market.filing_form` explicitly to retire the hardcoded
  `report_type in ('10-K','10-Q','20-F','40-F')` in `pending_segments` — and left the list in
  place, so the table shipped and was read by nothing for a release. Same blind spot as
  `exchange-listings` being deployed, reachable and absent from the cron, and `untracked_listing`
  calling 9,976 tracked companies untracked. **And a vocabulary is usually carried in more than one
  clause**: the form list appeared BOTH in the eligibility filter and in the annuals-first sort key,
  so replacing only the obvious one leaves a second copy free to drift.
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
- **ONE OVERSIZED DOCUMENT WEDGED A RESOURCE FOR TWO DAYS, AND A KILLED WORKER IS NOT A FAILED
  ONE.** `security-segments` parsed nothing from 2026-08-30 08:22 to 09-01: the supervisor killed
  the worker on every firing in under two seconds, **even with a page of ONE**. The filing at the
  head was American Electric Power's 2015 10-K — `aep-20151231.xml`, **127.72 MB**. A JS string is
  UTF-16, so the text alone is ~256 MB against a 256 MB worker before parsing. Utilities tag every
  subsidiary and sit far outside the measured range (AAPL 0.74 MB, AMZN 1.98, Cemex 6.53, Diageo's
  20-F 10.92 — the largest known to parse). **It was a PERMANENT head-of-line block**: a filing is
  stamped `segments_parsed_at` only after a successful parse, and a killed worker does not throw,
  it DIES, so nothing is stamped and the same document returns at the head for ever. Second
  head-of-line block in this resource after the depth-first ordering. The size was in `index.json`,
  which `findInstanceUrl` already fetches and was discarding — gated at 32 MB, with a second
  `Content-Length` gate for the HTML-index fallback that carries no size, and counted as
  `tooLarge` rather than `noInstance` because a refusal and an absence are different facts.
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
- **CAPABILITY IS NOT A PROPERTY OF COUNTRY, AND "HAS A CIK" IS NOT "CAN HAVE SEGMENTS".** The
  coverage model keyed on the CIK, which is the same question only while SEC is the sole source —
  and DART is measured viable through the same parser. Measured 2026-08-29, the reach is:
  **China 2,325 equities / 14 SEC-reachable · Europe 1,438 / 260 · Japan 1,368 / 103 · India 645 /
  0 · Taiwan 535 / 2 · Korea 466 / 0.** TSMC is Taiwanese and files with SEC (787 non-US securities
  file a 20-F or 40-F), so "country → source" is wrong: capability is HOLDING A REGISTRATION, which
  is what `cik` was. `market.disclosure_source` / `security_filer` / `disclosure_coverage` /
  `filing_form` make a regulator a ROW, and SEC deliberately has NO rows in `disclosure_coverage`.
  **Three states, not two**: `held`, `resolvable` (jurisdiction has an ENABLED source, id
  unresolved — the addressable backlog) and `none`. The old yes/no could not tell a Korean company
  from a Cayman shell. `enabled` defaults to FALSE, or a source with no resource advertises work
  nothing can do.
- **AN INDUSTRY MUST BELONG TO THE SECTOR IT IS SERVED UNDER, AND THE TAXONOMY MINTS ONE NODE PER
  (SECTOR, PROVIDER INDUSTRY NAME).** `security_current` picked a level-2 node with `n.level = 2`
  and NO parent constraint, while `sector_constituents` had always required
  `n.parent_id = tn.node_id`. Uber carries `industrials` (level 1) *and*
  `information-technology--software-application` (level 2, parented under information-technology),
  because `security_taxonomy` is many-to-many and 499 securities sit in two sectors — so the stock
  page showed **sector industrials, industry Software - Application**, an industry from a sector it
  is not served under. Seven securities; after the fix they show NO industry rather than a wrong
  one (7,754 → 7,747).
  **CORRECTION TO THE FIRST DIAGNOSIS: `industrials--software-application` is NOT a fake bucket.**
  It is a real level-2 node whose parent IS `industrials` — the taxonomy creates a node per
  (sector, provider industry name), so `software-application` legitimately exists under
  industrials, information-technology AND financials. That fragments the industry dimension into
  near-duplicate rows on `Completeness by industry`, which is a separate observation and not a
  defect in the parent fix. I asserted "industries no taxonomy contains" before checking
  `taxonomy_node.parent_id`, and it was wrong.
- **A COMPLETENESS LABEL THAT OVER-CLAIMS IS WORSE THAN A MISSING ONE.** `complete %` read as "we
  have everything about this" and meant "holds the nine facets in `required_facet`" — a country
  could read **100%** while not one of its companies had a business line. The gate was right and
  only the LABEL was wrong, so it keeps its meaning as `core %` and a second number carries breadth
  (`present_facets / applicable_facets` over 23 facets). Applicable EXCLUDES the four
  regulator-sourced facets where no regulator can serve the security — charging a Cayman shell for
  a segment it can never have is the ETF/`price` miscalibration that made 74 funds read 0%.
- **A LATERAL IS EVALUATED PER ROW; `as materialized` IS THE DIFFERENCE BETWEEN 15 ms AND 204 ms.**
  `security_disclosure` shipped as two LATERAL lookups and ran two nested loops **27,600 times
  each**, taking `coverage_current` from 228 ms to 596 ms (+160%) against a view that must stay
  under the role's 8-second timeout. Rewritten as materialised CTEs over small sets (one row per
  security holding a filer id, one per covered country) it is 15 ms and the view is 326 ms (+43%).
  PostgreSQL 12+ INLINES a CTE by default, which reintroduces the per-row evaluation — the same
  reason `coverage_current`'s own `base` is materialised.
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
- **A MUTATION THAT RENAMES SOMETHING IS NOT A MUTATION.** Testing whether a trigger was
  load-bearing, the mutation renamed `security_cik_to_filer` to `..._disabled` — a trigger with a
  different name still fires, so the harness reported MISSED while the sentinel (checking the old
  name was gone) reported the mutation had applied. Two further runs were contaminated by rows a
  PREVIOUS mutation left behind: control tables upsert `do nothing`, so reverting the FILE does not
  undo the row, and a stray `('sec','KY')` made a later verdict fire for the wrong reason. **A
  mutation harness against a database must rebuild it**, not restore the file.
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
- **AN UNKNOWN SYMBOL GETS AN EMPTY 200 FROM NSE, SO ASKING WRONGLY LOOKS EXACTLY LIKE SUCCESS —
  and I shipped India on a probe of three symbols that happened to match.** `pending_in_history`
  was built on `market.listing.symbol` because RELIANCE, HDFCBANK and INFY all work. Measured
  2026-09-06 against NSE's published equity list, only **239 of 645** Indian equities carry a
  listing symbol NSE recognises; the rest hold a vendor abbreviation — `SUEL` for SUZLON, `HUVR`
  for HINDUNILVR, `BAF` for BAJFINANCE, `MSIL` for MARUTI, `KMB` for KOTAKBANK, `HNDL` for
  HINDALCO. Confirmed against the provider: `SUEL` returns 0 results and `SUZLON` 39; `HUVR` 0 and
  `HINDUNILVR` 38. `in-filings` therefore reported `walked: 6, mapped: 0, failed: 0` — a resource
  succeeding at asking the wrong question, with **no count in the system able to show it**. This
  is "probe an endpoint with symbols you expect to FAIL" broken while implementing the feature that
  rule protects, and the FOURTH time provider-symbol-versus-something-else has decided a resource
  (after the OTC foreign-ordinary line, `BRK/B` vs `BRK-B`, and the Bloomberg `*`//` spellings).
  Fixed in migration 190 by joining NSE's own keyless `EQUITY_L.csv` on **ISIN** — measured to hold
  2,570 rows with 2,570 DISTINCT ISINs, no blanks and no ISIN claimed by two symbols, which is what
  makes it a safe key rather than an assumption. Coverage 37% -> **97%**; live, `in-filings` went
  from `mapped: 0/6` to `6/6` with 221 filings. **The resolved id is a PREFERENCE over the listing
  symbol, never a filter** — replacing it silently drops the 17 companies NSE does not list.
- **AND THE NORMALISER GENERALISES PAST `INDAS_`, WHICH WAS UNVERIFIED WHEN IT SHIPPED.** Indian
  filers use at least three taxonomies — `INDAS_*`, `BANKING_*` and `NBFC_INDAS_*` — and the first
  real run parsed Axis Bank's BANKING instance into Corporate/Wholesale Banking, Retail Banking,
  Treasury and Other Banking Business. Nothing had tested that; it happens to work because the
  normaliser keys on the segment axes rather than the taxonomy prefix.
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
- **A MEMBER'S KIND IS NOT ITS AXIS'S KIND.** A company whose reportable segments are GEOGRAPHIC
  files countries on `us-gaap:StatementBusinessSegmentsAxis`, because that is what it reports.
  Measured there: `country:TW` 299.4bn, `srt:NorthAmericaMember` 178.2bn, `srt:AsiaPacificMember`
  53.8bn. Reading the kind off the axis put **41 of 113** unmapped members in a curation queue
  asking a human to give Taiwan a *product* concept — a wrong answer waiting to be curated rather
  than a missing one — and left a latent bug: `derive_segment_classification` picks the axis with
  the most MAPPED members, so mapping one region member would write WHERE a company earns into
  `security_taxonomy` as WHAT it does. `market.segment_member` resolves the published members and
  the ISO ones are **DERIVED from `market.countries`**, never authored; `country_iso2` stays null
  for a region, because `us-gaap:NonUsMember` is everywhere-except-the-US and
  `ifrs-full:CountryOfDomicileMember` resolves per filer.
- **A COMPLETENESS NUMBER THAT IS STRUCTURALLY UNREACHABLE GETS IGNORED WITHIN A WEEK, AND TAKES
  THE REAL REGRESSIONS WITH IT.** Segment disclosure is SEC-only, so 8,834 of 12,350 equities can
  never have one; putting `segments` in `required_facet` would report ~71% of the universe
  permanently broken against correct data — the ETF/`price` miscalibration at four times the scale.
  The fix is a **DIMENSION, not a required facet**: `sec_filer` splits the population, so segment
  coverage is measured against companies that can have it. Measured on the fixture — SEC filers
  75%, non-filers 0%, whole universe 22.5%, that last being exactly the misleading figure the split
  exists to correct.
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
- **A GUARD'S SENTINEL CAN MATCH A SUBSTRING OF SOMETHING ELSE AND REPORT A REAL MUTATION AS
  NOT-APPLIED.** Checking that a `sec_filer` DIMENSION had been removed with
  `definition like '%sec_filer%'` matched the surviving `is_sec_filer` base COLUMN, so a mutation
  that had applied perfectly reported "did not reach the db". The failure direction is the safe one
  — it under-claims rather than certifying a no-op — but it costs a real guard. Anchor a sentinel
  on the syntax that distinguishes the two (`union all.*'sec_filer'::text`), not on the name.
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
- **A GUARD CAN FIRE ON ITS OWN BLIND SPOT, AND THAT IS NOT DRIFT.** `check_derived_metrics` began
  reporting `compared 0 values` the day `security-xbrl` started: it samples `security_metric` by
  recency, the newest rows were all `sec-xbrl`, and those are written straight from company facts
  with no `security_statement` to compare against. Failing loudly was correct — a check that
  verified nothing must never read as one that passed — but the fix is to scope the sample to what
  the check is ABOUT, and to derive that scope from the mapping table rather than "everything except
  X", so the next non-statement source cannot silently empty it again.

- **THE XBRL REST API STRIPS DIMENSIONS; THE FILING'S OWN INSTANCE KEEPS THEM AND IS 100x SMALLER
  THAN THE BULK DATASET.** Measured 2026-08-28: `companyconcept` for AAPL revenue returns keys
  `accn,end,filed,form,fp,frame,fy,start,val` — no dimension field — and exactly ONE value per
  period ($416.16bn FY2025). There is no iPhone in it and no paging will produce one, so
  `security-xbrl` can never yield a segment. SEC's quarterly bulk datasets DO carry a `segments`
  column (verified to 2015q1, and every expected value in the tests was proven against them) but
  are 122 MB zipped / **542 MB** unpacked — they need a second scheduler or executor, which is why
  the GitHub-Actions design was dropped. **Every filing publishes its instance as a separate file**:
  AAPL 10-Q **0.74 MB**, AMZN 10-K 1.98 MB, Diageo's 20-F **10.92 MB** (0.37 s to fetch, 40 ms to
  parse, 15 MB heap). Pre-2019 filings carry a standalone instance under a different name
  (`aapl-20150926.xml`, no `_htm`), and an annual filing carries 2-3 years of comparatives.
- **AN XBRL AXIS CAN CARRY SEVERAL OVERLAPPING SPLITS THAT EACH SUM TO THE CONSOLIDATED TOTAL, SO
  `sum(value)` IS WRONG BY AN INTEGER MULTIPLE.** Amazon's FY2025 10-K: the `ProductOrService` axis
  holds a SEVEN-line split summing to **716,924,000,000** *and* a Product/Service split summing to
  716,924,000,000, while `StatementBusinessSegments` holds a THREE-line split summing to it again —
  and AWS appears under two axes with two different values (128,725 of revenue, 10,160 of quarterly
  operating income). Summing an axis DOUBLES the revenue, summing the table TRIPLES it, with every
  individual number still correct and no error anywhere. Apple shows the third shape: its product
  members decompose `ProductMember` only, so the split that reconciles is
  {iPhone, iPad, Mac, Wearables, **Service**} — a mix of company extensions and a standard member,
  which defeats both "prefer extension members" and "take the deepest". Hence
  `security_segment.partition_id`: **aggregate within ONE partition or not at all**, never
  partition 0. The partition is found locally — the filing states its own undimensioned total for
  the same concept and period — as the maximal subset summing to it, and the target is chosen by
  **`xbrl_concept.priority`, not document order** (a filing can tag `Revenues` and
  `RevenueFromContractWithCustomerExcludingAssessedTax` for one period with different values).
- **SEGMENT PROFIT DOES NOT RECONCILE AND NEVER WILL — THE SPLIT MUST BE LEARNED FROM REVENUE.**
  ASC 280 and IFRS 8 require a *reconciliation*, not an identity: shared costs are deliberately
  unallocated, so Apple's segment operating income sums to ~38.9bn against a consolidated ~28.2bn.
  A rule demanding every metric reconcile marks ALL profit unaggregatable — which is exactly the
  number the feature exists to serve. The split is a property of the axis and the filing, so it is
  inferred from the metric that does reconcile and applied to the rest. The market-verify guard
  asserts revenue only, for the same reason.
- **"PDF" IS A STATEMENT ABOUT THE TRANSPORT, NOT ABOUT THE DOCUMENT — and China was rejected on
  the wrong one.** Migration 183 recorded CNINFO as not viable for segments because every filing is
  a PDF, which was measured by checking `adjunctType` and never by opening one. Measured on the
  documents 2026-09-07: they are **TEXT PDFs**, and the **CSRC MANDATES**
  `主营业务分行业/分产品/分地区情况` in every A-share annual report — a standard form, not
  per-company scraping. Yangtze Power's industry split reconciles to **99.7%** of consolidated
  revenue (the gap is 其他业务, which is exactly the 主营业务/营业收入 distinction, not an error);
  LONGi's five-member product split reconciles **exactly** to its industry total. Extraction costs
  **166-168 ms and under 140 MB** against the 90s/256MB worker, because the table sits on page
  13-23 and the scan stops there. **`capability = 'none'` for CN went 2,311 -> 0.**
- **AND IT HAS TO BE READ FROM POSITIONS, NOT TEXT, WHICH IS THE WHOLE DIFFICULTY.** One Yangtze
  row occupies THREE visual lines with the money in the MIDDLE — `境内水电` / `75,661,563,315.43
  25,881,578,129.36` / `行业` — so a line-based regex yields the segment `行业` ("industry") with
  the right number beside it: a wrong answer that looks entirely ordinary. Rows are rebuilt from
  item coordinates, and **column boundaries are MIDPOINTS between the header labels**, because a
  money value is right-aligned and therefore begins to the LEFT of its own header label; using the
  label's x put revenue in the name column and shifted every metric one place, finding every member
  and reporting all of them wrong. A name-only line is a PREFIX before the money and a SUFFIX after
  it, bounded by adjacency — handling only one of the two loses the row or merges two.
- **Nothing downstream needed to change, which is the test of the segment architecture.**
  `cn-pdf.ts` produces `SegmentFact[]`, so `assignPartitions`, the reconciliation, the
  per-accession retraction, the dedupe and the serving layer are reused unaltered — LONGi's
  geography split lands at partition 0 unaided, because it covers 118.4bn of 129.5bn and is a
  partial disclosure rather than a split of the whole. **The heading still VARIES**: CATL publishes
  the same facts under `营业收入构成` with percentage columns instead of cost, and that variant is
  not read yet.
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
- **CNINFO FILES THREE DOCUMENTS UNDER ONE CATEGORY AND WE STORED THEM AS ONE.**
  `category_ndbg_szsh` returns the full report, `年度报告摘要` (the SUMMARY — 5-16 pages against
  194-320, and it omits the mandated table entirely) and an ENGLISH edition. Of 8 companies
  sampled, only THREE held a full Chinese-language report; four were summaries and one was Kweichow
  Moutai's English edition, **which is the real reason no Chinese heading could be found in it** —
  not that Moutai discloses nothing. Attribution was sound throughout; only the document choice was
  wrong. `security_filing` has no title column, so `report_type` is the classification's only
  carrier and it has to be decided at ingest.
- **EUROPE HAS NO EDGAR EQUIVALENT FOR SEGMENTS, AND filings.xbrl.org LOOKS LIKE ONE.** It indexes
  25,675 ESEF filings with pre-converted xBRL-JSON that genuinely carries dimensions — and ASML,
  Nokia, Novo Nordisk and TotalEnergies FY2025 carry **431-872 facts and ZERO segment axes**
  (measured 2026-08-29). ESEF mandates *detailed* tagging of the PRIMARY STATEMENTS only; the IFRS 8
  segment note is **block-tagged as text**, so the numbers are not machine-readable at all. Germany
  is not indexed. What DOES work is the 787 non-US securities filing a 20-F/40-F with SEC — Diageo
  parses to Spirits/Beer/Ready-to-Drink through `ifrs-full:ProductsAndServicesAxis` where Apple uses
  `srt:ProductOrServiceAxis`, which is why the axis allowlist is a control table. **Diageo also
  files in USD despite being British** (consolidated revenue 27,964,000,000 under `iso4217:USD`), so
  the reporting currency must be read from the unit and never inferred from the country.
- **FMP CANNOT SERVE SEGMENTS AT ANY TIER THAT MATTERS, AND THE v4 ENDPOINT IS RETIRED.** Measured
  2026-08-29 on the `stable` API: `revenue-product-segmentation` answers for AAPL/MSFT/GOOGL/NVDA/
  JPM/XOM/TSM/BABA and **402s** for NEE, PLD, SAP.DE, **ASML — even the US ADR** — SHEL.L, NESN.SW,
  005930.KS, BHP.AX and 7203.T. It returns **revenue only, never profit**. `data-coverage.md`
  already said "do NOT build `security_revenue_segment` on this"; it was right.
- **THE FILING INDEX WAS SHALLOW BECAUSE OF A `limit=40`, NOT BECAUSE SEC IS.** `security_filing`
  held 126,312 rows and looked healthy while the accounts forms by year ran **2026: 8,450 · 2024:
  8,070 · 2021: 27 · 2018: 1 · 2015: 4** — a recent-filings table wearing a filing index's name, and
  segment depth is exactly filing depth. SEC's submissions API returns the COMPLETE history in one
  keyless request (Amazon: 114 accounts filings back to 1997), **carries `sic` in the same payload**
  (sixth instance of "the answer is already in a response you fetch"), and states `isXBRL` per
  filing so the segment resource never spends two requests on a 1998 filing to learn there is
  nothing to read. Two shapes to handle: the main document nests its parallel arrays under
  `filings.recent`, an older page is the SAME arrays at the TOP level with no wrapper — reading only
  the first returns nothing for every historical page, which looks exactly like a filer with no
  history. And `isXBRL` is 1/0: `Boolean("0")` is TRUE.
- **`index.json` IS NOT A RELIABLE FILE LISTING.** Diageo's and Infosys's 20-F directories report
  **4 items** (the xbrl zip and three zero-length index files) while the HTML index for the same
  directory lists the full set including the instance. Trusting it concludes "this filing has no
  XBRL" for exactly the foreign private issuers the feature exists to reach — and records it as
  permanent. There is an HTML fallback for this reason.
- **A FILED DOCUMENT IS IMMUTABLE, SO ITS BACKLOG NEEDS A CURSOR RATHER THAN A 30-DAY NEGATIVE
  CACHE.** Every other backlog here carries `%_missing_at` because a provider's "no data" may
  become data next month; a 10-Q that disclosed no segments in 2019 will still disclose none in
  2030. `security_filing.segments_parsed_at` records that we LOOKED, permanently. What DOES change
  is our own understanding, so re-reading is driven by `market.segment_parser.version` — bump it and
  every filing re-queues, with no deploy and no hand-written UPDATE.
- **A WEIGHT MUST BE CLAMPED AT ZERO AT BOTH ENDS OF THE FRACTION, OR IT EXCEEDS 1.** Deriving a
  classification from segment profit, a loss-making line makes the DENOMINATOR smaller than the
  numerator: with cloud +48 and retail −8, an unclamped share is 48/40 = **1.2**. Clamping only the
  numerator is not enough. A negative weight also sorts a loss-making division above a profitable
  one under `order by weight desc`. And several members can map to one node, so they must be
  collapsed BEFORE the share is computed — otherwise the insert carries the same conflict key twice
  and fails the whole statement with SQLSTATE 21000 (fourth instance of that shape here).
- **`security_taxonomy` WAS MODELLED MANY-TO-MANY AND THE CAPACITY WAS ENTIRELY UNUSED.** Measured
  2026-08-28 before any of the above: 7,754 level-2 rows over 7,754 securities — a distribution of
  exactly `{1: 7754}` — every one from yfinance, while level 1 genuinely does carry multiplicity
  (499 securities with two rows, 22 in two different sectors, and GVMXX, State Street's cash-sweep
  fund, in **eleven** because every sector SPDR holds it). Also measured: **7 securities are served
  an industry whose parent sector differs from their `sector_id`** — UBER and PAYX are *industrials*
  with an *information-technology* industry, likewise LDOS, FIS, BALL, AMCR, EXO.AS — because
  `security_current.industry` picks with no parent constraint while `sector_constituents` requires
  `n.parent_id = tn.node_id`. The stock page and the sector page disagree about the same company.

- **A FILER RENAMES ITS OWN MEMBER CODES, AND AN ANNUAL REPORT CARRIES THREE YEARS — SO ONE PERIOD
  ARRIVES FROM SEVERAL FILINGS AND THEY DO NOT AGREE ON NAMES.** Found by the reconciliation guard
  on its FIRST production read. ASML's FY2022 segment split summed to **34,114,800,000** against a
  filed **21,173,400,000**, and neither the parser nor the filings were wrong: FY2022 appears in
  both the FY2022 and FY2023 20-Fs, and between them `asml:EuvMember` became `asml:NXEMember`,
  `asml:ArfImmersionMember` became `asml:ArfiMember`, and `Metrologyandinspection` became
  `MetrologyAndInspection` — **differing only in case**. Keyed on the member code those are
  different rows, both survive, and reading them together unions two complete splits of one period.
  Each filing's own split reconciles perfectly, which is why nothing else can see it.
  `security_segment_latest` picks ONE filing per (security, axis, metric, period) with
  **`dense_rank`, not `row_number`** — ranking rows individually takes the newest row per MEMBER and
  reassembles a split no filing ever reported. The raw table keeps both deliberately: an upsert
  cannot retract and a restatement must stay visible, so the choice belongs in the view.
- **`PGRST_DB_MAX_ROWS` HAS NOW COST FOUR DEFECTS, AND THE FOURTH WAS INSIDE A GUARD.** The segment
  reconciliation check asked for `limit=4000`, silently got 1000, and reported ASML's FY2021 split
  at 7,226,500,000 against a filed 18,611,000,000 — ratio 0.39, a pure false alarm, because half
  the split lay past the end of a page whose end it could not see. **A partial split can never
  reconcile**, so the check was meaningless on everything it truncated. A guard that cries wolf is
  a guard someone disables. Page with `Range` until a short page arrives.
- **THE SAME GUARD ALSO COMPARED ACROSS SOURCES AND CURRENCIES.** A segment split comes from the
  filing's own instance; the consolidated figure it was checked against was whatever
  `security_metric` held — for Credicorp a **yfinance** number carrying **no currency at all**,
  against a geography split correctly summing to 28,555,000,000 **PEN**. Two different measurements
  of two different things in two different currencies, reported as a 1.19 discrepancy. Restrict a
  reconciliation target to a FILING source and a MATCHING currency, and count the skips.
- **A TTL AND A SCHEDULE THAT DISAGREE PRODUCE A HEALTHY-LOOKING HALF-SPEED RESOURCE — TWICE IN ONE
  DAY.** `security-segments` was given its own five-minute pg_cron job and the shared
  `BACKLOG_TTL_MINUTES` of 10, so every other firing returned
  `{"skipped": true, "reason": "fresh or in flight"}` with `ok: true` and its 30,000-filing backlog
  would have taken twice as long. Worse, `derive-classifications` has carried a **30-day** TTL and
  a **daily** cron since migration 137 — it self-skips 29 days in 30, which was tolerable for
  quarterly fund holdings and is not now that the weighted segment classification hangs off it. The
  only tell is a `written` of null on alternate runs. **Size a TTL against the schedule that calls
  it**, and shorter than the interval, because a TTL exactly equal to it is a coin flip on jitter.
- **A SERVING VIEW WRITTEN WHEN THERE WAS ONE SOURCE WILL SILENTLY EXCLUDE THE NEXT ONE.**
  `security_industries` — the view whose entire purpose is "every classification a security
  carries" — filtered `taxonomy_id = 'muffin'`, because muffin was the only populated taxonomy the
  day it was written. SIC and Wikidata then landed, stored correctly (36 rows, Amazon as
  RETAIL-CATALOG & MAIL-ORDER HOUSES), and the view returned none of them. A taxonomy is a COLUMN,
  not a filter. Same family as `untracked_listing` calling 9,976 tracked companies untracked.
- **TWO SEGMENT AXES ON ONE FACT IS A CROSS-TAB CELL, AND REJECTING IT LOSES REAL DATA.** Alphabet
  tags Search, YouTube, Network and Subscriptions with the product axis AND
  `StatementBusinessSegments = GoogleServices` at once. Requiring exactly one axis was right while
  there was nowhere to put them — mislabelling a cell as a flat member is the double count the
  partition design exists to prevent — and it meant **YouTube's revenue was not in the database at
  all**. The nested level has the same shape as the top: the four sum to 342,721,000,000, which is
  Google Services exactly, and `GoogleAdvertising` (294,691,000,000) is a subtotal of three of them.
  Only the TARGET changes — the parent member's value, not the company's 402,836,000,000.
- **SEGMENT ASSETS ARE AN INSTANT AND NEVER RECONCILE, SO THEY MUST INHERIT THEIR SPLIT.** Corporate
  assets and eliminations sit outside the segments exactly as unallocated cost does for profit, so
  no instant bucket can earn a partition on its own and every one would be unusable. Learn the split
  per (metric, period type, span) and APPLY it per (axis, period end). An instant at a date with no
  duration bucket — a balance-sheet comparative — stays unplaced, which is honest.
- **SEC STATES THE REGISTRANT'S OWN TICKER, AND THIS PIPELINE HAS BEEN GUESSING IT.** The
  submissions response already fetched for the filing history carries `tickers`/`exchanges`:
  Apple `AAPL`/Nasdaq, **TSMC `TSM`/NYSE** — where OpenFIGI's US lookup gives the thin OTC
  foreign-ordinary line `TSMWF`, which cost 621 of 1,015 rows in the EPS backlog against a
  25-calls-a-day provider. It also carries `fiscalYearEnd` (which explains a 52/53-week calendar,
  currently only inferred from an 84-98 day duration), `category` (a size band needing no currency,
  unlike `market_cap`), `stateOfIncorporation` and dated `formerNames`. Two traps: SEC returns `""`
  for a field it does not hold, and **`ein: "000000000"` is a placeholder** — the same shape as
  `<cusip>000000000</cusip>`, which once collapsed four companies into one security.
- **WIKIDATA IS THE ONLY MULTI-VALUED CLASSIFICATION AVAILABLE HERE, AND IT IS WORTH EXACTLY ITS
  PRIORITY.** `industry (P452)` joins on the ISIN already held and returns a LIST — measured, 12
  ISINs in ONE request in 0.78s, 11 matched, Amazon as retail | web service | e-commerce | web
  hosting service. It is crowd-sourced and it shows: Nestlé is simply "food industry" where Apple
  has seven, and Microsoft's list includes "International Standard Industrial Classification of All
  Economic Activities" — a reference work, not an industry. Seeded at priority **30**, the lowest
  here, so it can never win `security_current.sector_id`. Nodes are created ON DISCOVERY because the
  vocabulary is open; contrast **SIC**, where SEC publishes a CLOSED list of 444 and inventing
  entries would be authoring reference data from memory. SEC lists 0100 as `100`, so a SIC join
  needs `lpad(sic, 4, '0')` or every agricultural, mining and construction filer classifies as
  nothing.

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
- **A GUARD MUST ASSERT AGAINST WHAT THE WRITER USED, NOT AGAINST A SECOND DERIVATION OF THE SAME
  THING.** The segment reconciliation check compared a stored split against `security_metric`,
  which companyfacts derives by merging EVERY filing and resolving a concept across all of them,
  while the parser reads ONE document. Five of 380 splits "failed" on that alone — a quarterly
  Product+Service split of 3,186,000,000 judged against a companyfacts 2,165,000,000, though those
  two members are the whole company by construction. Storing `reconciled_to` — the figure the
  parser actually accepted the split against — makes the assertion exact and sourceless. Drift
  between the two totals is still worth reporting; it is a SOURCE-AGREEMENT observation, not a
  defect in the split.
- **OVER-COUNTING AND UNDER-COUNTING ARE DIFFERENT FACTS AND MUST NOT SHARE A VERDICT.** A split
  exceeding the company's own revenue is usually a member counted twice — that is a defect and
  fails. **CORRECTION, measured 2026-09-05: "can only be" was wrong.** Segment revenue INCLUDES
  intersegment sales that consolidation removes, so a correct split legitimately exceeds the
  consolidated figure by exactly the elimination — Southern Copper FY2018 states segments of
  7,176,000,000, an `IntersegmentEliminationMember` of -79,300,000 and a consolidated 7,096,700,000,
  which reconciles exactly. Reconciled against the consolidated figure it reads as a 1.01x
  over-count on data that is right. The target for such a split is the consolidated figure LESS the
  elimination, derived by the parser; see the derived-column-total rule below. A split falling SHORT is the filer choosing how much of itself to disaggregate: Novo
  Nordisk discloses geographies covering 37% of revenue and segment revenue at 93%. Failing on that
  makes the guard cry wolf on correct data, which is how a guard gets disabled.
- **AND THE SAME GUARD SUMMED TWO LEVELS AS ONE.** Its group key omitted `parent_member`, so
  cross-tab cells — which reconcile to their PARENT — were added to the flat split that reconciles
  to the company. Novo's `DiabetesAndObesityCareMember` appears once per parent and produced a
  ratio of 2.97 for six consecutive years, a signature so regular it looked like a units error.
  55 -> 11 -> 5 -> 0 across three fixes, none of which weakened what the check asserts.

- **TWO JURISDICTIONS, OPPOSITE ANSWERS, AND ONLY MEASUREMENT COULD TELL THEM APART — which is why
  the plan gated both.** With live API keys, 2026-08-29:
  **KOREA (DART) PASSES.** A full 7.1 MB XBRL instance with definition and presentation linkbases,
  carrying `ifrs-full:ProductsAndServicesAxis` (28), `SegmentConsolidationItemsAxis` (20),
  `SegmentsAxis` (16), `GeographicalAreasAxis` (8) — **the same axes the parser already handles for
  Diageo**. SK Gas's geography split reconciles exactly to 7,050,068,258,000 KRW. It needed one
  control-table row and three parser rules, not a new parser.
  **JAPAN (EDINET) FAILS, exactly like ESEF.** Nintendo's FY2026 annual report is a 3.66 MB
  instance with **8 distinct dimensions and ZERO segment axes** — equity components,
  consolidated/non-consolidated, shareholders, directors, share classes — and the same 8 for a
  small manufacturer, so it is the taxonomy rather than the company. The segment note is
  `jpcrp_cor:NotesSegmentInformationEtcConsolidatedFinancialStatementsTextBlock`: **escaped HTML in
  a text block**. Extracting it is per-filer HTML scraping with Japanese labels, a different
  reliability class from parsing XBRL. Do not assume a jurisdiction publishes XBRL means it
  publishes DIMENSIONED XBRL — three of the four checked (ESEF, EDINET, and FMP's paid feed) do not.
  **CORRECTED 2026-11-29: EDINET DOES TAG BUSINESS SEGMENTS.** Nintendo reports ONE segment, so its
  instance could not show a segment axis; most filers tag the split on `jpcrp_cor:OperatingSegmentsAxis`
  (see "Japan version 4, and the segments EDINET tags", below).
- **DART IS SLOW FROM OUTSIDE KOREA AND THAT IS A DESIGN INPUT.** Its 3.6 MB `corpCode.xml` timed
  out twice at 240 s (2.6 MB received) and a 1.2 MB XBRL took **115 s**, against EDINET's 3.66 MB
  in 6.5 s and SEC's 10.92 MB in 0.37 s. A Korean backlog is therefore bounded by transfer time
  rather than by a rate limit, and needs a much smaller page than `security-segments`' twenty.
- **THE DART API KEY IS NOT ON THE KEY-MANAGEMENT PAGE.** `인증키 신청/관리` shows only the
  application's status (승인/반려); the key itself is on **마이페이지 → 오픈API 이용현황**
  (`/mng/apiUsageStatusView.do`), beside the usage chart it needs the key to draw. EDINET's is
  issued at `https://api.edinet-fsa.go.jp/api/auth/index.aspx?mode=1` — `.aspx`, not `.html`, which
  redirect-loops — behind Azure B2C, and the registration screen needs pop-ups allowed for that host.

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
- **THE SAME COLUMN NAME CAN HOLD TWO VOCABULARIES, AND THE PLAUSIBLE FIX SILENTLY EMPTIES A
  BACKLOG.** `security_filing.source_code` holds the RESOURCE that wrote the row (`sec-submissions`
  984, `sec-filings` 16); `filing_form.source_code` holds the REGULATOR (`sec`). Scoping
  `pending_segments` on the filing's own `source_code = 'sec'` — which is what "scope it to SEC"
  naturally means — matches **zero rows** and disables the entire SEC segment pipeline while
  reading as a tightening. The honest key is the regulator on the FORM, and it has to go in the
  eligibility clause **and** the sort key, since a vocabulary carried in two clauses drifts
  (migration 163 left exactly that second copy). Found only because the guard's fixture kept an
  ordinary SEC filing as a CONTROL — an over-tight scope fails there, and nothing else could see it.
- **A QUALIFIER AXIS CAN CARRY THE TWO COLUMNS OF ONE TABLE, AND LEAVING IT OPEN PICKS THE WRONG
  ONE.** Korean filers tag both the operating segments and the intersegment ELIMINATIONS on
  `ifrs-full:SegmentConsolidationItemsAxis`; the two differ by exactly the consolidated figure
  (Hyundai Mobis FY2025: 76,544,947,000,000 − 15,426,820,000,000 = 61,118,127,000,000). With the
  qualifier unpinned both are admitted and the parser stored the ELIMINATION column — a served split
  of **minus 15.4 trillion won** for a company with 61 trillion of revenue, and a geography split
  silently mixing one elimination member into four operating ones. Every individual number was
  correct and correctly attributed; the wrong COLUMN was chosen, which is why nothing but the
  reconciliation guard could see it — and that was inside its tripwire, so CI was green. Migration
  155 had asserted in writing that this axis "narrows a fact without changing what it measures, so
  it is open"; it does change what it measures. **Do not generalise the fix**: the us-gaap
  equivalents carry legitimately negative lines (Visa's client incentives, Coca-Cola's eliminations)
  that make those splits reconcile, so pinning there would delete the line that makes the arithmetic
  work. A negative value is not the defect; a split that does not reconcile is.
- **WHEN A FIXTURE CANNOT REACH THE DEFECT, DELETE THE ASSERTION AND RECORD THE REAL MEASUREMENT.**
  Three synthetic reconstructions of the above (two members; then the zero-valued member present in
  both columns; then the elimination facts first in document order) each produced a DIFFERENT answer
  and none the production one — the mechanism needs more of the instance than a fixture rebuilds. The
  honest artifact was running the shipped parser against the REAL document under both configs and
  pinning the four numbers in a comment. Tuning a synthetic check until it goes green makes it pass
  for a reason unrelated to the cause, which is the decorative-guard failure one step worse: it is
  now believed.

- **A GUARD'S FIXTURE MUST BE HOSTILE TO THE GUARD'S OWN OTHER RULE.** `pending_segments` also
  requires `s.cik is not null`, so a Korean fixture with no CIK would be excluded by *that* and the
  regulator scope could be deleted unnoticed. Giving the Korean security a CIK — which is realistic,
  KEPCO and POSCO both file 20-F — is what makes the rule under test the only thing excluding it.
  Same discipline as making candidate rules disagree, applied to two rules in one view.

**A PR WITH MERGE CONFLICTS RUNS NO `pull_request` WORKFLOWS AT ALL, AND READS AS ALL-GREEN.**
Measured 2026-08-28 on muffin-deployment#245: `gh pr checks` reported **4 passing and nothing
pending** — three CodeQL `Analyze` jobs plus the CodeQL umbrella — while `Quality`, the repo's
REQUIRED check, never appeared. A `pull_request` workflow runs against the computed merge commit
(`refs/pull/N/merge`), and GitHub cannot compute one for a conflicting PR, so the run is never
created. CodeQL still reported because it fires on the `dynamic` event against the head commit,
which needs no merge. So the tell is not a red check, it is a MISSING one — `mergeStateStatus:
DIRTY` / `mergeable: CONFLICTING` beside a check list shorter than usual. Rebasing took it from 4
checks to 10, all passing, without touching a line of the code. **Count the checks against a
known-good PR on the same repo; never read "no failures" as "the suite ran."**

Note on hardening: **`gh pr merge` merged a workflow-only PR fine** (muffin-deployment#24,
2026-08-10). The "OAuth App … without `workflow` scope" dead end recorded above did not reproduce —
try the merge before assuming it needs a human click.

- **A SERVING VIEW THAT PICKS THE LATEST PERIOD *PER MEMBER* UNIONS EVERY YEAR THE FILER EVER
  REPORTED.** `security_segment_current` did exactly that (`distinct on (…, member_code) order by
  period_ending desc`), so every member spelling a company had ever used survived at its own newest
  year and the view served a split no filing ever made. Measured 2026-09-02, the day the stock page
  first read it: Apple's business-segments axis returned **25 members spanning 2008..2025 summing
  627.3bn** against a filed FY2025 **416.2bn**, and Shell's product split reached **1,201bn against
  a revenue of 266.9bn**. **129 of 216 (security, axis) groups spanned more than one period — 83 of
  the 104 securities that have segments at all.** The `partition_id` filter was already correct;
  this is a level above it, and every individual number was right, which is why nothing downstream
  could see it. It is **migration 150's ASML lesson one level up** — there two FILINGS of one period
  disagreed about member names and `dense_rank` fixed it by choosing a whole filing; here it is two
  PERIODS, and the rule is the same: **choose the period first, then take its members.**
  `security_segment_detail` had it too, where a stale denominator makes a child's "share of its
  parent" a percentage of a figure the parent never reported. Fixed in 157 and 150; guarded by
  `tests/a-split-is-one-period-s-statement.sql`. Reconciling splits went **6 -> 175 of 209**.
- **THE REMAINING 32 ARE A WRONG RECONCILIATION TARGET, NOT A WRONG SPLIT.** GE Vernova's three
  segments sum to a correct **$30.1bn** against a recorded `reconciled_to` of **$487m** — the parser
  matched the wrong consolidated figure. So a consumer must check a split against the company's own
  `revenue` metric rather than trusting `reconciled_to`, and **over- and under-coverage are
  different facts**: over the trunk is a defect (draw nothing), under it is the filer's choice
  (Novo Nordisk discloses geographies covering 37% of revenue) and gets an explicit remainder.
- **d3-sankey OVERWRITES `node.value` WITH max(inflow, outflow), SO AN UNBALANCED NODE IS SILENTLY
  RELABELLED.** The income-statement chart anchored its tax stage on pretax income while the links
  left the operating-income node, so 17.3bn entered from nowhere and the deployed chart read
  **"Operating income $97.31B"** — Amazon's PRETAX figure, on the wrong block. The offline check
  asserted the stage summed to `pretax`, which is the number the bug used, and passed throughout.
  **Assert against the NODE**: inflow equals outflow, and a node's value is the figure the filing
  reports — never one the layout engine computed. Pretax is now its own stage.
- **AN EMPTY COLUMN MAKES d3-sankey THROW, AND IT IS THE MAJORITY CASE.** `computeNodeBreadths`
  indexes `columns` by layer and reads `.length` on every entry, so a layer nobody occupies is a
  hole: `Cannot read properties of undefined`. A company with no segments starts at column 1 — and
  that is **8,949 of the 9,015 securities the chart can draw**. Normalise the used columns to
  0..k-1. Separately, `nodeAlign` must be forced: d3's default pushes a node with no outgoing links
  to the LAST column, drawing cost of sales as an outcome of the business.
- **REACT QUERY REPORTS `isPending` FOR A *DISABLED* QUERY**, so the market hooks' idiom
  `empty: !query.isPending && rows.length === 0` is FALSE while `securityId` is null — and the
  section renders a card with a heading and nothing under it, which is exactly what the page's
  convention forbids. Seen in a browser with the instrument unresolved: **every** section on the
  stock page drew an empty card. `loading` already guards on the id; `empty` must too. **All of them now carry the guard** —
  verified 2026-09-05, every `empty:` in `src/features/markets/api/` reads
  `!(query.isPending && !!<id>) && …`. This line previously said `use-peers`, `use-leadership`
  "and the rest still carry it", which stopped being true and would have sent a later session to
  re-fix work already done: a stale TODO in a rules file is read as a current fact.
- **A CHART GATED ONLY ON `onLayout` CAN NEVER APPEAR.** Measured: the card rendered 736px wide and
  34px tall with zero children because the callback never produced a width. Take the window width as
  the first estimate and let `onLayout` refine it — never block the render on the measurement.
- **A GUARD APPLIED TO THE CHART AND NOT TO THE TABLE BESIDE IT IS HALF A GUARD.** `streamsInto`
  refuses a split that exceeds the company's own revenue, so Alphabet's Sankey correctly drew no
  streams — while the donuts and list below it reported "66.9%" of a **512.62bn** total against a
  revenue of **402.84bn**. Both describe the same split; a share is only a share OF something, and
  when the parts exceed the whole the denominator is fiction. Over revenue: figures without
  percentages, and say why. Under it: shares against REVENUE with the remainder named. Found by
  reading the rendered page, not the diff — the chart's half had been proven by mutation.
- **A SANKEY'S HEIGHTS ARE PROPORTIONAL TO REVENUE AND MOST P&L LINES ARE NOT.** Income tax is ~5%
  of revenue, so its block is ~12px on a 260px chart and fell under a single 22px label gate —
  Apple and Amazon both drew a labelled diagram with the tax block blank. A label needs TIERS
  (stacked, one-line, none), not one threshold.
- **UNLABELLED IS THE CORRECT RENDERING OF AN UNKNOWN CURRENCY, AND IT LOOKS LIKE A BUG.** TSMC's
  breakdown shows `NT$3.27T` (the segment rows carry TWD) while its Sankey shows a bare `3.81T`,
  because `security_metric.currency_code` is null for it. That inconsistency on one page is ugly and
  is still right — defaulting to the segments' currency would be inferring a reporting currency from
  a different source, which is how the `$1.02T` Alibaba bug started. Fix the missing metric
  currency, never the label.
- **RENDERING IT IS A DISTINCT VERIFICATION AND IT FOUND THREE DEFECTS 57 OFFLINE ASSERTIONS MISSED.**
  Two of them (the unbalanced node, the empty card) were *encoded* in the checks as requirements.
  The harness: `expo export --platform web`, serve the output with a `/supabase` proxy to the real
  instance and a `runtime-config.js` carrying the anon key — which is how nginx serves it, so the
  app's own default path is exercised rather than a rebuilt bundle. Two traps: `EXPO_PUBLIC_*` set
  inline on the export command **did not reach Metro** (the bundle kept `supabaseUrl:'/supabase'`),
  and Node 20.9 has no global `WebSocket`, so the static render of any page constructing a Supabase
  client dies with *"Node.js detected but native WebSocket not found"* until `ws` is preloaded.

- **A GUARD THAT EXITS ON ITS OWN SAMPLE SIZE ASSERTS NOTHING, AND IT FAILS SILENTLY BECAUSE THE JOB
  WAS ALREADY RED.** `check_segments_reconcile` read the whole of `security_segment_latest` against
  a 60,000-row cap and had been exiting 1 on truncation for at least a day — 105,166 flat rows on
  2026-09-04 with ~33,000 filings still queued. Two obvious fixes are wrong: a **date filter does
  not bound it**, because `segment_parser.version` re-queues every filing when bumped (measured, the
  last 7 days contained all 105,166 rows), and a **row cap manufactures the very failure it
  reports**, since a half-fetched split can never reconcile. Scope by ENTITY — the 80
  most-recently-written securities, each fetched whole — so every split stays complete.
- **`reconciled_to` IS PER (SECURITY, AXIS, PERIOD), NOT PER METRIC, AND ASSERTING OTHERWISE COST
  2,724 FALSE FAILURES.** Measured: 82 of 83 multi-metric groups carry ONE value, the revenue total.
  That is deliberate — a split is learned from the metric that reconciles and applied to the rest,
  because ASC 280 and IFRS 8 require a reconciliation rather than an identity. So Apple's
  `cost_of_revenue` (220,960m) and `operating_income` (175,677m) were being failed against a revenue
  total of 416,161m. Revenue-only, as the neighbouring check already was: 2,724 -> 729.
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
- **THE APP'S OWN QUERY IS THE ONE THAT MATTERS, AND A WHOLE-VIEW SCAN IS NOT IT.** After the
  segment fix, `security_segment_current` filtered to one security answers anon in **80 ms**, while
  an unfiltered `ORDER BY` over the whole view exceeds the 3 s anon ceiling. Nothing consumes the
  latter — whole-table access goes through `security_segment_spine` at **166 ms**, which is what the
  matview exists for. Measure the conjunction the app sends before calling a view slow.

- **A RESIDUAL ALONE IS NOT A SPLIT, AND THE TWO OBVIOUS REPAIRS ARE BOTH DISPROVED BY THE SAME
  FILING.** `bestMap` — which members belong together — is learned from the bucket that places the
  most members and applied to every metric on the axis, deliberately, because segment ASSETS and
  PROFIT never reconcile and could not otherwise be placed at all. The cost: a bucket holding only
  SOME of those members inherits the partition anyway. Chevron FY2025 served
  `AllOtherSegments 581m` as its revenue breakdown against a consolidated **231,370,000,000** —
  0.25% of the company — because revenue's bucket inherited partition 1 from `depreciation`
  (283m + 18,445m + 1,404m = 20,132m, which reconciles exactly). Every number was individually
  correct, which is why nothing downstream could see it. Requiring the inherited partition to be
  COMPLETE breaks the same filing's `total_assets`, which reconciles exactly on Upstream +
  Downstream with **no** residual; requiring it to RECONCILE rejects segment profit everywhere,
  since ASC 280 and IFRS 8 mandate a reconciliation rather than an identity. The rule that survives
  is narrower than either: **a partition must contain at least one member that is not a residual.**
  Measured across the served table — 45 residual-only splits, median **2.82%** of their own target,
  27 under 10%, against 23,802 splits holding a real member that the rule does not touch. Seeded
  from the data, not from memory: exactly three member codes account for all 45, while four further
  plausible ones (`CorporateNonSegment`, `MaterialReconcilingItems`, `SegmentReconcilingItems`,
  `OtherSegments`) account for **zero** and are deliberately absent — a new one is a row in
  `market.segment_member_class`. Note a residual reaching ratio **1.000** is still not a breakdown,
  and a SINGLE-member split is not the signal: `us-gaap:ServiceMember` (127) and `ProductMember`
  (50) are ordinary partial disclosures.
- **A SEGMENT COLUMN OFTEN HAS NO STATED TOTAL, AND THE ONE ADJUSTMENT CAN WEAR TWO MEMBER NAMES.**
  Southern Copper publishes consolidated revenue and an intersegment elimination and nothing in
  between, so the operating-segments total has to be DERIVED. Two things defeated the narrow
  derivation, both measured: its segment facts carry **no qualifier axis** (the filer tags the plain
  `StatementBusinessSegmentsAxis` facts beside the qualified ones), so a derivation keyed on the
  candidates' own qualifier never ran; and the same **-79,300,000 is tagged under BOTH**
  `us-gaap:IntersegmentEliminationMember` **and** `scco:CorporateAndEliminationsMember` — one line,
  stated once in the segment table and once in the geography table — so summing every member of the
  axis double-counts it and derives 7,255,300,000, matching nothing. The parser now walks every
  qualifier axis with totals for the metric and period and OFFERS both the every-member and the
  distinct-VALUE sum. **Offering rather than choosing is what makes a derived target safe**: a
  candidate is accepted only if the members' own sum already matches it, so it can never select a
  wrong target, only rescue a split that would otherwise fall back to one — and the FALLBACK stays
  the old narrow form, so a split that reconciles to nothing is described exactly as before.
- **A PARSER RULE THAT STOPS EMITTING A FACT CAN NEVER RETRACT IT, AND TWO RULES SHIPPED TOGETHER
  HAD OPPOSITE FATES.** `security_segment` is written by upsert, so the parser only ever ADDS or
  OVERWRITES. A member it DEMOTES self-heals — it is still emitted, at partition 0, and overwrites
  its own row on the next read of that filing. A member it DROPS is never seen again, so the last
  row written survives for ever in a SERVED partition, looking freshly written. Measured the moment
  the subtotal rule merged: 33 rows of `ReportableSegmentAggregationBeforeOtherOperatingSegmentMember`
  and 8 of `OperatingSegmentsMember` sat at partition 1 — a subtotal counted beside its own
  children, i.e. the exact double count the new rule existed to prevent, made permanent BY the fix.
  **A rule that removes rows needs a retraction in the same change**, per ACCESSION (a filing's rows
  are its own statement of itself) and never on the upsert's conflict target, which omits the
  accession deliberately so a newer filing restating a period keeps ownership. Retract even when the
  parse yields nothing — a filing that now discloses no segments must withdraw what it used to — and
  never on a throw, or an outage retracts the universe.
- **A ONE-SHOT REPAIR MUST MIRROR WHAT A RE-READ NOW PRODUCES, OR IT AND THE DRAIN DISAGREE.** The
  subtotal is DELETED (the parser would never write that row in any partition, so leaving it at 0
  keeps a row no re-read can produce) while the residual-only split is DEMOTED (those members are
  still emitted at 0, so deleting discards a fact the filing genuinely states). The same distinction
  decides the test: the shape that must be UNTOUCHED is a residual sitting beside real segments —
  Chevron's `depreciation`, which only reconciles with it — and a repair that cannot tell that from
  a residual-only split is worse than no repair.
- **ONE CONTROL TABLE, TWO ROLES, BECAUSE THE TREATMENTS ARE OPPOSITE.** A `subtotal` is dropped
  before partitioning (a split containing one double-counts by construction); a `residual` is KEPT
  — Chevron's `depreciation` partition needs it to reconcile — and only barred from being the whole
  of a split. Listing both in one exclusion set silently deletes correct data, which the fixture
  proves by mutation.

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

- **A CROSS-TAB IS ALSO A FLAT SPLIT, SUMMED THE OTHER WAY — AND RECONCILIATION IS THE ONLY RULE
  THAT SEPARATES A GOOD ONE FROM A DOUBLE COUNT.** A cell reconciles to its PARENT's value, so a
  filer publishing the grid without stating that parent's total leaves every cell unplaceable:
  Chevron FY2025 discloses US/non-US x upstream/downstream revenue and no flat regional revenue, so
  a complete, exactly-reconciling business-line split sat at partition 0 and appeared on no page —
  19,990 such cells across 153 securities, 93 with nothing served. Summing across the parent axis
  recovers it (Upstream 88,379 + Downstream 142,410 + the FILED AllOther 581 = 231,370, the
  filing's own total). The marginal is offered to the ORDINARY partition search as a flat candidate
  and survives only if it reconciles. **Novo Nordisk is why nothing weaker works**: its members
  NEST — Ozempic inside TotalGLP1 inside TotalDiabetesCare, and EUCAN/CN/APAC/Emerging Markets all
  inside International Operations — so flat its cells reach DKK 1,307,626m against revenue of
  309,064m, **4.2x**. `assignPartitions` finds the disjoint level unaided (US + International
  Operations = 309,064). Three guards fell out, each mutation-proven: a FLATLY STATED member is
  never replaced by our sum; the marginal KEEPS the grid's qualifier (Chevron tags
  `ConsolidationItemsAxis`, whose total is 231,370m against a bare 184,432m — blanking it
  reconciled against the wrong total and served nothing); and a marginal earning NO partition is
  DROPPED rather than stored at 0, since an unplaced marginal is ours and merely duplicates its
  cells.
- **A SHARE IS A SHARE OF SOMETHING THE READER CAN NAME, AND THERE ARE THREE BASES.** Chevron's
  page rendered **77.2% + 47.9% + 0.3% = 125.4%** under a caption correctly saying the shares were
  of the $231.37B the filing totals those lines to — the caption right, the arithmetic using
  reported revenue. The rule's own comment described the correct behaviour and the code did the
  opposite: `revenue > 0 && !overCovered ? revenue : disclosed` takes revenue whenever the split
  reconciles, because reconciling is exactly what makes `overCovered` false. The bases are
  **filed** (the lines add to a published total, which may EXCEED revenue because segments are
  disclosed before intersegment eliminations), **revenue** (a partial disclosure — Novo covers 37%
  by geography — so the gap can be named), and **none** (over revenue and reconciling to nothing;
  show figures, withhold every percentage). `security_segment_current.revenue_share_pct` was
  correct all along at 61.55/38.20/0.25; the UI recomputed it against a different denominator.
- **`innerText` UNDER-REPORTS A REACT-NATIVE-WEB PAGE, AND I NEARLY REPORTED A UI DEFECT THAT DID
  NOT EXIST.** The Business lines section was absent from `document.body.innerText` for Chevron,
  Apple AND Amazon, which reads as the whole feature being broken. It was rendered and visible the
  whole time — `textContent` contained it and the heading measured 89x16 with `display: block`,
  `visibility: visible`. Probe a rendered RNW page with `textContent` plus a
  `getBoundingClientRect`, and treat an `innerText` miss as a question rather than an answer.

- **SEGMENT COLLECTION FINISHING IS NOT SEGMENT DATA BEING USABLE, AND THE GAP IS A VOCABULARY.**
  Measured 2026-09-07: 357,732 segment rows over 2,418 securities from four regulators, and
  `segments.comparable_concepts` — concepts held by 2+ issuers — sampled at **7**, the largest
  being `digital-advertising` at **four**. 11,123 of 11,170 served members (99.6%) carried no
  concept. That is structural, not neglect: migration 162 measured 380 members of which 320 were
  filer-namespaced and **zero shared by two issuers**, so members never collide by construction and
  comparability can only come from MAPPING, never from collecting another market. **Commodities are
  the one cluster where the mapping is sound rather than editorial** — copper is copper whoever
  mines it, which is not true of "Services" or "Solutions". Migrations 200/202 took it 7 -> ~24.
- **KEYWORD GENERATES, SECTOR FILTERS, REVIEW ADOPTS — a keyword rule can never BE the mapping.**
  Matching commodity names over unmapped members finds `mbuu:CobaltMember` (**Cobalt is a BOAT
  BRAND**, Malibu Boats), `hood:GoldSubscriptionRevenuesMember` (Robinhood Gold, a subscription
  tier), `nse:GoldLoanAndOtherMember` (gold-backed *lending*), `samg:SilvercrestFundsMember` (an
  asset manager), `cp:CoalRevenueMember` and `csx:CoalServicesMember` (railroads **hauling** coal),
  `cnx:CoalbedMethaneMember` (natural gas), `form:DRAMProductGroupMember` (test probes FOR DRAM).
  The raw tally said 17 gold issuers; the honest number is 12. Every false positive sat outside the
  concept's sector and every true one inside it, so the issuer's own sector is the filter — the
  same rule as `security-symbol-repair`: generate candidates, verify each, never pattern-match and
  rewrite. **Read the matched ROWS, never the count.**
- **…BUT THAT SECTOR RULE IS A CURATION FILTER AND NOT AN INVARIANT, WHICH ONLY MEASURING SHOWED.**
  The plan called for shipping it as a standing plausibility tripwire. Run against production
  BEFORE writing it, it returns **twelve groups and every one is innocent** — Amazon's cloud and
  physical retail, Alphabet's cloud, Microsoft's gaming and advertising, Meta's wearables, Tesla's
  energy storage. A diversified company reporting a segment outside its own sector is the entire
  reason segment data exists. It was deliberately NOT shipped: a guard that is ~100% false
  positives on correct data gets disabled, and then hides the true positive behind it. **The same
  measurement did find a real defect in the seed** — `coal` pinned to `energy` disagreed with four
  of its own five issuers (BHP, Vale, Sasol, Alpha are `materials`; only Peabody is `energy`).
- **A STANDARD MEMBER NAMING A SUBSTANCE MAY BE GENERIC; ONE NAMING A ROLE MUST BE SCOPED.**
  `us-gaap:GoldMember` means the metal for SSR Mining, Royal Gold, Freeport and Coeur alike, so one
  unscoped alias covers all four and every future filer. `us-gaap:ProductMember` (142 issuers) and
  `ServiceMember` (127) mean Apple Services in one filing and Cisco support contracts in another,
  and migration 145 correctly scopes those per CIK. The distinction is substance versus role.
- **A SHARED TAXONOMY IS COMPARABILITY FOR FREE, AND `nse:` IS NOT FILER-NAMESPACED.** India's NSE
  vocabulary is shared, so `nse:CopperMember` is filed by both Hindalco and Vedanta and
  `nse:IronOreMember` by both Vedanta and NMDC. Likewise `srt:` and `us-gaap:`: six generic aliases
  in migration 202 reach ~30 issuers where 200 needed 67 rows for ~60. **When looking for cheap
  comparability, rank unmapped members by how many ISSUERS file them and start with the shared
  prefixes** — but exclude the baskets (`us-gaap:OilAndGasMember` is two substances with different
  prices), the transport (`...MidstreamMember` — moving gas is not selling gas), the services and
  the regulatory qualifiers (`...UsRegulatedMember`), all on the same rule that rejected
  `rio:CopperAndDiamondsMember`.
- **A COUNTRY-NAME MATCHING RULE IS UNSAFE, SO THE 43 ARE LITERAL ROWS.** Migration 157 resolves
  the PUBLISHED geography members; it cannot see a country a filer names in its own namespace, and
  43 of the queue's 9,020 business rows are exactly that — MercadoLibre's Argentina/Brazil/Mexico
  at 20.3% fund weight, Apple's Japan at 13.6, Costco's US and Canada at 9.6, all being offered for
  a *product* concept. Deriving them from `market.countries` at migration time is the obvious shape
  and is wrong: **`Georgia` is a US state far more often than a country in an American filing,
  `Jordan` is a Nike brand, `Turkey` is a bird.** None appears in the 43 — but a standing rule
  would adopt them the moment a poultry producer or a US regional bank filed one. Note this is a
  DATA change: `segment_member` is a control table whose row overrides its axis's kind, so nothing
  needed a new view definer. A looser "contains a place word" test suggests several hundred and is
  a different mechanism — `scco:PeruvianOperationsMember` is an adjective and `bud:EMEAMember` a
  region, and inventing a rule for those would be guessing.
- **AND THAT BROKE A GUARD THAT WAS RIGHT: TWO POPULATIONS, ONLY ONE DERIVED.**
  `a-country-is-not-a-business-line.sql` asserts country members are derived from
  `market.countries` rather than typed out, counted as `country_iso2 is not null` — so 43 authored
  members took it from 229 to 272 and it failed on correct data. The fix counts the `country:%`
  PREFIX, which still fails the mutation it exists to catch (replacing the derivation with a
  literal list drops the count) where loosening it to `>=` would not, plus a second assertion that
  an authored member may never wear the `country:` prefix so the two populations cannot blur.
  Proven necessary AND sufficient against production rather than merely green: old form 271 vs 228
  countries (fails), new form 228 (passes).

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
- **A CURSOR MUST ADVANCE ON A SUCCESSFUL ASK, NOT ON ROWS — the sixth version of the head-of-line
  stall.** A US small cap with no analyst coverage legitimately returns nothing; advancing only for
  symbols that answered leaves it at the head of a weight-ordered backlog for ever, which is the
  shape that has already cost `security-profile-detail`, `security-prices`, `security-dividends`,
  `security-share-stats` and `security-industries`. `fetchWithIsolation` returns a null error only
  when the provider demonstrably answered — with rows, or after isolating each symbol and proving
  the provider healthy with a control — so it is the honest gate, and a transport failure advances
  nothing because a thirty-second outage must not cost a week of staleness.
- **finviz IS DELIBERATELY NOT IN `origins.ts`.** Its calls happen INSIDE openbb-api, which
  `stack/proxy/nginx.conf` already records as a known blind spot; the edge function's hop is
  `OPENBB_API_URL`, which is cached. Adding a finviz origin would fail
  `http-cache-covers-every-provider` in the other direction — an origin no caller uses.

## Observability (added 2026-08-27)

Grafana at `muffin-grafana.<domain>` and Portainer at `muffin-portainer.<domain>`, both behind
Cloudflare Access; Prometheus, cAdvisor, node-exporter and postgres-exporter are internal. Full
runbook: **[muffin-deployment/README.md § Observability](muffin-deployment/README.md#observability-grafana-prometheus-portainer)**.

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
- **`$provider` IS AN EXPLICIT nginx VARIABLE PER LOCATION, NEVER `$proxy_host`.** Two locations
  share `query2.finance.yahoo.com` (a 30-day ISIN lookup and a 1-hour price cache), so deriving the
  label would merge them into one meaningless series. Third instance of "measure an identifier
  before keying on it" in this file.
- **http-cache CANNOT SEE openbb-api's OWN EGRESS.** It sees the seven origins in `origins.ts` plus
  the `OPENBB_API_URL` and `OPENBB_MCP_URL` hops — but yfinance/finviz/FMP calls made *inside*
  openbb-api go straight out. That is the rate limit that matters most, and its only signal remains
  `refresh_run.error` / `report`. The two layers do not substitute for each other.
- **DOCKER'S `data-root` DOES NOT CONTROL WHERE IMAGES LIVE ON THIS NODE.** It reports
  `DockerRootDir=/mnt/data/docker` *and* `driver-type: io.containerd.snapshotter.v1` — with the
  containerd image store, images live under **containerd's** root, which has no override and
  defaults to `/var/lib/containerd`. Measured 2026-08-27: **`/` at 70%** (20 G containerd + 7.6 G
  stale `/var/lib/docker`) while **`/mnt/data` sits at 9% of 98 G**. So `/` grows with every image
  pull and the docker-root migration only ever moved half the data. See `todos.md` § Observability.
- **A BIND-MOUNTED CONFIG CHANGE RESTARTS NOTHING, AND THIS IS NOT NEW.** `docker stack deploy`
  only updates a service whose **spec** changed, and a file on disk is not part of the spec. So an
  edited `traefik.yml` or `proxy/nginx.conf` is staged by Ansible and then IGNORED, with no error
  anywhere and a deploy that reports success. Measured 2026-08-27: a deploy staged a new
  `nginx.conf` carrying a `/metrics` location and a `traefik.yml` carrying a metrics entrypoint,
  and Prometheus reported `http-cache down: 404` and `traefik down: connection refused` while both
  files on disk were correct. **Every edit to either file has been silently ineffective all along**
  unless that deploy happened to change the service definition for an unrelated reason — the exact
  shape of the PGRST205 incident, where migrations only ever became visible because their deploy
  also restarted `supabase-rest` by accident. `muffin_stack.yml` now registers each staging task
  and force-updates the affected services AFTER the stack deploy, conditional on the file having
  changed. Grafana is in that set: it reads its provisioning directory at STARTUP only.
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
- **A CONDITIONAL RESTART CANNOT HEAL DRIFT IT DID NOT CAUSE — put the config's HASH in the SPEC.**
  The first fix for the bind-mount problem above restarted whichever services' staging task
  reported `changed`. Correct, and insufficient: on the very next deploy the files were ALREADY
  right on disk, `changed` was correctly false, nothing restarted, and the stale processes kept
  serving. A conditional restart can only act on drift it creates, which is the opposite of the
  situation a missed restart leaves behind. A `muffin.config-hash` label under `deploy.labels`
  makes the config part of the spec, so `docker stack deploy` restarts exactly the services whose
  config moved — self-healing, and it repaired the existing stale state simply by not being there
  yet. Carried by traefik, http-cache (BOTH nginx.conf and openresty.conf), prometheus and grafana.
- **`docker stack deploy` NEVER REMOVES ANYTHING WITHOUT `--prune`.** A service deleted from the
  compose file keeps running for ever: cAdvisor was removed in a merged PR and was still up three
  hours later, holding 256M and scraped by nobody. `--prune` is safe here because the stack is
  fully declared in one file Ansible renders immediately before the deploy — a render failure fails
  the play first. The trade-off: a service created BY HAND in the `muffin` namespace will be
  removed by the next deploy, which is why one-off containers on this node use `docker run`, not
  `docker service create`.
- **ANSIBLE RENDERS INLINE `copy: content:` THROUGH JINJA**, so a script containing `{{ }}` dies
  with `template error while templating string: expected name or number` — and the per-service
  collector is full of them (`{{json .}}` for docker's format string, `{{service="..."}}` for the
  Prometheus label). `copy:` with a `src:` copies verbatim, and makes the script lintable and
  runnable on the node BEFORE shipping, which is how the replacement was verified without another
  deploy cycle. `quality.yml` now parses every inline block with Jinja — the test is VALIDITY, not
  "contains braces", because plenty of inline content is meant to be templated
  (`AWS_ACCESS_KEY_ID={{ _s3_key }}`) and a guard that flags those gets disabled.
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
- **cADVISOR CANNOT IDENTIFY A CONTAINER UNDER DOCKER'S CONTAINERD IMAGE STORE, AND IT LOOKS
  HEALTHY WHILE FAILING.** `driver-type: io.containerd.snapshotter.v1` means the classic
  graph-driver layout does not exist — `/mnt/data/docker/image/` holds only `identity-cache.db` —
  so it fails to identify EVERY container and serves only systemd slices, with a green Prometheus
  target throughout. Measured across both factories: **zero** series carrying a `name=` label.
  Fixing the rootfs bind (`ro,rslave`, needed because `/mnt/data` is `/dev/sdb` and a plain bind
  does not propagate submounts) made the path reachable and the path is empty; pointing it at
  containerd (`--containerd-namespace=moby`, since it defaults to `k8s.io`) raised 1 series to 49,
  all cgroup slices. Replaced by `docker stats` into node-exporter's textfile collector — Docker
  knows the service name AND the limit, so nothing is inferred from a cgroup path. Verify a
  monitoring agent by looking for the LABEL you intend to group by, not by its target being up.
- **`deploy.labels` IS THE SERVICE OBJECT; ONLY THE TASK TEMPLATE RESTARTS ANYTHING.** The
  config-hash fix above shipped under `deploy:` and restarted nothing. Measured:
  `.Spec.Labels` carried `muffin.config-hash` and `.Spec.TaskTemplate.ContainerSpec.Labels` did
  not — Swarm creates a new task only when the TASK TEMPLATE changes, and a service label is not
  in it. So the label updated, the deploy reported success, and traefik and http-cache kept
  running fourteen-hour-old config: **the exact failure the label exists to prevent, reproduced by
  the fix for it.** Portainer restarted on the same deploy because its `command` and `secrets`
  changed, which is what proves the mechanism rather than the deploy. Top-level `labels:` are
  CONTAINER labels and do live in the task template. **Traefik's routing labels must stay under
  `deploy:`** because its swarm provider reads service labels — the two keys look interchangeable
  and are correct for opposite jobs.
- **cADVISOR SEES NOTHING THROUGH A NON-RECURSIVE ROOTFS BIND.** `/:/rootfs:ro` does not propagate
  submounts, and Docker's data-root here is `/mnt/data/docker` on a SEPARATE filesystem
  (`/dev/sdb`), so `/rootfs/mnt/data` was an empty directory. cAdvisor asked Docker where its root
  was, looked there, and failed to identify EVERY container — then served
  `container_memory_working_set_bytes{id="/"}` (the root cgroup alone) with a green Prometheus
  target throughout. `ro,rslave`. Separately, **`--store_container_labels=false` drops every
  `container_label_*`**, taking the swarm service name with it — the label every panel and the
  memory alert group by — so it needs
  `--whitelisted_container_labels=com.docker.swarm.service.name` beside it.
- **A GAUGE SAMPLED 16 TIMES A DAY IS NOT A LINE CHART.** The Pipeline and Universe panels had
  real data (4 rows, 20 rows, verified by running the panel queries) and rendered as nothing: a
  `timeseries` panel draws a LINE, and one sample is a zero-length line at the far edge of a 30-day
  window — indistinguishable from no data, and it cost a round of "why is it empty". The
  Postgres-backed panels set `showPoints: always` and default to 7d/2d. Prometheus panels are left
  alone; they scrape every 30s.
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
- **SEC IS ADDRESSABLE BY CIK AND FETCHED BY TICKER, AND A BACKLOG NEEDS BOTH.** Migration 088's
  `no_currency` population gated on `us_ticker is not null` — but a US ticker is OpenFIGI's US
  lookup, a thin OTC foreign-ordinary line for most foreign companies, so D05.SI and 005930.KS
  looked addressable and were not. Measured: **0 securities without a CIK have ever received a
  `sec`-sourced statement**, while 2,416 such securities starved the 3,328 SEC can serve.
  Replacing the ticker test with the CIK was ALSO wrong and the behaviour test caught it in one
  run: the resource passes `us_ticker` and skips SEC when it is null, so a CIK-holder with no US
  line would be queued for a fetch that cannot be made. **The ticker is HOW, the CIK is WHETHER.**
- **AND THE CIK ITSELF WAS RESOLVED WITH THE WRONG SPELLING — BERKSHIRE HATHAWAY HAD NO SEC DATA AT
  ALL.** `apply_cik_map` joined SEC's map to `security_identifier` where `kind_code = 'ticker'`,
  which is OpenFIGI's US lookup, and OpenFIGI spells the B share **`BRK/B`** while SEC and the
  market spell it **`BRK-B`**. The join missed, `security.cik` stayed null, and every SEC-gated
  resource skipped it in silence: measured 2026-09-06, **0 filings and 0 segments on a 12.46% fund
  weight** — the heaviest holding in the universe with no SEC data. `sec-cik-map` reported
  `{"filers": 10388, "updated": 0}` throughout; it was working perfectly and asking with the wrong
  spelling, so no count anywhere could show it. Migration 039 had already established that the
  ticker identifier and the listing symbol are **different answers to different questions**, and
  `BRK/B` was already named in this file as a symbol that 400s — the two halves had simply never
  been put together. Fixed in migration 188 by falling back to the **US listing symbol**, which is
  the one `security-symbol-repair` proved a provider accepts. Verified live end to end: CIK
  1067983, then 111 filings (1999-03-30 .. 2026-08-10), 611 XBRL facts, metrics 174 -> 734.
  **The fallback is consulted only when the identifier matched nothing**, so it is strictly
  additive and cannot re-assign the 3,516 CIKs that already resolve. Two guards, both proven by
  mutation: only **US venues** (via `exchange.country_iso2`, never the literal `exch_code`) since a
  foreign symbol colliding with a US ticker would attribute another company's filings, and an
  **ambiguous match is refused** rather than broken with `min()` — a wrong CIK is far worse than
  none, because it makes every downstream number look populated and fiction.
  **I costed this at 122 securities, then at 15, before measuring it against SEC's real 10,412-entry
  map: the honest answer is ONE.** Both earlier numbers came from counting shapes in the schema
  rather than joining to the actual map. It still shipped, because the one is Berkshire — but the
  ratio is the lesson: *an estimate of a join's yield is worthless next to running the join.*
- **THE ENDPOINT YOU ALREADY CALL MAY ANSWER WHAT YOU ARE BUYING ELSEWHERE — ask it a different
  question before adding a provider.** `security-eps-history` bought actual-vs-estimate from
  alpha_vantage at **25 calls a DAY**, one symbol per call, reaching 79 securities in weeks — all
  of which already had derived EPS. `equity/calendar/earnings?provider=nasdaq` is the endpoint the
  FORWARD calendar already uses, and nobody had asked it for a PAST range: measured 2026-08-28, one
  3-day window returns **643 companies** with `eps_actual`, `eps_consensus` and `surprise_percent`,
  and 2018 answers as readily as 2024. Its `surprise_percent` is a FRACTION through the wrapper
  (XOM `-0.0435` against a computed `-4.35%`) — fourth instance of that confusion. Predominantly
  US plus ADRs, stated rather than assumed: of 643 symbols only 3 carried an exchange suffix.
- **AN ESTIMATE IS NOT IN A FILING, WHICH IS WHY SURPRISE HISTORY CANNOT BE DERIVED.** Actual EPS
  is computed from statements for **8,923 securities over 20 years**; the consensus that existed
  BEFORE a 2019 report is a fact only someone recording it at the time holds. Checked and rejected
  as sources: FMP `estimates/historical` is per-SYMBOL gated (AAPL/MSFT return 10 rows; SAP.DE,
  005930.KS and BHP.AX all 402, and its 502 was masking that 402); yfinance
  `estimates/consensus` is global and free but returns PRICE TARGETS, not EPS estimates;
  seeking_alpha `forward_eps` answers "No estimates data was returned".
- **A RULE THAT LIVES IN THE RESOURCE AND NOT IN THE VIEW MAKES A BACKLOG REPORT WORK NOBODY CAN
  DO.** `pending_local_symbol` listed 281 securities while `security-local-symbols` reported
  `no addressable securities pending` on every run — both correct, because the resource filters by
  `hasLocalExchange(country)` in TypeScript. Measured: all 281 sit in countries with no
  `market.exchange` row (Cayman 118, Bermuda 56, Luxembourg 20, Russia 16). Same-fact-in-two-places,
  which this file already records as certain to drift.
- **EGRESS IS OBSERVABLE WITHOUT TLS INTERCEPTION: THE HOSTNAME IS IN THE ClientHello, IN
  PLAINTEXT.** `http-cache` sits in FRONT of openbb-api, so openbb's own calls to yfinance never
  traverse it — and neither do firecrawl, the agent's LLM traffic or opensandbox. conntrack cannot
  name them (L3/L4: the hostname is resolved and gone), and a DNS-response map needs a logging
  resolver plus Docker DNS reconfiguration and still guesses on shared CDN addresses. **SNI needs
  none of that.** `muffin-egress.py` filters ClientHellos in the KERNEL — 25 BPF instructions,
  measured — and parses `server_name`. Live within a minute of deploying:
  `muffin_langgraph-api -> api.smith.langchain.com`, `muffin_openbb-api -> publicreporting.cftc.gov`.
  **10 MB RSS, 0% CPU** against a 40-60 MB prediction.
- **A FORWARD PROXY CANNOT DO THIS, AND WOULD REPORT A CONFIDENT ZERO.** openbb-api carries
  `requests`, `httpx` AND `aiohttp` (measured), and aiohttp ignores `*_PROXY` unless
  `trust_env=True` is passed explicitly, while modern yfinance fetches through `curl_cffi`. The
  obvious design would have silently missed the single most important provider.
- **FOUR DEFECTS IN THAT COLLECTOR THAT ONLY APPEARED BY RUNNING IT.** (1) `for line in
  proc.stdout` READS AHEAD and will not yield until its buffer fills, so a low-rate stream produced
  an EMPTY metrics file after nineteen seconds of real traffic. Use `iter(readline, '')`. (2)
  tcpdump's stderr on `/dev/null` means an unparseable filter leaves a collector running happily
  for ever writing nothing. (3) **`-i any` CAPTURES THE SAME PACKET THREE TIMES** — on the veth, on
  `docker_gwbridge` and on the NIC — with the source rewritten by NAT along the way
  (`172.18.0.32` becoming `10.0.1.111`), which would treble every count AND file one connection
  under two different containers; dedupe on the SOURCE PORT, which survives NAT. (4) An INBOUND
  ClientHello is identical in shape to ours, so every visitor arriving through Cloudflare counted
  as egress — `muffin-grafana.rafiki.guru` appeared as an external host *we* call, under a metric
  named `egress`. Filter to RFC1918 sources.
- **THE GWBRIDGE ADDRESS IS THE ONE THAT MATTERS, AND `docker inspect` DOES NOT EXPOSE IT.** A
  container reaches the internet through `docker_gwbridge`, so its ClientHello carries a
  `172.18.x` source while `.NetworkSettings.Networks` lists only the overlay `10.0.x` address —
  mapping the overlay alone leaves every external connection labelled with a bare IP.
  `docker network inspect docker_gwbridge` names endpoints `gateway_<sandboxid>`, joined back on
  the container's SandboxID prefix: **31 of 32 resolve**.
- **IT COUNTS CONNECTIONS, NOT REQUESTS, AND IS NAMED ACCORDINGLY.** HTTP keep-alive reuses one
  connection for many requests — demonstrated while testing, when a driven openbb call produced NO
  new ClientHello because the connection already existed. The panel that shipped one PR earlier
  claimed openbb requests "actually left the node", which was true for the seven direct providers
  and an OVERCLAIM for openbb (its misses go to openbb-api *inside* the swarm). Same failure the
  `rows_estimate.*` naming exists to prevent, one file over.
- **openbb's `use_cache` DOES NOT CACHE PROVIDER DATA.** It defaults to True already and covers
  SEC/cboe symbol DIRECTORIES — the parameter's own description says "the results of the function
  are not cached", which is why the only sqlite files are `sec_*`. So caching yfinance through
  openbb needs TLS interception, and the measured case for it is currently weak: the openbb-layer
  cache hit ratio is **0%** (ingestion requests are unique) and openbb-api opened ONE external
  connection in the first observation window. `/root/OpenBBUserData/cache` is now a volume —
  measured correction, it is NOT lost per deploy (openbb-api ran 42 hours across many, because
  `docker stack deploy` only replaces a service whose SPEC changed), only on an image bump, reboot
  or OOM kill.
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
- **A CLOUDFLARE ACCESS SERVICE TOKEN AUTHENTICATES AN API CALL, NEVER A BROWSER NAVIGATION.**
  `CF-Access-Client-Id`/`-Secret` headers work for curl and are how every Grafana/Portainer probe in
  this file was taken; a browser cannot attach them to a top-level navigation, so Playwright lands
  on the Access sign-in page. Transplanting the resulting `CF_Authorization` cookie into the browser
  is credential injection and is blocked. To drive the UI, sign in once in the persistent Playwright
  profile — do not try to route around Access.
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
- **PORTAINER CE LOCKS ITSELF FIVE MINUTES AFTER FIRST START** if no admin account has been
  created — "the Portainer instance timed out for security purposes" — and only a restart reopens
  the window. Measured 2026-08-27: up at 11:52, locked at 11:57. `--admin-password-file` reading a
  Docker secret makes it deterministic; note it only INITIALISES and never resets an existing
  admin, so an instance claimed by hand keeps its own password.
- **A BIND MOUNT INSIDE A READ-ONLY BIND MOUNT CANNOT BE CREATED.** node-exporter took `/:/host:ro`
  plus `/var/lib/node-exporter:/host/textfile:ro` and restart-looped at 0/1 with
  `make mountpoint "/host/textfile": read-only file system` — runc cannot mkdir the mountpoint
  inside the read-only parent. The second mount was never needed: anything under `/` is already
  visible at `/host/...`.
- **A ZERO-WIDTH `relativeTimeRange` MAKES GRAFANA REFUSE TO START.** `{from: 0, to: 0}` on an
  alert query is rejected outright (`invalid relative time range`) and the container exits 1 — not
  a warning, and not visible until you actually run it. Found by running Grafana against the real
  provisioning files rather than by reading them.
- **MEASURED HEADROOM, 2026-08-27:** 23,974 MB total, **7,913 used, 16,061 available** — against
  ~21.9 GB of *declared* limits across 32 services, because real usage runs far under the ceilings.
  `supabase-kong` at **81% of its 512 MB** is the closest thing to an OOM today, which is what the
  container-memory alert watches. Re-measure before adding services; this node's documented failure
  mode is an OOM kill (openbb-api died at its 1 GB limit to a single exploratory request).

### Phase 0 of the ingestion rework, and the third worker limit (2026-09-09)

Six Grafana alerts had been firing for up to twelve days and `market-verify` was red five nights of
eight. Triaged one at a time: **three were false, one was a threshold meeting its first legitimate
exception, and two were real.** The design this precedes is
[docs/superpowers/specs/2026-09-09-ingestion-rework-design.md](docs/superpowers/specs/2026-09-09-ingestion-rework-design.md).

- **THE WORKER HAS THREE LIMITS AND ONLY TWO WERE EVER SET.** `memoryLimitMb` and
  `workerTimeoutMs` are tuned in `functions/main/index.ts` and documented as "ours, not the
  platform's". **`cpuTimeSoftLimitMs` and `cpuTimeHardLimitMs` are equally ours and were never
  passed**, so every worker has run on the runtime's default — and a CPU budget is not a wall
  clock. `security-cn-segments` died on every invocation from 2026-09-07, and it took THREE wrong
  fixes to find out why, each inferring a cause rather than reading what the worker said: a page of
  six documents (true, not it), one 9.15 MB document costing 129 MB of RSS (measured, not it), then
  a 384 MB isolate and a 12 MB gate (still died, in **2.87 s** against a 70-second handler
  deadline). The log had said it throughout — `CPU time soft limit reached` / `CPU time hard limit
  reached` — which is also why `OOMKilled` was false and the kernel logged nothing. Set to 20 s
  soft / 60 s hard, under the 90 s wall clock so the wall clock stays the bound every handler's own
  deadline reasons about. **Verify an option name against the runtime binary's own symbols**: an
  unrecognised key is silently ignored. Measured scope, stated honestly: in the retained log window
  the only CPU-limit kills were the CN invocations driven by hand, so whether other CPU-heavy
  resources hit it is plausible and UNPROVEN — `security-segments`' 128 MB AEP filing was
  attributed to memory on exactly the evidence that misled me here.
- **A SUB-TWO-SECOND SUPERVISOR KILL IS NOT AUTOMATICALLY MEMORY.** This file already said it was,
  from the AEP incident, and that reading cost three fixes above. The three causes are
  distinguishable in the log and nowhere else: `memory limit`, `wall clock duration reached`, and
  `CPU time hard limit reached`. Read which one before sizing anything.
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
- **A GUARD THAT NEEDS `sudo` AND DOES NOT HAVE IT REFUSES FOR EVER, AND READS AS THE THING IT
  GUARDS AGAINST.** `maintenance.yml`'s `reclaim-old-docker-root` tested
  `[ -f /mnt/data/docker/.migrated ]` without `sudo` against a `drwx--x--- root:root` directory, so
  it was false whether the marker existed or not and the step always printed "not migrated —
  refusing". Every other check in the same block already said `sudo`. Cost: **7.6 GB on a root
  filesystem at 93%** for the two weeks since the migration. Its comment also promised "renames
  first" while the code went straight to `rm -rf`.
- **`sudo cmd /dir/*` EXPANDS THE GLOB AS THE UNPRIVILEGED USER, so it silently matches nothing** —
  an empty listing that reads as "the directory is empty" while `sudo du -sh /var/lib/docker`
  reported 7.6 G. Use `sudo bash -c '...'`. And **`docker exec` WITHOUT `-i` DISCARDS STDIN**, so a
  heredoc of SQL runs nothing and prints nothing; it cost two round trips here. Both are silent
  no-ops, never errors.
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
- **A REDUNDANT INDEX CAN BE HEAVILY USED, so "drop what nothing scans" will never find it.**
  `security_price_grain_date_idx (security_id, grain, date DESC)` had **7,079,656 scans** and was
  the planner's choice — and it is the primary key's own columns with the last reversed, which a
  btree scans backwards anyway. Proven by dropping it inside a rolled-back transaction and
  re-planning the query the app actually sends, warmed, best of four: daily **0.580 → 0.311 ms**,
  weekly **0.849 → 0.572 ms**. It cost **1.54 GB** and write amplification on a table taking 25.8
  million inserts, and the queries are FASTER without it.
- **POSTGRES WAS ON THE IMAGE'S DEFAULTS AGAINST AN 11 GB DATABASE**, and nothing reported it
  because nothing asserts a setting. `shared_buffers` 128 MB (heap cache hit **27%** on
  `security_metric`, 51% on `security_statement`; 3.4 TB read from disk since 2026-07-20),
  `effective_cache_size` also 128 MB so the planner believed there was no cache at all, `work_mem`
  4 MB having spilled **77,526 temp files totalling 491 GB**, `random_page_cost` 4 on block storage.
  The container limit was never the constraint — 246 MB used of 1.5 GB.
- **A DEDICATED pg_cron JOB PLUS A ROTATION ROW SCHEDULES THE SAME RESOURCE TWICE.**
  `security-in-segments` had both since migration 186, so the rotation slot arrived to find its own
  TTL fresh and returned `skipped`, spending one of 49 slots for nothing. Every resource moved onto
  its own job from migration 142 onward had its row disabled; this one was missed.

### Verifying Phase 0, and what the deploy actually spends its time on (2026-09-10)

- **THE DEPLOY IS 27 OF 29 MINUTES OF ANSIBLE AND HAS NEVER HAD PER-TASK VISIBILITY.** Measured on
  run 34414969842: `ansible_playbook.muffin` took **27m02s** and Terraform itself about two
  minutes. The `ansible/ansible` provider **CAPTURES** the playbook's stdout into the
  `ansible_playbook_stdout` attribute rather than streaming it, so the deploy log holds nothing but
  `Still creating...` every ten seconds — every claim about what makes a deploy slow, this file's
  and the rework plan's alike, has been an inference over a black box. `ansible.posix.profile_tasks`
  plus a step that lifts the timing table out of state into the job summary is now in `deploy.yml`.
  **Print the TABLE, never the stdout**: `no_log` covers the tasks that stage secrets, but nothing
  promises a future task will not echo one into a public summary.
- **AND THE ANSWER WAS NOT THE MIGRATIONS. IT WAS COPYING THEM.** The instrument paid for itself on
  its first run. Of a 26m20s play: **staging** the migrations **559.00s**, **applying** them
  **527.48s**, staging the edge functions 90.19s, staging observability 56.86s, pre-pulling images
  51.94s, `docker stack deploy` 25.80s. The single largest task in the deploy was an `scp`.
  559s over 206 files is **2.71s each**, which is exactly what `copy:` of a DIRECTORY costs — it
  stats and checksums every file over its own SSH round trip. The rework plan attributes the
  deploy's length to re-applying 203 migrations; applying is real at 527s and is a THIRD of the
  play, not the story. (`quality.yml` applies the whole set four times plus 85 tests in 43 seconds,
  so on an empty database the DDL is nearly free; the 527s is production's data.) **rsync does the
  same transfer in 2.57 seconds, cold**, so the four directory-staging tasks are
  `ansible.posix.synchronize` now — ~11 minutes off every deploy, before anything is decided about
  the migration mechanism, which can finally be judged against the number that is actually its own.
- **THREE THINGS ABOUT `synchronize` THAT ONLY DRIVING IT SETTLED.** `use_ssh_args` looks required,
  since the module builds its own ssh command instead of reusing the connection's — it is not: the
  module adds `-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null` ITSELF because
  `verify_host` defaults to false, and enabling it only appends ControlMaster and one more string
  to malform. `become` is handled by the ACTION PLUGIN, which sets `--rsync-path='sudo -u root
  rsync'`, which is what lets it write these root-owned directories. And **rsync creates only the
  LAST path component** (`--mkpath` is rsync 3.2.3+), where a `copy:` of a directory behaves like
  `mkdir -p` — so the switch silently removed the thing that had been creating
  `/home/ubuntu/supabase`, and only the staging guard caught it. A probe playbook against the real
  node found all three; reading the docs would have found none.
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
- **`ansible/ansible.cfg` IS NEVER READ, WHICH IS WHY EVERY ANSIBLE SETTING IS AN ENV VAR.** Ansible
  discovers a config file from `$ANSIBLE_CONFIG` or the **current directory**, and the provider runs
  `ansible-playbook` from `terraform/` — so the file one directory over is not found, locally or in
  CI. The `host_key_checking = False` sitting in it does nothing; `ansible.tf` passes
  `ansible_ssh_common_args` explicitly for exactly that reason. A comment in `deploy.yml` claimed
  "ansible.cfg sets stdout_callback=yaml", which was wrong twice over — it sets no such thing, and
  would not be read if it did.
- **`docker exec -i` INSIDE A SCRIPT THAT ITSELF ARRIVES ON STDIN EATS THE REST OF THE SCRIPT.**
  This file already records that `docker exec` WITHOUT `-i` discards a heredoc of SQL. The inverse
  is equally silent and cost several round trips today: under `ssh host 'bash -s' <<'EOF'`, the
  script is on stdin, so a `docker exec -i ... psql -c "..."` consumes every remaining line as
  psql's stdin — the first query prints and everything after it vanishes with no error. Pass
  `< /dev/null` on any `docker exec` whose SQL is already in `-c`, and keep `-i` only where the SQL
  genuinely comes from a heredoc. **Both directions fail silently**, so neither is safe to guess at:
  ask where this command's stdin comes from.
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
- **THE OOM LOOP IS GONE, AND HALF OF WHY IS STILL UNPROVEN.** Zero killed workers in **1,549 runs**
  over 24 hours (a killed worker leaves a `refresh_run` row with a null `finished_at`), and the last
  kernel `oom-kill` of `edge-runtime` was 17:12 on 09-09, before the 512M→1G bump reached the node.
  But the ~1 MB/min RSS creep is why the container died every 3-5 hours, and doubling the ceiling
  doubles the time to reach it — the nightly forced restart is the actual mitigation and has not yet
  fired once. **"It has not died in seven hours" is not "the leak is fixed."**

### The repeatable bundle, and four things dropping an object loses (2026-09-10)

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
- **THE APPLY IS ~110s OF SQL AND ~417s OF ANSIBLE.** Measured on the node: a bare
  `docker exec psql -c "select 1"` is 51 ms, a real migration averages ~0.5 s, and the whole
  204-file set applied from ONE local loop takes **110 seconds** against the deploy task's 527.
  So most of that task, like the staging task before it, is the per-item SSH round trip.

### Coverage metrics (added 2026-08-27)

`market.coverage_current` is a VIEW over the `security_facets` matview joined to the per-facet
timestamp columns on `security`; `market.coverage_sample` is a twice-daily SNAPSHOT of it, so the
two cannot disagree. Ten dimensions: country, sector, industry, cap band, style, MSCI tier and
region, income group, currency, security type. 469 buckets, **743 ms**.

- **`performance` IS KEYED BY SYMBOL, NOT `security_id`** — `scope = 'instrument'` with `scope_id`
  holding `PMZ-U.TO`. Joining it on `security_id` reported performance coverage as **0 of 27,629**
  and read as catastrophic ingestion failure; the real number is 11,589. Anything aggregating
  `performance` must join on `security_facets.symbol`.
- **A MEASUREMENT THAT DOES NOT CONSUME ITS OWN RESULT MEASURES NOTHING.** The first timing of the
  coverage query was **15 ms** and was fiction: the outer query selected only `count(*)`, so
  PostgreSQL ELIMINATED every unused LEFT JOIN — they are on unique keys and no column was
  referenced. Consuming every facet column gives the honest 743 ms. Sibling of the warm-cache
  error in `sample_universe`, on the same day.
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

### The image roll, and a report that certified old code (2026-09-11)

- **EIGHT IMAGE ROLLS IN ONE AFTERNOON FILLED `/`, AND THE ROLL THEN REPORTED SUCCESS ON OLD CODE
  THREE TIMES.** `data-root` is `/mnt/data/docker` and **does not control where images live** —
  this node uses containerd's image store, whose root has no override and defaults to
  `/var/lib/containerd` on the 45 GB boot volume. Measured: **`/` at 100%, 368K free**, containerd
  at **38 GB**, while `/mnt/data` sat at 29% of 98 GB. A dangling-only prune returned **10.13 GB**.
  **The disk is not the defect.** The pull died with `no space left on device`;
  `docker service update --force --image :latest` then resolved the tag to the digest the node
  ALREADY HAD, recreated the tasks, and succeeded. `muffin-roll-ingest.sh` printed
  `muffin_muffin-ingest unchanged sha256:99b71a…` — byte-identical to what a roll that was already
  current prints. It was caught only because an asset that should have existed could not be
  imported. A report that cannot tell *already current* from *could not pull* certifies everything,
  which is this file's most repeated shape. The pull is now explicit and its failure fatal, and
  `maintenance.yml prune-images` makes the reclaim repeatable with a **5 GB floor that fails the
  job** — below that the next pull is the one that fails silently. Dangling only, never
  `system prune -a`: this stack holds images that are pulled and not currently running.
- **WAIT FOR THE BUILD OF *THIS* COMMIT, NOT THE NEWEST RUN.** `gh run list --branch main --limit 1`
  returns the previous commit's run for the ~20 s before the new one is created, so a wait loop
  reading it exits immediately and the roll fires before the image exists. Filter on `headSha`.
- **AND `gh pr merge` RUNS WHETHER OR NOT THE CHECKS PASSED.** A wait loop that prints
  `checks:fail` and is followed by an unconditional merge is not a gate. One red `main` came from
  exactly that; the loop now refuses when any check reports `fail`.
- **RUN EVERY mypy INVOCATION CI RUNS, NOT ONE OF THEM.** `muffin-ingest`'s `quality.yml` has two —
  `mypy --strict src/muffin_ingest tests/unit` and `PYTHONPATH=src mypy --strict
  src/muffin_ingest_dagster tests/dagster`. Running the first locally and merging cost two red
  builds. The second one also enforces something the first never sees: **a re-exported attribute is
  not an export**, so reaching a facet through an asset module (`assets.indices.indices.foo`) fails
  with *"does not explicitly export attribute"*.

### The D2 serving cutover, and four things verifying it found (2026-09-12)

Phase 2 of the rework: `market.performance` became a VIEW over `security_return` + `index_return`,
`price_series` moved onto `price_bar`, and the ten old price/performance/FX resources were disabled
in one migration. Every item below was found by verifying the cutover, not by a failure report.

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
- **MOVING A SERVING VIEW ONTO A DEEPER TABLE SILENTLY REMOVES ITS WINDOW.** `price_series`' daily
  arm had been fed by `security_price`, which the old resource only ever filled with a rolling
  ~400-day window. On `price_bar` it returns everything back to 1980: measured on AAPL the morning
  after, **275 rows → 11,528**, median 273 across every security. Nothing truncates — the app pages
  at 1000 and stops on a short page — it just makes **twelve sequential round trips to draw at most
  365 days**. Bounded on the clock, as a measured trade: a per-security anchor needs either a
  `group by` over 58 M rows per chart load or a `price_history_to` column, and buys **13 securities
  of 11,716** whose last bar predates the window. They keep the WEEKLY arm, which stays unbounded
  because it is what a 3Y/5Y chart reads.
- **COMPARING A TRADE-DATE-ANCHORED TABLE AGAINST A RUN-TIMESTAMP-ANCHORED ONE MEASURES THE ANCHOR
  GAP, NOT A DEFECT.** New `index_return` against old `performance` disagreed on **453 of 626**
  (scope, period) pairs, `country:KR 1d` at **−4.1933 against +3.2498** — a sign flip, which reads
  as catastrophic. `index_return.as_of` is a trade date and `performance.as_of` is when the run
  happened, and `performance` upserts in place so there is no history to pin them to a common day.
  The provider settles it: EWY closed 190.78 / 182.78 / 188.72 on 09-09/10/11, so 1d ending 09-10 is
  **−4.1933%** and ending 09-11 is **+3.2498%**. Each side matches EXACTLY, to four decimal places,
  for its own anchor — both right. The match also proves the live-quote drop, since the stored value
  is the completed bar rather than `regularMarketTime`. **Adjudicate against the provider; parity
  against the thing you are replacing is only meaningful at a common anchor.**
- **AND THE CUTOVER WAS A CAPABILITY GAIN, WHICH A LIKE-FOR-LIKE PARITY CHECK WOULD HAVE HIDDEN.**
  The period vocabulary matches on both sides and the seven short windows are within ~1%, but **3y
  went from 45 instruments to 11,190 and 5y from 45 to 10,631** — the old per-symbol path had a
  ~400-day window, so those windows existed only for the 45 country ETFs computed off
  `etf/historical`. Equity `complete` went 43.4% → **67.5%** across the backfill.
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

### Raw is the vendor's answer, whole (2026-09-12)

The rule, set by the user: **stage 1 stores what the provider sent, with nothing dropped and nothing
rewritten; every narrowing belongs to stage 2**, so adopting a field later costs a re-parse of files
already on disk and never a re-fetch. Design:
[docs/superpowers/specs/2026-09-12-universe-dagster-design.md](docs/superpowers/specs/2026-09-12-universe-dagster-design.md) §2.1.

- **ALL 181 TESTS PASSED WHILE THREE OF FOUR LANES BROKE IT.** Prices kept 6 of the provider's 10
  fields, indices 5, FX an `as_of` and a `close` — `open`/`high`/`low`/`vwap` were discarded at fetch.
  Nothing asserted the SHAPE of raw, only the values it kept. Raw is now asserted as a SUPERSET of
  what the provider sent — never an equality, which would fail the day a vendor adds a field, the
  one event this rule exists to make free.
- **A PIVOT IS AN INTERPRETATION, HOWEVER FAITHFUL — and the first repair left one.** Reading Yahoo's
  parallel arrays generically fixed the fields and kept the shape: `chart()` still reshaped
  `chart.result[0]` into one object per timestamp before writing, so a second quote block, an array
  whose length did not match `timestamp`, or a key Yahoo adds beside it was gone at fetch. The user
  caught it with the plain question — *"do we store them exactly as we read them?"*
  `providers/yahoo_chart.py` is now `fetch` (bytes; the only network call) + `parse` (stage 2), and
  raw FX is a `Document` row like the registries. **Assert BYTES by sha256, never a JSON round
  trip**, which passes a stage 1 that re-serialised — itself a choice of key order and number
  format. The captured body's `meta` had 29 keys where an earlier count said 27: the drift is the
  argument, not a footnote.
- **PLACEMENT IS NOT STORAGE.** A partition key is needed to choose a file, so the asset parses the
  provider's `date` for that and writes nothing derived into the row. `prices.CONTEXT_COLUMNS` is
  exactly what stage 1 adds and a test holds `raw_rows` to it, because `trade_date` had crept into
  raw as "just the key".
- **KEEPING THE WHOLE ANSWER MOVES THE WINDOW TO STAGE 2, AND STAGE 2 MUST THEN PUBLISH EACH
  PARTITION FROM ITS OWN FILE.** Found by asking what a range re-parse — the thing stage 2 exists
  to make free — would now do. A stray bar sits in one partition's file and the real one in its
  own, and the writer dedupes **last-wins, so the flattened run picks between them by FILE ORDER**:
  right only by accident of sorting. One FX body covers a range and is filed under every day it
  covers, so a flattened window publishes each rate once per copy. And every daily index run stores
  its 1,900-day lookback, so a range re-parse fed each bar in once per file — a day beside its own
  duplicate in a series every return rule reads positionally, **which predated the change**.
  `partitioned.rows_per_partition` keeps the input per partition; nothing else is safe.
- **A LIVE QUOTE CAN SHARE ITS DATE WITH A COMPLETED BAR.** The captured EURUSD body ends in
  Friday's last tick (stamped at `regularMarketTime`, 1.16009) beside that day's completed bar
  (1.16099), both dated 2026-09-11 in London. A rule keyed on the date publishes the tick as the
  day's rate — wrong in the fourth decimal and entirely plausible. Only the stamp identifies it, and
  the first test written for it made the date mistake itself; the capture refuted it.
- **WHEN A RULE MOVES STAGES, A TEST CAN START PASSING FOR THE WRONG REASON.**
  `test_normalisation_refuses_a_close_that_is_not_a_positive_number` fed rows with no provider
  `date`, so once the date moved to stage 2 `normalise` refused them for THAT and the close rule was
  never reached — green throughout. A control row that must survive is what makes the rule under
  test the only thing refusing. And **a rule that moved is asserted on BOTH sides**, or "moved" and
  "vanished" are indistinguishable.
- **openbb's layer is documented, not undone.** Price and index raw is `model_dump()` of openbb's
  `Data`: `extra="allow"` keeps undeclared vendor fields, but openbb has already parsed the vendor's
  JSON into dates and floats before we see it. Owning that layer means calling yfinance directly —
  a separate decision the user chose not to take here.
- **RAW FX PARTITIONS WRITTEN BEFORE 2026-09-12 HOLD THE PIVOT**, carry no `body`, and yield nothing
  under the new rules. `fx.normalise` counts them as `legacy_rows` and the asset logs the remedy —
  re-materialise that raw partition, one call per currency — because skipping them silently would
  read exactly like a day the provider had nothing for.
- **zsh DOES NOT WORD-SPLIT `set -- $VAR`**, so a merge gate parsing four fields that way put the
  whole string in `$1` and refused a green PR. It failed CLOSED, the safe direction;
  `read -r a b c d <<< "$VAR"` behaves the same in both shells. Same family as
  `cmd | tail; echo $?` reporting tail's status: **a watcher's exit code is not the checks' verdict**
  — read `statusCheckRollup` before `gh pr merge`, which merges whatever the checks said.
- **A METRIC LABELLED BY URL HOST IS LABELLED BY THE CACHE ONCE A CACHE IS IN FRONT — the nginx
  `$provider` lesson, reproduced in Python.** `documents._get` took its `provider` label from the
  URL's host; in production every base URL is `http://http-cache:8080/<location>`, so the first SEC
  request driven after the roll counted as `provider="http-cache:8080"`, and NSE would have joined it
  in the same series. Every test passed, because none routed through the cache — against the real
  origins host and provider AGREE, so no fixture could tell the rules apart. Found only by driving
  one real request in production and reading the exporter. The label is now passed explicitly, as
  `yahoo_chart` and the openbb routes already did, and the test routes through the cache so the two
  rules give different answers.

### Four days of failed runs that no gauge reported (2026-09-16)

Found by accident while writing the operational skills, not by any alert: **every Dagster run from
2026-09-13 to 2026-09-16 FAILED** — heartbeat, daily prices, indices, FX, pruning — and `price_bar`,
`security_return` and `index_return` stopped at 2026-09-11. Fixed in muffin-ingest#39 and rolled.
**The recovery was not complete, and the first scheduled night since, 2026-09-17 00:00 UTC,
succeeded on every run while publishing a half price day, 1 of 61 index scopes and no FX.** Each
cause is below; the data was re-run on 09-17 and the two code defects fixed in muffin-ingest#40.
The user took four decisions the same day, shipped in muffin-ingest#42 and muffin-deployment#379;
each deferred note records its decision:
- the Yahoo chart endpoint refreshes synchronously on expiry, and FX fails a stale weekday;
- `security_return` uses eager without the missing-deps gate, ignoring the history lane;
- yfinance is paced at 4 s a call;
- the heartbeat takes no pool.

- **EVERY RUN RE-IMPORTS `definitions.py`, SO A MODULE-LEVEL SIDE EFFECT RUNS ONCE PER RUN.**
  `metrics.start_exporter()` ran at import. A run is a subprocess that inherits
  `PROMETHEUS_MULTIPROC_DIR`, so each run first **deleted every counter file** in the shared
  directory, then tried to bind the port the code location already serves and died loading
  definitions with `OSError: [Errno 98] Address already in use`. The fix makes the port decide
  ownership: bind first; a process that finds it served is a run and leaves the directory alone.
  **Dagster's own step subprocess reproduces it locally** — `dagster asset materialize` with the
  directory set: the old code fails with Errno 98, the fix reaches the asset body.
- **WHY NOTHING SAID SO.** The exporter's Prometheus target stayed UP; the unit tests called
  `start_exporter` once per process, so a second caller never existed in them; Grafana has no panel
  or alert over `dagster.runs` yet (Phase 3 step 3b); and Dagster OSS freshness policies do not
  alert. **Checking that a new component serves is not checking that the runs around it still
  succeed.** After any roll, launch the heartbeat and read its status.
- **A RUN'S ERROR IS NOT IN `user_message`.** The event row's `user_message` is empty for engine
  failures; the exception is under `dagster_event.event_specific_data.error` (`cls_name`, `message`,
  `stack`). The `PIPELINE_FAILURE` event itself only says "marked as failed from outside the
  execution context".
- **http-cache HANDS THE FIRST REQUEST AFTER EXPIRY THE STALE ENTRY.** `proxy_cache_use_stale …
  updating` with `proxy_cache_background_update on` serves the old body while refreshing in the
  background. The FX spot backfill at 12:12:04Z was logged `STALE` and received Friday's chart
  (`regularMarketTime` 2026-09-11 21:29Z), so `fx_rate` refused every point and **materialized four
  partitions with 0 rows**. A lane that fetches each URL once per period therefore always reads the
  previous period — `docs/deferred/2026-09-16-http-cache-serves-stale-to-daily-lanes.md`. Read
  `docker service logs muffin_http-cache`: the log format leads with `$upstream_cache_status`.
- **A RUN-GRANULARITY POOL IS HELD FOR THE WHOLE RUN.** Every stage-2 asset and the heartbeat use
  `pool="sql"`, so the 43-minute prices backfill queued the indices and FX recovery runs for ~40
  minutes. At midnight the whole chain ran serially, and the heartbeat started 111 s late, 4 s after
  `daily_prices` ended. With `max_concurrent_runs: 3`, only a pool can do that —
  `docs/deferred/2026-09-16-sql-pool-run-granularity-blocks-every-lane.md`.
- **A SUCCESSFUL RUN IS NOT A COMPLETE PARTITION, AND THE COUNTER THAT SHOULD SAY SO SAID ZERO.**
  yfinance refused call 329 of ~601 for the 09-16 price partition. `_collect` broke out of the loop
  without adding the rest to `unasked`, although its budget and transport branches both do, so it
  reported `unasked=0` beside `answered=5974 empty=586` of 12,017. That means 5,437 securities were
  never asked, the partition materialised, and `every_askable_security_was_asked` passed. **Sum the
  outcome counters against `subjects`**; a gap is a branch that forgot to count. #40 fixes the
  counter. Whether a throttle should fail the partition is open:
  `docs/deferred/2026-09-17-a-throttled-day-partition-still-materialises.md`.
- **yfinance SENDS A SESSION IT HAS NOT CLOSED WITH `close: NaN`, AND NaN IS A FLOAT.** At 00:00:34
  UTC on 09-17, four hours after the US close, 60 of 61 index proxies came back for 09-16 with
  open/high/low/volume and a NaN close. `isinstance(close, float)` admitted it as the newest bar,
  `_eligible` refused each whole series on `isfinite`, and 60 scopes kept 09-15. **Postgres cannot be
  the backstop:** `numeric` accepts `'NaN'` and sorts it above every number, so
  `price_bar_close_positive` (`close > 0`) passes it, and the price lane's `normalise` (`close <= 0`)
  would have stored one. `prices.close_of` is now the one finite-and-positive rule every lane reads.
  The backfill a few hours earlier never met this: by then the session had closed.
- **`security_return` HAS NEVER BEEN MATERIALISED BY ITS `eager()` CONDITION**, and "the sensor ships
  stopped" (fixed 09-11) was only the first blocker. Every materialisation on record was a hand-run.
  The daemon stores the reason in `dagster.asset_daemon_asset_evaluations`: `~any_deps_missing` was
  false. `price_bar` was missing its 09-11 partition, which no run had ever covered, and
  `price_bar_history` has unfilled `security` partitions by design. An unpartitioned asset depends on
  **every** upstream partition, so eager waits for a state Lane B never reaches —
  `docs/deferred/2026-09-17-security-return-never-auto-materialises.md`.
- **A `single_run` RANGE WRITES THE RUN'S METADATA ONTO EVERY PARTITION IN IT.** The FX retry's four
  partitions all read `rows=82`, including 09-13, a Sunday with no rates. Find empty days by counting
  the table per date, never from partition metadata.
- **A ROLL KILLS IN-FLIGHT RUNS.** `DefaultRunLauncher` runs each one as a `multiprocessing` child
  of the code-location server (`dagster/_grpc/server.py`, `StartRun`), so replacing that container
  ends them, and `run_monitoring` is off. Wait for long runs, or re-launch them after the roll.
- **Grafana's API rejects the admin password in its container environment (401).**
  `GF_SECURITY_ADMIN_PASSWORD` is applied only when Grafana's database is first created. Measured
  2026-09-17: the container's value and the password Grafana stored at first start have different
  sha256, and the stored one, from the user's setup record, authenticates (`/api/user` 200 through
  Access). So `GRAFANA_ADMIN_PASSWORD` is not the working credential until Ansible resets the stored
  one. To read a panel without it, replay its SQL on the node as `metrics_ro` (`psql -U supabase_admin`,
  then `set role metrics_ro` — `postgres` is not a superuser here and cannot `set role`).
- **The Access service token opens every Access host for API calls**, not only `muffin-api`: 200 from
  `muffin-dagster/server_info`, `muffin-grafana/api/health` and `muffin-portainer/api/system/status`
  on 2026-09-17. It is a Terraform output and is not among `muffin-deployment`'s GitHub secrets, so
  ask the user for it.

### The universe lanes were built, deployed, and switched off (2026-09-20/21)

Steps 4-6a of the ingestion rework merged 2026-09-12/13 and deployed 09-17, and **every standard
sensor in the code location ships STOPPED** — so the discovery and symbology assets had ZERO
materializations. Six defects lived in that code precisely because nothing had ever driven it, and
each is below with the evidence that produced it.

- **A SERVING VIEW WAS RE-POINTED ONTO A BASE NO RUNNING LANE FILLS, AND NOTHING REPORTED IT FOR
  THREE DAYS.** Migration `20260913100000` moved `market.untracked_listing` from `exchange_listing`
  (148,782 rows) onto `market.venue_listing`, which only the OpenFIGI sweep fills. The sweep had
  never run, so the view returned **0 rows**, the Markets search was dead, and `promote_listing`
  answered `unknown figi` for everything. A migration can only see that the table EXISTS. Before
  switching a view, check the lane's materializations, not its code — and note the whole failure is
  invisible to CI, to the migration tests, and to every count in the system.
- **A BACKFILL POLICY DOES NOT APPLY TO A SCHEDULE'S `RunRequest`, AND THAT OOM-KILLED THE FIRST
  SCHEDULED NIGHT OF THE NEW PRICE LANE.** `nightly_prices` named its whole `SWEEP_SLICE` of 2,500
  keys in one `RunRequest`; `BackfillPolicy.multi_run(25)` governs how a BACKFILL is split and was
  never consulted. Measured 2026-09-21: `Killed process (python) anon-rss 2,199,804 kB` against the
  2.5 GiB container at 00:06:57, `ChildProcessCrashException` at 00:07:08, and `market.price_bar`
  gained nothing for three days (09-18 itself holds 2,462 bars against ~11.5k — the throttled
  night). It is the worst case rather than the steady state because every partition still carries
  the pre-09-12 shape, so every subject takes the FULL-HISTORY path. A schedule covering a slice
  emits one `RunRequest` per run width, reads the width from the module that defines it, and puts
  the tick in its `run_key`. Against the live grid that is **66 runs of at most 25** where it was
  one run of 1,629.
- **OPENFIGI'S `/v3/filter` ALLOWS ~5 REQUESTS A MINUTE ANONYMOUSLY, NOT 25.** The 25/min in this
  file was measured on `/v3/mapping`. Measured 2026-09-20 after 65 s of silence each time: paced
  2.5 s, **5 pages then 429 on request 6** (reproduced three times, including a run refused on its
  FIRST request 35 s after the previous one); paced 12 s, **7 pages in 74.3 s with no 429**. So a
  59-venue pass is **~5 hours of provider time**, not the ~62 minutes estimated from 25/min, and
  `SWEEP_PACING` is 12 s. An API key raises the allowance and is a credential decision.
- **A RESUMED SWEEP REPLACED ITS OWN FILE.** `_sweep_venue` returns only the pages fetched in THIS
  run against a manager that replaces, so a re-materialisation kept the new tail and discarded
  everything before it — while `_last_cursor`'s docstring asserted the file was "REBUILT each sweep
  with every page fetched since the beginning". Postgres survived (`venue_listing` upserts on
  `figi`), so only the raw file could show it. Fixed with `merge_on=["exch_code", "cursor_from"]`,
  keyed on the cursor a page was fetched WITH — `cursor_at` is null on a walk's last page, so every
  walk's final page would collide. A fresh walk marks the partition `Complete` and REPLACES
  (OpenFIGI has no as-of, so a refresh is a re-walk and two walks must not coexist); a resume
  merges. Proven live: resumed from page 5, file 5 → 10 rows, and a run refused on its first
  request kept all 10.
- **NOTHING COULD TELL A FINISHED VENUE FROM A STALLED ONE.** A venue that stops on page 40 or on a
  429 is an ordinary materialized partition, and its freshness policy is satisfied the moment it
  stops. Resuming is an operator backfill by design — `new_exchange_sweeps` only ADDS venues — so
  the missing half was the SELECTION: `venue_sweep_reached_its_last_page` fails when the newest
  page still carries a cursor and NAMES the venues, WARN and non-blocking because an unfinished
  venue is the expected state during a load.
- **THE SYMBOLOGY LADDER WAS SEEDING, AND DELETING FROM, THE PRICE LANE'S PARTITION GRID.**
  `defs/symbology` imported `prices.partitions.security_partitions`, and `new_symbols_needed`
  re-asked a stale miss by DELETING the security's partition. That grid is the state
  `nightly_prices` walks and `no_security_is_far_behind_the_sweep` reads — the bars would have
  survived and the record of collecting them would not. Its population was also
  `security.is_tradeable = false`: **23,341 securities, 15,159 of them BONDS**, with no clause
  excluding one that already held the evidence. `is_tradeable` is false by default and set by
  promotion; it is not a symbol-resolution marker. The honest populations are **5,697** equities
  missing a ticker and **1,618** missing a provider symbol.
- **`on_missing()` IS "NEWLY MISSING", WHICH IS THE WRONG RULE FOR A LANE BEING SWITCHED ON.**
  Measured on 1.13.22: **0 of 2** partitions already in the grid at the first tick, 2 of 2 added
  between ticks. `missing()` requests both. A custom `AutomationCondition` also works and was driven
  before being relied on — its identity is its CLASS NAME, it gets no resources, and it is
  preferable to a sensor only because a sensor can request a partition or a contiguous RANGE, so a
  scattered set becomes one run per subject.
- **A PARSER COLUMN NO TABLE HAS, BEHIND A TEST THAT PASSED WHEN THE KEY WAS ABSENT.**
  `parse_filter` emitted `security_type_detail`; every table spells it `figi_security_type`. The
  writer takes its columns from the row's keys, so the disagreement existed only at the INSERT —
  the first real write died with `column "security_type_detail" of relation "venue_listing" does not
  exist`. Its test read `row["security_type"] is not row.get("security_type_detail")`, and `.get`
  returns None for a missing key, so it passed whatever the column was called. **The captured AU
  page cannot tell the fine type from the coarse one either** — every row reads `Common Stock`
  twice — so the discriminating fixture is an ETF, `ETP` inside `Mutual Fund`.
- **FOUR CONTROL TABLES A REBUILT DATABASE HAS NONE OF**, up from two: `data_source` (24 in
  production), `index_scope` (73), `identifier_kind` (7) and `exchange` (59). `identifier_kind` is
  the sharp one — `security_identifier.kind_code` is a foreign key to it — and `exchange` is the
  quiet one: with no row the sweep's stage 2 falls back to an empty suffix and writes the BARE
  ticker as `provider_symbol`, filing an Australian listing as `BHP` rather than `BHP.AX`. All
  carry NOT NULL `name` columns.
- **`dagster asset materialize` CANNOT RANGE A `multi_run` ASSET**, which is most of them: it
  refuses and names `BackfillPolicy.single_run()` as the requirement. One partition at a time
  exercises the SINGLE-partition path while the seam that breaks is the MAPPING one; drive a range
  from a script with the two `dagster/asset_partition_range_*` tags. A stage-2 asset also needs its
  upstreams in the graph as SOURCES, narrowed with `selection=`.
- **A LOCAL RUN CANNOT REACH TWO LIVE GATES**, and "it passed locally" was doing more work than it
  had earned: it is a superuser against a database no resource has ever written, so the `ingest_rw`
  grant and the RLS policy beside it go unexercised (independent gates — a correct grant hides a
  missing policy), as does the provider's real limit under production's other callers. Checked
  separately on the node: `ingest_rw` has `rolbypassrls = t` and INSERT on `venue_listing`.

### The universe loaded, and a key that had been in the environment all along (2026-09-21)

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
- **A CLOUDFLARE ACCOUNT-OWNED TOKEN IS VALID AND ANSWERS 401 AT `/user/tokens/verify`.** The
  deploy failed at Terraform REFRESH with `401 / code 1000` on every Cloudflare resource, and
  nothing had deployed since 2026-09-17. A replacement token verified 401 too — at the USER
  endpoint. It is an **account-owned** token (`cfat_` prefix): `/accounts/{id}/tokens/verify`
  returns 200, `zones`, `accounts` and every Access resource return 200, and `/user` returns
  **403 `9109: Valid user-level authentication not found`** by design. **Verify a token against the
  scope it is issued for**, and note the roll path is independent — `maintenance.yml roll-ingest`
  goes over SSH and `docker service update`, so the ingest image rolled fine throughout a deploy
  outage. A green roll says nothing about whether a deploy would work.
- **DAGSTER HAD BEEN CAPTURING NO STEP STDOUT OR STDERR AT ALL**, one
  `OSError: [Errno 30] Read-only file system: '/opt/dagster/home/storage'` per step since the code
  location was built: `compute_logs` was unconfigured and `$DAGSTER_HOME` is read-only on purpose
  (telemetry once crash-looped the daemon writing there). Structured logging was unaffected, which
  is why the lanes looked fully instrumented — what was missing is the only channel carrying a
  failure nobody raised, and this deployment's three supervisor kills are distinguishable IN THE
  LOG AND NOWHERE ELSE. Fixed with a second writable mount (muffin-deployment#384). **The
  webserver's copy must be WRITABLE and that was checked, not assumed**: tailing a LIVE step calls
  `LocalComputeLogSubscriptionManager.watch()`, which does `ensure_dir(directory)` before
  scheduling its observer, so `:ro` would have raised `Errno 30` the moment someone opened the log
  tab — the exact defect, reproduced one service over by the fix for it.
- **A FINISHED WALK LOGGED THAT IT RESUMES.** `_sweep_venue` only advances `cursor` when the
  provider hands one back, so a walk reaching the last page leaves it holding the cursor the FINAL
  page was fetched with. The first live AU sweep logged `resumes at 'QW9Fc1Fr…'` beside a
  `venue_sweep_reached_its_last_page` that correctly PASSED — and a reader believes the sentence,
  not the check. The resume point now comes from the same field the check reads, so the two cannot
  disagree.
- **A SENSOR THAT SHIPS STOPPED IS A LANE THAT DOES NOT EXIST**, and the measurement that proves
  it is the partition grid: before muffin-ingest#66, `dynamic_partitions` held **ONE**
  `exchange_sweep` key — the one added by hand — so the backfill had nothing to select. Both
  discovery sensors return `run_requests=[]`, so starting them made 59 venues and 74 filings
  VISIBLE and materialised nothing. That is why they went on while `new_symbols_needed` did not:
  its rungs carry `AutomationCondition.missing()` behind a RUNNING default automation sensor, so
  seeding that grid starts asking the provider immediately.
- **TWO SENSORS ARE RUNNING ONLY AS DATABASE STATE.** `new_securities_need_history` and
  `new_currencies_need_history` report `stored=RUNNING` rather than `DECLARED_IN_CODE` — they were
  toggled in the UI at some point, so nothing in the repo says they should be on and a state reset
  silently turns them off. Ask Dagster (`instance.all_instigator_state()`), never the enum in the
  `instigators` table, and never the code alone. **Declared RUNNING in code 2026-09-24
  (muffin-ingest#76).**
- **CORRECTION, 2026-09-24, to the bullet two above:** seeding the symbology grid did NOT start
  asking the provider. The rungs' condition contains a Python subclass, so the daemon never received
  it and the default sensor never evaluated them — see the next section.

### The symbology lane, able to fire at last, and two outages in lanes already live (2026-09-22..25)

The discovery lane loaded the universe on 09-21. This is the symbology lane behind it, switched on
(muffin-ingest#70) and then made to work (#71, #73, #75), plus two outages found the same days in
lanes that were already live (#68, #72). **Every defect below passed its whole test suite, and each
was found by reading what production did** — a run's error, a probe table, a queue that would not
move — rather than by a test.

- **`add_output_metadata` MAY BE CALLED ONCE PER OUTPUT, AND ONLY A RANGE RUN CALLS IT TWICE.**
  `market.price_bar` published nothing from 2026-09-18 to 09-22. The 09-22 night was the first on
  which `nightly_prices` emitted its bounded runs — the OOM fix working, 66 runs of ≤25 partitions —
  and **all 66 failed** with `DagsterInvalidMetadata: Tried to add metadata for key(s) that already
  have metadata`, because the merging manager's `dump_to_path` runs once per PARTITION and emitted
  its keys from inside it. Every I/O-manager test and every hand-run had materialised ONE partition,
  the one shape that cannot fail this way, and the previous night's OOM masked it. Now tallied per
  partition and emitted once as sums (#68); per-partition metadata is not expressible at all, since
  Dagster copies the one dict onto every partition's event. **The test needs two passes**: on a
  first write nothing is stored and the merge path records nothing, so only a second night, with
  history in every partition, reproduces it. Live: 100 of 100 runs on 09-23 and on 09-24, counters
  summing to `requested` (2,436 answered + 64 empty; 2,455 + 45), `throttled 0`, `unasked 0`.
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
- **A SKIPPED QUESTION RECORDED AS A NEGATIVE ANSWER.** `plan_symbols` emitted a `symbol` probe
  unconditionally, so a subject whose symbol rungs were SKIPPED because the evidence was already
  held — the common case — went into `identifier_probe` as `miss`, **for 3 of the first 3 subjects
  ever run**. A miss is the negative cache the re-ask acts on, so this is the `%_missing_at` defect
  in the new ledger. `asked_symbol` is read off the raw files, never assumed (#70).
- **`eager()` WAITS FOR EVERY UPSTREAM PARTITION, SO AN UPSTREAM LEFT UNAUTOMATED ON PURPOSE MEANS
  THE DOWNSTREAM NEVER FIRES.** `raw_yahoo_symbol` carries no condition deliberately: Yahoo search is
  one request per subject, on the budget of the price sweep, which the provider cut off at call 138
  on 09-19. `security_symbology` was plain `eager()`, so it would have collected OpenFIGI's answers
  into Parquet forever and adopted none, with every run green. `.replace("any_deps_missing",
  AutomationCondition.any_deps_missing().ignore(<that asset>))` keeps the gate for the rungs that DO
  land. The input then needs `AssetIn(metadata={"allow_missing_partitions": True})` —
  `UPathIOManager`'s built-in — or the permitted run dies loading a file that was never written, as
  six runs did on 09-22. **A condition permitting a run is not the run surviving it** (#71). Compare
  `security_return`'s `.without(~any_deps_missing())`, which is right there because its history lane
  is never complete.
- **A CUSTOM `AutomationCondition` IS INVISIBLE TO THE DAEMON, AND EVERY OTHER SIGNAL SAYS IT
  WORKS.** #70-#72 rolled at 03:48 UTC on 09-24 and `new_symbols_needed` seeded **6,984**
  partitions. Fifteen hours and **1,807** sensor ticks later, not one rung had been requested.
  Dagster ships a condition to the AssetDaemon only if EVERY node in it is whitelisted for
  serialisation (`is_serializable` is `all(children)`). `ReAskAfter` is a Python subclass, so the
  location sent a display snapshot and `automation_condition = None`
  (`external_data.resolve_automation_condition_args`), and the default sensor skipped the asset,
  its built-in `missing()` branch included. The UI still showed the condition from the snapshot.
  Every test passed, because `evaluate_automation_conditions` runs in-process where the Python object
  exists — **which is also how the class was "driven before being relied on" on 09-20.** The rungs
  could not fire from the day they shipped (09-12). The fix is
  `AutomationConditionSensorDefinition(use_user_code_server=True, default_status=RUNNING)` —
  `symbology_rungs`, Beta, ≤500 targets, STOPPED by default — with the default sensor retargeted to
  `all() - <the rungs>`, since two automation sensors may not share an asset (#73). It is guarded
  location-wide with Dagster's own predicate: every non-serialisable condition must be covered by a
  RUNNING `SensorType.AUTOMATION` sensor. The rung backfill then completed in a single pass.
- **ONE LISTING, ONE SECURITY: `on conflict` COVERS THE KEY IT NAMES AND NO OTHER.** The first
  adopting batches died on `security_provider_symbol_provider_code_symbol_key` with the key
  `(yfinance, WLN.PA)`. Worldline holds TWO securities (`FR0011981968`, `FR00140182K6`) and OpenFIGI
  correctly names the same Paris line for both, while the upsert's `on conflict` names only
  `(security_id, provider_code)`. Choosing the current ISIN is identity consolidation (step 6b), so
  adoption decides nothing. The existing holder keeps the listing, a batch that claims one listing
  for two securities adopts NEITHER, and both cases are counted (`symbols_held_elsewhere`,
  `symbols_ambiguous`) (#75). This is the partial-unique-index lesson again, on another table.
- **TWO WRITERS FOR ONE KEY, AND THE WRITER KEEPS THE LAST: EVERY LOCAL LINE ADOPTED AS A MISS.**
  After the first full drain, `identifier_probe` held **0** `symbol/hit` rows and **1,396**
  `symbol/miss` rows, while the securities missing a yfinance symbol fell 1,618 -> 762. **759 of
  the misses belonged to securities that DID hold a symbol.** National Healthcare Properties' own
  local-rung answer names `NHP`, and `NHP` was adopted while its probe read `miss`. `core.py`
  appended the local pick's row and `hit` probe, then `plan_symbols`' output — and `plan_symbols`
  picked the local line only from the TICKER rung's hits (`exchCode: US`), saw nothing, and
  recorded a `miss` under the same `(security_id, scheme, provider)`. `dedupe_by` keeps the LAST
  row. Every existing test fed both mapping rungs the same body, so the two rules agreed and
  nothing could tell them apart; the new fixture has the ticker rung answer with OpenFIGI's refusal
  and the local rung with AAPL, and the original code fails it with the production shape. The fix
  puts the local rung on the ladder (muffin-ingest#77). **The miss was also a loop in waiting**: a
  rung skips a subject whose evidence is held, so a stale miss for one never refreshes, and
  `stale_misses` would have re-requested it every day from ~2026-10-22. `STALE_MISSES` now returns
  a miss only while that scheme's evidence is still missing: 6,391 -> 5,634 securities, measured
  on production.
- **A ROLL'S ORPHAN HOLDS THE POOL.** A roll kills in-flight runs, and a killed run stays `STARTED`.
  With `granularity: run` it keeps its `sql` slot, and every later run queues behind a dead process
  until `instance.report_run_failed(run)`. Measured after the #75 roll: `6c99d13c` started at
  19:27:21 on the old code location, logged its last event at 19:27:31 as the container was
  replaced, and held its slot until it was reported failed BY HAND at 19:28:52. Nothing else would
  ever have released it.
  **Run monitoring cannot catch it here**: `DefaultRunLauncher` does not override
  `supports_check_run_worker_health`, whose base implementation returns False. So the roll itself
  must fail what it killed, and since muffin-deployment#387 it does: it records the in-flight run
  ids after the pull, and once the new location has loaded it reports the ones still live as
  failed. If it exits early, every exit names them.
- **A FAILED `eager()` REQUEST COUNTS AS "HANDLED" AND IS NEVER RETRIED.** `since_last_handled`
  counts the REQUEST, so a partition whose run failed is not re-requested until an upstream
  updates, and a rung that has answered never updates again. Measured: nothing requested the 200
  partitions of `d30fad7a` (which failed at 19:15 on the WLN.PA defect) or the 200 of the orphan,
  while ~120 later runs drained around them. Once the cause is fixed, BACKFILL the partitions whose
  upstream is materialised and whose own is not.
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
- **YAHOO'S DAILY BARS HAVE TWO KINDS OF GAP AT 00:00 UTC, AND ONLY ONE FILLS ITSELF.** Of the 2,500
  securities swept on the 09-24 night, **1,060 US** ones stop at Monday 09-21. Compared with Yahoo's
  own chart that evening: the 09-23 close was NaN at fetch time (the 09-17 index behaviour, now in
  most US securities) and is populated now. The lane stored the vendor's row, stage 2 refused the
  NaN, and the next extension re-asks the newest stored day INCLUSIVELY, so that gap fills itself.
  **09-22, however, is `null` in Yahoo itself** for KO, CZR, EMBC and PRAA, while MSFT, SPY and JPM
  have it, still two days later. An extension re-asks only from its cohort's OLDEST watermark, so a
  day Yahoo fills after we have passed it gets re-read only by accident of cohort membership, never
  by rule. Japan's 120 securities stopping at 09-18 are correct: 09-21..23 were its holidays.
- **A REPAIR THAT RE-READS STORED RAW COSTS NOTHING, AND IS HOW A DEFECT IN STAGE 2 IS UNDONE.**
  After #77 rolled, one backfill of `security_symbology` over all 6,984 partitions (35 runs, ~22
  minutes, no provider call) re-derived every probe from the rung files already on disk:
  `symbol/hit` 0 -> 830, misses on securities holding a symbol 759 -> 3, the 400 partitions of the
  two failed runs adopted, `collapsed 0`. The 3 left are the three false misses from 09-22's first
  runs: their symbol rungs were skipped, so no re-read can produce a new observation over them, and
  #77's `STALE_MISSES` ignores them. This is the payoff of keeping raw whole: the wrong rows were
  corrected without asking OpenFIGI a single question again.
- **A POSITION DERIVED FROM `day mod N` IS NOT A ROUND-ROBIN ONCE N CAN CHANGE.** `nightly_prices`
  starts its slice at `(day × 2500) % len(keys)`, and its docstring promised one slice a night. On
  09-25 ONE new security took N from 12,267 to 12,268, and the whole night landed on [2300, 4800):
  1,071 securities from 09-23's slice and 1,429 from 09-24's, **none of the 7,268 still waiting**.
  The formula reproduces both overlaps exactly. Staleness that day: 6,056 securities 8–14 days old.
  A modulus of something that grows gives an unrelated answer on every growth. So derive a
  position from something growth cannot move: fixed slots, or the last key the previous tick
  requested. Open for decision:
  `docs/deferred/2026-09-25-the-price-sweep-rotation-jumps-when-the-universe-grows.md`.
- **THE EXTENSION PATH WORKS AT SCALE, AND IT IS ~1000x CHEAPER IN BYTES.** The 09-25 night
  extended 2,465 securities from their own watermark and fetched **12,750 rows**, against ~12.3 M on
  each full-history night, for about the same number of calls (330 vs 300), with `throttled 0` and
  `unasked 0`. The counters sum to `requested`: 2,465 answered + 35 `dead`, and the 35 are exactly
  the securities with nothing stored, whose symbol the provider rejected alone.

### The nightly lanes: where the sweep resumes, who goes first (2026-09-25)

Three defects in the 00:00 UTC lanes, each measured first, fixed in muffin-ingest#78, and one
labelling defect fixed in #79 before the Yahoo rung's first run. Spec:
[docs/specs/2026-09-25-the-nightly-lanes.md](docs/specs/2026-09-25-the-nightly-lanes.md).

- **A ROTATION DERIVED FROM THE SIZE OF WHAT IT ROTATES OVER JUMPS WHENEVER THE SIZE CHANGES.**
  `nightly_prices` started at `(day * 2500) % len(keys)`. One new security (12,267 -> 12,268)
  re-mapped every slice, and the 09-25 night re-swept exactly the keys of the two nights before
  while 6,056 securities sat 8-14 days stale. **Anchor on a KEY:** dynamic partitions list in
  insertion order (`get_dynamic_partitions` orders by id), so growth appends and never moves one.
  **A schedule has no cursor, but the runs it launched are durable state it can read back.** Each
  run now carries `muffin/sweep_night` + `muffin/sweep_last`, and the next tick reads them with
  `get_runs(RunsFilter(tags={dagster/schedule_name}))`. Tonight's own runs are excluded, so a
  retried tick yields the same run keys, and a failed night still advances.
- **OVER A CONSTANT GRID THE OLD RULE AND THE NEW ONE LAND ON THE SAME KEYS, AND TWO GUARDS PASSED
  WITH THEIR RULE DELETED.** The date rule advances exactly one slice a night until the size
  changes. So "fall back to the old range end" and "ignore failed nights" were both certified by
  fixtures that could not tell them from the date rule. Growing the grid between nights, plus an
  assertion that the rules disagree, is what made them fail when mutated. This is the "make the
  candidate rules disagree" lesson, where the disagreement only exists under growth.
- **QUEUE ORDER AT A SHARED TICK IS AN ACCIDENT OF WHICH SCHEDULE TICKED FIRST.** Two ~20 s lanes
  waited 6,185 s (09-23) and 6,069 s (09-24) behind 100 price runs, and on 09-25 neither waited.
  `dagster/priority` in a job's `run_tags` is merged into every run the scheduler creates, and the
  coordinator sorts by it before checking pools. **A `scheduleDryRun` does NOT show it**: the dry
  run returns the RunRequest's tags only. Verify a job-level tag by importing the deployed
  definitions in the code-location container.
- **VERIFY A SCHEDULE'S NEXT TICK AGAINST THE DEPLOYED CODE BEFORE IT FIRES.** Two read-only
  checks, both done for #78:
  - *Before the PR:* exec the new module's source in the webserver container and call it with
    `build_schedule_context(instance=DagsterInstance.get(), scheduled_execution_time=…)` against
    production's real run storage.
  - *After the roll:* the GraphQL `scheduleDryRun(selectorData, timestamp)` mutation. It launches
    nothing and returns the run requests the deployed code would emit.
- **YAHOO'S DAILY BARS HAVE A GAP THAT FILLS ITSELF AND ONE THAT DOES NOT, AND A WIDER WINDOW COSTS
  BYTES, NOT REQUESTS.** The NaN close at 00:00 UTC was healed by re-reading the newest stored day.
  A day `null` for days afterwards was re-read only if a cohort-mate happened to be behind it.
  `REREAD = 7 days` makes it a rule. The vendor is asked once per ticker whatever the range.
  **It is not a US quirk, and the rule works.** Measured 2026-10-07:
  - 465 of the 1,654 securities in one night's slice whose market had traded came back without a
    close for that day (28%). Their companies are in 28 countries, not only the US.
  - At 07:27 UTC Yahoo had the US closes, while London, Stockholm, Mumbai and Istanbul lines still
    held the day entirely null.
  - The 09-22 holes (KO, CZR, EMBC, PRAA) now hold their bar.

  A day's bar count therefore fills over the ~5-night rotation plus one visit, and is not a
  completeness measure. The check-in that expected ~11.6k for the previous day was still using the
  retired day lane's model.
- **AN OBSERVATION MUST NAME THE PROVIDER THAT ANSWERED, AND THE KEY MADE THE WRONG LABEL
  DESTRUCTIVE.** `plan_symbols` labelled every symbol probe `openfigi`, whichever rung supplied
  the value. With `identifier_probe` keyed `(security_id, scheme, provider)`, the Yahoo rung's first
  run would have stored Yahoo's hits as OpenFIGI's and overwritten OpenFIGI's misses. Found by
  reading the code before running the rung, not after. Each rung that asked now earns its own row,
  and the flags are REQUIRED (a default is a claim about what was asked, made by whoever did not
  say).
- **THE MARKETS SEARCH WAS CHECKED IN THE BROWSER, NOT INFERRED FROM THE TABLE.** "Hollywood Bowl"
  returns `BOWL.L` as "Listed, not tracked yet", and the view folds away the Frankfurt duplicate.
  The same visit found the app still calling `market-refresh` for three resources D2 retired, a
  403 on every non-admin load (`docs/deferred/2026-09-25-the-app-still-refreshes-retired-resources.md`).

### Retiring for real, and a boot volume that grows in place (2026-09-25)

- **A DISABLED CRON ROW RETIRES A SCHEDULE, NOT A RESOURCE.** D2 disabled ten rotation rows and kept
  their handlers. The app went on asking for three of them on every Markets load (a 403 and a failed
  `refresh_run` row per non-admin visit), and an admin's call would have run the handler — `fx-rates`
  writing `market.fx_rate` beside the Dagster lane that owns it. `market-refresh` now answers **410**
  for all ten before the admin gate, naming the replacing lane, and `logic-check.ts` holds that list
  equal to the `-- RETIRES:` markers in both directions (muffin-deployment#389, muffin-ui#133).
  Retiring something means refusing it where it is served, not only where it is scheduled.
- **A write into a view that became a view is dead code that still costs a provider call.**
  `security-refresh` recomputed one symbol's returns and upserted them into `market.performance`,
  which D2 made a view. The upsert could only fail, after a full history fetch. Grep the handlers
  for writes to every relation a cutover turns into a view.
- **ANSIBLE SPLITS A FREE-FORM `shell:` BODY WITH ITS OWN ARGUMENT SPLITTER, WHICH KNOWS NOTHING
  ABOUT BASH COMMENTS.** An apostrophe in `# OCI's …` inside the script is an unbalanced quote to it,
  and `--syntax-check` fails with `failed at splitting arguments, either an unbalanced jinja2 block
  or quotes`. The repo's offline guards (bash-only syntax, inline Jinja) both passed. Run
  `ansible-playbook --syntax-check ansible/muffin_stack.yml` locally before pushing an Ansible change.
- **A `set_fact` OUTLIVES ITS PLAY, SO TEST CASES SHARING ONE PLAYBOOK CONTAMINATE EACH OTHER.** A
  fact set for a host persists into every later play against that host, at a precedence above
  `include_vars` and play `vars`. Testing #431's "keep the pinned image" task, the second case
  failed because it inherited the first case's pin, which read as a bug in the task. It can as easily
  make a case pass. Run each case as its own `ansible-playbook`.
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
- **EVERY DEPLOY ENDS WITH A FULL `pg_dump`, AND ANON READS TIME OUT WHILE IT RUNS.**
  - `Seed one backup now (async)` in `muffin_stack.yml` has no condition.
  - Measured after the 22:40 deploy: 7 of 20 guarded reads returned `57014` for ~4.5 minutes, and
    all passed once the dump ended.
  - So "a one-off timeout right after a deploy is contention" has a named cause. **Measure latency
    only after `pgrep -fc '[m]uffin-db-backup.sh'` reads 0.** The bracket stops pgrep matching its
    own ssh command line.
  - docs/deferred/2026-09-25-every-deploy-runs-a-full-backup.md

- **THE BOOT VOLUME GROWS IN PLACE, AND THE PARTITION DOES NOT FOLLOW.**
  - With `ignore_changes = [source_details[0].source_id]`, provider 8.26.0 sends `UpdateBootVolume`
    for a `boot_volume_size_in_gbs` change. Only a `source_id` change goes through `UpdateInstance`'s
    source details, which swaps the image.
  - Measured: the plan read `"47" -> "95"` with 0 to destroy, and OCI took **25 s** with no reboot.
  - The kernel needs a rescan, then `growpart` and `resize2fs`, all online. That is now the first
    pre_task in `muffin_stack.yml`.
  - Run a Terraform change to the instance as `deploy.yml --ref <branch> -f mode=plan` BEFORE merging,
    and read the instance's own line, not just the replacement list.
  - 95 GB boot + 100 GB data = 195 of the 200 GB Always Free allowance, so this was the last grow.
    Next time it is containerd's root off `/`.

### The two nights that judged four decisions, and the workspace move (2026-09-19)

Three of the 2026-09-17 decisions held and one was falsified; the refactor that shipped alongside
them is proven by a snapshot rather than by reading the diff.

- **A RATE YOU CONTROL CANNOT BUY A BUDGET THE OTHER SIDE HAS WITHDRAWN.** Pacing yfinance to 4 s a
  call (~15/min) was decided on a measurement — 601 calls unthrottled — and the 09-18 night proved
  it: **602 calls, `answered=11282 empty=739 throttled=0 unasked=0`** against 12,021 subjects. The
  very next night the provider refused at **call 138**, and the 10:42 recovery run refused at **call
  138 again**, ten hours later at the same pace. Same number twice rules out the hour, the night's
  cumulative volume and our own pacing: the allowance itself fell from ~600 calls to ~138 (~1,650
  symbols) between two consecutive days. `market.price_bar` therefore holds **2,460 rows for Friday
  2026-09-18** against 11,282 for 09-17. A second recovery was deliberately NOT launched — this file
  already records that draining faster than a provider allows drains less.
- **THE COUNTER FIX IS WHAT MADE THAT LEGIBLE, AND IT IS AN ARITHMETIC IDENTITY, NOT A REPORT.**
  Both nights' counters sum to `subjects` EXACTLY (11,282 + 739 = 12,021; 2,320 + 420 + 9,516 =
  12,256). Before muffin-ingest#40 the throttle branch forgot to count, so a night that asked 46% of
  the universe reported `unasked=0` and the partition's completeness claim was silently false.
- **AN `eager()` THAT IGNORES A PERPETUALLY-INCOMPLETE LANE FIRES; ONE THAT DOES NOT, NEVER WILL.**
  `security_return` rebuilt itself one minute after each night's `daily_prices` (`b21560a1` 09-18
  00:42, `c3b53619` 09-19 00:10, ~103k periods each) — the first automatic materialisations it has
  ever had. `price_bar_history` still has unfilled `security` partitions, which is exactly the state
  that blocked it before, so ignoring that lane is the load-bearing half of the condition.
- **A CANARY MUST NOT QUEUE BEHIND WHAT IT WATCHES.** Off the `sql` pool the heartbeat waits **3-7 s**
  across 48 hourly runs, including the midnight when `daily_prices` held the pool for 2,447 s —
  against 111 s before. The lanes themselves are still serialised (`daily_indices` ~38 s,
  `daily_prices` ~62 s behind `daily_fx`), which is the open half of that note.
- **A REFACTOR IS PROVEN BY A SNAPSHOT TAKEN BEFORE IT, NOT BY READING THE DIFF.** muffin-ingest#43
  moves the repo to a `dg` workspace (`libs/muffin-ingest-lib` with no Dagster, `projects/muffin-ingest`
  with `defs/<family>/` by stage) and bumps Dagster 1.12.22 -> 1.13.22 in the same change. The gate is
  a test committed FIRST that fingerprints every name Dagster keys state on plus the settings under
  them, mutation-proven against ten identity changes; it passes untouched after the move, and the same
  fingerprint was measured identical on both Dagster versions before anything moved. Names are state:
  a rename orphans materialization history, instigator state and cursors, and nothing fails.
- **FOUR THINGS ABOUT `dg`/uv WORTH NOT RE-DERIVING.** `dg`'s `[cli.telemetry]` is read from the
  USER config (`~/.config/dg.toml`), never from the repo's `dg.toml`, so the only switch covering
  both Dagster and `dg` is `telemetry: enabled: false` in the `dagster.yaml` that `DAGSTER_HOME`
  points at. `load_from_defs_folder` finds the project by walking up to a `pyproject.toml` carrying
  `[tool.dg.project]`, which is why the image installs the project rather than copying the package
  beside its dependencies. An installed library needs a **`py.typed`** marker or every consumer's
  mypy reports `missing library stubs` for code it used to check happily as a source tree. And the
  `code_location_name` mismatch warning `dagster definitions validate` prints ~20 times does NOT
  appear under `dagster api grpc`, which is how production loads — measured, 2.0 s to serving.
- **THE IMAGE JOB WAS `main`-ONLY, SO THE DOCKERFILE WAS FIRST EXERCISED AFTER THE MERGE THAT COULD
  BREAK IT.** Same shape as muffin-ui's native path that no PR check ever ran. It now builds on every
  PR (loading into the runner's daemon, pushing only from `main`) and runs its three in-image checks
  there: entrypoints, hub namespaces, and `definitions validate` as uid 10001. The whole arm64 build
  is ~30 s with uv, so the gate is nearly free.
- **DAGSTER HAS NO PER-ITEM PRIMITIVE, AND THAT IS A MEASUREMENT RATHER THAN A PREFERENCE.** Asked
  for the most Dagster-native way to resume a partially-collected partition, the honest answer from
  1.13.22 is that PARTITIONS are the only per-item state it offers, and a date x subject grid is
  12,350 x 365 a year against a documented **100,000** per asset — which is why the ledger exists,
  and is the one place this repo is deliberately not Dagster-native. **The ceiling is 100,000, not
  the ~25,000 this file and the muffin-ingest README both claimed**, and the difference decides a
  real design: one subject grid of 12,016 securities is well inside it and already runs in
  production. What IS native and was not being used:
  `AutomationCondition.any_checks_match(AutomationCondition.check_failed())`
  (`automation_condition.py:467`, `:623`) re-requests PRECISELY the partition whose asset check
  failed, so the completeness check already written becomes the retry trigger with no sensor and no
  cursor of ours; and `ingest.complete` already takes a per-subject watermark that the price lane
  passes as `null`. **The blocker is the I/O manager, not the orchestrator**: `ParquetIOManager`
  REPLACES a partition's file by design, so a run that asks only the remainder overwrites what the
  first run stored. Resumability at stage 1 is a question about file layout, not about scheduling.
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
- **A PARTITION IS THE UNIT THE PROVIDER IS ASKED ABOUT — finer multiplies calls, coarser lies.**
  finviz serves every sector group in ONE request, so partitioning by group would multiply calls by
  77 for identical data; a day partition over a per-ticker provider stands for 12,021 independent
  requests, so it is all-or-nothing and a refusal mid-way materialises a completeness claim that is
  false. `raw_figi_ticker` is the shape that is already right: per-security partitions,
  `multi_run(200)`, 10 jobs per OpenFIGI request — 200 partitions for 20 requests. Decided
  2026-09-19: `docs/specs/2026-09-19-partitioning-to-the-provider-grain.md`.
- **DAGSTER HAS NO MERGE PRIMITIVE, AND SELF-DEPENDENCY CANNOT SUBSTITUTE FOR ONE.**
  `TimeWindowPartitionMapping(start_offset=-1)` is the documented self-dependency idiom and is
  **time-window only**, so once the partition is the ticker there is no "previous" partition, only
  the same one re-materialised. Extending therefore means a watermark plus an append, and the place
  for it is the I/O MANAGER — one implementation instead of the rule at every call site, which this
  codebase has watched rot four separate times.
- **PRUNING DAGSTER'S EVENT LOG DELETES THE PARTITION GRID, TO RECLAIM ~365 MB A YEAR.**
  `get_materialized_partitions` runs `select partition, max(id) … group by partition` against
  `event_logs` itself, so deleting events deletes status. Measured 2026-09-19: steady state is
  **~1 MB/day** (231–1,036 rows/day over 09-13..09-19; the 69 MB and 59 MB days were the one-off
  history backfill), the whole table is 192 MB of which materializations are 40 MB, and Dagster
  ships a partial index `(asset_key, dagster_event_type, partition, id)` that serves the grid query
  whatever the row count — so size is a DISK question, never a latency one. `prune_dagster_storage`
  is being retired. Its own docstring justified itself with "a database that shares a 1.5 GB-limited
  container": that limit is the container's **RAM**, and the data sits on `/mnt/data` with 51 GB
  free. Per-subject partitioning takes growth to ~11 GB/year; revisit past ~20 GB, and prefer "keep
  the newest materialization per (asset, partition)" over a flat age cut, because status needs
  exactly one row per partition and that rule is flat forever.
- **SEC PUBLISHES A DAILY INDEX, SO "REFRESH WHEN A NEW REPORT LANDS" COSTS ONE REQUEST A DAY.**
  `Archives/edgar/daily-index/<yyyy>/QTR<n>/form.<yyyymmdd>.idx` measured **780 KB in 0.35 s** with
  form type, company, CIK and path per filing — 172 accounts forms on 09-18. One
  `@observable_source_asset` over it covers ~3,516 issuers; polling each issuer's submissions would
  be 3,516 requests to save a fetch. **Observe at the grain the provider PUBLISHES, not per
  subject** — an observation that costs more than the work it gates is not an optimisation.
- **The 1.13 workspace rolled 2026-09-19 13:42 UTC with nothing keyed on a name moving**: partition
  counts identical either side (`raw_price_bars` 18, `price_bar` 18, both history lanes 12,016) and
  the `instigators` table byte-identical. Recording those BEFORE the roll is what makes the second
  reading evidence rather than a shrug.

### The remainder of Phase 3, first night: a lane that had never run (2026-09-26)

Spec: [docs/specs/2026-09-26-finishing-the-universe-family.md](docs/specs/2026-09-26-finishing-the-universe-family.md).
Stages 0a/0b shipped and were verified live the same evening; the rest of this section is what the
parity gate for retiring the edge `fund-holdings` found.

- **A LANE CAN BE DEPLOYED, PASS EVERY TEST, AND NEVER HAVE RUN — CHECK ITS MATERIALISATIONS BEFORE
  RETIRING WHAT IT REPLACES.** `raw_nport_filing`, `discovered_security` and `fund_holding` had
  **zero** materialisations in production. `new_nport_filings` only ADDS partitions, two of the
  three assets carried no automation condition, and the 78 filings were never backfilled, so every
  fund-holdings table had come from the edge resource all along. Retiring it first (#395, green
  and ready) would have stopped fund ingestion with nothing reporting it. The lane now runs itself
  (muffin-ingest#84: `on_missing()` fetch, eager resolve), and its first full run matched the
  edge exactly for 70 funds and got AHEAD of it for 4 (EMB, ICLN, IEUR, TIP: 10,103 rows the edge
  had never ingested).
- **A NEVER-RUN LANE'S FIRST REAL RUN SURFACES ITS DEFECTS ONE AT A TIME, AND EVERY ONE WAS INVISIBLE
  TO THE FAKES.** Four runs for one filing, each failing one step further:
  - **`provider_base` named a location that proxies to ANOTHER HOST.** `primary_doc` asked http-cache's
    `sec-data` (data.sec.gov) for an EDGAR archive (www.sec.gov): right without the cache, SEC 404
    through it. `settings.CACHE_LOCATIONS` now maps each location to its `$up` host and refuses a
    mismatch on every call (muffin-ingest#85), with a structural test over every call site.
  - **A SECOND UNIQUE KEY, AGAIN.** Issuers were upserted on `issuer_id` with an id derived from the
    LEI, while the edge had minted RANDOM ids for all 9,022; a held LEI got a second row and failed
    `issuer_lei_key`. Held LEIs now resolve to their existing ids (#86). The docstring claimed the
    upsert converged "on `lei`" — it never did.
  - **psycopg returns a `uuid` column as `uuid.UUID`**, the lane mints `str`, and only a READ id
    reached `json.dumps` (AGG's bonds were all known): `Object of type UUID is not JSON
    serializable`. Ids are read `::text`, and the fake now returns `uuid.UUID` where Postgres would
    (#87). A fake that returns friendlier types than the driver is a fake that hides this class.
- **PARITY FOUND A DIFFERENCE THAT WAS NOT ONE, AND THE BACKUP IS WHAT SETTLED IT.** The debt-term
  checksum changed after the lane rewrote AGG's 13,266 terms. The edge's values were gone from the
  table, but the 03:00 dump holds them: streamed from object storage, only the `market.security`
  COPY block extracted (`aws s3 cp … - | zcat | awk '/^COPY market\.security \(/{p=1} p{print}
  p&&/^\\\.$/{exit}'`), loaded into a TEMP table in the same psql session. Zero differences in all
  five fields; 2,120 zero-coupon rates differ only as text (`0` vs `0.0`). **Compare values with
  `is distinct from`, not text checksums, before calling a parity failure.**
- **A CHILD ASSET ON A DIFFERENT AUTOMATION SENSOR FROM ITS PARENTS IS REQUESTED IN FRAGMENTS.**
  `eager()` schedules a child in its parents' tick through `will_be_requested()`, which sees only
  the SAME sensor's requests; and `in_progress()` covers a partition only "until the run has
  executed it" (Dagster's own docstring). `security_symbology` sat on the default sensor while its
  rungs sat on `symbology_rungs`, so it saw their partitions finish one event at a time and each
  30-second tick requested a scattered subset: ~420 queued runs of 1-8 partitions for 5,512
  subjects (about a minute each on the `sql` pool), cancelled by hand and replaced by one
  28-run backfill. Same shape on 2026-09-24 (145 runs, 107 tiny). One sensor for the ladder
  (#83). **When assets form one lane, put them on one automation sensor.**
- **A DEPLOY ROLLS THE INGEST IMAGE.** The stack reads `muffin-ingest:latest`; the deploy pre-pulls it
  and `docker stack deploy` resolves the new digest. So muffin-ingest#82, merged while #394 was
  deploying, went live at 21:40 through the deploy — without `roll-ingest`'s handling of in-flight
  runs, and before the planned tiny-subset check. Until
  [the deferred note](docs/deferred/2026-09-26-a-deploy-rolls-the-ingest-image.md) is resolved:
  **merge an ingest PR only when about to roll it.**
  **Decided 2026-10-11 (Phase 4 decision 19), built in muffin-deployment#431:** the roll pins each
  service to `muffin-ingest:latest@sha256:<what it pulled>`, the string `docker stack deploy` writes,
  and the deploy renders whatever pinned image the running spec holds. The running spec is the
  record, so there is no variable to keep in step. The roll half went live 2026-10-11 09:56 UTC; the
  rule above holds until two deploys are seen to leave the Dagster tasks alone.
  **Done 2026-11-01, and the rule above is retired.** The deploy of muffin-deployment#483 ran after
  muffin-ingest#157's image became `:latest` and left all three services on the digest the last
  roll pinned. Only `roll-ingest` moves the ingest image, and only the roll kills runs.
- **A migration touching `cron.job` must guard on `to_regclass('cron.job')`**, not with
  `exception when others`: the migration tests run on plain Postgres with no pg_cron, where even
  PLANNING a query that names it fails, and a swallow-everything handler would also hide a real
  failure on the node.
- **Cancel queued runs with `instance.run_coordinator.cancel_run(run_id)`; reprioritise with
  `instance.add_run_tags(run_id, {"dagster/priority": …})`.** Both work on QUEUED runs from inside
  the webserver container, and both were needed to keep the 00:00 lanes ahead of a large backfill.

### Three statements past the 8-second ceiling, and an alert that could see none of them (2026-10-03)

The session that scheduled the 10-01 check sat idle until 10-03. Reading production then found three
edge statements failing at the PostgREST role's 8 s timeout, a week-old outage no alert had reported,
and a deploy that cancelled a 303-run backfill.

- **A TABLE THAT GROWS PAST A CEILING FAILS A STATEMENT THAT DID NOT CHANGE, AND THREE DID AT ONCE.**
  - `pending_statements` failed almost every `security-statements` run from 09-24. It counted all
    192,951 statement rows (354 MB) to learn two booleans per security, one aggregate run 12,055
    times. EXISTS plus a partial index returns the same 55 rows in 122 ms (muffin-deployment#398).
    **Ask a backlog question with EXISTS, never with a per-row aggregate over a growing table.**
  - `derive_segment_classification` has failed every daily `derive-classifications` run since
    09-27. That fix is Stage 5: from Dagster it runs as `ingest_rw`, with a 120 s timeout.
  - `derive_ttm` fails only at night (7 of 8 runs between 00:24 and 04:24 UTC), while the price
    sweep loads the database.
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
- **A NEWLY DEPLOYED `eager()` ASSET DOES NOT FIRE BY ITSELF.** Its first evaluation counts as
  handled, so `newly_missing` cancels (`security_listing`, evaluations 86963 and 86965 in Dagster
  1.13.22). Materialise it once by hand after the roll.
- **A LAUNCH WITH `assetCheckSelection: []` RUNS NO CHECKS.** An empty selection means none, not
  all. `security_listing` materialised and `listing_covers_legacy` never ran until it was named.
  `dagster_gql.py materialize --checks asset:check,…`.
- **THE FIRST DEPLOY AFTER A ROLL RESTARTS DAGSTER, AND A CODE-LOCATION RESTART FAILS A RUNNING
  BACKFILL, NOT JUST ITS IN-FLIGHT RUN.**
  - The roll leaves the bare `muffin-ingest:latest` in the task spec. `docker stack deploy` pins
    the digest, and that one-field difference replaces the tasks even with an unchanged image.
    The 09:40 deploy after the 09:14 roll did it; the 09:56 deploy after that replaced nothing.
  - During the restart the daemon iterated Yahoo slice 3's backfill and could not find
    `raw_yahoo_symbol`. It raised `DagsterAssetBackfillDataLoadError`, a framework error and so
    not retried, and the backfill was failed: 33 succeeded, 1 killed, **303 cancelled**.
  - `DAGSTER_BACKFILL_RETRY_DEFINITION_CHANGED_ERROR` on the daemon pauses a backfill while its
    location is unloadable (muffin-deployment#401). Land queued deploys before a roll, not after
    ([the note](docs/deferred/2026-09-26-a-deploy-rolls-the-ingest-image.md)).
- **READ A RESTART OFF THE TASKS. THREE OTHER READINGS SAID THE 09:56 DEPLOY HAD RESTARTED DAGSTER,
  AND NONE WAS EVIDENCE.**
  - A service's `UpdatedAt` moves on every stack deploy.
  - A service's `PreviousSpec`-against-`Spec` diff shows `UpdateConfig`, `RollbackConfig`,
    `StopGracePeriod` and `DNSConfig` changing on every service, supabase-db included. The daemon
    fills defaults into `Spec` only.
  - `gh run watch` prints the job's whole step list, future steps included, so its tail is not
    progress.
  - `docker service ps` plus `docker inspect <task> --format '{{json .Spec}}'`, and the container's
    `State.StartedAt`, are the evidence.
- **RELAUNCH A FAILED BACKFILL FROM DAGSTER'S OWN PARTITION STATUS.** Read
  `instance.get_materialized_partitions(AssetKey(...))` in the webserver container and launch the
  difference (321 of 354 for slice 3). Re-deriving the population would re-ask the 33 that had
  already answered.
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
- **A −100% RETURN CAN BE REAL.** The data-correctness alert fired on correct data. Its only offender
  was FFAI's 5-year return:
  - a split-adjusted close of 13,593,600.00 on 2021-09-30 against 1.21 on 2026-09-30;
  - that is a genuine −99.99999%, which `security_return` stores to four decimals as −100.

  `returns_at_minus_100` was written to catch "a zero close became a total loss", and
  `price_bar_close_positive` now makes that impossible. It is a gauge in both lists that name
  gauges, and `check_defect_gauges_agree.py` fails CI when they differ (muffin-deployment#406). They
  have drifted before: `contradicted_negative_cache` on 2026-09-05.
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

### The venue directory, one question per partition (2026-10-04)

Decided and built 2026-10-04:
[docs/specs/2026-10-04-the-venue-directory-asks-by-query.md](docs/specs/2026-10-04-the-venue-directory-asks-by-query.md),
muffin-deployment#412, muffin-ingest#92.

- **OPENFIGI'S `start` PAGES WITHIN A CEILING, NOT PAST IT.** `/v3/filter` documents "Max Results:
  15,000 · Max Results Per Page: 100 · Max Amount of Pages: 150", keyed or not, ordered by FIGI.
  The stored US walk used `start` exactly as documented and stopped at page 149, full, with no
  `next`, holding 15,000 of 20,096. Only a narrower QUESTION reaches the rest. Measured 2026-10-03:
  - `stateCode` splits the US (127 codes, largest 1,511), but new listings carry no state.
  - `micCode` cannot be combined with `exchCode`.
  - NYSE Arca (`exchCode: UP`) lists every exchange-listed US stock in 5,541 lines, each naming its
    US line in `compositeFIGI`.

  The 2026-09-27 note claimed no documented filter narrows it, without testing either filter.
- **`securityType2` IS A FILTER, SO IT HIDES WHAT IT DOES NOT NAME.** OpenFIGI types REITs,
  depositary receipts and partnerships apart from common stock, and the sweep asked for common stock
  only. None was in the directory on any of 59 venues: Prologis, American Tower, the TSMC ADR,
  Energy Transfer. The provider module's own docstring said so, and nothing acted on it. A
  question's type is now a row in `market.directory_type`.
- **A REFRESH ASKED THROUGH http-cache IS A REPLAY.** The `/openfigi/` location keeps a 200 for 90
  days keyed on the request body, and a directory re-walk sends last month's bodies: page one has no
  cursor, and each later cursor follows from it. The monthly refresh would have replayed old pages
  for three months while reporting fresh walks. Every `/v3/filter` page now sends
  `X-Muffin-Cache-Bypass`. **Before scheduling a refresh, check what the cache does with the
  question.**
- **A CHECK ON A PARTITIONED ASSET IS ONE RESULT (Dagster 1.13).** It is unpartitioned unless
  declared with a preview `partitions_def`, and even then it records a partition only for a
  single-partition step. So:
  - a check that answered for `context.partition_key` reported whichever query ran last;
  - `any_checks_match(check_failed())` cannot retry one partition, since its status is the whole
    grid's.

  The directory's checks answer for the grid on every evaluation. The resume is a sensor.
  `build_asset_check_context` takes no partition key, so test this inside a real partitioned
  `dg.materialize`.
- **A SUCCESSFUL RUN CLAIMS EVERY PARTITION IT COVERS.** With four provider questions a run, a
  refusal in one left the rest unasked and materialized: a new query read as walked, a refresh as
  done. One question per run (`multi_run(1)`), and a run that fetched nothing FAILS.
- **`market` STILL GRANTS `ingest_rw` DML ON EVERY NEW TABLE.** Legacy 206 set the default privilege
  for both schemas, and 207 revoked it for `ingest` only ("the worker may not rewrite its own
  instructions"). A new control table the worker reads needs an explicit revoke, which
  `the-directory-asks-each-question-once.sql` asserts. **No longer true since 2026-12-19:** `market`
  grants `ingest_rw` no write by default, and the tables a lane writes are listed in
  `market.worker_writes()` (§ "Taiwan's first rows…", below).
- **WHEN DOCKER DESKTOP IS WEDGED, TWO SUBSTITUTES WORK.** On 2026-10-04 its backend ran and its API
  answered nothing, so the local harness could not start Postgres. Instead:
  - drive the lane in-process against the real provider with the database reads faked;
  - prove SQL guards on the node with a throwaway `postgres:17-alpine`, removed afterwards.

  Restarting Docker Desktop is the user's call.

**D4, the same day: a line the directory stops returning is marked** (muffin-deployment#413,
muffin-ingest#93; spec "As built — D4"). What building and rolling it found:

- **A MARK MAY BE CLEARED ONLY BY A NEWER SIGHTING.** Stage 2 stamps `last_seen_at` from each page's
  fetch time. If it also cleared `absent_since`, re-filing an older walk (a range re-run, a parser
  fix, an alias walked before the venue's own) would offer a delisted line again until the next
  mark. The trigger keeps the newest sighting and clears the mark only when the sighting moves
  forward. Stage 2 never writes the mark.
- **JUDGE ONLY WHAT STAGE 2 HAS FILED.** For the hour after a monthly refresh, every walk is finished
  in raw and unfiled, so its lines still carry last month's sighting. `venue_listing_absence` passes
  such a walk as unfinished. "Filed" is read from the event log: the stage-2 materialization's
  storage id must exceed the raw one's, which needs no clock.
- **THE WRITER'S LAST-WINS DEDUPE CHOSE BETWEEN TWO SIGHTINGS.** `US.common` and `US.arca` both
  return a US line. When the older copy sorted last, the capped walk looked as if it had not seen a
  line it returned. Stage 2 keeps the newer copy. The test runs both fetch orders, because one of
  them always passes a last-row rule.
- **A SENSOR WHOSE INTERVAL SHORTENS FIRES THE MOMENT IT ROLLS.** `new_exchange_sweeps` last ticked
  09-28 on a 7-day interval. On the new 1-day interval it fired at 09:47:09, 15 s before the daemon's
  first evaluation of the new `on_missing()` condition. All 237 keys counted as handled, and the
  first pass went out as a backfill. When a rollout depends on evaluation order, check the sensor's
  last tick against its new interval first.
- **A STACKED PR IS CLOSED, NOT RETARGETED, WHEN ITS PARENT MERGES WITH `--delete-branch`.** #92's
  merge closed #93. Reopening needed the base branch restored and the head it closed with: after a
  force-push while closed, `gh pr reopen` answers "Could not open the pull request". Retarget the
  child to `main` first (now in the `muffin-deploy` skill).
- **CHECK A MARK AGAINST THE PROVIDER, NOT AGAINST YOUR EXPECTATION.** The first pass marked 292
  lines where ~1,464 were expected. The expectation was wrong: it compared the OLD table with the
  09-21 walk, so those lines were never in `venue_listing`. The marks were right. ARC Resources'
  Toronto line and Schroders' London line, both marked, come back from `/v3/filter` only with
  `includeUnlistedEquities: true`, so the provider itself calls them unlisted. That flag is the
  one-request check of any absence mark.
- **AN ALIAS CAN BE STALE, AND THEN WALK ORDER DECIDES THE ANSWER.** NYSE Arca still carries lines
  for companies gone since 2022 (Kirkland Lake, Whiting, Tufin): 30 of the 4,114 composites inside
  `US.common`'s window. They were marked only because `US.arca` walked first. In the other order,
  their sighting is newer than `US.common`'s start, so nothing is marked and existing marks clear.
  Past the cap, about 10 stay listed for ever.
  [Deferred note](docs/deferred/2026-10-04-a-stale-arca-line-keeps-a-us-line-listed.md).
- **The first two runs of a fresh backfill overlapped on a one-slot pool** (17 s, `openfigi_filter`).
  Every later run waited, and the daemon logged them as blocked by the pool. The cause is unconfirmed:
  the pool already existed with limit 1, and the slot buffer is 0. It was harmless here, since the
  provider's ~20-request bucket absorbs it. Do not rely on a pool to stop the first runs of a
  backfill against a provider with no burst headroom.

**The ledger leaves (Stage 3a, 2026-10-04)** (muffin-deployment#416, muffin-ingest#95):

- **A CHECK NO TEST RUNS CAN LOSE ITS CONSTANTS WITH EVERY TEST GREEN.** Deleting the day lane's
  check took `STALE_AFTER_DAYS`, `STALE_FRACTION` and two queries with it. The surviving staleness
  check used all four, so its first production evaluation would have been a `NameError`. mypy and
  ruff caught it here, and only because the module was type-checked. A check gets a test that calls
  it.
- **A SCHEDULE CONTEXT LEFT OPEN OVER A CLOSED INSTANCE BREAKS ANOTHER TEST FILE.**
  `build_schedule_context(instance=…)` inside `with instance_for_test()`, not itself used as a
  context manager, left a global definitions-state storage bound to the closed instance. The next
  file's fresh `Definitions` load failed with "Attempted to resolve undefined DagsterInstance
  weakref", in a test that did nothing wrong. Use `with dg.build_schedule_context() as context:`.
- **A RETIRED MECHANISM'S SIDE EFFECTS ARE PART OF WHAT IT DID.** The ledger's `retract_sql`
  deleted a dead symbol's returns, and `security_return` only rewrote securities it produced rows
  for. Without the ledger, stale returns would have stood for 30 days. List what a retired
  mechanism wrote, not only what it read.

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
- **A WARM RE-RUN IS NOT A MEASUREMENT OF WHAT FAILED; `pg_stat_statements` IS.** The one-period
  check's query ran in 0.6 s from psql, yet failed through PostgREST. `pg_stat_statements` held
  PostgREST's own statement at **6,372 ms**: a cold cache, probing ~49,000 rows to return 1,000. It
  does not record cancelled statements, so its max is a floor. Now a rotating sixteenth of
  securities, 1.25 s cold.
- **PRINT POSTGREST'S ERROR BODY.** Both checks raised a bare `HTTP Error 500` for days. The body
  names the SQLSTATE in one line (`57014`), and a traceback drops it.

**Run monitoring (Stage 3c, live 2026-10-04 18:51):** `run_monitoring` in `dagster.yaml`, a
six-hour default, and `dagster/max_runtime` on every scheduled job (300 s short, 1,800 s prices).
A limit is checked at the monitoring daemon's next poll, so the gate run with a 30 s limit was
cancelled after 104 s. A terminated run reads FAILURE with "Exceeded maximum runtime of N seconds".

**One history held two listings, and one exchange code held two markets** (2026-10-04,
muffin-ingest#99 and #100):

- **AN EXTENSION THAT READS ONLY THE NEWEST DATE APPENDS WHATEVER IT IS NOW ASKED FOR.** The price
  lane asks with `coalesce(provider symbol, ticker)`, so a security moves from its OTC ticker line
  to its home line the moment symbology adopts one. 69 history partitions held years of `GELYF` in
  dollars followed by days of `0175.HK`. A watermark is meaningful only for the question that set
  it: a partition holding a row asked with another symbol now reloads (#99).
- **AND STAGE 2 ONLY UPSERTED, SO A REPLACED RAW FILE'S OLD ROWS LIVED ON IN THE TABLE.** 95
  securities held 5,097 bars on dates their raw history lacks: Hong Kong home lines carrying OTC
  dollar bars on HK holidays, and Lancashire falling 99% every Easter Monday. Within its range, raw
  is now the answer and the table mirrors it. The 37,123 bars before a raw history's first date stay
  (AREN's run continuously into its raw history), pending
  [a note](docs/deferred/2026-10-04-bars-before-a-raw-history-are-kept-unjudged.md).
- **A PROBE IN THE CODE-LOCATION CONTAINER SHARES ITS MEMORY LIMIT WITH EVERY RUN.** Loading ~50M
  dates there to measure the above was OOM-killed at 2.3 GB of anon-rss. The kernel picked the
  probe; it could as well have picked a run. Batch, watch RSS, or use a throwaway container.
- **WHEN LOCAL DOCKER IS WEDGED, THE PRODUCTION IMAGE CAN BE THE CLIENT.** A throwaway Postgres on
  the node, plus `docker run --network container:<pg>` of the muffin-ingest image, executes the
  branch's module source through production's psycopg. That exercises the real array binding no
  fake reaches (13 SQL mutations of #100 caught this way). The recipe is in
  `dagster-pipeline-local-test`.
- **A DEAD SYMBOL IS USUALLY A VENUE OR A SPELLING, NOT A COMPANY.** 262 equities held a symbol the
  price lane rejected alone; 249 had been set by the retired edge resources. Venues outside keyless
  yfinance account for 82 (`.PS` 42, `.AE` 35, `.VN` 5), and those deaths are honest. 101 were
  `.TW`.
- **OPENFIGI FILES TWO TAIWANESE MARKETS UNDER ONE CODE, AND ITS ANSWER SAYS WHICH IN A LABEL WE
  STRIP.** TPEx (Yahoo `.TWO`) and TWSE (`.TW`) are both `TT`. The mapping answer's `exchCode` reads
  `TT (Taipei Stock Exchange)` for TPEx, and `pick_local_symbol` drops the label by design. Read off
  the stored raw answers: **100 of the 101 dead `.TW` symbols are TPEx**, and so are 3 not yet
  judged. Eighth instance of "the answer is already in a response you fetch". Re-deriving costs no
  request once the model knows the label; the model change is a decision
  ([note](docs/deferred/2026-10-04-taiwan-s-tpex-lines-are-filed-under-tt.md)).
- **COUNT WHERE A BROKEN VALUE CAME FROM BEFORE DESIGNING ITS REPAIR.** The planned 3b would have
  re-asked OpenFIGI about all 262, and OpenFIGI would have handed back the same 101 `.TW` symbols:
  mechanism with no yield. Splitting the dead set by origin and suffix found that first. The
  mechanism still shipped, as the prerequisite every repair needs.
- **NOTHING READS THE CURRENCY OF THE LINE WE PRICE, SO THE RATIO VIEW SERVES 1,000× P/Es.** Found
  2026-10-05 while verifying #99. `security_ratio_series` takes `quote_currency` from
  `security.currency_code`, which holds either the currency of the line a US fund holds (N-PORT) or
  the metrics response's REPORTING currency. Neither is the currency of the line priced. Measured
  against Yahoo's `meta.currency`:
  - ALG.KW serves a P/E of 12,305: fils read as dinars.
  - Azrieli serves 2,547: agorot read as shekels.
  - Lenovo serves 222.6: HKD read as USD, 7.85× too high.
  - Constellation serves 82.17: CAD read as USD, 1.42× too high.

  `price_bar.currency_code` is the same guess, in a column nothing reads (checked in `pg_depend` and
  every function body). #99 makes it worse before it gets better: 58 of the 95 histories it will
  reload move from a USD OTC line to a local one, under an unchanged USD label. A decision:
  [note](docs/deferred/2026-10-05-a-price-bar-s-currency-is-not-its-quote-currency.md).
- **YAHOO SEPARATES PENCE FROM POUNDS BY THE CASE OF ONE LETTER.** Pence is `GBp` and cents `ZAc`.
  Uppercasing gives `ZAC`, this schema's code for cents, so that comes out right. It also gives
  `GBP`, the pound, so a London series is read 100× too high. A comparison script written with
  `.upper()` reports that error as a match. Map Yahoo's codes explicitly, never by case-folding.
- **3b'S FIRST LIVE RUN REPAIRED ONE SYMBOL, AND IT WAS THE SAME DEAD LINE RE-SPELT.** The
  ladder compares a dead symbol literally, and OpenFIGI's ticker is Bloomberg's spelling, so
  `BDMS-F.BK` (an edge spelling) became `BDMS/F.BK`. That is the same Thai foreign-board line, and
  Yahoo returns 404 for both. A stage-2 replay over the stored answers for the other 261 predicted no
  real repair. **A repair mechanism is proven by its yield, not by its tests.** The yield is in the
  answers: TPEx, Yahoo's own spellings (`ANDINA-B.SN`, `EU.V`, `DRUG.CN` answer), primary markets
  abroad (Garmin, Coca-Cola HBC). Replaying stage 2 is free, because raw keeps the answers; do it
  before predicting what a change will repair
  ([note](docs/deferred/2026-10-05-what-the-dead-symbol-repair-cannot-reach.md)).
- **DAGSTER BATCHES ONLY CONTIGUOUS PARTITION KEYS, SO A SCATTERED RE-ASK IS ONE RUN PER
  SUBJECT.** #100's first 03:00 tick re-asked 255 dead symbols as **254 runs**, not the ~3 predicted
  from `multi_run(200)`. Each held the `sql` pool ~23 s, from 03:02 to 05:14. Both backfill policies
  split a requested set into contiguous key ranges and give each range at least one run
  (`get_partition_key_ranges` in `_build_run_requests_with_backfill_policy`; `single_run` too), and
  dynamic keys sit in insertion order. So a batch size says nothing about a scattered set. The 30-day
  stale-miss re-ask makes this a problem: the first drain recorded its misses on one day, so **5,332
  come due at the 2026-10-27 03:00 tick**, about 46 hours of runs. (The note first said 10-26; the
  misses were recorded at ~22:00 on 09-26, so the 10-26 tick is a few hours short of 30 days.)
  **A bulk event creates a synchronised wave one TTL later.** Since muffin-ingest#102 (rolled
  2026-10-06 21:12 UTC) a stale miss is due only on its own day of a 30-day cycle: measured on
  production's 6,104 open misses, at most **224 a day**. `conditions.py` had claimed the custom
  condition avoids one-run-per-subject because `multi_run(200)` re-batches its subset. It never did.
  ([note](docs/deferred/2026-10-06-a-scattered-re-ask-is-one-run-per-subject.md))
- **AN UPSERT WITHOUT A `where … is distinct from` REWRITES EVERY ROW IT IS GIVEN.** Stage 2 of the
  price lane publishes each partition from its whole raw file, which is right, and `writers.upsert`
  updates unconditionally, which made that a rewrite. The 10-06 night upserted **11.6 M bars for ~170
  k changes** (1,558 s of a 5,060 s night). `price_bar` had taken **202.6 M updates, 8.0 M HOT,
  against 59.5 M inserts** in 26 days: each row rewritten ~3.4 times to the same values, with the
  dead tuples and WAL that follow. No count reported it, because `written` counts rows sent, not
  rows changed ([note](docs/deferred/2026-10-06-every-night-rewrites-millions-of-unchanged-bars.md)).
  Since muffin-ingest#101 (rolled 2026-10-06 21:12 UTC) every `do update` carries
  `where (stored_row.…) is distinct from (excluded.…)`, and the I/O manager reports `changed`
  beside `rows`. **First night, 10-07:** `changed` 98,226 of 11.1 M rows sent, exactly the night's
  inserts plus updates (49,627 + 48,599), and no autovacuum on `price_bar` since. **The step time
  fell only 13%** (1,558 -> 1,352 s): the guard removes the write, not the reading, so stage 2
  still reads, normalises and sends every row.

### A database rebuilt from the repo (Stage 6, 2026-10-06)

muffin-deployment#422. Until then a node rebuild would have come back with a schema and nothing
else. Spec: [docs/specs/2026-09-26-finishing-the-universe-family.md](docs/specs/2026-09-26-finishing-the-universe-family.md).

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
- **UNDER `pipefail`, A `grep` THAT MATCHES NOTHING ENDS THE STEP SILENTLY.** The privilege check's
  first run stopped with exit 1 before its diff could report, because the old baseline had no GRANT
  at all. A side with nothing in it is a difference to report: `{ grep … || true; }`.
- **Two builds of the same migrations differ in exactly eleven columns.** They hold the clock
  (`now()`, `current_date`) or a random id. This was measured by diffing the dumps of two CI builds
  eight days apart, and `compare_databases.py` excludes exactly those. The legacy set is frozen, so
  the list cannot grow.
- **`supabase db push` CONFIRMS ITS OWN PROMPT WITHOUT A TTY**, which is what the deploy relies on.
  The CLI also re-asserts nothing about an applied file's contents, so regenerating the applied
  baseline changes nothing on production.

### The price lane reads the quote currency (Phase 4 Stage 0, 2026-10-10)

muffin-ingest#104, rolled 2026-10-10. The nightly price lane asks Yahoo's chart endpoint directly
(`raw_price_chart`) and labels each bar with `meta.currency`, replacing a guessed label that was
wrong for 7 of 13 sampled listings. As built:
[the spec's §11](docs/specs/2026-10-06-the-price-lane-reads-the-quote-currency.md#11-as-built--2026-10-10).

- **`range=max` IS NOT DAILY, WHATEVER `interval` SAYS.** Measured from the node: `interval=1d`
  with `range=max` returned AAPL at `dataGranularity: 3mo` (169 points since 1984), VOD.L at `3mo`
  and AMRM.TA at `1wk`. `period1=0` returned AAPL's 11,549 daily bars. Yahoo downsamples silently,
  and a quarterly close stored as a daily bar is wrong on every day but one. Ask a history by dates,
  and refuse a body whose `dataGranularity` is not the one asked for.
- **AN ACCIDENT CAN BE LOAD-BEARING.** The openbb histories were split-adjusted although an
  extension re-reads only a week. Each batch shared one window, so any security with an old
  watermark dragged its whole batch's re-read back months. Asking per security removed the
  accident, so the rule became explicit: a split dated on or after the stored full load reloads the
  history in the same run, and a 90-day-old load reloads at the next visit. **Before replacing a
  mechanism, ask what it was doing besides its job.**
- **A CHANGE OF UNIT AND A BOUNCE LOOK THE SAME FOR ONE BAR.** Of 96 steps above 5x over two years,
  35 were near 100x. Most were undone within 1 to 6 bars: six Johannesburg lines quoted in rand for
  one session on 2025-01-10. A few stood: Tel Aviv on 2026-05-18, DIA.MC's 1,030x. The opposite step
  within 10 bars separates them. A rule labelling everything before ANY 100x step would have stripped
  whole histories for one bad session.
- **THE OPENBB LANE STORED HOLIDAY FILLER**, zero volume with the previous session's close: 6 rows
  on ALG.KW (Eid al-Adha) and 9 on AMRM.TA (Yom Kippur, the Sukkot eves). Yahoo's chart does not
  carry them, so the existing retraction removes them on each security's first chart visit.
- **WHEN A NEW CODE NEEDS A ROW, MAKE BOTH HALVES TOLERATE ITS ABSENCE, AND THE ORDER STOPS
  MATTERING.** The lane labels only codes `market.currency` holds. The FX lane derives a subunit
  only when the table holds it. Without the second rule, adding `GBX` to `fx.SUBUNITS` a deploy
  early would have failed every FX write on the foreign key. That mattered because the roll was
  possible and the deploy was not (Cloudflare token).
- **A READER SWITCH WAITS FOR ITS WRITER.** The ratio view should take the bar's label. On
  2026-10-10, though, 527 newest bars still carried the old guess, and for Tel Aviv and
  Johannesburg the guess was the wrong one. Switching the view first would have made about a
  hundred P/Es a hundred times worse. The switch waits one rotation
  ([note](docs/deferred/2026-10-10-the-ratio-view-reads-the-bar-s-label.md)).
- **A BRANCH CAN RUN READ-ONLY AGAINST PRODUCTION WHEN LOCAL DOCKER IS WEDGED.**
  - The setup: a throwaway container from the production image, in the code location's network
    namespace, with the branch's source on `PYTHONPATH`. Every insert and delete is intercepted,
    and the connection is read-only as well.
  - What it ran: the real assets over four real securities for two nights, through http-cache.
  - What it caught before anything shipped: the holiday-filler retractions, which were then checked
    and kept, and VOD.L losing its wrong `EUR` until `GBX` exists.
  - The recipe is in `dagster-pipeline-local-test`.
- **A CHECK EVALUATION IS NOT SHAPED LIKE A MATERIALIZATION in the event log**: it has `success`, not
  `passed`, and `metadata` as a dict rather than `metadata_entries`. `run_events.py` printed nothing
  for checks until it learned both.
- **THE FIRST SCHEDULED NIGHT (2026-10-11) WAS CLEAN.**
  - 100/100 runs, and the outcomes summed to `requested` in every run (2,447 answered, 1 absent,
    1 transport, 51 not askable); `throttled 0`.
  - The label check disagreed on 0 of 2,447 securities. 374 labels changed, led by CNY→HKD (147
    Hong Kong lines).
  - `changed` was 1.72 M of 11.58 M rows sent, about what relabelling 374 histories costs, which is
    consistent with the closes matching the openbb ones (not separately measured).
- **A RATE TAKEN FROM A NIGHT'S WALL CLOCK INCLUDES EVERYTHING ELSE IN THE NIGHT.** The chart lane's
  1.4 s spacing was derived as "~3,500 s on 2,500 securities". That was the night less stage 2,
  including ~15 s of start-up per run. The old stage-1 step took 1,578 s, 0.64 s per security. So
  the lane asks Yahoo at ~45% of the old rate, and the night grew from 96 to 134 minutes. Measure a
  stage from its steps' `STEP_SUCCESS.duration_ms`, never from run times
  ([note](docs/deferred/2026-10-11-the-chart-lane-asks-at-less-than-half-the-old-rate.md)).
- **A `/` IN A SYMBOL IS A SECOND PATH SEGMENT, AND http-cache UNDOES THE ENCODING.**
  - `3BBIF/F.BK` sent as it is gets an HTML 404, which states nothing about the symbol, so the lane
    counts it as `transport` and never records a miss.
  - `%2F` sent directly gets Yahoo's JSON absence. `%2F` sent through http-cache gets the HTML 404
    again, because the location's `rewrite` works on the decoded URI.
  - 18 symbols carry a `/`. Each is asked every rotation and can never be marked or repaired
    ([note](docs/deferred/2026-10-11-a-slash-in-a-symbol-is-a-second-path-segment.md)).
  - **Fixed in two halves (decision 18).** The lane encodes `/` and nothing else (muffin-ingest#106),
    so FX URLs and their cache keys do not change. The chart, quoteSummary and timeseries locations
    take the upstream path from `$request_uri`, which nginx never decodes, through a `map`
    (muffin-deployment#430). A `proxy_pass` built from variables sends that URI exactly as written,
    query string included, and appends nothing. The cache key was already `$request_uri`, so stored
    entries stay valid. Each half alone changes nothing, so their order does not matter.
- **A SHORT DAY IS OFTEN A HOLIDAY. SPLIT IT BY MARKET BEFORE CALLING IT A GAP.** 2026-10-09 held
  2,887 bars. 219 of the 221 securities in the night's slice that had none were Taiwanese (National
  Day, observed on the Friday) or Korean (Hangul Day). 10-05 to 10-07 held no Shanghai or Shenzhen
  bar at all (Golden Week).

### Phase 4 step 5: the schema, and a TTM wrong for 3,439 companies (2026-10-10)

muffin-deployment#428. Spec: [docs/specs/2026-10-10-yahoo-company-data.md](docs/specs/2026-10-10-yahoo-company-data.md), *As built*.

- **A WINDOW RULE THAT COUNTS ROWS ADMITS ONE MISSING PERIOD.** `derive_ttm` summed any four
  quarters within 370 days. Four consecutive quarters span ~273 days, so 370 also admitted Q1, Q2,
  Q3 and the NEXT Q1. SEC's XBRL resource writes Q1–Q3 only, because the 10-K carries the fourth,
  so that was most of the table:
  - 81,515 TTM revenue rows in 3,439 securities spanned 341–370 days;
  - 2,819 rows were consecutive;
  - Apple's TTM revenue at 2025-12-27 was 457.45bn, against a true 435.62bn.

  Every TTM ratio inherited it. It was found by measuring the window SPANS of stored TTM rows while
  designing something else, not by any guard. The fix:
  - derive the fiscal Q4 as the year less its three quarters (source `derived-q4`);
  - require 240–300 days;
  - retract what the rule no longer produces.

  **Bound a window by the span of consecutive periods, not by a year.**
- **Yahoo's own quarterly series already carries the fiscal Q4.** Apple 2025-09-30 = 102.466bn,
  exactly FY − Q1 − Q2 − Q3. Only the SEC path lacks it.
- **I ASKED FOR A DECISION ON A PREMISE I HAD NOT MEASURED, AND IT WAS FALSE.** I offered "a TTM
  from two halves" with "~2,190 companies gain P/E charts". It was approved, and the captured
  fixtures showed within the hour that Yahoo's quarterly series for semi-annual reporters (VOD.L,
  NESN.SW, BHP.AX) hold balance-sheet items only, with no revenue, earnings or cash flow. The
  decision had to be re-asked (a fiscal-year fallback, labelled `eps_basis`). **Measure what an
  option depends on before putting it to the user**, especially when the fixtures are already on
  disk.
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
- **A grant to run a function must also cover the functions it CALLS.** `ingest_rw` needed EXECUTE on
  `source_priority`, which both derive functions call inside their upserts. Granting the two alone
  would fail on the first conflict. Found by reading the bodies; proven by a test that runs both as
  `ingest_rw`.
- **A mutation fixture must make the candidate rules disagree: a fifth time, and it caught a miss.**
  "Mix the fiscal year into the TTM series" passed clean, because the fixture's year was OLDER than
  its TTM, so the bar never fell in the year's span. Dating the year after the TTM made the two
  rules give 5 and 20.
- **Replaying CI's migration job on the node replaces a wedged Docker Desktop.** Run
  `postgres:17-alpine` with the repo mounted, apply legacy twice then the new migrations, run
  `extract_repeatable.py` (`apk add python3`), diff against `schemas/`, run the tests, and run the
  mutations in the same container. A busybox `diff` prints no `diff ` header lines, so grep `+++`.

### Phase 4 step 6: the company lane (2026-10-11..13)

muffin-ingest#107 (library, rolled 10-11) and #110 (defs, waits on #428's deploy). Spec:
[docs/specs/2026-10-10-yahoo-company-data.md](docs/specs/2026-10-10-yahoo-company-data.md), *As built*.

- **A RATIO A PROVIDER COMPUTES ACROSS TWO UNITS IS WRONG BY EXACTLY THE UNIT FACTOR.** Yahoo
  converts `bookValue` to the quote's MAJOR unit, then divides a price still in pence, cents, agorot
  or fils by it: VOD.L's P/B reads 62.9 for 0.63, NBK.KW's 1,664 for 1.66. BHP.AX and 0992.HK
  quote in one currency and report in another and are RIGHT, so "convert when the currencies
  differ" would have broken the correct ones. `defaultKeyStatistics.forwardPE` divides the price as
  quoted by EPS in the reporting currency (VOD.L 1,001 for 11.8). Measured on 18 listings in 13
  currencies before writing a rule.
- **YAHOO'S STATEMENT WINDOW ROLLS PER LINE, NOT PER PERIOD.** Samsung's 2025-03-31 quarter keeps ten
  of the ~180 lines the edge stored in August. A newer document covering a period with fewer lines
  is a narrower window, not a retraction, so stage 2 takes the newest value any document carries for
  each (period, line) and the writer merges into the stored jsonb (`merge_json`).
- **THE EARNINGS DATE NAMES THE NEXT REPORT**, so it cannot say "fetch, the company has reported":
  the moment it would, it has moved on. `defaultKeyStatistics.mostRecentQuarter` and
  `lastFiscalYearEnd` name the newest period reported, and equalled the timeseries' newest period on
  all 17 listings measured, half-yearly reporters included.
- **psycopg 3.3.6 SENDS A `str` UNTYPED**, so `INSERT … VALUES` coerces it to the target column
  (no `::jsonb` needed), while `UPDATE … FROM (VALUES …)` has no target and types it `text`:
  `uuid = text` then has no operator. `writers.update_existing` casts every value.
- **A REFUSAL RAISED INSIDE `metrics.request` IS COUNTED AS TRANSPORT**, which is the block's rule for
  an exception escaping it. `yahoo_chart.fetch` and `documents._get` did that for every refusal, and
  the chart's message named the symbol, which `vocab.throttled` reads: `HTTP 404 for 4290.T`
  matched `429`. Refusals are now raised after the block and named by status.
- **A MULTI-ASSET BUILT FROM `specs=` CANNOT GIVE AN INPUT METADATA.** Dagster 1.13 refuses an
  `AssetIn` carrying anything but its key when the specs also declare the dep
  (`validate_can_coexist`), so `allow_missing_partitions` is unavailable there. In the job stage 1
  writes a file for every partition, so only a hand-launched re-parse can meet a missing one.
- **THE DEFS LOADER COLLECTS EVERY MODULE-LEVEL LIST OF SPECS.** `find_objects_in_module_of_types`
  yields the members of any list whose elements are all definitions, so the specs list a
  multi-asset was built from defined each asset twice ("Asset key security_profile is defined
  multiple times"). A tuple is not collected.
- **`from __future__ import annotations` BREAKS A DAGSTER ASSET'S SIGNATURE.** The config parameter
  becomes the string `'CompanyRun'`, and validation fails with "'CompanyRun' cannot be resolved". No
  family module uses it; a library module may.
- **A GUARD BROADER THAN THE RULE DECIDED TURNS A PROVIDER'S GAP INTO A PERMANENT FAILURE.** The FX
  stale-body guard was decided as "fail when the body's `regularMarketTime` predates the window"
  and built as "fail any weekday with no rate in the window". Yahoo has no EURUSD bar at all for
  Monday 2026-10-12 (Columbus Day; Labor Day has one), so the partition failed on every re-run.
  Yahoo then filled the day ~21 hours after it ended. muffin-ingest#111 restores the decided rule
  and adds an insert-only re-read of the days before a night's own, so a late fill now arrives by
  itself: [note](docs/deferred/2026-10-13-yahoo-has-no-fx-bar-for-a-weekday.md).
- **A THROWAWAY DATABASE CAN TEST THE WORKER'S REAL GRANTS.** Built on the node from
  muffin-deployment's migrations (legacy, then everything after the baseline, as CI does), it has
  `ingest_rw` as a NOLOGIN role with its 120 s timeout; `alter role ingest_rw login password …`
  lets the run connect as the worker, so a missing grant fails the run instead of passing under a
  superuser. `market.currency` holds only `GBX` there: production learns codes at runtime.

### Stage 0's reader switch, and what a pending deploy changes (2026-10-16)

muffin-deployment#433 (merged, deploys with #426 and #428) and muffin-ui#137 (open until #428 is live).

- **A READER SWITCH SEQUENCED AGAINST ONE CHANGE CAN TURN OUT TO PROTECT AGAINST ANOTHER.** The
  ratio view's switch to the bar's label was sequenced "after `GBX` deploys", so that London would
  not become gaps. Measured: ten large London lines serve no price ratio at all today (no TTM, and
  half-year balance sheets are read only from #428). #428 would make them appear, and under the old
  rule a pence price divided by pound earnings is a hundred times out. So the switch rides the SAME
  deploy as #428: gaps until each London line's next chart visit labels it `GBX`, then right.
- **I wrote "London's ratios are a hundred times out today" into the migration header before
  reading one.** The served values were null. Read the served value before describing it: the
  formula says what the view would do, the row says what it does.
- **Count who a switch moves before shipping it.** Over the 12,006 securities with a recent bar:
  11,109 unchanged, 493 change quote currency (Hong Kong lines labelled CNY or USD, Kuwait in fils,
  Tel Aviv in agorot), 150 gain one, 248 lose it (238 London). The newest bar's label against
  `security.currency_code`, one primary-key probe per security, answers it in seconds.
- **The node replay of CI's migration job must apply the legacy set TWICE**, as the recipe above
  says and as I first did not. A view defined `select st.*` picks up a column a later migration
  adds only on the second pass, so a single pass shows a spurious bundle diff
  (`security_statement_current`, `st.derived_at`) that has nothing to do with the change.
- **A UI that reads a new column cannot be render-checked before the column is live.** The render
  harness proxies to production, where PostgREST answers 400 for a column #428 has not deployed. So
  #137 is built and checked offline, and stays open until the deploy, then gets the render check.
- **muffin-ui's rendered check (`smoke-market.mjs`) is the offline half that CAN run, and its
  fixture had every currency USD.** So it could not tell which field the page reads, and its
  market-cap check passed on any "$X.XXT" on the page while the cap itself was unlabelled. It
  failed only where the new field was missing from the mock. AAPL's legacy `currency` is now GBP
  beside USD `quote_currency` and `market_cap_currency`. Reverting the page to the old field fails
  five named checks. Same rule as the SQL fixtures: make the candidate rules disagree.

### The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

The first deploy since 2026-10-04, unblocked by a new `CLOUDFLARE_API_TOKEN`, shipped #422 (Stage 6),
#426 (`GBX`), #428 (Phase 4's schema), #430 (the `/` path) and #433 (the ratio view's label).
Reading Traefik's log while it ran found an outage two days away, and the latency probe after it found
one already live.

- **A SWARM SECRET UNDER A FIXED NAME KEEPS ITS FIRST VALUE, AND EVERY DEPLOY AFTER A ROTATION
  REPORTS SUCCESS.** `Create Docker secrets` tolerates "already exists", so Traefik's
  `cf_dns_api_token`, created 2026-07-20, outlived the replacement of `CLOUDFLARE_API_TOKEN` on
  09-21. Its DNS-01 renewals failed with Cloudflare 401 every day from 2026-09-19. Five origin
  certificates (muffin., muffin-api., muffin-chat., supabase., supabase-studio.) reached two days
  from expiry, and with Cloudflare in Full (strict), expiry takes those hosts down.
  - **The fix (muffin-deployment#434):** the secret is named by a hash of its value, so a new token
    is a new secret and the stack deploy restarts Traefik onto it. The mount target is the KEY in
    the stack file, so the container still reads `/run/secrets/cf_dns_api_token`. This was proved on
    the node with a throwaway stack before shipping.
  - **The other three secrets keep fixed names on purpose:** rotating a Postgres password is a
    database operation, not a secret swap.
- **THE METRIC THAT WOULD HAVE SAID SO WAS SCRAPED FOR WEEKS AND READ BY NOTHING.** Prometheus held
  `traefik_tls_certs_not_after` for each certificate throughout the 27-day decline. An unplotted
  metric cannot be seen to be wrong. muffin-deployment#435 alerts when a name's NEWEST certificate
  has fewer than 25 days left (Traefik renews at 30 and retries daily). It also fires on no data,
  because the guard is then blind. **It shipped as `min by (cn)` and cried wolf from its first
  hour:** Traefik kept a gauge for the certificate it had replaced, so supabase. read -1.6 days
  while the origin served one valid to 2027-01-14. `max by (cn)` since #452 (2026-10-20).
- **THE NEW TOKEN EXPIRES 2026-10-30 18:50 UTC, and the September one died after about the same
  fourteen days.** That date comes from Cloudflare's own `/accounts/{id}/tokens/verify`
  (`expires_on`). When a token with an end date lapses, the deploy fails at Terraform refresh, and
  Traefik's renewals fail when the next window opens. Check `expires_on` whenever a token is set:
  [note](docs/deferred/2026-10-17-the-cloudflare-token-expires-2026-10-30.md).
  - Verify an account-owned (`cfat_`) token at `/accounts/{id}/tokens/verify`. `GET /accounts` with
    the same token returns the id, and `/user/tokens/verify` answers 401 for it by design.
  - Pass a token to curl as a header FILE (`curl -H @file`), written with the editor and deleted
    after, so it is never in a process's argv.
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
- **WHEN A TIMING CANNOT FAIL ON A FIXTURE, COUNT THE ROWS THE READ TOUCHES.** On CI's data every
  plan takes milliseconds. `a-one-symbol-ratio-read-reads-one-security.sql` sums `Actual Rows ×
  Loops` over every `security_metric` node of `EXPLAIN (ANALYZE, FORMAT JSON)`. It reads 2 rows of
  2,002 on the new view, and 2,002 on the old one and on each half-fix. Three details make it fail
  honestly:
  - the target's id sorts LAST, so a merge join reading the spans in security order cannot stop
    early and look narrow;
  - seq scans are off, because on 2,000 rows a seq scan can be the cheapest plan, and it reads every
    row even when the filter reaches below the window;
  - it asserts a floor (the target's own 2 rows), so a plan walk that finds nothing cannot pass.
- **A ROLL RE-SORTS A SERVICE'S MOUNTS BY SOURCE PATH, SO THE FIRST DEPLOY AFTER A ROLL STILL
  REPLACED THE CODE LOCATION.** #431's pin held for the image. But `docker service update --force
  --image` rewrites the mounts in source order, and the stack file listed them otherwise, so the
  deploy replaced the task with the same image. #436 lists them sorted, and quality.yml fails any
  rolled service whose mounts are not. Env order is not re-sorted.
  **Verified 2026-10-17:** after the 14:29 roll, the 14:35 deploy of #436 left all three containers'
  `StartedAt` at 14:29.
- **A STAGE-2 REPLAY OF A PRE-2026-09-12 FX HISTORY PARTITION DERIVES NOTHING, AND THIS FILE ALREADY
  SAID SO.** The todo for `GBX` read "run `fx_rate_history` for the GBP partition (stage 2 only)".
  Run that way it reported `legacy_rows` and derived nothing, because that raw file holds the old
  pivot (§ "Raw is the vendor's answer, whole"). Re-fetching the raw partition (one call) and
  re-running stage 2 wrote 523 `GBX` rates, 2016-10-10..2026-10-12. Read `legacy_rows` before
  believing a replay.
- **A QUARTER TWO SOURCES REPORT ARRIVES TWICE, DAYS APART, AND A TTM THAT COUNTS ROWS REFUSES THE
  YEAR. MY LIVE SUBSET BROKE APPLE'S P/E TO FIND IT.** SEC dates a quarter by its last day and Yahoo
  by the month end. For a 52/53-week filer (Apple, much of retail and tech) the two differ by days.
  - **The failure.** `derive_ttm`'s window counted rows, so four rows held two quarters, the window
    spanned under 240 days, and the rule refused it. Its retraction then removed the TTMs that had
    been right. Apple's P/E went from 39.15 to 51.74, on a TTM EPS from mid-2025.
  - **Already present.** ATROB, WOLF and MMED had been frozen the same way for a year by the edge's
    own Yahoo quarters, and nothing reported it.
  - **The fix (muffin-deployment#439).** Within ten days, the higher-priority source's quarter stands
    for the quarter.
  - **Its cost.** Comparing `source_priority()` on every probed row made the read 4.4x slower.
    Comparing only cross-source pairs keeps it flat (1.05 s against 1.17 s per 1,000 securities).
  - **A refusal rule's retraction needs checking against the case it refuses.** Declining to publish
    a wrong number is right. Retracting a right one because a second source arrived is not.
  - **A local subset over a database with no SEC quarters cannot see an interaction with them.**
    Compare a live subset's SERVED numbers before and after, not only the rows it wrote.
- **A LABEL READ FROM A VIEW WITH A FALLBACK IS THE FALLBACK'S GUESS WHEREVER THE OBSERVED VALUE IS
  MISSING.** muffin-ui#137 titled the price chart with `security_current.quote_currency`. That column
  prefers the price lane's recorded bar label, but falls back to the listing's and the security's
  legacy currency, the columns the edge filled with the REPORTING currency. Rendered against live
  data on 2026-10-17, VOD.L read `(EUR)` over pence, Lenovo `(USD)` over HK$, and TSM `(TWD)` over
  the ADR's dollars. Over 12,013 securities, 796 titles would have contradicted the bar's own label,
  and 223 would have shown a guess over an unlabelled bar. The unit checks passed: they test the
  formatting, not where the code comes from. #137 is held.
- **ONE DATE PER METRIC STILL SPLITS A PERIOD, BECAUSE A TABLE PIVOTS ON THE DATE.**
  `security_metric_series` collapsed a quarter's two dates per metric, so SEC's revenue sat on
  06-27 and Yahoo-only R&D on 06-30, and Apple's quarterly tab showed four "2026" columns with
  alternating blanks. muffin-deployment#441 clusters across all of a period's metrics.
  - **A tie must go to where the rows sit, not to the later date.** SEC states IFRS 9/15/16 opening
    balances on the day AFTER a year end, so "later" would have moved SAP's FY2016 to 2017-01-01.
    That was found by running the new view as a temporary view against production and comparing
    every row before shipping. The fixture had no such row, so the replay could not have found it.
- **A WAIT LOOP KEYED ON A START TIME MISSES WHAT STARTED A SECOND EARLIER.** Waiting for "a
  deploy created after 20:10" sat for ten minutes beside a deploy dispatched at 20:09:38 that had
  already succeeded. Wait on the run the event created (its id, or the dispatching run's
  `headSha`), never on a clock.
- **zsh does not word-split `set -- $q`, a second time.** A DNS loop built that way reported every
  name NXDOMAIN, including the zone's own NS records. It was caught before being reported. Use a
  function.

### The company lane's first day, and two TTM rules it exposed (2026-10-18)

The first scheduled `yahoo_companies` day: 18 of 18 runs SUCCESS, every counter summing, `throttled
0`. Measurements in `docs/deferred/2026-10-17-the-company-lane-s-first-rotation.md`. Three defects
were fixed the same day and a fourth is open, each found by reading production rather than by any
check.

- **YAHOO WORDS AN ABSENCE TWO WAYS, AND A SLASH IN THE SYMBOL PICKS THE OTHER ONE.**
  - quoteSummary answers `Quote not found for symbol: ZZQQXX` for most symbols.
  - It answers `Quote not found for ticker symbol: KEY/R.TO` for every symbol containing a `/`
    (measured over seven symbols, both ways).
  - The lane matched only the first, so `3BBIF/F.BK` counted as a transport fault. Three such
    symbols in a row at the start of a run would have tripped its "three transport failures and
    nothing answered" stop.
  - muffin-ingest#115 lists both wordings. Fifth instance of this file's "a provider states 'no
    data' in more than one wording".
- **A TTM's FOURTH-QUARTER BOUNDS WERE WRITTEN FOR A 13-WEEK CALENDAR.** `derive_ttm` derived SEC's
  missing Q4 only when Q1 to Q3 spanned 170–200 days and Q3 to the year end 80–100.
  - Costco, PepsiCo, AutoZone and Domino's file 12/12/12/16 weeks: 168 and 112 days, 119 in a 53-week
    year. They had no TTM at all, and their P/E stood on the fiscal year (COST 54.32 against 49.75 on
    the TTM).
  - Found by spot-checking COST's P/E, not by any count.
  - **Measure every gap shape over the whole table before choosing bounds, then read every year the
    new bounds admit:** 18 securities, all legitimate or refused by another guard.
- **A QUARTER COUNTED TWICE WITH ANOTHER MISSING STILL SPANS A YEAR.** The window tested only that
  four rows spanned 240–300 days, so one quarter under two dates plus one quarter absent passed.
  Sources of such pairs:
  - SEC re-dates a 52/53-week quarter (ATI 2023-09-30 and 10-01);
  - restatements file a quarter twice (YUM 2016 Q1 as 03-19 and 03-31);
  - a fiscal-year change makes Yahoo serve both calendars (Greif's newest TTM EPS of 7.845 counted a
    summer twice).

  797 of 1,004,396 accepted windows were affected. **The threshold came from the distribution of the
  smallest gap**: 783 windows at 0–32 days and 14 at 33–44, against 198 at 55–64, where genuine
  years live. Jack in the Box's 12-week quarter is dated by Yahoo 59 days after the one before. So the
  threshold is 45, half a quarter, and 60 would have removed real years: one fixture keeps each
  side honest (muffin-deployment#443).
- **THE COMPANY LANE HOLDS THE `sql` POOL FOR ITS WHOLE DAY**, because pools are run-granularity.
  Each run of 100 companies takes ~470 s, and 18 run back to back. The four `derived_security_metrics`
  runs created during it, and the listing runs, waited until it ended (up to 7,418 s).
  - Nothing failed, but the no-roll window after 03:30 is about 06:00, not 05:30.
  - The first rotation is the long case, because every company's statements were never fetched:
    5,215 Yahoo requests, 3.0 per company. From the second rotation statements are due only after an
    earnings date or at 90 days.
- **A LONG ssh COMMAND OUTLIVES THIS MACHINE SLEEPING, AND THEN HANGS FOR HOURS.** A replay and a
  rolled-back production check sat for five hours with nothing running on the node, and both
  reported nothing. Wrap a long remote command in `timeout` and pass `-o ServerAliveInterval=30`.
  Before re-running, read `pg_stat_activity` to confirm that nothing is still holding a transaction.
- **THE STATEMENTS READ IS THE LAST SERVING VIEW STILL ON `security_symbol`, AND IT GROWS WITH THE
  ROTATION.** `security_statement_current` joins the LATERAL view rather than the indexed
  `symbol_security`, so one symbol's income statement scans every income row (80,619) and every
  security (27,977). 407 ms on the server warm, 0.65–0.85 s as anon, 1,993 ms in the guard right
  after a deploy, while the company lane adds ~44,600 statement rows a day until 10-24. The fix is
  #437's and migration 102's: muffin-deployment#447, the same evening. **Correction: the swap changes
  no rows.** `security_symbol` already excludes a security with no symbol, and `symbol_security` is
  its rows with a symbol, one per security (12,402 = 12,402, 0 differing). Only freshness differs.
- **COMPARE TWO SIZE READINGS FROM THE SAME INSTRUMENT.** The http-cache baseline was
  `muffin_volume_bytes`, so the after-reading is that metric too (27.79 → 27.92 GB, +0.13 GB in a
  day). A `du -sb` happened to agree (27.89 GB), but agreement is luck unless both were measured the
  same way.

### Step 9: the Yahoo company family leaves the edge (2026-10-18)

muffin-deployment#445 (ten resources retired, `muffin-metrics` unscheduled, the Refresh shim), #446
(`security-statements` SEC-only), #447 (the statements read on `symbol_security`), #449 (a control
filer for empty SEC answers), muffin-ui#140. Docs and skills: #448. Recorded in the spec's *Step 9*.

- **A GRAPHQL `launchRun` DOES NOT RECEIVE THE JOB'S `run_tags`.** `define_asset_job(run_tags=…)`
  reaches only the runs a schedule or sensor creates. Measured on `yahoo_companies`: the scheduled
  runs carry `dagster/max_runtime=1800`, and the shim's first GraphQL launch carried none, so the
  run monitor would have allowed it six hours. The shim sends the tag, and the ops script's `job`
  command gained `--max-runtime` (#448). The skill had said a hand launch got the job's tags.
- **MEASURE WHAT A FALLBACK STILL SERVES BEFORE KEEPING IT.** The yfinance half of the statements
  queue held 26 securities when it retired: 19 Philippine and 5 Emirati lines, a misspelled Chilean
  one and a money-market fund. 25 were already marked absent, and all 26 were dead in the price
  lane. It had become a 30-day re-ask of answers already held. Dropping it moved the queue 29 → 5
  and the handler's reads from 230 to 90 ms.
- **MOVING A VIEW ONTO A MATVIEW TURNS ITS TESTS INTO SNAPSHOT TESTS, AND ONE OF THEM PASSED ON
  NOTHING.** Rows a test inserts are invisible to `symbol_security` until it is refreshed.
  `a-figure-is-labelled-by-the-filing.sql` failed loudly. `the-gate-must-see-the-effective-country.sql`
  kept passing, because it asserts that no row disagrees, and an empty view has no row to disagree.
  **A check phrased as "no row is wrong" needs a floor ("the rows I expect are there")**, proven by
  running it against the empty case. Both now refresh, and the second has the floor.
- **A VIEW MUTATION THAT SELECTS AN UNGROUPED COLUMN NEVER APPLIES.** `create or replace` fails, so
  the replay printed `MUTATION DID NOT APPLY` and a fingerprint equal to the restored one, and the
  guard was never tested. Group by the column too (now in `muffin-schema-change`).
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

### Three alerts nobody read, and the stalls behind them (2026-10-20)

Found by reading Grafana's log while verifying #450, not by any check-in. Three alerts had fired
since at least 2026-10-16, and the check-ins of 10-17 and 10-18 read the pipeline, never the
alerts. Two were real stalls, three weeks and two weeks old; the third was a guard I had shipped.

- **READ THE FIRING ALERTS FIRST, IN EVERY CHECK-IN.** No API password is needed: Grafana logs
  `rule_uid=<uid> … msg="Sending alerts to local notifier"` for each firing rule on every
  evaluation, so `docker service logs muffin_grafana --since 2h | grep "Sending alerts"` lists
  them. Then replay each rule's own SQL or PromQL to see what it is counting.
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
- **AN UPDATE THAT MATCHES NO ROW IS NOT AN ERROR — a seventh head-of-line stall.** `in-filings`
  stamped a walk on a `security_filer` row it created only when NSE listed something, so six
  companies NSE lists nothing for (five REITs/InvITs, and TD Power asked as `TDPS`) headed
  `pending_in_history` every 15 minutes from at least 2026-10-06, with 289 behind them unreached.
  A stamp must check what it matched. #453 records the miss on a 90-day cursor,
  `security.nse_history_walked_at`, read only while no filer row exists: a filer row means NSE
  lists the company and the coverage model counts it as `held`.
- **YAHOO ALREADY HOLDS THE ANALYST ACTIONS** finviz was being asked for: the company lane's
  quoteSummary requests `upgradeDowngradeHistory`, and AAPL's stored document carries 969 entries
  with firm, grades and prior and current target, against finviz's 20. Ninth instance of "the
  answer is already in a response you fetch".
  `docs/deferred/2026-10-20-the-price-target-lane-trusted-a-cached-control.md`.
- **THE 03:00 BACKUP MAKES ALERT QUERIES TIME OUT.** `muffin-resource-stalled` hit `metrics_ro`'s
  10-second timeout at 03:00:40 on 10-19 and 10-20, during the nightly `pg_dump` (03:00:01 to
  03:04). Off-peak the same query takes 31 ms. A retry succeeded both nights, so no alert fired.
- **A SKILL'S FRONTMATTER CAN BREAK WITH EVERY CHECK GREEN.** #448 put `": "` in a plain YAML
  scalar, and `market-refresh-security` lost its description in the agent's skill list. CI now
  parses every skill's frontmatter (#451).
- **AN ALERT CANNOT SEE A RESOURCE THAT FAILS ON THE SAME SUBJECT AND REPORTS `ok`.** Closing out
  Phase 4, the identical-report sweep (above) found two:
  - `earnings-history` has asked for the window ending 2016-06-30 every hour since 2026-09-06;
  - `security-segments` has failed on one 2014 10-Q every five minutes since 2026-09-30, 5,504 runs.

  Both report `ok: true` with `failed: 1`, so `resource_health.last_worked` counts them as working.
  Their queues sit under the backlog alerts' deliberate floors (100 and 500), or have no view at
  all. Decided the same day (the user): no alert. Each is fixed in its own phase, and
  `market-diagnose` carries the sweep:
  `docs/deferred/2026-10-20-a-resource-can-repeat-the-same-failure-for-weeks.md`.

### Two deploys that never reached their migrations (2026-10-24)

The fix for the `TRL` stall (muffin-deployment#459) was deployed twice and applied neither time.
Fixed in muffin-deployment#460.

- **A PER-ITEM ANSIBLE LOOP OVER A SET THAT GROWS IS A DEPLOY THAT GROWS WITH IT.**
  - The compute-log prune was an `ansible.builtin.find` plus one `file` task per path, each its own
    ~2.3 s SSH round trip.
  - Steps write ~4,400 compute logs a day, and 2026-10-21 was the first day any were 30 days old.
  - Each of the two deploys spent its whole hour in that loop (~1,300 and ~1,500 deletes).
  - The task's own comment said "a deploy-time `find -delete`"; the code did something else. It is
    one `find … -delete` now: 913 files in 0.46 s.
  - **Loop only over a fixed list in the playbook.** Anything the node accumulates is one command.
- **THE ANSIBLE PROVIDER KILLS THE PLAYBOOK AT 60 MINUTES, AND THE JOB THEN DOES NOT FAIL.**
  - `ansible_playbook` has a 60-minute create timeout and runs `ansible-playbook` through
    `exec.CommandContext`.
  - Both runs stopped at exactly 60 minutes and then sat at "Still creating..." until cancelled, 30
    and 18 minutes later. The likeliest cause, unverified, is forked workers holding the output
    pipe open.
  - The deploy job had no `timeout-minutes`, so it would have waited for GitHub's six hours. It now
    has 75.
- **I TREATED THE FIRST RUN AS AN SSH HANG; FOR ITS FIRST HOUR IT WAS WORKING.** I checked for new
  logins, saw none after the first few minutes, and later cancelled it. Ansible multiplexes every task over one ControlMaster connection, so
  per-task logins do not exist. The node's journal answers directly:
  - `journalctl _COMM=sudo | grep BECOME-SUCCESS` lists every module the play ran, with its time
    and `AnsiballZ_<module>` name, so counting them per ten minutes shows where the hour went;
  - `journalctl -u ssh` shows the runner's connection closing "disconnected by user" exactly 60 s
    (ControlPersist) after the last module.

  **Read the node before diagnosing a slow deploy as a stuck one.**

### The company family's handlers leave (2026-10-24)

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
- **The extractor numbers bundle files in dependency order**, so dropping eight views renamed 49
  files after 0077. Compare an old and new bundle by object name (strip the `NNNN-` prefix) to see
  the real change.
- **A contract migration can be dry-run on production**: `begin`, `set local lock_timeout = '5s'`,
  the migration, the proving queries, `rollback`. It found that `pending_management` never had a
  `backlog_negative_cache` row, which a fixture database could not have said.

### Phase 5 step 2a, and a stall that was waiting for the label pass (2026-10-25)

muffin-deployment#463. Spec: [docs/specs/2026-10-24-sec-family.md](docs/specs/2026-10-24-sec-family.md), *As built*.

- **TWO ROWS OF ONE PAGE FOR ONE UPSERT KEY FAIL THE WHOLE PAGE, AND THE DERIVATION HAD IT.**
  `derive_security_metrics` maps a statement's `FY` and `annual` period types to one `annual`
  metric. The 2,259 `FY` rows (`sec`) have yfinance `annual` twins on 4,694 metric keys across 57
  securities. A page holding both raises `ON CONFLICT DO UPDATE command cannot affect row a second
  time`, which fails that page and every page after it, the TRL stall's shape. It is latent only
  because the twins are never underived together, and the step-8 label pass re-queues every
  statement of a security at once. Found by re-deriving three companies with the CURRENT function
  in a rolled-back transaction as a control for the new one: the control failed before it compared
  anything. This file's own rule ("the same conflict key twice fails the whole upsert") had never
  been applied to a derivation, only to writers fed by a provider. The page now keeps one statement
  per key, by priority then `as_of`.
- **A CONTROL RUN IS WHAT SEPARATES "MY CHANGE DID THIS" FROM "RE-DERIVING DOES THIS".** The new
  function's re-derivation changed 40 stored metrics (7203.T gained `goodwill`, AAPL's FY2014
  `total_debt` moved 35.3 bn → 29.0 bn), which read as a regression. The same re-derivation with the
  current function changed them identically: those statements were derived before the mappings
  existed and never re-queued. Old and new agreed on all 5,889 rows except three currencies the old
  one left empty. Diff the two runs' results, not each run against what is stored.
- **A `do update` GUARDED BY `is distinct from` ALSO HIDES THE ABOVE.** The new function got through
  the same page because the twins' values were equal, so the first update changed nothing and the
  second found no modified row. A guard that removes a failure by accident is not a fix. The fixture
  gives the twins different values.
- **zsh's `echo` TURNS `\t` INTO A TAB**, so `echo '\timing on'` writes a psql script that fails on
  its first line ("syntax error at or near iming"). Write psql scripts with a heredoc or Python, not
  `echo`.
- **A REPLAY OVER `ssh 'bash -s'` DIES WITH THE CONNECTION, AND IT DROPPED THREE TIMES IN AN HOUR.**
  One drop happened while pulling the image, which a prune had removed. Run it detached on the node
  (`setsid nohup bash run.sh > out.log 2>&1 < /dev/null &`, with a final marker line), then poll
  for the marker with short `ssh` calls. The polling survives a drop; a long session does not.
- **A DRY RUN OF AN INDEX BUILD TIMES IT FOR THE DEPLOY.** `security_statement_provider_key` took
  8,075 ms under a SHARE lock (it holds writes, not reads), so it has its own migration. In the file
  that adds columns, it would have held ACCESS EXCLUSIVE, which blocks the app's statement reads,
  for those 8 seconds.

- **TWO PROVIDERS' DIVIDENDS ARE IN DIFFERENT UNITS, AND A TOTAL RETURN MIXED THEM.** Tiingo states a
  dividend as paid; Yahoo split-adjusts it, like its closes. `security_return` reinvests
  `(close + dividend) / previous close` over Yahoo's split-adjusted closes, and for 84 securities the
  dividend came from Tiingo: AVGO's 5y total return was served as **+1,140.7% against a price return
  of +527.2%**, from a 2021 dividend of 3.60 counted against a 46.46 close that Yahoo states as 0.36.
  Found from the firing `muffin-backlog-stalled` alert (Tiingo's queue was frozen) and the parity
  check its retirement was waiting on. **The table could not show it**: `security_corporate_action`
  has no provider in its key and the Yahoo writer never replaces a Tiingo row, so on a day both
  state, only Tiingo's exists. The comparison had to read Yahoo's raw documents. This is the case
  for the guideline that the provider joins the key where two providers state one fact.
  [Note](docs/deferred/2026-10-25-tiingo-dividends-are-not-split-adjusted.md).

### Tiingo retires, Arca stops vouching, and the statement key carries the provider (2026-10-25 evening)

muffin-deployment#464 (Tiingo), #465 (Arca), #466 (Phase 5 step 2b); muffin-ingest#126, #127, #128.

- **THE FIRST REPLAY PASS RE-CREATES A VIEW YOUR MIGRATION DROPS, SO TESTS THAT READ IT PASS THERE.**
  The bundle step re-applies the stale `schemas/` files, and the dropped view is one of them. Two
  tests reading `pending_statements` passed on the first pass and failed only on the second, after
  the regenerated bundle was copied back. When a migration drops an object, grep `tests/` for it
  before trusting a first pass, and always run the second.
- **A GUARD THAT PARSES SQL MUST STOP AT THE STATEMENT'S END.** logic-check's rotation guard matched
  `update market.cron_resource set enabled = false` lazily up to the next `in (` in the FILE.
  Written `resource = '<x>'`, it reached the CHECK `period_type in ('annual', 'quarter', 'half')`
  and reported three disabled resources with no job. Same family as "a guard anchored on the first
  match in the file". Bounded by `;` now, and still names an orphan written either way.
- **A FIXTURE THAT ALWAYS PROCESSES KEYS IN ONE ORDER CANNOT REACH THE OTHER BRANCH.** The venue
  writer's merge had one branch per order of two pages, and the test's alias key (`US.arca`) always
  sorts before `US.common`, so a mutation deleting the other branch passed. Rewritten so one
  assignment serves both orders, which the mutation then fails. When code branches on arrival order,
  check which orders the fixture can produce.
- **A SPLIT VOCABULARY HAD THE APP SERVING TWO ROWS FOR ONE YEAR.** `security_statement_current`
  chooses one row per period type and period. SEC's `FY` and yfinance's `annual` were different period types,
  so for 47 year-statements on ten probe symbols (MSFT 14, SAP.DE 14, JPM 13) the app served SEC's
  and Yahoo's rows side by side. Converting `FY` to `annual` under the provider key serves them once,
  by priority. Read the rows a change removes, not the count: 344 before against 297 after looked
  like lost data and was a duplicate going away.
- **`add constraint … primary key using index` IS A CATALOGUE CHANGE ONLY WHEN EVERY COLUMN IS ALREADY
  NOT NULL.** Measured on production, rolled back: 0.4 s for the swap, against 11.3 s to validate the
  new CHECK. The validate therefore has its own file, where it holds only SHARE UPDATE EXCLUSIVE.
- **AN ALIAS SIGHTING AND A VENUE SIGHTING ARE DIFFERENT EVIDENCE, AND ONE TIMESTAMP COULD NOT HOLD
  BOTH.** D4 judged the capped US window on `last_seen_at`, which NYSE Arca's pages stamp too, so a
  line Arca keeps for a dead company was vouched for whenever Arca happened to be filed last.
  `venue_seen_at` records only the line's own venue. A mark now clears only on a venue sighting
  newer than the mark, so neither an alias page nor a replay of an older page can undo it. Proven on
  production's 51 marked lines with the real 10-04 walk facts, in the order that used to clear them.

### Promotion waves: the directory names lines, Yahoo decides which are companies (2026-10-26)

muffin-deployment#469, muffin-ingest#132. Phase 3 Stage 4, decided by the user 2026-10-25 (tier 1
minus the US, 500 a week) and 2026-10-26 (Yahoo verifies each line).

- **"ONE ENABLED COUNTRY" IS NOT A HOME, BECAUSE A LINE IN A COUNTRY NOBODY ENABLED IS INVISIBLE TO
  IT.** The first candidate rule took a share class with lines in exactly one promotion-enabled
  country and no US line. A rolled-back wave of five on production would have minted Tubacex and
  Miquel y Costas (Spanish) as British, from London's international order book, and Bertrandt, CEWE
  and AcadeMedia (German and Swedish) as Swiss, from SIX. Their home venues were not enabled, so the
  rule never saw them. The directory carries no issuer country, so the home is unambiguous only when
  **every** line of the class is in one country: 9,036 candidates of 12,545. The 3,330 it drops are
  classes with a line abroad, mostly London's. **Run the wave on production rows, rolled back,
  before trusting a candidate rule.** The fixture passed both rules.
- **A DIRECTORY LINE IS NOT A COMPANY.** The stricter rule's samples still held delisted lines under
  Bloomberg codes (`7785752Z`, `2186126D`: the number plus a letter, 180 of 9,215), temporary lines
  (`ABB LTD-BUY BACK`, `ACCELLERON N 2 LINIE`, `-NEW`, `EX OPTION`), Czech certificates on London's
  international board, and Activision on SIX two years after Microsoft bought it. Patterns catch
  some of them, but no pattern catches a stale line. Yahoo's chart does, so the wave asks it about
  each line (about twice the wave) and promotes only lines with a completed bar within 10 days.
- **A WEEKLY PROBE THAT MARKS NOTHING RE-ASKS THE SAME JUNK AT THE HEAD OF THE QUEUE FOR EVER.**
  This was the eighth instance of the head-of-line stall, designed out before it shipped.
  `market.promotion_probe` records what Yahoo said about each line, and a line it did not price is
  not a candidate for 90 days. An absence is recorded only when a control symbol, asked first,
  priced in the same run. A gateway page (`unreadable`) is never recorded.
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
- **ONE DIRECTORY CODE CAN HOLD TWO OF YAHOO'S SPELLINGS, AND THE PROBE THEN RECORDS A WRONG NAME AS
  AN ABSENCE.** The first live wave of five (2026-10-26 20:01) priced both Japanese lines and
  refused all three Korean ones. They are KOSDAQ companies, which Yahoo spells `.KQ`, and the KS
  composite the directory sweeps files KOSPI and KOSDAQ alike under `.KS`. OpenFIGI's filter pages
  carry a bare `KS` on all 2,815 lines, with no label as Taipei's have. Canada's two venues (CT, CN)
  both spell `.TO`, while Yahoo spells TSX Venture `.V`. The policy was re-paused at 20:10, before
  any Monday wave, because the 90-day record would have kept most Korean candidates out on a
  spelling. **Probe the spelling before recording an absence**: this file's "a wrong name is not
  a missing security", met again by a lane built the same day.
- **A WRONG SPELLING CAN BE ANSWERED WITH A SHADOW OF THE RIGHT LINE, NOT AN ERROR.** The fix above
  asked the next spelling only after `absent`. The second live wave asked 4by4 Inc (KOSDAQ) as
  `389140.KS`, and Yahoo returned the KOSDAQ line itself (19 closes, exchange KOE) typed
  `MUTUALFUND`, so the walk stopped and recorded `not_equity` for 90 days. Measured over 30 Korean
  candidates under both suffixes, the wrong suffix was `absent` 12 times and a shadow 18 times, in
  both directions; the right one was `EQUITY` every time. The decision had said "until Yahoo prices
  one", and I built "until Yahoo knows one". The measurement put the rule between them: move on
  after `absent` or `not_equity`. Moving on after `stale` would promote a halted TSX Venture company
  through its one-bar NEO copy (3 of 20 Canadian candidates have one). muffin-ingest#134,
  muffin-deployment#472. **Build a decision as worded, and measure where the wording and the
  provider disagree**: the first live run caught it only because it was five lines.
- **A POOL HELD FOR A WHOLE RUN DECIDES HOW MANY RUNS A LANE NEEDS.** One job holding the probe and
  the wave would hold `sql` through ~25 minutes of paced Yahoo requests. So the probe is scheduled
  on the `yfinance` pool, and stage 2 follows it by `eager()` in a run of its own on `sql`.
- **A SCHEDULE AT THE START OF A WEEK NEEDS `end_offset=1`.** Without it a weekly partition exists
  only once its week has ended. Dagster 1.13's `get_last_partition_key()` takes no time argument:
  wrap the call in `dg.partition_loading_context(effective_dt=…)`.
- **A REPLACEMENT KEYED ON A DATE MISSES THE SAME FACT ON A NEARBY DATE.** Yahoo's corporate actions
  replaced Tiingo's only where the ex-date matched, because the table is keyed on it. 142 Tiingo
  dividends in 42 securities sat a few days from Yahoo's statement of the same dividend (AT&T:
  Tiingo 0.2775 on 10-12, Yahoo 0.2780 on 10-09), so total returns reinvested both (muffin-deployment#470).
  The parity note had counted them as their own category ("within 5 days"), and the implementation
  read only the same-day one. **Check each category of a parity table against what the change
  actually touches.**
- **THE DAGSTER WEBSERVER'S HELD CONNECTIONS DIE SILENTLY AFTER 15 IDLE MINUTES.** It holds one
  connection per storage (`pool_size 1`, recycled after 3,600 s), and Swarm's IPVS drops a TCP
  connection idle for 900 s with no error on either side. So a GraphQL launch 15-60 minutes after
  the last use fails with `server closed the connection unexpectedly`. Each failure retires one
  stale connection, so a few retries succeed. Postgres logs nothing and the daemon is unaffected,
  since it does not hold idle connections. Measured 2026-10-26: launches at 18:39 and 18:44
  worked, and from 19:00 three failed in a row. **And a retry loop whose success test is a
  pattern match launches every time the pattern is wrong**: three `security_return` runs went out
  because the script prints `"runId": "…"` with a space. Count runs before retrying a launch.
- **AN AskUserQuestion LEFT OPEN BLOCKS THE SESSION, AND A SESSION CHECK-IN FIRES ONLY WHEN IDLE.**
  A question asked at 01:20 UTC was answered 17 hours later. The 06:12 check-in never fired, and
  approved work that needed no answer waited too. Ask only after the work that does not depend on
  the answer is under way, or is done.

### Phase 5 step 4, and a week of red market-verify (2026-10-29)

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
- **A COLUMN THAT RECORDS WHEN, NOT WHAT, MUST NOT DECIDE AN UPDATE.** Company facts are a filer's
  whole history re-read whenever it files; an `as_of` compared like a value would rewrite every
  unchanged statement on each re-read, and `security_statement`'s trigger re-queues a row for the
  derivation whenever `as_of` moves. `writers.upsert(compare=[...])` names what decides.
- **A RETRACTION OVER AN EMPTY ANSWER DELETES EVERYTHING, SO GUARD WHAT MAKES IT EMPTY.** With no
  fiscal calendar, every company fact is refused as off the calendar, and `retract_unproduced`
  would then delete every statement the filer has. No calendar means no statement write and no
  retraction.
- **A NEW ASSET IN A JOB THAT IS ALREADY RUNNING GOES LIVE ON THE ROLL.** `yahoo_fiscal_calendar`
  labels statements, and a label re-queues derivation: in the `yahoo_companies` job it would have
  re-derived ~180,000 statements a day before any tiny-subset run. It ships outside the job and
  joins at step 7. "Ship STOPPED" also means "not in a running job".
- **Project tests run without the provider extras, by design** (the `definitions` job proves the
  code location loads without them). A stage-2 test that reaches edgartools stubs
  `sec_edgar.filings_table` with its output shape; the library tests drive the real reader.

### Phase 5 steps 6-7a: parity, and two things not to turn on yet (2026-10-30)

muffin-ingest#148, #149. Spec: `docs/specs/2026-10-24-sec-family.md`, *Step 6* and *Step 7a*.

- **A SENSOR THAT TREATS "NEVER COLLECTED" AS DUE TURNS ITS FIRST TICK INTO THE WHOLE BACKFILL, AT
  WHATEVER TIME IT STARTS.** `sec_filers_due` counts every filer never collected as due on any day,
  so starting it meant 3,722 keys in ~75 runs holding `sec` and `sql` for ~5 hours from the moment of
  the roll. An evening roll would have run that into the 00:00 price night. The run windows protect
  schedules, not a sensor's first tick. **Before starting a sensor, count what its first tick
  requests**, and run that backlog yourself inside its window first.
- **A RUN THAT FAILS BY DESIGN MEETS THE ALERT THAT TREATS EVERY FAILURE AS NEWS.** The insider
  data-set lane fails its run on a 404 for an unpublished quarter, which is correct, and "A Dagster
  run failed" fires on any failed run for six hours. SEC was four months late with 2026q2, so a
  weekly schedule would have been red every Monday. **Before turning a schedule on, read the alerts
  its expected outcomes will meet.** "Not published yet" should end the run claiming nothing, not
  fail it ([note](docs/deferred/2026-10-30-the-insider-data-set-schedule-fails-until-sec-publishes.md)).
- **A LABEL REACHES A METRIC ONLY THROUGH THE DERIVATION.** `label_fiscal_periods` labels statements,
  and the derivation copies the labels into the metrics it writes. The edge's `security-xbrl` wrote
  `sec-xbrl` metrics straight into `security_metric`, so those are never labelled: 658 annual ones
  for SAP, Toyota and Vodafone, even in the years their calendar covers, and Vodafone's 55
  quarterly balance-sheet metrics with no quarterly statement anywhere. They are replaced as the
  filer lane derives each period. Anything it does not reproduce is listed at the contract.
- **A SECOND WRITER BESIDE THE FIRST NEEDS THE SERVING VIEW TO PICK BEFORE IT WRITES — the sectors'
  lesson, met again.** The Form 4 lane writes `insider_trade` beside the edge, and
  `security_insider_summary` counted every row, so step 6's three live days had already doubled
  Park National's 90-day buys (20 for 10) in the app, and the backfill would have doubled 1,514
  securities. The view now counts an edge row only on a filing day the lane has collected none
  of, judged across ALL securities: openbb can date a filing the day before SEC's index does, so
  a per-security test counts that filing twice (muffin-deployment#478). **Before a lane writes a
  table another writer fills, read every view that counts it.**
- **A RELABEL RE-QUEUES THE DERIVATION, BUT ONLY A DEPENDENCY RUNS IT.** The derivation is eager on
  `yahoo_statement` and `sec_statement`, not on the calendar, so labels written by hand sat
  underived (175 statements, exactly the relabelled rows) until the derivation was launched. In the
  company job the calendar runs in the same run as `yahoo_statement`, which is what triggers it.
- **A RUN THAT STOPS ON A REFUSAL STILL MATERIALISES ITS PARTITION, SO SOMETHING MUST ASK AGAIN.**
  The Form 4 backfill (2026-10-30) succeeded on all 89 runs and left seven days short. SEC answered
  7 of 23,033 requests with a 503 or 504, each run stopped as designed, and 1,443 filings stayed
  unasked. All seven answered 200 when asked again. The completeness check saw each day only while
  it was among the newest seven, and the schedule re-asked only a missing index. **A
  partition-scoped schedule must also read the partition's own counters**, here
  `named > answered + held_already` (muffin-ingest#154).
- **A SCHEDULE'S RUN KEY DECIDES WHETHER IT CAN EVER RETRY — TWICE IN ONE DAY.** Dagster launches a
  run key once per schedule. `sec_daily_index` keyed on the day and `sec_insider_datasets` on the
  quarter, so neither could ask a partition a second time, however it ended (#153, #154). **A
  schedule that re-asks puts the tick's date in the key.** Sensors already advance theirs with the
  cursor.
- **A VIEW OVER SAMPLES OUTLIVES THE THING SAMPLED.** `backlog_drain` fits seven days of
  `backlog_sample`, so ten `pending_*` views dropped on 10-24/10-25 stayed in it, and two read as
  FLAT. "A non-empty backlog has been FLAT for a week" fired from 10-29 02:00 on queues nothing
  drains, and the 10-30 check-in, which was meant to read firing alerts first, did not. A derived
  view over samples must drop a subject that is no longer sampled (muffin-deployment#480). Step 9
  retires four more backlogs, so this had to land first.
- **A HIT RATIO MEASURES REPEAT TRAFFIC, AND THE REWORK REMOVED MOST OF IT.** On Saturday 10-31 the
  cache hit-ratio alert fired while a repeated SEC request logged MISS then HIT. Lanes that ask once,
  bypass, or are cache-off leave the ratio to whoever repeats a question within a TTL, and on a quiet
  day nobody does ([note](docs/deferred/2026-10-31-the-cache-hit-ratio-alert-measures-the-traffic-mix.md)).
  **Before trusting a ratio alert, test the thing it guards directly.** It is now an hourly canary
  (muffin-deployment#483): http-cache's own `/canary`, asked twice, the second must be a HIT.

### Making room on /mnt/data (2026-11-01)

muffin-deployment#482, muffin-ingest#157. The decisions are in
[the note](docs/deferred/2026-11-01-the-http-cache-is-bounded-only-by-a-40-gb-cap.md).

- **AN IMAGE THAT DECLARES `VOLUME` LEAVES ONE ANONYMOUS VOLUME PER CONTAINER, AND THEY PILE UP.**
  152 volumes that no container used held **11.1 GB** of `/mnt/data`. Two causes:
  - my own schema replays on the node removed `postgres:17-alpine` with `docker rm -f`, which keeps
    the volume (84 of them, 6.0 GB);
  - every restart of Firecrawl's `rabbitmq:3` got a fresh one (30, 5.1 GB).

  `docker rm -fv` for anything throwaway. A service whose image declares `VOLUME` gets a named
  volume, and RabbitMQ also needs a fixed `hostname`, because it names its data directory after the
  node and a Swarm task's hostname is its container id. `maintenance.yml prune-volumes` selects
  `dangling=true` plus the `com.docker.volume.anonymous` label, so a named volume can never go.
- **THE DISK ALERT IS NOT `df`'s `Use%`.** It computes `100 - avail / size * 100`, and `size` includes
  ext4's reserved blocks, so it reads about 1.3 points above `df`: 75.3% where `df` said 74%.
  Project headroom against the alert's own formula.
- **A WRITE-HEAVY BACKFILL GROWS POSTGRES WAL UP TO `max_wal_size` FIRST.** The first 500-filer
  batch moved the disk 1.19 points, three times the per-chunk estimate: raw +181 MB, the database
  +233 MB, and WAL 304 → 1,024 MB. The WAL is bounded and recycles, so it is a one-off, not a rate.
  Split a measured disk delta by component before projecting from it.
- **THE FREE BLOCK ALLOWANCE IS REGIONAL AND SHARED WITH THE BOOT VOLUME.** OCI's
  `total-free-storage-gb-regional` is 200: 95 GB boot plus 105 GB data uses all of it. Read it with
  `oci limits resource-availability get --service-name block-storage --limit-name
  total-free-storage-gb-regional` (the CLI and `~/.oci/config` are on this machine). Paid storage
  is ~$0.0425 per GB-month Balanced, and a volume never shrinks.
- **A GROWN BLOCK VOLUME NEEDS A RESCAN BEFORE `resizefs`.** The kernel keeps the old size until
  `echo 1 > /sys/class/block/<dev>/device/rescan`, so the `block_storage` role's `resizefs: true`
  alone would have done nothing.

### The CIK grid (2026-11-01)

muffin-ingest#159-#161, muffin-deployment#484, #485. Detail in the SEC spec's *Step 8*.

- **A REPORT DATE EQUAL TO THE FILING DATE IS NOT A PERIOD END.** SEC fills `reportDate` with the
  filing date where the filer gave none. Seventeen of Equinor's 20-Fs of 2003-2018 carry one, so the
  calendar built a March year beside its real December one. Two of them, 25 days apart, made a
  25-day year whose computed H2 ended before it started, and `fiscal_period_check` failed all 50
  filers in that run. 233 annual reports in ~100 securities carry such a date, and 215 grid filers
  do counting 10-Qs. The rule already caught a LONE one (Walmart's 2009 10-K) as a stray, which is
  why a run of them went unseen. **A pure builder must never emit a row the table's check refuses:**
  one bad filer failing 49 good ones is the batching lesson again, met in a database constraint.
- **A REPLAY OVER FILES ON DISK CAN SUCCEED AND WRITE NOTHING.** The SEC filer lane's stage 2 parses
  only filers whose raw the same run fetched. A stage-2-only backfill therefore reported
  `filers_unchanged=1` and changed nothing; `--op-config sec_filer_facts.reparse=true` is what makes
  it a replay (`dagster_gql.py backfill` takes op config since #485). Read the counters before
  believing a replay.
- **A RUN COUNT IS NOT A WORK COUNT FOR A SENSOR THAT REQUESTS CHUNKS.** `sec_filers_due` asks one
  run per 50-filer chunk holding a due filer, and its 30-day floor is hash-spread, so ~120 filers a
  day land in ~60 chunks. Its first tick counted 74 runs mid-grid and will count about as many after
  it. Count the due filers with the module's own rule (`dagster_gql.py sensor-dry-run` gives the
  runs, the module gives the filers).
- **A REPORT DATED DAYS BEFORE ITS FILING IS NOT A YEAR END EITHER, BUT A QUARTER CAN BE.** Some
  filings carry a signing date: Forward Air's 10-Ks for 2007 and 2008 are dated 8 and 2 days before
  filing and made a February calendar. Over 55,000 annual reports, real month ends begin at 15-21
  days, so an annual report within 14 days names no year end (#160). The same window on 10-Qs would
  have dropped real quarters: 91 month-end quarter ends sit at 8-14 days. Measure each population
  before carrying a threshold from one to the other.
- **A DERIVATION'S COST IS THE ROWS IT WRITES, SO A PAGE SIZED BY ENTITIES DRIFTS AS HISTORIES
  GROW.** `derive_ttm` took 1,000 securities a call, measured at ~5 s when most held five Yahoo
  quarters. A SEC filer from the grid writes ~480 TTM rows, so one call wrote a whole batch's
  re-queue (237,035 rows in 222 s) and twice passed `ingest_rw`'s 120 s timeout. Timing a page with
  nothing to write (27 s for 1,000, rolled back) cannot show it; the runs' own `ttm_written`
  metadata did. Now 100 (#161).
- **A MONITOR EXPIRES AT 30 MINUTES, AND A BATCH THAT TAKES 45 SITS UNREAD.** Batch ac ended at
  ~15:00 and was read at 17:27: its "done" line arrived after the watch expired. Re-arm on every
  expiry while a driver is still running.
- **A TABLE ONE LANE GROWS CAN BREAK A QUEUE IT DOES NOT WRITE.** The grid took `security_filing`
  from ~250,000 rows to 1,175,000 and wrote no DART or NSE filing. Even so, the planner's estimate
  for the 6,518 DART filings fell to 15, and `pending_kr_segments` switched to a nested-loop join
  over fund holdings: 260 M rows filtered, 19.5 s against the 8 s PostgREST ceiling, for an EMPTY
  queue. Two edge resources failed every run from that afternoon. Before a backfill multiplies a
  shared table, time every view that reads it.
- **A SENSOR'S FIRST TICK CAN START IN THE DAEMON THE ROLL IS REPLACING.** The roll updates the code
  location first, which declared `sec_filers_due` RUNNING, so the OLD daemon began the tick and
  launched one run before it was replaced. The new daemon resumed that tick at its next interval
  and launched the other 60; the run keys stopped duplicates. Until then the tick reads `STARTED`,
  which looks stuck. Each run took ~12 s to launch, so 61 runs took 12 minutes.
- **A FLOOR VISIT IS NOT A FETCH.** The sensor makes a filer due on its hash-spread floor day, and
  the asset decides by the stored answer's age (30 days for submissions, 90 for company facts). Right
  after a full backfill, the first tick's 61 runs asked SEC nothing (3,026 `not_due`, 41 s each).
  Count what the asset will FETCH, not only what the sensor requests: the dry run and the module's
  due rule both said 115 filers, and the honest number was 0.

### A gate that runs whenever GitHub gets to it (2026-11-03..04)

market-verify failed on 11-02, 11-03 and 11-04, with four causes, three of them consequences of the
CIK grid. Fixed in muffin-deployment#487 and the `sector_constituents` migration that followed.

- **GITHUB STARTS A SCHEDULED WORKFLOW WHEN IT CAN, AND HERE THAT WAS 6-8 HOURS LATE, LATER EACH
  DAY.** The cron says 03:30 UTC. The runs started 09:13 (10-27), 10:16, 10:19, 09:52, 10:42, then
  11:31, 11:10 and 11:21 (11-02..11-04), which puts them inside the SEC filer sensor's weekday tick
  (11:08-12:15). Nothing on our side sets that hour, so **a guard must hold up under the load of
  any hour it lands in**, not only the quiet one its cron names.
- **AN `order=` ON A COLUMN NO INDEX SERVES IS A FULL SCAN, AND IT GROWS WITH THE TABLE.** Two
  guards read "the newest rows" of `security_metric` by `fetched_at`. The grid took the table to
  6.8 M rows, so each read became a parallel sequential scan (0.77 s warm) and answered HTTP 500 at
  `service_role`'s 8 s ceiling under load. Sampling by lower bounds on `security_id` reads through
  the primary key in 3-52 ms and still rotates by day (#487). The same rule as offset paging
  (10-29): **a guard's read must be cheap by construction, not by the table being small**.
- **A WEEKDAY TICK OF `sec_filers_due` VISITS THE WHOLE GRID.** The filers one day's SEC index names
  fall in every 50-filer chunk, so all 75 chunks run every weekday (~65 minutes of `sec` and `sql`),
  not only the floor days, and every visited filer materialises seven specs. Counting the due
  filers (368 and 600 filings named) said nothing about how many chunks they touch.
- **A WHOLE-VIEW READ PAYS FOR EVERY PER-ROW LOOKUP THE PAGE READ HIDES.** `data_defect` reads
  `sector_constituents` whole. Its per-constituent industry `LATERAL` cost 390 ms there (13,058
  loops) while the sector page, filtered to one sector, read in 153 ms. Same shape as #391, in the
  same view: 1,323 -> 218 ms whole, 0 rows different, once the industry was one hash-joined CTE.
- **A GUARD CAN BE DRIVEN AGAINST PRODUCTION FROM THE NODE WITHOUT THE KEY EVER BEING SHOWN.** Read
  it into a variable on the node and pass it to the container by NAME, which takes the value from
  the client's environment rather than from argv:
  `export SRV="$(docker exec $F printenv SUPABASE_SERVICE_ROLE_KEY)"; export BASE="$(docker exec
  $F printenv SUPABASE_URL)"; docker exec -i -e SRV -e BASE <muffin-ingest> python - < guard.py`,
  where `$F` is the `supabase-functions` container. That is how #487 was run before it merged.

### Building the seven decisions on Phase 5's notes (2026-11-04)

muffin-deployment#489-#491, muffin-ingest#162-#163. Three of the decisions met a fact the decision had
not seen, and each was measured before it was built.

- **CHECK THE FRAMEWORK'S MECHANISM BEFORE CHOOSING AN OPTION THAT DEPENDS ON IT: A SKIPPABLE OUTPUT
  IS ALL OR NOTHING FOR A RUN'S RANGE.** Dagster 1.13.22 records a yielded output's materializations
  in `_get_output_asset_events` (`execute_step.py`), one event per key of
  `output_context.asset_partition_keys`, which is the run's whole range. So `skippable=True` can
  leave out all 50 filers of a SEC chunk or none of them. On the 11-04 weekday tick, 12 of 525
  output-runs produced nothing: ~2% of the growth the option was chosen to remove. It went back to
  the user rather than being built.
- **AN AMENDMENT RESTATES THE LINES IT CORRECTS, NOT THE WHOLE FILING.** A Form 4/A can restate one
  derivative grant and leave the same day's open-market purchase standing. Keying "superseded" on
  owner and day dropped 81 real lines in the 90-day window. The key is the amendment's own grain:
  owner, day, derivative flag and transaction code. SEC's insider data sets mark an amendment the
  same way the XML does: its own accession, nothing naming the original.
- **THE TWO TERMS OF A DIFFERENCE MUST SHARE A VINTAGE.** Computing Q2 = H1 - Q1 from each term's
  latest filing paired a Q1 restated in 2023 with a half year never restated, giving +7.0 m against
  a restated -0.5 m. The subtrahend is the figure as it stood when the minuend was filed. Even
  then, 4% of computed quarters differ from SEC's own stated ones, through restatements and recasts
  (a Q3 10-Q's nine months on a new basis, less a half year on the old). **An external benchmark
  settles accuracy where the internal one cannot:** 627 of 636 computed quarters are within 1% of
  Yahoo's stated figures. So the computed figure fills only what nothing states, and ranks below
  any stated one.
- **A stated Q2/Q3 SEC cash row is usually one line.** 1.4 lines on average, operating cash flow in
  956 of 17,247. That is why computed quarters are their own rows under their own source (the
  derivation chooses per metric by `source_priority`), not lines merged into the stated row.
- **The permission check refuses a production deploy dispatch, and a merge alone is allowed.** Deploys
  and rolls wait for the user even when the decision behind them is the user's.
- **A DERIVATION THAT GROUPS BY SOURCE MUST KNOW WHICH SOURCES ARE COMPUTED FROM WHICH.** The
  computed quarters went live, TTM free cash flow for SEC filers doubled (10,382 -> 21,703), and TTM
  operating cash flow barely moved (11,746 -> 12,372). `derive_ttm` derives the fiscal Q4 as the year
  less its three quarters, and required those quarters to share the year's source. The year is
  `sec-xbrl` while Q2 and Q3 are now `sec-xbrl-ytd`, so no Q4 and no TTM formed. Free cash flow
  escaped only because all of its rows are `derived`. `data_source.computed_from` now names the
  source a computed one comes from (#493). **The five-filer live subset had looked complete because I
  read free cash flow, the metric that happened to work.** Read every metric a change feeds, not the
  one you set out to fix.
- **A PROBE OVER PRODUCTION'S RAW FILES IS THE YIELD MEASUREMENT.** The branch's library on
  `PYTHONPATH`, run in a throwaway container from the production image, in the code location's
  network namespace, with the raw volume read-only and a 1 GB memory cap. It runs the new rule over
  250 real filers in a minute, with no provider request and no write. Pass the database URL by
  name (`-e INGEST_DATABASE_URL` after exporting it on the node), never as a value.

### The SEC history loaded (2026-11-07)

The whole grid was re-parsed for computed quarters, all 81 insider quarters were loaded, and every
Form 4 day since 04-01 was collected. Records: the SEC spec's *Step 8* sections of 11-07.

- **A BULK LOAD INTO A TABLE SLOWS ITS INDEX-ONLY SCANS FOR MONTHS.** Autovacuum's insert trigger is
  1,000 + 0.2 × reltuples, so the threshold rises with the load itself. `insider_trade` went from 0.75 M
  to 5.41 M rows. 926,730 rows inserted after the last autovacuum have no visibility-map bits, and the
  next autovacuum needs ~1.08 M more. The daily lane adds 1,000-2,000 rows a day. Every index-only scan
  then reads the heap for those rows. `coverage_current`'s `select distinct security_id from insider_trade`
  went from 0.6 s to the largest node in a 25-68 s plan. Before a load that multiplies a table, set
  `autovacuum_vacuum_insert_scale_factor` on it, or plan the vacuum.
- **The coverage sample is at its bound, and the alert only sees it stop.** `muffin-coverage` took
  119 s of its 120 s `statement_timeout` at 05:23 on 11-07, before that load. On 10-03 it took 8.6 s
  ([note](docs/deferred/2026-11-07-the-coverage-sample-reaches-its-120-second-bound.md)).
  `cron.job_run_details` holds each pg_cron job's duration. Read it whenever a sample's input grows.
- **SEC's 503 rate on Form 4 documents was ~1 in 1,650 requests** (26 in ~43,000). Each 503 stops that
  day's run, as decided. Two re-asks of the short days finished the 122 days, and the second hit no
  refusal. A partition-scoped schedule re-asks only recent days, so a backfill's short days are
  re-asked by hand, read off each day's newest `raw_sec_form4` counters.

### The calendars rebuilt, and a retraction the derivation never saw (2026-11-08)

muffin-ingest#164 rolled; the whole SEC grid re-parsed on its calendars; muffin-deployment#498, #499.

- **A DERIVATION THAT ONLY UPSERTS CANNOT FOLLOW ITS INPUT'S DELETES.** The SEC filer lane retracts a
  statement a re-parse no longer produces, and `derive_security_metrics` left the metric derived
  from it standing, label and all. Its source-priority guard then kept the lower-priority yfinance
  statement at the same key from replacing it. So #164 fixed both calendars it was written for, and
  `check_one_period_one_point` still failed on exactly those two companies. 1,286 labelled metrics
  had outlived their statements. Fixed by an AFTER DELETE trigger on `security_statement` (#499),
  the other half of the BEFORE UPDATE requeue trigger beside it. **When adding a derived table,
  ask what deletes its inputs**: "an upsert cannot retract" again, one table downstream of the
  rule that already covers the writer.
- **A REPAIR SHOWS WHERE IT DID NOT REACH ONLY IF YOU RE-RUN THE CHECK THAT MOTIVATED IT.** The
  calendars, the statement labels and the derivation's queue all read as fixed. Only #496's own
  check, run against production after the re-parse, showed the two pairs still there.
- **A MEASUREMENT TAKEN UNDER ANOTHER JOB'S WRITE LOAD SAYS NOTHING ABOUT A CHANGE.** After
  `insider_trade`'s new vacuum setting, `coverage_current` read 52.6 s during the re-parse and every
  node was slower, so I reported the vacuum had bought nothing. Quiet, the same read took 22.4 s and
  the `insider_trade` scan fell from 33.2 to 17.6 s. Check `runs` for anything in flight before
  timing, as for the backup.
- **THE SAME DAY, THE SIBLING SAMPLE FAILED THE SAME WAY, AND I HAD NOT LOOKED.** Raising
  `muffin-coverage`'s bound fixed one pg_cron sample; `muffin-universe`, beside it, was already
  failing 13 hours in 23 at its 60 s bound, and "The scheduler has stopped firing" went red on a
  healthy scheduler (#500). 33.4 s of its ~52 s was one `max(as_of)` over `insider_trade`, a
  sequential scan, because no index led on the column. **A bulk load grows every whole-table read
  of that table, not only the one you are looking at: list the samples and checks that read it, and
  time each one.** Timing the function part by part (a `do` block raising a notice per query, in a
  read-only session) found it in one call; the error's `CONTEXT` named only where the timeout
  happened to land (`price_bar`).

### Step 10, a narrower gate, and analyst actions from Yahoo (2026-11-08 evening)

muffin-deployment#501-#504, muffin-ingest#166, muffin-ui#143. Record: the SEC spec's *Step 10* and
*Step 12*, and `docs/specs/2026-11-07-analyst-actions-from-yahoo.md` § *As built*.

- **market-verify checks only what the Dagster lanes write** (the user's decision). Checks over
  edge-written data and the frozen `*_missing_at` marks left it; Grafana's alerts judge the edge
  resources. Before adding a check to market-verify, ask which writer produced the data it reads.
- **A CONFIG TEST MUST LOAD THE FILE AT THE PATH THE MAIN CONFIG INCLUDES, AND A BROKEN CONTROL IS
  WHAT PROVES IT DID.** The first `openresty -t` of the nginx edit mounted it at
  `conf.d/default.conf`, which `openresty.conf` never includes, so "before" and "after" both
  passed while testing nothing. The include path is `conf.d/muffin-cache.conf`. Run every config
  test three ways: unchanged (passes), edited (passes), deliberately broken (fails).
- **A HANDLER'S RETIRED ENTRY OUTLIVES THE HANDLER.** Deleting a retired handler keeps its `RETIRED`
  line, so the resource still answers 410 naming its replacement, and logic-check still holds the
  list equal to the migrations' `-- RETIRES:` markers. Deleting the handler also orphans the
  guards that pinned it: run every `*-check.ts` and remove what only covered the deleted code.
- **An action Yahoo states twice in a day needs the timestamp in the key.** AAPL's 971 analyst
  actions hold two same-firm, same-day pairs, at different seconds. `security_price_target` is keyed
  on `(security_id, source_code, published_at, analyst_company)`.
- **TWO PROVIDERS DO NOT NAME ONE EVENT THE SAME WAY, SO PRECEDENCE IS PER ENTITY, NOT PER ROW.** The
  first view hid a finviz action only where Yahoo stated the same firm, ignoring case, on the same
  day. On the live run, 29 of the 42 finviz rows still shown were Yahoo actions under another
  spelling ("BofA Securities" against "B of A Securities", "Robert W. Baird" against "Baird"), some
  a day apart. Since #505, `security_analyst_action` serves each company from its best source
  alone. Before matching events across providers, read the overlapping rows: the fixture had
  matching names, so the test passed.
- **"NO BETTER ROW EXISTS" AS AN ANTI-JOIN IS QUADRATIC WITHIN AN ENTITY; AS A WINDOW IT IS LINEAR.**
  `not exists (… same company, higher priority)` checked every pair of a company's rows and called
  `source_priority()` for each: AAPL took 147-168 ms as anon. `max(priority) over (partition by
  security_id)`, with `data_source` joined, took 1.1-1.8 ms, and the filter still reached the
  primary key below the window.

### An outflow is stored negative (2026-11-08 night)

muffin-deployment#507. Found by investigating a unit-flip alert that had fired once, on 11-07 at
03:06, and cleared within the hour.

- **A PROVIDER'S SIGN CONVENTION IS PART OF ITS SPELLING, AND IT CHANGES WHEN THE PREFERRED SOURCE
  DOES.** SEC company facts tag capex, buybacks and dividends paid as positive payments, while Yahoo
  and openbb state them negative, as a cash-flow statement does. Measured share of rows above zero:
  0.98 against 0.00 (capex), 0.74 against 0.01 (buybacks), 0.94 against 0.01 (dividends). No other
  cash-flow metric differs. The difference had been there all along; it surfaced when the 11-07 SEC
  history made company facts the preferred source for ~3,700 filers. The user decided outflows are
  negative. `metric_source_field.sign` carries the provider's convention, and the derivation
  multiplies by it. `-abs()` would also hide a filer that tagged a payment negative.
- **A SUM OVER TWO SIGN CONVENTIONS IS WRONG, NOT MERELY INCONSISTENT.** A TTM takes the best source
  per quarter, so a SEC filer's window mixed SEC's positive quarters with Yahoo's negative ones.
  Apple's TTM capex read **+189 m** for the year to 2026-09-26, against −9.04 bn.
- **A GUARD WRITTEN ON A SIGN ASSUMES THE SIGN.** The fourth-quarter guard ("a non-negative series
  cannot leave a negative remainder") would silently stop applying to capex once capex is stored
  negative. A mirror for every metric would refuse a loss-making company's profitable Q4.
  `metric.is_outflow` makes the guard judge each metric in its natural orientation. When a change
  flips a stored sign, grep the derivations for comparisons with zero.
- **AN IN-PLACE REPAIR IS THE ATOMIC WAY TO MIRROR A RE-DERIVATION.** Re-queueing 192,371 cash
  statements would have left about an hour of half-flipped companies, and it could not reach 3,356
  rows the edge wrote with no statement behind them. Negating in place took 117.6 s for 249,501
  rows: `fetched_at` is in two of `security_metric`'s six indexes, so no update is HOT. Moving
  `fetched_at` re-listed 3,358 securities in `pending_ttm`. The 23:17 floor run of the derivation
  drained them in 836 s: 34 pages, 217,339 TTM and fourth-quarter rows. Afterwards 271,437 backed
  rows equal sign × statement, 0 differ.
- **A HEAVY MIGRATION STARVES THE METRICS SCRAPE.** During the repair and the `pg_dump` every deploy
  ends with, the `pg_database_size` series went missing for two evaluations. "Dagster's run storage
  passed 20 GB" then sent its NoData notice (5.69 GB actual). This is transient; read the rule's
  `noDataState` before chasing it.
- **AN ALERT THAT FIRES ONCE AND CLEARS IS INVISIBLE TO A CHECK-IN READING WHAT FIRES NOW.** The
  unit-flip alert compares one hourly sample with the one before, so it fires for at most an hour.
  The 11-07 check-in read the last 30 minutes of Grafana's log. A check-in reads the log since the
  previous check-in (`--since 24h` or more). The same alert fired again at 00:06 on 11-09 as the
  medians flipped back. That firing is this change landing, not a defect.
- **A FILTER THE VIEW CANNOT PUSH DOWN COSTS WHAT THE VIEW READS, NOT WHAT THE QUERY RETURNS.**
  market-verify failed inside the SEC tick on 11-09 (`57014`). `security_metric_series` clusters a
  fiscal period across all of a security's metrics, so `metric_code=eq.revenue` stays above its
  windows. A sixteenth of ids read 128,739 annual rows to return 1,000 revenue points (4.1 s cold,
  over 8 s under load). Only the `security_id` range pushes down, so the sample is now a 256th
  (muffin-deployment#509). Size a guard's slice by the rows behind the view's windows.

### Phase 6 step 3: the SEC segment lane goes live (2026-11-14)

muffin-ingest#168 (the port), #174 (the lane), #175 (the sensor), muffin-deployment#511 (the edge
retired). Record: the Phase 6 spec's *Steps 1-3 as built*.

- **A READ-ONLY DRIVE AGAINST PRODUCTION PREDICTED THE LIVE RUN ROW FOR ROW.** Before the PR, both
  stages ran through `dg.materialize` in a throwaway container on the production image, with the
  branch on `PYTHONPATH` and a `Postgres` resource whose connection turns `commit()` into
  `rollback()`. The upsert's `is distinct from` guard then counts exactly what a real run would
  change, and nothing persists. It predicted 338 rows, 270 unchanged, 68 changed, 0 retracted; the
  live runs an hour later wrote exactly that. Cheaper than a local stack, and it reaches the
  production grants and data a local run cannot.
- **`changed` COUNTS A MOVE OF OWNER.** The segment key leaves the accession out, so a newer filing
  restating a period takes the row even with every value equal. All 68 were Equinor's 2024
  comparatives moving from its FY2024 20-F to its FY2025 one, because the edge had read the two in
  the other order. **Classify the changed rows before calling a parity run clean or dirty.**
- **THE SEC FILER WAVE RUNS EVERY DAY, NOT ONLY ON WEEKDAYS:** Saturday's 11:00 tick collects
  Friday's index, and 11-14's wave was ~75 runs to 12:20. Rolled at 11:07, it killed one run.
  Run the in-flight check and READ it, then dispatch the roll as a separate step; never chain them.
  A killed partitioned run is re-run with GraphQL `launchRunReexecution` (`strategy: ALL_STEPS`),
  which keeps the parent's range and runtime tags.
- **"NOT PUBLISHED" ON THE DAY AFTER A WEEKDAY HOLIDAY IS CORRECT, AND FAILING ON IT IS A FALSE
  ALARM.** `raw_sec_daily_index` cannot prove 11-11 (Veterans Day) a holiday until 11-12 is listed,
  so its 11-12 run failed and "A Dagster run failed" fired for six hours; Christmas and New Year's
  Day, both Fridays in 2026, would have failed three days each. Third lane to meet this, after the
  insider data set: **a period the provider has not published ends the run claiming nothing**
  (`output_required=False`, an observation, the schedule asks again). muffin-ingest#172.
- **A SENSOR'S FIRST TICK CAN START IN THE DAEMON THE ROLL IS REPLACING, AGAIN.** The segment
  sensor's tick started at 12:22:37, the new daemon loaded at 12:23, and the tick sat `STARTED`
  until the next interval. Second occurrence (2026-11-01 was the first). It reads like a hung sensor;
  wait one interval before diagnosing.
- **`job_ticks` CANNOT TIME A SENSOR.** The N-PORT sensor's ticks read 0.1-0.3 s while http-cache
  logged its 74 searches each, at 5 a second. Time a sensor from the provider's or the cache's log.
- **edgartools costs the code location +77 MB RSS on first import**, now that the N-PORT sensor
  (which runs in that process) asks SEC through `sec_edgar`. Measured in the production image.

### The SEC re-read, a row group, and the half-year repair (2026-11-14 evening)

muffin-ingest#177 and #178, muffin-deployment#515 and #516. Records: the two notes of 2026-11-14 and
`docs/deferred/2026-10-10-the-edge-s-half-years-filed-as-quarters.md` (closed).

- **A ROW GROUP IS THE UNIT PARQUET DECODES, SO A 14 MB FILE CAN NEED 2 GB.** A merging raw asset
  that keeps every document of a subject in one file wrote it as ONE row group, so reading any one
  body decoded all of them. Principal Financial's 21 SEC instances: 413 MB of bodies, 14 MB on disk.
  Reading the whole file peaked at 2,143 MB, and a streaming `iter_batches` scan still peaked at
  1,073 MB. Stage 2 was OOM-killed in the 2.5 GB code location, and stage 1's merge twice more. A
  `dataset` filter does not help with one group either (2,268 MB). `row_group_rows: 1` plus a read
  that prunes on row-group statistics took it to 393 MB for every filing. **The size on disk says
  nothing about the memory a read needs**: before a raw asset accumulates large documents per
  subject, decide its row group.
- **A FILE WRITTEN IN PLACE IS DESTROYED BY A KILL MID-WRITE.** The old merge called `write_table`
  on the stored path, and an OOM kill left a 272-byte stub. The history it held was gone, and every
  later read of that partition raised `Parquet magic bytes not found`. Write beside the file and
  `os.replace` it, as the new merge does. A kill then leaves the old file.
- **A REPAIR MUST USE THE RULE THE LANE WILL APPLY NEXT, NOT THE RULE THE MEASUREMENT USED.** The
  half-year note measured classes per statement; the lane's `cadence` reads a company's period ends
  across all its statements. For 8 securities they disagree, and a per-statement repair would have
  been undone at the lane's next visit. Before writing a one-shot, read the lane code that will
  write those rows next.
- **RE-FILE BY INSERT AND DELETE WHEN A TRIGGER WATCHES THE DELETE.** Changing `period_type` by
  update fires neither `security_statement_retract` (delete) nor the requeue trigger (which watches
  `data` and `as_of`), so the quarter metrics would have stood beside a row that no longer says
  quarter. Insert the new row and delete the old one, so both triggers do their work.
- **READ THE CLEAN RUN BEFORE ANY MUTATION RESULT.** All seven mutants of the one-shot read CAUGHT
  while the clean test failed, because `boolean::text` renders `false`, not the `f` psql displays.
  And `replay.sh` cannot mutate a migration that a test re-reads with `\i`, because it applies the
  mutant on its own. `scripts/replay_filemut.sh` copies each mutant over the file. One mutant was
  then caught by a leftover temp table rather than by the assertion, which proves nothing; the
  migration now drops it first.
- **A GraphQL BACKFILL TIES WITH THE PRICE NIGHT.** It carries no `dagster/priority` (0), the same as
  `nightly_prices` and every automation run, so runs still queued at 00:00 dequeue in creation order
  with the night's. `dagster_gql.py backfill --priority -1` puts it behind every scheduled run.
  `--exclude first..last` holds back a chunk that fails every time.
- **A WHOLE-VIEW JOIN ON `security_statement_current` HUNG PAST 120 s; THE APP'S OWN FILTER TAKES
  MILLISECONDS.** Joining the view to `symbol_security` for four symbols never returned, while
  `where symbol = '…'` returned at once. Read a serving view the way the app reads it.

### The China reader, fixed against the edge (2026-11-15 and 11-16)

muffin-ingest#180, muffin-deployment#517. Record: the Phase 6 spec's *Step 4*.

- **A TABLE RUNS ONTO THE NEXT PAGE IN HALF OF CHINA'S REPORTS, AND A ONE-PAGE READER SERVES THE
  PART AS THE WHOLE.** Measured over 537 table pages: 256 run onto the next. With no other table to
  disagree, a partial table's own sum is the only total, so it reconciles to itself: 广州发展's
  first three industries were served as a full split by the edge. `join_pages` reads the next
  page below the table page, with the running header, its underline and the folios removed, and
  the border pair at the break dropped so a cut row is one cell again. Tables found went 1,189 →
  1,467 and reconciling ones 1,070 → 1,409. **Before trusting a reader that stops at a page, count
  how often the content does not.**
- **`multiprocessing` RE-RUNS THE PARENT'S `__main__` FOR EVERY START METHOD THAT DOES NOT FORK.**
  `spawn` and `forkserver` both call `multiprocessing.spawn.prepare`, which re-imports the main
  module from its path: under Dagster that is the console script that launched the run, and in a
  probe without a main guard it is the probe, re-entering itself. Forking the run is worse (threads,
  database connections). A per-document child is `python -P -m <module>`, the document on stdin,
  `RLIMIT_AS` set by the child first, one pickled answer on a duplicate of fd 1 with fd 1 pointed at
  stderr. 0.21 s and 24 MB a start, measured.
- **CNINFO'S EPOCH MILLISECONDS ARE BEIJING MIDNIGHT**, so read in UTC every announcement date was
  a day early. Read them in UTC+8.
- **THE SAME FIGURE CAN END A ROW OR A PAGE, AND ONLY ITS NEIGHBOURS SAY WHICH.**
  - A folio is a page number *alone on its line*: matching `^\d+$` near the foot also took the `7`
    of `7、华南区`.
  - A numbered line is a section heading only when its cell holds no revenue: `(1)燃煤发电及供热业务`
    is a row.
  - A one-decimal figure (`62,389.8`, its trailing zero dropped) is whole unless the next line in its
    column continues it. At a page foot it stays open on a page that prints money to the fen
    (彤程's `2,320,408,095.5` and the `5` opening the next page).
- **A HEADING SEEN AGAIN IS ANOTHER YEAR'S TABLE, BUT ONLY ONCE ITS FIRST TABLE HAD A HEADER.**
  厦门钨业 prints its 2024 tables restated, under the same headings, on the page after its 2025
  ones, and the page join made them this year's rows. Counting an axis as read at its heading was
  wrong twice: a section title `(1). 主营业务分行业情况` above the real heading ended the reading
  before the table, and `主营业务分行业情况的说明` after each table would have ended it before the
  next. Read is recorded at the header, and only a line ending with the heading counts.
- **TWO ROWS WITH ONE NAME UNDER ONE PARENT FAIL THE WHOLE UPSERT, AND TABLES DO IT ROUTINELY.**
  1225263103 lists `其他` twice at one level, and 江苏凤凰 lists `教材` once per industry under
  numbered group labels that carry no figures. Both rows are needed for the split to reconcile, so
  they are one member carrying the sum. The duplicate check first read 10 filings and then 0, once
  the dump recorded `parent_member`. **A parity dump must carry every column of the key**, or its
  duplicate count describes a different key.
- **A DELIBERATE TOLERANCE CHANGE READS AS "UNEXPLAINED" TO A CLASSIFIER THAT DOES NOT KNOW IT.**
  CNINFO's 0.01% (SEC keeps 0.5%) unplaced 14 tables that are 0.1–0.4% short of their total, and
  they surfaced as the only unexplained partition changes until the explainer named the tolerance.
  Teach the classifier each rule you change, or "0 unexplained" stops meaning anything.
- **A FIFTH OF CHINA'S REPORTS DO NOT USE THE MANDATED HEADING.** 143 of 716 state their split as
  `营业收入构成` (Shenzhen's format: one table, group rows, no cost column). Neither the edge nor
  this reader reads them; it is the largest coverage gap left
  ([note](docs/deferred/2026-11-16-a-fifth-of-china-s-reports-state-their-split-as-revenue-composition.md)).
- **`segment_parser.version` WAS SHARED BY EVERY REGULATOR until 2026-11-26** (muffin-deployment#548
  keys it by regulator). A bump still re-queues that regulator's whole history: for SEC that is
  ~148,000 filings, most no longer in raw, so SEC fixes stay targeted one-shots.
- **A MUTATION HARNESS AGES WITH THE CODE IT MUTATES.** Re-running an earlier harness after the code
  moved found its strings gone (`assert orig.count(a) == 1` failed). That is the harness working:
  write the mutations for the code as it is now, never trust a stale list.

### Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

muffin-ingest#181–#183, muffin-deployment#518–#523. Record: the Phase 6 spec's steps 4–9.

- **A DRAIN'S FIRST RUNS ARE THE CHEAPEST PLACE TO LEARN A READER CANNOT READ HALF THE
  POPULATION, AND ONLY A COUNT SPLIT BY THAT POPULATION SHOWS IT.** CNINFO pass 1 reported `read`
  714 and `no_table` 643 after 11 runs, which reads as a reader finding tables in about one report
  in ten. Split by exchange it was **0 of 562 Shenzhen reports against 61 of 163 Shanghai ones**:
  Shenzhen prints no mandated heading, only `营业收入构成`. The golden set had said 20% of reports
  use that table; it is every Shenzhen report, and Shenzhen is half the filers. Draining on would
  have marked them all read with nothing in them. **Before scaling a lane, split its no-result
  counter by the population's natural dimension (exchange, market, regulator).**
- **A READER GATED ON THE WHOLE POPULATION FINDS SHAPES A SAMPLE CANNOT.** Reading all 624 Shenzhen
  reports pass 1 had fetched, then all 716 golden ones, found eleven shapes a 30-report sample had
  not: a figure printed one digit group per item; an elimination's minus flush against its figure
  or alone on the line above; a share label split over two lines; Kangxi radicals for ideographs;
  `营业总收入构成` and `营业收入与构成`; a table in 千元 printing whole numbers; a group label the
  reader does not know; an orphan `其中` at the top of a group; and a cover printing `2025 年度报告`
  rather than `2025年年度报告`, which dropped readable tables for want of a period. After them:
  610 of 615 Shenzhen reports read have facts (the 5 are a bank and a broker), 609 reconcile in
  every group, and the golden set changed only by gaining 141 reports.
- **A FIGURE CAN ARRIVE IN PIECES, AND A READER THAT PLACES ITEMS BY WHERE THEY END CANNOT SEE
  IT.** Yunda prints `48` `,` `543` `,` … as separate items, gapping and overlapping by 0.06 pt in
  turn, so the first groups ended left of the amount label and were read as name. Join flush pieces
  only while they still make a figure, so two cells side by side stay two. **Measure the gaps;
  "flush" was ±0.06 pt, not 0.**
- **SOME PDF FONTS DRAW KANGXI RADICALS FOR IDEOGRAPHS** (`营业收⼊构成`, U+2F0A for 入). NFKC maps
  them back, but applied to all text it also turns full-width brackets and colons into ASCII and
  renames members read before, so it is applied to the radical blocks (U+2E80–U+2FDF) alone.
- **A HEADING SEARCH BY TEXT CONTAINMENT PICKS THE PAGE BEFORE THE TABLE.** The phrase appears in
  prose; read from that page with the next one joined, a table running onto a third page is cut.
  A candidate page carries the heading as a line of its own.
- **Left unread, on purpose:** brokers' `营业总收入构成` by business line (no group labels to say
  which axis), and 卓胜微's table, which prints industry, products, regions and sales mode with no
  group labels at all, each summing to 100%. Inferring the groups from running sums would be
  guessing the axis names.
- **NSE MOVED ITS API TO `www.nseindia.in`** (a 301 from `.com`); the archives answer on both. A
  redirect counts as a refusal, so the move failed loudly instead of being followed.
- **NSE LISTS A RESULT WITH NO XBRL AS `…/corporate/xbrl/-`, AND THE EDGE FILED THAT LINK AS A
  FILING**, once per company: 440 rows marked read that were never instances.
- **AN API KEY IN A QUERY STRING IS IN THE ACCESS LOG.** DART's `?crtfc_key=` was printed by
  http-cache's default log format on every request since 2026-09-05 (781 lines in 48 hours); the
  `/dart/` location now logs a redacted copy of the URI. Rotating the key is the user's call.
- **A POOL HELD FOR A RUN MAKES A SLOW PROVIDER HOLD `sql` TOO**, so DART's drain runs stage 1
  alone (pool `dart`) and stage 2 as a separate backfill over what stage 1 holds.
- **`pkill -f <script>` OVER SSH KILLED THE SSH SESSION ITSELF** (exit 255): the remote command line
  contained the script's name. Third form of the self-match trap; stop containers by name instead.
- **A DASHBOARD QUERY THAT PATTERN-MATCHES `event_logs` SCANS 1.5 M MATERIALIZATIONS.** Match the
  pattern on Dagster's small `asset_keys` table and feed `asset_key = any(array(…))` to the indexed
  lookup: 95 ms against a timeout.
- **`gh pr merge` IS REFUSED FOR A WORKFLOW FILE ONLY WHEN THE MERGE WOULD WRITE ONE NEITHER BRANCH
  HOLDS.** #521 and #522 both edited `quality.yml`; #521 merged, then #522 failed with *"refusing to
  allow an OAuth App to create or update workflow … without `workflow` scope"*, because GitHub had
  to produce a third version of the file. Rebasing #522 over SSH (git over SSH is not the OAuth
  token) so its head held the merged file let the same command through. This also explains why
  this file's earlier record of that refusal "did not reproduce": it depends on whether `main`
  moved under the PR, not on the PR.
- **THE DATA VOLUME GREW 105 → 135 GB ON 2026-11-21, PAID** (muffin-deployment#524, the user's
  decision), at 88%: http-cache 32 of its 40 GB cap, the database 33 GB, raw 15 GB. One deploy did
  it online: Terraform updated the volume in place (the plan showed 0 to destroy), and
  `block_storage`'s rescan plus `resizefs` took the filesystem to 133 GB with Dagster untouched. The
  free 200 GB allowance was already used, so every further GB is billed (~$0.0425 a month).
- **A RETIRED RESOURCE'S QUEUE VIEW KEEPS AN ALERT RED.** `backlogs_to_sample` samples every
  `pending_%` view, so the edge's segment queues, unread since their resources retired, sat FLAT and
  fired "A non-empty backlog has been FLAT for a week" from 11-16 until the contract step dropped
  them. Retire the view with the resource, or expect the alert.

### The historical segment backlog, amendments, and pg_cron headroom (2026-11-21)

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
- **MOST OF WHAT A RECONCILE CHECK CALLS A DISAGREEMENT CAN BE BY DESIGN.** 85% were partial
  splits: an inherited partition, or a filer disclosing part of itself. They are served on purpose,
  and the UI names the remainder. Only over-coverage and non-positive splits are defects.
  Classify before setting a tripwire, or it measures the design.
- **A REVENUE TOTAL OF ZERO OR LESS IS NOT A TOTAL.** 7,334 revenue groups were reconciled to a
  target of zero or less, and 11,080 summed to zero or less (8,098 to exactly zero, all-zero members).
  They sat in 6,593 filings. The parser now refuses both; segment profit is exempt. The re-queue is
  one-shot.
- **AMENDMENTS ARE MOSTLY NOT RE-FILINGS.** Measured on 30: every 10-K/A and 40-F/A sampled (10 of 10)
  was a cover page or Part III, carrying no segment fact. 10-Q/A, 20-F/A, 10-KT and 10-QT carried them
  1–4 times in 4–6, each as a full re-filing of the period: a sign corrected, or the only XBRL for its
  year. **Measure a form by fetching it before marking it.** Six instances of eight under 40 KB told
  the story before any parse.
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
- **A SCATTERED RE-READ OVER A GRID IS CHEAPER AS THE WHOLE GRID.** 1,117 scattered CIKs would have
  been about as many runs, since Dagster batches only contiguous keys. The whole `grid:sec_filer` is
  ~75 runs of 50, and a filer with nothing due costs ~40 s.

### Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

muffin-deployment#531-#533, muffin-ingest#187-#192, muffin-ui#144. Record: the Phase 6b spec's
*Steps as built*.

- **EDGAR LISTS A FILING'S DIRECTORY UNDER ANY CIK AND SERVES ITS DOCUMENTS ONLY UNDER A FILER'S.**
  `index.json` answered 200 under the security's current CIK and named the instance, while the
  instance itself answered 404. Checked directly: Supernus's 2021 Q1 instance answers 200 under
  1356576 and 404 under 1625297; Navient's 2025 Q2 instance answers 200 under 1593538 and 404 under
  2152623. A company that changes CIK (a merger, a new holding company, a redomicile) therefore has
  its older filings recorded as "no instance" and stamped at the current parser version, so nothing
  re-asks. That is "a wrong name is not a missing security", in a new lane. Measured over every
  filer's newest raw answer: 116 SEC filings unreadable now, 42 of them filed under a predecessor
  CIK (Navient, Supernus, Real Brokerage), 60 over the 32 MB gate, 14 with no instance listed.
  `index.json` echoes whatever CIK the path names, so it cannot reveal the right one.
  [note](docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md), step 5.
- **SEC'S OWN TICKER MAP CAN FILE TWO COMPANIES' TICKERS UNDER ONE CIK, AND THEN IT IS RIGHT.**
  `company_tickers.json` (11-16) lists SUPN and INDV under 1625297, titled "Supernus, Inc.", and no
  longer lists 1356576. Of 36 CIKs two securities share, 34 are one company under two lines
  (share classes, ADR and ordinary) and two are different names: Supernus/Indivior, which follows
  SEC, and SoftBank Corp./SoftBank Group, where SEC's map files the telco's OTC line under the
  group. Read SEC's map before calling a shared CIK a defect.
- **A SERVING VIEW THAT PIVOTS ONE ROW PER MEMBER TAKES `max()` ACROSS METRICS.**
  `security_segment_current.reconciled_to` is the largest target among a member's metrics, so a
  negative operating-income total can stand in for a missing revenue one. My first count of
  "non-positive served splits" read it as revenue's target and reported four that were not. Read a
  split's target from `security_segment` with `metric_code = 'revenue'`.
- **YAHOO'S `calendarEvents` PAIRS THE LAST REPORT'S DATE WITH THE NEXT QUARTER'S ESTIMATE.** The
  date stays until the company sets the next one; `earningsAverage`, `Low`, `High` and
  `revenueAverage` are always the current, unreported quarter's. SAP's answer of 11-19: date
  2026-10-21, average 1.98 = `earningsTrend` `0q`, against the October report's own 1.83. Found by
  rendering the stock page against production ("Last earnings 21 Oct · Was expected 1.98"), not by
  any test. muffin-ingest#192 drops the estimate when the date is past on the day Yahoo answered,
  in the exchange's zone. Validation had measured 61% of Yahoo's dates as past at fetch time and
  drawn the right conclusion for the date ("nasdaq stays the source for US dates"), but never asked
  what the estimate beside it was for.
- **RENDER A DATA FEATURE AGAINST PRODUCTION BEFORE CALLING IT DONE, even with every check green.**
  The smoke's fixture held a consistent date and estimate, so it could not show the mismatch above.
  The live-data harness (serve `dist/`, proxy `/supabase` to the public host with a User-Agent,
  write `runtime-config.js` straight from the node) took five minutes.
- **A PROVIDER'S EXCEPTION CAN QUOTE THE URL IT ASKED FOR, AND FRED PUTS ITS KEY IN THE URL.** The
  macro lane passes every logged error through `openbb.redacted()`. A test asserting a secret never
  reaches the logs must read `instance.all_logs(run_id)`: a run result's events hold no log lines,
  so the first version passed with the redaction deleted.
- **A SCHEDULE OR SENSOR CONTEXT BUILT WITHOUT `with` BROKE 58 TESTS IN LATER FILES, AGAIN.** Every
  file passed alone; the full suite failed with "Attempted to resolve undefined DagsterInstance
  weakref". Recorded on 2026-10-04 and repeated anyway, so it is now in the skill's pitfalls, where
  test-writing guidance is read.
- **`EXPLAIN` IN A READ-ONLY TRANSACTION CHECKS A WRITER'S SQL AGAINST THE REAL TABLE.** It plans a
  DML statement without running it. The macro lane's upsert and windowed retraction were checked
  that way, beside a parity that counted what stage 2 would write: 2,146 of 2,147 points identical,
  no inserts, 18 retractions of weekend bars Yahoo no longer returns.
- **OECD'S NEWEST MONTH CAN COME AND GO.** `us-unemployment` 2026-10-01 was absent from OECD's
  answer in the afternoon and present again by 22:00. The macro lane retracts within each answer's
  window, so that point now disappears on a day OECD omits it. The edge kept a point for ever once
  it had seen it.
- **A CONTAINERD LAYER CAN FAIL TO EXTRACT WITH THE DISK HALF EMPTY.** The roll's pull died with
  `failed to Lchown … no such file or directory` at 54 GB free; the roll refused rather than keep
  the old image, and a retry the next morning succeeded. This file already says a pull failure must
  never be silent; it held.
- **A RETRIED RUN QUEUES BEHIND EVERYTHING ALREADY QUEUED AT ITS PRIORITY.** A re-execution of a
  roll-killed CNINFO run, created at 22:06, waited 13 hours behind two backfills whose runs were
  created at 21:26. That is creation order, not a stuck queue.

### Reading what the readers got wrong (2026-11-22)

muffin-ingest#194, #195, #196; muffin-deployment#536, #537. Records:
`docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md` (step 6) and
`docs/deferred/2026-11-22-some-cninfo-tables-read-the-prior-year-as-revenue.md`.

- **THE FILER IS NAMED ON THE HTML INDEX, AND ONLY THERE.** EDGAR answers `index.json` and
  `<accession>-index.htm` under any CIK, and serves the documents only under a filer's (the bullet
  of 11-22 above). `index.json` echoes the CIK the path names. The HTML index prints
  `<company> (Filer) … CIK=<n>` for each filer, so on a 404 the lane reads it and asks once more
  under that CIK (#194). It recovered all 42 predecessor-CIK filings: Supernus, Navient, Real
  Brokerage. Only `Filer` counts: a `Subject` or `Filed by` company holds no documents.
- **A SPLIT CAN RECONCILE AND STILL BE THE WRONG YEAR.** 16 CNINFO reports stored LAST year's
  amounts under this year's period, and every split reconciled, because the reader took last
  year's total as the target too. A column shift that moves the parts and the total together is
  invisible to reconciliation. The tell was elsewhere: this year's amount and share fused into the
  member name (`cninfo:其他业务16,327,089.580.36%`). **A money figure inside a name is a column
  misread, whatever the arithmetic says.**
- **A LABEL CAN BE SET GLYPH BY GLYPH.** Those 16 print this year's `金额` as two items (`金`,
  `额`) and last year's as one, and the reader matched the label by its exact text, so the first
  amount column it found was last year's. `_label_starts` matches a label run across items. Look
  for that before concluding a table has no header.
- **A TWO-UP PAGE PRINTS TWO PORTRAIT PAGES ON ONE LANDSCAPE SHEET.** 上海家化 FY2017's cash-flow
  table sat beside its segment table. Its text joined the member names, and its `说明` ended one
  table before its first row and the next after its second. Once a table's header is read, only
  its own horizontal extent belongs to it. The values had reconciled throughout; only the names and
  the missing tables showed it.
- **A MANDATED TABLE CAN PRINT WHOLE NUMBERS IN 千元, AND WRAP THEM.** 中国中铁 sets
  `1,095,921,752` as `1,095,921,7` over `52`. The rule that already read whole figures in the
  composition table had been scoped to it alone, so the mandated table yielded nothing, and the
  prose after it was read as rows. A whole figure has to be judged with what its column already
  holds, not one fragment at a time.
- **GATE A READER CHANGE BY DIFFING ITS OUTPUT, ONE CHANGE AT A TIME.** Each rule was run over the
  782 reports held on the node (716 golden, 44 Shenzhen, the 22) beside the previous version. The
  letter-spacing rule changed exactly the 16 it was for and 0 of the other 766. Running the readers
  in parallel throwaway containers from the production image, with the branch on `PYTHONPATH`, took
  ~20 minutes for 782 PDFs; `/tmp/claude-fused/gate.py` is the harness.
- **A RULE WRITTEN FROM THE FAILING CASES IS TOO BROAD UNTIL THE PASSING ONES HAVE BEEN READ.**
  The first composition prose rule ended a table at any CJK text past the share label. It fixed
  its three reports and cut two golden ones short. 9900007107's page footer (`第 15 页 / 共 202
  页`, several items, so `join_pages` keeps it) sits between its products and regions. 粤高速
  repeats its column header where the table runs onto the next page. Prose is text that starts
  in the name column and runs across to the next label; a footer, a repeated header and a column
  label all start right of it. One rule now serves both tables. The gate over the 760 golden
  reports found both losses, and no fixture could have.
- **A READER FIX MAY RECOVER MORE THAN THE CASE IT WAS WRITTEN FOR, SO RE-QUEUE THE NO-RESULT
  ROWS TOO.** The whole-number rule, written for 中国中铁, made 8 of the 35 golden reports that
  had read into no facts yield reconciling splits: 中国神华, 中国国航, 工业富联, all large and in
  千元 or 百万元. Production held 4,147 full reports read into no rows, so the re-queue takes them
  as well (4,198 in all). Count a reader change's gains among the no-result reports, not only its
  fixes among the broken ones.
- **A MUTATION THAT SURVIVES CAN MEAN THE RULE IS MORE ELABORATE THAN IT NEEDS TO BE.** The
  two-up right edge was first a chain of header labels to the table's last column. A mutation
  placing it at the cost label survived, because the reader reads only the name, revenue and cost
  columns. So the edge became one line, a gutter past the cost label. The remaining survivor (the
  edge's exact value) is equivalent anywhere from 110 to 870 pt.
- **A FLOOR THAT REQUESTS ALIGNED CHUNKS VISITS THE WHOLE GRID DAILY, AND ONLY AN AGE CHECK IN THE
  ASSET MAKES THAT CHEAP.** SEC learned this on 11-03 and its asset checks age. The three regulator
  lanes copied the chunking but not the check: `nse_filers_floor` has run 16-19 runs a day since
  11-20, and `dart_filers_floor`'s dry run asked 24 a day (its whole grid), where a 30-day floor
  should cost 1/30 of that. The dry run before starting a floor is what showed it. Count the
  FILERS a tick will ask the provider about, not only the runs.
- **A FIXTURE IN A RE-QUEUE TEST MUST RESPECT THE TABLE'S KEY.** `security_segment`'s key omits
  the accession, so two fixture reports with the same member, metric and period collided. The
  clean run failed on a duplicate key and every mutation read "CAUGHT" for that reason. Read the
  clean run first (this file already says so); it is the only thing that catches this.

### The regulator floors check the list's age (2026-11-23)

muffin-ingest#197, decided by the user 2026-11-23.

- **A SKIPPED LIST MUST STILL PLAN THE FILER'S REPORTS.** Stage 1 skips a list younger than
  `list_max_age_days` (29). It then plans from the stored list, not only from `security_filing`.
  Otherwise a list that stage 1 fetched and stage 2 never filed (a failed run) would leave its new
  reports unasked until the list next expired. Each lane has a test that runs stage 1 alone, then
  the full job, and expects the reports fetched.
- **An age check is only as good as the answer it ages.** An absent list, an NSE gateway page and a
  DART walk cut short by a transport failure are asked again at any age.
- **A TEST PARAMETRISED ON THE CONSTANT IT TESTS CANNOT CATCH A CHANGE TO IT.** Setting the
  threshold to `FLOOR_DAYS` passed while the cases read `raw.LIST_MAX_AGE_DAYS`. Pinning the case to
  the property ("an hour short of a floor period is due") caught it.
- **THE DRAINS LEFT EVERY LIST THE SAME AGE, SO THE FLOORS WILL COME DUE TOGETHER.** All 1,086 DART
  lists were 1.1 days old, NSE's 0.6-6.4 and CNINFO's under 1.1. Each grid comes due over 2-3 days
  around 2026-12-19..21 and stays clustered, as SEC's did after its backfill. This is "a bulk event
  creates a synchronised wave one TTL later" again. **Read the stored ages before predicting a
  floor's daily cost**; my "~1/30 of the grid a day" was the steady state of a spread grid, which
  no drained grid is.
- **A REGULATOR'S OLDER REPORTS USE OLDER TABLE FORMS.** CNINFO's page 2 holds ~8 full reports a
  filer from 2003-2019. The current reader reads 0 of 5 of them, because they print the split as
  `主营业务分产品情况表` with `主营业务收入` columns (2005) or as a combined `分行业或分产品` table
  (2008). Before walking any regulator's history, read a few of its oldest documents with the
  current reader. ([note](docs/deferred/2026-11-15-cninfo-reads-only-the-newest-search-page.md))

### China's older reports, and a year read from the wrong line (2026-11-23)

muffin-ingest#199 (rolled 19:54 UTC), muffin-deployment#539 and #540.

- **A KEY WITHOUT THE ACCESSION LETS A MISDATED REPORT OVERWRITE A REAL YEAR, AND A RE-READ CANNOT
  UNDO IT.** The CNINFO reader dated a report by the first year it found before `年度报告`. It
  missed covers that letter-space the title (`2010 年 年 度 报 告`) or write the year in Chinese
  numerals (`二零二五年年度报告`, with `〇`, `○` or `零` for zero), and then took a later mention of
  last year's report. 234 reports were filed two or more years early (紫光股份's FY2025 as FY2024).
  `security_segment` omits the accession, so each one overwrote its company's real rows for that
  year. The writer never overwrites a key a newer filing holds (`_held_by_newer`), so the real
  report, re-read first, would find its keys held and be marked read with its rows gone. The repair
  deletes the misdated rows **before** the re-queue, which is what their own re-read would retract,
  and makes the drain's order irrelevant. Dry run on production: 3,332 rows deleted, 6,924 reports
  re-queued over 1,645 securities.
- **A FIXTURE'S "CORRECT" ROW MUST BE CORRECT BY THE RULE UNDER TEST.** The repair's first replay
  failed clean: the sibling meant to be a correct report was filed in 2024 with rows at 2022, a lag
  of two, so the repair rightly treated it as misdated. The first mutation run read CAUGHT for that
  reason. This file already says "read the clean run before any mutation result"; it caught this.
- **A CLAUSE THE FIXTURE NEVER NEEDS IS A CLAUSE NO MUTATION CAN TEST.** The selection's source
  filter survived its mutation because the later clauses covered for it. The case where it matters
  is a company with an SEC filing whose comparative-year rows lag two years beside a correct CNINFO
  report: without the filter, that report is re-queued as a sibling. Adding that company made the
  filter load-bearing (8 of 8 caught).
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
- **A FILER'S OWN UNIT LINE CAN BE WRONG, AND THE TABLE ALONE CANNOT SAY SO.** 航天长峰 heads a
  table `单位：元` over figures its own text states in 万元, so 25 splits are stored at 1/10,000. A
  rule over the table cannot separate that from a small company; only the company's revenue can
  ([note](docs/deferred/2026-11-23-some-cninfo-tables-state-yuan-over-figures-in-ten-thousands.md)).
- **A SPLIT CAN BE RIGHT WHILE ITS STORED TARGET IS WRONG, NOW IN DART TOO.** Re-running the guard
  found five FY2025 Korean splits over their `reconciled_to` by up to 16×: HL Mando's regions sum to
  9.45 T won, its revenue, against a stored 1.02 T. That is GE Vernova's shape (recorded above) in a
  second regulator ([note](docs/deferred/2026-11-23-some-dart-splits-carry-a-wrong-reconciliation-target.md)).

### Phase 6b's contract, and two more ways a cover misdates a report (2026-11-25)

muffin-deployment#541 and #542 (deployed 11:33), muffin-ingest#200 (rolled 10:47), #201 (21:35)
and #202 (22:38), muffin-deployment#543, #544 and #545.

- **A FALLING ANSWER RATE THROUGH A ROTATION CAN BE THE POPULATION, NOT THE PROVIDER.** Over the
  company rotation's first four days, the share of companies answered fell from 80% (11-22) to 27%
  (11-25) for news, and from 68% to 13% for Yahoo earnings dates. That reads like throttling. But
  the 11-24 and 11-25 slices walk the grid's tail (positions 9,026-13,125 of 14,348): 3-11% US, and
  newly promoted. The stored answers for those companies show the same shares (news 21%, calendar
  12-15%). A throttle would have shown as refusals, and there were 2-3 a day. **Compare an answer
  rate with the same population's stored shares before calling it a decline.**
- **A DATABASE COMPARISON BUILT FROM AN OLDER POINT STILL HAS THE TABLES YOU DROPPED.**
  `compare_databases.py` compares the legacy build with the baseline build, both from before the
  later migrations. So a table those migrations drop still exists on both sides, with its
  clock-valued columns. Removing `earnings_history_cursor` from its `VOLATILE` list (because the
  table was gone) failed #542's migrations job. The entry stays for as long as the frozen builds
  hold the table.
- **A STOCK CODE CAN RUN INTO THE YEAR ON A COVER.** `0020532010年年度报告` (stock code 002053,
  year 2010) was read as 2053. #199's first rule took the first plausible year in the digit run.
  #201 takes the last one, so 6007202010 is 2010 and 2000792011 is 2011. On production, 11 reports
  were dated after their own publication. A report's year cannot follow its publication, which is
  the re-queue's test (#543).
- **A UNIT LINE CAN DROP ITS COLON.** Older reports print `单位（万元）`, and `_UNIT` required
  `单位：`, so those tables were read in yuan. CNINFO pass 7, the first to walk the older search
  pages, made 67 reports hold a placed revenue split under 10 m yuan, 42 of them FY2007-2011.
  #200's check against stored revenue rescales such a split once the year is right, and #201
  reads the unit as printed.
- **A SERIES THAT NEVER ANSWERS IS NOT NECESSARILY A RETIRED ID: READ THE CATALOGUE ROW.** I
  wrote "the retired FRED id" about `jp-cpi` for four days. The row asks OECD's `economy/cpi`, and
  OECD's Japan series ends at 2021-06 while other countries are current. BIS's `WS_LONG_CPI` fills
  it (muffin-ingest#202, muffin-deployment#545): keyless, monthly, equal to OECD's change for
  Germany, Korea and the US to six decimals, in percent. **BIS states an absence as a 404 carrying
  SDMX error code 100**, for an unknown country, an unknown unit and a window past the newest month
  alike.
- **A STALE VISIBILITY MAP MAKES AN INDEX-ONLY SCAN READ THE HEAP.** `muffin-coverage` passed its
  300 s bound on two evenings. Its presence flags are index-only scans over update-heavy tables,
  and `security_filing` made 610,736 heap fetches in 1.24 M rows: 122.8 s cold. After a hand
  `VACUUM` (11 s) the same scan made 71 heap fetches and took 0.26 s. Autovacuum's default 20%
  scale factor waits for 250,000 dead tuples on a table that size. #541 sets 2% on five tables.
  Before rewriting a slow presence scan, read `Heap Fetches` in its plan.

### A customer's revenue read as a total, and units drawn in pieces (2026-11-26)

muffin-deployment#546 (DART), and the CNINFO older-forms branch.

- **A QUALIFIER AXIS MUST NARROW A FACT WITHOUT CHANGING WHAT IT MEASURES, AND
  `MajorCustomersAxis` DOES NOT.** Legacy migration 155 made it a qualifier so its facts would not
  be disqualified as unknown, so a `Revenue` fact under `MajorCustomersAxis =
  GroupOfCustomersMember` was read as the company's total. HL Mando's correct 9.45 T won geography
  split was stored against 1.02 T, its largest customer group. Removing the axis from the
  vocabulary took reconciling splits from 97 to 125 on the 30 held misses and from 225 to 237 on 66
  random DART filings, with SEC's IFRS filers unchanged (320). This is the
  `SegmentConsolidationItemsAxis` lesson of 2026-09-05 met again: before adding an axis as a
  qualifier, check that every member measures the same thing as the total.
- **A RE-READ OF AN EDGE-READ FILING IS A RE-FETCH.** Raw holds only what a Dagster lane fetched,
  so the 883 DART reports #546 re-queued mostly have no archive on disk, and stage 2 alone reads
  nothing. Re-queue, then drain stage 1 alone on the provider's pool, then stage 2.
- **A UNIT LINE CAN BE DRAWN AS SEVERAL ITEMS, AND NONE OF THEM NAMES A UNIT.** 000735 FY2011
  draws `单位：（人民币）万元` as `单位：`, `（人民币）`, `万` and `元`. `unit_stated_last` matched
  one item at a time, so the unit carried to the next page was lost and the table was stored in
  yuan. It now reads lines (the ~3 pt buckets `parse_segment_page` reads). Older tables also state
  their unit only in the column header (`营业收入（万元）`, a `（万元）（万元）` line), which no
  `单位` pattern can match. **And the header is deeper than a fixed band:** 002020 sets four
  header lines over 31 pt, its unit 15.6 pt under the revenue label, so the first version's 15-pt
  window missed all five of its reports in the gate. The block is read from the labels down to
  the first row instead.
- **A COUNT'S PREDICATE IS PART OF THE NUMBER.** "Behind the parser" read 25,240 on 11-25 and 4,056
  on 11-26, and only about 7,100 reports were read in between: the first counted summaries and
  English editions, the second (the lane's own check) full reports only. Record the predicate
  beside a queue size, or two readings cannot be compared.
- **A RE-QUEUE'S YIELD IS MEASURABLE BEFORE IT IS SPENT.** The gate over held documents gives each
  population's change rate: older reports read into no rows gained 2 of 150 from the older-forms
  fix, against 15 of 250 changed among older reports with rows. Re-reading the ~10,100 no-row
  reports would have cost ~30 GB of PDF fetches for ~130 gains. Size a re-queue by population
  from the gate, not by "everything the reader touches".
- **A SCHEDULE'S RUNS ARE TAGGED `dagster/schedule_name`, A SENSOR'S `dagster/sensor_name`.** A
  query for a floor's runs by the wrong tag returns nothing and reads as "the floor did not run".
- **CORRECTION: EUROPE'S ESEF AND JAPAN'S EDINET ARE VIABLE FOR SEGMENTS, THROUGH THE TEXT
  BLOCK.** This file records both as failing because their segment notes carry no dimensions (the
  2026-08-29 entries). True, and incomplete: a block-tagged note's value is the note's own HTML
  table. Measured 2026-11-26: L'Oréal's block in filings.xbrl.org's xBRL-JSON sums four divisions
  to its 44,052.0 €m group total, 18 of 24 large European companies sampled by LEI hold a revenue
  table, and Toyota's EDINET note sums three segments exactly to 45,095,325 百万円. The same mistake
  as China's "PDF": a statement about the transport, not the content. Options and measurements:
  [docs/deferred/2026-11-26-where-the-missing-segments-can-come-from.md](docs/deferred/2026-11-26-where-the-missing-segments-can-come-from.md).
- **A CIK IS NOT AN SEC REPORTER.** Of the 300 largest equities holding a CIK and no split, 171 file
  no 10-K, 20-F or 40-F (SK hynix, CATL, Inditex, Air Liquide: ADR programmes and exempt
  issuers), yet `security_disclosure` labels them `held: sec`. Their segments can only come from
  the home regulator.
- **`xbrl_concept` HOLDS LOCAL NAMES (`Revenue`), not prefixed ones.** A probe that added
  `us-gaap:RevenuesNetOfInterestExpense` matched nothing and nearly concluded that banks' segments
  are unreadable; with `RevenuesNetOfInterestExpense`, Goldman, Morgan Stanley and UBS place splits.
- **`ssh host "a && b > /dev/null 2>&1 < /dev/null &"` WAITS FOR `b`.** The `&` backgrounds the
  whole list, whose stdout is the ssh session; the redirections apply to `b` alone. Use
  `"a; b > /dev/null 2>&1 < /dev/null &"`.

### EDINET goes live, and one regulator per company (2026-11-27)

muffin-ingest#210 and #211, muffin-deployment#554-#556. Record: the Phase 6c spec's step 5.

- **A NOTE'S CONSOLIDATED COLUMN HAS SEVERAL NAMES, AND THE FIRST LIVE READ FOUND ONE.** The total
  pattern held `連結` and `合計`; Tokio Marine heads its consolidated column `連結合計`, so it was
  read as a member and the split could not reconcile. `連結計` is the same column. Only a live
  read of a real company found it; the fixtures had the tidy spelling.
- **A MATCH TOLERANCE MUST FOLLOW THE TABLE'S ROUNDING, AND A TOLERANCE IN UNITS ALONE ADMITS NEAR
  MISSES.** A note printed in 百万円 rounds every cell, so its members miss the tagged total by up
  to one unit per member. The slack is `scale × (members + 1)`, bounded by 0.05% of the total. A
  slack in units alone made a line that matches no tagged fact read as a split, which an existing
  unit test caught.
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
- **THE READ-ONLY BRANCH HARNESS LET A DATA-MODIFYING CTE THROUGH.** `readonly.SafePostgres`
  matched statements starting with a write verb, and `with x as (delete …) …` starts with `with`.
  The read-only connection refused it, so nothing was written, but the harness's own guard was
  blind. It now matches a write inside a CTE.
- **NEVER MOUNT OVER `/lib` IN A THROWAWAY CONTAINER.** Mounting a library checkout at `/lib`
  replaced the dynamic loader's directory, and the container failed with
  `exec …/python: no such file or directory`. Mount it at `/libsrc` and add it to `sys.path`,
  since `python -I` ignores `PYTHONPATH`.
- **muffin-ingest#172 held on its first holiday.** Thanksgiving's run on 11-27 ended SUCCESS with
  an observation, no materialisation for 11-26 and no failed-run alert.

### China's segment note (2026-11-27)

muffin-ingest#212 and muffin-deployment#558. Record: the Phase 6c spec, "Step 6 as built".

- **A GATE THAT COUNTS "IT READ SOMETHING" CANNOT TELL A READ FROM LUCK.** The first note reader
  read 10 of the 88 large companies, and 4 of the 10 were wrong:
  - Qilu's split was a geographic table taken as business;
  - SF Holding's was 0.47% short;
  - Bank of China's 2024 was a subset.

  Only the gate's reconciliation column (each split's sum against its own total) showed it. Print
  the sum and the target for every split, not the count of reads.
- **XBRL'S 0.5% TOLERANCE LETS A SUBSET PASS IN A TABLE STATED TO THE UNIT.** Bank of China's 2024
  members without 投资银行业务 came within 0.42% of its gross total. A note must add up within its
  own rounding (one unit per member plus one), which is `read_grid(to_rounding=True)`. A gross row
  beside an elimination column is matched to its total less the eliminations: both figures are
  offered as anchors, and the members' sum chooses.
- **A HEADING IS LOCAL TO ITS PAGE AND THE NEXT; A UNIT IS STATED ONCE FOR THE WHOLE NOTES.**
  Resetting both across a gap in the pages read lost SF Holding and Qilu, whose unit is printed 60
  pages before the segment note. Resetting neither carries `23 分部报告` from the accounting
  policies onto a table 100 pages on.
- **A TABLE OF PLACES IS GEOGRAPHY WHATEVER ITS HEADING SAYS.** Chinese banks print regional
  operating segments (境内 / 中国香港澳门台湾, 长三角地区, 济南地区) under the same `分部报告`
  heading as business ones. `segment_note_rule` gained a `member` rule kind for this: a table whose
  members mostly match a place pattern is geography.
- **A REFUSAL FOR SIZE IS A STATEMENT ABOUT THE GATE, NOT THE DOCUMENT.** A held `too_large` answer
  counted as held for ever, so raising the gate would have reached no report already refused. Stage
  1 now asks one again when its filing is due again. The 12 MB gate had refused 26 of the 88 large
  companies; 11 of those read at once from their main tables.
- **A GATE'S CHILD PROCESS IMPORTS THE IMAGE'S LIBRARY UNLESS `PYTHONPATH` REACHES IT.** The parent
  ran `python -I` with the branch on `sys.path`. `cn_child` starts `python -P -m …`, which honours
  `PYTHONPATH` and nothing else, so without `-e PYTHONPATH=/libsrc` on the container the child ran
  production's reader. It failed loudly only because production's result lacked a field the
  branch's had. A gate whose child runs other code than the parent passes for the wrong reason.

### Europe's segment note (2026-11-28)

muffin-ingest#213, muffin-deployment#560. Record: the Phase 6c spec, "Step 7 as built".

- **A RULE NO DOCUMENT READS DIFFERENTLY WITHOUT IS DECORATIVE, AND THE GATE IS HOW YOU KNOW.** Ten
  rules came out of the nine-report gate; two (joining a heading broken mid-word, blanking `sin
  dato` cells) changed no report when removed, so they were deleted rather than kept "in case".
  Remove each rule in turn and re-run the gate: a rule nothing depends on is untested forever.
- **AN EMPTY OLDER REPORT CAN BE THE MANDATE'S DATE, NOT A READER MISS.** ESEF required block
  tagging of the notes from FY2022, so L'Oréal's FY2020-21 reports (108-185 KB) carry no note
  block at all. Before treating `no_note` as a reader gap, split it by fiscal year.
- **A KIND NAMED IN PROSE IS LOCAL TO ITS TABLE.** Carrying it to the next table, as the Japanese
  reader does across a heading, made Iberdrola's business table geography because a sentence
  before it said "by geographic location". In a sentence naming two kinds, the one nearest the
  table wins (Inditex names its customers' location, then its geographic table).
- **A YEAR IN A HEADER ROW IS A FIGURE TO A READER THAT DETECTS NUMBERS.** Atlas Copco prints
  `2025` above its segment names; read as a value it became a one-member split. A row whose every
  figure is a year is a header.
- **SEGMENTS STATED BEFORE ELIMINATIONS GET A DERIVED TOTAL, OFFERED, NEVER CHOSEN** (Inditex
  40,107 against a tagged 39,864 €m). The rule SEC's derived target follows: a candidate is
  accepted only when the members already sum to it, so it can rescue a split, never pick a wrong
  one.
- **THE FIRST TABLE TO STATE A SPLIT KEEPS IT.** LVMH's quarterly table restates the year gross of
  intra-group sales, and read last it replaced the annual split with a larger, non-reconciling one.
- **A CHANGE SCOPED TO ONE REGULATOR MUST BE SCOPED IN EVERY HELPER IT PASSES THROUGH.** The
  European rules sit behind `NoteVocabulary.spaced`, and that includes the column naming inside
  `_member_kind`, not only the top-level read: the member kind is computed from header names, so
  an unscoped helper would change Japanese and Chinese kinds silently. Gate the other regulators'
  held documents whenever the shared reader changes.
- **A READ-ONLY DRIVE CANNOT SEE ITS OWN STAGE 1**, because the writes it would read were
  intercepted, so stage 2 read nothing and looked like a lane with nothing due. Supply the due
  list (monkeypatch the facet's `filings`) rather than reading the empty result as a verdict.
- **NEVER PIPE A LAUNCH THROUGH `tail`.** The registry was launched twice because `tail` cut the
  run id off the first launch's output. Harmless here (the upsert is idempotent), and the same
  trap as 2026-10-26: count runs before retrying.
- **filings.xbrl.org at 8 s a request held for the whole drain**: 575 lists and 2,456 reports with
  no 429. Its xBRL-JSON compresses ~16× as zstd Parquet (9.1 GB held as 579 MB).
- **A GATE OF NINE CAPTURED REPORTS SAID 8 OF 9; THE DRAIN'S FIRST READS SAID 44 OF 207.** The nine
  were chosen to cover table shapes and so had none of the common transport problems. The largest
  was pdf2htmlEX splitting words with empty spans, which a reader joining cells with spaces turns
  into `Cle an A ir`. **Gate a reader over every document production holds before draining**, not
  only over the fixtures it was written from. Version 2 (muffin-ingest#214) took the whole held set
  from 492 to 806 of 2,146 reports placing a split.
- **FIXING A PARSER CAN EXPOSE READS THAT WERE RIGHT BY ACCIDENT.** Joining words correctly made
  Schroders' split disappear: version 1 had skipped a sentence's `included in note 1(b)` only
  because the letter-spacing broke its words. VBG's total earned its metric the same way. Each loss
  in the gate was re-read with every rule switched off in turn, which named the rule each time. A
  loss is not a regression until you know which rule it depends on.
- **COUNT THE SHAPE YOU MEAN, NOT ITS ABSENCE.** "876 blocks with no `<table>`" read as 876
  positioned layouts like Novo Nordisk's. Classified, they were 221 positioned, 706 mixed
  (single-segment prose, tables tagged as bare text, `div` layouts), and the rest. The first number
  would have sized a reader for four times its yield.
- **PARITY AGAINST A SECOND REGULATOR IS MEMBER BY MEMBER.** Shell's and TotalEnergies' ESEF
  segments and regions equal their SEC 20-F splits to the million for FY2024-FY2025. Totals alone
  would also have matched for a split with two members swapped.

- **A NOTE WITH NO `<table>` CAN STILL BE A TABLE.** 221 European notes are pages converted from
  PDF: absolutely positioned spans, each with `left`, `top`, `width` and spacer spans of stated
  width. `facets/positioned.py` (muffin-ingest#215) rebuilds them as tables, and the existing reader
  reads those unchanged, which is what kept the change to 288 splits gained and none lost. Things
  only driving real pages found:
  - a style regex for `left` also matches `margin-left`, so every span read `left: 0`;
  - a flat width per character drifts over a long line of Swedish figures and invents columns,
    while Helvetica's glyph widths keep the right edges within 6 px;
  - a span's stated width runs up to the next span, so touching edges do not mean one word; a span
    ending in a space does;
  - a single short line (`DKK million`, `Hydra-`) emitted as a paragraph ends the table and turns
    the headers above it into prose.
- **CodeQL BLOCKS A PR ON A REGEX WITH NESTED REPETITION.** `[¹²³]+` inside a repeated group was
  "exponential backtracking", high severity, and failed the required `CodeQL` check. Match one
  marker anchored at the end and strip in a loop instead.
- **A GATE THAT COUNTS "PLACES A SPLIT" COUNTS A SPLIT ON THE WRONG AXIS AS A SUCCESS.** Two
  defects passed every gate and were found only by reading served rows after a re-read: GN Store
  Nord's divisions filed as geography as well as segments (a region name centred in a taller row
  than its figures, version 4), and Lagercrantz's divisions filed as geography alone (version 5).
  Each has a signature a query can find over the whole table: identical members on two axes from
  one filing (9 pairs over 5 securities), and a geography split with not one known place among its
  members (66 of 1,231 since FY2022). **After a reader re-read, run the signature queries, not only
  the counts.**
- **A KIND NAMED IN PROSE CAN NAME THE WRONG AXIS, AND THE SPLIT'S OWN MEMBERS ARE THE EVIDENCE.**
  Prose describing the segments often mentions markets ("geografiska marknader"), and every table
  under it took the geography kind. The cross-tab rule preferred a reading of places but fell back
  to any reading, so the divisions went in as geography. A geography table with not one place in
  any reading is now refused.
- **"MOST MEMBERS ARE PLACES" IS THE WRONG THRESHOLD WHEN THE VOCABULARY IS THIN.** That first cut
  refused 175 real geography splits: the place patterns name few countries in Swedish or Spanish
  (`Frankrike`, `Tyskland`, `Kanada`). A list of countries nearly always holds one name the
  vocabulary knows, and a list of divisions none, so the threshold is one place. Measure a
  vocabulary-dependent rule's losses by gate before choosing its threshold.
- **POSTGRES READS `\b` AS A BACKSPACE, NOT A WORD BOUNDARY** (`\y` is the boundary). The reader's
  member patterns are Python regexes, so a SQL count of "members matching a place pattern" over
  `segment_note_rule` returned nonsense. Measure Python patterns in Python, over the gate's output.

### Taiwan's segment note (2026-11-28, probe only)

Record: `docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md`. Nothing built.

- **MOPS's XBRL report carries no segment note; its PDF report does.** `t164sb01` renders the filed
  iXBRL in big5: 120-151 `tifrs-notes` concepts and no dimension but `ComponentsOfEquityAxis`, for
  TSMC, Hon Hai, Delta and Formosa Plastics alike. The IFRS 8 note is in
  `202504_<code>_AI1.pdf` on `doc.twse.com.tw` (`t57sb01 step=1` lists a year, `step=9` returns a
  one-time `/pdf/` link). It has a real text layer, and its tables add up to revenue.
- **The node now reaches it at 94 KB/s**, against ~10 KB/s on 2026-11-26. One measurement says the
  route works today; it does not say it stays fast.

### Japan version 4, and the segments EDINET tags (2026-11-29)

muffin-ingest#221-#224, muffin-deployment#571-#574. Records:
`docs/deferred/2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md`,
`docs/deferred/2026-11-29-edinet-tags-its-business-segments.md`.

- **A TABLE UNDER NO HEADING OF ITS OWN TAKES THE KIND OF THE TABLE BEFORE IT, SO A BUSINESS TABLE
  CAN LAND ON THE GEOGRAPHY AXIS.** Found by the signature queries over the version-3 read, not by
  the gate: Nissan, Dainichiseika and Nagase served business lines as regions. Version 4 applies
  Europe's rule (a geography table with not one place in any reading is refused) to Japan.
  Re-kinding a table by its members stays Europe-only, because a Japanese company whose reportable
  segments ARE regions keeps them on `報告セグメント`, as its filing labels them.
- **"ZERO SEGMENT AXES" WAS MEASURED ON A SINGLE-SEGMENT COMPANY.** Nintendo reports one segment.
  In a sample of 60 filers, 44 newest reports and 39 of the oldest held ones (2016) tag two or more
  extension members on `jpcrp_cor:OperatingSegmentsAxis`, most with `RevenuesFromExternalCustomers`
  per member. For four filers the tagged values equal the note reader's stored split member by
  member, to the million yen. **Probe a capability on a company that HAS the thing**: the inverse
  of probing an endpoint with symbols expected to fail.
- **THE FILING TAGS ITS OWN SEGMENT TOTAL, ON A STANDARD CONTEXT, EVEN WHEN IT TAGS NO
  CONSOLIDATED FIGURE TO MATCH.** `ReportableSegmentsMember` and
  `TotalOfReportableSegmentsAndOthersMember` carry the total of the split. For Japan's
  gross-profit banks that total is a filer extension: SMFG `ConsolidatedGrossProfit`, Resona
  `GrossOperatingProfit`, SM Trust `SubstantialGrossBusinessProfit`, SBI Shinsei
  `RevenueSegmentInformation`, Aozora `BusinessRevenue`. The bank note's "MUFG has no tagged
  figure" had searched only consolidated contexts. A bank such as Musashino tags its segment
  revenue (`RevenuesFromExternalCustomers`, 105,863 m) apart from its consolidated 経常収益
  (105,684 m), and the reader, anchoring only on consolidated facts, places nothing for it.
- **A BANK THAT REPORTS ONE SEGMENT SERVES NO SPLIT, CORRECTLY.** Japan Post Bank, Chiba and
  Fukuoka FG print no business table. Of 70 regional banks, 43 already serve a split in 経常収益,
  which reconciles to `OrdinaryIncomeBNK` and is stored as revenue under "follow the filing".
- **A re-execution keeps its parent's tags, priority included**: the three CNINFO pass-12 runs the
  15:59 roll killed came back at −2, behind the EDINET read at −1.
- **`dagster_gql.py reexecute --runs` takes ONE comma-separated argument.** Three space-separated
  ids fail with "unrecognized arguments".

### Banks' total income, and two queues that stopped by design (2026-12-04)

muffin-deployment#576, muffin-ui#146. Records: the bank note, and the two notes of 2026-12-04.

- **A HISTORY IS A WEEKLY EVENT ONCE THE UNIVERSE GROWS BY PROMOTION.** `edinet_reports_due` skips
  any queue over 1,000 reports with nothing recent, because the first ten-year load was an
  operator's backfill. The 11-30 registry mapped 297 new Japanese filers (almost all promotions),
  their 2,060 reports were filed that day, and the sensor skipped every tick for four days. DART
  did not stall, because its floor treats a filer never collected as due on every day.
- **A CHECK THAT RUNS ONLY WHEN ITS ASSET MATERIALISES CANNOT SEE ITS ASSET STOP.**
  `every_edinet_report_was_read` last evaluated on 11-30, when the queue was still under its 7-day
  threshold, because nothing materialised `edinet_segment` after that. It was also still a WARN,
  whose docstring promised an ERROR once the first history was read (it was read on 11-29). Read
  the checks' last-evaluation times in a check-in, not only their results.
- **A DOCUMENT THE SOURCE HAS LOST IS A PERMANENT HEAD-OF-LINE BLOCK IF A 5xx STOPS THE RUN.**
  CNINFO's static host answers two 2002-03 PDFs with its own 504 after ~31 s, on every visit, and
  the lane stops its run on any 5xx (correct for an incident). The floor reached the same PDF daily
  and left 59 reports behind it unasked. Before concluding the proxy failed, ask the origin directly
  from the node; here the origin itself said 504.
- **A NEGATIVE LINE CAN BE WHAT MAKES A SPLIT ADD UP.** SMFG's head office (−¥213 bn) brings its
  five lines exactly to the filed total. The breakdown tested the positive lines alone, so every
  share was of ¥5.06 T: retail read 30.8% against the filing's 32.1%. Fixed for total income only,
  because a revenue split must agree with the Sankey, which cannot draw a negative stream. 289
  revenue splits share the shape (Visa, Toyota, Petrobras) and have their own note.
- **THE LIVE RENDER FOUND TWO DEFECTS THE FEATURE DID NOT CAUSE.** SMFG's page drew an empty "Where
  the money goes" card (a bank has no gross profit, so the flow had one node and no links), and its
  revenue row read −¥2.30 T (the edge's openbb `sec` statements, dropped at Phase 5 step 11).
  Neither showed in any check.
- **THE SCRATCHPAD DOES NOT SURVIVE A REBOOT.** Five days between sessions cleared it, taking the
  EDINET gate harness and its analysis scripts. A harness worth running again belongs in a skill's
  `scripts/`, as `gate_reader.sh` and `mat_counters` do.

### What the edge held, and a stale page that deleted quarters (2026-12-05)

muffin-deployment#577, muffin-ingest#228 and #229. Note:
`docs/deferred/2026-12-05-what-the-edge-held-that-the-dagster-lanes-do-not.md`.

- **A CONTRACT'S COVERAGE CONDITION MUST BLOCK THE DROP, NOT BE LISTED BESIDE IT.** Phase 5's
  decision 12 deleted the edge's frozen `sec` rows "once company facts cover their periods". On
  12-04 they did not (255 periods; BlackRock 2008-2021), and the 12-07 drop stayed scheduled. The
  user's rule since: nothing the edge wrote goes until a Dagster lane is shown to reproduce it.
- **A FROZEN SOURCE KEEPS ITS OLD RANK, AND A RANK CHANGE DOES NOT MOVE A DERIVED METRIC.** `sec`
  sat at 250 above Yahoo, so SMFG served openbb's −¥2.30 T "revenue". Lowering it changes
  `security_statement_current` at once, but `derive_security_metrics` keeps an existing metric
  unless the new row ranks at least as high, and nothing re-derives a statement that lost its key:
  the losers must be re-queued. Measured rolled back: 11,348 values in 1,127 companies move.
- **SEC REWRITES A FILER'S OLDER SUBMISSIONS PAGES, AND A STALE ONE DELETED QUARTERS.** The main
  document holds the newest thousand filings; the older pages are rewritten as filings leave it.
  Stage 1 held "an older page never changes", so filings between a stale page and the main document
  were in neither, and every re-parse retracted their quarters (Arista Q1 2022, Paylocity Q1 FY2020,
  measured gone). 1,016 of the 1,806 filers with older pages still held a stale one after the first
  ~350 were refreshed. Found by a gate whose baseline and branch had read raw an hour apart, which is
  the other lesson: **a gate over raw that production is still writing must run both sides at the
  same moment**, or it measures the writes.
- **A LISTING'S FIELD IS NOT A PROPERTY OF WHAT IT LISTS UNTIL MEASURED ON A FRESH PAIR, AND THE
  FIRST FIX ASSUMED IT WAS.** #228 judged a page current by SEC's `filingCount` and `filingTo`. On
  384 pages fetched seconds after their listing, `filingTo` equalled the page's newest filing date
  on only 227 (AMD: listed to 2018-02-21, newest filing 2018-02-20), while `filingFrom` equalled its
  earliest on all 384. So every page read stale the moment it was fetched, and stage 2's new guard
  held back 53 of the first 100 filers the re-read reached. The fix (muffin-ingest#230) compares the
  count and the earliest date, and was checked against an independent test over all 1,806 filers
  (distinct accessions against what SEC lists): no disagreement. The count alone misses 62 pages
  holding the listed count over a shifted range. **Before comparing a stored object with a listing
  of it, compare a freshly fetched pair field by field**: one query, and it would have caught this
  before the roll.
- **SEC'S `reportDate` CAN BE A DAY OFF THE FIGURES** (EOG's 2011 10-K: 12-30 against facts ending
  12-31, a Saturday), and the lane matched facts to the calendar by exact end. Keep SEC's date
  wherever any filing states a figure on it: moving to the report's own majority re-dated Tyson's
  2010, which really ended 10-02 while its own 10-K tags 09-30.
- **A SPAC'S CIK BEGINS WITH THE SHELL'S STUB YEAR**, held as a transition, so the operating
  company's full year before its first 10-K (SoFi, IonQ, Rocket Lab: FY2020) was refused.
- **A RE-REGISTERED COMPANY LOSES EVERYTHING UNDER ITS OLD CIK.** ExxonMobil's new holding company
  (CIK 2115436, first filing an 8-K12B on 2026-07-01) has filed one 10-Q and no annual report, so
  the lane builds it no calendar and holds no SEC statement for Exxon at all; the old CIK 34088
  holds 2006 to 2026-Q1. (Corrected 2026-12-05: I first wrote it had no company facts. It has 510,
  and 230 of them overlap the old CIK's, all equal.) 252 of 3,802 filers have filed an 8-K12B,
  and 132 of those had no annual report under their CIK before it. **The 8-K12B is filed by the
  successor alone and names the predecessor only by a defined term** ("successor issuer to Old
  Disney"). **The predecessor's own deregistration names it by CIK**: SEC's full-text search
  (`forms=15-12B,15-12G,25-NSE,25`, a date window) lists Google Inc. (1288776) filing on the day
  of Alphabet's 8-K12B, and Exxon Mobil Corp (34088) the day after.
- **THE PREDECESSOR IS VERIFIED BY ITS FIGURES, AND ONLY VALUES BEFORE THE SUCCESSION COUNT.**
  Comparing two CIKs' company facts on (concept, unit, start, end): wrong candidates (an acquiree,
  a merger partner, an exchange) agree on at most 7% of shared values, genuine ones on 32 to 100%.
  Counting later periods too mistook predecessors that kept filing as subsidiaries (Apache under
  APA 0.60, Dow under DowDuPont 0.39; before the succession 0.99 and 0.88). The same rule decides
  which facts the chain reads: only those the predecessor FILED before the succession, or a
  subsidiary's later restatement would be read as the company's history (muffin-ingest#231, whose
  test plants one).
- **A FIXTURE ASSEMBLED FOR ONE PURPOSE CAN POISON ANOTHER.** The SEC filer tests' AAPL submissions
  list an older page whose body is Greif's, chosen once for its shape. Read as a predecessor's
  history it put Greif's October year into Apple's calendar as a year-end change, and the merge
  looked broken. Before reusing a fixture for a new question, check what else it carries.
- **A READ-ONLY DRIVE NEEDS THE SCHEMA LIVE, SO THE SCHEMA SHIPS FIRST.** The succession lane
  reads `market.sec_predecessor`, so the drive could only run after muffin-deployment#579 deployed.
  It then reproduced the offline measurement exactly (Alphabet 720/804, Disney 1,159/1,179,
  ExxonMobil 230/230, Norbord rejected). `market.label_fiscal_periods` is a SELECT that writes,
  which a read-only connection refuses, so the harness skips it like a write.
- **I CALLED 1,597 MISSING YEARS A CALENDAR DEFECT BEFORE CLASSIFYING THEM.** 1,217 of them precede
  the filer's first annual statement, mostly 2009-2011, years company facts cannot supply. Classify
  a gap by position before naming its cause.
- **A HISTORY ADDED TO A COMPANY MUST ONLY ADD. MERGING ITS INPUTS TOOK 57 STATEMENTS AWAY.**
  #231 built one calendar from a successor's and its predecessor's reports, and the first live parse
  retracted 57 statements in six successors:
  - Sohu's predecessor filed 10-Qs, which made its 20-F years quarterly, so their computed halves
    went;
  - Paramount Skydance's first report stopped being its first and became a transition.

  muffin-ingest#233 builds the successor alone and adds the predecessor's whole years before it,
  its quarters where the successor has none, and its rows only where a period labels them:
  0 lost, 5,517 gained over all 52 chains. Two rules:
  - **Measure a history merge as with-versus-without per company, keyed on the row, before it goes
    live.** The count of rows gained says nothing about rows lost.
  - **The project test passed with the defect in place**: the trimmed AAPL fixture holds no 10-Q
    before the synthetic succession, so the two calendars never disagreed. The fixture has to build
    the case the loss check names.

### The note readers keep every table, and a read table's other lines (2026-12-07 to 12-12)

muffin-ingest#242 and #243, muffin-deployment#583 to #585, muffin-ui#149 and #150. Record: the spec
`docs/specs/2026-12-06-every-segment-figure-is-kept.md`, *As built — step 5*.

- **A GATE PER REPORT CANNOT TELL A CORRECT RE-DATING FROM A WRONG ONE; THE FILER'S OTHER REPORTS
  CAN.** A prior-year table restates what the previous report filed as current, so a figure whose
  year changes is corroborated, or not, by the same filer's other reports (same member, metric and
  value). Of 148 year moves, the new date was corroborated 165 times and the old 4, and those 4 were
  the old reader's own error repeated across reports. Script: the gate's `corroborate.py`.
- **EVERY RULE NEEDED A SECOND ROUND, AND ONLY THE FULL GATE FOUND IT.** Three rounds, each over all
  29,688 held reports:
  - "a header naming 報告セグメント is business" overrode product tables set under their segments,
    and three filers lost product splits;
  - "the printed total names the year" took 2023's total in a row that sets 2024 and 2023 side by
    side, and dated a UK filer's 2024 split as 2023;
  - figures kept beside a split counted when the reader chose which way to read a table, and
    turned E00250's table around.

  Every unit test passed each time. **Classify every removed figure by cause before merging**:
  this is the user's no-loss rule, and it is the step that caught all three.
- **A FIGURE THE READER ADDS MUST NEVER VOTE.** `_read_table` keeps the reading that names the most
  members. Adjustment columns and unmatched lines are kept beside the split, so they are counted
  apart from it.
- **A SHORT DEFINITION LINE READS AS A HEADING.** Japan Tobacco defines its clusters above its table
  (「Western Europe:西欧地域」), and the line's 地域 made the business table geography. A table's own
  header is stronger evidence than any line before it.
- **A FIGURE NEAR THE MEMBERS' SUM CAN BE ANY TAG.** Kansai Paint's FY2018 depreciation (13,173
  summed) took FY2019's current income tax (13,172) over its own printed and tagged 13,176. A
  printed figure is less than one unit from its tag, whichever way the table rounds.
- **AN INSURER'S REVENUE CAN BE NEGATIVE, AND THE NOTE READERS LACKED SEC'S RULE FOR IT.** Quilter's
  FY2022 revenue, investment returns included, is −3,527 m. SEC's reader had refused a non-positive
  total since 2026-11-21, but the note readers never got the rule, and market-verify failed on
  2026-12-10. **A rule written at one reader is not a rule** (this file says it of call sites too).
- **REUSE THE GATE'S BASE SIDE AND SHARD THE BRANCH SIDE.** The base is the running image, so its
  output stands while only the branch side is re-run, in three containers (`gate_shard.py`, shard
  `n % 3`): about 25 minutes for 29,688 reports instead of two hours.
- **`pkill -f <script>` OVER SSH KILLED ITS OWN COMMAND AGAIN** (the third time this file records
  it). The rest of that command never ran, the old shards kept going, and a relaunch wrote a
  premature `DONE` marker. Stop containers by name (`docker rm -f`).
- **A FORMATTER RUN BETWEEN TWO TEXT REPLACEMENTS SILENTLY VOIDS THE SECOND.** A test kept its old
  fixture after `ruff format` reflowed a line that a later replacement targeted, and it failed for a
  reason that had nothing to do with the rule. Re-read a test body after formatting.
- **Nothing launched SEC history pass 2 for four and a half days**, because the session meant to do
  it was idle. Check-ins live only in their session, so the dated `todos.md` line records which
  pass to launch next.

### A year taken from a coincidence, and the gates that found it (2026-12-12)

muffin-ingest#244 to #246, muffin-deployment#586. Records: the notes of 2026-12-06 (the disputed
splits) and 2026-12-07 (every table kept).

- **A GATE THAT COUNTS SPLITS GAINED AND LOST CALLED 7,000 CHANGED FACTS CLEAN.** #244's first gate
  over 25,991 EDINET reports read 1 split gained and 1 lost. Meanwhile 5,317 facts changed their
  period type or year, and a change of type shows as one fact gone and another added, which no
  year-move count sees. Pair them inside each report and judge each date by the filer's other
  reports, as for any year move: 1,856 new dates corroborated against 52 old. That is
  `note_gate_dating.py` in `dagster-pipeline-local-test`. **The 52 were the finding.**
- **ANY UNTAGGED FACT OF A FILING IS AN ANCHOR, SO A LINE WITH NO TAG OF ITS OWN TAKES WHATEVER YEAR
  HAPPENS TO EQUAL IT.**
  - E00130: FY2023 capex (¥70 m with its adjustment) equals both its raw materials at 2023-03-31
    and its FY2022 non-operating expenses, and its FY2022 depreciation equals its FY2023 rents.
  - The base reader also stored flows at instants (opening balances): AFRY's defect, 5,317 times.
  - #244's first "a flow takes a duration" rule only chose a different coincidence.
  - The rule that holds: **a table states one period**, named by the lines matched by their own
    metric's tag (revenue's NetSales). Every other line keeps its value and takes that period. A
    table whose own figures name two periods names none.
  - Re-gate: 4,907 new dates corroborated against 33 old (small rounded values recurring across
    years).
- **A "CHANGED VALUE" WAS THE SAME DEFECT.** E00255's prior-year capex (¥16 m) was dated to the current
  year and displaced its ¥250 m. Before calling a value change a reader regression, check whether
  the fact moved year.
- **FIXING ONE REFUSED HEADING PIECE EXPOSED THE NEXT.** A footnote whose amounts sit in elements of
  their own arrives in pieces:
  - `、のれんの償却額等` (comma-led) and `…△4,053百万円…` (amount-bearing) were refused first;
  - E31640's `には、のれんの償却額` (particle-led) then became the last heading before its FY2026
    table and skipped it;
  - the base had read that table only because an accepted comma-led piece happened to say
    報告セグメント.

  A heading never opens with 1-3 hiragana and 、.
- **A LOST SPLIT CAN BE A WRONG ONE BECOMING VISIBLE.**
  - EQT's base split reconciled to IFRS revenue only by counting two adjustment columns as
    segments.
  - Once one of them was read as an adjustment, the adjusted total (`Justerad total`) and
    `Jämförelsestörande poster` were left as members, and nothing reconciled.
  - E31977's base "product split" was the right half of a page-split table, placed against an
    "other sales" subtotal tag.
  - Read every LOST split before deciding it is a regression: two of the three were the reader
    refusing a wrong answer.
- **A SIGNATURE QUERY THAT LISTS THE LEGITIMATE SHAPE IS NOISE.** "A member on a geography axis and on
  another kind's" listed 3,352 EDINET filings, nearly all `その他` and companies whose reportable
  segments are regions. Removing places and residuals with the readers' own vocabulary (`\b`
  translated to Postgres's `\y`) left 18 (market-diagnose § 8).
- **A VERSION BUMP FOR A REGULATOR WHOSE RAW WAS PRUNED IS A RE-FETCH.** CNINFO's bump makes 58,744
  full reports due, and 16,804 are held whole. The user chose to fetch the rest again (~40 GB) and
  to grow `/mnt/data` 235 -> 300 GB. Before bumping any regulator, count what its raw still holds.
- **This machine slept for four hours and both gate waiters died with their ssh connections.** The
  gates themselves ran on under `setsid` and finished. Node-side marker files plus a Monitor that
  polls with short, retried ssh calls survive that; one long ssh does not.
- **`docker run` without `-i` discards stdin**, as `docker exec` does: a heredoc script prints nothing.
- **A RULE THAT MAKES ONE LINE RECONCILE CAN DISPLACE ANOTHER THAT ALREADY DID.**
  - The whole-line rule (Heineken) let Mondi's gross segment-revenue line reconcile through its
    elimination. As the first line, it displaced the external revenue served until then.
  - One line per (metric, period) can be stored, so the other line is not kept at all. Both share
    their member names, and keeping both would need a second key.
  - The rule now serves the line that reconciles on its own figures. Seven reports switch from
    gross to external because of it.
- **A JOIN MUST CARRY WHAT EACH HALF STOOD ON.** Joining a table split by a page break (#246) lost
  two splits, both through their unit:
  - E04873 prints `(単位:千円)` between the halves;
  - E03134 sets it in a header row of its own, which the join merged with the left half's names,
    past the three rows the reader searches.

  A unit test reproduced E03134 only once the left header was deep enough to push the unit past
  those rows. Twice the "fixed" test passed with the fix deleted, and the mutation is what showed
  it.
- **SPLIT A SHIP AROUND A RUN WINDOW RATHER THAN WAIT ON THE SLOWEST PART.** At 23:16 #246 needed
  another 25-minute gate. #244 and #245 rolled and #586 deployed before 00:00, with ESEF's and
  CNINFO's bumps. EDINET's bump waits for #246 after the night, so EDINET is re-read once.

### The second revenue line, and SEC's daily index going away (2026-12-13)

muffin-ingest#250 and #251, muffin-deployment#591 and #592, muffin-ui#151. Notes:
`docs/deferred/2026-12-07-the-note-readers-keep-every-table.md` (Aena) and
`docs/deferred/2026-12-13-sec-stopped-publishing-daily-form-indexes.md`.

- **A PATH THAT CLAIMS NOTHING READS SUCCESS FOR AS LONG AS THE PROVIDER IS GONE.** SEC stopped
  publishing `form.<date>.idx` on 2026-12-07. muffin-ingest#172's rule (an unpublished day ends the
  run claiming nothing) made every daily run SUCCESS in ~10 s, and Form 4s and the filer triggers
  stalled. The only alarm was `every_business_day_has_an_index`, which judges a day only once it is
  old enough, so it fired five days later. **A day still "not published" a business day later is a
  question for the provider's listing**, which named `company.*.idx` and a new `index.*.json` and no
  `form.*`. The fix reads the quarterly `full-index/.../form.idx` (the user's decision). The obvious
  fix, recognising the new daily files, would have marked 12-07 to 12-09 as holidays for ever,
  since they have no daily file at all.
- **A FIGURE NEVER PLACED SLIPS PAST A DEDUPE KEYED ON PLACED FACTS.** "The first table to state a
  split keeps it" records only partitioned facts. A partition-0 metric (the new
  `revenue_including_intersegment`) passed on its own key, so Seven & i's location table put its
  totals beside its business lines. It is fixed by keying the second line under `revenue`. **A
  per-member check found it where split counts could not:** a second line's adjustment should move
  by no more than the intersegment sales from the served line's own figure. 138 → 0.
- **A NOTE REFERENCE VOTED A TABLE'S NUMBER CONVENTION.** Aker Solutions prints `10.11.12.17`, and
  its `.17` made the table read `46.105` as a decimal. Every figure under 1,000 came out 1,000× too
  large: operating income served as 931 bn NOK for 931 m, unnoticed in every gate before. Several
  marks of one kind are a figure only as thousands groups of three.
- **`docker run` WITHOUT `-i` DISCARDS STDIN, again** (it is recorded above for `docker exec` and
  `docker run`): a heredoc'd script printed nothing. **And a daily partition key for today does not
  exist yet**, so a driver's range ending today fails in the I/O manager, not in the asset.
- **A SENSOR CURSOR THAT HOLDS THE NEWEST PARTITION READ CANNOT SEE A PARTITION COLLECTED BEHIND
  IT.** `sec_filers_due` kept the newest index DAY it had read. The full index collected 12-12
  first, the backfill of 12-07..12-11 landed later, and every tick skipped with nothing new after
  12-12. So the filers who filed on those days were never made due, and no check covers the gap.
  Recovered by resetting the cursor with GraphQL `setSensorCursor`. muffin-ingest#253 makes the
  cursor the event log's storage id: days are read in the order they were collected. **Any sensor
  over a partitioned asset that a backfill can fill out of order needs a storage-id cursor**, the
  form Dagster's own asset sensors use.
- **A LINE THAT RECONCILES IS NOT NECESSARILY THE METRIC'S LINE.** A Japanese table disaggregating
  revenue by product within each segment states some product rows in one segment alone, and a
  filer tags a product under an extension whose name holds `Revenue`. Such a row reconciles to its
  tag, and as the first line to reconcile it was served: E04329's アグリ事業 (¥230 m, three segments
  at zero) above its ¥39,614 m, E02978's ¥14 m of bitcoin revenue above ¥8,905 m. Among lines
  that reconcile, the one labelled as the metric now wins, with two limits found by the gates.
  The first gate served E02643's gross trading volume (labelled `売上高`, tagged
  `TotalTradingTransactionsIFRS`) over its `RevenueIFRS` line, so a tag naming the metric ranks
  first. In Europe the label rule also reads totals (`Nettoomsättning`, `Totale ricavi`), which
  are often the line before eliminations, so there the label decides nothing (muffin-ingest#254).
  **A rule right for one regulator's vocabulary is gated per lane.**
- **A DEPLOY SHIPS MAIN, NOT THE PR YOU MEANT.** The 19:22 deploy succeeded without the migration
  it was dispatched for, because the PR was green and unmerged. Reading `segment_parser` and
  `schema_migrations` after the deploy is what showed it. Merge, then dispatch, then read what the
  migration should have changed.

### Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

muffin-ingest#258 to #261, muffin-deployment#598 to #602, muffin-ui#152. Records: the Taiwan spec's
*As built* sections, and the notes `2026-12-18-older-taiwanese-reports-read-no-table.md`,
`2026-12-18-the-segment-classification-reached-its-statement-timeout.md` and
`2026-12-13-segment-control-rows-and-checks-are-not-guarded.md`.

- **A READER GATED ON ONE YEAR'S REPORTS SAYS NOTHING ABOUT THE OTHER YEARS.** Taiwan's reader was
  gated over FY2025 (28 of 30 companies), and the drain was decided for FY2013 onward. On the first
  three live companies, most reports before FY2021 placed nothing. A random sample of 30 companies
  put the switch at FY2020: 15 of 27 FY2019 reports are scans with no text layer, against 2 of 28
  for FY2020. This is the CNINFO lesson of 2026-11-23 met again: **before a history drain, read a
  sample of the oldest years through the reader.**
- **A REPORT WITH A TEXT LAYER MAY STILL HOLD NO CHARACTERS.** Hon Hai's FY2013-2020 reports use
  Type 1 subsets of TrueType fonts with no `ToUnicode` map, so text extraction returns glyph codes
  (`Ӝᆀ ሽॶ`). A test for "pages carry text" passes them. They need OCR, like the scans.
- **A UNIT CAN BE STATED ONLY WHERE THE READER DOES NOT LOOK.** Delta's FY2015, FY2017 and FY2018
  statements set their unit in an image heading. The first unit in text is a schedule's, at pages
  101-113, and the reader looked only in the first 40 pages. It now takes the most common unit in
  the rest of the report, and takes none on a tie (muffin-ingest#260). Gated over 122 reports: 51 to
  58 placing a split, none lost.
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
- **FOUR LANES' QUEUES COULD STOP WITHOUT AN ALERT.** CNINFO's, DART's, NSE's and ESEF's read checks
  reported a never-read report as a WARN, which no alert reads. They report it as an ERROR now, as
  SEC's and EDINET's do, and run daily in `segment_read_checks` (muffin-ingest#261). A check on an
  asset is evaluated only when the asset materialises, so a lane whose floor stops is no longer
  judged by its own runs alone.
- **A RUN HOLDS WHAT IT FETCHED, UP TO ITS BYTE BUDGET.** On 12-14, six code-location processes
  were OOM-killed while a CNINFO prefetch and SEC pass 5 ran together. The merge copies one row
  group at a time, and every regulator's file except NSE's now holds one row per group. The cause
  is likely the first merges of files written before `row_group_rows`, which are single groups,
  but that is **unconfirmed**. The killed runs were re-executed beside the MOPS drain on 12-19 with
  no kill.
- **The data volume grew 300 → 340 GB on 2026-12-19, paid**, for Taiwan's FY2013-onward drain
  (~25 GB), whose scans are kept whole for a future OCR reader.
- **zsh DOES NOT WORD-SPLIT `set -- $var`, a third time.** A monitor parsing check rows that way
  never fired. Use `read -r a b <<< "$var"`.
- **TWO VALUES UNDER ONE KEY IN ONE REPORT IS ALWAYS A MISREAD, AND THE WRITER HIDES IT.** The
  first gate over the reports Taiwan's drain held (247) found 21 of 171 reports carrying two
  values for one (axis, member, metric, year). Asia Cement, Taiwan Cement and Far Eastern New
  Century print 部門收入 and 部門損益 side by side over one years line, the metric was named from
  the whole line, and the profit was filed as revenue. The writer dedupes last-wins, so profit
  would have been served as revenue, and a split count could not see it: the split existed, with
  the wrong numbers. **A reader gate counts duplicate keys per report**, beside splits gained and
  lost. Fixed in muffin-ingest#263 before stage 2 had run over the drain.
- **A RULE WRITTEN FROM THE FAILING CASES WAS TOO BROAD AGAIN, AND THE GATE'S LOST LIST SAID WHERE.**
  To refuse footnote pieces as headings, the first EDINET rule refused every line opening with a
  particle. The gate over 28,712 reports lost splits for Minebea Mitsumi, whose geography heading
  arrives as `(3)外部顧客への売上` / `高` / `の地域別情報`: the heading's own tail opens with `の`.
  Narrower rules (`…は、`, `…の調整額`, `及び…`, `のれん` alone) cover all eight cases. Same lesson
  as CNINFO's prose rule of 2026-11-22.
- **A LOST READ CAN BE AN ACCIDENT THE BASE RELIED ON; RECOVER IT WITH A PRINCIPLED RULE.** E31896
  and Subaru were read only because a line of prose broke before its full stop and passed for a
  heading naming the business kind. Refusing the prose lost them. Japan gained what Europe already
  had: a sentence ending `以下のとおり…。`, joined across its pieces, names the kind of the table
  below it, and a footnote's numbered item does not.
- **EDINET's tagged-split disputes, measured over every filer's newest report** rather than the
  check's daily seventh: 27 of 1,993 (1.35%) on 2026-12-19, from 82 of 1,660 on 12-06. Each shape
  is in `docs/deferred/2026-12-06-reports-the-tagged-split-check-disputes.md`.
- **BEFORE RETRYING A FAILED BACKFILL LAUNCH, READ `bulk_actions`.** The webserver's stale
  connection failed two launches of SEC pass 7 with a `PythonError`. Dagster's `bulk_actions`
  table (key, status, timestamp) showed neither had created a backfill; the third launch did.
- **A COLUMN IS NAMED BY ITS WHOLE HEADER, NOT ITS DEEPEST CELL.** A wide EDINET table split by a
  page break repeats a region or a subtotal under its next group (日本 under each of two
  businesses, a 計 under each group). The halves were compared name by name, so every pair shared
  a name and none was joined. Each half matched no tag, and E02344's regions were stored twice with
  two values. Four of the five filers whose tables "anchored on nothing" were this. The fifth was a
  vocabulary row (「セグメント計」 beside 「報告セグメント計」). The duplicate-key count found it, a
  week after the classification had filed it under "nested segments, a harder shape"
  (muffin-ingest#265).
- **A FACT GONE UNDER ITS KEY MAY STILL BE READ.** Joining those halves made 849 facts leave their
  keys in one gate, which reads like a large loss. Matching each gone fact by metric and value
  within its report found every value still read: 832 renamed `<group><region>` or moved from a
  wrongly dated instant to their year, and 17 「セグメント計」 cells, a total, no longer stored as
  members. The gate classifier now counts `renamed` apart from `gone` (#266). Before calling a
  removal a regression, ask whether the value left or only its name.
- **ONE GATE PER RULE, EACH AGAINST THE ONE BEFORE**, when one change carries several rules: the
  previous gate's `new.jsonl` is the next one's base, so only the new side runs, and each rule's
  changes are counted apart. Three EDINET gates on 2026-12-19 (gained 10, 6 and 4, lost 0 each)
  took ~25 minutes each, against ~50 for a two-sided gate.
- **A SUBTOTAL CAN BE THE LINE.** E02213 (a ¥2.9 T automaker) states its external revenue only as
  「小 計」 under a figure-less section label, 「外部顧客に対する売上高」, with its contract and
  other revenue above it. A subtotal names no metric, so its business table placed no revenue for
  any year. The row now takes the label of the figure-less row nearest above it when that row
  names a metric.
- **A FIGURE THAT LEAVES `security_segment` MAY STILL BE KEPT, AS PRINTED.** Four filers set their
  products down the rows inside their segment columns, and the reading naming more members won, so
  products were served as the business split (muffin-ingest#267: a row labelled as its metric now
  decides the reading). The gate then showed 276 product figures gone. They were not lost: every
  note table is stored as printed in `segment_note_table` since 2026-12-07 and a read table's rows
  are on the page. Moving them to the product axis "to keep them" added 10,762 figures in 1,435
  reports, many of them not products (国内売上高/海外売上高 are domestic and overseas revenue), and
  raised duplicate-key reports from 6 to 15. It was reverted. **Check the printed store before
  calling a `gone` a loss, and never give a row an axis no line of its table states.**

### The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)

muffin-ingest#269 (SEC concentration qualifiers), #270 (European banks and two-year tables), #271
(Chinese banks), #272 (bounded raw writes); muffin-deployment#609, #610 and the SEC re-queue.
Records: `todos.md` Phase 6c, reader gaps, and
`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`.

- **A TIE-BREAK THAT FIXES ONE REPORT CAN INVERT A POLICY ACROSS MANY: CLOSENESS PICKS THE GROSS
  LINE.** Burberry's gross segment line (£2,462 m) beat its external revenue (£2,461 m, tagged) by
  table order, so the reader was taught to prefer the line whose members add up exactly. The next
  gate showed why that is wrong: where a table's elimination column is read as a member, the gross
  line adds up exactly to its printed total, while the external line, summed from rounded figures,
  misses by a unit. ASSA ABLOY, Aker Solutions and Lerøy then served their gross lines, and Drax
  lost its 2023 split. Reverted; Burberry keeps the gross line, its external line printed. **Gate
  every ranking change over the whole held set, and diff it against the previous gate, not only
  against production**: a gate-to-gate diff over 14 reports is what isolated the cause.
- **"FIRST BLOCK THAT PLACES A SPLIT" LOST A WHOLE SPLIT ONCE AN EARLIER BLOCK BEGAN TO READ.**
  Husqvarna files its divisions in the reportable-segments block and its product categories in the
  operating-segments block. The first block used to fail (two years per column group), so the
  second was read; fixing the first meant the second was never opened. A later block now adds only
  the splits the first did not place, keyed as a note keeps its first table's split (Schneider's two
  identical blocks still yield one). **When a fix makes an earlier fallback stop firing, check
  what the fallback was reading.**
- **A CLASSIFIER CAN CALL A QUALIFIER CHANGE A PLACEMENT LOSS.** `note_gate_classify.py` labels a
  pairing `to_unplaced` when the new fact is unplaced, without checking the old one was placed, and
  pairs facts ignoring their qualifiers. SEC's 446 "placed to unplaced" moves were figures unplaced
  in both, whose qualifier had been dropped: where only concentration figures fill an axis they take
  part and were stored unqualified, so Diodes' two customers read as product lines. Fixed (an
  unplaced yielding figure keeps its qualifiers); **read the examples of every move category before
  trusting its name.**
- **A GATE'S CHANGED LIST COVERS ONLY WHAT RAW HELD WHEN ITS BASE WAS TAKEN.** The SEC base was
  taken at 18:13 on 12-20 as pass 10 began; pass 10 then read 2,133 filings with the old reader,
  none of them in the gate. The re-queue is the changed list plus every filing read since the base,
  and pass 11 was held until after the roll so nothing else is read by the old reader.
- **ARROW'S BUILDER DOUBLES, SO A TABLE OF EVERY ROW COSTS TWICE THE DATA WHILE IT IS BUILT.**
  Measured: 300 MB of documents held as rows (376 MB process) peaked at 987 MB once `_table_of` ran
  over them; written one row group at a time, 496 MB. That is the 1.63 GB at which SEC's instance
  run (400 MB byte budget, mostly one filer) was OOM-killed beside Taiwan's stage 1, and very likely
  the unconfirmed cause of the six kills of 2026-12-14. A byte budget is not a memory budget.
- **`supabase db push` REFUSES A MIGRATION DATED BEFORE THE NEWEST ONE APPLIED, AND CI CANNOT SEE
  IT.** The ESEF and China migrations were written on 12-20 before #608's `20261220200000`
  deployed; the deploy of 12-22 failed with nothing applied (`Found local migration files to be
  inserted before the last migration on remote database`). CI applies the set in order on a fresh
  database, where the order is fine. Renamed past it (muffin-deployment#612), and `quality.yml` now
  fails a PR adding a migration not dated after the base branch's newest. **Date a migration when
  its PR is opened, not when the branch is started.**
- **`git add -A` AFTER SWITCHING BRANCHES COMMITS THE OTHER BRANCH'S UNTRACKED FILES.** The SEC
  migration, written untracked on its branch, rode into the ESEF PR when that branch's commit was
  amended with `-A`. Caught by listing the PR's files. Add named paths, or list a PR's files before
  calling it ready.
- **`pkill -f <name>` OVER SSH KILLED ITS OWN COMMAND A FIFTH TIME**: the same remote command named
  the script's path later (a `sed` target, the relaunch). Kill by an exact anchored pattern
  (`pgrep -f "^/bin/bash /tmp/x.sh"`) or by container name. **And a monitor matching `*E*`**
  fired on an unrelated log line holding "QUEUED": match tokens no log can contain.

### US earnings after Nasdaq (2026-12-22)

muffin-deployment#613, muffin-ingest#273 and #274, muffin-ui#153. Spec:
`docs/specs/2026-12-22-us-earnings-after-nasdaq.md`. Nasdaq's Akamai front refuses non-browser TLS
fingerprints from 2026-12-18; the user chose another source rather than impersonating a browser.

- **CHECK THE NEWEST ROW BEFORE CALLING A SOURCE CURRENT.** I put "load Yahoo's per-ticker earnings
  history and keep it fresh" to the user before reading its newest row. `v1/finance/visualization`
  stops at 2025-04..06 for every company checked (30), while reaching back to 1993. The decision had
  to be re-asked, with the measurement: it is now a one-time load under its own source,
  `yfinance-history`, ranked last. This is "measure what an option depends on before putting it to
  the user" (2026-10-10) again.
- **ALPHA VANTAGE'S `EARNINGS_CALENDAR` ANSWERS ANY KEY.** An invalid key and `demo` return a
  byte-identical 101 KB body, so a 200 there proves nothing about the key. The key is still redacted
  (`apikey=` in the access-log map), because the next endpoint may care.
- **AN EARNINGS ORDER IS NOT A STATEMENT ORDER.** `data_source.priority` ranks `alpha-vantage` (90)
  above `nasdaq` (60), so the edge's 79 retired Alpha Vantage histories would have displaced Nasdaq's
  quarters, and re-ranking it would reorder statements too. `market.eps_history_precedence` holds the
  earnings order; a source with no row ranks last rather than vanishing. The list chooses each quarter
  from one provider (decision 5), and the providers' share bases differ: 75 of 1,212 shared quarters
  differ by an exact split ratio
  ([note](docs/deferred/2026-12-22-earnings-quarters-sit-on-different-share-bases.md)).
- **A LAG LEARNED FROM ONE REPORT IS WORSE THAN A FIXED GUESS.** Dating Yahoo's frozen reports to
  quarters, the learned lag scored 195 of 249 against 220 for a fixed 7 days, because the test learned
  from a single report. Leave-one-out over 1,282 Nasdaq-dated reports of 30 companies chose
  `min(7, min(lags) − 3)`: 1,282 of 1,282, against 1,259 for a fixed 7 (every miss Costco's, whose
  12-week quarters move the gap). Score a rule the way it will be used.
- **A VISIT PER SUBJECT IS PARTITIONED BY DAY, BECAUSE DAGSTER RUNS ONLY CONTIGUOUS KEY RANGES.**
  Yesterday's reporters are scattered over the security grid, so partitioning the after-report visit
  by security would be one run per company (the 2026-10-06 lesson). It is partitioned by report day.
- **A JOB MAY NOT SHARE A NAME WITH AN ASSET.** `define_asset_job("yahoo_earnings_history", …)` beside
  the asset of that name fails the code location with `Conflicting definitions`.
- **A SENSOR'S FIRST TICK STARTED IN THE DAEMON THE ROLL REPLACED, A THIRD TIME, AND ITS INTERVAL IS
  24 HOURS.** `us_earnings_history_keys` began at 19:43:02, in the old daemon, and stayed `STARTED`;
  the new daemon resumes it at its next interval, a day later. The tiny history run used five keys
  added by hand (`instance.add_dynamic_partitions`, the same mutation the sensor makes).
- **A RUN NEEDING TWO POOLS WAITS FOR WHICHEVER IS HELD, AND THE LOG MAY NAME THE OTHER.** The history
  run needs `yfinance` and `sql`; the coordinator logged it "blocked by global concurrency limits"
  on `yfinance` with zero slots in use, while a China run held `sql`. It started 24 s after that run
  ended (20:06:54, 20:07:18). Read the run's `.dagster/pool/*` tags, then who holds each pool.
- **`event_logs.run_id like 'x%'` SCANS THE WHOLE TABLE** and timed out; `left(run_id, 8) in (…)` does
  too. Query by the full run id, which the index serves.
- **GHCR answered `unknown blob` to the image push.** A registry-side transient: `gh run rerun --failed`
  built and pushed the same commit. Read the failed step before treating a red `main` as the code's.
- **A UI DEPLOY OVERLAPPED THE ROLL AND THE PIN HELD.** muffin-ui's image dispatched `deploy` at 19:38;
  the roll ran 19:42-19:43 and the deploy ended 19:51. All three Dagster services stayed on the rolled
  digest, started at the roll. Roll and deploy are separate concurrency groups, so check the pins
  whenever the two meet.

### India's single segments, standalone results, and a registry that refused a manifest (2026-12-22 evening)

muffin-ingest#275 and #276, muffin-deployment#614. Records: `todos.md` Phase 6c, NSE, and
`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`.

- **A GAP CAN BE THE FILING SAYING SO, AND THE FILING SAYS IT IN A TAG.** India stayed at 168 large
  equities without a split after the Integrated Filing backfill. Each one's newest instance carries
  `in-capmkt:IsCompanyReportingMultisegmentOrSingleSegment`: **140 ($1.29 T) say "single segment"**
  (IndiGo, Divi's, HAL, Maruti), and Mazagon Dock files `ExemptedFromSegmentReporting`. Read the
  filer's own declaration before treating a no-result as a reader gap.
- **A STANDALONE FILING IS THE STATEMENT OF A COMPANY WITHOUT SUBSIDIARIES, AND A LIST'S SILENCE
  ABOUT A CONSOLIDATED YEAR IS NOT EVIDENCE OF HAVING NONE.** NSE's lane refused every standalone
  filing, and 55 of 642 filers file standalone only (Tata Elxsi since FY2016, Gillette India,
  Bharti Hexacom). The obvious per-year rule ("no consolidated result listed for the year") would
  have read Reliance's standalone FY2022, the one year its list holds no consolidated row, as its
  split, without Jio or Retail. The rule that holds: the year must also lie outside the company's
  consolidated span (before its first or after its last consolidated year), read from every list
  row, with or without an XBRL link, since Tata Elxsi's consolidated FY2008–FY2015 rows have none.
  It keeps 441 filer-years of 100 filers and refuses 82 gap years. **Measure the candidate rule's
  refusals and read them**: the gap years were IOC, DLF and Britannia, all with subsidiaries.
- **AND THE SAME SHAPE WAS IN THE NEXT READER.** DART pins `ConsolidatedAndSeparateFinancialStatementsAxis`
  to `ConsolidatedMember`, so a company filing separate statements only had every figure refused
  (HPSP: geography and product splits reconciling exactly to 172.96 bn won). The per-year check
  matters here too, and differently: a correction can restate only the separate statements of a
  year whose original was consolidated (01084364's FY2020, refiled 2022). A separate-only instance
  is the statement only when every held report of the filer for that year is separate-only, with
  the year read from the report name, since instances before 2019 state no `xbrli:endDate`. Gate
  over 23,973 held archives: 193 revenue splits gained over 39 filers, none lost, and exactly the
  10 collision years refused (muffin-ingest#277, `dart` 22). India went 168 -> 159.
- **AN XML ENTITY NAMED 160 MEMBERS.** NSE's segment names are XML text, and read raw,
  `Software development &amp; services` became `nse:SoftwareDevelopmentAmpServicesMember` (2,381
  rows of 88 companies). Unescape text pulled out of XML by regex.
- **GHCR REFUSED THREE PUSHES OF ONE COMMIT WITH `unknown blob`, AFTER EVERY LAYER HAD REPORTED
  `done`.** It had the same runner image, Docker 28.0.4 and containerd v2.4.3 as the successful push
  an hour earlier, and GitHub reported no incident. Neither tag existed afterwards, so `latest` stayed
  on the previous image, and a roll would have reported `unchanged`. The image job now builds and
  loads, runs its checks against that image, and pushes from `main` with retries, the SHA tag before
  `latest`. Its first two runs were each refused twice and accepted on the third attempt, after
  60 s, while `latest` went through first time. That fits a registry that had not yet committed the
  large new layer, which is **unconfirmed**. The old step also pushed before the checks ran, so an
  image they refused had already become `latest`.
- **`docker exec -e VAR` WITH `VAR` UNSET IN THE CALLING SHELL UNSETS THE CONTAINER'S OWN VALUE.**
  The code location already has `INGEST_DATABASE_URL`; passing `-e INGEST_DATABASE_URL` from a
  node shell that doesn't define it gave `KeyError`. Pass `-e NAME` only after exporting it.
- **A REDIRECT INSIDE THE REMOTE COMMAND WINS OVER THE HEREDOC.** `ssh host 'docker exec -i … psql …
  < /dev/null' <<SQL` ran psql on `/dev/null` and printed nothing. Keep `< /dev/null` only where the
  SQL is in `-c`.
- **zsh does not split `for r in $R` over a newline-separated list either.** Two run ids went to
  one re-execution as one word. Use `${(f)R}` or `while read`.
- **A GATE HARNESS THAT SORTS FACT ROWS CAN CRASH ON A TIE.** Two rows equal up to `parent_member`
  compare `None` with a string, and the document is recorded as an error on both sides: 66 DART
  documents in this gate, which read cleanly in production. Sort by text
  (`key=lambda r: [str(x) for x in r]`); the example harness does now.
- **`event_logs.run_id like` is a full scan; query a run's events by its full id.** Recorded above
  for the earnings section; it bit again here.

### Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)

muffin-ingest#278 to #280, muffin-deployment#616 to #618. Records: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*) and `todos.md`
Phase 6c, DART.

- **NO KOREAN FINANCIAL TAGS ITS SEGMENT NOTE IN DIMENSIONS BEFORE FY2025.** Every 2023 and 2024
  report of the 14 financial filers among the 27 Korean gaps reads none, so their history cannot
  come from XBRL. From FY2025, banks tag the segment income statement line by line, most lines on
  filer extensions (`entity00688996:…`), so no concept name is shared between filers. DART's
  calculation linkbase covers only the primary statements (roles DX220000–DX610000), never a
  note, so nothing states the note's arithmetic either. The user's decision: the bank's own total
  where it labels one 총영업이익 (Hana, read from `_lab-ko.xml`), else operating profit + G&A + the
  credit-loss charge, marked computed, kept only where its own split adds up.
- **A ONE-ELEMENT TUPLE WITHOUT ITS COMMA IS A STRING, AND A TERM DROPPED UNIFORMLY STILL
  RECONCILES.** `_CREDIT_LOSSES = ("Impairment…")` iterated over characters, so the rebuilt total
  silently omitted the credit charge for every segment. The split still added up, because the
  column it was checked against was rebuilt the same way. Pin one member's value against the
  filing, not only the reconciliation.
- **AN INHERITED PARTITION SERVES A COMPUTED FIGURE THAT DOES NOT ADD UP.** Shinhan's rebuilt
  income for five of six segments inherited operating profit's partition and would have been
  served as a partial split. A computed figure is kept only in a group whose own members reconcile.
- **"THE FIRST OF EQUALLY RANKED TOTALS" MAKES A TRIMMED FIXTURE ORDER-SENSITIVE.** In DART every
  fact carries a qualifier, so the plain-target set holds the column and elimination facts too,
  and document order decides. Woori's trimmed fixture reconciled by accident until the fixtures
  were re-trimmed in each context's first-use order; then it failed, as production did.
- **A CELL MISSING A PINNED QUALIFIER IS OFFERED THE COLUMN CARRYING IT, LAST.** Woori tags its
  segment cells without `SegmentConsolidationItemsAxis=OperatingSegmentsMember` while its column
  total carries it, so nothing matched. Offered last, the column can rescue a split and never
  displace an earlier target; gated over SEC, DART and NSE with no placed row lost.
- **A SUBSTRING FILTER ON MEMBER NAMES DROPPED EVERY REAL SEGMENT.** A probe excluding totals by
  `"ReportableSegmentsMember" in name` matched inside the filers' extension names
  (`…MemberOfReportableSegmentsMemberOf…`). Compare whole member names.
- **KRX STOCK CODES CAN BE ALPHANUMERIC, AND PREFERRED LINES ARE NOT IN DART'S REGISTRY.** 83 of
  4,029 codes in `corpCode.xml` hold a letter (`0126Z0`). A Korean equity ISIN is KR7, the
  five-character issuer code KRX assigns, the issue type and a check digit, so digits 4-8 are
  shared by every share class (KR7009150004 and KR7009151002). That is a regulator's identifier,
  so it joins the sibling links with the LEI rule's guards: holes only, one filer per code, and
  refused where the LEI link and the KRX link disagree.
- **A ROLL FAILS QUEUED RUNS AS WELL AS RUNNING ONES.** During the ~45 s the code location
  restarts, the daemon keeps dequeuing, and with Dagster's default `max_user_code_failure_retries:
  0` each launch fails for good ("Could not reach user code server"). The 06:33 roll failed four
  backfill runs that had never started. Dagster's own fix: `run_coordinator.config.
  max_user_code_failure_retries` re-queues the run and pauses that location's dequeue for
  `user_code_failure_retry_delay`. It may sit beside the `concurrency` block.
- **A DEPLOY THAT CHANGES THE DAGSTER CONFIG KILLS RUNS AND FAILED NONE OF THEM.** The config hash
  replaces the code location, whose children the runs are. The roll fails what it interrupts; the
  deploy now fails every run older than the container running (`muffin-fail-orphaned-runs.sh`, the
  last play). A run that started before that container cannot be alive, so the rule needs no list.
- **zsh does not split `set -- $r`, a fifth time.** A loop over `"repo number"` pairs passed one
  word to `gh pr view`. Use separate commands or `read -r`.

### China's brokers and older forms, Japan's US GAAP notes, and what two gates found (2026-12-23)

muffin-ingest#281 (CNINFO) and #282 (EDINET), muffin-deployment#620 (`cninfo` 27, `edinet` 14,
seven EDINET rule rows). Record: `docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`,
*Progress*.

- **A GATE OVER THE DOCUMENTS A FIX WAS WRITTEN FOR CANNOT SEE WHAT IT DOES TO THE REST.** The CNINFO
  branch passed its 1,198 targeted reports (brokers, the large gaps, controls) with every removal a
  correction. A gate over 971 random reports then found three regressions: a rule written from 中国
  石化 opened 海汽集团's table on its change columns, a split 「分行业或」 label stopped 北京医疗's
  older forms, and 江西铜业's regions belonged to the older forms. Gate every reader change over a
  random sample as well.
- **A FALLBACK THAT RUNS ONLY WHEN THE PRIMARY READS NOTHING LOSES DATA WHEN THE PRIMARY IMPROVES.**
  China's segment note was read only where the main tables read nothing; once 爱普's main table
  began to read (a one-line split), its 经营分部 note stopped being read. The note now runs beside
  main tables that split no business. Same shape as Husqvarna's second block (12-20).
- **A NEW RULE'S LOSS CAN EXPOSE A WRONG READ IN PRODUCTION.** The wrapped-figure refusal lost
  中集集团's note split, and the reason was its year line: `2025` under each of eleven columns,
  left as a row, so both tables took the notes' running header and production serves **CIMC's 2024
  split (177.66 bn) as FY2025's**. One year under every column now names the table. Read every lost
  split down to its document; this one was wrong before it was lost.
- **SWITCH EACH CHANGE OFF IN TURN OVER EVERY REPORT IT CHANGED.** EDINET's first gate gained 285
  splits and lost 2, with 604 facts gone in 60 reports. Re-reading the 123 changed reports with the
  new reader minus one change at a time named a cause for each, and found four defects of the branch:
  - the derived figure (revenue less an adjustment column), offered first, matched E00024's revenue
    and stopped the segment-total pass that placed its profit (now the last resort);
  - a のれん inside a parenthesis named a goodwill table, so 京セラ's and リコー's regions were
    skipped (リコー's in production too);
  - 「事業セグメント」 inside Nissan's cash-flow heading named a segment table, and its kind carried
    onto the regional table after it;
  - `OrdinaryIncomeBNK` as a revenue concept let six banks' segment lines match ANOTHER year's
    consolidated 経常収益 within their slack, dating a year's split a year early (withdrawn; it
    returns once a table's anchors are bounded by the period its heading states).

  "Restores production exactly" misses an interaction, so 22 reports read NONE; reading which
  axes each combination placed found the bank cause in one run.
- **A LABEL RULE CANNOT SEE CONTEXT, SO MEASURE WHICH SPELLING MEANS WHAT.** 「海外計」 sits under
  Kokusai's overseas regions (a subtotal); 「海外合計」 is E02322's only overseas line (a member).
  `^海外(計|合計|小計)$` lost E02322's split; ablating the rule over the gains showed Kokusai was its
  only gain, and `^海外(計|小計)$` keeps it and restores E02322.
- **A VARIABLE NAMED LIKE A PARAMETER SHADOWED IT AND TURNED A WHOLE PASS OFF.** A local `older`
  inside `parse_segment_page` silenced the older-forms pass for 600676. Lint does not catch it.
- **THE BASH TOOL DECODES `\uXXXX` IN WHAT I WRITE**, so a mutation pattern written with an escape
  matched nothing and every mutant "passed". Build such strings by concatenation, and have the
  harness print how many times its pattern was found.
- **A MUTATION HARNESS THAT CRASHES MUST RESTORE THE FILE**: put the restore in `finally`.
- **A WATCHER THAT READS `conclusion` SEES AN EMPTY STRING AS DONE.** `gh pr view --json
  statusCheckRollup` gives `conclusion: ""` while a check runs, and `.conclusion // .state` keeps
  it. Watch `.status` until every check reads `COMPLETED`.
- **SAUDI EXCHANGE REFUSES NON-BROWSER CLIENTS** (Akamai 403 from this machine and the node, on its
  XBRL renderings and its PDFs alike). Getting past that is the user's decision, as Nasdaq's was.
- **filings.xbrl.org's filtered count times out for a large country; ask per LEI**, as the lane does.
  At 8 s pacing 42 of 96 requests ended in SSL resets; at 20 s none did.
- **HKEXnews answers the node**: `search/prefix.do` gives a stock's id, `titleSearchServlet.do`
  (t1code 40000, t2code 40100) its annual reports, and Tencent's Chinese report has a text layer
  whose segment note (「6 分部資料及收入」) is the shape China's note reader reads, in traditional
  characters.

### Japan's banks, Fujifilm's two table shapes, and four versions of one bound (2026-12-23 evening)

muffin-ingest#283, muffin-deployment#621 (`edinet` 15). Record:
`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*.

- **"GAINED 173, LOST 0" WAS TRUE OF EVERY VERSION, AND THREE OF THE FOUR LOST DATA.** The gate's
  headline counts reports with a revenue split. Beneath it, in turn:
  - bounding every anchor to the table's stated year unplaced 1,453 segment figures in 289 reports;
  - the narrower bound still unplaced six regional banks' profit and assets;
  - the pass that restored the banks dropped Sansan's GAAP operating profit.

  **Read what left, by value, for every report**, not the split count. `early.py` does it in a second
  over a finished or half-finished gate, and re-running the reader on only the ~30 affected reports
  takes seconds against the full gate's 20 minutes.
- **ONLY A FIGURE TAGGED WITH A METRIC'S OWN CONCEPT DATES A TABLE.** Musashino Bank's FY2022 segment
  revenue (71,422) came within its slack of its FY2021 経常収益 (71,418). A coincidence of value from
  another year still places a line, dated by the table (the 2026-12-12 rule).
- **A PERIOD LINE AND A FILING'S TAGS ARE BOTH TYPED BY HAND, AND EACH CATCHES THE OTHER'S SLIPS.**
  Kitabo tags its prior year a year early under a correct line; E31446 prints a two-year "year";
  E01165 prints 2月28日 in a leap year; E31167 starts its year on 3月31日. A line that is no fiscal year
  is ignored, and a day within three of a tagged one is that one. One start typed a day off dropped
  the segments' profit, because an unmatched line needs its table to state ONE period.
- **A WEAKER MATCH WAITS UNTIL EVERY TABLE HAS BEEN READ.** Sansan's adjusted segment profit adds up to
  a segment total, and a later table's GAAP profit to the company's own figure. Placed as the first
  table was read, the weaker one took the split and "the first table to state a split keeps it"
  dropped the better one. Second pass of this shape, after `later` (2026-12-07).
- **ONE COMPANY, TWO TABLE SHAPES OVER TEN YEARS.** 富士フイルム stacks its metrics from FY2023 (each
  block of segments closed by 「売上高 計」…) and before that sets each segment as a figure-less row
  over the same rows, under 「オペレーティングセグメント」 without the dot #282's rule named. A group's
  first row holds no figure, so it reads as the header's last.
- **A PASS WRITTEN FOR 300 FIGURES MOVED 72,485.** Reading every table against the segment totals was
  meant for six banks and placed profit, assets, capex and depreciation in 3,142 reports. It was
  right (about 1,120 of 1,136 sampled groups equal the filing's own segment total for that metric and
  year), but the size was only noticed because the gate's `to_placed` line was read. Read the moves
  that look like improvements too.
- **A TARGETED CHECK MUST WRITE THE GATE'S OWN ROW FORMAT.** Mine wrote values as text, so nothing
  compared equal: 29 reports looked gutted, and "nothing unplaced" was just as meaningless.
- **TWO PROCESSES CAN RESUME ONE SESSION, WITH THE SAME PLAN AND THE SAME CHECKOUT.** Both would have
  merged, rolled and deployed this batch. `ListAgents` shows a peer under your own name; settle who
  owns the work before any merge, and check GitHub and the node before trusting a handover.

### Dagster's event log is pruned, Chugai's regions, and Hong Kong measured (2026-12-23 night)

muffin-ingest#284 and #285. Notes: `docs/deferred/2026-12-23-dagster-s-event-log-is-90-percent-superseded.md`,
`2026-12-23-dagster-s-database-is-in-no-backup.md`, `2026-11-26-english-annual-report-pdfs-are-the-last-segment-source.md`.

- **THE NIGHTLY BACKUP HAS NEVER HELD DAGSTER'S DATABASE.** It dumps `postgres` only, so partition
  status, the grids, sensor cursors and run history exist once. I had written "the nightly dump holds
  what this deletes" into the prune before reading the script. **Read the backup before relying on it.**
  A dump of all 19 GB is 599 MB and takes under three minutes.
- **PRUNE BY "REPLACED", NEVER BY AGE.** A partition's newest materialization and planned event are its
  status, whatever their age (the prune retired 2026-09-19 deleted them). `dagster_event_log` asks
  Dagster's own reader which event is newest, and was proven on a full copy of production's 8.5 M
  events: 6.14 M deleted, 0 of 101 assets changed state.
- **`max(id) where partition is null` READS A PARTITIONED ASSET'S WHOLE HISTORY.** No Dagster index
  covers a null partition with an asset key. Only the full-size copy showed it; the tests took
  milliseconds either way.
- **DAGSTER'S SQLITE STORAGE HOLDS ONE PROCESS-WIDE LOCK PER OPEN CONNECTION.** Calling
  `instance.all_asset_keys()` inside `with storage.index_connection()` hangs for ever in a test and
  works on Postgres. Open a connection per batch. And a global `time.monotonic` patch hangs Dagster's
  own waits: import the function into the module and patch it there.
- **BEFORE RE-RUNNING A FAILED RUN, LOOK FOR ITS CHILD.** Five backfill runs read FAILURE and had been
  re-queued the day before (`dagster/parent_run_id` on the new run). I queued them twice. The query that
  lists failed runs with their retries is in `muffin-dagster-operations`.
- **A COLUMN CAN BE A COMPONENT OF REVENUE AND BE TAGGED AS REVENUE.** Chugai splits each region into
  product sales and other revenue; `OtherRevenuesRevenueIFRS` matches the revenue vocabulary by name. The
  sum is accepted only where the filing tags it as that year's revenue.
- **HONG KONG'S REPORTS ARE READABLE TODAY.** HKEXnews lists annual reports by a keyless API, in English,
  with a text layer. In 9 of 11 sampled reports the segment table's parts add up to its printed total
  using `cn_pdf.page_items` and `positioned.rebuild` unchanged.
- **`docker run` WITHOUT `-i` READ NO SCRIPT, a fourth time**, and a mutation harness without the
  fixtures folder read CAUGHT for every mutant. Its clean run failed too, which is what gave it away.

### A segment split reads the column that adds up (2026-12-24)

muffin-ingest#288 (SEC, DART and NSE share the parser), #287 (Hong Kong), #289 (the event-log prune);
muffin-deployment#623, #624, #625. Record: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*).

- **THE FIRST FIGURE FILED FOR A LINE IS A COLUMN OF A TABLE, NOT THE LINE'S VALUE.** The SEC reader
  took the first figure in document order for each segment. Aon, Abbott, 3M, State Street and Nike
  file their eliminations just before their external sales, so those were stored and served as the
  segments' revenue (3M's US region: 47 m of 3,404 m) and the real figures were dropped. The table
  held the evidence all along: a column is a concept under one set of qualifiers, and the right
  one's lines add up to that concept's own total.
- **"NO SPLIT LOST" WAS TRUE OF EVERY VERSION, AND SIX OF THEM WERE WRONG.** The counts said gained 394,
  lost 1. The list of splits that lost a LINE held GE's products as a chance mix with a subtotal, IBM's
  and PepsiCo's the same, Intel without its foundry, KeyCorp's 6.2 bn of segment revenue replaced by
  1.3 bn of fee contracts, CNH's cost of sales down to one line, and five companies whose assets,
  goodwill or capital expenditure lost complete splits. Read that list after every round.
- **AMONG FOURTEEN FIGURES SOME PART ADDS UP TO ALMOST ANY TOTAL.** 2^14 subsets against a 0.5%
  tolerance always hit, and against 0.01% often do. So an exact statement outranks a near one, then
  the split that accounts for more lines, and a near one never displaces a split already there.
- **A NEW ANSWER FOR ONE METRIC MUST NOT MOVE THE OTHERS.** One split is shared by every metric on an
  axis. Finding revenue's pulled the others off the complete ones they had.
- **READ ONE RESULT PER VOCABULARY ROW BEFORE SHIPPING THE ROW.** The gate said each of 20 labels gained
  splits. Printing one split per label and company showed single lines served as "100%" (Kimco), Itau's
  fee income as its revenue, Novartis's royalties (52 m of 54,532 m), and a line of 23 m placed against
  4,923 m. A fallback now needs two lines that state something, measured by their sum.
- **A REFUSED READING STILL HOLDS FIGURES.** Refusing the fallback dropped what only it had read
  (NextEra's one tagged segment, 7,542 m). A rule decides the split, never what is kept.
- **THE NODE IS THE SLOW PLACE TO RUN A GATE.** Four processes there, beside production's runs, had
  not finished 50 of 965 files in five minutes. This machine read all 18 GB in about 45 minutes, a
  gigabyte at a time (`xbrl_gate.sh` in `dagster-pipeline-local-test`).
- **A FORM MARKED "CARRIES NOTHING" WAS NEVER SAMPLED.** 3,394 tagged 6-Ks of 346 foreign companies were
  never read. Canadian National files its whole year on one, and its 40-F holds no figure at all; BP,
  Toronto-Dominion and Scotiabank file their quarters there. 45 fetched and parsed settled it in two
  minutes. (The untagged 226,340 stay out: the queue takes only `is_xbrl`.)
- **A DEAD REGISTRATION COUNTS AS A RIVAL UNTIL SOMETHING JUDGES ITS AGE.** PetroChina, Sinopec, China Life
  and Chalco left the SEC in 2022. "Two filers for one issuer is a question" refused the CNINFO link on
  their foreign lines, which served FY2022 (~$460 bn). A filer whose newest accounts are over two years
  older than another's no longer counts.
- **AN END MARKER LEFT BY AN EARLIER RUN READS AS THIS RUN'S END.** A gate's monitor matched `DONE` in the
  log of the night before and reported a gate finished that was at 15%. Clear the marker at launch, or
  wait on the processes.
- **A UNIT NOTHING STATES IS NOT "FULL AMOUNTS".** Xinyi Glass says "All amounts in Hong Kong dollar
  thousands" once above its statement, and the Hong Kong reader knew only the plural. Finding no unit,
  it took the figures as they stood, and 13 years were stored 1,000 times too small. Every split still
  added up, because the total was misread the same way. 209 gated reports had not shown it; the first
  three live companies did (muffin-ingest#290). With no unit stated, no figure is stored now, and a gate
  compares each year with the next report's restatement of it (`hkgate/check.py`'s rule).
- **A CASE ADDED FOR A MUTATION PROVES NOTHING UNTIL THE MUTATION IS RUN.** #624 claimed seven mutations
  caught; the seventh was not. The function retracts stray links before it adds the right ones, so the
  case I had added ended the same under both rules. What the condition protects is a VALID link and its
  copied filings, which the mutant drops and remakes on every run.
- **A PROBE THAT BORROWS THE CODE LOCATION'S NETWORK LOSES IT AT THE NEXT ROLL.** `--network container:<id>`
  points at a container the roll replaces, and every request then fails as "name resolution".
- **`vacuum full event_logs`** took 6 min 9 s for 5.6 M rows (18.4 -> 7.3 GB), Dagster's writes waiting. A
  GraphQL launch that dies on a stale connection can leave a `NOT_STARTED` run: report it canceled
  before launching again.

### Hong Kong's reader, and a worker that ran out of memory (2026-12-24 evening)

muffin-ingest#291 to #295, muffin-deployment#626 and #627. Record:
`docs/specs/2026-12-23-hong-kong-segments.md`, *As built*.

- **LET A SECOND READING ADD, NEVER REPLACE.** Folding a table's groups, reading pages that never say
  "segment", and taking each table's own unit each gained reports and each spoiled some that already
  read. As attempts made only for a kind of split still missing, they took the weak set from 93 to 170
  of 243 reports with none lost.
- **A LIST THAT CROSSES TWO SPLITS IS FINER THAN EITHER, SO READ IT LAST.** First Pacific lists its
  divisions under each kind of sale, before its segment table. Read first, `Sale of goods –
  Infrastructure` was served as a business line, and every figure added up. Only reading the changed
  names of a wide comparison (every stored report, old reader against new) showed it; neither gated
  set held the shape.
- **A FIRST WRITE NEEDS THE SAME SWAP AS A MERGE.** Merges have written beside the file since
  2026-11-14; a first write went straight to the final name, so a memory kill left a Parquet file
  with no footer, and the run meant to collect the partition again failed on it. Every raw write now
  goes through one helper (`_moved_into_place`).
- **THREE LANES THAT HOLD DOCUMENTS DID NOT FIT IN 2.5 GB.** Twelve runs were killed in three hours,
  725 MB to 1.27 GB each, when Hong Kong, Taiwan and the SEC re-read ran together. The bound is
  `max_concurrent_runs` × the largest run, not one run's budget. Raised to 5 GB; the node's lowest
  free memory over the week before was 10.5 GB. **Read `dmesg` before starting a third heavy lane.**
- **ONE DATABASE FOR ALL MUTANTS OF A ROW-WRITING MIGRATION PROVES NOTHING AFTER THE FIRST.** Four of
  six read CAUGHT for the first mutant's leftover row; only `RESTORE FAILED` on the last line said so.
  `replay_rows.sh` gives each its own copy.
- **CHECK WHICH COPY OF A LIBRARY A GATE IMPORTS.** A folder nested one level too deep became a
  namespace package, and the installed (older) library won: 68 "lost" reports that were not. Print
  `module.__file__` before reading a gate's result.
- **A UNIT PER SHARE IS NOT THE NOTE'S UNIT.** `每股盈餘（單位：元）` made Taiwan's segment tables full
  amounts where they are in thousands: eight reports stored 1,000 times too small, all adding up.
- **ONE YAHOO DOCUMENT CAN STATE TWO CURRENCIES.** A company that changed its reporting currency has
  older periods labelled with the old one and converted to the new; the newest period's currency is
  the document's.
- **NO CHECK INSIDE A REPORT CAN SEE A STATEMENT MISREAD THE SAME WAY THROUGHOUT.** A split is held to the
  revenue the reader found, so a wrong unit, a swapped year or a wrong total passes when the parts were
  read the same way. Dah Sing, Guangzhou R&F and Huabao were 1,000 times too small, and Far East Horizon
  was held to one of three revenue lines (7.7 of 36.0 bn). Two checks from OUTSIDE the report found
  about 25 such companies in two minutes, over 4,263 reports:
  - Yahoo's revenue for the same company and year (it reaches back ~4 years);
  - the prior-year figure in the NEXT report (it reaches every year held).

  Sort the disagreements by ratio: 0.001 is a unit, 0.1 to 0.3 one line of the revenue. Most of the rest
  were real (disposals, IFRS 17, gross gaming revenue). Script: `pdf_gate_checks.py` in
  `dagster-pipeline-local-test`.
- **TWO REFERENCE SETS OF 452 REPORTS PASSED A CHANGE THAT BROKE CK HUTCHISON AND BANK OF EAST ASIA.** The
  sets were chosen for the reader's misses, so they hold few companies that already read well. Read every
  stored document with both versions before shipping, and read each loss.

### Half a percent is a whole line, and a year end that was a signing date (2026-12-24 night)

muffin-ingest#296 and #297, muffin-deployment#628 and #629. Record: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*) and the Hong Kong
spec's *As built*.

- **HALF A PERCENT OF A LARGE TOTAL IS A WHOLE LINE OF IT.** The segment parser took the largest set of
  lines within 0.5% of the filing's total, and the first among equals. Tesla's 2025 revenue was served
  without `Services and other` (12,530 m): a second count of its energy sales came within 0.25%. HP's
  regions held the US in EMEA's place. An exact sum now decides, and a line too many is dropped only
  where rounding cannot explain it. Over 3,598 SEC filings, 3,261 revenue splits add up that did not.
- **THE SAME RULE HAD FOUR PLACES, AND FIXING ONE SHOWED THE NEXT.** Which lines, which of several
  stated totals (Commercial Metals' four lines are its revenue exactly, and near its three segments'
  total, offered first), revenue against a split another metric gave it, and the other metrics.
- **A BETTER ANSWER FOR ONE METRIC BROKE 186 OTHERS.** Cost, assets and profit follow revenue's split,
  so a line revenue dropped left them too. Splitting the gate's result by metric showed it; "revenue
  improved, nothing lost" did not. Letting any metric that adds up keep its own split then moved 10% of
  the filings that should not move, Apple's among them. The rule that holds is narrow: only where
  exactness changed revenue's split.
- **MEASURE THE FILINGS THAT SHOULD NOT CHANGE.** 1,643 of the 3,598 were such a control, and they are
  what refused the broad version above.
- **THE NEWEST DATE ON A STATEMENT IS OFTEN THE DAY IT WAS SIGNED.** Hong Kong's reader took it for the
  year end in 51 of 4,323 reports: CK Infrastructure's 2025 figures were filed under 2026, Link's under
  July, First Pacific's 2020 report under 2022, when its supply agreements end. Every figure was right
  and every split added up. **A year end must come before the report's publication, by one to seven
  months**: one query over the stored rows shows it.
- **THREE FULL READS FOUND TEN COMPANIES TWO REFERENCE SETS HAD PASSED**, one read per fix: Rusal, CLP,
  VTech, Guotai Junan, IMAX China, XD, Yongda, Yuexiu Property and others. Each fix was right for its
  company and touched a rule others stood on. Read everything held after EVERY change to a shared rule,
  and compare the FIGURES, not the axis and date they are filed under: keyed on those, a corrected date
  reads as a loss.
- **AN ERROR IN ONE REPORT LOOKS LIKE A SPLIT LOST.** Three of Yuexiu's reports raised, and the
  comparison said `LOST`. The gate counts errors apart; read that number first.
- **WHEN A TEST HARNESS CHANGES, ITS FIRST RESULT IS ABOUT THE HARNESS.** Passing the publication date
  in from the file name failed on every file named otherwise, and "193 of 209 lost" was the harness.
- **SEC WRITES A SHARE CLASS WITH A DASH, OUR TICKERS WITH A SLASH.** Ten share classes had no CIK and no
  SEC data (Petrobras preferred, HEICO A, both Brown-Forman lines). Berkshire's fix of 2026-09-06 had
  matched the corrected listing symbol, which these never got.

### A split that added up and was wrong, and a rule no report needed (2026-12-25)

muffin-ingest#298. Record: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*).

- **"NOTHING CORRECT LOST" SAYS NOTHING ABOUT THE SPLITS GAINED.** Epiroc prints North America's sum,
  17,795, on the line that names `Sydamerika`, so every region got its neighbour's revenue and they
  added up to the total. It sat among the gains of eight full comparisons, and I had recorded it as
  handled. A unit test over the real page found it. **Give a known wrong shape its own check over every
  gained split, with a control that must fire**: `shift.py` names Epiroc on the old reading, and
  nothing on the new.
- **WHEN A TEST DISAGREES WITH THE READER, OPEN THE PAGE.** I first rewrote both failing expectations. The
  printed table settled it in a minute: the reader was wrong on Epiroc, and had never read Randstad.
- **A MUTATION RUN OVER A FAILING CLEAN RUN CERTIFIES EVERYTHING**, the third time this file says so: 19 of
  20 read "caught" by the same broken test. The harness now refuses to start unless the clean run passes.
- **A RULE NO HELD REPORT NEEDS IS TESTED BY NONE.** "No block's own total displaces a tagged split" changes
  0 of 3,697 reports today, though Bekaert needed it while the pass was being written. Kept, because it is
  what makes the last pass a last resort, with a two-block report built so the two readings disagree.
- **A LABEL ADDED TO EVERY PASS DISPLACES BETTER SPLITS.** Insurance revenue read in the main pass cost KBC and
  AXA their real segments. New vocabulary goes into the last pass, after every block and table.
- **A RULE RIGHT FOR EUROPE COST HONG KONG 17 REPORTS.** "Members that are all income lines are no split"
  is true of a bank's income statement, and `Finance lease income` against `Advisory fee income` IS a
  lessor's business; `The PRC (excluding Hong Kong and Taiwan)` matched a bridge word. Gate every
  reader that shares the function, after the LAST change as well as the first.
- **A NEW SPLIT WITH ONE MEMBER IS WORTH OPENING.** Seven appeared; one led to Hikma, whose `Core results`
  production had been serving as 100% of its revenue for three years of reports.
- **LIST THE LINES THAT ADD UP AND WERE REFUSED, WITH THE REASON.** `why.py` printed them for every company
  without a split, and an evening of guessing became an hour of small causes: a word (`ingresos
  ordinarios`), a caption over the years, a row number read as a figure, a table split across two facing
  pages (Orange, Mapfre, Unipol: $80 bn). 602 companies became 620, and 14 such lines are left.
- **A TIE-BREAK CHOSEN FOR ONE COMPANY IS A RULE FOR ALL.** "Prefer the line with no negative member" was
  right for Repsol and gave UniCredit its interest and fees as businesses. The label (`Clientes`,
  external) is what distinguished them.
- **"THE ONES THAT DIFFER ARE RESTATEMENTS" IS A GUESS UNTIL EACH IS OPENED.** 44 gained splits disagreed with
  another report of the same company. Acciona's was its own 2024 report, tagged a year early.
- **THE UNIT IS IN THE TAGS.** `decimals: -6` on a report's facts says its figures are in millions, where no
  table prints one.

### Two hourly jobs, one slot, and three savings that were cache (2026-12-25)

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
- **A NOTE THAT SAYS "CONTENTION, NOT GROWTH" WAS HALF RIGHT.** The peaks were contention; the MEDIAN had
  doubled in three weeks. Read both before leaving a job at its limit.
- **DAGSTER ADDS AN ASSET'S CHECKS TO EVERY RUN THAT MATERIALISES IT**, backfills included. A check meant
  for once a day ran 165 times in three days, for more hours than the asset it checks.
- **THE `sql` SLOT WAS HELD 61 HOURS IN THREE DAYS, 10 OF THEM WRITING TO THE DATABASE.** Rank the steps by
  total hours, network and checks included, before blaming the queue.
- **MEASURE A SAVING ON A RANDOM DRAW.** Sixteen reports from an ordered folder said 43%; 300 at random
  said 16%.

### Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)

muffin-ingest#300 to #302, muffin-deployment#632 to #636, muffin-ui#156 to #158. Notes:
`docs/deferred/2026-12-25-two-exchanges-sites-restrict-automated-use.md`, `2026-12-25-some-companies-are-held-twice.md`.

- **READ A SITE'S TERMS BEFORE MEASURING IT, AND PUT THEM IN THE OPTION.** I recommended Australia as "no key, back
  to 1998" and the user chose it. Every ASX document opens behind a page that allows private use only and
  names collecting and redistributing as commercial. HKEX's terms forbid scripted access and databases,
  and 5,946 reports were already downloaded. "It answers without a key" says nothing about permission.
  Pressing "Agree" is the user's to do.
- **A POOL PER STEP MAKES TWO POOLS FOR ONE PROVIDER REAL.** FX's `yahoo` and the price lane's `yfinance` never ran
  together only because every run also waited for `sql`. Before loosening a lock, list what it was
  protecting by accident.
- **DAGSTER NEVER FREES A KILLED RUN'S SLOT UNLESS TOLD TO.** Driven on a toy instance both ways: 25 s with
  `run_monitoring.free_slots_after_run_end_seconds`, never without it. A toy Dagster (`dagster dev`, three
  assets, a log file) answers a scheduling question in under a minute; reading the source had not.
- **HOLDING LESS PER STEP LETS WAITING RUNS FILL THE NEXT LIMIT UP.** With pools held per step, a run starts as soon
  as its FIRST step can. Three CNINFO runs downloaded for 15 s each and then queued for the one PDF
  reader, holding all three run slots while 116 runs of higher priority waited. Priority orders the
  queue, not what has started. The toy I had driven had one run of each kind, so it could not show
  this. Two background runs at a time is the cap, on a tag of our own (`muffin/background`): Dagster's
  `.dagster/pool/*` tags are stored, and invisible to `tag_concurrency_limits`.
- **AND A JOB WITH ONE STEP IS STARVED BY JOBS WITH TWO.** Held per step, a pool is checked only for a run's FIRST
  step. SEC runs started on the free `sec` pool and then lined up for `sql`; runs whose only step needs
  `sql` were held back while anyone was in that line. 7 of 64 at priority 1 got through in 30 minutes,
  and the half-hourly metrics waited 40. `op_granularity_run_buffer: 3` lets them start and wait inside.
  The second toy missed it too, until the late jobs arrived AFTER the line had formed. **After changing
  how a queue works, watch every kind of job in it for an hour, not only the kind the change was for.**
- **A LIMIT COUNTED FROM THE RUN'S START INCLUDES ITS WAITING** once slots are held per step. A limit is the work
  plus an allowance, and a step must not spend that allowance holding its slot (`lib/runtime.py`).
- **A LOCAL TICKER CAN BE A FAMOUS ONE ELSEWHERE.** Boeing's page served BAE Systems (`BA` in London), Caterpillar's
  Catapult Sports, SAP's Sappi, for four months: the curated rows had been linked to any security with
  that symbol. Link by ISIN. Found by listing, for each curated row, both names side by side.
- **A COMPANY'S HOME LINE IS NOT ALWAYS WHERE IT TRADES.** Chubb, Garmin, Arm and Bunge were priced on Swiss and
  London lines with no trades, so they had no market cap. The tell was one query: a US ticker, and no
  market cap on the priced line.
- **ONE ODD SYMBOL WAS 109 COMPANIES.** Airbus showed as `EADSF`. Asking how many others did found every large
  Chinese bank's Hong Kong share on an over-the-counter line trading a thousandth of what Hong Kong does,
  while the raw OpenFIGI answers had named the right line since November. The ladder knew only a
  company's own country's venues, and China's are Shanghai and Shenzhen.
- **A VENUE LISTS ITS OWN COPIES OF FOREIGN COMPANIES.** London's `0QLD`, Milan's `1FRE`, SIX under the original
  ticker. A rule that takes "a line in London" needs to know which lines are London's.
- **ASK THE PROVIDER ABOUT EVERY SYMBOL A RULE WOULD ADOPT, BEFORE IT ADOPTS ONE.** 463 chart requests took thirteen
  minutes and found two Budapest lines Yahoo had renamed: one would have served a July 2024 close as today's.
- **MEASURE THE WHOLE POPULATION A RULE COULD SERVE, NOT THE CASES THAT ASKED FOR IT.** Premiums were wanted for eight
  insurers with no split. Reading all 121 showed Travelers and AIG need them too, although they have a
  regional revenue split, and that turned "a fallback when nothing is placed" into "a figure of its own,
  read apart". Read apart, it can change nothing else, which 1,384 reports then confirmed.
- **A COLUMN'S NAME DOES NOT SAY IT IS THE ONE IN USE.** `market.security.market_cap` is empty for every company
  promoted since October; the app reads `security_fundamentals`. I reported 4,150 companies without a
  market cap before checking what the page serves.
- **zsh's `echo` ate `\t` in a psql script a third time.** Build psql files in Python.

### Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

muffin-ingest#305 (Brazil), branches `sums-across-regions` and `lines-over-their-parts`;
muffin-deployment#639 to #641; muffin-ui#159. Spec: `docs/specs/2026-12-25-brazil-segments.md`.

- **THE FILING CAN STATE THE TOTAL FOR YOU.** Brazil's annual report carries its audited accounts as XML
  beside the notes' PDF, so the split is held to a figure nobody had to find in a page. Hong Kong's reader has
  to find it, and most of its misses came from there. Look for the machine-readable half first.
- **ONE REGULATOR CAN PACK ONE FORM TWO WAYS.** Reports before about 2018 are a ZIP inside the ZIP with other
  file names, and their amounts carry ten decimals. A reader written on this year's reports read none of
  them. Open the oldest document before writing the parser.
- **A SUM OF A GRID MUST ADD UP BY ITSELF, AND TWO GRIDS ARE NEVER ADDED.** Where a filer tags sales by region
  within each segment, the reader sums each region across the segments. The filer often tags the same sales
  again by product, or states a subtotal as a row, and both went into one sum: Gentex's US sales were served
  as 1,421 m for 733 m, and National Fuel Gas, ADM and Suzano likewise. Found only by comparing Suzano's
  Brazilian filing with its American one. **A second regulator's copy of the same company is the best test
  there is.**
- **A VALUE IS NOT AN ADDRESS.** Looking a line's parts up by the line's value gave 2007 the parts of 2008,
  because both years came to 890. Find a cell again by its row, its year and its figure; use the value only to
  check. The comparison over real reports showed it, not the tests.
- **A LINE PRINTED OVER ITS PARTS IS ONE LINE.** Wharf lists `Logistics` over `Terminals` and `Others`. Read as
  one list, no choice of lines came to the revenue except by chance, and that chance was served.
- **A YEAR PRINTED ONCE, IN THE HEADER, BELONGS TO THE ROWS UNDER IT.** Only the second year was a row, so 16 of
  Wharf's reports were stored a year early, every figure right.
- **208 REFERENCE REPORTS PASSED WHAT 4,300 DID NOT**, again: an equity statement read as a split (MTR 2010) and
  titles taken for part of a name (`Investments Australia`, already in production).
- **A LOCAL TICKER STORED AS A US ONE TAKES A NAMESAKE'S SEC NUMBER.** 4,006 promoted companies had their local
  symbol under the kind that means "US ticker", and three took a stranger's SEC number by it. Nothing had been
  collected yet.
- **TIME THE EXACT TEXT OF A QUERY.** A rewrite of the two-regulators check was fast when I ran its core and
  slow as shipped, because the outer `order by` changed the plan. It had been pushed before being timed.
- **A TEMPORARY FOLDER DIES WITH A RESTART.** This computer restarted overnight, most likely out of memory with
  two comparisons running, and took the harnesses, the vocabulary files and the sample of 101 reports. The
  branches survived because they were pushed. Commit and push as you go, and keep a harness in the skill.
- **A REBASE ACROSS A DELIBERATE REMOVAL REMOVES IT AGAIN.** The rule I had taken out of one branch vanished from
  the branch that needed it, with no conflict. The tests caught it. Run them before starting a long comparison.
- **"IT ADDS UP EXACTLY" IS NO PROOF WHEN OUR OWN SUMS MAY STAND IN FOR A LINE.** Teva states its FY2025
  revenue in four lines. Three of its medicines, summed over some of its segments, came to 678 m, which is
  also its licences, so the split served was products, distribution, other and three medicines. Among dozens
  of sums one always fits.
- **AND THE FIRST RULE FOR IT WAS RIGHT FOR TEVA AND WRONG FOR TEN OTHERS.** "Some of our sums are left out" took
  H&R Block from ten lines to two, and Trinity, Newpark and Walmart likewise. What separates them is the row:
  Teva's generics stand in the same row as the medicines and are more than the licences, so those are no part
  of them. The way to find out: re-read the filings the rule CHANGED with the version before it, and read each.
- **READ A TABLE'S TOTAL ROWS OFF THE TABLE, NOT OFF THE REVENUE.** The first rule looked for rows that came to
  the revenue, and broke on companies whose segments do not (National Fuel Gas, after hedges). The rows that
  add up others, line by line, say so themselves, and need several more digits of agreement than lines to
  rule out chance.
- **A FILING CAN BE SERVED AT TWICE ITS REVENUE FOR YEARS WITH NOTHING FAILING.** Coeur Mining and Hecla cross
  their mines with metals and state the total as a row. Both read exactly double, and the reconcile check
  counts over-coverage only as a share of thousands of splits.
- **OF TWO KINDS A HEADING NAMES, THE LATER WORD WINS, SO A SKIP RULE MUST START WHERE ITS RIVAL DOES.**
  `Expenses by nature` matched "expenses" and lost to the product rule's "by nature". A lookbehind puts both at
  the same word.
- **A TABLE'S OWN SECTION TITLES PUSH ITS HEADING OUT OF REACH.** Swire's costs were taken as a list of revenue
  because five sub-headings stood between them and `Expenses by Nature`.
- **EVERY CHANGE TO HOW A HEADER IS READ NEEDED THE WHOLE COMPARISON AGAIN: SIX ROUNDS.** Each round's fix was
  right for its company and wrong for one no test held. What made it bearable: save the production side once
  (`OLD=`), re-read only what differed first (`ONLY=`), then everything.
- **CHECK THE LISTING BEFORE CALLING A REGRESSION.** Mine matched renamed lines by value, so two lines of zero
  swapped names on paper and a dozen companies looked wrong that were not.
- **A DASHBOARD THAT EXPLAINS ITSELF GOES STALE IN ITS EXPLANATION.** The coverage page said for two months that
  business lines come "from SEC filings and nowhere else", and labelled eight other regulators' companies "no
  segment source exists". Search the dashboards' TEXT when a source is added, not only their queries.
- **TWO COMPARISONS AT ONCE FILLED THIS COMPUTER'S SWAP** (load 57). One here, the other on the node.

### Four readers in one evening, and what only an outside figure can show (2026-12-26, night)

muffin-ingest#306 (SEC, Korea), #308 (Hong Kong), #309 (Europe), #310 (Taiwan), #311, #312;
muffin-deployment#642 to #648. China's reader is in the next section.

- **A SPLIT THAT ADDS UP TO ITSELF PROVES NOTHING. HOLD IT AGAINST A FIGURE FROM OUTSIDE THE TABLE.**
  - Sinopec's total row was taken for a line: the split came to exactly twice its revenue, and added up.
  - 346 Chinese company-years, in 257 companies, were stored a thousand or ten thousand times off, most too
    LARGE (figures in yuan under a line saying ten thousands). Each reconciled. Comparing every stored total
    with the same company's median found them in one minute, after months of checks that could not.
  - The report states its own revenue in yuan in its key figures, so it settles the unit even for years no
    provider covers (`cn_pdf.stated_revenue`).
- **A SEARCH FOR "REPORTS THAT READ INTO NOTHING" ALSO FINDS THOSE WHOSE ROWS A NEWER REPORT TOOK OVER.** A
  report states last year too, and `security_segment` has no accession in its key. Run the current reader over
  a sample of them before counting a gain. Here the gain was real: one layout, common for 2012 to 2014, that
  the reader never knew (about 2,600 reports).
- **A FILING THAT IS ITSELF DUE MUST NOT TURN AN OLDER ONE AWAY.** Rows are never taken from a newer filing. If
  that filing is about to be read again and gives the year up, nobody writes it. A re-read needs both: the
  older one no longer blocked (#311), and re-queued.
- **ONE REFUSED REQUEST IN 74 DISCARDED THE OTHER 73 ANSWERS, FOR TEN DAYS.** The sensor for new fund filings
  failed on 34 of 40 ticks. A failed tick launches no run, so no alert saw it. There is one now (a sensor or
  schedule whose every evaluation failed for 60 hours). In a loop over subjects, catch per subject.
- **A NEAR MIXTURE MUST NEVER REPLACE OR JOIN LINES THAT ADD UP.** Kingboard's list of kinds of income took its
  segments' place because it held one line on when revenue is recognised. Such a list is read last, and only
  for a split still missing: the company then keeps its segments and gains the list as products.
- **EACH RULE WAS RIGHT FOR ITS COMPANY, AND ONLY THE COMPARISON OVER EVERYTHING SHOWED WHAT IT BROKE.** Six
  rounds for Hong Kong. To check a late change cheaply, find in the SAVED results which reports hold the shape
  it touches (2 of 5,000), instead of reading all of them again.
- **A RULE THE TESTS CANNOT CATCH MAY DO NOTHING.** Removing one changed none of 239 reports, so it went.
- **RUN THE WHOLE SCHEMA SUITE, NOT THE NEW TEST.** Two older tests failed in CI for a rule added: one re-runs
  an old migration, one counts rows.
- **A FIXTURE COPIED WITHOUT ITS NEIGHBOURS MAKES EVERY FAULT "CAUGHT".** The clean copy failed too. Read the
  clean run first, a sixth time.
- **PAGE NUMBERS AND DASHES CAN COUNT AS COLUMNS** (Taiwan): `智能產品` became `品`. And characters lose their
  places when lines are joined, so join by place, not by text.
- **A DEAD REGISTRATION COUNTED AS A SOURCE FOR EVER.** 25 companies were under the SEC on annual reports years
  old. A regulator counts while the newest annual report is within three years.
- **THE COVER IS NOT ALWAYS THIS YEAR'S.** A stale header or last year's mention misdated some 640 Chinese
  reports. Hold the year against the day of publication.
- **A DEPLOY CAN FAIL ON SOMEONE ELSE'S SITE**: a third-party package site was down. Read which step failed
  before looking for a cause in the change.

### China held against its own key figures, and companies no registry reached (2026-12-27)

muffin-ingest#313 to #316, muffin-deployment#649. Note:
`docs/deferred/2026-12-26-china-s-reports-by-year-unit-and-layout.md`.

- **A YARDSTICK IS ONLY AS GOOD AS WHERE IT WAS READ, SO READ WHAT IT RULES OUT, NOT ONLY WHAT IT SAVES.**
  China's splits are held to the revenue the report states. The first version took the first amount beside
  the word, and it was the first quarter's, a division's or a subsidiary's. The second took figures printed to
  the fen, and lost Air China (stated in thousands, the unit over the table) and Yunnan Aluminium (a chart
  that draws last year's bar beside this year's). It now takes the figure named inside the key-figures
  section, under that section's unit. A trust's fees are in its TOTAL operating revenue alone: 475 m
  against 20 m.
- **A SENTENCE IS WEAKER EVIDENCE THAN A KEY FIGURE, SO ASK MORE OF IT.** Any figure falls within 0.3 to 1.2 of
  another by some factor of a thousand one time in five. Datang Power's 77 bn became 77 m that way. A figure
  from a sentence now changes a unit only where the split comes within a tenth of it.
- **READ EVERY CHANGE THE COUNTS CALL "OTHER".** "No correct split lost, 278 put right" was true while two power
  companies were being divided by a thousand and two lists of customers were read as products. All four sat
  among 40 lines nobody had to classify.
- **KEEP WHAT STANDS BEFORE THE LAST RULE.** Three changes to that rule each cost a re-read of the same
  reports. The comparison now saves the figures as they were before it, so the next change is a computation.
- **TWO LISTS PRINTED AS ONE ADD UP TO TWICE THE REVENUE** (Yili FY2005: industries, then products). Where
  the first lines come to the revenue exactly, they are the split and the rest a second one.
- **THE LIST OF COMPANIES A REGULATOR COVERS BUT HOLDS NO FILING FOR IS A TO-DO LIST. READ IT BY NAME.** It
  named 52 Chinese companies nobody had asked CNINFO about, Moore Threads and Huadian New Energy among them.
  Their listing row had no symbol in it, and the registry read the code from there alone. Two Indian ones
  were held under the ISIN they had before a share split; the first nine characters name the company and
  the kind of share, and do not change.
- **A COMPARISON ON THE NODE SLOWS THE PRICE NIGHT.** Six containers took its runs from ~90 to 167-192
  seconds. This computer reads a Chinese report in about a second against 4.5 there, so the files are fetched
  160 at a time and read here (`cninfo_gate_here.py` in `dagster-pipeline-local-test`).
- **A KILLED POOL LEAVES ITS WORKERS.** 31 of them, some 14 hours old, held 1.5 GB. Kill the group, and look
  for `spawn_main` with parent 1.
- **A CANARY GOES FIRST.** The hourly heartbeat waited behind 445 queued runs since pools are held per step.
  It carries the short lanes' priority now.
- **A COMPANY'S NAME WRITTEN FROM MEMORY WAS WRONG THREE TIMES** in comments (山东钢铁 as 华能国际). Look the
  code up in the database.

### Dagster runs everything, and what a company calls its revenue (2026-12-27)

muffin-ingest#317 to #329, muffin-deployment#651 to #663, muffin-ui#160 to #163. Record:
`docs/specs/2026-12-27-finishing-the-ingestion-move.md`, *As built*.

- **ONE ODD QUARTER IN A FIFTY-COMPANY TEST LED TO 450 COMPANIES SHOWING PART OF THEIR REVENUE.** Reading more SEC
  names gave American Express one quarter 60% above its neighbours. The new name was right; the old ones were its fees.
  Where a filer states both its whole revenue and its contract revenue, the list ranked the contract figure first, for
  years. **When two names for one line disagree, count which of them an outside source agrees with, over everything
  held**: 723 against 128 settled in a minute what no check inside a filing could show.
- **WHAT A NAME MEANS IS A PROPERTY OF THE COMPANY, NOT OF THE PERIOD.** Of 307 filers whose two figures differ, only
  two go both ways. So it is settled once per company, and the answer holds for the years nobody else covers. A choice
  per period, or a better order for everyone, breaks the companies that use the name differently (General Mills,
  Hasbro, Chevron).
- **MOST US BANKS TAG NO REVENUE AT ALL.** Fees stood in for it, or nothing did. Net interest income plus non-interest
  income is what they publish, and where a stated total differs from that sum the sum is right 95% of the time.
- **A PROVIDER LEAVES A FIGURE OUT OF SOME ANSWERS, AND THAT IS NOT "IT HAS NONE".** Yahoo omitted the market value of
  94 companies in one week, Moutai and TCS among them. The lane wrote the empty answer over last week's figure, and the
  page fell back to August's. Keep the held figure and its date.
- **CHECK WHAT RECORDS A THING BEFORE SAYING NOTHING DOES.** I told the user that night's data check would fail because
  the new job recorded nothing; the function it calls still did.
- **A PLAN'S COST CAN BE WRONG IN THE GOOD DIRECTION TOO.** The listing swap was planned with "50 companies lose their
  symbol, for the user to decide". Compared by what a page shows, none does.
- **WIKIDATA REFUSES A SECOND LARGE QUESTION ASKED STRAIGHT AFTER THE FIRST** (504, 502, then 429). Ten minutes apart
  they all answer.
- **IN zsh, `rm -f dir/*.sql` ON AN EMPTY FOLDER ABORTS THE REST OF THE LINE** ("no matches found"). Put it on its own.
- **A PRICE IS ON TODAY'S SHARES AND A FILING IS ON THE SHARES OF ITS DAY.** NVIDIA's earnings per share read 6.63,
  1.13, 3.85 and 0.17 in four years, all as filed. Store the day a figure was stated, and restate it when deriving.
  Found by drawing one company's price-to-earnings over ten years, not by any check: each figure matched its filing.
- **WHOSE SHARE IS IT?** A receipt stands for 2 to 2,000 of the shares its company reports, and the SEC's figures are
  per share while the price is per receipt (43 companies, TSMC and Alibaba among them). The SEC's and Yahoo's share
  counts for the same periods give the number.
- **A STEADY DISAGREEMENT DOES NOT SAY WHO IS WRONG, SO ASK A THIRD FIGURE.** Digital Realty's two counts also stand at
  a steady four, and there Yahoo is the one split four ways too often. Yahoo's count of priced units settles it. I had
  the rule written for "foreign receipts" when three American names in the list of matches showed it was not enough.
- **RUN A LEARNING QUERY ON PRODUCTION'S ROWS, INTO A TEMPORARY TABLE, BEFORE SHIPPING IT.** The tests passed. On the
  real tables it timed out (a lookup function per row, 100 s), then named Vale (a count in thousands) and Bradesco (a
  filing that counts one of two share classes) as receipts. Functions can be created in `pg_temp` for this, so nothing
  is written.
- **A SHARE COUNT CAN BE STATED IN MILLIONS WITHOUT SAYING SO** (McDonald's 716.4). Net income over earnings per share
  says what it should come to.
- **"THE NEWEST FILING WINS" NEEDS TO ASK WHAT KIND OF FILING.** SEC's company facts include proxy statements, whose pay
  table repeats five years of net income tagged by hand. Filed after the annual report, it won: Medtronic's 3,676 million
  became 3,676 dollars, and Kymera's loss a profit, in about 90 companies (FedEx, Schwab, PG&E). `sec_facts` skips forms
  ending in 14A or 14C.
- **COMPARE EVERY LINE WITH THE OTHER PROVIDER, NOT ONLY THE ONE YOU CAME FOR.** One query over 265,095 pairs of yearly
  figures, sorted by how many are 15% apart, took a minute and found the proxies, the insurers' missing medical costs
  (UnitedHealth 51 of 365 billion) and the foreign filers' missing bonds (TSMC 32 of 958 billion). Then ask of each
  difference whether it is a definition: ours equalled Yahoo's "as reported" operating income in 99% of cases.
- **A FALLBACK THAT IS ALL OR NOTHING VANISHES WHEN THE BETTER FIGURE FIRST APPEARS.** The ratio view used yearly
  earnings only for a company with no trailing figure at all. Yahoo's first trailing ones are of 2026, so SAP's and
  TSMC's price-to-earnings charts lost every year before. Fall back per period.
- **`git add -A` IN A TEST FOLDER COMMITTED A LINK NAMED `node_modules`,** because the ignore rule `node_modules/` does
  not match a link. Checking that commit out then REPLACED the installed packages with the link: git removes ignored
  files that stand in its way. Add files by name, and read `git status --short` before every commit.
- **SAYING "QUEUED BEHIND" IS NOT QUEUEING IT.** I told the user the full SEC read was queued behind a five-company
  check, and had launched only the check. An hour and forty minutes passed with nothing running. Launch it in the same
  command, or say it is not launched.

- **LIST WHAT MOVED AWAY FROM THE OUTSIDE FIGURE, NOT ONLY WHAT MOVED TOWARDS IT.** The re-read that put thousands of SEC
  figures right had also doubled T-Mobile's current debt and given Texas Roadhouse its partners' profit. Both came from
  changes made the same day, and both sat in a list of 90 names nobody had asked for yet.
- **BEFORE KEEPING OLD ROWS BECAUSE "NOTHING ELSE HOLDS THEM", LOOK EACH VALUE UP IN THE SOURCE.** 28,035 figures came only
  from the retired SEC rows. Matching each to the company's own filing said which names they came from: most were lines
  filed in parts, which the new reader could put together for everyone, and many were a different line altogether.
- **A NAME THAT IS RIGHT FOR FOUR COMPANIES IN FIVE IS RIGHT FOR 98% ONCE EACH COMPANY'S OTHER YEARS ARE ASKED.** The same
  answer then holds for the years nobody else covers. The rule that applied one answer to everyone (depreciation without
  its amortisation, right two times in three) was dropped instead.
- **ASK WHAT SHARE OF COMPANIES HOLDS EACH LINE.** Outside the SEC all had a net income, 93% a gross profit and 88% a
  revenue. That one table found 1,478 companies with no revenue and 2,700 with no total debt. Every check until then
  compared the figures we hold, and none looked at the ones we don't. It is sampled daily now
  (`market.sample_line_shares`, the coverage dashboard, the alert `muffin-line-share-fell`).
- **`security.is_tradeable` SAYS HOW A COMPANY WAS ADDED, NOT WHETHER IT TRADES.** Toyota has it off. Filtering on it
  counted half the companies, and made that revenue share read 70%.
- **A PROVIDER LEAVES A TOTAL OUT AND STATES ITS PARTS, OR LEAVES A LINE OUT BECAUSE IT IS ZERO.** Its other lines say
  which. Measure the rule on the companies that state everything, and use only the part that holds: debt fully
  accounted for means no long-term debt; a remainder is long-term debt only 83% of the time, so it is not read.
- **A TEST'S STAND-IN DATABASE THAT ANSWERS BY TABLE NAME ANSWERS THE NEXT QUERY ON THAT TABLE TOO.** #330's new query
  got the answer meant for another one, and every lane test failed in CI. I had run the library's tests and not the
  lanes'. Run both, whatever the change touches.
- **READ EVERY FAILED RUN'S ERROR; A RESTART LEAVES NONE.** Six runs that failed on a division by zero stood among twenty
  my rolls had stopped, and I called them all restarts. For an hour nobody's figures were worked out.
  `failed_runs.sh` in `muffin-dagster-operations` groups them by error.
- **ONE ROW STOPPED EVERY COMPANY'S FIGURES FOR THE THIRD TIME** (a currency nobody listed, two rows for one key, a share
  factor of zero), because a page is one statement. The page is now worked out one company at a time when it fails; the
  one that fails is set aside with its error and raises the data alert (muffin-deployment#668). Do the same for any
  derivation that takes a page of companies in one statement.
- **TEN DECIMALS ARE NOT TEN FIGURES.** Meridian's five reverse splits multiply to 0.0000000000012, which `round(x, 10)`
  makes zero. Round by the size of the number.
- **`Number(null)` IS 0.** The app showed "Revenue ¥0" for about 1,500 companies whose revenue Yahoo sent empty
  (muffin-ui#164). Read a figure from the server view that has no row where there is none, and open the page of a company
  from every new group: this was found by looking at one small Japanese company.
- **DATA NOBODY CAN REACH IS NOT DELIVERED.** 172,508 earnings quarters were loaded for a list that showed eight. When a
  load ends, open the page and look for the oldest row.

### The names a company uses, and three checks that were wrong (2026-12-29)

muffin-ingest#331 and #332, muffin-deployment#669.

- **7,700 FIGURES PUT RIGHT AND 214 PUT WRONG IS NOT DONE UNTIL THE 214 ARE LOOKED UP.** In the companies' own answers
  they were five shapes: one debt under two names added up (GE HealthCare, Costco), a loss filed without its sign, a late
  report with a typing slip (Nutanix's 1,507m profit for a 255m loss), a part read as the whole, a total with a part added
  again. One ranking of names cannot be right for everyone; the company's other years say which name it means.
- **A RULE WRITTEN FOR ONE COMPANY UNDID INTEL'S.** "The other name states less, so this one is the whole" was Carter's.
  Asking that the parts ADD UP to it kept Carter's and gave Intel its 13.0 bn back. Only the run over all 3,808 filers
  showed it, after 868 had come out clean.
- **YAHOO'S FIGURE IS NOT ALWAYS THE LINE.** It gives Kinetik the profit it shares with its partners, and utilities their
  depreciation without the rest. Net income stays the owners' share, and depreciation is never the smaller name.
- **SWAPPING A TABLE FOR A VIEW CHANGES THE PLAN OF EVERY FUNCTION THAT READS IT.** `apply_cik_map` gets SEC's map as one
  jsonb value, which Postgres takes for one row, so over the new `market.listing` it compared 10,317 tickers with 19,853
  lines one by one. No test is large enough to show it. After such a swap, time each weekly job that joins it.
- **A CHECK CAN GO RED BECAUSE THE DATA GOT BETTER.** Share counts are restated for splits, receipts and thousands since
  12-27, and the check still wanted the filing's own number (Banco Macro). When a derivation starts to change a figure on
  purpose, change the check that compares it in the same pull request.
- **MEASURE BEFORE LOOSENING A RULE THAT LOOKS TOO STRICT.** SEC's evening index names the day it was built, and we wait a
  day for it. The next evening's file held 12 to 51 more filings for that day, five times of six. The wait is right.
- **TOTAL NON-CURRENT ASSETS ARE NOT LONG-LIVED ASSETS.** A line's label was wrong for 870 companies for months, and every
  number under it was right. Compare a line with the total it belongs to: Disney's was 88% of everything it owns.
- **GITHUB CAN LEAVE A FINISHED JOB `in_progress` WITH THE RESULT `success`.** A wait on the status never ends. Wait for a
  result on every check, and for `mergeStateStatus` CLEAN.

### Nine more European countries, and what a revenue note adds (2026-12-29)

muffin-ingest#333 and #334 (Taiwan's unit; a request nobody answers) and the pull request for the countries;
muffin-deployment#670 to #672.

- **A WHOLE NOTE WE ALREADY STORE WAS READ ONLY AS A LAST RESORT.** A European report's revenue note was opened only where
  its segment note gave nothing. Read beside it, for the kinds of split the segment note leaves out, it gives about 1,000
  more over the reports already on disk (companies with a split by product went from 82 to 235): Hermès' crafts, Maersk's lines, Securitas' services, Addtech's industries. It came up because
  two companies LOST a split when their segment note began to read. Before adding a source, ask what a stored one says
  that nobody reads.
- **A LIST OF COUNTRIES UNDER THE SEGMENTS' HEADING IS SOMETIMES THE SEGMENTS** (Telia, Tele2) **AND SOMETIMES KEEPS THEM
  OUT** (Sandvik, Holmen, Alleima, Cellnex: served as `USA, Kina, Sverige…` for months). No vocabulary separates the two.
  Reading the note twice does: with every country's name known, if a split by business is still there, the countries were
  regions.
- **BEFORE ENABLING A COUNTRY, LOOK AT THE NEWEST REPORT OF ITS COMPANIES.** The index holds Poland, Romania and Czechia,
  and stopped collecting them in 2022, 2022 and 2020. One Greek report stands under the year 4172, which would have been
  its company's newest for ever: a report whose period ends after it was published is left out.
- **TWO DAYS OF EUROPE'S VISITS FAILED AND NOTHING SAID SO** (77 of 87 requests). The index took 20 seconds to open a
  connection, the cache gave it 10, and the first failure ended the run as a success. There is an alarm now for a source
  that leaves over half of its requests unanswered, and a run goes on after one failure.
- **A UNIT LINE THE READER MISSES MAKES FIGURES A THOUSAND TIMES TOO SMALL, AND EVERY SPLIT STILL ADDS UP** (Taiwan: five
  reports, Micro-Star's among them). The check that finds it compares a company's years with one another.
- **EACH ROUND'S FIX BROKE ONE COMPANY NO TEST HELD, SEVEN ROUNDS LONG.** What kept it honest was a list, after each full
  read, of every split LOST and every split CHANGED, read by name. "975 gained, 5 lost" named Mapfre; "28 changed" held
  Orange's `Activités poursuivies Totem`.
- **MY OWN READING SCRIPT JOINED TWO LISTS THE READER KEEPS APART**, and a company looked as if it were served twice its
  revenue. Look at only the first list (`partition_id = 1`), as the app does.
- **"NO TEST FAILS WITHOUT IT" DOES NOT MEAN "NOTHING NEEDS IT".** A fault run missed three rules, so I took them out.
  Two were indeed unneeded. The third cost 42 splits (Securitas' services, Campari's brands, Legrand). Take a rule out
  only after reading everything held without it; and where it is needed, the real report it breaks shows what the test
  has to look like, which three invented ones had not.
- **AFTER A LARGE GAIN, SEARCH THE GAINED LISTS FOR LINES THAT CANNOT BE WHAT THEY ARE FILED AS.** Contract balances,
  performance obligations and `Kund 1` stood among 641 new splits by product, each adding up.

### Read and not shown, and a symbol asked again under the same wrong name (2026-12-30)

muffin-ingest#338 and #339, muffin-deployment#673 and #674, muffin-ui#166.

- **"NO BUSINESS LINES" CAN MEAN "NONE FOR A FULL YEAR".** SpaceX, $2.1 T, had 84 revenue figures read, placed and adding
  up, and an empty page, because the view serves years and it has no annual report yet. 55 companies were like it. When a
  large company lacks something, look for its rows in the raw table before looking at the reader.
- **A SHORTER PERIOD GETS A VIEW OF ITS OWN** (`security_segment_quarter`), as premiums did. In the yearly view a quarter
  would read as a company that discloses a quarter of itself, and the income chart would draw it so.
- **RE-ASKING THE SAME DIRECTORY GIVES THE SAME WRONG NAME.** OpenFIGI writes LG Electronics India as `LGEL`; the exchange
  and Yahoo write `LGEINDIA`. We already held the exchange's own symbol, by ISIN, for the filings. It now comes first.
- **AND THE OTHER SPELLING IS NOT A RULE UNTIL EACH ANSWER IS READ.** Of 13 Korean companies tried on the other board, 5
  were right, 3 answered as funds (Yahoo's shadow of a line that is not there) and 5 had no answer. Five rows, not a rule.
- **IN A TEST, `string_agg(a || b)` DROPS THE ROW WHERE `b` IS EMPTY**, so the fault it should catch shows as nothing.
  Coalesce every part. Two of ten faults passed for that and for a nested line named like a larger one.
- **A PASS LAUNCHED BY HAND WAITS BEHIND EVERYTHING QUEUED AT ITS PRIORITY.** Two Korean runs held both background slots
  for hours, one of them only waiting for the other. `instance.add_run_tags(run_id, {"dagster/priority": "0"})` moves it.

### Tables printed as running text, and three rules in the wrong order (2026-12-30, evening)

muffin-ingest (Europe's reader, version 16) and muffin-deployment. Record: the European note, *Version 16*.

- **A SPLIT CAN ADD UP WITH EVERY NAME ONE COLUMN OFF.** A page converted from PDF may not say where a line ends, so
  names are counted onto the columns, and one stray cell shifts them all: Neste's regions each stood over the
  next one's figures. No sum can see it. Two searches over all companies do: the same figures under other names in
  another year's report, and a name that is only the end of a longer one the company uses elsewhere.
- **THE FIGURES CAN JUDGE THE HEADER.** Where every row ends in the sum of the others, the last name must be a
  total. If none is, the header is not this table's.
- **A NEW WAY TO READ GOES LAST, AND ADDS ONLY WHAT IS MISSING.** "Read the table as what the note is about" was right
  for Hexpol and Hydro. Run first, it gave Nolato divisions for products. Run in both readings of the note, it
  put Sandvik's countries in its divisions' place and SSP's `Air` and `Rail` in its regions'. Run last, for a
  kind or a year nothing else states, it lost nothing. Three full comparisons to find the place of one rule.
- **A RULE THAT MENDS ONE REPORT AND BREAKS THREE IS DROPPED THE SAME MINUTE.** Re-read the reports that changed last
  time first (33 of them, under a minute); only a version that passes those is worth twelve minutes on all.
- **WHEN A SPLIT DISAPPEARS, ASK WHETHER IT WAS RIGHT.** Sectra's "geography" was its products under the names of
  countries. It went when the table was read properly, and the list of losses is where it showed.
- **CUTTING A TEST REPORT OVERWROTE ONE OF THE SAME NAME** (Sandvik's). `git status` before running the tests showed
  it. Look at the folder first.

### A split of no size of the company's, and a laptop that shut itself down (2026-12-30, night)

muffin-ingest#342, #344 and #345, muffin-deployment#676. Record: the European note, *Version 17*.

- **HOLD EACH TOTAL TO THE COMPANY'S OWN TOP LINE, WHATEVER IT ADDS UP TO.** Billerud breaks down 248 m of other income
  under a total it tags, beside 40,488 m of sales, and it came out as its products. Setting all 6,800 stored totals
  against the largest top line of their report found twelve like it already served, one a million times too large. The
  gap was clean (all wrong under 0.1, the smallest right one at 0.17), which is what makes it a rule and not a guess.
- **`2023/24` WAS TAKEN FOR 2023, SO A YEAR'S FIGURES STOOD UNDER THE ONE BEFORE.** Found by a test over a real report, whose
  second year was missing. Every split added up. Retailers and Nordic groups end their years in spring.
- **LIST THE REPORTS THAT HOLD A TABLE AND SERVE NOTHING, AND READ WHAT EACH CALLS ITS TOP LINE.** 350 of them: rents,
  premiums, `Basisindtægter`, or three rows that nobody added up. Sixty now read, most for a missing word.
- **AN ABSOLUTE BOUND SUITS ONE SIZE OF COMPANY.** 0.05% was written for Tokio Marine and refused a 500 m split off by one
  unit. Bound rounding by what rounding does: three standard deviations of one error a part.
- **READING MORE TABLES CAN LOSE A SPLIT.** Hydro's and Ithaca's products went because a subtotal now read first and was
  then refused, and nothing looked behind it. Refuse a candidate where it is found, not after it has won.
- **AFTER A NARROW CHANGE, READ THE REPORTS THAT HOLD ITS WORDS, NOT ALL OF THEM.** The saved results say which: 43, then
  26 of 3,829. The second list caught BAE's `Kingdom of Saudi Arabia`, refused by a rule meant for `Kingdom Rest of`.
- **THE LAPTOP SLEEPS WITH ITS LID CLOSED, AND `caffeinate` DOES NOT STOP THAT.** It slept from 18:07 to 22:06 with a
  comparison half done, then shut down for heat (`Dark Wake Thermal Emergency`) when six processes ran in the dark.
  Read `pmset -g log | grep -E "Sleep|Wake"` when the clock jumps; with the lid closed, run two processes at most,
  or on the server outside the price night.

## Running an OpenSandbox server locally

- **`docker run -d -p 8080:8080 -v /var/run/docker.sock:/var/run/docker.sock opensandbox/server:latest`.**
  Docker Hub, tags through `v0.2.2`. This is the same image `muffin-deployment/stack/docker-compose.yaml`
  deploys.
- **`ghcr.io/alibaba/opensandbox/server:latest` does not exist** — it returns `denied: denied`. That path
  is in [muffin-agent/README.md](muffin-agent/README.md) § "Start OpenSandbox" and is wrong; the Swarm
  stack has always used the Docker Hub one.
- Alternative with no image at all: `pip install opensandbox-server`, then
  `opensandbox-server init-config ~/.sandbox.toml --example docker` and `opensandbox-server`. It still
  spawns sandbox containers through `docker.sock`. On macOS this needs
  `OPENSANDBOX_USE_SERVER_PROXY=false` on the *client*, because a host-native server cannot reach a
  container's bridge IP through Docker Desktop's VM — the sandbox is only reachable on its published
  port. In the Swarm deployment the server is itself a container, so proxy mode (the default) is correct.
- **`docker manifest inspect` is not a valid availability check.** It fails with "unsupported manifest
  media type" on any OCI-format image, which reads as "missing" and is not. Use `docker pull`.

## Conventions

- **License: GNU GPL v3.0** ([LICENSE](LICENSE)). Each submodule is GPLv3 — **except
  `langchain-opensandbox`, which is MIT** because it is a library published for other people's agents,
  **and `muffin-ingest`, which is AGPL-3.0** because it IMPORTS `openbb-core` (AGPL) in-process
  rather than calling it over HTTP. That import is a deliberate trade, not an accident: the REST hop
  is where a yfinance throttle becomes an empty 204 indistinguishable from "this symbol has no
  data", which is the confusion that once negative-cached ~8,300 securities in an afternoon. The
  obligation is satisfied by publishing the source, which is already the case.
  Third-party images the submodules wrap keep their upstream licenses.
- **All published images are arm64** (Oracle A1 / aarch64). Anything new that runs on the node must
  have an arm64 build.
- Coding conventions, collaboration preferences, and "memorize lessons in CLAUDE.md" rules are
  defined per-submodule — for the agent, follow [muffin-agent/CLAUDE.md](muffin-agent/CLAUDE.md).

## Collaboration Preferences

These rules govern how Claude approaches planning, implementation, and communication in this project.

1. **Deep planning first** — Always do deep planning and trade-off evaluation before writing any code. Explore the solution space thoroughly before committing to an approach.

2. **Prefer out-of-the-box solutions** — Before implementing custom logic, research available library features by reading internet documentation and/or library source code. Consider alternative options even if they are not an exact match to the ask. Surface interesting options proactively.

3. **Propose options, don't decide** — When facing a design decision or when multiple approaches exist, present the options and ask for a decision rather than picking one unilaterally. Ask questions before writing substantial code if no existing library/utility has been found — the user may be able to provide documentation pointers.

4. **Explicit approval before implementation** — Always ask for explicit approval before starting implementation. Never exit plan mode unless the user explicitly says to exit or switch mode.

5. **Keep documentation up to date** — After every implementation, update README.md, docs/, roadmap.md, and any other relevant docs as applicable. Add VSCode launch configurations where reasonable. Always include documentation updates as the last step of implementation plans. When trade-offs or tech debt are accepted, document the limitations and add action items to roadmap.

6. **Memorize lessons in CLAUDE.md** — If the user shares information that will be useful in future sessions (e.g. future roadmap tasks, corrections, disagreements, repeating feedback patterns, new constraints), record it in CLAUDE.md. When in plan mode, include the CLAUDE.md memory update as an explicit plan step.

7. **Plan in stages, and write the spec to `docs/specs/<yyyy>-<mm>-<dd>-<name>.md`** — review what exists → data model → high-level architecture → low-level design → validate against the real provider → dependencies and isolation → UI → metrics → gap review. Present options with trade-offs at every stage, and ask rather than assume. The stages are spelled out in `dagster-ingestion-best-practices`. This location overrides the brainstorming skill's `docs/superpowers/specs/` default; the specs already there stay put.

8. **Implement in stages that end live** — components → tests → a local run on a tiny subset → parity when replacing data → PR → a live run on a tiny subset → continuous ingestion and backfill, without waiting for the drain → observability, UI, docs → review.

9. **Change the data model rather than work around it** — expand/contract: new tables beside the old, re-point readers, keep the old as a backup. Every action left for later gets a note at `docs/deferred/<yyyy>-<mm>-<dd>-<name>.md` (why, context links, what to do, done when) plus a dated line in `todos.md`. At every step's close, run `python3 docs/scripts/todos_without_a_note.py`: it lists open items with no note, and it is how a decided feature hidden under a ticked parent and a 40-day-overdue drop were found on 2026-11-29.

10. **Deploy only through a PR** in deployable repos (`muffin-ingest`, `muffin-deployment`, `muffin-ui`, `muffin-agent`, the `*-docker` repos): PR → checks green → merge. Umbrella docs, skills and submodule re-pins push directly.

11. **Capture what you learn as memory or skills** — generalised feedback or a stated preference → memory, and the skill it concerns. A procedure that took several iterations or failed first (testing a pipeline locally, reaching Grafana, deploying, reading ingestion logs) → a new skill in the owning submodule, mirrored here.

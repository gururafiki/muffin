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

## Lessons: which file to read first

What past work taught is in [docs/lessons/](docs/lessons/), by topic, with the measurement behind each point. **Before
working on a topic, search its file for the words of the task** (`grep -n -i "<word>" docs/lessons/*.md`); the files are
long, so read the points that match rather than the whole file.

| Working on | File |
|---|---|
| A schedule, sensor, partition, pool, backfill or raw file; launching or recovering a run | [dagster.md](docs/lessons/dagster.md) |
| Asking any outside source for data; rate limits, refusals, `http-cache` | [providers-and-cache.md](docs/lessons/providers-and-cache.md) |
| Tickers, ISINs, CIKs, the directory of exchanges, promotion, funds, sectors, which regulator a company has | [companies-and-listings.md](docs/lessons/companies-and-listings.md) |
| Prices, quote currency, FX, splits, dividends, returns | [prices-and-fx.md](docs/lessons/prices-and-fx.md) |
| Statements, SEC company facts, metrics, TTM, fiscal calendars, ratios, earnings, insider trades | [accounts-and-metrics.md](docs/lessons/accounts-and-metrics.md) |
| Business lines: the XBRL segment parser, reconciling a split, the segment views, comparing companies | [business-lines.md](docs/lessons/business-lines.md) |
| Reading a report's tables: China, Japan, Europe, Korea, India, Taiwan, Hong Kong, Brazil | [reading-reports.md](docs/lessons/reading-reports.md) |
| A migration, view, index, grant, trigger or slow query | [database.md](docs/lessons/database.md) |
| Grafana, `market-verify`, an asset check, a backlog or its negative cache | [alerts-and-checks.md](docs/lessons/alerts-and-checks.md) |
| A test or a fault run, comparing two versions of a reader, running a branch against production | [testing-and-measuring.md](docs/lessons/testing-and-measuring.md) |
| A deploy or roll, Ansible, Terraform, Docker, disks, certificates, tokens, the backup | [server-and-deploys.md](docs/lessons/server-and-deploys.md) |
| `muffin-ui`: a page, chart, label or read | [app.md](docs/lessons/app.md) |
| Branch rules, required checks, Dependabot, merging, publishing a package | [github.md](docs/lessons/github.md) |
| Scripts over ssh, zsh, `docker exec`, long jobs on this laptop | [shell-and-this-computer.md](docs/lessons/shell-and-this-computer.md) |

## Rules every change follows

Each was learned more than once; the files above hold the cases.

**What counts as evidence**
- **A run that succeeded, a 200 and a green check are not evidence about the data.** Read the counters (they must add up
  to what was asked), then the table, then the page a user sees.
- **Failed, empty, refused and "no such subject" are four different answers.** Record "the provider has nothing" only when
  the subject was asked alone, under the right name, and the provider answered a known-good subject in the same run.
- **A wrong name is not a missing company.** Rule out the spelling, the venue and the share class first.
- **Hold a figure against one from outside its own table.** A split that adds up to itself can be twice the revenue, a
  thousand times too small, or last year's.
- **Measure before fixing, and measure again after.** Say "unconfirmed" when it is. A warm cache, a run during a backup or
  a one-off reading is not a measurement.
- **Check what is already stored, and what an answer you already fetch contains, before adding a source.**

**Collecting data**
- **Raw keeps the provider's answer whole;** every narrowing is in stage 2, which asks nobody anything.
- **A queue must be able to advance:** a subject that cannot be answered, a document too large or a source that lost a
  file must not come back at the head for ever. Test the queue by draining it, not by looking at one page.
- **An upsert cannot take back.** What a run stops producing must be deleted by the same change, and never on a failure.
- **Two rows with one conflict key fail the whole statement.** Remove duplicates before every `do update`.
- **Read a site's terms before measuring it,** put them in the options, and never work around a refusal.
- **Units, signs, currencies and fiscal years belong to the source.** Store what it states and convert at one place.

**Changing a rule or a reader**
- **Compare the old and new version over everything held, and read every loss and every change by name.** Counts of splits
  gained and lost have hidden wrong ones in every reader. A rule right for one company is a rule for all of them.
- **A test must fail when the rule is removed.** Read the clean run first, prove the fault was applied, and give the test
  a case where the right rule and the likely wrong one disagree.
- **When you fix one of these, look for its other call sites before shipping.**

**The database and the app**
- **The app reads with a 3-second limit, and PostgREST's own role has 8.** Time the exact query the app sends, as that
  role, with its filters combined.
- **Anything that grows with the data reaches its time limit one day.** Page it, move it to a job with its own limit, and
  alert on the distance to the limit.
- **A new table needs its grants, its row-level policy and its line in `market.worker_writes()` in the same migration.**
- **Without a known currency, unit or total, show the figure unlabelled or without a percentage.** Never guess dollars.

**Shipping**
- **Merge only when every check has finished and passed, and count them:** a pull request with conflicts runs none.
- **A roll kills running Dagster runs and a deploy ships `main`.** See what is running first, re-run what was killed, and
  read afterwards what is live. No roll or deploy into 00:00–02:15 UTC (prices), 03:00–03:10 (backup) or the SEC run
  from 11:00.
- **Never repair the server by hand.** Fix the repository and ship again.
- **Read the firing alerts and the last `market-verify` runs at every check-in.** A check left red hides the next fault.
- **Never print a secret,** and never put one in a command's arguments or a URL that is logged.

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
([note](docs/deferred/2026-12-27-the-edge-function-leaves-after-a-quiet-week.md)). **Many of the lessons were learned on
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

## The HTTP cache

Every external call goes through **`http-cache`**, an OpenResty read-through cache on `muffin-net`
(`stack/proxy/nginx.conf`, a Jinja template). `settings.CACHE_LOCATIONS` in muffin-ingest names each location and the host
behind it. Every default is the real origin, so the cache can be removed without an outage. Easy to forget:

- **Only a 200 is stored, for its location's time.** An error that arrives as a 200 is stored too, and an expired entry is
  served while the refresh behind it keeps failing. A health probe or a refresh sends `X-Muffin-Cache-Bypass: 1`.
- **A provider with no location keeps working and silently bypasses the cache.** CI compares the two lists.
- **A key in a query string is in the access log** unless that location logs a redacted address.

Everything else is in [providers-and-cache.md](docs/lessons/providers-and-cache.md).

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

## GitHub rules, in short

All repos are public, with Dependabot, secret scanning and a branch ruleset. The whole baseline, and how to set it up on a
new repository without a deadlock, is in [github.md](docs/lessons/github.md#repo-hardening-baseline-every-repo-set-2026-08-08).

- **`muffin-agent`, `muffin-ui`, `muffin-deployment`, `muffin-ingest`:** a pull request with green required checks and
  CodeQL. **The three `*-docker` repos and `langchain-opensandbox`:** a pull request too, in practice, because of the CodeQL rule.
- **The umbrella:** direct push to `main` works, so a submodule pin needs no pull request.
- **Never put a `paths` filter on a workflow that is a required check;** the pull request then waits for ever.
- **A migration must be dated after the newest one on `main`** when its pull request is opened.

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

6. **Memorize lessons** — If the user shares information that will be useful in future sessions (e.g. future roadmap tasks, corrections, disagreements, repeating feedback patterns, new constraints), record it. A lesson goes in the topic's file under `docs/lessons/`, under a heading with the day's subject and date. Only a rule that every change must follow goes in CLAUDE.md, which is loaded in full in every session: keep it under 45 KB. When in plan mode, include this update as an explicit plan step.

7. **Plan in stages, and write the spec to `docs/specs/<yyyy>-<mm>-<dd>-<name>.md`** — review what exists → data model → high-level architecture → low-level design → validate against the real provider → dependencies and isolation → UI → metrics → gap review. Present options with trade-offs at every stage, and ask rather than assume. The stages are spelled out in `dagster-ingestion-best-practices`. This location overrides the brainstorming skill's `docs/superpowers/specs/` default; the specs already there stay put.

8. **Implement in stages that end live** — components → tests → a local run on a tiny subset → parity when replacing data → PR → a live run on a tiny subset → continuous ingestion and backfill, without waiting for the drain → observability, UI, docs → review.

9. **Change the data model rather than work around it** — expand/contract: new tables beside the old, re-point readers, keep the old as a backup. Every action left for later gets a note at `docs/deferred/<yyyy>-<mm>-<dd>-<name>.md` (why, context links, what to do, done when) plus a dated line in `todos.md`. At every step's close, run `python3 docs/scripts/todos_without_a_note.py`: it lists open items with no note, and it is how a decided feature hidden under a ticked parent and a 40-day-overdue drop were found on 2026-11-29.

10. **Deploy only through a PR** in deployable repos (`muffin-ingest`, `muffin-deployment`, `muffin-ui`, `muffin-agent`, the `*-docker` repos): PR → checks green → merge. Umbrella docs, skills and submodule re-pins push directly.

11. **Capture what you learn as memory or skills** — generalised feedback or a stated preference → memory, and the skill it concerns. A procedure that took several iterations or failed first (testing a pipeline locally, reaching Grafana, deploying, reading ingestion logs) → a new skill in the owning submodule, mirrored here.

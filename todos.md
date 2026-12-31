# TODOs

## External dependencies
- [x] I've received response to issue - https://github.com/langchain-ai/langgraph/issues/8470 . Could you respond to it? Share with me before posting.

## UI Improvements

### Agent Runner pages

#### Stock Evaluation
- [ ] Run https://muffin.rafiki.guru/agents/stock_evaluation?threadId=019f2424-affe-7fb0-90dc-0afc0ff80c72 (currently not available after wipe of DB, requires re-testing).
  - [ ] Rename stock evaluation and add "modes", based on mode change system prompt
  - [ ] When agent is in progress it says "working" with a loader. Maybe it makes sense to display there what it's doing with a loader instead of displaying it as separate block at the top of the page?
  - [ ] When I click verbose I see couple extra "Execute". Is it all difference expected? Please adjust message that changes when user switches between "Summary" and "Verbose".
  - [ ] I would like to see summary stats on tool execution for full run on the page with list of all tool runs and success/failed count per each tool. Once clicked I want to see used inputs, collected outputs (where visualisation makes sense - think on custom components to render them nicely) and error list if failed.
  - [ ] Maybe it makes sense to extend input textblock for stock evaluation to allow to create markdown (also it should be rendered properly).

#### Criteria analysis 
- [x] Run https://muffin.rafiki.guru/agents/criteria_analysis?threadId=019f270c-91eb-7420-941d-cbaac3c6b6c7 (currently not available after wipe of DB, requires re-testing).
  - [x] Criteria analysis graph works weirdly. It looks like it doesn't take inputs I provide from the page
  - [x] For each criterion i see evidence and raw reasoning, but i don't see sub steps (data collected, tools used, attempted data collections and failed, etc). As a user i want to be able to see it, maybe in a view of timeline (the same as plan/todo list we have for the agents), by default it should be collapsed. 
  - [x] Raw reasoning looks weird, it looks like one of messages, but doesn't fill like something that makes sense. I guess we lack other important information from the evaluation run.
  - [x] Sub-criteria looks weird for "iPhone ASP Stability/Decline". I'm not sure what it tries to show, maybe we lack some details there as well.
  - [x] I would like to see summary stats on tool execution for full run on the page with list of all tool runs and success/failed count per each tool. Once clicked I want to see used inputs, collected outputs (where visualisation makes sense - think on custom components to render them nicely) and error list if failed.
- [x] Run https://muffin.rafiki.guru/agents/criteria_analysis?threadId=019faada-a9a8-7470-b490-48d5cc41f532
  - [x] When i click on tool execution within Execution tree - it doesn't show the output for succeeded `etf_info` (i see only errored outputs) within Etf index sub-agent tool executions, do you know what is the reason?
- [ ] On Criteria Analysis page - i don't understand what under each criterion means, is it rendered properly? It doesn't lool intuitive
- [ ] Check if we still need `lift_classification_node` considering that we have `_StructuredResponseToStateMiddleware`

#### All agents
- [x] **[DONE 2026-08-02, muffin-ui M27]** Add more custom components/cards for stuctured outputs. Two layers, after inventorying all ~20 structured outputs across the five graphs:
  - **Semantic baseline** — reads field *meaning*: 0..1 `confidence` → gauge, `signal`/`rating` → toned pill, `weight` → share bar, `*_pct` → signed delta, `limitations`/`key_risks` → caveat list, `key_findings`/`catalysts` → checklist, prose → markdown. Headline fields rank first; **empty fields are dropped**. Keys on naming conventions, not a model registry, so future graphs are legible for free.
  - **Hero cards** for the headline payloads: classification, criteria definition, valuation methodology, synthesis, portfolio decision, investment judge, trade plan, resolved outcomes, council verdict (proportional vote bar), specialist strategy grid, research evidence. **18 channels registered, up from 5.**
  - Remaining: the Overview's own result renderers still have separate layouts — folding them onto these cards would remove the last duplication between the two views.
- [x] **[DONE 2026-08-01, muffin-ui M25]** **Work further on execution tree. It looks rough now and misses all the traces**. Replaced by the **run Timeline** (`features/agent-shared/run-timeline/`), built entirely from the LangGraph API — no backend change, no per-graph logic, no Store side-reads — so any graph renders with no UI change. Delivered:
  - **Parallel vs sequential** — LangGraph supersteps (`metadata.step`) are the unit, so steps that ran together are bracketed as "N in parallel" and sequential steps sit on a spine. Verified on prod: criteria `0:1 1:1 2:2∥ 3:1 4:10∥ 5:1`, trading's 4 analysts, council's **19-wide** fan, stock_evaluation's 9-wide sub-agent fan.
  - **Input · Plan · Timeline · Output per node, recursively** — a sub-agent/subgraph inside a timeline expands into its own full card. Deep agents get `values.todos` as the Plan and plan updates render as the resulting checklist; pipeline graphs get their child supersteps.
  - **Real durations** from checkpoint `created_at` + relative bars; **running/pending/failed** states at last (`next` is finally read); `stream.subagents` is now read, giving stock_evaluation live sub-agent visibility it never had.
  - **Custom components** dispatch on the **state channel** a node wrote (data-driven, so unknown channels degrade gracefully instead of mis-rendering).
  - **Tool executions panel is gone** — tool calls live on the step that made them; the dead run-wide roll-up and the Store cache join were deleted.
  - Remaining gap: **per-tool duration** still isn't available (messages carry no timing; it would need a backend change).
- [x] **[DONE 2026-08-01, muffin-ui M26]** Timeline review follow-ups:
  - **Loaders/skeletons** — each facet holds a labelled skeleton in its final place while its namespace is fetched, rows show a spinner instead of a chevron while loading, and the initial state says "Reading this run…".
  - **Input prompts render as markdown** once expanded (clamped plain text while collapsed — `Markdown` returns a Fragment and can't be line-clamped).
  - **"Package" no longer repeats the criterion** — a leaf writing the same state channel as its parent is a terminal pass-through; the row and its duration stay, the duplicate card becomes one line. Also stopped the transcript auto-expanding the final structured output that the Output facet already shows.
  - **Criterion cards now use the Overview's `CriterionDetails`** (evidence, data sources, sub-criteria, limitations, "no live data" warning, folded raw reasoning) — the require cycle that justified the lean duplicate no longer exists.
  - **Stuck plan explained**: on 019faada the ticker-classification agent wrote 4 todos at superstep 5 and **never called `write_todos` again**. The UI now labels a finished node's unrevised plan honestly instead of showing "1 of 4". **Agent-side follow-up below.**
  - **Motion**: exit fades, staggered lanes, a breathing rail on the running branch, count-up summary — all `useReducedMotion`-gated.
- [ ] **Deep agents don't maintain their `todos`** (found 2026-08-01). `TodoListMiddleware` gives them `write_todos`, but nothing in the prompts requires marking items complete, so a plan gets written once and abandoned — `ticker_classification` on 019faada wrote 4 todos at superstep 5 and never touched them again through 7 more supersteps. muffin-agent prompt/middleware change; the UI already reports it.
- [ ] **Explore current Criteria Analysis page. Check how all details for sub-agents and tool executions are read reccursively. Add the same for all other agents**.
- [ ] Tool failure list can be quite long (in tool execution panel) Let's collapse it by default

#### Trading decision
- [x] Run https://muffin.rafiki.guru/agents/trading_decision?threadId=019f2328-3016-74a1-ab7e-293d648d7af9  (currently not available after wipe of DB, requires re-testing).
  - [x] **[DONE 2026-07-14, muffin-agent #117 + muffin-ui M16]** Sub-agents rendered as plain text while there's json — both debates (bull/bear + risk) are now real `multi_agent` conference subgraphs, discovered as sub-agent rows and rendered as chat-bubble conversations (`detail: 'debate'`); AI message bodies that are raw JSON now render via `JsonBlock` (mirrors the chat-agent renderers). Sub-steps: each analyst sub-agent row shows its `tool_runs` (inputs/outputs/errors); full intermediate transcripts are not persisted backend-side (deferred — muffin-ui ROADMAP M16).
  - [x] **[DONE 2026-07-14, muffin-agent #117 + muffin-ui M16]** Risk debate empty — the risk stage now maps to `risk_debate_messages` with a debate renderer; expanding it shows the 3 debater turns. (Verified on a fresh MSFT run: "Risk debate · 3 turns".) The bull/bear debate was previously NOT a subgraph so it had no sub-agent row at all — migrating it onto the conference framework gives it a symmetric `investment_debate` row.
  - [x] **[DONE 2026-07-14, muffin-ui M16]** Debaters collapsed by default — `DebateView` is now a standard `Collapsible` (Card + title + "N turns"), collapsed until tapped.
  - [x] **[DONE 2026-07-14]** Tool execution summary stats — the panel was already mounted; it now populates for trading runs (backend `tool_runs` capture, muffin-agent #108). Verified on a fresh MSFT run: "Tool execution · 65 calls · 23 failed". Old threads predating capture show an explanatory empty-state hint.
  - [x] **[FIXED 2026-07-14, muffin-agent #117]** BUG found while investigating: the bull/bear debate turns were exactly duplicated (2 → 4) because the risk-debate conference subgraph (running after the investment debate) echoed the shared `operator.add` debate channels back through write-back, and the parent re-applied the reducer. Fixed by adding `output_schema=` to `build_conference_graph` and restricting both trading conferences to their own channels. Verified on a fresh run: `investment_debate_messages` = exactly 2 turns, no duplicates.
- [x] Run https://muffin.rafiki.guru/agents/trading_decision?threadId=019f6223-5de5-7f73-bf06-02bb0087acc3 (currently not available after wipe of DB, requires re-testing).
  - [x] Investor council's input block look different on the agent call page, can we standardize how agent input blocks look within trading decision, deep research and criteria analysis? When run is started or when I open past call I believe we can have some nice presentation of inputs passed to the agent instead of keeping them as text fields with option to update values for agents that doesn't support follow-up asks. If agent supports follow-up let's have other way to provide this information without amending intial input fields. Additionally I really like how screen looks like when i want to launch stock evaluation agent input textbox at the middle appearing with animation, some example configuration, etc. Can we may have all agents have similar starting screen, so it's emotional and produces some joy?
  - [x] When past run is opened for Trading decision I see that bull vs bear and risk debate are wrapped in rounded-muffin which is different from other stages, let's have it consistent.
  - [x] In subagents panel output of individual subagents doesn't look nice. For debators - it's almost ok, but I don't think it makse sense to have subagent debates wrapped in collapssible block, since they are anyway can be collapse and expanded as full subagent. For analysts it looks weird when i firstly open it - it show response as plain text with weird backgroun, then it makes call to history endpoint and once response is received it's rendered properly. If we already have response for that agent loaded - let's render it nicely and can we add some animated loaders (maybe with skeleton) on this page, so skeleton pulses on the blocks until content is fully loaded for a given container.
  - [x] Also in subagent's panel analyst input is rendered as a message, but they may contain markdown. Let's make sure we render input prompts for subagents properly.
  - [x] On this agent (as well as on other agents) - I see that tool response is marked as success even if the tool errored (e.g. Tool 'get_indicators' failed after 1 attempt with ToolException: OpenBB equity_price_historical response missing 'date' column.. Please try again. is faulty response, another example: Error calling tool 'news_company': HTTP error 400: Bad Request - {'detail': "Missing credential 'intrinio_api_key'. Check https://intrinio.com to get it. Refer to the documentation for setting provider credentials at https://docs.openbb.co/platform/settings/user_settings/api_keys."}. There are other possible faulty responses, please check). Let's make sure that we mark such failures as failures and not success. Maybe some backend change is needed? Let's be langgraph idiomatic here.
  - [x] In each sub-agent I see section "Tool calls", while on the page I see section "Tool execution" and they look a bit different. Why is it happening? Can we standardize and re-use the same component or is there any reason to have them separated? Please analyse, provide your findings and ask me on which one to use with your recommendation.
  - [x] Overall sub-agent flow in steps looks nice, however model reponse looks detached from the steps block. For Market Analyst i see panel with steps, then model response, then message "You have not produced the required structured output. Call the MarketAnalystOutput tool now with your final answer." and then panel with on item "MarketAnalystOutput". Let's think on how to render it better, so it feels like one flow.
- [ ] *TODO double-check UI if it still up-to date request*. On trading decision page we have blocks with information outputed by steps (e.g. Sentiment, Market / technicals, Bull vs Bear, etc). I don't like how it's displayed now, it's not joyful, emotional, nice, enjoyable. Investor council UI and Criteria Analysis is a bit cleaner. Can we improve UI somehow? Check skills and plugins available to you to learn more about UI/UX design and react native best practices


#### Investor Council
- [x] Run https://muffin.rafiki.guru/agents/council?threadId=019f22ac-0182-7db0-bea2-83930b1183db  (currently not available after wipe of DB, requires re-testing).
  - [x] **[DONE 2026-07-12, muffin-ui M15]** I don't see specialists as icons, only as subagents at the bottom. I would like to see them in the same way as personas — specialists now sit in the arena grid with their own icons/animations; the bottom panel remains only as a fallback for unknown future nodes.
  - [x] **[DONE 2026-07-12, muffin-ui M15]** Neither persona output nor specialist output looks useful… — new unified `MemberDetail` card for personas AND specialists: step timeline (collect → compute → verdict), reasoning as markdown, typed evidence via structured renderer, "Data collected" (per-member tool runs, cache-joined to full payloads), live transcript while streaming. Remaining gap: `technicals`/`sentiment` fetch via `cached_invoke` which bypasses capture — they show evidence but no tool list (muffin-ui ROADMAP backlog).
  - [x] **[DONE 2026-07-12]** I would like to see summary stats on tool execution (the same as for Criteria Analysis) — the panel was already mounted; the backend now captures council tool_runs (muffin-agent #109 personas, #116 ReAct specialists), verified on a fresh run ("58 calls · 6 failed"). Old threads (like the one linked above) predate capture and show an explanatory empty state.
- [ ] On investor council page - I don't see subagents panel (the same as i see for trading decision or criteria analysis)

## Backend
- [x] I don't see langgraph's db in my supabase. What should we do to have it accessible from studio?
- [x] **Connect Ollama cloud as alternative provider for open router. Use Ollama Cloud as main model and openrouter as fallback. For Ollama Cloud we should have separate `llm_requests_per_second`, it should be provider specific and `llm_requests_per_second=0.3` is only for open router.**
- [ ] Setup Supabase realtime to send notfications when workflow is finished to user.
- [~] **Setup edge functions (with Deno) as endpoints for UI data** — *partly done 2026-08-09.*
  The first edge function (`market-refresh`) and the `market` schema shipped, plus a new internal
  `openbb-api` service (same image as `openbb-mcp` — `openbb-core` already ships the FastAPI app).
  **Reads deliberately do NOT go through an edge function**: `market.*` is exposed over PostgREST,
  so the UI reads tables directly with supabase-js and the function is only the writer.
  Remaining: user wealth CRUD, and the country/classification tables (Phase 2).
- [x] **Market data Phases 1–3** (see `muffin-ui/ROADMAP.md` M5): sector performance +
  timeframe, classifications/countries/growth, and sector constituents + real sub-sectors are
  all server-backed. **DEPLOYED + verified live 2026-08-09** — 77 sector / 171 country / 315
  instrument rows; the country, group and sector screens render server data with provenance.
- [x] **`force` flag on market-refresh** — done 2026-08-09, service-role only (the anon key is
  public). Bypasses the TTL and error backoff, never the in-flight lock.
- [x] **`skeleton-check.mjs` path traversal** — fixed 2026-08-09 by extracting the shared
  `scripts/lib/serve-dist.mjs`; both smoke scripts now serve from an allowlist.
- [x] **Scheduled warm-up** — done 2026-08-09 as `market-warmup.yml` (02/08/14/20 UTC), verified
  by a real dispatch: 5/5 resources, exit 0. GitHub Actions rather than pg_cron — no DB change, no
  new infra, and the run is visible/disable-able in CI. Every 6h rather than per-TTL because
  yfinance rate-limits.
- [x] **Market data Phase 4** — asset universe + stock page DONE 2026-08-09. Every market
  surface is now server-backed or explicitly badged; the unbadged-invented-numbers gap is closed.
  - [ ] **Sector donut weights stay SAMPLE — blocked, not deferred.** `etf/sectors` is FMP-only
    and premium (402 on our key); `index/sectors` is TMX (Canada) only. Deriving weights from our
    own 35 curated tickers would be a different number wearing the index's name. Needs either an
    FMP upgrade or another provider.
- [x] **Anon key could read every user's LangGraph run content** (found + fixed 2026-08-09).
  Supabase's default `public` grants applied to LangGraph's tables, so `GET /rest/v1/thread` and
  `/rest/v1/checkpoint_blobs` returned real rows to anyone with the public anon key. Fixed in
  `03-security.sql`. **Not yet deployed** — verify after the next deploy that `/rest/v1/thread`
  returns a permission error while `user_backups` still works. (Related: the "Double check
  authorization rules" item under Other P1.)


## Testing
- [x] **Re-document everything in README.md (all the features available in UI). Explore which code is currently redundant. Document which pages currently use mocked data (or data that is hardcoded and not stored on backend). Check if all of features documented in README work** — muffin-ui M28. README rewritten and now verifiable by `scripts/verify-readme.mjs` (76 pass / 0 fail against a real build + the live deployment); 7 false claims corrected (chat edit/regenerate/branch are unwired; council is 19 seats not 13; the sign-in gate hides the whole form; ollama/Server default/Tool lessons/Ollama key were missing); `/verify`, the stepped auth flow and the M27 renderer layers documented for the first time; a "Real vs. sample data" table added (Globe/Markets/Portfolio touch no backend); dead code deleted (`tool-cache.tsx` was still polling the store for a context nothing read, plus the Expo template theme files); React #418 root-caused to nginx `try_files` vs Expo's bracket filenames.
- [x] I now have chart component, but I don't see it rendered anywhere.
- [x] I don't see data gathered panel anywhere, is it rendered?

## OpenBB providers / API keys

Verified 2026-08-10 against the installed registry (`RegistryLoader.from_extensions()`), not the
docs. **32 providers installed; 17 need no key at all.** The env var is the provider's declared
credential name upper-cased — which is NOT always `*_API_KEY`.

**Configured and verified working**

| Provider | Env var | Tier | Verified |
|---|---|---|---|
| fred | `FRED_API_KEY` | free | ✅ 318 rows (`economy/fred_series?symbol=GDPC1`) |
| tiingo | `TIINGO_TOKEN` | free | ✅ 250 rows — **token, not api_key**; the `.env.example` was right |
| biztoc | `BIZTOC_API_KEY` | via RapidAPI | ✅ 144 rows (`news/world`) |
| fmp | `FMP_API_KEY` | free | ⚠️ works, but gates **per symbol** on fundamentals (AAPL 200, BHP 402) and ETF/index endpoints are premium |
| alpha_vantage | `ALPHA_VANTAGE_API_KEY` | free | ⚠️ **key valid but unusable for price history** — OpenBB requests `outputsize=full`, which AV charges for; free is also ~25 req/day |

**No key required (17)** — `cboe deribit ecb famafrench federal_reserve finra finviz government_us
imf multpl oecd sec seeking_alpha stockgrid tmx wsj yfinance`

- [x] **FINRA needs no credentials** — the installed `finra` provider declares none, so the client
  id/password issued for FINRA's API portal are **not used by anything here**. They were shared in
  plaintext, so **rotate that password** regardless.

**Free keys still worth adding** (installed, currently unset)
- [ ] `BLS_API_KEY` — US Bureau of Labor Statistics (CPI, employment). Free.
- [ ] `EIA_API_KEY` — US Energy Information Administration (oil/gas/power). Free.
- [ ] `NASDAQ_API_KEY` — Nasdaq Data Link. Free tier.
- [ ] `CFTC_APP_TOKEN` — a **Socrata app token**, not an api_key. Free.
- [ ] `CONGRESS_GOV_API_KEY` — congressional trading/bills. Free.
- [ ] `ECONDB_API_KEY` — free tier (some endpoints work keyless).

**Paid only** (installed, unset — add only if a feature needs them)
- [ ] `BENZINGA_API_KEY` — paid. Would fix the council's `fetch_company_news(provider="benzinga")`,
  which currently fails.
- [ ] `INTRINIO_API_KEY` — paid. The other provider for fundamentals/ratios besides FMP.
- [ ] `TRADIER_API_KEY` + `TRADIER_ACCOUNT_TYPE` — free **sandbox**, paid production. Options data.
- [ ] `TRADINGECONOMICS_API_KEY` — paid.

**Not installed**
- [ ] `POLYGON_API_KEY` does **nothing** — `openbb[all]` does not ship `openbb-polygon`. Add the
  package to `openbb-mcp-docker/Dockerfile` first if you want it.

**Which paid key would actually buy the most:** `INTRINIO` (unblocks fundamentals, currently
reverted because FMP gates per symbol) or an **FMP paid tier** (also unblocks `etf/sectors` for
the donut weights and index constituents). Both are tracked above under the market-data items.

## CI/CD
- [ ] Setup dependabot, branch protection, codeql, etc for other repos as it's setup for muffin-agent
- [ ] Fix typing issues

## Deployment / infra
- [x] **[RESOLVED 2026-07-11] Deploys failing: hung `apt-get` held the apt lock on the Oracle node.**
  Every `deploy` since 2026-07-10 21:02 failed on the Ansible playbook's first apt task
  (`apt-get clean` → `E: Could not get lock /var/lib/apt/lists/lock … held by process 4057282`).
  Root cause: the systemd `apt.systemd.daily` `apt-get update` (PID 4057282) hung **2 days 8 hours**
  on an unreachable mirror because **no apt `Acquire` timeout was configured**, holding the lock the
  whole time. **Fixed:** SSH'd the node, SIGTERM'd the hung apt tree (freed the lock, `apt-get clean`
  verified), added `/etc/apt/apt.conf.d/99timeout` (`Acquire::http/https::Timeout 30`,
  `Acquire::Retries 3`) so `apt-get update` can never hang indefinitely again, then reran the deploy
  → **success**; new digests rolled out (agent `ff2ddcb5`, ui `abb659e4`), both services `1/1`.
  **Still TODO (muffin-deployment patches, out of push scope):**
  - Codify the apt timeout in the provisioning Ansible (so a re-provision keeps it) — mirror
    `/etc/apt/apt.conf.d/99timeout` as a template task.
  - Make the apt-cache task **non-fatal** / add `lock_timeout` so a held apt lock can never block the
    whole application deploy (the Swarm stack update doesn't depend on apt at all).
  - **nginx upstream-resolution race:** during the rolling update the `muffin-ui` container
    crash-looped a few times with `nginx: [emerg] host not found in upstream "langgraph-api"` because
    both services restarted simultaneously and nginx resolves its upstream at boot (hard-fail).
    Swarm auto-retried and it self-healed, but it delays convergence and logs scary errors. Fix in
    `deploy/nginx.conf`: use a `resolver` (Docker embedded DNS `127.0.0.11`) + a variable `proxy_pass`
    upstream so nginx resolves lazily at request time instead of failing at startup.
- [ ] **Investigate ~28s checkpoint reads on criteria_analysis threads (Oracle node / Supabase Postgres).**
  Measured 2026-07: `GET /threads/{id}/state`, `POST /threads/{id}/state/checkpoint`, and
  `/history` all take **~28s** on criteria threads while returning only tens of KB, whereas the same
  endpoints return in **0.1–0.2s** on research/other threads and `/info` is instant. So it's
  **server-side query latency, not payload size or network** — most likely the volume of
  per-thread subgraph checkpoint rows (criteria fans out N Send workers, each a 2-node subgraph)
  in the `langgraph` DB after the M8 Supabase cutover. The muffin-ui M12 migration removed the UI's
  dependence on these calls for run views (it no longer walks 15 checkpoints), so this is no longer
  user-visible on the run pages — but it still hurts any state read and is worth fixing.
  Steps: on the node, count rows in `checkpoints` / `checkpoint_blobs` / `checkpoint_writes` per
  `thread_id` + `checkpoint_ns` for a criteria vs a research thread; `EXPLAIN ANALYZE` the state
  query LangGraph runs; verify the checkpointer indexes survived the Supabase cutover (the managed
  `langgraph-api` schema ships specific indexes on `(thread_id, checkpoint_ns, checkpoint_id)`);
  check whether langgraph-api ≥0.11 / deepagents 0.6 **delta channels** (10–100× smaller
  checkpoints) reduce it once deployed. Requires SSH to the Oracle node.

## Other P0
- [x] **Can we maybe instead of relying on setting something in metadata to define how to render runs use graph_id that is returned from langgraph api, i guess it's set by langgraph, so reliable, isn't it?** — **Done (muffin-ui M17, 2026-07):** the Calls tab now renders each run entirely from the server's own `metadata.graph_id` (set by LangGraph on every run, 1:1 with a registry `id`) for title/icon/filter/reopen — the app-written `metadata.agentId` tag is gone (it had silently broken in the M12b `useStream` migration, which is why the deployed Calls list was showing every recent run as a generic "Agent run"). Run *structure* already came from protocol-v2 `subgraphsByNode` discovery. The Calls descriptor + council input-restore now read raw inputs from persisted state (search `extract`), and `searchThreads` uses `select` to drop `values` from the list payload (~100× lighter: 2086 KB → 16 KB / 50 threads). No client-side thread metadata is written anymore.
- [x] How can i have in langfuse traces grouped by thread_id?
- [ ] **When i trigger run and then open it from calls page it's initially shown as completed and then after some time it's back to running state.**
- [ ] **Figure out why and in what cases runs go to interrupted state and how to continue them.**
- [~] **Develop Stock page** — *partly done 2026-08-09.* It now shows name, sector, the
  provider's real industry (sub-sector), country, market cap, a performance strip across every
  period and a **price chart** (1M/3M/6M/1Y from `market.prices`).
  - [ ] **Financials are BLOCKED on the FMP tier — investigated and reverted 2026-08-09.**
    `equity/fundamental/metrics` looked promising (it returns EV/EBITDA, ROE, ROIC, FCF yield,
    net debt/EBITDA) and an early 3-symbol test batched fine. **That test did not generalise.**
    Measured per symbol on our key: AAPL/MSFT/NVDA/JPM/XOM/PFE/KO/NKE/TSLA return 200, while
    **NEE, PLD, BHP and SAP return 402** — FMP's free tier covers a SUBSET of symbols, and every
    non-US name tested is outside it. A metrics card that appears for Apple and silently vanishes
    for BHP is the kind of half-truth this whole workstream removed, so the code was reverted
    rather than shipped. Needs an FMP upgrade or another fundamentals provider.

    **SUPERSEDED — fundamentals are NOT blocked, and the conclusion above was drawn from the wrong
    search.** Every finding in it is true and beside the point: I probed the providers we hold
    KEYS for, rather than the providers that could answer. **Keyless yfinance serves
    `equity/fundamental/metrics`** for the whole universe, non-US local listings included
    (`005930.KS`, `7203.T`, `KGH.WA`), with no key and no per-symbol gate. Measured 2026-08-14:
    **11,395 of 12,348 equities have fundamentals (92%), `pending_fundamentals` = 0.** Twice in
    two days the answer was already inside a response we were fetching — market cap was the first,
    the operating country the third. Left here rather than deleted because the FMP measurements
    are still the reason not to buy an FMP key.
  - [x] **Run/conclusion history for a ticker** — DONE + live 2026-08-09. Reuses the Calls tab's
    `threads.search` under the same query key; runs sit above the launchers. **Limit:** filters
    the 50 most recent threads, because `extract` is a display projection and not a queryable
    index. Making it complete means promoting `ticker` into thread metadata at run start
    (muffin-agent change).
- [ ] Add new UI style: `terminal` for bloomberg users.

## Mobile App
- [x] Build the app for Android
- [x] Enable building Android app via pipelines.
- [x] [BUG] I've opened Trading Decision (past call), then clicked on "Risk Debate" sub agent to expand and app has crashed. Why is it happening?
- [ ] additional small feedback for the next steps - when I'm not authenticated in app (cloudflare) - calls screen shows not meaningful error. Can we have a better error for such cases and for cases when auth is expired while user browses app/web
- [ ] On Android Countries SVG is not clickable.
- [ ] Build the app for iOS

## Other P1
- [ ] Improve OpenBB MCP to cache results there. OpenBB MCP: extend server to cache data there instead of within agents.
- [ ] **Develop point in time analysis**.
- [ ] AI wizard to which you can upload screenshots, receipts, PDFs and some text and it will fill the data in the system automatically (portfolio, holdings, etc)
- [ ] Add currency to settings
- [ ] Double check authorization rules to make sure users can't delete/amend something that they haven't created (e.g. store). And can't read memories that are not their. 
- [x] Currently when i open existing runs - page loading time is quite high. I guess it can be that way because we are loading everything at once from state. Our agents has subagents/subgraphs/etc. Can we maybe load firstly only parent graph information and then load remainin details when user interacts with page? E.g. On council page - we can postpone loading details from each individual persona until the user clicks on persona. For tool calls - maybe we can load firstly overall stats and load details only when user clicks on specific tool/execution. For criteria analysis - i guess we can load criterion information via separate call as well when user clicks on criterion (lack we do for subagents panel). For individual steps of trading decision maybe we can do the same?
- [x] Handle 401 when after idle browser tab and broken connection
- [x] **https://muffin.rafiki.guru/api/docs doesn't allow to do calls since when i click "Test request" it assumes that site is hosted at root uri (https://muffin.rafiki.guru/), not https://muffin.rafiki.guru/api/ . How can we approach it?**
- [ ] **Check how much data and under which logic gets pulled on market-refresh**. Check how data is strucutred in db. Consider having always option load more for data that is loaded in batches (e.g. history prices). Histroical data doesn't need refresh, we only need to pull latest data, make sure it's handled by data refreshers.
- [x] **Check why not all tickers are pulled** — answered 2026-08-09. The universe IS only the
  ~35 authored tickers (2-5 per sector); nothing is being dropped. The sector list is now paged
  (20/page, largest first, Load more) and the country filter is fixed, but a BIGGER universe is
  blocked on the providers:
  - **finviz screener** has the right columns (name/country/sector/industry/market cap in one
    call) but returns **MANGLED SYMBOLS** — `EEXFY` for Expensify (EXFY), `TTEAM`, `CCRSR` — the
    same first-character duplication as its broken `price_performance`, and its `country` filter
    is ignored. Unusable as an identifier source.
  - **yfinance screener** returns correct symbols + names but no country/sector/industry, and
    orders by day change rather than size.
  - **Scaling:** multi-period returns come from batched daily history (45 symbols ~9s); a few
    hundred will not fit the edge worker's 60s. Either performance covers a top-N subset (the UI
    already renders "no number" honestly) or it needs another source.
  - Likely shape: yfinance screener for symbols + batched `equity/profile` for country/industry,
    performance limited to the top N by market cap.
- [x] **I see tables with data are now unrestricted** and there are couple security treats. — fixed: RLS on every `market` table (public read on reference data, `refresh_log`/`ingest_run` denied to everyone but service_role), `public` locked down from anon/authenticated, and DEFAULT PRIVILEGES revoked so a new table is not exposed by accident. Verified by BEHAVIOUR, not flags: anon reads 200, anon writes 401, `ingest_run` 42501.

## Market reference data — deferred scope (recorded 2026-08-10)

The universe now comes from SEC N-PORT fund holdings: **38 funds → 9,786 securities,
16,424 holdings, 514 sector constituents**, replacing 35 hand-authored tickers.
`market.tracked_fund` is the control surface — everything below is a ROW, not a code
change, unless noted. Free/paid marked where a provider is involved.

**Set this up (free, 2 minutes, big win)**
- [x] **`OPENFIGI_API_KEY` — SET SINCE 2026-08-10 AND WORKING.** This entry said "it just needs a
      value" long after the value was there, and I relayed it to Alex as an outstanding action.
      Verified 2026-08-13 by running the resource: `resolved: 2279, requestsUsed: 24` — about 95
      ISINs per request, which is the KEYED rate (anonymous is 10, and would have needed ~228
      requests). `remaining: 0` in a single pass, exactly as the keyed limit promises.
      **Check a secret by exercising it, not by reading a note about it.**

**Provider keys: what is actually usable (measured 2026-08-13)**
- [ ] **FMP is DEAD for this stack, and no key fixes it.** OpenBB's fmp provider calls the **v3**
      API, which now answers `403 Legacy Endpoint: only available for legacy users who have valid
      subscriptions prior August 31, 2025` — for AAPL as readily as for anything else, so it is not
      the per-symbol gating recorded previously. FMP's current `stable` API does work
      (`/stable/key-metrics?symbol=AAPL` → 200), but **SAP and BHP still 402 Premium** there, so the
      original reason fundamentals was reverted holds on the new API too. Nothing in the pipeline
      asks for `provider=fmp`, so there is no breakage to fix — but do not expect an FMP key to
      unblock anything without an openbb upgrade AND a paid plan.
- [ ] **Alpha Vantage** is wired and keyed, but 25 calls/day, US listings only — a per-security
      lookup for a page someone opens, never a universe-wide refresh.
- [x] **FMP re-tested with the live key, 2026-08-15 — DO NOT BUY IT for this.** Two separate walls:
      - **v3 is dead**: `403 Legacy Endpoint` for anyone without a pre-August-2025 subscription.
        openbb's fmp provider calls v3, so an FMP key cannot reach this pipeline through openbb at
        all, paid or not.
      - **`stable` works but gates PER SYMBOL, harder than recorded.** `stable/splits?symbol=AAPL`
        returns real data (4-for-1 on 2020-08-31); `7203.T`, `SAP.DE`, `005930.KS`, `NESN.SW`,
        `BHP.AX` — and **`ROST` and `TPR`, ordinary US large caps** — all return
        `402 Premium Query Parameter`. The free tier is a short allowlist, not "US only".
      So FMP would need BOTH a paid plan AND a direct client bypassing openbb, to buy something
      Tiingo already gives for the US universe. Tiingo is the right choice; this is recorded so the
      option is not re-explored.
- [x] FRED and Biztoc keys are set. Unused by the market pipeline.
- [x] **Tiingo is now USED** (2026-08-15, deployment#139) — `security-corporate-actions` reads its
      daily EOD for `splitFactor` and `divCash`. The key had been sitting in GitHub secrets since
      08-10 while this file said it was unusable. See the correction below.

**Classifications not pulled**
- [ ] **GICS proper** — PAID, needs a licence. yfinance/finviz taxonomies are the proxy, which
      is why `provider_sector` sits beside the curated `sector_id`.
- [x] **Sub-industry depth — level 2 IS populated** (corrected 2026-08-14; this entry claimed
      "only level 1" long after it stopped being true). Measured: **11 level-1 sectors, 151
      level-2 industries, 7,577 equities carrying one**, from `equity/profile.industry_category`.
      What remains unpopulated is level **3+**:
      - [ ] **Industry group / sub-industry (levels 3–4)** — `taxonomy_node.parent_id` models the
            full GICS-shaped tree and level 3 is empty (measured: 0 nodes). yfinance gives one
            industry level and no more, so this needs GICS proper or another taxonomy source —
            it is the same blocker as the entry above, not a separate backlog item.
- [x] **Style (growth/value/blend) — the fake heuristic is DELETED (2026-08-12, muffin-ui #76).**
      `taxonomy.ts` derived it from the price move (`changePct > 15 ? 'growth'`), which is not what
      growth and value mean, and nothing rendered or filtered on it. Removed rather than sourced:
      a real style classification needs a factor or fundamentals source, and inventing one from a
      return is worse than having none. Still open as a thing we do not pull:
      - [ ] **Style (growth/value/blend)** — needs a real factor/style source
      (`changePct > 15 ? 'growth'`). Needs a real factor source.
- [ ] **Size bands, factor exposures, ESG, credit ratings, per-fund currency exposure.**

**ETFs not CATALOGUED — different problem from "not tracked", and it was total (found 2026-08-17)**
- [x] **The exchange directory contained ZERO funds** (deployment#144, migration 69). Of 102,390
      rows in `exchange_listing`: 99,673 Common Stock, 2,717 Depositary Receipts, **0 funds** —
      against the 74 ETFs the universe held, every one hand-added. Nothing could report it: every
      coverage number is computed over `security_type_code = 'equity'`, so an entire missing asset
      class moves no metric. **The failure was an ABSENCE, and absences do not raise.**
      The trap, worth not rediscovering: OpenFIGI has TWO type vocabularies and only the fine one
      works here. `securityType2: 'Mutual Fund'` returns **44,119** for the US (FEUCX, WATFX —
      open-end funds, not exchange-traded, and over the 15,000 paging ceiling), while
      `securityType: 'ETP'` returns **6,664** actual ETFs. SPY is `securityType: 'ETP'` INSIDE
      `securityType2: 'Mutual Fund'`. `exchange_sweep_type.figi_field` now records which field a
      type uses. A typo there does NOT error — **OpenFIGI ignores an unknown filter key and returns
      the venue unfiltered**, which is how "Samsung Electronics" once returned 8,725 mostly options.
- [ ] **Decided 2026-10-25 (the user):** track at least one fund per country, per sector, per (country, sector)
      pair and per growth/value style where a US-registered fund exists:
      [note](docs/deferred/2026-10-25-track-a-fund-per-country-sector-and-style.md), to be planned.
      Was: **Decide which newly-catalogued funds to TRACK.** Cataloguing makes ~6,664 US ETPs searchable
      and promotable; it deliberately does NOT ingest their holdings. Tracking all of them would
      mean 6,664 N-PORT filings against SEC's ~10 req/s fair-access limit and would swamp every
      downstream backlog — and most are not US-registered so they file no N-PORT at all.
      `tracked_fund` stays curated; this just makes choosing the next one a query instead of a
      memory. **Blocked on a product call, not on engineering.**

**ETFs not tracked** (a row in `market.tracked_fund` each)
- [x] **Style/size and thematic ADDED 2026-08-13** (migration 48): IWF, IWD, IWM, RSP, SMH, ICLN.
      IWM alone brought 1,922 small caps no other tracked fund holds. **MDY was REJECTED** — it is
      a unit investment trust, and UITs file no N-PORT.
- [x] **Fixed income ADDED 2026-08-13**: AGG, LQD, HYG, TIP, EMB. AGG brought 13,266 securities and
      is why `market.security` is now majority BONDS (15,159 vs 12,348 equities).
- [ ] **Commodity: DBC, USO, SLV — STRUCTURALLY IMPOSSIBLE, not deferred.** SLV is a commodity
      trust and USO/DBC are commodity pools filing 10-K; none files N-PORT. Needs a different
      source entirely.
- [ ] Still not tracked: cyber-security and AI/data-centre thematics (the "Sectors: AI
      infrastructure, cyber security" item above).
- [ ] **Non-US UCITS funds — structurally impossible**, they file no N-PORT. Not a backlog item.
- [x] FM disabled — no NPORT-P since 2024-11-30, the fund was reorganised away.

**Securities not covered**
- [ ] **Non-US listings.** Ticker resolution asks OpenFIGI for the US line (`exchCode: 'US'`);
      a Japanese or Swiss local line needs an exchange → provider-suffix map (the thing
      `security_provider_symbol` exists for, e.g. NESN → NESN.SW). Until then a foreign
      holding is stored and classified but has no symbol.
- [ ] **Local lines vs ADRs** (SAP XETRA vs NYSE) — needs the `listing` table the model leaves
      room for.
- [ ] Anything **no tracked fund holds** — coverage grows by adding funds, not by scanning.
- [ ] Mutual/closed-end funds, individual bonds, futures/options/MMF, crypto beyond BTC/ETH, pre-IPO.

**Statements — verified available, not yet pulled (2026-08-11)**
- [ ] `equity/fundamental/income` / `balance` / `cash` / `dividends` all return real data from
      KEYLESS yfinance, for non-US listings too. Measured: AAPL income 4 periods x 34 fields,
      balance 4 x 63, cash 4 x 46, dividends 92 payments; Samsung (005930.KS) 4 x 48, 4 x 82,
      4 x 58, 60 payments. Pulling them is a SCHEMA decision (a statement is ~50 line items per
      period per security, so ~10k securities x 4 periods x 3 statements is millions of rows) —
      most likely a `security_statement(security_id, statement, period, data jsonb)` rather than a
      column per line item.

**Data not pulled**
- [ ] **Fundamentals (P/E, revenue, margins)** — every provider we hold a key for was measured
      2026-08-11 and none can serve this universe:
      FMP free gates PER SYMBOL (BHP/SAP/NEE 402); ~~Tiingo free is **limited to the DOW 30**~~
      **— THAT WAS WRONG, measured 2026-08-15.** Tiingo answered for every US-listed name tried
      (ROST, STX, TPR, ISRG, SNDK) plus ADRs, and a 28-symbol sample of our OWN tickers came back
      **26 covered (93%)**, thin OTC foreign-ordinary lines included. What it genuinely does not
      cover is LOCAL FOREIGN listings — 7203.T, SAP.DE, 005930.KS, NESN.SW all 404. The claim cost
      weeks: corporate actions and total return were both filed under "blocked on money" while a
      working key sat in GitHub secrets. **Re-test a provider claim before building a roadmap on
      it**
      ("Free and Power plans are limited to the DOW 30"); Alpha Vantage has NO per-symbol gating
      (SAP, BHP, NEE all return P/E, revenue and margin) but covers **US listings only** — every
      local symbol tested came back empty — and caps at **25 calls/day**, which is ~160 days for
      the US names alone. Needs a paid tier, or a small curated US set refreshed slowly.
- [x] **Market cap** — NOT blocked after all. yfinance returns it in the `equity/profile` response
      `security-profiles` already reads; the resource was discarding it. Shipped 2026-08-11 at no
      extra request.
- [ ] **Market cap** — same gap; the sector page currently ranks by fund weight instead, which is
      a fact from a filing rather than an estimate.

**OPEN (2026-08-12) — what the reference-model work did NOT finish**
- [x] **`security-fundamentals` drains — PROVEN 2026-08-12 after #88 deployed.** Two runs wrote
      470 and 207 rows where it had written **0 all day**; backlog 6,108 → 5,258, rows 2,937 →
      3,614. `missing` is now ~53 per run rather than 600, so the outage rule is holding: a batch
      that fails no longer negative-caches the page.
- [ ] **The 8 editorial ADR links are unset.** `TSM`/`SAP`/`NVO`/`HSBC`/`RIO`/`BHP`/`SHEL` have no
      `security_id` because the fund-derived universe knows them only as OTC lines (`TSMWF`,
      `SAPGF`) and auto-matching on an alias cannot bridge that. Settable by hand in Studio — the
      table is seeded `on conflict do nothing`, so an edit survives a redeploy.
- [ ] **`instrument-prices` (curated) still downsamples into `market.prices`** while
      `security-prices` stores daily into `security_price`. Both are served through `price_series`,
      which prefers the security series, so this is duplication rather than a defect — but the
      curated resource could be retired for anything that has a `security_id`.
- [x] **Constituent % coverage re-measured 2026-08-12: 23% → 37%** (56 of the same 150 IT
      constituents now carry a 1y return, up from 34). The earlier figure WAS partly an artefact of
      asking under the OTC name, as suspected.
- [ ] **Price coverage 2026-08-13: 1,252,553 bars across ~4,600 securities** (was 331,441 across
      ~1,325). Backlog 6,228 and NOT draining on its own — it grew when migration 50 unlocked the
      4,801 equities whose `prices_missing_at` a corrected symbol had never cleared. Needs the
      paced drain to work through it.
- [x] **Those ETFs were added 2026-08-13** — 11 of them, taking tracked funds 63 → 74 and the
      universe 10,060 → 27,627 securities. The caveat in the original note turned out to be the
      right one and was accepted deliberately: the new holdings DO sit in the backlogs, which is
      why prices is 6,228 and fundamentals 4,973. Adding funds is cheap; draining them is not.

**RECURRING (2026-08-12) — a rule at one call site is not a rule**
- [ ] The same defect shape appeared FOUR times in one day, each time in code that had just been
      written or reviewed:
      1. `fetchWithIsolation` did not carry `security-performance`'s "a whole batch failing is an
         outage" rule, and negative-cached **1,369** good securities during a drain.
      2. `security-yahoo-symbols` shipped unreachable — a resource must be registered in the
         handler AND in the `EXTRA` allow-list.
      3. The currency lookup was learned from filings in `ingest.ts` and not in the fundamentals
         path, so an unseen code failed the whole resource on a foreign key.
      4. #87 applied isolation to `security-fundamentals`, then let the EMPTY-ANSWER branch
         negative-cache **600** securities on a batch that had failed — the same mistake as (1),
         shipped by the fix for it.
      Three now have guards (`logic-check.ts` for the outage rule, the registry check, the
      reachability test). What has no guard is the general shape: **a request that FAILED and a
      request that ANSWERED NOTHING are different facts**, and every branch acting on an empty
      result has to know which it is looking at.

**DONE (2026-08-13) — universe correctness: what was wrong and how ingestion now handles it**
- [x] **Egypt, Nigeria and Portugal reported +0.0% on EVERY period, dated today.** Their ETFs
      (EGPT/NGE/PGAL) are liquidated — last N-PORT 2022, 2023, 2024 — and the price provider serves a
      dead fund's final bars forever, so each period was measured between two identical closes.
      +0.0% reads as "the market was flat". Fixed GENERALLY in `returnsFor`, which refuses any series
      whose last bar is over 10 days old (not a list of dead tickers: **Colombia's GXG still trades**
      and its +42.5% is real, only its filings stopped). 212 stored flat rows cleared; the funds
      carry `retired_at`; EG/NG/PT lost their country pages, since `drillable` derives from
      `etf_symbol` and a page with no number is worse than none.
- [x] **N-PORT's `curCd` mislabelled currencies.** It is the currency the FUND valued the position
      in — often USD for a US-domiciled fund — not the security's quote currency. Measured: of 1,000
      securities with fundamentals, 14 disagreed and every one was `stored=USD` vs
      `provider=PEN/CLP/BRL/EUR`. The provider now wins.
- [x] **`security-industries` was discarding the currency** in the same `equity/profile` response it
      reads for market cap, leaving 1,675 securities with a cap and no currency. Now captured — no
      extra request, and the codes are learned before being referenced.
- [x] **Three live funds were never ingested** (Singapore, Qatar, Kuwait) — now in, with holdings.
- [x] **The universe reached only large-cap equities.** Eleven style/size/thematic/fixed-income funds
      added, each CHECKED against SEC's ticker file first. Four were rejected structurally: SLV is a
      commodity trust, USO and DBC are commodity pools filing 10-K, and MDY is a UNIT INVESTMENT
      TRUST — UITs file no N-PORT.
- [x] **The ISIN resolver could not see securities with NO symbol** — nothing had tried to fetch
      them, so no `*_missing_at` flag was set, so they never entered any backlog. 485 securities,
      including Exxon Mobil. Now first in the queue; already naming Honeywell and several Gulf banks.

- [x] **Every non-share holding was typed `other`** — 15,205 bonds, futures, repos and money-market
      positions sharing one type, so "E MINI RUSS 1000 VJUN26" (a futures contract) sat beside
      "Saudi Government International Bonds" as the same kind of thing. `ingest.ts` typed from
      N-PORT's `units` alone (`NS` → equity, everything else → other) and a comment asserted that
      reading `assetCat` "would be a fiction". It is not: `assetCat` is a REQUIRED N-PORT field with
      a closed vocabulary, was already captured on `fund_holding.asset_category_code`, and
      `market.security_type` already carried bond/cash/derivative. Both vocabularies existed; only
      the ingest was not using them. Fixed at ingest + backfilled (migration 49). Deployed
      2026-08-13: **`other` 15,205 → 0** (15,159 bond, 44 derivative, 2 cash), equity untouched.
      The backfill only widens from `other` and declines when two funds disagree — both guards
      mutation-tested, against production-shaped rows rather than an empty database (which is how
      migration 38 broke a deploy: its `update` matched nothing there, so its guards went
      unexercised).
- [x] **`market-verify` floored the TOTAL, which is no longer a proxy for the universe.** Bonds now
      outnumber equities (15,159 vs 12,348) while every backlog and serving view filters
      `security_type_code = 'equity'` — so a bug that retyped equities would empty the app and leave
      check 1 green. Added an explicit equity floor.
- [x] **FIFTH `*_missing_at` defect: a corrected symbol never cleared `prices_missing_at`.** The
      resolver clears negative caches because a flag recording "we asked and got nothing" is not
      evidence once the name we asked under was wrong — but it cleared a hand-written list of five
      columns, and `prices_missing_at` (migration 42) arrived later. Measured: **4,801 of 12,348
      equities** locked out of `pending_prices` after their symbol was fixed, with no error and
      `ok: true` throughout. Adding a sixth line would leave the seventh resource to fail
      identically, so the list moved into `market.clear_symbol_caches` next to the columns, and
      `market.symbol_cache_classification` states for all nine which a new symbol invalidates and
      why (figi/local_symbol are keyed on the ISIN, not the symbol; clearing them would re-ask a
      rate-limited provider for an answer we hold). `tests/negative-caches-are-classified.sql` now
      fails CI when a `%_missing_at` column is added that nobody classified.
- [x] **`market.one_shot` — data repairs in a migration set that re-runs in full.** Re-applying
      every migration on every deploy is what makes the schema self-healing, but re-applying a data
      REPAIR is different: clearing `prices_missing_at` each deploy would permanently defeat the
      negative cache, i.e. reintroduce the exact failure the flag prevents, as the fix for it.
      There was nowhere to say "run once"; now there is.

- [x] **Search returned eight symbol-less bond rows above every real bank.** The universe comes
      from fund holdings, so adding AGG/LQD/HYG/TIP/EMB made `market.security` majority BONDS
      (15,159 vs 12,348 equities) and the app's search had no type filter. Ordering is alphabetical
      (PostgREST cannot rank), so `AFRICAN DEVELOPMENT BANK` × 8 — no symbol, no price series, no
      page to open — crowded out the entire first page for "bank". Filtered to `equity`/`etf` at the
      query, not in `security_current`, which is the security record and is right as it stands.
      Only fixable once securities carried a real type.
- [x] **The drain became its own outage.** Running six resources back to back tripped
      `YFRateLimitError: Too Many Requests` within three cycles. `fetchWithIsolation` decided by
      TALLY — all-failed means the provider, otherwise the symbols — which is blind to a
      PROGRESSIVE throttle: yfinance refuses some symbols while answering others, so `rows.length
      > 0`, the rule never fires, and the refused ones get negative-cached as unanswerable. Exactly
      the mechanism that cost 1,369 ordinary tickers. Now classified from the wire text, which said
      so all along. The drain loop paces 45s/resource, 90s/cycle, and backs off 6 min on a throttle.
- [x] **A wrong theory, recorded because it was nearly shipped.** On the truncated message
      (`Error getting data for ITGR -> YFR…`, which reads as a symbol failure) I built a rule to
      blame the symbols whenever the provider had answered earlier in the run — theorising that a
      draining backlog concentrates unanswerable symbols into uniformly-bad batches. Disproved by
      measurement: once throttling stopped, `security-industries` reported `remaining: 0, note:
      every security has an industry`. The "stuck" batches had drained. It was also unsafe on its
      own terms, since a progressive rate limit makes "it answered earlier" no evidence it is up now.

- [x] **`security-profiles` could never finish, and it looked like a provider outage.** An empty
      answer shared a branch with a thrown failure, so a batch the provider ANSWERED nothing for
      was counted failed and skipped its negative-cache write — returning every run forever — and
      the "all batches failed" guard then failed the resource at exactly the point where only
      unanswerable securities remained. `pending_profile` froze at 2,437 while three sibling
      resources on the same endpoint reported ok. Fifth instance of throw-vs-empty; the first two
      were fixed and this call site was not, so it is now asserted against the source in
      `logic-check.ts` rather than left to review.

- [x] **~8,300 securities wrongly negative-cached in one afternoon, by my own drain.** Running six
      resources back to back tripped yfinance's rate limit, and a throttled yfinance answers
      **200-with-no-rows** rather than erroring — which every outage rule in the pipeline was blind
      to, because they are all THROW checks. Six marking sites then recorded "the provider has
      nothing for this security": industry 1,414 (INTC, PEP, XOM, TXN, EA, SCCO), statements 5,613
      (EQH, TOST, CRBG, ACM, RKT), performance 1,205 (EMR, TPL, REGN, UPS), fundamentals 122,
      prices 40. `pending_industry` went to 0 and read as *drained*. All six now gate on the
      endpoint having answered for someone in the run; the marks were cleared afterwards.
- [x] **The guard I wrote for it was decorative, and I nearly shipped it as proven.** It walked each
      branch to its closing brace looking for a gate — brace depth counts braces in comments and
      template literals, so it caught one of four deleted gates while printing "all six marking
      sites gated". The first mutation run also used `sed` with mis-escaped `&&` and changed
      nothing, so four passes meant four no-ops. Now a named list of the six exact gate expressions.

- [x] **"A few bond-fund holdings are typed equity" — MEASURED AND MOSTLY WRONG.** I recorded this
      as evidence that `security_type_code` was untrustworthy where a filing omits `assetCat`. It is
      not: only **372 of 39,886 holdings (0.9%)** lack a category, and the `units` fallback types
      those correctly — Airports of Thailand, Indorama Ventures, Banpu and Dubai Residential REIT
      are all genuinely equities. AGG's first 1,000 holdings are 728 DBT, 263 ABS-MBS, 9 ABS-O and
      **zero** typed equity. The `unclassified 100%` slice comes from a handful of equity-typed
      holdings somewhere in its 13,267, which is a bond fund holding a few equities — not a typing
      defect. Nothing renders a bond fund's donut anyway.

- [ ] **Statements coverage is ~12.5%, not the ~60% a row count suggests.**
      `security_statement_current` returns one row per (security, statement, period) — about twelve
      per security — so 12,928 rows is ~1,544 securities. Measured 2026-08-13 from the backlog
      arithmetic: 12,348 equities − 8,355 pending − 2,449 negative-cached. The resource fetches ONE
      security per call (the provider does not batch income/balance/cash), so this drains slowly;
      `security-refresh` covers anything a user opens on demand, which is what makes the depth
      tolerable rather than fixed.

- [ ] **muffin-ui's 3 Dependabot alerts are DELIBERATELY not fixed — investigated 2026-08-13.**
      Left open with a reason, because an unexplained alert invites someone to "fix" it with an
      override that breaks the build.
      - `image-size` (2 HIGH, DoS via malformed ICNS/JXL/HEIF) — **no patched version exists**
        (`first_patched_version: none`). It arrives via `expo → @expo/metro → metro`, i.e. the
        BUNDLER. Nothing to upgrade to, and nothing to do but wait for metro.
      - `uuid` (MEDIUM, missing buffer bounds check in v3/v5/v6 when `buf` is supplied) — installed
        at **7.0.3** via `expo-splash-screen → @expo/config-plugins → xcode@3.0.1`, and patched in
        **11.1.1**. Forcing four major versions into a package pinned to v7 is a real risk to
        `expo prebuild` in exchange for a DoS in a tool that only runs at build time.
      Both are BUILD-TIME dependencies — the bundler and the native-project generator. Neither ships
      in the web bundle or the app, and exploiting either needs malicious input into our own repo.
      Revisit when Expo bumps `metro` or `@expo/config-plugins`.

      **VERIFIED ON NATIVE 2026-09-06 (muffin-ui PR #125) — and the risk was not where this entry
      said it was.** The `uuid` v7 -> v11 jump was called "a real risk to `expo prebuild`"; it is
      fine. Driven for real: `expo prebuild` succeeds on both platforms, `Info.plist` lints clean
      with the right identifiers, and `project.pbxproj` parses through the `xcode` library with its
      target and build phases intact. `uuid@11` is also dual-published (its `exports` map carries a
      `require` condition), so the CJS consumer loads it without interop trouble.

      The override that IS hazardous is the one this entry does not mention. `decode-uri-component`
      is pinned to `^0.5.0` because that is the **only** version without the live *"DoS via
      exponential decoding"* advisory (vulnerable `<= 0.4.2`) — and 0.5.0 is **ESM-only** while its
      consumer `query-string` uses `require()`, so `node -e "require('query-string')"` throws
      `ERR_REQUIRE_ESM` today. Safe here only because Metro transpiles it, verified across every
      path this app uses: the web static render of **27 pre-rendered pages** (which runs app code in
      Node), the web bundle, and the iOS bundle. *(I twice concluded this override was unnecessary,
      reasoning from an older GHSA fixed in 0.2.2. Removing it took the tree from 5 advisories to 8.
      Read `npm audit`'s current `range`.)*

      **The real gap was that no PR check had ever exercised a native path at all.** `quality.yml`
      built and rendered only the WEB bundle; the sole native build is in `build.yml`, which runs on
      push-to-main and whose android job never gates the deploy. Closed in PR #125: `expo prebuild`
      for both platforms plus an iOS `expo export`, all on Linux (no Xcode, no Mac, no secret), with
      a separately mutation-proven assertion that the generated config is well-formed — because a
      prebuild that writes garbage still exits 0. That PR also pins `ios.bundleIdentifier`, which
      was unset and therefore INVENTED by whoever ran prebuild.

- [ ] **`pending_segments` is defined by SIX migrations (166, 172, ..., 189) and is therefore
      dropped and recreated six times on every deploy.** CLAUDE.md's own rule says "consolidating
      the definitions is the fix; adding a fifth definer is not" — 189 is the sixth, added
      deliberately with a byte-identical column list so the drop/recreate window is one that
      already existed. The harm is real and already observed: a resource querying inside that
      window fails with `relation "market.pending_*" does not exist`, which is what the
      resource-stalled alert caught on its first day. Consolidating means editing shipped
      migrations, which has a different blast radius and needs the four-pass test plus a check that
      no intermediate migration depends on an older column list. Do it as its own change; do not
      add a seventh definer.

**OPEN (2026-08-13) — known limits, not bugs**
- [ ] **`market_cap` is stored in the security's own currency**, so ordering by it mixes ¥, ₩ and $ —
      191 securities exceed "5T" purely for that reason. Correct per security, wrong for ranking.
      Needs FX rates, which no keyless provider here supplies.
- [ ] **Commodity and UIT funds cannot be ingested from N-PORT at all** (SLV, USO, DBC, MDY). A
      different filing type or provider would be required; not a backlog item.
- [x] **~1,900 securities cannot get fundamentals — DRAINED** (corrected 2026-08-14). The symbol
      backlog that caused it went 8,532 → 0, and with it this one. Measured today:
      **`pending_fundamentals` = 0, 11,395 of 12,348 equities have fundamentals (92%)**, and 492
      carry `fundamentals_missing_at` — negative-cached as genuinely unanswerable rather than
      stuck. The Bloomberg-spelling diagnosis was right and the ISIN resolver was the fix.

**DONE (2026-08-12) — the reference-model rebuild.** Alex asked what should be captured in the
universe rather than derived at runtime. Identifiers were already a real catalog (9,865 ISINs,
4,350 tickers, 1,495 CUSIPs; the LEI on `issuer`, because an LEI identifies the ISSUER); the
EXCHANGE layer was not. Six PRs, each verified live:

- [x] **`market.exchange` — one venue catalog** (deployment #77). The map (exchange code → country →
      provider suffix) existed in `exchanges.ts` AND in `exchange_cursor`'s seed, and had drifted to
      **54 rows against 38** — so `security-local-symbols` resolved symbols on sixteen venues
      (China, Canada, Australia, Brazil, UAE, Colombia) that `exchange-listings` never swept. The
      seed was extracted from the code programmatically, not retyped.
- [x] **`market.listing` — where a security trades** (#78). `exchange_listing` holds 59,324 venue
      rows and has no `security_id`; only 536 securities carry a FIGI, so 99% floated unattached.
      Built on the provider-symbol suffix instead (**8,522 reachable**), because the FIGI join would
      have made the table look built and stay empty. **9,575 linked.** The ISIN resolver now keeps
      every venue it sees rather than discarding all but one — that is the ADR data.
- [x] **The primary listing NAMES the security** (#79). The display symbol was
      `coalesce(ticker, provider_symbol)` — ticker first — and that ticker is OpenFIGI's *US* lookup,
      a thin OTC line for a foreign company. **365 of 900 sampled non-US securities (41%)** were
      labelled `SAABF`/`HXGBF` while priced off `SAAB-B.ST`/`HEXA-B.ST`. Prices were never wrong;
      the label was. `performance.scope_id` had to be re-keyed by hand — anything keyed on
      `security_id` needed nothing, which is why `security_price` is.
- [x] **`market.instruments` kept as a curated OVERLAY** (#80), not retired as originally planned.
      Measuring first showed 8 rows are editorial ADR picks (`TSM`, `SAP`, `RIO`) and 12 are not
      securities at all (`USD`, `US10Y`, `BTC`, `WTI`, `GLD`). `priced = false` is what makes cash
      and a bond yield render NO number. It now carries a nullable `security_id`, and
      `instrument_current` merges the two: curated wins for editorial fields, the security supplies
      provider-refreshed ones. **32 of 47 auto-linked**; AAPL and NESN now carry live market caps.
- [x] **`market.security_price` — prices for the whole universe** (#81, re-keyed in #82). Fetched
      INCREMENTALLY from the newest stored bar: **20 rows in ~1s** against 10,737 in 52s for a first
      pass. Stored daily in a 400-day window rather than downsampled, because downsampling and
      appending fight (a bar that was daily never becomes weekly as it ages) and the chart's longest
      range is 1Y. **0 → 194,347 bars.**
- [x] **Reachability guard** (#83). The migration tests apply DDL as a SUPERUSER, so they prove a
      table can be created and nothing about whether anyone can reach it. `security_price` shipped
      with no grant; the new test found two more the moment it was written, including `listing`,
      which the ISIN resolver writes on every run.

**DONE (2026-08-12) — ingestion throughput and health**
- [x] **Pages are now bounded by the DEADLINE, not by their size** (#84). Every resource was
      finishing inside its 55s budget, so at 4 runs/day prices needed **20 days** to drain and
      statements **32**. Measured, then raised: prices 120→400 (52s), statements 60→200 (54s),
      fundamentals/industries 300→600. Cron every 3 hours instead of 6.
- [x] **A durable resource-health check** (#86). Every other check asserts data SHAPE, which cannot
      see a resource failing on every run — the table just stops growing. Fires only after 12h
      without a success, so a provider blip does not cry wolf.
- [x] **Isolation applied to `security-fundamentals` and `security-profiles`** (#87). Fundamentals
      was 100% stuck: all 60 batches of a 600-row page 400'd on one bad symbol (`2689.HK`).

**IN PROGRESS (2026-08-12) — resolving symbols from ISINs via Yahoo search**
- [x] Alex chose the Yahoo ISIN route. `security-yahoo-symbols` resolves a security's provider
      symbol from `query2.finance.yahoo.com/v1/finance/search?q=<ISIN>` (public, keyless; we hold
      9,865 ISINs). The HOME MARKET is required — matched on the suffix table already verified
      against the provider — because Yahoo's ISIN index is inconsistent: Televisa's returns the
      local `TLEVISACPO.MX`, Walmex's returns ONLY a Frankfurt line. Taking the first hit would
      price a Mexican retailer off a thin German listing.
      A resolved symbol CLEARS `industry/profile/performance/fundamentals/statements_missing_at`,
      or the spelling would be fixed while the security stayed excluded from every backlog for 30
      days.
- [x] **First runs measured 2026-08-12: it works, and it vindicates using a SOURCE over rules.**
      81 symbols resolved across 4 paced runs of 40, `failed: 0` — no rate limiting at that pace.
      The translations are ones I could not have written from memory:

      | | |
      |---|---|
      | Saudi + Malaysia are NUMERIC | `ARAMCO.SR -> 2222.SR`, `SABIC.SR -> 2010.SR`, `MAY.KL -> 1155.KL`, `CIMB.KL -> 1023.KL` |
      | Ireland is an unrelated code | `AIBG.IR -> A5G.IR`, `KSP.IR -> KRX.IR`, `KYGA.IR -> KRZ.IR` |
      | Chile renames outright | `BSAN.SN -> BSANTANDER.SN`, `MALLPLAZ.SN -> MALLPLAZA.SN` |
      | Nordics hyphenate the class | `NOVOB.CO -> NOVO-B.CO`, `ERICB.ST -> ERIC-B.ST`, `MAERSKB.CO -> MAERSK-B.CO` |
      | Hong Kong pads to four | `388.HK -> 0388.HK`, `2.HK -> 0002.HK` |
      | Bloomberg forms | `BRK/B -> BRK-B`, `BP/.L -> BP.L`, `NG/.L -> NG.L` |

      **A rules-from-memory approach would have covered HK padding and the Nordic hyphen and
      silently missed Saudi, Malaysia, Ireland and Chile entirely** — the exact failure mode of the
      hand-written exchange table that dropped Taiwan.
      Resolution CLEARED the negative caches as designed: `industry_missing_at` is down to 76 and
      `pending_industry` went back UP (6,192 -> 6,244) as recovered securities re-entered the queue.
      That is the intended direction — a backlog growing because securities became answerable again.
- [ ] It shipped UNREACHABLE first (`unknown resource`), because a resource must be added to the
      `EXTRA` allow-list as well as the handler. Now guarded in `logic-check.ts`, which reads the
      cron workflow and the handler as text and asserts every resource the cron calls is accepted.

**RESOLVED (2026-08-12) — half the sector list was UNTAPPABLE**
- [x] The serving views took `symbol` from `kind_code = 'ticker'` only, so a security addressable
      only by a local provider symbol (`005930.KS`) had no symbol — and the list sets
      `disabled: !s.symbol`. Measured before: 3,821 of 7,940 constituent rows carried a symbol,
      against 8,521 securities holding a yfinance provider symbol.
      Fixed in muffin-deployment #73 (`coalesce(ticker, provider_symbol)`, the same precedence the
      ingest backlogs use) + muffin-ui #75. **Measured after: 7,934 of 7,940.**
      The UI half was NOT optional: `use-fundamentals` and `use-statements` filtered on
      `kind_code = 'ticker'` themselves, so shipping only the view change would have turned 3,400
      dead rows into 3,400 blank pages. `useInstrument` also falls back to `security_current`,
      which is what stops those pages rendering a bare ticker over blank space.

**RESOLVED (2026-08-12) — the extreme returns: 6 fabricated, 34 real**
- [x] Settled by re-fetching the daily series for all 40 securities with a 1y return >= +300% and
      taking each one's largest single-day ratio. The populations separate with NOTHING in between:
      discontinuous — AMRM.TA 96.6x, ISHO.TA 101.0x, ARZTF 30.3x, PBMRF 28.7x, YZOFF 25.5x,
      KLTHF 6.0x; real — ASAAF 2.04x, KXHCF 1.45x, 009150.KS 1.30x, SNDK 1.28x, MU 1.19x.
      AMRM.TA and ISHO.TA jump ~100x on **the same day** (2026-05-18) and are both quoted in `ILA`:
      Yahoo switched Tel Aviv quotes from shekels to agorot. The USD names are OTC lines carrying an
      unadjusted ratio change; a reverse split looks identical and is equally not comparable.
      Fixed in #70: `returnsFor` omits any period whose anchor predates the most recent >5x move —
      per PERIOD, so after a break the short windows survive. Migration 33 clears the six.
      **The 34 real ones are deliberately untouched.** SNDK really is up ~2,700%; capping it would
      replace a right number with a different wrong one. This is why the guard in `market-verify.yml`
      is a TRIPWIRE on the count (25) rather than an assertion that no number may be large.

**OPEN (2026-08-11) — symbols are BLOOMBERG-format where the provider wants its own**
- [ ] `security_identifier.kind_code = 'ticker'` is written from OpenFIGI, whose `ticker` is the
      Bloomberg spelling. Measured in a 1,000-symbol sample of `pending_industry`: 10 carry `*`
      (`WALMEX*.MX`, `AC*.MX`, `PINFRA*.MX`), 8 carry `/` (`BRK/B`, and the UK convention `BP/.L`
      `RR/.L` `AV/.L` `NG/.L`), 1 carries `&` (`PE&OLES*.MX`).
      muffin-deployment #69 makes the URL well-formed (they were corrupting whole batches), but an
      ENCODED wrong symbol is still a wrong symbol — yfinance will answer for none of these.
      **Do not author the translation table from memory.** A SOURCE EXISTS, and probing it
      2026-08-12 already caught a rule I would have got wrong:

      `GET https://query2.finance.yahoo.com/v1/finance/search?q=<ISIN>` — public, keyless, and it
      accepts an ISIN, which `market.security_identifier` already holds for 9,865 securities.

      | ISIN | Yahoo returns | the rule I would have written |
      |---|---|---|
      | `US0846707026` (Berkshire B) | `BRK-B` | `BRK-B` ✓ |
      | `GB00B63H8491` (Rolls-Royce) | `RR.L` | `RR.L` ✓ |
      | `MXP810081010` (Walmex) | **`4GNB.F`** — Frankfurt, and the ONLY hit | ~~`WALMEX.MX`~~ ✗ |
      | `MXP4987V1378` (Televisa) | `TLEVISACPO.MX` — local, correct | — |

      So the endpoint works but its ISIN index is INCONSISTENT: sometimes the local line, sometimes
      only a foreign cross-listing. **Taking the first hit would price a Mexican retailer off a thin
      German listing** — precisely what `exchanges.ts` says not to do ("picking arbitrarily would
      price a Korean bank off its Frankfurt line"). Any implementation must require the hit's
      `exchange` to match the security's country and negative-cache the rest, rather than accept
      whatever comes back. Searching the malformed symbol itself is useless and actively
      misleading: `q=BRK/B` returns four unrelated leveraged ETFs.

      **Design decision for Alex before building:** this would be a NEW direct dependency on Yahoo,
      alongside (not through) OpenBB. Alternatives: probe `openbb equity/profile` with candidate
      spellings and keep what answers (no new dependency, but it is a guess-and-check over rules I
      invented), or leave these ~2% unresolved.
      Cheap to bound either way — roughly 2% of symbols, and they negative-cache themselves via
      `industry_missing_at` meanwhile, so nothing is stuck.

**OPEN (2026-08-11) — 19 instrument returns at ≥ +1000%, undiagnosed**
- [ ] The extremes are two Tel Aviv listings at +9453.7% (`AMRM.TA`) and +8946.9% (`ISHO.TA`),
      then `ARZTF` +2928%, `SNDK` +2692%, `ODINE.IS` +2299%. 31 rows are ≥ +500%.
      **Not claimed to be wrong.** A micro-cap really can do this, and a denomination change or an
      unadjusted split would look identical from the outside — TASE quotes in agorot (1/100 ILS),
      which is exactly the kind of unit change that produces a fake 100x. Distinguishing them needs
      the actual series, which means reaching `openbb-api` on the private overlay.
      Note the asymmetry with the -100% cluster, which WAS provably wrong: every period agreed,
      including `1d`, and no market moves identically over one day and one year. These do not have
      that signature, so they get investigated rather than deleted.

**RESOLVED (2026-08-12) — `security-industries` 502s were a DUPLICATE CONFLICT KEY**
- [x] Root-caused from the edge-runtime logs on the node, not by bisecting:
      `[Error] market-refresh(security-industries) failed: security_taxonomy upsert failed:
      ON CONFLICT DO UPDATE command cannot affect row a second time`.
      Postgres refuses an upsert whose statement carries the same conflict key twice (SQLSTATE
      21000) and fails the WHOLE statement. `pending_industry` yields one row per (security,
      level-1 sector), so a security classified into two sectors arrived twice and produced two
      identical `security_taxonomy` writes.
      **That is why it looked like a page-size problem** — the duplicated securities only fall
      inside the larger slices, so `limit` 10 and 20 returned 200 while 40/100/300 returned a bare
      502. Both of my candidate theories (the market-cap write loop, slow foreign lookups) were
      wrong, and neither would ever have been disproved by more black-box bisecting. **Read the
      worker logs first when a bare 502 is reproducible.**
      Third occurrence of this shape: `ingest.ts` already dedupes fund holdings (one position,
      several lots) and the sector views had to `distinct on`. Fixed in muffin-deployment #70 with a
      shared `dedupeBy` at every `DO UPDATE` upsert fed by a provider, a backlog or a filing, plus a
      dedupe at the source. `ignoreDuplicates` (DO NOTHING) has no such restriction.

**OPEN (2026-08-11) — half the sector list is UNTAPPABLE, because the view only knows `ticker`**
- [ ] `sector_constituents.symbol` comes from a lateral over `security_identifier` with
      `kind_code = 'ticker'` only, so a security whose only address is a local provider symbol
      (`005930.KS`) has no symbol in the view — and `sector/[sectorId].tsx` sets
      `disabled: !s.symbol`, so the row cannot be opened at all.
      Measured 2026-08-11: **3,821 of 7,940** constituent rows carry a symbol, while **8,521**
      securities have a yfinance provider symbol; of a 900-row sample of those, **40% have no
      `ticker` identifier**. So roughly 3,400 securities are addressable by the price provider,
      have returns, and are unreachable in the UI.
      Fix is two halves, and the second is the one that is easy to forget:
        1. The serving views expose `coalesce(ticker, provider_symbol)` — which is exactly what
           `pending_industry` already does (`coalesce(ps.symbol, t.value)`).
        2. `use-fundamentals.ts` / `use-statements.ts` / `use-instrument.ts` resolve a symbol via
           the ticker identifier **or** the provider symbol. Today they filter
           `security_identifier.kind_code = 'ticker'` alone, so a page opened on `005930.KS` would
           render empty — the server already has this fallback in `security-refresh`
           (`index.ts`, "Fall back to the PROVIDER symbol").
      Shipping (1) without (2) turns 3,400 dead rows into 3,400 blank pages.

**RESOLVED (2026-08-11) — a backlog that could never be satisfied, freezing market cap at 386**
- [x] `pending_industry` asked "has a level-1 sector, has no level-2 industry" and wrote the second
      half as a left join plus `where ind_n.node_id is null`. The first join was UNRESTRICTED, so it
      matched every taxonomy row a security had — including the level-1 sector rows the view itself
      required — and each of those joins the level-2-restricted node table as NULL and survives the
      filter. **A `where` filters ROWS, not securities**, so one qualifying row cannot suppress
      another: every security with a sector stayed queued forever, classified or not.
      Measured: AMZN was written `consumer-discretionary--internet-retail` at 21:41:39 and was still
      returned by the backlog in the same minute; the count was 7,911 before a run and 7,911 after
      one reporting `classified: 282, capped: 282`; **345** securities had an industry against 8,412
      with a sector. The resource takes the top 300 by fund weight per run, so it re-fetched the
      SAME 300 names on every run since migration 23 and never reached row 301 — and
      `security.market_cap` was stuck at **386 of 10,060** because the cap rides along on that same
      `equity/profile` response.
      **Nothing errored.** It reported success and progress on every run, and the counts were
      plausible and simply never moved — invisible to every floor-style check.
      Fixed by muffin-deployment #67 (migration 31, a real `not exists` per security). Every other
      backlog view null-checks the FIRST left-joined table, which is why they drain; the signature
      to recognise is a predicate on a SECOND table reached through an unrestricted first join.
      Guarded twice, each verified to FAIL with the bug reintroduced:
      `stack/supabase/tests/backlogs-are-satisfiable.sql` (offline, empty DB, run by quality.yml)
      and `market-verify.yml` check 7b (production data, service-role key since the `pending_*`
      views are not granted to anon).
- [ ] **Total return / dividends** — everything is price return, which understates high-yield markets.
- [ ] **Corporate actions — splits are DETECTED but stored prices are never ADJUSTED.** Written
      down properly 2026-08-14; it had only ever been implied by the guards that work around it.
      `firstComparableIndex` refuses to report a return whose anchor predates a >5x single-bar
      move, per period, so a split cannot fabricate a +900% — that part works and is measured
      (largest legitimate one-day move 2.04x, smallest illegitimate 6.0x, nothing between).
      What does NOT happen is any correction: the stored closes stay unadjusted, so the pre-split
      history is silently **excluded rather than fixed**, and a chart drawn across the break shows
      a cliff. Consequences worth stating so nobody rediscovers them:
      - the 3Y/5Y numbers for a security that split inside the window are simply absent, not wrong
      - `market.security_price` is a ~400-day window, so a split ages out of it in about 13 months
        and the problem quietly disappears rather than being resolved
      - the same guard fires on **redenominations** (Tel Aviv moving quotes from shekels to
        agorot, 2026-05-18) which are not corporate actions at all and would need different handling
      The fix needs a split/dividend feed — `equity/fundamental/splits` or similar — and a
      back-adjustment pass over `security_price`.
      **THE FEED NOW EXISTS** (2026-08-15, deployment#139): `market.security_corporate_action`
      records splits and dividends from Tiingo for the ~6,645 US-tickered securities, verified
      against known history (NVDA 4-for-1 and 10-for-1, TSLA 3-for-1, GOOGL 20-for-1, WMT 3-for-1).
      Local foreign listings stay uncovered (Tiingo 404s them), so a Japanese split is invisible.

      ⚠️ **THE BACK-ADJUSTMENT HALF IS A NON-TASK, AND BUILDING IT AS WRITTEN WOULD HAVE CORRUPTED
      THE DATA. Corrected 2026-08-17.** Everything above assumed stored closes are unadjusted.
      **They are not — the provider already adjusts them.** OpenBB's yfinance provider takes
      `adjustment {splits_and_dividends | unadjusted | splits_only}` and **defaults to
      `splits_only`**, which is what `security-prices` has always been getting.

      Verified against production rather than taken from the docs: **NFLX split 10-for-1 on
      2025-11-17**, inside the ~400-day window, and its stored series is **completely smooth
      across the ex-date** — ~$110 on both sides, where an unadjusted series would show a 10x
      cliff. A discontinuity is *necessary* for unadjusted data, so its absence settles it without
      needing an external price to compare against.

      **A back-adjustment pass would therefore have divided already-adjusted closes a second
      time**, turning NFLX's pre-split history into ~$11 and manufacturing exactly the fake
      +900% the `firstComparableIndex` guard exists to prevent. The task read as obviously correct
      and was the opposite.

      What `firstComparableIndex` actually protects against is NOT splits, which is why it still
      earns its place: **redenominations** (Tel Aviv moving quotes from shekels to agorot on
      2026-05-18 — AMRM.TA and ISHO.TA both jump ~100x) and **OTC ratio changes**. No splits feed
      fixes either; they are not corporate actions.

      This is consistent with the earlier measurement that "the largest legitimate one-day move was
      2.04x and the smallest illegitimate 6.0x, with nothing between" — if splits were unadjusted
      the gap would have been full of them.
- [ ] **Total return IS still real work, and there are two routes.** The `splits_only` default means
      dividends are NOT reflected, so every number remains a PRICE return, as documented.
      - **Route A — a second series.** Re-fetch with `adjustment=splits_and_dividends` and diff.
        Simplest maths, provider's own adjustment, covers everything yfinance covers including
        local foreign listings. Cost: **doubles requests per security**, against the hard rule that
        the binding constraint here is requests per unit TIME.
      - **Route B — `include_actions`.** yfinance's `equity/price/historical` accepts it and returns
        `dividends` and `stock_splits` **as columns on the price response we already fetch** — one
        call, no second series, no Tiingo dependency, and it works for non-US listings that Tiingo
        404s. **Untested here**; if it holds it is strictly better than the Tiingo path for this
        purpose. That would be the FIFTH time the answer was already inside a response we fetch
        (market cap twice, operating country, currency).
      Measure Route B before building either.
- [ ] **Symbol changes** — the identifier model tolerates a rename, nothing detects one.
- [ ] **Index membership** (S&P 500 etc.) — FMP premium; partially substitutable by fund holdings.
- [ ] **The reporting currency of a STATEMENT is unknown for 376 securities** (audit 2026-08-15).
      `security_statement.currency` is null on all 83,211 rows; the view falls back to
      `security.currency_code`, which is the QUOTE currency. That is right for a local listing and
      wrong for an ADR: Alibaba's CNY 1,023,670,000,000 revenue read **$1.02 TRILLION**, larger
      than Walmart. 565 non-US companies are quoted in USD, 376 of them with statements.
      deployment#135 + muffin-ui#85 WITHHOLD the label rather than invent one, which is correct but
      is not the same as knowing. To actually fix it, one of:
      - `quoteSummary.financialCurrency` — the real answer; needs a crumb/cookie, currently
        `Unauthorized: Invalid Crumb`
      - an openbb release that surfaces a currency on `equity/fundamental/income|balance|cash`
      **Already ruled out, do not retry:** `equity/fundamental/metrics.currency` and Yahoo chart
      meta are both the QUOTE currency; a country→currency guess is wrong (VALE and NU are
      Brazilian and genuinely report in USD); and deriving it from `enterprise_to_revenue` FAILS —
      Yahoo computes that ratio inside the reporting currency, so BABA reads 1.00 while VALE (0.18)
      and Samsung (0.69) false-positive.
- [x] ~~**NESN.SW and SAP.DE drift ~1% from Yahoo's closes**~~ **RESOLVED 2026-08-15, and it is not
      a defect.** The dividend-adjustment hypothesis was wrong — raw and `adjclose` give an
      identical difference. Measuring the drift PER DATE showed the shape: **every settled bar
      matches to 0.000%**, and only the single most recent bar differs (2026-08-13 for both). That
      is a provisional last close, not bad data — European markets settle at 17:30 CET and our
      fetch caught a different moment than Yahoo's final print. Recorded because "1% off from
      Yahoo" reads as a data-quality problem and is instead the ordinary cost of a daily pipeline:
      the latest bar can move after we read it. **Compare a whole series before believing a
      single aggregate difference** — `max diff` over 25 days hid the fact that 24 of them were
      exact.

**RESOLVED (2026-08-11) — statements rendered in the WRONG CURRENCY on non-US stocks**
- [x] The income-statement card prefixed every figure with `$` (`formatCap` hardcoded it) and the
      currency header was EMPTY, because `security_statement.currency` is null for every row — the
      income/balance/cash responses carry no currency field at all, so `reported_currency` was a
      wrong guess when migration 29 was written.
      Alibaba's FY2026 revenue is **CNY 1,023,670,000,000** and rendered as **"$1.02T"**, which
      would make it the largest company on earth by revenue (it is ~$141B). Samsung's is
      97,146,675,000,000 KRW → "$97.15T".
      Fixed in muffin-ui #73: `features/markets/money.ts` takes a currency, and the hooks carry
      `security.currency_code` (N-PORT `curCd` first, the yfinance metrics response second) read
      SECOND so a provider that starts sending a real per-statement currency wins. Coverage
      measured: **3,221 of 3,233** statement rows resolve a currency, 1,077 of 1,081 income rows.
      Three things that had to be measured, not assumed:
        * `$` is ambiguous even when right — USD/CAD/AUD/HKD/SGD/MXN/CLP all print as `$` and all
          are held by tracked funds. Of a 1,000-security sample with a currency, 663 are USD and
          337 are not.
        * **The locale must be pinned.** The formatter appends the scale suffix itself, and `de-DE`
          puts the symbol last — `215,94 $` — so the append yields `215,94 $B`; `fr-FR` yields
          `215,94 $USB`. Only `en-US`/`ja-JP` happen to compose. My machine's default is `en-US`.
        * An unknown code makes `Intl` THROW, and a throw during render takes a native build down.
      With no currency the figure is left unlabelled — defaulting to dollars is how this started.

**RESOLVED (2026-08-11) — the empty-batch regression**
- [x] `security-fundamentals` and `security-industries` failed every run once the answerable
      securities were done. Cause: an EMPTY provider answer was counted as a failure, so those
      securities were never negative-cached, returned in the next run, and the guard
      (`throw if batchesFailed > 0 && written === 0`) then failed the whole resource. The backlog
      had become entirely the rows it refused to record — which is why it looked like the provider
      breaking at exactly the moment the good work finished.
      The provider was healthy throughout: `metrics` 200 in 0.09s from inside the overlay, with
      real data for the exact queued symbols.
      Fixed: empty marks `*_missing_at` and moves on; neither resource throws when a run writes
      nothing; both now report `lastError`. Verified — 241 and 276 written, zero failures.
      **It took five attempts** (rate limiting, a crash at entry, "no data in the tail", a
      malformed URL, then this) because `catch (_e) { batchesFailed++ }` gave one message to a
      timeout, a refused connection, a bad URL and an empty answer alike. Every wrong theory was
      consistent with what the code was willing to say.

**Found by using the deployed app (2026-08-10) — re-verified 2026-08-12**
- [x] **A country page showed GLOBAL sector performance, unlabelled.** Fixed: the page reads
      `market.country_sector_performance` (a weighted mean of the country's own constituents) and
      names the fund it came from. Where a country has no coverage it still falls back to the US
      panel, but titled **"US sector performance"** — the original complaint was that it was
      unlabelled, not that it existed.
- [x] **A sector inside a non-US country was always empty.** Fixed by per-security provider
      classification. Verified live 2026-08-12: `/sector/information-technology?countryId=south-korea`
      renders Korean constituents with `.KS` symbols and real sub-sector chips (Consumer
      Electronics, Semiconductor Equipment & Materials).
- [ ] **Most constituents still show no % change — 34 of 150 sampled IT constituents (23%).**
      The incremental resource this asked for EXISTS (`security-performance`, wall-clock bounded,
      writing 20,399 rows), so this is no longer "only the 35 curated". What limits it now is
      SYMBOL CORRECTNESS: 3,037 securities carry `performance_missing_at` because yfinance had no
      series for the name we sent, and many of those names were the Bloomberg spelling.
      **This should improve on its own** — `security-yahoo-symbols` clears `performance_missing_at`
      when it resolves a better symbol, so those securities are re-fetched under the right name.
      Worth re-measuring once the resolver has worked through its 3,579 backlog. No key mismatch:
      `security_symbol` uses `coalesce(ticker, provider_symbol)`, the same key
      `pending_performance` writes `performance.scope_id` under (checked, because the serving view
      changed on 2026-08-12 and this was the obvious way to break it).
- [x] **"Also in this group" listed countries with no page.** Largely fixed — 46 countries are
      drillable, up from 19. Measured against MSCI's tier lens 2026-08-12:
      **developed 22 members / 0 without a page; emerging 24 / 4** (CZ, HU, QA, KW — was 14).
      **Qatar and Kuwait added 2026-08-12** (muffin-deployment #76: QAT and KWT exist, confirmed
      against the provider), leaving emerging at 2. **Czechia and Hungary stay** — no liquid
      single-country ETF exists, so there is no price series to derive, and a regional proxy would
      put a number under a country's name that is not that country's.
      **Frontier is 21 / 19 and stays that way**: single-country ETFs mostly do not exist for those
      markets, so there is nothing to derive a page from. That is a structural limit, not a backlog.

**Asked for 2026-08-10 — all but one now built**
- [x] **A "refresh" button on every data page.** Shipped on markets, country, sector and stock
      (`refresh-button.tsx` + `PAGE_RESOURCES`), each with an `i` affordance naming the data and
      the provider per resource.
- [x] **Restrict refresh to ADMIN users.** `market-refresh` checks `app_metadata.role` on the
      verified token (never `user_metadata`, which a user can write themselves), and the button
      renders nothing for a non-admin. The client boolean decides what is OFFERED; the server check
      is the permission.
- [x] **Infinite scroll on the sector constituents list.** `onEndReached` drives it; the "Load
      more" button stays as the fallback for platforms where the scroll event does not fire.
- [ ] **Market data TTLs (revisit at launch).** Current values are deliberately LONG because
      nobody is watching yet and every refresh spends free-tier quota. Intended production values:
      sector/country/group performance 30-60 min, instrument performance 60 min, prices 24 h,
      profile 24 h, holdings 7 days, tickers 10 min.

**Known limits worth not rediscovering**
- **Fund weights do NOT sum to 100.** EWT's own filing sums to 110.38. `fund_sector_weight` /
  `fund_country_weight` renormalise; anything else drawing a donut must too.
- **N-PORT lags ~60 days.** Membership can be up to ~4 months old — fine for reference data, but
  the UI must show `as_of` and never imply live weights.

## OpenBB — upstream contributions (recorded 2026-08-23)

Every item is why a `market-refresh` module bypasses OpenBB, and each is already backed by a
measurement in that module's header — filable as issues with evidence, not guesses. The first two
are bugs and are the natural first contributions.

- [ ] **BUG — `etf/nport_disclosure?provider=sec` 500s on every equity fund.** Pydantic
      ValidationError on `other_id / counterparty / expiry_date … input_value=nan`, fields that only
      apply to derivative rows. Reproduced on openbb 4.7.2 / openbb-sec 1.6.7. (`edgar.ts` header)
- [ ] **BUG — Alpha Vantage quota exhaustion is silently destroyed.** AV answers an exhausted free
      quota with `200` plus an `Information` field; OpenBB collapses that into an empty `204`,
      byte-identical to "this symbol has no data". Callers cannot tell a rate limit from absence —
      the exact failure class that has repeatedly negative-cached real securities here. (`fx.ts`)
- [ ] **FEATURE — `etf/holdings` has no `sec` provider**, so N-PORT holdings are unreachable through
      OpenBB at all. (`edgar.ts`)
- [ ] **FEATURE — SEC statements are annual-only.** `period=quarter` returns 422, while SEC's own
      `companyfacts` carries ~17 years of quarterly data plus IFRS taxonomies for foreign private
      issuers and the reporting currency as the unit key. OpenBB also costs 3 calls x ~1.9s per
      security against SEC's 0.17s. (`xbrl.ts`)
- [ ] **FEATURE — no ISIN resolution anywhere.** `equity/search` returns zero hits for an ISIN and
      `equity/profile` returns no ISIN, so it cannot be joined from either side. An OpenFIGI
      provider would close this. (`figi.ts`)
- [ ] **PERFORMANCE — `openbb-api` serialises concurrent requests.** Three parallel calls for one
      security took 5.53s against 5.58s serial. (`xbrl.ts`)
- [ ] **FEATURE — `openbb-mcp` does not expose FastMCP's `json_response`.** Streamable HTTP defaults
      to SSE and a client asking for `Accept: application/json` alone gets **406**, so the endpoint
      is uncacheable by ordinary HTTP infrastructure and the client cannot opt in. muffin works
      around it with `FASTMCP_JSON_RESPONSE=true`; a `--json-response` passthrough flag would be a
      one-line change upstream. (measured 2026-08-23)

## HTTP cache — deferred scope (recorded 2026-08-23)

Shipped: an OpenResty read-through cache (`http-cache`) in front of every external provider, plus
the openbb REST and MCP hops. Deferred, with reasons:

- [ ] **Provider-layer caching below openbb (openbb -> yfinance/fmp/finviz).** Needs MITM, because
      OpenBB's provider URLs are hardcoded inside the Python packages. NOT required — the MCP hop
      is cached instead, which covers the agent. If it is ever revisited, two things gate it: does
      MITM break yfinance (curl_cffi impersonates a Chrome TLS fingerprint *on purpose*, and a MITM
      re-originates TLS with its own ClientHello), and does any provider pin certificates.
- [ ] **Retire `ToolResultCacheMiddleware`.** The `/mcp/` location replaces it with the same
      semantic key (tool name + sorted arguments), one layer lower and shared across processes.
      Sequence: verify hit rate in production FIRST, then delete — reversing that leaves the agent
      uncached in between.
- [ ] **Point-in-time / as-of replay — future work, deliberately not built.** An nginx
      `proxy_cache` keeps exactly ONE entry per key and overwrites on refresh, so it can never serve
      an as-of query; that needs a different store alongside (pywb, or a small mitmproxy addon).
      Also needs a miss policy, enforced end-date bounding on tool schemas, and an as-of lens over
      `market.*`. **Open decision: add `observed_at` to `market.security_metric` now, or accept that
      every restatement until then is lost permanently.** It is cheap today and irrecoverable
      retroactively. Note `security_statement` has `as_of` (which IS its transaction time), not
      `fetched_at`, and `security_metric.fetched_at` exists but the upsert at `index.ts:1484` never
      sets it.
- [ ] **TTL by request SHAPE, not just endpoint.** A statements call naming explicit past
      `start_date`/`end_date` is immutable and could take an unlimited TTL; the same endpoint
      without them cannot. An nginx `map` on `$arg_end_date` selecting a `$cache_ttl` does it — and
      it is the same discriminator a future as-of gate needs to prove a request cannot leak the
      future. Highest-leverage next item.
- [ ] **LLM, Langfuse and Firecrawl egress uncached.** LLM calls should stay live during a backtest
      (they are the thing under test); Firecrawl has no fixed host list, so a per-provider
      `location` cannot express it.
- [ ] **The cache is not an archive.** Pairs are retrievable only by re-issuing the request, not
      enumerable for offline analysis. If that is ever wanted, it is the mitmproxy-addon path.

## Observability — deferred scope (recorded 2026-08-27)

Grafana + Prometheus + cAdvisor + node-exporter + postgres-exporter + Portainer shipped, along
with `market.refresh_run` / `backlog_sample` / `universe_sample` and http-cache's `/metrics`.
See `muffin-deployment/README.md` § Observability. What was deliberately NOT done:

- [x] ~~**CONTAINERD'S ROOT IS STILL ON `/`, AND THAT IS THE REAL DISK RISK.**~~ **SUPERSEDED
  2026-09-25: the user chose to grow the boot volume (46.6 -> 95 GB, muffin-deployment#389) rather
  than move containerd's root.** `/` went from 89% to 37% (58 GB free), grown online with no reboot.
  Moving the root stays available if `/` climbs again; the 80% alert is the trigger. Measured on the node
  2026-08-27: `/` is at **70% (31 G of 45 G)** while `/mnt/data` sits at **9% of 98 G**. Docker
  reports `DockerRootDir=/mnt/data/docker`, but it also reports
  `driver-type: io.containerd.snapshotter.v1` — with the **containerd image store, images live
  under CONTAINERD's root, not Docker's `data-root`** — and `/etc/containerd/config.toml` has no
  `root` override, so it defaults to `/var/lib/containerd` (**20 G**). A further **7.6 G** of stale
  `/var/lib/docker` sits beside it. Every overlay `lowerdir` on the node points into
  `/var/lib/containerd/io.containerd.snapshotter.v1.overlayfs/snapshots/`.
  So `/` grows with every image pull across 32 services and `daemon.json` does not control it.
  Neither `migrate-docker-root` nor `reclaim-old-docker-root` in `maintenance.yml` addresses this.
  **Cheap relief:** `docker image prune -a` plus reclaiming the stale `/var/lib/docker`.
  **The fix:** stop docker + containerd, set `root = "/mnt/data/containerd"` in
  `/etc/containerd/config.toml`, migrate the directory, restart. Riskier than it looks — it moves
  every image layer on a live node — so it wants its own change and its own rollback plan.
  The `muffin-disk-filling` alert now fires at 80% so this cannot arrive as a surprise.

- [x] ~~**`/` IS AT 76% AND CLIMBING WITH EVERY DEPLOY — this is now the most pressing item here.**~~
  **Resolved 2026-09-25 by growing the boot volume to 95 GB (see the item above): `/` at 37%.**
  70% on the morning of 2026-08-27, 76% by the evening after eight deploys, while `/mnt/data` sits
  at 9% of 98 GB. Every image pull lands in `/var/lib/containerd` on the ROOT filesystem, because
  Docker uses the containerd image store and `daemon.json`'s `data-root` does not control it. The
  `muffin-disk-filling` alert fires at 80%, so this will announce itself shortly. Fix in the entry
  below; it wants its own change and its own rollback plan.

- [ ] **99 STALE MIGRATION FILES ON THE NODE.** `/home/ubuntu/supabase/migrations/` holds **227**
  files: 128 zero-padded (what the repo has) and 99 unpadded survivors from before the padding
  rename. `ansible copy` never deletes what vanished from source. They are NOT applied — the
  Ansible loop globs the LOCAL repo and only passes basenames through — so this is clutter rather
  than a defect. But anything that ever globbed the NODE's directory instead would apply 99
  migrations a second time under their old names. Either `synchronize` with `delete: yes`, or a
  task that removes `*.sql` not present in the local set.

- [ ] **PostHog Cloud for muffin-ui product analytics.** Self-hosting is disqualified on this node
  (hobby needs 8 GB: ClickHouse + Kafka + Redis + Postgres + MinIO) and it answers none of the
  backend questions, so it was cut from the observability work rather than deferred within it.
  As a separate decision it is still worth having — which screens people use, where they drop out.
  Cloud free tier is 1M events/month.

- [ ] **openbb-api's own egress is unmeasured.** `http-cache` sees the seven direct provider
  origins plus the two internal hops, but yfinance / finviz / FMP calls made INSIDE openbb-api go
  straight out. That is the provider whose rate limit matters most, and today the only signal is
  `refresh_run.error`. Options: an egress proxy in front of openbb-api (`HTTP_PROXY` in its
  environment, pointed at http-cache with a CONNECT handler), or openbb's own instrumentation if
  it has any. Neither investigated.

- [ ] **Per-request tracing across the request path.** Traefik → UI → langgraph-api → MCP → provider
  currently has no correlating id, so a slow page cannot be attributed to a hop. Traefik can inject
  one; nothing downstream propagates it. Langfuse already traces the agent's own internals, so this
  is only about the hops OUTSIDE the agent.

- [ ] **Move the warm-up cron on-node with `pg_cron`.** `supabase/postgres:17.6.1.136` ships
  `pg_cron` and `pg_net` in `shared_preload_libraries`, so the 8-times-daily sweep could run
  without GitHub Actions — which would also make it work when Actions is down or the repo is
  archived. Not done because GitHub Actions is the established pattern here (warm-up, verify,
  maintenance all use it) and it is visible and cancellable; `pg_cron` failures would need their
  own monitoring, which is a small circularity.

- [ ] **`refresh_run.report` is jsonb with no schema.** Field names differ per resource
  (`written`/`covered`/`classified`/`emptySeries`/`unanswered`), which is honest — they measure
  different things — but it means a cross-resource panel can only use the three promoted columns.
  A `metric`-table-style catalogue (as `market.metric` does for provider field names) would let a
  dashboard chart `classified` for the resources that have it. Only worth doing if a panel actually
  wants it.

## Business lines and the coverage model (recorded 2026-09-01)

The segment pipeline is live — **20,148 facts**, business lines, geography, cross-tab cells and
segment assets, all parsed from filings' own XBRL instances. Phase 1 (deployment#282) fixed the
coverage model that measures it. What follows is planned but not built; each phase gets its own
planning session, and every number here was measured so a later session starts from evidence
rather than memory.

### Phase 2 — show it — DONE 2026-09-02, except the admin panel

Shipped on `segments-on-the-stock-page` (muffin-ui + muffin-deployment):

- [x] **Business lines on the stock page**, as an income-statement Sankey plus paired donuts.
      Degrades on purpose: 8,949 equities have the statement half and 66 the streams, so the
      waterfall draws for nearly everyone. Verified in a browser against production — Amazon's
      streams reconcile to revenue exactly, and the Segments tab shows AWS at a 35.4% margin
      against North America's 7.0%.
- [x] **Revenue by market** — the Geography tab of the same control, with both caveats rendered
      (filers name only material countries; `NonUsMember` is the residual, labelled as such).
- [x] **Cross-tab drill-down** — nested members expand under their parent, each labelled
      "% of &lt;parent&gt;" because those sum to the parent and never to the company.
- [x] **Multi-industry** — "How it's classified", every source with its weight. The interesting
      rows are the derived ones: Amazon is consumer discretionary by revenue (61.6%) and
      information technology by PROFIT (57.0%).
- [x] **`check_anon_read_latency.py` gained the three new reads in the same change** — 56–61 ms
      against a 2,000 ms budget.
- [x] **Prerequisite: one definer per segment view.** 157 owns `security_segment_current`, 150 owns
      `security_segment_detail` (149's duplicate DDL removed), 158 the spine, 162
      `pending_segment_alias`.

**Found while building it, and fixed here rather than deferred:**

- [x] **`security_segment_current` served every period's members at once** — Apple 25 members
      spanning 2008..2025 summing 627.3bn against a filed 416.2bn; 83 of 104 securities affected.
      Reconciling splits went 6 -> 175 of 209. See CLAUDE.md.
- [x] **The Sankey drew pretax income and labelled it operating income**, because the graph did not
      balance and d3 relabels an unbalanced node with its larger side.
- [x] **Sections rendered empty cards when the query was disabled** (React Query reports
      `isPending` while switched off).

Still open:

- [ ] **Admin completeness panel.** Deliberately not shipped. The per-security question needs a
      view: the facet rule lives in `market.required_facet` and re-deriving it in TypeScript is the
      same-fact-in-two-places mistake this schema has been bitten by repeatedly. `coverage_current`
      already computes exactly the right shape in its `all_facets` CTE, but it is **universe-scale
      with `base` declared `as materialized`**, so a filter for one security cannot be pushed down
      and every stock page would pay the whole 743 ms aggregate. Exposing it needs either a
      refactor of a carefully tuned view or a second, per-security view built on indexed lookups —
      and a measurement pass either way, against the 8 s PostgREST ceiling and the 3 s anon one.
- [ ] **The disabled-query empty-card bug is app-wide.** `use-peers`, `use-leadership`,
      `use-filings` and the rest carry `empty: !query.isPending && …`, and all three drew empty
      cards in the same browser session. Fixed only in the three hooks this change touched;
      sweeping the rest is a separate, mechanical change.
- [ ] **32 splits carry a wrong `reconciled_to`** — a parser defect, not a view one. GE Vernova's
      three segments sum to a correct $30.1bn against a recorded target of $487m. The chart defends
      itself (it checks the split against the company's own revenue metric), so this is now a data
      quality item rather than a correctness one.
- [ ] **`security_segment_detail` returned 0 rows for Amazon** — expected (it has no cross-tab), but
      the nested path has only been exercised offline. Drive it against Alphabet before trusting it.

### Found while finishing Phase 2 — measured, not yet fixed (2026-09-04)

- [ ] **Is `security-performance` still marking wrongly? UNCONFIRMED — watch it.** Migration 168
      cleared the 27 contradicted marks (verified: `one_shot` applied 2026-09-04T21:36, and
      `data_defect.contradicted_negative_cache` went 27 -> 0). **I earlier wrote that the cause was
      live because 11 of the 27 were marked in the previous week; that was not evidence.** The
      marking path is careful — it isolates per symbol, marks only a symbol that answered ALONE with
      an empty series, refuses to mark on a throttle, and retracts. 6 securities have been marked
      since 08-27 and NONE is contradicted. The honest position is that the residue is cleared and
      recurrence is unproven; if `contradicted_negative_cache` climbs off zero again, the thing to
      check is whether "no returns computable" is being conflated with "the provider has nothing" —
      a thinly-listed security with bars but too little history legitimately yields no periods.
- [x] **The bad `reconciled_to` was a parser bug and is FIXED (muffin-deployment#289) — one
      measurement left.** Not a currency or scale mismatch: both were measured and ruled out (USD
      2,831 of 3,059 disagreeing splits, in proportion to the population; only 14 ratios near a
      power of ten; only 13 equal to the member count). The cause was that `segmentFactsFrom` groups
      candidates by `axis|periodEnding` — one group holding every metric AND both period types
      sharing a date, since a fiscal-year end is also Q4's end — and stamped the winning bucket's
      target on all of them. A quarter carried the year's revenue. 3,021 of 11,211 flat revenue
      splits were affected, and the damage tracked the shape exactly: 47% of older comparatives
      wrong against 24% of quarters. **The splits themselves were always right**; only the figure
      recorded beside them was wrong, so nothing served to a reader was incorrect — what it cost was
      the guard.
      - [ ] **Re-measure once the re-parse drains.** Migration 169 bumps `segment_parser.version`,
            which re-queues ~33,000 filings; that is days of cron, not minutes. The count of splits
            disagreeing with their stored target should fall from 3,021 toward zero, and
            `check_segments_reconcile`'s served/historical tripwires (23 and 707 at the time of
            writing) should fall with it. That number is the proof the fix worked.
- [x] **`security-eps-history` and `instrument-profile` were NOT stalled — I misread the alert.**
      `security-eps-history` was deliberately **retired** from the cron by migration 138 when
      `equity/calendar/earnings?provider=nasdaq` replaced it (one 3-day window returns 643 companies
      against alpha_vantage's 25 calls a DAY); its last recorded error is alpha_vantage's own
      rate-limit notice, which is why. `instrument-profile` skips on a TTL longer than its 3h cron.
      Both are now distinguishable: `resource_health` exposes `scheduled` and `ttl_hours`, and the
      check exempts what nothing schedules and judges the rest by their own schedule.
- [x] **Admin completeness panel — BUILT** (muffin-deployment#290 + muffin-ui#116).
      `market.security_facet_status` answers per security via indexed `exists` lookups.
      `coverage_current` was deliberately left alone: its `base` CTE is `as materialized`, which is
      load-bearing for the aggregate and a wall for a per-security filter, and its plan cannot be
      measured until deployed. **So the presence rules exist twice** — the mitigation is that
      `tests/completeness-agrees-with-coverage.sql` asserts the two report the same totals, so they
      cannot drift silently. The panel shows three states (present / missing / not applicable) and
      two numbers (core-complete, and breadth), because a security can be core-complete and thin.
- [ ] **iOS and Android have never been exercised.** Web only. A single code path was the argument
      for `react-native-svg` over Skia, and it is still unproven on native.

### Phase 3 — DART, and a spike protocol for the rest

- [x] **Build `security-kr-segments`.** DONE 2026-09-05 (PR #294), as `kr-filings` (discovery) plus
      `security-kr-segments` (parse). The parser needed NO change — the four DART axes were already
      in `market.segment_axis` and `parseFacts` matches on the local name, so `segmentFactsFrom`,
      `security_segment`, every serving view and the whole UI are untouched. Bounded by TRANSFER
      TIME as predicted: one filing is 802 KB / 73.5 s against a 90 s worker, hence a page of ONE
      against `security-segments`' 20, and `proxy_ignore_client_abort on` so a run that gives up
      still leaves the next one a warm cache entry.
      **Unlocks 443 equities, not the 466 written here** — 457 of 466 carry a 6-digit DART
      `stock_code` and 443 matched a DART filing in the live sweep.
      Three things only measurement could have found, all recorded in
      [docs/data-ingestion.md](docs/data-ingestion.md) § Korea: **Deno cannot reach DART at all**
      (static-RSA TLS vs rustls), so http-cache is a correctness dependency rather than an
      optimisation and `http_cache_enabled: false` disables Korea outright; the **window sweep
      advanced past pages it never read** (~35 calls per window, ~15 affordable per run) and now
      resumes on `(cls, page)`; and `pending_segments` had to be scoped on the **regulator on the
      form**, because scoping it on the filing's own `source_code` — the natural-looking fix —
      matches nothing and silently empties the entire SEC backlog.
- [x] **`kr-filings` reported no `written`, so the throughput panel drew no line for it.** FIXED
      2026-09-05. **And the entry that stood here was half wrong**: it named
      `security-filing-history` as a second offender. It is not — it reports `written: 0` correctly
      because its backlog is drained (`note: every filer has a walked history`). Only `kr-filings`
      omitted the key, while writing 118 and 92 filings in its last two runs. Reading the actual
      `refresh_run.report` rows settled it; the count alone had looked identical for both.
- [x] **The remaining SERVED segment disagreements — cause (a) is FIXED, and this entry was wrong
      about it.** Re-measured 2026-09-06 by driving the CURRENT parser against Hershey's real
      instance: revenue gets its OWN target of 2,787,306,000, not depreciation's 136,095,000. The
      "target chosen by member count" defect is not live — `targetByBucket` is keyed per
      (metric, period type, span) and the emit reads that bucket's own value. Production still
      showed the old shape only because Hershey's rows were written by an older parser and had not
      been re-read; four version bumps on 09-05/09-06 restarted the drain each time.
      **A trap worth keeping**: the first re-measurement summed across BOTH axes and reported
      revenue at exactly 2x, which looks exactly like a double count. Per axis Hershey is correct —
      business revenue and geography revenue each sum to 2,787,306,000. One grid is two splits, and
      a combined sum is always 2x by construction.
      Cause (b) named five cases; **Southern Copper and Equinor are fixed** (PRs #307 and earlier —
      the intersegment-elimination target and the derived column total). Still open and unchecked:
      YPF, CoStar, Welltower, plus Hershey's `cost_of_revenue` at ratio 1.068.
- [x] **DONE 2026-09-06 (PR #318) — the CIK gap was worth ONE security, and it was Berkshire
      Hathaway. I costed this wrong THREE times before running the join.** The estimates went
      122 -> 15 -> **1**, and every wrong one came from counting SHAPES in the schema (does this
      security have a listing? does it lack a ticker?) instead of joining to SEC's actual
      10,412-entry `company_tickers.json`. Of 253 equities that have a US listing and no CIK,
      exactly one gains a CIK from widening `apply_cik_map` to the US listing symbol — with no
      ambiguity and no collisions. **An estimate of a join's yield is worthless next to running
      the join.**

      It still shipped, because the one is **Berkshire Hathaway on a 12.46% fund weight** — the
      heaviest holding in the universe with **0 filings and 0 segments**. OpenFIGI spells the B
      share `BRK/B`; SEC and the market spell it `BRK-B`. `sec-cik-map` reported
      `{"filers": 10388, "updated": 0}` throughout: working perfectly, asking with the wrong
      spelling, and no count anywhere could show it.

      Shipped as migration 188 + `a-cik-map-must-meet-the-verified-symbol.sql`, five mutations each
      caught against a fingerprint taken from the DATABASE. The fallback is consulted only when the
      ticker identifier matched nothing, so it is strictly additive and cannot re-assign the 3,516
      CIKs that already resolve. Two guards: only US venues (via `exchange.country_iso2`, never the
      literal `exch_code`), and an ambiguous match is REFUSED rather than broken with `min()`.

      Verified live end to end: CIK 1067983 -> **111 filings** (1999-03-30 .. 2026-08-10) ->
      **611 XBRL facts** -> metrics **174 -> 734**. Its 69 XBRL filings are queued for segments
      behind the re-parse drain, which is the deliberate `already_read DESC` ordering.

      Two things the earlier entry got wrong, corrected here: `sec-cik-map` is NOT overdue (a
      non-skipped run exists), and the residual 121 US equities without a CIK are genuinely not in
      SEC's registrant map or have no symbol at all — the OpenFIGI `pending_ticker` backlog, an
      existing slow path. The non-US ceiling of 174 was likewise a shape count; the real
      measurement across the whole universe found the same single security.
- [x] **DONE 2026-09-07 — CHINA'S SEGMENTS ARE READ OUT OF THE PDF (PRs #327, and the parser).**
      Migration 183 recorded CNINFO as NOT VIABLE because every filing is a PDF; that was measured
      on the TRANSPORT, not the DOCUMENTS. The reports are TEXT PDFs and the CSRC MANDATES
      `主营业务分行业/分产品/分地区情况` in every A-share annual report, so it is a standard form.
      **`capability = 'none'` for CN went 2,311 -> 0.**

      | measured | |
      |---|---|
      | China Yangtze Power | industry split reconciles to **99.7%** of consolidated revenue — the gap is 其他业务, which is exactly the 主营业务/营业收入 distinction |
      | LONGi Green Energy | product split reconciles **exactly** to the industry total (129,497,674,192.20), plus geography |
      | cost | **166-168 ms, under 140 MB** against a 90s/256MB worker |

      **POSITIONS, NOT TEXT, AND THE DIFFERENCE IS SILENT.** One Yangtze row occupies THREE visual
      lines with the money in the middle (`境内水电` / `75,661,563,315.43 …` / `行业`), so read as
      lines it yields the segment `行业` — "industry" — with the right number beside it. Column
      boundaries are MIDPOINTS between header labels, because a right-aligned money value begins
      LEFT of its own header label; using the label's x put revenue in the name column and shifted
      every metric one place.

      **Nothing downstream changed**: `cn-pdf.ts` produces `SegmentFact[]`, so `assignPartitions`,
      the reconciliation, the per-accession retraction and the serving layer are reused. LONGi's
      geography lands at partition 0 unaided — it covers 118.4bn of 129.5bn and is a partial
      disclosure, not a split of the whole.

      Two things this also fixed. `cn-filings` was storing the WRONG DOCUMENT: of 8 companies
      sampled, four held the `年度报告摘要` summary and one Kweichow Moutai's ENGLISH edition —
      which is the real reason no Chinese heading could be found in it. And `pending_kr_segments`
      and `pending_in_segments` both carried migration 189's renumbering defect; Korea's 6,393-deep
      backlog would have walked one company's history at a time.

      **Two defects found by driving it over production filings (PR #330), both invisible to the
      fixtures it shipped with.** The scan bound was 45 pages, measured on two documents with the
      table on page 13 and 23 — Canadian Solar's 327-page report puts it on page **68**, so the
      filing was stamped as disclosing nothing. Now 90 (298 ms / 124 MB per document against
      90 s / 256 MB), with migration 198 clearing the 16 filings read under the old bound. And
      justified CJK is typeset with spaces INSIDE one item — `"光 伏 组 件 产"` — which matters
      because the member name is the UPSERT KEY, so the same segment set differently next year
      would arrive as a second member. That fixture was wrong twice before the harness accepted it.

      **Still open for China:** the heading VARIES. CATL publishes the same facts under
      `营业收入构成` with percentage columns instead of cost, and that variant is not yet read — the
      heading list is a constant in `cn-pdf.ts` and should become a control table when a second
      format is added.

      **And the yield is NOT yet a measurement of that.** Of the first 17 filings read, 3 produced
      segments and 14 did not — but of six sampled failures, FOUR were summaries still typed
      `年度报告` from before migration 193 and awaiting the re-walk (self-healing), one was Canadian
      Solar (the page-68 case, now fixed) and one an 8-page announcement, also pre-fix. Re-measure
      once the re-walk has run and the `noTable` count is honest.

- [x] **SPIKED AND REJECTED FOR SEGMENTS 2026-09-06: Brazil, Hong Kong, Australia, Thailand,
      Turkey.** Bringing the tally to **1 viable of 11 jurisdictions** (India), which is the number
      to plan against rather than the hope.
      * **Brazil (CVM)** — the most substantial result. `dados.cvm.gov.br` publishes the COMPLETE
        annual financial statements of every listed company as keyless CSV (`BPA`/`BPP` balance
        sheet, `DRE` income, `DFC` cash flow, `DMPL` equity, `DVA`, consolidated AND individual;
        `dfp_cia_aberta_2025.zip` is 12.8 MB). Verified the income statement's shape directly: it
        is keyed `CD_CONTA`/`DS_CONTA` with **no segment dimension**, and there is no notes file in
        the archive. Excellent for STATEMENTS, useless for segments — and Brazil already reads 88%
        on statements, so it would add little.
      * **Hong Kong (HKEXnews)** — a PDF announcement portal; no XBRL mandate for annual reports.
      * **Australia (ASX)** — the documented announcements endpoint 404s; filings are PDF.
      * **Thailand (SET)** — returns **403** with an anti-bot page to any automated request.
      * **Turkey (KAP)** — reachable, and it does publish structured financial tables in its UI,
        but no JSON API is discoverable by guessing (three candidate paths returned 404/000). It is
        the ONE of the five worth revisiting, and it needs the endpoints read out of the browser
        rather than guessed. 190 equities.
- [ ] **Coverage: prioritise by SECURITIES PER SOURCE, not by region.** Measured 2026-09-06 from
      `security_disclosure.capability = 'none'` over equities. Korea now reads **held 443**, which
      is this phase's DART work paying off.

      | market | none | candidate source (UNVERIFIED) | prior expectation |
      |---|---|---|---|
      | China | 2,311 | CNINFO / CSRC | NOT viable for segments; **filing LINKS shipped (PR #317)** |
      | Japan | 1,265 | EDINET | **measured NOT viable — do not re-derive** |
      | India | **645** | NSE XBRL | **IMPLEMENTED 2026-09-06 (PR #316), symbol resolution fixed same day (PR #321)** |
      | Taiwan | 533 | TWSE MOPS | **SPIKED 2026-09-06 — NOT viable, statements tagged, note not** |
      | Hong Kong | **362** | HKEX | low — annual reports largely PDF |
      | Australia | **273** | ASX | low — no XBRL mandate |
      | UK | 206 | Companies House iXBRL (free API, key) | largest single European |
      | Turkey | 190 | KAP | |
      | Thailand | 186 | SET | |
      | Brazil | 148 | CVM | |

      **Europe totals ~1,100 and is genuinely second after China** — UK 206, Sweden 145, France 132,
      Germany 125, Switzerland 102, Italy 70, Norway 53, Netherlands 52, Spain 50, Belgium 36,
      Denmark 35, Greece 34, Finland 32, Poland 30, plus the tail. An earlier draft of this plan
      dismissed Europe as "UK 206" by filtering to countries above 100 equities, which hid Germany,
      France, Switzerland and the Nordics; that was wrong.
      **But it does not follow that Europe is next.** China is 2,311 behind ONE regulator; Europe's
      ~1,100 sits behind FOURTEEN at 30–206 each, and ESEF — the pan-European route — is already
      measured dead for segments. So Europe gets ONE spike asking whether any pan-European route
      exists at all; if not, record that it is fourteen integrations for ~1,100 securities and
      ranks below China, India and Taiwan on effort per security.
- [x] **THREE SPIKES RUN 2026-09-06 — and the discriminator is not "does it publish XBRL".**
      | jurisdiction | XBRL? | segment axes? | verdict |
      |---|---|---|---|
      | SEC | yes | **yes** | live |
      | DART (Korea) | yes | **yes** | live, 443 held |
      | **NSE (India)** | yes | **yes** | **VIABLE — 645 equities** |
      | ESEF | yes | none | not viable |
      | EDINET (Japan) | yes | none | not viable |
      | **TWSE MOPS (Taiwan)** | yes | **none** | **not viable** |
      | **CNINFO (China)** | **no — PDF** | n/a | **not viable** |

      **Four of six fail on "publishes XBRL" vs "publishes DIMENSIONED XBRL"**, which is the only
      distinction that matters here — ESEF, EDINET and Taiwan all tag the PRIMARY STATEMENTS
      properly and leave the IFRS 8 note outside as block text. China fails one step earlier: its
      route works and is reachable from the node, but every filing is a PDF.
      **India is the win: it reconciles to the rupee** (11,094,900,000,000 for Reliance) and is the
      largest addressable market found since Korea. Its implementation is its own phase, with two
      traps recorded that would each produce confident wrong numbers — anonymous positional members
      whose names live in a sibling `DescriptionOfReportableSegment` fact, and a `One`/`Four` prefix
      that is the PERIOD, so summing all ten members overstates by 26%.
      Still unspiked: Hong Kong (362), Australia (273), UK/Europe (~1,100 across fourteen
      regulators), Turkey (190), Thailand (186), Brazil (148).
- [ ] **The spike protocol, unchanged from what settled ESEF, EDINET and DART.** Pick the market's
      largest holding by fund weight; find a machine-readable route (no route IS the result); check
      reachability FROM THE NODE with `curl` — not optional, since DART serves TLS 1.2 static-RSA
      only and Deno's rustls cannot do it at all, which made `http-cache` a correctness dependency;
      fetch one annual instance, count distinct dimensions and check them against the four segment
      kinds in `market.segment_axis`; record a `market.disclosure_source` row with `enabled = false`
      and the measurement in the note. **If viable, STOP** — implementation is its own phase, as
      DART was.

### Phase 4 — more from what we already fetch

- [x] **VERIFIED 2026-09-06 on Amazon's FY2022 instance — and the first find was a MISSING SPELLING
      of a metric we already have, not a new metric.** Enumerated every concept on a segment axis in
      `amzn-20221231_htm.xml` (2.46 MB, 98 dimensioned segment contexts). Shipped as migration 191
      (PR #322): `us-gaap:PropertyPlantAndEquipmentAdditions`, **223 filers**, per-segment additions
      to PP&E at $23,682,000,000 for one segment — capex tagged as an accrual disclosure states it
      rather than as the cash flow statement does. Priority 70, so it can only ADD a series.
      **No parser version bump**: the corpus is mid-drain at v20 (3,101 of 210,751 re-read), so the
      204,000 still queued pick it up on the pass they are already making. A bump is for a change in
      how we READ a document, not for widening what we look for while the read is in progress.
- [x] **DONE 2026-09-07 (PR #328) — long-lived assets by geography, and goodwill per segment.**
      `us-gaap:NoncurrentAssets` (**722 filers**) and `us-gaap:Goodwill` (**3,347**), both already
      in every instance `security-segments` downloads, so **no new provider call**. Driven through
      the real parser against Amazon's real FY2022 instance: US **$180,000,000,000** / non-US
      **$61,300,000,000** as instants on `StatementGeographicalAxis`, and goodwill per segment
      (NA 12,527m, International 1,288m, AWS 1,202m) — all partition 1.

      The cost was measured rather than assumed, because migration 146 records it as the reason two
      concepts were deliberately NOT added: `security_metric` holds 3,552,556 rows and
      `total_assets` accounts for 48,322; scaled by adoption these add ~10,000 and ~46,000, under
      2%. Both are INSTANTS, so they take the lateral shape `total_assets` uses rather than the
      duration pivot, and the columns are APPENDED at the end of the view's select list — `create
      or replace view` can only add at the end, and putting them where they belong would force the
      drop fallback and open a window on every deploy.

      **Three guards fired and each was right**: SQLSTATE 21000 (IFRS spells both concepts exactly
      as us-gaap and the PK is `(metric_code, concept)`), the missing statement vocabulary, and a
      foreign key that only an EMPTY database exercises (`market.currency` is populated by the
      ingest, so USD does not exist in CI).

- [x] **DONE 2026-09-07 (muffin-ui #126) — a business line's holdings render on selection.**
      `total_assets` had been selected by the hook and shown nowhere since migration 148;
      `long_lived_assets` and `goodwill` joined it. ON SELECTION rather than always, because these
      are STOCKS and the donuts are FLOWS — a ring of assets beside a ring of revenue invites
      reading one as a share of the other, and the per-line row already carries revenue, share and
      margin. Each field renders only if the filing carries it: `Assets 12.5B · Long-lived — ·
      Goodwill —` reads as an incompletely MEASURED line rather than an incompletely disclosed one.
      The rule lives in `segment-holdings.ts`, pure, because `segment-breakdown.tsx` imports
      react-native and `tsx` cannot transform it — the same split that would have caught the
      Chevron 125.4% bug offline.

- [ ] **More segment metrics generally — and "adding one is a control-table row" is OPTIMISTIC.**
      True for a new SPELLING of an existing metric (migration 191 above, one row). False for a new
      METRIC: the serving views pivot metrics into COLUMNS, so each one needs the view recreated,
      the spine matview rebuilt and the UI taught to read it. Also note every metric added to
      `xbrl_concept` is read by `security-xbrl` for the WHOLE universe, and `security_metric`
      already holds 3.29M rows — migration 146 records that as a deliberate decision about table
      growth. **Measured and deliberately NOT added:** `us-gaap:CostsAndExpenses` (1,404 filers) is
      TOTAL operating cost, not cost of goods sold — North America $318,727,000,000, because revenue
      less this is operating income. Mapping it to `cost_of_revenue` would put a different
      measurement under an existing name.
- [ ] **`equity/estimates/price_target`** (finviz) — **PROBED 2026-09-07 against the deployed
      openbb-api, with symbols expected to FAIL rather than mega-caps.** It returns
      `published_date`, `price_target`, `adj_price_target`, `status`, `rating_change` and
      `analyst_company` per analyst action.
      **It is a US-LISTINGS-ONLY feature and nothing in its name says so**: every suffixed symbol
      returns **400** (`SAP.DE`, `005930.KS`, `BHP.AX`, `7203.T`, `SHEL.L`, `NESN.SW` — finviz has
      no quote page for them), while every US line works including ADRs (`TSM`, `NVO`) and
      mid-caps (`EXC` $46bn, `ESS` $19bn). So the backlog must be scoped on **a US listing in
      `market.listing`**, never on the symbol's shape and never on the company's country — the same
      rule migration 123 needed for `security-eps-history`.
      **It BATCHES** (`symbol=AAPL,MSFT` returns both), which is what makes it affordable: the
      addressable population is **3,277 US-listed equities** (521 of them a >=0.5% holding of a
      tracked fund), so at 20 symbols a call the whole universe is ~164 requests — no quota, unlike
      `historical_eps`'s 25 a DAY. Use `fetchWithIsolation`, because a delisted US symbol will
      still poison a batch.
      **A price target is a CURSOR, not a negative cache** — analysts re-rate constantly, so "no
      target today" is never a permanent fact about a company (same reasoning as
      `insider_fetched_at`).
      Still a PHASE rather than a task: ingestion is the easy half, and this repo's definition of
      done also wants the `origins.ts` cache entry, a Grafana panel, a guard and somewhere in the
      UI to show it. Note it is analyst OPINION, unlike everything else in `market`, which is
      filings-derived fact — decide deliberately how it is labelled before it reaches a page.
- [ ] Re-probe anything recorded as unavailable **only with symbols expected to FAIL** — a 3-symbol
      probe of mega-caps once justified a feature that could never serve the universe.

### Phase 5 — carried

- [ ] **The concept vocabulary, TARGETED rather than drained.** Measured: 380 distinct members, of
      which **320 are filer-namespaced extensions and ZERO are shared by two distinct issuers** —
      that is structural, not small, because an XBRL extension member is minted in the filer's own
      namespace. The only members two companies share are the standard ones and every one is
      geography. So the queue can never be prioritised by "how many companies use this", and the
      right shape is ~6 concepts (cloud, advertising, smartphones, streaming, foundry, payments)
      mapped by fund weight. `segments.comparable_concepts` is the metric — it went 1 → 7 on the
      ordering fix alone.
- [x] **Six `pending_%` backlogs unclassified** in `backlog_negative_cache` (`pending_news`,
      `pending_insider`, `pending_filings`, `pending_management`, `pending_eps_history`,
      `pending_fx_history`). **Closed 2026-11-25:** all six left with their resources
      (`pending_news` last, in muffin-deployment#542). The four `pending_%` views left all have a
      row (measured). A CI guard over `pg_class` would still stop a new one arriving unclassified.
- [ ] **`accession_number` → `source_document_id`.** DART's is `rcept_no`; only the NAME is
      SEC-specific, since `(source_code, accession_number)` is already correct. Its own change:
      it touches the parser, the reconciliation guard and `market-verify`, and this repo's lesson
      is that a key widened in the schema gets forgotten in the verify script.
- [ ] **The spine refresh 8 s cliff.** `refresh_segment_spine` measured 7,242 ms at 1.92M
      qualifying rows (~5M facts); `duration_ms` is plotted so the approach is visible. The escape
      is a pg_cron job, which has no PostgREST timeout.
- [ ] **Sub-industry levels 3–4** — `taxonomy_node.parent_id` models the full tree and only levels
      1–2 are populated.

## Ingestion rework (started 2026-09-09)

Design, with every measurement behind it:
[docs/superpowers/specs/2026-09-09-ingestion-rework-design.md](docs/superpowers/specs/2026-09-09-ingestion-rework-design.md).
A Python library + a task ledger in Postgres + Dagster, replacing the 7,891-line Deno edge
function. **Nothing has moved yet** — the edge function still ingests everything and families are
cut over one at a time.

### Deferred (dated) — each line has a note in `docs/deferred/`

- [x] 2026-09-19 — Dagster run pruning deletes the materializations the partition grid relies on —
      DECIDED: stop pruning entirely (~1 MB/day measured, ~365 MB/year, and the grid query is
      indexed). Retiring the job is part of the partitioning work above. Original note:
  (first affected: price history, 2026-12-10) — docs/deferred/2026-09-16-dagster-pruning-erases-partition-state.md
- [x] 2026-09-23 — `nightly_prices` failed 66 of 66 runs on 09-22 (`DagsterInvalidMetadata`:
  `add_output_metadata` called once per PARTITION inside the merging manager), so `price_bar`
  published nothing 09-18..09-22. Fixed in muffin-ingest#68; 100 of 100 on 09-23 and 09-24.
- [x] 2026-09-24 — `security_return` cancelled at `ingest_rw`'s 120 s timeout on 09-23 and 09-24
  (`group by` over 57.5M bars). muffin-ingest#72 probes per security within the read window: 26 s
  for the enumeration, 246 s end to end, 11,711 securities with returns.
- [ ] check 2026-09-27 — every raw price partition still holds the pre-2026-09-12 shape until the
  sweep rewrites it (40 of 40 sampled were legacy on 09-20). Each converts the first time it is
  reached, ~5 nights for a pass, and NOTHING reports the progress — count the partitions still
  carrying `trade_date` and expect 2, the two dead securities that keep theirs on purpose —
  **Progress 2026-09-24:** the 09-21 night OOM'd and the 09-22 night failed (#68), so only two
  nights have converted — `loading_full_history` 2,499 + 2,500 of 12,267. Expect the pass to end
  ~2026-09-28, not 09-27.
  **Measured 2026-09-25 by schema: 5,228 of 12,027 files converted, 6,799 legacy.** The 09-25 night
  converted none, because the rotation jump above sent it back over 09-23/24's slices. It did prove
  the EXTENSION path at scale: 2,465 securities extended from their watermark, **12,750 rows
  fetched against ~12.3 M** on a full-history night, `throttled 0 unasked 0`, 35 `dead`.
  docs/deferred/2026-09-20-raw-price-partitions-convert-only-as-the-sweep-reaches-them.md
- [ ] check 2026-09-27 — the day-partitioned price lane is still defined as the rollback
  (`raw_price_bars`, day `price_bar`, `daily_prices_schedule` STOPPED, the old check). Retire it
  once the sweep has proven itself, porting the 28 offline-replay tests rather than deleting them —
  docs/deferred/2026-09-20-the-day-partitioned-price-lane-is-kept-as-the-rollback.md
- [x] **DONE 2026-10-03 — the Yahoo rung of the symbol ladder had never run, on purpose.**
  One request per subject on the price sweep's allowance; ~690 equities still lack a yfinance
  symbol after the OpenFIGI rungs (692 on 09-25). APPROVED 2026-09-25: a 50-subject sample, then
  read the next night's `throttled` before doing the rest. Prerequisite shipped: muffin-ingest#79,
  so a Yahoo answer is recorded as `provider = 'yahoo'` rather than as OpenFIGI's.
  Sample LAUNCHED 2026-09-26 20:20 UTC (backfill `jcgpqnrj`, 50 subjects picked by md5 order from the
  692, tag `muffin/reason=yahoo-sample-2026-09-26`): **10 of 50 hit (20%), all 10 adopted** —
  Alibaba 9988.HK, NetEase 9999.HK, NIO 9866.HK, Flow Traders FLOW.AS and six more, the offshore
  and country-less securities OpenFIGI's local rung cannot place. That clears the ~10% bar.
  The user then said to go ahead with the rest, so:
  - at 01:55 UTC on 09-27, 300 more subjects, if the sample's hit rate is at least ~10% and the
    09-27 night shows `throttled 0` and `unasked 0`;
  - the remaining ~340 on 09-28, under the same conditions;
  - otherwise stop and ask —
  docs/deferred/2026-09-24-the-yahoo-rung-is-an-operator-backfill.md
  **The 09-27 check was delivered on 2026-09-30, so it read five nights instead of one.** Every night
  09-26..09-30 shows `throttled 0` and `unasked 0`, and the rotation is continuous
  (4800→7299, 7300→9799, 9800→wrap→12, 13→2512, 2513→5012). The sample's 50 stored answers are all
  ordinary search results, none an error body. **Slice 2 LAUNCHED 2026-09-30 20:21 UTC**: backfill
  `tklpqzfi`, the next 300 of the 654 still eligible in md5 order, tag
  `muffin/reason=yahoo-slice-2-2026-09-30`, priority −1. **Done 22:47 UTC: 52 of 300 hit (17.3%),
  50 adopted**, two named a listing another security holds; all 300 stored answers are ordinary
  search results. The 10-01 check never ran (the session sat idle 09-30 → 10-03); read on 10-03,
  the nights of 10-01, 10-02 and 10-03 were all `throttled 0`, `unasked 0`, rotation continuous.
  **Slice 3 LAUNCHED 2026-10-03 09:23 UTC**: backfill `cnmwfbxq`, the last 354 subjects with no Yahoo
  probe, tag `muffin/reason=yahoo-slice-3-2026-10-03`, priority −1. **The #398 deploy failed it at
  09:41** (33 succeeded, 1 killed, 303 cancelled; see the deploy-rolls-ingest note). The 33 stored
  answers are ordinary search results, none refused. **Remainder relaunched 09:56 UTC**: backfill
  `fvteerkp`, the 321 partitions with no `raw_yahoo_symbol`, tag
  `muffin/reason=yahoo-slice-3b-2026-10-03`, priority −1. **Done 12:46 UTC: 58 of 354 hit
  (16.4%), 54 adopted, no refusal.** Over all three slices: 704 asked, 120 hits (17.0%), 114
  adopted, and every one of the 590 equities still lacking a yfinance symbol has been asked. Note
  closed. New subjects are not asked automatically; that question moves to Stage 4, which is what
  adds them.
- [ ] due 2026-10-12 (after Stage 1d) — drop the columns and tables the retired price and universe
  families left behind. **2026-10-30: the tables are muffin-deployment#479** (5,332 MB; replayed,
  rolled back on production). **Deployed 2026-11-01 12:11 UTC**: the four tables are gone and
  `/mnt/data` went from 80% to 74%. The columns follow in a second migration. Was:
  families left behind: ten negative caches and markers on `security`, `currency.history_missing_at`,
  `security_price` (5.3 GB), `market.prices`, the `exchange_*` sweep tables —
  docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md
- [x] at Phase 4 step 7 (the company lane's first live run) — redact API keys from raw document
  URLs. Checked 2026-10-16: Yahoo's crumb is redacted by its adapter (muffin-ingest#107), and none of
  37,503 stored raw URLs holds a credential. **Scanned 2026-10-20:** all 5,176 `raw_yahoo_summary`
  URLs carry `crumb=redacted`, and none of 62,959 stored URLs holds a credential —
  docs/deferred/2026-09-16-raw-request-credentials.md
- [ ] at the first Phase 5–6 keyed provider's raw asset (Alpha Vantage `apikey`, Tiingo `token`,
  FRED `api_key`, DART `crtfc_key`) — redact in its adapter with the summary's test, then scan its
  raw files with `muffin-dagster-operations/scripts/scan_raw_urls.py` (same note).
      **2026-11-29 audit:** DART, FRED and EDINET have since landed; scan Japan's raw (its `Subscription-Key`) after the price night — the closing check in [the note](docs/deferred/2026-09-16-raw-request-credentials.md).
- [x] 2026-09-19 — FX spot writes the day's own rates with no hand-run: 41 rates for every weekday
  through 09-18 across two scheduled nights (was 0 rows). Note CLOSED —
  docs/deferred/2026-09-16-http-cache-serves-stale-to-daily-lanes.md
- [x] **2026-09-26 — VERIFIED: the short lanes jump the queue.** On the 09-26 night FX waited 29 s
  and indices 70 s behind the price runs. Note CLOSED. Original: `dagster/priority: 1` on `daily_fx` and
  `daily_indices`, shipped in muffin-ingest#78 (rolled 2026-09-25 20:34 UTC). They had waited
  behind all 100 price runs: `daily_indices` 6,185 s on 09-23, `daily_fx` 6,069 s on 09-24. The
  09-26 night must show both runs tagged and each waiting under two minutes. The heartbeat half was
  verified 09-19. Pool granularity: the user DECIDED 2026-09-25 to keep run granularity plus these
  tags, so the note closes if the 09-26 waits are under two minutes —
  docs/deferred/2026-09-16-sql-pool-run-granularity-blocks-every-lane.md
- [x] 2026-09-19 — `security_return` rebuilt itself on both nights with no hand-run, one minute after
  each `daily_prices` (runs `b21560a1` 09-18 00:42, `c3b53619` 09-19 00:10; ~103k periods each).
  Note CLOSED — docs/deferred/2026-09-17-security-return-never-auto-materialises.md
- [x] **2026-09-20 — BUILT AND ROLLED: partition raw to the provider's request grain.** Decided 2026-09-19
  with the user and specced in `docs/specs/2026-09-19-partitioning-to-the-provider-grain.md`: the
  price lane moves from a day grid to a TICKER grid (the vendor is asked once per ticker regardless
  — 4 symbols measured as 6 chart requests), a merging I/O manager makes a partition extend rather
  than be replaced, `prune_dagster_storage` is retired so the grid is durable, and refresh is chosen
  per lane (cron / observable + `data_version_changed` / `on_missing`). **Steps 1-3 DONE, not yet rolled.**
  #52: `merge_on` makes a partition extend rather than be replaced; `prune_dagster_storage`
  retired so the grid is durable. #53: the security lane extends from its own watermark, two
  cohorts (a window costs bytes, not requests). #56: `nightly_prices` sweeps a contiguous slice
  nightly and `daily_prices_schedule` is STOPPED but kept, so rollback is flipping schedules.
  **ROLLED 2026-09-20** (image `3b2ec2b8…`): `nightly_prices` RUNNING, `daily_prices_schedule`
  STOPPED, both read live from the code location. The first live run found the merge could never
  converge — every partition predates the `date` its key names — fixed in #57, which makes a
  full-history run REPLACE its partition and an extension merge into it. **Supersedes the throttle
  option list** — a refused night simply leaves partitions unmaterialised. Its two remainders are
  now their own notes (the conversion, and retiring the day lane), because a leftover buried in a
  finished item is how an old path survives a year.
- [x] ~~due 2026-09-20 — resume where the refusal happened~~ — SUPERSEDED by the above. 09-18
  was clean (602 calls, `unasked=0`); on 09-19 the provider refused at **call 138** and again at
  call 138 on the 10:42 recovery, leaving 2,460 bars for Friday 09-18 against ~11.5k, so B is
  falsified. The shape answered 2026-09-19: Dagster has no per-item primitive that fits (a
  date x subject grid is 12,350 x N against a ~25k ceiling and breaks rule 6), so the two halves
  around it are native — `AutomationCondition.any_checks_match(check_failed())` on a
  partition-aware, ERROR-severity `every_askable_security_was_asked` re-requests the failed
  partition, and the LEDGER's existing per-subject `ingest.complete` watermark says what to skip.
  **Open: the raw file.** `ParquetIOManager` replaces a partition, so a resumed run would overwrite
  the 2,320 already held — (a) union per subject, or (b) one file per run in a partition directory.
  Re-measure the allowance before sizing either —
  docs/deferred/2026-09-17-a-throttled-day-partition-still-materialises.md
- [x] **Resolved 2026-10-06 by muffin-deployment#422 (Stage 6).** **due 2026-09-26 — nothing that runs today creates `ingest_rw` or `metrics_ro`.** Both are
  created only in `migrations-legacy/` (206 and 127), which `supabase db push` no longer applies, so
  a database rebuilt from what is committed aborts at `alter role ingest_rw bypassrls` and leaves
  the pipeline's writer and Grafana's reader missing. Production is unaffected (the roles predate
  the cutover). **Confirmed 2026-09-19 against the committed SQL** — the baseline names them 13
  times, first at line 10145, and `migrations/` has no `create role` at all, so it aborts BEFORE
  that `alter role`. **REPRODUCED under Docker 2026-09-19**: the baseline fails on a container with
  only the Supabase roles, and all 11 migrations apply once the two are created —
  docs/deferred/2026-09-19-a-rebuilt-database-has-no-ingest-or-metrics-role.md
- [x] **Resolved 2026-10-06 by muffin-deployment#422 (Stage 6).** **due 2026-09-26 — a rebuilt database is schema-correct and REFERENCE-EMPTY.** The baseline
  has zero INSERT/COPY statements, so `market.data_source` is 0 against production's 24 and
  `index_scope` 0 against 73 — while `return_period`, `ingest.facet` and `provider_budget` ARE
  seeded by committed migrations, which is why nobody has noticed. The first write of every lane
  then fails `fx_rate_source_code_fkey ... Key (source_code)=(yfinance) is not present`, and the
  indices lane publishes nothing while succeeding. **2026-09-20 added two more, from the first
  local run of the discovery and symbology lanes: `identifier_kind` (0 against 7 — and
  `security_identifier.kind_code` is a foreign key to it, so a rebuilt database cannot record a
  single identifier) and `exchange` (0 against 59, which fails QUIETLY: stage 2 then writes the
  bare ticker as `provider_symbol`, so an Australian listing is filed `BHP` rather than `BHP.AX`).
  Four tables now — derive the list rather than extending it each time a lane is first driven** —
  docs/deferred/2026-09-19-a-rebuilt-database-has-no-reference-data.md
- [ ] check 2026-10-01 — the nightly finviz sector snapshot is stamped with the next calendar day.
  **DECIDED 2026-09-19: option A** — stage 2 stamps it with the newest completed US session read
  from our own `price_bar` for `IVV`, so it agrees with the country rows by construction; on a night
  the proxy has no bar it REFUSES rather than falling back to the clock. Not yet built —
  docs/deferred/2026-09-17-sector-snapshot-dated-by-the-clock.md
- [x] 2026-09-17 — `muffin-dagster-operations/scripts/evaluation_tree.py` docstring: an AND evaluates
  later operands only over what earlier ones left true, so after a false operand the rest print
  `false` (muffin-deployment#380)
- [x] small — reconcile Grafana's stored admin password with `GRAFANA_ADMIN_PASSWORD` in Ansible
  (`grafana cli admin reset-admin-password` from the secret), so the secret is the working credential
      **2026-11-29 audit:** [note](docs/deferred/2026-11-29-grafana-s-stored-admin-password-is-not-the-secret.md) (2026-11-29).
      **Done 2026-11-29:** muffin-deployment#569, deployed 02:45 UTC; `/api/user` answers 200 with
      basic auth from the secret, tested inside the Grafana container.
- [x] 2026-09-17 — recovery from the exporter incident (muffin-ingest#39). The 09-16 backfills
  reached 09-15 but missed the 09-11 price partition, and the first scheduled night published a
  half price day (throttle), 1 of 61 index scopes (NaN close) and no FX (stale cache). Re-run on
  09-17 and verified: FX `aefcnkxt` (41 rates), indices `vfsaitpa` (61/61 scopes), prices `hsctpnih`
  (09-11..09-16, ~11.5k bars a day, `unasked=0`), `security_return` hand-run `374da72e` (as_of 09-16).

- [x] ~~**muffin-ingest#43 is open and unmerged on purpose**~~ — MERGED and rolled 2026-09-19 13:42 UTC (partition counts and `instigators` identical either side), and the local tiny-subset run became the `dagster-pipeline-local-test` skill (#49/#50). Original: — the `dg` workspace, Dagster 1.13.22 and
  uv locks. Merging publishes `:latest`, which any later deploy would pick up, so it merges when the
  roll is wanted. Gate met: the definitions snapshot taken before the move passes untouched, CI is
  green including an in-image load as uid 10001. Outstanding: a local tiny-subset run against a
  throwaway Postgres (Docker Desktop would not start here on 09-19), then a
  `dagster-pipeline-local-test` skill written from it.
- [x] 2026-10-13 — Yahoo had no FX bar for Monday 2026-10-12, and the guard (broader than the 09-17
  decision) failed the partition on every re-run. DECIDED: the rule as decided plus an insert-only
  re-read; shipped in muffin-ingest#111, rolled 21:24 UTC. Yahoo filled the day ~21 h late, and the
  re-run stored 41 rates — docs/deferred/2026-10-13-yahoo-has-no-fx-bar-for-a-weekday.md
  - [x] check 2026-10-14 — the 00:00 `daily_fx` run, the first on the new code: SUCCESS (`d77e17da`),
        10-13's 41 rates (EUR 1.11602), `reread_offered` 123, `refilled` 0,
        `provider_skipped_days: none`; 10-12 kept the late fill (EUR 1.12047).
- [x] 2026-10-31 — the cache hit-ratio alert fires on a quiet day with the cache working; a
      canary that asks one URL twice is recommended
      ([note](docs/deferred/2026-10-31-the-cache-hit-ratio-alert-measures-the-traffic-mix.md)).
      **Done 2026-11-01:** the hourly canary replaced it (muffin-deployment#483, deployed 20:27 UTC).
- [ ] 2026-10-30 — the insider data-set schedule fails a run on every unpublished quarter and asks
      only the newest (fix: muffin-ingest#153, which also gives each tick its own run key; rolled
      2026-10-31 09:52 UTC; closes after Monday 11-02 11:45 asks 2026q2 and 2026q3 with no failed
      run). **2026-11-02: the Monday half is met** — the 11:45 tick asked both quarters, each run
      logged "SEC has not published … yet" and ended SUCCESS claiming nothing. Still open: 2026q2
      collected by the schedule, with no operator, once SEC publishes it. Was: fails a run on every unpublished quarter and asks
      only the newest: a quarter not published should end the run claiming nothing, and the
      schedule should ask every completed quarter not held
      ([note](docs/deferred/2026-10-30-the-insider-data-set-schedule-fails-until-sec-publishes.md)).

### Structure and tooling (2026-09-16)

- [x] **`muffin-ingest` to a `dg` workspace + uv + Dagster 1.13** — DONE 2026-09-19 (#43, rolled
  13:42 UTC; partition counts and instigator states identical across the roll). — `libs/muffin-ingest-lib/` (no
  Dagster) and `projects/muffin-ingest/` (`defs/<family>/` by stage), with names kept identical and
  proven by a definitions snapshot test. The target layout is written up in
  `dagster-ingestion-best-practices` › `references/project-structure.md`.
- [x] **`muffin-ingest` has no ruleset and no branch protection** — DONE 2026-09-19. Ruleset
  `23699949`, built from muffin-agent's live one and diffed against it; required contexts `checks`,
  `definitions`, `image`. CodeQL default setup (`actions`, `python`, weekly) and Dependabot
  (`uv` across the three locked environments, `docker`, `github-actions`) in muffin-ingest#44.
  `rules/branches/main` now returns all seven rule types where it returned `[]` on 09-16.

### Phase 0 — stabilise — DONE 2026-09-09

- [x] **Root disk 93% → 76%.** The `reclaim-old-docker-root` action had NEVER worked: its marker
      guard ran without `sudo` against a root-only directory, so it refused whether the marker
      existed or not. 7.6 GB had been sitting there for two weeks.
- [x] **Postgres was on the image's defaults against an 11 GB database** — `shared_buffers` 128 MB
      (heap hit **27%** on `security_metric`), `effective_cache_size` also 128 MB, `work_mem` 4 MB
      having spilled **77,526 temp files totalling 491 GB**. Now 1 GB / 6 GB / 16 MB.
- [x] **A duplicate index on `security_price`**, 7,079,656 scans and still redundant with the
      primary key: **1.54 GB** freed and the app's query FASTER (0.580 → 0.311 ms).
- [x] **`security-cn-segments` fixed after four attempts** — see below.
- [x] **Six firing alerts → 0**, each diagnosed rather than silenced.
- [ ] **The containerd root is still on `/`** (27 GB). Deferred deliberately: it moves every image
      layer on a live node and wants its own change and rollback plan.
      **2026-11-29 audit:** [note](docs/deferred/2026-11-29-the-containerd-root-is-still-on-the-boot-volume.md) (2026-11-29).
- [x] **The deploy can now say where its time goes, and the first reading reassigned the blame.**
      `profile_tasks` runs on every deploy and the table lands in the job summary. Of a 26m20s
      play: STAGING the migrations 559s, APPLYING them 527s, staging the functions 90s, staging
      observability 57s. The largest task in the deploy was an `scp` — 2.71s per file, which is
      what `copy:` of a directory costs. rsync does it in 2.57s total, so the four staging tasks
      are `synchronize` now (~11 min off every deploy). **Section 7 of the design still stands, but
      its number is 527s and not 26 minutes** — re-read it against that before starting.
- [x] **A privilege escalation in the ledger, closed the day after it shipped.** `ingest_rw` could
      write `ingest.facet`, whose `retract_sql` a `SECURITY DEFINER` function executes as
      `postgres`. Migration 207 makes the whole `ingest` schema read-only to the worker except
      `attempt`, so every queue mutation goes through the functions carrying the invariants.
- [x] **`security-performance` at ~89 s was ONE OBSERVATION, not the distribution — nothing to
      fix.** Measured over 24 h of `refresh_run` (2026-09-10): p50 **58.6 s**, p95 **60.6 s**, max
      60.9 s. Its handler self-bounds at `Date.now() + 60_000`, so it is not approaching the 90 s
      worker at all — it is draining to *its own* deadline and stopping, which is what a paged
      resource is supposed to do. The two resources actually closest to their budget are
      `security-statements` (p50 69.4 s against a 70 s handler deadline) and `security-kr-segments`
      (p50 66.3 s), and both are the same story: they use their deadline, they do not overrun it.
      **A single duration is a measurement of one run.** Carrying that number forward as a defect
      would have bought a smaller page for a resource with 33 % of its worker unused.

**THE FOUR-ATTEMPT ONE, because the lesson generalises.** `security-cn-segments` had died on every
invocation since 09-07. A page of six documents (true, not the cause), one 9.15 MB document costing
129 MB of RSS (measured, not the cause), a 384 MB isolate and a 12 MB gate (still died, in 2.87 s
against a 70 s deadline). The log had been saying `CPU time hard limit reached` throughout:
**there are THREE worker limits and only two were ever set.** And the fix then appeared not to work
because **`main/index.ts` is read once at service start** and a bind-mounted file is not part of the
service spec, so nothing restarted it — the previous deploy's memory change had never taken effect
either. Both now fixed; the restart is carried by a `muffin.config-hash` container label.

### Phase 1 — foundation — mostly done

- [x] `muffin-ingest` published as the ninth submodule; CI green; arm64 image built.
- [x] The `ingest` ledger: 4 tables, 7 functions, `api` schema, `ingest_rw` role, live in production.
      `mark_absent` REFUSES without an attempt proving the subject was asked alone and a control
      answered — the rule that once cost 1,369 securities now lives in the database.
- [x] Library: outcome, provider vocabularies, isolation, settings, ledger client, rate limiter,
      HTTP client, provider seam. All mutation-proven.
- [x] **Dagster is LIVE and materialising assets** (2026-09-10). Six daemons healthy and
      heartbeating, the code location visible over GraphQL, `ledger_heartbeat` RUNNING, and
      `ledger_health` launched → queued → executed in a subprocess → SUCCESS with its asset check
      passing. Getting there cost six defects, every one found by DRIVING it rather than by
      watching replica counts — each service reported `1/1` at some point while crash-looping:
      a staged config directory nothing created; `dagster-webserver` not being a dependency of
      `dagster`; `max_concurrent_runs` under `run_coordinator` becoming fatal the moment a pool is
      declared; `psql -c` not interpolating; `postgres` not being a superuser on Supabase; Dagster
      telemetry writing into a read-only `DAGSTER_HOME`; and `dagster-daemon run` needing its own
      `-w`.
- [x] **The worker exposes no metrics, and the Prometheus job is parked until it does.** The
      counters exist in `muffin_ingest.http.client` and nothing calls them; the scrape sat DOWN
      from the moment it shipped. It needs an exporter in MULTIPROCESS mode — each run is a
      subprocess, so the counters live in short-lived children — plus `mark_process_dead` on exit
      or the per-PID files grow without bound. Comes back with the first facet.
      **2026-11-29 audit:** Done: the code location's multiprocess exporter has worked since muffin-ingest#39 (2026-09-16); `muffin_ingest_provider_*` is plotted on `providers.json`.
- [x] **The two library seams are written.** `providers/openbb.py` — the hub IMPORTED rather than
      called over HTTP, which is what keeps `OBBject.warnings` and the provider's own exception
      text alive so a throttle stays distinguishable from an absence; written against the real API
      (openbb-core installed locally to check the object shape), imported lazily so nothing at
      check time needs 250 MB of AGPL code, nine tests on a fake hub. `writers.py` — dedupe on the
      conflict key (SQLSTATE 21000, four occurrences), `replace_scope` that deletes even with no
      rows (an upsert cannot retract), `numeric_or_none` (a numeric-looking string stores
      silently), `require_currency` (the "$1.02T" bug). Ten tests, four mutations, all red.
- [x] **The repeatable bundle exists and is proven both ways** (muffin-deployment#355). 123
      objects, 22 matview indexes, 262 grants, one definition each, extracted from the database and
      checked in CI: the bundle must equal what the migrations produce, and applying it must
      re-extract identically. It caught four things before they shipped — `drop view` loses the ACL
      (40 serving views unreadable by anon), `drop materialized view` loses the unique index that
      makes a refresh concurrent, `pg_get_viewdef` is not round-trip stable, and a rendered
      function signature cannot be re-parsed.
- [x] **Phase 1 item 3 SHIPPED 2026-09-10.** `supabase db push` applies only what
      `supabase_migrations.schema_migrations` says is pending; `schemas/` is the declared source of
      truth; the 204 historical files are retired to `migrations-legacy/` as the reference the
      baseline is proven against in CI. Verified on the node: history records
      `20260910000000 baseline`, `anon` still cannot read `public.thread` (so `always/` ran), the
      apply task is no longer among the slowest tasks, and the deploy is **11m04s against 41
      minutes** when this work started.

      It took five deploys, and the pattern is the lesson: four of them each taught exactly ONE
      fact, because a deploy was being used as a diagnostic. Driving the CLI wrapper against the
      node read-only found two more facts in seconds. **Probe before deploying.**
- [x] Dagster code location that loads, with a smoke asset and its first asset check.
- [x] **Deploy the three Dagster services** (#343) — live and verified 2026-09-10.
- [x] **Migration tooling switch** to the Supabase CLI baseline + a repeatable views bundle —
      shipped 2026-09-10, see the item above.

- [x] **THE SEGMENT SPINE REFRESH HAS ~1.7 SECONDS OF HEADROOM, AND ANYTHING TIPS IT.** Measured
      2026-09-11: the three runs before the price history load took **6,237 / 6,742 / 6,300 ms**
      against the PostgREST role's **8-second** statement timeout — already 78-84% of the ceiling.
      Under the load's sustained write pressure it began failing intermittently (19:14 ok, 20:14
      TIMEOUT, 21:14 ok, 22:14 TIMEOUT, 23:15 TIMEOUT), which turns market-verify red and freezes
      `derive_segment_classification` while every run still reports success.
      **The load is the straw, not the cause**, and I confirmed that the expensive way: I first
      theorised a burst colliding with the refresh and held the load's launcher either side of
      :14 — the next refresh timed out anyway, so the pressure is sustained (buffer-cache eviction
      by 25 M new rows) rather than instantaneous, and the hold cost ~17% throughput for nothing.
      It belongs to the SEGMENT family rather than to prices. The fix is the one CLAUDE.md already
      names for this shape — a loop that must outlive the role's timeout belongs in the caller, so
      a second RPC or pg_cron, never a `SET` inside the statement.
      **2026-11-29 audit:** Superseded: the refresh moved to pg_cron with a 300 s bound (muffin-deployment#410, 2026-10-03). Its walk toward that bound is [the spine note](docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md).

### Phase 2 — prices, returns, FX, index returns — **CUT OVER 2026-09-12**

Serving layer moved, ten old resources disabled, and the pipeline started (automation sensor
ticking against 0 ticks ever before). Full record of the gates, what was skipped and what is still
open: the design doc's **Phase 2 — CUT OVER** section. The short version:

- **3y coverage went from 45 instruments to 11,190** — the old per-symbol path only ever held a
  ~400-day window, so long-window returns are a NEW capability rather than a migrated one.
- **The dual-run was skipped on purpose**, so parity became adjudication against the provider:
  `country:KR 1d` matches to 4dp on each side's own anchor, and the two tables' 453 "disagreements"
  were a trade-date vs run-timestamp anchor gap.
- **STILL OPEN — step (g).** The ten handlers and their five `pending_*` views are still in
  `index.ts`: 1,007 lines of explicit blocks plus a generic `spec!.load()` tail, seven tests, the
  Grafana pipeline dashboard, `config.example.yml` and a `logic-check` guard. Unreachable meanwhile
  (cron rows disabled); the clock is the FLAT-backlog alert ~7 days after the cutover.
- **STILL OPEN — the first scheduled run.** `daily_prices` first fires at 00:00, so eager
  materialisation of `security_return` is armed rather than proven.

### Phase 2 — as planned 2026-09-10

Design: **[docs/superpowers/specs/2026-09-10-prices-dagster-design.md](docs/superpowers/specs/2026-09-10-prices-dagster-design.md)**.
It also defines **the standard** every later family follows: acquire -> normalise -> derive, where
stage 1 is the only stage allowed a network call.

Three things settled in planning that are worth not re-deriving:

- **Partition the question the data cannot answer about itself.** "Did we collect Tuesday?" is
  unanswerable from `price_bar` — a missing bar is indistinguishable from a market holiday — so the
  cross-section is DATE-partitioned. "Does this security have its history?" IS answerable
  (`min(trade_date)`), so history/repair is TICKER-partitioned, where the subject is genuinely the
  slice.
- **A batched call is NOT one vendor request.** `openbb_yfinance` calls
  `yf.download(tickers="A,B,C", threads=False)` — one Yahoo request per symbol, serially. Batching
  collapses OUR call count (545 vs 10,894), not the vendor's. So `provider_budget.rate_per_sec` is
  denominated in **symbols**, and the earlier "ticker partitions cost 20x the budget" claim is
  withdrawn.
- **Two deploys, not eleven.** `muffin-ingest` has no build workflow and every other image repo's CI
  ends in a full Terraform deploy. A `build-image.yml` ending in `docker service update --image`
  makes the entire build-out cost zero deploys; only Ansible edits and migrations need one.

- [x] **D1 — foundation** (muffin-deployment#362, awaiting a deploy): writable
      `/mnt/data/ingest/raw`; the whole normalised model in one additive migration (`price_bar`
      partitioned by year, `return_period`, `index_scope_kind`, `index_scope`, `security_return`,
      `index_return`); `maintenance.yml roll-ingest`. **No pool entries were needed** —
      `dagster.yaml` already sets `default_limit: 1`, so naming `yfinance` would have changed
      nothing, and a bound that cannot bind is worse than none.
- [x] **A disaster-recovery gap the CLI cutover left, found 2026-09-10 and NOT fixed.** The baseline
      is dumped `--no-privileges` and the repeatable bundle emits grants only for views and
      matviews, so **nothing in the repo grants anything on a `market` TABLE**. Production is fine
      (its ACLs came from the legacy applies and were never rebuilt), but a database rebuilt from
      `migrations/` + `schemas/` + `always/` would have market tables only `postgres` can read.
      Either the bundle extracts table ACLs too, or the baseline stops being `--no-privileges`.
      **2026-11-29 audit:** Done in Stage 6 (muffin-deployment#422, 2026-10-06): a database rebuilt from the repo carries every privilege, compared in CI.
- [x] **Build-out (no deploys)**: I/O managers, both lanes, the sensor, the 29-year backfill, FX,
      index returns, checks, dual-run parity.
  - [x] **The price seams** (muffin-ingest#1, rolled onto the node 2026-09-10): the yfinance
        provider, bar parsing, and the return rules ported line for line with the JavaScript
        rounding, because the gate is PARITY rather than a better rule. Five rules mutation-proven;
        the harness caught one test that could not tell "the previous bar" from "a one-day
        lookback" because the fixture made them agree, and two more that were too short to reach
        the window they asserted.
  - [x] **The roll path is proven end to end**: `maintenance.yml roll-ingest` took **1 minute**
        against a 10-minute deploy — and its first run found a defect in its own report, which
        printed a tag where a digest belongs and so could not have told a real roll from a no-op
        (muffin-deployment#363).
  - [x] **Both lanes, two I/O managers and the history sensor** (muffin-ingest#2). Raw lands as
        Parquet through a `UPathIOManager`; core goes through `writers.upsert` from the asset's own
        metadata. **pyarrow, not polars** — both lanes are chunked by construction, so the largest
        frame either holds is ~73k rows, four orders of magnitude below the number that justified a
        lazy scan.
  - [x] **FOUR DEFECTS FOUND BY THE FIRST REAL RUN, none visible to CI** (muffin-ingest #3/#4,
        muffin-deployment#364). openbb could not import in the image (it rebuilds its extension map
        inside site-packages and the container is not root); the hub had PROVIDERS but no ROUTERS,
        so `obb.equity` did not exist and `ROUTES` advertised work nothing could do; **`ingest_rw`
        could not write a single one of the 83 RLS-enabled `market` tables**, because none has a
        policy permitting INSERT and the writer it replaces holds BYPASSRLS; and the asset reported
        all of it as `empty: 50` — the failed-versus-empty shape this rework exists to remove,
        authored by the rework. Each now has a guard that fires: the hub is imported AS THE RUNTIME
        USER in the image, all 26 routes are resolved against the real hub, and
        `every-table-is-reachable` covers the RLS gate as well as the grant.
  - [x] **Lane B's history, after FOUR failures each one stage past the last** (muffin-ingest
        #12/#13/#14/#15). The write refused a multi-partition output; the load returned a
        `{key: obj}` mapping the input type-check rejected; the clean stage was OOM-killed at
        **2.4 GB** because `UPathIOManager.load_input` is eager and 96 securities is **683,391
        bars**; and the upsert hit the **65,535** bind-parameter protocol ceiling. Every one had
        already been paid for by the provider, which is exactly what raw-as-Parquet is for — the
        final attempt re-ran stage 2 alone off the bytes on disk and cost nothing. Landed
        **683,391 rows, 96 securities, back to 1970-01-02** in four runs of ~30 s.
        It also corrected the design: `single_run` is right for a DATE partition and wrong for a
        SUBJECT partition, because this provider is asked once per symbol whatever a run covers —
        so Lane B's run width is a memory budget, `multi_run(25)`.
  - [x] **Parity, both gates** (design §8.1, §8.2). Bars: **602 compared, 586 agree (97.34%), and
        all 16 disagreements adjudicated to the NEW value**. Returns: every stored return
        recomputed **in SQL** from our own bars, independently of the Python that wrote it —
        **653 of 653 agree to 0.000000pp**.
        The comparison against `market.performance` is deliberately NOT reduced to a percentage:
        its endpoints are ragged (09-09 for 5,413 securities, 09-10 for 2,646, 09-11 for 586 at one
        instant), one intraday capture was confirmed exactly on SCCO, and the residual is **not
        attributed** because that resource re-fetches its history at refresh time and does not
        store it. Unreconstructable inputs are an argument for the new design, not a finding
        against it.
  - [x] **Two defects the returns gate found in the NEW layer** (muffin-ingest#16), neither visible
        to any test because a fixture whose series ends today cannot tell the rules apart: `as_of`
        was the run's date rather than the last bar used, and windows were anchored on wall-clock
        `now` while the value came from the last bar, so the same bars gave different numbers on
        different days. `now` keeps one job — staleness.
  - [x] **FX, in the same two lanes** (muffin-ingest #17/#18/#19/#20/#21, design §8.4). Yahoo's
        chart endpoint called directly, because openbb has no keyless FX pair endpoint and the
        ECB's free rates cover 27 of the 43 currencies here. Verified in production: spot
        `answered=38/38`, history 21,443 rows over 39 currencies, every subunit at its parent's
        exact depth and exactly parent/divisor on all 2,546 shared dates, and **0 of 34,848 rows
        outside the plausibility band**.
        FOUR DEFECTS, ONE PER RUN, none visible to CI: a 404 that names an absence read as a
        transport failure; an unseeded `source_code` failed the whole write after every currency
        had answered; the 09-10 partition stored 09-11; and then `outside_window=190` — everything
        discarded — because **a daily FX bar is stamped at the session's OPEN in the exchange's
        timezone** and **the last point is a LIVE QUOTE whose timestamp equals
        `regularMarketTime`**. Both facts live only in the response's `meta` block.
  - [x] **Index returns** (muffin-ingest #22/#23/#25/#26/#27, design §8.5). Country (45) and group
        (17) from proxy-ETF bars through the SAME `derive/returns` rules a security uses; sector
        (11) from finviz, which publishes numbers rather than a series. Verified in production:
        `answered=61/61`, 549 periods, **0 unmapped labels**, 626 rows. Colombia is the only
        missing country and correctly so — `GXG` is `tracked_fund.enabled = false`.
        THREE DEFECTS, AND ONE GUARD WORSE THAN THE DEFECT. A dict comprehension mapping
        symbol->scope kept the last, so nine of 62 scopes silently got no returns (`answered=52`
        beside `empty=0` was the only trace). A snapshot source cannot be backfilled — and the
        guard refusing a closed window could never have collected anything, since `end_offset` is 0
        and the newest materialisable partition is always yesterday. And `raw_index_bars` cut the
        bottom of its lookback window but not the TOP, so today's in-progress bar became the newest
        close.
        **That is four places in one family where a date came from the wrong source** — the clock,
        the window's anchor, a partition key, and the top of a series. The rule is in the skill: the
        date travels with the data.
  - [x] **Absent-marking** (muffin-deployment#368, muffin-ingest#28). The isolation pass had always
        produced the evidence and `_collect` counted it into a metadata field and threw it away,
        because `ingest.facet` was EMPTY — no facet row means nothing to enqueue, nothing to mark,
        and the LEFT JOIN excluding an absent security matches nothing. The facet is a MIGRATION
        because `mark_absent` is SECURITY DEFINER and `execute`s `retract_sql`, so a worker able to
        write that column could run any statement as a superuser.
        **The bars are not retracted** — `price_bar` is keyed on `security_id`, so a wrong symbol
        cannot misfile one, and the bars are facts about days the provider did answer. What goes is
        `security_return`, the number published as current that would otherwise outlive the fix.
        Three defects the mutations forced out: the facet was named `price_daily` in the query and
        `prices` in the migration (the join would have matched nothing); `sync_population` had to
        run before asking or the mark is written and never read; and hardcoding
        `isolated=True, control_answered=True` passed every other test — the one lie that walks
        around the database's refusal. An absence also **expires** now, covered by
        `an-absence-expires.sql`.
      **2026-11-29 audit:** Done: Phase 2 cut over 2026-09-12 (D2); the children below are closed.
- [x] **`dagster-boots` was FLAKY and it is a required check** (muffin-deployment#369). It failed on
      #368 with `type "runs" already exists` and passed on a bare re-run: the daemon and the
      webserver both initialise Dagster's run storage and `boot.sh` starts them back to back. The
      node does not have this — Swarm starts services seconds apart — so it is a COLD-START race
      belonging to CI. One throwaway container runs `dagster instance migrate` first, so the schema
      exists and nothing races for it; verified from the log (`Updating run storage...` then all
      three at `restarts=0`), which is a structural guarantee rather than one green run.
  - [x] **Step (a) completed** (muffin-deployment#370): the old pipeline's **570 absences carried
        into the ledger**, keeping their ORIGINAL expiry dates rather than being re-sentenced by the
        migration that moved them. Askable falls 12,016 -> 11,446, which is 570 real vendor requests
        a day no longer spent re-deriving what was already written down.
  - [x] **The nightly budget could not cover the universe** (muffin-ingest#30). Measured: 200
        securities in 244 s -> 1.22 s each -> **3.9 hours** for 11,446, against a `budget_seconds`
        of one hour. Not a slow run but a FALSE CLAIM: a day-partitioned asset IS the answer to
        "did the collection run on Tuesday?", and a run that stops with 9,000 subjects unasked
        materialises the partition anyway. Raised to five hours, pinned as ARITHMETIC so a growing
        universe fails the test rather than quietly invalidating the claim, plus
        `every_askable_security_was_asked` (WARN) to surface it where an operator looks.
  - [x] **THE DUAL-RUN WINDOW IS SKIPPED, DELIBERATELY** (decided with the user 2026-09-11). Seven
        days of comparing against `market.performance` would mostly re-measure what the parity work
        already established — that the old table holds intraday captures (SCCO reconciles exactly to
        a mid-session 197.00) and in one case the next day's close. It is replaced by ONE FULL PASS
        AT FULL COVERAGE through the gates that already exist. The ordering is load-bearing: old
        resources off before D2 freezes the app's data; D2 before the load finishes loses securities
        from the chart.
        **2026-11-29 audit:** Done as decided (2026-09-11).
  - [x] **The full history load** — running 2026-09-11 as a bounded driver on the node (windows of
        25 from Dagster's own partition order, launched two at a time, stopping on a 10 GB floor or
        a stall). 12,016 partitions registered in 0.9 s and read back in 0.04 s, which settles the
        design's open risk about partition-set cost. Measured: ~25 securities per ~65 s and
        **158.9 bytes a row**, so the universe is ~11 GB against 67 GB free and roughly 8 hours.
        TWO DEFECTS IT FOUND. `multi_run` groups CONTIGUOUS partitions, so a backfill over a
        scattered key list became **one run per partition** — and each carried a
        `partition_key_range` whose start equalled its end, which `_by_partition` called a range and
        the I/O manager called a single partition (`'str' object has no attribute 'get'`). And the
        driver's own resumability had the head-of-line stall this repo has recorded six times: a
        window was outstanding while any security in it lacked deep history, so one the provider has
        nothing for re-fetched its twenty-four neighbours every round — two rounds wrote the same
        139,7xx rows. Fixed by asking Dagster what it has MATERIALISED, which means "we asked and
        stored whatever came back, including nothing".
        **2026-11-29 audit:** Done before D2 (2026-09-12).
  - [x] **D2's serving views measured as `anon` ahead of the cutover** (design §8.6). A shared CTE
        made the candidate `price_series` take **23.9 s** for one symbol's daily and time out for
        weekly — a CTE referenced TWICE is materialised, so all 17 M rows joined before either
        arm's filter applied. Each arm on the base tables: **13 ms / 13 ms**, and **4 ms** for the
        400-day range the chart actually sends.
        **I first blamed the weekly `distinct on` and wrote `price_bar_weekly` up as a
        prerequisite. That was wrong** — I took the cause from the design's own prediction rather
        than from the measurement. The matview is not needed for D2; it stays available as a
        rendering optimisation. The numbers are at 17 M rows and the load ends near 70 M, so D2
        re-times them at full size rather than assuming they stay flat.
  - [x] **The whole D2 rehearsed in a rolled-back transaction** (design §8.7). `price_series` is a
        VIEW and independent; **`performance` is a TABLE** whose `cascade` takes
        `country_sector_performance`, `coverage_current`, `data_defect`, `pending_performance` and
        `security_facet_status` — captured with `pg_get_viewdef` first, because the cascade does not
        give them back, and all rebuilt with 0 missing. As `anon`: 21 ms / 89 ms / 15 ms / 1 ms.
        **AND THE `performance` CONVERSION CANNOT SHIP BEFORE THE OLD RESOURCES ARE OFF** — five of
        them `upsert` into it and a view without an `INSTEAD OF` trigger rejects an insert. The
        conversion and `cron_resource.enabled = false` are ONE migration, not two steps.
  - [x] **`default_automation_condition_sensor` IS STOPPED, so the derived layer never refreshes.**
        Found 2026-09-11 by asking why `security_return` still held 96 securities after the load
        had written 20 M rows: `AUTO-MATERIALIZE runs ever: 0` against 48 daemon ticks, all of them
        from the two standard sensors. `AutomationCondition.eager()` is evaluated by an
        automatically-created sensor that Dagster ships **STOPPED**, so the condition the design
        relies on to replace the old cron choreography does nothing at all.
        **It must NOT be started during the load** — `price_bar_history` materialises 25 partitions
        a minute and each would request a whole-universe returns computation. It is declared
        explicitly and started as part of the cutover, not clicked in a UI where the next rebuild
        forgets it.
        **2026-11-29 audit:** Done: started at the cutover; `security_return` fires eagerly since 2026-09-18.
  - [x] **The three schedules ship STOPPED** (`daily_prices`, `daily_fx`, `daily_indices`) and are
        started at cutover. Deliberate — a schedule spending the provider budget on numbers nobody
        had compared was the wrong default — but it is a step, and nothing refreshes without it.
        **2026-11-29 audit:** Done: started at the cutover; `daily_prices` was later replaced by `nightly_prices` (2026-09-20).
- [x] **D2 — cutover**, gated on the load rather than on the code. **CORRECTED**: the app reads
      `supabase.schema('market').from('price_series')` and `.from('performance')` and **nothing in
      `muffin-ui` reads an `api` schema**, so landing `api.*` would need a UI release — the opposite
      of what the design said. The cutover that needs no release is a REDEFINITION IN PLACE of
      `market.price_series` and `market.performance` over the new tables. `price_series` serves
      11,770 symbols today against 120 when the load started, so the number is the gate.
      **2026-11-29 audit:** Done 2026-09-12 (CLAUDE.md, "The D2 serving cutover").
- [x] Rides with Phase 3: drop `market.prices`, the four `market.security` price columns, the old
      `pending_*` views, the `index.ts` handlers.
      **2026-11-29 audit:** Done: `market.prices` and the price `pending_*` views are gone (2026-11-29). The remaining legacy columns are [the retired-families note](docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md).
- [ ] `muffin-ui` PR: full-range daily charts, currency-labelled prices, volume.
      **2026-11-29 audit:** 2026-11-29: the currency labels shipped in muffin-ui#137 (2026-10-17). Full-range daily charts and volume are not yet checked against the app.

### Phase 3 — universe and symbology — BOTH LANES LIVE (discovery 2026-09-21, symbology 2026-09-24)

Spec: [docs/specs/2026-09-20-turning-the-universe-lanes-on.md](docs/specs/2026-09-20-turning-the-universe-lanes-on.md).
Steps 4, 5 and step 6's first half merged 2026-09-12..13 and deployed 09-17 — and **every standard
sensor ships STOPPED**, so measured 2026-09-20 the discovery and symbology assets have ZERO
materializations, `market.venue_listing` and `market.identifier_probe` are empty, and
`market.untracked_listing` — re-pointed onto `venue_listing` by migration `20260913100000` —
returns **0 rows** against `exchange_listing`'s 148,782. The Markets search has been dead since the
09-17 deploy and nothing reported it.

- [x] **The venue sweep lost the pages it was resuming, and nothing said a venue was unfinished**
      (muffin-ingest#58, merged, NOT yet rolled). `_sweep_venue` returns only the current run's
      pages against a manager that replaces, so a backfill of a half-swept venue kept the tail —
      while `_last_cursor`'s docstring claimed the file was "REBUILT … with every page fetched
      since the beginning". Now `merge_on=["exch_code", "cursor_from"]`, a fresh walk marks the
      partition `Complete` and replaces (OpenFIGI has no as-of, so a refresh is a re-walk), and
      `venue_sweep_reached_its_last_page` NAMES the venues to re-materialise — resuming was always
      meant to be an operator backfill, it just could not be aimed.
- [x] **The ladder was seeding, and deleting from, the price lane's grid** (muffin-ingest#59).
      `defs/symbology` imported `security_partitions` and re-asked a stale miss by DELETING the
      security's partition — the state `nightly_prices` walks. Its population was
      `is_tradeable = false`: 23,341 securities, **15,159 of them bonds**. Now its own
      `symbology_subject` set, per-rung populations (5,697 / 1,618 measured), and
      `missing() | (cron & ReAskAfter)` which never mutates the grid. Measured on 1.13.22:
      `on_missing()` requests 0 of 2 partitions already in the grid, so it is the wrong rule for a
      lane being switched on; a custom `AutomationCondition` works and a sensor cannot express the
      re-ask without turning ten OpenFIGI jobs per request into one.
- [x] **Three alerts shared one wrong summary** (muffin-deployment#383, merged, deploy pending
      alongside #384),
      the worst being "market-verify has not run" arriving as "N backlog(s) have not moved in 24
      hours". The GAUGES drift the old plan carried was already fixed.
- [x] **Both lanes proven LOCALLY on real provider bytes, and it found three more defects**
      (muffin-ingest#60, #61, #62). The sweep resumed from its own cursor (page 5, not page 0), the
      merge took the partition file 5 -> 10 rows, a run refused on its first request kept all 10,
      and 10 pages became **1,000 rows in `venue_listing`** -> `untracked_listing` returning 1,000
      where production returns 0. The ladder resolved SAP to `SAPGF` as a ticker and `SAP.DE` as a
      provider symbol — two correct answers to two different questions. #60: the parser emitted
      `security_type_detail` and no table has it, behind a test that passed when the key was
      ABSENT. #61: `SWEEP_PACING` was calibrated to 25 req/min and the allowance is **~5**, so the
      lane paid a 429 every run — a full 59-venue pass is **~5 hours**, not the ~62 minutes the
      spec estimated. #62: the ladder counted rows built, not rows written.
- [x] **Rolled, one venue proven LIVE, and the two discovery sensors turned on** — 2026-09-21,
      muffin-ingest#66. AU swept 22 pages, last `cursor_at` null, the check PASSED, and the first
      rows this lane has ever written: `venue_listing` **2,115** and `market.untracked_listing`
      **1,864** — off zero for the first time since the 09-17 deploy. The `ingest_rw` grant and its
      RLS policy held on that first real write. **The gap against the old directory is fully
      explained**: old AU held 2,761 = 2,134 Common Stock + 540 Mutual Fund + 87 Depositary
      Receipt, and the sweep asks only for Common Stock; of the 2,134, **19 are delistings and 0
      FIGIs are new**. Sensors: measured before the PR, `dynamic_partitions` held ONE
      `exchange_sweep` key, so a backfill had nothing to select; after the roll the two add-only
      sensors seeded **59 venues and 74 N-PORT filings and materialised nothing**.
- [x] **All 59 venues swept and published — 2026-09-21.** `venue_sweep_reached_its_last_page`
      PASSES (59 venues, 1,028 pages, 0 unfinished), `venue_listing` **99,459** rows,
      `market.untracked_listing` **0 -> 84,220** = 98.6% of the old table's 100,923 common stocks,
      the rest delisting turnover, plus 59 FIGIs it never had. Anon latency re-measured after the
      base grew from 0 rows: 107 ms name / 14 ms symbol, best of three. Note CLOSED except the
      deployed Markets search, which nobody has loaded yet —
      docs/deferred/2026-09-20-the-venue-sweep-is-what-refills-untracked-listing.md
- [x] **The OpenFIGI key was in the container's environment and never sent** (muffin-ingest#67).
      Every OpenFIGI budget this repo measured was the anonymous one, measured while holding a
      key. Keyed: `/v3/filter` sustains 0.3 s where anonymous refused request 6 at 2.5 s, and
      `/v3/mapping` takes 100 jobs where anonymous 413s at 11. The backfill went from 39 venues in
      58 minutes to 56 in ~5.
- [x] **FIXED 2026-09-22 (muffin-ingest#69): `SWEEP_PACING_KEYED` is 3 s.** Walking a 44-page venue
      UNTIL REFUSED: 1.0 s and 2.0 s both refused at page 21, 3.0 s ran all 44 — a ~20-request
      bucket refilling at 17-25 a minute. Original:
- [x] ~~**`SWEEP_PACING_KEYED = 0.3 s` is too fast to sustain and should be ~2-3 s.**~~ Measured on
      the US sweep: `openfigi throttled US after 20 pages`, then `after 0 pages` on the pass
      relaunched immediately, so passes alternate 20/0. It shipped on a 15-page probe that sat
      just under the cliff. The lane behaves correctly throughout — this is a wrong constant, not
      a defect.
- [x] **FIXED AND LIVE 2026-09-22 (muffin-ingest#69 + muffin-deployment#385).** `Invalid key` is
      ours and raises; `There was an error while processing this request.` is theirs and is re-asked
      once with `X-Muffin-Cache-Bypass: 1`, which nginx maps to `proxy_cache_bypass` — it stores the
      fresh answer OVER the poisoned entry. Verified in the running http-cache config. Original:
- [x] ~~**An OpenFIGI error arrives as HTTP 200 and is cached for 90 days.**~~ Two venues failed twice
      identically on a cached `{"error":"There was an error while processing this request."}`;
      purged by hand, 2 of 1,582 OpenFIGI entries. The first scan reported 0 of 268,314 because
      the bodies are gzipped and the check matched `Content-Encoding` with a capital C while nginx
      stores headers lowercase. Also fix `parse_filter`, which calls every 200-with-error "a shape
      problem in OUR request" — measured false —
      docs/deferred/2026-09-21-an-error-wearing-a-200-is-cached-for-90-days.md
- [x] **DECIDED 2026-09-22 (the user: after the sweep, OpenFIGI rungs first) and LIVE 2026-09-24.**
      Turning it on took five PRs, because the lane had never run: #70 switched the two mapping
      rungs on (the Yahoo rung stays an operator backfill on purpose) and stopped recording a
      skipped question as a miss; #71 let the adopting step fire without the unautomated rung;
      #73 found that the rungs' condition had never reached the daemon at all (a Python subclass
      is not serialisable — 6,984 partitions seeded, 1,807 ticks, nothing requested) and moved it
      to a code-location sensor; #75 stopped one Paris listing claimed by Worldline's two
      securities from failing a whole batch; #76 declared the two history sensors RUNNING in code.
      Rung backfill `bkcixkyu` succeeded in one pass. Original:
- [x] ~~**DECIDE: turn `new_symbols_needed` on.**~~ Deliberately left STOPPED by #66 while the two
      discovery sensors went RUNNING, and the difference is the point: those two return
      `run_requests=[]` and only make work visible, whereas the symbology rungs carry
      `AutomationCondition.missing()` behind a RUNNING default automation sensor — so seeding that
      grid starts asking the provider immediately (~7,300 partitions over three rungs, ~730
      OpenFIGI mapping requests and ~1,618 Yahoo). That is a spend, and it shares the venue sweep's
      upstream allowance, so it should not start in the same window.
- [x] **RESOLVED 2026-09-21: the key already existed and was never sent** (muffin-ingest#67,
      above). Original:
- [x] ~~**DECIDE: an OpenFIGI API key.**~~ At the measured ~5 requests a minute a full venue sweep is
      ~209 minutes and the monthly refresh the same again, all serialised behind one pool. A key
      raises the allowance substantially; it is a credential decision, so it is the user's.
- [x] **Checked 2026-09-24: `weekly_registries` SUCCEEDED on 09-21** (run `1b6bd00b`).
      `security_cik` matched 10,388 SEC filers and updated 219 securities (`security.cik` set:
      3,738); `security_nse_filer` read 2,570 NSE equities and updated 0, the old function having
      already resolved them. The assets are named after their jobs; the tables they write are
      `market.security` (`cik`) and `market.security_filer` (`sec` 3,738, `nse` 628). Original:
- [x] ~~**Check the registries actually ran.**~~ `weekly_registries` next ticks Monday 2026-09-21; its
      one previous tick died in the exporter incident, and a schedule that has never succeeded
      looks identical to one that has not yet run. Read `security_cik` / `security_nse_filer`.
- [x] **RESOLVED 2026-09-21: the deploy could not authenticate to Cloudflare.** The replacement
      token is **account-owned** (`cfat_` prefix), which verifies at
      `/accounts/{id}/tokens/verify` (200) and answers **403 `9109`** at `/user/tokens/verify` by
      design — so the obvious verify call reports a working token as invalid. Secret updated,
      deploy green, #383 and #384 live. Original note:
- [x] ~~**BLOCKER 2026-09-21: the deploy cannot authenticate to Cloudflare.**~~ Terraform apply fails
      at REFRESH with `401 / code 10000 Authentication error` on every Cloudflare resource, before
      Ansible runs — so nothing has deployed since 2026-09-17 11:47, and #383 and #384 are merged
      and stranded. `CLOUDFLARE_API_TOKEN` was last set 2026-06-21 (three months); an expired TTL
      fits and is UNVERIFIED. Needs the user: the secret's value is not readable from CI. Note the
      ingest image roll is a separate SSH path and still works, which is why the discovery lane
      went live anyway — a green roll says nothing about a deploy —
      docs/deferred/2026-09-21-the-deploy-cannot-authenticate-to-cloudflare.md
- [x] **Dagster captured no step stdout or stderr at all — FIXED AND VERIFIED 2026-09-21.**
      After the deploy, a run writes `.out`/`.err`/`.complete` and the per-step `Errno 30` is
      gone. Original note:
- [x] ~~**Dagster captured no step stdout or stderr at all**~~ — every step logged
      `OSError: [Errno 30] Read-only file system: '/opt/dagster/home/storage'` and carried on,
      because `compute_logs` was unconfigured and `$DAGSTER_HOME` is read-only on purpose. Found
      2026-09-21 while reading the live sweep. Structured logging was unaffected, so the lanes
      looked instrumented; what was missing is the only channel that carries a failure nobody
      raised. muffin-deployment#384, needs a deploy —
      docs/deferred/2026-09-21-dagster-captures-no-step-stdout-or-stderr.md
- [x] **DONE 2026-09-24 — repaired and adopted in one backfill** (`txnczkep`, 6,984 partitions, 35
      runs, all SUCCESS, ~22 min, no provider call — it re-reads the stored rung files through the
      #77 ladder). After it: `symbol/hit` 0 -> **830**, misses on securities that hold a symbol
      759 -> **3** (the three false misses from 09-22's first runs, which no rung re-asks and #77's
      `STALE_MISSES` now ignores), all 6,984 partitions adopted, securities missing a yfinance
      symbol 762 -> **692**, `collapsed 0`, 4 listings held elsewhere, 0 ambiguous. Original:
- [x] ~~**Backfill the symbology partitions whose runs failed.**~~ A failed `eager()` request counts as
      handled and is never re-requested, so the 200 partitions of `d30fad7a` (the WLN.PA defect,
      fixed by #75) and the 200 of `6c99d13c` (killed by the #75 roll) stay unadopted until
      someone backfills them. Select by state, not by run: rungs materialised, `security_symbology`
      not.
- [x] **Every locally-resolved symbol was recorded as a MISS** — FIXED, ROLLED AND REPAIRED 2026-09-24 (see the backfill above). 759 on 2026-09-24, 0 symbol
      hits. Two writers for one probe key, and the writer keeps the last. muffin-ingest#77 puts the
      local rung on the ladder and makes `STALE_MISSES` return only subjects still missing the
      evidence (6,391 -> 5,634), so the 30-day re-ask cannot loop. After the roll, a
      `security_symbology` backfill re-derives every probe from the stored rung files (no provider
      call) and repairs the 759 — the same backfill as the 400 failed partitions above.
- [x] **The roll fails the runs it kills — muffin-deployment#387, merged 2026-09-24.** Driven on
      production with inert ids before merging (a finished run left alone, a missing id reported).
      Original: `muffin-roll-ingest.sh` warns `N run(s) in flight`
      and moves on; the killed run stays `STARTED` and, with `granularity: run`, holds its pool
      slot for ever. Run monitoring cannot catch it: `DefaultRunLauncher` does not support worker
      health checks. Record the in-flight run ids before the update and `report_run_failed` the
      ones still `STARTED` once the new location has loaded.
- [ ] **check 2026-10-02 — the nightly price sweep resumes after the last key the previous night
      asked for. DECIDED (option B) and shipped 2026-09-25 in muffin-ingest#78.** The slice used to
      be `(day × 2500) mod N`, so ONE added security re-mapped every future slice: on 09-25 N went
      12,267 -> 12,268 and the whole night re-swept securities from 09-23/24 while 6,056 sat 8-14
      days stale. Each run now carries `muffin/sweep_night` + `muffin/sweep_last`, read back from
      run storage. A deployed dry run of 09-26 gives 100 runs from 4800. Done when a week of nights
      shows none re-sweeping the previous one —
      docs/deferred/2026-09-25-the-price-sweep-rotation-jumps-when-the-universe-grows.md
- [x] **check 2026-10-02 — each extension re-reads a trailing week (`REREAD = 7 days`). DECIDED
      and shipped 2026-09-25 in muffin-ingest#78.** A day the provider filled after we had passed
      it used to be re-read only by accident of cohort membership: Yahoo's 09-22 bar was still
      `null` for KO, CZR, EMBC and PRAA two days on. Bytes, not requests: the vendor is asked once
      per ticker whatever the range. Check that those four hold a 09-22 bar once the sweep has
      reached them again. Spec: docs/specs/2026-09-25-the-nightly-lanes.md
      **2026-11-29 audit:** Done 2026-10-07: KO, CZR, EMBC and PRAA hold their 09-22 bar (CLAUDE.md, "The nightly lanes").
- [x] **2026-09-25 — the boot volume is 95 GB and `/` has 58 GB free (was 5.3 GB, 89%).** The
      user chose to grow it rather than move containerd's root. muffin-deployment#389:
      - `boot_volume_size_in_gbs = 95`, resized IN PLACE. A branch `mode=plan` showed `"47" -> "95"`
        with 0 to destroy, and OCI took 25 s with no reboot.
      - A new first pre_task (rescan, `growpart`, `resize2fs`, online and idempotent) grew
        `/dev/sda1` to 91 GB.
      - 95 + 100 GB data = 195 of the 200 GB Always Free allowance, so this is the last grow;
        next time is the containerd-root move.
      - The prune job stays: dangling images still accumulate, just with ten times the room.
- [x] **2026-09-25 — the app no longer calls `market-refresh` for resources D2 retired.**
      Verified live: 0 `refresh_run` rows for them from 22:09 to 22:48 UTC across page loads, and
      none of the names left in the served bundle.
      - muffin-deployment#389: the function answers **410** for all ten, naming the replacing lane,
        before the admin gate. Probed live 22:08 UTC: `fx-rates`, `instrument-performance` and a
        bare request all got 410; `instrument-profile` still got 403.
      - muffin-ui#133: the four hooks no longer auto-refresh, and the sector, country and group
        pages have no Refresh button.
      - `security-refresh` lost a returns step that upserted into a view.
      - Note CLOSED —
      docs/deferred/2026-09-25-the-app-still-refreshes-retired-resources.md
- [x] **2026-09-25 — the sector page lists stocks again**, checked in the browser: "Stocks ·
      weights from XLK", NVDA 14.65%, AAPL 12.85%, MSFT 8.38%. It had been empty for about two weeks:
      `sector_constituents` answered `57014` (14.2 s against anon's 3 s), because a per-constituent
      lateral re-ran `fund_holding_current`'s per-fund aggregate 1,691 times.
      - muffin-deployment#391 computes the weights once. As anon, the IT page now takes 249 ms and a
        country drill-down 144 ms, with rows identical to the old view.
      - It also fixed `data_defect`, which reads the view whole: **53 s -> 0.68 s**. The 09-12 guess
        that `performance` made it slow was wrong.
      - The page's two queries are now in the anon latency guard, which had no probe for it.
- [ ] **DECIDED 2026-09-26 (the user): drop the post-deploy backup seed** — muffin-deployment#392.
      Every deploy ended with a full pg_dump, and 7 of 20 guarded anon reads returned `57014` for
      ~4.5 min while it ran. The 03:00 UTC nightly is the backup. Done when a deploy is followed by no
      dump and the latency guard passes straight after it —
      docs/deferred/2026-09-25-every-deploy-runs-a-full-backup.md
- [x] **2026-09-25 — the Markets search works end to end, checked in the browser.** "Hollywood Bowl"
      returns "Listed, not tracked yet · BOWL.L · HOLLYWOOD BOWL GROUP PLC · LN" from
      `untracked_listing` (84,201 rows), with the Frankfurt duplicate `2H4.DE` folded away by the
      view's name dedupe. The regression the discovery lane was built to close is closed in the app,
      not just in the table.
- [ ] **The remainder of Phase 3 — planned 2026-09-26.**
      Spec: [docs/specs/2026-09-26-finishing-the-universe-family.md](docs/specs/2026-09-26-finishing-the-universe-family.md).
      The user's decisions: identity is the OpenFIGI share class (`(kind, value)` kept, surrogate
      key dropped); capped weekly promotion waves (a full price pass within 7 nights, ~5,000 more
      today); classification and the symbol map move to Dagster; a rebuilt database must work; no
      backup at deploy time. Measured the same day, and not just cleanup:
      - [x] **Stage 0a — muffin-deployment#392, deployed and VERIFIED 2026-09-26.** Dagster adopted
            symbols without clearing symbol-keyed caches, so 409 of 826 adopted securities sat out of
            other families' backlogs. A trigger on `security_provider_symbol` now calls
            `clear_symbol_caches`; the one-shot ran at 21:09 UTC and the 409 re-count is **0**. No
            backup ran at deploy time.
      - [x] **Stage 0b — muffin-deployment#393, deployed and VERIFIED 2026-09-26.** The P/E/P/S/P/B
            charts had been frozen since 09-11 on the retired `security_price`. AAPL's newest P/E
            point is now 09-18, its newest `price_bar`. All 20 anon probes pass, P/E 832-906 ms.
            SAP.DE's P/E is empty for a reason that predates this: only annual metrics.
            **Still to do: look at a stock page's valuation chart in the browser** (needs the user's
            Cloudflare Access sign-in).
      - [x] Stage 1 — parity gates (debt terms, lookup codes, the "funds ingested" readers), then
            retire the ten universe resources and delete the twenty Phase 2/3 handlers, the ten
            `pending_*` views and their guards; `security_price_span` replaces the retired history
            columns.
            - [x] **1a — VERIFIED 2026-09-26.** The live check found the N-PORT lane had NEVER RUN
                  (zero materialisations: the sensor only made filings visible). Its first real
                  run then failed three ways, each fixed and mutation-proven: the cache location
                  proxied to the wrong host (muffin-ingest#85), a held LEI got a second issuer row
                  (#86), and a read UUID broke `json.dumps` (#87); #84 makes the lane run itself.
                  AGG then matched the edge exactly (holdings checksum identical; debt terms zero
                  differences in all five fields against the 03:00 backup — 2,120 zero coupons
                  differ only as `0` vs `0.0`). All 78 filings ran: 70 funds identical to the edge,
                  4 (EMB, ICLN, IEUR, TIP) ahead of it by 10,103 rows.
            - [x] **1b — muffin-deployment#395, deployed and VERIFIED 2026-09-26.** Ten resources
                  retired: rotation rows disabled, `muffin-promote` unscheduled, each answers 410
                  naming its lane (checked as anon), `tracked_fund_latest` reads 74.
            - [x] 1c delete the dead handlers and views — after 1b has run clean for 3 days
                  (2026-09-29). **Clean, checked 2026-09-30**: no `refresh_run` row for any of the ten
                  since the 410 probes at 09-26 23:15, `muffin-promote` unscheduled, rows disabled.
                  **muffin-deployment#397 merged and deployed 2026-09-30**: the twenty retired
                  handlers, their modules (`ingest`, `edgar`, `figi`, `yahoo`, `exchanges`,
                  `symbol-repair`, the FX half of `fx.ts`) and the `RESOURCES` registry are gone
                  (`index.ts` 7,936 → 5,718 lines); a request naming no resource is a 400; the ten
                  family `pending_*` views dropped (nothing depended on them); `clear_symbol_caches`
                  stops clearing the four retired price caches. The columns and tables left behind are
                  dropped at the contract step, on or after 2026-10-12 —
                  docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md.
            - [x] 1d `security_price_span`. **Built 2026-10-03:** muffin-deployment#399 (the table and
                  `derive_security_price_span(uuid[])`, mutation-proven 10 of 11) and muffin-ingest#90
                  (the asset, a cursor over `price_bar_history` materialisations, 7 of 7). **#399
                  deployed 09:56; #90 rolled 14:19** (d163b35, digest `97114488`). **Bootstrap 14:33,
                  run `15e14e4c`, about a minute:** 12,323 securities asked (every materialised
                  history partition), 12,323 written, 258 with no bars, newest bar 10-02. Among
                  equities the span covers 12,065, against the retired markers' 11,751 (price) and
                  2,885 (daily). **muffin-deployment#407 merged:** both facets read it
                  (mutation-proven 4 of 4). **Deployed and VERIFIED 15:04:** the coverage sample
                  for equities reads price history 12,065 and daily history 12,065, against
                  11,751 and 2,885 at 14:30.
            **2026-11-29 audit:** Done: its children are closed, and none of the ten universe `pending_*` views remains (2026-11-29: only `pending_metrics`, `pending_ttm`, `pending_segment_alias`, `pending_wikidata`).
      - [ ] Stage 2 — share class for every equity (~125 OpenFIGI requests), `security_listing`
            derived from the directory, `market.listing` as a compatibility view, `untracked_listing`
            at share-class grain, `symbol_security` refreshed by Dagster.
            - [x] 2a muffin-deployment#394, deployed 2026-09-26: the identifier kind,
                  `venue_listing.share_class_figi`, `market.security_listing`.
            - [x] **2b VERIFIED 2026-09-30.** muffin-ingest#82 live. The venue re-parse filled
                  `venue_listing.share_class_figi` (99,438 of 99,459 lines, 54,332 classes). Backfills
                  `nfyycefw` and `hzrneyul` ended with six runs killed by the 09-26 roll, all
                  re-executed `FROM_FAILURE` and succeeded. **Gate met: 12,325 of 12,515 equities with
                  an ISIN hold a class (98.5%)**; 166 misses; 3 classes held by another security.
            - [x] 2b-ii **muffin-deployment#396 deployed 2026-09-30**: `market.derive_security_listing()`
                  and `symbol_match_key`, mutation-proven 16 of 16 on a throwaway Postgres built like
                  CI's. On production, rolled back: 33,859 lines for 11,476 securities in 2.7 s;
                  primaries by symbol 10,227, legacy venue 972, home venue 16, none 261.
                  **muffin-ingest#88 and #89 merged and rolled 2026-10-03 09:15 UTC** (`bb11cae3`):
                  the `security_listing` asset (eager without the missing-deps gate, plus a 05:43 UTC
                  daily floor), `listing_covers_legacy`, the sweep check reporting a CAPPED venue,
                  and the price sweep's `not_askable` counter. First live run, by hand: 33,995 lines
                  for 11,529 securities, primaries by symbol 10,292, legacy venue 958, home venue 19,
                  none 260; a re-run wrote nothing. **`listing_covers_legacy` WARNs as predicted:
                  179 lost, 174 of them US** — the directory's cap, which blocks 2c.
                  `eager()` did NOT fire on the new asset by itself: `since_last_handled` counts a
                  new asset's initial evaluation as handled, so `newly_missing` cancelled against it.
            - [x] 2c — the swap. **Re-measured 2026-10-04 after the directory's first pass:**
                  `listing_covers_legacy` lost 179 -> 36, legacy-only 295, so the gate (lost == 0)
                  will not pass on its own. Two decisions are the user's before it is built: what a
                  security with derived lines but no derived primary keeps (the 36; mostly a home line
                  that delisted), and how the edge's `writeCurrencyFor` keeps updating a listing's
                  currency once `market.listing` is a view (it updates by
                  `(security_id, provider_symbol)`, and a union view rejects that).
                  **2026-12-27: done** with Phase 7-8 step 6. [Note](docs/deferred/2026-11-29-the-listing-swap-waits-on-two-decisions.md).
            - [x] 2d — `symbol_security` refreshed by Dagster. **muffin-deployment#415 deployed
                  2026-10-04 17:21 and muffin-ingest#94 rolled 17:41**: `refresh_symbol_map()`
                  (EXECUTE to `ingest_rw` only), Track refreshes the map, `refresh_facets` no longer
                  does. First run by hand: 12,402 rows, 314 ms. Eager on its writers, plus a 05:47
                  UTC floor.
      - [ ] **2026-09-27 — the US directory stops at OpenFIGI's 15,000-result cap.** 15,000 of 20,096
            US listings, FIGI-ordered, so every US line newer than `BBG013JYT8V4` is missing (BRBR,
            LOAR, PSKY, SBET); 443 of 2,812 tracked US equities have no US line, 177 of the 182
            securities `listing_covers_legacy` would fail on. **Decide before 2c and Stage 4** —
            [docs/deferred/2026-09-27-the-us-directory-stops-at-15000.md](docs/deferred/2026-09-27-the-us-directory-stops-at-15000.md).
            **Decided 2026-10-04** (one partition per question, control tables, monthly refresh,
            delistings next): [spec](docs/specs/2026-10-04-the-venue-directory-asks-by-query.md).
            **Built:** muffin-deployment#412 (tables, view, bundle, the worker cannot edit them) and
            muffin-ingest#92 (the lane), both green. Building it found three more defects:
            - a monthly re-walk would have replayed http-cache's 90-day pages;
            - four queries a run let a refusal claim the unasked ones;
            - a partition-scoped check reported whichever query ran last.
            - [x] Deploy #412 after the 00:00 lanes, then merge and roll #92. Let the daemon
                  evaluate the new condition once before the 237 keys are added, then walk them
                  (~1,300 keyed requests, ~65 min). Read every counter.
                  **Done 2026-10-04:** #412 deployed 23:56 on 10-03; #92 and #93 rolled together at
                  09:47 (`cf620495`). The sensor added the keys 15 s before the condition's first
                  evaluation, so they counted as handled, as the spec warned. The first pass is
                  backfill `eaapxywk`, launched 09:48:43.
                  - [x] Read every counter when it ends. **Ended ~15:00 UTC: 237 walks and 208
                        filing runs, all SUCCESS, no failure.**
                  - [x] **No deploy until it ends**: the first deploy after a roll restarts Dagster.
            - [x] Verify US lines for BRBR, LOAR, PSKY, SBET, PLD, the TSM ADR and ET; re-run
                  `listing_covers_legacy`; anon latency on `untracked_listing`; the universe
                  dashboard. **Read 2026-10-04 (spec, "The first pass"):** all seven have a US line.
                  The US gap went 505 -> 151, of which 74 are tracked ETFs no query asks for, and
                  among equities 77 remain (41 OTC lines past the cap and odd ones, 36 blank legacy
                  symbols). `listing_covers_legacy` lost 179 -> 36, still failing: 2c decides.
                  Anon search 125-236 ms, never probed before, so muffin-deployment#417 adds it.
                  - [ ] The universe dashboard: lines by type, unfinished and capped queries.
                        **2026-11-29 audit:** [Stage 7 note](docs/deferred/2026-11-29-phase-3-stage-7-dashboards-docs-and-skills.md).
            - [x] Delete the 59 per-venue `exchange_sweep` keys before the 1 November tick, which
                  would otherwise fail on each (their raw files stay). **Deleted 2026-10-04 ~15:40;
                  237 keys left, 296 raw files on disk.**
            - [x] D4, delistings, as its own PR before Stage 4. **muffin-deployment#413 deployed
                  2026-10-04 09:39; muffin-ingest#93 rolled 09:47.** `absent_since` is set by
                  `mark_venue_absence` from the daily `venue_listing_absence` (05:41 UTC). A walk
                  vouches only for what it could see. Only a newer sighting clears a mark. A walk
                  stage 2 has not filed is not judged. Proven by 13 SQL variants and 9 asset
                  mutations.
                  - [x] After the first pass: run the mark by hand and read `marked`, `refused` and
                        `not_yet_filed`. Expect roughly the ~1,464 lines the 09-21 load found gone.
                        **Run 15:02: 292 marked, 0 refused/unfinished/unfiled.** The ~1,464 compared
                        the OLD table with the 09-21 walk and were never in `venue_listing`. 262 marks
                        agree with OpenFIGI's own listing status (checked with
                        `includeUnlistedEquities`). 30 are US lines that only stale Arca lines named,
                        marked only because `US.arca` walked first.
                  - [ ] **2026-10-04 — a stale NYSE Arca line keeps a US line listed.** 0.7% of Arca's
                        in-window composites are gone from `US.common`. In-window marks depend on walk
                        order, and ~10 past the cap are never marked.
                        [Note](docs/deferred/2026-10-04-a-stale-arca-line-keeps-a-us-line-listed.md).
                        Decide before the 1 November refresh.
                        **Decided 2026-10-25 (the user):** record who saw a line (`venue_seen_at`) before the 1 November
                        refresh, then Nasdaq Trader's daily symbol files as a second source before
                        promotion opens on the US.
                        - [ ] **Option 1 built 2026-10-25:** muffin-deployment#465 (column, rule, trigger, fill)
                              and muffin-ingest#127 (stage 2 stamps it). Rolled back on production: refiling
                              Arca after the US walk clears 0 of the 51 marks, and judging again re-marks
                              exactly those 51. **Check after the 1 November refresh** (05:41 UTC
                              judgement): `cleared` and `marked` in `venue_listing_absence`, and the 30
                              in-window Arca lines still marked.
                              **Checked 2026-11-01:** the refresh walked all 237 queries 03:38-06:35
                              (`US.arca` 06:19, then `US.common` 06:27, the same order as 10-04) and
                              filed them by 07:08. The 06:49 judgement covered 162 windows: `marked`
                              337, `cleared` 0. All 51 in-window marked US lines are still marked
                              (Kirkland Lake, Whiting, Tufin, Paycor, Redfin, CureVac, CyberArk among
                              them). Their `last_seen_at` moved to 11-01 from the Arca walk while
                              `venue_seen_at` stays empty, which is the alias sighting that used to be
                              able to clear a mark. The other 75 windows were filed after 06:49, so the
                              11-02 judgement covers them; read it then.
                              **2026-11-29 audit:** the 11-02 judgement was never read. Today 31 US
                              lines seen only through Arca since 10-30 are marked and 27 are not;
                              read them against the rule before closing ([the note](docs/deferred/2026-10-04-a-stale-arca-line-keeps-a-us-line-listed.md)).
                        - [ ] Option 2 (Nasdaq Trader as a second source) before promotion opens on the US.
                              **2026-11-29 audit:** [the stale-Arca note](docs/deferred/2026-10-04-a-stale-arca-line-keeps-a-us-line-listed.md).
            - [ ] **Docker Desktop's API stopped answering on this Mac on 2026-10-04** (backend up,
                  every call timed out for 10+ minutes), so the local Postgres harness could not
                  run. Restarting it is the user's call.
                  **2026-11-29 audit:** Local tooling, not pipeline work; the node replays stand in (`muffin-schema-change`, `dagster-pipeline-local-test`). The user's call.
      - [x] **2026-09-26 — muffin-ingest#83 (rolled): the adopting step was requested in fragments.**
            `security_symbology` sat on the default automation sensor, apart from its rungs, so
            `will_be_requested()` could not see them and each tick requested a scattered subset:
            ~420 runs queued for 5,512 subjects (cancelled by hand, replaced by one 28-run
            backfill). #83 evaluates it with its rungs. Roll outside the 00:00 lanes.
      - [x] **2026-09-26 — a deploy rolls the ingest image implicitly** —
            [docs/deferred/2026-09-26-a-deploy-rolls-the-ingest-image.md](docs/deferred/2026-09-26-a-deploy-rolls-the-ingest-image.md).
            **Done 2026-11-01:** the deploy of muffin-deployment#483 (20:16-20:27 UTC) ran after
            muffin-ingest#157's image became `:latest` (`e3a9c506…`, 20:18) and left all three
            services on the pinned `f50680d4…`, containers started 19:26. The merge rule is retired.
            **Decided 2026-10-11: pin the digest** (Phase 4 decision 19): muffin-deployment#431,
            merged. The roll half is live: the 2026-10-11 09:56 roll pinned all three services to
            `muffin-ingest:latest@sha256:b4cc…`. The deploy half (Ansible keeps the pinned image)
            ships with the next deploy. Until then, merge an ingest PR only when about to roll it.
            - [x] After the next deploy: check that two deploys in a row leave the three Dagster
                  tasks untouched (`docker service ps`, `State.StartedAt`). **Observed 2026-10-16/17.**
                  The 10-16 18:56 deploy kept the pinned digest, but it still replaced the code
                  location's task: the roll had re-sorted its mounts by source path. The 19:06
                  deploy replaced nothing. muffin-deployment#436 lists the mounts in sorted order
                  and checks it in CI. After the 10-17 14:29 roll, the 14:35 deploy replaced no
                  Dagster task.
            - [x] Not yet seen: a deploy run between an ingest merge and its roll. Keep the rule
                  until one leaves the three services unchanged.
                  **2026-11-29 audit:** Done 2026-11-01: the rule is retired (CLAUDE.md, "A deploy rolls the ingest image").
            **Wider than written (2026-10-03):** the first deploy after ANY roll restarts all three
            Dagster services, even with an unchanged image, because the roll leaves a spec the deploy
            does not reproduce. The #398 deploy did this at 09:40 and failed Yahoo slice 3's backfill
            (303 runs cancelled). muffin-deployment#401 makes a backfill survive a code-location
            restart. Rule: land queued deploys before a roll, not after.
      - [ ] Stage 3 — the price lane's dead verdict becomes an `identifier_probe` miss, the symbology
            lane repairs it, the ledger and the stopped day lane go, `run_monitoring` catches dead
            runs.
            - [x] 3a — the ledger leaves. **muffin-deployment#416 deployed 2026-10-04 18:01** (the
                  ledger's 274 live absences carried into `identifier_probe`, each expiring when the
                  ledger said; nine mutations caught). **muffin-ingest#95 rolled 18:11**: dead/live
                  verdicts as `yfinance` probes, askable skips a miss only while its symbol stands,
                  `security_return` retracts what it withholds, the day lane and the ledger deleted,
                  `heartbeat` replaces `ledger_heartbeat` (first run 203 ms). Building it found the
                  staleness check had no test and lost its constants with every test green.
                  - [x] Read the first night (2026-10-05): runs, counters, `yfinance` probes, no
                        `ingest.*` activity, `security_return`'s `withheld`/`retracted`. **All
                        passed** (spec, "The first night without the ledger"): 100/100 runs, 2,500 =
                        2,459 answered + 41 not askable, 2,459 hits and no new miss, `ingest.*`
                        untouched, `security_return` withheld 48 and retracted 59.
                  - [x] Drop the `ingest` schema on or after 2026-10-18:
                        [note](docs/deferred/2026-10-04-drop-the-ingest-schema.md).
                        **2026-11-29 audit: OVERDUE.** The schema still exists. Proofs held
                        (writes identical to 10-04, `seq_scan` +55 = the nightly dump); four ledger
                        tests also had to go. **muffin-deployment#567** (node replay clean, 138
                        tests). **Deployed 2026-11-29 02:45 UTC:** migration applied, no `ingest`
                        namespace left, Dagster's services not restarted.
            - [x] **A symbol change restarts the price history** (muffin-ingest#99, 3b's
                  prerequisite). Found 2026-10-04: 69 history partitions held two asked symbols
                  (`GELYF` then `0175.HK`, `SPASF` then `S58.SI`), because the extension read only
                  the newest date, and 95 securities held 5,097 bars on dates their raw history
                  lacks (HK home lines carrying OTC dollar bars on HK holidays). Stage 1 reloads a
                  history asked with another symbol; stage 2 retracts bars inside the raw range
                  that raw lacks. Proven on a throwaway Postgres (5 SQL mutations caught); worst
                  case on production 0.93 s warm / 4.85 s cold. Roll after the 10-05 lanes, then a
                  live tiny subset of the 69.
                  - [x] **Rolled 2026-10-05 04:56 UTC** (maintenance run 37265633728). Live
                        subset, Geely and SATS (backfill `swuoaedl`, runs 136953da and c4befb4e,
                        07:13): each restarted (`restarting_history` 1, full load, file replaced).
                        Raw now holds one listing (`0175.HK` from 2005-09-29, `S58.SI` from
                        2000-01-03), and `price_bar` starts on the same days: 0 bars inside the raw
                        range missing from raw, 0 before it, `retracted` 223 and 113. The one raw row
                        not published is today's unfinished bar.
                  - [x] **Decided 2026-10-06: own the Yahoo fetch** (spec first). Nothing reads the currency of the line we price, and the ratio
                        view serves `security.currency_code` (an N-PORT holding or reporting
                        currency) as the quote currency. Served P/Es measured 2026-10-05: Kuwait
                        1,000× (fils as dinars), Tel Aviv 100× (agorot as shekels), Lenovo 7.85×,
                        Toronto 1.42×; ~83 of 3,689 P/E-capable securities. 58 of the 95 histories
                        #99 will reload get local prices under a USD label (Tencent among them).
                        Yahoo states it in `meta.currency`, which the openbb adapter drops —
                        [note](docs/deferred/2026-10-05-a-price-bar-s-currency-is-not-its-quote-currency.md).
                        - [x] **Spec written 2026-10-06, five decisions open**:
                              [spec](docs/specs/2026-10-06-the-price-lane-reads-the-quote-currency.md).
                              Measured: chart closes equal the stored ones to the cent, and owning
                              the fetch costs no requests. Yahoo's own label is wrong before a unit
                              change (`AMRM.TA` 96.6× on 05-18), and 32 subunit-sized breaks exist.
                              **Decided 2026-10-10 (Phase 4 decision 5) and built as Phase 4's
                              Stage 0**, tracked under Phase 4 step 3.
                  - [ ] The 37,123 bars BEFORE their raw history's first date are kept: some are
                        real history the provider stopped returning (AREN), some may be another
                        listing's. Re-measure after the reload —
                        [note](docs/deferred/2026-10-04-bars-before-a-raw-history-are-kept-unjudged.md).
            - [x] 3b — symbology repairs a dead symbol (`NEEDS_SYMBOL` takes a dead current
                  symbol; adoption may replace a dead one, never a live one). **muffin-ingest#100**
                  merged and **rolled 2026-10-05 10:31 UTC** (maintenance run 37296994095, image
                  `640d7433` -> `3873bed9`). 262 equities held a dead symbol (249 set by the retired
                  edge resources); 8 code and 13 SQL mutations caught. **Live subset** `yokgirsk`
                  (7 dead subjects, both rungs and stage 2): 7 runs SUCCESS (~22 s each); Yahoo
                  missed all 7 by ISIN; OpenFIGI repeated each dead spelling, so nothing was
                  proposed, except BDMS, where `BDMS-F.BK` became `BDMS/F.BK`. That is the same
                  Thai foreign-board line in Bloomberg notation, 404 on Yahoo in both spellings.
                  **Replay of stage 2 over the stored answers for the other 261:** 259 no proposal,
                  2 more notation churns (`3BBIF`, `BLA`). It repairs nothing real today, by
                  cause — [note](docs/deferred/2026-10-05-what-the-dead-symbol-repair-cannot-reach.md):
                  - [x] Read the first 03:00 re-ask (2026-10-06). `symbols_repaired` 2, exactly
                        the predicted notation churns (`3BBIF/F.BK`, `BLA/F.BK`), and no error. But
                        it was **254 runs of one subject each, not ~3**: the dead subjects are
                        scattered, and Dagster batches only contiguous keys. That held the `sql` pool
                        03:02-05:14.
                  - [x] **Decided 2026-10-06: spread by subject. Built in muffin-ingest#102, rolled
                        2026-10-06 21:12 UTC.** The wave is **5,332 at the 10-27 03:00 tick** (not
                        10-26). Spread over a 30-day cycle it is at most 224 a day, measured on
                        production's 6,104 open misses. The dead-symbol arm is not spread —
                        [note](docs/deferred/2026-10-06-a-scattered-re-ask-is-one-run-per-subject.md).
                        - [x] **2026-10-07 03:00, the first tick on the spread:** 2 runs of one
                              subject each, both SUCCESS, the pool free from 03:03. Exactly the
                              prediction: no stale miss is due (none is 30 days old yet), and the
                              dead arm held the night's two deaths (`TFFIF/F.BK`, `BLA/F.BK`, Thai
                              foreign boards; OpenFIGI repeated both spellings). Re-run forecast
                              unchanged: the stale arm first fires on 10-27.
                        - [x] **2026-10-27, after 03:00 UTC:** count that tick's runs (~167
                              predicted) and check the pool is free before 06:00 UTC.
                              **Checked 2026-10-27:** 170 runs for 171 subjects, all SUCCESS,
                              created 03:01 and finished by 04:30 (longest wait 5,148 s, longest
                              run 35 s); 174 probes, 1 symbol repaired, `collapsed 0`. They
                              interleaved with the company lane, which still ended at 05:49.
                  - [ ] **Decided 2026-10-25 (the user):** spelling candidates verified by Yahoo, and a dead home line
                        priced from its primary listing abroad; the Thai foreign boards (15) are
                        accepted as unpriceable. TPEx goes first. Was: provider-verified spelling candidates (`ANDINA-B.SN`, `EU.V`,
                        `DRUG.CN` answer), primary market abroad (Garmin `GRMN`, Coca-Cola HBC
                        `CCH.L`), Thai foreign boards (15) —
                        [note](docs/deferred/2026-10-05-what-the-dead-symbol-repair-cannot-reach.md).
                  - [x] **Built 2026-10-25/26:** muffin-deployment#467 (deployed) and muffin-ingest#129
                        (rolled 2026-10-26 18:33). Re-filed from raw (`yhohgrfk`): 1,424 Taiwanese lines
                        now `.TWO`, 1,097 `.TW`. 103 tracked securities held a dead `.TW` for a TPEx
                        line; their symbology re-derive from raw is backfill `dwbfiwqw`.
                        - [x] count the 103 on `.TWO` after `dwbfiwqw`, and their first price night.
                              **2026-10-27:** all 103 are on `.TWO`. The 10-27 night reached 36 of
                              them, and all 36 now hold histories (first bars 2007-12-27 to
                              2021-05-25, 3,959 bars on average). The other 67 come with the
                              rotation (~5 nights). No Taiwanese line has a bar for Monday 10-26 (443
                              on 10-23), which looks like a holiday (unconfirmed). Check again
                              2026-11-02: 103 of 103 with bars.
                              **Checked 2026-11-02: 103 of 103 `.TWO` lines hold bars**, all
                              within the last week (newest bar 10-28 to 10-30).
                        **Decided 2026-10-25 (the user):** a labelled-venue table, `market.exchange_label`
                        (`TT` / `Taipei Stock Exchange` → `.TWO`), then a re-derive from raw. Was: 100 of the 101 dead `.TW` symbols are TPEx lines, which Yahoo
                        spells `.TWO`; OpenFIGI files both markets under `TT`, but its answer's
                        label (`TT (Taipei Stock Exchange)`) is already in raw and stage 2 strips
                        it. Options in
                        [note](docs/deferred/2026-10-04-taiwan-s-tpex-lines-are-filed-under-tt.md).
                        **2026-11-29 audit:** Done: 103 of 103 `.TWO` securities hold a bar from the last ten days (2026-11-29).
            - [x] 3c — run monitoring. muffin-deployment#418 (`run_monitoring`, six-hour default)
                  and muffin-ingest#98 (per-job `dagster/max_runtime`: 300 s short jobs, 1,800 s a
                  price run), **live 2026-10-04 18:51** in one deploy (it pulled #98's image).
                  **Gate passed:** `security_return` with a 30 s limit was cancelled after 104 s,
                  "Exceeded maximum runtime of 30 seconds", nothing materialised. The case for it is
                  venue walk `d89bb306`, which hung for 26.8 hours on 2026-09-21.
      - [ ] Stage 4 — `promotion_wave`. **Built 2026-10-26:** muffin-deployment#469 (policy seeded
            paused, eight venues, `promotion_candidate`, `promotion_probe`, `promote_share_classes(p_figis,
            p_limit)`; 17 mutations caught) and muffin-ingest#132 (`promotion` family: weekly probe on
            `yfinance` at Monday 06:17 UTC, `eager()` wave on `sql`; 9 + 5 mutations caught). The
            candidate rule changed: **every line in one country**, because the first rule filed
            Tubacex as British and Bertrandt as Swiss in a rolled-back wave (9,036 candidates). And
            **Yahoo verifies each line** (decided by the user 2026-10-26: the directory offers delisted
            codes, buyback lines and Activision on SIX). Spec § "4: weekly waves Yahoo verifies".
            - [x] deploy #469 (19:00), roll #132 (20:00), unpause, live wave of five (`c1a8654d` →
                  `4eb5e801`): 6 requests, control priced, 2 promoted (EBRAINS 6599.T, &DO 3457.T,
                  filed JP with three identifiers), check passed (5 nights, 18 company runs a day).
            - [x] **Re-paused 2026-10-26 20:10, unpaused 22:10:** the three Korean candidates were
                  KOSDAQ (Yahoo `.KQ`) asked as `.KS`. Decided (the user): probe each spelling.
                  muffin-deployment#471 (`market.yahoo_spelling`, three-argument
                  `promote_share_classes`, the three rows deleted; 6 mutations) deployed 22:03;
                  muffin-ingest#133 rolled 22:08. Second live wave of five (`0ac5dc8b` →
                  `7f07f4cb`): 9 requests, control priced, **4 promoted, 3 as `.KQ`** (3A Logics,
                  3billion, 3S Korea) plus 4Cs HD (3726.T).
            - [x] **The fifth was recorded wrongly, and the rule is fixed:** Yahoo answered 4by4's
                  `389140.KS` with a `MUTUALFUND` shadow of its KOSDAQ line, and the probe moved on
                  only after `absent`. Measured over 30 KR candidates: the wrong suffix was `absent`
                  12 and a shadow 18 times, both directions. muffin-ingest#134 (move on after
                  `absent` or `not_equity`; `promotion.conclude`; 4 mutations; rolled 22:35) and
                  muffin-deployment#472 (withdraw the one `not_equity` row; deployed 22:33). Third
                  live wave, of three (`5646f55f` → `607bd013`): 6 requests, **3 promoted, 2 as
                  `.KQ`** (4by4 389140.KQ, A-Tech 071670.KQ, A-One Seimitsu 6156.T);
                  `security_listing` followed with 6 listings. Policy left unpaused for 11-02.
            - [x] **2026-10-27:** policy unpaused; `promotion_probe` 9 `priced`, no `not_equity`. The
                  nine are in the price grid (keys added 20:36-23:36 on 10-26) and have no bars yet.
                  That is by design: `new_securities_need_history` adds keys and requests nothing,
                  and the nightly rotation reaches them. Tonight's slice starts 1,468 keys before the
                  grid's end, so the 2026-10-28 night includes all nine. Check 10-28: nine with
                  bars, then `security_return`.
                  **Checked 2026-10-30 (late):** all nine hold histories through 10-27 (444 bars for
                  3ALOGICS 177900.KQ to 6,100 for 3S Korea 060310.KQ) and 7-9 return periods each,
                  fewer only where the listing is under five years old.
            - [x] **2026-11-02 after 06:17 UTC:** the first scheduled wave: promoted ≤ 500, outcomes,
                  `control_priced`, and `promotion_stays_within_the_sweep`. Then each Monday: the
                  price night's `throttled 0` and the company lane's end time.
                  **Checked 2026-11-02:** probe `8df6f8b0` (06:17, 2,038 s) made 1,444 calls (1,001
                  answered + 443 respelled), `throttled`/`transport`/`unasked` 0. Wave `70f24aa6`
                  (06:52, 16 s): **promoted 500** of 1,000 asked, outcomes priced 946 (423 under a
                  second spelling), absent 44, not_equity 8, empty 2 (sum 1,000); by venue JT 310,
                  KS 183, SW 7; `control_priced` true; 8,500 candidates left;
                  `promotion_stays_within_the_sweep` passed (5 price-pass nights of 7, 1,764
                  companies a day). Price night: 101 runs, ended 02:19, `throttled` 0, outcomes sum
                  to the 2,500 requested. **Company lane: 04:50-06:17**, see the next item.
            - [ ] **2026-11-02 — the company lane now starts ~04:50, not 03:30.** Since 10-27 the
                  03:00 stale-miss tick (the 30-day cycle from #102) launches 170-205 one-subject
                  symbology runs, ~30 s each, which hold `sql` from 03:01 to 04:35-04:49. The lane
                  ends 05:49-06:19 instead of ~04:45, and on Mondays the promotion probe follows it
                  (06:17-06:51 today). Nothing fails. The run windows in `muffin-deploy` still say
                  03:30-~06:00; decide whether to give `yahoo_companies` a `dagster/priority` above
                  the re-ask, or accept the later window and update the skill.
                  [Note](docs/deferred/2026-11-02-the-company-lane-waits-for-the-stale-miss-re-ask.md).
            - [ ] the 3,330 classes with a line abroad (mostly London's) wait for a second rule.
                  **2026-11-29 audit:** [note](docs/deferred/2026-11-29-promotion-classes-with-a-line-abroad-need-a-rule.md).
            **Decided 2026-10-25 (the user):** open tier 1 except the US (AU, CA, HK,
            JP, JT, KS, LN, SW), at most 500 a week, checking each week that the price night and the
            company lane stay in their windows with 0 throttled. The US waits for the Arca second
            source, Taiwan for the TPEx table. New subjects with no symbol get the Yahoo rung.
            Was: paused until venues are opted in. **Decide with it:** whether
            the Yahoo rung gets a condition for new NEEDS_SYMBOL subjects (17.0% hit rate over 704;
            one request each, on the price sweep's allowance). A wave is what adds such subjects;
            today almost none arrive.
      - [x] Stage 5 — `security_classification` as an eager asset. **Now also a live fix:**
            `derive-classifications` has failed every daily run since 2026-09-27 (last success 09-26),
            `derive_segment_classification failed: canceling statement due to statement timeout`. It
            is called through PostgREST, whose role stops a statement at 8 s; from Dagster it runs
            as `ingest_rw` with a 120 s timeout, which is what this stage already does.
            **Taken ahead of Stages 2c-4 on 2026-10-03 because of the outage.** Measured rolled
            back: `derive_classifications` 5.2 s, `derive_segment_classification` **20.1 s** (it was
            102 ms after the 09-05 fix, so the segment derivation has regressed ~200x; the asset
            records each duration), `derive_sic_classification` 52 ms.
            - [x] muffin-deployment#403 (expand): EXECUTE on the three for `ingest_rw`. Merged.
            - [x] muffin-ingest#91: the asset (eager on `fund_holding`, or daily at 05:44), 6 of 6
                  mutations caught. Rolled 14:19. **First run 14:32 (`c9b2e63d`): classified 515
                  (4,986 ms), weighted 174 (15,044 ms), sic 2 (79 ms)**, exactly the rolled-back
                  measurement. The segment step that the 8 s ceiling cancelled every day since
                  09-27 took 15 s, inside `ingest_rw`'s 120 s.
            - [x] muffin-deployment#404 (contract): 410 for `derive-classifications`, unschedule
                  `muffin-classify`. **Deployed and VERIFIED 15:0x:** 410 as anon naming the asset
                  (a live resource answers the same call with the admin 403), `muffin-classify` and
                  the rotation row gone, and the stalled-resource rule reads 0.
            - [ ] The segment derivation is still 15-20 s, and it grows: 15.5 of 18.0 s is one
                  nested loop probing `security_segment`'s primary key 16,136 times, cold. Not
                  failing inside Dagster's 120 s; one materialised pass should make it a few
                  seconds with identical output —
                  docs/deferred/2026-10-03-segment-classification-probes-the-primary-key-per-member.md
      - [x] **2026-10-03 — the stalled-resource alert could see none of this** (muffin-deployment#400,
            merged): `resource_health.scheduled` ignored resources on their own pg_cron job, and
            `metrics_ro` could not read `resource_health` or 14 relations the Business lines dashboard
            reads, so the alert errored on every evaluation. New CI guard
            `check_grafana_reads_are_granted.py`. **Verified 14:3x:** the rule's own query as
            `metrics_ro` evaluates and names exactly `derive-classifications` (last worked 09-26).
      - [x] **2026-10-03 — a code-location restart failed a running backfill** (303 runs cancelled).
            muffin-deployment#401 sets `DAGSTER_BACKFILL_RETRY_DEFINITION_CHANGED_ERROR` on the daemon.
            **Deployed 14:29** (run 37129401396), after the roll; the daemon carries the variable.
      - [x] **2026-10-03 — the universe sample had failed every hour since 09-26 22:04** (17.6 s
            against the 8 s RPC ceiling, recorded `ok: true`; the scheduler alert read 9999 for a
            week). muffin-deployment#405 deployed 14:29: pg_cron job `muffin-universe` at :05 as
            `postgres`. **VERIFIED:** the 15:05 run succeeded in 16.3 s and wrote 372 metrics, and
            the scheduler rule reads 0 as `metrics_ro` (9999 for a week before).
      - [x] **2026-10-03 — the data-correctness alert fired on correct data** (FFAI's 5y return,
            a real −99.99999%). muffin-deployment#406 deployed 14:29: `returns_at_minus_100` is a
            gauge in both lists, and CI holds the lists equal. The rule reads 0 as `metrics_ro`.
      - [x] **2026-10-03 — the coverage sample failed whenever the cache was cold** (8.6 s cold
            against the 8 s ceiling; all 24 retries on 09-28 lost), and `sample_quality` sat at
            4.4 s. muffin-deployment#408: pg_cron jobs `muffin-quality` (:06) and
            `muffin-coverage` (05:23, 17:23), plus the rule "An observability sample has stopped
            arriving" (reads 0 now, 2 when forced). **VERIFIED in `cron.job_run_details`:**
            `muffin-quality` succeeded every hour from 15:06 to 21:06 in 4.3-5.3 s, and
            `muffin-coverage` at 17:23 in 24.5 s (120 s bound).
      - [x] **2026-10-04 — read `muffin-universe`'s 00:05 run.** It took 12.4-30.0 s between 15:05
            and 21:05 against its 60 s bound, without the price sweep running. If the 00:05 run,
            which overlaps the sweep, passes 40 s, raise the bound to 120 s, as coverage has.
            **Read 2026-10-07: the bound stays.** Over four days, 92 runs and 0 failures: p50
            16.6 s, max 39.6 s. The runs overlapping the sweep (00:05 and 01:05 UTC) took 15.7-37.8 s.
      - [x] **2026-10-03 — the India history walker had walked nothing since 09-25 16:58**, and the
            FLAT alert on `pending_in_history` (381) was a true positive the whole time. Our proxy
            answered 502: NSE's 4,226 bytes of response headers overflow nginx's default 4 KB
            `proxy_buffer_size` ("upstream sent too big header", 1,143 times in 48 h).
            muffin-deployment#409: `proxy_buffer_size 16k` on `/nse/`, validated with
            `openresty -t` on the rendered config; `in-filings`' duplicate rotation row disabled.
            **Deployed and VERIFIED:** the 15:13 run walked 6 with 0 failed, mapped 4, wrote 122
            filings, and the backlog went 381 -> 377. No oversized header logged since the
            15:03 restart.
      - [x] **2026-10-03 — the segment spine had been frozen since 09-23**: 148 consecutive
            timeouts of its 8 s RPC (last success 7,992 ms; 11.7 s cold now), and `market-verify`
            failed on it every night from 09-30 with nothing alerting on a failing gate. Refreshed
            by hand at 15:20, and `security_classification` re-run on it (`fad45b4b`: 515 / 174).
            muffin-deployment#410: pg_cron job `muffin-segment-spine` (:16), the refresh records
            itself in `universe_sample`, the check, panel and staleness alert read that, and
            `facets-refresh`'s TTL 60 -> 50 (it alternated refresh/skip). Verify after the
            deploy: a job run in `cron.job_run_details`, and the spine check passing live.
            **VERIFIED 2026-10-04:** market-verify's spine check passes live ("refreshed 1.0h ago
            in 12,536 ms").
            **2026-11-29 audit:** Done by muffin-deployment#410. Its bound is now the open question: [the spine note](docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md).
      - [x] **2026-10-04 — market-verify was red on its own guards, not on the data**, every run
            since at least 09-30. Each fix exposed the next. muffin-deployment#420, green on the
            branch against production (run 37225231290):
            - the segment check sampled `security_segment_latest`, 6.4 s a page against the 8 s
              ceiling, HTTP 500 before any split was checked. It now samples the table, 0.22 s a
              page; on the node the two samples are the same 80 securities;
            - its served and historical tripwires were counts over a denominator that moved from
              880 to 5,245 splits. They are now rates: served 1.25%, historical 25%;
            - the one-period check resolved every symbol to return 1,000 rows: 6.4 s cold,
              cancelled twice on 10-04. It now reads a rotating sixteenth, 1.25 s cold.
            **Merged 2026-10-04** (1b873ac); muffin-deployment#417 (the search probes) too.
            **The next scheduled run passed** (37298417341, 2026-10-05 10:43 UTC), the first
            scheduled pass since at least 09-30.
            - [ ] The historical rate rose from 4.1% to 20.7% in a month on unchanged parser code,
                  and some served revenue splits are accepted against 0 or a negative target:
                  [note](docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md).
      - [x] **2026-10-06 — every night rewrites ~12 M unchanged price bars. Decided 2026-10-06: guard in the upsert.
            Built in muffin-ingest#101, rolled 2026-10-06 21:12 UTC.** `writers.upsert` updated
            unconditionally, so the 10-06 stage 2 upserted 11.6 M rows (1,558 s, a third of the
            night) for ~170 k changes. `price_bar` had taken 202.6 M updates, only 8.0 M HOT,
            against 59.5 M inserts since 09-10. Every `do update` now skips a row whose values are
            unchanged, and reports `changed` —
            [note](docs/deferred/2026-10-06-every-night-rewrites-millions-of-unchanged-bars.md).
            - [x] **2026-10-07 morning:** read the night's `price_bar_history` `changed` against
                  `rows`, its step time against 10-06's 1,558 s, and `n_tup_upd` on `price_bar`
                  against today's reading. **Done, note closed.** All 100 runs succeeded
                  (00:00-01:32), with FX, indices and `security_return`. `changed` **98,226** of
                  11,110,456 rows sent, exactly the night's inserts plus updates (49,627 + 48,599),
                  where ~11 M rows used to be rewritten. No autovacuum on `price_bar` since. The step
                  time fell only 13% (1,352 s), because stage 2 still reads and sends every row.
                  `price_bar` holds 1,189 bars for 10-06, which is right: a day fills over the
                  ~5-night rotation, and 465 of the 1,654 securities whose market traded came back
                  from Yahoo without a 10-06 close at 00:00 UTC (28 countries). The next visit's
                  re-read fills those.
      - [ ] **2026-10-03 — the Dagster webserver's idle database connections go dead.** Two
            launches failed with `server closed the connection unexpectedly` after ~50 minutes
            idle; the third worked. A failed launch left a `NOT_STARTED` orphan that could have
            blocked eager automation (reported failed by hand). Likely swarm's 900 s IPVS idle
            cut, unconfirmed — docs/deferred/2026-10-03-swarm-drops-idle-database-connections.md
      - [x] **2026-10-03 — `openbb-api` is OOM-killed about weekly** (exit 137 at its 1 GB limit:
            ~09-19, ~09-26, 10-03 13:10). Swarm restarts it; the cause is not known. Find which
            request precedes each kill before raising the limit.
            **2026-11-29 audit:** Closed by measurement 2026-11-29: the last two exits 137 were 4 and 5 weeks ago; running since 2026-11-04 with 0 restarts, as the lanes moved off it.
      - [x] **2026-10-03 — `security-statements` had failed almost every run since 09-24**
            (`pending_statements read failed: … statement timeout`; 0 successes on 09-30). The view
            counted every statement row of every equity (192,951 rows, 354 MB) to learn two
            booleans, and crossed PostgREST's 8 s ceiling as the table grew: 8.6 s, 8.26 s of it one
            aggregate run 12,055 times. muffin-deployment#398 asks the two booleans with EXISTS (one on
            a new partial index): the same 55 rows in 122 ms. **Deployed 2026-10-03 09:42**: the
            09:50 run succeeded (4 written, 15 remaining) and the view reads in 308 ms.
      - [x] **2026-10-03 — `derive_ttm` times out at night only.** `security-metrics` fails at the 8 s
            ceiling between 00:24 and 04:24 UTC (7 of 8 runs on 10-03), while the nightly price sweep
            loads the database, and succeeds through the day (84 ok in 48 h). TTM still advances.
            Belongs to the metrics family's move to Dagster (Phase 4); until then, a cron window that
            skips the sweep hours would stop the failures.
            **2026-11-29 audit:** Superseded: the metrics family runs on Dagster since Phase 4, and `muffin-metrics` is unscheduled (muffin-deployment#445, 2026-10-18).
      - [x] **2026-10-04 — the price history lane rewrites every bar it holds, every night.** To add
            ~28k bars, `price_bar_history` re-published 13,797,563 rows on 10-04. The upsert has no
            `where`, so every row became a new tuple: 178.6M updates on `price_bar` since July,
            nightly autovacuum over every partition, and 27.7 min of the `sql` pool. Options and a
            recommendation (skip unchanged rows in the writer, then publish only the run's own
            rows): docs/deferred/2026-10-04-the-price-history-lane-rewrites-every-bar-nightly.md
            **Closed 2026-10-07:** the same defect as the 2026-10-06 item above, where option 1
            alone was decided and shipped (#101). Publishing only the run's own rows was not
            chosen.
      - [x] Stage 6 — a database rebuilt from the repo works. **Merged 2026-10-06 in
            muffin-deployment#422, deployed 2026-10-16; its checks hold on production.** `before-migrations.sql` creates the two roles
            and `pg_cron` (a third gap, found while building it). The baseline now carries 2,557
            seeded rows and 671 privilege statements. Two migrations declare the 12 legacy cron
            jobs and derive the 73 index scopes (a fourth gap: seeded once from the retired
            `performance` table). CI rebuilds a second cluster with the pinned CLI and compares
            it with the reference. The whole sequence was also proven on production's own image
            on the node. **Measured 2026-10-05:** with the two
            roles created, all 32 migrations apply to an empty database. But every one of the 39
            seeded control tables (~2,500 rows) comes up empty, the baseline carries 2 GRANTs, and
            12 of production's 16 pg_cron jobs exist only because legacy migrations created them
            (`muffin-rotation`, the filings and segments jobs). Ansible's "Baseline the migration
            history" task would also record the baseline as applied on an EMPTY node without running
            it. **Decided 2026-10-06:** the baseline carries what the legacy migrations built (schema,
            seed rows, grants, default privileges), regenerated from CI's reference database. The 12
            jobs go in one migration. `roles.sql` runs before `db push`. The baseline is marked
            applied only where the schema exists. A CI step compares a database rebuilt from the
            repo with the reference. The Supabase CLI matches versions only (its
            `FindPendingMigrations`), so production is unaffected.
      - [x] **RESOLVED 2026-10-16:** the user set a new token and the deploys of `db2ac2c` and
            `9ff6dcb` succeeded. They also found Traefik still holding the July token: Docker
            secrets are immutable, and its DNS-01 renewals had failed since 09-19, with five origin
            certificates two days from expiry.
            - muffin-deployment#434 names the secret by a hash of its value. All five certificates
              renewed, to 2027-01-14.
            - muffin-deployment#435 alerts below 25 days left.
      - [x] **check 2026-10-30 — the new Cloudflare token expires 2026-10-30 18:50 UTC.** Done
            2026-10-31: a new token, active until 2027-10-31, set as the GitHub secret; the 11-01
            12:11 deploy applied with it. This is the
            user's credential decision: a token with no expiry date (recommended), or rotate and
            deploy before then. **Decided 2026-10-25 (the user):** let it expire and react then; land ready deploys
            before 10-30 18:50 UTC —
            [note](docs/deferred/2026-10-17-the-cloudflare-token-expires-2026-10-30.md).
      - [x] ~~**2026-10-06 — every deploy fails: the Cloudflare token answers 401.**~~ Terraform's
            refresh gets `401 / code 10000 Authentication error` on all 10 Cloudflare resources,
            twice, so nothing was applied. The last good deploy was 2026-10-04 18:44. Needs a new
            `CLOUDFLARE_API_TOKEN` on muffin-deployment (the user's step). Then deploy #422 and
            verify it on production —
            [note](docs/deferred/2026-10-06-the-cloudflare-token-answers-401.md).
      - [ ] **2026-10-06 — an index scope is only ever seeded.** A country or group gaining an ETF
            gets no scope and no returns, because the indices lane only reads `index_scope`.
            Recommended: the lane derives its scopes —
            [note](docs/deferred/2026-10-06-an-index-scope-is-only-ever-seeded.md).
      - [ ] Stage 7 — Grafana universe panels, docs and skills.
            **2026-11-29 audit:** [note](docs/deferred/2026-11-29-phase-3-stage-7-dashboards-docs-and-skills.md).

### Phase 4 — Yahoo company data — PLANNED 2026-10-10, DONE 2026-10-24 (step 10)

Spec: [docs/specs/2026-10-10-yahoo-company-data.md](docs/specs/2026-10-10-yahoo-company-data.md).
Thirteen decisions taken 2026-10-10, all as recommended. The headline findings: most of the family
is fetched once and never refreshed (fundamentals and market cap from 08-13, quarterly statements
never re-asked); no Yahoo statement row has a currency; `muffin-metrics` fails 30% of runs on the
8 s ceiling.

- [x] 1. Spec, the currency spec's §10, design §8, this section. **Done 2026-10-10.**
- [x] 2. market-verify tripwire for the known annual pairs (113 pairs / 56 securities), so the
      gate is green again before parity runs through it. **muffin-deployment#424 merged
      2026-10-10**: the raw half pages all 75,018 rows and fails only above 113; green on the
      branch. The pairs are fiscal-year changes and a merger, not repeated years —
      [note](docs/deferred/2026-10-10-a-fiscal-year-change-reads-as-a-repeated-year.md) (Phase 5).
- [ ] 3. Stage 0, the quote-currency spec — **ingest half live 2026-10-10**, as built in the spec's §11.
  - [x] `raw_price_chart` plus `price_bar_history` from chart documents and the job swap:
        **muffin-ingest#104, rolled 19:52 UTC**.
  - [x] Live subset (ALG.KW, AMRM.TA, AAPL): `KWD→KWF`, AMRM.TA `ILA` after 05-18, holiday filler
        retracted, the label check clean.
  - [x] **2026-10-11 00:00, the first scheduled night of the new lane** (all full loads): read the
        counters (outcomes sum to `requested`, `throttled 0`) and the label check. **Clean, read
        2026-10-11.**
        - 100/100 runs SUCCESS, and the outcomes summed to `requested` in every run: 2,447 answered
          + 1 absent + 1 transport + 51 not askable = 2,500.
        - `throttled 0`; every plan `never_loaded`; 1.09 GB of chart JSON, 428 MB of Parquet.
        - The label check found 0 disagreements over 2,447 securities, and 374 labels changed
          (CNY→HKD 147, GBP→none 60, USD→CAD 28, ZAR→ZAC 27).
        - The 72 `GBp` lines stay unlabelled until `GBX` deploys.
        - None of the spec's 13 sampled listings was in the slice; they are relabelled on their first
          visit, by about 10-15.
        - The night took 134 min against 96: [the pacing note](docs/deferred/2026-10-11-the-chart-lane-asks-at-less-than-half-the-old-rate.md),
          which needs a decision.
        - The one transport was a `/` symbol: [note](docs/deferred/2026-10-11-a-slash-in-a-symbol-is-a-second-path-segment.md).
  - [x] **The chart lane's pacing. Decided 2026-10-11: keep 1.4 s** (Phase 4 decision 17, amending
        the currency spec's decision 5): [note](docs/deferred/2026-10-11-the-chart-lane-asks-at-less-than-half-the-old-rate.md).
        - [x] Correct the constant's comment in the next ingest PR: muffin-ingest#106, rolled
              2026-10-11.
  - [x] **A `/` symbol. Decided 2026-10-11: encode it as `%2F`, and have http-cache forward the path
        undecoded** (decision 18): [note](docs/deferred/2026-10-11-a-slash-in-a-symbol-is-a-second-path-segment.md).
        Ingest half: muffin-ingest#106, rolled 2026-10-11 09:56 UTC. nginx half: muffin-deployment#430,
        deployed 2026-10-16. **Checked 2026-10-18:**
        - The price night reported `transport 0`. `ACS/D.MC`, asked as `%2F`, got Yahoo's JSON
          absence and its miss at 01:35.
        - All 18 carry a miss. 17 are bound to the symbol asked today. `3BBIF/F.BK`'s miss is bound to
          its old spelling `3BBIF-F.BK`, so it stays askable until the price lane next visits it.
        - The company lane asked it at 03:30 and counted a transport, because quoteSummary words a
          slash symbol's absence differently. Fixed in muffin-ingest#115 (step 8).
  - [x] `GBX`: muffin-deployment#426, **deployed 2026-10-16**. "Stage 2 only" was wrong. The `GBP`
        raw partition predates 09-12, so stage 2 alone reported `legacy_rows` and derived nothing,
        as CLAUDE.md already said. After re-fetching the raw partition (one call), stage 2 wrote
        523 `GBX` rates, 2016-10-10..2026-10-12.
  - [x] Skills: driving a branch read-only against production (`branch_on_node.sh`), three
        pitfalls: **muffin-ingest#105**, mirrored.
  - [ ] The ratio view reads the bar's label: **muffin-deployment#433, deployed 2026-10-16.** The
        sampled P/Es are right: ALG.KW 11.09 (12,305 before), AZRG.TA 22.72 (2,547 before), and
        DOM.L 15.41 (231.2p ÷ £0.15 × 100).
        - London relabels as the rotation visits it: 25 of 238 lines after the first night, so
          about five nights.
        - Left: reading the charts in the app, with muffin-ui#137's render check —
          [note](docs/deferred/2026-10-10-the-ratio-view-reads-the-bar-s-label.md).
  - [x] Drop `raw_price_history` and its 1.6 GB on or after 2026-10-24:
        [note](docs/deferred/2026-10-10-the-openbb-price-raw-is-the-rollback.md).
        **Opened 2026-10-25:** muffin-ingest#125 deletes the lane (gate read on production: 14
        clean nights, 1,403 runs), and muffin-deployment#462 adds `drop-retired-raw`, which
        refuses until the roll. Next: merge and roll #125 outside the night windows, then run the
        action with `confirm=drop`.
        **Done 2026-10-25 09:14 UTC:** #125 merged (f963624) and rolled (`37c12b81…` →
        `730edfde…`, three services, nothing interrupted). The action reported 1.6 GB in 12,328
        files and removed them; `/mnt/data` 77% → 75%. The 09:07 heartbeat after the roll succeeded.
        - [x] check 2026-10-26: the first price night without the lane is clean: 100 of 100
              runs, 00:00–02:12; 2,500 requested = 2,434 answered + 3 empty + 1 absent + 62 not
              askable; `throttled 0`, `unasked 0`. Company lane 18 of 18 by 04:45. No alert fired.
  - [ ] [A listing Yahoo answers with one point keeps its openbb bar's label](docs/deferred/2026-10-25-a-listing-yahoo-answers-with-one-point-keeps-its-openbb-label.md):
        five listings fail `a_bar_s_label_is_its_listing_s` every rotation (13 of 1,403).
        **Decided 2026-10-25 (the user):** mark them dead (they leave the rotation; the repair looks for a live line)
        and relabel their stored bars with the currency Yahoo's document states.
        **Built:** muffin-deployment#468 (5,311 bars relabelled, deployed 2026-10-25) and
        muffin-ingest#130 (`quote_only` is a miss, rolled 2026-10-26 18:33).
  - Related notes: [subunits as data](docs/deferred/2026-10-10-subunits-are-data-not-a-dict.md),
    [chart bodies in http-cache](docs/deferred/2026-10-10-http-cache-keeps-every-yahoo-chart-for-a-year.md).
- [x] 4. Validation from the node. **Done 2026-10-10**, recorded in the spec's *Validation*:
      quoteSummary needs a cookie and crumb (2 requests a run) and answers in 30–80 ms;
      timeseries needs none and takes all three statements per frequency (2 requests a company);
      the `writeCurrencyFor` hypothesis is confirmed; Yahoo's P/B is not FX-converted; 3,090
      stored "quarters" in 2,188 securities are half-years; http-cache needs bigger buffers, a
      16 KB URL limit and no caching for quoteSummary. Left for the live subset: a pace probe,
      ZAc/ILA cap currencies, the P/E fields across currencies, the crumb's lifetime.
- [x] 5. Schema: **muffin-deployment#428, deployed 2026-10-16 19:06 UTC.** In the spec's *As built —
      step 5*:
  - `security_fundamentals.market_cap` + `market_cap_currency`; `security_market_cap_usd`,
    `security_current` and `instrument_current` read them (the stock page's label follows in
    muffin-ui).
  - EXECUTE on `derive_security_metrics`, `derive_ttm` **and `source_priority`** for `ingest_rw`.
  - `market.ttm_derivation`, so `pending_ttm` drains past the 656 that can never form a TTM.
  - **The TTM defect (decision 16):** SEC's fiscal Q4 derived (`derived-q4`), four CONSECUTIVE
    quarters required, wrong rows retracted. 81,515 TTM revenue rows in 3,439 securities summed
    Q1+Q2+Q3+next Q1 (Apple 457.45bn vs 435.62bn).
  - Ratios fall back to the fiscal year with `eps_basis` (decision 15: Yahoo has no interim flows
    for semi-annual reporters); stocks read halves.
  - The quote currency from the price lane's newest bar (decision 14): `security_price_span`,
    `security_currency`, `security_current.quote_currency`.
  - [x] After the deploy: watch `muffin-metrics` drain the one-time re-evaluation (12,038
        securities, ~0.9M `derived-q4` rows), re-measure anon latency, read Apple's P/E chart.
        **Done 2026-10-17.**
        - The re-evaluation drained: `pending_ttm` reached 0.
        - Apple's TTM revenue at 2025-12-27 now reads 435.62bn (457.45bn before), and its newest
          P/E reads 39.15.
        - The latency check found every P/E read timing out for anon, 25 minutes after the deploy:
          see the next item.
  - [x] **2026-10-16/17 — every P/E chart timed out for anon (`57014`) from the deploy until the
        fix.**
        - Cause: `security_ratio_series` ran `lead()` over all of `security_metric`, so the symbol
          filter stopped at the window. AAPL read 1.32M metric rows and took 6.4 s warm, 15 s cold.
          #428's fallback and the TTM re-derivation pushed an old shape past the ceiling.
        - Fix: muffin-deployment#437, deployed 2026-10-17 14:45 UTC. The window partitions by the
          symbol, and the join carries it.
        - After: P/E daily 852 ms and weekly 1,154 ms as anon, and all 23 probes ok.
        - The new test counts the metric rows a one-symbol read touches: 2 of 2,002. It fails on the
          old view and on each half-fix.
  - `pending_statements`' SEC half re-keyed to `no_sec`; `pending_quarters` counts halves.
  - http-cache: no-store header, three no-cache Yahoo locations, a 16 KB request line, the crumb
    out of the log. Validated on the node in the http-cache image.
  - The statements source guard moved to step 6: it is an option on `writers.upsert`, not schema.
  - Notes: [native cap readers](docs/deferred/2026-10-10-the-native-cap-readers-left-on-the-legacy-column.md),
    [half-years filed as quarters](docs/deferred/2026-10-10-the-edge-s-half-years-filed-as-quarters.md).
  - [x] muffin-ui: the stock page labels its price by `quote_currency` and its cap by
        `market_cap_currency`, and shows `eps_basis` beside the P/E. **Built 2026-10-16,
        muffin-ui#137, MERGED 2026-10-17 after decision 20 (below).** The first render check against live data on 2026-10-17
        passed for the cap, the P/E basis and the withheld note: AAPL $4.51T and 39.1x TTM, DOM.L
        £788.23M and 15.4x on the fiscal year, VOD.L "the currency this listing trades in is not
        known". It FAILED for the price chart's title. The title reads
        `security_current.quote_currency`, which falls back to the listing's and the security's
        legacy columns wherever the price lane has not yet recorded the bar's label (decision 14).
        - Measured over 12,013 securities with a recent bar: 796 titles would contradict the bar's
          own label and 223 would show a guess over an unlabelled bar. Examples: `VOD.L (EUR)` over
          pence, `992.HK (USD)` over HK$, and `TSM (TWD)` over the ADR's dollars, where
          `instrument_current` reads the linked company's security.
        - Before #137 the title carried no currency, so merging as is would have been a
          regression.
        - [x] **Decision 20 (the user, 2026-10-17): the chart names the currency of the bars it
          draws.** `price_series` serves each bar's `currency_code` (muffin-deployment#440,
          deployed 20:03 UTC). The hook names the newest bar's, and the dividends use the same
          value. The second render check: `VOD.L` unlabelled, `992.HK (HKD)`, `TSM (USD)`,
          `DOM.L (GBX)` with dividends `GBX 3.70`/`7.70`, and Lenovo's dividends `HK$0.34`.
          Merged as 7f3c910.
        - Left: Lenovo's cap reads `$432.92B`, a HK$ figure under the legacy USD fallback, until
          the company lane visits it (step 8). It also says which of three facts withholds a ratio (listing currency
        unknown, reporting currency unknown, no rate), since #433 leaves London unlabelled until
        `GBX` relabels it.
  - Phase 5 note found here: [the statement key, fiscal periods and 2,259 `FY` rows](docs/deferred/2026-10-10-the-statement-key-and-fiscal-periods.md).
- [x] 6. Library and `defs/companies/` (summary, statements, company facts, Yahoo statement
      writer, corporate actions from chart events, derived metrics, `lib/rotation.py`, checks);
      local tiny subset. **Library: muffin-ingest#107, rolled 2026-10-11. Defs: muffin-ingest#110,
      merged 2026-10-16, rolled 2026-10-17 14:29 UTC.** The tiny subset ran on the node (Docker Desktop still
      wedged) over five companies as `ingest_rw`: every counter sums, 140 statement rows all with a
      currency, 1,103 metrics and 130 TTMs, 315 corporate actions matching history, a second visit
      asking nothing. As built in the spec.
  - [ ] check 2027-04-01 — stage 2 re-reads every stored statements document on every visit; measure
        the largest file and a run's peak memory —
        [note](docs/deferred/2026-10-13-stage-2-re-reads-every-statements-document.md).
- [x] 7. Roll; live tiny subset; parity against the edge tables.
  - [x] **Rolled 2026-10-17 14:29 UTC.** muffin-ingest#110 (the company lane) and #112 (the
    security bumps, lxml 6 confirmed by the user 2026-10-14) merged 2026-10-16 19:29. The roll moved
    all three services `5a67c1…` → `df0ed5…`, pinned. Dependabot's #48, #96, #97, #108 and #109 are
    closed. The `yahoo_companies` schedule ships STOPPED.
  - [x] **check 2026-10-18 — the first night on the new image. Clean, read 2026-10-18.**
    - Every run since the 10-17 20:27 roll succeeded: 9 heartbeats and 25 asset-job runs, among them
      every `derived_security_metrics` run at :17/:47.
    - `nightly_prices`: 101 runs. 2,439 answered + 1 absent + 60 not askable = 2,500 requested.
      `throttled 0`, `transport 0`.
    - `price_bar_history`: 27 labels changed, 11 unit changes and 20 bounces found. The label check
      found 0 disagreements, and 658 securities (5.2%) are stale.
    - `yahoo_corporate_action`: 71,252 rows (66,073 dividends, 5,179 splits) for 2,439 securities, 7
      retracted.
    - `daily_indices`: finviz still returns all 11 sector groups (77 rows) under lxml 6, and all 61
      index scopes.
    - `daily_fx`: 39 currencies answered. No rates for Saturday 10-17, correctly; the re-read offered
      210 and refilled none.
    - The no-store header holds: no price-lane chart was stored
      ([note](docs/deferred/2026-10-10-http-cache-keeps-every-yahoo-chart-for-a-year.md)).
  - [x] **Live tiny subset of `yahoo_companies`, then parity against the edge tables. Done
    2026-10-17, recorded in the spec's *Step 7*.**
    - Five companies (005930.KS, 7203.T, AAPL, SAP.DE, VOD.L): all SUCCESS, `throttled=0`, every
      statement row with a currency, SEC's 159 rows untouched.
    - Parity: taxonomy identical; officers the same people (the edge kept Yahoo's double spaces);
      fundamentals with two months of drift, in the same units, plus a cap with its own currency.
  - [x] **2026-10-17 — the subset broke Apple's P/E, and #439 fixed it.** The same quarter from SEC
    and from Yahoo, days apart, made `derive_ttm` refuse every window and retract the right TTMs:
    P/E 39.15 → 51.74. ATROB, WOLF and MMED had been frozen the same way since 2025.
    muffin-deployment#439, deployed 2026-10-17 16:06 UTC: within ten days, the higher-priority
    source's quarter stands for it. This blocked step 8: every 52/53-week filer the lane visits would
    have lost its TTMs.
  - [x] **2026-10-17 — the same doubling split the quarterly statement table.** Decision 21 (the
    user): align in the view. muffin-deployment#441, deployed 20:03 UTC: `security_metric_series`
    clusters dates across all of a period's metrics and serves them at the highest-priority source's
    date. On a priority tie it takes the date most of that source's rows sit on, because SEC states
    IFRS adoption opening balances the day after a year end (SAP, Toyota, Vodafone 2017-2019).
    Apple's quarters went from nine dates to five. All 23 anon probes pass.
- [x] 8. The `yahoo_companies` schedule live. **Declared RUNNING in muffin-ingest#113, rolled
      2026-10-17 20:27 UTC** (`df0ed5…` → `a09b15…`, pinned). The instance reads it as
      `DECLARED_IN_CODE`. The dry run of the first tick (2026-10-18 03:30 UTC) against the deployed
      code: 18 runs of 100 companies, one day tag, one resume key.
  - [x] **2026-10-18, the first scheduled day:** 18 of 18 runs SUCCESS, every counter summing,
        `throttled 0`, `crumb_rejected 0`. Read in full in the
        [note](docs/deferred/2026-10-17-the-company-lane-s-first-rotation.md). Two defects:
        - **One `summary_transport`:** Yahoo words a slash symbol's absence `Quote not found for ticker
          symbol`. muffin-ingest#115, rolled 2026-10-18 08:05 UTC, verified live.
        - **The TTM spot check:** COST, PEP, AZO and DPZ (12/12/12/16-week years) had no TTM, and 797
          windows counted a quarter twice (Greif's newest TTM EPS among them).
          muffin-deployment#443, deployed 2026-10-18 14:14 UTC. The 14:17 derivation re-derived the
          236 re-queued securities: COST 49.75 and PEP 17.23 on TTM, Greif B on its fiscal year,
          AAPL/NVDA/JACK unchanged.
        - The lane held the `sql` pool for 2 h 20 min (03:30–05:51), so the derived runs waited. Roll
          or deploy after about 06:00, not 05:30.
  - [x] **check 2026-10-25 — the first full rotation:**
        [note](docs/deferred/2026-10-17-the-company-lane-s-first-rotation.md). **Read 2026-10-25:**
        146 of 146 runs SUCCESS, every day's counters summing, `throttled 0`; fundamentals median
        age 3 d 4 h; all 11,921 caps carry a currency (Lenovo HKD); the rotation check passes (730
        of 12,672 stale, 5.76%); no unknown statement currency, and the 3,625 Yahoo rows without
        one were all written by the edge on or before 10-18. **COST's quarterly table still shows
        two columns per quarter** (SEC's 12/12/12/16-week dates against Yahoo's month ends,
        13–20 days apart); Phase 5 step 8's labels merge them. The http-cache note is closed.
  - [x] **The stock page's statements read resolved every symbol.** muffin-deployment#447,
        deployed 2026-10-18 20:23 UTC, moved the view onto `symbol_security` with the same rows.
        As anon it now takes 87–125 ms, against 0.65–0.85 s that morning:
        [note](docs/deferred/2026-10-18-the-statements-read-resolves-every-symbol.md), closed.
- [ ] 9. Retire: nine resources, instrument-profile if every curated equity resolves,
      `security-metrics` and `muffin-metrics`, statements made SEC-only, the `security-refresh`
      shim (muffin-ui "queued"), Tiingo after its parity.
  - [x] **The family leaves the edge: muffin-deployment#445, deployed 2026-10-18 19:41 UTC.**
        Retired: the nine resources, `instrument-profile` (all 35 curated equities resolve to a
        security the lane visits) and `security-metrics`, with `muffin-metrics` unscheduled.
        Verified live:
        - each of the ten answers 410 naming its Dagster replacement, while a non-retired
          resource still answers 403;
        - the ten `cron_resource` rows are disabled, and no `cron.job` names `security-metrics`;
        - the Dagster services were untouched (`StartedAt` 08:05, the morning roll);
        - `refresh_run` holds no run of the ten since, apart from the ten 410 verification calls.
  - [x] **The `security-refresh` shim (#445).** A service-role call for AAPL answered `queued` with a
        run id. That `yahoo_companies` run (`47a63e88`, tags `dagster/partition`,
        `dagster/max_runtime=600`, `muffin/reason`) succeeded: summary answered, statements forced
        (`statements_reason_forced=1`), 29 statement rows, `throttled=0`.
  - [x] **muffin-ui#140 merged 2026-10-18**: the stock page's button says "queued" and explains
        that the figures arrive minutes later, and the Markets page's universe-wide refresh is gone.
  - [x] **Statements SEC-only: muffin-deployment#446, deployed 2026-10-18 20:14 UTC.** The yfinance
        half held 26 dead symbols. The queue went 29 → 5, and the handler's reads went from 230 to
        90 ms. A forced run asked 5 and marked Verisure and Midea (named 404s).
        - Before it, every run also re-wrote 11 currency-less yfinance rows for one of these, over
          the company lane's labelled rows.
        - The other three (REAX, OCTLF, CIB) answer 204 while nothing else in the run answers, so
          they could never be marked. muffin-deployment#449 asks a control filer (AAPL) when nothing
          answered, and marks them only if it answers.
        - **#449 verified 2026-10-20:** the first scheduled run after its deploy (10-18 20:50) asked
          the three, got nothing, asked the control (`controlAnswered: true`) and marked them
          (`secNone: 3`). 38 runs since, all `ok`, `pending_statements` 0.
        - **But that control went through http-cache**, which serves an expired 200 while the
          provider fails (below). muffin-deployment#454 sends it, and `fetchWithIsolation`'s control,
          past the cache.
  - [ ] Tiingo (`security-corporate-actions`) after its parity, once the price rotation covers its
        369 securities (about 10-22).
        **2026-10-26:** `hckjldag` finished 381 of 388 (3 runs killed by the roll); the 7 rerun as
        `aqvkgrom`, SUCCESS. AVGO 5y total +585.1% against price +527.2% (was +1,140.7%). But 142
        Tiingo dividends in 42 securities sit a few days from Yahoo's statement of the same
        dividend (the note's "within 5 days" category; the writer replaced same-day rows only), so
        returns reinvested both: deleted once by muffin-deployment#470, leaving 121 dividends and
        11 "splits" until the contract.
        **2026-11-29 audit:** 132 Tiingo rows remain, none near a Yahoo dividend; drop them with the
        contract ([note](docs/deferred/2026-10-25-tiingo-dividends-are-not-split-adjusted.md)).
        - [x] after #470 deploys: materialise `security_return`, then re-check the 42.
              **2026-11-29 audit:** Done 2026-11-29: 0 of the 132 remaining Tiingo rows sit within 5 days of a Yahoo dividend.
        **Built 2026-10-25:** muffin-deployment#464 (410, cron off, `pending_corporate_actions`
        dropped, which clears `muffin-backlog-stalled`) and muffin-ingest#126 (Yahoo's rows replace
        Tiingo's on the days Yahoo states; rolled 18:51 UTC). Stage-2 backfill `hckjldag` over the
        388 partitions (282 runs). Done when no stored dividend disagrees with Yahoo's documents on a
        day they cover and AVGO's 5y total return is near price plus dividends; the 133 Tiingo-only
        rows and the handler go at the contract.
        **Decided 2026-10-25 (the user):** retire it; Yahoo's rows replace Tiingo's on every day Yahoo's documents
        state, the 133 rows only Tiingo holds stay until the contract, then returns re-derive.
        **Parity run 2026-10-25 over its 388 securities:**
        [note](docs/deferred/2026-10-25-tiingo-dividends-are-not-split-adjusted.md). Yahoo's stored
        documents state 5,828 of Tiingo's 6,823 dividends on the same day and value, and 80 of 91
        splits. 732 differ only because Tiingo's dividends are not split-adjusted, which inflates
        84 securities' total returns (AVGO 5y total +1,140.7% against price +527.2%). Meanwhile the
        resource has written nothing since 10-20 and its queue is frozen at 1,035, which is the
        firing `muffin-backlog-stalled` alert.
  - Step 10's three clean days run from the 19:41 UTC deploy: the handlers can go on or after
    2026-10-21 20:00 UTC.
- [x] 10. Delete the handlers after 3 clean days. **Done 2026-10-24.** The contract (columns, drop
      dates) is the retired-columns note's, below.
  - [x] **check 2026-10-22**: the three clean days ran from the 2026-10-18 19:41 UTC deploy. Tiingo's
        parity and London's P/E charts are their own lines (steps 9 and 3).
  - [x] **muffin-deployment#461, deployed 2026-10-24 21:07 UTC** (run 40131941111, 12 minutes):
        the ten handlers, `fundamentals.ts`, `check.ts`, the eight `pending_*` views,
        `data_defect`'s `queued_but_already_done` arm and market-verify 7b. Verified after the
        deploy: migration `20261024200000` applied, 0 of the eight views left, their
        `backlog_negative_cache` rows gone, `data_defect` serving its 8 arms to anon, and all ten
        resources answering 410 with their lane. The columns they leave are listed in
        [the retired-columns note](docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md).
- [x] 11. Promotion waves (Phase 3 Stage 4) with the Yahoo-family cap; venues opted in with the
      user. **Decided 2026-10-25 (the user):** tier 1 except the US, 500 a week (Phase 3 Stage 4 line).
      **2026-11-29 audit:** Done as Phase 3 Stage 4 (live 2026-10-26); its leftovers are tracked there.
- [x] 12. Grafana, docs, skills.
  - [x] Docs and skills for steps 8–9: muffin-deployment#448 (2026-10-18). Its rewrite of
        `market-refresh-security` broke the skill's YAML frontmatter (`": "` in a plain scalar);
        #451 (2026-10-20) fixed it and made CI parse every skill's frontmatter.
  - [x] Grafana: muffin-deployment#450 (2026-10-18), with a Dagster lanes row, the ingest worker's
        requests by provider, and two alerts on Dagster's run storage. Verified 2026-10-20:
        - Grafana restarted 10-18 20:39 and provisioned dashboards and alerting with no errors;
        - both Dagster rules, replayed as `metrics_ro`, read 0, and neither is firing.
- [x] **Check-in 2026-10-20: three alerts had fired since at least 10-16, and no check-in read
      them.** `docker service logs muffin_grafana | grep "Sending alerts"` lists the firing rules.
  - [x] *An origin certificate is not being renewed* was false. Traefik kept a gauge for the
        certificate it replaced, and `min by (cn)` read it. The fix is muffin-deployment#452
        (`max by (cn)`), deployed with the openbb image at 12:20 UTC. **Resolved:** the 12:40
        evaluation no longer sent it.
  - [x] *A backlog is not draining* / *FLAT for a week*, part 1, `pending_price_targets` (3,265).
        finviz had refused openbb-api with 403 since about 2026-09-30, because of finvizfinance
        1.3.0's User-Agent. openbb-mcp-docker#5 pins the image's package set and takes
        finvizfinance >= 1.5.0. The control symbol was answered by the cache, so the lane reported
        the provider healthy: muffin-deployment#454.
        [Note](docs/deferred/2026-10-20-the-price-target-lane-trusted-a-cached-control.md):
        Phase 6 can parse analyst actions from the stored Yahoo summaries instead.
        **Live 2026-10-20 12:20 UTC:**
        - openbb-api and openbb-mcp run finvizfinance 1.5.0, with every other package unchanged;
        - finviz answers (AAPL 20 rows, sectors 11), and the MCP server lists its 219 tools;
        - the 12:30 run advanced 120 securities and wrote 1,974 actions, and the queue fell
          3,265 → 3,145.
  - [x] *FLAT for a week*, part 2, `pending_in_history` (295). The handler's stamp matched no row
        for a company NSE listed nothing for. muffin-deployment#453 adds a walk cursor on the
        security, deployed with #454 at 12:31 UTC. The 12:43 run stamped the six on the security,
        and the queue fell 295 → 289. Its head is now IRB, SCHNEIDER, AIIL, CGCL, ABSLAMC and
        NAVA, which hold NSE filer rows. The 12:58 run mapped all six and wrote 125 filings,
        India's first in two weeks (queue 283).
  - [x] **check 2026-10-21:** both backlog alerts have cleared (their samples need to see the
        movement), and `pending_price_targets` and `pending_in_history` keep falling.
        **Read 2026-10-21, parked in plan mode and recorded 10-24:**
        - Both backlog alerts had cleared. `pending_in_history` was at 0 (283 on 10-20), and
          `pending_price_targets` at 745 (3,145), falling about 120 an hour.
        - Company lane, 10-19..10-21: 18/18 runs a day, 03:30–05:50. Counters summed to 1,762
          (10-21: 1,720 answered, 2 absent, 4 not due, 36 not askable). `throttled`,
          `crumb_rejected` and `summary_transport` were all 0. The derived runs waited up to
          ~7,400 s for the `sql` pool.
        - Statements read as anon: 78–350 ms, recorded in
          [the note](docs/deferred/2026-10-18-the-statements-read-resolves-every-symbol.md). All 23
          latency probes ok.
        - P/E: COST 51.44 and PEP 17.23 on TTM, GEF-B 16.42 on its fiscal year.
        - **And a new alert, `muffin-dagster-run-failed`: the metric derivation had stopped**
          (next item).
  - [x] [An unknown currency stalled the metric derivation for every company](docs/deferred/2026-10-24-an-unknown-currency-stalled-the-metrics.md):
        Yahoo's `TRL`, from 2026-10-21 03:47 UTC; 161,001 statements underived by 10-24.
        muffin-deployment#459 (derivation withholds an unknown code) and muffin-ingest#123
        (`TRL`→TRY), then replay stage 2 for the companies. **Done 2026-10-24:** #459 live at the
        20:00 deploy, the 20:17 run drained 161,001 statements and 7,674 TTMs to 0, #123 rolled
        at 20:28, the replay corrected four companies, and the 20:31 and 20:47 runs succeeded.
        0 underived, 0 unknown codes, Aksigorta's 2022 revenue in TRY.
  - [x] [Firecrawl's RabbitMQ is OOM-killed every two or three days](docs/deferred/2026-10-27-firecrawl-rabbitmq-is-oom-killed-every-few-days.md) — closed 2026-11-01: 143-173 MiB (≤34%) for 4 d 15 h, no `exit (137)` since the fix
        (2026-10-27): the near-OOM alert fired 03:50-07:30, cleared by the kill (`exit 137` 12 h,
        3, 5 and 8 days ago). Quorum-queue WAL memory grows ~4 MB an hour toward a 512 MiB default
        rollover in a 512 MiB container, and the watermark is computed from the host's 24 GB.
        Decided 2026-10-27 (option 1, configure it): muffin-deployment#474 live at the 20:38
        deploy. The watermark is computed from 512 MiB (0.2147 GB) and the WAL rolls at
        32,000,000 bytes; 127.5 MiB (24.9%) at 20:43. **Check 2026-11-01:** memory flat under
        60% of its limit for 5 days and no new `exit (137)`, then close the note.
  - [ ] [muffin-ingest's Dependabot PRs wait unmerged, behind 107 open alerts](docs/deferred/2026-10-26-muffin-ingest-s-dependabot-prs-wait-unmerged.md)
        (2026-10-26): 12 critical, all Pillow via `pdfplumber` (Phase 6's PDF parser). The fixes are
        open PRs #116–#122; Pillow 13 is a major version.
  - [x] [The cache serves a failing provider's last answer for as long as it fails](docs/deferred/2026-10-20-the-cache-serves-a-failing-provider-s-last-answer-for-ever.md):
        decide per location. **Decided 2026-10-25 (the user):** keep stale-on-429/5xx; Dagster requests that need an
        honest answer send bypass or no-store; list each location with its Dagster callers, then
        close. Edge callers are out of scope. **Closed 2026-10-26:** the Yahoo rung and the daily
        fund map bypass (muffin-ingest#131, rolled 18:33 UTC); the note lists every location.
  - [x] [A resource can repeat the same failure for weeks, and no alert sees it](docs/deferred/2026-10-20-a-resource-can-repeat-the-same-failure-for-weeks.md).
        Found while closing out Phase 4: `earnings-history` has asked for the window ending
        2016-06-30 hourly since 2026-09-06, and `security-segments` has failed on TNDM's 2014 10-Q
        every five minutes since 2026-09-30. Both report `ok: true`. **Decided 2026-10-20 (the
        user): no alert**; each is fixed in its phase (listed under Phases 5-8), and
        `market-diagnose` carries the sweep that found them.
- [x] **Check-in 2026-10-27** (read 20:00 UTC; the session was busy at 06:37). Two alerts in 8 hours:
      - *A container is near its memory limit*: `firecrawl-rabbitmq`, real, a note above.
      - *A Dagster run failed*: `58b7e5e9`, my own `security_return` launch at 10-26 19:01, which hit
        `START_TIMEOUT` during the webserver's dead connections. Nothing to do.

      Lanes: `nightly_prices` 100 of 100 SUCCESS, ended 02:13. 2,500 requested = 2,476 answered + 5
      dead + 4 empty + 15 not askable; `throttled 0`, `transport 0`, `unasked 0`. `yahoo_companies`
      18 of 18, 03:30-05:49; 1,764 requested = 1,739 answered + 10 not due + 15 not askable;
      `throttled 0`, `crumb_rejected 0`. `daily_fx`, `daily_indices`, the fund map and 22 hourly
      heartbeats all SUCCESS. Stale-miss tick, TPEx and promotion are recorded at their items.
      **Read run counters once per run:** a run's metadata is copied onto every partition's event, so
      summing materializations multiplies them by the run's width.

### Phase 5 — the SEC family — PLANNED 2026-10-24, DONE 2026-11-08 except step 11 (postponed 2026-12-05 until the lanes reproduce the data)

Spec: [docs/specs/2026-10-24-sec-family.md](docs/specs/2026-10-24-sec-family.md). Twelve decisions
taken 2026-10-20..24. Five edge resources move (`security-statements`' SEC half, `-xbrl`,
`-filings`, `-filing-history`, `-insider`), with the fiscal-period dimension and the statement key;
segments move to Phase 6. The provider joins `security_statement`'s key, and **every ingested row
names its provider** is now a guideline for every family.

- [x] 0a–0c. The `TRL` stall (line in Phase 4 above): muffin-deployment#459, muffin-ingest#123, then
      the stage-2 replay. **Done 2026-10-24.**
- [x] 1. Spec, this section, the guideline in memory and `dagster-ingestion-best-practices`.
      **Done 2026-10-24.**
- [x] 2a. Expand: fiscal tables and labels, the label function, `filing_form` columns and seeds,
      `disclosure_source_code`, insider columns, the 5-column unique index, FY→annual plus a CHECK,
      derive and view changes as no-ops. Closes
      [the statement key and fiscal periods](docs/deferred/2026-10-10-the-statement-key-and-fiscal-periods.md)
      steps 2-3.
      - 2026-10-25: built as muffin-deployment#463 (six migrations), replayed on the node with 38
        mutations, and validated on production, rolled back. Spec *As built*. It found that the
        CURRENT derivation fails a page holding an `FY` row and its yfinance `annual` twin (4,694
        keys, 57 securities), which the label pass would have hit; the fix is in #463. Moved to 2b:
        FY→annual and the `period_type` CHECK. Waiting: `metric_source_field` rows for `sec-xbrl`
        (until its statements exist). Where a filing's regulator lives: **Decided 2026-10-25 (the user):** a
        `security_filing.disclosure_source_code` column written by the Dagster filings writers only
        (`sec` from Phase 5's lane); no backfill and no trigger, and edge-written rows stay null
        until their family moves. It lands with Phase 5 step 3/4.
      - **Deployed 2026-10-25 07:24 UTC** (run 40172109049): six versions in `schema_migrations`;
        Dagster not restarted; 23 of 23 anon probes ok (slowest 855 ms, statements 362 ms); 1,357
        filings now read annual or interim. **The derivation under it: 23 runs SUCCESS from 07:47 to
        18:47 UTC.**
- [x] 2b. The key switch, in one window outside 03:30–06:00: `yahoo_statement` on the new conflict,
      `security-statements` retired. **Verified 2026-10-26:** no `FY` row remains (annual 200,909, quarter
      156,482, half 3,095), and the first company night after it ran 18 of 18 runs SUCCESS.
      - **Built 2026-10-25:** muffin-deployment#466 (key swap, FY→annual, CHECK validated in its own
        file, `security-statements` 410 and `pending_statements` dropped, `check_derived_metrics`
        keyed by provider, four skills) and muffin-ingest#128 (the provider key, no guard). Rolled
        back on production: swap 0.4 s, validate 11.3 s; on ten symbols the 297 `FY` rows come back
        as `annual` with identical data, and 47 Yahoo annual rows served beside a SEC year are now
        served once. Deployed with #464/#465 (run 40225521420), then the ingest roll.
- [x] 3. Library (`providers/sec_edgar.py`, the facets, `Unchanged`), with fixtures and the
      measurements under the spec's *Still to measure*.
      - 2026-10-26: measured (spec *Measured 2026-10-26*); none changes a numbered decision.
      - 2026-10-27: #135 (transport, daily index), #138 (submissions) and #139 (the fiscal
        calendar, 20:10 UTC) merged. Three calendar rules changed on measurement (spec *Step 3*): a regime labelled
        from its newest year (Walmart's early tags), quarters by position (Greif), a stray report date
        dropped. Left: `sec_facts.py` (statement rows), `insider.py`, `writers.retract_unproduced`,
        `partitioned.Unchanged` plus zstd. `disclosure_source_code` lands with step 4's writer.
      - 2026-10-27 evening: #140 (company facts to statement rows; placed by calendar period, not
        day band, so Costco's 112-day Q4 counts), #141 (insider, both lanes), #142
        (`retract_unproduced`) and #143 (`Unchanged`, zstd) merged: **the library step is done.** **Decision 9 amended by the user:** Form 4s
        are read by our own XML reader, because edgartools' parser fetches each owner's submissions
        from SEC inside stage 2 and rewrites names and values. Measured (spec *Step 3*): every insider
        quarter since 2006 is ~8 M rows; `xbrl_concept` lacks several lines in one taxonomy, so parity
        in step 6 will list `sec` rows company facts do not replace.
- [x] 4. `defs/sec/` and `yahoo_fiscal_calendar`, lanes STOPPED except `new_sec_filers`. **Done
      2026-10-29** (#145-#147 rolled 21:54 UTC; the grid's keys filled by hand in step 6).
      - 2026-10-28: the schema half is muffin-deployment#475 (`xbrl_fact_concept`, decision 14 by the
        user on 2026-10-27; `sec-xbrl` rows in `metric_source_field`; `disclosure_source_code`;
        `check_derived_metrics` sampled per source). Replayed on the node and rolled back on
        production; deploy outside 00:00-02:15 and 03:30-06:00 UTC.
      - 2026-10-29: #475 **deployed** 19:45 UTC (verified, spec *Step 4*). muffin-ingest #145 (the
        insider lanes) and #146 (the filer lane) merged; #147 (filer checks, `yahoo_fiscal_calendar`
        kept out of the running company job until step 7, the derivation reads `sec_statement`)
        open. Gate: roll, then `new_sec_filers` adds ~3,420 keys and nothing asks SEC.
      - 2026-10-29: market-verify had been red since at least 10-23 (offset paging timed out);
        muffin-deployment#476 and #477 fixed it, green 21:40 UTC.
- [x] 5. Local tiny subset. **Done 2026-10-29** on a database built from the migrations on the
      node (spec *Step 5*): 14 filers, 72 requests, every lane; two defects fixed in muffin-ingest#148.
- [x] 6. Live tiny subset and parity, recorded in the spec. **Done 2026-10-30** (spec *Step 6*): four
      filers and three Form 4 days, seven runs, `throttled 0`; every `sec-xbrl` metric difference
      explained (348 share-count currencies, 10 split-adjusted Apple EPS, 5 restatements), no filing
      or metric lost, segment markers untouched, the edge's 13 insider rows all matched. The Yahoo
      calendar ran by hand on five companies plus Apple: every Yahoo statement labelled, Apple's SEC
      calendar untouched.
      - `new_sec_filers`' first tick was cut off by the 21:54 roll and left `STARTED`; with a 6-hour
        interval it would not run again until ~03:54. The grid was filled by hand at 22:20 with the
        sensor's own logic: **3,726 keys** (more than the ~3,420 estimated).
      - **Check-in 2026-10-30:** the sensor ticked at 03:54:07 and skipped (nothing new), and the cut-off
        21:54 tick resolved. Every run since 23:30 succeeded: the price night (100 runs, 00:00-02:17),
        FX and indices, 218 asset-job runs (derivation, symbology rungs), the company lane (18 runs,
        03:30-06:09), 8 heartbeats. **market-verify's scheduled run at 10:19 UTC passed**, its first
        scheduled pass since at least 10-23.
- [ ] 7. Schedules and `sec_filers_due` on. **7 is done** (7a 2026-10-30, 7b 2026-11-02). 8. Backfills:
      the CIK grid (**done** 11-02), every insider quarter since 2006, Form 4 days since 04-01 (the
      `sec_days` grid's start), the label and derive drain. **What step 8 leaves, and the order:**
      [note](docs/deferred/2026-11-02-the-sec-history-backfills-and-the-label-drain.md).
      - [x] The insider data-set history, 2006q1 onward, oldest first, stopping if the disk alert's
            measure passes 76% (~5 GB, projected ~70%). **Done 2026-11-07** (below).
            **Batch 1 done 2026-11-03** (`tbixaful`, 2006q1-2007q4, 12:19-12:24, after the filer
            sensor's tick freed the `sec` pool): 16 of 16 materialisations, **607,574 trades**
            (52,000-86,000 a quarter), `collapsed` 0, `malformed` 0, `retracted` 0. Per quarter:
            11-17 MB of zip kept raw (114 MB in all), ~1 minute, 16,000-27,500 tracked filings
            against 37,500-56,400 untracked. `insider_trade` 71 MB -> 419 MB (~575 bytes a row);
            `/mnt/data` 64.52% -> 65.36% by the alert's measure over 33 hours (background growth
            included). The 73 quarters left (2008q1-2026q1) project to ~70%. 11-04's window passed with the session
            idle; the rest runs from the 11-05 check-in.
      - [x] Then Form 4 days 2026-04-01..07-31 (the lane skips days a held data set covers).
            **2026-11-29 audit:** Done 2026-11-07: every Form 4 day since 04-01 is collected (CLAUDE.md, "The SEC history loaded").
      - [ ] ~2026-11-06, after the rotation: the Yahoo label drain read by reason
            ([note](docs/deferred/2026-11-02-a-yahoo-calendar-is-observed-not-stated.md)), then
            COST's quarterly table.
      - 2026-10-30: split in two. **7a** (muffin-ingest#149, **rolled 18:14 UTC**): `sec_daily_index`
        RUNNING and `yahoo_fiscal_calendar` in the company job; the 10-31 11:00 dry run asks 7 days. **The CIK grid goes first, by hand, from 11:00
        UTC 10-31** (one 50-filer chunk measured for time and memory, then the rest inside
        11:00-20:00), because `sec_filers_due`'s first tick makes every never-collected filer due:
        ~75 runs holding `sql` for ~5 hours from whenever it starts. **7b** then starts the sensor.
      - 2026-10-30 evening: the insider summary counted the edge's rows and the lane's alike;
        muffin-deployment#478 (deployed 18:42) counts an edge row only on a day the lane has not
        collected, and #151 turned the index back on (18:48). The Form 4 backfill for 08-01..10-30
        (`eonhkokd`) started 18:49. 04-01..07-31 runs in a later window. The insider data sets
        wait for disk: `/mnt/data` at 78% (alert at 80%), so they follow the overdue contract
        that drops `security_price` (5.3 GB), which needs a deploy and so a new Cloudflare token.
        muffin-ingest#152 (an empty upsert reported `changed=-1`) merges after the backfill.
      - **The Form 4 backfill ended 20:52 UTC:** 89 runs, all SUCCESS, 08-01..10-26 (87 days).
        24,396 Form 4s named, 22,945 answered, **55,863 trades inserted**, `collapsed` 0. Lane rows
        57,415 over 2,756 securities against the edge's 70,028 over 1,633; the summary covers 2,713
        securities and reads in 53 ms. **Seven days are short**: SEC answered 7 of 23,033 requests
        with a 503 or 504, each stopping its day (08-13, 08-17, 08-19, 09-22, 09-24, 09-25, 10-05;
        1,443 unasked). All seven answered 200 when asked again. Nothing re-asks a short day, and
        the schedule's run key never asked any day twice: muffin-ingest#154. The seven are re-run
        by hand after the roll; 09-28 also holds one 404.
      - **2026-10-31 09:52 UTC: #152, #153 and #154 rolled in one roll**, nothing in flight. The
        three SEC instigators read `DECLARED_IN_CODE` (`sec_filers_due` stays STOPPED). Dry runs on
        the deployed code: the 11:00 index tick asks only 10-30; Monday's data-set tick asks 2026q2
        and 2026q3. `short_form4_days` named exactly the eight days above. Backfill `hhmxozev`
        re-asks them (09:53).
      - **`hhmxozev` ended 10:02: 8 of 8 SUCCESS.** Six days are whole (`named` = held + answered),
        1,429 Form 4s answered and 3,384 trades inserted, `collapsed` 0. 09-25 and 09-28 each keep
        one filing the index names and SEC answers 404; both are outside the lookback, so nothing
        re-asks them.
      - **The alerts that morning (10:00):** `muffin-disk-filling` (`/mnt/data` 80.5%: http-cache
        29.0 GB, database 27.6 GB, raw 6.3 GB; +1.45 GB since 10-30) needs #479 and a cache
        retention change, so a deploy and a new Cloudflare token. `muffin-backlog-flat` had fired
        since 10-29 on two dropped backlogs' old samples: muffin-deployment#480, which also waits
        for a deploy (it clears by itself at 11-01 19:04). `muffin-cache-hit-ratio-collapsed`
        fires with the cache shown working:
        [note](docs/deferred/2026-10-31-the-cache-hit-ratio-alert-measures-the-traffic-mix.md).
        `muffin-dagster-run-failed` was the run the 10-30 18:48 roll killed and failed.
      - **`sec_daily_index` since the #154 roll, read 2026-11-01:** both 11:00 ticks SUCCESS, each
        asking only yesterday. 10-31 asked 10-30: 244 Form 4s named and answered, 503 trades inserted,
        `collapsed` 0, 76 s. 11-01 asked 10-31, a Saturday: the weekend marker, no request, 23 s.
        `every_business_day_has_an_index` and `form4_days_are_complete` passed both times
        (`short_days=none`).
      - **2026-11-01: the CIK grid, measured and projected.** The contract (#479) and #480 deployed
        at 12:11 (`/mnt/data` 80% -> 75.3%). Two 50-filer chunks:
        - **Chunk 0** (`yqzeebno`, run 12:23): 121 s, peak 1.27 GiB of 2.5, 171 SEC calls,
          212 MB fetched, `throttled 0`. It wrote 25,542 filings, 10,572 statements and
          7,587 calendar periods. Its derivation took 36 s (81,258 metrics, 26,961 TTM).
        - **Chunk 1** (`dveoxolv`, 12:53): 143 s, peak 1.37 GiB, and a 37 s derivation.
        - **Disk per chunk:** raw +19-23 MB and the database +11-14 MB, so ~34-40 MB.
          Chunk 0's `df` showed +103 MB, but that delta spanned 27 minutes of background growth.
          During chunk 1 the grid itself stored nothing in http-cache (228 `BYPASS` on
          `sec-data`); the cache's +17 MB was the edge's segment handler.
        - **The disk alert's measure is not `df`'s `Use%`.** It divides free space by the full
          size, which includes the reserved blocks, so it read 75.3% where `df` said 74%. Headroom
          to 80% was 4.7 GB, not 5.8.
        - **Projection:** 73 more chunks at ~40 MB is ~2.9 GB, and background growth (~0.8 GB a
          day, Prometheus 10-30..11-01) adds ~0.2 GB over the drain, so ~78.5%. That is under 80%,
          so the rest runs: 500-filer batches from 13:00, stopping before a batch if the alert's
          own measure passes 79% or the clock passes 19:15 UTC.
        - **What it leaves:** ~1.5 GB of headroom, which background growth uses in about two days.
          The insider data sets (+~5 GB) cannot run until there is room.
        - **The first 500-filer batch corrected the per-chunk figure.** `rluvwzhc` (13:00-13:27,
          10 runs, all SUCCESS) moved the alert's measure 75.25% -> 76.44%, three times the
          estimate. By component: raw +181 MB, database +233 MB, and Postgres WAL 304 -> 1,024 MB
          (+720), which is bounded by `max_wal_size` and recycles from there. So the grid costs
          ~0.83 MB a filer, ~2.6 GB for the remaining 3,126, and projects to ~79%. The driver's
          79% stop still guards it, and the volume cleanup below takes ~11 points off.
        - **Batch ac failed one run on a calendar defect, fixed the same evening.** Equinor's 20-Fs
          of 2003-2018 carry their filing dates as report dates. They made a March calendar and a
          25-day year whose H2 ended before it started, and `fiscal_period_check` failed the run's 50
          filers. 233 annual reports in ~100 securities carry such a date; counting 10-Qs, 215 grid
          filers do. muffin-ingest#159 (rolled 17:42) leaves those reports out and never writes an
          inverted period. The 1,601 collected filers were replayed with `reparse` (`hhwxeeer`, no
          SEC request; muffin-deployment#485 lets `backfill` pass op config), and the grid resumed
          at batch ad. The spec's Step 8 has the detail.
          **The re-parse (`hhwxeeer`, 33 runs) parsed all 1,601:** 172 calendars replaced, 1,415
          unchanged, 640 same-day reports dropped (annual and quarterly), 0 inverted periods.
      - [x] 2026-11-01 — [a report dated days before its filing is not a year end either](docs/deferred/2026-11-01-a-report-dated-days-before-its-filing-is-not-a-year-end.md).
            126 annual reports sit 1-14 days before their filing. **Decided (the user): a 14-day
            window**, for annual and transition reports only, since 10-Qs are filed fast (91
            month-end quarter ends at 8-14 days). muffin-ingest#160, rolled 19:26 with #161.
            **Re-parsed the same evening** (`cpwohusz`, 53 runs, all SUCCESS, no SEC request):
            all 2,601 collected filers, 23 more calendars replaced, 790 annual and transition
            reports left out under the window, 0 inverted periods. The note's query returns 0
            regimes.
      - **Where the grid stands, 20:15 UTC:** batches ad and ae (`epqwgqnl`, `ezxlghot`) ran 10 of
        10 each on #159, so 2,601 of 3,726 filers are collected. Batches af, ag and ah (1,126) run
        from 11:00 on 11-02, the first to meet #160 on their first pass.
      - 2026-11-01 — the derivation failed twice at the 120 s timeout (14:17, 18:47). A `derive_ttm`
        call's cost is the rows it writes: a page of 1,000 took a whole grid batch's re-queue in one
        statement (237,035 rows in 222 s when it succeeded). muffin-ingest#161 pages it at 100.
        Ruled out first: page size with nothing to write (1,000 SEC filers, 27 s, rolled back) and
        lock waits (no `security_metric` writer in either window).
        **Not yet tested under load.** The first derivation after the roll (19:47, 57 s) found 67
        statements and 3 TTM securities and drained each in one page: a re-parse rewrites only
        what changed, so it queued little. Tomorrow's batches are the first real re-queue; read
        `ttm_pages`, `ttm_written` and `ttm_stopped` on the derivations that follow them.
      - **Check-in 2026-11-02 (read 08:50-11:20 UTC):**
        - `sec_daily_index`: both ticks since the last check SUCCESS in 23 s, each a weekend marker
          with no request (10-31 on 11-01, 11-01 on 11-02); `every_business_day_has_an_index` and
          `form4_days_are_complete` passed (`short_days=none`). The insider data-set tick is 11:45.
        - Derivation: all 31 `derived_security_metrics` runs since the 19:26 roll SUCCESS. The one
          after the company lane (created 03:47) took 187 s: 43,934 statements into 299,182
          metrics in 22 pages, then 1,638 TTM securities into 19,452 rows in 17 pages of 100, both
          `drained`. A first, modest test of #161; the grid batches (~240,000 TTM rows each) are
          the real one.
        - The company lane's calendar step (`yahoo_fiscal_calendar`) ran in all 18 runs over 1,764
          securities: 1,619 calendars from Yahoo, 129 kept their SEC calendar, 16 had no annual
          periods, 0 inverted, 43,014 statements labelled; 54 checks passed.
        - The grid stands at 2,601 of 3,726; batches af-ah start with the 11:07 check-in.
          `sec_filers_due` is not started.
      - **The CIK grid is complete, 2026-11-02 13:16 UTC: 3,726 of 3,726 filers collected.** af
        (`vtoneoco`, 10 of 10 runs, 2,985 s), ag (`wpjiligj`, 10 of 10, 2,185 s) and ah
        (`erntqocq`, 3 of 3, 928 s) all COMPLETED_SUCCESS; `/mnt/data` 63.95% -> 64.30% by the
        alert's measure. **#161's TTM page held under load:** af's derivation (11:33, 176 s) took
        50,670 statements into 287,248 metrics and 466 TTM securities into 87,527 rows in 5 pages;
        ag's (12:17, 125 s) 30,818 into 167,548 and 449 into 44,456 rows in 5 pages; ah's (13:04,
        40 s) 540 and 18. All drained, no statement timeout.
      - **Monday's insider data-set tick (11:45) asked 2026q2 and 2026q3** and logged "SEC has not
        published … yet" for each; both runs SUCCESS, nothing claimed, no failed run. That is
        muffin-ingest#153's closing condition.
      - **`sec_filers_due`'s first tick, counted after the grid:** with the module's own rule
        (`filers_due` over index day 11-01, a Sunday): 115 filers due, all on their floor day,
        none never-collected, in 61 runs; the deployed sensor's dry run agrees (61 run requests,
        next cursor 2026-11-01). Before the grid the same count was 1,210 filers in 67 runs.
      - **Step 7b live, 2026-11-02:** muffin-ingest#158 (rebased on main; its `definitions` check
        had failed on one 101-column docstring line) merged 17:20 and rolled 17:22 (all three
        services `f50680d4…` -> `b688a6d2…`, pinned). The old daemon began the first tick at
        17:21:45 and launched one run before the roll replaced it; the new daemon resumed the tick
        at its next interval and launched the other 60 from 17:36 to 17:48, ~12 s a run. Run keys
        kept it from relaunching the first: 61 runs in all.
        **61 of 61 SUCCESS (17:22-18:25, 41 s each), and none asked SEC anything:** all 3,026
        filers in the chunks were `not_due` (0 calls), every partition `Unchanged`, all four checks
        passed. The floor visits a filer, but the asset asks only when the stored answer is past 30
        days (submissions) or 90 (company facts), and the grid collected everyone in the last three
        days. So until ~12-01 the daily floor costs ~40 min of `sec`/`sql` for nothing, then turns
        into the refresh itself, spread over the month. Filers named in a new index day are asked
        at once.
        - [x] 2026-11-03 after ~11:15 UTC: the first tick on a weekday index (11-02): the filers it
              names asked and answered, `throttled 0`, outcomes summing to `requested`.
              **Read 2026-11-04 for both weekday ticks.** Each launched **75 runs** (11:08-11:23),
              all SUCCESS, ~50 s each, so the tick holds `sec` and `sql` until ~12:15. `throttled 0`;
              outcomes sum to `requested` = 3,726 for both specs. 11-03: submissions 289 answered +
              3,437 not due, company facts 79 + 3,647, 368 filings named. 11-04: 415 + 3,311 and
              185 + 3,541, 600 named. **A weekday tick visits the WHOLE grid**: the filers one day's
              index names fall in every 50-filer chunk, so all 75 chunks run every weekday, not
              only on floor days ([note](docs/deferred/2026-11-02-the-sec-lane-materialises-every-visited-filer.md)).
      - [ ] **2026-11-02 — the edge's segment queues time out on the grid's filings** (alert
            `muffin-resource-stalled`): `security-kr-segments` and `security-in-segments` have failed
            every run since 11-01 13:24 and 14:32. All three queues are EMPTY (19.5 s, 13.7 s and
            2.5 s for 0 rows): the grid's growth of `security_filing` flipped the planner to a
            nested-loop join over `fund_holding_current` (260 M rows filtered). Recommended: retire
            the two parsers until Phase 6.
            [Note](docs/deferred/2026-11-02-the-segment-queues-time-out-on-the-grid-s-filings.md).
      - [ ] **2026-11-02 — openbb-api at 85% of its 1 GiB limit** (alert
            `muffin-container-near-oom`): 800-820 MiB for days, back to 810 within six hours of its
            10-31 restart, and 870-874 since 11-01 afternoon. A plateau, not a leak; the service was
            OOM-killed at this limit once before. Options: raise the limit (the node has room), or
            accept the alert as an early warning and leave it.
            [Note](docs/deferred/2026-11-02-openbb-api-sits-at-its-memory-limit.md) (884 MiB, 86%, at
            22:40 UTC).
      - [x] 2026-11-02 — Phase 5 findings, each a note:
            - [a quarter is derived from year-to-date facts](docs/deferred/2026-11-02-a-quarter-is-derived-from-year-to-date-facts.md):
              SEC cash flow has Q2 17,247 and Q3 16,420 rows against Q1's 37,780; where to build
              it is the user's call.
            - [two SEC clients](docs/deferred/2026-11-02-two-sec-clients.md): the CIK map and N-PORT
              still reach SEC on plain httpx.
            - [the SEC lane materialises every filer it visits](docs/deferred/2026-11-02-the-sec-lane-materialises-every-visited-filer.md):
              ~21,000 materializations a day for a tick that asks SEC nothing; the user's call.
            - [an amended Form 4 restates the original](docs/deferred/2026-11-02-an-amended-form-4-restates-the-original.md):
              ~400 of 61,302 lane lines counted twice or with the value they corrected; the user's
              call.
            **2026-11-29 audit:** Each finding is tracked by its own note.
      - [ ] 2026-11-01 — [the http-cache is bounded only by a 40 GB cap](docs/deferred/2026-11-01-the-http-cache-is-bounded-only-by-a-40-gb-cap.md).
            **Decided the same day (the user):** keep the 40 GB cap and `inactive` as they are, and
            keep the cache, and anything a node replacement would lose, on the block volume. Room
            comes from reclaiming 152 leaked anonymous volumes (11.1 GB: 84 throwaway Postgres
            databases from schema replays, 30 RabbitMQ restarts, 4 Redis, 34 empty) and growing the
            data volume to 105 GB, the last of the free 200 GB. Buying more was offered and declined
            for now. muffin-deployment#482 (prune-volumes action, RabbitMQ named volume, rescan
            before resize, 105 GB) and muffin-ingest#157 (throwaway Postgres removed with `-v`).
            **Done the same afternoon.** #482 merged 13:34; `prune-volumes confirm=prune` removed all
            152 (11,166 MB), `/mnt/data` 76% -> 64% by `df`; the deploy (plan: the volume `100 -> 105`
            in place, 0 to destroy) grew the filesystem online to 102.8 GiB, restarted RabbitMQ onto
            `muffin_firecrawl-rabbitmq-data` with hostname `firecrawl-rabbitmq`, and left the three
            Dagster containers untouched (StartedAt 10-31 09:51 before and after). The grid's second
            batch ended at 62.9% by the alert's measure. Projection: ~65% once the grid ends, ~70%
            once the insider history lands, then ~2.5 GB a week, so 80% in about a month.
            muffin-ingest#157 merged 20:16 without a roll (skill docs only).
      - [x] 2026-11-01 — the hit-ratio alert becomes an hourly canary (the user chose option 1 of
            [the note](docs/deferred/2026-10-31-the-cache-hit-ratio-alert-measures-the-traffic-mix.md)).
            Built in muffin-deployment#483: http-cache's own `/canary`, asked twice hourly from cron,
            the second must be a HIT; `muffin-cache-canary-missed` replaces the ratio rule through
            `deleteRules`. Tested on the node (MISS, HIT, HIT; with `proxy_no_cache 1`, MISS, MISS).
            Deploys after the grid, because the config change restarts http-cache.
            **Deployed 2026-11-01 20:27 UTC**, between grid batches. Run once by hand at 20:28:
            `first="MISS",second="HIT"`; Grafana holds the new rule and not the old one; nothing
            firing after the restart. Cron runs it hourly at :17.
      - [x] **2026-11-04 — market-verify red since 11-02, four causes, three of them Phase 5's
            grid.** GitHub has started the 03:30 UTC cron 6-8 hours late (09:13 on 10-27, 11:10-11:31
            on 11-02..11-04), so each run lands inside the filer sensor's weekday tick (11:08-12:15).
            - `check_derived_metrics` (11-02..11-04) and `check_quarter_is_a_quarter` (11-02) answered
              HTTP 500: both read the newest rows by `fetched_at`, which no index serves, a parallel
              scan of 6.8 M rows. **Fixed in muffin-deployment#487** (merged 11-04, no deploy needed):
              lower bounds on `security_id` through the primary key. Run against production: 1,547
              values compared in 6 s; quarters median 1.05 over 222 fiscal years.
            - `check_one_period_one_point`: 121 then 122 pairs against 120 known. One is 355690.KQ, a
              KOSDAQ REIT from the 11-02 wave (six-month years served as annual); raised to 122 in
              #487. 120 of the 122 pairs have an unlabelled row, and every one of the 922
              same-label pairs is SEC beside Yahoo within 7 days. Each weekly wave can add such
              REITs, so the label re-key (step 11) should follow the label drain directly.
            - `data_defect` as anon `57014` (11-04): 0.9-1.3 s quiet, 0.9 s of it the
              `duplicate_constituents` arm over `sector_constituents` (per-row industry lateral,
              13,058 loops, plus `security_symbol`). The rewrite, measured rolled back on production:
              whole view 1,323 -> 218 ms, IT page 153 -> 88 ms, 0 rows different.
              **muffin-deployment#488**, green (11 checks), replayed on the node (113 tests, three
              mutations caught). **Deployed 11-04 20:38 UTC** (the user approved). Verified: the
              migration is applied, the Dagster containers did not restart (StartedAt 11-02 17:21),
              and as anon after the backup the sector page reads in 92 ms; `data_defect` 0.36 s.
            - `security-kr-segments` / `security-in-segments` stalled. **Decided 11-04 (the user):
              retire both until Phase 6.** muffin-deployment#489 (RETIRES, 410, pg_cron jobs
              removed; views and tests kept). **Deployed 11-04 22:15 UTC** (the user approved):
              both answer 410, `cron.job` no longer holds their jobs, `muffin-resource-stalled`
              stopped firing. The next market-verify should pass the segment check.
            **2026-11-29 audit:** Done: muffin-deployment#487 and the `sector_constituents` migration (CLAUDE.md, "A gate that runs whenever GitHub gets to it").
      - [ ] **2026-11-07 ~00:00 UTC — the 11-06 check-ins of 11:41 and 12:31, read at night.**
            - **The label drain is nearly done**
              ([note](docs/deferred/2026-11-02-a-yahoo-calendar-is-observed-not-stated.md)).
              Unlabelled Yahoo rows: annual 74,465 -> 2,158, quarter 67,102 -> 1,912, half
              1,536 -> 55; Yahoo calendars 3,552 -> 9,308. The reasons:
              - 62 securities last visited 10-30 before the calendar step joined the job;
                re-read ~11-10, once the rotation has been back;
              - Yahoo periods outside the span of a SEC calendar, which replaces Yahoo's;
              - quarters more than 10 days from a SEC quarter. COST still shows three quarters
                twice (Yahoo's month-end against Costco's Sunday, 13-21 days apart). A labeller
                rule is for the user.
            - **market-verify 11-06 failed on three checks, two of them load, not data.** The run
              started at 11:16, inside the SEC weekday tick (11:08-12:24):
              - `data_defect` as anon: `57014` (1.1 s cold, 0.4 s warm at midnight);
              - `check_segments_reconcile`'s sampling read: HTTP 500 at the 8 s ceiling (0.22 s
                quiet);
              - the 123-pair tripwire.

              GitHub has started the 03:30 cron at 09:13-11:31, later each week, so it now lands
              in the tick. For the user: hold the job until the tick ends, retry, or move it.
              `check_derived_metrics` already compares `sec-xbrl-ytd` (521 values) and passed.
            - The 12:31 check-in's SEC work (the whole-grid re-parse, the insider history) arrived
              after 18:30, so it moves to the 11-07 window. The deploy of #492/#493 is the 02:21
              check-in's.
      - [ ] **2026-11-08 — the user: "go ahead with roll and deploy, you don't have to ask me every
            time."** Recorded as a standing authorization in memory (merged changes only; the run
            windows and in-flight runs still apply).
            - **muffin-ingest#164 rolled** 12:45 UTC, nothing in flight. **#497 deployed** ~12:55:
              the retired backlogs left `backlog_drain`, and nothing reads FLAT.
            - **muffin-deployment#498 deployed** ~13:05: `muffin-coverage` gets 300 s (the 11-08 05:23
              run was cancelled at 120 s) and `insider_trade` vacuums at 1% new inserts. Autovacuum
              ran at 13:07; quiet, `coverage_current` 22.4 s and its `insider_trade` scan 33.2 ->
              17.6 s ([note](docs/deferred/2026-11-07-the-coverage-sample-reaches-its-120-second-bound.md)).
              **Next:** read `muffin-coverage`'s durations in `cron.job_run_details` for a week, from
              11-09 05:23.
            - **The whole grid re-parsed on #164's calendars** (`pyufqdue`, 75/75): 49 calendars
              replaced, exactly as predicted; 29 statements changed, 85 retracted, 48 relabelled.
            - **#496's check still failed on Magnera and Republic Airways**: the retracted statements'
              metrics had stayed (1,286 labelled orphans across the table). **Fixed in
              muffin-deployment#499**, deployed ~14:55: a delete trigger on `security_statement`
              plus a one-off repair. After one derivation, #496's check passes on production.
            - **#496 merged** 15:11 (rebased, 11 checks green). **market-verify green** on dispatch
              (run 42493578391), the first pass since 11-01; red 11-02..11-08 05:23.
            - **"The scheduler has stopped firing" was red from ~14:05, on a healthy scheduler**
              (`muffin-rotation` ran every 5 minutes). The hourly universe sample had been cancelled
              at its 60 s bound in 13 of 23 hours since 11-07 11:05. Timed part by part, 33.4 s of its
              ~52 s was `max(as_of)` over `insider_trade`, a sequential scan of 5.52 M rows since the
              insider history. **muffin-deployment#500**, deployed ~16:25: an index on
              `insider_trade (as_of)` (43 s to build, 38 MB, `max()` 0.06 ms) and 300 s for the job.
              A sample by hand took 17.5 s. I had fixed coverage that morning without checking its
              sibling samples, which this file already says to do.
            - **Waiting for the user:** the Yahoo analyst-actions design, market-verify landing inside
              the SEC tick, and Costco's doubled quarters (recommendations in the 11-06/11-07 entries).
      - [ ] **2026-11-08 evening — the user: "don't stop until done, or until there is some decision
            I have to make."** Four decisions asked at once (AskUserQuestion):
            - **Step 10 now** (not 11-10). **muffin-deployment#501**, deployed 21:01: the SEC family's
              handlers, plus the retired price-target, Tiingo and derive-classifications ones, and the
              Tiingo/Alpha Vantage modules, origins and http-cache locations. The four checked answer
              410; http-cache restarted 20:58 and the canary hits; Dagster untouched.
            - **market-verify: "verify only the data pulled by dagster, we don't care about edge
              functions."** **#503**, deployed: resource health, the frozen `*_missing_at` checks,
              segment reconciliation and spine, retention, and the edge probes left. The narrowed
              gate passed at 21:05. **Next:** read the 11-09 run, which lands in the SEC tick; if
              `data_defect` still times out as anon there, the timing question comes back to the user.
            - **Step 12's Grafana half: #502**, deployed: SEC requests by outcome and a refusals stat
              (Providers), "SEC filers behind their filings" from the check's history (Pipeline). The
              umbrella's skill mirrors were re-synced from their canonical copies (six had drifted).
            - **Analyst actions: approved as recommended (1a, 2a, 3a).** muffin-deployment#504
              (deployed: the key carries the provider and the action's timestamp, plus
              `security_analyst_action`), muffin-ingest#166 (`yahoo_analyst_action`, outside the job
              until a live run and a replay), muffin-ui#143 (reads the view, per-row currency).
              Record in the spec's *As built*.
            - **Analyst actions went further the same evening:**
              - the live run on six companies matched one action across providers by firm and day,
                and showed one action twice (Yahoo writes "B of A Securities" where finviz wrote
                "BofA Securities");
              - **#505**, deployed, serves each company from its best source alone, as a window:
                1.1-1.8 ms for AAPL as anon, against 147-168 ms as an anti-join;
              - **the replay over every stored summary** (backfill `swfbhjmr`, `--partitions
                grid:security`, a new option of the ops script): 129/129 runs, 410,213 Yahoo
                actions over 3,376 companies; the view serves 3,393, 17 of them from finviz alone;
                the UI is deployed and reads the view;
              - **muffin-ingest#167**, rolled 22:12, adds `yahoo_analyst_action` to the
                `yahoo_companies` job.
            - **Costco's doubled quarters: the user approved my recommendation** (25 days, quarters
              on a 52/53-week calendar only, nearest row wins). **muffin-deployment#506**, deployed
              22:06. Its one-time relabel labelled 106 Yahoo statement rows (47 quarters, the ten
              retailers), with none lost. All of COST's quarters are labelled, and the relabelled
              rows wait for the derivation's floor.
            - **Step 11: the user kept 2026-12-07** for the data drops. Measured for it: 44,542 `sec`
              statements, 71,497 legacy insider rows, and 48,936 edge `sec-xbrl` metrics with no
              statement at their key, which the filer lane can never reproduce
              ([note](docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md)).
              `EDGE_WRITES_FLOOR` stays: it is also the retry a failed eager request never gets
              (#167, comment only).
            - **Next:** the check-in on 11-09 at ~12:47 UTC (cron 132f25d1) reads market-verify inside the
              SEC tick, the first company run with analyst actions, and the Costco derivation.
            - **Cash-flow outflows: the user chose "negative".** The unit-flip alert of 11-07 03:06
              was the only uninvestigated alert left. Company facts state capex, buybacks and
              dividends paid as positive payments (0.98 / 0.74 / 0.94 of rows above zero), against
              Yahoo's 0.00 / 0.01 / 0.01. TTMs summed both: Apple's TTM capex read +189 m for the
              year to 2026-09-26. **muffin-deployment#507**, deployed 23:05:
              - `metric_source_field.sign` (-1 for `sec-xbrl`/`sec-xbrl-ytd`'s three payments);
              - `metric.is_outflow`, so the fourth-quarter guard keeps working for capex;
              - 249,501 rows negated in place in 117.6 s;
              - the 23:17 derivation run re-derived the TTMs of 3,358 securities (836 s, 217,339
                rows);
              - `check_derived_metrics` asserts served == sign × filing: 2,092 values pass on
                production, and the same check ignoring the sign fails on 806.

              The unit-flip alert fires once more after the 00:06 sample (the medians flipping
              back) and clears after 01:06. The Dagster-storage NoData notice at 23:00 and 23:10 was
              the scrape starved by the repair (5.69 GB actual). **The 11-09 check-in also confirms**
              `check_derived_metrics` passes in the scheduled market-verify, and reads alerts
              `--since` the previous check-in.
            - **Check-in 2026-11-09, read at 14:37 UTC:**
              1. **Alerts since 01:30: none.**
              2. **market-verify 11:55, inside the SEC tick: FAILED, on one check.** The view half of
                 `check_one_period_one_point` got `57014`. `data_defect` as anon and all 26 latency
                 probes passed under the tick, so the timing question does not go back to the user.
                 The view clusters a fiscal period across all of a security's metrics, so a
                 sixteenth of ids read 128,739 annual rows to return 1,000 revenue points (0.85 s
                 warm, 4.1 s cold, over 8 s under the tick). **muffin-deployment#509**, merged: a
                 rotating 256th (~40 securities, ~290 points, 51-214 ms). Re-dispatched at 14:45,
                 it passed (276 rows sampled). `check_derived_metrics` passed with the sign: 2,092
                 values.
              3. **The 03:30 company day:**
                 - 19 of 19 runs SUCCESS, and `yahoo_analyst_action` materialised in each;
                 - the counters sum: 1,836 summaries = 228 companies with actions + 1,596 without
                   the module + 12 absent;
                 - 10,286 actions, 48 changed; 0 retracted, 0 currency withheld, 0 unknown action
                   codes, 1 with no firm or date;
                 - Yahoo rows 410,213 -> 410,261 over 3,376 companies. The newest action is
                   11-07; Yahoo states none over a weekend.
              4. **The Costco relabels are derived:** 0 underived statements in the whole table,
                 and all ten retailers' quarters are labelled. COST's quarterly revenue reads 2025Q2
                 to 2026Q4, one label per quarter.
              5. **The samples:**
                 - `muffin-universe` has succeeded since 11-08 17:05 (#500) in 13-37 s. It failed
                   12 of 17 hours before that.
                 - `muffin-coverage`: 74.1 s at 17:23 and 102.3 s this morning, against a 300 s
                   bound (the 11-08 05:23 run failed at the old 120 s).
              - **Next:** the 11-10 check-in (12:43 UTC, cron f0a1dd22) also reads market-verify's
                scheduled run inside the SEC tick, now on the 256th sample.
            - **Audit of the deferred notes, docs and phase scope, 2026-11-09** (asked by the user):
              - **Closed eight notes that were finished but still read as open:** the price-target
                cached control, finviz's quote page, Tiingo's dividends, the visited-filer
                materialisations, the amended Form 4, the fiscal-year change, the first company
                rotation. Corrected one more: `a-resource-can-repeat` still put segments in Phase 5.
              - **Added 11-09 readings** to the notes that stay open: the Yahoo calendar (COST case
                fixed by #506), the insider schedule (two Mondays clean), the coverage sample, the
                http-cache cap (71.8%), and Dependabot.
              - **The rework design's family table** (§8) now shows Phase 4 done, Phase 5 done
                except step 11, segments and the regulators in Phase 6, Wikidata in Phase 7, and
                what already left on other paths. Also fixed: a duplicated §8 heading, four rows of
                `docs/data-ingestion.md` (outflow sign, statement currency, corporate actions,
                analyst actions), and the README's price-targets row (muffin-deployment#510).
              - **Open, with no phase or date owning them:**
                - ~~[half-years filed as quarters](docs/deferred/2026-10-10-the-edge-s-half-years-filed-as-quarters.md)~~
                  **closed 2026-11-14**: the lane retracts the twin (muffin-ingest#178, rolled
                  22:10) and a one-shot repaired the stored ones (muffin-deployment#515, deployed
                  22:2x): 1,978 quarter and 59 half twins deleted, 528 quarters re-filed as half,
                  0 twins left;
                - [the legacy market-cap readers](docs/deferred/2026-10-10-the-native-cap-readers-left-on-the-legacy-column.md):
                  five readers and two columns; Phase 4 step 10 passed without it;
                - [two SEC clients](docs/deferred/2026-11-02-two-sec-clients.md): small, no decision
                  needed;
                - [muffin-ingest's Dependabot PRs](docs/deferred/2026-10-26-muffin-ingest-s-dependabot-prs-wait-unmerged.md):
                  10 critical, 40 high, 13 PRs open.
              - **Scheduled 2026-11-09 (the user approved the recommendation):**
                - [x] **2026-11-10, ~13:17 UTC check-in. Read 2026-11-11, 15:27-19:45 UTC**
                      (the session was idle on 11-10, and this machine slept twice during the
                      read):
                      1. **Alerts since 11-09 14:38 UTC: none.** 687 Grafana log lines, no
                         `Sending alerts`, no evaluation or notification error.
                      2. **market-verify passed inside the SEC tick twice** (11-10 11:29, 11-11
                         11:17). Slowest anon read: 636 ms (P/E chart, weekly). No timing question
                         for the user.
                      3. **The Yahoo label drain**
                         ([note](docs/deferred/2026-11-02-a-yahoo-calendar-is-observed-not-stated.md)):
                         unlabelled rows fell to annual 1,306, quarter 903, half 23, each with a
                         reason. The 62 unvisited securities have calendars. **The "no annual
                         period" case is one security, VGC.TO**: ten quarters, no annual row, and
                         Yahoo's own `lastFiscalYearEnd` says 2025-12-31. **Anchor decision for the
                         user:** accept (recommended), or anchor on `lastFiscalYearEnd`.
                      4. **The half-year measurement**
                         ([note](docs/deferred/2026-10-10-the-edge-s-half-years-filed-as-quarters.md)):
                         12,679 rows over 5,900 securities.
                         - 9,229 (4,253 securities) are quarters either side of a quarter Yahoo
                           does not carry, mostly Q3 2025 in China. They are right.
                         - 1,745 (849) are balance sheets at half-year ends. Right under either
                           label.
                         - 1,699 (806) are the edge's `quarter` rows beside the lane's `half` rows:
                           2,542 rows to repair.
                         - The lane's cadence flips between visits and leaves both rows (26 + 11
                           securities).
                         - **Fix options are in the note, for the user.** Recommended: convert or
                           delete the duplicates, and have stage 2 retract the twin.
                      5. **`muffin-coverage` at 05:23:** 102.3, 121.0, 130.9 s on 11-09 to 11-11,
                         against 300 s. All six runs succeeded. Every pg_cron sample succeeded for
                         three days (`muffin-universe` max 69.1 s).

                      As scheduled, it replaced the 12:43-local one, which
                      fell inside the SEC tick and predated today's rules. In order:
                      - the alerts since 11-09 14:37 UTC;
                      - market-verify's scheduled run inside the tick, on the 256th sample (#509);
                      - the Yahoo label drain: the 62 unvisited securities, and whether the "no
                        annual period" case appears;
                      - **the half-year measurement** (read-only): split the 12,848 rows into real
                        half-years and quarters missing between Yahoo windows, then propose the fix;
                      - the coverage sample's 05:23 duration.
                - [x] **2026-11-11, ~13:17 UTC.** Two SEC clients (a muffin-ingest PR) and the
                      Dependabot patch bumps, then Pillow 13 after the `pdfplumber` check. Rolled
                      outside 00:00–02:15, 03:00–06:20 and the SEC tick (11:00–12:30). Python 3.14
                      (#114) is not touched. **Done 11-11 19:50-20:02 UTC, read back 11-14:**
                      - **One SEC client:** muffin-ingest#169, rolled 11-11 20:02. Every N-PORT
                        sensor tick since asked its 74 searches through `sec-fts`, all `BYPASS
                        200`; the fund directory ran daily. The CIK map runs Mondays at 04:00, so
                        its first run on the new client is 11-16
                        ([note](docs/deferred/2026-11-02-two-sec-clients.md), closed).
                      - **Dependabot: 100 open alerts to 0.** aiohttp, filelock, setuptools and
                        Pillow 13 (pdfplumber declares `>=12.2.0`; a PDF rendered) on 11-11;
                        soupsieve 4.0 (opened 11-12; bs4 declares `>=1.6.1`) and certifi in both
                        lockfiles on 11-14
                        ([note](docs/deferred/2026-10-26-muffin-ingest-s-dependabot-prs-wait-unmerged.md),
                        closed). Python 3.14/3.15, edgartools 5, structlog 26 stay open.
                      - **Alerts since the roll:** one rule, `muffin-dagster-run-failed`, 11-12
                        11:00-17:00, for `sec_daily_index` run `19fa4f3c`: the day after Veterans
                        Day reads "not published" until the next business day is listed, and the
                        11-13 tick proved the holiday. Correct behaviour failing a run;
                        **muffin-ingest#172** ends such a run claiming nothing, as the insider
                        lane already did. Without it, Christmas and New Year's Day (both Fridays)
                        would each have failed three days running.
                      - **My error, 11-14 11:07:** I rolled #172-#174 while today's `sec_filers`
                        wave was running (the SEC filer tick runs every day, Friday's index on
                        Saturday). My in-flight query printed the runs and the roll was chained
                        after it in the same command. One run was killed (`94c5427d`, filers
                        0000045012..0000061986), re-executed as `9dd0dbef` with its range; the
                        failed-run alert fires until ~17:08.
                - [x] **2026-11-16:** close the coverage-sample note if a week of runs stayed well
                      under 300 s.
                      **2026-11-29 audit:** 2026-11-29: 3 of 14 runs failed at 300 s on 11-22..24, before muffin-deployment#541; since then under 200 s (94.8 s at most on 11-28). Close after a clean week, on 2026-12-02.
                      **Closed 2026-12-04:** 20 runs since 11-25, none failed, at most 196.1 s
                      (65% of 300), mean 84.1 s. The note was already closed on 11-20.
                - [ ] **Step 11 POSTPONED (the user, 2026-12-05): nothing the edge wrote is
                      dropped until a Dagster lane reproduces it.** Measured that day: 271
                      statement periods only the frozen `sec` rows hold (51 companies; ExxonMobil,
                      BlackRock, Disney and Alphabet under earlier CIKs, SoFi's year before its first
                      10-K, EOG's calendar a day off), 38,103 unlabelled `sec-xbrl` metrics, 560 of
                      71,497 legacy insider rows unreproduced, 12 market caps. The frozen `sec`
                      source now ranks below every live one (muffin-deployment#577). Note:
                      [what the edge held](docs/deferred/2026-12-05-what-the-edge-held-that-the-dagster-lanes-do-not.md).
                      **Decided (the user, 2026-12-05):** earlier CIKs are detected from the 8-K12B
                      and verified by figures; the fiscal calendar matches within 7 days and admits
                      the year before a filer's first 10-K, then every filer is re-read from raw.
                      Calendar first.
                      **2026-12-05, built:** the calendar fix (muffin-ingest#229) and a stale
                      submissions page that was deleting quarters in production (#228; Arista Q1
                      2022 gone). Rolled 16:16. #228 read SEC's `filingTo`, which is not a page's
                      newest date, so its backfill held back half the filers; cancelled 16:32 and
                      fixed by #230 (count and earliest date; 1,016 filers held a stale page).
                      **Earlier CIKs, measured and decided (the user, 2026-12-05):** the predecessor
                      is named by its own deregistration and verified by figures (at least 20 shared
                      values before the succession, at least 30% equal; the most agreeing wins).
                      53 of 91 successors since 2010 verify. **Built** (muffin-deployment#579,
                      muffin-ingest#231): a read-only drive on production adopted Google for
                      Alphabet, TWDC for Disney and Exxon Mobil Corp for ExxonMobil, rejected
                      Norbord, and read Exxon's 2006-2025 and Disney's 2007-2019 into their history.
                      **2026-12-05 23:36, the first live parse of the 52 chains retracted 57
                      statements in six successors** (one calendar from both companies' reports).
                      Fixed in muffin-ingest#233: the successor is built alone and the chain only
                      adds; 0 lost, 5,517 gained over all 52, measured read-only.
                      **2026-12-06, live:** rolled 08:36 (one DART run killed, re-executed); backfill
                      `dzddtgqc` re-parsed the 51 predecessor keys at stage 2 (2 runs, SUCCESS by
                      10:17): `chain_rows` 4,663, `chain_row_held_by_successor` 809,
                      `chain_row_off_calendar` 20 (Biglari, as measured), `statement_changed` 373,
                      `statement_retracted` 57 (the bad parse's 5,574 additions less #233's 5,517).
                      Checked against production afterwards: each of the 52 successors' own
                      statements, parsed with no chain, is held (5,764 of 5,764, 0 missing), so none
                      of the 57 lost on 12-05 is still gone.
                - [ ] **Later:** 25 successors the deregistration search cannot name. Note:
                      [successors the search cannot name](docs/deferred/2026-12-05-successors-the-deregistration-search-cannot-name.md). Next: earlier CIKs (ExxonMobil holds no live SEC row),
                      then classify the orphan metrics and the 560 insider rows.
                - [ ] ~~**2026-12-07, step 11:**~~ (postponed, above) the drop list now includes the legacy
                      `security.market_cap` columns and their five readers. After the drop,
                      re-read SMFG's (8316) annual revenue: its edge `sec` rows read −¥2.30 T and
                      −¥1.83 T (openbb's SEC `total_revenue`) and outrank Yahoo (found 2026-12-04).
                      **2026-11-29 audit:** Notes: [retired-families columns](docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md), [native cap readers](docs/deferred/2026-10-10-the-native-cap-readers-left-on-the-legacy-column.md).

                These are session-only check-ins; a new session recreates them from these lines.
      - [ ] **Check-in 2026-11-07 11:13 UTC (Saturday).**
            - Alerts: `muffin-backlog-flat` and `muffin-backlog-stalled`, the retirement leftovers
              #497 fixes (replayed: `pending_eps_history` FLAT at 309, `pending_price_targets` 2,865
              with 15 samples, both last sampled 02:04). #497 is merged, not deployed; both clear by
              themselves (~19:05 today, ~02:05 on 11-08).
            - The 02:24 deploy carried #492-#495. #497 waits for the next deploy, and muffin-ingest#164
              (merged 02:39) is **not rolled**: no approval in the conversation.
            - market-verify 11-07 (10:31, before the tick): only the one-period tripwire, 123 pairs
              against 122. #496 closes it once #164 is rolled.
            - The Saturday filer tick: 74 of 74 runs, 11:01-12:12, after `sec_daily_index` read
              Friday's index.
            - **The whole grid re-parsed** (`mkaasrwf`, 12:12-13:23, 75 of 75 runs, no SEC request):
              278,510 lines computed, 462,786 agree with a stated figure and 18,929 differ (3.9%);
              derivation drained to 0. For SEC filers: `sec-xbrl-ytd` rows 28,562 -> 74,973 over
              2,973 securities; TTM free cash flow 33,802 -> **77,107** (10,382 on 11-04); TTM
              operating cash flow 55,802 -> **133,531** (11,746 on 11-04); quarterly operating
              cash flow 90,826 -> 152,187; distinct cash quarters Q1 37,827, Q2 38,199, Q3 38,743.
              [The YTD note](docs/deferred/2026-11-02-a-quarter-is-derived-from-year-to-date-facts.md)
              is done. It ran on the pre-#164 calendars: after the roll, re-parse the filers
              whose calendars change (49 in the grid-wide comparison), then confirm 0 labelled
              annual pairs under 300 days and merge #496.
            - **The insider history is done**: five backfills, 13:18-14:34, 73 quarters
              (2008q1-2026q1), all SUCCESS, `collapsed`/`malformed`/`retracted` 0 everywhere;
              4,667,336 trades, equal to the table's growth (746,544 -> 5,413,880 rows, 428 MB ->
              3.2 GB). `/mnt/data` 67.47% -> 71.95%. All 81 quarters 2006q1-2026q1 held.
            - **Form 4 days 2026-04-01..07-31 done** (`ouowexhn` 14:34-~18:15, 123 runs; re-asks
              `csztqyrl` 14 days and `wlgxzmam` 12 days, all SUCCESS, the last at 19:04). SEC
              answered 26 requests with its own 503 page (about 1 in 1,650), each stopping that
              day's run as designed; the second re-ask hit none. All 122 days complete: 49,822 Form
              4s named, 49,819 answered, 3 absent (404). 108,741 trades inserted, equal to the
              table's April-July Form 4 rows. Raw 781 MB. `/mnt/data` 70.81% at 19:05. The 2026q2
              data set is still unpublished; when it lands it replaces April-June.
            - **The coverage sample is at its bound**
              ([note](docs/deferred/2026-11-07-the-coverage-sample-reaches-its-120-second-bound.md)):
              `muffin-coverage` took 119 s at 05:23 today against `statement_timeout = '120s'` (43-84
              s on 11-05/06), and `coverage_current` read 67.7 s at 19:04. The insider load made
              its `insider_trade` scan worse: 926,730 rows inserted after the 14:21 autovacuum have
              no visibility-map bits, and the next insert-triggered autovacuum needs ~1.08 M.
              For the user: raise the bound and set the table's insert scale factor (recommended),
              or rework the view.
      - [x] **2026-11-06 — the user's answers (given ~23:50 UTC): deploy #492/#493, and retire finviz
            price targets with a Yahoo replacement.** The deploy was moved out of the 00:00-02:15 price
            night (#493's migration briefly locks `data_source`) to a 02:21 check-in, which also merges
            and ships **muffin-deployment#494** (`security-price-targets` retired, `pending_price_targets`
            dropped). The Yahoo analyst-actions design waits for the user
            ([spec](docs/specs/2026-11-07-analyst-actions-from-yahoo.md)): key with the provider and
            the action's timestamp, full history since 2012, finviz rows kept behind the view until
            the contract, `0.0` targets as null.
            **2026-11-29 audit:** Done 2026-11-08: deployed, finviz retired, analyst actions from Yahoo built (`docs/specs/2026-11-07-analyst-actions-from-yahoo.md` § As built).
      - [ ] **2026-11-05 — the check-ins of 11:19 and 12:23 reached the session at 22:15 UTC**, after
            the SEC window had closed, so the insider history batches (2008-01..2026-01) and the
            whole-grid re-parse did not run. Both wait for the 11-06 window, behind the weekday
            tick (11:08-~12:24): first the re-parse with its derivation drain, then the insider
            batches. Read at 22:15:
            - Alerts: only `muffin-backlog-stalled`, on `pending_price_targets`. finviz moved its
              quote page on or around 11-04 16:00 and finvizfinance no longer parses it, so the
              edge resource has advanced nothing since. For the user
              ([note](docs/deferred/2026-11-05-finviz-moved-its-quote-page.md)).
            - market-verify 11-05 (11:19): **the segment check passed** (the 11-04 retirement).
              The only failure is the one-period tripwire, 123 pairs against 122. Each promotion
              wave adds REIT pairs like these, so the step-11 re-key on fiscal labels is the fix,
              not another raise.
            - Disk `/mnt/data` 65.80% by the alert's measure (65.36% on 11-04).
            - Every lane succeeded today: 100 price runs (00:00-02:20), 19 company runs, 74 SEC
              filer runs (11:12-12:24).
      - [ ] **2026-11-04 — the seven decisions on Phase 5's notes (the user, all as recommended).**
            The permission check refuses a production deploy; the user approved the deploy (22:05-22:15
            UTC, muffin-deployment 3bc8cfa) and the roll (22:16-22:18, muffin-ingest d88a0c4) at
            ~22:00. Verified: four migrations applied, the Dagster containers untouched by the deploy,
            the roll pulled, SERVING, LOADED, all three services on the new digest, no run in flight.
            - 1, #488: deployed (above).
            - 2, the segment parsers: #489, deployed (above).
            - 3, openbb-api to 1.5 GiB: in #489, deployed; the limit reads 1,610,612,736 and the service
              sits at 21.8% after its restart. `muffin-container-near-oom` stopped firing. Its 24-hour
              peak on 11-05 was 598 MiB (39%). Re-read once its ~870 MiB plateau returns (~11-06)
              ([note](docs/deferred/2026-11-02-openbb-api-sits-at-its-memory-limit.md)).
            - 4, the company lane ahead of the re-ask: muffin-ingest#162 (priority 1; the short lanes
              move to 2), rolled 22:18; the loaded definitions read company 1, FX and indices 2. **Done
              11-05:** the first company run started at 03:30:45, the lane ended at 05:05 (it had
              been ending 05:49-06:19), and the 193 stale-miss runs followed until 06:18. The
              run windows in `muffin-deploy` and `muffin-dagster-operations` now say so (on
              muffin-deployment#493's branch). It was done when a night's company runs started within
              a minute or two of 03:30; then move the run windows in `muffin-deploy` and CLAUDE.md
              back to 03:30-~05:50
              ([note](docs/deferred/2026-11-02-the-company-lane-waits-for-the-stale-miss-re-ask.md)).
            - 5, computed quarters: muffin-deployment#491 (source `sec-xbrl-ytd`, priority 45),
              deployed, then muffin-ingest#163 (stage 2), rolled. **Live tiny subset 22:19 (backfill
              `xuzbjufe`, five filers, stage 2 only):** 130-154 lines computed per quarterly filer;
              computed cash quarters AAPL 36, COST 36, CIK 1367644 31, MSFT 0 (states its quarters),
              TSM 0 (20-F); all labelled and derived; AAPL's computed operating cash flow equals
              Yahoo's to the dollar (27.867, 28.702, 34.369 bn); TTM free cash flow AAPL 2 -> 45 rows
              (2014-2026), COST -> 61, CIK 1367644 -> 44. **11-05 weekday tick:** 584 filers
              parsed under the rule, 49,098 lines computed, 83,228 agree with stated ones and 3,630
              differ (4.2%, as probed); 13,205 computed rows over 530 securities. TTM free cash flow
              for SEC filers 10,382 -> 21,703, quarterly operating cash flow 55,768 -> 67,608, **but
              TTM operating cash flow only 11,746 -> 12,372**: `derive_ttm`'s fourth quarter
              required the year's own source, so `sec-xbrl-ytd` quarters formed no Q4. Fixed in
              **muffin-deployment#493** (`data_source.computed_from`; the 524 affected filers
              re-queued). Rolled back on production, AAPL's TTM operating cash flow went 4 -> 69
              rows, equal to the filed annual at every year end. Needs a deploy. Remaining: re-parse
              the whole grid inside the SEC window (`sec_filer_facts`, `reparse=true`, no SEC
              request) and compare TTM free cash flow for SEC filers with 10,382 rows over 3,351
              securities (11-04). Probe over 250 filers: operating cash flow Q2 59 -> 2,826 and Q3
              43 -> 2,786 against Q1 2,828; 627 of 636 within 1% of Yahoo's stated quarters
              ([note](docs/deferred/2026-11-02-a-quarter-is-derived-from-year-to-date-facts.md)).
            - 6, skippable outputs: Dagster 1.13.22 records an output for every partition of the run's
              range, so a skippable output saves ~2%. **Re-decided 11-04 (the user): accept, chart,
              prune later.** muffin-deployment#492 (`pg_database_size_bytes` per database on the node
              dashboard; `muffin-dagster-storage-large` at 20 GB; dagster 4.46 GB today), merged.
              **Not deployed**: the permission check refused it; it rides the next deploy
              ([note](docs/deferred/2026-11-02-the-sec-lane-materialises-every-visited-filer.md)).
            - 7, amended Form 4s: muffin-deployment#490 (the summary skips an original line a 4/A
              restates, keyed on owner, day, derivative flag and code), deployed 22:15.
              The data sets carry a 4/A as its own accession with no link to the original
              ([note](docs/deferred/2026-11-02-an-amended-form-4-restates-the-original.md)).
      - 2026-11-01 — a SEC 5xx keeps stopping the Form 4 run (the user; the spec's Step 8).
      - 2026-10-30: `sec_insider_datasets` stayed STOPPED, because it failed a run on every
        unpublished quarter. **Superseded:** muffin-ingest#153 (rolled 10-31) ends such a run
        claiming nothing, the schedule runs, and Monday 11-02's tick asked 2026q2 and 2026q3 with no
        failed run. [Note](docs/deferred/2026-10-30-the-insider-data-set-schedule-fails-until-sec-publishes.md).
      - After the drain, read COST's quarterly table: one column per quarter (on 2026-10-25 SEC's
        and Yahoo's dates for one quarter sat 13–20 days apart, so each showed twice).
- [x] 9. Retire the four edge resources. 10. Delete their handlers after 3 clean days. Also retire
      `security-eps-history`, unscheduled since legacy 138 but still reachable.
      - **2026-11-07 ~02:00 UTC: step 9 built and merged (muffin-deployment#495).** `security-xbrl`,
        `-filings`, `-filing-history`, `-insider` and `-eps-history` answer 410; rotation rows
        disabled; `muffin-filing-history` unscheduled; the five `pending_*` views dropped now (as
        `pending_price_targets` was), since the backlog alerts sample them; the flat-backlog rule
        no longer excludes `pending_eps_history` by name. `security_insider_summary` counts only
        rows naming their filing (the Form 4 lane covers filing days 08-03..11-05). Validated on
        production, rolled back: 2,758 securities kept, 8 change by 17 trades, no buyer or seller
        count moves. Node replay: bundle 114 objects, 113 tests, two mutations caught. Deploys with
        #492-#494. Step 10 (delete the handlers) from ~2026-11-10; the segments throughput panel
        keeps the two filing resources until then (`check_dashboards_can_render.py` derives its
        list from the handlers).
      - **Deployed 2026-11-07 02:24-02:38 UTC with #492-#494** (run 42329104918, after the price night
        ended at 02:24). Verified: four migrations applied; Dagster's three services kept their
        11-04 22:17 start; the six backlog views and `muffin-filing-history` gone; the five
        resources plus `security-price-targets` answer 410 naming their lane; insider summary 2,758
        securities; TTM operating cash flow 12,372 -> 18,326 rows with 1,105 securities still in
        `pending_ttm`; `dagster` database 5.01 GB against the new 20 GB alert. The stalled-backlog
        alert fired at 02:30, before the views went; it reads samples (last 02:04), so it clears at
        the next sample. To confirm.
      - **Check-in 2026-11-07 06:27 UTC: that prediction was wrong, and the flat-backlog alert now
        fires too.** Both rules judge a backlog for a while after its last sample, so retiring a
        sampled view fires them until the samples age out:
        - `muffin-backlog-stalled` reads 24 hours of `backlog_sample` and counts
          `pending_price_targets` (2,865, spread 0, 20 samples, last 02:04). It needs 8 samples in
          the window, so it clears at ~19:05 UTC today.
        - `muffin-backlog-flat` reads `backlog_drain`, which keeps a backlog until its last sample
          is a day old. `pending_eps_history` (309, FLAT) stays until ~02:05 on 11-08. #495 removed
          its name exclusion on the assumption that the view drops it at the next sample.
        - Nothing else counted: `pending_insider` moved (spread 112), `pending_cn_segments` drains
          ~1 an hour, `pending_metrics` 23,379 of spread.
        - The fix is to judge only backlogs whose view still exists, in both: muffin-deployment#497.
      - **TTM drained.** `pending_ttm` 1,105 -> **0**; TTM operating cash flow 18,326 -> **60,813**
        rows (12,372 before #493), TTM free cash flow 40,746.
      - **#164 not rolled: no approval in the conversation by 06:27.** At 06:29 the stale-miss
        backfill `tcnjghgc` was 208 of 241 runs done (24 s each), then 10 automation runs, so the
        `sql` pool is free by ~07:00.
      - **muffin-ingest#164 merged 02:39 (919ad1e), image built; the roll was refused by the
        permission check and waits for the user.** Grid-wide, old against new over 3,726 filers: 49
        calendars change, filers with canonical years overlapping by more than a month 27 -> 0,
        filers with labelled annual pairs under 300 days 6 -> 0, 21 short years relabelled `T`
        (the third rule, added after the first comparison: Seneca's August 1994 - March 1995).
        Roll before the 11:13 re-parse so it applies the fix; otherwise a second re-parse.
      **2026-11-29 audit:** Done 2026-11-08 (steps 9 and 10, the SEC spec's *Step 10*).
- [ ] 11. Contract with drop dates (the list, measured 2026-11-02: [the retired families leave columns
      behind](docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md), *the SEC
      family*); `check_one_period_one_point` re-keyed on fiscal labels, which
      closes [a fiscal-year change reads as a repeated year](docs/deferred/2026-10-10-a-fiscal-year-change-reads-as-a-repeated-year.md).
      - List the edge's own `sec-xbrl` metrics still unlabelled after the step 8 drain: `security-xbrl`
        wrote them straight into `security_metric` and only the derivation labels, so any period
        the filer lane does not reproduce stays unlabelled (Vodafone's 55 quarterly balance-sheet
        metrics, 2026-10-30). Decide per kind, as for the retired `sec` rows.
      - **2026-11-07: the re-key is built, as a draft (muffin-deployment#496).** Both rows labelled
        and under 300 days apart fails; an unlabelled row is a gauge. Measured: 123 pairs, 121 with
        an unlabelled row, 2 labelled (Magnera, Republic Airways). Those two are successor calendars
        whose years overlap by a quarter, which the "more than half" rule served twice; 31
        securities hold such overlaps, most from transition periods dated as twelve months. Fixed
        in muffin-ingest#164 (SEC calendars: a regime's first year starts after the previous one;
        the newer regime wins any overlap past a month). Order: roll #164 before 11:00, let the
        11:13 whole-grid re-parse apply it, confirm 0 labelled pairs, then merge #496.
- [x] 12. Grafana, docs, skills.
      **2026-11-29 audit:** Done with Phase 5 (2026-11-08); the phase header records only step 11 as open.

### Phase 6 — segments and the regulators — PLANNED 2026-11-09

Spec: [docs/specs/2026-11-09-segments-and-regulators.md](docs/specs/2026-11-09-segments-and-regulators.md).
Decisions 1–7 by the user, 2026-11-09:
- **Scope:** segments + regulators; macro and events become Phase 6b.
- **Port as-is, then drain.**
- **`security_segment` extended in place.**
- **PDFs:** whole, then pruned at 30 days or a 5 GB cap.
- **Filer grids:** with a 30-day floor.
- **SEC instances:** an asset of their own on `sec_filer`.
- **PDFs parsed in a memory-capped child process.**

Measured 2026-11-09: SEC segment runs fail 17% on `pending_segments` timeouts, and China has
31,169 annual reports unparsed at one a run.

- [x] 0. Spec, todos, rework table, deferred notes (this commit).
- [x] 1. Library port: `facets/segments.py` (muffin-ingest#168, 2026-11-10). The regulator
      modules are ported at their own steps (4-6), each against its own production rows.
- [x] 2. Validation and fixtures for SEC: 9,800 of 9,800 production rows, 0 of 2,800
      differential cases against the edge's TypeScript, five golden instances committed. The
      other regulators are validated at their steps.
- [x] 3. SEC: `raw_sec_instance`, `sec_segment`, `sec_instances_due` (muffin-ingest#174, rolled
      2026-11-14); live subset `changed=0` except 68 Equinor ownership moves equal in value; edge
      `security-segments` retired (muffin-deployment#511, deployed 11:46 UTC); sensor started
      (#175). Record in the spec's *Steps 1-3 as built*.
      - [x] **2026-11-16 check-in, read 2026-11-20:** the sensor's daily waves (13, 11 and 13 runs
            from 11-18 to 11-20) all SUCCESS; `every_sec_filing_was_read` PASSED at 12:19 on 11-20.
            The Monday 04:00 `weekly_registries` run (`a4ce365a`) succeeded on the new SEC client:
            10,404 filers. No segment-lane run has failed since 11-17.
      - [x] **Step 8, 2026-11-20:** all seven segment handlers and their modules deleted, not only
            SEC's (muffin-deployment#522), since every lane had three clean days.
      - [ ] [A parser bump re-reads a history raw does not hold](docs/deferred/2026-11-14-a-parser-bump-re-reads-a-history-raw-does-not-hold.md):
            **decided 2026-11-14: keep every instance whole.** Before the first version bump,
            grow the data volume by ~25-30 GB (paid). **Grown 105 → 135 GB on 2026-11-21**
            (muffin-deployment#524, the user's decision of 11-20), at 88%.
      - [x] **[An agent-named instance is read as "no instance"](docs/deferred/2026-11-14-an-agent-named-instance-is-read-as-no-instance.md)**
            **Closed 2026-11-20** (muffin-ingest#176; the note records it, this line had not).
            (found on the first wave, 2026-11-14 12:52): the edge's name rule rejects
            `scco-20260930x10q_htm.xml`, `form10-q_htm.xml` and the like, so 10 of 29 filings read
            "absent"; 7 of 11 carry segments when read. History: 64.7% of agent-filed filings have
            no rows against 24.2% self-filed. **Decided 2026-11-14: widen now and re-queue.**
            **Built and running:** muffin-ingest#176 (rolled 14:2x) widens the rule and makes a newer
            filing keep the rows it holds; muffin-deployment#513 re-queued 35,540 filings as
            "behind the parser". The re-read runs as paced backfills of `sec_segments` over
            `grid:sec_filer`:
            - **pass 1** `rwgskvng` (14:33): 8,521 read, 3,915 with no segments, 136,120 rows,
              23,906 kept by a newer filing, 26,675 left unasked (byte budget). One run OOM-killed
              in stage 2 on Principal Financial's raw file;
            - **pass 2** `cwxxzicl` (17:10, that chunk held back with `--exclude`): 7,452 read,
              3,558 with no segments, 106,813 rows, 17,496 kept by newer, 17,666 left. Two runs
              OOM-killed, in stage 1's merge, and one of them left a 272-byte stub of
              `0001295401.parquet` (removed; its filings were never stamped, so they are re-asked);
            - **the fix:** muffin-ingest#177 (rolled 22:10) writes one instance per row group, merges
              group by group into a file renamed over the old, and reads one filing at a time. On
              Principal Financial's file: 393 MB to read every filing, against 2,829 MB. The 1,504
              files written as one group were rewritten in place (each checked `equals` before its
              rename; 0 unreadable after);
            - **pass 3** `zlahfjut` (22:35, at `--priority -1` so the night outranks it, every chunk
              included): 75 of 75 runs SUCCESS, no OOM kill; 6,913 read, 3,177 with no segments,
              119,188 rows, 17,444 kept by newer, **12,322 left unasked**;
            - **pass 4** `szxovihm` (2026-11-15 13:27–15:00): 75 of 75 SUCCESS, no OOM kill;
              5,121 read, 1,838 with no segments, 106,414 rows, 15,407 kept by newer, **7,182 left
              unasked**;
            - **pass 5** `mlhkhrpd` (2026-11-15 23:25 – 11-16 06:35, paused behind the night): 75 of
              75 SUCCESS; 3,272 read, 1,293 with no segments, 59,530 rows, 9,724 kept by newer,
              **3,915 left unasked** (named 7,199 across only 602 filers: budget-bound);
            - **pass 6** `utsvbnmw` (2026-11-16 10:19, `--priority -1 --max-runtime 1800`), beside
              CNINFO pass 1: 76 of 77 runs SUCCESS (the NSE roll at 12:27 killed `d824fd21`,
              re-executed as `ff5cf4ef`); 2,099 read, 884 with no segments, 33,067 rows, 5,720
              kept by newer, **1,474 left**, under the sensor's 2,000 ceiling, so its daily waves
              read them (11-18 to 11-20).
      - [x] **2026-11-15 check-in (read 23:20 UTC):** no alert since the pass-2 OOM tail ended
            2026-11-14 23:30; the 11-15 night all SUCCESS (prices 2,500 = 2,458 + 8 empty + 34 not
            askable, throttled 0; company day 1,907 = 1,882 + 25, `alternatives_retracted` 0;
            0 yfinance quarter/half twins left).
      - [x] **2026-11-16 ~07:00 UTC:** read pass 5's counters; pass 6 launched 10:19.
      - [x] **Done 2026-11-20:** `every_sec_filing_was_read` passed at 12:19; the note is closed.
            Southern Copper's 12 10-Qs since 2023 now hold 1,139 rows across 11 of them.
      - **First wave, 2026-11-14 12:52 UTC:** 24 runs, all SUCCESS, max 30 s; 29 filings named,
        19 answered, 10 absent; 311 new rows; 0 retracted, 0 failed, 0 currency unknown; 29 marks.
      - [x] **2026-11-27:** the daily-index run for Thanksgiving (11-26) ends SUCCESS, claiming
            nothing, with no "A Dagster run failed" alert (muffin-ingest#172). Verified 14:20 UTC:
            run `cdeb9c10` (11:00, 9 s) SUCCESS; an observation on 2026-11-26 with
            `published: false` after 1 call; `raw_sec_form4`, `sec_form4_trade` and both checks
            SKIPPED; no materialisation of 2026-11-26; Grafana sent no `muffin-dagster-run-failed`
            since 10:55. The only alert that fired, `muffin-cron-headroom`, ran from 11-26 11:50 to
            11-27 11:30, exactly while one 209 s `muffin-segment-spine` run (11-26 11:16, in the SEC
            wave) sat in its 24-hour window. The spine's runs since are 127-129 s.
- [ ] 4. CNINFO: registry, grid, PDF child process, retention; retire `security-cn-segments` and
      `cn-filings`; the backlog backfill, with its deferred note.
      **Decided 2026-11-15: fix the reader now**, and re-read every report the edge read. Built:
      muffin-ingest#180 (the lane and the reader) and muffin-deployment#517 (retire both edge
      resources; re-queue the edge-read reports to parser version 0). Golden parity over 716
      reports (2026-11-16): 355 of the 516 the edge read carry an edge defect, every difference
      classified, 0 unexplained partition changes, 0 duplicate keys; with the page join, tables
      found 1,189 -> 1,467 and reconciling 1,070 -> 1,409. Record in the spec's *Step 4*.
      - [x] **2026-11-16:** #180 rolled 06:52; #517 deployed 07:14 (1,422 edge-read reports
            re-queued; both names 410; `muffin-cn-filings` gone). The grid was seeded by running
            `new_cninfo_filers` by hand, because its first tick started in the daemon the roll
            replaced: 2,173 keys.
      - [x] Live tiny subset (5 filers, `ixpuonsh`): 56 read, 546 rows, 0 failed, counters
            summing; Yangtze Power's FY2025 split equals its report and is served to `anon` in
            34 ms. Browser check not run: Playwright hung and the Chrome extension was offline.
      - [x] `cninfo_retention` and `cninfo_stock_lists` started; registry run by hand (2,173
            mapped, 0 changed). Backfill pass 1 `murkjqch` launched 10:19 at `--priority -1`.
      - [x] **Pass 1 cancelled at 11:35 after 11 runs:** 0 of 562 Shenzhen reports gave a row,
            against 61 of 163 Shanghai ones. **Decided 2026-11-16 (the user): read Shenzhen's
            `营业收入构成` first, gated like the first fix, then drain China once.**
      - [x] **The variant:** muffin-ingest#183 (the reader, every mutation caught) and
            muffin-deployment#520 (re-queue the 757 reports read with no row; 7 of 7 mutations
            caught). **Gate passed 2026-11-20:** 610 of 615 Shenzhen reports read have facts and
            609 reconcile in every group (the 5 are a bank and a broker); 6,898 of 6,905 extracted
            rows have name and figure on the PDF's table pages, the 7 others explained, 35 read by
            eye; the 716 golden reports 572 identical, 141 gained, 0 lost. #183 merged 15:24 and
            rolled 15:29; #520 deployed with #523 (dispatched 15:30). Spec: *Step 4b*.
      - [x] **Drain pass 2 `ypvryzgo`** (2026-11-20 15:45–22:16): 87 of 87 SUCCESS; 7,665 read,
            809 with no table (10.6%, against pass 1's 90%), 99,054 rows, 0 failed; the 757
            re-queued all read; **16,796 never read** (byte budget).
      - [x] **Pass 3 `hqrqmzpi`** (2026-11-21 10:27 to ~20:50): 87 of 88 SUCCESS (the roll-killed
            run re-executed as `1ddd7cc5`, SUCCESS); 5,556 read, 641 with no table (11.5%),
            72,551 rows, 0 failed; **11,089 unasked**. PDFs 5.15 GB of the 5 GiB cap.
      - [x] **Pass 4 `rocvlyrc`** (2026-11-21 20:55 to 11-22 07:51): 86 of 88 SUCCESS; 5,251 read,
            737 with no table; **5,442 unasked**. Recorded in [the drain note](docs/deferred/2026-11-15-the-china-segment-backlog-drains-by-backfill.md).
      - [x] **Pass 5 `zrndydmg`** (2026-11-22 11:00 to 19:58, priority −1): 87 of 88 SUCCESS (the
            failed run re-executed); 4,627 read, 1,221 with no table, 44 too large; **885 reports
            and 20 searches unasked**, 1 search refused.
      - [x] **Pass 6 `pjbieqdr`** (2026-11-22 ~22:45 UTC to 11-23, priority −1, the new reader):
            87 runs SUCCESS. 5,388 reports had been behind the parser and 8,340 full reports never
            read.
      - [ ] **2026-11-22: the 22 fused-name reports, read correctly** ([the note](docs/deferred/2026-11-22-some-cninfo-tables-read-the-prior-year-as-revenue.md),
            the user's decision): muffin-ingest#196 (five reader rules, gated on 782 held reports:
            the 22 fixed, 8 golden gains, 0 losses after the prose rule was unified) and
            muffin-deployment#537 (re-queue: the 22, China Eastern, and every full report read
            into no rows, 4,198 over 1,381 filers in the dry run). #196 rolled 22:21 UTC, #537 and
            #538 deployed 22:4x (re-queued **5,388**: pass 5's 1,221 no-table reads came after the
            dry run). Pass 6 re-reads them; verify no fused name and no unplaced-by-sign split
            remains (check-in 11-23).
      - [ ] **After the drain:** start `cninfo_filers_floor` (held, because a never-collected
            filer counts as due, so its first tick would ask the whole grid at priority 0), and
            declare it RUNNING in code (retention and the stock lists are declared in #183).
            **2026-11-28: found never started** (no stored state, STOPPED in code) while pass 11
            had left 44 reports to it. All 2,177 filers collected; dry run of the 11-29 07:35 tick:
            49 runs. **muffin-ingest#219** declares it RUNNING. **Rolled 2026-11-29 02:57 UTC**
            (`DECLARED_IN_CODE`; the 07:35 tick dry-runs to 49 runs; the one EDINET run the roll
            killed was re-executed as `6de0d289`). Read the first tick
            ([the page-2 note](docs/deferred/2026-11-15-cninfo-reads-only-the-newest-search-page.md)).
      - [x] [A fifth of China's reports state their split as revenue composition](docs/deferred/2026-11-16-a-fifth-of-china-s-reports-state-their-split-as-revenue-composition.md):
            143 of 716 golden reports, and in the drain **every** Shenzhen report. Built in #183.
            **Closed 2026-11-23** (the user): the four shapes left unread (brokers, 卓胜微, the 10
            product- or geography-only reports, cost from the 10% table) are recorded as known gaps
            in `docs/data-coverage.md` § 3.3.
      - [ ] [CNINFO reads only the newest search page](docs/deferred/2026-11-15-cninfo-reads-only-the-newest-search-page.md):
            **measured 2026-11-23.** Page 2 holds ~8 full reports a filer (162 over 20 filers,
            2003-2019; ~11,500 across the 1,418 filers with more than page 1). The current reader
            reads 0 of 5 of them: they state the split in older table forms. **Decided 2026-11-23
            (the user): build the older readers, gated, then walk page 2 once per filer.**
            **Walked 2026-11-23..27 (passes 7-11); 44 left to the floor.** Open, recorded in the note
            2026-11-28: the 44, and the reverse lag (11 misdated by a year, 35 neither, 218 unjudged).
            - [ ] **Decided 2026-11-29 (the user): re-read every report read into no rows, and find out
                  why each reads none, so everything stated is parsed.** Measured the same day:
                  **13,307 of 41,236** full reports, 1,745 of them filed 2021+. Sample, classify, fix
                  under the gate, re-queue all, drain, re-measure:
                  [why China's reports read into no rows](docs/deferred/2026-11-29-why-china-s-reports-read-into-no-rows.md).
                  - [x] **2026-11-29: sampled 240 and classified** (table in the note): 78 read now
                        with today's reader, 89 state a split under a heading not yet known (a long
                        tail: a heading list cannot cover it), 29 carry no split keyword, the rest
                        small. 13,288 PDF reports re-queued under the 11-16 rule.
                  - [x] 2026-11-29: the 17,508 never-read `年度报告` rows are 9,739 `.html` web
                        editions, 7,723 `.js` data files and 45 PDFs, so nothing large is unread.
                  - [x] muffin-deployment#570: the re-queue migration
                        `20261129030000_china_s_reports_read_into_no_rows_are_read_again.sql`.
                        **Deployed 2026-11-29 02:45 UTC: 13,288 re-queued** (the one-shot's own
                        count). **Pass 12, backfill `fkzbvyci`**, launched 02:58 UTC over
                        `grid:cninfo_filer`, priority −1, max runtime 1800; disk before it 119 of
                        182 GB (55 GB free). Read its counters and the disk when it ends.
                  - [x] **muffin-ingest#220, the header-row reader**, rolled 2026-11-29 05:17 UTC:
                        an older header row opens its own table where no known heading does, in a
                        second pass that only reports reading into nothing can reach. Five gates:
                        over 2,202 held PDFs 0 changed and 0 lost; over the 759 empty ones **144
                        gained, every fact placed**, every name read by eye. Pass 12's runs after the
                        roll read with it.
                  - [ ] Re-queue the reports pass 12 read before 05:17 with the old reader (its
                        first 2 runs, 50 filers), with no fetch, once the pass ends
                        ([note](docs/deferred/2026-11-29-why-china-s-reports-read-into-no-rows.md)).
                  - [x] **2026-11-29: tag `cninfo_filers_floor`'s runs priority −1 in code.** Done in
                        muffin-ingest#224 (rolled 2026-11-29 17:36), for all four regulator
                        floors, on the run requests rather than the jobs. Its
                        first tick read the re-queue at priority 0 (49 runs, ~205 s each) and held
                        `sql` 07:36-~10:25, delaying macro_daily two hours and the DART, NSE and
                        ESEF floors; the queued 14 were moved to −1 by hand. Every 07:35 tick does
                        this until the re-queue drains
                        ([note](docs/deferred/2026-11-29-why-china-s-reports-read-into-no-rows.md)).
                  - [x] **Disk: grown 185 -> 235 GB** (the user's decision 2026-11-29; paid, about
                        $2.10 a month), muffin-deployment#572, deployed 11:35 UTC in place: the
                        filesystem reads 231 GB, 56% used, 99 GB free.
                  - [ ] After the drain: the census over every held no-row PDF, the header-row
                        reader for the older forms, gated, then a second re-queue (no fetch)
                        ([note](docs/deferred/2026-11-29-why-china-s-reports-read-into-no-rows.md)).
            - [x] Classified 55 old reports: FY2010-2014 are mostly one combined
                  `分行业、产品` table (16 of 31) or a table per axis (8), and FY2006 and earlier
                  vary too much to read.
            - [x] **muffin-ingest#199:** reads the older forms only when the current ones give
                  nothing, plus the history walk (`history_pages`). Gated over the node's 837 PDFs:
                  no losses, no value changed. Merged and **rolled 2026-11-23 19:54 UTC** with #197.
            - [ ] **muffin-deployment#539** (merged 20:07, **deployed 20:3x**, the one-shot recorded
                  exactly the dry run's counts): deletes the misdated reports'
                  rows and re-queues them, their companies' other full reports and every full
                  report read into no rows. Dry run on production: 3,332 rows deleted; 236 + 1,623
                  + 4,672 re-queued (6,924 queued over 1,645 securities). Guard proven by 8
                  mutations on the node. **Then:** drain by backfill over `grid:cninfo_filer`, with
                  `history_pages: 3` so the same pass walks the older search pages; re-run the lag
                  query from [the wrong-year note](docs/deferred/2026-11-23-cninfo-reports-filed-under-the-wrong-year.md).
                  **Pass 7 `pinzrvsc`** launched 2026-11-23 ~20:35 UTC over the 2,173-filer grid,
                  priority −1, `history_pages: 3`. Read its history counters and the lag query after.
                  **Read 2026-11-25:** 87 of 87 runs SUCCESS (11-23 20:32 to 11-24 10:27, ~5 min a
                  run). A range run carries one metadata dict on its 25 partitions, so its sums are
                  25×; per pass: ~1,836 history pages answered, 138 unasked, 7 refused; ~6,490
                  reports fetched (~19 GB), ~10,200 unasked by the byte budget, 22 too large.
                  **Behind the parser now: 25,240 annual reports over 1,804 filers** (23,521 never
                  read, 21,484 of them FY2000-2019 from the history walk; 1,719 re-queued and not
                  yet fetched). At ~6,500 a pass that is about four more passes (~14 h each, on the
                  `cninfo` pool at priority −1). http-cache keeps the PDFs (365 d) inside its 40 GB
                  cap; raw keeps ≤5 GB (read reports are pruned every 15 min).
                  **Pass 8 `pxnppftu`** launched 2026-11-25 21:48 UTC, same shape as pass 7, after
                  muffin-ingest#201 rolled (21:35) and muffin-deployment#543 re-queued 67 + 11
                  (21:44, as the dry run). The night under pass 7 matched one without it (prices
                  ended 02:28 against 02:30).
                  **Read 2026-11-26 (check-in):** 87 runs SUCCESS (with `f9aed7d5`, the re-execution
                  of the roll-killed `1e7a6aba`), done 10:06; the night under it was all SUCCESS and
                  `nightly_prices` ended 02:25. Counters (per run, not per partition): 7,432 reports
                  fetched (13.2 GB), 3,988 unasked by the byte budget, 90 transport, 11 too large;
                  history pages 282 answered, 1,657 held. Stage 2: 7,132 read, **3,097 of them with no
                  table** (the history walk's FY2000-2006 reports, which no reader reads), 46,313
                  rows, 19 rescaled, 55 retracted, 0 failed. **Behind the parser: 4,056 full reports
                  over 476 securities** (3,626 never read, 430 re-queued; the check's own predicate,
                  full reports only. The 25,240 of 11-25 also counted summaries and English
                  editions, so the two do not compare). Lag query: **11 -> 1**. Tiny-split query:
                  **67 -> 142**, every one read by pass 8: 122 are FY2012 or earlier and 18 later,
                  none with a stored revenue for #200's check. Cause measured on the gate set: older
                  tables state `（万元）` in their header, and `unit_stated_last` matched one item at
                  a time, missing a `单位：（人民币）万元` line drawn as four items (000735 FY2011).
                  Both fixed on the older-forms branch (below); pass 9 waits for its roll.
            - [x] **2026-11-26: the older forms end where their tables end, and read their own
                  unit** (muffin-ingest branch `cninfo-older-tables-end-where-they-end`): a table
                  ends at the next numbered section and at accounting indicators in the name column;
                  `构成情况` headings and a revenue label set glyph by glyph are read; a unit in the
                  column header (`（万元）`, read from the labels down to the first row) scales the
                  table; `unit_stated_last` reads lines, not items. Gated over 854 held reports
                  (`gate_reader.sh`, new in `dagster-pipeline-local-test`): current forms 300 of 300
                  unchanged, fused names 231 -> 18 (all also in the old read), reconciling splits
                  99 -> 130, none stopped reconciling, 14 tables rescaled by exactly 10,000, tiny
                  splits in the set 31 -> 17 before the header-depth rule (third gate pending).
                  **Re-queue:** muffin-deployment branch `china-s-older-tables-are-read-again`,
                  dry run on production: 4,899 older reports with rows + 20 tiny + 10 fused; 7
                  mutations caught. **Not re-queued: reports read into no rows** (6,955 before 2016,
                  3,150 after); the gate gained 2 of 150, so ~10,100 re-reads for ~130 gains — the
                  user's call. Then pass 9 over the grid (`history_pages: 3`), and re-run the tiny,
                  lag and statement-line-item queries (45 served before).
                  **Merged 2026-11-26 12:06 as muffin-ingest#203 and muffin-deployment#547**; the
                  third gate (after a header-depth rule: 002020's unit sits 15.6 pt under its label)
                  gave fused 231 -> 18, reconciling 123 -> 154 among changed reports, 20 tables
                  rescaled by exactly 10,000, tiny 31 -> 11. README (#204). **Rolled 12:42**
                  (ae927e99, nothing in flight after the SEC wave); **#547 deployed 12:45-12:55**,
                  the one-shot recorded exactly the dry run (4,899 + 20 + 10); **pass 9 `tzuookbb`
                  launched 12:56** (same shape, priority −1). Read it and re-run the tiny, lag and
                  line-item queries at the 11-27 08:07 UTC check-in.
                  **Read 2026-11-27 09:15:** 87 of 87 SUCCESS, 13:38-18:17. Stage 1: 8,985 named;
                  4,858 fetched (10.1 GB), 1,983 held, 8 too large, 1 refused, **2,135 unasked**
                  (budgets). Stage 2: 6,841 read, 960 no table, 2,136 not held, 0 failed; 65,312
                  rows (14,265 changed), 1,653 retracted. Behind the parser now: **2,136** full
                  reports (1,861 never read, 275 behind), against 8,985 before. Queries: tiny
                  splits **172** (142 before; 157 are FY2011 or earlier, 15 written by pass 9),
                  dated after publication **1** (unchanged, Hongbaoli), line items **45** (unchanged).
                  **Pass 10 `tvagpcaf` launched 09:17** over the grid, same shape (priority −1).
                  **Read 2026-11-27 15:10:** 87 of 87 SUCCESS. Stage 1: 2,136 named; 1,931 fetched
                  (1.89 GB), 202 unasked (budgets), 2 refused, 1 transport. Stage 2: 1,930 read,
                  223 not held, 1 unreadable, 0 failed; 12,855 rows (10,340 changed), 88
                  retracted. Behind the parser now: **223** full reports, all never read, 0 behind
                  a version (2,136 before). **Pass 11 `uzlleyrc` launched 15:16**, same shape.
                  **Read 2026-11-27 20:00:** 88 of 88 SUCCESS. 223 named; 179 fetched (211 MB)
                  and read, 42 unasked (budgets), 2 refused; 507 rows (459 placed). **44** full
                  reports left, all never read: left to the floor, no pass 12.
                  **Retention pruned 6,245 reports (7.5 GB) during pass 9**, 14:03-18:01 on 11-26:
                  decision 5 was taken but `cninfo_retention` stayed RUNNING in stored state until
                  the 11-27 09:09 roll and `schedule-reset`. Each was read before it was pruned; a
                  later re-read of those reports fetches them again.
                  **New finding:** a lag the other way. 304 reports' rows are dated two or more
                  years before their filing year. Judged against stored revenue: 39 match their
                  stated year (re-issued editions, correct), **11 match the year after (misdated
                  by a year)**, 35 neither, 218 unjudged (no revenue metric that far back). To
                  investigate before any re-queue.
            - [ ] **2026-11-23: [some CNINFO tables state yuan over figures in ten thousands](docs/deferred/2026-11-23-some-cninfo-tables-state-yuan-over-figures-in-ten-thousands.md).**
                  25 reports' splits are stored at 1/10,000: the filer's own unit line is wrong
                  (航天长峰 FY2025). Neither reader fixes them. **Decided 2026-11-23 (the user):
                  check the split against the company's revenue**; read the table as 万元 when its
                  total × 10,000 is within ~1% of that year's revenue, then re-queue the 25.
                  **Built:** muffin-ingest#200 (rolled 11-25 10:47) rescales a split by 10,000 or
                  1,000 when that lands it inside 0.3-1.2× the company's stored annual revenue;
                  #201 (rolled 21:35) reads `单位（万元）` without a colon and dates a cover whose
                  stock code runs into its year (`0020532010`) by the last plausible year.
                  muffin-deployment#543 (deployed 21:44) re-queued 67 reports with a split under
                  10 m yuan and 11 dated after their publication. Pass 8 re-reads them; then
                  re-run the tiny-split and lag queries.
- [ ] 5. DART: corp-code registry, grid, `crtfc_key` redacted from raw; retire `kr-filings`.
      Built: muffin-ingest#181 (rolled 2026-11-16 10:30) and muffin-deployment#518 (retire
      `kr-filings`; DART's key redacted from http-cache's access log, where 781 lines in 48 hours
      had carried it). Golden parity: 21,515 of 21,519 comparable rows; the 20 others are two
      Hyundai Motor filings read before migration 196, which the edge's own parser now agrees with.
      - [x] **2026-11-16:** #518 deployed 10:31–10:44 (`kr-filings` 410); registry run by hand
            (1,086 Korean equities mapped, +643 on the edge's 443); live subset `zfnkyscb`
            (Samsung, SK Gas, Hyundai Motor): 100 rows, counters summing.
      - [x] **Drain, stage 1 pass 1** `zgajhenf` (from 2026-11-16 12:23; the NSE roll killed
            `a4f3550e`, re-executed as `3925b4ce`): 110 of 111 runs SUCCESS; 1,096 lists answered;
            7,561 archives named, 3,390 fetched, 173 absent, 1 transport, **3,997 unasked**
            (byte budget, 533 MB fetched).
      - [x] **Stage 1 pass 2** `atpdcjgc` (2026-11-20 15:07 – 11-21 02:55): 109 SUCCESS (the #183
            roll interrupted 2, re-executed); 2,380 archives fetched, 245 absent, 3,563 already
            held, **1,375 unasked**.
      - [x] **Stage 1 pass 3** `xqpmoglx` (2026-11-21 10:27 to ~20:50): 109 of 110 SUCCESS (the
            roll-killed run re-executed as `6d392689`, SUCCESS); 1,210 archives fetched, 126 absent,
            6,188 already held, **39 unasked**.
      - [x] **Stage 1 pass 4** `smfrbgvz` (2026-11-21 20:55 to 22:21): 109 of 111 SUCCESS; 1,096
            lists answered; 71 archives fetched, 7,624 held, 5 absent, **0 unasked**: stage 1 has
            drained.
      - [x] **Stage 2 `glylcvjp`** (2026-11-22, done 20:38): 109 of 109 SUCCESS, nothing to read.
            **DART is drained: all 14,081 filings read at the current version, 0 behind.**
      - [x] **2026-11-22: [a regulator floor visits its whole grid every day](docs/deferred/2026-11-22-a-regulator-floor-visits-its-whole-grid-every-day.md).**
            **Verified 2026-11-25:** the 11-24 and 11-25 ticks (25 and 28 runs, ~24 s each, all
            SUCCESS) read every filer they visited as `list_fresh`, named 0 archives and fetched 0
            bytes from DART. The visit still costs ~10 minutes of pool a day, which is cheap.
            `dart_filers_floor`'s dry run asks 24 runs a day, i.e. the whole grid, because stage 1
            has no age check. **Decided 2026-11-23 (option 1): stage 1 skips a list younger than
            29 days.** Built in muffin-ingest#197, which declares `dart_filers_floor` and
            `dart_corp_codes` RUNNING. **Rolled 2026-11-23 19:54 UTC**; GraphQL reads both RUNNING
            and `cninfo_filers_floor` STOPPED. Verify the first 08:05 UTC floor tick (11-24): its
            runs should read `list_fresh` for nearly every filer and ask DART for almost nothing.
      - [x] **Rotating DART's API key: decided 2026-11-23, leave it** (the user). It sat in
            http-cache's access log from 2026-09-05 until #518, which now redacts it.
      - [ ] **2026-11-23: [some DART splits carry a wrong reconciliation target](docs/deferred/2026-11-23-some-dart-splits-carry-a-wrong-reconciliation-target.md).**
            Five FY2025 Korean splits exceed `reconciled_to` by up to 16× (HL Mando: 9.45 T won of
            regions against a stored 1.02 T). The splits read right; the target is wrong. Inside
            the guard's tripwire (0.98% of 817 served). Investigate on HL Mando's instance.
            **Cause (2026-11-26):** `ifrs-full:MajorCustomersAxis` was a qualifier, so one customer
            group's revenue read as the company's total (HL Mando's 1.02 T). Re-parsing held
            instances without it: 97 -> 125 reconciling splits on the 30 held misses, 225 -> 237 on
            66 random, SEC IFRS 320 -> 320. **muffin-deployment#546** (merged 00:0x, deployed
            11:06-11:19 after the 08:05 floor) deletes the axis and re-queued **883** DART reports
            with a revenue row. Stage 1 `pnenjxqk` (11:2x-12:1x): 109 of 109 SUCCESS; 883
            archives named, 700 fetched (680 MB), 183 already held, 0 refused, transport or
            unasked; all 1,086 lists fresh. Stage 2 `lfvrzxnh` launched 12:45 after the roll
            (`dart_segment`, priority −1). Read HL Mando and recount the misses at the 11-27 check-in.
            **Read 2026-11-27:** `lfvrzxnh` 109 of 109 SUCCESS (12:44-13:37): 883 read, 0 failed,
            28,976 rows (4,174 changed), 66 retracted, 975 kept by newer. **HL Mando fixed:**
            FY2025 regions 11.04 T won against 11.02 T (1.0016), products 1.0021. **Not closed:**
            on the served view, FY2025 DART revenue splits missing `reconciled_to` by >0.5%:
            **17 over** (214320.KS 552×, 456040.KS 55×, KEPCO 1.49×: segment totals before
            eliminations, 067310.KQ 1.70×, …) and 11 under (partial disclosures, served on
            purpose) of 919. (A recount over the raw table reads 3× for HL Mando's FY2024
            products: three reports state FY2024. Count on `security_segment_latest`.)
            **2026-11-28: the 17 and what to do next are in the note.**
      - [x] **2026-11-23: market-verify failed at 13:26** on `security_filing: HTTP 500 57014`:
            the segment guard filtered 1.24 M filings by accession alone, no index leading on it.
            muffin-deployment#540 asks through the primary key (exit 0 in 15 s on production).
      - [x] **2026-11-23: the coverage sample ran past its 300 s bound at 17:23 on 11-22 and 11-23**
            (mornings 136, 149, 183 s), and the cron-headroom alert fired 144 times in 24 h. Its
            presence flags are index-only scans, and the update-heavy tables' visibility maps were
            stale: `security_filing` made 610,736 heap fetches in 1.24 M rows (9.4 s warm, 122.8 s
            cold); after a hand VACUUM (11 s), 71 heap fetches and 0.26 s. A rewrite to per-security
            probes was tried and measured slower (>475 s against 308 s), so it was dropped.
            **muffin-deployment branch `update-heavy-tables-stay-visible`:** 2% autovacuum
            thresholds on `security_filing`, `security_metric` (1.34 M dead, 35% all-visible),
            `security_segment`, `security_statement`, `fiscal_period`. Then read `muffin-coverage`,
            `muffin-universe` (244 s) and `muffin-segment-spine` (242 s) for a few days.
            **Read 2026-11-28 23:15 (`cron_job_headroom()`, slowest run in 24 h against 300 s):**
            coverage 94.8 s, universe 79.5, quality 28.6, facets 10.4, **segment spine 190.1**:
            under the 200 s alert, and about to grow with Japan's read
            ([the spine note](docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md)).
            **Merged as muffin-deployment#541, deployed 2026-11-25 11:33.** Autovacuum ran on
            four of the five within minutes (`security_segment` 11:17, `security_filing` and
            `security_statement` 11:19, `security_metric` 11:22; `fiscal_period` last on 11-24).
            Read the 17:23 coverage run and the next two days' `cron.job_run_details`.
            **Read 2026-11-25 21:40:** the 17:23 run took **61 s** (the two evenings before hit the
            300 s bound); 05:23 had taken 196 s, before the deploy. `muffin-cron-headroom` stopped
            firing at 19:xx, when the 11-24 failure left its 24 h window. The spine's slowest run
            in 24 h is 199 s of 300, just under the alert's two-thirds: watch it.
            **Read 2026-11-26 (check-in):** coverage 05:23 took **91 s**; the spine's slowest in
            24 h is 158 s (11-25 23:16); `cron_job_headroom()` shows nothing past two-thirds
            (coverage 91, spine 158, universe 88, quality 40, facets 17 of 300 s). The only alert
            in 12 h was `muffin-dagster-run-failed`, 23:00-04:00, for the roll-killed `1e7a6aba`.
            **Read 2026-11-27 09:10 (check-in):** `muffin-cron-headroom` has fired every
            evaluation since 11-26 13:xx, on ONE spine run: 209 s at 11-26 11:16, inside the SEC
            wave with two segment backfills writing; the other 23 took 54-129 s. Coverage 92,
            universe 53, quality 30, facets 25 of 300 s, all succeeded. It clears after 11:16 today
            unless today's wave repeats it. The spine grows with every segment re-read
            (~100 s typical, against 11 s through October): the next candidate for its bound.
            Last night clean: every scheduled run SUCCESS, `nightly_prices` ended 02:25 (as
            11-26). market-verify 11-26 (12:58) passed; the segment guard sampled 80 securities of
            each of four regulators.
- [x] 6. NSE: grid from `security_nse_filer`; retire `in-filings`.
      Built: muffin-ingest#182 (rolled 2026-11-16 12:27) and muffin-deployment#519 (deployed
      11:35–11:47: `in-filings` 410; NSE's API moved to `www.nseindia.in`; the edge's 440
      placeholder filings deleted). Golden parity 33,409 of 33,409 rows.
      - [x] Live subset `yzwqxcqm` (RELIANCE, AXISBANK, INFY, HDFCBANK): 4 lists, 46 results
            filed, 0 re-read (all read at the current parser version), 0 duplicates.
      - [x] **Drain** `pmneyhxa` (2026-11-16 12:35): 26 of 26 runs SUCCESS; 642 of 642 lists
            answered, 6,460 results listed, 8 instances named and fetched (4 read, 4 standalone
            only), `changed` 0, 0 failed.
      - [x] `nse_filers_floor` started 2026-11-20 15:1x, after a dry run of its next two ticks (19
            and 16 small runs at 08:20).
      - [x] `nse_filers_floor` declared RUNNING in code (muffin-ingest#184, merged 2026-11-21
            10:54, with the README's segment paragraph); rolls at the next quiet moment. DART's and
            CNINFO's follow after their drains.
- [ ] **2026-11-21 check-in (read 12:07 UTC).**
      - Alerts since 10:30: only `muffin-disk-filling` (12 sends), and none in the last 30
        minutes, so it cleared after #524. `/mnt/data` reads 133G at 68%.
      - market-verify for 11-21 (44899587796) passed with the restored segment checks. Its sample
        was all CNINFO, though (1,763 splits, 0 disagree), because it took the most recently
        written securities. muffin-deployment#526 samples each regulator. The spine refreshed in
        125,945 ms.
      - SEC filer wave since 11:00: 55 of 73 SUCCESS at 12:07, none failed; 3 `sec_segments` runs
        queued.
      - Drains: CNINFO pass 3 `hqrqmzpi` 11 of 87 SUCCESS, the rest queued behind the wave. DART
        stage 1 pass 3 `xqpmoglx` 51 of 109.
      - #184 and #525 were merged at 10:54. muffin-ingest#185 (the parser refusing non-positive
        revenue splits) was merged 11:47 and its image built. The roll of #184 + #185 waits for the
        wave.
      - **Found: four pg_cron jobs walking toward their bounds**, none failed in 7 days:
        `muffin-quality` 58 s of 60, coverage 177 of 300, universe 143 of 300, segment spine 126 of
        300 (11 s through October). **And `facets-refresh` failing 1–10 times a day** as an edge
        RPC under the 8 s ceiling (6.8–7.2 s on success). muffin-deployment#527:
        - `market.cron_job_headroom()` and the alert "A pg_cron job is nearing its time bound";
        - quality gets 300 s;
        - `refresh_facets()` runs from pg_cron, records `facets.duration_ms`, and `facets-refresh`
          answers 410.
        - Replayed twice: 120 of 120 tests, 10 mutations caught.
      - [x] **Done 12:26–13:02 UTC.**
            - The wave ended 12:26: 73 `sec_filers` and 3 `sec_segments` runs, all SUCCESS.
            - Rolled #184 + #185 at 12:28 (all three services on `b1722c88`). The roll killed a
              CNINFO run and a DART run (`b4f392b8`, `441a5b53`), re-executed as `1ddd7cc5` and
              `6d392689` with the new `dagster_gql.py reexecute` (muffin-deployment#528).
            - #526 + #527 deployed 12:45. One-shot: 6,593 filings re-queued. `muffin-quality` and
              `muffin-facets` run with 300 s. `cron_job_headroom()` shows nothing past two-thirds
              (coverage highest, 136 of 300 s).
            - Re-read backfills at priority −1, one per regulator:
              - `hvohykxa`: `raw_sec_instance` + `sec_segment` over `grid:sec_filer`; the filings
                sit with 1,117 CIKs;
              - `nwrcalhq`: `dart_segment`, 32 filers;
              - `yxhkjyms`: `nse_segment`, 4 filers.
      - [x] **Amendments decided (the user, 12:4x): read 10-Q/A, 20-F/A, 10-KT and 10-QT**; 10-K/A
            and 40-F/A stay off (0 of 10 sampled carried segments).
            - muffin-deployment#529 deployed 13:02; muffin-ingest#186 updated the docstring.
            - 1,822 never-read XBRL filings over 1,068 filers are due, read by `hvohykxa` or the
              sensor ([the widening note](docs/deferred/2026-11-09-segment-parsing-is-ported-as-is-and-widened-later.md),
              closed).
      - [ ] **The 18:13 and 18:37 check-ins, read 20:52-21:10 UTC** (they fired while the session was
            busy; recorded in [the historical backlog note](docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md)
            and [the China drain note](docs/deferred/2026-11-15-the-china-segment-backlog-drains-by-backfill.md)):
            - SEC re-read `hvohykxa` 75/75, 0 failed, **SEC behind the parser 6,550 to 0**. DART
              `nwrcalhq` and NSE `yxhkjyms` read nothing (37 and 6 filings not held). DART stage 1
              pass 4 `smfrbgvz` and NSE stage 1 + 2 `pfetfdmg` launched 20:55.
            - `check_segments_reconcile.py` against production passes. **14 served non-positive
              revenue splits remain on SEC filings the current parser re-read** (Supernus, Navient,
              0001610520). #185 should demote them; being reproduced on the stored instances.
            - `facets.duration_ms` 6.6-9.7 s against 300 s. `cron_job_headroom()`: nothing past
              two-thirds (coverage 156 of 300 s, the segment spine 126).
            - Alerts since 12:30: `muffin-dagster-run-failed` until ~16:30, for the roll-killed runs.
              `muffin-dagster-check-regressed` from 12:46 to 19:53: `every_sec_filing_was_read`
              (ERROR) failed in each of the 115 re-read runs that left instances unasked. A sensor
              run passed it at 19:54 and the alert cleared. That is the backfill's own state, not a
              defect.
            - #528 was merged earlier. The roll of #187 + #188 at 20:53 found nothing in flight.
            - Close the historical note once the 14 are explained and fixed, and DART and NSE
              read 0.
            - **The 14 explained, 21:30 UTC** (the note's step 5). The current parser never saw
              them: they are edge rows on filings the lane cannot read now. 12 were filed under a
              predecessor CIK, so their instance answers 404 under the current one (Supernus
              1356576 → 1625297, Navient 1593538 → 2152623). The other 2 are UBS 20-Fs over the
              32 MB gate. Overall, 116 SEC filings are unreadable, and 23 of them carry 329 edge
              rows. **Decided 2026-11-22 (the user): read under the filer's CIK.** muffin-ingest#194
              read all 42; muffin-deployment#536 unplaced UBS's 8 rows; 0 placed revenue rows on
              any source now reconcile to a non-positive total. The note is closed.
- [x] 7. Grafana `segments.json` re-pointed; market-verify segment checks back
      (muffin-deployment#521, merged 2026-11-20 15:01): three panels read `muffin-dagster` (the
      lanes' `every_*_was_read` checks, rows per hour by regulator, China's PDF bytes against the
      5 GB cap); market-verify's 9b `check_segments_reconcile.py` and `check_spine_refresh_succeeds.py`
      restored, both replayed on production first (3,643 splits, served 0.38% against a 1.25%
      tripwire).
- [x] 8. Delete the handlers and modules after 3 clean days (muffin-deployment#522, merged 15:05):
      the seven handlers, `segments.ts`, `xbrl.ts`, `dart.ts`, `in.ts`, `cn.ts`, `cn-pdf.ts` and
      their checks; the `RETIRED` entries stay, so each still answers 410. Deploy of #521 + #522
      dispatched 15:06.
      - [x] Verified 2026-11-21: each of the seven answered 410 on 11-20 15:22 (`refresh_run`), and
            nothing has called them since. The only other edge failures in 24 hours were
            `facets-refresh` timeouts, which predate the change (#527 above).
- [x] 9. Contract with a drop date (muffin-deployment#523, deployed 2026-11-20; the seven views read 0
      in `pg_views` on 11-21): the seven `pending_*` views drop;
      `dart_discovery_cursor`, `security_filer.history_walked_at` and `security.nse_history_walked_at`
      stay until **2026-12-20** ([the retired-columns note](docs/deferred/2026-09-30-the-retired-families-leave-columns-behind.md)).
      Replayed twice on the node (117 of 117 tests) and dry-run on production. Deploys with #520.
- [ ] 10. Docs, skills, memory. Carried into Phase 6c step 9:
      [the closing note](docs/deferred/2026-11-28-phase-6c-closes-with-docs-skills-and-memory.md).
- [x] **2026-11-26: [where the missing segments can come from](docs/deferred/2026-11-26-where-the-missing-segments-can-come-from.md)**
      (the user asked). 2,979 large equities ($53.9 T) hold no split. Measured options: A SEC
      vocabulary and size gate (~15, ~$1.8 T), B one company's split on all its listings (101,
      $3.6 T), C Japan via EDINET's HTML note (466, $6.6 T), D Europe via ESEF blocks (~430,
      ~$7.7 T), E China's segment note for financials and SOEs (88, $4.1 T), F Taiwan (unconfirmed),
      G English PDFs (~$12 T, large), H paid vendor (no). **Chosen 2026-11-26:** A, B, C, E, D in
      that order, F probed, G deferred, H rejected — planned as **Phase 6c** below.

**Left for Phases 6 and 6b by Phases 4 and 5.** Read in Phase 6's planning on 2026-11-09; how each
is handled is in the spec's *Notes inherited from earlier phases*.
- Phase 6 (regulators, segments, events):
  - [x] `security-segments` stuck on one filing ([note](docs/deferred/2026-10-20-a-resource-can-repeat-the-same-failure-for-weeks.md),
    closed 2026-11-22), moved from Phase 5 with segments (Phase 5 decision 1);
  - [x] [the price-target lane trusted a cached control](docs/deferred/2026-10-20-the-price-target-lane-trusted-a-cached-control.md)
    (closed 2026-11-08: analyst actions come from Yahoo's `upgradeDowngradeHistory`);
  - [the historical segment backlog is rising](docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md):
    cause named, parser fixed (muffin-ingest#185), filings re-queued and tripwires per band
    (muffin-deployment#526); closes once the re-read shows no served non-positive split;
  - [x] `earnings-history` stuck at 2016-06-30 (same note, closed 2026-11-22: the Dagster lane stored
    Nasdaq's "No record found" for 06-28 and 06-29 and moved on).

**Left for Phase 6 by Phase 5:**
  - [x] [the segment queue reads the regulator](docs/deferred/2026-11-02-the-segment-queue-reads-the-regulator.md)
    (closed 2026-11-21): the queue is keyed on the regulator and sized for 1.2 M filings; the
    amended and transition filings were measured and four forms adopted (#529);
  - [x] [the segment queues time out on the grid's filings](docs/deferred/2026-11-02-the-segment-queues-time-out-on-the-grid-s-filings.md)
    (closed 2026-11-21: the edge queues are gone, the lanes ask per filer);
  - [two SEC clients](docs/deferred/2026-11-02-two-sec-clients.md), if N-PORT moves with the
    regulators.
- [x] Phases 5–6, each keyed provider: redact its credential in the adapter, then scan its raw files
  ([note](docs/deferred/2026-09-16-raw-request-credentials.md), closed 2026-11-21: 13,817 crumbs
  redacted, 7,343 DART URLs carrying no key value).
- Every phase: scheduled check-ins live only in the session that made them, so recreate them from
  the dated lines above when a new session starts.

### Phase 6b — macro and events — PLANNED 2026-11-21, DONE 2026-11-25

Spec: [docs/specs/2026-11-21-macro-and-events.md](docs/specs/2026-11-21-macro-and-events.md).

Measured 2026-11-21:
- **company news dead since 2026-10-01:** openbb's yfinance news route answers 204, and the edge
  stamps every company as asked;
- **`earnings-history` stalled since 09-06:** nasdaq answers `data: null` for 2016-06-28..30 and
  openbb throws on it;
- **Yahoo's stored company answers already hold global earnings dates and four quarters of
  surprises**, unread;
- macro is healthy (38 series).

Decisions (the user):
- news from Yahoo RSS, per company, weekly with the company rotation;
- earnings from both nasdaq and Yahoo;
- the stock page shows recent quarters' surprises.

- [x] 0. Spec, this section, rework table row 6b.
- [x] 1. Validation and fixtures:
      - nasdaq: past, future and null days; its rate;
      - RSS: shapes, the throttle signature, URL overlap to project `news_article` at 90 days;
      - Yahoo earnings from stored raw;
      - macro's 10 routes in-process.
      No decision moved. Recorded in the spec.
- [x] 2. Schema (muffin-deployment#531, deployed 2026-11-21):
      - new columns, `data_source` rows;
      - `security_earnings_history`, and `security_next_earnings` picking per company;
      - nginx `nasdaq` and `yahoo-rss` locations.
      The earnings keys gained the provider in the cutover (#532).
- [x] 3. Library and defs (muffin-ingest): the nasdaq lane and `yahoo_earnings` (#188), the news
      lane (#187), both rolled 2026-11-21 20:53; the macro lane (#190), rolled 11-22 10:52.
- [~] 4. Ship, live tiny subsets, parity; retire the edge resources; schedules on; backfills.
      Done 2026-11-21:
      - news live run `rcgqmyup`: 5 companies, counters summing, 16-19 articles each;
      - nasdaq parity against the edge's stored rows: history 607 identical, and 344 stale calendar
        rows the edge never retracted;
      - **muffin-deployment#532 deployed at 21:22**: the earnings keys carry the provider, the news
        read is on `symbol_security` (anon 112-152 ms, from 234-259), and `earnings-calendar`,
        `earnings-history` and `security-news` answer 410;
      - **muffin-ingest#189 rolled at 21:33**: news and `yahoo_earnings` in `yahoo_companies`, and
        `nasdaq_earnings_window` RUNNING (first tick 11-22 07:10);
      - backfills at priority −1: `qxbsmxgd` (the Yahoo earnings replay over the grid, no
        requests), `jylxcmbx` (nasdaq 2012-01-01..2026-11-13), `ppetexuz` (today's window, priority
        0). The roll killed one DART run and one nasdaq run; both were re-executed (`d838ec1c`,
        `3b95f56b`).
      Left: read the three backfills; build macro, check parity, retire `macro-indicators`.
      Done 2026-11-21 22:00 to 11-22 11:00:
      - **the macro lane (muffin-ingest#190)**: read-only parity 2,146 of 2,147 points identical;
        live run on gold (276 points, 9 weekend bars retracted); full run 37 of 38 answered
        (`jp-cpi` empty, as on the edge). The schedule went RUNNING in #191. That roll failed on a
        containerd layer error at 22:23 (nothing changed) and succeeded on retry at 10:52, so
        macro's first scheduled tick is 11-23 07:40.
      - **`macro-indicators` retired (muffin-deployment#533)**, deployed 11-22.
      - **first scheduled day of news and Yahoo earnings** (`yahoo_companies`, 03:31-04:58, 20
        runs, all SUCCESS): news 1,979 companies (1,593 answered, 229 empty, 130 unknown symbols,
        27 not askable, no throttle), 14,510 articles, `news_is_current` passing; Yahoo earnings
        1,342 dated reports and 5,024 quarters. The first nasdaq window tick (07:11) passed.
      - **the stock page shows recent quarters (muffin-ui#144)**, deployed 11-21 22:22. Rendered
        against production for AAPL (nasdaq), SAP.DE and 7203.T (Yahoo).
      - **That render found a defect**: Yahoo's stale date beside the next quarter's estimate
        (SAP "Last earnings 21 Oct · Was expected 1.98", against 1.83). muffin-ingest#192 drops the
        estimate when the date is past on the day Yahoo answered. The replay's queued half (68
        runs) was cancelled; a full replay follows the roll.
      Done 2026-11-22 11:12: **#192 rolled**, and the Yahoo earnings replay `brjffoqa` (39 runs,
      priority 0) was launched over the grid; it queues behind the SEC wave. The three failed
      `jylxcmbx` runs were all killed by rolls ("interrupted by an image roll") and all three are
      re-executed (`3b95f56b` SUCCESS, `5cc9b459` and `68d0d707` queued).
      SAP.DE re-rendered against production at 11:38: "Last earnings 21 Oct 2026 · Last quarter
      beat by 3.1%", no estimate beside the past date. Toyota and Apple render as before; Apple's
      Sep 2026 quarter waits on `jylxcmbx` reaching day 2026-10-29.
      **`brjffoqa` done, 139 of 139 SUCCESS** (read 12:30): 13,816 documents = 6,298 dated + 7,308
      undated + 131 absent + 79 too old, 0 unreadable; **3,990 of the 6,298 dated reports (63%)
      had a date already past when Yahoo answered, and lost the next quarter's estimate**
      (`calendar_changed` 3,964); 28,574 quarters of history, 805 without an actual.
      **`jylxcmbx` re-asked 10-29 and 11-02 (read 16:00):** AAPL has one Nasdaq row, 2026-11-02;
      it was the 10-29 row that Nasdaq no longer lists, so the duplicate resolved the other way from
      my guess. Its Sep 2026 quarter is served: 2.05 against 1.98, a 3.54% beat, reported 11-02.
- [x] 5. Stock page shows recent quarters (muffin-ui#144, deployed 11-21 22:22).
- [x] 6. market-verify `news is current` (muffin-deployment#534, deployed 11-22 11:29): links
      published in the last 3 days, floor 100. The dispatched run at 11:30 passed with 1,277.
      Grafana needs nothing: the Dagster row shows the new jobs and checks by itself.
- [x] 7. Delete the handlers after 3 clean days; contract with a drop date. **Readiness read
      2026-11-25: clean.** Every `yahoo_companies` (82), `nasdaq_earnings_window` (4) and
      `macro_daily` (3) run since 11-22 SUCCESS; news and earnings counters sum every day;
      `news_is_current` and `nasdaq_window_is_current` pass; market-verify's news count 905; no
      alert from these lanes. The share of companies answered falls through the rotation (news
      80% -> 27%, dated 68% -> 13%, 11-22 -> 11-25): those days walk the grid's tail, 3-11% US and
      newly promoted, whose stored news and calendar shares match. `macro_series_fresh` (WARN)
      fails daily on `jp-cpi` alone (37 of 38), a gate nobody can act on. It is NOT a retired FRED
      id, as first written here: it is OECD's `economy/cpi` for Japan, which ends at 2021-06 (measured 2026-11-25: Germany, Korea and the UK
      answer to 2026-09/10 in the same call; FRED's Japanese monthly CPI series are empty after 2023, and
      its only current one, the World Bank's annual figure, ends at 2025):
      **for the user, replace the series or disable it.** **muffin-deployment#542** deletes the
      four handlers and drops `pending_news`, `security_earnings_surprise`,
      `earnings_history_cursor`, `security.news_fetched_at` (replay clean, production dry run
      rolled back). **Deployed 2026-11-25 11:33** (with #541): `20261125100000` applied; the four
      objects gone; `earnings-calendar`, `earnings-history`, `security-news` and
      `macro-indicators` answer 410; the Dagster containers kept their 10:46 start.
- [x] **jp-cpi from BIS (2026-11-25).** Decided (the user): find a monthly source, then BIS for
      Japan only. OECD's Japan CPI ends at 2021-06 and FRED's monthly ones are empty after 2023;
      BIS's `WS_LONG_CPI` is keyless and current to 2026-09, and equals OECD for DE, KR and US to six
      decimals. muffin-ingest#202 (rolled 22:38) and muffin-deployment#545 (deployed 22:52, `/bis/`
      location, the row moved). Live run `rbjovovf`: answered 1, 12 points, `macro_current` serves
      2.097902% for 2026-09. The roll killed pass 8's `1e7a6aba`, re-executed as `f9aed7d5`.
      **Read 2026-11-26:** the scheduled 07:40 `macro_daily` succeeded, `raw_macro_series` and
      `macro_observation` materialised 38 of 38 series, and `macro_series_fresh` PASSED (it failed
      on 11-25 07:40). jp-cpi asked BIS through `/bis/` (a cache HIT on last night's 1-day entry):
      12 points to 2026-09, unchanged, so `fetched_at` stays 11-25 22:55.
- [x] 8. Docs, skills, memory. Done 11-22: CLAUDE.md section; `market-refresh-routine`,
      `market-diagnose`, `market-health`, `muffin-dagster-operations` (muffin-deployment#535);
      `docs/data-ingestion.md` (header, providers, the retired table now 51), `docs/data-coverage.md`;
      muffin-ingest README (#193). Done 11-25: `market-health` on `pending_news` (in #542), the
      unclassified-backlogs paragraph of `docs/data-ingestion.md`, the spec's step 7, CLAUDE.md.
      **Phase 6b is done.** `jp-cpi` resolved the same day (below).

### Phase 6c — more segment sources — PLANNED 2026-11-26

Spec: [docs/specs/2026-11-26-more-segment-sources.md](docs/specs/2026-11-26-more-segment-sources.md).

**Remaining, in order (set 2026-11-28; banks before Taiwan confirmed by the user 2026-11-29):**
1. Europe's first scheduled ticks and renders, 11-29 and 11-30
   ([lane note](docs/deferred/2026-11-28-europe-s-lane-after-it-was-enabled.md)).
2. Roll muffin-ingest#219 (the CNINFO floor) before 11-29 07:35, and read its first tick.
3. Japan: archives, then read, signatures, parity, enable
   ([Japan note](docs/deferred/2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md)), with
   the spine timing ([spine note](docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md)).
4. Banks' total income, step 2b ([bank note](docs/deferred/2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).
5. Taiwan, step 8b, starting with its planning pass
   ([Taiwan note](docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md)).
6. Step 9 ([closing note](docs/deferred/2026-11-28-phase-6c-closes-with-docs-skills-and-memory.md)).

Not on that path, each with its note:
- Petrobras;
- DART's 17 over-coverages;
- China's footnote suffix and the note-reader gaps;
- CNINFO's reverse lag, and the no-row re-read (decided 2026-11-29: re-read all 13,307 and find out
  why; [its note](docs/deferred/2026-11-29-why-china-s-reports-read-into-no-rows.md));
- Europe's reader misses;
- curation of the new namespaces;
- the `segment_parser.singleton` drop;
- English PDFs.

Baseline (2026-11-26): 2,979 large equities ($53.9 T) hold no placed revenue split for FY2023+.

**Reader gaps, fixed now beside the drains (the user, 2026-12-20: "why don't you fix reader gaps
and instead making deferred notes?").** Measured 2026-12-20 with `market-health`'s segment-yield
query: **2,101 of 5,906** large equities ($30.65 T) hold no placed revenue split for FY2023+. By the
regulator holding a filer, and what was read
([the reader-gap note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)):
- [x] SEC (343): 132 hold revenue rows none of which is placed ($1.69 T); 31 hold rows but no
      revenue (banks); 39 read into no rows; 170 file no annual report with the SEC ($3.25 T, a
      home-regulator question, below). [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-20:** concentration-risk qualifiers (benchmark open, type pinned to geographic),
      at priority −1 so they YIELD: a figure they qualify takes no part where the filing states a
      plain one, nor on an axis and period with plain figures. Branch
      `sec-a-plain-figure-before-a-qualified-one` (muffin-ingest). Gate over 42,896 held instances
      with the ConcentrationRisk axes, yielding by key only: 230 revenue splits gained, 0 lost,
      but Markel FY2024 lost Insurance and Reinsurance and IBM FY2019 its regions (a yielding
      figure joined a plain axis). Axis rule added; re-gate running. Then the axis migration and a
      targeted re-queue.
      **19:00:** the re-gate still moved Markel FY2024's split: a cross-tab's marginal was summed
      back by parent AFTER the yielding figures were set aside, so a synthetic `OtherMember` (107m)
      joined it. Marginals are now built first. The next re-gate moved complete long-lived-asset
      splits (Rayonier AM: CA, FR, US, other = 1,907m) to the US alone, because a revenue split of
      concentration countries set the axis's shared split; a yielding bucket now places only
      itself. Both rules have fixtures that fail without them. muffin-ingest#269; third gate
      running.
      **2026-12-21 03:00:** two more rules from the gates. A qualifier that does not yield keeps
      its figure plain (Trimble's regions under `ConsolidationItemsAxis`, broken by one
      concentration country beside them). And a cross-tab cell sums back to its parent only with
      cells of its own kind: PTC's plain Emflaza cell inside `country:US` no longer reconciles to
      a US total holding a concentration cell. Gate before these: 225 revenue splits gained, 0
      lost. Fifth gate running on `189ef8d`.
- [x] ESEF (225): 177 read into no rows ($2.43 T); 17 place other metrics only. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-20:** banks' total income (label rules for 22 phrases, concepts NetBankingIncome,
      GrossIncome, MargineDiIntermediazione; a concept decides between revenue and total income
      where a label names either). Gate over 3,697 reports: 74 gain a total-income split, 0 real
      losses (Elkem's base "revenue split" was wrong; a UK asset manager's segments now revenue,
      matching its geography total). Mapping `RevenueAndOperatingIncome` to total income was
      dropped: SCA and De'Longhi tag their revenue with it, and 64 bank reports (DNB) that need it
      wait for a bank signal from the filing itself. Patch held for branch `esef-bank-total-income`.
      **19:00:** the bank signal is in (`bank_concept`, `bank_signal`: an undimensioned
      `InterestRevenueExpense` or `FeeAndCommissionIncomeExpense` makes a report a bank's). Gate 3
      found Nordea's Swedish FY2024 table dated 2023, over its FY2023 report's figures: each
      segment is two columns (`2024 | 2023 3`) and the reader mixed the years (base had filed PB's
      2023 operating profit, 2,182m, as 2024). ESEF tables with two years per column group are now
      read one year at a time (`segment_note._year_tables`): both years read and reconcile to the
      tagged total income (12,084m and 11,743m). muffin-ingest#270; gate 4 running.
      **2026-12-21 03:00:** gate 7 (with the two-years rule, the glued-footnote year, a skipped
      table's twin and the Nordic `per produktgrupp` heading): **35 revenue splits gained, 0 lost,
      0 duplicate keys** over 3,697 reports. Of 168 facts that left their keys, 120 are still read
      (banks' operating income now total income, names cleaned of their dates); the rest are the
      old reader's wrong reads (countries on the segment axis, `the world`, `Riclassifiche`). The
      88 value changes are mostly the external line now served where the gross one was (Endesa,
      Enel, ENAV) and a year put right (Nyfosa). Two regressions found and fixed in `695d486`:
      only the first block that placed a split was read, so Husqvarna's product categories were
      lost once its divisions block read; and Burberry's gross segment line (£2,462 m) beat its
      external revenue (£2,461 m) on table order. Securitas keeps its gross line, from the first
      table, by the first-table rule (a 120m difference; its external line stays printed). Gate 8
      running.
- [x] NSE (180): 143 read into no rows ($1.34 T); 35 hold no annual filing since mid-2023. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-20:** the results list stops at FY2024; SEBI's Integrated Filing carries every
      quarter from March 2025 (`in-capmkt` taxonomy). muffin-ingest#268 (rolled 12:16) reads it,
      muffin-deployment#607 (deployed 12:10) seeds its four axes. Tiny live subset `dbyuzvvb`
      (RELIANCE, MARUTI, ABB): 3 integrated lists answered, 5 instances fetched and read, 80 rows
      placed, 2 with no segments. Next: backfill over `grid:nse_filer` and re-measure the 143.
      **2026-12-22:** the grid backfill had run (`fuygfwym`, 12-20) and India stayed at 168. Read
      from each one's newest instance (`IsCompanyReportingMultisegmentOrSingleSegment`): **140
      ($1.29 T) state "single segment"** in their own filing, so they have no split; Mazagon Dock
      files `ExemptedFromSegmentReporting`; 12 hold no instance; 6 banks and insurers. The rest
      found a reader gap: a standalone filing was always refused, and **55 of 642 filers file
      standalone only** (Tata Elxsi since FY2016, Gillette India, Bharti Hexacom). A standalone
      filing is now its year's statement when no consolidated result is listed for the year and the
      year is outside the consolidated span; gap years between consolidated years stay refused
      (Reliance FY2022's list holds only a standalone row). Segment names unescaped (`&amp;` had
      named 160 members `...Amp...`). Gate over every held filing: 0 splits lost, 46 gained over 17
      filers, 392 filings changed only by the rename. muffin-ingest#275 rolled 21:00, `nse` 22
      (muffin-deployment#614). Backfill `pefbydbp` (26 of 26): 7,893 filings = 4,721 read + 3,097
      standalone refused + 75 absent; the 147 newly named filings fetched; 443 standalone filings
      read as statements; 2,381 `Amp` rows retracted. **India 168 -> 159**, of which 140 state a
      single segment. Total large equities without a split **1,954 ($27.94 T)**.
- [x] CNINFO (62): 53 read into no rows ($2.35 T), mostly banks. **Decided 2026-12-20:** regional
      operating segments go on the operating-segment axis as filed; revenue printed only as
      components is computed and kept where it reconciles, marked as computed
      ([the China note](docs/deferred/2026-11-27-what-china-s-segment-note-reader-cannot-read-yet.md)).
      **2026-12-20:** branch `cninfo-bank-notes`: the presented and running-header units, a unit
      caption over a header, the year in a header's label column, a unit stated once before the
      note, regional segments (not under a geography heading), letter-spaced totals, 本期数 and
      上年同期数, rule lines, a table continued under its repeated header, one unnamed table, and
      a per-share label's unit ignored. Each rule mutation-proven (16 of 16 caught). Gate over 832
      held reports (744 recent read into no rows or through the note, plus the 88): **115 gain a
      revenue split, 0 lose, 0 errors**; the 7 changed are corrections. Still to do: computed
      revenue from components (ABC, PSBC, Chongqing), BoCom's rotated pages, CCB's traditional
      edition.
      **19:00:** computed revenue built: a bank's note listing net interest and net fee income
      (either word order) and no 营业收入 row gets a summed row, marked `computed`; stage 2 keeps
      it only within 0.5% of the year's stated revenue (`cninfo.keep_computed_revenue`). ABC
      FY2025 sums to 725,306m and FY2024 to 710,555m. A lone year under the header now names the
      table's year (ABC's 2024 table had been dated 2025). `security_segment.computed` deployed
      first (muffin-deployment#608, 19:16), since every writer sends it. muffin-ingest#271; the
      full gate over 832 held reports running.
      **2026-12-21:** gate done: **113 gain a revenue split, 0 lose**. #271 green; it rolls with
      the SEC and ESEF branches once their gates are classified, then the migration bumps
      `cninfo` to 26.
      **2026-12-23:** brokers' business tables, whole yuan, a region table with no cost column,
      the older forms' regions, the note beside main tables that split no business, and one year
      under every column naming a note table's year (production serves 中集集团's 2024 split as
      FY2025's). Gates: 159 of 1,198 targeted reports gain a split (19 removals, all corrections);
      971 random reports lose nothing. The random gate found three regressions the targeted one
      could not. muffin-ingest#281 rolled 19:03, `cninfo` 27 with muffin-deployment#620 (deployed
      19:19). `jfktfwwe`'s queued chunks now read at 27; the 21 it ran at 26 (525 filers) re-run
      as `pifafjat` (priority −2), launched 19:22.
- [x] EDINET (42): 35 read into no rows; E32486 and E02946's older reports. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-22:** the v13 re-read has landed (30,655 reports). Tagged-split disputes over every
      filer's newest report: **2 of 2,133** (E32486, E33868), from 27 of 1,993.
      **2026-12-23:** US GAAP filers' segment notes (a section of the notes block), revenue less an
      adjustment column as the last resort, 次のとおり introductions, and seven rule rows.
      Gate 2 over 30,670 reports: 117 gain a split, none lose (after narrowing 海外計); ESEF
      unchanged. `OrdinaryIncomeBNK` withdrawn: it dated six banks' splits a year early.
      muffin-ingest#282 rolled 19:03, `edinet` 14 with muffin-deployment#620 (deployed 19:19);
      stage-2 re-read `jzxvctji` over `grid:edinet_filer` (priority −1) launched 19:21.
- [x] **Japan's banks and Fujifilm** (2026-12-23): `OrdinaryIncomeBNK` is a bank's revenue, in the year
      its table states; Fujifilm's stacked and grouped tables read. 173 reports gain a revenue split,
      none loses one; 72,485 segment figures in 3,142 reports placed. muffin-ingest#283 rolled 21:39,
      `edinet` 15 with muffin-deployment#621. `jzxvctji` had not started, so it re-reads at 15.
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [x] check 2026-12-26 — **`jzxvctji` (EDINET at 15) has drained**: 0 of 30,703 reports behind the version;
      Japan Post Bank, Musashino Bank and Fujifilm serve FY2026 splits that add up. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [x] **Chugai (E00932)** (2026-12-23): its two revenue columns a year are read as one, regions served
      FY2018-FY2025. muffin-ingest#285, rolled 22:58; `eejvqxxa` re-reads it.
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [x] **Shiseido (E00990)**: closed 2026-12-24 without a change. What the reader misses is two unplaced
      depreciation figures of one FY2018 report, and its page shows them in the table as printed.
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [x] **SEC: the column that adds up** (2026-12-24): eliminations were stored as segment revenue for Aon,
      Abbott, 3M, State Street and Nike. Gate over 143,217 filings: 2,425 gain their first split, 32
      one-line "splits" go. muffin-ingest#288 (rolled 12:27) and muffin-deployment#625, which re-queues
      14,219 SEC and 318 DART filings and makes 3,394 tagged 6-Ks due. Open: the re-read, then re-measure.
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [ ] **Nine more European countries** (Austria, Greece, Ireland, Portugal, Luxembourg, Hungary, Iceland, Lithuania,
      Cyprus; 130 companies): live 2026-12-30 (muffin-ingest#335 to #337, muffin-deployment#672). Poland, Romania and
      Czechia stay off: the index stopped collecting them. **Version 16 the same day** (muffin-ingest#341,
      muffin-deployment#675): reports printed as running text, 546 more splits. Open: the second pass over
      reports the index refused (done; a fourth pass runs for the last 147). **Version 17 the same night**
      (muffin-ingest#344 and #345, muffin-deployment#676): landlords, insurers and savings banks, 303 more splits.
      The version 16 re-read finished (200 of 200 runs). **2026-12-31:** the re-read at 17 starts by itself after the
      price night (`/tmp/claude-eunode/run4.sh` on the node, reason `eu-v17-again`, ~3 h): check it ended, count
      companies with a split per country, time the app's reads, then tick this.
      [note](docs/deferred/2026-11-28-what-europe-s-segment-note-reader-cannot-read-yet.md)
- [x] **Prune Dagster's event log** (2026-12-24): 6,225,776 superseded events deleted in three passes, then
      compacted: 20.5 GB -> 9.3 GB, and all 407,658 partitions keep their status. The daily schedule
      starts with muffin-ingest#289; the alert is 15 GB (muffin-deployment#624).
      [note](docs/deferred/2026-12-23-dagster-s-event-log-is-90-percent-superseded.md)
- [x] check 2026-12-25 — **the first scheduled prune** (04:40 UTC): `finished=True`, about one day's events
      deleted. [note](docs/deferred/2026-12-23-dagster-s-event-log-is-90-percent-superseded.md)
- [x] **DONE 2026-12-25: 421 of 422 counts identical, 337 MB restored in 11 minutes.** check 2026-12-25 — **prove a restore of Dagster's nightly dump** (in the bucket since 2026-12-24).
      [note](docs/deferred/2026-12-23-dagster-s-database-is-in-no-backup.md)
- [ ] 2026-12-31 — delete `/mnt/data/dagster-db-copies/` (the copy taken before the prune).
      [note](docs/deferred/2026-12-23-dagster-s-event-log-is-90-percent-superseded.md)
- [x] DART (24): 15 hold revenue rows none of which is placed. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-22:** two shapes. (1) A company filing SEPARATE statements only had every figure
      refused, because `ConsolidatedAndSeparateFinancialStatementsAxis` is pinned to
      `ConsolidatedMember` (HPSP: splits reconciling to its separate revenue, 172.96 bn won). Read
      as the statement now, but only when every held report of the filer for that year is
      separate-only: a correction can restate only the separate statements of a consolidated year
      (01084364's FY2020, refiled 2022). Gate over 23,973 held archives: 193 revenue splits gained
      over 39 filers, 0 lost, 10 collision years refused. muffin-ingest#277 rolled 22:08, `dart`
      22 (muffin-deployment#615). (2) The banks: no Korean financial tags its segment note in
      dimensions before FY2025, and banks tag it line by line on filer extensions. The user's
      decision (2026-12-22): the bank's own total where it labels one 총영업이익 (Hana), else
      operating profit + G&A + the credit-loss charge, marked computed, kept only where its own split
      adds up. muffin-ingest#278 (also DART's gate 32 → 64 MB, reading five FY2025 insurers'
      reports) and #279 (a cell missing a pinned qualifier is offered the column carrying it: Woori),
      merged 2026-12-23. Gates: KB, Shinhan, Hana, Woori gain total income; no placed row lost over
      SEC, DART and NSE. Muffin-deployment#616 (DART 23, and a re-queue of 11 SEC filings) deploys
      after the roll, then DART's re-read. Not reachable from XBRL: Meritz, KakaoBank, JB, BNK (no
      segment dimensions), IBK and Samsung Securities (no operating profit per segment).
      (3) The registry: KRX stock codes can be alphanumeric (83 of 4,029 in `corpCode.xml`,
      Samsung Epis Holdings `0126Z0`), which the registry parser refused (muffin-ingest#280, merged
      and rolled 2026-12-23 06:34). Preferred lines are not in DART's registry at all; ISIN digits
      4-8 are the KRX issuer code every share class shares, so `issuer_sibling_links()` gains a KRX
      branch (muffin-deployment#617: holes only, refused on two filers or a disagreement with the
      LEI link; on production 4 links, 0 removed, 0 refused). #616, #617 and #618 deployed
      2026-12-23 07:39; the DART v23 re-read (`zwmvzmxb`, priority −1) was launched 08:00.
      **2026-12-23 Next:** when `zwmvzmxb` ends, run the registry asset (alphanumeric codes) and
      `security_filer_siblings`, then re-measure the 27.
- [x] Taiwan (151): waits for pass 2 and stage 2. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-21 03:07:** pass 2 (`xowvjafh`) completed; stage 2 over all 529 filers launched as
      `fbxsoxrj` (priority −2). Its outcome counters measure the reader over pass 2's documents,
      so no separate gate.
      **2026-12-22:** stage 2 `fbxsoxrj` 53 of 53 SUCCESS: 5,996 annual reports listed, 4,778 read
      (1,895 with no table: scans and older reports, the OCR note), 1,218 not yet held, 30,991
      figures placed, 6 units rescaled. **Taiwan's large equities without a split: 156 -> 45.**
- **2026-12-22, shipped:** muffin-ingest#269–#272 rolled 16:36 (SEC yielding qualifiers, ESEF
  banks and two-year tables, China's bank notes and computed revenue, raw writes one row group at a
  time). The first deploy failed: `supabase db push` refused the ESEF and China migrations, dated
  before #608's; muffin-deployment#612 renamed them and added a CI guard. Deployed 17:19: SEC axes
  plus a re-queue of 2,638 filings, ESEF at 12, China at 26. Passes launched at −2: SEC pass 11
  `rnlntxxn`, ESEF `gnawmkbs`, China `jfktfwwe`. Large equities without a placed revenue split:
  **1,975 of 5,918 ($29.34 T)**, from 2,101 ($30.65 T) on 12-20, before these re-reads land
  (US 173, IN 168, CN 167, AU 110, CA 104, DE 99, CH 95, HK 85, JP 61, BR 59, SA 51, TW 45).
- [ ] **Step 10: Hong Kong's segments from HKEXnews** (approved 2026-12-23, every report since 2007):
      [spec](docs/specs/2026-12-23-hong-kong-segments.md).
      Steps: (1) deployment: control rows, `/hkex/` cache location, guard test, data volume +40 GB;
      (2) ingest: provider, `en_note` reader, lane, gated over the 78 sampled reports; (3) live tiny
      subset, stock pages rendered; (4) enable and drain; (5) gate again over the drain.
      [note](docs/deferred/2026-11-26-english-annual-report-pdfs-are-the-last-segment-source.md)
      **2026-12-24:** (1)-(3) done; reader at version 3 (muffin-ingest#290, #293), lane running by itself
      (#295, rolled 17:24), 5,886 reports of 444 companies due. Open: the waves drain (~9 of about an
      hour), then enable `hkex` in `disclosure_source`, render two pages, and re-run the gate.
      **Version 4** (muffin-ingest#296, muffin-deployment#628): about 25 more companies' statements read
      right, found by comparing each report with Yahoo and with the next report. Roll, then deploy.
- [ ] **Taiwan is enabled** (2026-12-24, muffin-deployment#627), its floor daily at 09:35 UTC, 16 reports
      re-queued for a unit per share (muffin-ingest#292). Open: pass 3's older reports read by stage 2
      (4,775 of 6,009 read on 2026-12-25).
      [note](docs/deferred/2026-12-18-older-taiwanese-reports-read-no-table.md)
- [x] **A document's Yahoo figures are in one currency** (muffin-ingest#291, rolled 17:24): re-run
      `yahoo_statement` over the 83 companies holding several labels, and GFL.TO, ST, 1691.HK, 152.HK and VK.PA fetched again
      (2026-12-25): each is in one currency. BANPU-R.BK keeps two, from two documents, each right. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- **2026-12-24 20:08, measured:** 1,871 of 5,921 large equities ($25.97 T) hold no split, from 1,975 on
  12-22. By filer: none 918 ($13.5 T), SEC 293, ESEF 186, NSE 152, HKEX 119 (its re-read has not run),
  Taiwan 43, CNINFO 36, EDINET 29, DART 21. The query is in `market-health`.
- [x] **DART's registry with letters in the stock codes** (2026-12-24 19:57): 2,126 of 2,143 Korean equities
      mapped (70 links changed), then the sibling links (1 new, 15 refused).
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- **2026-12-24: filings.xbrl.org's front end is overloaded** (connects, then drops after 5 s, from the node
  and from here alike), so it is not a block on us. The version-12 re-read no longer needs it: `gnawmkbs`
  was cancelled and `pqtdmtsv` reads the stored reports only.
- [x] **Europe, a table's own total** (muffin-ingest#298): rolled 2026-12-25 03:03, `esef` 13 deployed 03:18,
      re-read by `irgsmnqf`. Checked 2026-12-26: 615 companies serve a split (from 541), BBVA, Orange, Mapfre
      and Airbus among them, and Hikma's wrong one is gone.
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [x] **Two hourly database jobs walked towards their limits** (muffin-deployment#631): over the ten hours
      after it, the spine refresh takes 31 s at the median (was 155) and the universe sample 50 s
      (was 90). `muffin-cron-headroom` reads a 24-hour peak, so it clears on 2026-12-26.
      [note](docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md)
- [x] **The `sql` slot was held 21 hours a day**: a pool is held only while its step runs since
      2026-12-25 11:33 (muffin-ingest#300, muffin-deployment#633), and the PDF readers have their own.
      The first hour showed what that leaves open: three CNINFO runs held every run slot, two of
      them waiting for the reader. Background runs are limited to two of four (muffin-deployment#635,
      muffin-ingest#302).
      [note](docs/deferred/2026-09-16-sql-pool-run-granularity-blocks-every-lane.md)
- [x] check 2026-12-31 — **after #299** (done 2026-12-30): a `cninfo` run takes 0.6 to 1.5 min (was 8.2), an
      `edinet` one 1.0 (was 1.5), and the database slot is held 3 to 5 hours a day (was about 20).
      [note](docs/deferred/2026-09-16-sql-pool-run-granularity-blocks-every-lane.md)
- [ ] **orjson has a critical advisory with no fixed release** (2026-12-25): upgrade when one exists.
      `filelock` 4.3.0 is in (muffin-ingest#238, #239, merged and rolled 2026-12-25).
      [note](docs/deferred/2026-12-25-orjson-has-no-fixed-release.md)
- [x] **1,081 companies are shown under a symbol we do not price**: shown under the one we price since
      2026-12-25 11:18 (muffin-deployment#632, muffin-ui#156); old tickers lead to their company.
      [note](docs/deferred/2026-12-24-a-thousand-companies-are-shown-under-a-symbol-we-do-not-price.md)
- [x] **109 companies worth $4.3tn are priced on US over-the-counter lines** (2026-12-25; **2026-12-27: five are
      left**, each a separate line: State Bank of India's receipt, Telecom Italia's savings share, Richter, two others): Airbus, ICBC, every
      large H-share. Built: muffin-ingest#302, muffin-deployment#635. After the roll, replay
      `security_symbology` for the 164 companies the rule changes, then check their symbols.
      [note](docs/deferred/2026-10-05-what-the-dead-symbol-repair-cannot-reach.md)
- [x] check 2026-12-27 — **the re-priced companies**: done, 14 of 14 looked at have it. Each has a price history under its new symbol and a
      market cap (`security_price_span`, `security_market_cap_usd`), and the H-shares carry their
      A-share's segments (CNINFO's Hong Kong list links them by `.HK` symbol).
      [note](docs/deferred/2026-10-05-what-the-dead-symbol-repair-cannot-reach.md)
- [x] **31 companies were held twice** (2026-12-25): merged 2026-12-25 with the user's yes, and a daily job
      merges new pairs of one share class (muffin-ingest#303, first run 2026-12-26: none left). The
      buyback lines are gone (muffin-deployment#637). [note](docs/deferred/2026-12-25-some-companies-are-held-twice.md)
- [ ] **Read the terms of CNINFO, NSE India and Yahoo** (2026-12-25): their pages did not open. Decided for the
      two that were read: Hong Kong goes on, Australia is left. [note](docs/deferred/2026-12-25-two-exchanges-sites-restrict-automated-use.md)
- [x] **Insurers' premiums by segment, as a split of their own** (done 2026-12-26: the re-read ended, and 72
      companies serve one, Progressive, Travelers, Arch and Chubb among them): reader, database and app live 2026-12-25
      11:50 (muffin-ingest#301, muffin-deployment#634, muffin-ui#157). About 6,000 filings of 121 insurers
      are being read again (backfill `dhiivzqh`, 116 runs). When it ends, read Progressive,
      Travelers, Arch and Chubb in `security_segment_premiums` and on their pages; expected about
      60 companies. [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [ ] **Brazil, from its regulator CVM** (the user's choice, 2026-12-25; its data is under an open licence):
      **live 2026-12-26 17:07 UTC** (muffin-ingest#305 and #307, muffin-deployment#641, muffin-ui#159).
      First five companies read, every split equal to the filed total; 1,514 reports of 2010 to 2026
      listed. `cvm_reports_due` reads the history by itself, one to two days.
      - [x] muffin-deployment#642 (the source counted in coverage, the coverage page's texts): deployed 22:23.
      - 2026-12-27 18:30: about a fifth of each year's reports are read, and 15 of those 20 or so companies have a
        split every year since 2014. The last four runs waited behind 700 others and were moved forward. The check
        reads zero meanwhile, because it counts only reports waiting a week.
      - [x] check 2026-12-29: `every_cvm_report_was_read` passes, all 1,530 reports are read, and 65% to 76% of
        each year's hold a split of the year's revenue, 2011 to 2026.
      [spec](docs/specs/2026-12-25-brazil-segments.md),
      [note](docs/deferred/2026-12-25-which-market-comes-next.md)
- [x] **Every reader's comparison read, and all live** (2026-12-26, 22:14 to 23:49 UTC):
  - [x] SEC and Korea, sums over a grid (muffin-ingest#306, muffin-deployment#645): over every stored filing, 1,745
        American splits of 2024 to 2026 and 4,363 older ones now add up, and 84 and 195 are no longer placed.
        4,426 filings re-queued, and 152 more for years a newer filing gave up (#646).
  - [x] Europe's revenue notes (muffin-ingest#309, muffin-deployment#644, `esef` 14).
  - [x] Hong Kong (muffin-ingest#308, muffin-deployment#648, `hkex` 5): 951 of 5,952 reports differ, 208 gain
        a split. Its re-read started by itself at 23:41.
  - [x] Brazil reads with the same rule (`cvm` 2).
  - [x] A regulator counts while the company files with it (muffin-deployment#648).
  - [x] New fund filings were not queued from 2026-12-16 (muffin-ingest#312); an alert for a sensor that only
        fails (muffin-deployment#647).
- [ ] **Taiwan's re-reads** (muffin-ingest#310, muffin-deployment#646): `aupalmwl` (13 financial holding
      companies, fresh lists) and `ikcpepzh` (the whole grid, 2,409 reports due), both launched 23:50.
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [x] check 2026-12-29 — Taiwan is read but for 250 reports of 37 companies, which the daily visits take. Cathay
      (350.4 bn) and Fubon (381.3 bn) hold their five businesses to the bank's own total. Micro-Star's 2013 and 2014,
      Parade's 2014 to 2017 and Mitac's 2015 are still a thousand times too small:
      [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
- [ ] **China's reports by year, unit and layout** (muffin-ingest#316, muffin-deployment#649): rolled 02:21 and
      deployed 02:39 UTC on 2026-12-27. Every held report is read again by backfill `nwjlpskm` (stage 2 alone,
      `grid:cninfo_filer`, priority −1, about 30 hours).
      [note](docs/deferred/2026-12-26-china-s-reports-by-year-unit-and-layout.md)
- [x] **54 companies no registry had matched** (muffin-ingest#314): 52 Chinese ones by the symbol they are priced
      by, two Indian ones by the ISIN a split renewed.
- [x] **A split of the segments' own total** (muffin-ingest#315, muffin-deployment#649): Nu Holdings, JBS,
      Birkenstock and Weyco, 18 filings.
- [x] The hourly heartbeat goes before every other run (muffin-ingest#313).
- [x] **The data disk grew 380 -> 480 GB** on 2026-12-27 (the user's decision, about $4.25 a month): 472 GB usable, 191
      free, and the three Dagster services kept running through the deploy.
- [x] check 2026-12-29 — **China after its re-read**: every report we hold is read. SF Holding, Yili and China Coal are
      right (China Coal's businesses add up to more than its revenue before eliminations, so they are kept and not
      drawn as a split). 32 company-years are still 100 times too large, all of 2004 to 2011 but Hengli's, which is a
      real change of business; they stand in the 18,473 older reports not held, 2007 to 2020 mostly, which the daily
      visits have fetched since 12-28 at 2,000 to 4,000 a day (about 13 GB a day).
- [ ] check 2027-01-04 — those 18,473 older Chinese reports are read, the 32 company-years are right, and `/mnt/data`
      stands under 80% (64% on 12-29).
      [note](docs/deferred/2026-12-26-china-s-reports-by-year-unit-and-layout.md)
- [ ] **Brazil's audited statements are in the files the segment lane fetches** (2026-12-26): three years a
      report, where we hold Yahoo's.
      [note](docs/deferred/2026-12-26-brazil-s-audited-statements-are-in-the-same-files.md)
- [ ] check 2027-07-12 — **the EU's single access point (ESAP)** opens to the public on 2027-07-10: see whether it
      gives German annual reports in bulk (100 large companies, $2.34tn, hold no split).
      [note](docs/deferred/2026-12-25-which-market-comes-next.md)
- [ ] Then, still in 6c: the 1,074 large equities with no regulator lane ($15.24 T: CH, DE, SA, AU,
      CA, HK, BR, IL, SG…). Measure candidate sources per country and bring options (decided
      2026-12-20). [note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md)
      **2026-12-23, measured:** 1,116 large equities ($15.80 T) hold no split and no filer at an
      enabled regulator (42 of them Taiwanese, under `mops`, still disabled). By primary venue: HK
      135, AU 103, DE 82, US 82 (no SEC annual filing), CH 71, CA 62, SA 52 ($2.38 T). Sources
      probed: filings.xbrl.org has FY2024+ reports for AT 15/17, GR 10/12, IE 5/7, HU 2/3,
      PT 4/7, LU 3/7 (DE, CH none); HKEXnews lists annual reports by stock with JSON and they carry
      text; ASX's announcement feed answers (unofficial Markit endpoint); Saudi Exchange refuses
      non-browser clients.

Decisions (the user, 2026-11-26):
- **Company key:** the regulator filer, mapped onto every listing (CNINFO's HK list,
  shared LEI issuers, the N-PORT issuer fix).
- **One regulator per security:** the home lane skips companies the SEC covers, with a WARN check.
- **Raw:** EDINET archives and ESEF reports are kept whole for good; the volume grows as needed.
- **Parser version:** one per regulator.
- **China's PDFs:** kept from now on (pruning stops).

- [x] 0. Spec, this section, rework table row 6c, deferred notes:
      - [curation of the new namespaces](docs/deferred/2026-11-26-the-new-segment-namespaces-need-curation.md);
      - [English PDFs, option G](docs/deferred/2026-11-26-english-annual-report-pdfs-are-the-last-segment-source.md);
      - [the parser singleton drop](docs/deferred/2026-11-26-drop-the-segment-parser-singleton.md).
- [x] 1a. deployment: per-regulator `segment_parser`, `segment_total_concept`; CI reads per
      regulator; guard test (#548, deployed 2026-11-26). `security_filer.via` moved to 3b.
- [x] 1b. ingest: queues read their regulator's version; `sec_instances_due` above the cap; WARN
      check `no_period_has_splits_from_two_regulators`, baseline 0 (#205, rolled 2026-11-26). The
      floor helpers move to `lib/` in step 5.
- [x] 2. A, SEC (#206, #207; deployment #549, #550; live 2026-11-26): 64 MB gate; three
      fallback revenue totals; 1,943 filings re-read, 13 companies gained a split (9 large,
      $0.91 tn); `held` requires an accounts filing.
  - [x] 2026-11-27: backfill `sskwxxck` (the 56 filings over 32 MB): 26 of 26 SUCCESS,
        56 instances fetched (2.4 GB) and read, 0 too large, 0 failed, 2,153 rows. **HSBC**
        serves segment and regional splits for 2023-2025 that reconcile exactly (68.27 bn USD for
        2025). **Santander** reads 3 20-Fs at v20 and writes no segment row: its segment facts
        use concepts the SEC vocabulary does not name. Open yield gap of step 2.
        **Measured 2026-11-27 (FY2025 instance, 30.9 MB):** not a vocabulary gap. A bank's
        business split is its TOTAL INCOME, tagged `ifrs-full:GrossProfit` (69 facts on
        `SegmentsAxis` contexts; consolidated €58.67 bn), and no revenue concept sits on a segment
        context. The revenue we serve for it is a different line (€66.09 bn, SEC), so such a split
        never reconciles against revenue, and storing it as revenue would mislabel it. The same
        question as MUFG's 粗利益 and China's banks (ICBC states the line as 营业收入): **a user
        decision** whether a bank's total income is a segment metric of its own.
        **Decided (the user, 2026-11-27): its own metric, `total_income`.** Reconciled against
        the filing's own total-income figure; the stock page labels the split "Total income" and
        takes shares of it; classification reads it like revenue. Nothing that is not revenue is
        stored as revenue.
        **Scope decided (the user, 2026-11-27): follow the filing.** `total_income` only where the
        filing itself does not call the line revenue: Santander's `GrossProfit` (its "total
        income"; a bank's GrossProfit only, by industry, since an industrial's is gross profit)
        and MUFG's 業務粗利益. The 146 banks already serving a split their filing calls revenue
        (JPM, BAC, HSBC, HDFC Bank, SBI…) stay revenue, and China's banks are read as revenue
        from 营业收入 (ICBC ¥838,270 m). Cross-GAAP bank comparison stays a curation question.
- [x] 2b. **Banks' total income** (decided by the user 2026-11-27, under step 2 above; not built).
      **Done:** `total_income` (#576), the UI (muffin-ui#146), the 14 axis rows and Santander (#581), and every figure kept (spec steps 1-5). The spec's step 6, docs, goes with step 9.
      Santander's `GrossProfit` and MUFG's 業務粗利益 as a `total_income` segment metric, scoped to
      what the filing does not call revenue:
      [the bank note](docs/deferred/2026-11-28-a-bank-s-segment-split-is-its-total-income.md).
  - [x] 2026-11-29: measured. MUFG and Mizuho serve SEC revenue splits, so EDINET's gross-profit
        banks are SMFG, Sumitomo Mitsui Trust, Resona, SBI Shinsei and Aozora, and each TAGS its
        total, on the segment-total context (the old "no tagged figure" had searched consolidated
        contexts only). EDINET also tags most business splits on `OperatingSegmentsAxis`, equal to
        what the note reader stored:
        [the EDINET tags note](docs/deferred/2026-11-29-edinet-tags-its-business-segments.md).
  - [x] Gate segment-total anchors (option A) over every held EDINET report and build them
        (version 5, muffin-ingest#225, muffin-deployment#575).
  - [x] 2026-12-04: `total_income` schema (muffin-deployment#576, deployed 22:04 UTC, EDINET version
        6): the metric, the label rule, the serving column and its share, classification reading it
        like revenue where no revenue split exists. 143 tests, 7 of 7 mutations. Anon latency all
        under budget (business lines 161 ms). Version-6 re-read `cptkfitl` (whole grid, stage 2,
        priority -1), the four held banks first (`niydfzse`; SBI Shinsei has no EDINET filer row).
  - [x] UI: muffin-ui#146, merged 2026-12-04 (a split's measure: revenue, else total income;
        shares of the filed total on the signed sum, never of revenue; no empty flow card).
        Rendered from the branch against live data: SMFG, Resona, Apple unchanged. Confirm the
        deployed bundle
        ([bank note](docs/deferred/2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).
  - [x] 2026-12-04, decided by the user: **draw the eliminations** for the 289 revenue splits that
        add up only with a negative line (Sankey gross node, then a negative step to revenue;
        shares of the filed total)
        ([note](docs/deferred/2026-12-04-a-negative-line-withholds-a-revenue-split-s-shares.md)).
        **Built 2026-12-06:** muffin-ui#147, live 08:02. The split is drawn in its own year (the
        user, 2026-12-06): 893 pages had segments and flow from different years.
  - [x] Santander's SEC `GrossProfit` as `total_income`, scoped to banks
        **Done 2026-12-06:** the scoped row shipped in muffin-deployment#581; the docs go with step 9.
        ([bank note](docs/deferred/2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).
        **2026-12-06, measured:** no other SEC bank gains a split from GrossProfit, and Santander
        needs its own axis row and a partition preference. The user asked whether it generalises;
        it does, as a family: 60 filers (66 axes) are blocked by a filer-defined axis. **Decided
        (the user, 2026-12-06): curate the family axis by axis; all 14 rows adopted (Santander,
        SAP, Pearson, Braskem, BAT, Wipro, Hexcel, BD, TE, HII, Wheaton, Energy Fuels, Osisko,
        BeOne) on the reported basis; and nothing is dropped: every figure that may be relevant is
        stored and shown, even when it does not add up** (the six external/intersegment filers and
        Santander's countries included). **Decided the same day:** widen `security_segment`
        with the figure's other dimensions, keep every dimensioned figure of a segment metric,
        show them in a collapsed table under Business lines, XBRL lanes first.
        [Spec](docs/specs/2026-12-06-every-segment-figure-is-kept.md).
        [Note](docs/deferred/2026-12-06-filer-defined-segment-axes.md).
        **2026-12-06, step 1:** muffin-ingest#236 rolled 13:12 (the writer names its key
        constraint, so the key swap cannot break it); the schema change (column, eight-column key,
        served views filtered, `security_segment_other`) is in a muffin-deployment PR. Next: the
        library, then the 14 axis rows and the scoped GrossProfit row.
        **2026-12-06, step 2:** muffin-ingest#237 rolled 19:59. Its gate over every held instance
        (44,837 SEC, 11,430 DART) caught the first one-kind rule replacing 35 EXACT mixtures
        (Grainger's U.S./Canada/Other, Hyster-Yale's regions); now it fires only on a mixture that
        misses, and only for an exact one-kind subset, business lines first: 4 documents move,
        each read by eye. muffin-deployment#581 (14 axis rows, the scoped GrossProfit, "More from
        the filing" per fiscal year, SEC parser 21) is deploying; it moved 91 documents, all the
        14 filers', +3,310 placed rows, none lost.
        [Drain note](docs/deferred/2026-12-06-every-sec-filing-is-read-again.md).
        **2026-12-07, step 4:** muffin-ui#148 live 12:26 (6c288c6): "More from the filing", rendered
        against live data for Santander (292 figures), Toyota (70), TE (24) and Apple (15). The
        render found "Corporate Non" for `us-gaap:CorporateNonSegmentMember`; fixed in the same
        PR. Next: step 5, the note readers (EDINET, ESEF, CNINFO's unplaced tables).
        **2026-12-07, step 5 decided (the user):** the note readers drop whole tables (EDINET
        ~86,000 of 150,834, ESEF ~17,000 of 19,742). Figures the reader can interpret are stored as
        figures; every other table is stored as printed, text tables included; the reader gaps
        (Orkla, Grifols, a Japanese unit line printed apart) are fixed first.
        [Note](docs/deferred/2026-12-07-the-note-readers-keep-every-table.md).
        **2026-12-07..12, step 5 built:** #242 (header units, Orkla's tag total, every table
        stored as printed), muffin-deployment#583/#584, muffin-ui#149 ("Tables from the segment
        note"). **2026-12-12 (the user): a read table's other lines are kept too, figures and
        printed.** muffin-ingest#243 (rolled 16:01) fixes the header kind (Japan Tobacco FY2025),
        a split of a negative revenue (Quilter, market-verify 12-10), dates by the printed total,
        and keeps every adjustment column and known line. muffin-ui#150 labels read tables, and
        muffin-deployment#585 serves them, reads capex with および, and bumps EDINET 8 / ESEF 7.
        Gate: 199,169 figures added, 26 removed (all explained).
        [Note](docs/deferred/2026-12-12-a-read-table-s-other-lines-are-not-shown.md).
  - [x] 2026-12-12: **EDINET's and ESEF's re-read at 8 and 7**: EDINET drains by its due sensor
        **Superseded 2026-12-13:** both are read again at 11 (muffin-deployment#594); Japan Tobacco's page is rendered after that re-read.
        (~24 h), and ESEF needs a backfill of `esef_segment` over its grid. Then render Japan
        Tobacco's page (FY2025 business lines, read tables labelled), and run market-verify.
        [Note](docs/deferred/2026-12-12-a-read-table-s-other-lines-are-not-shown.md).
  - [ ] 2026-12-12: **Nordic vocabulary and nil cells**: `elimine- ringar`, `konsern`,
        `yhteensä`, `segmentit yhteensä`; whether a nil cell counts as a member when two readings
        are compared (E00250). Then CNINFO's skipped groups.
        [Note](docs/deferred/2026-12-07-the-note-readers-keep-every-table.md).
        **2026-12-12, built:**
        - muffin-ingest#244: Nordic roles with line breaks rejoined, a nil member casts no vote,
          whole-line hits, footnote pieces that are no heading, and a line matched only by
          coincidence takes its table's period.
        - muffin-deployment#586: the rules, EQT's `Justerad total` and comparability items, and
          the bumps EDINET 9 / ESEF 8, applied after the roll.
        - The first gate found the coincidence dating (E00130) and E31640's particle-led footnote
          piece. The re-gate is pending.
        - **CNINFO's skipped groups:** muffin-ingest#245, merged. Its gate: 5 splits gained, 0
          lost, 337 sales-mode figures in 182 of 1,758 reports.
        - **The user, 2026-12-12: CNINFO's whole history is read again, fetched where pruned**
          (58,744 reports due, 16,804 held), with `/mnt/data` grown 235 -> 300 GB (PAID, ~$2.76 a
          month). Both are in #586; the plan shows the volume updated in place.
        **2026-12-12 23:20-23:40, shipped:**
        - Gates over every held report against the running reader:
          - ESEF: 7 splits gained, 0 lost.
          - EDINET: 1 gained, 2 lost, both E31977's partial split of a page-split table's right
            half, withdrawn.
          - Re-dated facts: 4,907 new dates backed against 33 old (small recurring values).
          - Four defects were found by the gates and fixed: the coincidence dating, E31640's
            particle-led footnote piece, EQT's adjusted total, and Mondi's gross line.
        - muffin-ingest#244 and #245 merged and rolled 23:22 (two SEC pass-4 runs failed by the
          roll were re-executed).
        - muffin-deployment#586 deployed 23:25-23:36: ESEF 8, CNINFO 21, `/mnt/data` 295 GB usable
          (51% used). ESEF re-read backfill `hhtdpnvy` at -1.
        - CNINFO re-reads through its floor (30-day spread). First tick 2026-12-13 07:35; read
          its counters.
  - [x] 2026-12-12: **muffin-ingest#246, a table split by a page break read as one** (EDINET).
        **Done 2026-12-13:** rolled 02:53, EDINET version 9 (muffin-deployment#587).
        - Gate against #244: 88 splits gained.
        - It lost two, both fixed since: E04873, whose unit sits between the halves, and
          E03134, whose unit row hides in a deeper header.
        - The next gate (00:00) was clean: 88 gained, 0 lost.
        - It also showed Kubota's two years joined into one table. Its blank 売上高 row named
          nothing, so the halves passed as disjoint; fixed in `d9426e2`, where names come from
          the deepest header row that names anything.
        - What is still gone is the consolidated column `連結財務諸表計上額(注)x`, once stored as a
          segment member: a fix.
        - Final gate `/tmp/claude-gate/g246h` (00:19), over all 25,991 reports:
          - 86 splits gained, 0 lost.
          - 180 facts gone, all the consolidated column (two spellings plus `連結財務書表`).
          - Kubota unchanged; E03134 42 -> 77 placed facts; E04873 both years in all ten reports.
          - 30 year moves backed by neither date: E02682, E03530 and E05504, where the old reader
            read one of two adjacent tables. The new figures agree with the neighbouring reports'.
        - **2026-12-13 check-in (02:47):**
          - The price night was clean (100 of 100).
          - #246 merged (`c64ba59`) and rolled 02:53. Two SEC pass-4 runs failed at launch
            during the roll and were re-executed.
          - muffin-deployment#587 (EDINET -> 9) merged; deploy dispatched 02:57.
        - **2026-12-13 check-in (12:47, read 12:50–13:05):**
          - **SEC'S DAILY INDEX HAS STALLED SINCE 12-07: SEC STOPPED PUBLISHING `form.<date>.idx`.**
            - `every_business_day_has_an_index` (ERROR) failed at 11:01 with 12-07 to 12-11
              missing, and `muffin-dagster-check-regressed` has fired since 11:30.
            - Every index run since 12-08 "succeeded" in ~10 s with "SEC has not published", so
              Form 4 trades and the SEC filer triggers have stalled since 12-04.
            - SEC's Q4 listing ends `form.*` at 12-04. 12-10 and 12-11 have only `company.*.idx`
              and a new `index.*.json`, and 12-07 to 12-09 have no daily file at all.
            - The quarterly `full-index/form.idx` holds every day.
            - The obvious fix (recognise the new files) would mark 12-07 to 12-09 as holidays.
            - **The user chose the quarterly full index.** muffin-ingest#251 rolled at 13:39.
              - Read-only against real SEC: 12-07 to 12-11 published with one request (9 s, 552 MB
                peak), 3,309–4,083 filings a day.
              - The roll interrupted the CNINFO floor run `8c9e795b`, re-executed as `673c0619`.
              - Backfill `okgxxqin` (index plus Form 4s, 12-07 to 12-11) launched at 13:41.
                - The index run took 21 s: 5 days, 1 call.
                - Form 4 runs waited for `sql` behind the CNINFO floor run (by design), then ran
                  14:06–14:17. 12-07 had 452 named and answered, 1,147 trades inserted; 12-08 had
                  478 and 1,272. The counters sum.
              - `every_business_day_has_an_index` **SUCCEEDED** at 14:17:41, run for 12-12 by hand.
              - **`sec_filers_due` never read 12-07 to 12-11.** Its cursor was the newest day
                read, 12-12, collected first at 11:00, so the backfilled days landed behind it.
                The cursor was reset by hand to 2026-12-04 at 14:31 (`setSensorCursor`).
                muffin-ingest#253 makes the cursor the event log's storage id, so a day
                collected late is read when it lands. A date cursor is drained, then replaced.
                Six mutations, all caught.
              - **Done.** The ticks of 14:40, 16:08 and 16:41 read 12-05 to 12-12 (weekends are
                materialised, so three calendar days a tick), and 58 filer runs had succeeded by
                18:47. #253 rolled at 18:54. `check-regressed` cleared at ~14:30.
              [Note](docs/deferred/2026-12-13-sec-stopped-publishing-daily-form-indexes.md).
          - **CNINFO floor at 24:**
            - Of the 43 runs created at 07:35: 6 SUCCESS, 1 FAILURE, 36 queued.
            - The failure, `f03914d8` (09:12–09:42), was the run monitor's 1,800 s limit, hit in
              stage 2. Stage 2 commits per report, so its reads are kept. Its message is not in
              `user_message`; read the run's start and end times.
            - Over the 7 finished runs: `report_answered` 437, `report_unasked` 1,737.
            - CNINFO filings: 1,805 at 24, 56,939 behind.
          - **EDINET at 9** (before #592): `edinet_reports_due` since 05:00 is 10 SUCCESS and
            5 queued; filings 1,496 at 9, 24,496 behind.
          - **SEC history:**
            - Pass 4 `nqgvzoyu` (COMPLETED_FAILED): 77 SUCCESS. Its five failures were all
              re-executed. The last child, `c3cd2be2` (re-executing `7b76b36e`, killed by the 08:06
              roll), is still queued.
            - Pass 5 `uhtdqtyv`: 78 queued at −2.
          - **SEC wave:** `sec_filers_due` since 10:00 is 44 SUCCESS and 19 queued. The one the
            12:44 roll killed was re-executed as `4433eb74`.
          - **ESEF `hhtdpnvy`:** COMPLETED_SUCCESS. Its four failures were all re-executed; 0
            filings behind 8 before #592.
          - **Alerts since 08:00:**
            - `muffin-dagster-run-failed`, from the rolls and the floor run's limit. The last failure
              was 12:44, so it clears ~18:45.
            - `muffin-dagster-check-regressed` since 11:30 (the SEC index, above).
          - **Market-verify:** no run yet today (GitHub ran 12-12's at 18:42, success). Disk:
            `/mnt/data` 52% (137 GB free).
        - **2026-12-18 check-in (read 21:10–22:00; nothing was read 12-14 to 12-18):**
          - **market-verify passed every day, 12-14 to 12-18.** Two alerts were firing:
            *A Dagster run failed* and *A Dagster check regressed*
            (`every_edinet_report_was_read`).
          - **Failed runs:**
            - six CNINFO floor runs (12-15 ×4, 12-16 ×2) were ended at their 1,800 s limit. After
              version 25, stage 2 re-reads ~500 reports per run with no budget of its own.
              muffin-ingest#259 makes every segment lane's stage 2 stop before its run's limit;
            - `security_classification` timed out once (12-17), and passed 12-16 and 12-18.
              **Fixed 12-18** (muffin-deployment#600, deployed 23:20): the function read every
              annual segment row to choose among 213 axes. 62-78 s -> 3.8 s, same rows.
              [Note](docs/deferred/2026-12-18-the-segment-classification-reached-its-statement-timeout.md);
            - `nasdaq_earnings_window` timed out on all 29 days on 12-18, after five clean days.
              Transient; the next window re-reads them. **Wrong (2026-12-22): it has failed every
              day since. Nasdaq's Akamai front refuses non-browser TLS fingerprints from any
              address.** Decided 12-22 (the user): Alpha Vantage's daily calendar for dates and
              consensus, a visit after each report for the surprise (Yahoo's `earningsHistory`),
              Yahoo's frozen 1993-2025 history loaded once, the earnings list merged per quarter,
              Nasdaq's lane retired. Spec: `docs/specs/2026-12-22-us-earnings-after-nasdaq.md`.
              **Built 12-22:** muffin-deployment#613 (per-quarter view, deployed), muffin-ingest#273
              (the three lanes; Nasdaq's defs removed), muffin-ui#153 (labels). **Next: roll, live
              tiny runs, both schedules RUNNING, then the history load.**
              [Note](docs/deferred/2026-12-22-nasdaq-refuses-non-browser-clients.md)
            - [x] 2026-12-22: load Yahoo's frozen earnings history once, by backfill at priority −1
              (done 2026-12-27: 172,508 quarters of 2,711 companies)
              ([note](docs/deferred/2026-12-22-the-yahoo-earnings-history-load.md)).
            - [ ] Deferred (decision 5): the per-quarter earnings list mixes share bases across
              providers ([note](docs/deferred/2026-12-22-earnings-quarters-sit-on-different-share-bases.md)).
          - **Backfills:** `krimwdjf` (CNINFO prefetch) lost 3 of 88 runs and `uhtdqtyv` (SEC
            pass 5) 7 of 78, to six OOM kills in the code location, 12-14 19:49–20:13. To
            re-execute after the roll:
            [note](docs/deferred/2026-12-18-the-cninfo-prefetch-was-oom-killed.md).
            **Done 12-19:** the three CNINFO runs re-executed beside the MOPS drain, 67 reports
            fetched, no OOM kill.
          - **Re-reads:**
            - CNINFO: 39,744 at version 25, 19,000 behind;
            - EDINET: 27,015 at 11, 1,702 behind, with `edinet_reports_due` taking them again
              from 21:19;
            - ESEF: 2,549 at 11, 1,374 behind.
          - **The two EDINET splits:**
            - S100XTWY (E02978): ¥8,904 m by business and by region, against the expected
              ¥8,905 m. Right.
            - S100OCPU (E04329): its four business segments (物流, 海運, 不動産, その他) sum to
              ¥39,000 m against the expected ¥39,614 m. The segment line now replaces アグリ事業's
              ¥230 m. **Explained (12-18): no defect.** S100OCPU is the FY2021-03 report, and
              its four segments sum to ¥39,001 m, exactly its filed total. ¥39,614 m is
              FY2022-03's (S100R06J), so the expected figure named the wrong year.
          - **Taiwan:**
            - muffin-ingest#258 merged (a5afc8c);
            - its vocabulary, muffin-deployment#599, merged and deploying;
            - muffin-ui#152 open.
        - **2026-12-14 check-in (read 10:20–10:50):**
          - **The price night was clean.** `nightly_prices` 100/100 SUCCESS; `raw_price_chart`
            answered 2,448, empty 17, dead 1, not askable 34 (sums to the 2,500 requested), no
            throttle. `daily_fx` and `daily_indices` SUCCESS at 00:00.
          - **The SEC catch-up is done.** `sec_filers` 169 SUCCESS from 14:40 to 20:02 on 12-13.
            The one run the 18:54 roll killed (`b8a01372`) was re-executed as `17fd8da0`, SUCCESS
            at 19:08.
          - **The re-reads at EDINET 11, ESEF 11 and CNINFO 25 had barely started.**
            - EDINET: 0 filings at 10 or 11 (23,977 at 7, 501 at 8, 1,496 at 9). S100OCPU and
              S100XTWY are still at 7, so their served splits are the old reading.
            - ESEF: all 3,705 at 8.
            - CNINFO: 8,549 at 25, 30,095 behind.
            - **Cause: CNINFO's floor runs held `sql`.** Version 25 made ~30,000 CNINFO reports
              due, so each floor run takes 20-27 min (0 before the bump). A run holds every pool
              it names for its whole duration, so 26 CNINFO runs held `sql` for 555 min overnight.
              Everything at −1 queued behind them in creation order: 12-13's DART, NSE and ESEF
              floors, the EDINET wave created 12-13 08:18, and `sec_segments`. 12-14's floors then
              joined the queue. One CNINFO run (`09b9e5f5`) hit its 30-min limit at 09:48.
            - **Done 10:45:** the 54 queued CNINFO floor runs moved to −2, behind SEC pass 5
              (`uhtdqtyv`, still 78 queued at −2). A stage-1-only backfill of
              `raw_cninfo_filings` over the grid (`krimwdjf`, pool `cninfo` only, −1) now fetches
              the version-25 reports without holding `sql`, so the floor runs left read from raw.
              The same split as the DART drain.
          - **Alerts:** `muffin-cron-headroom`, as expected until ~16:20. `muffin-dagster-run-failed`
            fired for the two failures: the roll-killed SEC run (re-executed) and the CNINFO
            runtime kill. Market-verify has not run today; 12-13 18:53 passed.
        - **2026-12-13 evening:**
          - **Market-verify failed at 18:10 on one check.** `news links published in the last 3
            days` answered `57014` as anon: the joined view costs 21,701 buffers (2.5 s cold) and
            the node was loaded by nine gate containers. muffin-deployment#595 counts
            `news_article` on its own index instead (1,397 buffers, 4 ms warm). A dispatched run
            at 18:53 passed.
          - **`muffin-cron-headroom` fired from 15:05, and that load was mine.** Nine gate
            containers on four cores made `muffin-universe` hit its 300 s bound at 15:05 and the
            segment spine take 482 s against ~130 s. Every job has been back to normal since 17:05.
            The alert reads the slowest run in 24 hours, so it clears ~16:20 on 12-14. The gate
            skill now says no more than six containers (muffin-ingest#255).
        - **2026-12-13 check-in (07:52):**
          - **EDINET at 9:**
            - The version-8 wave (`eb42185f` and four more) ran 03:33–05:26.
            - `edinet_reports_due` planned a new wave at 05:47: 5 runs done (200 filings each,
              ~1.5 min) and 5 queued.
            - 1,000 of 25,974 EDINET filings are read at 9.
          - **ESEF at 8:** 16 runs left and 291 of 3,705 filings behind.
          - **CNINFO at 23:**
            - All 54,842 filings are behind, as a bump makes them.
            - The 07:35 floor created 43 runs, the whole grid and not a thirtieth:
              `floor_chunks` requests every chunk holding a filer on its floor day, and each run
              reads every due report of its 50 filers. So the re-read is bounded by each run's
              budget (900 s and 300 MB of fetches, the rest left unasked), not by the floor's
              spread.
          - **First floor run at 24 (`9a904b9d`, 08:15–08:42, 1,614 s of its 1,800 s limit):**
            - Stage 1, 15 min: 25 filers, all lists fresh. Of 530 due reports, 183 read from disk,
              64 fetched (237 MB, stopped by the time budget) and 283 left unasked; the counters sum.
            - Stage 2, 11 min: 247 read, 0 failed; 1,689 placed rows, 224 unplaced; 118 changed, 0
              retracted.
            - Pruned reports come back at ~64 a run, so the re-fetch takes ~5–6 days of floors.
            - **Risk:** a chunk holding more reports on disk than this one's 183 (average ~390) puts
              stage 2 past the limit, and the run monitor ends it. Stage 2 commits one
              transaction per report, so a stopped run keeps what it read and the next floor
              continues; the cost is a `muffin-dagster-run-failed` alert. Check today's runs for
              "Exceeded maximum runtime".
            - The 43 runs take ~19 h in series, about to 03:30 tomorrow, behind scheduled work.
          - **Queue order:** all at −1, oldest first. SEC pass 5's 78 runs (created 06:02) were
            ahead of the CNINFO floor (07:35) and the EDINET wave. They were moved to −2
            (`add_run_tags`), so daily work goes first.
          - **Alerts:** only `muffin-dagster-run-failed` since 03:00, from the four rolls. The last
            failure was 06:36, so it clears ~12:40.
          - **Market-verify:** last run 12-12 18:42, success. Disk: `/mnt/data` 51% (139 GB
            free).
          - **pg_cron headroom** (`cron_job_headroom()`, slowest run per day; the alert fires at
            two-thirds of the bound):
            - `muffin-universe` went 54 s (12-05) → 102 (12-11) → 180 (12-12) → 175 (12-13) of
              300, so 25 s under the 200 s alert.
            - `muffin-coverage` 181/300 on 12-12, 120 today; `muffin-segment-spine` 226/600 on
              12-12.
            - The 12-12/13 peaks coincide with the re-reads and the gate containers loading the
              node. Re-measure on a quiet day before raising a bound.
            - If `muffin-universe` passes 200 with nothing else running, time its parts with the
              `do`-block method recorded on 11-08.
        - The re-read runs as `edinet_reports_due` history waves at **priority −1**, not 0 as
          written here before. Five wave runs from the version-8 bump (22:47) queue behind SEC
          pass 4; they read with the new reader and are due again at 9.
        - E31977's halves are not joined (a layout to look at).
        - Follow-ups found by the gates (E31977's layout, one stored line per (metric,
          period), CNINFO's 分地区 rows, EDINET's `EMEA`/`アセアン`, Aena):
          [note](docs/deferred/2026-12-07-the-note-readers-keep-every-table.md) § Third pass.
  - [ ] 2026-12-13: **A segment's second revenue line is kept as its own metric** (the user's
        decision: "Separate metric"). Toyota's 計 and Mondi's and Aena's gross segment revenue are
        stored as `revenue_including_intersegment` at partition 0, beside the served split.
        - muffin-deployment#591 (the metric row, an FK target) deployed 11:37–11:50.
        - muffin-ui#151 (the label "Revenue incl. intersegment sales") merged at 12:20.
        - **muffin-ingest#250 (the reader)** rolled at 12:44. One SEC filer run was killed and
          re-executed as `4433eb74`.
          - Gate `gsr2` over every held report: EDINET 14,232 of 25,991 gain the metric with no
            served fact changed; ESEF 226 of 3,697.
          - The first run (`gsr`) found two defects, both fixed before merging:
            - Seven & i's location table leaked its 計 onto the business axis.
            - Aker Solutions' note numbers misread every figure under 1,000 (operating income served
              at 931 bn NOK for 931 m).
        - muffin-deployment#592 (EDINET → 10, ESEF → 9) deployed 13:05–13:20.
        - **Two cells voted an ESEF table into the wrong number convention,** and every figure
          read 1,000× small. muffin-ingest#252, rolled 14:19, fixes both:
          - Aker FY2022's `Notes` column `10, 11`: a notes column now casts no vote.
          - Universal Music Group's split English date `31, 2025`: an English date tail is now a
            date.
          - Gate over 3,697 ESEF reports: 3 change (Aker FY2022, UMG FY2024 and FY2025), all
            corrections, with no placed fact lost.
          - The roll interrupted CNINFO floor run `f1ca6e33`, re-executed as `bb5d6854`.
          - muffin-deployment#593 (ESEF → 10) is deploying from 14:20.
        - Left:
          - EDINET splits served from a mostly-zero line (S100OCPU, S100XTWY; 70 groups at ≥1.5×).
            **Cause found 2026-12-13 ~14:45:** both disaggregate revenue by product within each
            segment, and a product row in one segment alone equals a filer extension whose name
            holds `Revenue` (E04329's `RevenueFromOtherBusinessOperatingRevenue`, E02978's
            `OtherBitocoinRevenueRevOA`). The row reconciles, and as the first line to reconcile
            it was served above 外部顧客への売上高.
            - **muffin-ingest#254.** Among lines that reconcile: a stated figure before a derived
              one (as before), then a tag naming the metric, then, in Japan and China only, the
              labelled line. It also reads CNINFO's `抵消合计` (600395 FY2014) as a net total.
            - **The gates corrected the rule three times.** Each correction has a test.
              - Label first undid the Mondi rule in 45 ESEF reports.
              - Label before tag served E02643's trading volume (¥923 bn) over `RevenueIFRS`
                (¥739 bn).
              - The label in Europe served gross lines before eliminations (AFRY,
                8156002878BDF0EE4348). Europe's label rule also reads totals.
            - **Final gates over every held report:**
              - EDINET: 22 reports change (21 mostly-zero groups, 12 component lines replaced,
                3 gained), and 16 more gain only a second line; ≥1.5× groups 70 → 52.
              - ESEF: 1 report (529900NN7SOJ5QG82X67: regions matched to current assets →
                revenue).
              - CNINFO: 1 report (600395).
            - **muffin-deployment#594:** EDINET places `EMEA|APAC|アセアン|ASEAN` (query A's 18
              filings), EDINET → 11, ESEF → 11, CNINFO → 25.
            - **Shipped:**
              - #254 rolled 18:54–18:55 together with #253. One SEC filer run was killed and
                re-executed as `17fd8da0`.
              - #594 deployed 19:37: `segment_parser` reads edinet 11, esef 11, cninfo 25, the
                place row is in, and the Dagster services kept the roll's start times.
              - A first deploy at 19:22 shipped main without #594, because I had not merged it;
                reading `segment_parser` after the deploy is what showed it.
            - Left: the re-reads drain through the EDINET and ESEF waves and the CNINFO floor; read
              S100OCPU's and S100XTWY's served splits once their filers are read at 11.
            - **Follow-up:** E38477's gained regions join business and region labels
              (`デジタルコンサルティング事業APAC`). The figures are right; the names are mixed.
          - render a company with the new metric once its re-read lands (Toyota, Seven & i).
          [Note](docs/deferred/2026-12-07-the-note-readers-keep-every-table.md) § Third pass,
          Aena.
  - [x] 2026-12-13: **CNINFO totals read as members, and a three-year table read as regions**
        **Done 2026-12-13:** muffin-ingest#247/#248 with CNINFO 22/23; `抵消合计` followed in #254 (CNINFO 25).
        (muffin-ingest branch `cninfo-totals-and-three-year-tables`, from the 分地区 signature):
        `合计：` with a colon (伟思医疗's split was twice its revenue), `营业收入` alone (北京华联),
        `合并`/`合计数`/`合并数`/`合计额`, 中国建筑's `近三年营业收入及占比情况` read as regions,
        a lone `注` fused into a name, and a short `注：…` note joined onto the last name (cause 9
        of the China note). Gate `/tmp/claude-gate/cn2` (03:27–04:15) over each filer's newest held
        report (1,751) plus the 91 held targets:
        - **Newest set:** 1,744 unchanged and 7 changed, with no value changed.
          - 6 totals withdrawn from one-member splits.
          - 伟思医疗's single industry gained.
          - 600229 FY2018's double-counted split (`小计` beside its parts) withdrawn, its rows at
            partition 0.
        - **Targets:**
          - 中国建筑 serves 境内/境外 alone.
          - Note suffixes are gone, and 5 splits were gained.
          - One value changed: 600223 FY2005's two eliminations, one per half of a combined table,
            are summed into one partition-0 member.
        - **Shipped:** muffin-ingest#247 merged and rolled at 05:55; three ESEF runs that failed at
          launch were re-executed. muffin-deployment#588 (CNINFO → 22) deployed 05:57–06:10.
          `segment_parser` reads cninfo 22, and the Dagster services kept the roll's start times.
        - **Positive eliminations, shipped the same morning.**
          - muffin-ingest#248 rolled 06:36; the one run it failed was re-executed.
          - muffin-deployment#589 (CNINFO → 23) deployed by 06:51, before any floor run read at
            22. `segment_parser` reads cninfo 23, and Dagster kept the roll's start times.
          - Gate against #247: no split lost, 17 gained (11 newest, 6 targets). In four reports
            only the elimination's sign changes.
        - **Net subtotals (branch `cninfo-net-subtotal`, gating as `cn6` from 07:33).**
          - `抵销后小计` and `抵消后合计` are net totals. Read as a group's own row, `抵销后` had been
            served as a member in 14 older reports (600987 FY2009–14, 600395).
          - Recognising them dropped a gross `合计`, which let 600127 FY2006's partial `10%以上`
            product list become the target.
          - Fixed in the older forms: a list stating no total may claim more than a net total only
            as the gross figure it was netted from. 600330 FY2005's complete industry split equals
            its regions' gross.
          - **Shipped:** gate `cn6` against #248 left the newest set unchanged (1,751 of 1,751);
            the targets gained 5 splits and withdrew 4 wrong ones. muffin-ingest#249 rolled 08:06
            (one ESEF run re-executed). muffin-deployment#590 (CNINFO → 24) deployed by 08:19,
            while the floor's 43 runs were still queued (the first started at 08:19, and its
            stage 2 reads at 24).
        - **Left, for the next CNINFO batch (a bump is a full ~37 CPU-hour re-read, so batch):**
          - `抵消合计` without `后` (600395 FY2014);
          - 义翘神州's group with no `分` label, which occurs in no filer's newest report.
        [Note](docs/deferred/2026-12-07-the-note-readers-keep-every-table.md) § Third pass.
  - [ ] 2026-12-06: **SEC's segment history read again** (raw now, history paced). **Decided
        the same evening:** DART's and NSE's histories are fetched again too (both parsers to
        21), and SEC's instance lane takes CNINFO's 5xx rule (skip a document's 5xx, stop after
        three in a row, unreachable after three days). #237 rolled 19:59, #581 deployed, #240
        (history waves at −1) rolled 20:46; raw re-read backfill `qvxhjpev` launched.
        **Check-in 2026-12-07:**
        - Both raw re-reads are done (SEC 10,397 filings, DART 11,430), and the price night took
          its usual time.
        - #241 went past 20 server errors with no refusal.
        - 98,477 SEC filings remain; history pass 1 is `oqsiebnu`.
        - `muffin-coverage` takes 105 s of its 300 s bound, rising.
        - The table is 3.58 M rows, 1.6 GB.
        - At 12:07, pass 1's 78 runs were queued at −1 behind the SEC wave and the DART, NSE and
          ESEF floor runs created before them (DART's 34 alone are ~2.7 h). Expected start
          ~16:00 UTC, ~4.5 h of runs.
        **Check-in 2026-12-12:** pass 1 (`oqsiebnu`, 12-07 16:20–19:25) read 11,257 instances
        and left 87,190 unasked; nothing launched pass 2 for 4.5 days. Pass 2 `tplreptm` was
        launched 11:11 and ran 78 of 78 by 16:00. About seven passes remain; each check-in
        launches the next. Pass 3 `rutrpamj` (16:41–22:02) read 8,823 instances, with 68,965
        left; pass 4 `nqgvzoyu` launched 22:03.
        **2026-12-13 02:55:** pass 4 is 47 of 78 runs done, with 30 queued and 1 running. The
        night held it, and the four failed runs (two rolls) were re-executed. Pass 5 is launched
        when it ends. The ESEF re-read `hhtdpnvy` (173 runs) has not started: it queues behind
        pass 4 on `sql`, at −1, created later.
        **06:02:**
        - Pass 4: 76 of 78 runs done. Its last two (re-executions) queue behind ESEF's remaining
          138 runs.
        - Pass 5 `uhtdqtyv` launched at −1 behind them, then moved to −2 at 07:55 so that the
          CNINFO floor and the EDINET waves (−1) run first.
        **2026-12-19:** pass 5 done (6,163 answered, 37,014 left; its seven OOM-killed runs
        re-executed and SUCCESS). Pass 6 `xbpjquiv` launched 11:18 at −2, 78/78 SUCCESS by 16:30
        (6,256 answered, 21,915 still unasked). Pass 7 `wazqnfkw` (16:37–21:44): 4,268 answered,
        17,411 left; its one roll-killed run re-executed (`8a287718`). Pass 8 `pynxbdfz`
        (21:44–12-20 03:12): 78 of 78 SUCCESS, 3,525 answered, 13,891 left.
        **2026-12-20:** **pass 9 `bcpuhhqa`** (06:31–~18:00): 78 of 78 SUCCESS; 13,895 named =
        2,856 answered + 11,034 unasked + 3 server errors + 1 transport + 1 absent; stage 2 read
        2,856, placed 59,726, stamped 2,923. **Pass 10 `vjxdnicf`** launched 18:12 at −2.
        **2026-12-21:** pass 10 (18:12–~21:00) 77 of 78 SUCCESS: 10,296 named = 2,132 answered +
        8,164 unasked; stage 2 placed 31,915, stamped 2,133, retracted 30. One run (`874837d1`)
        was OOM-killed writing its 400 MB of instances (1.63 GB RSS) while Taiwan's pass-2 stage 1
        ran beside it in the same 2.5 GB container; re-executed as `1d22aada`, its memory sampled.
        Pass 11 (8,932 filings still at v20) waits for the reader-gap roll, so no filing is read
        by the old reader between the gate and the roll.
        [Note](docs/deferred/2026-12-06-every-sec-filing-is-read-again.md).
  - [x] The tagged-against-stored guard (option B)
        ([note](docs/deferred/2026-11-29-edinet-tags-its-business-segments.md)).
        **2026-12-06, built and live:** muffin-ingest#234 (rolled 10:42) and #235 (partition 1
        only, rolled 10:53). `tagged_business_splits_agree` covers a seventh of the filers a day in
        `edinet_read_check`, fails above 10% disputed, and names each report. Baseline over every
        newest report: 82 of 1,660 disputed (4.9%). Live: 247 compared, 12 disputed, 34 s, passed.
  - [ ] 2026-12-06: **the reports the guard disputes**: 44 serve nothing for the tagged year, 26
        serve only the prior year (Daiwa House FY2026: its table is `no_anchor`), 12 serve another
        split. Classify, fix the reader, gate, bump EDINET's parser version.
        [Note](docs/deferred/2026-12-06-reports-the-tagged-split-check-disputes.md).
    - [ ] 2026-12-19: re-measured over every filer's newest report: **27 of 1,993 disputed
          (1.35%)**, from 82 of 1,660. 11 skip the current year's business table after the prior
          year's footnotes (eight by a sentence piece read as a heading, three by an impairment
          item between a year pair): muffin-ingest branch `edinet-footnote-pieces`, gate `edfp`
          running. The other 16 to classify. [Note](docs/deferred/2026-12-06-reports-the-tagged-split-check-disputes.md).
    - [ ] 2026-12-19: **muffin-ingest#264** (footnote pieces, introducing sentences, year
          pairs, the その他 column beside the segments, a deep header's unit) and **#265** (a split
          table's halves told apart by their groups; a 小計 under a section label is that
          section's line). Three gates over 28,712 reports, each against the one before: gained
          10 / 6 / 4, lost 0 each; every fact that left is still read (849 checked one by one in
          `edhp`); duplicate-key reports 11 → 6. Both rolled 18:14 (two killed runs re-executed,
          `8a287718`, `66be85f4`). **muffin-deployment#605** deployed 18:45: 「セグメント計」 a
          total, EDINET → 12, Dagster not restarted; 28,616 reports queued for the re-read, which
          drains through the EDINET waves. **Next:** once it lands, re-measure the disputes over
          every filer's newest report (from 27 of 1,993). The 11 reports with duplicate keys are
          classified in the note; E32486 (rows packed into one cell) is open. Skill: #266.
          [Note](docs/deferred/2026-12-06-reports-the-tagged-split-check-disputes.md).
    - [x] 2026-12-19: **muffin-ingest#267**: the product-breakdown shape (E04329, E01652,
          E31216, E00434). A labelled line decides which way a table is read, and a table cut above
          its figures is stacked. The per-rule gates (`edlo`, `edst`) lost no split
          and moved 276 product figures in six filers off the business axis. Those rows stay
          stored and shown as printed (`segment_note_table`, the 12-07 decision), verified on
          production. Keeping them as product-axis figures was tried and reverted: 10,762 figures
          in 1,435 reports, many of them not products (国内/海外売上高), and duplicate-key reports
          6 → 15. **Shipped 2026-12-20:** merged (ba0cf23) and rolled 06:29 with nothing in
          flight, so no run was killed; muffin-deployment#606 (EDINET → 13) deployed 06:32–06:47; migration applied, Dagster not restarted. The
          12-19 v12 re-read had read 12,236 of 28,717 reports; v13 re-queues all of them, so the
          whole re-read uses this reader. **Next:** once it lands, re-measure the disputes.
          **12-20 18:15:** 11,736 of 28,717 at v13 (41%); 15,980 still at v11 and 1,001 at v12.
          [Note](docs/deferred/2026-12-06-reports-the-tagged-split-check-disputes.md).
- [x] 3. B, one split on every listing (deployment #551, ingest #208): N-PORT issuer fill; CNINFO
      HK list and the `FILERS` fix; sibling extension plus a copy of the filer's history; SEC
      fan-out through `security_filer`.
  - [x] 2026-11-27 09:09-09:25 (rolled late: the check-in waited on the EDINET work): 68 H-share
        lines mapped; 525 issuers filled (`guifrrkl`); 132 sibling links, 9 refused, 69,712
        filings and 45,895 segment rows copied; 005935.KS, 6031.HK and PETR4.SA render their
        splits. Detail in the spec's step 3.
  - [ ] Petrobras (PBR and its local lines): the served split mixes country members with
        segments and over-covers revenue (pre-existing SEC parse). Look at the 20-F's axes.
        Measured 2026-11-28 (10 members, 89.6 bn against 89.2 bn):
        [the Petrobras note](docs/deferred/2026-11-28-petrobras-serves-countries-among-its-segments.md).
- [x] 4. Grow `/mnt/data` to 185 GB (deployment #552, 2026-11-27 01:19: 182 GB filesystem, 82 GB
      free); `cninfo_retention` STOPPED in code (ingest #209, rolled 09:09) and its stored state
      reset (`schedule-reset`, 09:10); the cap check is a gauge.
- [ ] 5. C, EDINET:
  - [x] 5a. deployment #554, deployed 2026-11-27 10:44: `segment_note_rule` (22 rules),
        `edinet_document`, `file_edinet_filings()`, control rows (parser 1, three axes, 24 region
        members), `/edinet/` and `/edinet-dl/`. Both locations answer through the cache, the key
        is redacted in the log, anon latency is under budget.
  - [x] 5b. muffin-ui #145 (merged 10:53): printed names (`cninfo:`, `edinet:`, `esef:`) pass
        through `memberLabel`; 142 of 25,521 CNINFO members had rendered split ("1.5 MW",
        "3 C数码").
  - [x] 5c. ingest #210: provider, `segment_note`, `facets/edinet`, `defs/edinet` (everything
        STOPPED but `new_edinet_filers`). Read-only against production: 2,349 equities mapped,
        8 left to the SEC, 2026-06-25/26 catalogued 604 annual reports, Nintendo/Makita/Yellow Hat
        read into 114 placed rows that reconcile. Merge, then roll outside the 11:00-12:30 SEC wave.
  - [ ] 5d ([the Japan note](docs/deferred/2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md)).
        Live: registry run, a tiny subset of days and filers, then the schedules and the due
        sensor declared RUNNING, the ten-year day backfill (oldest first: the window moves) and
        the filer backfill, `edinet` enabled; parity against Sony, MUFG and Honda's 20-F splits
        and a kind audit.
    - [x] 2026-11-27 14:16-14:25: #210 rolled; registry 2,349 mapped / 8 the SEC's; days
          06-24..26 filed 527 reports; Advantest, Nintendo, Tokio Marine read, 53 rows placed.
    - [x] Fix before the drain: `連結合計` as a total and a match bounded by the table's rounding
          (ingest #211, rolled 14:38; deployment #555, deployed 14:45, parser version 2). Re-read
          `ovsmyfpc`: no request (3 held), 3 read at v2, 64 rows, 16 changed, the `連結合計` row
          retracted, Tokio Marine's profit split left unplaced. Its four business lines now sit
          on the revenue split's axis with depreciation only (two member sets on one axis).
    - [x] **Decided (the user, 2026-11-27): load the full ten years now.** Days oldest-first
          (the API's window drops a day each day), then every archive on the `edinet` pool alone,
          then the request-free read on `sql`, all at priority -1; then turn on `edinet_daily`,
          `edinet_code_list` and `edinet_reports_due` and enable `edinet`. Day backfill `okspcmdd`
          launched 14:54 (3,651 days, ~122 runs).
    - [x] Days `okspcmdd`: 122 of 122 SUCCESS (14:54-19:50, ~86 s each). **21,348 annual reports
          filed for 2,339 securities**, 2016-11-28..2026-11-26 (~2,000-2,300 a year), 21,345 unread;
          82,494 documents catalogued; raw 95 MB.
    - [x] Archives: every mapped filer added to the grid by hand at 15:20 (2,349 keys; the
          sensor's 14:17 tick ran before the registry). **`ntiipgwg` launched 20:00**:
          `raw_edinet_filings` alone over the grid, priority -1, ~235 runs; expected ~28 GB and
          ~33 h. Then `edinet_segment` over the grid (no request); read the counters and disk.
          **2026-11-28 22:04:** 172 SUCCESS, 62 queued, 6 roll-killed and re-executed; raw 13 GB,
          disk 65% (63 GB free). **Complete 2026-11-29 ~04:50:** 2,349 of 2,349 partitions; the
          `edinet_segment` read is backfill `rqnemqlt` (04:55, priority −1). Steps after it: [the Japan note](docs/deferred/2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md).
    - [x] 2026-11-28: the segment-spine refresh took 190 s of its 300 s bound (alert at 200 s), and
          timed out once on 11-23. **Decided 2026-11-29 (the user): raise it to 600 s now**
          (muffin-deployment#568, **deployed 2026-11-29 02:45 UTC**: `cron.job` runs it under
          `600s`, and `cron_job_headroom()` reports bound 600); redesign only if the 7-day peak
          keeps climbing after Japan:
          [the spine note](docs/deferred/2026-11-28-the-segment-spine-refresh-nears-its-bound.md).
    - [x] ([Japan note](docs/deferred/2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md), steps 6-8.)
          Schedules and the due sensor RUNNING in code (ingest PR), `edinet` enabled with its
          coverage rows (deployment PR), parity against Sony/MUFG/Honda's 20-F splits, kind audit.
      - [x] 2026-11-29: parity recorded; version 3 live 10:29 and read (`bemqbadx`); its signature
            queries found business lines on the geography axis (Nissan, Dainichiseika, Nagase),
            fixed as version 4 (muffin-ingest#223, muffin-deployment#574, gated: 29 reports change,
            none loses a reconciled split). #222 and #223 rolled 15:59, #573 and #574 deployed
            16:09: `edinet` enabled, its schedules and due sensor RUNNING.
      - [x] 2026-11-29: version 5 (muffin-ingest#225, muffin-deployment#575): a table that places
            no revenue against a consolidated figure anchors on the segment total its filing tags,
            and a line over 60 characters is no heading. Gate: 1,060 splits gained, none lost;
            against the filing's own segment tags, none from agreeing to disagreeing, 921 improved,
            one real error (J-Oil Mills FY2026). Rolled 17:36 (with #224), deployed 17:46;
            `hevktsnm` (version 4) cancelled as superseded.
      - [x] 2026-12-04: the version-5 read `dnrfpybs` (235 runs): 18,132 reports, 18,033 read, 99
            not held, 467,968 lines placed, 13,383 rows changed, 519 retracted. Signatures over the
            served splits: 0 over their target; 69 business+product pairs (filings restating their
            segments as products) and 11 business+geography pairs (regional segments), all honest;
            3 geography splits naming places the vocabulary lacks (MODEC's ガイアナ/セネガル/
            ブラジル, Fujitsu's EMEIA). Spine refresh peaks at 130 s of 600. **Yield after Japan:
            2,185 of 5,935 large equities ($36.35 T); Japan 80 of 478.**
      - [x] 2026-12-04: rendered against live data. Kubota: segments 機械 87.1%, 水・環境 12.4%,
            その他 0.5%, each with a margin, streaming into revenue of ¥3.02 T. Nissan: geography
            only (North America 55.6% …); **no business split is stored for FY2026**, so the note
            reader misses its 自動車 / 販売金融 table. Listed for the tagged-against-stored guard
            ([tags note](docs/deferred/2026-11-29-edinet-tags-its-business-segments.md)).
      - [x] 2026-12-04: **a new filer's history waits for an operator.** The 11-30 registry mapped
            **Verified 2026-12-13:** the check runs daily at 16:10 (`edinet_read_check`); it fails as a WARN while a bump drains, and never-read stayed 0.
            297 filers (almost all promotions); their 2,060 reports were filed and the due sensor
            skips any history over 1,000 reports. The check runs only when `edinet_segment`
            materialises and is still a WARN. Recovered by hand (`jiknfeii`, 23 chunks). **Decided
            (the user, 2026-12-04): the sensor drains a history in bounded waves, and the check runs
            daily as an ERROR.** Built in muffin-ingest#226, rolled 23:04 UTC; still to see: the
            first wave at -1, the 16:10 check, and Monday 12-07's new filers draining. Note: [note](docs/deferred/2026-12-04-a-new-filer-s-history-waits-for-an-operator.md).
            **Check-in 2026-12-05 09:20 UTC:** all 23,937 EDINET annual reports are read at version 6
            (0 never read, 0 behind). `jiknfeii` (15 more runs, 23:36-05:34) and `cptkfitl` (265,
            05:34-07:58) drained overnight at -1. The new sensor's first wave (23:29) was 3 recent
            chunks at 0, started within 6 minutes, and 5 history chunks at -1, which queued behind
            those backfills (same priority, created earlier) and ran 07:58-08:00. The sensor waited
            on them all night, as designed, then reported "no report is due" at 08:xx. Still to
            see: the 16:10 check and Monday 12-07's filers.
    - [x] **Decided (the user, 2026-11-27): each company serves only its NEWEST regulator.** A
          company that left a regulator kept serving that regulator's last split as another axis
          (Advantest's 2014 SEC split beside its 2026 EDINET one). `security_segment_current`
          serves only the source whose newest period is the company's newest; the rest stays
          stored. Schema change with its guard, then re-measure anon latency.
      - [x] 2026-11-27: muffin-deployment#556. A window over the pivoted rows, filtered last;
            `source_code` appended; detail and the reconcile guard read it. A shared view joined
            into `newest` was rejected on production's plan (row estimate 1, a nested loop over
            the whole of `security_segment_latest`, out of /dev/shm). Rolled back on production:
            49,894 -> 49,872 rows, the 22 removed exactly 338.HK, 600688.SS and 6857.T; AAPL 6.5
            vs 6.4 ms; a whole read 46 s. Six mutations caught.
      - [x] Deployed with #556 and #557 (the guard reads each security's regulator alone).
- [x] 2026-12-04: **a PDF CNINFO no longer serves stops its run.** Two 2002-03 PDFs answer the
      origin's own 504 on every visit, and a 5xx stops the run, so 59 old reports behind them are
      never read and `every_cninfo_report_was_read` is red. **Decided (the user, 2026-12-04): skip
      a document's 5xx and continue, stop after 3 in a row, mark a document dead after 5xx on 3
      separate days.** Built in muffin-ingest#227, rolled 23:04 UTC. Live: the chunks behind the
      two PDFs read 27 + 30 reports, leaving only the two PDFs (day 1 of 3, marked by ~12-14).
      **Check-in 2026-12-05:** the 07:35 floor (56 runs, 1,400 filers): `report_server_error` 2 (the
      two PDFs, day 2), `report_unasked` 0; `cninfo_segment` `not_held` 2. The check (07:36, WARN)
      reads `never_read` 2, `behind_the_parser` 0. DART: 1,110 annual reports never read (1,162 on
      12-04); the floor reads ~370-390 a day and leaves 60-320 `archive_unasked`, so the check's
      7-day mark (~12-08) may still find some.
      **Check-in 2026-12-06:** the 07:35 floor (50 runs, 1,227 filers) asked `12389161.PDF` (2003)
      a third day: `report_server_error` 1, stage 2 `unreachable` 1, stamped 08:01. The check
      (08:10, WARN) reads `never_read` 1, `behind_the_parser` 0: only `544636.PDF` (2002), on day 2
      of 3, whose chunk was not due today. Expect it marked at its chunk's next visit and the check
      green. DART: 802 annual reports never read, all written 12-01, so the 7-day mark falls on
      12-08; the floor stamps 350-400 a day (12-02..12-05), so they should drain before it.
      **Done, read 2026-12-12:** `544636.PDF` was stamped `unreachable` on 12-07 at 08:03, and
      `every_cninfo_report_was_read` has passed since (12-12 07:36). DART's never-read count is 0;
      its check is a WARN on 764 reports behind parser 21, falling ~500 a day (17,325 on 12-06).
      Note:
      [note](docs/deferred/2026-12-04-a-pdf-cninfo-no-longer-serves-stops-its-run.md).
- [ ] 6. E: the China note stage for banks and state firms; re-fetch for the 88.
  - [x] 2026-11-27: built and gated over the 88 large companies' FY2025 reports. 25 place a revenue
        split, all exact (14 from the note: ICBC, Bank of China, CMB, CITIC, Minsheng, Everbright,
        China Life, Ping An, PetroChina, SF Holding…; 11 because the size gate refused them), and 3
        place operating income only. PDF gate 12 → 48 MB (largest 36.1 MB, 5.1 s at 768 MB). 16 of
        16 reader mutations caught. muffin-ingest#212, muffin-deployment#558 (vocabulary, the
        `member` rule kind, the axis, a one-shot re-queue of 806 reports / 414 securities, 11 of
        11 mutations caught on the node). Record: spec "Step 6 as built".
  - [x] Gate over held reports on the final code (every fourth report, 1,626): 1,234 same, 387
        empty, **5 gained, 0 changed, 0 lost**; each gain adds up exactly (PetroChina 2008 among
        them).
  - [x] 2026-11-27: #212 rolled 21:17 (one EDINET archive run killed, re-executed as `8469b1b2`);
        #558 deployed 21:38 (one-shot: 806 re-queued; 14 rules; axis present; Dagster untouched).
  - [x] Live subset (`btxxsvzr`, 4 runs, all SUCCESS): ICBC 3 of 3 reports read from the note,
        Bank of China 3 of 5, CMB 1 of 3, SF Holding 2 (1 report over 48 MB). Served on A and H
        listings alike; rendered against production: ICBC, Bank of China and CMB show their
        segments (CMB with the "filing totals these lines to" caption).
  - [x] Drain `fnwempps` (whole grid, priority -1, 21:39 to ~23:00): 88 of 88 runs SUCCESS;
        672 filings, 610 read (**47 from the note**), 304 still no table, 12 too large (over
        48 MB), 5.37 GB fetched; 2 refused by CNINFO, so 21 reports stay due for the next visit.
        Large equities with no FY2023+ split: **2,884 / $49.4 T before the drain -> 2,846 /
        $46.0 T** (baseline 2026-11-26: 2,979 / $53.9 T). Heartbeats 22:07-01:07 all SUCCESS.
        EDINET archives `ntiipgwg`: 36 runs done, 198 queued (~9 min a run, ~30 h left); the
        re-executed `8469b1b2` waits at the back of that queue.
  - [x] Found rendering SF Holding: a company was served every axis's newest period, so SF's 2016
        main-table splits led its page above the 2025 note split. Measured on the spine: an axis
        over a year older than the company's newest split for 288 (srt), 209 (cninfo), 138
        (us-gaap) and 90 (ifrs-full) securities. **Decided 2026-11-27 (the user): newest year
        only** — within its regulator, a company is served only axes at its newest annual period.
        muffin-deployment#559: rolled back on production 49,969 -> 46,223 rows (3,746 over 877
        securities removed, nothing added, nobody left empty); per-security reads no slower;
        three mutations caught. The guard's "served" follows.
      - [x] Deployed 2026-11-27 22:18. SF Holding now serves its 2025 segments alone;
            `check_anon_read_latency.py` all ok (business lines 356 ms); the reconcile guard passes
            (766 served splits, 2 over target, 0.26% against 2.5%).
  - [ ] 2026-11-27: what the reader cannot read yet (geographic bank segments, revenue only as
        components, traditional characters, no digits, ABC and BoCom uninvestigated, 18 main
        tables that do not reconcile):
        `docs/deferred/2026-11-27-what-china-s-segment-note-reader-cannot-read-yet.md`.
  - [x] Found 2026-11-27: a footnote line (`注：…`) is joined as a suffix onto the last row's
        **Done 2026-12-13:** shipped in muffin-ingest#247 (a note under the table ends it).
        name (`cninfo:其他地区注：2025`, `cninfo:商品及其他注：2、2015年度…`). 6 served rows over
        6 securities; about 117 reports hold prose-shaped members, mostly 2006-2016. A suffix
        rule in `cn_pdf` that refuses a line starting `注`, gated over the held reports. Cause 9 of
        [the China note](docs/deferred/2026-11-27-what-china-s-segment-note-reader-cannot-read-yet.md).
        **2026-12-13:** built on branch `cninfo-totals-and-three-year-tables`: a note under the
        table ends it in every form (a lone `注`/`注1` marker does not). Gating with the branch's
        other rules; see the 2026-12-13 CNINFO item above.
- [ ] 7. D: ESEF via filings.xbrl.org; enable with coverage rows.
  - [x] 2026-11-28: validated against the API (nine filers; spec "Step 7, D: … validation").
  - [x] 2026-11-28: reader, provider, lane and tests (muffin-ingest#213), control rows and the
        `/xbrl-org/` location (muffin-deployment#560). Gate over nine reports: eight place a split,
        each adding up to its tagged revenue; Airbus has no table. Read-only drive on the node
        (L'Oréal, Inditex, Schneider): 17 annual reports of 22 listed, 69 MB, no 429 at 8 s, all
        17 read, 1,022 rows placed, 0 failed. Misses recorded in
        `docs/deferred/2026-11-28-what-europe-s-segment-note-reader-cannot-read-yet.md`.
  - [x] 2026-11-28: merged both, rolled (one EDINET run killed and re-executed), deployed. Live
        tiny subset: registry 903 securities / 858 LEIs; three filers read (Inditex 6/6 reports,
        50 rows; Schneider 6/6, 12; L'Oréal 5 filings on 4 listings). OR.PA's stock page rendered
        from the rebuilt app against live data: products 6 lines, segments 4 with margins,
        geography 5 zones, all in the filing's own words.
  - [x] 2026-11-28: reader version 2 (muffin-ingest#214, muffin-deployment#561). The drain's
        first stage-2 reads placed a split for 44 of 207 FY2022+ reports in a 59-filer sample, so
        the v1 stage-2 backfill `uyqdjoku` was cancelled. Gate over all 2,593 held reports: 492 ->
        806 of 2,146 FY2022+ reports place a split, 942 gained, broken-looking splits 16.2% ->
        10.9%, 6 lost (none a right split). Roll #214 after the SEC wave, then deploy #561, then
        the stage-2 backfill.
  - [x] Stage-1 drain `qnwqorcl` over all 858 filers (priority -1): at 10:40 UTC 575 listed,
        2,456 reports, 2 over 64 MB, 0 refused, 9.1 GB of JSON held as 579 MB. Then a stage-2
        backfill of `esef_segment`, reading `no_note` / `no_anchor` by country.
  - [x] 2026-11-28, the user: **a positioned-line reader now, before enabling `esef`**, for the 221
        blocks printed as absolutely positioned spans with no `<table>` (Novo Nordisk; most of DK
        and NO). Gated over every held report. Bare-text and `div` blocks stay unread. v2's stage-2
        re-read `fytdgnrh` (858 filers) runs meanwhile.
  - [x] 2026-11-28: v2's stage-2 re-read `fytdgnrh` done: 172 runs, 3,362 reports (3,358 read, 4
        too large, 0 failed), 785 of 858 filers held, 1,073 reports placing a split.
  - [x] 2026-11-28: positioned reader built (muffin-ingest#215, muffin-deployment#563, version 3).
        Gate over 3,681 held reports: FY2022+ placing 1,111 -> 1,249, 288 splits gained, none lost
        or changed; DK 16 -> 53, SE 168 -> 196, NO 52 -> 71. Rolled, deployed, re-read by
        `npifgfzj` (172 runs, 0 failed): 1,320 reports wrote rows, 531 securities hold a split.
  - [x] 2026-11-28: version 4 (muffin-ingest#217, muffin-deployment#565). The served rows showed
        GN Store Nord's divisions on the geography axis too (9 splits, 5 securities): a region
        name set in its own taller row beside unlabelled figures. A label-only line now pairs with
        the nearer adjacent unlabelled figure row. Gate: placing unchanged at 1,249, 3 gained, 1
        lost (an Italian 2023 geography read right by accident), 5 changed. Rolled 19:10 UTC,
        deployed 19:21, re-read `dezgigyx` (172 runs, 0 failed). GN as served: Europe, North
        America, Rest of World, summing to its segments' 16,782 m DKK.
  - [x] 2026-11-28: version 5 (muffin-ingest#218, muffin-deployment#566). Lagercrantz's served
        geography held its divisions; 66 of 1,231 FY2022+ geography splits held not one place. A
        geography table with no place in any reading is now refused; glued footnote markers
        tolerated; a place row for UK, Ireland, Southern Europe, Amerika. Gate: 41 removed, 24
        replaced by real geography, 19 gained, 41 regional segments moved to geography, placing
        1,249 -> 1,242. Rolled 21:17 UTC, deployed 21:29, re-read `ugbscsac` (172 runs, 0
        failed, 356 rows changed, 495 retracted). Production after it: identical-axis pairs 8 -> 5
        (OVHcloud's product lines are its segments; Halma 2022), and of 1,068 FY2022+ geography
        splits none is a list of divisions. 529 securities hold an ESEF split, 518 for FY2023+.
  - [x] 2026-11-28: `esef` enabled (muffin-deployment#564, deployed 23:01 UTC, 10 coverage
        countries) and its registry and floor schedules declared RUNNING (muffin-ingest#216, rolled
        23:06; one EDINET run killed and re-executed). The floor's first tick, 09:15 UTC on 11-29,
        dry-ran at 24 runs; every list was fetched on 11-28, so it should ask the index nothing.
  - [x] Check the first floor tick (11-29 09:15) asked nothing new, and render a Danish and a
        Swedish stock page against live data (Novo Nordisk, Lagercrantz):
        [the lane note](docs/deferred/2026-11-28-europe-s-lane-after-it-was-enabled.md).
        **Closed 2026-12-06:** the floor fetched only the registry's 5 new filers (11-30) and
        nothing since; both pages render. Lagercrantz's FY2026 note is a class-positioned `div`
        layout the reader cannot place, recorded in the reader note.
  - [x] 2026-11-29: **yield after Europe.** Large equities (over $2 bn) with no FY2023+ revenue
        split: 2,846 ($46.0 T, after China) -> **2,501 ($37.37 T)** of 5,815. The ten ESEF countries:
        226 of 609 ($3.68 T); Japan 462 of 473 ($5.74 T) until its read.
  - [ ] Reader misses left after version 5 (two displaced country tables, a thin place vocabulary,
        Keller, KONE, footnote digits, bare-text tables):
        [the reader note](docs/deferred/2026-11-28-what-europe-s-segment-note-reader-cannot-read-yet.md).
  - [x] Parity against SEC 20-F filers (Shell, Novo, Sanofi, TotalEnergies), read in a gate (the
        registry skips them by decision 2); per-language skip audit over the first drain.
- [ ] 8. F: probe Taiwan MOPS's segment note; result back to the user.
  - [x] 2026-11-28: probed. The XBRL report carries no segment note; the PDF report does, and
        Formosa Plastics, Hon Hai and Delta print IFRS 8 tables summing to revenue (TSMC: one
        segment, its IFRS 15 note splits revenue three ways). 94 KB/s from the node. 151 of 158
        large Taiwanese equities ($1.86 T) have no split.
        `docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md`.
  - [x] 2026-11-28, the user: **build F after ESEF** (step 8b), once `esef` is enabled and its
        drain audited, reusing the China PDF reader. Same shape as step 6.
  - [ ] 8b ([the Taiwan note](docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md),
        after Japan and banks' total income). Plan and build Taiwan: Traditional-Chinese `cn_pdf`
        vocabulary, MOPS registry and
        lane, XBRL revenue anchor, gate over held reports, tiny subset live.
    - [x] 2026-12-13: planned, [spec](docs/specs/2026-12-13-taiwan-segments.md). Measured from the
          node: one list request per company returns every report since FY2013; ~1.3 MB/s; MOPS
          refuses at ~15 requests/min (`查詢過量`), 7 s pacing held. The user decided: FY2013 on,
          all 524 equities with a `.TW`/`.TWO` symbol, financial holdings deferred
          ([note](docs/deferred/2026-12-13-taiwan-s-financial-holdings-list-no-reports-of-their-own.md)),
          verification by the note's own total and stored revenue (no XBRL anchor).
    - [ ] Build, by the spec's rollout ([the Taiwan note](docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md)):
          1. [x] muffin-deployment: control rows, `mops` vocabulary, `/mops/` cache location
             (#598, deployed 2026-12-13);
          2. [x] muffin-ingest#258: provider, facets, its own reader (`facets/mops_note.py`, China
             untouched), `cn_child` reader, defs, tests. **2026-12-14:** gated over 30 held
             FY2025 reports, 9 -> 28 placing a split, none lost; 27/27 mutations caught. Its
             vocabulary migration (#599) deployed 2026-12-18 21:40, and #258 with #259 rolled at
             21:58;
          3. [x] 2026-12-18: tiny subset live (2317, 2308, 1301; backfill `cqllnhxf`, 3 runs
             SUCCESS, counters summing), registry 529 filers. FY2025 splits served for all three.
             **The older reports mostly read no table:** scanned pages, fonts with no Unicode map
             (Hon Hai FY2013-2020), or no unit in the first 40 pages (Delta). Measured on a random
             sample before the drain: [spec](docs/specs/2026-12-13-taiwan-segments.md) § step 3,
             [note](docs/deferred/2026-12-18-older-taiwanese-reports-read-no-table.md);
          4. [ ] drain, enable `mops`, floor on; yield against 156 / $2.03 T. **2026-12-19, the
             user: FY2013 onward as decided, disk grown first.** Two samples of 30 random companies
             found most reports before FY2020 scanned (FY2016 15 of 26, FY2019 15 of 27, FY2020 2
             of 28); FY2013+ ~24.7 GB for 529, ~10 GB of it scans kept for a future OCR reader
             ([note](docs/deferred/2026-12-18-older-taiwanese-reports-read-no-table.md)). Shipped:
             muffin-ingest#260 (the unit fallback, 51 -> 58 of 122 gated, rolled 10:41),
             muffin-deployment#601 (volume 300 -> 340 GB, `mops` version 2). **Stage-1 drain
             backfill `mncylnbt`** launched 10:47 over all 529 filers (`mops` pool, priority -1,
             1,500 s run budget); ~35 h of provider time. First run `f339dcbe` SUCCESS: 10 lists,
             129 reports named, 68 fetched (269 MB), 61 left when its time ran out, no refusal,
             so a second pass is needed. **Pass 1 ended 12-20 02:00** (53 runs SUCCESS; its three
             roll-killed runs re-executed): 5,344 reports named, 2,364 fetched (8.4 GB), 2,797 left
             unasked when runs ran out of time, 127 transport failures, 17 refused; 56 lists
             unasked and 8 refused. **Pass 2 `xowvjafh`** launched 12-20 06:30 the same way (all
             529, `mops` pool, −1, 1,500 s budget). Then a stage-2 backfill (`mops_segment`,
             `sql`), the reader gate over every held text report, enable `mops`, floor on.
             **12-20 18:15:** 42 of 54 runs SUCCESS (~16 min each; 10 queued, 1 running, and the
             noon roll's killed run re-executed as `6ce8b8e8`): 4,828 reports named = 1,883
             fetched (8.1 GB) + 1,838 already held + 1,065 unasked + 29 transport + 13 refused.
             **2026-12-19, first gate over held reports** (41 filers, 247 reports): 21 reports filed
             segment PROFIT under the revenue key (two metrics over one years line), and every
             FY2022 miss split `111年`/`度`. Fixed in muffin-ingest#263 (rolled 16:03; 15 gained, 20
             corrected, none lost), `mops` version 3 in muffin-deployment#604 (deployed 16:20; the 39 read
             reports are due a re-read). Re-gate over every
             held report after the drain
             ([note](docs/deferred/2026-12-18-older-taiwanese-reports-read-no-table.md));
          5. [x] muffin-ui#152: `memberLabel` passes `mops:` through. Deployed 12-18 22:14; Hon
             Hai rendered against live data (products and regions sum to NT$8.10T).
- [x] 9. Docs, skills, memory (with Phase 6's step 10):
      [the closing note](docs/deferred/2026-11-28-phase-6c-closes-with-docs-skills-and-memory.md).
      **2026-12-13:** the READMEs (muffin-ingest#256: six regulators; muffin-deployment#596: the
      control tables, and the market schema's writers), the gate skill (muffin-ingest#255), the
      spec's summary since 11-29 and a recorded yield query.
  - [x] 2026-12-13: **segment control rows are writable by `ingest_rw`, and CNINFO's, DART's, NSE's
        and ESEF's queue checks never alert** (all WARN). List the lanes' write targets, revoke
        the rest as migration 207 does, and raise never-read to ERROR after measuring each queue.
        [Note](docs/deferred/2026-12-13-segment-control-rows-and-checks-are-not-guarded.md).
    - [x] 2026-12-19, the user: **deny by default.** muffin-deployment#602 (deployed 12:11):
          `market.worker_writes()` names the 46 tables the lanes write; every other write and the
          default privilege are revoked. Verified on production: 46 listed, 46 writable,
          `segment_parser` refused, the default privilege read-only, Dagster not restarted.
          muffin-ingest#261 (rolled 12:05): the four read checks report never-read as an ERROR
          and run daily in `segment_read_checks` (16:20 UTC); each read `never_read` 0 that day.
          Skills: muffin-ingest#262, muffin-deployment#603.
    - [x] 2026-12-20: closed. No `permission denied` in 493 runs after the deploy, and the first
          scheduled `segment_read_checks` raised no ERROR. [Note](docs/deferred/2026-12-13-segment-control-rows-and-checks-are-not-guarded.md).

### Phases 7-8 — derived and serving, then retirement — PLANNED 2026-12-27

Chosen by the user on 2026-12-27 as what comes after the business lines, and planned as one: four small jobs are
left on the edge function. [Spec](docs/specs/2026-12-27-finishing-the-ingestion-move.md), eight steps.
- [x] The user's four decisions, 2026-12-27: the refresh button goes; the business-lines table is updated for changed
      companies and checked whole nightly; Wikidata moves to Dagster and is asked again each quarter; old data is
      dropped 30 days after a list of what no new lane reproduces.
- [x] Step 1 — Wikidata's industry labels on Dagster (muffin-ingest#317, 2026-12-27: thirteen groups, one a week;
      the first round ended 14:23)
- [x] Step 2 — the business-lines table by changed company, and the screener table, on Dagster
      (muffin-deployment#651, muffin-ingest#318; first scheduled run 13:16 on 2026-12-27, 26 s)
- [x] Step 3 — the refresh button leaves the stock page (muffin-ui#160)
- [x] Step 4 — alerts and panels on Dagster's freshness (muffin-deployment#652, deployed 2026-12-27 13:29; the last
      timer of the old system fired at 13:25)
- [ ] Step 5 — the edge function, its scheduler and `openbb-api` are retired: muffin-deployment#657, a draft.
      **Merge from 2027-01-03**, once a week has passed with no `refresh_run` row after 2026-12-27 13:25 and no
      request to `openbb-api`. [Note](docs/deferred/2026-12-27-the-edge-function-leaves-after-a-quiet-week.md)
- [x] Step 6 — `market.listing` as the derived view (muffin-deployment#654, muffin-ingest#319). No company loses its
      symbol, so there was no list to decide on; the old table stays as `listing_legacy` until step 7
- [ ] Step 7 — **decided 2026-12-31: keep only the unique rows**; the drops on or after 2027-01-26. The list of what no
      new lane reproduces: Written and counted
      2026-12-29; the SEC lines once more when that day's re-read has ended
      ([note](docs/deferred/2026-12-29-what-only-the-old-system-holds.md))
  - The list also has the SEC figures the edge function wrote straight into the metrics in October 2026, which no
    statement backs: about 39,000 (2,434 in a sixteenth of the companies on 2026-12-27). Balances at dates that are no
    period end, a company's years before its first report, and companies listed this year with no annual report yet.
- [x] Merged by muffin-deployment#664: two companies are held twice after a change of ISIN and share one price symbol: Storage King (`SKG.AX`) and
      Public Property Invest (`PUBLI.OL`). OpenFIGI no longer knows the old ISINs, so the share-class rule cannot
      pair them. Merge both with `market.merge_security` in the next migration
- [ ] Step 8 — docs and skills describe one system. The guide does; the skills are mirrored when step 5 merges
      ([note](docs/deferred/2026-12-27-the-edge-function-leaves-after-a-quiet-week.md))
- [x] Lines filed in parts, put together, and names only some companies use (muffin-ingest#329 and #330, 2026-12-27);
      one more read of every filer follows the roll
- [x] A revenue for 1,478 companies and a total debt for about 2,700 more, from lines Yahoo states and nothing read
      (muffin-deployment#665 and #666, 2026-12-27)
- [x] What share of companies holds each yearly line, sampled daily, with a panel and an alert (muffin-deployment#667)
- [ ] The accounts of 6,139 companies in Japan, Korea and India from the reports on our disk: **approved 2026-12-31**, a
      spec first
      ([note](docs/deferred/2026-12-27-asia-s-accounts-are-in-the-reports-we-hold.md))
- [x] check 2026-12-28 — **the SEC re-read** ended 12-27 21:22, 78 of 78. 7,700 yearly figures became Yahoo's and 214 of
      110 companies stopped being them; the ratios of NVIDIA, TSMC, Alibaba, McDonald's, Apple and SAP read soundly over
      ten to twenty years.
- [x] **A company's own years say which of its names is the line** (muffin-ingest#331, 2026-12-29): those 214, and 1,600
      figures in all become Yahoo's over 3,808 filers, 3 stop being them.
- [x] **Total non-current assets were shown as "long-lived assets"** for 870 companies, Disney and Intel among them; the
      weekly SEC number lookup timed out since the listings became a view; the daily data check failed two days on a
      right figure (muffin-deployment#669, 2026-12-29).
- [x] **A new company is priced the next night** (muffin-ingest#332): 725 waited for the rotation on 12-29.
- [x] **Ninety Taiwanese reports without their unit**: five were stored a thousand times too small (Micro-Star 2013 and
      2014, Parade 2014, 2015 and 2017) and 85 not at all (Delta, Uni-President). muffin-ingest#333, muffin-deployment#670;
      all 90 read again 2026-12-29, and the five are right ([note](docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md))
- [x] **Europe's visits failed on 28 and 29 December** (77 of 87 requests): one unanswered request no longer ends a run
      (muffin-ingest#334, live 22:39), the cache waits longer, and an alarm watches every source (muffin-deployment#671).
- [x] CLAUDE.md is split (the user, 2026-12-31): 705 KB → 30 KB, with the lessons unchanged in fourteen files under
      [docs/lessons/](docs/lessons/), every line accounted for
- [ ] Two lines of the skill `dagster-ingestion-best-practices` still send the reader to CLAUDE.md for lessons: fix them in
      `muffin-ingest` with its next pull request, and mirror here
- [x] check 2026-12-30 — the third SEC read (`the-name-its-own-years-confirm`; **all confirmed 2026-12-30**; done 20:27 on 12-29, figures all worked out,
      market-verify green 22:49), the first prices of 737 companies ([note](docs/specs/2026-12-27-finishing-the-ingestion-move.md))
      (Garmin, Chubb, Bunge), `security_cik`, Korea's registry, the SEC segment pass that a roll had cancelled on 12-27
      (`every_sec_filing_was_read`), and market-verify green


## Other P2
- [ ] Add new tab to donate to Ukraine with links to different funds
- [ ] Create agent similiar to criteria analysis, but for hypothesis analysis. The idea is that we firstly define multiple hypothesis and then define which data is needed to compute it's probability -> collect the data and define how probable it is.
- [ ] Features: Allow user to provide Google credentials and create for them Google sheets with stocks, calculations, retirement plan and/or other financial goals. Later add agents for tracking of expenses, projecting budgets, calculating mortgage, ISA, SIPP, etc. Check MCP servers for this. Potentially grant agent access to mcp to so stock related calculations in there (row per agent or row per stock with current price, project price, indicators, signals, column per agent, etc) and/or generate docs with detailed analysis
- [ ] Sectors: AI infrastructure (data centres), cyber security


## Clean-up of muffin-agent
- [x] Move OpenSandbox backend to separeate package: `langchain_opensandbox`. Share it with langchain community. — shipped 2026-08-08 as [gururafiki/langchain-opensandbox](https://github.com/gururafiki/langchain-opensandbox) (MIT, 8th submodule); muffin-agent consumes it via [PR #157](https://github.com/gururafiki/muffin-agent/pull/157). Remaining: publish `0.1.0` to PyPI, flip muffin's commit pin to a version bound, and submit the `integration_external_docs.yaml` listing to LangChain.
- [ ] Move `multi_agent` conversaion to separate package `langchain_llm_debate` (think on naming)
- [ ] Move skill suggestion middleware to separate package
- [x] Double check purpose of `SubagentRefinementMiddleware` — **removed 2026-08-09** ([muffin-agent#161](https://github.com/gururafiki/muffin-agent/pull/161)). It was never wired: `with_subagent_refinement()` appeared in exactly one file across its whole git history (the builder test). Built 2026-05-03 as Wave 4 of `improvements-v2.md`; the follow-up that would have wired it never happened, and the codebase then moved from deepagents `task` subagents (the only pattern it hooks) to compiled-agent-as-node. Its function is covered by `DataCollectionGuardMiddleware` (gaps/fabrication, all 21 collectors) + `ToolKnowledgeMiddleware` (provider-unavailable/upstream-error).
- [ ] Move middlewares from @muffin-agent/src/muffin_agent/utils/ to match the structure of other middlewares.
- [ ] Consolidate todos across 3 places:
  - [ ] Go over @muffin-agent/roadmap.md and check what still makes sense and what is outdated based on our latest development
  - [ ] Go over @muffin-ui/ROADMAP.md and check what still makes sense and what is outdated based on our latest development
  - [ ] Go over @todos.md and check what overlaps with roadmaps above. Split items across roadmaps for individual packages or one Roadmap in unmbrella package if features are cross-package.
- [ ] Clean up READMEs with all up-to-date features
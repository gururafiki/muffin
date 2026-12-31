# The app

Read this before working on: `muffin-ui`: a page, chart, label or read.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **A binary conditional over a three-value type is a bug that type-checks.** Three call sites read
  `market === 'developed' ? 'Developed market' : 'Emerging market'`, so adding `frontier` would
  have labelled Vietnam and Nigeria "Emerging market". Use a lookup, not a ternary.
- **A registry populated by a hook does not survive a DEEP LINK.** Moving countries server-side
  made `/country/poland` render "Unknown country" on a cold load: `getCountry` reads a registry
  only a screen already running `useCountries` has filled. Any page resolving a route param must
  mount the query — and must distinguish PENDING from MISSING, or it calls a real thing
  nonexistent while still loading.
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
- **A TERM STRUCTURE IS ONE FACT, NOT ELEVEN ROWS.** `us-yield-curve` returns a point per maturity,
  so the first country panel rendered the US with **18 rows, 11 of them the curve**, against 2-3 for
  every other country. Anything rendering `macro_current` must collapse per SERIES, not per
  observation. Guarded offline in `macro-format.ts` + `scripts/macro-panel-check.ts` — the panel
  component itself imports react-native, which `tsx` cannot transform, so testable logic has to
  live outside it (the same split `money.ts` uses).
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

- **`innerText` UNDER-REPORTS A REACT-NATIVE-WEB PAGE, AND I NEARLY REPORTED A UI DEFECT THAT DID
  NOT EXIST.** The Business lines section was absent from `document.body.innerText` for Chevron,
  Apple AND Amazon, which reads as the whole feature being broken. It was rendered and visible the
  whole time — `textContent` contained it and the heading measured 89x16 with `display: block`,
  `visibility: visible`. Probe a rendered RNW page with `textContent` plus a
  `getBoundingClientRect`, and treat an `innerText` miss as a question rather than an answer.

## The nightly lanes: where the sweep resumes, who goes first (2026-09-25)

(The day's main subject is in [dagster.md](dagster.md#the-nightly-lanes-where-the-sweep-resumes-who-goes-first-2026-09-25).)

- **THE MARKETS SEARCH WAS CHECKED IN THE BROWSER, NOT INFERRED FROM THE TABLE.** "Hollywood Bowl"
  returns `BOWL.L` as "Listed, not tracked yet", and the view folds away the Frankfurt duplicate.
  The same visit found the app still calling `market-refresh` for three resources D2 retired, a
  403 on every non-admin load (`docs/deferred/2026-09-25-the-app-still-refreshes-retired-resources.md`).

## Stage 0's reader switch, and what a pending deploy changes (2026-10-16)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#stage-0s-reader-switch-and-what-a-pending-deploy-changes-2026-10-16).)

- **A UI that reads a new column cannot be render-checked before the column is live.** The render
  harness proxies to production, where PostgREST answers 400 for a column #428 has not deployed. So
  #137 is built and checked offline, and stays open until the deploy, then gets the render check.
- **muffin-ui's rendered check (`smoke-market.mjs`) is the offline half that CAN run, and its
  fixture had every currency USD.** So it could not tell which field the page reads, and its
  market-cap check passed on any "$X.XXT" on the page while the cap itself was unlabelled. It
  failed only where the new field was missing from the mock. AAPL's legacy `currency` is now GBP
  beside USD `quote_currency` and `market_cap_currency`. Reverting the page to the old field fails
  five named checks. Same rule as the SQL fixtures: make the candidate rules disagree.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

- **A LABEL READ FROM A VIEW WITH A FALLBACK IS THE FALLBACK'S GUESS WHEREVER THE OBSERVED VALUE IS
  MISSING.** muffin-ui#137 titled the price chart with `security_current.quote_currency`. That column
  prefers the price lane's recorded bar label, but falls back to the listing's and the security's
  legacy currency, the columns the edge filled with the REPORTING currency. Rendered against live
  data on 2026-10-17, VOD.L read `(EUR)` over pence, Lenovo `(USD)` over HK$, and TSM `(TWD)` over
  the ADR's dollars. Over 12,013 securities, 796 titles would have contradicted the bar's own label,
  and 223 would have shown a guess over an unlabelled bar. The unit checks passed: they test the
  formatting, not where the code comes from. #137 is held.

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **RENDER A DATA FEATURE AGAINST PRODUCTION BEFORE CALLING IT DONE, even with every check green.**
  The smoke's fixture held a consistent date and estimate, so it could not show the mismatch above.
  The live-data harness (serve `dist/`, proxy `/supabase` to the public host with a User-Agent,
  write `runtime-config.js` straight from the node) took five minutes.

## Banks' total income, and two queues that stopped by design (2026-12-04)

(The day's main subject is in [dagster.md](dagster.md#banks-total-income-and-two-queues-that-stopped-by-design-2026-12-04).)

- **THE LIVE RENDER FOUND TWO DEFECTS THE FEATURE DID NOT CAUSE.** SMFG's page drew an empty "Where
  the money goes" card (a bank has no gross profit, so the flow had one node and no links), and its
  revenue row read −¥2.30 T (the edge's openbb `sec` statements, dropped at Phase 5 step 11).
  Neither showed in any check.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **`Number(null)` IS 0.** The app showed "Revenue ¥0" for about 1,500 companies whose revenue Yahoo sent empty
  (muffin-ui#164). Read a figure from the server view that has no row where there is none, and open the page of a company
  from every new group: this was found by looking at one small Japanese company.
- **DATA NOBODY CAN REACH IS NOT DELIVERED.** 172,508 earnings quarters were loaded for a list that showed eight. When a
  load ends, open the page and look for the oldest row.

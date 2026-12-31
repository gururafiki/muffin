# Companies, symbols, listings and funds

Read this before working on: tickers, ISINs, CIKs, the directory of exchanges, promotion, funds, sectors, which regulator a company has.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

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
- **Weights do NOT sum to 100** — EWT's own filing sums to 110.38. Anything drawing a donut must
  normalise. Every fund's stored total matches its filing exactly; the funds are simply like that.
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
- **A negative result is a result — cache it.** Ticker resolution asks OpenFIGI for the US line, so
  ~80% of a Japan or emerging-markets fund can never resolve. Without `security.figi_missing_at`
  those rows stayed in the backlog and would be re-sent four times a day forever, hammering a free
  API for a known answer AND starving the securities that could resolve. 30 days, not never — a
  security can gain a US listing.
- **Country display metadata is DERIVED, not authored.** Flag is a pure function of the ISO-2 code
  (a regional-indicator pair); region comes from the **World Bank** lens because MSCI's regions are
  *investment* regions and file Poland under `em-emea` (Middle East & Africa); tier comes from
  MSCI's tier lens. `drillable` means "has a price series", not a hand-maintained boolean.
- **OpenFIGI `/v3/filter` enumerates a whole exchange** (London 4,346, Tokyo 3,948, KOSPI 2,803
  common stocks), which is how the universe stops being "whatever the tracked funds hold". Its join
  key is **FIGI, not ISIN** — the endpoint returns no ISIN at all — so the composite FIGI is
  captured while resolving local symbols. `securityType2: 'Common Stock'` is mandatory: unfiltered,
  "Samsung Electronics" returns 8,725 hits that are nearly all options.
- **N-PORT's `assetCat` types a security, and reading it is reading the filing, not guessing.**
  `ingest.ts` typed from `units` alone (`NS` → equity, everything else → `other`) behind a comment
  claiming `assetCat` "would be a fiction". It is a REQUIRED field with a closed vocabulary
  (`EC EP DBT ABS-MBS ABS-O LON DE DFE STIV RA`), it was already stored on
  `fund_holding.asset_category_code`, and `market.security_type` already had bond/cash/derivative —
  both vocabularies existed and only the ingest ignored them. 15,205 securities shared one type, so
  a futures contract and a sovereign bond were indistinguishable. Fixed at ingest + migration 49;
  `other` went 15,205 → 0.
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
- **MEASURE AN IDENTIFIER BEFORE KEYING ON IT — the two obvious ones here are both something else.**
  In `exchange_listing`, `country_iso2` is the **VENUE's** country, not the company's (TOYOTA BOSHOKU
  is JP/JP, GR/DE, JT/JP, US/US), and `composite_figi` is per **country of listing**, not per company
  (`BBG000BBRS83` for the two Japanese venues, `BBG000BS1B63` for Frankfurt, `BBG000C0L6P1` for the
  US line). A "is this the local line" test written on `country_iso2` is **true for every row while
  reading as logic** — which is worse than no test. Dedupe listings by NAME and prefer the
  suffix-bearing local symbol over a bare US OTC one.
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
- **A WRONG NAME IS NOT A MISSING SECURITY, AND ONLY THE PROVIDER CAN TELL YOU WHICH.** Measured:
  `ATCOA.ST`, `6.HK`, `BRK/B`, `WALMEX*.MX` and `RR/.L` all return ZERO bars while `ATCO-A.ST`,
  `0006.HK`, `BRK-B`, `WALMEX.MX` and `RR.L` return 190 — an empty response and a wrong spelling
  are indistinguishable from the caller, so the negative cache hides an ordinary company for 30
  days. `security-symbol-repair` generates candidates and **verifies each against the provider
  before adopting it**, because pattern-matching alone rewrites WORKING symbols: the Nordic rule
  matches `SAND.ST` (Sandvik), `ALFA.ST` (Alfa Laval) and `TELIA.ST`, which are complete company
  names ending in a letter the rule reads as a share class. `SAND.ST` therefore does generate
  `SAN-D.ST`; the provider refuses it and nothing is written. Never pattern-match and rewrite.
- **alpha_vantage SERVES US LISTINGS, AND A SUFFIXED SYMBOL HANGS RATHER THAN ERRORING.**
  `historical_eps?symbol=ASML.AS` produced `error sending request` after the 20s timeout while
  `security-management` wrote 30 officers in the same minute — which is what ruled out the service
  and pointed at the symbol. On a 25-call-a-day budget a timeout is not slowness, it is the whole
  day's quota. The backlog therefore takes the **US ticker** (not `coalesce(provider_symbol,
  ticker)`) and requires **no exchange suffix** — a dot is how every venue is spelled here, a US
  listing never has one, and an ADR like TSM has a bare ticker BECAUSE it is a US listing, which is
  why the test is on the symbol rather than the company's country. **Fourth time provider-symbol
  versus US-ticker has decided a resource.**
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
- **`security_taxonomy` WAS MODELLED MANY-TO-MANY AND THE CAPACITY WAS ENTIRELY UNUSED.** Measured
  2026-08-28 before any of the above: 7,754 level-2 rows over 7,754 securities — a distribution of
  exactly `{1: 7754}` — every one from yfinance, while level 1 genuinely does carry multiplicity
  (499 securities with two rows, 22 in two different sectors, and GVMXX, State Street's cash-sweep
  fund, in **eleven** because every sector SPDR holds it). Also measured: **7 securities are served
  an industry whose parent sector differs from their `sector_id`** — UBER and PAYX are *industrials*
  with an *information-technology* industry, likewise LDOS, FIS, BALL, AMCR, EXO.AS — because
  `security_current.industry` picks with no parent constraint while `sector_constituents` requires
  `n.parent_id = tn.node_id`. The stock page and the sector page disagree about the same company.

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

## Observability (added 2026-08-27)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#observability-added-2026-08-27).)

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

## The universe lanes were built, deployed, and switched off (2026-09-20/21)

(The day's main subject is in [dagster.md](dagster.md#the-universe-lanes-were-built-deployed-and-switched-off-2026-09-2021).)

- **NOTHING COULD TELL A FINISHED VENUE FROM A STALLED ONE.** A venue that stops on page 40 or on a
  429 is an ordinary materialized partition, and its freshness policy is satisfied the moment it
  stops. Resuming is an operator backfill by design — `new_exchange_sweeps` only ADDS venues — so
  the missing half was the SELECTION: `venue_sweep_reached_its_last_page` fails when the newest
  page still carries a cursor and NAMES the venues, WARN and non-blocking because an unfinished
  venue is the expected state during a load.

## The universe loaded, and a key that had been in the environment all along (2026-09-21)

(The day's main subject is in [providers-and-cache.md](providers-and-cache.md#the-universe-loaded-and-a-key-that-had-been-in-the-environment-all-along-2026-09-21).)

- **A FINISHED WALK LOGGED THAT IT RESUMES.** `_sweep_venue` only advances `cursor` when the
  provider hands one back, so a walk reaching the last page leaves it holding the cursor the FINAL
  page was fetched with. The first live AU sweep logged `resumes at 'QW9Fc1Fr…'` beside a
  `venue_sweep_reached_its_last_page` that correctly PASSED — and a reader believes the sentence,
  not the check. The resume point now comes from the same field the check reads, so the two cannot
  disagree.

## The symbology lane, able to fire at last, and two outages in lanes already live (2026-09-22..25)

(The day's main subject is in [dagster.md](dagster.md#the-symbology-lane-able-to-fire-at-last-and-two-outages-in-lanes-already-live-2026-09-2225).)

- **A SKIPPED QUESTION RECORDED AS A NEGATIVE ANSWER.** `plan_symbols` emitted a `symbol` probe
  unconditionally, so a subject whose symbol rungs were SKIPPED because the evidence was already
  held — the common case — went into `identifier_probe` as `miss`, **for 3 of the first 3 subjects
  ever run**. A miss is the negative cache the re-ask acts on, so this is the `%_missing_at` defect
  in the new ledger. `asked_symbol` is read off the raw files, never assumed (#70).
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

## The nightly lanes: where the sweep resumes, who goes first (2026-09-25)

(The day's main subject is in [dagster.md](dagster.md#the-nightly-lanes-where-the-sweep-resumes-who-goes-first-2026-09-25).)

- **AN OBSERVATION MUST NAME THE PROVIDER THAT ANSWERED, AND THE KEY MADE THE WRONG LABEL
  DESTRUCTIVE.** `plan_symbols` labelled every symbol probe `openfigi`, whichever rung supplied
  the value. With `identifier_probe` keyed `(security_id, scheme, provider)`, the Yahoo rung's first
  run would have stored Yahoo's hits as OpenFIGI's and overwritten OpenFIGI's misses. Found by
  reading the code before running the rung, not after. Each rung that asked now earns its own row,
  and the flags are REQUIRED (a default is a claim about what was asked, made by whoever did not
  say).

## The venue directory, one question per partition (2026-10-04)


Decided and built 2026-10-04:
[docs/specs/2026-10-04-the-venue-directory-asks-by-query.md](../specs/2026-10-04-the-venue-directory-asks-by-query.md),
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
  [Deferred note](../deferred/2026-10-04-a-stale-arca-line-keeps-a-us-line-listed.md).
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
  ([note](../deferred/2026-10-04-taiwan-s-tpex-lines-are-filed-under-tt.md)).
- **COUNT WHERE A BROKEN VALUE CAME FROM BEFORE DESIGNING ITS REPAIR.** The planned 3b would have
  re-asked OpenFIGI about all 262, and OpenFIGI would have handed back the same 101 `.TW` symbols:
  mechanism with no yield. Splitting the dead set by origin and suffix found that first. The
  mechanism still shipped, as the prerequisite every repair needs.
- **3b'S FIRST LIVE RUN REPAIRED ONE SYMBOL, AND IT WAS THE SAME DEAD LINE RE-SPELT.** The
  ladder compares a dead symbol literally, and OpenFIGI's ticker is Bloomberg's spelling, so
  `BDMS-F.BK` (an edge spelling) became `BDMS/F.BK`. That is the same Thai foreign-board line, and
  Yahoo returns 404 for both. A stage-2 replay over the stored answers for the other 261 predicted no
  real repair. **A repair mechanism is proven by its yield, not by its tests.** The yield is in the
  answers: TPEx, Yahoo's own spellings (`ANDINA-B.SN`, `EU.V`, `DRUG.CN` answer), primary markets
  abroad (Garmin, Coca-Cola HBC). Replaying stage 2 is free, because raw keeps the answers; do it
  before predicting what a change will repair
  ([note](../deferred/2026-10-05-what-the-dead-symbol-repair-cannot-reach.md)).

## Tiingo retires, Arca stops vouching, and the statement key carries the provider (2026-10-25 evening)

(The day's main subject is in [database.md](database.md#tiingo-retires-arca-stops-vouching-and-the-statement-key-carries-the-provider-2026-10-25-evening).)

- **AN ALIAS SIGHTING AND A VENUE SIGHTING ARE DIFFERENT EVIDENCE, AND ONE TIMESTAMP COULD NOT HOLD
  BOTH.** D4 judged the capped US window on `last_seen_at`, which NYSE Arca's pages stamp too, so a
  line Arca keeps for a dead company was vouched for whenever Arca happened to be filed last.
  `venue_seen_at` records only the line's own venue. A mark now clears only on a venue sighting
  newer than the mark, so neither an alias page nor a replay of an older page can undo it. Proven on
  production's 51 marked lines with the real 10-04 walk facts, in the order that used to clear them.

## Promotion waves: the directory names lines, Yahoo decides which are companies (2026-10-26)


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

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **SEC'S OWN TICKER MAP CAN FILE TWO COMPANIES' TICKERS UNDER ONE CIK, AND THEN IT IS RIGHT.**
  `company_tickers.json` (11-16) lists SUPN and INDV under 1625297, titled "Supernus, Inc.", and no
  longer lists 1356576. Of 36 CIKs two securities share, 34 are one company under two lines
  (share classes, ADR and ordinary) and two are different names: Supernus/Indivior, which follows
  SEC, and SoftBank Corp./SoftBank Group, where SEC's map files the telco's OTC line under the
  group. Read SEC's map before calling a shared CIK a defect.

## A customer's revenue read as a total, and units drawn in pieces (2026-11-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-customers-revenue-read-as-a-total-and-units-drawn-in-pieces-2026-11-26).)

- **A CIK IS NOT AN SEC REPORTER.** Of the 300 largest equities holding a CIK and no split, 171 file
  no 10-K, 20-F or 40-F (SK hynix, CATL, Inditex, Air Liquide: ADR programmes and exempt
  issuers), yet `security_disclosure` labels them `held: sec`. Their segments can only come from
  the home regulator.

## Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)

(The day's main subject is in [business-lines.md](business-lines.md#koreas-banks-korean-share-classes-and-a-roll-that-failed-queued-runs-2026-12-23).)

- **KRX STOCK CODES CAN BE ALPHANUMERIC, AND PREFERRED LINES ARE NOT IN DART'S REGISTRY.** 83 of
  4,029 codes in `corpCode.xml` hold a letter (`0126Z0`). A Korean equity ISIN is KR7, the
  five-character issuer code KRX assigns, the issue type and a check digit, so digits 4-8 are
  shared by every share class (KR7009150004 and KR7009151002). That is a regulator's identifier,
  so it joins the sibling links with the LEI rule's guards: holes only, one filer per code, and
  refused where the LEI link and the KRX link disagree.

## A segment split reads the column that adds up (2026-12-24)

(The day's main subject is in [business-lines.md](business-lines.md#a-segment-split-reads-the-column-that-adds-up-2026-12-24).)

- **A DEAD REGISTRATION COUNTS AS A RIVAL UNTIL SOMETHING JUDGES ITS AGE.** PetroChina, Sinopec, China Life
  and Chalco left the SEC in 2022. "Two filers for one issuer is a question" refused the CNINFO link on
  their foreign lines, which served FY2022 (~$460 bn). A filer whose newest accounts are over two years
  older than another's no longer counts.

## Half a percent is a whole line, and a year end that was a signing date (2026-12-24 night)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#half-a-percent-is-a-whole-line-and-a-year-end-that-was-a-signing-date-2026-12-24-night).)

- **SEC WRITES A SHARE CLASS WITH A DASH, OUR TICKERS WITH A SLASH.** Ten share classes had no CIK and no
  SEC data (Petrobras preferred, HEICO A, both Brown-Forman lines). Berkshire's fix of 2026-09-06 had
  matched the corrected listing symbol, which these never got.

## Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)

(The day's main subject is in [dagster.md](dagster.md#tickers-slots-premiums-and-a-site-whose-terms-nobody-had-read-2026-12-25).)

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

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **A LOCAL TICKER STORED AS A US ONE TAKES A NAMESAKE'S SEC NUMBER.** 4,006 promoted companies had their local
  symbol under the kind that means "US ticker", and three took a stranger's SEC number by it. Nothing had been
  collected yet.

## Four readers in one evening, and what only an outside figure can show (2026-12-26, night)

(The day's main subject is in [reading-reports.md](reading-reports.md#four-readers-in-one-evening-and-what-only-an-outside-figure-can-show-2026-12-26-night).)

- **A DEAD REGISTRATION COUNTED AS A SOURCE FOR EVER.** 25 companies were under the SEC on annual reports years
  old. A regulator counts while the newest annual report is within three years.

## China held against its own key figures, and companies no registry reached (2026-12-27)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#china-held-against-its-own-key-figures-and-companies-no-registry-reached-2026-12-27).)

- **THE LIST OF COMPANIES A REGULATOR COVERS BUT HOLDS NO FILING FOR IS A TO-DO LIST. READ IT BY NAME.** It
  named 52 Chinese companies nobody had asked CNINFO about, Moore Threads and Huadian New Energy among them.
  Their listing row had no symbol in it, and the registry read the code from there alone. Two Indian ones
  were held under the ISIN they had before a share split; the first nine characters name the company and
  the kind of share, and do not change.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **A PLAN'S COST CAN BE WRONG IN THE GOOD DIRECTION TOO.** The listing swap was planned with "50 companies lose their
  symbol, for the user to decide". Compared by what a page shows, none does.
- **`security.is_tradeable` SAYS HOW A COMPANY WAS ADDED, NOT WHETHER IT TRADES.** Toyota has it off. Filtering on it
  counted half the companies, and made that revenue share read 70%.

## Read and not shown, and a symbol asked again under the same wrong name (2026-12-30)

(The day's main subject is in [business-lines.md](business-lines.md#read-and-not-shown-and-a-symbol-asked-again-under-the-same-wrong-name-2026-12-30).)

- **RE-ASKING THE SAME DIRECTORY GIVES THE SAME WRONG NAME.** OpenFIGI writes LG Electronics India as `LGEL`; the exchange
  and Yahoo write `LGEINDIA`. We already held the exchange's own symbol, by ISIN, for the filings. It now comes first.
- **AND THE OTHER SPELLING IS NOT A RULE UNTIL EACH ANSWER IS READ.** Of 13 Korean companies tried on the other board, 5
  were right, 3 answered as funds (Yahoo's shadow of a line that is not there) and 5 had no answer. Five rows, not a rule.

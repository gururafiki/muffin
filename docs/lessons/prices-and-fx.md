# Prices, returns and exchange rates

Read this before working on: the price or FX lanes, quote currency, splits, dividends, returns.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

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
- **AN EXACTLY-0.00% RETURN IS ARITHMETIC, NOT A DEFECT, ONCE THE UNIVERSE IS BIG.** `market-verify`
  cried wolf at 12 rows with "a delisted instrument is being priced off its final bars" — for
  Austrian Post, SpareBank 1 SMN and Bank Rakyat Indonesia, all trading normally. Most quotes sit
  on a coarse tick grid (Tokyo and Shenzhen in whole units, Seoul in won), so a price returning to
  exactly its anchor is ordinary: **10 of 18 were a provable exact round-trip**. "Vanishingly
  unlikely" was true for 35 curated instruments and false for 12,348 equities. The discriminator is
  **per symbol, not per row** — a frozen series is flat on EVERY window at once (Egypt, Nigeria and
  Portugal were flat on all nine) and coincidence cannot land on three. Measured: 36 symbols had
  one fresh zero, 2 had two, none had three.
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
- **A MARKET CAP IS IN THE COMPANY'S OWN CURRENCY, so ranking on it is not ranking by size.**
  `security_peers` uses `security_market_cap_usd` (migration 73); the raw column would put a
  ¥3,000,000,000,000 company beside a $3,000,000,000 one. The fixture makes the two rankings
  DISAGREE — a ¥1.5tn company is ~$10.05bn against a $10bn subject, so converted it is the NEAREST
  peer and raw it ranks last. Distance is a LOG RATIO: a $40bn gap means one thing between two
  $50bn companies and nothing between two $2tn ones.

## Coverage metrics (added 2026-08-27)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#coverage-metrics-added-2026-08-27).)

- **`performance` IS KEYED BY SYMBOL, NOT `security_id`** — `scope = 'instrument'` with `scope_id`
  holding `PMZ-U.TO`. Joining it on `security_id` reported performance coverage as **0 of 27,629**
  and read as catastrophic ingestion failure; the real number is 11,589. Anything aggregating
  `performance` must join on `security_facets.symbol`.

## The D2 serving cutover, and four things verifying it found (2026-09-12)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#the-d2-serving-cutover-and-four-things-verifying-it-found-2026-09-12).)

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

## Raw is the vendor's answer, whole (2026-09-12)

(The day's main subject is in [dagster.md](dagster.md#raw-is-the-vendors-answer-whole-2026-09-12).)

- **A LIVE QUOTE CAN SHARE ITS DATE WITH A COMPLETED BAR.** The captured EURUSD body ends in
  Friday's last tick (stamped at `regularMarketTime`, 1.16009) beside that day's completed bar
  (1.16099), both dated 2026-09-11 in London. A rule keyed on the date publishes the tick as the
  day's rate — wrong in the fourth decimal and entirely plausible. Only the stamp identifies it, and
  the first test written for it made the date mistake itself; the capture refuted it.
- **RAW FX PARTITIONS WRITTEN BEFORE 2026-09-12 HOLD THE PIVOT**, carry no `body`, and yield nothing
  under the new rules. `fx.normalise` counts them as `legacy_rows` and the asset logs the remedy —
  re-materialise that raw partition, one call per currency — because skipping them silently would
  read exactly like a day the provider had nothing for.

## Four days of failed runs that no gauge reported (2026-09-16)

(The day's main subject is in [dagster.md](dagster.md#four-days-of-failed-runs-that-no-gauge-reported-2026-09-16).)

- **yfinance SENDS A SESSION IT HAS NOT CLOSED WITH `close: NaN`, AND NaN IS A FLOAT.** At 00:00:34
  UTC on 09-17, four hours after the US close, 60 of 61 index proxies came back for 09-16 with
  open/high/low/volume and a NaN close. `isinstance(close, float)` admitted it as the newest bar,
  `_eligible` refused each whole series on `isfinite`, and 60 scopes kept 09-15. **Postgres cannot be
  the backstop:** `numeric` accepts `'NaN'` and sorts it above every number, so
  `price_bar_close_positive` (`close > 0`) passes it, and the price lane's `normalise` (`close <= 0`)
  would have stored one. `prices.close_of` is now the one finite-and-positive rule every lane reads.
  The backfill a few hours earlier never met this: by then the session had closed.

## The symbology lane, able to fire at last, and two outages in lanes already live (2026-09-22..25)

(The day's main subject is in [dagster.md](dagster.md#the-symbology-lane-able-to-fire-at-last-and-two-outages-in-lanes-already-live-2026-09-2225).)

- **YAHOO'S DAILY BARS HAVE TWO KINDS OF GAP AT 00:00 UTC, AND ONLY ONE FILLS ITSELF.** Of the 2,500
  securities swept on the 09-24 night, **1,060 US** ones stop at Monday 09-21. Compared with Yahoo's
  own chart that evening: the 09-23 close was NaN at fetch time (the 09-17 index behaviour, now in
  most US securities) and is populated now. The lane stored the vendor's row, stage 2 refused the
  NaN, and the next extension re-asks the newest stored day INCLUSIVELY, so that gap fills itself.
  **09-22, however, is `null` in Yahoo itself** for KO, CZR, EMBC and PRAA, while MSFT, SPY and JPM
  have it, still two days later. An extension re-asks only from its cohort's OLDEST watermark, so a
  day Yahoo fills after we have passed it gets re-read only by accident of cohort membership, never
  by rule. Japan's 120 securities stopping at 09-18 are correct: 09-21..23 were its holidays.
- **THE EXTENSION PATH WORKS AT SCALE, AND IT IS ~1000x CHEAPER IN BYTES.** The 09-25 night
  extended 2,465 securities from their own watermark and fetched **12,750 rows**, against ~12.3 M on
  each full-history night, for about the same number of calls (330 vs 300), with `throttled 0` and
  `unasked 0`. The counters sum to `requested`: 2,465 answered + 35 `dead`, and the 35 are exactly
  the securities with nothing stored, whose symbol the provider rejected alone.

## The nightly lanes: where the sweep resumes, who goes first (2026-09-25)

(The day's main subject is in [dagster.md](dagster.md#the-nightly-lanes-where-the-sweep-resumes-who-goes-first-2026-09-25).)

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

## Three statements past the 8-second ceiling, and an alert that could see none of them (2026-10-03)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#three-statements-past-the-8-second-ceiling-and-an-alert-that-could-see-none-of-them-2026-10-03).)

- **A −100% RETURN CAN BE REAL.** The data-correctness alert fired on correct data. Its only offender
  was FFAI's 5-year return:
  - a split-adjusted close of 13,593,600.00 on 2021-09-30 against 1.21 on 2026-09-30;
  - that is a genuine −99.99999%, which `security_return` stores to four decimals as −100.

  `returns_at_minus_100` was written to catch "a zero close became a total loss", and
  `price_bar_close_positive` now makes that impossible. It is a gauge in both lists that name
  gauges, and `check_defect_gauges_agree.py` fails CI when they differ (muffin-deployment#406). They
  have drifted before: `contradicted_negative_cache` on 2026-09-05.

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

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
  [a note](../deferred/2026-10-04-bars-before-a-raw-history-are-kept-unjudged.md).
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
  [note](../deferred/2026-10-05-a-price-bar-s-currency-is-not-its-quote-currency.md).
- **YAHOO SEPARATES PENCE FROM POUNDS BY THE CASE OF ONE LETTER.** Pence is `GBp` and cents `ZAc`.
  Uppercasing gives `ZAC`, this schema's code for cents, so that comes out right. It also gives
  `GBP`, the pound, so a London series is read 100× too high. A comparison script written with
  `.upper()` reports that error as a match. Map Yahoo's codes explicitly, never by case-folding.

## The price lane reads the quote currency (Phase 4 Stage 0, 2026-10-10)


muffin-ingest#104, rolled 2026-10-10. The nightly price lane asks Yahoo's chart endpoint directly
(`raw_price_chart`) and labels each bar with `meta.currency`, replacing a guessed label that was
wrong for 7 of 13 sampled listings. As built:
[the spec's §11](../specs/2026-10-06-the-price-lane-reads-the-quote-currency.md#11-as-built--2026-10-10).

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
  ([note](../deferred/2026-10-10-the-ratio-view-reads-the-bar-s-label.md)).
- **THE FIRST SCHEDULED NIGHT (2026-10-11) WAS CLEAN.**
  - 100/100 runs, and the outcomes summed to `requested` in every run (2,447 answered, 1 absent,
    1 transport, 51 not askable); `throttled 0`.
  - The label check disagreed on 0 of 2,447 securities. 374 labels changed, led by CNY→HKD (147
    Hong Kong lines).
  - `changed` was 1.72 M of 11.58 M rows sent, about what relabelling 374 histories costs, which is
    consistent with the closes matching the openbb ones (not separately measured).
- **A SHORT DAY IS OFTEN A HOLIDAY. SPLIT IT BY MARKET BEFORE CALLING IT A GAP.** 2026-10-09 held
  2,887 bars. 219 of the 221 securities in the night's slice that had none were Taiwanese (National
  Day, observed on the Friday) or Korean (Hangul Day). 10-05 to 10-07 held no Shanghai or Shenzhen
  bar at all (Golden Week).

## Phase 4 step 6: the company lane (2026-10-11..13)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-4-step-6-the-company-lane-2026-10-1113).)

- **A GUARD BROADER THAN THE RULE DECIDED TURNS A PROVIDER'S GAP INTO A PERMANENT FAILURE.** The FX
  stale-body guard was decided as "fail when the body's `regularMarketTime` predates the window"
  and built as "fail any weekday with no rate in the window". Yahoo has no EURUSD bar at all for
  Monday 2026-10-12 (Columbus Day; Labor Day has one), so the partition failed on every re-run.
  Yahoo then filled the day ~21 hours after it ended. muffin-ingest#111 restores the decided rule
  and adds an insert-only re-read of the days before a night's own, so a late fill now arrives by
  itself: [note](../deferred/2026-10-13-yahoo-has-no-fx-bar-for-a-weekday.md).

## Stage 0's reader switch, and what a pending deploy changes (2026-10-16)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#stage-0s-reader-switch-and-what-a-pending-deploy-changes-2026-10-16).)

- **A READER SWITCH SEQUENCED AGAINST ONE CHANGE CAN TURN OUT TO PROTECT AGAINST ANOTHER.** The
  ratio view's switch to the bar's label was sequenced "after `GBX` deploys", so that London would
  not become gaps. Measured: ten large London lines serve no price ratio at all today (no TTM, and
  half-year balance sheets are read only from #428). #428 would make them appear, and under the old
  rule a pence price divided by pound earnings is a hundred times out. So the switch rides the SAME
  deploy as #428: gaps until each London line's next chart visit labels it `GBX`, then right.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

- **A STAGE-2 REPLAY OF A PRE-2026-09-12 FX HISTORY PARTITION DERIVES NOTHING, AND THIS FILE ALREADY
  SAID SO.** The todo for `GBX` read "run `fx_rate_history` for the GBP partition (stage 2 only)".
  Run that way it reported `legacy_rows` and derived nothing, because that raw file holds the old
  pivot (§ "Raw is the vendor's answer, whole"). Re-fetching the raw partition (one call) and
  re-running stage 2 wrote 523 `GBX` rates, 2016-10-10..2026-10-12. Read `legacy_rows` before
  believing a replay.

## Phase 5 step 2a, and a stall that was waiting for the label pass (2026-10-25)

(The day's main subject is in [database.md](database.md#phase-5-step-2a-and-a-stall-that-was-waiting-for-the-label-pass-2026-10-25).)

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
  [Note](../deferred/2026-10-25-tiingo-dividends-are-not-split-adjusted.md).

## Promotion waves: the directory names lines, Yahoo decides which are companies (2026-10-26)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#promotion-waves-the-directory-names-lines-yahoo-decides-which-are-companies-2026-10-26).)

- **A REPLACEMENT KEYED ON A DATE MISSES THE SAME FACT ON A NEARBY DATE.** Yahoo's corporate actions
  replaced Tiingo's only where the ex-date matched, because the table is keyed on it. 142 Tiingo
  dividends in 42 securities sat a few days from Yahoo's statement of the same dividend (AT&T:
  Tiingo 0.2775 on 10-12, Yahoo 0.2780 on 10-09), so total returns reinvested both (muffin-deployment#470).
  The parity note had counted them as their own category ("within 5 days"), and the implementation
  read only the same-day one. **Check each category of a parity table against what the change
  actually touches.**

## Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)

(The day's main subject is in [dagster.md](dagster.md#tickers-slots-premiums-and-a-site-whose-terms-nobody-had-read-2026-12-25).)

- **A COLUMN'S NAME DOES NOT SAY IT IS THE ONE IN USE.** `market.security.market_cap` is empty for every company
  promoted since October; the app reads `security_fundamentals`. I reported 4,150 companies without a
  market cap before checking what the page serves.

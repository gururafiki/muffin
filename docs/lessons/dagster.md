# Dagster lanes and raw files

Read this before working on: a schedule, sensor, partition, pool, backfill, I/O manager or raw file; launching or recovering a run.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **Applying migrations to an EMPTY database proves nothing about a BACKFILL.** Its `update` matches
  zero rows there, so every guard inside it goes unexercised — which is exactly how migration 38
  reached production and broke the deploy. Seed the production shape and `\i` the real migration
  over it (`tests/securities-are-typed-from-the-filing.sql`). Note `data_source` and
  `asset_category` rows are LEARNED by the ingest at runtime, so no migration seeds them and a test
  that needs them must create them itself.

## Raw is the vendor's answer, whole (2026-09-12)


The rule, set by the user: **stage 1 stores what the provider sent, with nothing dropped and nothing
rewritten; every narrowing belongs to stage 2**, so adopting a field later costs a re-parse of files
already on disk and never a re-fetch. Design:
[docs/superpowers/specs/2026-09-12-universe-dagster-design.md](../superpowers/specs/2026-09-12-universe-dagster-design.md) §2.1.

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
- **openbb's layer is documented, not undone.** Price and index raw is `model_dump()` of openbb's
  `Data`: `extra="allow"` keeps undeclared vendor fields, but openbb has already parsed the vendor's
  JSON into dates and floats before we see it. Owning that layer means calling yfinance directly —
  a separate decision the user chose not to take here.

## Four days of failed runs that no gauge reported (2026-09-16)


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
- **A RUN'S ERROR IS NOT IN `user_message`.** The event row's `user_message` is empty for engine
  failures; the exception is under `dagster_event.event_specific_data.error` (`cls_name`, `message`,
  `stack`). The `PIPELINE_FAILURE` event itself only says "marked as failed from outside the
  execution context".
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

## The universe lanes were built, deployed, and switched off (2026-09-20/21)


Steps 4-6a of the ingestion rework merged 2026-09-12/13 and deployed 09-17, and **every standard
sensor in the code location ships STOPPED** — so the discovery and symbology assets had ZERO
materializations. Six defects lived in that code precisely because nothing had ever driven it, and
each is below with the evidence that produced it.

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
- **`dagster asset materialize` CANNOT RANGE A `multi_run` ASSET**, which is most of them: it
  refuses and names `BackfillPolicy.single_run()` as the requirement. One partition at a time
  exercises the SINGLE-partition path while the seam that breaks is the MAPPING one; drive a range
  from a script with the two `dagster/asset_partition_range_*` tags. A stage-2 asset also needs its
  upstreams in the graph as SOURCES, narrowed with `selection=`.

## The universe loaded, and a key that had been in the environment all along (2026-09-21)

(The day's main subject is in [providers-and-cache.md](providers-and-cache.md#the-universe-loaded-and-a-key-that-had-been-in-the-environment-all-along-2026-09-21).)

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

## The symbology lane, able to fire at last, and two outages in lanes already live (2026-09-22..25)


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

## The nightly lanes: where the sweep resumes, who goes first (2026-09-25)


Three defects in the 00:00 UTC lanes, each measured first, fixed in muffin-ingest#78, and one
labelling defect fixed in #79 before the Yahoo rung's first run. Spec:
[docs/specs/2026-09-25-the-nightly-lanes.md](../specs/2026-09-25-the-nightly-lanes.md).

- **A ROTATION DERIVED FROM THE SIZE OF WHAT IT ROTATES OVER JUMPS WHENEVER THE SIZE CHANGES.**
  `nightly_prices` started at `(day * 2500) % len(keys)`. One new security (12,267 -> 12,268)
  re-mapped every slice, and the 09-25 night re-swept exactly the keys of the two nights before
  while 6,056 securities sat 8-14 days stale. **Anchor on a KEY:** dynamic partitions list in
  insertion order (`get_dynamic_partitions` orders by id), so growth appends and never moves one.
  **A schedule has no cursor, but the runs it launched are durable state it can read back.** Each
  run now carries `muffin/sweep_night` + `muffin/sweep_last`, and the next tick reads them with
  `get_runs(RunsFilter(tags={dagster/schedule_name}))`. Tonight's own runs are excluded, so a
  retried tick yields the same run keys, and a failed night still advances.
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

## The two nights that judged four decisions, and the workspace move (2026-09-19)


Three of the 2026-09-17 decisions held and one was falsified; the refactor that shipped alongside
them is proven by a snapshot rather than by reading the diff.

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
- **The 1.13 workspace rolled 2026-09-19 13:42 UTC with nothing keyed on a name moving**: partition
  counts identical either side (`raw_price_bars` 18, `price_bar` 18, both history lanes 12,016) and
  the `instigators` table byte-identical. Recording those BEFORE the roll is what makes the second
  reading evidence rather than a shrug.

## The remainder of Phase 3, first night: a lane that had never run (2026-09-26)


Spec: [docs/specs/2026-09-26-finishing-the-universe-family.md](../specs/2026-09-26-finishing-the-universe-family.md).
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
- **A CHILD ASSET ON A DIFFERENT AUTOMATION SENSOR FROM ITS PARENTS IS REQUESTED IN FRAGMENTS.**
  `eager()` schedules a child in its parents' tick through `will_be_requested()`, which sees only
  the SAME sensor's requests; and `in_progress()` covers a partition only "until the run has
  executed it" (Dagster's own docstring). `security_symbology` sat on the default sensor while its
  rungs sat on `symbology_rungs`, so it saw their partitions finish one event at a time and each
  30-second tick requested a scattered subset: ~420 queued runs of 1-8 partitions for 5,512
  subjects (about a minute each on the `sql` pool), cancelled by hand and replaced by one
  28-run backfill. Same shape on 2026-09-24 (145 runs, 107 tiny). One sensor for the ladder
  (#83). **When assets form one lane, put them on one automation sensor.**
- **Cancel queued runs with `instance.run_coordinator.cancel_run(run_id)`; reprioritise with
  `instance.add_run_tags(run_id, {"dagster/priority": …})`.** Both work on QUEUED runs from inside
  the webserver container, and both were needed to keep the 00:00 lanes ahead of a large backfill.

## Three statements past the 8-second ceiling, and an alert that could see none of them (2026-10-03)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#three-statements-past-the-8-second-ceiling-and-an-alert-that-could-see-none-of-them-2026-10-03).)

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
    ([the note](../deferred/2026-09-26-a-deploy-rolls-the-ingest-image.md)).
- **RELAUNCH A FAILED BACKFILL FROM DAGSTER'S OWN PARTITION STATUS.** Read
  `instance.get_materialized_partitions(AssetKey(...))` in the webserver container and launch the
  difference (321 of 354 for slice 3). Re-deriving the population would re-ask the 33 that had
  already answered.

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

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
- **A SENSOR WHOSE INTERVAL SHORTENS FIRES THE MOMENT IT ROLLS.** `new_exchange_sweeps` last ticked
  09-28 on a 7-day interval. On the new 1-day interval it fired at 09:47:09, 15 s before the daemon's
  first evaluation of the new `on_missing()` condition. All 237 keys counted as handled, and the
  first pass went out as a backfill. When a rollout depends on evaluation order, check the sensor's
  last tick against its new interval first.
- **The first two runs of a fresh backfill overlapped on a one-slot pool** (17 s, `openfigi_filter`).
  Every later run waited, and the daemon logged them as blocked by the pool. The cause is unconfirmed:
  the pool already existed with limit 1, and the slot buffer is 0. It was harmless here, since the
  provider's ~20-request bucket absorbs it. Do not rely on a pool to stop the first runs of a
  backfill against a provider with no burst headroom.

- **A RETIRED MECHANISM'S SIDE EFFECTS ARE PART OF WHAT IT DID.** The ledger's `retract_sql`
  deleted a dead symbol's returns, and `security_return` only rewrote securities it produced rows
  for. Without the ledger, stale returns would have stood for 30 days. List what a retired
  mechanism wrote, not only what it read.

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
  ([note](../deferred/2026-10-06-a-scattered-re-ask-is-one-run-per-subject.md))

## The price lane reads the quote currency (Phase 4 Stage 0, 2026-10-10)

(The day's main subject is in [prices-and-fx.md](prices-and-fx.md#the-price-lane-reads-the-quote-currency-phase-4-stage-0-2026-10-10).)

- **A CHECK EVALUATION IS NOT SHAPED LIKE A MATERIALIZATION in the event log**: it has `success`, not
  `passed`, and `metadata` as a dict rather than `metadata_entries`. `run_events.py` printed nothing
  for checks until it learned both.

## Phase 4 step 6: the company lane (2026-10-11..13)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-4-step-6-the-company-lane-2026-10-1113).)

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

## The company lane's first day, and two TTM rules it exposed (2026-10-18)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-company-lanes-first-day-and-two-ttm-rules-it-exposed-2026-10-18).)

- **THE COMPANY LANE HOLDS THE `sql` POOL FOR ITS WHOLE DAY**, because pools are run-granularity.
  Each run of 100 companies takes ~470 s, and 18 run back to back. The four `derived_security_metrics`
  runs created during it, and the listing runs, waited until it ended (up to 7,418 s).
  - Nothing failed, but the no-roll window after 03:30 is about 06:00, not 05:30.
  - The first rotation is the long case, because every company's statements were never fetched:
    5,215 Yahoo requests, 3.0 per company. From the second rotation statements are due only after an
    earnings date or at 90 days.

## Step 9: the Yahoo company family leaves the edge (2026-10-18)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#step-9-the-yahoo-company-family-leaves-the-edge-2026-10-18).)

- **A GRAPHQL `launchRun` DOES NOT RECEIVE THE JOB'S `run_tags`.** `define_asset_job(run_tags=…)`
  reaches only the runs a schedule or sensor creates. Measured on `yahoo_companies`: the scheduled
  runs carry `dagster/max_runtime=1800`, and the shim's first GraphQL launch carried none, so the
  run monitor would have allowed it six hours. The shim sends the tag, and the ops script's `job`
  command gained `--max-runtime` (#448). The skill had said a hand launch got the job's tags.

## Promotion waves: the directory names lines, Yahoo decides which are companies (2026-10-26)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#promotion-waves-the-directory-names-lines-yahoo-decides-which-are-companies-2026-10-26).)

- **A POOL HELD FOR A WHOLE RUN DECIDES HOW MANY RUNS A LANE NEEDS.** One job holding the probe and
  the wave would hold `sql` through ~25 minutes of paced Yahoo requests. So the probe is scheduled
  on the `yfinance` pool, and stage 2 follows it by `eager()` in a run of its own on `sql`.
- **A SCHEDULE AT THE START OF A WEEK NEEDS `end_offset=1`.** Without it a weekly partition exists
  only once its week has ended. Dagster 1.13's `get_last_partition_key()` takes no time argument:
  wrap the call in `dg.partition_loading_context(effective_dt=…)`.
- **THE DAGSTER WEBSERVER'S HELD CONNECTIONS DIE SILENTLY AFTER 15 IDLE MINUTES.** It holds one
  connection per storage (`pool_size 1`, recycled after 3,600 s), and Swarm's IPVS drops a TCP
  connection idle for 900 s with no error on either side. So a GraphQL launch 15-60 minutes after
  the last use fails with `server closed the connection unexpectedly`. Each failure retires one
  stale connection, so a few retries succeed. Postgres logs nothing and the daemon is unaffected,
  since it does not hold idle connections. Measured 2026-10-26: launches at 18:39 and 18:44
  worked, and from 19:00 three failed in a row. **And a retry loop whose success test is a
  pattern match launches every time the pattern is wrong**: three `security_return` runs went out
  because the script prints `"runId": "…"` with a space. Count runs before retrying a launch.

## Phase 5 step 4, and a week of red market-verify (2026-10-29)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#phase-5-step-4-and-a-week-of-red-market-verify-2026-10-29).)

- **A NEW ASSET IN A JOB THAT IS ALREADY RUNNING GOES LIVE ON THE ROLL.** `yahoo_fiscal_calendar`
  labels statements, and a label re-queues derivation: in the `yahoo_companies` job it would have
  re-derived ~180,000 statements a day before any tiny-subset run. It ships outside the job and
  joins at step 7. "Ship STOPPED" also means "not in a running job".

## Phase 5 steps 6-7a: parity, and two things not to turn on yet (2026-10-30)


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
  fail it ([note](../deferred/2026-10-30-the-insider-data-set-schedule-fails-until-sec-publishes.md)).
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

## The CIK grid (2026-11-01)


muffin-ingest#159-#161, muffin-deployment#484, #485. Detail in the SEC spec's *Step 8*.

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

## A gate that runs whenever GitHub gets to it (2026-11-03..04)

(The day's main subject is in [database.md](database.md#a-gate-that-runs-whenever-github-gets-to-it-2026-11-0304).)

- **A WEEKDAY TICK OF `sec_filers_due` VISITS THE WHOLE GRID.** The filers one day's SEC index names
  fall in every 50-filer chunk, so all 75 chunks run every weekday (~65 minutes of `sec` and `sql`),
  not only the floor days, and every visited filer materialises seven specs. Counting the due
  filers (368 and 600 filings named) said nothing about how many chunks they touch.

## Building the seven decisions on Phase 5's notes (2026-11-04)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#building-the-seven-decisions-on-phase-5s-notes-2026-11-04).)

- **CHECK THE FRAMEWORK'S MECHANISM BEFORE CHOOSING AN OPTION THAT DEPENDS ON IT: A SKIPPABLE OUTPUT
  IS ALL OR NOTHING FOR A RUN'S RANGE.** Dagster 1.13.22 records a yielded output's materializations
  in `_get_output_asset_events` (`execute_step.py`), one event per key of
  `output_context.asset_partition_keys`, which is the run's whole range. So `skippable=True` can
  leave out all 50 filers of a SEC chunk or none of them. On the 11-04 weekday tick, 12 of 525
  output-runs produced nothing: ~2% of the growth the option was chosen to remove. It went back to
  the user rather than being built.

## Phase 6 step 3: the SEC segment lane goes live (2026-11-14)


muffin-ingest#168 (the port), #174 (the lane), #175 (the sensor), muffin-deployment#511 (the edge
retired). Record: the Phase 6 spec's *Steps 1-3 as built*.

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

## The SEC re-read, a row group, and the half-year repair (2026-11-14 evening)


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
- **A GraphQL BACKFILL TIES WITH THE PRICE NIGHT.** It carries no `dagster/priority` (0), the same as
  `nightly_prices` and every automation run, so runs still queued at 00:00 dequeue in creation order
  with the night's. `dagster_gql.py backfill --priority -1` puts it behind every scheduled run.
  `--exclude first..last` holds back a chunk that fails every time.

## The China reader, fixed against the edge (2026-11-15 and 11-16)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-china-reader-fixed-against-the-edge-2026-11-15-and-11-16).)

- **`multiprocessing` RE-RUNS THE PARENT'S `__main__` FOR EVERY START METHOD THAT DOES NOT FORK.**
  `spawn` and `forkserver` both call `multiprocessing.spawn.prepare`, which re-imports the main
  module from its path: under Dagster that is the console script that launched the run, and in a
  probe without a main guard it is the probe, re-entering itself. Forking the run is worse (threads,
  database connections). A per-document child is `python -P -m <module>`, the document on stdin,
  `RLIMIT_AS` set by the child first, one pickled answer on a duplicate of fd 1 with fd 1 pointed at
  stderr. 0.21 s and 24 MB a start, measured.

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

(The day's main subject is in [reading-reports.md](reading-reports.md#shenzhen-korea-and-india-and-the-edges-segment-code-leaves-2026-11-16-to-11-20).)

- **A POOL HELD FOR A RUN MAKES A SLOW PROVIDER HOLD `sql` TOO**, so DART's drain runs stage 1
  alone (pool `dart`) and stage 2 as a separate backfill over what stage 1 holds.

## The historical segment backlog, amendments, and pg_cron headroom (2026-11-21)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#the-historical-segment-backlog-amendments-and-pg_cron-headroom-2026-11-21).)

- **A SCATTERED RE-READ OVER A GRID IS CHEAPER AS THE WHOLE GRID.** 1,117 scattered CIKs would have
  been about as many runs, since Dagster batches only contiguous keys. The whole `grid:sec_filer` is
  ~75 runs of 50, and a filer with nothing due costs ~40 s.

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **A SCHEDULE OR SENSOR CONTEXT BUILT WITHOUT `with` BROKE 58 TESTS IN LATER FILES, AGAIN.** Every
  file passed alone; the full suite failed with "Attempted to resolve undefined DagsterInstance
  weakref". Recorded on 2026-10-04 and repeated anyway, so it is now in the skill's pitfalls, where
  test-writing guidance is read.
- **A RETRIED RUN QUEUES BEHIND EVERYTHING ALREADY QUEUED AT ITS PRIORITY.** A re-execution of a
  roll-killed CNINFO run, created at 22:06, waited 13 hours behind two backfills whose runs were
  created at 21:26. That is creation order, not a stuck queue.

## Reading what the readers got wrong (2026-11-22)

(The day's main subject is in [reading-reports.md](reading-reports.md#reading-what-the-readers-got-wrong-2026-11-22).)

- **A FLOOR THAT REQUESTS ALIGNED CHUNKS VISITS THE WHOLE GRID DAILY, AND ONLY AN AGE CHECK IN THE
  ASSET MAKES THAT CHEAP.** SEC learned this on 11-03 and its asset checks age. The three regulator
  lanes copied the chunking but not the check: `nse_filers_floor` has run 16-19 runs a day since
  11-20, and `dart_filers_floor`'s dry run asked 24 a day (its whole grid), where a 30-day floor
  should cost 1/30 of that. The dry run before starting a floor is what showed it. Count the
  FILERS a tick will ask the provider about, not only the runs.

## The regulator floors check the list's age (2026-11-23)


muffin-ingest#197, decided by the user 2026-11-23.

- **A SKIPPED LIST MUST STILL PLAN THE FILER'S REPORTS.** Stage 1 skips a list younger than
  `list_max_age_days` (29). It then plans from the stored list, not only from `security_filing`.
  Otherwise a list that stage 1 fetched and stage 2 never filed (a failed run) would leave its new
  reports unasked until the list next expired. Each lane has a test that runs stage 1 alone, then
  the full job, and expects the reports fetched.
- **An age check is only as good as the answer it ages.** An absent list, an NSE gateway page and a
  DART walk cut short by a transport failure are asked again at any age.
- **THE DRAINS LEFT EVERY LIST THE SAME AGE, SO THE FLOORS WILL COME DUE TOGETHER.** All 1,086 DART
  lists were 1.1 days old, NSE's 0.6-6.4 and CNINFO's under 1.1. Each grid comes due over 2-3 days
  around 2026-12-19..21 and stays clustered, as SEC's did after its backfill. This is "a bulk event
  creates a synchronised wave one TTL later" again. **Read the stored ages before predicting a
  floor's daily cost**; my "~1/30 of the grid a day" was the steady state of a spread grid, which
  no drained grid is.

## A customer's revenue read as a total, and units drawn in pieces (2026-11-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-customers-revenue-read-as-a-total-and-units-drawn-in-pieces-2026-11-26).)

- **A SCHEDULE'S RUNS ARE TAGGED `dagster/schedule_name`, A SENSOR'S `dagster/sensor_name`.** A
  query for a floor's runs by the wrong tag returns nothing and reads as "the floor did not run".

## EDINET goes live, and one regulator per company (2026-11-27)

(The day's main subject is in [reading-reports.md](reading-reports.md#edinet-goes-live-and-one-regulator-per-company-2026-11-27).)

- **muffin-ingest#172 held on its first holiday.** Thanksgiving's run on 11-27 ended SUCCESS with
  an observation, no materialisation for 11-26 and no failed-run alert.

## Japan version 4, and the segments EDINET tags (2026-11-29)

(The day's main subject is in [reading-reports.md](reading-reports.md#japan-version-4-and-the-segments-edinet-tags-2026-11-29).)

- **A re-execution keeps its parent's tags, priority included**: the three CNINFO pass-12 runs the
  15:59 roll killed came back at −2, behind the EDINET read at −1.
- **`dagster_gql.py reexecute --runs` takes ONE comma-separated argument.** Three space-separated
  ids fail with "unrecognized arguments".

## Banks' total income, and two queues that stopped by design (2026-12-04)


muffin-deployment#576, muffin-ui#146. Records: the bank note, and the two notes of 2026-12-04.

- **A HISTORY IS A WEEKLY EVENT ONCE THE UNIVERSE GROWS BY PROMOTION.** `edinet_reports_due` skips
  any queue over 1,000 reports with nothing recent, because the first ten-year load was an
  operator's backfill. The 11-30 registry mapped 297 new Japanese filers (almost all promotions),
  their 2,060 reports were filed that day, and the sensor skipped every tick for four days. DART
  did not stall, because its floor treats a filer never collected as due on every day.

## The note readers keep every table, and a read table's other lines (2026-12-07 to 12-12)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#the-note-readers-keep-every-table-and-a-read-tables-other-lines-2026-12-07-to-12-12).)

- **Nothing launched SEC history pass 2 for four and a half days**, because the session meant to do
  it was idle. Check-ins live only in their session, so the dated `todos.md` line records which
  pass to launch next.

## The second revenue line, and SEC's daily index going away (2026-12-13)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-second-revenue-line-and-secs-daily-index-going-away-2026-12-13).)

- **A PATH THAT CLAIMS NOTHING READS SUCCESS FOR AS LONG AS THE PROVIDER IS GONE.** SEC stopped
  publishing `form.<date>.idx` on 2026-12-07. muffin-ingest#172's rule (an unpublished day ends the
  run claiming nothing) made every daily run SUCCESS in ~10 s, and Form 4s and the filer triggers
  stalled. The only alarm was `every_business_day_has_an_index`, which judges a day only once it is
  old enough, so it fired five days later. **A day still "not published" a business day later is a
  question for the provider's listing**, which named `company.*.idx` and a new `index.*.json` and no
  `form.*`. The fix reads the quarterly `full-index/.../form.idx` (the user's decision). The obvious
  fix, recognising the new daily files, would have marked 12-07 to 12-09 as holidays for ever,
  since they have no daily file at all.
- **A SENSOR CURSOR THAT HOLDS THE NEWEST PARTITION READ CANNOT SEE A PARTITION COLLECTED BEHIND
  IT.** `sec_filers_due` kept the newest index DAY it had read. The full index collected 12-12
  first, the backfill of 12-07..12-11 landed later, and every tick skipped with nothing new after
  12-12. So the filers who filed on those days were never made due, and no check covers the gap.
  Recovered by resetting the cursor with GraphQL `setSensorCursor`. muffin-ingest#253 makes the
  cursor the event log's storage id: days are read in the order they were collected. **Any sensor
  over a partitioned asset that a backfill can fill out of order needs a storage-id cursor**, the
  form Dagster's own asset sensors use.

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

(The day's main subject is in [reading-reports.md](reading-reports.md#taiwans-first-rows-a-classification-past-its-ceiling-and-a-worker-that-writes-only-its-lanes-tables-2026-12-1419).)

- **A RUN HOLDS WHAT IT FETCHED, UP TO ITS BYTE BUDGET.** On 12-14, six code-location processes
  were OOM-killed while a CNINFO prefetch and SEC pass 5 ran together. The merge copies one row
  group at a time, and every regulator's file except NSE's now holds one row per group. The cause
  is likely the first merges of files written before `row_group_rows`, which are single groups,
  but that is **unconfirmed**. The killed runs were re-executed beside the MOPS drain on 12-19 with
  no kill.
- **BEFORE RETRYING A FAILED BACKFILL LAUNCH, READ `bulk_actions`.** The webserver's stale
  connection failed two launches of SEC pass 7 with a `PythonError`. Dagster's `bulk_actions`
  table (key, status, timestamp) showed neither had created a backfill; the third launch did.

## The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-reader-gap-fixes-and-four-ways-a-gate-misleads-2026-12-2021).)

- **ARROW'S BUILDER DOUBLES, SO A TABLE OF EVERY ROW COSTS TWICE THE DATA WHILE IT IS BUILT.**
  Measured: 300 MB of documents held as rows (376 MB process) peaked at 987 MB once `_table_of` ran
  over them; written one row group at a time, 496 MB. That is the 1.63 GB at which SEC's instance
  run (400 MB byte budget, mostly one filer) was OOM-killed beside Taiwan's stage 1, and very likely
  the unconfirmed cause of the six kills of 2026-12-14. A byte budget is not a memory budget.

## US earnings after Nasdaq (2026-12-22)


muffin-deployment#613, muffin-ingest#273 and #274, muffin-ui#153. Spec:
`docs/specs/2026-12-22-us-earnings-after-nasdaq.md`. Nasdaq's Akamai front refuses non-browser TLS
fingerprints from 2026-12-18; the user chose another source rather than impersonating a browser.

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

## India's single segments, standalone results, and a registry that refused a manifest (2026-12-22 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#indias-single-segments-standalone-results-and-a-registry-that-refused-a-manifest-2026-12-22-evening).)

- **`event_logs.run_id like` is a full scan; query a run's events by its full id.** Recorded above
  for the earnings section; it bit again here.

## Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)

(The day's main subject is in [business-lines.md](business-lines.md#koreas-banks-korean-share-classes-and-a-roll-that-failed-queued-runs-2026-12-23).)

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

## Dagster's event log is pruned, Chugai's regions, and Hong Kong measured (2026-12-23 night)


muffin-ingest#284 and #285. Notes: `docs/deferred/2026-12-23-dagster-s-event-log-is-90-percent-superseded.md`,
`2026-12-23-dagster-s-database-is-in-no-backup.md`, `2026-11-26-english-annual-report-pdfs-are-the-last-segment-source.md`.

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

## A segment split reads the column that adds up (2026-12-24)

(The day's main subject is in [business-lines.md](business-lines.md#a-segment-split-reads-the-column-that-adds-up-2026-12-24).)

- **`vacuum full event_logs`** took 6 min 9 s for 5.6 M rows (18.4 -> 7.3 GB), Dagster's writes waiting. A
  GraphQL launch that dies on a stale connection can leave a `NOT_STARTED` run: report it canceled
  before launching again.

## Hong Kong's reader, and a worker that ran out of memory (2026-12-24 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#hong-kongs-reader-and-a-worker-that-ran-out-of-memory-2026-12-24-evening).)

- **A FIRST WRITE NEEDS THE SAME SWAP AS A MERGE.** Merges have written beside the file since
  2026-11-14; a first write went straight to the final name, so a memory kill left a Parquet file
  with no footer, and the run meant to collect the partition again failed on it. Every raw write now
  goes through one helper (`_moved_into_place`).
- **THREE LANES THAT HOLD DOCUMENTS DID NOT FIT IN 2.5 GB.** Twelve runs were killed in three hours,
  725 MB to 1.27 GB each, when Hong Kong, Taiwan and the SEC re-read ran together. The bound is
  `max_concurrent_runs` × the largest run, not one run's budget. Raised to 5 GB; the node's lowest
  free memory over the week before was 10.5 GB. **Read `dmesg` before starting a third heavy lane.**

## Two hourly jobs, one slot, and three savings that were cache (2026-12-25)

(The day's main subject is in [database.md](database.md#two-hourly-jobs-one-slot-and-three-savings-that-were-cache-2026-12-25).)

- **DAGSTER ADDS AN ASSET'S CHECKS TO EVERY RUN THAT MATERIALISES IT**, backfills included. A check meant
  for once a day ran 165 times in three days, for more hours than the asset it checks.
- **THE `sql` SLOT WAS HELD 61 HOURS IN THREE DAYS, 10 OF THEM WRITING TO THE DATABASE.** Rank the steps by
  total hours, network and checks included, before blaming the queue.

## Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)


muffin-ingest#300 to #302, muffin-deployment#632 to #636, muffin-ui#156 to #158. Notes:
`docs/deferred/2026-12-25-two-exchanges-sites-restrict-automated-use.md`, `2026-12-25-some-companies-are-held-twice.md`.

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

## Four readers in one evening, and what only an outside figure can show (2026-12-26, night)

(The day's main subject is in [reading-reports.md](reading-reports.md#four-readers-in-one-evening-and-what-only-an-outside-figure-can-show-2026-12-26-night).)

- **ONE REFUSED REQUEST IN 74 DISCARDED THE OTHER 73 ANSWERS, FOR TEN DAYS.** The sensor for new fund filings
  failed on 34 of 40 ticks. A failed tick launches no run, so no alert saw it. There is one now (a sensor or
  schedule whose every evaluation failed for 60 hours). In a loop over subjects, catch per subject.

## China held against its own key figures, and companies no registry reached (2026-12-27)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#china-held-against-its-own-key-figures-and-companies-no-registry-reached-2026-12-27).)

- **A CANARY GOES FIRST.** The hourly heartbeat waited behind 445 queued runs since pools are held per step.
  It carries the short lanes' priority now.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **SAYING "QUEUED BEHIND" IS NOT QUEUEING IT.** I told the user the full SEC read was queued behind a five-company
  check, and had launched only the check. An hour and forty minutes passed with nothing running. Launch it in the same
  command, or say it is not launched.

- **READ EVERY FAILED RUN'S ERROR; A RESTART LEAVES NONE.** Six runs that failed on a division by zero stood among twenty
  my rolls had stopped, and I called them all restarts. For an hour nobody's figures were worked out.
  `failed_runs.sh` in `muffin-dagster-operations` groups them by error.

## Read and not shown, and a symbol asked again under the same wrong name (2026-12-30)

(The day's main subject is in [business-lines.md](business-lines.md#read-and-not-shown-and-a-symbol-asked-again-under-the-same-wrong-name-2026-12-30).)

- **A PASS LAUNCHED BY HAND WAITS BEHIND EVERYTHING QUEUED AT ITS PRIORITY.** Two Korean runs held both background slots
  for hours, one of them only waiting for the other. `instance.add_run_tags(run_id, {"dagster/priority": "0"})` moves it.

# Testing, comparing and measuring

Read this before working on: writing a test or a fault run, comparing two versions of a reader, running a branch against production.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **A truncated error message is not evidence — get the whole thing.** `Error getting data for
  ITGR -> YFR…` reads as an ordinary symbol failure; the full text was `YFRateLimitError`. On that
  misreading I designed a rule to blame the symbols whenever the provider had answered earlier in
  the run, which would have negative-cached innocent securities in exactly the 1,369 situation.
  Disproved by measurement: once the throttling stopped, `security-industries` reported
  `remaining: 0, note: every security has an industry` — the "permanently stuck" batches had drained.
- **A GUARD MUST BE PROVEN BY DELETING WHAT IT GUARDS, AND THE MUTATION MUST BE VERIFIED TO APPLY.**
  The first source check for the above walked from each empty-answer branch to its closing brace and
  looked for a gate inside. It caught **one of four** deleted gates: brace depth counts braces in
  comments and template literals, so most blocks ended early and the write fell outside the window
  — it printed `all six marking sites gated` while three were not. It was nearly shipped described
  as proven, because the first mutation run used `sed` with mis-escaped `&&` and silently changed
  nothing, so four "ok"s meant four no-ops. Replaced by a named list of the six exact gate
  expressions: brittle to refactoring on purpose, since rewording fails loudly while DELETING can
  never pass silently.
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
- **A FIXTURE WHERE TWO RANKINGS AGREE CANNOT TELL THEM APART, AND THE MUTATION WILL PASS CLEAN.**
  The concentration test's top contributor was also its largest holding, so "rank by market cap" and
  "rank by influence" produced the same answer and a mutation swapping them was undetectable. The
  replacement makes all three plausible rankings pick **different** securities — WHALE ($100bn, +1%)
  by weight, RISER (+300) by signed contribution, CRASH (−1,000) by absolute influence. When a guard
  distinguishes between candidate rules, the fixture has to make those rules disagree.
- **A MUTATION HARNESS'S FINGERPRINT MUST COVER WHAT THE MUTATION CHANGES.** Two of migration 89's
  guards were certified vacuous by my own harness: the fingerprint hashed `metric_source_field` and
  `security_metric`'s columns but not `metric.is_derived`, so flipping that flag registered as "no
  schema change, mutation proves nothing"; and a "10 or more spellings differ" floor could not see a
  SINGLE spelling being tidied into agreement — which is the realistic regression. Both were only
  visible because the harness reports a no-op mutation as loudly as a missed one.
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
- **`now()` IS TRANSACTION TIME, so a test that writes and then "re-fetches" inside one transaction
  cannot tell them apart** — both get the same timestamp and the row reads as already processed for
  a reason unrelated to the rule under test. Say so explicitly in the fixture (`now() + interval
  '1 second'`) rather than reaching for `clock_timestamp()`, which makes the difference look like an
  accident of timing rather than the point.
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
- **`cmd | head` REPORTS HEAD'S EXIT CODE, AND I BELIEVED IT TWICE IN ONE DAY.**
  `npx tsc --noEmit 2>&1 | head -4; echo "tsc=$?"` always prints 0, so a genuine type error read as
  clean and CI caught what I had called verified. The same shape in a mutation harness —
  `echo "$(basename $f) exit=$?"`, where the command substitution runs first and resets `$?` —
  briefly convinced me a working guard was broken. **Redirect to a file and test the command's own
  status**, never a pipeline's tail.
- **A THRESHOLD NOBODY HAS WATCHED FIRE IS AN ASSUMPTION.** Three versions of that check shipped on
  a claimed number. It now has `--self-test`, which runs the real statistic over synthetic discrete
  and cumulative series (0.93 vs 3.10 against a ceiling of 2.0) and fails if they stop separating —
  no database, so `quality.yml` runs it on every PR. Note the env lookup had to move to
  `os.environ.get`: read at import, it killed the offline mode on a missing variable before argv
  was parsed.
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
- **A ONE-OFF TIMEOUT RIGHT AFTER A DEPLOY IS CONTENTION, NOT A PAGE SIZE — RE-MEASURE BEFORE
  FIXING.** `security-metrics` answered `canceling statement due to statement timeout` on its
  first post-deploy call at the default 4,000-row page, which reads exactly like the documented
  "unlimited exceeded the statement timeout" failure, and I reported it as a defect that would
  leave TTM permanently underived. Three subsequent runs at 4,000 and 2,000 completed in ~12s. The
  first call was competing with the deploy's own tail (matview refresh, PostgREST reload). One
  observation of a timeout is a measurement of that moment, not of the page.
- **A FIXTURE MUST KEEP THE OLDER RULE LOAD-BEARING WHEN A NEWER ONE WOULD ALSO EXCLUDE THE ROW.**
  The existing quota test's suffixed security had no listing at all, so once "must have a US
  listing" shipped, the suffix assertion would have passed under EITHER rule and migration 123's
  filter could have been deleted unnoticed. Giving that fixture row a US listing on purpose is what
  keeps the suffix rule the only thing excluding it — the same "make the candidate rules disagree"
  discipline, applied to a rule that already existed rather than the one being added.
- **A HALF-MUTATION THAT BREAKS THE HARNESS PROVES NOTHING — it fails for the wrong reason.**
  Reverting only the index key, or only the lookup, makes the two tuples different lengths, so
  nothing matches and the check fails via its own `checked == 0` guard. Both "caught" the mutation
  and neither tested the rule. Only reverting BOTH — the exact pre-fix state — reproduces the real
  failure. Ask what the mutation makes the code DO, not merely whether the guard went red.
- **A MUTATION THAT RENAMES SOMETHING IS NOT A MUTATION.** Testing whether a trigger was
  load-bearing, the mutation renamed `security_cik_to_filer` to `..._disabled` — a trigger with a
  different name still fires, so the harness reported MISSED while the sentinel (checking the old
  name was gone) reported the mutation had applied. Two further runs were contaminated by rows a
  PREVIOUS mutation left behind: control tables upsert `do nothing`, so reverting the FILE does not
  undo the row, and a stray `('sec','KY')` made a later verdict fire for the wrong reason. **A
  mutation harness against a database must rebuild it**, not restore the file.
- **A GUARD'S SENTINEL CAN MATCH A SUBSTRING OF SOMETHING ELSE AND REPORT A REAL MUTATION AS
  NOT-APPLIED.** Checking that a `sec_filer` DIMENSION had been removed with
  `definition like '%sec_filer%'` matched the surviving `is_sec_filer` base COLUMN, so a mutation
  that had applied perfectly reported "did not reach the db". The failure direction is the safe one
  — it under-claims rather than certifying a no-op — but it costs a real guard. Anchor a sentinel
  on the syntax that distinguishes the two (`union all.*'sec_filer'::text`), not on the name.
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

## Raw is the vendor's answer, whole (2026-09-12)

(The day's main subject is in [dagster.md](dagster.md#raw-is-the-vendors-answer-whole-2026-09-12).)

- **WHEN A RULE MOVES STAGES, A TEST CAN START PASSING FOR THE WRONG REASON.**
  `test_normalisation_refuses_a_close_that_is_not_a_positive_number` fed rows with no provider
  `date`, so once the date moved to stage 2 `normalise` refused them for THAT and the close rule was
  never reached — green throughout. A control row that must survive is what makes the rule under
  test the only thing refusing. And **a rule that moved is asserted on BOTH sides**, or "moved" and
  "vanished" are indistinguishable.

## The universe lanes were built, deployed, and switched off (2026-09-20/21)

(The day's main subject is in [dagster.md](dagster.md#the-universe-lanes-were-built-deployed-and-switched-off-2026-09-2021).)

- **A PARSER COLUMN NO TABLE HAS, BEHIND A TEST THAT PASSED WHEN THE KEY WAS ABSENT.**
  `parse_filter` emitted `security_type_detail`; every table spells it `figi_security_type`. The
  writer takes its columns from the row's keys, so the disagreement existed only at the INSERT —
  the first real write died with `column "security_type_detail" of relation "venue_listing" does not
  exist`. Its test read `row["security_type"] is not row.get("security_type_detail")`, and `.get`
  returns None for a missing key, so it passed whatever the column was called. **The captured AU
  page cannot tell the fine type from the coarse one either** — every row reads `Common Stock`
  twice — so the discriminating fixture is an ETF, `ETP` inside `Mutual Fund`.
- **A LOCAL RUN CANNOT REACH TWO LIVE GATES**, and "it passed locally" was doing more work than it
  had earned: it is a superuser against a database no resource has ever written, so the `ingest_rw`
  grant and the RLS policy beside it go unexercised (independent gates — a correct grant hides a
  missing policy), as does the provider's real limit under production's other callers. Checked
  separately on the node: `ingest_rw` has `rolbypassrls = t` and INSERT on `venue_listing`.

## The nightly lanes: where the sweep resumes, who goes first (2026-09-25)

(The day's main subject is in [dagster.md](dagster.md#the-nightly-lanes-where-the-sweep-resumes-who-goes-first-2026-09-25).)

- **OVER A CONSTANT GRID THE OLD RULE AND THE NEW ONE LAND ON THE SAME KEYS, AND TWO GUARDS PASSED
  WITH THEIR RULE DELETED.** The date rule advances exactly one slice a night until the size
  changes. So "fall back to the old range end" and "ignore failed nights" were both certified by
  fixtures that could not tell them from the date rule. Growing the grid between nights, plus an
  assertion that the rules disagree, is what made them fail when mutated. This is the "make the
  candidate rules disagree" lesson, where the disagreement only exists under growth.

## The remainder of Phase 3, first night: a lane that had never run (2026-09-26)

(The day's main subject is in [dagster.md](dagster.md#the-remainder-of-phase-3-first-night-a-lane-that-had-never-run-2026-09-26).)

- **PARITY FOUND A DIFFERENCE THAT WAS NOT ONE, AND THE BACKUP IS WHAT SETTLED IT.** The debt-term
  checksum changed after the lane rewrote AGG's 13,266 terms. The edge's values were gone from the
  table, but the 03:00 dump holds them: streamed from object storage, only the `market.security`
  COPY block extracted (`aws s3 cp … - | zcat | awk '/^COPY market\.security \(/{p=1} p{print}
  p&&/^\\\.$/{exit}'`), loaded into a TEMP table in the same psql session. Zero differences in all
  five fields; 2,120 zero-coupon rates differ only as text (`0` vs `0.0`). **Compare values with
  `is distinct from`, not text checksums, before calling a parity failure.**

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

- **WHEN DOCKER DESKTOP IS WEDGED, TWO SUBSTITUTES WORK.** On 2026-10-04 its backend ran and its API
  answered nothing, so the local harness could not start Postgres. Instead:
  - drive the lane in-process against the real provider with the database reads faked;
  - prove SQL guards on the node with a throwaway `postgres:17-alpine`, removed afterwards.

  Restarting Docker Desktop is the user's call.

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
- **A PROBE IN THE CODE-LOCATION CONTAINER SHARES ITS MEMORY LIMIT WITH EVERY RUN.** Loading ~50M
  dates there to measure the above was OOM-killed at 2.3 GB of anon-rss. The kernel picked the
  probe; it could as well have picked a run. Batch, watch RSS, or use a throwaway container.
- **WHEN LOCAL DOCKER IS WEDGED, THE PRODUCTION IMAGE CAN BE THE CLIENT.** A throwaway Postgres on
  the node, plus `docker run --network container:<pg>` of the muffin-ingest image, executes the
  branch's module source through production's psycopg. That exercises the real array binding no
  fake reaches (13 SQL mutations of #100 caught this way). The recipe is in
  `dagster-pipeline-local-test`.

## The price lane reads the quote currency (Phase 4 Stage 0, 2026-10-10)

(The day's main subject is in [prices-and-fx.md](prices-and-fx.md#the-price-lane-reads-the-quote-currency-phase-4-stage-0-2026-10-10).)

- **A BRANCH CAN RUN READ-ONLY AGAINST PRODUCTION WHEN LOCAL DOCKER IS WEDGED.**
  - The setup: a throwaway container from the production image, in the code location's network
    namespace, with the branch's source on `PYTHONPATH`. Every insert and delete is intercepted,
    and the connection is read-only as well.
  - What it ran: the real assets over four real securities for two nights, through http-cache.
  - What it caught before anything shipped: the holiday-filler retractions, which were then checked
    and kept, and VOD.L losing its wrong `EUR` until `GBX` exists.
  - The recipe is in `dagster-pipeline-local-test`.
- **A RATE TAKEN FROM A NIGHT'S WALL CLOCK INCLUDES EVERYTHING ELSE IN THE NIGHT.** The chart lane's
  1.4 s spacing was derived as "~3,500 s on 2,500 securities". That was the night less stage 2,
  including ~15 s of start-up per run. The old stage-1 step took 1,578 s, 0.64 s per security. So
  the lane asks Yahoo at ~45% of the old rate, and the night grew from 96 to 134 minutes. Measure a
  stage from its steps' `STEP_SUCCESS.duration_ms`, never from run times
  ([note](../deferred/2026-10-11-the-chart-lane-asks-at-less-than-half-the-old-rate.md)).

## Phase 4 step 5: the schema, and a TTM wrong for 3,439 companies (2026-10-10)


muffin-deployment#428. Spec: [docs/specs/2026-10-10-yahoo-company-data.md](../specs/2026-10-10-yahoo-company-data.md), *As built*.

- **I ASKED FOR A DECISION ON A PREMISE I HAD NOT MEASURED, AND IT WAS FALSE.** I offered "a TTM
  from two halves" with "~2,190 companies gain P/E charts". It was approved, and the captured
  fixtures showed within the hour that Yahoo's quarterly series for semi-annual reporters (VOD.L,
  NESN.SW, BHP.AX) hold balance-sheet items only, with no revenue, earnings or cash flow. The
  decision had to be re-asked (a fiscal-year fallback, labelled `eps_basis`). **Measure what an
  option depends on before putting it to the user**, especially when the fixtures are already on
  disk.
- **A mutation fixture must make the candidate rules disagree: a fifth time, and it caught a miss.**
  "Mix the fiscal year into the TTM series" passed clean, because the fixture's year was OLDER than
  its TTM, so the bar never fell in the year's span. Dating the year after the TTM made the two
  rules give 5 and 20.
- **Replaying CI's migration job on the node replaces a wedged Docker Desktop.** Run
  `postgres:17-alpine` with the repo mounted, apply legacy twice then the new migrations, run
  `extract_repeatable.py` (`apk add python3`), diff against `schemas/`, run the tests, and run the
  mutations in the same container. A busybox `diff` prints no `diff ` header lines, so grep `+++`.

## Phase 4 step 6: the company lane (2026-10-11..13)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-4-step-6-the-company-lane-2026-10-1113).)

- **A THROWAWAY DATABASE CAN TEST THE WORKER'S REAL GRANTS.** Built on the node from
  muffin-deployment's migrations (legacy, then everything after the baseline, as CI does), it has
  `ingest_rw` as a NOLOGIN role with its 120 s timeout; `alter role ingest_rw login password …`
  lets the run connect as the worker, so a missing grant fails the run instead of passing under a
  superuser. `market.currency` holds only `GBX` there: production learns codes at runtime.

## Stage 0's reader switch, and what a pending deploy changes (2026-10-16)


muffin-deployment#433 (merged, deploys with #426 and #428) and muffin-ui#137 (open until #428 is live).

- **I wrote "London's ratios are a hundred times out today" into the migration header before
  reading one.** The served values were null. Read the served value before describing it: the
  formula says what the view would do, the row says what it does.
- **The node replay of CI's migration job must apply the legacy set TWICE**, as the recipe above
  says and as I first did not. A view defined `select st.*` picks up a column a later migration
  adds only on the second pass, so a single pass shows a spurious bundle diff
  (`security_statement_current`, `st.derived_at`) that has nothing to do with the change.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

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

## The company lane's first day, and two TTM rules it exposed (2026-10-18)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-company-lanes-first-day-and-two-ttm-rules-it-exposed-2026-10-18).)

- **COMPARE TWO SIZE READINGS FROM THE SAME INSTRUMENT.** The http-cache baseline was
  `muffin_volume_bytes`, so the after-reading is that metric too (27.79 → 27.92 GB, +0.13 GB in a
  day). A `du -sb` happened to agree (27.89 GB), but agreement is luck unless both were measured the
  same way.

## Step 9: the Yahoo company family leaves the edge (2026-10-18)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#step-9-the-yahoo-company-family-leaves-the-edge-2026-10-18).)

- **A VIEW MUTATION THAT SELECTS AN UNGROUPED COLUMN NEVER APPLIES.** `create or replace` fails, so
  the replay printed `MUTATION DID NOT APPLY` and a fingerprint equal to the restored one, and the
  guard was never tested. Group by the column too (now in `muffin-schema-change`).

## Phase 5 step 2a, and a stall that was waiting for the label pass (2026-10-25)

(The day's main subject is in [database.md](database.md#phase-5-step-2a-and-a-stall-that-was-waiting-for-the-label-pass-2026-10-25).)

- **A CONTROL RUN IS WHAT SEPARATES "MY CHANGE DID THIS" FROM "RE-DERIVING DOES THIS".** The new
  function's re-derivation changed 40 stored metrics (7203.T gained `goodwill`, AAPL's FY2014
  `total_debt` moved 35.3 bn → 29.0 bn), which read as a regression. The same re-derivation with the
  current function changed them identically: those statements were derived before the mappings
  existed and never re-queued. Old and new agreed on all 5,889 rows except three currencies the old
  one left empty. Diff the two runs' results, not each run against what is stored.

## Tiingo retires, Arca stops vouching, and the statement key carries the provider (2026-10-25 evening)

(The day's main subject is in [database.md](database.md#tiingo-retires-arca-stops-vouching-and-the-statement-key-carries-the-provider-2026-10-25-evening).)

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

## Phase 5 step 4, and a week of red market-verify (2026-10-29)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#phase-5-step-4-and-a-week-of-red-market-verify-2026-10-29).)

- **Project tests run without the provider extras, by design** (the `definitions` job proves the
  code location loads without them). A stage-2 test that reaches edgartools stubs
  `sec_edgar.filings_table` with its output shape; the library tests drive the real reader.

## Building the seven decisions on Phase 5's notes (2026-11-04)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#building-the-seven-decisions-on-phase-5s-notes-2026-11-04).)

- **A PROBE OVER PRODUCTION'S RAW FILES IS THE YIELD MEASUREMENT.** The branch's library on
  `PYTHONPATH`, run in a throwaway container from the production image, in the code location's
  network namespace, with the raw volume read-only and a 1 GB memory cap. It runs the new rule over
  250 real filers in a minute, with no provider request and no write. Pass the database URL by
  name (`-e INGEST_DATABASE_URL` after exporting it on the node), never as a value.

## The calendars rebuilt, and a retraction the derivation never saw (2026-11-08)


muffin-ingest#164 rolled; the whole SEC grid re-parsed on its calendars; muffin-deployment#498, #499.

- **A REPAIR SHOWS WHERE IT DID NOT REACH ONLY IF YOU RE-RUN THE CHECK THAT MOTIVATED IT.** The
  calendars, the statement labels and the derivation's queue all read as fixed. Only #496's own
  check, run against production after the re-parse, showed the two pairs still there.
- **A MEASUREMENT TAKEN UNDER ANOTHER JOB'S WRITE LOAD SAYS NOTHING ABOUT A CHANGE.** After
  `insider_trade`'s new vacuum setting, `coverage_current` read 52.6 s during the re-parse and every
  node was slower, so I reported the vacuum had bought nothing. Quiet, the same read took 22.4 s and
  the `insider_trade` scan fell from 33.2 to 17.6 s. Check `runs` for anything in flight before
  timing, as for the backup.

## Step 10, a narrower gate, and analyst actions from Yahoo (2026-11-08 evening)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#step-10-a-narrower-gate-and-analyst-actions-from-yahoo-2026-11-08-evening).)

- **A CONFIG TEST MUST LOAD THE FILE AT THE PATH THE MAIN CONFIG INCLUDES, AND A BROKEN CONTROL IS
  WHAT PROVES IT DID.** The first `openresty -t` of the nginx edit mounted it at
  `conf.d/default.conf`, which `openresty.conf` never includes, so "before" and "after" both
  passed while testing nothing. The include path is `conf.d/muffin-cache.conf`. Run every config
  test three ways: unchanged (passes), edited (passes), deliberately broken (fails).

## Phase 6 step 3: the SEC segment lane goes live (2026-11-14)

(The day's main subject is in [dagster.md](dagster.md#phase-6-step-3-the-sec-segment-lane-goes-live-2026-11-14).)

- **A READ-ONLY DRIVE AGAINST PRODUCTION PREDICTED THE LIVE RUN ROW FOR ROW.** Before the PR, both
  stages ran through `dg.materialize` in a throwaway container on the production image, with the
  branch on `PYTHONPATH` and a `Postgres` resource whose connection turns `commit()` into
  `rollback()`. The upsert's `is distinct from` guard then counts exactly what a real run would
  change, and nothing persists. It predicted 338 rows, 270 unchanged, 68 changed, 0 retracted; the
  live runs an hour later wrote exactly that. Cheaper than a local stack, and it reaches the
  production grants and data a local run cannot.

## The SEC re-read, a row group, and the half-year repair (2026-11-14 evening)

(The day's main subject is in [dagster.md](dagster.md#the-sec-re-read-a-row-group-and-the-half-year-repair-2026-11-14-evening).)

- **READ THE CLEAN RUN BEFORE ANY MUTATION RESULT.** All seven mutants of the one-shot read CAUGHT
  while the clean test failed, because `boolean::text` renders `false`, not the `f` psql displays.
  And `replay.sh` cannot mutate a migration that a test re-reads with `\i`, because it applies the
  mutant on its own. `scripts/replay_filemut.sh` copies each mutant over the file. One mutant was
  then caught by a leftover temp table rather than by the assertion, which proves nothing; the
  migration now drops it first.

## The China reader, fixed against the edge (2026-11-15 and 11-16)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-china-reader-fixed-against-the-edge-2026-11-15-and-11-16).)

- **A DELIBERATE TOLERANCE CHANGE READS AS "UNEXPLAINED" TO A CLASSIFIER THAT DOES NOT KNOW IT.**
  CNINFO's 0.01% (SEC keeps 0.5%) unplaced 14 tables that are 0.1–0.4% short of their total, and
  they surfaced as the only unexplained partition changes until the explainer named the tolerance.
  Teach the classifier each rule you change, or "0 unexplained" stops meaning anything.
- **A MUTATION HARNESS AGES WITH THE CODE IT MUTATES.** Re-running an earlier harness after the code
  moved found its strings gone (`assert orig.count(a) == 1` failed). That is the harness working:
  write the mutations for the code as it is now, never trust a stale list.

## Reading what the readers got wrong (2026-11-22)

(The day's main subject is in [reading-reports.md](reading-reports.md#reading-what-the-readers-got-wrong-2026-11-22).)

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
- **A MUTATION THAT SURVIVES CAN MEAN THE RULE IS MORE ELABORATE THAN IT NEEDS TO BE.** The
  two-up right edge was first a chain of header labels to the table's last column. A mutation
  placing it at the cost label survived, because the reader reads only the name, revenue and cost
  columns. So the edge became one line, a gutter past the cost label. The remaining survivor (the
  edge's exact value) is equivalent anywhere from 110 to 870 pt.
- **A FIXTURE IN A RE-QUEUE TEST MUST RESPECT THE TABLE'S KEY.** `security_segment`'s key omits
  the accession, so two fixture reports with the same member, metric and period collided. The
  clean run failed on a duplicate key and every mutation read "CAUGHT" for that reason. Read the
  clean run first (this file already says so); it is the only thing that catches this.

## The regulator floors check the list's age (2026-11-23)

(The day's main subject is in [dagster.md](dagster.md#the-regulator-floors-check-the-lists-age-2026-11-23).)

- **A TEST PARAMETRISED ON THE CONSTANT IT TESTS CANNOT CATCH A CHANGE TO IT.** Setting the
  threshold to `FLOOR_DAYS` passed while the cases read `raw.LIST_MAX_AGE_DAYS`. Pinning the case to
  the property ("an hour short of a floor period is due") caught it.

## China's older reports, and a year read from the wrong line (2026-11-23)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-older-reports-and-a-year-read-from-the-wrong-line-2026-11-23).)

- **A FIXTURE'S "CORRECT" ROW MUST BE CORRECT BY THE RULE UNDER TEST.** The repair's first replay
  failed clean: the sibling meant to be a correct report was filed in 2024 with rows at 2022, a lag
  of two, so the repair rightly treated it as misdated. The first mutation run read CAUGHT for that
  reason. This file already says "read the clean run before any mutation result"; it caught this.
- **A CLAUSE THE FIXTURE NEVER NEEDS IS A CLAUSE NO MUTATION CAN TEST.** The selection's source
  filter survived its mutation because the later clauses covered for it. The case where it matters
  is a company with an SEC filing whose comparative-year rows lag two years beside a correct CNINFO
  report: without the filter, that report is re-queued as a sibling. Adding that company made the
  filter load-bearing (8 of 8 caught).

## A customer's revenue read as a total, and units drawn in pieces (2026-11-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-customers-revenue-read-as-a-total-and-units-drawn-in-pieces-2026-11-26).)

- **A COUNT'S PREDICATE IS PART OF THE NUMBER.** "Behind the parser" read 25,240 on 11-25 and 4,056
  on 11-26, and only about 7,100 reports were read in between: the first counted summaries and
  English editions, the second (the lane's own check) full reports only. Record the predicate
  beside a queue size, or two readings cannot be compared.
- **A RE-QUEUE'S YIELD IS MEASURABLE BEFORE IT IS SPENT.** The gate over held documents gives each
  population's change rate: older reports read into no rows gained 2 of 150 from the older-forms
  fix, against 15 of 250 changed among older reports with rows. Re-reading the ~10,100 no-row
  reports would have cost ~30 GB of PDF fetches for ~130 gains. Size a re-queue by population
  from the gate, not by "everything the reader touches".

## EDINET goes live, and one regulator per company (2026-11-27)

(The day's main subject is in [reading-reports.md](reading-reports.md#edinet-goes-live-and-one-regulator-per-company-2026-11-27).)

- **THE READ-ONLY BRANCH HARNESS LET A DATA-MODIFYING CTE THROUGH.** `readonly.SafePostgres`
  matched statements starting with a write verb, and `with x as (delete …) …` starts with `with`.
  The read-only connection refused it, so nothing was written, but the harness's own guard was
  blind. It now matches a write inside a CTE.
- **NEVER MOUNT OVER `/lib` IN A THROWAWAY CONTAINER.** Mounting a library checkout at `/lib`
  replaced the dynamic loader's directory, and the container failed with
  `exec …/python: no such file or directory`. Mount it at `/libsrc` and add it to `sys.path`,
  since `python -I` ignores `PYTHONPATH`.

## China's segment note (2026-11-27)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-segment-note-2026-11-27).)

- **A GATE THAT COUNTS "IT READ SOMETHING" CANNOT TELL A READ FROM LUCK.** The first note reader
  read 10 of the 88 large companies, and 4 of the 10 were wrong:
  - Qilu's split was a geographic table taken as business;
  - SF Holding's was 0.47% short;
  - Bank of China's 2024 was a subset.

  Only the gate's reconciliation column (each split's sum against its own total) showed it. Print
  the sum and the target for every split, not the count of reads.
- **A GATE'S CHILD PROCESS IMPORTS THE IMAGE'S LIBRARY UNLESS `PYTHONPATH` REACHES IT.** The parent
  ran `python -I` with the branch on `sys.path`. `cn_child` starts `python -P -m …`, which honours
  `PYTHONPATH` and nothing else, so without `-e PYTHONPATH=/libsrc` on the container the child ran
  production's reader. It failed loudly only because production's result lacked a field the
  branch's had. A gate whose child runs other code than the parent passes for the wrong reason.

## Europe's segment note (2026-11-28)

(The day's main subject is in [reading-reports.md](reading-reports.md#europes-segment-note-2026-11-28).)

- **A RULE NO DOCUMENT READS DIFFERENTLY WITHOUT IS DECORATIVE, AND THE GATE IS HOW YOU KNOW.** Ten
  rules came out of the nine-report gate; two (joining a heading broken mid-word, blanking `sin
  dato` cells) changed no report when removed, so they were deleted rather than kept "in case".
  Remove each rule in turn and re-run the gate: a rule nothing depends on is untested forever.
- **A READ-ONLY DRIVE CANNOT SEE ITS OWN STAGE 1**, because the writes it would read were
  intercepted, so stage 2 read nothing and looked like a lane with nothing due. Supply the due
  list (monkeypatch the facet's `filings`) rather than reading the empty result as a verdict.
- **A GATE OF NINE CAPTURED REPORTS SAID 8 OF 9; THE DRAIN'S FIRST READS SAID 44 OF 207.** The nine
  were chosen to cover table shapes and so had none of the common transport problems. The largest
  was pdf2htmlEX splitting words with empty spans, which a reader joining cells with spaces turns
  into `Cle an A ir`. **Gate a reader over every document production holds before draining**, not
  only over the fixtures it was written from. Version 2 (muffin-ingest#214) took the whole held set
  from 492 to 806 of 2,146 reports placing a split.
- **COUNT THE SHAPE YOU MEAN, NOT ITS ABSENCE.** "876 blocks with no `<table>`" read as 876
  positioned layouts like Novo Nordisk's. Classified, they were 221 positioned, 706 mixed
  (single-segment prose, tables tagged as bare text, `div` layouts), and the rest. The first number
  would have sized a reader for four times its yield.

## What the edge held, and a stale page that deleted quarters (2026-12-05)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#what-the-edge-held-and-a-stale-page-that-deleted-quarters-2026-12-05).)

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

## The note readers keep every table, and a read table's other lines (2026-12-07 to 12-12)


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
- **REUSE THE GATE'S BASE SIDE AND SHARD THE BRANCH SIDE.** The base is the running image, so its
  output stands while only the branch side is re-run, in three containers (`gate_shard.py`, shard
  `n % 3`): about 25 minutes for 29,688 reports instead of two hours.
- **A FORMATTER RUN BETWEEN TWO TEXT REPLACEMENTS SILENTLY VOIDS THE SECOND.** A test kept its old
  fixture after `ruff format` reflowed a line that a later replacement targeted, and it failed for a
  reason that had nothing to do with the rule. Re-read a test body after formatting.

## A year taken from a coincidence, and the gates that found it (2026-12-12)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-year-taken-from-a-coincidence-and-the-gates-that-found-it-2026-12-12).)

- **A GATE THAT COUNTS SPLITS GAINED AND LOST CALLED 7,000 CHANGED FACTS CLEAN.** #244's first gate
  over 25,991 EDINET reports read 1 split gained and 1 lost. Meanwhile 5,317 facts changed their
  period type or year, and a change of type shows as one fact gone and another added, which no
  year-move count sees. Pair them inside each report and judge each date by the filer's other
  reports, as for any year move: 1,856 new dates corroborated against 52 old. That is
  `note_gate_dating.py` in `dagster-pipeline-local-test`. **The 52 were the finding.**

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

(The day's main subject is in [reading-reports.md](reading-reports.md#taiwans-first-rows-a-classification-past-its-ceiling-and-a-worker-that-writes-only-its-lanes-tables-2026-12-1419).)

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

## The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-reader-gap-fixes-and-four-ways-a-gate-misleads-2026-12-2021).)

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

## India's single segments, standalone results, and a registry that refused a manifest (2026-12-22 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#indias-single-segments-standalone-results-and-a-registry-that-refused-a-manifest-2026-12-22-evening).)

- **A GATE HARNESS THAT SORTS FACT ROWS CAN CRASH ON A TIE.** Two rows equal up to `parent_member`
  compare `None` with a string, and the document is recorded as an error on both sides: 66 DART
  documents in this gate, which read cleanly in production. Sort by text
  (`key=lambda r: [str(x) for x in r]`); the example harness does now.

## Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)

(The day's main subject is in [business-lines.md](business-lines.md#koreas-banks-korean-share-classes-and-a-roll-that-failed-queued-runs-2026-12-23).)

- **"THE FIRST OF EQUALLY RANKED TOTALS" MAKES A TRIMMED FIXTURE ORDER-SENSITIVE.** In DART every
  fact carries a qualifier, so the plain-target set holds the column and elimination facts too,
  and document order decides. Woori's trimmed fixture reconciled by accident until the fixtures
  were re-trimmed in each context's first-use order; then it failed, as production did.

## China's brokers and older forms, Japan's US GAAP notes, and what two gates found (2026-12-23)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-brokers-and-older-forms-japans-us-gaap-notes-and-what-two-gates-found-2026-12-23).)

- **A GATE OVER THE DOCUMENTS A FIX WAS WRITTEN FOR CANNOT SEE WHAT IT DOES TO THE REST.** The CNINFO
  branch passed its 1,198 targeted reports (brokers, the large gaps, controls) with every removal a
  correction. A gate over 971 random reports then found three regressions: a rule written from 中国
  石化 opened 海汽集团's table on its change columns, a split 「分行业或」 label stopped 北京医疗's
  older forms, and 江西铜业's regions belonged to the older forms. Gate every reader change over a
  random sample as well.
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
- **THE BASH TOOL DECODES `\uXXXX` IN WHAT I WRITE**, so a mutation pattern written with an escape
  matched nothing and every mutant "passed". Build such strings by concatenation, and have the
  harness print how many times its pattern was found.
- **A MUTATION HARNESS THAT CRASHES MUST RESTORE THE FILE**: put the restore in `finally`.

## Japan's banks, Fujifilm's two table shapes, and four versions of one bound (2026-12-23 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#japans-banks-fujifilms-two-table-shapes-and-four-versions-of-one-bound-2026-12-23-evening).)

- **"GAINED 173, LOST 0" WAS TRUE OF EVERY VERSION, AND THREE OF THE FOUR LOST DATA.** The gate's
  headline counts reports with a revenue split. Beneath it, in turn:
  - bounding every anchor to the table's stated year unplaced 1,453 segment figures in 289 reports;
  - the narrower bound still unplaced six regional banks' profit and assets;
  - the pass that restored the banks dropped Sansan's GAAP operating profit.

  **Read what left, by value, for every report**, not the split count. `early.py` does it in a second
  over a finished or half-finished gate, and re-running the reader on only the ~30 affected reports
  takes seconds against the full gate's 20 minutes.
- **A PASS WRITTEN FOR 300 FIGURES MOVED 72,485.** Reading every table against the segment totals was
  meant for six banks and placed profit, assets, capex and depreciation in 3,142 reports. It was
  right (about 1,120 of 1,136 sampled groups equal the filing's own segment total for that metric and
  year), but the size was only noticed because the gate's `to_placed` line was read. Read the moves
  that look like improvements too.
- **A TARGETED CHECK MUST WRITE THE GATE'S OWN ROW FORMAT.** Mine wrote values as text, so nothing
  compared equal: 29 reports looked gutted, and "nothing unplaced" was just as meaningless.

## A segment split reads the column that adds up (2026-12-24)

(The day's main subject is in [business-lines.md](business-lines.md#a-segment-split-reads-the-column-that-adds-up-2026-12-24).)

- **THE NODE IS THE SLOW PLACE TO RUN A GATE.** Four processes there, beside production's runs, had
  not finished 50 of 965 files in five minutes. This machine read all 18 GB in about 45 minutes, a
  gigabyte at a time (`xbrl_gate.sh` in `dagster-pipeline-local-test`).
- **AN END MARKER LEFT BY AN EARLIER RUN READS AS THIS RUN'S END.** A gate's monitor matched `DONE` in the
  log of the night before and reported a gate finished that was at 15%. Clear the marker at launch, or
  wait on the processes.
- **A CASE ADDED FOR A MUTATION PROVES NOTHING UNTIL THE MUTATION IS RUN.** #624 claimed seven mutations
  caught; the seventh was not. The function retracts stray links before it adds the right ones, so the
  case I had added ended the same under both rules. What the condition protects is a VALID link and its
  copied filings, which the mutant drops and remakes on every run.
- **A PROBE THAT BORROWS THE CODE LOCATION'S NETWORK LOSES IT AT THE NEXT ROLL.** `--network container:<id>`
  points at a container the roll replaces, and every request then fails as "name resolution".

## Hong Kong's reader, and a worker that ran out of memory (2026-12-24 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#hong-kongs-reader-and-a-worker-that-ran-out-of-memory-2026-12-24-evening).)

- **ONE DATABASE FOR ALL MUTANTS OF A ROW-WRITING MIGRATION PROVES NOTHING AFTER THE FIRST.** Four of
  six read CAUGHT for the first mutant's leftover row; only `RESTORE FAILED` on the last line said so.
  `replay_rows.sh` gives each its own copy.
- **CHECK WHICH COPY OF A LIBRARY A GATE IMPORTS.** A folder nested one level too deep became a
  namespace package, and the installed (older) library won: 68 "lost" reports that were not. Print
  `module.__file__` before reading a gate's result.
- **TWO REFERENCE SETS OF 452 REPORTS PASSED A CHANGE THAT BROKE CK HUTCHISON AND BANK OF EAST ASIA.** The
  sets were chosen for the reader's misses, so they hold few companies that already read well. Read every
  stored document with both versions before shipping, and read each loss.

## Half a percent is a whole line, and a year end that was a signing date (2026-12-24 night)


muffin-ingest#296 and #297, muffin-deployment#628 and #629. Record: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*) and the Hong Kong
spec's *As built*.

- **MEASURE THE FILINGS THAT SHOULD NOT CHANGE.** 1,643 of the 3,598 were such a control, and they are
  what refused the broad version above.
- **THREE FULL READS FOUND TEN COMPANIES TWO REFERENCE SETS HAD PASSED**, one read per fix: Rusal, CLP,
  VTech, Guotai Junan, IMAX China, XD, Yongda, Yuexiu Property and others. Each fix was right for its
  company and touched a rule others stood on. Read everything held after EVERY change to a shared rule,
  and compare the FIGURES, not the axis and date they are filed under: keyed on those, a corrected date
  reads as a loss.
- **AN ERROR IN ONE REPORT LOOKS LIKE A SPLIT LOST.** Three of Yuexiu's reports raised, and the
  comparison said `LOST`. The gate counts errors apart; read that number first.
- **WHEN A TEST HARNESS CHANGES, ITS FIRST RESULT IS ABOUT THE HARNESS.** Passing the publication date
  in from the file name failed on every file named otherwise, and "193 of 209 lost" was the harness.

## A split that added up and was wrong, and a rule no report needed (2026-12-25)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-split-that-added-up-and-was-wrong-and-a-rule-no-report-needed-2026-12-25).)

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

## Two hourly jobs, one slot, and three savings that were cache (2026-12-25)

(The day's main subject is in [database.md](database.md#two-hourly-jobs-one-slot-and-three-savings-that-were-cache-2026-12-25).)

- **MEASURE A SAVING ON A RANDOM DRAW.** Sixteen reports from an ordered folder said 43%; 300 at random
  said 16%.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **208 REFERENCE REPORTS PASSED WHAT 4,300 DID NOT**, again: an equity statement read as a split (MTR 2010) and
  titles taken for part of a name (`Investments Australia`, already in production).
- **EVERY CHANGE TO HOW A HEADER IS READ NEEDED THE WHOLE COMPARISON AGAIN: SIX ROUNDS.** Each round's fix was
  right for its company and wrong for one no test held. What made it bearable: save the production side once
  (`OLD=`), re-read only what differed first (`ONLY=`), then everything.
- **CHECK THE LISTING BEFORE CALLING A REGRESSION.** Mine matched renamed lines by value, so two lines of zero
  swapped names on paper and a dozen companies looked wrong that were not.

## Four readers in one evening, and what only an outside figure can show (2026-12-26, night)

(The day's main subject is in [reading-reports.md](reading-reports.md#four-readers-in-one-evening-and-what-only-an-outside-figure-can-show-2026-12-26-night).)

- **EACH RULE WAS RIGHT FOR ITS COMPANY, AND ONLY THE COMPARISON OVER EVERYTHING SHOWED WHAT IT BROKE.** Six
  rounds for Hong Kong. To check a late change cheaply, find in the SAVED results which reports hold the shape
  it touches (2 of 5,000), instead of reading all of them again.
- **A RULE THE TESTS CANNOT CATCH MAY DO NOTHING.** Removing one changed none of 239 reports, so it went.
- **RUN THE WHOLE SCHEMA SUITE, NOT THE NEW TEST.** Two older tests failed in CI for a rule added: one re-runs
  an old migration, one counts rows.
- **A FIXTURE COPIED WITHOUT ITS NEIGHBOURS MAKES EVERY FAULT "CAUGHT".** The clean copy failed too. Read the
  clean run first, a sixth time.

## China held against its own key figures, and companies no registry reached (2026-12-27)


muffin-ingest#313 to #316, muffin-deployment#649. Note:
`docs/deferred/2026-12-26-china-s-reports-by-year-unit-and-layout.md`.

- **READ EVERY CHANGE THE COUNTS CALL "OTHER".** "No correct split lost, 278 put right" was true while two power
  companies were being divided by a thousand and two lists of customers were read as products. All four sat
  among 40 lines nobody had to classify.
- **KEEP WHAT STANDS BEFORE THE LAST RULE.** Three changes to that rule each cost a re-read of the same
  reports. The comparison now saves the figures as they were before it, so the next change is a computation.
- **A COMPARISON ON THE NODE SLOWS THE PRICE NIGHT.** Six containers took its runs from ~90 to 167-192
  seconds. This computer reads a Chinese report in about a second against 4.5 there, so the files are fetched
  160 at a time and read here (`cninfo_gate_here.py` in `dagster-pipeline-local-test`).
- **A COMPANY'S NAME WRITTEN FROM MEMORY WAS WRONG THREE TIMES** in comments (山东钢铁 as 华能国际). Look the
  code up in the database.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **CHECK WHAT RECORDS A THING BEFORE SAYING NOTHING DOES.** I told the user that night's data check would fail because
  the new job recorded nothing; the function it calls still did.
- **RUN A LEARNING QUERY ON PRODUCTION'S ROWS, INTO A TEMPORARY TABLE, BEFORE SHIPPING IT.** The tests passed. On the
  real tables it timed out (a lookup function per row, 100 s), then named Vale (a count in thousands) and Bradesco (a
  filing that counts one of two share classes) as receipts. Functions can be created in `pg_temp` for this, so nothing
  is written.
- **LIST WHAT MOVED AWAY FROM THE OUTSIDE FIGURE, NOT ONLY WHAT MOVED TOWARDS IT.** The re-read that put thousands of SEC
  figures right had also doubled T-Mobile's current debt and given Texas Roadhouse its partners' profit. Both came from
  changes made the same day, and both sat in a list of 90 names nobody had asked for yet.
- **A TEST'S STAND-IN DATABASE THAT ANSWERS BY TABLE NAME ANSWERS THE NEXT QUERY ON THAT TABLE TOO.** #330's new query
  got the answer meant for another one, and every lane test failed in CI. I had run the library's tests and not the
  lanes'. Run both, whatever the change touches.

## Nine more European countries, and what a revenue note adds (2026-12-29)

(The day's main subject is in [reading-reports.md](reading-reports.md#nine-more-european-countries-and-what-a-revenue-note-adds-2026-12-29).)

- **EACH ROUND'S FIX BROKE ONE COMPANY NO TEST HELD, SEVEN ROUNDS LONG.** What kept it honest was a list, after each full
  read, of every split LOST and every split CHANGED, read by name. "975 gained, 5 lost" named Mapfre; "28 changed" held
  Orange's `Activités poursuivies Totem`.
- **MY OWN READING SCRIPT JOINED TWO LISTS THE READER KEEPS APART**, and a company looked as if it were served twice its
  revenue. Look at only the first list (`partition_id = 1`), as the app does.
- **"NO TEST FAILS WITHOUT IT" DOES NOT MEAN "NOTHING NEEDS IT".** A fault run missed three rules, so I took them out.
  Two were indeed unneeded. The third cost 42 splits (Securitas' services, Campari's brands, Legrand). Take a rule out
  only after reading everything held without it; and where it is needed, the real report it breaks shows what the test
  has to look like, which three invented ones had not.

## Read and not shown, and a symbol asked again under the same wrong name (2026-12-30)

(The day's main subject is in [business-lines.md](business-lines.md#read-and-not-shown-and-a-symbol-asked-again-under-the-same-wrong-name-2026-12-30).)

- **IN A TEST, `string_agg(a || b)` DROPS THE ROW WHERE `b` IS EMPTY**, so the fault it should catch shows as nothing.
  Coalesce every part. Two of ten faults passed for that and for a nested line named like a larger one.

## Tables printed as running text, and three rules in the wrong order (2026-12-30, evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#tables-printed-as-running-text-and-three-rules-in-the-wrong-order-2026-12-30-evening).)

- **A RULE THAT MENDS ONE REPORT AND BREAKS THREE IS DROPPED THE SAME MINUTE.** Re-read the reports that changed last
  time first (33 of them, under a minute); only a version that passes those is worth twelve minutes on all.
- **CUTTING A TEST REPORT OVERWROTE ONE OF THE SAME NAME** (Sandvik's). `git status` before running the tests showed
  it. Look at the folder first.

## A split of no size of the company's, and a laptop that shut itself down (2026-12-30, night)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-split-of-no-size-of-the-companys-and-a-laptop-that-shut-itself-down-2026-12-30-night).)

- **AFTER A NARROW CHANGE, READ THE REPORTS THAT HOLD ITS WORDS, NOT ALL OF THEM.** The saved results say which: 43, then
  26 of 3,829. The second list caught BAE's `Kingdom of Saudi Arabia`, refused by a rule meant for `Kingdom Rest of`.

## Running an OpenSandbox server locally


- **`docker run -d -p 8080:8080 -v /var/run/docker.sock:/var/run/docker.sock opensandbox/server:latest`.**
  Docker Hub, tags through `v0.2.2`. This is the same image `muffin-deployment/stack/docker-compose.yaml`
  deploys.
- **`ghcr.io/alibaba/opensandbox/server:latest` does not exist** — it returns `denied: denied`. That path
  is in [muffin-agent/README.md](../../muffin-agent/README.md) § "Start OpenSandbox" and is wrong; the Swarm
  stack has always used the Docker Hub one.
- Alternative with no image at all: `pip install opensandbox-server`, then
  `opensandbox-server init-config ~/.sandbox.toml --example docker` and `opensandbox-server`. It still
  spawns sandbox containers through `docker.sock`. On macOS this needs
  `OPENSANDBOX_USE_SERVER_PROXY=false` on the *client*, because a host-native server cannot reach a
  container's bridge IP through Docker Desktop's VM — the sandbox is only reachable on its published
  port. In the Swarm deployment the server is itself a container, so proxy mode (the default) is correct.
- **`docker manifest inspect` is not a valid availability check.** It fails with "unsupported manifest
  media type" on any OCI-format image, which reads as "missing" and is not. Use `docker pull`.

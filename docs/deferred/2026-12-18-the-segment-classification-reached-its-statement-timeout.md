# The segment classification reached its statement timeout once

Status: **fixed, deployed 2026-12-18 23:20** (muffin-deployment#600); closes after a week of runs under 60 s.

**Why.** `security_classification` (run `4caadf65`, 2026-12-17 05:44 UTC) failed with
`QueryCanceled: canceling statement due to statement timeout`, in the statement that picks each
security's latest annual period and its mapped members (`market.derive_segment_classification`).
`ingest_rw` carries a 120 s statement timeout.

The runs either side succeeded, but slowly: 2 minutes on 12-18, 10 minutes on 12-16. The function
reads `security_segment`, which grows with every regulator's drain (EDINET, ESEF, CNINFO, and MOPS
next).

This is the same walk toward a ceiling that took `refresh_segment_spine` past the 8 s RPC limit on
2026-09-23 (CLAUDE.md: "a number trending toward a hard limit gets an alert, or the limit goes").

**What to do.**
1. Time the statement on production in a rolled-back transaction as `ingest_rw`, warm and cold.
2. If it is near 120 s, read its plan. The `latest` CTE groups the whole of `security_segment` by
   security, axis and metric; the segment spine already holds that answer at a bounded size.
3. Or run the step under a longer `statement_timeout`, as pg_cron samples do, and say why.

**Done when** the statement's slowest run in a week is under half its timeout, or the timeout is
raised with its reason recorded.

## Measured and fixed (2026-12-18)

- **Timed on production** as `ingest_rw`, rolled back: 61.1 s and 62.7 s, so the cost is not a
  cold cache. Under EXPLAIN ANALYZE, 73.4 s:
  - `latest`: 48.9 s. It read all 1,197,328 partition-1 annual rows (of 4.67 M) through an index,
    for 34,530 groups;
  - `chosen`: 23.1 s, one primary-key probe for each of 42,796 spine members;
  - everything else: under a second.
- **The cause.** An axis is chosen only where it holds a member mapped to a concept with a node.
  24,242 of the 24,461 candidate groups held none, so only 213 (security, metric) choices survived.
- **The fix** (`20261218230000_the_classification_reads_only_the_axes_it_can_choose.sql`): a
  `mapped` CTE over the spine names the (security, axis) pairs holding a mapped member, and
  `latest` and `candidate` start from it.
  - Rolled back on production: **3.6 s against 77.9 s**, and the same 182 `security_taxonomy`
    rows, byte for byte.
  - Guarded by `the-classification-reads-only-the-axes-it-can-choose.sql`, which counts the
    `security_segment` rows the function reads (`pg_stat_xact_user_tables`). The new definition
    reads under 100 against the old one's 14,420. All four mutations were caught: the old
    definition, either half alone, and the pairs taken without their node.
- **Deployed** 2026-12-18 (muffin-deployment#600, f46ebc1). Re-timed on production as `ingest_rw`,
  rolled back: **3.8 s**, writing the same 181 rows. Dagster was not restarted. Check the daily
  `security_classification` run times until 2026-12-25 before closing.
- **First scheduled run on the fix:** `security_classification` step durations: 12-16 83 s, 12-17
  failed (timeout), 12-18 76 s, **12-19 6 s** (run `cf062178`).

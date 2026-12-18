# The segment classification reached its statement timeout once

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

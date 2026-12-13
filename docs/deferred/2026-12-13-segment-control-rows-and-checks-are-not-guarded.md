# Segment control rows are writable by the worker, and four lanes' queues raise no alert

Created 2026-12-13 · Found writing Phase 6c step 9's docs (muffin-deployment#596,
muffin-ingest#256) · Status: **open**

## Why

Two guards stop short of what their own rules say.

1. **The worker can rewrite its own instructions.** Migration 207 revoked DML on `ingest`'s control
   tables from `ingest_rw` because "a guard the guarded party can walk around is documentation".
   `market` still grants `ingest_rw` DML by default on every new table (CLAUDE.md, 2026-10-04). On
   2026-12-13 only `filing_form`, `segment_total_concept` and `segment_note_rule` had it revoked.
   These are still writable by the worker:
   - `disclosure_source` and `disclosure_coverage`;
   - `segment_parser`, so a lane could raise its own version and stamp old reads as current;
   - `segment_axis`, `segment_member`, `segment_member_class`, `segment_concept`,
     `segment_alias` and `xbrl_concept`.
2. **Four lanes' completeness checks never alert.** SEC's and EDINET's `every_…_was_read` report
   a never-read filing as an ERROR, which `muffin-dagster-check-regressed` sees. CNINFO's, DART's,
   NSE's and ESEF's report everything as a WARN, so a stopped queue there is silent. EDINET was
   moved to ERROR on 2026-12-04 after its new filers' history waited a week unseen.

## Measured

- **Grants:** `has_table_privilege('ingest_rw', 'market.<t>', 'insert')`, 2026-12-13.
- **Which tables the lanes actually write: not settled.** `pg_stat_statements` had evicted entries
  39,817 times since 2026-07-20, and it held no write by `ingest_rw` to `security_filer`, which the
  registries do write. So an absent row there proves nothing. The lanes write `security_filer`,
  `security_filing`, `security_segment` and `segment_note_table` (code), and call SQL functions
  that may write others.

## What to do

1. **List every write target** of muffin-ingest from the code: `writers.*` calls, raw SQL and the
   market functions the lanes call, with each function's security mode.
2. **Revoke DML from `ingest_rw`** on every control table no lane writes, derived as migration 207
   does rather than listed. Add a guard test asserting `ingest_rw` cannot write them.
3. **Raise never-read to ERROR** for CNINFO, DART, NSE and ESEF, as EDINET's: a report never read
   past its lane's own grace period. First measure each queue's steady never-read count on
   production, so the rule does not fire on a known backlog. CNINFO's count includes reports its
   reader never takes, such as summaries and English editions.

## Done when

`ingest_rw` cannot write any segment control table, a test proves it, and a stopped CNINFO, DART,
NSE or ESEF queue raises the check-regressed alert, without the alert firing on today's data.

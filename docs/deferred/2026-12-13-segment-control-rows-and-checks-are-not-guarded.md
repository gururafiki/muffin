# Segment control rows are writable by the worker, and four lanes' queues raise no alert

Created 2026-12-13 · Found writing Phase 6c step 9's docs (muffin-deployment#596,
muffin-ingest#256) · Status: **closed 2026-12-20** (muffin-deployment#602, muffin-ingest#261)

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

## Built (2026-12-19)

**The user's decision: deny by default.** The worker writes only what a migration grants it.

1. **muffin-deployment#602.** `market.worker_writes()` names the 46 tables the lanes write. Every
   other write is revoked from `ingest_rw`, along with the default privilege that granted it every
   new `market` table, which was legacy 206's. The list was enumerated from:
   - the writer calls (an AST pass) and the I/O manager's asset tables;
   - raw SQL and N-PORT's lookups;
   - the invoker functions and the one invoker trigger the worker reaches;
   - a cross-check against `pg_stat_statements` and production's write counts.

   Rolled back on production: all 46 writable, 16 control and edge tables refused, writable tables
   153 -> 46. The guard test proves the matrix, the control tables and a newly created table.
   Four mutations caught.
2. **muffin-ingest#261.** CNINFO's, DART's, NSE's and ESEF's read checks report a never-read report
   as an ERROR, as EDINET's does, and run daily in `segment_read_checks`. On 2026-12-19 each had
   `never_read` 0, so nothing fires on today's data. MOPS joins once `mops` is enabled.

**After the deploy:** watch the next run of every lane for `permission denied`. A lane writing a
table the list missed fails loudly on its first write; the fix is a row in `worker_writes()` and
its grant.

## Deployed (2026-12-19)

- **#602 deployed at 12:11 UTC.** On production: the migration is applied; `worker_writes()`
  lists 46 tables and `ingest_rw` can write exactly those 46; `segment_parser` is refused; the
  default privilege on `market` tables gives `ingest_rw` read only. The Dagster services kept
  their 12:05 start times, so the deploy restarted nothing.
- **#261 rolled at 12:05.** The roll killed a MOPS drain run and a `sec_filers` run, which were
  re-executed (`1d40ff35`, `8b5496ed`).
- **First runs after the change:** the SEC filer wave and the MOPS drain carried on with no
  `permission denied`: 15 runs watched from 12:12 to 12:45, all SUCCESS.
- **First scheduled `segment_read_checks`** (16:20, run `5c72d324`): `never_read` 0 for all four
  lanes, so no ERROR. DART and NSE passed. CNINFO and ESEF failed as WARNs on reports behind the
  parser (1,036 at CNINFO version 25 and 993 at ESEF version 11, both re-reads still draining),
  which no alert reads.

## Closed (2026-12-20)

- **No `permission denied` in 493 Dagster runs** created after the 12:11 deploy (63,277 events
  searched, every lane: the 00:00 price night, the 03:30 company lane, 132 EDINET runs, the SEC
  history pass and the MOPS drain), none in `market.refresh_run`, and none from the worker in the
  database log. The one failed run since was an SEC chunk killed by the 18:14 roll.
- The first scheduled `segment_read_checks` (12-19 16:20) raised no ERROR: `never_read` 0 for all
  four lanes.

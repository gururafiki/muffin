# A new filer's history waits for an operator

Created 2026-12-04 · Found during the Phase 6c step 5 check-in · Status: **decided 2026-12-04 (the user): A; built and rolled (muffin-ingest#226, 23:04 UTC). Close when a Monday's histories drain by themselves and the 16:10 check has run**

## Why

On Monday 2026-11-30 the weekly EDINET registry (`edinet_code_list`, 08:35 UTC) mapped **297 new
filers**, and their ten-year histories were filed into `security_filing` that day: **2,060 annual
reports over 221 filers**. Only 7 of the 297 securities are fund holdings, so they almost certainly
came from the weekly promotion waves (unconfirmed: the probe-to-listing join matched none of them).

`edinet_reports_due` ran two waves (14:30 and 16:00), then skipped every tick until 12-04:

> {reports} reports are due, more than 1000, and none was filed in the last 14 days: a history is a
> paced backfill

That rule (`MAX_DUE_PER_TICK`) was written for the first ten-year load, which was an operator's
backfill. Promotion makes a new filer's history a **weekly** event, so each Monday strands the
histories of that week's Japanese promotions until someone launches a backfill.

Nothing reported it:
- `every_edinet_report_was_read` runs only when `edinet_segment` materialises, and nothing
  materialised it after 11-30. Its last evaluation (11-30 16:00) passed, because the reports were
  under 7 days old.
- It is a WARN on purpose while the first history drained, and its docstring says it becomes an
  ERROR once that history is read, which happened on 2026-11-29 (EDINET version 5). The change was
  never made.

DART does not have this problem: a filer never collected is due on every floor day, and its 171 new
filers' 1,162 reports (filed 12-01) drain at ~400 a day.

Recovered by hand on 2026-12-04: backfill `jiknfeii`, the 23 aligned grid chunks holding the 221
filers (new filers are appended to the end of the grid, so the chunks are nearly contiguous).

## Options

- **A. The sensor drains a history in bounded waves (recommended).** Above `MAX_DUE_PER_TICK`, a
  tick requests the recent reports' chunks and up to N history chunks (N ~ 5, about 50 filers and
  450 reports, under an hour on the `edinet` pool). It waits for the wave to finish, as it already
  does. A weekly promotion's history then drains on its own within a day, and a parser-version bump
  (18,000+ reports) drains in about two days with no operator. The check runs daily (in the
  `edinet_days` job too) and becomes an ERROR.
- **B. Keep the operator backfill, and make it visible.** The check runs daily and becomes an
  ERROR, so the alert fires a week after each Monday, and someone launches the backfill each time.
  This is a weekly chore by design.
- **C. A Monday schedule after the registry** that backfills the chunks holding new filers. This
  works for promotions, but a version bump still needs a hand.

## Built (2026-12-04)

muffin-ingest#226, rolled 23:04 UTC.
- `plan_wave`: above the cap, the recent chunks plus 5 history chunks a wave, the history at
  priority -1.
- The check is an ERROR for a report never read past 7 days, a WARN for one behind the parser.
- It runs daily from `edinet_read_check` at 16:10 UTC.

Six mutations each fail a test. First dry run after the roll: the sensor waits for the old
sensor's wave, as designed. Still to see:
- the first history wave at -1 (version 6 left every held report behind the parser);
- the first 16:10 check;
- the Monday 12-07 registry's new filers draining by themselves.

## Seen 2026-12-05

- All 23,937 EDINET annual reports read at version 6: 0 never read, 0 behind the parser.
- The first wave (23:29): 3 recent chunks at priority 0 (started within 6 minutes) and 5 history
  chunks at -1. Those queued behind `jiknfeii` and `cptkfitl`, which share -1 and were created
  earlier, and ran 07:58-08:00. The sensor waited on them all night and then found nothing due.
- A history wave at -1 therefore holds the next wave, recent reports included, for as long as the
  -1 queue is busy. Overnight that was 8.5 hours, behind the hand backfills.

Still to see: the first 16:10 check, and Monday 12-07's new filers.

## Done when

A Japanese filer mapped by the registry has its history read without an operator, and a stalled
EDINET queue turns the check red within a week.

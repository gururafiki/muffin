# A PDF CNINFO no longer serves stops its run

Created 2026-12-04 · Found during the Phase 6c check-in · Status: **done: both PDFs marked `unreachable` (12-06 and 12-07), the check green since**

## Why

`every_cninfo_report_was_read` has failed since about 12-01: 13 full reports never read (4
securities), and 46 behind the parser (stamped version 0 by one of the CNINFO re-queue migrations
of 11-26 to 11-29, waiting for a re-read). All are Shanghai reports from 2002-2018.

They are stuck behind two documents that CNINFO's static host no longer serves:

| URL | What the origin answers (from the node, direct) |
|---|---|
| `finalpage/2003-08-29/12389161.PDF` | its own **504** after ~31 s, an HTML body |
| `finalpage/2002-02-26/544636.PDF` | its own **504** after ~31 s |
| `finalpage/2002-03-27/544999.PDF` (a control) | **404**, read as an absence |

`providers/cninfo.py` treats every status other than 200 and 404 as `CninfoRefused`. Stage 1 then
stops the run and leaves the rest `unasked`, which is right for a provider incident. For a document
that fails on every visit, it is a permanent head-of-line block. The floor logged
`CNINFO refused us (… 12389161.PDF: HTTP 504); 0 searches and 5 reports unasked` on 12-03 and 12-04,
and the same for 544636.PDF on 12-01 and 12-02.

Nothing in our proxy contributes: http-cache's `proxy_read_timeout` for `/cninfo-static/` is 120 s,
and the origin gives up at 31 s.

## Options

- **A. Skip a document's 5xx and keep going; mark a document dead after 5xx on 3 separate days
  (recommended).**
  - Stage 1 records the 5xx as the document's outcome (raw keeps it) and goes on to the next one.
  - The run still stops after 3 consecutive 5xx, so an outage stops it as today.
  - Stage 2 stamps a report whose raw holds a 5xx on 3 different days as read with no rows, counted
    `unreachable`, so the check can pass. A parser bump never re-fetches a read report, so a
    document CNINFO serves again later stays unread unless an operator names it in `reread`.
- **B. Skip and continue only.** This clears the 59 blocked reports, but the two dead documents stay
  "never read" for good, so the check stays red on 2.
- **C. Treat the static host's 504 as an absence at once.** This is simplest, but a CNINFO incident
  would then mark every report it touched as read with nothing in it, which is the edge defect this
  provider module was written against.

## Built (2026-12-04)

muffin-ingest#227, rolled 23:04 UTC.
- A report's 5xx is kept as that day's `report_error` row (accession `<url>@<day>`, body and
  status whole), and the run goes on.
- Three server errors in a row still stop the run, as does any 403 or 429.
- Stage 2 stamps a report that answered 5xx on 3 separate days as `unreachable`, retracting
  nothing.

Live the same evening, at priority 0 before the price night:
- `zmkkzxbk` ran the two chunks holding the PDFs: `report_server_error` 2, `report_answered`
  27, `report_unasked` 0; stage 2 read 27 (59 rows), the 2 PDFs `not_held`, day 1 of 3.
- `pmbamoth` ran the three neighbouring chunks (148, 166, 167): 30 reports read, 88 rows, no
  server error.

After both, only the two dead PDFs are unread. Each chunk holds ten filers with their own floor
days, so it is visited about one day in three (the logs show 12-01, 12-03 and 12-04). Expect both
PDFs marked `unreachable` by about 12-14, and the check green from then.

## Seen 2026-12-05

The 07:35 floor (56 runs, 1,400 filers) asked both PDFs again: `report_server_error` 2 (day 2 of 3),
`report_unasked` 0, `cninfo_segment` `not_held` 2. The check at 07:36 reads `never_read` 2,
`behind_the_parser` 0: only the two PDFs.

## Seen 2026-12-06

The 07:35 floor (50 runs, 1,227 filers) asked `12389161.PDF` (2003-08-29) a third time:
`report_server_error` 1, and stage 2 stamped it `unreachable` at 08:01 (parser version 20, no rows).
`544636.PDF` (2002-02-26) was not asked, because its chunk was not due; it stands at day 2 of 3. The
check at 08:10 reads `never_read` 1, `behind_the_parser` 0. It turns green when that chunk is next
visited.

## Seen 2026-12-12

`544636.PDF` (2002-02-26) was stamped `unreachable` on 2026-12-07 at 08:03 (parser version 20, no
rows), at its chunk's next visit. `every_cninfo_report_was_read` has passed on every floor since
(last read 12-12 07:36).

## Done when

No document blocks its chunk, the 59 reports are read, and the check passes or names only reports
that are genuinely new.

# SEC stopped publishing its daily form index on 2026-12-07

**Status: decided 2026-12-13 ("Quarterly full index"); built in muffin-ingest#251.**

## What happened

`raw_sec_daily_index` (muffin-ingest `defs/sec/raw.py`) has reported "SEC has not published <day>
yet" for every weekday since Monday 2026-12-07. It re-asks each day once a day and claims nothing
(muffin-ingest#172's rule for an unpublished day), so every run reads SUCCESS. The ERROR check
`every_business_day_has_an_index` failed at 2026-12-13 11:01 UTC, once 12-07 was old enough to be
due, listing 12-07 to 12-11. Grafana's `muffin-dagster-check-regressed` has fired since 11:30.

**Measured 2026-12-13 ~13:00 UTC, through http-cache (bypassed) and directly from the node, with
the same answers:**

- `daily-index/2026/QTR4/index.json` ends its `form.<yyyymmdd>.idx` entries at **2026-12-04**.
- For 12-10 and 12-11 it lists only `company.<date>.idx` and a new `index.<date>.json`, written at
  22:07–22:08 UTC on the day. On 12-10 at 17:14 it also re-published `index.20261201.json` to
  `index.20261204.json`. 12-07, 12-08 and 12-09 have no daily file of any kind.
- `form.20261210.idx`, `form.20261211.idx`, `master.20261210.idx` and `form.20261210.idx.gz` all
  answer 403, which is SEC's answer for a file that does not exist.
- The daily `index.<date>.json` is a JSON list, one object per filing: `cik`, `companyName`,
  `formType`, `dateFiled` (`yyyymmdd`), `fileName`, `url`. 12-10 holds 3,413 filings.
- The daily `company.<date>.idx` carries the same fields as `form.idx`, with company name first.
- The quarterly `full-index/2026/QTR4/form.idx` (35.8 MB, last modified 2026-12-12 08:52 GMT) does
  carry every day: 12-07 4,083 filings, 12-08 3,687, 12-09 3,488, 12-10 3,309, 12-11 4,010.

## What it stops

The lane only recognises `form.<date>.idx` (`sec_index._LISTED`), so:

- **Form 4:** `raw_sec_form4` and `sec_form4_trade` skip on the index, so no insider trade filed
  since 12-04 is collected.
- **SEC filer triggers:** the filer lane's due rule and its filing triggers read the index, so a 10-K
  or 10-Q filed since 12-04 waits for the filer's 30-day floor instead of arriving the next day.

## The trap in the obvious fix

`classify_day` calls a weekday a holiday once a LATER day is listed. If `index.<date>.json` or
`company.<date>.idx` is recognised as a listing, 12-10 becomes "listed" and 12-07 to 12-09, which
have no daily file at all, become holidays. That marker is permanent and would skip ~11,000 filings.
Evidence that a weekday was a business day has to come from somewhere that holds those days: the
quarterly full index does.

## Options (put to the user)

1. **Daily JSON, with the quarterly full index for days with no daily file.** Read
   `index.<date>.json` when `form.<date>.idx` is absent, and let a day with filings in the quarterly
   `form.idx` count as published rather than a holiday.
2. **The quarterly full index for every day.** One parser (the existing one), one ~36 MB request a
   run, no reliance on whichever daily files SEC writes.
3. **Wait for SEC to restore the daily form index.** Nothing is lost, because the holiday rule
   cannot fire. Form 4 and the filing triggers stay stalled until SEC acts.

## Done when

`every_business_day_has_an_index` passes, 12-07 to 12-11 are materialised, their Form 4 trades are in
`market.insider_trade`, and `muffin-dagster-check-regressed` has cleared.

## Decided and built (2026-12-13)

The user chose option 2, the quarterly full index. muffin-ingest#251:

- **Stage 1** asks `full-index/<year>/QTR<n>/form.idx` once a run.
  - A day is published when the index has filings dated it, strictly before its
    `Last Data Received` date.
  - A holiday is a weekday absent while later days are present.
  - A 403 on a quarter the year's listing does not name means not published; any other 403 fails
    the run.
  - The body is stored under each day with zstd.
- **Every reader** takes a day's lines through `sec_index.lines_of`: `raw_sec_form4`,
  `form4_days_are_complete`, `no_filer_is_behind_its_filings` and `sec_filers_due`.
- **Measured read-only against real SEC:**
  - 12-07 to 12-12 took one request, 9.2 s and 552 MB peak.
  - 12-07 4,083 filings (1,201 Form 4s); 12-08 3,687 (1,248); 12-09 3,488 (1,223); 12-10 3,309
    (1,082); 12-11 4,010 (1,532).
  - 3.4 MB stored a day.
- **Known gap:** a late-disseminated filing is filed under its filing date, so one dated a day
  already collected is not read. For Form 4, the quarter's insider data set replaces those rows.

## The due sensor never read the backfilled days (2026-12-13)

Found after the backfill: `every_business_day_has_an_index` passed, and `sec_filers_due` skipped
every tick.

- **Why.** Its cursor was the newest index DAY read. The full index collected 12-12 first, at
  11:00, and the backfill of 12-07..12-11 landed at 13:41, behind the cursor. So the filers who
  filed a 10-K or 10-Q on those days were never made due.
- **Stopgap.** At 14:31 the cursor was reset to 2026-12-04 with GraphQL `setSensorCursor`.
- **Fix (muffin-ingest#253).**
  - The cursor is the event log's storage id of the last index materialisation read, so days are
    read in the order they were collected.
  - A date cursor is drained over the days after it, then replaced by a storage id.
  - A day collected again is read again. That can only add filers, and a re-read of a day read
    alone repeats run keys that Dagster skips.

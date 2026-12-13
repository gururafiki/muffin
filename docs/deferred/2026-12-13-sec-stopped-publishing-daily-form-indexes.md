# SEC stopped publishing its daily form index on 2026-12-07

**Status: open; the user's decision is pending (asked 2026-12-13).**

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

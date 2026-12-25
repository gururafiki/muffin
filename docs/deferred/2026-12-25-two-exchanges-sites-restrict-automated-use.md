# Two exchanges' sites restrict automated use, and one of them is a source we already read

Created 2026-12-25 · Found when planning Australia · Status: **DECIDED by the user, 2026-12-25; the terms of
CNINFO, NSE India and Yahoo are still unread**

## Decided, 2026-12-25

- **Hong Kong: go on.** The user judges the use acceptable and takes responsibility for HKEX's terms.
  `hkex_report_list_daily` and `hkex_reports_due` have been running again since ~13:20 UTC, and `hkex` is an
  enabled source (muffin-deployment#637).
- **Australia: leave it.** No request goes to ASX. The next market is chosen from sites whose terms were
  read first ([the next market](2026-12-25-which-market-comes-next.md)).

## Why it is deferred

Whether these terms allow Muffin to read the sites depends on how Muffin is used, and on whether the
user wants to ask for permission. Neither is something to assume.

## Context, read 2026-12-25

**ASX (Australia, chosen as the next source the same day).** Every document link opens a page headed
"Access to this site", with `Agree and proceed` and `Decline`. It says:
- announcements are free for investors' private and personal use;
- commercial use needs ASX's written authority, and collecting information and passing it to third
  parties is named as commercial;
- ASX sells a feed for that (ComNews), contact info@asx.com.au.

The recommendation the user chose Australia from did not mention this page. Four reports had been
downloaded for the measurement of 2026-12-24. Nothing has been requested since the page was read.

**HKEX (Hong Kong, live since 2026-12-24).** Its terms of use (last updated 2025-08-19) govern "the
websites" of HKEX and its affiliates. HKEXnews links to no terms of its own from its front page. Without
written permission, whether or not for gain, section 5 forbids:
- any scripted means of access, and web scraping for any purpose;
- systematic retrieval into collections or databases;
- keeping pages on a server; passing the information to third parties.

We hold 5,946 annual reports from HKEXnews (29 GB, 453 companies) and serve figures read from them. The
lane was built without reading these terms.

**Paused 2026-12-25 11:19 UTC:** the schedule `hkex_report_list_daily` and the sensor `hkex_reports_due` are
stopped (in Dagster's state, not in code), and five queued runs were cancelled. Reading a held report
asks HKEXnews nothing, so only the automatic waves are affected.

**The other sites read here, looked at the same day:**
- **Taiwan:** the exchange's main site (twse.com.tw) forbids crawlers without its consent. MOPS and its
  document host, which are what we read, state no terms on the pages we use. Unclear, so not paused.
- **CNINFO and NSE India: not read.** CNINFO's legal page answered 500 and NSE's timed out.
- **Yahoo:** not looked at.
- EDINET and DART are official APIs with a key issued to us, SEC EDGAR is public, and filings.xbrl.org is an
  open index.

## The options that were put to the user

1. **Ask for permission** in writing (info@asx.com.au, info@hkex.com.hk), and wait.
2. **Go on**, if the user judges the use to be private and personal and accepts the terms themselves. HKEX's
   forbid scripted access even then.
3. **Leave the source.** For Hong Kong that also means deciding about the 29 GB and the figures served.
   Companies publish the same reports on their own sites, one site each.

## Done when

The user has decided for both, the decision is carried out, and the terms of the sites not checked above
have been read.

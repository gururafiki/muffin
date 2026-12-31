# Asia's accounts are in the reports we already hold

Created 2026-12-27 · Approved by the user 2026-12-31 · Status: open, a spec comes first

## What was found

Every company outside the SEC has its accounts from Yahoo alone: four or five years, and gaps. Yahoo states no earnings
per share for 1,816 companies in Japan and Korea, so they have no price-to-earnings chart. The per-share figure cannot
be worked out safely from Yahoo's other lines: for Korea it misses by more than 5% one time in five, because of share
issues during the year and splits.

The reports that the business-lines lanes fetch hold full, tagged accounts. Measured 2026-12-27 on the files on disk:

| | Companies | Reports held | Reports each | Years covered | Years at Yahoo | No per-share figure at Yahoo |
|---|---|---|---|---|---|---|
| Japan (EDINET) | 3,403 | 30,703 | 10 | 10, and each report restates 5 or 6 | 5 | 1,065 |
| Korea (DART) | 2,094 | 25,533 | 13 | 12 | 5 | 751 |
| India (NSE) | 642 | 7,963 | 14 | 9 | 5 | 0 |

- **Japan:** `jpcrp_cor:*SummaryOfBusinessResults` states sales, profit, net income and earnings per share for the current
  year and the four or five before it. The statements themselves are in `jppfs_cor` and `jpigp_cor`.
- **Korea:** `ifrs-full` on contexts named for the year, consolidated and separate apart, three years a report.
- **India:** `in-bse-fin` (`RevenueFromOperations`, `BasicEarningsLossPerShareFromContinuingOperations`, `Assets`), the
  quarter and the year in one file.
- **Brazil:** the same idea, already noted in
  [its own note](2026-12-26-brazil-s-audited-statements-are-in-the-same-files.md).

No provider is asked for anything: it is a second reading of files on disk.

## What to do

1. ~~Ask the user.~~ Approved 2026-12-31, to follow the switch-off of the old system on 2027-01-03.
2. A spec, then a reader per vocabulary into `security_statement` under the regulator's own source, above Yahoo and
   below nothing; per-share figures dated by their report, so splits are applied as for the SEC; compared with Yahoo's
   figures for the years both state, as `facts_gate.sh` does for the SEC.

## Done when

The user has decided, and either a spec exists or this note says why not.

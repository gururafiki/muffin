# The reader gaps left after Phase 6c's drains

Created 2026-12-20 · Decided by the user the same day ("why don't you fix reader gaps and instead
making deferred notes? Let's proceed with fixes while backlog is draining") · Status: **open,
measured; being fixed regulator by regulator**

## Why

Every Phase 6c lane is built and live. Three drains are still running (SEC history, Taiwan pass 2,
Japan's version-13 re-read). The reader gaps each lived in their own note as "open". The user asked
for them to be fixed now, beside the drains.

## Measured 2026-12-20

`market-health`'s segment-yield query: **2,101 of 5,906** large equities (over $2 bn, $30.65 T) hold
no placed revenue split for a fiscal year ending 2023 or later. Split by the regulator holding a
filer, and by what the lane read (annual accounts filings since mid-2023):

| Regulator | No annual filing | Read, no rows | Revenue rows, none placed | Other metrics placed only | Rows, no revenue |
|---|---|---|---|---|---|
| SEC | 170 ($3.25 T) | 39 | **132 ($1.69 T)** | 14 | 31 ($0.60 T) |
| ESEF | 25 | **177 ($2.43 T)** | 4 | 17 | 2 |
| NSE | 35 | **143 ($1.34 T)** | 2 | 0 | 0 |
| CNINFO | 2 | **53 ($2.35 T)** | 4 | 3 | 0 |
| EDINET | 2 | 35 | 1 | 4 | 0 |
| DART | 0 | 0 | 15 | 4 | 5 |

Plus Taiwan's 151 (waiting for its drain) and **1,074 with no regulator lane at all** ($15.24 T).

A security with filers at two regulators is counted under each. The query is in this note's
history; re-run it after each fix.

## What to do, in order

1. **SEC, revenue rows none of which is placed (132).** Read a sample's segment facts and its
   partition outcome; classify; fix the partition step or the vocabulary; gate over every held SEC
   instance; re-queue only the filings whose split changes (SEC's parser version stays, since most
   of its history is not in raw). Petrobras's no-mix rule and Santander's qualifier belong here.
2. **ESEF, read into no rows (177).** Count `no_note`, `no_anchor`, `no_kind` and block shapes
   by country over the drained reports, then fix in the order of yield
   ([Europe's note](2026-11-28-what-europe-s-segment-note-reader-cannot-read-yet.md)).
3. **NSE, read into no rows (143).** Find what India's annual XBRL carries for these filers.
4. **CNINFO (53).** The bank decisions of 2026-12-20, plus CCB's traditional characters and ABC and
   BoCom ([China's note](2026-11-27-what-china-s-segment-note-reader-cannot-read-yet.md)).
5. **EDINET (35)**, E32486 and E02946.
6. **DART (15).**
7. **The 1,074 with no regulator lane:** measure candidate sources per country and bring options
   to the user (decided 2026-12-20: after the reader gaps, still in Phase 6c).

Each fix: a fixture where the old rule and the new disagree, a gate over every held document
(`gate_reader.sh`), every lost fact classified, PR, roll, version bump or targeted re-queue.

## Done when

Each bucket above is either fixed and re-measured, or each remaining company carries a cause read
from its own filing (it states no split, it is unreadable, or a shape not read by decision).

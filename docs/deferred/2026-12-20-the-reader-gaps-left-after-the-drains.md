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

## Progress

**NSE (2026-12-22, muffin-ingest#275, `nse` 22).** A company without subsidiaries is read from its
standalone results when the year lies outside its consolidated span, and `&amp;` no longer names
160 members `…Amp…`. India 168 → 159. Of India's large gaps, **140 state "single segment"** in their
own filing (`in-capmkt:IsCompanyReportingMultisegmentOrSingleSegment`); Mazagon Dock files
`ExemptedFromSegmentReporting`.

**DART, companies filing separate statements only (2026-12-22, muffin-ingest#277, `dart` 22).**
193 revenue splits gained over 39 filers (HPSP and others), none lost; a separate-only correction
beside a consolidated report stays refused (10 filer-years).

**DART, banks and insurers (2026-12-23, muffin-ingest#278, `dart` 23 with muffin-deployment#616).**
Measured over the 27 Korean large equities still without a split:
- **No Korean financial tags its segment note in dimensions before FY2025** (every 2023 and 2024
  report of the 14 financial filers reads none), so history cannot come from XBRL.
- Banks tag the segment income statement line by line, most lines on filer extensions, and DART's
  calculation linkbase covers only the primary statements, so nothing states the note's arithmetic.
  The user's decision: the bank's own total where it labels one 총영업이익 (Hana), else operating
  profit + G&A + the credit-loss charge, marked computed, kept only where its own split adds up.
  Gated over 23,975 held archives: KB, Shinhan and Hana gain (FY2025 and FY2024), nothing lost.
- **Woori** sums to its own 12.67 T column but tags its cells without the consolidation-item
  qualifier the column carries; offering that column as a last target is a reader change of its own
  (stacked on #278, gated over SEC, DART and NSE).
- The DART gate rose to 64 MB: five FY2025 insurers' reports (Hanwha Life 52.9 MB, Tongyang Life
  44.6 MB, Samsung Fire 38.2 MB) are now read.
- **Not reachable from XBRL:** Meritz, KakaoBank, JB, BNK and Samsung Fire's FY2024 tag no segment
  dimension at all; IBK and Samsung Securities state no operating profit per segment; Hyundai
  Marine's insurer lines are not a bank's.
- **No DART filer at all:** Samsung Electro-Mechanics ($19.7 bn), Samsung Epis Holdings and a second
  Korea Investment Holdings line. Two causes:
  - KRX stock codes can be alphanumeric (83 of 4,029 in `corpCode.xml`, Samsung Epis `0126Z0`), and
    the registry parser took digits only (muffin-ingest#280, rolled 2026-12-23).
  - Preferred lines are not in DART's registry at all. A Korean ISIN's digits 4-8 are the issuer
    code KRX assigns, shared by every share class, so the sibling links gain that key
    (muffin-deployment#617). On production: 4 links (Samsung Electro-Mechanics, Korea Investment
    Holdings, Amorepacific and LG H&H preferred), 0 removed, 0 refused.

## Done when

Each bucket above is either fixed and re-measured, or each remaining company carries a cause read
from its own filing (it states no split, it is unreadable, or a shape not read by decision).

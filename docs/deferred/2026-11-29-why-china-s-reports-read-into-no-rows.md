# Why China's reports read into no rows

Created 2026-11-29 · Decided by the user the same day · Status: **open, step 1**

## Why

The CNINFO lane read every full annual report it holds (Phase 6 passes 1-11, Phase 6c step 6), but
many read into no segment rows at all. The page-2 note put the never-re-queued ones at ~10,100. The
user asked: **re-read all of them, and find out why rows are missing, so that everything a report
states is parsed.**

## Measured 2026-11-29

Full reports (`年度报告`) read at the current parser version (cninfo 20), against the accessions
holding any `security_segment` row. By the year of `report_date`, else `filing_date`:

| Filing year | Read | No rows | Share |
|---|---|---|---|
| before 2007 | 4,223 | 3,299 | 78% |
| 2007–2010 | 4,460 | 2,047 | 46% |
| 2011–2015 | 7,943 | 4,334 | 55% |
| 2016–2020 | 10,188 | 1,882 | 18% |
| 2021+ | 14,422 | **1,745** | 12% |
| **All** | **41,236** | **13,307** | 32% |

The 2021+ band matters most, because the stock page serves the newest year.

Causes already known, each needing confirmation on the sample:
- **Not read on purpose:** brokers' `营业总收入构成`, 卓胜微's ungrouped table, and the 10
  product-only or geography-only reports (`docs/data-coverage.md` § 3.3).
- **China note gaps:** geographic bank segments, revenue stated only as components, traditional
  characters, no extractable digits, a cover drawn as an image
  ([China's note reader](2026-11-27-what-china-s-segment-note-reader-cannot-read-yet.md)).
- **Older forms:** FY2006 and earlier "vary too much to read" (the 2026-11-23 classification of 55
  old reports).
- **Single-business companies** that state no split, a correct "no rows".

A query that probes `security_segment` per filing times out. Anti-join on a materialised `distinct
accession_number` instead (~2 minutes).

## What to do

1. **Sample and classify.** Take about 240 reports, stratified by band (40 per band, 80 for 2021+),
   by exchange, and by industry (banks, brokers, insurers apart). Fetch each through http-cache,
   which keeps CNINFO's PDFs for 365 days, so most cost no CNINFO request. Read each with `cn_pdf`
   in a throwaway container, logging per report:
   - cover period found;
   - heading pages found;
   - tables found;
   - whether a table reconciled;
   - whether a text layer exists;
   - which split keywords appear in the text (`分行业`, `分产品`, `分地区`, `营业收入构成`, `经营分部`).

   Assign each report one cause.
2. **Decide per cause:**
   - fix the reader, with a fixture per shape;
   - or record "the report states no split" with the text evidence, never by assumption;
   - or record it as unreadable (image, no digits).

   Bring any cause that needs a modelling or data decision to the user.
3. **Fix and gate.** Each reader change runs through `gate_reader.sh` over the held reports: no
   current split may change, and every new split must reconcile or be explained.
4. **Re-queue all no-row full reports** with a one-shot (`market.one_shot`), and drain by backfill
   over `grid:cninfo_filer` at priority −1 on the `cninfo` pool, outside the run windows.
   Re-fetches go through http-cache first; retention is stopped, so PDFs stay held.
5. **Re-measure** the table above, with each remaining no-row report assigned a cause.

## Done when

Every full report reads into rows, or carries a cause recorded from the document: no split stated,
unreadable, or a shape not read by decision. The table above is re-measured after the drain.

# Why China's reports read into no rows

Created 2026-11-29 · Decided by the user the same day · Status: **step 1 sampled and classified;
the re-queue is built (order of work below)**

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

## The sample (2026-11-29, step 1)

240 no-row full reports, stratified by band (40 each, 80 for 2021+), read with the production image's
`cn_pdf` (parser 20) in a throwaway container. Bodies come from raw where held, else through
http-cache. Each report is assigned one cause, in this order:

| Cause | <2007 | 2007-10 | 2011-15 | 2016-20 | 2021+ | All |
|---|---|---|---|---|---|---|
| a split keyword appears, no table read | 13 | 24 | 33 | 7 | 12 | **89** |
| **reads now** (placed facts with today's reader) | 3 | 4 | 4 | 27 | 40 | **78** |
| no split keyword in the first 90 pages | 20 | 6 | 1 | 0 | 2 | 29 |
| the table page is found, no rows | 1 | 0 | 2 | 4 | 6 | 13 |
| no period on the cover | 1 | 1 | 0 | 2 | 5 | 9 |
| a summary filed as a full report (≤ 2 pages before `年度报告摘要`) | 2 | 0 | 0 | 0 | 2 | 4 |
| only a segment-note keyword | 0 | 4 | 0 | 0 | 0 | 4 |
| facts, none placed | 0 | 1 | 0 | 0 | 0 | 1 |
| no document (over 48 MB) | 0 | 0 | 0 | 0 | 1 | 1 |

What it says:
- **About a third read with today's reader** (78 of 240; 67 of the 120 since 2016). They were read
  by an older parser version and stamped, and nothing re-queued them. A re-queue alone recovers them.
- **The largest gap is a heading the reader does not know** (89, mostly 2007-2015). Read off the
  pages: `①、主营业务分行业、产品情况表`, `⑴ 主营业务分行业、分产品情况表`, `单位:元 币种:人民币`
  after the heading, `主营业务分行业或分产品构成情况`, `业务分行业、产品情况表`, Shenzhen's
  `主营业务收入构成`, and before 2007 `分行业主营业务收入、主营业务利润构成情况如下` and
  `按产品分类的主营业务情况表` with this-year and last-year sub-columns. A census of every
  heading-like line in the failing PDFs counts each form (below).
- **29 carry no split keyword**, 20 of them before 2007. Each needs the text read before it is
  recorded as "states no split".

**The heading census** (every short line naming 分行业, 分产品, 分地区, 收入构成, 主营业务收入,
按产品, 分部 and the like, followed within eight lines by figures, over the 115 failing PDFs that
hold one): only 27 of the 115 carry a heading the reader knows. The other forms are a long tail,
none above 11 reports in the sample: `主营业务构成情况` (11), `主营业务分部报告` (7),
`报告期主营业务收入及主营业务利润的构成` (6), `主营业务（分地区）` and `（分行业）`, `分行业资料`,
`主营业务按行业、地区分布`, `按行业分类`, `业务分部` and `地区分部` (the statements' segment
note), `注释N主营业务收入与成本` (the statements' revenue note). So **a heading list cannot cover
the population.** The reader has to find these tables by their header row (a name label beside
revenue and cost labels, which `_older_header` already recognises), with the heading only naming
the axis.

**The covers** of the nine with no period:
- two are not annual reports: a `补充公告` supplement filed under the annual-report category
  (600329 FY2008, 民丰农化 FY2001);
- three are traditional-character H-share editions (`年度報告`) of A+H banks (交通银行 FY2019,
  中信银行 FY2024, 建设银行 FY2024), filed under the A-share's org id beside the A-share edition;
- one draws its cover as an image (p1 has no text), with `2023 年度利润分配` on p2.

**What is NOT behind the parser (measured 2026-11-29).** 17,508 rows typed `年度报告` have never
been read, which looked like a 50 GB backlog. It is not one: **9,739 are `.html` web editions**
(2007-2014, 98-100% with a PDF filed within three days) and **7,723 are `.js` data files**; the
lane queues only PDFs. 45 PDFs are unread, the page-2 note's 44 plus one, left to the floor.

## The order of work (2026-11-29)

1. **Re-queue all 13,288 no-row full PDF reports now**, with today's reader
   (muffin-deployment, `20261129030000_china_s_reports_read_into_no_rows_are_read_again.sql`), and
   drain by backfill. It recovers about a third and leaves every PDF held, since retention is
   stopped. Cost: ~20-28 GB of PDF fetches by raw's sizes per year (0.31 MB a report before 2007,
   0.80 2007-10, 1.73 2011-15, 5.52 since 2021), against 61 GB free.
2. **Then the census over ALL the held no-row PDFs**, not a sample. The reader fixes (a header-row
   table finder for the older forms, `主营业务收入构成`, the numbering prefixes `①、` and `⑴`, a
   `币种` after the unit) are gated over every one of them plus the held golden set.
3. **A second targeted re-queue** of what still reads no rows, which costs no fetch.
4. Record a cause for each report left, typing the supplements and the traditional editions apart
   at ingest as the summaries and English editions are.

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

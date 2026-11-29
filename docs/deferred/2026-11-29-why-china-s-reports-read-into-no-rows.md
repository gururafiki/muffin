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

**The header rows** (2026-11-29). `_older_header` already recognises a table's header by its labels:
a name label (`分行业`, `分行业或分产品`, `地区`…) left of a revenue label and a cost label. Run over
every page of the failing PDFs, whatever the heading says:
- of the 89 "split stated, no table read", **26 hold such a header with figures under it**, and a
  reader started by the header row rather than by a known heading line would reach them;
- so do 9 of the 13 "table page found, no rows" and 9 of the 29 with no split keyword (their
  labels are a bare `地区` or `产品`, which the keyword list missed);
- the other 61 (2011-15: 28, 2021+: 11, before 2007: 10) hold a header the reader does not
  recognise:
  - revenue beside **profit**, not cost (`主营业务收入 | 主营业务利润`, common before 2011);
  - name labels `行业名称`, `产品名称`, `所属行业`, `分类项目`, `主营业务项目` and a bare `项目`;
  - this-year and last-year sub-columns (`本年数 | 上年数` under each label);
  - `主营业务收入构成` as the composition heading;
  - headings that describe the table (`报告期主营业务收入及主营业务利润的构成`,
    `公司主营业务收入、主营业务利润按行业构成情况`).

So the reader change is **a header-row trigger**: any line `_older_header` accepts opens a table
when no known heading has, with the axis taken from the name label (`分行业` industry, `分产品` and
`产品名称` product, `地区` geography) or from the nearest axis word above it, and skipped and counted
when neither names one. It should also take the wider label set and a revenue-only reading beside a
profit column. Each piece is gated separately, with the held golden set unchanged.

**The smaller causes, read over every page** (2026-11-29):
- **The table page found, no rows (13):** 7 of the 9 since 2016 are financials. Brokers print
  `营业收入构成`/`营业总收入构成` by `项目` or `业务分类`, with no group label to name the axis, which
  was left unread on purpose (Phase 6, `docs/data-coverage.md` § 3.3), and their region tables carry
  revenue with no cost. A trust (陕西信托 FY2023) has one business at 100% of revenue and a region
  split whose group labels are not drawn as text.
- **No split keyword in the first 90 pages (29):** most state the split in a wording the keyword
  list missed (`主营业务收入、主营业务利润按行业、产品、地区构成情况`, `⑴按产品分布构成情况 |
  产品品种`). Three are 1-3 page announcements filed as reports. 紫金矿业 FY2022 (427 pages) states
  its 11 reporting segments in the segment note on p396, past the 90-page scan.
- **Segment-note keywords only (4):** two FY2007-10 utilities, each counted twice in the sample,
  whose only split is the statements' note.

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

## The header-row trigger, first gate (2026-11-29)

muffin-ingest branch `china-s-tables-are-found-by-their-header` (commit c836412): with `headerless`,
an older header row opens its own table, its axis taken from its name label. It runs only as a
second pass over pages with no older heading. Gated over 2,202 held PDFs (500 a year band from raw,
plus the 213 sampled):
- **0 changed, 0 lost**; 2,044 read exactly as before; **158 gained** (151 placing a split):
  52 pre-2007, 36 2007-10, 8 2011-15, 1 2016-20, 28 2021+, 33 of the sample.
- **25 of the 158 hold a suspect member**, most of them placed, so it does not ship as is:
  - a statement or interest-income table after a region table read as regions (`总资产`,
    `所得税`, `经营活动产生的现金流净额`, a bank's `买入返售金融资产利息收入`): 8 reports;
  - a total fused with a note or a figure (`合计注：1.贵阳地区包括总行；`, `合计169`): 10;
  - a sub-column label fused into the first member (`本年数广西`, `本期数虹桥机场`): 3;
  - eliminations as members (`内部相互抵消`, `相互抵销`), possibly legitimate: 5;
  - a broker's branch counts glued to its region names (`上海市27`), and a `1.主营业务 /
    2.其他业务` revenue-type table read as industries.

  Next: end a headerless table at a label row over the money columns (the next table's header),
  treat a name starting `合计`/`小计` as a total, and skip the sub-column labels in the header
  block. Then gate again, and read every gained report's members.

## The disk, measured in pass 12 (2026-11-29)

Pass 12's first run fetched 87 reports in 301 MB (**3.5 MB a report**; the round robin takes each
filer's newest first, so the average falls later). By the per-year sizes of the sampled PDFs (0.4,
0.9, 2.3, 5.5 and 5.8 MB), the re-read fetches **~31 GB**. `/mnt/data` held 122 of 182 GB (71%)
when it started, and the disk alert fires at 80% by its own formula, about 21 GB away. Deleting the
gate sets (8.3 GB) after muffin-ingest#220 merges still leaves the re-read about 2 GB past the
alert. A decision for the user: grow the volume, lower http-cache's 40 GB cap, or pause.
**Decided 2026-11-29: grown 185 -> 235 GB** (muffin-deployment#572, in place, 11:35 UTC): 56% used,
99 GB free, so the re-read fits with room to spare.

### The floor drains the re-queue too, at priority 0 (2026-11-29 09:37)

`cninfo_filers_floor`'s first tick (07:35, the day after it was started) is a whole-grid visit: 49
runs, and each one reads the re-queued reports its 25 filers hold. One run measured 33 reports
fetched (259 MB) and 45 read in 205 s, against ~25 s for a DART or NSE floor run with nothing due.
So the re-queue drains through the floor as well as through pass 12, which is fine, but at the
floor's priority 0: from 07:36 to ~10:25 it held `sql`, and macro_daily (07:40), the DART (08:05),
NSE (08:20) and ESEF (09:15) floors and four automation runs queued behind it, macro by two hours.
The 14 floor runs still queued at 09:37 were moved to priority −1 by hand, ahead of pass 12 (−2) and
behind the morning lanes. **Until the re-queue drains, every 07:35 tick repeats this.** Fix: tag
the CNINFO floor's runs −1 in code (`defs/segments/automation.py`), so a re-read never delays the
other lanes' windows. `/mnt/data` was 70% at 09:37 (121 GB), up 6 GB since 06:00.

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

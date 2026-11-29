# CNINFO reads only the newest search page

Created 2026-11-15 · Planned in [the Phase 6 spec](../specs/2026-11-09-segments-and-regulators.md),
step 4 · Status: **walked 2026-11-23..27 (passes 7-11); three findings open, one for the user.**
Decided 2026-11-23 (the user): build the older readers, then walk page 2.
Measured the same day: page 2 holds ~8 full reports a filer, and the current reader reads none
of them (a widening: decision 2, ported as-is, widened later, measured)

## Why

The lane asks CNINFO's announcement search for page 1 of each filer's annual-report category, 30
announcements, as the edge did. The category also holds summaries, English editions and
`主要财务指标` data files, so page 1 reaches back about a decade of full reports. Measured on
长江电力's captured search (2026-11-15): `totalAnnouncement` 61, `totalpages` 2, `hasMore` true, and
page 1 holds 13 full reports, 2015-04-30 to 2026-04-30. The reports on page 2 (2001–2014 here) were
never filed by the edge and are not filed by the lane.

## Context

- `providers/cninfo.py::announcements_form` (`pageSize` 30, `pageNum`), and
  `facets/cninfo.py::newest_list`, which keeps only page 1.
- Each further page is one more search request per filer per visit, on a provider whose throttling
  is unmeasured beyond 24 requests (2026-11-15: all answered at 1 s and at 0.25 s spacing).
- Pre-2015 reports may predate the mandated table's current form; whether the reader finds the
  heading in them is unmeasured.

## What to do

1. Take 20 filers with `hasMore` true. Fetch page 2 once for each, and count the full reports it
   adds and the years they cover.
2. Read five of those reports with the current reader and count tables found. If old reports
   rarely carry the table, close this note as not worth the requests.
3. Otherwise walk every page once per filer (a backfill), and keep reading page 1 on the floor.
   New reports always appear on page 1.

## Measured (2026-11-23)

From the node, through http-cache, with the production image.

- **How many filers have more than page 1:** of the 2,173 stored searches, 1,418 (65%) carry
  `hasMore`. CNINFO's `totalpages` reads 1 for 689 of them although `totalAnnouncement` is 38-57,
  so it is no guide; `totalAnnouncement` above 30 is.
- **Page 2 for 20 sampled filers** (one request each, paced 1 s, all HTTP 200): **162 full reports
  page 1 does not list**, 3 to 12 a filer (8.1 on average). They cover 2003 to 2019, almost all
  before 2015; page 1 reaches back to 2014-2016 (300001 to 2019). Scaled, the history is ~11,500
  reports.
- **Five of them read with the current reader** (600210 FY2005, 600050 FY2008, 002145 FY2010,
  300001 FY2011, 601601 FY2013): **0 facts in all five.** Two had a heading page found and nothing
  read from it, and three had no heading found.
- **The reports do state a split, in older forms:**
  - FY2005 (600210): separate `主营业务分产品情况表`, `主营业务分行业情况表` and
    `主营业务分地区情况表` tables, with columns `主营业务收入`, `主营业务成本` and `主营业务利润率`,
    not `营业收入`/`营业成本`.
  - FY2008 (600050): one combined `主营业务分行业、产品情况表`, its first column `分行业或分产品`,
    with `分行业` and `分产品` as group rows.
  - FY2011 (300001): `分产品 营业收入 营业成本 毛利率`, close to today's columns, under a heading
    the reader does not find.

So walking history now would fetch ~11,500 PDFs (~3 MB each, pruned from raw after 30 days) that
read into no rows. It is worth the requests only after the reader handles the older forms, gated
the way step 4 was.

## Decided (2026-11-23)

The user chose to build the older readers. The plan follows the Shenzhen variant's gating:

1. Read a sample of pre-2015 reports across years and exchanges, and classify every layout found.
2. Teach `cn_pdf` each layout, with a fixture per layout.
3. Gate over every old report downloaded and the 782 current reports held on the node: no current
   report may change, and every old split must reconcile or be explained.
4. Teach stage 1 to walk pages 2..N once per filer, and stage 2 to file every stored page.
5. Ship, run a live subset, then backfill the walk.

## Walked (2026-11-23 to 11-27)

The older readers shipped in muffin-ingest#199 and, for where older tables end and their units,
in #203. The re-queues went out in muffin-deployment#539 and #547. Passes 7 to 11 walked
`history_pages: 3` over the grid (record in `todos.md`, Phase 6 step 4):
- behind the parser fell 25,240 (all report kinds) → 4,056 full reports → 2,136 → 223 → **44**;
- pass 11 (2026-11-27 20:00 UTC) left those 44 to the floor.

**The floor had never been started**, so nothing read them. muffin-ingest#219 (2026-11-28)
declares `cninfo_filers_floor` RUNNING. Its 2026-11-29 07:35 tick dry-ran at 49 runs.

## Still open

1. **The 44:** read by the floor's first ticks. Check `every_cninfo_report_was_read` afterwards.
   Measured 2026-11-29: 45 PDFs have never been read. The other 17,463 never-read rows typed
   `年度报告` are not reports to read: 9,739 `.html` web editions of the 2007-2014 reports (a PDF
   filed within three days for 98-100% of them) and 7,723 `.js` data files. The lane queues PDFs
   only, so the floor's first ticks fetch little.
2. **A lag the other way** (found 2026-11-27): 304 reports' rows are dated two or more years before
   their filing year. Judged against stored revenue:
   - 39 match their stated year (re-issued editions, correct);
   - 11 match the year after (misdated by a year);
   - 35 match neither;
   - 218 cannot be judged (no revenue metric that far back).

   Investigate the 11 and 35 by reading their covers before any re-queue. The wrong-year rule
   (muffin-deployment#539, #543) dates by the cover, so a misdate here means a cover form it does
   not know.
3. **Reports read into no rows were not re-queued** (6,955 before 2016, 3,150 after). The older-forms
   gate gained 2 of 150 such reports. **Decided 2026-11-29 (the user): re-read all of them, and find
   out why each reads no rows, so that everything a report states is parsed.** Planned in
   [why China's reports read into no rows](2026-11-29-why-china-s-reports-read-into-no-rows.md);
   sampled and classified 2026-11-29, and 13,288 such PDF reports are re-queued.
4. Retention pruned 6,245 read reports (7.5 GB) during pass 9, before `cninfo_retention` was
   stopped. Re-reading any of them fetches it again. This only matters for item 3.

## Done when

The page-2 yield is measured and history is walked once (done 2026-11-27); the 44 are read by the
floor; the reverse lag is explained or repaired; and the no-row re-read is done (its own note).

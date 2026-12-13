# Taiwan's financial holding companies list no reports of their own on MOPS's document service

Created 2026-12-13 · Found planning Phase 6c step 8b
([spec](../specs/2026-12-13-taiwan-segments.md)) · Status: **open**

## Why

The MOPS lane lists each company's reports with `doc.twse.com.tw/server-java/t57sb01`. For a
financial holding company, that list carries its subsidiaries' reports, not the holding company's
own. Its page says: "本網站提供查詢金融控股公司已公開發行之子公司各季財務報告" ("this service
provides the quarterly reports of a financial holding company's public subsidiaries"). Measured
2026-12-13 on Cathay (2882) and CTBC (2891): no `AI1` report listed.

So the lane reads nothing for them. The user decided on 2026-12-13 to build the lane without them
and probe their endpoint separately.

## Context

- About 12 large holdings have no split: 2881, 2882, 2891, 2885, 2887, 2886, 2884, 2880, 2890, 2892,
  2883 and 5880, about $290 bn of the $326 bn of large Taiwanese financials without one.
- A bank's split is its total income, as for Japan's banks
  ([that note](2026-11-28-a-bank-s-segment-split-is-its-total-income.md)).

## What to do

1. Find where MOPS serves a holding company's own consolidated report: another `mtype` on
   `t57sb01`, or `mops.twse.com.tw`'s financial-holding pages. Capture one report.
2. If its segment note reads with the MOPS reader, add the endpoint to the lane, so the holdings'
   rows come through the same `security_filer('mops', code)` grid. Otherwise bring the finding back.

## Done when

The holding companies' segment notes are read, or the reason they cannot be is recorded.

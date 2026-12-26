# Brazil's audited statements are in the files the segment lane already fetches

Created 2026-12-26 · Found while building Brazil's segments · Status: OPEN

## Why it is deferred

The segment lane is one step and goes live first. Statements are another table, another set of field names,
and a choice of which source wins, so they deserve a spec of their own.

## Context, measured 2026-12-25/26

- Every annual report (DFP) on CVM's site carries the balance sheet, income statement and cash flow of **three
  years** as XML, audited, for the group and for the parent company, under one fixed chart of accounts. The
  segment lane fetches these files and keeps them whole (`raw_cvm_filings`), 1,629 of them, back to 2010.
- The same accounts are also in the yearly files CVM publishes (`dfp_cia_aberta_<year>.zip`), and the lane
  keeps those too (`raw_cvm_index`). One file covers every company, so they are the cheaper source.
- The quarterly form (ITR) has the same shape and its own yearly files. Nothing fetches it yet.
- For these companies we hold Yahoo's statements today, about four years of them.
- `3.01` is revenue for a company, `3.01` to `3.05` are a bank's income lines, and the two charts differ below
  that. Insurers have a third.
- The licence (ODbL) asks for attribution, and the statements section of the app names no source today.

## What to do

1. Compare CVM's figures with Yahoo's for the 126 companies: revenue, net income, assets, operating cash flow.
2. Decide the source's rank with the user (`data_source.priority`).
3. Map CVM's accounts to our metrics as rows (`metric_source_field`), one set for each of the three charts.
4. Write the statements from the yearly files, annual first, then the quarterly ones.
5. Name CVM beside the statements in the app.

## Done when

A Brazilian company's statements page shows CVM's figures back to 2010, named as CVM's, and they agree with
the regulator's files.

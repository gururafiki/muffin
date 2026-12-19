# Taiwan's segments from MOPS reports (Phase 6c step 8b)

Planned 2026-12-13. Follows `docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md`
(the probe, decided 2026-11-28: build after ESEF) and the shape of the Phase 6c spec
(`docs/specs/2026-11-26-more-segment-sources.md`, step 5).

## 1. What exists, measured 2026-12-13

- **The gap.** 542 Taiwanese equities. 156 of the 163 over $2 bn hold no placed revenue split for
  FY2023 or later: $2.03 T of market cap. By sector:
  - Information Technology: 84 companies, $1,110 bn.
  - Industrials: 25, $111 bn.
  - Financials: 19, $326 bn. About 12 of them are financial holding companies (2881, 2882, 2891,
    2885, 2887, 2886, 2884, 2880, 2890, 2892, 2883, 5880).
  - The rest: 28, $233 bn.
- **Symbols.** `security_provider_symbol` holds 423 `.TW` and 101 `.TWO` symbols, covering 524 of the
  542 equities. The four-digit stem is MOPS's company code.
- **Control rows.** `disclosure_source` `mops` exists and is disabled. Its note still says "not
  viable", from the XBRL probe of 2026-09-06. There are no `security_filer` rows for `mops`.
- **The reader to reuse.** `facets/cn_note.py` reads China's segment note from pypdfium2 text items:
  - rows are bands of items and columns are stacked header fragments;
  - each metric row is anchored on the note's own total cell, with a derived total less the
    eliminations offered beside it;
  - it hands the grid to `segment_note.read_grid`, which already reads both orientations (members as
    columns, or members as rows).
- **The lane to copy.** CNINFO: a registry, the dynamic `cninfo_filer` grid, `raw_cninfo_filings`
  (list plus reports, pool `cninfo`, raw kept whole), `cninfo_segment` on `sql`, a floor, and an
  `every_…_was_read` check.

## 5. The provider, measured from the node on 2026-12-13

- **List.** `GET doc.twse.com.tw/server-java/t57sb01?step=1&colorchg=1&co_id=<code>&year=<ROC year>&mtype=A&`
  returns big5 HTML. It names each report of that year with its file name, size and upload date
  (ROC, `115/03/16 18:37:49`). `AI1` is the Chinese consolidated report, `AIA` its English edition,
  `AI3`/`AIC` the parent-only ones. Q4 (`<yyyy>04_<code>_AI1.pdf`) is the annual report, filed by
  late March.
- **History.** `AI1` exists from ROC 102 (FY2013, IFRS adoption): 2317, 1301 and 2308 list it, and
  ROC 101 and 97 list none.
- **TPEx** companies (6488, 3105, 5347) list the same way.
- **Financial holding companies** (2882, 2891) list none of their own reports: this service carries
  their subsidiaries' reports.
- **Report.** `POST t57sb01` with `step=9&kind=A&co_id=<code>&filename=<file>` returns a page holding
  a one-time link, `/pdf/<file stem>_<yyyymmdd>_<hhmmss>.pdf`. Fetching it gave 1.9-4.9 MB in
  3.2-3.7 s (~1.3 MB/s, against ~94 KB/s on 2026-11-28).
- **Refusal.** After 20 requests at 3 s pacing, the 20th answered 469 bytes:
  `查詢過量，請稍後再查詢!` ("too many queries, try again later"), with HTTP 200. It had cleared
  within about three minutes.
- **The notes** (FY2025, `AI1`):

| Company | Note | Shape |
|---|---|---|
| Formosa Plastics (1301) | `十四、部門資訊`, p.82-83 | segments as columns, `其他`, `調整及銷除`, `合　計`; rows `來自外部客戶收入`, `部門間收入`, `收入總計`, `應報導部門損益`, assets; year line `114 年度`; geography with members as rows, `合 計` 175,411,403 = revenue |
| Hon Hai (2317) | `(三)部門資訊` to `(五)地區別資訊`, p.111-112 | segments as columns, `沖銷數`, `合併`; header cell `114年1月1日至12月31日(百萬元)`; external revenue includes the eliminations column (−333,623), so the members sum to the total less it; product split with members as rows (百萬元); geography with members as rows in the report's default 仟元 |
| Delta (2308) | `(三)部門資訊`, p.102 | text stream out of visual order (the `114年度` line after its table), letter-spaced, a wrapped row label (`來自外部客` / `戶之收入`), `總計` 553,981,277 against revenue 554,885,168 (a partial disclosure) |

- **One list per company.** A blank `year=` returns every report since 2013 in one 100 KB answer
  (2317: all 55 `AI1` files). So a filer costs one list request, plus two per report fetched.
- **Pace.** 30 list requests at ~7 s each drew no refusal; the refusal came at about 15 a minute.
  So the lane paces at 7 s per request.

## Decisions (the user, 2026-12-13)

| # | Topic | Decided | Rejected |
|---|---|---|---|
| 1 | History | **FY2013 onward**: every IFRS year, ~6,800 annual reports, ~24 GB raw (136 GB free), a paced drain of ~1-1.5 days | last 5 years; newest year only |
| 2 | Scope | **All 524 equities with a `.TW`/`.TWO` symbol**, like every other registry | large companies only |
| 3 | Financial holding companies | **Deferred with a note.** The list does not carry their own reports, so their endpoint is a probe of its own | probe now and include |
| 4 | Verification | **The note's own total, plus `rescale_misstated_units` against stored revenue**, as China's note | also anchor on the XBRL revenue tag (one more request per report) |

Defaults stated, not asked:
- the annual report only (Q4, the file `<yyyy>04_<code>_AI1.pdf`), as the EDINET, ESEF and CNINFO
  lanes read;
- the Chinese edition (`AI1`), the legal filing, published ~2 months before the English one.

## 2. Data model

No new table. MOPS is a regulator in the segment family, written through `file_filing`:

- `data_source` `mops`: "MOPS (Taiwan) — TWSE Market Observation Post System". Every row the lane
  writes names it.
- `filing_form` (`mops`, `AI1`): annual, carries segments, kind `accounts`.
- `segment_axis`:
  - `mops:部門` (business);
  - `mops:產品別` (product);
  - `mops:地區別` (geography).
- `segment_parser` (`mops`, 1).
- `disclosure_coverage` (`mops`, `TW`).
- `segment_note_rule` rows of regulator `mops`, the Traditional Chinese vocabulary:
  - headings: `部門資訊`/`營運部門` (business), `產品別`/`產品及勞務別` (product), `地區別`
    (geography), `重要客戶`/`主要客戶` (skip);
  - totals: `合計`, `合併`, `總計`;
  - adjustments: `調整及銷除`, `沖銷數`, `銷除`, `調節`;
  - external revenue: `來自外部客戶收入`, `外部收入`;
  - other metrics: `營業收入`, `收入總計`, `部門損益`, `部門營業利益`, `應報導部門損益`;
  - intersegment: `部門間收入`, `內部收入` (skip).
- `disclosure_source.mops`: its note is rewritten (the reports carry the note; the XBRL does not).
  It is enabled once the lane has read a tiny subset live.
- `security_filer` (`mops`, `<code>`): the four-digit stem of the `.TW`/`.TWO` provider symbol.
- `security_filing` rows:
  - `accession_number`: the file name (`202504_2317_AI1.pdf`), unique per company and period;
  - `report_date`: the period end;
  - `filing_date`: the upload date the list states;
  - `report_url`: the `step=9` request a reader can open.

## 3. Architecture

The CNINFO lane's shape, one regulator over:

| Asset / def | Stage | Pool | What |
|---|---|---|---|
| `security_mops_filer` | registry | `sql` | `security_filer('mops', code)` from provider symbols; no provider call |
| `new_mops_filers` | sensor | — | adds `mops_filer` keys; requests nothing |
| `raw_mops_filings` | 1 | `mops` | per filer: the whole list (one request), then each due annual report (`step=9`, then `/pdf/`), kept whole |
| `mops_segment` | 2 | `sql` | the list into `security_filing`; each due report read in `cn_child` with the MOPS reader; `rescale_misstated_units`; `file_filing` |
| `mops_segments` | job | — | both stages over a chunk of filers |
| `mops_filers_floor` | schedule | — | each filer on its 30-day floor, with the shared list age; ships STOPPED until the drain is done |
| `every_mops_report_was_read` | check | — | never-read ERROR (EDINET's rule), behind-the-parser WARN |

- **Partitions:** `mops_filer`, dynamic, keyed by company code. A run covers 10 filers: a list plus
  up to 13 reports each, at 7 s a request, fits a 900 s budget.
- **Due rule:** a listed `AI1` Q4 report from FY2013 on that is not read at the current parser
  version, or that the list now dates later than raw's fetch (a corrected re-upload under the same
  file name).
- **Refusals:** a `查詢過量` page (HTTP 200) is a refusal. It stops the run and marks nothing.

## 4. Low-level design

- **`providers/mops.py`:**
  - `report_list(code)`, `report_link(code, filename)` and `report(path)`;
  - big5 bodies are kept as sent;
  - the refusal page is classified by its text, never as an absence;
  - every request goes through http-cache's `/mops/` location, uncached: raw keeps every answer,
    and the link is one-time.
- **`facets/mops.py`:**
  - the list parser (file name, period, edition, size, ROC upload date);
  - registry SQL, due SQL and row builders, as `facets/cninfo.py`.
- **The reader: `cn_note` takes a dialect.** The heading, unit, year, page-hint and prefix rules
  become one object. China's is the default, so China reads exactly as before (gated over its held
  reports). Taiwan's adds:
  - ROC years: `114年度`, `民國114年`, `114年1月1日至12月31日`, all +1911;
  - units: `單位：新台幣仟元`, plus a table's own `(百萬元)`, which applies to that table only;
  - `$` items dropped, `($ 1,194,106)` read as negative;
  - **tables whose total is a ROW** (the product and geography tables, members as rows and years
    as columns), anchored on that row as the segments-as-columns tables are on their total column.
- **`cn_child`** gains the reader to call (`cninfo` | `mops`), so MOPS reports are read under the
  same memory and time limits.
- **The period** comes from the file name and the list's fiscal calendar (`曆年制` is December). A
  non-calendar filer is counted and left unread, with a note.

## 6. Dependencies and isolation

None new: pypdfium2 is already in the image, and the child process isolates each PDF.

## 7. UI

`memberLabel` passes `mops:` names through as written (muffin-ui), as it does for `cninfo:`,
`edinet:` and `esef:`. The business-lines section needs no other change.

## 8. Observability

- **Grafana:** `segments.json` reads every `every_*_was_read` check and `*_segment`
  materialization, so MOPS appears by name. The provider metrics carry the `mops` label.
- **market-verify:** `check_segments_reconcile.py` gains `mops` in its per-regulator sample.
- **Disk:** ~24 GB of raw, watched by the existing alert.

## 9. Gaps and deferred notes

- Financial holding companies (decision 3).
- Non-calendar fiscal years, counted in the drain and decided from that count.
- The IFRS 15 disaggregation note (`客戶合約收入之細分`), the only split of a single-segment
  company such as TSMC. TSMC is already served through the SEC. **Since step 2** it is read where
  its sections name their kind (Wiwynn); the shapes still unread are measured from the drain.

## As built — steps 1 and 2 (2026-12-13/14)

**Step 1** shipped as muffin-deployment#598 (deployed): control rows, the `mops` vocabulary, the
`/mops/` cache location, the guard test.

**Step 2** is muffin-ingest#258. Two departures from §4:

- **The reader is its own module, `facets/mops_note.py`, not a `cn_note` dialect.** It reuses
  `cn_note`'s item and line primitives and `segment_note.read_grid`, and leaves China's reader
  untouched, so no gate over China's reports was needed. Taiwan differs in more than words: a `$`
  before a column's first figure, two figures in one item, year columns, and the type described
  below.
- **The revenue note (`收入之細分`) is read** where it sets its sections by kind (`主要地區市場`,
  `主要產品`): that is where a one-segment company such as Wiwynn states its regions. §9's note
  shrinks to the shapes still unread.

**The gate.** Over the FY2025 reports of 30 large companies held on the node, the first version
placed a split for **9**. The rest set the same two shapes in other type. Each rule was written
for one company and tested on its captured pages (13 fixtures), and 27 of 27 mutations are caught.
After them, **28 of 30 place a split, none lost**; gained member names were read by eye:

| Rule | Found on |
|---|---|
| headings are a stack by level, so a metric on a numbered line keeps the kind above it | MediaTek |
| a metric named on the lines above a years table, or only in its caption (not where the caption names assets too) | FPCC, Largan, Unimicron, Yageo, Accton, Chunghwa |
| a total row with no label closes its block when it is the members' sum | Chunghwa, Wiwynn, Unimicron, Yageo, Accton, Uni-President |
| a section is a label alone naming a metric or a kind, or set left of its rows; products nested under segments are not one split | Largan, Chunghwa, Wiwynn |
| a header set as distributed text, wrapped over up to four lines, or printed in two halves is read by the figure columns under it | Chunghwa, Unimicron, Taiwan Mobile, Advantech, Uni-President |
| years spread across the page; revenue beside balance dates; sub-headers named by the figure columns under them | Uni-President, Yageo, Accton |
| a unit stated in a page header's words (`以新台幣仟元為單位`) | MediaTek |
| one adjustment rule for every pairing of 調整, 調節, 沖銷, 銷除; a caption is not the first half of a row's label | Asia Vital, Unimicron |

The vocabulary changes ship as muffin-deployment's
`20261214130000_taiwan_s_revenue_note_and_its_other_spellings_are_read.sql`, which deploys before
the live tiny subset. Still unread: Global Unichip and HonPrecision, which report one segment and
print no split.

## As built — step 3, the live tiny subset (2026-12-18)

- **Shipped:** muffin-ingest#258 and #259 rolled at 21:58 UTC, and muffin-deployment#599 deployed at
  21:40. The registry `security_mops_filer` mapped **529 filers**.
- **Backfill `cqllnhxf`** over 2317, 2308 and 1301: 3 runs, SUCCESS, 344-389 s each.
  - **Stage 1:** each company's list and 13 annual reports (FY2013-FY2025), all answered. The
    outcome counters sum to what was named. Held: 99.0, 59.6 and 49.5 MB.
  - **Stage 2:** 13 reports read each. Facts placed 195, 143 and 111; unplaced 100, 0 and 32.
- **Served FY2025 splits**, all TWD and source `mops`:
  - Hon Hai: 4 segments (鴻海母集團 NT$4.23T, 50.1%), 4 products and 10 regions;
  - Delta: 4 segments (電源及零組件事業群 NT$280.0B) and 5 regions;
  - Formosa: 6 segments (塑膠部 NT$61.8B) and 3 regions.
- **Hon Hai's stock page**, rendered against live data after muffin-ui#152 deployed:
  - names are shown as printed;
  - products and regions sum to its NT$8.10T revenue;
  - the segments' shares are stated of the NT$8.44T they total before eliminations, as the page says.
- **The older reports mostly read no table.** Reports with no rows: 1301 FY2013-2019 and FY2021;
  2308 FY2013-2015 and FY2017-2018; 2317 FY2013-2020. On these three companies there are three
  causes:
  - Hon Hai FY2013-2020: the fonts are Type 1 subsets of TrueType fonts (`TT261o00`) with no
    `ToUnicode` map, so the text layer is glyph codes rather than characters. It cannot be read
    without OCR.
  - Formosa FY2016 and FY2021: scanned pages, with no text layer at all (66 of 67 pages empty).
  - Delta FY2015, FY2017 and FY2018: the note is read, but every table is refused for want of a
    unit. The statements' unit headings are outside the text layer, and the reader looked only in
    the first 40 pages, while the first unit line is a schedule's at page 101+. FY2013 and FY2014
    state no unit in text anywhere.

  How often each cause occurs over the 529 filers is measured on a random sample:
  [note](../deferred/2026-12-18-older-taiwanese-reports-read-no-table.md).

## Rollout

| # | Repo | Change | Gate |
|---|---|---|---|
| 1 | deployment | control rows, vocabulary, `/mops/` cache location, guard test | node replay with mutations |
| 2 | ingest | provider, facets, `cn_note` dialect, `cn_child` reader, defs, tests | unit tests; gate over China's held reports (0 changed); MOPS fixtures read |
| 3 | ops | deploy, roll; tiny subset live (2317, 2308, 1301) | counters sum; splits reconcile |
| 4 | ops + deployment | registry, backfill drain, enable `mops`, floor on | yield re-measured against 156 / $2.03 T |
| 5 | muffin-ui | `memberLabel` passthrough | `segment-label-check`; Hon Hai rendered |
| 6 | all | docs, skills, memory, deferred notes | — |

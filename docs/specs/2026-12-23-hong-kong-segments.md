# Hong Kong's segments from HKEXnews annual reports (Phase 6c step 10)

Status: APPROVED 2026-12-23. The user chose Hong Kong as the next source the same day, over Australia,
Switzerland and Germany, and stopping. Follows the Phase 6c spec
(`2026-11-26-more-segment-sources.md`), its Taiwan step (`2026-12-13-taiwan-segments.md`) and option
G's note (`docs/deferred/2026-11-26-english-annual-report-pdfs-are-the-last-segment-source.md`).

## Context

1,116 equities over $2 bn ($15.8 T) hold no revenue split and no filer at an enabled regulator. Hong
Kong is the largest group with one official place to find its reports. What is built here is an
**English PDF reader**, so Australia, Singapore and others would later need only their own discovery.

## 1. Current state, measured 2026-12-23

| `.HK` equities | All | Over $2 bn | Over $2 bn, no split |
|---|---|---|---|
| All | 531 | 242 | 182 ($2.25 T) |
| No filer at any regulator | 414 | 153 | 153 ($1.77 T) |
| SEC filer | 56 | 44 | 20 ($0.42 T) |
| CNINFO filer (the A-share's) | 69 | 51 | 9 ($0.06 T) |

**453 securities** hold no split from any regulator for the last three years. They are the target.

## 5. The provider, measured from the node on 2026-12-23

- **The whole market in one request.** `GET www1.hkexnews.hk/search/titleSearchServlet.do` with
  `stockId=-1`, `t1code=40000`, `t2code=40100` (annual reports), `lang=EN`, a date window and
  `rowRange=6000` returns every annual report filed in the window as JSON: 2,762 for 2026 in 2.0 s.
  It states `recordCnt` and `hasNextRow`, so a short answer can be told from a whole one. With
  `rowRange=100` it returned 100 of 1,127 and `hasNextRow: true`.
- **Each row** names the stock codes (a counter in another currency beside the first:
  `00700<br/>80700`), the title, the file's link, its size (`4MB`) and the publication time (Hong Kong).
- **History** starts with reports filed from mid-2007.
- **Uncached by its own headers** (`no-store`). No refusal seen over ~40 list requests at 2 s and ~60
  documents at 1.5 s; the limit is not known.
- **For our 453 companies:** 6,093 rows since 2007, **39.2 GB**. By the year filed:

  | Filed | Rows | GB | Cumulative GB |
  |---|---|---|---|
  | 2024-2026 | 1,300 | 12.3 | 12.3 |
  | 2017-2023 | 2,537 | 17.3 | 29.6 |
  | 2010-2016 | 1,806 | 8.4 | 38.0 |
  | 2007-2009 | 450 | 1.2 | 39.2 |

- **What the category also holds:** summary financial reports, supplemental and clarification
  announcements, revised reports, and 120 rows filed as several files behind an HTML index (one of ours
  a year since 2022, up to 15 a year before 2012).
- Seven of the 453 list nothing since 2025. The largest, 00087, is Swire Pacific's B share: its reports
  are filed under the A share's code (00019) alone, so a share class needs the issuer link. Most of the
  others are recent listings.

### The reports

- **They are text.** Every report opened had a text layer, 129-404 pages.
- **Two table shapes, both known to the shared reader:** segments across with the total last, and
  members down with the years across. The unit is printed over each column (`RMB'Million`, `HK$M`).
- **The segments add up to an independent figure.** The same report prints the audited income
  statement. A prototype takes its revenue line for both years as the anchor and hands the note, rebuilt
  by `positioned.rebuild`, to Europe's reader with Europe's vocabulary. On 13 FY2025 reports it
  placed a split for 5 (CITIC, Swire Pacific, Xinyi Glass, AIA, 02367), both years each, in about 2 s a
  report. Why the others placed none:

  | Cause | Companies |
  |---|---|
  | took a five-year summary for the statement | Tencent, OOIL, Iluvatar |
  | statement not found (bilingual, or titled another way) | Tingyi, 00960, Swire Properties, BOC Hong Kong |
  | statement states insurance revenue and total income | China Re |

  And in the splits placed, header fragments glued to names (`(Continued) Compre…`, `For the year
  ended…`) and wrapped names split (`Automobile` over `glass`).

### Older reports read as well as new ones

Taiwan's lesson: a reader gated on one year says nothing about the others. So 24 companies across the
size range were sampled at five filing years (78 reports, all with a text layer), with the
statement finder told to skip five-year summaries and start after the auditor's report:

| Filed | Reports | Statement found | Split placed by the prototype |
|---|---|---|---|
| 2010 | 14 | 11 | 8 |
| 2014 | 16 | 9 | 8 |
| 2018 | 16 | 11 | 9 |
| 2022 | 16 | 11 | 8 |
| 2026 | 16 | 11 | 9 |

The same companies fail in every year (Tencent 00700's note is read but its statement is not found; Chow Sang
Sang 00116, China Resources Building Materials 01313 and Hisense 00921 print bilingual or differently
titled statements), so each rule added is worth its whole history.

## Decisions (the user, 2026-12-23)

| # | Topic | Decided | Rejected |
|---|---|---|---|
| 1 | History | **Every report since 2007** (6,093 rows, 39 GB), and the data volume grown by 40 GB (~$1.70 a month) so it stays under its 80% alert | last 10 years (30 GB); last 3 (12 GB) |
| 2 | Source | **Hong Kong**, with an English PDF reader reusable for other markets | Australia; Switzerland and Germany; no more sources |

Defaults stated, not asked: every `.HK` equity without a split from another regulator, large or not; the
English edition (a Chinese one is filed beside it); PDFs kept whole for good, as for every regulator.

## 2. Data model

No new table. HKEX is a regulator in the segment family, written through `file_filing`.

| Row | Value |
|---|---|
| `data_source` | `hkex`: "HKEXnews — Hong Kong Exchanges and Clearing's disclosure site" |
| `disclosure_source` | `hkex`, enabled once a tiny subset has been read live |
| `disclosure_coverage` | `hkex`, `HK`. A Chinese or Cayman company with an HK line is reached by its listing, not its country, so coverage is by holding a filer |
| `filing_form` | `hkex`, `AR`: annual, carries segments, kind `accounts` |
| `segment_parser` | `hkex`, 1 |
| `segment_axis` | `hkex:segments` (business), `hkex:products`, `hkex:geography` |
| `segment_note_rule` | regulator `hkex`: Europe's English rows, plus Hong Kong's spellings (`Turnover`, `Segment revenue`, `Mainland China`, `Hong Kong`, `Macau`, `Elsewhere`) |
| `security_filer` | `hkex`, the five-digit stock code |
| `security_filing` | `accession_number` the file's own name (`2026040901231`), `report_date` the year end, `filing_date` Hong Kong's publication date, `report_url` the link |

**The currency is the one printed over the columns**, never the listing's: Tencent reports in RMB and OOIL
in US$, both quoted in HK$.

**One regulator per company** (Phase 6c decision 2, applied to a third market): the registry skips a
security that already holds a placed revenue split from the SEC or CNINFO for a recent year. A share
class whose reports are filed under its sibling's code (Swire Pacific's 00087) comes through the issuer
link, as it does for the other regulators.

## 3. Architecture

Discovery is partitioned by the provider's grain (the market, by filing year), documents by company:

| Asset / def | Stage | Partitions | Pool | What |
|---|---|---|---|---|
| `security_hkex_filer` | registry | — | `sql` | `security_filer('hkex', code)` from `.HK` provider symbols; no provider call |
| `raw_hkex_report_list` | 1 | filing year | `hkex` | the whole market's annual reports of a year: one request, kept as sent |
| `hkex_filing` | 2 | filing year | `sql` | `security_filing` rows for our companies |
| `raw_hkex_filings` | 1 | `hkex_filer` | `hkex` | each due report's PDF, kept whole, one row a row group |
| `hkex_segment` | 2 | `hkex_filer` | `sql` | the reader in a child process, `rescale_misstated_units`, `file_filing` |
| `hkex_report_list_daily` | schedule | — | — | the current year's list, weekdays after Hong Kong's close: one request |
| `hkex_reports_due` | sensor | — | — | filers with a report unread, or read at an older parser |
| `new_hkex_filers` | sensor | — | — | adds grid keys |
| `every_hkex_report_was_read` | check | — | — | never-read ERROR, behind-the-parser WARN |

- A list is complete only when `hasNextRow` is false and the rows equal `recordCnt`. Otherwise the
  run fails: a cut list would read as companies filing nothing.
- A title naming a supplement, clarification or summary report is kept in raw and not filed as `AR`.
  Two reports for one year: the later one is read (revised reports).
- 120 reports of 6,093 are filed as several files behind an index. Counted as `multi_file` and left
  unread, with a note.

## 4. Low-level design

- **`providers/hkex.py`**: `report_list(year)`, `report(path)`. An HTML page where JSON or a PDF was due is a
  refusal, never an absence. 3 s between requests.
- **`facets/hkex.py`**: list parser (codes, title, size, publication time), registry and due SQL, row builders.
- **`facets/en_note.py`**, the reader:
  1. page text finds the audited statements and the note's pages; only those are itemised (~2 s a report);
  2. **anchors from the audited statements**: revenue, operating profit, profit before tax, total assets,
     both years, in the unit printed over the columns;
  3. the note's pages rebuilt by `positioned.rebuild` from `cn_pdf.page_items`, both unchanged;
  4. `segment_note.read_note` with the `hkex` vocabulary, as Europe's lane calls it: a split is placed
     only where it adds up to an anchor. A table the anchors do not reach falls back to its own printed
     total, as China's and Taiwan's do;
  5. Chinese text beside an English label is dropped from it (bilingual reports).
- **`cn_child`** gains the reader to call, so a report is read under the same memory and time limits.
  64 MB size gate: two of the 6,093 are larger.

## 6. Dependencies and isolation

None new.

## 7. UI

`memberLabel` passes `hkex:` names through (muffin-ui), and the filing link opens HKEXnews. Nothing else.

## 8. Observability

`segments.json` picks the lane up by name; `check_segments_reconcile.py` samples `hkex`;
`muffin-disk-filling` watches the volume (see decision 1).

## 9. Risks

- **A segment total that equals revenue by coincidence** is the prototype's weakest case (Swire
  Pacific's regions filed as business segments). The kind audit and duplicate-key count run on every gate.
- **HKEXnews may limit us**; the pace is a guess until a drain has run. A refusal stops the run and marks
  nothing.
- **Rollback:** stop the schedule and sensor, disable `disclosure_source.hkex`, delete by `source_code`.

## Rollout

1. deployment: control rows, `/hkex/` cache location, guard test.
2. ingest: provider, reader, lane; the reader gated over the 78 sampled reports, every split read.
3. A live tiny subset (Tencent, CITIC, Xinyi Glass), stock pages rendered.
4. Enable, drain, floor on.
5. Gate again over the whole drain; second parser version.
6. Docs, note for what stays unread.

## As built

**2026-12-24.** muffin-deployment#623 (deployed 11:11 UTC, volume 340 -> 380 GB online) and
muffin-ingest#287 (rolled 11:52).

| Step | Run | Result |
|---|---|---|
| Registry | `00baf648` | 531 Hong Kong equities; 453 mapped, 78 already another regulator's |
| Lists, 2007-2026 | `ndzdyhyl` | 33,936 reports of the whole market in 20 requests; 6,093 rows ours, 120 filed in several files, 28 not annual reports; **5,961 filings of 447 companies**, 2007-06-28 to 2026-12-22 |

`new_hkex_filers` ticked as the image rolled, before the registry had run, and its interval is six hours; the
453 keys were added by hand, with the mutation the sensor makes.

**The reader, against every stored report.** The first live companies showed what 209 sampled reports had
not, so each later version was compared with the one before over everything held:

| Change | Found by | Effect |
|---|---|---|
| A unit in words ("All amounts in Hong Kong dollar thousands"); no unit found stores nothing (muffin-ingest#290) | Xinyi Glass, 13 years stored 1,000 times too small and all adding up | a unit is never assumed |
| Grouped tables, revenue notes on pages that never say "segment", section tabs in the text, reversed text, units per table (#293) | 243 reports of 69 companies the first reader read badly | 93 -> 170 with a split, none lost |
| A list crossing two splits is read last (#293) | First Pacific, whose divisions were served as `Sale of goods – Infrastructure` | its own two divisions |
| The year end is the day the statement says the period ended, else a month end, always before the report's publication (#296) | CK Infrastructure's 2025 figures filed under 2026, Link's March year under July | 51 of 4,323 reports were filed under a wrong date |
| A statement is read from its text where no column holds it; a line of one kind of figure is no total of another (#296) | CLP, VTech, Rusal, Far East Horizon, Guangzhou R&F, Huabao | units and revenue lines corrected |
| A line over its parts totals them; the revenue note no longer takes its kind from the segment note's last sentence (#296) | Rusal, AsiaInfo, Tianli, and most product splits gained that day | 24 of the 194 reports with a statement and no split |

**Version 4 (muffin-ingest#296, rolled 2026-12-24 23:06), over every report held:** 5,015 reports of 447
companies, 0 errors. 4,709 reports hold a split (3,773 by business) and so do 438 companies. Over the 4,325
that version 3 also read: 3,922 -> 4,074 with a split; 299 gain a product split, 162 a business one, 37 a
geographic one. One loses its split: Sun Art FY2019, goods against rent under a broken label.
Year ends: 4,987 fit the publication date, 21 are reports really published late, and two are wrong
(CLP 2008, Henderson Land's 18 months to December 2009).

**What the reader does not read, and why:**
- an infographic instead of a table (China Resources Beer 2023);
- two pages printed side by side (CK Asset and CKI FY2024);
- a font whose characters do not decode (Dongyue 2017, China State Construction 2020, most of Arta);
- columns named one letter-block above another (Vitasoy 2015 and 2016), and Giordano's regions down the
  rows beside `Sales` and `profit`.

Most of the other 306 have nothing to read: one segment and one kind of sale (China Lilang, Pacific
Basin, MGM China), or no revenue yet (CStone, Everest).

**The lane runs by itself** since muffin-ingest#295 (rolled 2026-12-24 17:24): the day's list on weekdays at
15:10 UTC, and `hkex_reports_due` in waves of five chunks at priority −2. `segment_parser` `hkex` 3
(muffin-deployment#627).

**Two first writes were cut off by memory kills** (03633, 03998) and failed every run over them. Every raw write is
now moved into place (#294), and the worker has 5 GB.

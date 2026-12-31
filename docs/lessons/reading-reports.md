# Reading a report's tables, by regulator

Read this before working on: the readers for China, Japan, Europe, Korea, India, Taiwan, Hong Kong and Brazil.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **"PDF" IS A STATEMENT ABOUT THE TRANSPORT, NOT ABOUT THE DOCUMENT — and China was rejected on
  the wrong one.** Migration 183 recorded CNINFO as not viable for segments because every filing is
  a PDF, which was measured by checking `adjunctType` and never by opening one. Measured on the
  documents 2026-09-07: they are **TEXT PDFs**, and the **CSRC MANDATES**
  `主营业务分行业/分产品/分地区情况` in every A-share annual report — a standard form, not
  per-company scraping. Yangtze Power's industry split reconciles to **99.7%** of consolidated
  revenue (the gap is 其他业务, which is exactly the 主营业务/营业收入 distinction, not an error);
  LONGi's five-member product split reconciles **exactly** to its industry total. Extraction costs
  **166-168 ms and under 140 MB** against the 90s/256MB worker, because the table sits on page
  13-23 and the scan stops there. **`capability = 'none'` for CN went 2,311 -> 0.**
- **AND IT HAS TO BE READ FROM POSITIONS, NOT TEXT, WHICH IS THE WHOLE DIFFICULTY.** One Yangtze
  row occupies THREE visual lines with the money in the MIDDLE — `境内水电` / `75,661,563,315.43
  25,881,578,129.36` / `行业` — so a line-based regex yields the segment `行业` ("industry") with
  the right number beside it: a wrong answer that looks entirely ordinary. Rows are rebuilt from
  item coordinates, and **column boundaries are MIDPOINTS between the header labels**, because a
  money value is right-aligned and therefore begins to the LEFT of its own header label; using the
  label's x put revenue in the name column and shifted every metric one place, finding every member
  and reporting all of them wrong. A name-only line is a PREFIX before the money and a SUFFIX after
  it, bounded by adjacency — handling only one of the two loses the row or merges two.
- **CNINFO FILES THREE DOCUMENTS UNDER ONE CATEGORY AND WE STORED THEM AS ONE.**
  `category_ndbg_szsh` returns the full report, `年度报告摘要` (the SUMMARY — 5-16 pages against
  194-320, and it omits the mandated table entirely) and an ENGLISH edition. Of 8 companies
  sampled, only THREE held a full Chinese-language report; four were summaries and one was Kweichow
  Moutai's English edition, **which is the real reason no Chinese heading could be found in it** —
  not that Moutai discloses nothing. Attribution was sound throughout; only the document choice was
  wrong. `security_filing` has no title column, so `report_type` is the classification's only
  carrier and it has to be decided at ingest.
- **EUROPE HAS NO EDGAR EQUIVALENT FOR SEGMENTS, AND filings.xbrl.org LOOKS LIKE ONE.** It indexes
  25,675 ESEF filings with pre-converted xBRL-JSON that genuinely carries dimensions — and ASML,
  Nokia, Novo Nordisk and TotalEnergies FY2025 carry **431-872 facts and ZERO segment axes**
  (measured 2026-08-29). ESEF mandates *detailed* tagging of the PRIMARY STATEMENTS only; the IFRS 8
  segment note is **block-tagged as text**, so the numbers are not machine-readable at all. Germany
  is not indexed. What DOES work is the 787 non-US securities filing a 20-F/40-F with SEC — Diageo
  parses to Spirits/Beer/Ready-to-Drink through `ifrs-full:ProductsAndServicesAxis` where Apple uses
  `srt:ProductOrServiceAxis`, which is why the axis allowlist is a control table. **Diageo also
  files in USD despite being British** (consolidated revenue 27,964,000,000 under `iso4217:USD`), so
  the reporting currency must be read from the unit and never inferred from the country.
- **TWO JURISDICTIONS, OPPOSITE ANSWERS, AND ONLY MEASUREMENT COULD TELL THEM APART — which is why
  the plan gated both.** With live API keys, 2026-08-29:
  **KOREA (DART) PASSES.** A full 7.1 MB XBRL instance with definition and presentation linkbases,
  carrying `ifrs-full:ProductsAndServicesAxis` (28), `SegmentConsolidationItemsAxis` (20),
  `SegmentsAxis` (16), `GeographicalAreasAxis` (8) — **the same axes the parser already handles for
  Diageo**. SK Gas's geography split reconciles exactly to 7,050,068,258,000 KRW. It needed one
  control-table row and three parser rules, not a new parser.
  **JAPAN (EDINET) FAILS, exactly like ESEF.** Nintendo's FY2026 annual report is a 3.66 MB
  instance with **8 distinct dimensions and ZERO segment axes** — equity components,
  consolidated/non-consolidated, shareholders, directors, share classes — and the same 8 for a
  small manufacturer, so it is the taxonomy rather than the company. The segment note is
  `jpcrp_cor:NotesSegmentInformationEtcConsolidatedFinancialStatementsTextBlock`: **escaped HTML in
  a text block**. Extracting it is per-filer HTML scraping with Japanese labels, a different
  reliability class from parsing XBRL. Do not assume a jurisdiction publishes XBRL means it
  publishes DIMENSIONED XBRL — three of the four checked (ESEF, EDINET, and FMP's paid feed) do not.
  **CORRECTED 2026-11-29: EDINET DOES TAG BUSINESS SEGMENTS.** Nintendo reports ONE segment, so its
  instance could not show a segment axis; most filers tag the split on `jpcrp_cor:OperatingSegmentsAxis`
  (see "Japan version 4, and the segments EDINET tags", below).
- **DART IS SLOW FROM OUTSIDE KOREA AND THAT IS A DESIGN INPUT.** Its 3.6 MB `corpCode.xml` timed
  out twice at 240 s (2.6 MB received) and a 1.2 MB XBRL took **115 s**, against EDINET's 3.66 MB
  in 6.5 s and SEC's 10.92 MB in 0.37 s. A Korean backlog is therefore bounded by transfer time
  rather than by a rate limit, and needs a much smaller page than `security-segments`' twenty.
- **THE DART API KEY IS NOT ON THE KEY-MANAGEMENT PAGE.** `인증키 신청/관리` shows only the
  application's status (승인/반려); the key itself is on **마이페이지 → 오픈API 이용현황**
  (`/mng/apiUsageStatusView.do`), beside the usage chart it needs the key to draw. EDINET's is
  issued at `https://api.edinet-fsa.go.jp/api/auth/index.aspx?mode=1` — `.aspx`, not `.html`, which
  redirect-loops — behind Azure B2C, and the registration screen needs pop-ups allowed for that host.

## The China reader, fixed against the edge (2026-11-15 and 11-16)


muffin-ingest#180, muffin-deployment#517. Record: the Phase 6 spec's *Step 4*.

- **A TABLE RUNS ONTO THE NEXT PAGE IN HALF OF CHINA'S REPORTS, AND A ONE-PAGE READER SERVES THE
  PART AS THE WHOLE.** Measured over 537 table pages: 256 run onto the next. With no other table to
  disagree, a partial table's own sum is the only total, so it reconciles to itself: 广州发展's
  first three industries were served as a full split by the edge. `join_pages` reads the next
  page below the table page, with the running header, its underline and the folios removed, and
  the border pair at the break dropped so a cut row is one cell again. Tables found went 1,189 →
  1,467 and reconciling ones 1,070 → 1,409. **Before trusting a reader that stops at a page, count
  how often the content does not.**
- **CNINFO'S EPOCH MILLISECONDS ARE BEIJING MIDNIGHT**, so read in UTC every announcement date was
  a day early. Read them in UTC+8.
- **THE SAME FIGURE CAN END A ROW OR A PAGE, AND ONLY ITS NEIGHBOURS SAY WHICH.**
  - A folio is a page number *alone on its line*: matching `^\d+$` near the foot also took the `7`
    of `7、华南区`.
  - A numbered line is a section heading only when its cell holds no revenue: `(1)燃煤发电及供热业务`
    is a row.
  - A one-decimal figure (`62,389.8`, its trailing zero dropped) is whole unless the next line in its
    column continues it. At a page foot it stays open on a page that prints money to the fen
    (彤程's `2,320,408,095.5` and the `5` opening the next page).
- **A HEADING SEEN AGAIN IS ANOTHER YEAR'S TABLE, BUT ONLY ONCE ITS FIRST TABLE HAD A HEADER.**
  厦门钨业 prints its 2024 tables restated, under the same headings, on the page after its 2025
  ones, and the page join made them this year's rows. Counting an axis as read at its heading was
  wrong twice: a section title `(1). 主营业务分行业情况` above the real heading ended the reading
  before the table, and `主营业务分行业情况的说明` after each table would have ended it before the
  next. Read is recorded at the header, and only a line ending with the heading counts.
- **TWO ROWS WITH ONE NAME UNDER ONE PARENT FAIL THE WHOLE UPSERT, AND TABLES DO IT ROUTINELY.**
  1225263103 lists `其他` twice at one level, and 江苏凤凰 lists `教材` once per industry under
  numbered group labels that carry no figures. Both rows are needed for the split to reconcile, so
  they are one member carrying the sum. The duplicate check first read 10 filings and then 0, once
  the dump recorded `parent_member`. **A parity dump must carry every column of the key**, or its
  duplicate count describes a different key.
- **A FIFTH OF CHINA'S REPORTS DO NOT USE THE MANDATED HEADING.** 143 of 716 state their split as
  `营业收入构成` (Shenzhen's format: one table, group rows, no cost column). Neither the edge nor
  this reader reads them; it is the largest coverage gap left
  ([note](../deferred/2026-11-16-a-fifth-of-china-s-reports-state-their-split-as-revenue-composition.md)).

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)


muffin-ingest#181–#183, muffin-deployment#518–#523. Record: the Phase 6 spec's steps 4–9.

- **A DRAIN'S FIRST RUNS ARE THE CHEAPEST PLACE TO LEARN A READER CANNOT READ HALF THE
  POPULATION, AND ONLY A COUNT SPLIT BY THAT POPULATION SHOWS IT.** CNINFO pass 1 reported `read`
  714 and `no_table` 643 after 11 runs, which reads as a reader finding tables in about one report
  in ten. Split by exchange it was **0 of 562 Shenzhen reports against 61 of 163 Shanghai ones**:
  Shenzhen prints no mandated heading, only `营业收入构成`. The golden set had said 20% of reports
  use that table; it is every Shenzhen report, and Shenzhen is half the filers. Draining on would
  have marked them all read with nothing in them. **Before scaling a lane, split its no-result
  counter by the population's natural dimension (exchange, market, regulator).**
- **A READER GATED ON THE WHOLE POPULATION FINDS SHAPES A SAMPLE CANNOT.** Reading all 624 Shenzhen
  reports pass 1 had fetched, then all 716 golden ones, found eleven shapes a 30-report sample had
  not: a figure printed one digit group per item; an elimination's minus flush against its figure
  or alone on the line above; a share label split over two lines; Kangxi radicals for ideographs;
  `营业总收入构成` and `营业收入与构成`; a table in 千元 printing whole numbers; a group label the
  reader does not know; an orphan `其中` at the top of a group; and a cover printing `2025 年度报告`
  rather than `2025年年度报告`, which dropped readable tables for want of a period. After them:
  610 of 615 Shenzhen reports read have facts (the 5 are a bank and a broker), 609 reconcile in
  every group, and the golden set changed only by gaining 141 reports.
- **A FIGURE CAN ARRIVE IN PIECES, AND A READER THAT PLACES ITEMS BY WHERE THEY END CANNOT SEE
  IT.** Yunda prints `48` `,` `543` `,` … as separate items, gapping and overlapping by 0.06 pt in
  turn, so the first groups ended left of the amount label and were read as name. Join flush pieces
  only while they still make a figure, so two cells side by side stay two. **Measure the gaps;
  "flush" was ±0.06 pt, not 0.**
- **SOME PDF FONTS DRAW KANGXI RADICALS FOR IDEOGRAPHS** (`营业收⼊构成`, U+2F0A for 入). NFKC maps
  them back, but applied to all text it also turns full-width brackets and colons into ASCII and
  renames members read before, so it is applied to the radical blocks (U+2E80–U+2FDF) alone.
- **A HEADING SEARCH BY TEXT CONTAINMENT PICKS THE PAGE BEFORE THE TABLE.** The phrase appears in
  prose; read from that page with the next one joined, a table running onto a third page is cut.
  A candidate page carries the heading as a line of its own.
- **Left unread, on purpose:** brokers' `营业总收入构成` by business line (no group labels to say
  which axis), and 卓胜微's table, which prints industry, products, regions and sales mode with no
  group labels at all, each summing to 100%. Inferring the groups from running sums would be
  guessing the axis names.
- **NSE MOVED ITS API TO `www.nseindia.in`** (a 301 from `.com`); the archives answer on both. A
  redirect counts as a refusal, so the move failed loudly instead of being followed.
- **NSE LISTS A RESULT WITH NO XBRL AS `…/corporate/xbrl/-`, AND THE EDGE FILED THAT LINK AS A
  FILING**, once per company: 440 rows marked read that were never instances.

## Reading what the readers got wrong (2026-11-22)


muffin-ingest#194, #195, #196; muffin-deployment#536, #537. Records:
`docs/deferred/2026-10-04-the-historical-segment-backlog-is-rising.md` (step 6) and
`docs/deferred/2026-11-22-some-cninfo-tables-read-the-prior-year-as-revenue.md`.

- **A SPLIT CAN RECONCILE AND STILL BE THE WRONG YEAR.** 16 CNINFO reports stored LAST year's
  amounts under this year's period, and every split reconciled, because the reader took last
  year's total as the target too. A column shift that moves the parts and the total together is
  invisible to reconciliation. The tell was elsewhere: this year's amount and share fused into the
  member name (`cninfo:其他业务16,327,089.580.36%`). **A money figure inside a name is a column
  misread, whatever the arithmetic says.**
- **A LABEL CAN BE SET GLYPH BY GLYPH.** Those 16 print this year's `金额` as two items (`金`,
  `额`) and last year's as one, and the reader matched the label by its exact text, so the first
  amount column it found was last year's. `_label_starts` matches a label run across items. Look
  for that before concluding a table has no header.
- **A TWO-UP PAGE PRINTS TWO PORTRAIT PAGES ON ONE LANDSCAPE SHEET.** 上海家化 FY2017's cash-flow
  table sat beside its segment table. Its text joined the member names, and its `说明` ended one
  table before its first row and the next after its second. Once a table's header is read, only
  its own horizontal extent belongs to it. The values had reconciled throughout; only the names and
  the missing tables showed it.
- **A MANDATED TABLE CAN PRINT WHOLE NUMBERS IN 千元, AND WRAP THEM.** 中国中铁 sets
  `1,095,921,752` as `1,095,921,7` over `52`. The rule that already read whole figures in the
  composition table had been scoped to it alone, so the mandated table yielded nothing, and the
  prose after it was read as rows. A whole figure has to be judged with what its column already
  holds, not one fragment at a time.
- **A READER FIX MAY RECOVER MORE THAN THE CASE IT WAS WRITTEN FOR, SO RE-QUEUE THE NO-RESULT
  ROWS TOO.** The whole-number rule, written for 中国中铁, made 8 of the 35 golden reports that
  had read into no facts yield reconciling splits: 中国神华, 中国国航, 工业富联, all large and in
  千元 or 百万元. Production held 4,147 full reports read into no rows, so the re-queue takes them
  as well (4,198 in all). Count a reader change's gains among the no-result reports, not only its
  fixes among the broken ones.

## The regulator floors check the list's age (2026-11-23)

(The day's main subject is in [dagster.md](dagster.md#the-regulator-floors-check-the-lists-age-2026-11-23).)

- **A REGULATOR'S OLDER REPORTS USE OLDER TABLE FORMS.** CNINFO's page 2 holds ~8 full reports a
  filer from 2003-2019. The current reader reads 0 of 5 of them, because they print the split as
  `主营业务分产品情况表` with `主营业务收入` columns (2005) or as a combined `分行业或分产品` table
  (2008). Before walking any regulator's history, read a few of its oldest documents with the
  current reader. ([note](../deferred/2026-11-15-cninfo-reads-only-the-newest-search-page.md))

## China's older reports, and a year read from the wrong line (2026-11-23)


muffin-ingest#199 (rolled 19:54 UTC), muffin-deployment#539 and #540.

- **A KEY WITHOUT THE ACCESSION LETS A MISDATED REPORT OVERWRITE A REAL YEAR, AND A RE-READ CANNOT
  UNDO IT.** The CNINFO reader dated a report by the first year it found before `年度报告`. It
  missed covers that letter-space the title (`2010 年 年 度 报 告`) or write the year in Chinese
  numerals (`二零二五年年度报告`, with `〇`, `○` or `零` for zero), and then took a later mention of
  last year's report. 234 reports were filed two or more years early (紫光股份's FY2025 as FY2024).
  `security_segment` omits the accession, so each one overwrote its company's real rows for that
  year. The writer never overwrites a key a newer filing holds (`_held_by_newer`), so the real
  report, re-read first, would find its keys held and be marked read with its rows gone. The repair
  deletes the misdated rows **before** the re-queue, which is what their own re-read would retract,
  and makes the drain's order irrelevant. Dry run on production: 3,332 rows deleted, 6,924 reports
  re-queued over 1,645 securities.
- **A FILER'S OWN UNIT LINE CAN BE WRONG, AND THE TABLE ALONE CANNOT SAY SO.** 航天长峰 heads a
  table `单位：元` over figures its own text states in 万元, so 25 splits are stored at 1/10,000. A
  rule over the table cannot separate that from a small company; only the company's revenue can
  ([note](../deferred/2026-11-23-some-cninfo-tables-state-yuan-over-figures-in-ten-thousands.md)).

## Phase 6b's contract, and two more ways a cover misdates a report (2026-11-25)

(The day's main subject is in [providers-and-cache.md](providers-and-cache.md#phase-6bs-contract-and-two-more-ways-a-cover-misdates-a-report-2026-11-25).)

- **A STOCK CODE CAN RUN INTO THE YEAR ON A COVER.** `0020532010年年度报告` (stock code 002053,
  year 2010) was read as 2053. #199's first rule took the first plausible year in the digit run.
  #201 takes the last one, so 6007202010 is 2010 and 2000792011 is 2011. On production, 11 reports
  were dated after their own publication. A report's year cannot follow its publication, which is
  the re-queue's test (#543).
- **A UNIT LINE CAN DROP ITS COLON.** Older reports print `单位（万元）`, and `_UNIT` required
  `单位：`, so those tables were read in yuan. CNINFO pass 7, the first to walk the older search
  pages, made 67 reports hold a placed revenue split under 10 m yuan, 42 of them FY2007-2011.
  #200's check against stored revenue rescales such a split once the year is right, and #201
  reads the unit as printed.

## A customer's revenue read as a total, and units drawn in pieces (2026-11-26)


muffin-deployment#546 (DART), and the CNINFO older-forms branch.

- **A RE-READ OF AN EDGE-READ FILING IS A RE-FETCH.** Raw holds only what a Dagster lane fetched,
  so the 883 DART reports #546 re-queued mostly have no archive on disk, and stage 2 alone reads
  nothing. Re-queue, then drain stage 1 alone on the provider's pool, then stage 2.
- **A UNIT LINE CAN BE DRAWN AS SEVERAL ITEMS, AND NONE OF THEM NAMES A UNIT.** 000735 FY2011
  draws `单位：（人民币）万元` as `单位：`, `（人民币）`, `万` and `元`. `unit_stated_last` matched
  one item at a time, so the unit carried to the next page was lost and the table was stored in
  yuan. It now reads lines (the ~3 pt buckets `parse_segment_page` reads). Older tables also state
  their unit only in the column header (`营业收入（万元）`, a `（万元）（万元）` line), which no
  `单位` pattern can match. **And the header is deeper than a fixed band:** 002020 sets four
  header lines over 31 pt, its unit 15.6 pt under the revenue label, so the first version's 15-pt
  window missed all five of its reports in the gate. The block is read from the labels down to
  the first row instead.
- **CORRECTION: EUROPE'S ESEF AND JAPAN'S EDINET ARE VIABLE FOR SEGMENTS, THROUGH THE TEXT
  BLOCK.** This file records both as failing because their segment notes carry no dimensions (the
  2026-08-29 entries). True, and incomplete: a block-tagged note's value is the note's own HTML
  table. Measured 2026-11-26: L'Oréal's block in filings.xbrl.org's xBRL-JSON sums four divisions
  to its 44,052.0 €m group total, 18 of 24 large European companies sampled by LEI hold a revenue
  table, and Toyota's EDINET note sums three segments exactly to 45,095,325 百万円. The same mistake
  as China's "PDF": a statement about the transport, not the content. Options and measurements:
  [docs/deferred/2026-11-26-where-the-missing-segments-can-come-from.md](../deferred/2026-11-26-where-the-missing-segments-can-come-from.md).

## EDINET goes live, and one regulator per company (2026-11-27)


muffin-ingest#210 and #211, muffin-deployment#554-#556. Record: the Phase 6c spec's step 5.

- **A NOTE'S CONSOLIDATED COLUMN HAS SEVERAL NAMES, AND THE FIRST LIVE READ FOUND ONE.** The total
  pattern held `連結` and `合計`; Tokio Marine heads its consolidated column `連結合計`, so it was
  read as a member and the split could not reconcile. `連結計` is the same column. Only a live
  read of a real company found it; the fixtures had the tidy spelling.
- **A MATCH TOLERANCE MUST FOLLOW THE TABLE'S ROUNDING, AND A TOLERANCE IN UNITS ALONE ADMITS NEAR
  MISSES.** A note printed in 百万円 rounds every cell, so its members miss the tagged total by up
  to one unit per member. The slack is `scale × (members + 1)`, bounded by 0.05% of the total. A
  slack in units alone made a line that matches no tagged fact read as a split, which an existing
  unit test caught.

## China's segment note (2026-11-27)


muffin-ingest#212 and muffin-deployment#558. Record: the Phase 6c spec, "Step 6 as built".

- **XBRL'S 0.5% TOLERANCE LETS A SUBSET PASS IN A TABLE STATED TO THE UNIT.** Bank of China's 2024
  members without 投资银行业务 came within 0.42% of its gross total. A note must add up within its
  own rounding (one unit per member plus one), which is `read_grid(to_rounding=True)`. A gross row
  beside an elimination column is matched to its total less the eliminations: both figures are
  offered as anchors, and the members' sum chooses.
- **A HEADING IS LOCAL TO ITS PAGE AND THE NEXT; A UNIT IS STATED ONCE FOR THE WHOLE NOTES.**
  Resetting both across a gap in the pages read lost SF Holding and Qilu, whose unit is printed 60
  pages before the segment note. Resetting neither carries `23 分部报告` from the accounting
  policies onto a table 100 pages on.
- **A TABLE OF PLACES IS GEOGRAPHY WHATEVER ITS HEADING SAYS.** Chinese banks print regional
  operating segments (境内 / 中国香港澳门台湾, 长三角地区, 济南地区) under the same `分部报告`
  heading as business ones. `segment_note_rule` gained a `member` rule kind for this: a table whose
  members mostly match a place pattern is geography.
- **A REFUSAL FOR SIZE IS A STATEMENT ABOUT THE GATE, NOT THE DOCUMENT.** A held `too_large` answer
  counted as held for ever, so raising the gate would have reached no report already refused. Stage
  1 now asks one again when its filing is due again. The 12 MB gate had refused 26 of the 88 large
  companies; 11 of those read at once from their main tables.

## Europe's segment note (2026-11-28)


muffin-ingest#213, muffin-deployment#560. Record: the Phase 6c spec, "Step 7 as built".

- **AN EMPTY OLDER REPORT CAN BE THE MANDATE'S DATE, NOT A READER MISS.** ESEF required block
  tagging of the notes from FY2022, so L'Oréal's FY2020-21 reports (108-185 KB) carry no note
  block at all. Before treating `no_note` as a reader gap, split it by fiscal year.
- **A KIND NAMED IN PROSE IS LOCAL TO ITS TABLE.** Carrying it to the next table, as the Japanese
  reader does across a heading, made Iberdrola's business table geography because a sentence
  before it said "by geographic location". In a sentence naming two kinds, the one nearest the
  table wins (Inditex names its customers' location, then its geographic table).
- **A YEAR IN A HEADER ROW IS A FIGURE TO A READER THAT DETECTS NUMBERS.** Atlas Copco prints
  `2025` above its segment names; read as a value it became a one-member split. A row whose every
  figure is a year is a header.
- **SEGMENTS STATED BEFORE ELIMINATIONS GET A DERIVED TOTAL, OFFERED, NEVER CHOSEN** (Inditex
  40,107 against a tagged 39,864 €m). The rule SEC's derived target follows: a candidate is
  accepted only when the members already sum to it, so it can rescue a split, never pick a wrong
  one.
- **THE FIRST TABLE TO STATE A SPLIT KEEPS IT.** LVMH's quarterly table restates the year gross of
  intra-group sales, and read last it replaced the annual split with a larger, non-reconciling one.
- **A CHANGE SCOPED TO ONE REGULATOR MUST BE SCOPED IN EVERY HELPER IT PASSES THROUGH.** The
  European rules sit behind `NoteVocabulary.spaced`, and that includes the column naming inside
  `_member_kind`, not only the top-level read: the member kind is computed from header names, so
  an unscoped helper would change Japanese and Chinese kinds silently. Gate the other regulators'
  held documents whenever the shared reader changes.
- **FIXING A PARSER CAN EXPOSE READS THAT WERE RIGHT BY ACCIDENT.** Joining words correctly made
  Schroders' split disappear: version 1 had skipped a sentence's `included in note 1(b)` only
  because the letter-spacing broke its words. VBG's total earned its metric the same way. Each loss
  in the gate was re-read with every rule switched off in turn, which named the rule each time. A
  loss is not a regression until you know which rule it depends on.
- **PARITY AGAINST A SECOND REGULATOR IS MEMBER BY MEMBER.** Shell's and TotalEnergies' ESEF
  segments and regions equal their SEC 20-F splits to the million for FY2024-FY2025. Totals alone
  would also have matched for a split with two members swapped.

- **A NOTE WITH NO `<table>` CAN STILL BE A TABLE.** 221 European notes are pages converted from
  PDF: absolutely positioned spans, each with `left`, `top`, `width` and spacer spans of stated
  width. `facets/positioned.py` (muffin-ingest#215) rebuilds them as tables, and the existing reader
  reads those unchanged, which is what kept the change to 288 splits gained and none lost. Things
  only driving real pages found:
  - a style regex for `left` also matches `margin-left`, so every span read `left: 0`;
  - a flat width per character drifts over a long line of Swedish figures and invents columns,
    while Helvetica's glyph widths keep the right edges within 6 px;
  - a span's stated width runs up to the next span, so touching edges do not mean one word; a span
    ending in a space does;
  - a single short line (`DKK million`, `Hydra-`) emitted as a paragraph ends the table and turns
    the headers above it into prose.
- **A GATE THAT COUNTS "PLACES A SPLIT" COUNTS A SPLIT ON THE WRONG AXIS AS A SUCCESS.** Two
  defects passed every gate and were found only by reading served rows after a re-read: GN Store
  Nord's divisions filed as geography as well as segments (a region name centred in a taller row
  than its figures, version 4), and Lagercrantz's divisions filed as geography alone (version 5).
  Each has a signature a query can find over the whole table: identical members on two axes from
  one filing (9 pairs over 5 securities), and a geography split with not one known place among its
  members (66 of 1,231 since FY2022). **After a reader re-read, run the signature queries, not only
  the counts.**
- **A KIND NAMED IN PROSE CAN NAME THE WRONG AXIS, AND THE SPLIT'S OWN MEMBERS ARE THE EVIDENCE.**
  Prose describing the segments often mentions markets ("geografiska marknader"), and every table
  under it took the geography kind. The cross-tab rule preferred a reading of places but fell back
  to any reading, so the divisions went in as geography. A geography table with not one place in
  any reading is now refused.
- **"MOST MEMBERS ARE PLACES" IS THE WRONG THRESHOLD WHEN THE VOCABULARY IS THIN.** That first cut
  refused 175 real geography splits: the place patterns name few countries in Swedish or Spanish
  (`Frankrike`, `Tyskland`, `Kanada`). A list of countries nearly always holds one name the
  vocabulary knows, and a list of divisions none, so the threshold is one place. Measure a
  vocabulary-dependent rule's losses by gate before choosing its threshold.

## Taiwan's segment note (2026-11-28, probe only)


Record: `docs/deferred/2026-11-28-taiwan-s-segment-note-is-in-its-pdf-reports.md`. Nothing built.

- **MOPS's XBRL report carries no segment note; its PDF report does.** `t164sb01` renders the filed
  iXBRL in big5: 120-151 `tifrs-notes` concepts and no dimension but `ComponentsOfEquityAxis`, for
  TSMC, Hon Hai, Delta and Formosa Plastics alike. The IFRS 8 note is in
  `202504_<code>_AI1.pdf` on `doc.twse.com.tw` (`t57sb01 step=1` lists a year, `step=9` returns a
  one-time `/pdf/` link). It has a real text layer, and its tables add up to revenue.
- **The node now reaches it at 94 KB/s**, against ~10 KB/s on 2026-11-26. One measurement says the
  route works today; it does not say it stays fast.

## Japan version 4, and the segments EDINET tags (2026-11-29)


muffin-ingest#221-#224, muffin-deployment#571-#574. Records:
`docs/deferred/2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md`,
`docs/deferred/2026-11-29-edinet-tags-its-business-segments.md`.

- **A TABLE UNDER NO HEADING OF ITS OWN TAKES THE KIND OF THE TABLE BEFORE IT, SO A BUSINESS TABLE
  CAN LAND ON THE GEOGRAPHY AXIS.** Found by the signature queries over the version-3 read, not by
  the gate: Nissan, Dainichiseika and Nagase served business lines as regions. Version 4 applies
  Europe's rule (a geography table with not one place in any reading is refused) to Japan.
  Re-kinding a table by its members stays Europe-only, because a Japanese company whose reportable
  segments ARE regions keeps them on `報告セグメント`, as its filing labels them.
- **"ZERO SEGMENT AXES" WAS MEASURED ON A SINGLE-SEGMENT COMPANY.** Nintendo reports one segment.
  In a sample of 60 filers, 44 newest reports and 39 of the oldest held ones (2016) tag two or more
  extension members on `jpcrp_cor:OperatingSegmentsAxis`, most with `RevenuesFromExternalCustomers`
  per member. For four filers the tagged values equal the note reader's stored split member by
  member, to the million yen. **Probe a capability on a company that HAS the thing**: the inverse
  of probing an endpoint with symbols expected to fail.
- **THE FILING TAGS ITS OWN SEGMENT TOTAL, ON A STANDARD CONTEXT, EVEN WHEN IT TAGS NO
  CONSOLIDATED FIGURE TO MATCH.** `ReportableSegmentsMember` and
  `TotalOfReportableSegmentsAndOthersMember` carry the total of the split. For Japan's
  gross-profit banks that total is a filer extension: SMFG `ConsolidatedGrossProfit`, Resona
  `GrossOperatingProfit`, SM Trust `SubstantialGrossBusinessProfit`, SBI Shinsei
  `RevenueSegmentInformation`, Aozora `BusinessRevenue`. The bank note's "MUFG has no tagged
  figure" had searched only consolidated contexts. A bank such as Musashino tags its segment
  revenue (`RevenuesFromExternalCustomers`, 105,863 m) apart from its consolidated 経常収益
  (105,684 m), and the reader, anchoring only on consolidated facts, places nothing for it.
- **A BANK THAT REPORTS ONE SEGMENT SERVES NO SPLIT, CORRECTLY.** Japan Post Bank, Chiba and
  Fukuoka FG print no business table. Of 70 regional banks, 43 already serve a split in 経常収益,
  which reconciles to `OrdinaryIncomeBNK` and is stored as revenue under "follow the filing".

## The note readers keep every table, and a read table's other lines (2026-12-07 to 12-12)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#the-note-readers-keep-every-table-and-a-read-tables-other-lines-2026-12-07-to-12-12).)

- **A FIGURE THE READER ADDS MUST NEVER VOTE.** `_read_table` keeps the reading that names the most
  members. Adjustment columns and unmatched lines are kept beside the split, so they are counted
  apart from it.
- **A SHORT DEFINITION LINE READS AS A HEADING.** Japan Tobacco defines its clusters above its table
  (「Western Europe:西欧地域」), and the line's 地域 made the business table geography. A table's own
  header is stronger evidence than any line before it.
- **A FIGURE NEAR THE MEMBERS' SUM CAN BE ANY TAG.** Kansai Paint's FY2018 depreciation (13,173
  summed) took FY2019's current income tax (13,172) over its own printed and tagged 13,176. A
  printed figure is less than one unit from its tag, whichever way the table rounds.
- **AN INSURER'S REVENUE CAN BE NEGATIVE, AND THE NOTE READERS LACKED SEC'S RULE FOR IT.** Quilter's
  FY2022 revenue, investment returns included, is −3,527 m. SEC's reader had refused a non-positive
  total since 2026-11-21, but the note readers never got the rule, and market-verify failed on
  2026-12-10. **A rule written at one reader is not a rule** (this file says it of call sites too).

## A year taken from a coincidence, and the gates that found it (2026-12-12)


muffin-ingest#244 to #246, muffin-deployment#586. Records: the notes of 2026-12-06 (the disputed
splits) and 2026-12-07 (every table kept).

- **ANY UNTAGGED FACT OF A FILING IS AN ANCHOR, SO A LINE WITH NO TAG OF ITS OWN TAKES WHATEVER YEAR
  HAPPENS TO EQUAL IT.**
  - E00130: FY2023 capex (¥70 m with its adjustment) equals both its raw materials at 2023-03-31
    and its FY2022 non-operating expenses, and its FY2022 depreciation equals its FY2023 rents.
  - The base reader also stored flows at instants (opening balances): AFRY's defect, 5,317 times.
  - #244's first "a flow takes a duration" rule only chose a different coincidence.
  - The rule that holds: **a table states one period**, named by the lines matched by their own
    metric's tag (revenue's NetSales). Every other line keeps its value and takes that period. A
    table whose own figures name two periods names none.
  - Re-gate: 4,907 new dates corroborated against 33 old (small rounded values recurring across
    years).
- **A "CHANGED VALUE" WAS THE SAME DEFECT.** E00255's prior-year capex (¥16 m) was dated to the current
  year and displaced its ¥250 m. Before calling a value change a reader regression, check whether
  the fact moved year.
- **FIXING ONE REFUSED HEADING PIECE EXPOSED THE NEXT.** A footnote whose amounts sit in elements of
  their own arrives in pieces:
  - `、のれんの償却額等` (comma-led) and `…△4,053百万円…` (amount-bearing) were refused first;
  - E31640's `には、のれんの償却額` (particle-led) then became the last heading before its FY2026
    table and skipped it;
  - the base had read that table only because an accepted comma-led piece happened to say
    報告セグメント.

  A heading never opens with 1-3 hiragana and 、.
- **A LOST SPLIT CAN BE A WRONG ONE BECOMING VISIBLE.**
  - EQT's base split reconciled to IFRS revenue only by counting two adjustment columns as
    segments.
  - Once one of them was read as an adjustment, the adjusted total (`Justerad total`) and
    `Jämförelsestörande poster` were left as members, and nothing reconciled.
  - E31977's base "product split" was the right half of a page-split table, placed against an
    "other sales" subtotal tag.
  - Read every LOST split before deciding it is a regression: two of the three were the reader
    refusing a wrong answer.
- **A SIGNATURE QUERY THAT LISTS THE LEGITIMATE SHAPE IS NOISE.** "A member on a geography axis and on
  another kind's" listed 3,352 EDINET filings, nearly all `その他` and companies whose reportable
  segments are regions. Removing places and residuals with the readers' own vocabulary (`\b`
  translated to Postgres's `\y`) left 18 (market-diagnose § 8).
- **A VERSION BUMP FOR A REGULATOR WHOSE RAW WAS PRUNED IS A RE-FETCH.** CNINFO's bump makes 58,744
  full reports due, and 16,804 are held whole. The user chose to fetch the rest again (~40 GB) and
  to grow `/mnt/data` 235 -> 300 GB. Before bumping any regulator, count what its raw still holds.
- **A RULE THAT MAKES ONE LINE RECONCILE CAN DISPLACE ANOTHER THAT ALREADY DID.**
  - The whole-line rule (Heineken) let Mondi's gross segment-revenue line reconcile through its
    elimination. As the first line, it displaced the external revenue served until then.
  - One line per (metric, period) can be stored, so the other line is not kept at all. Both share
    their member names, and keeping both would need a second key.
  - The rule now serves the line that reconciles on its own figures. Seven reports switch from
    gross to external because of it.
- **A JOIN MUST CARRY WHAT EACH HALF STOOD ON.** Joining a table split by a page break (#246) lost
  two splits, both through their unit:
  - E04873 prints `(単位:千円)` between the halves;
  - E03134 sets it in a header row of its own, which the join merged with the left half's names,
    past the three rows the reader searches.

  A unit test reproduced E03134 only once the left header was deep enough to push the unit past
  those rows. Twice the "fixed" test passed with the fix deleted, and the mutation is what showed
  it.

## The second revenue line, and SEC's daily index going away (2026-12-13)


muffin-ingest#250 and #251, muffin-deployment#591 and #592, muffin-ui#151. Notes:
`docs/deferred/2026-12-07-the-note-readers-keep-every-table.md` (Aena) and
`docs/deferred/2026-12-13-sec-stopped-publishing-daily-form-indexes.md`.

- **A FIGURE NEVER PLACED SLIPS PAST A DEDUPE KEYED ON PLACED FACTS.** "The first table to state a
  split keeps it" records only partitioned facts. A partition-0 metric (the new
  `revenue_including_intersegment`) passed on its own key, so Seven & i's location table put its
  totals beside its business lines. It is fixed by keying the second line under `revenue`. **A
  per-member check found it where split counts could not:** a second line's adjustment should move
  by no more than the intersegment sales from the served line's own figure. 138 → 0.
- **A NOTE REFERENCE VOTED A TABLE'S NUMBER CONVENTION.** Aker Solutions prints `10.11.12.17`, and
  its `.17` made the table read `46.105` as a decimal. Every figure under 1,000 came out 1,000× too
  large: operating income served as 931 bn NOK for 931 m, unnoticed in every gate before. Several
  marks of one kind are a figure only as thousands groups of three.
- **A LINE THAT RECONCILES IS NOT NECESSARILY THE METRIC'S LINE.** A Japanese table disaggregating
  revenue by product within each segment states some product rows in one segment alone, and a
  filer tags a product under an extension whose name holds `Revenue`. Such a row reconciles to its
  tag, and as the first line to reconcile it was served: E04329's アグリ事業 (¥230 m, three segments
  at zero) above its ¥39,614 m, E02978's ¥14 m of bitcoin revenue above ¥8,905 m. Among lines
  that reconcile, the one labelled as the metric now wins, with two limits found by the gates.
  The first gate served E02643's gross trading volume (labelled `売上高`, tagged
  `TotalTradingTransactionsIFRS`) over its `RevenueIFRS` line, so a tag naming the metric ranks
  first. In Europe the label rule also reads totals (`Nettoomsättning`, `Totale ricavi`), which
  are often the line before eliminations, so there the label decides nothing (muffin-ingest#254).
  **A rule right for one regulator's vocabulary is gated per lane.**

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)


muffin-ingest#258 to #261, muffin-deployment#598 to #602, muffin-ui#152. Records: the Taiwan spec's
*As built* sections, and the notes `2026-12-18-older-taiwanese-reports-read-no-table.md`,
`2026-12-18-the-segment-classification-reached-its-statement-timeout.md` and
`2026-12-13-segment-control-rows-and-checks-are-not-guarded.md`.

- **A READER GATED ON ONE YEAR'S REPORTS SAYS NOTHING ABOUT THE OTHER YEARS.** Taiwan's reader was
  gated over FY2025 (28 of 30 companies), and the drain was decided for FY2013 onward. On the first
  three live companies, most reports before FY2021 placed nothing. A random sample of 30 companies
  put the switch at FY2020: 15 of 27 FY2019 reports are scans with no text layer, against 2 of 28
  for FY2020. This is the CNINFO lesson of 2026-11-23 met again: **before a history drain, read a
  sample of the oldest years through the reader.**
- **A REPORT WITH A TEXT LAYER MAY STILL HOLD NO CHARACTERS.** Hon Hai's FY2013-2020 reports use
  Type 1 subsets of TrueType fonts with no `ToUnicode` map, so text extraction returns glyph codes
  (`Ӝᆀ ሽॶ`). A test for "pages carry text" passes them. They need OCR, like the scans.
- **A UNIT CAN BE STATED ONLY WHERE THE READER DOES NOT LOOK.** Delta's FY2015, FY2017 and FY2018
  statements set their unit in an image heading. The first unit in text is a schedule's, at pages
  101-113, and the reader looked only in the first 40 pages. It now takes the most common unit in
  the rest of the report, and takes none on a tie (muffin-ingest#260). Gated over 122 reports: 51 to
  58 placing a split, none lost.
- **TWO VALUES UNDER ONE KEY IN ONE REPORT IS ALWAYS A MISREAD, AND THE WRITER HIDES IT.** The
  first gate over the reports Taiwan's drain held (247) found 21 of 171 reports carrying two
  values for one (axis, member, metric, year). Asia Cement, Taiwan Cement and Far Eastern New
  Century print 部門收入 and 部門損益 side by side over one years line, the metric was named from
  the whole line, and the profit was filed as revenue. The writer dedupes last-wins, so profit
  would have been served as revenue, and a split count could not see it: the split existed, with
  the wrong numbers. **A reader gate counts duplicate keys per report**, beside splits gained and
  lost. Fixed in muffin-ingest#263 before stage 2 had run over the drain.
- **A RULE WRITTEN FROM THE FAILING CASES WAS TOO BROAD AGAIN, AND THE GATE'S LOST LIST SAID WHERE.**
  To refuse footnote pieces as headings, the first EDINET rule refused every line opening with a
  particle. The gate over 28,712 reports lost splits for Minebea Mitsumi, whose geography heading
  arrives as `(3)外部顧客への売上` / `高` / `の地域別情報`: the heading's own tail opens with `の`.
  Narrower rules (`…は、`, `…の調整額`, `及び…`, `のれん` alone) cover all eight cases. Same lesson
  as CNINFO's prose rule of 2026-11-22.
- **A LOST READ CAN BE AN ACCIDENT THE BASE RELIED ON; RECOVER IT WITH A PRINCIPLED RULE.** E31896
  and Subaru were read only because a line of prose broke before its full stop and passed for a
  heading naming the business kind. Refusing the prose lost them. Japan gained what Europe already
  had: a sentence ending `以下のとおり…。`, joined across its pieces, names the kind of the table
  below it, and a footnote's numbered item does not.
- **EDINET's tagged-split disputes, measured over every filer's newest report** rather than the
  check's daily seventh: 27 of 1,993 (1.35%) on 2026-12-19, from 82 of 1,660 on 12-06. Each shape
  is in `docs/deferred/2026-12-06-reports-the-tagged-split-check-disputes.md`.
- **A COLUMN IS NAMED BY ITS WHOLE HEADER, NOT ITS DEEPEST CELL.** A wide EDINET table split by a
  page break repeats a region or a subtotal under its next group (日本 under each of two
  businesses, a 計 under each group). The halves were compared name by name, so every pair shared
  a name and none was joined. Each half matched no tag, and E02344's regions were stored twice with
  two values. Four of the five filers whose tables "anchored on nothing" were this. The fifth was a
  vocabulary row (「セグメント計」 beside 「報告セグメント計」). The duplicate-key count found it, a
  week after the classification had filed it under "nested segments, a harder shape"
  (muffin-ingest#265).
- **A SUBTOTAL CAN BE THE LINE.** E02213 (a ¥2.9 T automaker) states its external revenue only as
  「小 計」 under a figure-less section label, 「外部顧客に対する売上高」, with its contract and
  other revenue above it. A subtotal names no metric, so its business table placed no revenue for
  any year. The row now takes the label of the figure-less row nearest above it when that row
  names a metric.
- **A FIGURE THAT LEAVES `security_segment` MAY STILL BE KEPT, AS PRINTED.** Four filers set their
  products down the rows inside their segment columns, and the reading naming more members won, so
  products were served as the business split (muffin-ingest#267: a row labelled as its metric now
  decides the reading). The gate then showed 276 product figures gone. They were not lost: every
  note table is stored as printed in `segment_note_table` since 2026-12-07 and a read table's rows
  are on the page. Moving them to the product axis "to keep them" added 10,762 figures in 1,435
  reports, many of them not products (国内売上高/海外売上高 are domestic and overseas revenue), and
  raised duplicate-key reports from 6 to 15. It was reverted. **Check the printed store before
  calling a `gone` a loss, and never give a row an axis no line of its table states.**

## The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)


muffin-ingest#269 (SEC concentration qualifiers), #270 (European banks and two-year tables), #271
(Chinese banks), #272 (bounded raw writes); muffin-deployment#609, #610 and the SEC re-queue.
Records: `todos.md` Phase 6c, reader gaps, and
`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`.

- **A TIE-BREAK THAT FIXES ONE REPORT CAN INVERT A POLICY ACROSS MANY: CLOSENESS PICKS THE GROSS
  LINE.** Burberry's gross segment line (£2,462 m) beat its external revenue (£2,461 m, tagged) by
  table order, so the reader was taught to prefer the line whose members add up exactly. The next
  gate showed why that is wrong: where a table's elimination column is read as a member, the gross
  line adds up exactly to its printed total, while the external line, summed from rounded figures,
  misses by a unit. ASSA ABLOY, Aker Solutions and Lerøy then served their gross lines, and Drax
  lost its 2023 split. Reverted; Burberry keeps the gross line, its external line printed. **Gate
  every ranking change over the whole held set, and diff it against the previous gate, not only
  against production**: a gate-to-gate diff over 14 reports is what isolated the cause.
- **"FIRST BLOCK THAT PLACES A SPLIT" LOST A WHOLE SPLIT ONCE AN EARLIER BLOCK BEGAN TO READ.**
  Husqvarna files its divisions in the reportable-segments block and its product categories in the
  operating-segments block. The first block used to fail (two years per column group), so the
  second was read; fixing the first meant the second was never opened. A later block now adds only
  the splits the first did not place, keyed as a note keeps its first table's split (Schneider's two
  identical blocks still yield one). **When a fix makes an earlier fallback stop firing, check
  what the fallback was reading.**

## India's single segments, standalone results, and a registry that refused a manifest (2026-12-22 evening)


muffin-ingest#275 and #276, muffin-deployment#614. Records: `todos.md` Phase 6c, NSE, and
`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`.

- **A GAP CAN BE THE FILING SAYING SO, AND THE FILING SAYS IT IN A TAG.** India stayed at 168 large
  equities without a split after the Integrated Filing backfill. Each one's newest instance carries
  `in-capmkt:IsCompanyReportingMultisegmentOrSingleSegment`: **140 ($1.29 T) say "single segment"**
  (IndiGo, Divi's, HAL, Maruti), and Mazagon Dock files `ExemptedFromSegmentReporting`. Read the
  filer's own declaration before treating a no-result as a reader gap.
- **A STANDALONE FILING IS THE STATEMENT OF A COMPANY WITHOUT SUBSIDIARIES, AND A LIST'S SILENCE
  ABOUT A CONSOLIDATED YEAR IS NOT EVIDENCE OF HAVING NONE.** NSE's lane refused every standalone
  filing, and 55 of 642 filers file standalone only (Tata Elxsi since FY2016, Gillette India,
  Bharti Hexacom). The obvious per-year rule ("no consolidated result listed for the year") would
  have read Reliance's standalone FY2022, the one year its list holds no consolidated row, as its
  split, without Jio or Retail. The rule that holds: the year must also lie outside the company's
  consolidated span (before its first or after its last consolidated year), read from every list
  row, with or without an XBRL link, since Tata Elxsi's consolidated FY2008–FY2015 rows have none.
  It keeps 441 filer-years of 100 filers and refuses 82 gap years. **Measure the candidate rule's
  refusals and read them**: the gap years were IOC, DLF and Britannia, all with subsidiaries.
- **AND THE SAME SHAPE WAS IN THE NEXT READER.** DART pins `ConsolidatedAndSeparateFinancialStatementsAxis`
  to `ConsolidatedMember`, so a company filing separate statements only had every figure refused
  (HPSP: geography and product splits reconciling exactly to 172.96 bn won). The per-year check
  matters here too, and differently: a correction can restate only the separate statements of a
  year whose original was consolidated (01084364's FY2020, refiled 2022). A separate-only instance
  is the statement only when every held report of the filer for that year is separate-only, with
  the year read from the report name, since instances before 2019 state no `xbrli:endDate`. Gate
  over 23,973 held archives: 193 revenue splits gained over 39 filers, none lost, and exactly the
  10 collision years refused (muffin-ingest#277, `dart` 22). India went 168 -> 159.
- **AN XML ENTITY NAMED 160 MEMBERS.** NSE's segment names are XML text, and read raw,
  `Software development &amp; services` became `nse:SoftwareDevelopmentAmpServicesMember` (2,381
  rows of 88 companies). Unescape text pulled out of XML by regex.

## Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)

(The day's main subject is in [business-lines.md](business-lines.md#koreas-banks-korean-share-classes-and-a-roll-that-failed-queued-runs-2026-12-23).)

- **NO KOREAN FINANCIAL TAGS ITS SEGMENT NOTE IN DIMENSIONS BEFORE FY2025.** Every 2023 and 2024
  report of the 14 financial filers among the 27 Korean gaps reads none, so their history cannot
  come from XBRL. From FY2025, banks tag the segment income statement line by line, most lines on
  filer extensions (`entity00688996:…`), so no concept name is shared between filers. DART's
  calculation linkbase covers only the primary statements (roles DX220000–DX610000), never a
  note, so nothing states the note's arithmetic either. The user's decision: the bank's own total
  where it labels one 총영업이익 (Hana, read from `_lab-ko.xml`), else operating profit + G&A + the
  credit-loss charge, marked computed, kept only where its own split adds up.
- **A ONE-ELEMENT TUPLE WITHOUT ITS COMMA IS A STRING, AND A TERM DROPPED UNIFORMLY STILL
  RECONCILES.** `_CREDIT_LOSSES = ("Impairment…")` iterated over characters, so the rebuilt total
  silently omitted the credit charge for every segment. The split still added up, because the
  column it was checked against was rebuilt the same way. Pin one member's value against the
  filing, not only the reconciliation.

## China's brokers and older forms, Japan's US GAAP notes, and what two gates found (2026-12-23)


muffin-ingest#281 (CNINFO) and #282 (EDINET), muffin-deployment#620 (`cninfo` 27, `edinet` 14,
seven EDINET rule rows). Record: `docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`,
*Progress*.

- **A FALLBACK THAT RUNS ONLY WHEN THE PRIMARY READS NOTHING LOSES DATA WHEN THE PRIMARY IMPROVES.**
  China's segment note was read only where the main tables read nothing; once 爱普's main table
  began to read (a one-line split), its 经营分部 note stopped being read. The note now runs beside
  main tables that split no business. Same shape as Husqvarna's second block (12-20).
- **A NEW RULE'S LOSS CAN EXPOSE A WRONG READ IN PRODUCTION.** The wrapped-figure refusal lost
  中集集团's note split, and the reason was its year line: `2025` under each of eleven columns,
  left as a row, so both tables took the notes' running header and production serves **CIMC's 2024
  split (177.66 bn) as FY2025's**. One year under every column now names the table. Read every lost
  split down to its document; this one was wrong before it was lost.
- **A LABEL RULE CANNOT SEE CONTEXT, SO MEASURE WHICH SPELLING MEANS WHAT.** 「海外計」 sits under
  Kokusai's overseas regions (a subtotal); 「海外合計」 is E02322's only overseas line (a member).
  `^海外(計|合計|小計)$` lost E02322's split; ablating the rule over the gains showed Kokusai was its
  only gain, and `^海外(計|小計)$` keeps it and restores E02322.
- **A VARIABLE NAMED LIKE A PARAMETER SHADOWED IT AND TURNED A WHOLE PASS OFF.** A local `older`
  inside `parse_segment_page` silenced the older-forms pass for 600676. Lint does not catch it.
- **HKEXnews answers the node**: `search/prefix.do` gives a stock's id, `titleSearchServlet.do`
  (t1code 40000, t2code 40100) its annual reports, and Tencent's Chinese report has a text layer
  whose segment note (「6 分部資料及收入」) is the shape China's note reader reads, in traditional
  characters.

## Japan's banks, Fujifilm's two table shapes, and four versions of one bound (2026-12-23 evening)


muffin-ingest#283, muffin-deployment#621 (`edinet` 15). Record:
`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*.

- **ONLY A FIGURE TAGGED WITH A METRIC'S OWN CONCEPT DATES A TABLE.** Musashino Bank's FY2022 segment
  revenue (71,422) came within its slack of its FY2021 経常収益 (71,418). A coincidence of value from
  another year still places a line, dated by the table (the 2026-12-12 rule).
- **A PERIOD LINE AND A FILING'S TAGS ARE BOTH TYPED BY HAND, AND EACH CATCHES THE OTHER'S SLIPS.**
  Kitabo tags its prior year a year early under a correct line; E31446 prints a two-year "year";
  E01165 prints 2月28日 in a leap year; E31167 starts its year on 3月31日. A line that is no fiscal year
  is ignored, and a day within three of a tagged one is that one. One start typed a day off dropped
  the segments' profit, because an unmatched line needs its table to state ONE period.
- **A WEAKER MATCH WAITS UNTIL EVERY TABLE HAS BEEN READ.** Sansan's adjusted segment profit adds up to
  a segment total, and a later table's GAAP profit to the company's own figure. Placed as the first
  table was read, the weaker one took the split and "the first table to state a split keeps it"
  dropped the better one. Second pass of this shape, after `later` (2026-12-07).
- **ONE COMPANY, TWO TABLE SHAPES OVER TEN YEARS.** 富士フイルム stacks its metrics from FY2023 (each
  block of segments closed by 「売上高 計」…) and before that sets each segment as a figure-less row
  over the same rows, under 「オペレーティングセグメント」 without the dot #282's rule named. A group's
  first row holds no figure, so it reads as the header's last.

## Dagster's event log is pruned, Chugai's regions, and Hong Kong measured (2026-12-23 night)

(The day's main subject is in [dagster.md](dagster.md#dagsters-event-log-is-pruned-chugais-regions-and-hong-kong-measured-2026-12-23-night).)

- **A COLUMN CAN BE A COMPONENT OF REVENUE AND BE TAGGED AS REVENUE.** Chugai splits each region into
  product sales and other revenue; `OtherRevenuesRevenueIFRS` matches the revenue vocabulary by name. The
  sum is accepted only where the filing tags it as that year's revenue.
- **HONG KONG'S REPORTS ARE READABLE TODAY.** HKEXnews lists annual reports by a keyless API, in English,
  with a text layer. In 9 of 11 sampled reports the segment table's parts add up to its printed total
  using `cn_pdf.page_items` and `positioned.rebuild` unchanged.

## A segment split reads the column that adds up (2026-12-24)

(The day's main subject is in [business-lines.md](business-lines.md#a-segment-split-reads-the-column-that-adds-up-2026-12-24).)

- **A UNIT NOTHING STATES IS NOT "FULL AMOUNTS".** Xinyi Glass says "All amounts in Hong Kong dollar
  thousands" once above its statement, and the Hong Kong reader knew only the plural. Finding no unit,
  it took the figures as they stood, and 13 years were stored 1,000 times too small. Every split still
  added up, because the total was misread the same way. 209 gated reports had not shown it; the first
  three live companies did (muffin-ingest#290). With no unit stated, no figure is stored now, and a gate
  compares each year with the next report's restatement of it (`hkgate/check.py`'s rule).

## Hong Kong's reader, and a worker that ran out of memory (2026-12-24 evening)


muffin-ingest#291 to #295, muffin-deployment#626 and #627. Record:
`docs/specs/2026-12-23-hong-kong-segments.md`, *As built*.

- **LET A SECOND READING ADD, NEVER REPLACE.** Folding a table's groups, reading pages that never say
  "segment", and taking each table's own unit each gained reports and each spoiled some that already
  read. As attempts made only for a kind of split still missing, they took the weak set from 93 to 170
  of 243 reports with none lost.
- **A LIST THAT CROSSES TWO SPLITS IS FINER THAN EITHER, SO READ IT LAST.** First Pacific lists its
  divisions under each kind of sale, before its segment table. Read first, `Sale of goods –
  Infrastructure` was served as a business line, and every figure added up. Only reading the changed
  names of a wide comparison (every stored report, old reader against new) showed it; neither gated
  set held the shape.
- **A UNIT PER SHARE IS NOT THE NOTE'S UNIT.** `每股盈餘（單位：元）` made Taiwan's segment tables full
  amounts where they are in thousands: eight reports stored 1,000 times too small, all adding up.
- **NO CHECK INSIDE A REPORT CAN SEE A STATEMENT MISREAD THE SAME WAY THROUGHOUT.** A split is held to the
  revenue the reader found, so a wrong unit, a swapped year or a wrong total passes when the parts were
  read the same way. Dah Sing, Guangzhou R&F and Huabao were 1,000 times too small, and Far East Horizon
  was held to one of three revenue lines (7.7 of 36.0 bn). Two checks from OUTSIDE the report found
  about 25 such companies in two minutes, over 4,263 reports:
  - Yahoo's revenue for the same company and year (it reaches back ~4 years);
  - the prior-year figure in the NEXT report (it reaches every year held).

  Sort the disagreements by ratio: 0.001 is a unit, 0.1 to 0.3 one line of the revenue. Most of the rest
  were real (disposals, IFRS 17, gross gaming revenue). Script: `pdf_gate_checks.py` in
  `dagster-pipeline-local-test`.

## Half a percent is a whole line, and a year end that was a signing date (2026-12-24 night)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#half-a-percent-is-a-whole-line-and-a-year-end-that-was-a-signing-date-2026-12-24-night).)

- **THE NEWEST DATE ON A STATEMENT IS OFTEN THE DAY IT WAS SIGNED.** Hong Kong's reader took it for the
  year end in 51 of 4,323 reports: CK Infrastructure's 2025 figures were filed under 2026, Link's under
  July, First Pacific's 2020 report under 2022, when its supply agreements end. Every figure was right
  and every split added up. **A year end must come before the report's publication, by one to seven
  months**: one query over the stored rows shows it.

## A split that added up and was wrong, and a rule no report needed (2026-12-25)


muffin-ingest#298. Record: the reader-gap note
(`docs/deferred/2026-12-20-the-reader-gaps-left-after-the-drains.md`, *Progress*).

- **A LABEL ADDED TO EVERY PASS DISPLACES BETTER SPLITS.** Insurance revenue read in the main pass cost KBC and
  AXA their real segments. New vocabulary goes into the last pass, after every block and table.
- **A RULE RIGHT FOR EUROPE COST HONG KONG 17 REPORTS.** "Members that are all income lines are no split"
  is true of a bank's income statement, and `Finance lease income` against `Advisory fee income` IS a
  lessor's business; `The PRC (excluding Hong Kong and Taiwan)` matched a bridge word. Gate every
  reader that shares the function, after the LAST change as well as the first.
- **A NEW SPLIT WITH ONE MEMBER IS WORTH OPENING.** Seven appeared; one led to Hikma, whose `Core results`
  production had been serving as 100% of its revenue for three years of reports.
- **LIST THE LINES THAT ADD UP AND WERE REFUSED, WITH THE REASON.** `why.py` printed them for every company
  without a split, and an evening of guessing became an hour of small causes: a word (`ingresos
  ordinarios`), a caption over the years, a row number read as a figure, a table split across two facing
  pages (Orange, Mapfre, Unipol: $80 bn). 602 companies became 620, and 14 such lines are left.
- **A TIE-BREAK CHOSEN FOR ONE COMPANY IS A RULE FOR ALL.** "Prefer the line with no negative member" was
  right for Repsol and gave UniCredit its interest and fees as businesses. The label (`Clientes`,
  external) is what distinguished them.
- **"THE ONES THAT DIFFER ARE RESTATEMENTS" IS A GUESS UNTIL EACH IS OPENED.** 44 gained splits disagreed with
  another report of the same company. Acciona's was its own 2024 report, tagged a year early.
- **THE UNIT IS IN THE TAGS.** `decimals: -6` on a report's facts says its figures are in millions, where no
  table prints one.

## Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)

(The day's main subject is in [dagster.md](dagster.md#tickers-slots-premiums-and-a-site-whose-terms-nobody-had-read-2026-12-25).)

- **MEASURE THE WHOLE POPULATION A RULE COULD SERVE, NOT THE CASES THAT ASKED FOR IT.** Premiums were wanted for eight
  insurers with no split. Reading all 121 showed Travelers and AIG need them too, although they have a
  regional revenue split, and that turned "a fallback when nothing is placed" into "a figure of its own,
  read apart". Read apart, it can change nothing else, which 1,384 reports then confirmed.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)


muffin-ingest#305 (Brazil), branches `sums-across-regions` and `lines-over-their-parts`;
muffin-deployment#639 to #641; muffin-ui#159. Spec: `docs/specs/2026-12-25-brazil-segments.md`.

- **THE FILING CAN STATE THE TOTAL FOR YOU.** Brazil's annual report carries its audited accounts as XML
  beside the notes' PDF, so the split is held to a figure nobody had to find in a page. Hong Kong's reader has
  to find it, and most of its misses came from there. Look for the machine-readable half first.
- **ONE REGULATOR CAN PACK ONE FORM TWO WAYS.** Reports before about 2018 are a ZIP inside the ZIP with other
  file names, and their amounts carry ten decimals. A reader written on this year's reports read none of
  them. Open the oldest document before writing the parser.
- **A LINE PRINTED OVER ITS PARTS IS ONE LINE.** Wharf lists `Logistics` over `Terminals` and `Others`. Read as
  one list, no choice of lines came to the revenue except by chance, and that chance was served.
- **A YEAR PRINTED ONCE, IN THE HEADER, BELONGS TO THE ROWS UNDER IT.** Only the second year was a row, so 16 of
  Wharf's reports were stored a year early, every figure right.
- **OF TWO KINDS A HEADING NAMES, THE LATER WORD WINS, SO A SKIP RULE MUST START WHERE ITS RIVAL DOES.**
  `Expenses by nature` matched "expenses" and lost to the product rule's "by nature". A lookbehind puts both at
  the same word.
- **A TABLE'S OWN SECTION TITLES PUSH ITS HEADING OUT OF REACH.** Swire's costs were taken as a list of revenue
  because five sub-headings stood between them and `Expenses by Nature`.

## Four readers in one evening, and what only an outside figure can show (2026-12-26, night)


muffin-ingest#306 (SEC, Korea), #308 (Hong Kong), #309 (Europe), #310 (Taiwan), #311, #312;
muffin-deployment#642 to #648. China's reader is in the next section.

- **A SPLIT THAT ADDS UP TO ITSELF PROVES NOTHING. HOLD IT AGAINST A FIGURE FROM OUTSIDE THE TABLE.**
  - Sinopec's total row was taken for a line: the split came to exactly twice its revenue, and added up.
  - 346 Chinese company-years, in 257 companies, were stored a thousand or ten thousand times off, most too
    LARGE (figures in yuan under a line saying ten thousands). Each reconciled. Comparing every stored total
    with the same company's median found them in one minute, after months of checks that could not.
  - The report states its own revenue in yuan in its key figures, so it settles the unit even for years no
    provider covers (`cn_pdf.stated_revenue`).
- **A SEARCH FOR "REPORTS THAT READ INTO NOTHING" ALSO FINDS THOSE WHOSE ROWS A NEWER REPORT TOOK OVER.** A
  report states last year too, and `security_segment` has no accession in its key. Run the current reader over
  a sample of them before counting a gain. Here the gain was real: one layout, common for 2012 to 2014, that
  the reader never knew (about 2,600 reports).
- **A FILING THAT IS ITSELF DUE MUST NOT TURN AN OLDER ONE AWAY.** Rows are never taken from a newer filing. If
  that filing is about to be read again and gives the year up, nobody writes it. A re-read needs both: the
  older one no longer blocked (#311), and re-queued.
- **A NEAR MIXTURE MUST NEVER REPLACE OR JOIN LINES THAT ADD UP.** Kingboard's list of kinds of income took its
  segments' place because it held one line on when revenue is recognised. Such a list is read last, and only
  for a split still missing: the company then keeps its segments and gains the list as products.
- **PAGE NUMBERS AND DASHES CAN COUNT AS COLUMNS** (Taiwan): `智能產品` became `品`. And characters lose their
  places when lines are joined, so join by place, not by text.
- **THE COVER IS NOT ALWAYS THIS YEAR'S.** A stale header or last year's mention misdated some 640 Chinese
  reports. Hold the year against the day of publication.

## China held against its own key figures, and companies no registry reached (2026-12-27)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#china-held-against-its-own-key-figures-and-companies-no-registry-reached-2026-12-27).)

- **A YARDSTICK IS ONLY AS GOOD AS WHERE IT WAS READ, SO READ WHAT IT RULES OUT, NOT ONLY WHAT IT SAVES.**
  China's splits are held to the revenue the report states. The first version took the first amount beside
  the word, and it was the first quarter's, a division's or a subsidiary's. The second took figures printed to
  the fen, and lost Air China (stated in thousands, the unit over the table) and Yunnan Aluminium (a chart
  that draws last year's bar beside this year's). It now takes the figure named inside the key-figures
  section, under that section's unit. A trust's fees are in its TOTAL operating revenue alone: 475 m
  against 20 m.
- **A SENTENCE IS WEAKER EVIDENCE THAN A KEY FIGURE, SO ASK MORE OF IT.** Any figure falls within 0.3 to 1.2 of
  another by some factor of a thousand one time in five. Datang Power's 77 bn became 77 m that way. A figure
  from a sentence now changes a unit only where the split comes within a tenth of it.
- **TWO LISTS PRINTED AS ONE ADD UP TO TWICE THE REVENUE** (Yili FY2005: industries, then products). Where
  the first lines come to the revenue exactly, they are the split and the rest a second one.

## Nine more European countries, and what a revenue note adds (2026-12-29)


muffin-ingest#333 and #334 (Taiwan's unit; a request nobody answers) and the pull request for the countries;
muffin-deployment#670 to #672.

- **A WHOLE NOTE WE ALREADY STORE WAS READ ONLY AS A LAST RESORT.** A European report's revenue note was opened only where
  its segment note gave nothing. Read beside it, for the kinds of split the segment note leaves out, it gives about 1,000
  more over the reports already on disk (companies with a split by product went from 82 to 235): Hermès' crafts, Maersk's lines, Securitas' services, Addtech's industries. It came up because
  two companies LOST a split when their segment note began to read. Before adding a source, ask what a stored one says
  that nobody reads.
- **A LIST OF COUNTRIES UNDER THE SEGMENTS' HEADING IS SOMETIMES THE SEGMENTS** (Telia, Tele2) **AND SOMETIMES KEEPS THEM
  OUT** (Sandvik, Holmen, Alleima, Cellnex: served as `USA, Kina, Sverige…` for months). No vocabulary separates the two.
  Reading the note twice does: with every country's name known, if a split by business is still there, the countries were
  regions.
- **BEFORE ENABLING A COUNTRY, LOOK AT THE NEWEST REPORT OF ITS COMPANIES.** The index holds Poland, Romania and Czechia,
  and stopped collecting them in 2022, 2022 and 2020. One Greek report stands under the year 4172, which would have been
  its company's newest for ever: a report whose period ends after it was published is left out.
- **A UNIT LINE THE READER MISSES MAKES FIGURES A THOUSAND TIMES TOO SMALL, AND EVERY SPLIT STILL ADDS UP** (Taiwan: five
  reports, Micro-Star's among them). The check that finds it compares a company's years with one another.
- **AFTER A LARGE GAIN, SEARCH THE GAINED LISTS FOR LINES THAT CANNOT BE WHAT THEY ARE FILED AS.** Contract balances,
  performance obligations and `Kund 1` stood among 641 new splits by product, each adding up.

## Tables printed as running text, and three rules in the wrong order (2026-12-30, evening)


muffin-ingest (Europe's reader, version 16) and muffin-deployment. Record: the European note, *Version 16*.

- **A SPLIT CAN ADD UP WITH EVERY NAME ONE COLUMN OFF.** A page converted from PDF may not say where a line ends, so
  names are counted onto the columns, and one stray cell shifts them all: Neste's regions each stood over the
  next one's figures. No sum can see it. Two searches over all companies do: the same figures under other names in
  another year's report, and a name that is only the end of a longer one the company uses elsewhere.
- **THE FIGURES CAN JUDGE THE HEADER.** Where every row ends in the sum of the others, the last name must be a
  total. If none is, the header is not this table's.
- **A NEW WAY TO READ GOES LAST, AND ADDS ONLY WHAT IS MISSING.** "Read the table as what the note is about" was right
  for Hexpol and Hydro. Run first, it gave Nolato divisions for products. Run in both readings of the note, it
  put Sandvik's countries in its divisions' place and SSP's `Air` and `Rail` in its regions'. Run last, for a
  kind or a year nothing else states, it lost nothing. Three full comparisons to find the place of one rule.
- **WHEN A SPLIT DISAPPEARS, ASK WHETHER IT WAS RIGHT.** Sectra's "geography" was its products under the names of
  countries. It went when the table was read properly, and the list of losses is where it showed.

## A split of no size of the company's, and a laptop that shut itself down (2026-12-30, night)


muffin-ingest#342, #344 and #345, muffin-deployment#676. Record: the European note, *Version 17*.

- **HOLD EACH TOTAL TO THE COMPANY'S OWN TOP LINE, WHATEVER IT ADDS UP TO.** Billerud breaks down 248 m of other income
  under a total it tags, beside 40,488 m of sales, and it came out as its products. Setting all 6,800 stored totals
  against the largest top line of their report found twelve like it already served, one a million times too large. The
  gap was clean (all wrong under 0.1, the smallest right one at 0.17), which is what makes it a rule and not a guess.
- **`2023/24` WAS TAKEN FOR 2023, SO A YEAR'S FIGURES STOOD UNDER THE ONE BEFORE.** Found by a test over a real report, whose
  second year was missing. Every split added up. Retailers and Nordic groups end their years in spring.
- **LIST THE REPORTS THAT HOLD A TABLE AND SERVE NOTHING, AND READ WHAT EACH CALLS ITS TOP LINE.** 350 of them: rents,
  premiums, `Basisindtægter`, or three rows that nobody added up. Sixty now read, most for a missing word.
- **AN ABSOLUTE BOUND SUITS ONE SIZE OF COMPANY.** 0.05% was written for Tokio Marine and refused a 500 m split off by one
  unit. Bound rounding by what rounding does: three standard deviations of one error a part.
- **READING MORE TABLES CAN LOSE A SPLIT.** Hydro's and Ithaca's products went because a subtotal now read first and was
  then refused, and nothing looked behind it. Refuse a candidate where it is found, not after it has won.

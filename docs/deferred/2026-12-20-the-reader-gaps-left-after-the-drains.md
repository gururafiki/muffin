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

**CNINFO, brokers, whole yuan and the older forms (2026-12-23, muffin-ingest#281, `cninfo` 27).**
Gated against production over 1,198 targeted reports (brokers, the large gaps, controls) and 971
random ones:
- 159 targeted reports gain a revenue split where they had none (82 brokers, 77 gaps); the random
  sample gains rows in 60 reports and loses none.
- The 19 reports losing placed rows were each read: broker region names fused with branch counts
  (`上海市24`) with `合计` counted as a member, CITIC's periods (2002 → 2021-2023), and two targets
  moving between a company's industry and region splits.
- **Production dates some note tables by the notes' running header.** 中集集团 (000039) prints one
  year under every column of its segment table; read as a row, both its tables took
  `截至2025年12月31日止年度`, and production serves its 2024 split (177.66 bn) as FY2025's. The
  year line now names each table (FY2025 156.61 bn). The bump re-reads every held report.
- **Only a random gate found three regressions** the targeted one could not: a rule from 中国石化
  opened 海汽集团's table on its change columns, a split `分行业或` label stopped 北京医疗's older
  forms, and 江西铜业's regions belonged to the older forms. Gate a reader change over a random
  sample as well as over the documents it was written for.

**EDINET, US GAAP filers and the rules the large gaps taught (2026-12-23, muffin-ingest#282,
`edinet` 14).** A US GAAP filer's segment note is a section of its notes block, and a line labelled
as revenue may add up to revenue less an adjustment column carrying revenue (Omron, Canon). Two
gates over all 30,670 held reports:
- Gate 1 gained 285 revenue splits and lost 2. Every removed fact was traced to one change by
  switching each off in turn (123 reports), which found four defects of the branch: the derived
  figure, offered first, pre-empted the segment-total pass (now the last resort); a のれん inside a
  parenthesis named a goodwill table (京セラ, リコー); 事業セグメント inside Nissan's cash-flow
  heading named a segment table; and `OrdinaryIncomeBNK` as a revenue concept let six banks'
  segment lines match ANOTHER year's consolidated 経常収益 within their slack.
- Gate 2 gained 117 and lost E02322, whose 「海外合計」 is its only overseas line; the subtotal rule
  now reads 「海外計」 and 「海外小計」 only, and E02322 reads as in production.
- Kept as corrections: the consolidated column production stored as a segment (five filers),
  product tables on the business axis (Ricoh and four more), 京セラ's regions as its business.
- **Japan's banks wait on one more change:** the concept gained 27 banks' services and regional
  splits (173 reports, Japan Post Bank among them), but needs a table's anchors bounded by the
  period its own heading states (「当連結会計年度（自 2021年４月１日 至 2022年３月31日）」, in 平成
  or 令和 in older reports). Next in this note.
- Not read then (Fujifilm since, below): 富士フイルム's business table (売上高計 and 研究開発費計 columns) and 中外製薬's (two
  revenue components per region).

**EDINET, Japan's banks and Fujifilm's two shapes (2026-12-23, muffin-ingest#283, `edinet` 15).**
- `OrdinaryIncomeBNK` returns as a bank's revenue. A table under its own period line states that year,
  so a metric's own tag from another year no longer anchors it. A line that is no full year is ignored,
  and a day mistyped by up to three takes the tagged one.
- Fujifilm (E00988): all ten held reports read their business split, as do three of Konami's (E01956).
- A split only a segment total matches is placed after every table has been read, and only where no
  consolidated figure placed one (Sansan, E34960).
- Gate over 30,670 reports: 173 gain a revenue split, none loses one, and nothing placed is unplaced.
  72,485 figures in 3,142 reports (segment profit, assets, capex, depreciation) go from
  kept-unplaced to placed, because the segment-totals pass now reads every table and not only those
  with no revenue split. On 180 of those reports, about 1,120 of 1,136 groups add up to the filing's
  own tagged segment total for that metric and year.
- **Known loss:** Shiseido (E00990, S100IA61) prints its FY2018 segments in two halves. Six
  depreciation figures stored a year late are now dated right, and the other half's two (その他
  10,586 m, プロフェッショナル 72 m, both unplaced before) are dropped by "the first table to state a
  split keeps it". They stay in the printed table. Joining the halves is the fix.
- **Not a misread:** 长江证券 (000783) FY2018. Its regions' 合计 (4,369.2 m) is the company's revenue;
  its business table states no total and sums to 4,230.3 m. One target per report serves the
  business lines and keeps the regions unplaced.
- **中外製薬 (E00932), 2026-12-23, muffin-ingest#285, rolled 22:58.** Its regions state revenue in two
  components a year under no heading. A headless table of places whose yearly columns together come to
  the revenue tagged for that year is read as one figure a region. Gate over 30,670 reports: 28 facts
  added in its seven reports that carry a note (FY2018-FY2025), nothing else changed. No parser bump:
  its reports were still at 13, so its own stage-2 run (`eejvqxxa`) reads them. Only one other company
  held a headless region table with no regions served.
- **Next:** re-measure Japan once `jzxvctji` has drained: of the 42
  large companies left ($743 bn), most are fixed in the reader and only wait for it.

**SEC, the column that adds up (2026-12-24, muffin-ingest#288, muffin-deployment#625).** The parser
took the first figure a filing states for each segment. A filing tags several columns for the same
segments, so Aon, Abbott, 3M, State Street and Nike had their ELIMINATIONS stored and served as
revenue, and the real figures dropped. General Dynamics' FY2009 was served at twice its revenue.
- **The rule:** a column is a concept under one set of qualifiers, and the one read is the one whose
  lines add up to that concept's own total for the company. What it displaces is kept, unplaced.
- **Gate over every held instance (143,217 filings):** 2,425 gain their first revenue split (216
  filers) and 32 filings of nine filers lose a split of ONE line (Rocket, OppFi, NextEra's one tagged
  segment), whose figure is kept, unplaced; 14,063 read differently. 7,925 revenue splits that reached no total, or a
  smaller one, now reach the company's. Korea: 297 of 23,025 differ, 144 splits gained, none lost
  (Hanwha and POSCO International move to the company's total). India: none of 7,812 differ.
- **US banks with no split** (SIC 6000-6199) get net interest plus noninterest income by segment, marked
  computed, only where it adds up: the rule the user set for Korea's banks on 2026-12-22 (Truist,
  First Citizens, Western Alliance, Valley National).
- **19 more revenue labels as fallbacks**, each measured on a named company (Itau, Equity Residential,
  Unum, Fairfax, AngloGold, Hanover). A fallback needs two lines that state something, and together a
  quarter of the company's revenue.
- **Large SEC companies without a split: 237 ($3.21 T) -> 193 ($2.18 T).** What is left, read from the filings:
  one segment only (Ulta, Burlington, VICI, Tower), insurers that state premiums by segment and not
  revenue (Arch, Everest, RenaissanceRe: premiums are not revenue, decided 2026-11-26), and banks that
  tag no segment total (BBVA states net interest only; Lloyds and Bradesco nothing that adds up).
- **Known coincidence:** Eversource Q2 2018 serves four lines with its water business twice, because
  they come to its revenue exactly.
- **Three filer axes** (Gap's regions, ZIM's revenue types, Pampa's businesses): 22 filings change, 15 gain.
- **6-Ks carry segments.** `filing_form` said they carry none, and nobody had fetched one. Of 45 companies
  sampled, 16 place a revenue split from a tagged 6-K: Canadian National's full year (its 40-F holds no
  figure), and BP's, TD's, Scotiabank's and TELUS's quarters. 3,394 tagged 6-Ks of 346 companies are due.
- **A registration a company left no longer hides the one it kept** (muffin-deployment#624): PetroChina, Sinopec,
  China Life and Chalco left the SEC in 2022, and "two filers for one issuer" refused their foreign lines the
  CNINFO link. 4 links, ~$460 bn.
- **Still open:** half-year periods are not typed by the SEC parser (BAT, ING, BBVA).

**An exact sum before a near one (2026-12-24, muffin-ingest#297, muffin-deployment#628).** The parser SEC,
DART and NSE share took the largest set of lines within 0.5% of the filing's total. On a large company
that is a whole line: Tesla's 2025 revenue was served without `Services and other` (12.5 bn), and HP's
regions held the US in EMEA's place. A set that adds up exactly now wins, and so does the total it adds
up to. Over 3,598 SEC filings, 3,261 revenue splits (about 500 companies) add up exactly that did not, 342
splits of other metrics gain a line, none is lost, and one is worse. #628 re-queues about 11,000 SEC, 767
DART and 5 NSE filings, and 44 single ones of China, Japan and Europe.

**Ten share classes had no SEC data (muffin-deployment#629).** SEC writes `PBR-A`, our tickers `PBR/A`. The
CIK map now compares them written one way: Petrobras's and HEICO's second lines, Lennar B, Brown-Forman A
and B, Moog A, U-Haul B, Greif B, Biglari A, Crawford A.

**Europe: a table's own total (2026-12-25, muffin-ingest#298).** The reader placed a split only where its
lines add up to a figure the filing tags. Banks, insurers and several exporters split one they never tag.
- Over all 3,697 held reports: companies with a split 541 -> 620, 677 revenue splits gained and 8 lost,
  none of them a real split (below). Large companies with none for FY2023+: 198 of 540 ($2.81 T) ->
  **131 ($1.17 T)**.
- What it added: a last pass over the lines a table adds up itself; parts folded into their subtotals;
  a table set across two facing pages (Orange, Mapfre, Unipol); four more page layouts; years behind a
  caption or a heading; each report's own words for revenue; the unit from the tags' precision.
- **What it stopped serving:** a split made only of the sides of a bridge. Hikma's `Core results` and
  `Reported results`, columns of its smallest division, were served as 100% of its revenue. The figures
  are kept, unplaced. In Europe only: in Hong Kong income types are a lessor's business lines.
- Checked against each company's other reports: 423 of the gained splits agree within 3%, 210 have
  nothing to compare with, 44 differ. The ones opened are restatements and disposals (Elkem, Energean,
  Sampo's two bases), and one is an error of the filer's, below.
- **Acciona's 2024 report tags every fact a year early**, so its figures are filed as FY2023 and FY2022.
  Its page shows FY2025, which is right. The file name gives it away, and cannot decide: Atrium's 2021
  report has the same mismatch with correct tags. One report of 3,697, left.
- **Left, large, read from their reports:**
  - state no revenue by business: Investor, 3i, Ipsen, Technoprobe, Legal & General, NN (results only);
  - text with no table: Intesa, Saipem, Moncler, Aker BP, Vår Energi, SpareBank 1 Sør-Norge;
  - a page whose digits are set one by one: H&M, Credito Emiliano;
  - one table per segment, named by its heading: IMCD (the only company held with that shape);
  - Evolution's countries, three to a row; Wärtsilä's wrapped headers; SOL's merged columns;
  - no segment-note block tagged in the newest report: Monte dei Paschi, Aviva, Mediobanca, Orion.

**Shiseido, closed.** Two unplaced depreciation figures of one FY2018 report, shown as printed.

**Where the large companies without a split are (2026-12-27).** 1,657 of them over $2 bn, $24.3 T, against
2,979 and $53.9 T on 2026-11-26. 938 ($16.4 T) are in countries no regulator we read covers. A split of revenue
is what counts here: about 30 banks and insurers have one of total income or premiums instead.

| Regulator | Large companies | With no split | What they are |
|---|---|---|---|
| none | 938 | 938 ($16.4 T) | Switzerland, Germany, Saudi Arabia, Australia, Canada and others |
| SEC | 1,911 | 217 ($2.4 T) | newest report read for all but three. One business, or none stated (NextEra, Ulta, VICI, Edison) |
| ESEF | 548 | 159 ($2.1 T) | listed above; 26 more have no report in the index |
| NSE | 354 | 161 ($1.5 T) | most declare a single segment |
| China | 1,164 | 30 ($0.5 T) | 14 of them had no filer, below |
| Japan | 469 | 44 ($0.4 T) | 21 have no filer: property trusts, which have one business |
| Taiwan | 155 | 43 ($0.5 T) | the 13 financial holding companies, being read now |
| Korea, Hong Kong, Brazil | 387 | 65 ($0.6 T) | Brazil's first reading still runs |

**Companies no registry had matched (muffin-ingest#314).** 52 Chinese ones held a listing row with no symbol in
it (Moore Threads, Huadian New Energy, the B-shares of BOE, Gujing and Baosight), and two Indian ones the ISIN
from before a share split. All 54 are matched from the next weekly registry run on.

**The segments' own total (muffin-ingest#315).** Nu Holdings splits its segments' $12,084 m by country, and its
revenue, $15,775 m, counts more. JBS, Birkenstock and Weyco have the same shape: 18 filings gain a split.

**Left on purpose:** COSCO Shipping Ports files its annual report in Hong Kong as a page of links to its parts.
34 companies have done so for 122 reports, and it is the only one with no whole report since 2009.

**Counted again 2026-12-29, every re-read done.** 5,916 large companies; 1,519 without a split of revenue ($22.4 T),
942 of them in countries no regulator we read covers. In the markets we read, 4,397 of 4,974 have one, and 88 of
the other 577 show a split of total income or premiums.

| Regulator | Large companies | With no split of revenue | Of those, total income or premiums |
|---|---|---|---|
| none | 942 | 942 ($16.4 T) | |
| SEC | 1,908 | 184 ($1.7 T) | 35 |
| NSE | 356 | 157 ($1.4 T), most declare a single segment | |
| ESEF | 550 | 119 ($1.6 T), 25 of them without a report in the index | 24 |
| Taiwan | 155 | 29 ($0.4 T) | 14 |
| China | 1,144 | 10 ($0.3 T) | |
| Korea | 153 | 21 ($0.2 T) | 4 |
| Japan | 469 | 41 ($0.2 T), 21 of them property trusts | 1 |
| Brazil | 46 | 9 ($0.2 T) | 6 |
| Hong Kong | 193 | 7 ($0.1 T) | 4 |

**Still open, and being done:** nine countries of the European index that nobody had enabled (Austria, Poland, Ireland,
Greece, Portugal, Hungary, Czechia, Luxembourg, Cyprus): 185 companies, 91 of them large.

**A company with no full year (2026-12-30).** SpaceX ($2.1 T) was the largest of the 184 without a split under the SEC.
Its two quarterly reports are read and add up; the page serves full years, and it has none until its first annual
report. 55 companies are in that position (Honeywell Aerospace, Quantinuum, Janus Living, INNIO). They now show their
newest quarter, under its own date and from a view of its own (`security_segment_quarter`, muffin-deployment#674,
muffin-ui#166). The prospectus was looked at first: in a first listing it carries no tagged figures.

**Lists under a heading that is no kind of ours (2026-12-30).** 78 companies filing with the SEC and 462 Chinese ones
split their whole revenue by SALES CHANNEL (stores, online, wholesale), and the figures add up exactly. They stand
under "More from the filing". Only six companies ($31 bn) have nothing else: Lamar Advertising files billboards, transit
and logos under that heading. A fourth tab beside Products, Segments and Geography is a question for the user.

## Done when

Each bucket above is either fixed and re-measured, or each remaining company carries a cause read
from its own filing (it states no split, it is unreadable, or a shape not read by decision).

**Premiums, decided (the user, 2026-12-25):** an insurer that states premiums by segment and not revenue
(Arch, Everest, RenaissanceRe and five more, about $78 bn) shows them as a split of its own, labelled
`Premiums`, never mixed with or compared to revenue. The 2026-11-26 decision ("premiums are not revenue") stands.

**Built the same day, for every insurer rather than eight** (muffin-ingest#301, muffin-deployment#634,
muffin-ui#157). All 121 insurers filing with the SEC were read, not only those without a split:
- 60 companies state premiums by segment that add up to their total in their newest annual report,
  Progressive ($133 bn), Travelers, AIG, Arch, Everest, RenaissanceRe and Chubb among them. Travelers and AIG
  have a revenue split by region, and state their businesses in premiums alone;
- premiums are read apart from everything else, so no other figure can change, and over 1,384 annual
  reports none did;
- they have their own view (`security_segment_premiums`) and their own section on the page.

Not read: premiums WRITTEN, which some small insurers state by product and not earned (Palomar, Bowhead,
Root). They are another figure, and mixing the two under one label would mislead.

# Brazil's segments from CVM's annual filings (Phase 6c step 11)

Status: APPROVED 2026-12-25 (the user chose Brazil as the next market, knowing the licence and the size).
Follows the Hong Kong step ([2026-12-23-hong-kong-segments.md](2026-12-23-hong-kong-segments.md)), whose
reader it reuses, and [the note on which market comes next](../deferred/2026-12-25-which-market-comes-next.md).

## 1. Current state, measured 2026-12-25

- 173 equities are Brazilian or carry a `.SA` line. 79 are worth over $2bn, and **54 of those, $0.60tn, hold no
  revenue split** for FY2023 or later. The rest are served by the SEC (Petrobras, Vale, Itaú, Ambev).
- Nothing is collected from a Brazilian source today.

## 2. The provider, measured

- **Licence: Open Database Licence (ODbL)**, stated on every dataset page of dados.cvm.gov.br. Reuse is
  allowed, commercially too, with attribution. A derived database that is published must carry the same
  licence. The app names CVM as the source beside the figures.
- **The register of companies** is a yearly file (`fca_cia_aberta_<year>.zip`, 0.4 MB) naming each company's
  tax number and its **stock tickers**. Three years of it, plus four tickers entered by hand, match **126 of our
  143 `.SA` lines**. The 17 left are property funds, which file elsewhere. The four (`market.filer_ticker`) are
  companies whose register entry holds something else where the ticker should be: `000000` (BTG Pactual), `4030`
  (CSN), `25585` (CSN Mineração), `ADR` (MBRF).
- **The index of annual reports** is a yearly file (`dfp_cia_aberta_<year>.zip`, 8 to 13 MB, back to 2010) with a
  link to each report. It is rewritten weekly.
- **For our companies: 1,629 annual reports since 2010**, counting only the newest version of each year.
- **A report** is one ZIP of 7 to 39 MB, fetched from www.rad.cvm.gov.br in about 50 seconds, one at a time.
  About one first request in five answers a 162-byte error text, and the next one the report. All of them:
  about 19 GB and 22 hours.
- **What a report holds:**
  - an XML with the balance sheet, income statement and cash flow of **three years**, under a fixed chart of
    accounts (`3.01` is revenue), consolidated and for the parent company, with its unit;
  - inside that XML, the company's own files as PDFs. Attachment `412` is the notes, `1653` the management's report;
  - a generated PDF of the whole filing, which is not needed.
- **Reports before about 2018 are packed by CVM's earlier program**: a ZIP inside the ZIP, with the accounts in
  `InfoFinaDFin.xml` (type 1 the company alone, 2 the group) and the PDFs in `AnexoDocumento.xml`. Its amounts
  carry ten decimals (`6896102.0000000000`), while the current program writes `6.896.102` in places, so a dot
  before three zeros is a thousands mark and only exactly ten decimals are decimals.
- **The unit in the XML is the accounts', not the notes'.** Petrobras files thousands and prints its notes in
  millions.

**So the figure a split is held to needs no finding.** In Hong Kong the reader looks for the income statement in
the PDF, and most of its misses came from that. Here the filing states it.

## 3. The reader

`facets/br_note.py`, on top of Hong Kong's (`en_note`, `pdf_tables`), written against 101 real reports: 60 of
FY2025, 20 of FY2017 and 21 of FY2011. **83 give a split that adds up to a figure the filing states.**

| Shape met | What the reader does |
|---|---|
| The company beside the group in one table (`Controladora`, `Consolidado`) | parts the table and keeps the group |
| A list of sales, then taxes, then net revenue | the table proves its own total: sales less deductions must equal the audited revenue |
| Segments across, regions down (Suzano) | reads it by the heading's kind when the line that adds up is by segment |
| A bank | its total income; summed from the printed lines and marked computed where no total is printed |
| Words and figures a PDF breaks into pieces | rejoined, on pages where over a fifth of the words are single characters |
| Footnote marks, `(reapresentado)`, years at two heights, another kind of dash for nil | taken out, or read as what they are |

**The 18 that give none:** one segment only (PRIO, Hypera, BB Seguridade 2017), tables set as pictures (CPFL,
Porto Seguro, Itaúsa), a garbled font (Embraer 2025), nested subtotals (Eneva 2017), and TIM, Itaú, ISA 2011 and
SAUD3, whose notes hold no table that adds up.

**Checked against the SEC filings of the same companies** (Ambev, Gerdau, Suzano): every line equal where both
state the same measure. That comparison also found a mistake in the SEC reader, fixed separately
([the sums of a grid](../deferred/2026-12-26-sums-over-a-grid-counted-lines-more-than-once.md)).

## 4. Data model

One new control table, `market.filer_ticker` (a ticker a register leaves out; the worker reads it and may not
write it). CVM is a regulator in the segment family, written through `file_filing`.

| Row | Value |
|---|---|
| `data_source`, `disclosure_source` | `cvm`; enabled once a tiny subset has been read live |
| `disclosure_coverage` | `cvm`, `BR` |
| `filing_form` | `cvm`, `DFP`: annual, carries segments, kind `accounts` |
| `segment_parser` | `cvm`, 1 |
| `segment_axis` | `cvm:segments` (business), `cvm:products`, `cvm:geography` |
| `segment_note_rule` | regulator `cvm`, in Portuguese |
| `security_filer` | `cvm`, the six-digit CVM code |
| `security_filing` | `accession_number` the document's number (`154872`), `report_date` the year end, `filing_date` the day CVM received it, `report_url` the link |

- **One regulator per company:** the registry skips a company that holds a placed split from the SEC.
- **A corrected version replaces the first:** the index names each year's versions, and only the newest is read.
- **The currency is the real.** The XML states the unit.

## 5. Architecture

| Asset / def | Partitions | Pool | What |
|---|---|---|---|
| `raw_cvm_register` → `security_cvm_filer` | — | `cvm`, `sql` | the last three yearly registers, and our companies' CVM codes by ticker |
| `raw_cvm_index` → `cvm_filing` | year | `cvm`, `sql` | the yearly index kept whole, and `security_filing` rows |
| `raw_cvm_filings` | `cvm_filer` | `cvm` | each due report's ZIP, kept whole, one row a row group |
| `cvm_segment` | `cvm_filer` | `pdf`, `sql` | the reader in a child process, then `file_filing` |
| `cvm_weekly`, `new_cvm_filers`, `cvm_reports_due`, `every_cvm_report_was_read` | — | — | schedule, sensors, check |

An answer that is not a ZIP is asked again up to three times and is never recorded as an absence.

## 6. Decisions taken here, open to objection

1. **Every report since 2010.** 19 GB fits the volume (101 GB free on 2026-12-25).
2. **The newest version of each year only.**
3. **A bank's lines are its total income**, as for the other countries, computed from its printed lines where it
   prints no total (Banco do Brasil, Bradesco).
4. **Not in this step:** the statements themselves. The XML has audited accounts for three years, and the quarterly
   form (ITR) has the same shape, where we hold Yahoo's. A follow-up note covers it.

## 7. Validation and gates

- A sample of 101 reports (section 3), read before the lane goes live.
- Every split: its sum against the XML, its member names read by eye, and last year's figures against the
  previous report's.
- **Every stored Hong Kong report** read by both versions of the shared reader. The first run found what 208
  reference reports had not: an equity statement read as a split (MTR 2010) and titles read as part of a name.
- Then the usual stages: tests, a local run, a PR, a tiny subset live, the backfill at low priority.

## 8. App and observability

- `memberLabel` passes `cvm:` names through; the section names CVM and the licence.
- `providers.json` gains `cvm`; the segment guard gains the regulator.

## 9. As built (2026-12-26)

- **Shipped:** muffin-ingest#305 (the lane) and #307 (its schedules on), muffin-deployment#641 (rules and
  control rows) and #642 (the source enabled), muffin-ui#159 (the section names CVM and the licence).
- **The register** maps 110 securities to 106 companies. 16 more are read from another regulator, and 17
  are not in the register under a code we hold.
- **The lists** of 2010 to 2026 name 1,514 annual reports of those companies, 75 to 111 a year.
- **The first five** (WEG, Natura, Lojas Renner, Banco do Brasil, Localiza): 5 of 5 reports read, 165 rows,
  130 placed, 0 failed, and every split equals the total the company filed. The run took 335 seconds.
- **The history** is read by `cvm_reports_due`, four runs of five companies at a time behind everything
  else. A report takes CVM 40 to 110 seconds to serve, so 1,514 of them are one to two days of requests.
- **What the shared reader learned for it** (and Hong Kong gained): a line printed over its parts is one line,
  a year printed once in the header belongs to the rows under it, and expenses by nature are no revenue.

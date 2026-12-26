# Which market comes next, after Australia was left out

Created 2026-12-25 · Asked for by the user: another market, **with its site's terms read first** ·
Status: **DECIDED 2026-12-25: Brazil** (the user, knowing the licence and the size).
Spec: [2026-12-25-brazil-segments.md](../specs/2026-12-25-brazil-segments.md)

## Why it is deferred

A new market is several days of building and a source we depend on afterwards. Australia was
recommended before anyone had read its site's terms
([what that cost](2026-12-25-two-exchanges-sites-restrict-automated-use.md)), so the terms come first here.

## Context, measured 2026-12-25

Companies over $2bn holding no revenue split for FY2023 or later, by country, with what each official
source says:

| Country | Without a split | Source | Its terms, as read |
|---|---|---|---|
| Switzerland | 90, $2.55tn | SIX Exchange Regulation | Commercial use of the site needs SIX's written consent |
| Saudi Arabia | 52, $2.40tn | Saudi Exchange | Refuses automated clients |
| Germany | 100, $2.34tn | Unternehmensregister | Public viewing without an account. Says nothing about automated access; accesses are logged to detect misuse |
| Australia | 110, $1.42tn | ASX | Private use only. Left out by the user |
| Canada | 100, $1.02tn | SEDAR+ | Its terms page refused to open |
| **Brazil** | **54, $0.60tn** | **CVM open data (dados.cvm.gov.br)** | **Open Database Licence (ODbL): reuse allowed, also commercial, with attribution. A derived database that is published must carry the same licence** |
| Singapore | 40, $0.53tn | SGX | The terms page showed no text |
| Mexico | 29, $0.39tn | BMV | Forbids automatic copying |
| Thailand | 38, $0.39tn | SET | Personal, non-commercial use |
| Malaysia, Indonesia, Israel | 42, 28 and 43 | Bursa, IDX, MAGNA | Refused to open |

**Brazil, looked at in full:**
- The regulator publishes a yearly index of every annual report (DFP), with a link to each. The index for
  2025 has 766 rows; the dataset page offers 2021 to 2026.
- A report is one ZIP of 7 to 39 MB holding the statements as XML and the whole report as a PDF.
- Eleven reports of large companies were opened. **All eleven have a text layer and a note on segments**
  (WEG, Banco do Brasil, BTG Pactual, BB Seguridade, Klabin, Rede D'Or, Eneva, Porto Seguro, Rumo, Ultrapar,
  Banco Votorantim). A plain search for a table finds six of them: the others put the heading on an earlier
  page, or separate its words with a different space. No reader has been run over them yet.
- WEG's table adds up to its revenue (40,804,110 thousand reais) once the eliminations are counted.
- About one first request in five answered a short error page, and the next one the report.

**Germany has a date.** The EU's single access point (ESAP) opens to the public on 10 July 2027, with
machine-readable annual reports. National registers have been sending it their filings since July 2026
([ESMA](https://www.esma.europa.eu/press-news/esma-news/esma-launches-data-collection-under-first-phase-esap)).
German reports are not in filings.xbrl.org, our present European source. Whether ESAP will offer German
reports in bulk is not confirmed.

## What to do

1. ~~Decide the next market with the user.~~ Brazil.
2. ~~If Brazil: plan it as Hong Kong was planned (registry from the CVM code and CNPJ, reports by year, the
   position reader with Portuguese vocabulary), and gate the reader over all large companies first.~~ The spec.
3. Look at ESAP again in July 2027.

## Done when

The user has chosen, and the choice has a spec in `docs/specs/`. **Both true since 2026-12-25.** What stays
open is step 3, which has its own line in `todos.md`.

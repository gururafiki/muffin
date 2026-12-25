# English annual-report PDFs are the last segment source

Created 2026-11-26 · Due when Phase 6c (steps 1–8) is done · Status: open (option G, deferred by
the user)

## Why it is deferred

About 500 large companies (~$12 T) have no machine-readable segment source:
- Switzerland: Roche, Nestlé, Novartis without its 20-F;
- Saudi Arabia: Aramco;
- HK-only companies: Tencent, Xiaomi, Meituan (139 large, $1.7 T);
- Australia;
- Singapore;
- Germany outside the SEC filers, since filings.xbrl.org does not index Germany.

Their annual reports are English PDFs. HKEX and ASX publish them; Switzerland and Germany leave them
on company sites or on a register with no API. Reading them means building per-market discovery and
a PDF table reader in English. That is a larger build than any of options A–F, so it waits until
those have landed and their yield is known.

## Context

- [The options note](2026-11-26-where-the-missing-segments-can-come-from.md), measurement 7 and option G.
- China's PDF reader (`facets/cn_pdf.py`) and the shared segment-note interpreter
  (`facets/segment_note.py`, Phase 6c step 5) are the parts that could be reused.

## Measured, 2026-12-23: Hong Kong

- **153 large companies ($1.77 T)** trade as `.HK`, hold no split and no filer.
- **Discovery is a keyless API.** HKEXnews: `search/prefix.do` gives a stock's id, and
  `search/titleSearchServlet.do` (t1code 40000, t2code 40100, `lang=EN`) its annual reports. 13 of the 14
  companies sampled across the size range had an English PDF, 2-48 MB, listed for each year asked.
  COSCO Shipping Ports files an HTML index of parts instead.
- **The notes are text.** All had a text layer. In 9 of the 11 reports read, the segment table's parts add up to its printed
  total (Tencent, AIA, CITIC, Swire Pacific, Swire Properties, OOIL, Tingyi, Xinyi Glass, China Re),
  with `facets/positioned.py` rebuilding the tables from `cn_pdf.page_items` unchanged. Missed: BOC Hong
  Kong (its note is under another title) and Iluvatar (one segment).
- The two table shapes are the ones the shared reader knows: segments across with the total last, and
  members down with years across. The unit is printed over each column.
- A reader written for these is an English PDF reader, so Australia, Singapore and the others need
  only their own discovery.

## What to do

1. After Phase 6c, re-measure the large no-split population by country.
2. For the two largest remaining markets, measure:
   - how filings are discovered (HKEX's `titlesearch`, ASX announcements);
   - whether the segment note is a text table and not an image;
   - whether the shared interpreter, anchored on a total read from the same report, reads it.
3. Put the measured options to the user.

## Done when

The user has decided whether and where to build option G, on measured yield.

## 2026-12-24: what comes after Hong Kong, measured

Companies without a split for FY2023 or later, by the exchange we price them on (large = over $2 bn):

| Exchange | Without a split | Large | Large, $T | A source for all of them |
|---|---|---|---|---|
| Switzerland (`.SW`) | 129 of 142 | 90 | 2.80 | none found: each company's own site |
| Saudi Arabia (`.SR`) | 122 of 122 | 52 | 2.38 | Saudi Exchange refuses non-browser clients |
| Germany (`.DE`) | 148 of 152 | 101 | 2.27 | none found: filings.xbrl.org holds no German report |
| **Australia (`.AX`)** | **295 of 306** | **111** | **1.36** | **ASX lists a company's announcements by year, no key, back to 1998; the PDFs download** |
| Canada (`.TO`) | 146 of 240 | 100 | 1.01 | SEDAR+, not tested |

**Australia is readable today.** Tonight's Hong Kong reader, unchanged, on four FY2025 reports fetched from ASX:
- Wesfarmers: eight segments (45,576 m) and nine kinds of revenue (45,700 m), right;
- Woolworths: five segments, right, before eliminations; Goodman: regions and kinds of income, right;
- Telstra: no statement found;
- every currency was wrong: `$m` is read as US dollars or, in one, euros. It needs its own unit rule.

Two of the six sampled companies (CSL, Brambles) name their report otherwise in the list. Not measured:
sizes and years for the whole market. The four PDFs were 13-39 MB.
SGX's list of financial reports also answers without a key (13,733 items); Bursa Malaysia redirects.

**Decided (the user, 2026-12-25): Australia is next.** Switzerland and Germany (no central source), Canada
(untested) and stopping were the other options.

**Held the same day.** Every ASX document opens behind a page that allows private and personal use, and asks
for written permission for commercial use, which it says includes collecting and redistributing. The
recommendation above did not say so. HKEX's terms forbid automated access altogether. Both are the
user's decision: [note](2026-12-25-two-exchanges-sites-restrict-automated-use.md).
**Before any other country is offered, its site's terms are read first**, Canada's SEDAR+ and Singapore's
SGX included.

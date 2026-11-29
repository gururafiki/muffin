# Taiwan's segment note is in its PDF reports, not its XBRL

**Why.** Phase 6c step 8 (option F of
`docs/deferred/2026-11-26-where-the-missing-segments-can-come-from.md`) was a probe of Taiwan's
MOPS, with the result going back to the user before anything is built. On 2026-11-28, **151 of the
158 Taiwanese equities over $2 bn ($1.86 T of $5.58 T) held no placed revenue split for FY2023 or
later.** The seven that do are reached through the SEC (TSMC's ADR, by the sibling copy).

**Context.**
- Spec: `docs/specs/2026-11-26-more-segment-sources.md`, step 8.
- Probe files (scratchpad, not kept): FY2025 consolidated reports of 2330, 2317, 2308 and 1301, and
  each company's rendered XBRL report.

## What was measured

1. **The XBRL report carries no segment note.** MOPS's `t164sb01` renders the filed iXBRL. For all
   four companies it holds 120-151 `tifrs-notes` concepts and no dimension except
   `ComponentsOfEquityAxis`. Its text, read in big5, never mentions 部門. The XBRL is useful only as
   the anchor: it tags consolidated revenue.
2. **The PDF report carries the IFRS 8 note, and its tables add up.** `doc.twse.com.tw`'s
   `t57sb01` lists each filing. `202504_<code>_AI1.pdf` is the FY2025 consolidated report in
   Chinese, and `AIA` is its English edition. A `step=9` request returns a one-time `/pdf/` link.
   The text is a real text layer, extractable with pypdfium2, which the China reader already uses.

| Company | Note | Tables, FY2025 |
|---|---|---|
| Formosa Plastics (1301) | `十四、部門資訊` | six segments plus `調整及銷除` and `合計`, segments as columns, summing to revenue 175,411,403 (仟元); geography summing to the same |
| Hon Hai (2317) | `(三)部門資訊` to `(五)地區別資訊` | four subgroups plus `沖銷數` and `合併`, summing to 8,103,105 (百萬元, stated in the table); product split to the same; geography summing to 8,103,104,763 in the report's default 仟元 |
| Delta (2308) | `(三)部門資訊` to `(六)地區別資訊` | four business groups summing to 553,981,277 against a revenue of 554,885,168 (0.16% short, not yet read why); geography summing to revenue exactly |
| TSMC (2330) | `三九、營運部門資訊` | one segment. The IFRS 15 note (`客戶合約收入之細分`) splits revenue by product, region and platform, each summing exactly to 3,809,054,272 |

3. **The shapes are China's.** Headings are numbered and in Traditional Chinese. Segments are
   columns or rows, and the units vary by table (仟元, 百萬元). Delta's text stream is out of visual
   order and letter-spaced (`營 運部門 損益係`), so a reader must place items by position, as
   `cn_pdf` does. Hon Hai's note mixes units: its segment and product tables state 百萬元 in their
   headers, and its geography table, which states none, is in the report's default 仟元.
4. **Reachable from the node at 94 KB/s** (Formosa's 1.9 MB report in 20.6 s), against ~10 KB/s on
   2026-11-26. Reports are 1.9-10.2 MB, so ~20-110 s each: one annual report for each of the 151
   companies is about 2-3 hours, paced.

## What building it would take

- A `cn_pdf` vocabulary for Traditional Chinese: `部門資訊`, `營運部門資訊`, `產品別`, `地區別`,
  `客戶合約收入之細分`, the units `仟元` and `百萬元`, and the total and adjustment words `合計`,
  `合併`, `調整及銷除`, `沖銷數`.
- A MOPS registry. `security_filer('mops', <4-digit code>)` comes from `.TW` and `.TWO` symbols.
  TPEx lines are filed under `TT` (2026-10-04).
- A lane: list each filer (`t57sb01 step=1` per year), fetch the `AI1` report (`step=9`, then
  `/pdf/`), and keep raw whole as China's reports are kept. Stage 2 reads the note against the
  tagged revenue from `t164sb01`.
- A gate over held reports before enabling, as for every reader.

## What to do

**Decided 2026-11-28 by the user: build F after ESEF** (step 8b), once `esef` is enabled and its
drain audited. Follow the spec's step-5 shape: control rows, lane, reader gate, tiny subset live.

`esef` was enabled on 2026-11-28 and its drain audited the same night, so the precondition is met.
**Order, set 2026-11-28 (my call; the user can swap it):**
1. finish Japan ([its note](2026-11-28-japan-s-history-loads-then-edinet-is-enabled.md));
2. build banks' total income ([its note](2026-11-28-a-bank-s-segment-split-is-its-total-income.md)),
   which is decided and smaller;
3. then Taiwan.

Taiwan starts with its own planning pass through the nine stages (`dagster-ingestion-best-practices`):
- the Traditional-Chinese vocabulary for `cn_pdf`;
- the MOPS registry and report list (`t57sb01`: `step=1` lists a year, `step=9` returns the one-time
  PDF link);
- the XBRL revenue anchor;
- fixtures captured from 2317, 2308 and 1301.

## Done when

F is built, gated over held reports, and live on a tiny subset.

# A read table's other lines are stored and not shown

Created 2026-12-12 · Follows [the note readers keep every table](2026-12-07-the-note-readers-keep-every-table.md) · Status: **built 2026-12-12 (muffin-ingest#243, muffin-deployment#585, muffin-ui#150); re-read draining**

## Why

The note readers (EDINET, ESEF) store each table of a segment note in one of two ways:
- a table they read becomes figures in `security_segment`;
- every table, read or not, is stored as printed in `market.segment_note_table`.

The stock page shows as printed only the tables that were **not** read (the user, 2026-12-07). So
whatever a read table holds beyond the lines read into figures is stored and never shown:
- **adjustment columns:** 調整額, 消去, 全社, `Eliminations`. `segment_note._lines` folds them into
  `Line.adjustment`, which is used only to offer a derived total, and stores no figure. Japan
  Tobacco's FY2025 intersegment elimination (−2,687 百万円) is one;
- **rows with no metric the reader stores:** intersegment revenue (`セグメント間収益`),
  impairment (`減損損失`), equity-method income (`持分法による投資損益`). Japan Tobacco's FY2025
  business table holds five such rows.

The XBRL lanes keep the same facts as members at partition 0 (`IntersegmentEliminationMember`,
for example), and they show in "More from the filing". So the note readers are the only path that
hides them.

This also blocks a vocabulary fix. Norwegian and Swedish hyphen-broken names (`elimine- ringar`,
`koncern- justeringar`) are stored today as placed members of the split. Classing them correctly
as eliminations would move their figures from shown to hidden.

## Options

- **A. Show read tables as printed too**, marked "read into the figures above". The data is already
  stored, so only the view (`security_segment_note_table` filters `outcome <> 'read'`) and the
  section's caption change.
- **B. Store those lines as figures at partition 0**: each adjustment column under its own name, and
  each row whose metric the reader can name. They then join "More from the filing", like the XBRL
  lanes' eliminations. Rows with no metric code (impairment, intersegment revenue) stay printed only.
- **C. Both.**

## Decided (the user, 2026-12-12): both

- Adjustment columns, and rows whose metric the reader can name, are stored as figures at
  partition 0, each under its own name, and join "More from the filing".
- Read tables are shown as printed too, marked as read into the figures above, so a row with no
  metric code is still visible.

What to do: one reader change (muffin-ingest), the view and its caption (muffin-deployment,
muffin-ui), then a parser bump so every held report is re-read. The Nordic vocabulary follows it
(`elimine- ringar` and the others), because classing those names as eliminations then keeps their
figures.

## As built (2026-12-12)

- **Figures:** each adjustment column or row is kept under its own name. A line whose metric is
  known but that matches no tag is kept too, dated by its table: a stock at the table's end, a flow
  over its one duration, and not dated at all when the table's matched lines cover several periods.
  All of them sit at partition 0 with no `reconciled_to`, and they never decide which way a table
  is read.
- **Display:** `security_segment_note_table` serves read tables too, labelled "Read into the
  figures above".
- **Gate:** 197,601 figures kept, 132,957 of them 調整額 columns. A test of E00250's shape proves
  that a kept figure no longer turns a table around.

## Done when

Every figure in a held segment note is either a placed or unplaced fact, or visible as printed on
the stock page.

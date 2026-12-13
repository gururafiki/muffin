# The note readers keep every table

Created 2026-12-07 · Step 5 of [every segment figure is kept](../specs/2026-12-06-every-segment-figure-is-kept.md) · Status: **gaps fixed and every table stored (#242, 2026-12-07); a read table's other lines kept (#243, 2026-12-12); Nordic vocabulary and CNINFO's skipped groups next**

## Why

The XBRL lanes now keep every dimensioned figure (steps 1–4). The note readers (EDINET, ESEF,
CNINFO's note stage) already keep the lines they read and cannot place: those rows sit at partition
0 and show in "More from the filing". What they lose is **whole tables**. Summed once per run at the
current parsers:

| Lane | Reports read | Tables in segment notes | Tables read | Skipped by kind | No tagged figure matched | No unit | Kind unknown |
|---|---|---|---|---|---|---|---|
| EDINET (parser 6) | 23,937 | 150,834 | 64,791 | 62,195 | 18,523 | 4,506 | 819 |
| ESEF (parser 5) | 3,697 | 19,742 | 2,539 | 332 | 16,817 | 0 | 54 |

What those tables are, read from a sample of 30 EDINET and 29 ESEF reports (each filer's newest
held report, 327 tables):
- **Segment figures skipped on purpose:** goodwill and impairment by segment, major customers,
  reconciliation items, non-current assets by region, capital employed by segment.
- **Real splits the reader fails on:**
  - Orkla's whole segment table (468 numbers, Norwegian labels) matched no tagged figure;
  - Grifols' split by activity and area failed the same way;
  - a Japanese table (67 numbers) was dropped for no unit, because its unit line is printed as a
    separate table.
- **Text tables:** each segment's products and services.
- **Other content inside a segment note:** SCOR's insurance contract analyses and loss triangles.

In the sample, ESEF's tables that matched nothing held 6,926 numbers, against 2,829 in the tables
read.

## Decided (the user, 2026-12-07)

- **Both:**
  - where the reader can tell a figure's metric, unit and year, it is stored as a figure and joins
    "More from the filing";
  - every other table is stored as the filing printed it, and shown under the same section.
- **Every table** in the segment note is kept, text tables included.
- **The reader gaps are fixed first**, measured across every held report and gated, so a table that
  is really a split becomes one rather than a printed table.

**And the same afternoon:** every table is stored, and the stock page shows as printed only the
tables whose figures are not already on it as a split or in "More from the filing".

## What to do

1. **Measure the gaps:** each filer's newest held report, every dropped table that has a segment
   kind, at least two members and figures. Group them by cause, and read examples.
2. **Fix the reader** for the largest causes. Gate the fix over every held report (before against
   after) and read every difference. Then PR, roll, and bump the EDINET and ESEF parser versions.
   Raw holds every report whole, so the re-read fetches nothing.
3. **Storage:**
   - figures from the tables the reader can interpret go into `security_segment` at partition 0;
   - a new table holds the rest as printed (filing, position in the note, heading, unit line,
     cells).

   Schema first, then the library, then the UI.
4. **CNINFO:** measure what its reader skips (the `cninfo:skipped` groups, such as a second product
   split or a sales mode, and any table beyond the mandated one) and apply the same rule.

## Done when

No table in a held segment note is dropped silently: each is read as a split, stored as figures, or
stored as printed. The stock page shows all three.

## Reader gaps, measured 2026-12-07

A probe over each filer's newest held report classified every dropped table holding four or more
numbers:

| Cause | EDINET tables (filers) | ESEF tables (filers) |
|---|---|---|
| Skipped on purpose (customers, goodwill, reconciliations) | 4,249 (1,404) | 108 (83) |
| A cell equals some tagged figure | 376 (199) | 1,666 (515) |
| No unit line | 201 (71) | 0 |
| Nothing the reader knows | 447 (255) | 268 (162) |
| A metric it knows, no tagged total | 85 (52) | 38 (28) |
| Restates a split already read | 59 (52) | 157 (100) |

"A cell equals some tagged figure" is an upper bound: many cells match an unrelated tag by
coincidence. Three rules came out of reading the tables:
- **A unit in the header** (EDINET): `(百万円)` in each column's name (Sumitomo Corporation), or a
  row of `百万円` under the segments (Japan Tobacco, ANA). A cell that is only a unit names no
  column.
- **A total found by its tag** (ESEF): Orkla sets its segments, a subtotal, other columns and the
  group, headed only `Orkla`. The last member, when it is the largest and equals the tag of the
  line's own metric, is the total. It is tried only after every table has been read the ordinary
  way, because read in document order Veidekke's messy cross-tab took the year's geography from its
  clean country split.

Gate over each filer's newest held report:
- EDINET: 53 gained, 20 changed (additions, and one misread corrected), none lost;
- ESEF: 5 gained (Orkla, Volvo, Carlsberg, Kalmar, Terveystalo), 3 changed (additions), none lost.

Left for the vocabulary (a control-table change, measured separately): Norwegian, Swedish and
Finnish totals and eliminations (`konsern`, `elimineringer`, `yhteensä`). Without them EQT's and
Peab's reconciling items read as lines of the split, and a subtotal reads as a one-member split.

## Second pass, 2026-12-12 (muffin-ingest#243)

The figures in the spec's *As built — step 5*. Three things worth keeping in mind for the next
reader change:
- **A per-report gate needs a cross-report check for dates.** A figure that changes year is
  corroborated, or not, by the same filer's other reports, because a prior-year table restates
  what the previous report filed as current. That check settled 148 year moves (165 against 4)
  without reading each table.
- **A fact the reader adds must never vote.** The orientation choice counts members, so figures
  kept beside a split must be counted apart from it.
- **A gate's base is the running image**, so its output can be reused while only the branch side
  is re-run, in three parallel shards: about 25 minutes for 29,688 reports instead of two hours.

Still to do: the Nordic vocabulary (`elimine- ringar`, `koncern- justeringar`, `konsern`,
`yhteensä`, `segmentit yhteensä`: tens of rows in a handful of filers, measured 2026-12-12), now that
an elimination keeps its figure; whether a nil cell counts as a member when two readings are
compared (E00250); and CNINFO's skipped groups.

## Third pass, 2026-12-12/13 (muffin-ingest#244, #246)

Shipped:
- #244, the table-period rule and footnote pieces, rolled 2026-12-12 23:22. ESEF's re-read is
  version 8.
- #246, page-split tables joined, rolled 2026-12-13 02:53. EDINET's re-read is version 9
  (muffin-deployment#587).

The gate numbers are in those migrations' headers. Five follow-ups found on the way, none blocking:

- **E31977's page-split halves are not joined.** Its layout fails #246's join test. The base
  reader's partial split of the right half (placed against an "other sales" subtotal tag) is
  withdrawn, so nothing wrong is served, but neither is its split.
- **Only one matched line per (metric, period) can be stored.** Mondi prints both external revenue
  and gross segment revenue, and both reconcile (the gross one through its elimination). They share
  member names, and `security_segment`'s key has no room for a second line. The reader now serves
  the line that reconciles on its own figures, so seven ESEF reports switched from gross to
  external revenue. Keeping both needs a second key (a line role), which is a model change.
- **CNINFO puts business lines on the geography axis.** The market-diagnose §8 query A lists 363
  CNINFO filings with members such as `1、物业管理`, `一、饲料` and `FDY长丝` on a geography axis
  as well as on another kind.

  Measured more widely on 2026-12-13, as revenue rows sharing a member between 分地区 and another
  axis: 1,464 filings and 1,699 members. 1,040 of the members contain 其他, leaving 487 filings
  with a shared member that is not. Sampled, they fall into four kinds:
  - **Eliminations named on both axes** (`公司内各业务分部相互抵销`, `内部抵消`, `分部间抵销`).
    These are adjustments that should be classed as such.
  - **A geography group holding the business split.** 1225123321's 分地区 partition 1 repeats its
    分行业 lines, while its real regions (境内, `注境外`) sit at partition 2.
  - **A total read as a member**: 1209855427 serves `营业收入` alone on 分产品 and on 分地区.
  - **Compound business-by-region names**, such as `清洁能源业务—辽宁省内`. These are the filer's
    own and legitimate.

  Numbered geography members are mostly real places (`1、浙江省`), so numbering alone is no
  signal. The first three kinds are reader gaps. Fixing them needs a CNINFO bump to 22, which is
  cheap: the re-read keeps every PDF it fetches.

  **2026-12-13, read on the documents (branch `cninfo-totals-and-three-year-tables`):**
  - **Eliminations named on both axes are legitimate.** The filer prints the elimination row in
    each table.
  - **1225123321 (中国建筑 FY2025):** the regions are followed by a third table,
    `近三年营业收入及占比情况` (revenue by industry over three years), which was read as more
    regions. The note marker `注` beside 境外 was also fused into the name (`注境外`).
  - **1209855427 (北京华联 FY2020):** `营业收入` is the only row under 分产品 and 分地区, so the
    filer states no product or region split.
  - **Totals read as members.** 伟思医疗 (688626) prints `合计：` with a colon, and its products
    reconciled to twice its revenue. Other spellings filers give the total, each found as a placed
    one-member split equal to its target: `合并` (12), `合计数` (5), `合并数` (2), `合计额` (1).
  - **Shipped as muffin-ingest#247 (rolled 2026-12-13 05:55) and CNINFO parser 22
    (muffin-deployment#588).** The gate covered each filer's newest held report (1,751) and the 91
    held targets.
    - Newest set: 1,744 reports unchanged, no value changed.
      - 6 totals withdrawn from one-member splits.
      - 1 single-industry split gained (伟思医疗).
      - 600229 FY2018's split withdrawn. It carried `小计：` as a member beside its own parts.
    - Targets: 中国建筑's 分地区 is 境内/境外 at partition 1, and 5 splits were gained.
    - One value changed: 600223 FY2005 prints a combined industry/product table with an
      elimination in each half. Both halves read onto 分行业, so the two eliminations are now one
      partition-0 member carrying their sum.
  - **Exposed by #247: positive eliminations.** Some tables print a gross subtotal (`小计`, or
    `合计` before the elimination), then the elimination as a positive number (`内部抵消数`), then
    the net total. With the totals now recognised, the members reconcile to the gross subtotal but
    not to the net total, so they stay at partition 0. Before, they were served double-counted.
    - Over the newest set, 14 such facts in 7 reports are unplaced, against 80 of 83 negative
      eliminations placed.
    - 600138 FY2006 also shows that the target, the largest stated total, is then the gross region
      total (2,884.65 m) rather than the net 2,865.81 m, which leaves its exactly reconciling
      industry split unplaced.
    - **Shipped as muffin-ingest#248 (rolled 2026-12-13 06:36) and CNINFO parser 23
      (muffin-deployment#589).** An elimination printed positive is stored negative only when the
      table's own sums say so:
      - the rows since the last stated total, less it, equal the total; or
      - it is the only thing between a gross stated total that restates the rows above it and the
        net total, with gross − elimination = net. The gross total is then no stated total.

      A printed minus sign is never flipped.
    - Gate, against #247:
      - Newest set: no split lost, 11 gained. Among them are 凤凰光学 FY2010, whose old test had
        asserted nothing could be placed, and 城市传媒 FY2018.
      - Targets: 6 gained (中青旅 FY2006 among them).
      - In four reports only the elimination's sign changes, and it stays unplaced.
    - **Net subtotals: muffin-ingest#249, CNINFO parser 24 (2026-12-13 08:08).** `抵销后小计`
      and `抵消后合计` are net totals. Their `小计`/`合计` had made them named totals, so
      `抵销后` was read as a group's own row and served as a member beside the parts it nets
      (航民股份 600987 FY2009–14, 600395 FY2006–10).
      - **The rule exposed a weak target.** In the older forms, the target is the largest of the
        stated totals and the sums of tables that state none. Once the gross `合计` was no longer
        a stated total, 金健米业 600127 FY2006's `10%以上` product list became the target and was
        served as the whole company.
      - **The fix:** a table stating none may claim more than a total stated net of an elimination
        only as the gross figure that total was netted from. 天通股份 600330 FY2005's complete
        industry split equals its regions before `抵销`.
      - **A first version excluded every such sum and lost 600330's split (gate `cn5`).** Gating a
        target rule against the newest set is what found it.
      - **Gate `cn6`:** newest set unchanged. Targets gained 5 splits and withdrew 4 wrong ones:
        two served `抵消后`, one reconciles to no stated total, and one lists a business beside its
        own products.
  - **Next CNINFO batch, not bumped alone.**
    - **The cost of a bump:** every bump makes CNINFO's whole history due. Stage 2 read the gate's
      1,842 reports in about 2.4 s each, so a full re-read is roughly 37 CPU-hours, spread over
      the floor's daily runs. A bump is cheap only before the floor reads at the current version.
      Batch reader fixes, and bump once.
    - **`抵消合计` without `后`:** 600395 (盘江股份) FY2014 prints its net total this way, after
      `合计` and `内部抵消`. Read as a group's own row, its `{内部抵消, 抵消}` pair sits at
      partition 2 beside the real split (煤炭, 电力) at partition 1. Across the gate, 26 members
      are named `抵消`/`抵销` alone, and 25 of them are real eliminations (negative, placed). So
      extend `_NET` to `抵[消销]后?` only in the total form (`抵消合计`), and gate it. One newest
      report is affected.
  - **Still open: a composition group with no `分` label.** 义翘神州 (301047) heads a group
    `非常规业务与常规业务`, whose rows ran into 分地区 at partition 1, with the real regions at
    partition 2. Groups are recognised only by known labels. A figure-less heading line is hard to
    tell from a wrapped name, and an arithmetic rule cannot tell a second geography breakdown from
    another group. Measured over geography axes holding two complete splits: 58 filings have a
    split with no place in it, mostly the totals above. The custom-group shape is rarer and
    unmeasured.
- **EDINET's place vocabulary lacks `EMEA` and `アセアン`.** Query A's 18 remaining EDINET filings
  are those.
- **Aena's 2025 ESEF values changed slightly between readers: explained 2026-12-13, the Mondi
  shape again.**
  - Aena prints both total segment revenue (sales to other segments included) and revenue from
    external customers. The two differ only where a segment sells to the others: ADI 3,754 against
    3,559, Aeronáutico 3,297,034 against 3,297,022, Comercial 1,929,692 against 1,929,687
    (thousand euros).
  - Both lines reconcile within tolerance. Since #244 the reader serves the line that reconciles on
    its own figures, the external one; #243 served the total.
  - **Nothing is misread, but one line is lost either way:** `security_segment` holds one value per
    (member, metric, period). That is against the user's rule that every relevant figure is kept,
    and the decision is the user's (2026-12-13).
  - **Decided 2026-12-13, "Separate metric", and shipped the same day.** The second line is stored
    as `revenue_including_intersegment` (muffin-deployment#591) at partition 0. It appears under
    "More from the filing", labelled "Revenue incl. intersegment sales" (muffin-ui#151).
    - **When a line counts as the second line** (muffin-ingest#250): it has the served line's
      members, none smaller and one larger. Alternatively, as with Toyota's 計, it is the two lines
      above it added to the unit. One second line per period; its adjustments are kept with it.
    - **Gate `/tmp/claude-gate/gsr2`, over every held report:**
      - EDINET 25,991: 14,232 gain the metric (128,046 facts) and no served fact changes. In 23,540
        of 27,572 (axis, period) groups the second line totals the served split exactly.
      - ESEF 3,697: 226 gain it (1,959 facts).
    - **The first gate run found two defects, both fixed in #250:**
      - Seven & i's segments by location, read on the business axis after its business segments,
        lost their revenue to the first-table dedupe while their never-placed 計 line passed on its
        own key. The second line now dedupes under `revenue`. The per-member check, "an adjustment
        moving by more than the intersegment sales", went from 138 to 0.
      - Aker Solutions' note numbers (`10.11.12.17`) put its tables in the point convention, so
        every figure under 1,000 was 1,000× too large. Operating income was served as 931 bn NOK
        for 931 m, which predates this work. Several marks of one kind are now a figure only as
        thousands groups of three. Aker's FY2023–FY2025 served figures are corrected.
    - **Aker's FY2022 report, the same family with one mark: fixed the same day.**
      - Its `Notes` column prints `10, 11`. Read as `10,11`, that one strong vote outweighed every
        `14,808`, and each figure was 1,000× small.
      - muffin-ingest#252: a column headed as notes (`_NOTE_COLUMN`) casts no vote and is not
        rewritten.
      - A first version refusing any cell with a space after its mark was wrong. A converted page
        prints `111, 0`, so a member was named `111, 0` and a Swedish geography split was lost.
      - Gate over 3,697 ESEF reports: one report changes, Aker FY2022, corrected. ESEF → 10
        (muffin-deployment#593).
    - **Universal Music Group (724500GJBUL3D9TW9Y18), FY2024 and FY2025: the same family again.**
      Its header splits "Year ended December 31, 2025" over two rows, so a cell reads `31, 2025`,
      which voted the comma decimal. An English date tail (day, comma, space, year) is now a date.
      #252 again; gate: UMG's segment operating income placed at the right scale (Corporate centre
      −336 m).
    - **An existing defect the second line exposes, not caused by it:** some EDINET splits are
      served from a line that is mostly zero, while the real revenue is the second line.
      - S100OCPU serves その他事業 229.7 m against a second line of 39.6 bn.
      - S100XTWY serves 14 m against 8,904 m, which equals its geography split.
      - 70 (axis, period) groups have a second line 1.5× their served split or more.
      - The served line wins because it reconciles to some tagged figure. A served split far below
        the company's revenue is the signature to query.
    - EDINET → 10 and ESEF → 9 (muffin-deployment#592), after #250 rolled at 12:44 UTC.

Query A for SEC (177 filings) lists regional reportable segments (`amt:PropertyAfricaMember`,
`apa:NorthSeaMember`), which are legitimate.

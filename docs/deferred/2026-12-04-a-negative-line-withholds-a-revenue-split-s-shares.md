# A negative line withholds a revenue split's shares

Created 2026-12-04 · Found while building the bank UI (muffin-ui#146) · Status: **built 2026-12-06 (muffin-ui#147, live 08:02 UTC)**

## Why

Many splits add up to the figure their filing states only once a negative line is counted:
- Visa's client incentives (−$18.3 bn);
- Toyota's intersegment eliminations (−¥1.24 T);
- Sony's corporate items;
- Petrobras's eliminations (−$63.5 bn);
- HSBC's Corporate Centre.

Measured on the served splits on 2026-12-04: **409 of 16,416 revenue splits carry a negative line,
and 289 of them reconcile to their filed total only with it.**

The stock page's breakdown tests reconciliation on the positive lines alone. Those 289 therefore fall
back to reported revenue or, where the positive lines exceed revenue (Visa, Toyota, Petrobras), to
no denominator: figures shown, every percentage withheld. The serving view's `revenue_share_pct`
already takes shares of the signed total, so the page and the view disagree.

muffin-ui#146 fixed this for a bank's total income only (SMFG's head-office line, −¥213 bn). A
revenue split must agree with the Sankey above it about whether it can be shown as shares, and the
Sankey cannot draw a negative stream into the revenue trunk.

## What to do

Decide how a revenue split with a reconciling negative line is drawn in both places:
- **(a)** The Sankey draws the positive lines into a node at their gross sum, then an explicit
  negative step (the eliminations) down to revenue. The breakdown then takes shares of the filed
  total, as #146 does for total income. This is the honest picture: it shows segments stated before
  eliminations.
- **(b)** Keep withholding the shares, and say in the caption that a negative line makes the split
  add up.

## Decided (the user, 2026-12-04)

**(a)**: the Sankey draws the positive lines into their gross total, then an explicit negative
step (the eliminations) down to revenue, and the breakdown takes shares of the filed total,
matching `revenue_share_pct`. The rule for passing the signed sum to `shareBasis` widens from
total income to any split whose lines reconcile to the filed total only with the negative line,
so the two sections still agree.

## Built (2026-12-06)

muffin-ui#147, merged 07:52 and live at 08:02 (the deployed bundle carries the new node names).

Measured first, over the 290 served revenue splits that reconcile only with a negative line:
| Net of the negative lines, against the company's revenue | Splits |
|---|---|
| Equals revenue | 197 |
| Above revenue | 28 |
| Below revenue | 35 |
| No revenue to compare | 19 |
| Positive lines alone within revenue | 11 |

- **`streamsInto`** gains a third case for those splits. The positive lines flow into a gross
  node. The gross node splits into the filed negative lines (drawn as deductions) and revenue.
  A net above revenue adds a derived "Other differences" node; a net below revenue adds the
  existing "Not disclosed" node. Every node balances.
- **`shareBasis`** takes the signed sum for every measure, not only total income. The caption
  says the shares are of the total the lines reach once the negative lines are subtracted. It
  quotes the filed total, so it matches the Sankey.
- **A split is drawn in its own year** (the user, 2026-12-06). Rendering Enel showed FY2024
  segments drawn into FY2025 revenue. Over every page, 893 split/flow pairs differ in year:
  777 with the segments older, 116 newer. When the flow holds statements for the split's year,
  it is drawn for that year. Otherwise the newest flow is drawn without the segment column, and
  the breakdown takes revenue only from a matched year.

## Done when

Visa's, Toyota's and Petrobras's pages show their split with shares that match
`revenue_share_pct`, or say why not, and the Sankey agrees with the breakdown.

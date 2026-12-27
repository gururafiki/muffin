# The listing swap waits on two decisions

Created 2026-11-29 (the item dates from 2026-10-04, Phase 3 Stage 2c) · Status: **closed 2026-12-27**
(muffin-deployment#654, muffin-ingest#319)

## How it closed

Neither decision was needed. The edge's currency writer retired, and the view keeps a line the directory no longer
returns as a company's own when it has no other. Measured on production before the swap: no company loses its symbol,
its currency or its regulator's code; 13 more are found at Hong Kong's exchange. The old table is `listing_legacy`,
dropped with [the rest](2026-09-30-the-retired-families-leave-columns-behind.md).

## Why

Stage 2c replaces `market.listing` with a view over `security_listing`, which is derived from the
venue directory. Its gate, `listing_covers_legacy` (lost == 0), cannot pass on its own. Re-measured
2026-10-04 after the directory's first pass: 179 → 36 lost, 295 legacy-only.

## The two decisions

1. **What does a security keep when it has derived lines but no derived primary line?** These are
   the 36, mostly a home line that delisted.
2. **How does the edge's `writeCurrencyFor` keep a listing's currency once `market.listing` is a
   view?** It updates by `(security_id, provider_symbol)`, and a union view rejects that.
   Retirement of the edge (Phase 8) may remove the writer, which would settle this one.

## Decided (the user, 2026-11-29)

**Defer the swap to Phase 8.** `market.listing` stays a table until the edge's currency writer
is retired. Then re-measure the gate on that day's directory, and only the rule for the 36 is left
to decide, with fresh numbers.

## What to do

Re-measure the gate on today's directory (its refreshes since 2026-11-01 changed the counts), then
put both questions to the user with the numbers.

## Done when

`market.listing` is the view, or the swap is dropped by decision.

# Promotion: share classes with a line abroad need a rule

Created 2026-11-29 (the item dates from 2026-10-26, Phase 3 Stage 4) · Status: **open**

## Why

The promotion wave takes a share class only when every line of it is in one country, because the
directory carries no issuer country. The first rule filed Tubacex as British and Bertrandt as
Swiss in a rolled-back wave. This leaves **3,330 classes with a line abroad**, mostly London's
international order book, outside promotion for good.

## What to do

1. Measure the 3,330 by venue mix (home venue plus London IOB, plus Frankfurt, …), and how many have
   a promotion-enabled home venue among their lines.
2. Candidate rule: a class with exactly one line on a promotion-enabled venue, whose other lines
   are on venues known to list foreign shares (London's IOB, Frankfurt, the OTC) and never home
   venues. Verify each by Yahoo, as the current wave does.
3. Roll a wave back on production rows before trusting the rule, as the first rule was.

## Done when

The rule ships with its rolled-back wave read, or the 3,330 are closed by decision.

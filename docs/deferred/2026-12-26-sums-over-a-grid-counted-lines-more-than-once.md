# Sums over a grid counted lines more than once

Created 2026-12-26 · Found by comparing Suzano's Brazilian report with its American one · Status: OPEN

## What was wrong

Where a company tags its sales twice over, by segment and by product or region together, and states no plain
total for each line, the reader adds the cells up itself. It added too much or the wrong ones:

- the filing's own total row was added to the rows it totals: **Coeur Mining and Hecla were served at twice
  their revenue**, mine by mine;
- the same sales tagged again by another split were added again (Gentex's US sales: 1,421 m for 733 m);
- a sum over part of the company happened to equal a line the filing states, and took its place (Teva's
  medicines for its licences, Gold Fields' Salares Norte with another mine's 451 m).

## What was done

muffin-ingest#306: the total rows are read off the grid itself, one grid is used at a time, and where the
filing's own lines are the whole split a sum of ours may replace a line only if it can be its parts.

## What is left

1. **Read again the filings the comparison lists**, after the roll: the migration that marks them unread is
   made from the comparison's own output (production's reader against the new one, every filing on disk).
2. **The older years**: 2024 to 2026 were compared first. The filings before 2024 are read on the node in the
   background, about three times as many, and get a second list.
3. **Korea** shares this reader. Its archives are compared in full before the roll.

## Done when

Coeur Mining's and Hecla's mines add up to their revenue on the page, no filing on either list is behind, and
market-verify's reconcile check reads no higher than before.

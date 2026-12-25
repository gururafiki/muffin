# Nine companies are held twice, and a dozen share-buyback lines are held as companies

Created 2026-12-25 · Found while checking that no ticker names two companies · Status: OPEN, a decision

## Why it is deferred

Merging two records deletes one, and the decision of 2026-09-26 made a company's identity its share class.
These pairs have different share classes, so merging them needs a new decision.

## Context, measured 2026-12-25

**Nine US companies have two records under one ticker:** CLBK, DMRA, HON, MQ, OKE, RBKB, REAX, SVC, XOM. Each
changed its ISIN (a reverse split, a new holding company), and the next fund filing created a second record.

- The stock page takes one of the two arbitrarily. Honeywell's sector list shows it twice, and its income
  statements come from both (296 rows for 260 periods).
- One record of each pair has the SEC number and the long history (Honeywell 355 statements against 36). It
  is the newer record for seven, and the older for OKE and REAX.
- ExxonMobil's curated page was pointed at the record with the history (muffin-deployment#632).

**Share-buyback lines taken for companies by the weekly promotion:** ABBNE, ACLNE, ALCE, AMRZE, GEBNE, LISNE,
LISPE, LOGNE, PPGNE, SLHNE, SRENE, TXGNE and UBSGE, all `.SW`. A Swiss company opens a "second line" to
buy back its shares. Yahoo prices it, so the promotion's check passed.

## What to do

1. Decide with the user: **merge** each pair into the record with the history (move the old ISIN and the
   fund holdings to it, keep every row it lacks, then delete the other), or keep both and show one.
2. A check that reports a new pair, since each reorganisation makes one.
3. Exclude second lines in `market.promotion_candidate` (the names say `2 LINIE`, `BUY BACK`, `-NEW`, `2ND LINE`,
   `-BB LNE`) and retire these thirteen.

## Done when

```sql
select symbol, count(*) from market.symbol_security group by 1 having count(*) > 1;
```
returns nothing, and no second line is held as a company.

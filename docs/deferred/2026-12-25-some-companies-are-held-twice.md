# Thirty-one companies are held twice, and a dozen share-buyback lines are held as companies

Created 2026-12-25 · Found while checking that no ticker names two companies · Status: OPEN, a decision

## Why it is deferred

Merging two records deletes one, which needs the user's yes. For 25 of the pairs the identity question is
already settled: the user decided on 2026-09-26 that a company is its OpenFIGI share class, and both records
name one class. For the other six the classes differ.

## Context, measured 2026-12-25

**25 pairs are one share class.** The symbol ladder learns the class of the newer record, finds the older one
holding it, and withholds it (`one_security_per_share_class` reports them). Two causes:
- **17 changed their ISIN** (a split, a new holding company), and the next fund filing created a second record:
  Honeywell, DuPont, Thomson Reuters, Fresenius, Telecom Italia, Carnival, Service Properties, Marqeta, BRC,
  Seabridge, Taseko, Johnson Matthey, Worldline, Swissquote, Alzchem, Realord, Odontoprev (now Bradsaude).
- **8 were promoted from the exchange directory first**, which carries no ISIN, and a fund filing then created
  the company again: JS Link, Giftee, Aimechatec, KoMiCo, GigaVis, Crasus, Hyundai Movex, Japan Electronic
  Materials. **Every promoted company that later enters a tracked fund will do this.**

**Six more share a ticker and not a class:** CLBK, DMRA, OKE, RBKB, REAX, XOM (a new holding company each).

What it looks like:
- The stock page takes one of the two arbitrarily. Honeywell's sector list shows it twice, and its income
  statements come from both (296 rows for 260 periods).
- One record of each pair has the SEC number and the long history (Honeywell 355 statements against 36).
- ExxonMobil's curated page was pointed at the record with the history (muffin-deployment#632).

**Share-buyback lines taken for companies by the weekly promotion:** ABBNE, ACLNE, ALCE, AMRZE, GEBNE, LISNE,
LISPE, LOGNE, PPGNE, SLHNE, SRENE, TXGNE and UBSGE, all `.SW`. A Swiss company opens a "second line" to
buy back its shares. Yahoo prices it, so the promotion's check passed.

## What to do

1. Decide with the user: **merge** each pair into the record with the history (move the old ISIN and the
   fund holdings to it, keep every row it lacks, then delete the other), or keep both and show one.
2. Do the same by itself for a new pair of one share class, since promotions and reorganisations keep making
   them; and report a pair that shares only a ticker.
3. Exclude second lines in `market.promotion_candidate` (the names say `2 LINIE`, `BUY BACK`, `-NEW`, `2ND LINE`,
   `-BB LNE`) and retire these thirteen.

## Done when

```sql
select symbol, count(*) from market.symbol_security group by 1 having count(*) > 1;
```
returns nothing, and no second line is held as a company.

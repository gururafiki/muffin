# A thousand companies are shown under a symbol we do not price

Created 2026-12-24 · Found while reading Tencent's page for Hong Kong's lane · Status: **CLOSED
2026-12-25** (option 1, the user: show the symbol we price, for all of them)

## Why it is deferred

Which symbol a company is shown under is the user's choice, and the clean fix sits inside work the
user moved to Phase 8 (the `market.listing` swap, Phase 3 stage 2c).

## Context, measured 2026-12-24

- `market.security_symbol` takes the first of: the legacy `market.listing` row marked primary, the
  Yahoo symbol the price lane asks with, the US ticker.
- For **1,081 companies** the primary row names another line than the one priced. The page's title says
  one symbol and its chart, price and ratios come from another.
- **108 of them ($1.66 T) are US over-the-counter lines**: Tencent is `TCTZF` (priced as `0700.HK`),
  Alibaba `BABAF`, Xiaomi `XIACF`, Singapore Telecom `SNGNF` (called SK hynix here at first, wrongly).
  Migration 039 (2026-08-12) chose the primary
  venue to avoid exactly these, from the evidence the retired edge resources held then.
- One counter-example: `FUTU` is shown and `FUTUN.MX` is priced, so "show what we price" would make
  that one worse. Its Yahoo symbol is the thing to fix.
- No number is wrong. Search finds a company under either symbol only if its listing row exists.

## Options

1. **Show the symbol we price, for all of them** (recommended): the view prefers
   `security_provider_symbol`, and Futu's symbol is corrected first. One migration, a matview refresh,
   and a check that no symbol then names two companies.
2. Only the 108 US over-the-counter lines.
3. Leave it until the listing swap in Phase 8.

## Done when

The count below is 0, or the user has chosen to leave it.

```sql
select count(*) from market.symbol_security s
  join market.security_provider_symbol p on p.security_id = s.security_id and p.provider_code = 'yfinance'
 where p.symbol <> s.symbol;
```

## Closed 2026-12-25

muffin-deployment#632 and muffin-ui#156, deployed 11:04-11:18 UTC.

- 1,079 symbols changed. None disappeared, and none newly names two companies.
- `market.symbol_alias` leads each earlier name to its company (0 astray). The stock page follows it, and
  search finds a company by its other symbols.
- Futu was priced on a Mexican line and is now `FUTU`; e& is `EAND.AE`.
- Four curated pages had served another company: Boeing showed BAE Systems, Caterpillar showed Catapult
  Sports, SAP showed Sappi, ExxonMobil its replaced record. They were linked by any matching ticker;
  they are linked by ISIN now.
- Read live as the app: Tencent `0700.HK`, Bajaj Finance `BAJFINANCE.NS`, and all 33 reads in budget.

Found on the way: ten companies priced on a secondary home line nobody trades (Chubb `AEX.SW`, Garmin
`GRMN.SW`), corrected in muffin-deployment#634; and nine companies held twice
([note](2026-12-25-some-companies-are-held-twice.md)).

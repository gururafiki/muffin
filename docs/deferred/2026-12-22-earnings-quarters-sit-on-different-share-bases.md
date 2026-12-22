# The per-quarter earnings list mixes share bases across providers

**Status: deferred** by the user's decision 5 (2026-12-22, "per quarter, as stated"). Spec:
`docs/specs/2026-12-22-us-earnings-after-nasdaq.md`.

## Why

`market.security_earnings_history` chooses each quarter's row from one provider, in the order of
`market.eps_history_precedence` (Yahoo's current `earningsHistory`, then nasdaq, then the edge's
retired Alpha Vantage rows, then Yahoo's frozen history). Each row is self-consistent: its actual and
its estimate come from the same provider, so the surprise and the beat are right.

The bases differ BETWEEN rows of different providers. Measured on 1,212 quarters that both nasdaq and
Yahoo state:

- 682 equal, 111 within 5 cents;
- 75 differ by an exact split ratio, because nasdaq keeps EPS as reported (AAPL ×4, NVDA ×4) while
  Yahoo split-adjusts;
- the frozen Yahoo history's basis is inconsistent from company to company, so its rows cannot be
  adjusted by rule.

So a company's EPS line can step at the point the provider changes, while every surprise percentage
stays correct.

## What to do, if it is taken up

- Adjust nasdaq's rows by the stored split history (`market.security_corporate_action`), which is
  complete for US listings.
- Decide the frozen Yahoo rows by comparing each company's overlap with nasdaq's adjusted quarters:
  equal means adjusted, an exact split ratio means as reported.
- Serve the adjusted figure beside the stated one, never instead of it (rule: keep what was stated).

## Done when

The stock page's EPS figures sit on one basis for every company with a split, or the user decides the
per-provider basis stays.

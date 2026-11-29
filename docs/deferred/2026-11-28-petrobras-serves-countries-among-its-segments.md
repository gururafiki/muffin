# Petrobras serves countries among its segments

Created 2026-11-28 · Found in Phase 6c step 3 (one split on every listing) · Status: **open,
measured**

## Why

Petrobras's served FY2025 split mixes two kinds of member on one axis, so the stock page shows
countries beside business segments. The parse is SEC's and predates Phase 6c. Step 3 made it
visible on the local lines (PETR3/4.SA) as well as the ADR.

## Measured 2026-11-28

`security_segment_current` for PBR, FY2025, `ifrs-full:SegmentsAxis`: 10 members summing to
89.6 bn against `reconciled_to` 89.2 bn and a revenue metric of 89.2 bn:
- segments: `ExplorationAndProductionMember`, `GasAndLowCarbonEnergiesMember`;
- countries and markets: `CountryAmericasMember`, `CountryChinaMember`, `CountryEuropeMember`,
  `CountrySingaporeMember`, `CountryUnitedStatesMember`, `DomesticMarketMember`,
  `OthersCountriesMember`;
- `EliminationsMember`.

The 20-F most likely tags revenue by destination (domestic and export markets) on the segments
axis beside the segments' own revenue. The partition search then found a mixed subset that sums
within 0.5% of revenue.

## What to do

1. Read the FY2025 20-F instance's contexts for revenue on `SegmentsAxis`: which members carry
   which concept, and whether a second axis (a market axis) qualifies the country members.
2. Decide by what the filing states:
   - country members carrying a member class → `segment_member` rows giving them kind geography;
   - a qualifier the parser ignores → teach the parser.

   Then run it through the SEC gate over held raw for every filer using `Country…Member` members
   on the segments axis.
3. Re-queue only the affected filings.

## Done when

Petrobras serves its business segments and its markets on separate axes, each reconciling, and
the gate shows no other filer changed for the worse.

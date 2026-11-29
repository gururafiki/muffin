# Petrobras serves countries among its segments

Created 2026-11-28 · Found in Phase 6c step 3 (one split on every listing) · Status: **open, cause read
2026-11-29**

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

## The cause, read from the instance (2026-11-29)

FY2025 20-F `0001292814-26-002168`, read from `raw_sec_instance`. `ifrs-full:SegmentsAxis` carries
18 revenue facts for 2025, which are **three overlapping splits of the same 89.19 bn**:
- **segments:** `ExplorationAndProduction` 59.54, `GasAndLowCarbonEnergies` 8.70,
  `CorporateAndOtherBusiness` 0.34, `Eliminations` −63.54, and the refining segment;
- **markets:** `DomesticMarket` 62.94 + `ForeignMarket` 26.26;
- **countries:** `CountryAmericas` 3.61, `CountryAsia` 4.32, `CountryChina` 9.68, `CountryEurope`
  3.66, `CountrySingapore` 2.64, `CountryUnitedStates` 1.94, `OthersCountries` 0.42, which sum to
  `ForeignMarket` (26.26);
- `OperatingSegment` 89.19, the total.

The market and product detail also sits on a second axis (`ServiceConcessionArrangementsAxis`),
which the parser rightly leaves alone. The partition search on `SegmentsAxis` found a subset
within 0.5% of the total that mixes all three splits: `DomesticMarket`, six of the seven
countries, E&P, Gas and Eliminations, 89.59 bn. Every member is real, and the mix is wrong.

So the fix is a rule in the SEC parser, not a member row. When one axis holds several splits that
each reconcile, the partition must not mix them:
- either prefer a partition whose members share a kind (segment vs market vs country, read from
  `segment_member` or from the filer's `Country…`/`…Market` naming);
- or reject a partition containing both a member and a sub-total of others (`ForeignMarket` and
  its countries).

Gate it over every held SEC instance before shipping, since the partition search serves ~3,700
filers.

## What to do

1. Write the no-mix rule in the SEC partition step (`facets/segments.py`), with a fixture cut from
   Petrobras's instance where the mixed subset and the segment split both reconcile, so the rules
   disagree.
2. Gate it over every SEC instance raw holds. Count the splits that change, and read each.
3. Re-queue only the filings whose split changes (a targeted one-shot; SEC's parser version stays,
   since most of its history is not in raw).

## Done when

Petrobras serves its business segments and its markets on separate axes, each reconciling, and
the gate shows no other filer changed for the worse.

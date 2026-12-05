# Successors the deregistration search cannot name

**Why.** An SEC filer that re-registered keeps its earlier history under its old CIK. The lane finds
the old CIK through the predecessor's own deregistration (Form 15 or 25, within a month of the
successor's 8-K12B), then verifies it by figures
([what the edge held](2026-12-05-what-the-edge-held-that-the-dagster-lanes-do-not.md), *Earlier
CIKs*). For 25 of the 91 successors since 2010, the search returns no candidate: Anheuser-Busch
InBev, Apollo, Arcturus, Bunge, Calumet, Carter Bankshares, Digimarc, Ferrari, HF Sinclair,
Meridian, Pembina, Primo Brands, Princeton Bancorp, Sprott, Seven Hills, Six Flags, Talos, Tile
Shop, TIM, UBS, USCB, Viper, Virginia National, Weatherford and nCino. A further 13 have candidates
and none verifies. Their earlier history is in the frozen edge `sec` rows or Yahoo only.

Likely reasons, unmeasured: the predecessor kept filing (UBS AG still files), deregistered outside
the window, or is named in the 8-K12B by a defined term the name filter cannot match. Digimarc's
search returned no hits at all.

**Decided (the user, 2026-12-05):** ship the 53 the deregistration search verifies first; this
waits for a second candidate source.

**What to do.**
1. For each of the 25, find the predecessor by hand once, to learn which source would have named it.
2. Measure SEC's company-name search (`efts.sec.gov/LATEST/search-index?keysTyped=`) and a wider
   window as candidate sources over the 25.
3. Feed any new candidates to the same verification by figures; nothing is adopted without it.

**Done when** every one of the 25 either has a verified predecessor or a recorded reason it has none.

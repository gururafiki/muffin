# Phase 3 Stage 7: dashboards, docs and skills

Created 2026-11-29 (the items date from 2026-09-26) · Status: **open**

## Why

Phase 3's universe family went live in stages. Its closing stage was planned and never done:
- Grafana universe panels: lines by type, unfinished and capped directory queries;
- the docs and skills for the directory, symbology and promotion lanes.

## What to do

1. `universe.json`: lines by security type from `venue_listing`, the directory's unfinished
   queries (`venue_sweep_reached_its_last_page`), the capped ones (the 15,000 cap), and absence
   marks. Read samples, never live views.
2. muffin-ingest's README for the discovery, symbology and promotion families.
3. `muffin-dagster-operations`: the directory's monthly refresh and the promotion wave, as
   procedures.

## Done when

The panels render against production and a cold session can operate the three lanes from the
docs.

# Phase 6c closes with docs, skills and memory

Created 2026-11-28 · Planned in [the Phase 6c spec](../specs/2026-11-26-more-segment-sources.md),
step 9, and Phase 6's step 10 · Status: **open**, partly done

## Why

The phase's working knowledge sits in CLAUDE.md, the spec, `todos.md` and scratch scripts in a
session directory a reboot clears. What a later session needs has to live in the submodules' docs
and skills.

## Done so far

- CLAUDE.md: the Japan, China-note and Europe sections, the positioned reader, CodeQL on nested
  repetition, a split on the wrong axis passing a placement gate, and "one place, not most"
  (2026-11-27 and 11-28).
- `gate_reader.sh` in `dagster-pipeline-local-test` (muffin-ingest, 2026-11-26).

## What to do

1. **Skills:**
   - `dagster-pipeline-local-test`: gating a reader whose vocabulary is database rows. ESEF's
     full-gate harness built the vocabulary from `segment_note_rule` plus candidate rows passed in
     (`GATE_EXTRA_MEMBER`). Also how to classify a gate diff by kind (moved, removed, replaced,
     gained), not only gained or lost.
   - `market-health` or `market-diagnose`: the segment signature queries. Identical members on two
     axes from one filing, a geography split with no known place, a business split of places, and a
     split over its target. Measure the patterns in Python, since Postgres reads `\b` as a backspace.
2. **Docs:**
   - `docs/data-coverage.md`: Europe's and Japan's segment coverage, with the yield table;
   - muffin-ingest's README for the `esef` and `edinet` lanes;
   - muffin-deployment's README for the regulator control rows.
3. **Memory:** the lessons that generalise beyond segments. Read the served rows after a re-read,
   and pick a vocabulary-dependent threshold by measuring its losses.
4. **Spec:** an *As built* summary of steps 5-8 with final numbers once Japan is enabled.

## Done when

A session starting cold can run an ESEF or EDINET gate, find a wrong-axis split, and read the
coverage of each regulator from the skills and docs alone.

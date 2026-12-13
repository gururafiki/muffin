# Phase 6c closes with docs, skills and memory

Created 2026-11-28 · Planned in [the Phase 6c spec](../specs/2026-11-26-more-segment-sources.md),
step 9, and Phase 6's step 10 · Status: **done 2026-12-13**, once the PRs it names merge

## Why

The phase's working knowledge sits in CLAUDE.md, the spec, `todos.md` and scratch scripts in a
session directory a reboot clears. What a later session needs has to live in the submodules' docs
and skills.

## Done so far

- CLAUDE.md: the Japan, China-note and Europe sections, the positioned reader, CodeQL on nested
  repetition, a split on the wrong axis passing a placement gate, and "one place, not most"
  (2026-11-27 and 11-28).
- `gate_reader.sh` in `dagster-pipeline-local-test` (muffin-ingest, 2026-11-26).

## Done 2026-12-13

- **Skills:**
  - `dagster-pipeline-local-test`: the vocabulary snapshot and patch for gates, the classifier and
    dating scripts (earlier); then gate load, reusing a base, tracing which line won
    (muffin-ingest#255), and reading gained names by eye (#257).
  - `market-diagnose` § 8: the signature queries.
  - `muffin-deploy`: a roll fails runs launched during it.
  - `market-health`: the segment yield query (muffin-deployment#597).
- **Docs:**
  - `docs/data-coverage.md`: Japan and Europe.
  - muffin-ingest's README: six regulators (#256).
  - muffin-deployment's README: the control tables (#596).
- **Memory:** gate a reader rule per lane; merge before dispatching a deploy.
- **Spec:** a summary since 11-29, and the yield re-measured with the recorded query.

**Left from this note:** nothing. The guard gaps found while writing it have
[their own note](2026-12-13-segment-control-rows-and-checks-are-not-guarded.md).

## What to do (as planned 2026-11-28)

1. **Skills:**
   - `dagster-pipeline-local-test`: gating a reader whose vocabulary is database rows. ESEF's
     full-gate harness built the vocabulary from `segment_note_rule` plus candidate rows passed in
     (`GATE_EXTRA_MEMBER`). Also how to classify a gate diff by kind (moved, removed, replaced,
     gained), not only gained or lost.
   - `market-health` or `market-diagnose`: the segment signature queries. Identical members on two
     axes from one filing, a geography split with no known place, a business split of places, and a
     split over its target. Measure the patterns in Python, since Postgres reads `\b` as a backspace.
   - `muffin-deploy`: **a roll also fails runs launched during it**, not only the in-flight ones
     its warning counts. On 2026-11-29 05:16 three `edinet_segment` backfill runs were launched
     between the pull and `LOADED` and failed with `DagsterUserCodeUnreachableError` before any
     step; the roll's own list named one other run. After a roll, list FAILURE runs created in
     its window, not only the ones it reported, and re-execute them.
   - `dagster-pipeline-local-test`: **a gate's gains need their member names read by eye**, and
     the companies a comment names checked against the cover. The CNINFO header-row reader
     (muffin-ingest#220) took five gates; each found defects the count could not show, and three
     of my comments first named the wrong company.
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

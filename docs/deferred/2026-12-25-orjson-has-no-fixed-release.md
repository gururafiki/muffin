# `orjson` has a critical advisory and no fixed release

Created 2026-12-25 · Found reading muffin-ingest's Dependabot alerts · Status: **waiting for a release**

## Why

GitHub reports four advisories on `orjson` up to 3.13.0 (critical GHSA-x24x-6cph-g679, high
GHSA-8w9h-qcf8-jg86 and GHSA-gxwc-9pfr-x84p, medium GHSA-xx49-6mph-j9xm), and none names a fixed
version. muffin-ingest locks 3.12.0.

## Context

- It comes with `edgartools` 4.35.1, not with our code.
- **Two of the four are in WRITING JSON (`dumps`)**, the critical one included. In the production image only
  `deepdiff` and FastAPI's `ORJSONResponse` call `dumps`, and no lane uses either.
- **Two are in reading (`loads`)**, which `edgartools` uses on the SEC's answers: the wrong object key after
  a hash collision, and a use-after-free on a released `memoryview` (it passes `bytes`). So the exposure
  is an SEC answer crafted to collide.
- `filelock` 4.3.0 (low and medium advisories, brought in by Dagster) is ready and green in muffin-ingest#238
  and #239. Merging them is left to the user.

## What to do

When a release above 3.13.0 exists: `uv lock --upgrade-package orjson` in `libs/muffin-ingest-lib` and in
`projects/muffin-ingest`, run the SEC tests, and roll.

## Done when

Both lock files hold a version no advisory names.

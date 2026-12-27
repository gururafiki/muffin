# The edge function leaves after a quiet week

Created 2026-12-27 · Due from 2027-01-03 · Status: open

## Why it waits

Dagster runs everything that collects or refreshes data since 2026-12-27 13:29 UTC. The edge function, its scheduler's
tables and `openbb-api` still stand, called by nothing. Removing them is one merge
([muffin-deployment#657](https://github.com/gururafiki/muffin-deployment/pull/657), a draft), and a week of silence is
what shows nothing was missed: a caller nobody listed would show as a row or a request.

## What to do

1. Confirm the silence, on the node:
   ```sql
   select count(*), max(started_at) from market.refresh_run where started_at > '2026-12-27 13:26+00';
   ```
   and no request to it but its own health check:
   `docker service logs muffin_openbb-api --since 160h | grep -v openapi.json | grep "HTTP/1.1"`.
2. Rebase the branch, let its checks run, merge, deploy.
3. Afterwards: the services `muffin_supabase-functions` and `muffin_openbb-api` are gone, the app's pages load,
   and Grafana's rules evaluate.
4. Mirror the five rewritten skills into the umbrella, delete the two that went (`market-refresh-routine`,
   `market-repair-negative-cache`), and rewrite the parts of the umbrella's CLAUDE.md that describe the edge function
   (step 8 of [the plan](../specs/2026-12-27-finishing-the-ingestion-move.md)).

## Done when

The deploy that removes them has run and the skills are mirrored.

# Grafana's stored admin password is not the secret

Created 2026-11-29 (the item dates from 2026-09-17) · Status: **done 2026-11-29** (muffin-deployment#569)

## Why

`GF_SECURITY_ADMIN_PASSWORD` is applied only when Grafana's database is first created. The
password Grafana stored then differs from the container's current value (sha256 compared,
2026-09-17), so `GRAFANA_ADMIN_PASSWORD` is not the working credential. API checks fall back to
replaying panel SQL on the node, and a person reaching for the secret is locked out.

## What to do

1. One Ansible task after Grafana is healthy:
   `grafana cli admin reset-admin-password "$(cat <secret file>)"`. Pass the value through a
   root-only file, never in argv, and keep it loggable apart from the staging task (`no_log` only
   where the secret is staged).
2. Deploy, then prove it with `GET /api/user` through Access using the secret.

## Done when

The secret authenticates against Grafana's API after a deploy.

## Done (2026-11-29)

muffin-deployment#569 deployed at 02:45 UTC. Afterwards `/api/user` answered **200** with basic
auth built from `GF_SECURITY_ADMIN_PASSWORD`, tested inside the Grafana container so the value
never left it. The secret is now the working credential.

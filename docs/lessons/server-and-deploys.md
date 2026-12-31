# The server, deploys and images

Read this before working on: a deploy or roll, Ansible, Terraform, Docker, a disk, a certificate, a token, the backup.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Market reference data (SEC N-PORT → `market` schema)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#market-reference-data-sec-n-port--market-schema).)

- **A DATA REPAIR inside this migration set runs on every deploy — use `market.one_shot`.** Schema
  statements are idempotent by construction; a repair is not. Clearing `prices_missing_at` on every
  deploy would permanently defeat the negative cache — reintroducing the exact failure the flag
  prevents, as the fix for it.
- **The 60s/150MB worker limits are OURS**, hardcoded in `functions/main/index.ts` — not a platform
  ceiling. Now 90s/256MB. The real ceiling is Cloudflare, which cuts a proxied request at ~100s, so
  going higher only moves where the failure happens. A per-call timeout must be bounded by the
  REMAINING budget, not a fixed value: a deadline that only gates whether to START a call lets one
  begin at 34.9s of a 35s budget and run 20s past it.
- **CI never touched the edge functions until 2026-08-12** — every job was Postgres, Terraform or
  Ansible, so a Deno file could not even be typechecked. `quality.yml` now runs `deno check` plus a
  network-free `logic-check.ts` on every PR; `check.ts` still covers the same ground against a live
  openbb-api but needs one, so it only ran when someone remembered. The pure check caught a real gap
  the same hour it was written.
- **KILLING THE CLIENT DOES NOT KILL THE QUERY — I STALLED A PRODUCTION DEPLOY FOR 22 MINUTES THIS
  WAY.** An exploratory analysis over `untracked_listing` hit the 2-minute tool timeout, which
  killed `ssh`/`psql` and looked like the query had been abandoned. The SERVER kept executing it.
  It held locks for **1,375 seconds**, and the deploy that started 20 minutes later sat behind it:
  `insert into market.identifier_kind` blocked 567s, `create view market.security_current` 308s.
  The run showed only "Terraform apply, in progress" — nothing in CI says "blocked on a lock", so
  it read as a slow deploy. **Diagnose a slow deploy with `pg_blocking_pids`, not by waiting**, and
  set `statement_timeout` on any exploratory query against the node — a client timeout is not a
  server timeout.
  Two smaller traps in the cleanup: `pg_terminate_backend` filtered by `query like '%...%'` matches
  **its own text**, so without `pid <> pg_backend_pid()` the killer terminates itself and the target
  survives (measured — the first attempt died with `terminating connection due to administrator
  command` and the blocker lived). And one logical query occupied **two** backends, so the fix is to
  terminate the matched SET rather than a single pid.
  **`pgrep -f` HAS THE SAME SELF-MATCH, and it reports the OPPOSITE of the truth.** Run over ssh,
  `pgrep -f /tmp/drive.sh` matches the shell executing that very command, so a stopped process reads
  as running — measured 2026-09-11, where it said a paused load driver was still going and the
  honest check (`pgrep -f drive.sh` from a script whose own command line does not contain the path)
  returned nothing. A self-matching killer fails loudly; a self-matching CHECK just lies. And
  `setsid nohup` detaches into its own process group, so killing the pid leaves the `sleep` — kill
  the group.
- **`no_log: true` ON THE WHOLE TASK HIDES THE ERROR THAT DIAGNOSES IT.** The failing deploy above
  reported exactly `{"censored": "the output has been hidden due to the fact that 'no_log: true'
  was specified"}` and nothing else, so the cause had to be reproduced by hand on the node. Put
  `no_log` on a task whose ONLY job is to stage the secret (a root-only file), and leave the task
  that uses it — which now contains no secret — loggable.
- **ANSIBLE'S `shell:` RUNS UNDER DASH, AND VERIFYING BY HAND OVER ssh LANDS IN BASH.**
  `set -euo pipefail` dies with `/bin/sh: 1: set: Illegal option -o pipefail` before the task's
  first real command, so the SQL I had carefully verified on the node never executed and the deploy
  failed a third time. **The shell was never the thing under test** — an interactive ssh gives you
  bash, and only Ansible uses `/bin/sh`. The playbook already knew: both other `pipefail` tasks
  declare `args: executable: /bin/bash` and the new one did not, which is "a rule written at one
  call site is not a rule" again. Now guarded in `quality.yml` on any bash-only syntax (`pipefail`,
  `<(`, `[[ `, `declare -A`, `${!`), with task blocks bounded by the `- name:` markers because the
  neighbouring Jinja guard's first version ran past the boundary and blamed the wrong task.
- **A DEAD APT MIRROR LOOKS LIKE A FLAKY NETWORK AND IS PERMANENT.** Two deploys failed with
  `Failed to update apt cache after 5 retries: ` — no cause in the message, and "after 5 retries"
  reads as transient, so the second deploy was run purely on that assumption. Oracle's cloud-init
  pins a REGIONAL Ubuntu mirror and Canonical retired those names: `uk-london-1-ad-3.clouds.ports.
  ubuntu.com` and the bare `uk-london-1.clouds.ports.ubuntu.com` both NXDOMAIN while
  `ports.ubuntu.com` resolves. **DNS itself was fine** (`download.docker.com` resolved from the same
  box), so no connectivity test could find it — only reading what apt said on the node. Repaired in
  `muffin_stack.yml`'s `pre_tasks`, keyed on "does the configured mirror resolve" rather than on the
  one hostname we know about, so a node replacement and the next retirement are both covered.

## Observability (added 2026-08-27)


Grafana at `muffin-grafana.<domain>` and Portainer at `muffin-portainer.<domain>`, both behind
Cloudflare Access; Prometheus, cAdvisor, node-exporter and postgres-exporter are internal. Full
runbook: **[muffin-deployment/README.md § Observability](../../muffin-deployment/README.md#observability-grafana-prometheus-portainer)**.

- **DOCKER'S `data-root` DOES NOT CONTROL WHERE IMAGES LIVE ON THIS NODE.** It reports
  `DockerRootDir=/mnt/data/docker` *and* `driver-type: io.containerd.snapshotter.v1` — with the
  containerd image store, images live under **containerd's** root, which has no override and
  defaults to `/var/lib/containerd`. Measured 2026-08-27: **`/` at 70%** (20 G containerd + 7.6 G
  stale `/var/lib/docker`) while **`/mnt/data` sits at 9% of 98 G**. So `/` grows with every image
  pull and the docker-root migration only ever moved half the data. See `todos.md` § Observability.
- **A BIND-MOUNTED CONFIG CHANGE RESTARTS NOTHING, AND THIS IS NOT NEW.** `docker stack deploy`
  only updates a service whose **spec** changed, and a file on disk is not part of the spec. So an
  edited `traefik.yml` or `proxy/nginx.conf` is staged by Ansible and then IGNORED, with no error
  anywhere and a deploy that reports success. Measured 2026-08-27: a deploy staged a new
  `nginx.conf` carrying a `/metrics` location and a `traefik.yml` carrying a metrics entrypoint,
  and Prometheus reported `http-cache down: 404` and `traefik down: connection refused` while both
  files on disk were correct. **Every edit to either file has been silently ineffective all along**
  unless that deploy happened to change the service definition for an unrelated reason — the exact
  shape of the PGRST205 incident, where migrations only ever became visible because their deploy
  also restarted `supabase-rest` by accident. `muffin_stack.yml` now registers each staging task
  and force-updates the affected services AFTER the stack deploy, conditional on the file having
  changed. Grafana is in that set: it reads its provisioning directory at STARTUP only.
- **A CONDITIONAL RESTART CANNOT HEAL DRIFT IT DID NOT CAUSE — put the config's HASH in the SPEC.**
  The first fix for the bind-mount problem above restarted whichever services' staging task
  reported `changed`. Correct, and insufficient: on the very next deploy the files were ALREADY
  right on disk, `changed` was correctly false, nothing restarted, and the stale processes kept
  serving. A conditional restart can only act on drift it creates, which is the opposite of the
  situation a missed restart leaves behind. A `muffin.config-hash` label under `deploy.labels`
  makes the config part of the spec, so `docker stack deploy` restarts exactly the services whose
  config moved — self-healing, and it repaired the existing stale state simply by not being there
  yet. Carried by traefik, http-cache (BOTH nginx.conf and openresty.conf), prometheus and grafana.
- **`docker stack deploy` NEVER REMOVES ANYTHING WITHOUT `--prune`.** A service deleted from the
  compose file keeps running for ever: cAdvisor was removed in a merged PR and was still up three
  hours later, holding 256M and scraped by nobody. `--prune` is safe here because the stack is
  fully declared in one file Ansible renders immediately before the deploy — a render failure fails
  the play first. The trade-off: a service created BY HAND in the `muffin` namespace will be
  removed by the next deploy, which is why one-off containers on this node use `docker run`, not
  `docker service create`.
- **ANSIBLE RENDERS INLINE `copy: content:` THROUGH JINJA**, so a script containing `{{ }}` dies
  with `template error while templating string: expected name or number` — and the per-service
  collector is full of them (`{{json .}}` for docker's format string, `{{service="..."}}` for the
  Prometheus label). `copy:` with a `src:` copies verbatim, and makes the script lintable and
  runnable on the node BEFORE shipping, which is how the replacement was verified without another
  deploy cycle. `quality.yml` now parses every inline block with Jinja — the test is VALIDITY, not
  "contains braces", because plenty of inline content is meant to be templated
  (`AWS_ACCESS_KEY_ID={{ _s3_key }}`) and a guard that flags those gets disabled.
- **cADVISOR CANNOT IDENTIFY A CONTAINER UNDER DOCKER'S CONTAINERD IMAGE STORE, AND IT LOOKS
  HEALTHY WHILE FAILING.** `driver-type: io.containerd.snapshotter.v1` means the classic
  graph-driver layout does not exist — `/mnt/data/docker/image/` holds only `identity-cache.db` —
  so it fails to identify EVERY container and serves only systemd slices, with a green Prometheus
  target throughout. Measured across both factories: **zero** series carrying a `name=` label.
  Fixing the rootfs bind (`ro,rslave`, needed because `/mnt/data` is `/dev/sdb` and a plain bind
  does not propagate submounts) made the path reachable and the path is empty; pointing it at
  containerd (`--containerd-namespace=moby`, since it defaults to `k8s.io`) raised 1 series to 49,
  all cgroup slices. Replaced by `docker stats` into node-exporter's textfile collector — Docker
  knows the service name AND the limit, so nothing is inferred from a cgroup path. Verify a
  monitoring agent by looking for the LABEL you intend to group by, not by its target being up.
- **`deploy.labels` IS THE SERVICE OBJECT; ONLY THE TASK TEMPLATE RESTARTS ANYTHING.** The
  config-hash fix above shipped under `deploy:` and restarted nothing. Measured:
  `.Spec.Labels` carried `muffin.config-hash` and `.Spec.TaskTemplate.ContainerSpec.Labels` did
  not — Swarm creates a new task only when the TASK TEMPLATE changes, and a service label is not
  in it. So the label updated, the deploy reported success, and traefik and http-cache kept
  running fourteen-hour-old config: **the exact failure the label exists to prevent, reproduced by
  the fix for it.** Portainer restarted on the same deploy because its `command` and `secrets`
  changed, which is what proves the mechanism rather than the deploy. Top-level `labels:` are
  CONTAINER labels and do live in the task template. **Traefik's routing labels must stay under
  `deploy:`** because its swarm provider reads service labels — the two keys look interchangeable
  and are correct for opposite jobs.
- **cADVISOR SEES NOTHING THROUGH A NON-RECURSIVE ROOTFS BIND.** `/:/rootfs:ro` does not propagate
  submounts, and Docker's data-root here is `/mnt/data/docker` on a SEPARATE filesystem
  (`/dev/sdb`), so `/rootfs/mnt/data` was an empty directory. cAdvisor asked Docker where its root
  was, looked there, and failed to identify EVERY container — then served
  `container_memory_working_set_bytes{id="/"}` (the root cgroup alone) with a green Prometheus
  target throughout. `ro,rslave`. Separately, **`--store_container_labels=false` drops every
  `container_label_*`**, taking the swarm service name with it — the label every panel and the
  memory alert group by — so it needs
  `--whitelisted_container_labels=com.docker.swarm.service.name` beside it.
- **EGRESS IS OBSERVABLE WITHOUT TLS INTERCEPTION: THE HOSTNAME IS IN THE ClientHello, IN
  PLAINTEXT.** `http-cache` sits in FRONT of openbb-api, so openbb's own calls to yfinance never
  traverse it — and neither do firecrawl, the agent's LLM traffic or opensandbox. conntrack cannot
  name them (L3/L4: the hostname is resolved and gone), and a DNS-response map needs a logging
  resolver plus Docker DNS reconfiguration and still guesses on shared CDN addresses. **SNI needs
  none of that.** `muffin-egress.py` filters ClientHellos in the KERNEL — 25 BPF instructions,
  measured — and parses `server_name`. Live within a minute of deploying:
  `muffin_langgraph-api -> api.smith.langchain.com`, `muffin_openbb-api -> publicreporting.cftc.gov`.
  **10 MB RSS, 0% CPU** against a 40-60 MB prediction.
- **A FORWARD PROXY CANNOT DO THIS, AND WOULD REPORT A CONFIDENT ZERO.** openbb-api carries
  `requests`, `httpx` AND `aiohttp` (measured), and aiohttp ignores `*_PROXY` unless
  `trust_env=True` is passed explicitly, while modern yfinance fetches through `curl_cffi`. The
  obvious design would have silently missed the single most important provider.
- **FOUR DEFECTS IN THAT COLLECTOR THAT ONLY APPEARED BY RUNNING IT.** (1) `for line in
  proc.stdout` READS AHEAD and will not yield until its buffer fills, so a low-rate stream produced
  an EMPTY metrics file after nineteen seconds of real traffic. Use `iter(readline, '')`. (2)
  tcpdump's stderr on `/dev/null` means an unparseable filter leaves a collector running happily
  for ever writing nothing. (3) **`-i any` CAPTURES THE SAME PACKET THREE TIMES** — on the veth, on
  `docker_gwbridge` and on the NIC — with the source rewritten by NAT along the way
  (`172.18.0.32` becoming `10.0.1.111`), which would treble every count AND file one connection
  under two different containers; dedupe on the SOURCE PORT, which survives NAT. (4) An INBOUND
  ClientHello is identical in shape to ours, so every visitor arriving through Cloudflare counted
  as egress — `muffin-grafana.rafiki.guru` appeared as an external host *we* call, under a metric
  named `egress`. Filter to RFC1918 sources.
- **THE GWBRIDGE ADDRESS IS THE ONE THAT MATTERS, AND `docker inspect` DOES NOT EXPOSE IT.** A
  container reaches the internet through `docker_gwbridge`, so its ClientHello carries a
  `172.18.x` source while `.NetworkSettings.Networks` lists only the overlay `10.0.x` address —
  mapping the overlay alone leaves every external connection labelled with a bare IP.
  `docker network inspect docker_gwbridge` names endpoints `gateway_<sandboxid>`, joined back on
  the container's SandboxID prefix: **31 of 32 resolve**.
- **IT COUNTS CONNECTIONS, NOT REQUESTS, AND IS NAMED ACCORDINGLY.** HTTP keep-alive reuses one
  connection for many requests — demonstrated while testing, when a driven openbb call produced NO
  new ClientHello because the connection already existed. The panel that shipped one PR earlier
  claimed openbb requests "actually left the node", which was true for the seven direct providers
  and an OVERCLAIM for openbb (its misses go to openbb-api *inside* the swarm). Same failure the
  `rows_estimate.*` naming exists to prevent, one file over.
- **A CLOUDFLARE ACCESS SERVICE TOKEN AUTHENTICATES AN API CALL, NEVER A BROWSER NAVIGATION.**
  `CF-Access-Client-Id`/`-Secret` headers work for curl and are how every Grafana/Portainer probe in
  this file was taken; a browser cannot attach them to a top-level navigation, so Playwright lands
  on the Access sign-in page. Transplanting the resulting `CF_Authorization` cookie into the browser
  is credential injection and is blocked. To drive the UI, sign in once in the persistent Playwright
  profile — do not try to route around Access.
- **PORTAINER CE LOCKS ITSELF FIVE MINUTES AFTER FIRST START** if no admin account has been
  created — "the Portainer instance timed out for security purposes" — and only a restart reopens
  the window. Measured 2026-08-27: up at 11:52, locked at 11:57. `--admin-password-file` reading a
  Docker secret makes it deterministic; note it only INITIALISES and never resets an existing
  admin, so an instance claimed by hand keeps its own password.
- **A BIND MOUNT INSIDE A READ-ONLY BIND MOUNT CANNOT BE CREATED.** node-exporter took `/:/host:ro`
  plus `/var/lib/node-exporter:/host/textfile:ro` and restart-looped at 0/1 with
  `make mountpoint "/host/textfile": read-only file system` — runc cannot mkdir the mountpoint
  inside the read-only parent. The second mount was never needed: anything under `/` is already
  visible at `/host/...`.
- **MEASURED HEADROOM, 2026-08-27:** 23,974 MB total, **7,913 used, 16,061 available** — against
  ~21.9 GB of *declared* limits across 32 services, because real usage runs far under the ceilings.
  `supabase-kong` at **81% of its 512 MB** is the closest thing to an OOM today, which is what the
  container-memory alert watches. Re-measure before adding services; this node's documented failure
  mode is an OOM kill (openbb-api died at its 1 GB limit to a single exploratory request).

## Phase 0 of the ingestion rework, and the third worker limit (2026-09-09)


Six Grafana alerts had been firing for up to twelve days and `market-verify` was red five nights of
eight. Triaged one at a time: **three were false, one was a threshold meeting its first legitimate
exception, and two were real.** The design this precedes is
[docs/superpowers/specs/2026-09-09-ingestion-rework-design.md](../superpowers/specs/2026-09-09-ingestion-rework-design.md).

- **THE WORKER HAS THREE LIMITS AND ONLY TWO WERE EVER SET.** `memoryLimitMb` and
  `workerTimeoutMs` are tuned in `functions/main/index.ts` and documented as "ours, not the
  platform's". **`cpuTimeSoftLimitMs` and `cpuTimeHardLimitMs` are equally ours and were never
  passed**, so every worker has run on the runtime's default — and a CPU budget is not a wall
  clock. `security-cn-segments` died on every invocation from 2026-09-07, and it took THREE wrong
  fixes to find out why, each inferring a cause rather than reading what the worker said: a page of
  six documents (true, not it), one 9.15 MB document costing 129 MB of RSS (measured, not it), then
  a 384 MB isolate and a 12 MB gate (still died, in **2.87 s** against a 70-second handler
  deadline). The log had said it throughout — `CPU time soft limit reached` / `CPU time hard limit
  reached` — which is also why `OOMKilled` was false and the kernel logged nothing. Set to 20 s
  soft / 60 s hard, under the 90 s wall clock so the wall clock stays the bound every handler's own
  deadline reasons about. **Verify an option name against the runtime binary's own symbols**: an
  unrecognised key is silently ignored. Measured scope, stated honestly: in the retained log window
  the only CPU-limit kills were the CN invocations driven by hand, so whether other CPU-heavy
  resources hit it is plausible and UNPROVEN — `security-segments`' 128 MB AEP filing was
  attributed to memory on exactly the evidence that misled me here.
- **A SUB-TWO-SECOND SUPERVISOR KILL IS NOT AUTOMATICALLY MEMORY.** This file already said it was,
  from the AEP incident, and that reading cost three fixes above. The three causes are
  distinguishable in the log and nowhere else: `memory limit`, `wall clock duration reached`, and
  `CPU time hard limit reached`. Read which one before sizing anything.
- **A GUARD THAT NEEDS `sudo` AND DOES NOT HAVE IT REFUSES FOR EVER, AND READS AS THE THING IT
  GUARDS AGAINST.** `maintenance.yml`'s `reclaim-old-docker-root` tested
  `[ -f /mnt/data/docker/.migrated ]` without `sudo` against a `drwx--x--- root:root` directory, so
  it was false whether the marker existed or not and the step always printed "not migrated —
  refusing". Every other check in the same block already said `sudo`. Cost: **7.6 GB on a root
  filesystem at 93%** for the two weeks since the migration. Its comment also promised "renames
  first" while the code went straight to `rm -rf`.
- **POSTGRES WAS ON THE IMAGE'S DEFAULTS AGAINST AN 11 GB DATABASE**, and nothing reported it
  because nothing asserts a setting. `shared_buffers` 128 MB (heap cache hit **27%** on
  `security_metric`, 51% on `security_statement`; 3.4 TB read from disk since 2026-07-20),
  `effective_cache_size` also 128 MB so the planner believed there was no cache at all, `work_mem`
  4 MB having spilled **77,526 temp files totalling 491 GB**, `random_page_cost` 4 on block storage.
  The container limit was never the constraint — 246 MB used of 1.5 GB.

## Verifying Phase 0, and what the deploy actually spends its time on (2026-09-10)


- **THE DEPLOY IS 27 OF 29 MINUTES OF ANSIBLE AND HAS NEVER HAD PER-TASK VISIBILITY.** Measured on
  run 34414969842: `ansible_playbook.muffin` took **27m02s** and Terraform itself about two
  minutes. The `ansible/ansible` provider **CAPTURES** the playbook's stdout into the
  `ansible_playbook_stdout` attribute rather than streaming it, so the deploy log holds nothing but
  `Still creating...` every ten seconds — every claim about what makes a deploy slow, this file's
  and the rework plan's alike, has been an inference over a black box. `ansible.posix.profile_tasks`
  plus a step that lifts the timing table out of state into the job summary is now in `deploy.yml`.
  **Print the TABLE, never the stdout**: `no_log` covers the tasks that stage secrets, but nothing
  promises a future task will not echo one into a public summary.
- **AND THE ANSWER WAS NOT THE MIGRATIONS. IT WAS COPYING THEM.** The instrument paid for itself on
  its first run. Of a 26m20s play: **staging** the migrations **559.00s**, **applying** them
  **527.48s**, staging the edge functions 90.19s, staging observability 56.86s, pre-pulling images
  51.94s, `docker stack deploy` 25.80s. The single largest task in the deploy was an `scp`.
  559s over 206 files is **2.71s each**, which is exactly what `copy:` of a DIRECTORY costs — it
  stats and checksums every file over its own SSH round trip. The rework plan attributes the
  deploy's length to re-applying 203 migrations; applying is real at 527s and is a THIRD of the
  play, not the story. (`quality.yml` applies the whole set four times plus 85 tests in 43 seconds,
  so on an empty database the DDL is nearly free; the 527s is production's data.) **rsync does the
  same transfer in 2.57 seconds, cold**, so the four directory-staging tasks are
  `ansible.posix.synchronize` now — ~11 minutes off every deploy, before anything is decided about
  the migration mechanism, which can finally be judged against the number that is actually its own.
- **THREE THINGS ABOUT `synchronize` THAT ONLY DRIVING IT SETTLED.** `use_ssh_args` looks required,
  since the module builds its own ssh command instead of reusing the connection's — it is not: the
  module adds `-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null` ITSELF because
  `verify_host` defaults to false, and enabling it only appends ControlMaster and one more string
  to malform. `become` is handled by the ACTION PLUGIN, which sets `--rsync-path='sudo -u root
  rsync'`, which is what lets it write these root-owned directories. And **rsync creates only the
  LAST path component** (`--mkpath` is rsync 3.2.3+), where a `copy:` of a directory behaves like
  `mkdir -p` — so the switch silently removed the thing that had been creating
  `/home/ubuntu/supabase`, and only the staging guard caught it. A probe playbook against the real
  node found all three; reading the docs would have found none.
- **`ansible/ansible.cfg` IS NEVER READ, WHICH IS WHY EVERY ANSIBLE SETTING IS AN ENV VAR.** Ansible
  discovers a config file from `$ANSIBLE_CONFIG` or the **current directory**, and the provider runs
  `ansible-playbook` from `terraform/` — so the file one directory over is not found, locally or in
  CI. The `host_key_checking = False` sitting in it does nothing; `ansible.tf` passes
  `ansible_ssh_common_args` explicitly for exactly that reason. A comment in `deploy.yml` claimed
  "ansible.cfg sets stdout_callback=yaml", which was wrong twice over — it sets no such thing, and
  would not be read if it did.
- **THE OOM LOOP IS GONE, AND HALF OF WHY IS STILL UNPROVEN.** Zero killed workers in **1,549 runs**
  over 24 hours (a killed worker leaves a `refresh_run` row with a null `finished_at`), and the last
  kernel `oom-kill` of `edge-runtime` was 17:12 on 09-09, before the 512M→1G bump reached the node.
  But the ~1 MB/min RSS creep is why the container died every 3-5 hours, and doubling the ceiling
  doubles the time to reach it — the nightly forced restart is the actual mitigation and has not yet
  fired once. **"It has not died in seven hours" is not "the leak is fixed."**

## The repeatable bundle, and four things dropping an object loses (2026-09-10)

(The day's main subject is in [database.md](database.md#the-repeatable-bundle-and-four-things-dropping-an-object-loses-2026-09-10).)

- **THE APPLY IS ~110s OF SQL AND ~417s OF ANSIBLE.** Measured on the node: a bare
  `docker exec psql -c "select 1"` is 51 ms, a real migration averages ~0.5 s, and the whole
  204-file set applied from ONE local loop takes **110 seconds** against the deploy task's 527.
  So most of that task, like the staging task before it, is the per-item SSH round trip.

## The image roll, and a report that certified old code (2026-09-11)

(The day's main subject is in [github.md](github.md#the-image-roll-and-a-report-that-certified-old-code-2026-09-11).)

- **EIGHT IMAGE ROLLS IN ONE AFTERNOON FILLED `/`, AND THE ROLL THEN REPORTED SUCCESS ON OLD CODE
  THREE TIMES.** `data-root` is `/mnt/data/docker` and **does not control where images live** —
  this node uses containerd's image store, whose root has no override and defaults to
  `/var/lib/containerd` on the 45 GB boot volume. Measured: **`/` at 100%, 368K free**, containerd
  at **38 GB**, while `/mnt/data` sat at 29% of 98 GB. A dangling-only prune returned **10.13 GB**.
  **The disk is not the defect.** The pull died with `no space left on device`;
  `docker service update --force --image :latest` then resolved the tag to the digest the node
  ALREADY HAD, recreated the tasks, and succeeded. `muffin-roll-ingest.sh` printed
  `muffin_muffin-ingest unchanged sha256:99b71a…` — byte-identical to what a roll that was already
  current prints. It was caught only because an asset that should have existed could not be
  imported. A report that cannot tell *already current* from *could not pull* certifies everything,
  which is this file's most repeated shape. The pull is now explicit and its failure fatal, and
  `maintenance.yml prune-images` makes the reclaim repeatable with a **5 GB floor that fails the
  job** — below that the next pull is the one that fails silently. Dangling only, never
  `system prune -a`: this stack holds images that are pulled and not currently running.

## Four days of failed runs that no gauge reported (2026-09-16)

(The day's main subject is in [dagster.md](dagster.md#four-days-of-failed-runs-that-no-gauge-reported-2026-09-16).)

- **Grafana's API rejects the admin password in its container environment (401).**
  `GF_SECURITY_ADMIN_PASSWORD` is applied only when Grafana's database is first created. Measured
  2026-09-17: the container's value and the password Grafana stored at first start have different
  sha256, and the stored one, from the user's setup record, authenticates (`/api/user` 200 through
  Access). So `GRAFANA_ADMIN_PASSWORD` is not the working credential until Ansible resets the stored
  one. To read a panel without it, replay its SQL on the node as `metrics_ro` (`psql -U supabase_admin`,
  then `set role metrics_ro` — `postgres` is not a superuser here and cannot `set role`).
- **The Access service token opens every Access host for API calls**, not only `muffin-api`: 200 from
  `muffin-dagster/server_info`, `muffin-grafana/api/health` and `muffin-portainer/api/system/status`
  on 2026-09-17. It is a Terraform output and is not among `muffin-deployment`'s GitHub secrets, so
  ask the user for it.

## The universe loaded, and a key that had been in the environment all along (2026-09-21)

(The day's main subject is in [providers-and-cache.md](providers-and-cache.md#the-universe-loaded-and-a-key-that-had-been-in-the-environment-all-along-2026-09-21).)

- **A CLOUDFLARE ACCOUNT-OWNED TOKEN IS VALID AND ANSWERS 401 AT `/user/tokens/verify`.** The
  deploy failed at Terraform REFRESH with `401 / code 1000` on every Cloudflare resource, and
  nothing had deployed since 2026-09-17. A replacement token verified 401 too — at the USER
  endpoint. It is an **account-owned** token (`cfat_` prefix): `/accounts/{id}/tokens/verify`
  returns 200, `zones`, `accounts` and every Access resource return 200, and `/user` returns
  **403 `9109: Valid user-level authentication not found`** by design. **Verify a token against the
  scope it is issued for**, and note the roll path is independent — `maintenance.yml roll-ingest`
  goes over SSH and `docker service update`, so the ingest image rolled fine throughout a deploy
  outage. A green roll says nothing about whether a deploy would work.

## Retiring for real, and a boot volume that grows in place (2026-09-25)


- **ANSIBLE SPLITS A FREE-FORM `shell:` BODY WITH ITS OWN ARGUMENT SPLITTER, WHICH KNOWS NOTHING
  ABOUT BASH COMMENTS.** An apostrophe in `# OCI's …` inside the script is an unbalanced quote to it,
  and `--syntax-check` fails with `failed at splitting arguments, either an unbalanced jinja2 block
  or quotes`. The repo's offline guards (bash-only syntax, inline Jinja) both passed. Run
  `ansible-playbook --syntax-check ansible/muffin_stack.yml` locally before pushing an Ansible change.
- **A `set_fact` OUTLIVES ITS PLAY, SO TEST CASES SHARING ONE PLAYBOOK CONTAMINATE EACH OTHER.** A
  fact set for a host persists into every later play against that host, at a precedence above
  `include_vars` and play `vars`. Testing #431's "keep the pinned image" task, the second case
  failed because it inherited the first case's pin, which read as a bug in the task. It can as easily
  make a case pass. Run each case as its own `ansible-playbook`.
- **EVERY DEPLOY ENDS WITH A FULL `pg_dump`, AND ANON READS TIME OUT WHILE IT RUNS.**
  - `Seed one backup now (async)` in `muffin_stack.yml` has no condition.
  - Measured after the 22:40 deploy: 7 of 20 guarded reads returned `57014` for ~4.5 minutes, and
    all passed once the dump ended.
  - So "a one-off timeout right after a deploy is contention" has a named cause. **Measure latency
    only after `pgrep -fc '[m]uffin-db-backup.sh'` reads 0.** The bracket stops pgrep matching its
    own ssh command line.
  - docs/deferred/2026-09-25-every-deploy-runs-a-full-backup.md

- **THE BOOT VOLUME GROWS IN PLACE, AND THE PARTITION DOES NOT FOLLOW.**
  - With `ignore_changes = [source_details[0].source_id]`, provider 8.26.0 sends `UpdateBootVolume`
    for a `boot_volume_size_in_gbs` change. Only a `source_id` change goes through `UpdateInstance`'s
    source details, which swaps the image.
  - Measured: the plan read `"47" -> "95"` with 0 to destroy, and OCI took **25 s** with no reboot.
  - The kernel needs a rescan, then `growpart` and `resize2fs`, all online. That is now the first
    pre_task in `muffin_stack.yml`.
  - Run a Terraform change to the instance as `deploy.yml --ref <branch> -f mode=plan` BEFORE merging,
    and read the instance's own line, not just the replacement list.
  - 95 GB boot + 100 GB data = 195 of the 200 GB Always Free allowance, so this was the last grow.
    Next time it is containerd's root off `/`.

## The remainder of Phase 3, first night: a lane that had never run (2026-09-26)

(The day's main subject is in [dagster.md](dagster.md#the-remainder-of-phase-3-first-night-a-lane-that-had-never-run-2026-09-26).)

- **A DEPLOY ROLLS THE INGEST IMAGE.** The stack reads `muffin-ingest:latest`; the deploy pre-pulls it
  and `docker stack deploy` resolves the new digest. So muffin-ingest#82, merged while #394 was
  deploying, went live at 21:40 through the deploy — without `roll-ingest`'s handling of in-flight
  runs, and before the planned tiny-subset check. Until
  [the deferred note](../deferred/2026-09-26-a-deploy-rolls-the-ingest-image.md) is resolved:
  **merge an ingest PR only when about to roll it.**
  **Decided 2026-10-11 (Phase 4 decision 19), built in muffin-deployment#431:** the roll pins each
  service to `muffin-ingest:latest@sha256:<what it pulled>`, the string `docker stack deploy` writes,
  and the deploy renders whatever pinned image the running spec holds. The running spec is the
  record, so there is no variable to keep in step. The roll half went live 2026-10-11 09:56 UTC; the
  rule above holds until two deploys are seen to leave the Dagster tasks alone.
  **Done 2026-11-01, and the rule above is retired.** The deploy of muffin-deployment#483 ran after
  muffin-ingest#157's image became `:latest` and left all three services on the digest the last
  roll pinned. Only `roll-ingest` moves the ingest image, and only the roll kills runs.

## Three statements past the 8-second ceiling, and an alert that could see none of them (2026-10-03)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#three-statements-past-the-8-second-ceiling-and-an-alert-that-could-see-none-of-them-2026-10-03).)

- **READ A RESTART OFF THE TASKS. THREE OTHER READINGS SAID THE 09:56 DEPLOY HAD RESTARTED DAGSTER,
  AND NONE WAS EVIDENCE.**
  - A service's `UpdatedAt` moves on every stack deploy.
  - A service's `PreviousSpec`-against-`Spec` diff shows `UpdateConfig`, `RollbackConfig`,
    `StopGracePeriod` and `DNSConfig` changing on every service, supabase-db included. The daemon
    fills defaults into `Spec` only.
  - `gh run watch` prints the job's whole step list, future steps included, so its tail is not
    progress.
  - `docker service ps` plus `docker inspect <task> --format '{{json .Spec}}'`, and the container's
    `State.StartedAt`, are the evidence.

## A database rebuilt from the repo (Stage 6, 2026-10-06)

(The day's main subject is in [database.md](database.md#a-database-rebuilt-from-the-repo-stage-6-2026-10-06).)

- **`supabase db push` CONFIRMS ITS OWN PROMPT WITHOUT A TTY**, which is what the deploy relies on.
  The CLI also re-asserts nothing about an applied file's contents, so regenerating the applied
  baseline changes nothing on production.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)


The first deploy since 2026-10-04, unblocked by a new `CLOUDFLARE_API_TOKEN`, shipped #422 (Stage 6),
#426 (`GBX`), #428 (Phase 4's schema), #430 (the `/` path) and #433 (the ratio view's label).
Reading Traefik's log while it ran found an outage two days away, and the latency probe after it found
one already live.

- **A SWARM SECRET UNDER A FIXED NAME KEEPS ITS FIRST VALUE, AND EVERY DEPLOY AFTER A ROTATION
  REPORTS SUCCESS.** `Create Docker secrets` tolerates "already exists", so Traefik's
  `cf_dns_api_token`, created 2026-07-20, outlived the replacement of `CLOUDFLARE_API_TOKEN` on
  09-21. Its DNS-01 renewals failed with Cloudflare 401 every day from 2026-09-19. Five origin
  certificates (muffin., muffin-api., muffin-chat., supabase., supabase-studio.) reached two days
  from expiry, and with Cloudflare in Full (strict), expiry takes those hosts down.
  - **The fix (muffin-deployment#434):** the secret is named by a hash of its value, so a new token
    is a new secret and the stack deploy restarts Traefik onto it. The mount target is the KEY in
    the stack file, so the container still reads `/run/secrets/cf_dns_api_token`. This was proved on
    the node with a throwaway stack before shipping.
  - **The other three secrets keep fixed names on purpose:** rotating a Postgres password is a
    database operation, not a secret swap.
- **THE NEW TOKEN EXPIRES 2026-10-30 18:50 UTC, and the September one died after about the same
  fourteen days.** That date comes from Cloudflare's own `/accounts/{id}/tokens/verify`
  (`expires_on`). When a token with an end date lapses, the deploy fails at Terraform refresh, and
  Traefik's renewals fail when the next window opens. Check `expires_on` whenever a token is set:
  [note](../deferred/2026-10-17-the-cloudflare-token-expires-2026-10-30.md).
  - Verify an account-owned (`cfat_`) token at `/accounts/{id}/tokens/verify`. `GET /accounts` with
    the same token returns the id, and `/user/tokens/verify` answers 401 for it by design.
  - Pass a token to curl as a header FILE (`curl -H @file`), written with the editor and deleted
    after, so it is never in a process's argv.
- **A ROLL RE-SORTS A SERVICE'S MOUNTS BY SOURCE PATH, SO THE FIRST DEPLOY AFTER A ROLL STILL
  REPLACED THE CODE LOCATION.** #431's pin held for the image. But `docker service update --force
  --image` rewrites the mounts in source order, and the stack file listed them otherwise, so the
  deploy replaced the task with the same image. #436 lists them sorted, and quality.yml fails any
  rolled service whose mounts are not. Env order is not re-sorted.
  **Verified 2026-10-17:** after the 14:29 roll, the 14:35 deploy of #436 left all three containers'
  `StartedAt` at 14:29.

## Two deploys that never reached their migrations (2026-10-24)


The fix for the `TRL` stall (muffin-deployment#459) was deployed twice and applied neither time.
Fixed in muffin-deployment#460.

- **A PER-ITEM ANSIBLE LOOP OVER A SET THAT GROWS IS A DEPLOY THAT GROWS WITH IT.**
  - The compute-log prune was an `ansible.builtin.find` plus one `file` task per path, each its own
    ~2.3 s SSH round trip.
  - Steps write ~4,400 compute logs a day, and 2026-10-21 was the first day any were 30 days old.
  - Each of the two deploys spent its whole hour in that loop (~1,300 and ~1,500 deletes).
  - The task's own comment said "a deploy-time `find -delete`"; the code did something else. It is
    one `find … -delete` now: 913 files in 0.46 s.
  - **Loop only over a fixed list in the playbook.** Anything the node accumulates is one command.
- **THE ANSIBLE PROVIDER KILLS THE PLAYBOOK AT 60 MINUTES, AND THE JOB THEN DOES NOT FAIL.**
  - `ansible_playbook` has a 60-minute create timeout and runs `ansible-playbook` through
    `exec.CommandContext`.
  - Both runs stopped at exactly 60 minutes and then sat at "Still creating..." until cancelled, 30
    and 18 minutes later. The likeliest cause, unverified, is forked workers holding the output
    pipe open.
  - The deploy job had no `timeout-minutes`, so it would have waited for GitHub's six hours. It now
    has 75.
- **I TREATED THE FIRST RUN AS AN SSH HANG; FOR ITS FIRST HOUR IT WAS WORKING.** I checked for new
  logins, saw none after the first few minutes, and later cancelled it. Ansible multiplexes every task over one ControlMaster connection, so
  per-task logins do not exist. The node's journal answers directly:
  - `journalctl _COMM=sudo | grep BECOME-SUCCESS` lists every module the play ran, with its time
    and `AnsiballZ_<module>` name, so counting them per ten minutes shows where the hour went;
  - `journalctl -u ssh` shows the runner's connection closing "disconnected by user" exactly 60 s
    (ControlPersist) after the last module.

  **Read the node before diagnosing a slow deploy as a stuck one.**

## Making room on /mnt/data (2026-11-01)


muffin-deployment#482, muffin-ingest#157. The decisions are in
[the note](../deferred/2026-11-01-the-http-cache-is-bounded-only-by-a-40-gb-cap.md).

- **AN IMAGE THAT DECLARES `VOLUME` LEAVES ONE ANONYMOUS VOLUME PER CONTAINER, AND THEY PILE UP.**
  152 volumes that no container used held **11.1 GB** of `/mnt/data`. Two causes:
  - my own schema replays on the node removed `postgres:17-alpine` with `docker rm -f`, which keeps
    the volume (84 of them, 6.0 GB);
  - every restart of Firecrawl's `rabbitmq:3` got a fresh one (30, 5.1 GB).

  `docker rm -fv` for anything throwaway. A service whose image declares `VOLUME` gets a named
  volume, and RabbitMQ also needs a fixed `hostname`, because it names its data directory after the
  node and a Swarm task's hostname is its container id. `maintenance.yml prune-volumes` selects
  `dangling=true` plus the `com.docker.volume.anonymous` label, so a named volume can never go.
- **THE DISK ALERT IS NOT `df`'s `Use%`.** It computes `100 - avail / size * 100`, and `size` includes
  ext4's reserved blocks, so it reads about 1.3 points above `df`: 75.3% where `df` said 74%.
  Project headroom against the alert's own formula.
- **A WRITE-HEAVY BACKFILL GROWS POSTGRES WAL UP TO `max_wal_size` FIRST.** The first 500-filer
  batch moved the disk 1.19 points, three times the per-chunk estimate: raw +181 MB, the database
  +233 MB, and WAL 304 → 1,024 MB. The WAL is bounded and recycles, so it is a one-off, not a rate.
  Split a measured disk delta by component before projecting from it.
- **THE FREE BLOCK ALLOWANCE IS REGIONAL AND SHARED WITH THE BOOT VOLUME.** OCI's
  `total-free-storage-gb-regional` is 200: 95 GB boot plus 105 GB data uses all of it. Read it with
  `oci limits resource-availability get --service-name block-storage --limit-name
  total-free-storage-gb-regional` (the CLI and `~/.oci/config` are on this machine). Paid storage
  is ~$0.0425 per GB-month Balanced, and a volume never shrinks.
- **A GROWN BLOCK VOLUME NEEDS A RESCAN BEFORE `resizefs`.** The kernel keeps the old size until
  `echo 1 > /sys/class/block/<dev>/device/rescan`, so the `block_storage` role's `resizefs: true`
  alone would have done nothing.

## Building the seven decisions on Phase 5's notes (2026-11-04)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#building-the-seven-decisions-on-phase-5s-notes-2026-11-04).)

- **The permission check refuses a production deploy dispatch, and a merge alone is allowed.** Deploys
  and rolls wait for the user even when the decision behind them is the user's.

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

(The day's main subject is in [reading-reports.md](reading-reports.md#shenzhen-korea-and-india-and-the-edges-segment-code-leaves-2026-11-16-to-11-20).)

- **THE DATA VOLUME GREW 105 → 135 GB ON 2026-11-21, PAID** (muffin-deployment#524, the user's
  decision), at 88%: http-cache 32 of its 40 GB cap, the database 33 GB, raw 15 GB. One deploy did
  it online: Terraform updated the volume in place (the plan showed 0 to destroy), and
  `block_storage`'s rescan plus `resizefs` took the filesystem to 133 GB with Dagster untouched. The
  free 200 GB allowance was already used, so every further GB is billed (~$0.0425 a month).

## Phase 6b: earnings, news and macro leave the edge (2026-11-21/22)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#phase-6b-earnings-news-and-macro-leave-the-edge-2026-11-2122).)

- **A CONTAINERD LAYER CAN FAIL TO EXTRACT WITH THE DISK HALF EMPTY.** The roll's pull died with
  `failed to Lchown … no such file or directory` at 54 GB free; the roll refused rather than keep
  the old image, and a retry the next morning succeeded. This file already says a pull failure must
  never be silent; it held.

## A year taken from a coincidence, and the gates that found it (2026-12-12)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-year-taken-from-a-coincidence-and-the-gates-that-found-it-2026-12-12).)

- **SPLIT A SHIP AROUND A RUN WINDOW RATHER THAN WAIT ON THE SLOWEST PART.** At 23:16 #246 needed
  another 25-minute gate. #244 and #245 rolled and #586 deployed before 00:00, with ESEF's and
  CNINFO's bumps. EDINET's bump waits for #246 after the night, so EDINET is re-read once.

## The second revenue line, and SEC's daily index going away (2026-12-13)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-second-revenue-line-and-secs-daily-index-going-away-2026-12-13).)

- **A DEPLOY SHIPS MAIN, NOT THE PR YOU MEANT.** The 19:22 deploy succeeded without the migration
  it was dispatched for, because the PR was green and unmerged. Reading `segment_parser` and
  `schema_migrations` after the deploy is what showed it. Merge, then dispatch, then read what the
  migration should have changed.

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

(The day's main subject is in [reading-reports.md](reading-reports.md#taiwans-first-rows-a-classification-past-its-ceiling-and-a-worker-that-writes-only-its-lanes-tables-2026-12-1419).)

- **The data volume grew 300 → 340 GB on 2026-12-19, paid**, for Taiwan's FY2013-onward drain
  (~25 GB), whose scans are kept whole for a future OCR reader.

## US earnings after Nasdaq (2026-12-22)

(The day's main subject is in [dagster.md](dagster.md#us-earnings-after-nasdaq-2026-12-22).)

- **GHCR answered `unknown blob` to the image push.** A registry-side transient: `gh run rerun --failed`
  built and pushed the same commit. Read the failed step before treating a red `main` as the code's.
- **A UI DEPLOY OVERLAPPED THE ROLL AND THE PIN HELD.** muffin-ui's image dispatched `deploy` at 19:38;
  the roll ran 19:42-19:43 and the deploy ended 19:51. All three Dagster services stayed on the rolled
  digest, started at the roll. Roll and deploy are separate concurrency groups, so check the pins
  whenever the two meet.

## India's single segments, standalone results, and a registry that refused a manifest (2026-12-22 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#indias-single-segments-standalone-results-and-a-registry-that-refused-a-manifest-2026-12-22-evening).)

- **GHCR REFUSED THREE PUSHES OF ONE COMMIT WITH `unknown blob`, AFTER EVERY LAYER HAD REPORTED
  `done`.** It had the same runner image, Docker 28.0.4 and containerd v2.4.3 as the successful push
  an hour earlier, and GitHub reported no incident. Neither tag existed afterwards, so `latest` stayed
  on the previous image, and a roll would have reported `unchanged`. The image job now builds and
  loads, runs its checks against that image, and pushes from `main` with retries, the SHA tag before
  `latest`. Its first two runs were each refused twice and accepted on the third attempt, after
  60 s, while `latest` went through first time. That fits a registry that had not yet committed the
  large new layer, which is **unconfirmed**. The old step also pushed before the checks ran, so an
  image they refused had already become `latest`.

## Dagster's event log is pruned, Chugai's regions, and Hong Kong measured (2026-12-23 night)

(The day's main subject is in [dagster.md](dagster.md#dagsters-event-log-is-pruned-chugais-regions-and-hong-kong-measured-2026-12-23-night).)

- **THE NIGHTLY BACKUP HAS NEVER HELD DAGSTER'S DATABASE.** It dumps `postgres` only, so partition
  status, the grids, sensor cursors and run history exist once. I had written "the nightly dump holds
  what this deletes" into the prune before reading the script. **Read the backup before relying on it.**
  A dump of all 19 GB is 599 MB and takes under three minutes.

## Four readers in one evening, and what only an outside figure can show (2026-12-26, night)

(The day's main subject is in [reading-reports.md](reading-reports.md#four-readers-in-one-evening-and-what-only-an-outside-figure-can-show-2026-12-26-night).)

- **A DEPLOY CAN FAIL ON SOMEONE ELSE'S SITE**: a third-party package site was down. Read which step failed
  before looking for a cause in the change.

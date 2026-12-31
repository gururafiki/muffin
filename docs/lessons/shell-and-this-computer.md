# The shell, ssh and this computer

Read this before working on: scripts run over ssh, zsh, `docker exec`, long jobs on the laptop.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Phase 0 of the ingestion rework, and the third worker limit (2026-09-09)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#phase-0-of-the-ingestion-rework-and-the-third-worker-limit-2026-09-09).)

- **`sudo cmd /dir/*` EXPANDS THE GLOB AS THE UNPRIVILEGED USER, so it silently matches nothing** —
  an empty listing that reads as "the directory is empty" while `sudo du -sh /var/lib/docker`
  reported 7.6 G. Use `sudo bash -c '...'`. And **`docker exec` WITHOUT `-i` DISCARDS STDIN**, so a
  heredoc of SQL runs nothing and prints nothing; it cost two round trips here. Both are silent
  no-ops, never errors.

## Verifying Phase 0, and what the deploy actually spends its time on (2026-09-10)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#verifying-phase-0-and-what-the-deploy-actually-spends-its-time-on-2026-09-10).)

- **`docker exec -i` INSIDE A SCRIPT THAT ITSELF ARRIVES ON STDIN EATS THE REST OF THE SCRIPT.**
  This file already records that `docker exec` WITHOUT `-i` discards a heredoc of SQL. The inverse
  is equally silent and cost several round trips today: under `ssh host 'bash -s' <<'EOF'`, the
  script is on stdin, so a `docker exec -i ... psql -c "..."` consumes every remaining line as
  psql's stdin — the first query prints and everything after it vanishes with no error. Pass
  `< /dev/null` on any `docker exec` whose SQL is already in `-c`, and keep `-i` only where the SQL
  genuinely comes from a heredoc. **Both directions fail silently**, so neither is safe to guess at:
  ask where this command's stdin comes from.

## Raw is the vendor's answer, whole (2026-09-12)

(The day's main subject is in [dagster.md](dagster.md#raw-is-the-vendors-answer-whole-2026-09-12).)

- **zsh DOES NOT WORD-SPLIT `set -- $VAR`**, so a merge gate parsing four fields that way put the
  whole string in `$1` and refused a green PR. It failed CLOSED, the safe direction;
  `read -r a b c d <<< "$VAR"` behaves the same in both shells. Same family as
  `cmd | tail; echo $?` reporting tail's status: **a watcher's exit code is not the checks' verdict**
  — read `statusCheckRollup` before `gh pr merge`, which merges whatever the checks said.

## A database rebuilt from the repo (Stage 6, 2026-10-06)

(The day's main subject is in [database.md](database.md#a-database-rebuilt-from-the-repo-stage-6-2026-10-06).)

- **UNDER `pipefail`, A `grep` THAT MATCHES NOTHING ENDS THE STEP SILENTLY.** The privilege check's
  first run stopped with exit 1 before its diff could report, because the old baseline had no GRANT
  at all. A side with nothing in it is a difference to report: `{ grep … || true; }`.

## The deploy that unblocked Phase 4, and what it found (2026-10-16/17)

(The day's main subject is in [server-and-deploys.md](server-and-deploys.md#the-deploy-that-unblocked-phase-4-and-what-it-found-2026-10-1617).)

- **A WAIT LOOP KEYED ON A START TIME MISSES WHAT STARTED A SECOND EARLIER.** Waiting for "a
  deploy created after 20:10" sat for ten minutes beside a deploy dispatched at 20:09:38 that had
  already succeeded. Wait on the run the event created (its id, or the dispatching run's
  `headSha`), never on a clock.
- **zsh does not word-split `set -- $q`, a second time.** A DNS loop built that way reported every
  name NXDOMAIN, including the zone's own NS records. It was caught before being reported. Use a
  function.

## The company lane's first day, and two TTM rules it exposed (2026-10-18)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-company-lanes-first-day-and-two-ttm-rules-it-exposed-2026-10-18).)

- **A LONG ssh COMMAND OUTLIVES THIS MACHINE SLEEPING, AND THEN HANGS FOR HOURS.** A replay and a
  rolled-back production check sat for five hours with nothing running on the node, and both
  reported nothing. Wrap a long remote command in `timeout` and pass `-o ServerAliveInterval=30`.
  Before re-running, read `pg_stat_activity` to confirm that nothing is still holding a transaction.

## Phase 5 step 2a, and a stall that was waiting for the label pass (2026-10-25)

(The day's main subject is in [database.md](database.md#phase-5-step-2a-and-a-stall-that-was-waiting-for-the-label-pass-2026-10-25).)

- **zsh's `echo` TURNS `\t` INTO A TAB**, so `echo '\timing on'` writes a psql script that fails on
  its first line ("syntax error at or near iming"). Write psql scripts with a heredoc or Python, not
  `echo`.
- **A REPLAY OVER `ssh 'bash -s'` DIES WITH THE CONNECTION, AND IT DROPPED THREE TIMES IN AN HOUR.**
  One drop happened while pulling the image, which a prune had removed. Run it detached on the node
  (`setsid nohup bash run.sh > out.log 2>&1 < /dev/null &`, with a final marker line), then poll
  for the marker with short `ssh` calls. The polling survives a drop; a long session does not.

## Promotion waves: the directory names lines, Yahoo decides which are companies (2026-10-26)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#promotion-waves-the-directory-names-lines-yahoo-decides-which-are-companies-2026-10-26).)

- **AN AskUserQuestion LEFT OPEN BLOCKS THE SESSION, AND A SESSION CHECK-IN FIRES ONLY WHEN IDLE.**
  A question asked at 01:20 UTC was answered 17 hours later. The 06:12 check-in never fired, and
  approved work that needed no answer waited too. Ask only after the work that does not depend on
  the answer is under way, or is done.

## The CIK grid (2026-11-01)

(The day's main subject is in [dagster.md](dagster.md#the-cik-grid-2026-11-01).)

- **A MONITOR EXPIRES AT 30 MINUTES, AND A BATCH THAT TAKES 45 SITS UNREAD.** Batch ac ended at
  ~15:00 and was read at 17:27: its "done" line arrived after the watch expired. Re-arm on every
  expiry while a driver is still running.

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

(The day's main subject is in [reading-reports.md](reading-reports.md#shenzhen-korea-and-india-and-the-edges-segment-code-leaves-2026-11-16-to-11-20).)

- **`pkill -f <script>` OVER SSH KILLED THE SSH SESSION ITSELF** (exit 255): the remote command line
  contained the script's name. Third form of the self-match trap; stop containers by name instead.

## A customer's revenue read as a total, and units drawn in pieces (2026-11-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-customers-revenue-read-as-a-total-and-units-drawn-in-pieces-2026-11-26).)

- **`ssh host "a && b > /dev/null 2>&1 < /dev/null &"` WAITS FOR `b`.** The `&` backgrounds the
  whole list, whose stdout is the ssh session; the redirections apply to `b` alone. Use
  `"a; b > /dev/null 2>&1 < /dev/null &"`.

## Europe's segment note (2026-11-28)

(The day's main subject is in [reading-reports.md](reading-reports.md#europes-segment-note-2026-11-28).)

- **NEVER PIPE A LAUNCH THROUGH `tail`.** The registry was launched twice because `tail` cut the
  run id off the first launch's output. Harmless here (the upsert is idempotent), and the same
  trap as 2026-10-26: count runs before retrying.

## Banks' total income, and two queues that stopped by design (2026-12-04)

(The day's main subject is in [dagster.md](dagster.md#banks-total-income-and-two-queues-that-stopped-by-design-2026-12-04).)

- **THE SCRATCHPAD DOES NOT SURVIVE A REBOOT.** Five days between sessions cleared it, taking the
  EDINET gate harness and its analysis scripts. A harness worth running again belongs in a skill's
  `scripts/`, as `gate_reader.sh` and `mat_counters` do.

## The note readers keep every table, and a read table's other lines (2026-12-07 to 12-12)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#the-note-readers-keep-every-table-and-a-read-tables-other-lines-2026-12-07-to-12-12).)

- **`pkill -f <script>` OVER SSH KILLED ITS OWN COMMAND AGAIN** (the third time this file records
  it). The rest of that command never ran, the old shards kept going, and a relaunch wrote a
  premature `DONE` marker. Stop containers by name (`docker rm -f`).

## A year taken from a coincidence, and the gates that found it (2026-12-12)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-year-taken-from-a-coincidence-and-the-gates-that-found-it-2026-12-12).)

- **This machine slept for four hours and both gate waiters died with their ssh connections.** The
  gates themselves ran on under `setsid` and finished. Node-side marker files plus a Monitor that
  polls with short, retried ssh calls survive that; one long ssh does not.
- **`docker run` without `-i` discards stdin**, as `docker exec` does: a heredoc script prints nothing.

## The second revenue line, and SEC's daily index going away (2026-12-13)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-second-revenue-line-and-secs-daily-index-going-away-2026-12-13).)

- **`docker run` WITHOUT `-i` DISCARDS STDIN, again** (it is recorded above for `docker exec` and
  `docker run`): a heredoc'd script printed nothing. **And a daily partition key for today does not
  exist yet**, so a driver's range ending today fails in the I/O manager, not in the asset.

## Taiwan's first rows, a classification past its ceiling, and a worker that writes only its lanes' tables (2026-12-14..19)

(The day's main subject is in [reading-reports.md](reading-reports.md#taiwans-first-rows-a-classification-past-its-ceiling-and-a-worker-that-writes-only-its-lanes-tables-2026-12-1419).)

- **zsh DOES NOT WORD-SPLIT `set -- $var`, a third time.** A monitor parsing check rows that way
  never fired. Use `read -r a b <<< "$var"`.

## The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-reader-gap-fixes-and-four-ways-a-gate-misleads-2026-12-2021).)

- **`pkill -f <name>` OVER SSH KILLED ITS OWN COMMAND A FIFTH TIME**: the same remote command named
  the script's path later (a `sed` target, the relaunch). Kill by an exact anchored pattern
  (`pgrep -f "^/bin/bash /tmp/x.sh"`) or by container name. **And a monitor matching `*E*`**
  fired on an unrelated log line holding "QUEUED": match tokens no log can contain.

## India's single segments, standalone results, and a registry that refused a manifest (2026-12-22 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#indias-single-segments-standalone-results-and-a-registry-that-refused-a-manifest-2026-12-22-evening).)

- **`docker exec -e VAR` WITH `VAR` UNSET IN THE CALLING SHELL UNSETS THE CONTAINER'S OWN VALUE.**
  The code location already has `INGEST_DATABASE_URL`; passing `-e INGEST_DATABASE_URL` from a
  node shell that doesn't define it gave `KeyError`. Pass `-e NAME` only after exporting it.
- **A REDIRECT INSIDE THE REMOTE COMMAND WINS OVER THE HEREDOC.** `ssh host 'docker exec -i … psql …
  < /dev/null' <<SQL` ran psql on `/dev/null` and printed nothing. Keep `< /dev/null` only where the
  SQL is in `-c`.
- **zsh does not split `for r in $R` over a newline-separated list either.** Two run ids went to
  one re-execution as one word. Use `${(f)R}` or `while read`.

## Korea's banks, Korean share classes, and a roll that failed queued runs (2026-12-23)

(The day's main subject is in [business-lines.md](business-lines.md#koreas-banks-korean-share-classes-and-a-roll-that-failed-queued-runs-2026-12-23).)

- **zsh does not split `set -- $r`, a fifth time.** A loop over `"repo number"` pairs passed one
  word to `gh pr view`. Use separate commands or `read -r`.

## Japan's banks, Fujifilm's two table shapes, and four versions of one bound (2026-12-23 evening)

(The day's main subject is in [reading-reports.md](reading-reports.md#japans-banks-fujifilms-two-table-shapes-and-four-versions-of-one-bound-2026-12-23-evening).)

- **TWO PROCESSES CAN RESUME ONE SESSION, WITH THE SAME PLAN AND THE SAME CHECKOUT.** Both would have
  merged, rolled and deployed this batch. `ListAgents` shows a peer under your own name; settle who
  owns the work before any merge, and check GitHub and the node before trusting a handover.

## Dagster's event log is pruned, Chugai's regions, and Hong Kong measured (2026-12-23 night)

(The day's main subject is in [dagster.md](dagster.md#dagsters-event-log-is-pruned-chugais-regions-and-hong-kong-measured-2026-12-23-night).)

- **`docker run` WITHOUT `-i` READ NO SCRIPT, a fourth time**, and a mutation harness without the
  fixtures folder read CAUGHT for every mutant. Its clean run failed too, which is what gave it away.

## Tickers, slots, premiums, and a site whose terms nobody had read (2026-12-25)

(The day's main subject is in [dagster.md](dagster.md#tickers-slots-premiums-and-a-site-whose-terms-nobody-had-read-2026-12-25).)

- **zsh's `echo` ate `\t` in a psql script a third time.** Build psql files in Python.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **A TEMPORARY FOLDER DIES WITH A RESTART.** This computer restarted overnight, most likely out of memory with
  two comparisons running, and took the harnesses, the vocabulary files and the sample of 101 reports. The
  branches survived because they were pushed. Commit and push as you go, and keep a harness in the skill.
- **TWO COMPARISONS AT ONCE FILLED THIS COMPUTER'S SWAP** (load 57). One here, the other on the node.

## China held against its own key figures, and companies no registry reached (2026-12-27)

(The day's main subject is in [testing-and-measuring.md](testing-and-measuring.md#china-held-against-its-own-key-figures-and-companies-no-registry-reached-2026-12-27).)

- **A KILLED POOL LEAVES ITS WORKERS.** 31 of them, some 14 hours old, held 1.5 GB. Kill the group, and look
  for `spawn_main` with parent 1.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **IN zsh, `rm -f dir/*.sql` ON AN EMPTY FOLDER ABORTS THE REST OF THE LINE** ("no matches found"). Put it on its own.

## A split of no size of the company's, and a laptop that shut itself down (2026-12-30, night)

(The day's main subject is in [reading-reports.md](reading-reports.md#a-split-of-no-size-of-the-companys-and-a-laptop-that-shut-itself-down-2026-12-30-night).)

- **THE LAPTOP SLEEPS WITH ITS LID CLOSED, AND `caffeinate` DOES NOT STOP THAT.** It slept from 18:07 to 22:06 with a
  comparison half done, then shut down for heat (`Dark Wake Thermal Emergency`) when six processes ran in the dark.
  Read `pmset -g log | grep -E "Sleep|Wake"` when the clock jumps; with the lid closed, run two processes at most,
  or on the server outside the price night.

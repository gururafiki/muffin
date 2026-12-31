# GitHub, checks and packages

Read this before working on: branch rules, required checks, Dependabot, merging, publishing a package.

Moved unchanged from `CLAUDE.md` on 2026-12-31 (that file holds the rules; this one holds what taught them),
oldest first. Where two points disagree, the newer one is right. Many of the older ones were learned on the edge
function that Dagster replaced on 2026-12-27: the rule usually holds, the part it names is gone.

## Repo hardening baseline (every repo, set 2026-08-08)


All nine repos are public and carry Dependabot (version + security updates), secret scanning +
push protection, CodeQL, and a branch ruleset. Protection is **tiered on purpose** — full parity
everywhere would turn every one-line Dockerfile bump and every umbrella submodule re-pin into a PR:

- **Tier 1 — `muffin-agent`, `muffin-ui`, `muffin-deployment`, `muffin-ingest`:** PR required
  (0 approvals) + Copilot review on push + code-quality + CodeQL gate + **a required status check**
  from the repo's own `quality.yml`. No deletion, no force-push.
- **Tier 2 — `openbb-mcp-docker`, `agent-chat-ui-docker`, `nuq-postgres-docker`,
  `langchain-opensandbox`:** no deletion, no force-push, CodeQL gate.

  **"Direct push preserved" is not actually true for these four, and that was measured on
  2026-08-08.** The `code_scanning` rule in the ruleset blocks a direct push to `main` with
  `Code scanning is waiting for results from CodeQL for the commit <sha>` — results can only exist
  for a commit already on the remote, so a push of a new commit can never satisfy it. They are
  therefore PR-only in practice, exactly like Tier 1 minus the required status check. Either accept
  that (open a PR, CodeQL runs on it, merge) or drop the `code_scanning` rule from the Tier 2
  ruleset. Do not keep asserting direct push works.

- **Tier 3 — `muffin` (umbrella): direct push to `main` DOES work.** Measured 2026-08-09 by pushing
  the muffin-agent re-pin straight to `main`. Its ruleset ("Main branch guardrails", id 20584837)
  carries only `deletion` + `non_fast_forward` — **no `code_scanning` rule**, because the umbrella
  cannot have CodeQL at all (GitHub reports `languages: []` for it). No CodeQL rule means nothing to
  wait on, so the block that catches the other four never applies here. This file previously listed
  the umbrella inside Tier 2 and declared all of Tier 2 PR-only; that was wrong for the umbrella
  specifically. Verify with
  `gh api repos/gururafiki/<repo>/rulesets/<id> --jq '.rules[].type'` before assuming either way —
  a submodule re-pin does not need a PR.

  A fast-forward IS accepted where a merge commit is not: pushing the PR branch's own head advances
  `main` to a commit CodeQL has already reported on. `git merge --ff-only origin/<branch> && git push`
  lands a green PR without the API, and GitHub marks the PR merged. It only works while `main` has not
  moved since the branch was cut.

  Second gotcha, same session: **`gh pr merge` fails on any PR touching `.github/workflows/`** with
  `refusing to allow an OAuth App to create or update workflow ... without 'workflow' scope`. Merging
  such a PR needs a token carrying `workflow`, or a human clicking merge.

  **Those two combine into a genuine dead end.** A workflow-only PR (e.g. a Dependabot action bump)
  cannot be merged by the API for lack of scope, and cannot be fast-forwarded either, because CodeQL
  reports `skipping` on a change with nothing analyzable in it — so `code_scanning` waits forever for
  results that will never exist. GitHub's own merge button treats `skipping` as satisfied; nothing
  else does. Such a PR needs a human click or a `workflow`-scoped token. `langchain-opensandbox#2` sat
  in exactly this state.

  **NARROWER THAN IT READS, MEASURED 2026-09-19 ON muffin-ingest#49.** A PR touching ONLY a skill
  folder (markdown and a shell script — nothing in either analysed language) showed
  `CodeQL=NEUTRAL` with both `Analyze` jobs still pending, i.e. exactly the signature above, and
  then resolved to `Analyze (actions)=SUCCESS`, `Analyze (python)=SUCCESS`, `CodeQL=SUCCESS` and a
  CLEAN merge state. Default setup analyses the REPOSITORY at the merge commit, not the diff, so
  with `actions` in the language set there is something to analyse on every PR. **Read a NEUTRAL as
  pending until the `Analyze` jobs finish** — it is a transient here, and the dead end belongs to
  repos whose only language has nothing to look at.

- **`muffin-ingest` JOINED TIER 1 ON 2026-09-19; until then nothing on GitHub gated its `main`.**
  Measured 2026-09-16, `gh api repos/gururafiki/muffin-ingest/rules/branches/main` returned `[]` and
  the branch-protection API said "Branch not protected" — the repo was created 2026-09-09, after this
  baseline, so "PR → checks → merge" held there by discipline alone. Ruleset **23699949** was built
  FROM muffin-agent's live ruleset rather than retyped, and a normalised diff of the two is empty
  apart from the required contexts, which are this repo's own `checks`, `definitions` and `image`.
  CodeQL default setup (`actions`, `python`, weekly) and Dependabot came with it.
  **`image` is required only because it stopped being `main`-only that same week** — requiring a
  `main`-only job would have blocked every PR on a check that never reports, which is the
  paths-filter trap wearing different clothes.
- **THE ORDER OF THOSE FOUR STEPS IS LOAD-BEARING, AND TWO OF THEM DEADLOCK IF SWAPPED.** The
  `dependabot.yml` PR goes in BEFORE the ruleset: once the ruleset is live, a PR whose diff is
  config-only gets `skipping` from CodeQL and `code_scanning` waits forever for a result that will
  never exist — the dead end recorded above, reached from the other side. And CodeQL default setup
  must be enabled AND have finished a run before the rule exists, or the first PR blocks on results
  for a commit nothing ever analysed. Enable `vulnerability-alerts` before `automated-security-fixes`
  as always. Sequence: config PR → alerts → CodeQL → ruleset.

The umbrella repo cannot have CodeQL — GitHub reports `languages: []` for it, so default setup is
unavailable. It gets guardrails only. Don't keep re-trying it.

Things that are easy to get wrong here:

- **Never add a `paths` / `paths-ignore` filter to a workflow that is a required status check.** A
  filtered workflow simply never reports on a PR that misses the filter, and the PR is then blocked
  forever on a check that will never arrive.
- **Enable `PUT /repos/{o}/{r}/vulnerability-alerts` before `automated-security-fixes`** — the latter
  returns 204 and silently does nothing without it. A `PATCH` of `security_and_analysis` also returns
  200 while changing nothing.
- **Land a quality workflow on `main` before making it a required check**, or every PR blocks.
- **A Dependabot version bound can be a safety guard, and Dependabot does not know that.** It widened
  muffin-agent's deliberate `mcp<2` to `<3` in #145 and it merged unverified. Deliberate caps get an
  `ignore` entry plus a comment saying why — that is why the Expo SDK family is excluded in
  `muffin-ui` (`expo install` picks those as a set) and both git-URL fork pins in `muffin-agent`.
- **…but first check the bound does anything at all.** The `mcp` cap turned out to be a no-op:
  `langchain-mcp-adapters` already declares `mcp<2.0.0`, which is strictly stronger, and `mcp<3`
  *permitted* mcp 2.0.0 — the exact version that caused the outage. It was deleted rather than
  guarded. **A bound that cannot block the thing it names is worse than no bound**, because reviewers
  read it as protection. When a cap is inherited transitively, pin the *floor of the package that
  carries it* and say so; don't restate the cap locally where it can drift or mislead.
- **Don't cancel `main` builds.** `cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}`, not
  `true` — two merges seconds apart used to kill the first one's verification run.
- **AN npm OVERRIDE'S TARGET IS SET BY THE ADVISORY'S *CURRENT* RANGE, NOT BY THE CVE YOU
  REMEMBER — and I twice concluded a necessary override was decorative.** `muffin-ui` pins
  `decode-uri-component` to `^0.5.0`. `query-string@7` asks for `^0.2.2`, and the DoS advisory I
  had in mind was fixed in 0.2.2, so the override read as a pointless four-version jump. It is
  not: the LIVE advisory is *"DoS via exponential decoding of malformed percent-encoded input"*
  with a vulnerable range of **`<= 0.4.2`**, so **0.5.0 is the only fixed version there is**.
  Measured the only way that settles it — removing the override and re-auditing took the tree from
  **5 advisories to 8**. Read `npm audit --json`'s `range`, never reason from the fix version of a
  half-remembered GHSA.
- **AND THAT OVERRIDE IS BOTH NECESSARY AND HAZARDOUS, WHICH IS A STATE WORTH NAMING.** 0.5.0 is
  **ESM-only** (`type: module`, and its `exports` map has no `require` condition) while its consumer
  `query-string` loads it with `require()` — so `node -e "require('query-string')"` throws
  `ERR_REQUIRE_ESM` today. It is safe here only because **Metro transpiles it**, verified across
  every path this app actually uses: the web static render of **27 pre-rendered pages** (which runs
  app code in Node), the web bundle, and the iOS bundle. That is a property of the bundler, not a
  given, which is why `quality.yml` now exports the iOS bundle rather than trusting it. **The
  hazard is not `type: module`** — `uuid@11` is also `type: module` and loads fine under `require`,
  because it is dual-published with a `require` condition. Check the `exports` map, not the type.
- **NO PULL-REQUEST CHECK IN `muffin-ui` HAD EVER EXERCISED A NATIVE PATH.** `quality.yml` builds
  and renders the WEB bundle — added precisely so a PR could not make the app unbuildable — while
  the only native build lives in `build.yml`, which runs on **push-to-main** and whose android job
  *"never gates the deploy"* by design. So iOS and Android could break completely and every PR
  check stayed green. Three of the five npm overrides are reachable ONLY through native tooling
  (`uuid` via `xcode`, which writes `project.pbxproj`; `@xmldom/xmldom` twice via `plist`, which
  writes `Info.plist`), so the web build cannot see a bad bump in any of them. Both halves of the
  fix run on **Linux** — `expo prebuild` only writes files and `expo export` runs Metro, so neither
  needs Xcode, a Mac, a device or a secret, which is what makes it gate material rather than a
  nightly. **A prebuild that writes garbage still exits 0**, so the config assertion is a separate
  step and is mutation-proven three ways.
- **AN iOS BUNDLE IDENTIFIER LEFT UNSET IS INVENTED BY WHOEVER RUNS `prebuild`.** `android.package`
  was explicit in `app.json` and `ios.bundleIdentifier` was not, so prebuild DERIVED one from the
  account — it happened to match, and it is the app's permanent identity: the App Store record, the
  keychain group, and whether an update replaces the installed app or installs a second copy beside
  it. A fork or a transferred repo would silently mint a different one. The tell that the pin works
  is that prebuild stops rewriting `app.json`, because it no longer has to invent anything.

Full rationale, the per-repo ecosystem table, and the #145 post-mortem:
[docs/superpowers/specs/2026-08-08-repo-hardening-and-typing-design.md](../superpowers/specs/2026-08-08-repo-hardening-and-typing-design.md).

## Extracting a piece of muffin as a LangChain integration


`langchain-opensandbox` is the first of these; the conventions cost nothing to follow and a lot to
retrofit.

- **Independent PyPI package, `langchain-<provider>`.** LangChain's
  [integrations guide](https://docs.langchain.com/oss/python/contributing/integrations-langchain) is
  explicit that new integrations are **not** merged into langchain-ai repos — they are published
  independently and then listed. Listing is a row in `integration_external_docs.yaml`; a hosted MDX
  page is reserved for 50k+ monthly downloads.
- **Class name follows `<Provider>Sandbox`** (`E2BSandbox`, `ModalSandbox`, `DaytonaSandbox`), even
  when it reads worse than the internal name did. Reviewer familiarity is worth more than the stutter.
- **License MIT, not GPLv3.** The muffin components are GPLv3; a library meant for other people's
  agents cannot be.
- **Open an alignment issue before a PR** that adds a dependency or touches more than one package —
  that is what [deepagents#1739](https://github.com/langchain-ai/deepagents/issues/1739) did for E2B.
- **A live run finds what mocks cannot.** The extraction surfaced a bug that had been in muffin since
  the sandbox was written: OpenSandbox emits one message per output line with the newline stripped,
  the backend joined them on `""`, and `ls` therefore returned zero entries — `error=None`, so it
  read as an empty directory — for any directory with 2+ files. Every test passed, because the
  fixtures embedded newlines the real protocol never sends. Stand the real dependency up and drive the
  actual wire before trusting a port — see below for how to get an OpenSandbox server.

## The image roll, and a report that certified old code (2026-09-11)


- **WAIT FOR THE BUILD OF *THIS* COMMIT, NOT THE NEWEST RUN.** `gh run list --branch main --limit 1`
  returns the previous commit's run for the ~20 s before the new one is created, so a wait loop
  reading it exits immediately and the roll fires before the image exists. Filter on `headSha`.
- **AND `gh pr merge` RUNS WHETHER OR NOT THE CHECKS PASSED.** A wait loop that prints
  `checks:fail` and is followed by an unconditional merge is not a gate. One red `main` came from
  exactly that; the loop now refuses when any check reports `fail`.
- **RUN EVERY mypy INVOCATION CI RUNS, NOT ONE OF THEM.** `muffin-ingest`'s `quality.yml` has two —
  `mypy --strict src/muffin_ingest tests/unit` and `PYTHONPATH=src mypy --strict
  src/muffin_ingest_dagster tests/dagster`. Running the first locally and merging cost two red
  builds. The second one also enforces something the first never sees: **a re-exported attribute is
  not an export**, so reaching a facet through an asset module (`assets.indices.indices.foo`) fails
  with *"does not explicitly export attribute"*.

## The two nights that judged four decisions, and the workspace move (2026-09-19)

(The day's main subject is in [dagster.md](dagster.md#the-two-nights-that-judged-four-decisions-and-the-workspace-move-2026-09-19).)

- **THE IMAGE JOB WAS `main`-ONLY, SO THE DOCKERFILE WAS FIRST EXERCISED AFTER THE MERGE THAT COULD
  BREAK IT.** Same shape as muffin-ui's native path that no PR check ever ran. It now builds on every
  PR (loading into the runner's daemon, pushing only from `main`) and runs its three in-image checks
  there: entrypoints, hub namespaces, and `definitions validate` as uid 10001. The whole arm64 build
  is ~30 s with uv, so the gate is nearly free.

## The venue directory, one question per partition (2026-10-04)

(The day's main subject is in [companies-and-listings.md](companies-and-listings.md#the-venue-directory-one-question-per-partition-2026-10-04).)

- **A STACKED PR IS CLOSED, NOT RETARGETED, WHEN ITS PARENT MERGES WITH `--delete-branch`.** #92's
  merge closed #93. Reopening needed the base branch restored and the head it closed with: after a
  force-push while closed, `gh pr reopen` answers "Could not open the pull request". Retarget the
  child to `main` first (now in the `muffin-deploy` skill).

## Three alerts nobody read, and the stalls behind them (2026-10-20)

(The day's main subject is in [alerts-and-checks.md](alerts-and-checks.md#three-alerts-nobody-read-and-the-stalls-behind-them-2026-10-20).)

- **A SKILL'S FRONTMATTER CAN BREAK WITH EVERY CHECK GREEN.** #448 put `": "` in a plain YAML
  scalar, and `market-refresh-security` lost its description in the agent's skill list. CI now
  parses every skill's frontmatter (#451).

## A gate that runs whenever GitHub gets to it (2026-11-03..04)

(The day's main subject is in [database.md](database.md#a-gate-that-runs-whenever-github-gets-to-it-2026-11-0304).)

- **GITHUB STARTS A SCHEDULED WORKFLOW WHEN IT CAN, AND HERE THAT WAS 6-8 HOURS LATE, LATER EACH
  DAY.** The cron says 03:30 UTC. The runs started 09:13 (10-27), 10:16, 10:19, 09:52, 10:42, then
  11:31, 11:10 and 11:21 (11-02..11-04), which puts them inside the SEC filer sensor's weekday tick
  (11:08-12:15). Nothing on our side sets that hour, so **a guard must hold up under the load of
  any hour it lands in**, not only the quiet one its cron names.

## Shenzhen, Korea and India, and the edge's segment code leaves (2026-11-16 to 11-20)

(The day's main subject is in [reading-reports.md](reading-reports.md#shenzhen-korea-and-india-and-the-edges-segment-code-leaves-2026-11-16-to-11-20).)

- **`gh pr merge` IS REFUSED FOR A WORKFLOW FILE ONLY WHEN THE MERGE WOULD WRITE ONE NEITHER BRANCH
  HOLDS.** #521 and #522 both edited `quality.yml`; #521 merged, then #522 failed with *"refusing to
  allow an OAuth App to create or update workflow … without `workflow` scope"*, because GitHub had
  to produce a third version of the file. Rebasing #522 over SSH (git over SSH is not the OAuth
  token) so its head held the merged file let the same command through. This also explains why
  this file's earlier record of that refusal "did not reproduce": it depends on whether `main`
  moved under the PR, not on the PR.

## Europe's segment note (2026-11-28)

(The day's main subject is in [reading-reports.md](reading-reports.md#europes-segment-note-2026-11-28).)

- **CodeQL BLOCKS A PR ON A REGEX WITH NESTED REPETITION.** `[¹²³]+` inside a repeated group was
  "exponential backtracking", high severity, and failed the required `CodeQL` check. Match one
  marker anchored at the end and strip in a loop instead.

## The reader-gap fixes, and four ways a gate misleads (2026-12-20/21)

(The day's main subject is in [reading-reports.md](reading-reports.md#the-reader-gap-fixes-and-four-ways-a-gate-misleads-2026-12-2021).)

- **`git add -A` AFTER SWITCHING BRANCHES COMMITS THE OTHER BRANCH'S UNTRACKED FILES.** The SEC
  migration, written untracked on its branch, rode into the ESEF PR when that branch's commit was
  amended with `-A`. Caught by listing the PR's files. Add named paths, or list a PR's files before
  calling it ready.

## China's brokers and older forms, Japan's US GAAP notes, and what two gates found (2026-12-23)

(The day's main subject is in [reading-reports.md](reading-reports.md#chinas-brokers-and-older-forms-japans-us-gaap-notes-and-what-two-gates-found-2026-12-23).)

- **A WATCHER THAT READS `conclusion` SEES AN EMPTY STRING AS DONE.** `gh pr view --json
  statusCheckRollup` gives `conclusion: ""` while a check runs, and `.conclusion // .state` keeps
  it. Watch `.status` until every check reads `COMPLETED`.

## Brazil's regulator, sums counted twice, and figures a year early (2026-12-26)

(The day's main subject is in [reading-reports.md](reading-reports.md#brazils-regulator-sums-counted-twice-and-figures-a-year-early-2026-12-26).)

- **A REBASE ACROSS A DELIBERATE REMOVAL REMOVES IT AGAIN.** The rule I had taken out of one branch vanished from
  the branch that needed it, with no conflict. The tests caught it. Run them before starting a long comparison.

## Dagster runs everything, and what a company calls its revenue (2026-12-27)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#dagster-runs-everything-and-what-a-company-calls-its-revenue-2026-12-27).)

- **`git add -A` IN A TEST FOLDER COMMITTED A LINK NAMED `node_modules`,** because the ignore rule `node_modules/` does
  not match a link. Checking that commit out then REPLACED the installed packages with the link: git removes ignored
  files that stand in its way. Add files by name, and read `git status --short` before every commit.

## The names a company uses, and three checks that were wrong (2026-12-29)

(The day's main subject is in [accounts-and-metrics.md](accounts-and-metrics.md#the-names-a-company-uses-and-three-checks-that-were-wrong-2026-12-29).)

- **GITHUB CAN LEAVE A FINISHED JOB `in_progress` WITH THE RESULT `success`.** A wait on the status never ends. Wait for a
  result on every check, and for `mergeStateStatus` CLEAN.

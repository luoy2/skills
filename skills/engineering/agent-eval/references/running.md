# Running an eval

## Scope

Settle with the owner: the decision the results feed; candidates (model ids,
runtime `claude`|`codex`, client `native`|`gateway`, effort ladder); delivery
modes; repeats; a budget stop. Look up list prices (never from memory) and record
their source in the config's `prices_note`. Check each candidate is actually
served: a gateway may list `claude-fable-5` but not `claude-fable-5-1`, or put a
model in rate-limit cooldown — probe each with a one-line prompt before a batch.

Delivery modes:
- `solo`: the candidate answers and plans alone.
- `review`: draft → fixed reviewer → the candidate revises in the same session.
  Draft and final are scored separately; cost includes the reviewer.
- `adopt`: reuse a `review` batch's drafts and reviews; a fresh candidate session
  must adopt every review point unless it cites repository evidence against it.
  Cheap (no reviewer call) and separates "the reviewer found it" from "the author
  accepted it".

Implementation cases (config `implement`): candidates and efforts are listed
separately from the planning candidates. Modes are `direct` (the implementer
plans for itself), `split-<planner id>` (a planner from `implement.planners`
writes one read-only plan per case and repeat, shared by every implementer) and
`given-plan` (the case carries the approved plan). `repeats` defaults to
`implement.repeats`; `--budget` stops launching new runs once spent. Cost of a split
run includes its plan in full, since each real delivery pays for its plan. An
implementer's time limit is `--timeout` if given, else `implement.timeouts[<effort>]`,
else 3600 s; every row records the `timeout_s` it ran under. One limit for every
effort cut four high-effort runs short at 267–269 of 285 tests.

The hidden tests have their own limit, `implement.test_timeout` (900 s). A run whose tests
outlast it counts as valid with no test passed, which is right when the candidate's code
hangs and wrong when the machine was saturated. `rescore --batch <b>` runs the hidden tests
again on each such run's saved diff in a fresh snapshot (`--runs` names others) and appends
the new record with the previous result under `rescore`; the case must be unchanged since the
run. Rescore on a quiet machine, and compare `elapsed_s` with a run of the same case that
finished in time before calling a timeout the candidate's.

One process writes a batch at a time: `run`, `adopt`, `judge`, `calibrate` and `recompute`
lock the batch directory and refuse while another process holds it. Run planning and
implementation batches side by side under different batch names.

Measuring an instruction change (a new AGENTS.md or SOP): keep cases and snapshots
fixed and set `overlay_dir` to a folder that mirrors repository paths. Its files
replace or join every snapshot before the snapshot commit, so an implementer's diff
never shows them, and each run records their hashes. Leak markers still apply: drop
from the overlay whatever names a later fix (ticket numbers, flags or files the fix
added) and list each such edit in the report. Planning runs take `--repeats` too
(ids gain `-rN`); compare with the same arm's earlier runs. A rule written after
these very corrections is in-sample: a pass shows the written rule gets applied,
not that it generalizes. Say so next to the result.

## Isolation

Why: a candidate that can read the owner's memory, a later commit or another run's
output is not measuring the model.

- Snapshot: `git archive <sha>` into a fresh one-commit repository, so history after
  the snapshot is invisible. Placed attachments are added untracked. When the eval's
  cases, calibration answers or reports are committed in the evaluated repository, list
  their directories in `snapshot_exclude`: a snapshot taken after them holds the shared
  leak markers (every run is refused) and other cases' Traps. Do not edit the markers
  instead; that changes every case's digest and voids its calibration. Each run records
  the list.
- Codex candidates run in a sandbox that denies reading and writing under the
  configured `isolation.deny_roots` except the run directory. `isolation.sandbox`
  picks it, by default from the platform:
  - `sandbox-exec` (macOS): an SBPL profile denying `file-read-data` and writes
    under `/Users`, `/Volumes`, `/private/tmp`. Deny content reads, not all reads:
    Codex canonicalizes CODEX_HOME at start and aborts if it cannot stat parent
    directories. Local services are closed too: every unix socket but the resolver's,
    every Mach service but the four Codex needs (preferences, certificate trust;
    `SBPL_MACH_SERVICES`), preference reads through them, Apple events and app
    launches. A new CLI version that fails at start inside the sandbox but not
    outside it usually wants one more Mach service: remove one service at a time
    from a wider list to find it, and deny what it would expose.
  - `bwrap` (Linux): the host tree read-only, an empty tmpfs over each deny root
    (`/home`, `/root`, `/mnt`, `/media`, `/nas`, `/srv`, `/tmp`, `/var/tmp`, `/run`;
    a file root such as a service socket is covered by `/dev/null`), `allow_read`
    and the resolver bound back read-only, the run directory bound read-write last,
    private `/dev`, `/proc`, PID, IPC and UTS namespaces; the network is shared.
    Add any other data tree a machine has (a NAS mount, a data disk, a private
    folder under `/opt`) to that host's `deny_roots`.

  HOME, TMPDIR and CODEX_HOME live in the run directory; the only credential is the
  gateway key (or a copied native `auth.json`).
- One config for several machines: `hosts.<name>` holds what differs (`scratch_root`,
  `results_dir`, `claude_bin`, `codex_bin`, `gateway.token_command`, `isolation`,
  `implement.test_python`). The entry whose name matches the short hostname
  (case-insensitive) is merged over the top level, a nested object one level deep;
  `--host <name>` picks an entry explicitly and fails if it is not declared. A host
  cannot set `text`. `check-isolation` prints the host and sandbox it used.
- Claude candidates run with `--restricted --tools Read,Glob,Grep
  --strict-mcp-config`: no user settings, global CLAUDE.md or memory, file tools
  confined to the snapshot. `--restricted` also skips project instruction
  discovery, so the snapshot's instructions file is passed explicitly.
- Pre-launch check (every run): no forge/vault/cloud/routing credentials in the
  environment, no leak marker in the run directory or prompt, and for Codex a real
  sandbox probe (a file outside must be unreadable, the snapshot readable). Any
  failure records the run invalid without launching. `check-isolation --plant`
  must fail — that is the control proving the check can fail.
- Implementation runs need write tools, so both runtimes run inside the sandbox:
  Claude with `--tools Read,Glob,Grep,Edit,Write,Bash --dangerously-skip-permissions`,
  its own `CLAUDE_CONFIG_DIR` and `CLAUDE_CODE_TMPDIR` in the run directory, and
  therefore only through the gateway. `isolation.allow_read` opens the Claude
  install and a dependency-only test venv (`implement.test_python`); never an
  editable install of the repository, which would expose the real tree. The
  pre-launch check also starts the test interpreter inside the sandbox.
- Hidden tests are copied in only after the candidate stops, then run in the same
  sandbox with `PYTHONPATH` set to the snapshot. The diff is captured first.
- Judges see the prompt, trajectory and answer, never the model name.

## Calibration gate

`run` and `adopt` launch nothing until every selected case is calibrated in its
current state. Each case has a digest over every file of its directory and
`common.json`; `calibrate` writes `results_dir/calibrations/judges-<case>-<key>.json`,
keyed by that digest, the configured judges (id, runtime, model, effort, client) and
the text digest, and `calibrate-tests` writes `tests-<case>-<digest>.json`. A changed
judge or text therefore needs a new `calibrate`. A run needs a passing
judges record (both judges fail the negative and pass the positive; a case with no
positive fails) and, for an implementation case, a passing tests record (bare fails,
reference passes, every alternative fails only excused tests, `lint-case` has no
error). Any edit to a case file, a hidden test or the shared rubric changes the
digest, so recalibrate after it. The refusal names the case, its digest and the
command; `run --dry-run` lists the gaps without refusing. There is no bypass: a case
that cannot be calibrated is fixed or dropped. Each ledger row records the
`case_digest` it ran on.

`lint-case --case X` runs the case checks on their own (no model call; an
implementation case reads its snapshot from the repository). It exits 1 on an error.

## Running

- Smoke first: one cheap effort per client path (native Claude, gateway Claude,
  Codex) in both `solo` and `review`, then `judge` and `report`. This catches
  launch failures before they cost a matrix.
- `run` records one terminal line per run in `runs.jsonl` and skips runs already
  valid, so rerunning the same command resumes. A run is valid only when the
  client's own records prove the requested model and effort ran, every stage
  finished, the answer is non-empty, usage is present and priced.
- Cost and disk: each snapshot is a full checkout and each fresh CODEX_HOME
  unpacks ~90 MB; the runner deletes both when a run ends. Watch free disk anyway.
- Monitor long batches on a fixed cadence (a session cron works): valid/invalid
  counts from the ledger, spend, longest candidate process vs the timeout, output
  freshness per in-flight run, runner alive, free disk. Do not kill processes on
  suspicion; report the evidence.
- Codex candidates may spawn subagents; each writes its own rollout. The runner
  bills every rollout and judges effort by the main thread only. After any change
  to usage accounting, `recompute --batch <b>` re-derives cost and validity from
  the saved rollouts. It covers planning batches; an implementation batch is
  refused untouched, since its cost includes the shared plan and its validity the
  hidden tests.
- Quota or crashes mid-batch: rerun `run` (valid runs are skipped), then
  `recompute`, `judge` (skips done judgments), `report`. A batch runs on one text:
  after the prompts change, even by a word, start a new batch.

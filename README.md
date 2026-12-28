# Skills

Agent skills from my engineering work, for Claude Code and Codex.

Two skills learn from your own session history, on your own computer, to help
you work better with Claude Code: `agent-eval` finds which model and thinking
effort avoid the mistakes your agents actually made, and `questionnaire-review`
turns the way you answer your agents into rules they follow. `i-have-ocd`
keeps the current task focused. Consequential findings retain
a responsible owner, and the human sees only unresolved decisions.
[`massive-bug-miner`](#massive-bug-miner) follows a user through a real task,
records points of friction and prepares evidence-backed issues for approval.

The plugin has no server, account or telemetry. You choose the model provider,
the product you test and the tracker for approved issues.
[See the data each step uses](#what-it-reads-and-where-it-sends-data).

## Install

Claude Code:

```
/plugin marketplace add luoy2/skills
/plugin install luoy2-skills@luoy2
```

Codex and other agents:

```
npx skills@1.7.0 add luoy2/skills
```

## Where it works

`agent-eval` and `questionnaire-review` run on your own computer, in Claude Code
or Codex. They read your local session logs and run the `claude` and `codex` command-line tools, so they
don't work in claude.ai chat or Cowork: the skills load there but can reach
neither. agent-eval's model runs also need a sandbox: `sandbox-exec` on macOS or
`bwrap` (bubblewrap) on Linux.
[What each step reads and sends](#what-it-reads-and-where-it-sends-data) is
listed below.

## agent-eval

Public benchmarks don't tell you whether a model will avoid the mistakes your
own agents already make. `agent-eval` builds an eval from those mistakes: every
case is a real moment when you corrected an agent. A candidate model gets the
same instruction, the same facts and the repository as it was then, and is
scored on whether it avoids the mistake. Use it to choose a model and thinking
effort for a role, to test whether a review step or a new `AGENTS.md` actually
helps, and as a regression baseline when a new model ships.

How it works:

1. **Mine corrections.** Every message you typed after an agent turn is
   extracted from your Claude Code and Codex session logs, and a small, cheap
   model (Claude Haiku by default) labels each one: a correction or not, what
   kind of mistake, a one-line summary. No keyword list decides, because people
   often correct an agent with a pointed question. The agent keeps judgment
   errors (wrong root cause, skipped verification, waiting instead of acting,
   scope creep), and you pick 3–5 of different kinds on a generated page.
2. **Write each case.** Your verbatim messages, a neutral statement of the facts
   the agent knew, the commit it was working on (recovered from the checkout's
   reflog, not guessed from time), and a two-level **Trap**: `direction` (the
   right way) and `pass` (done right). Add yes/no rubric items, each naming its
   evidence, and leak markers: strings from the later fix that must not appear
   anywhere the candidate can read.
3. **Review the cases.** An annotatable page shows each case exactly as the
   candidate will see it; you mark every item agree / change / drop.
4. **Isolate and calibrate.** Each run gets a fresh one-commit snapshot with no
   later history, no credentials and no memory files. Codex runs inside
   `sandbox-exec` on macOS or `bwrap` on Linux: outside the run's own folder it
   cannot read files under the config's `deny_roots` (by default `/Users`,
   `/Volumes` and `/private/tmp` on macOS; `/home`, `/tmp`, `/run` and the other
   user-data and mount trees on Linux) or write anywhere but the system temp
   folders. It can still use the network.
   A planning Claude run gets read-only tools on the snapshot. Implementation
   runs turn off the candidate's permission prompts so it can edit the snapshot
   (Claude `--dangerously-skip-permissions`, Codex `danger-full-access`); they
   always run inside that sandbox, and the kit refuses to start a
   write-capable Claude that isn't. Both judges (from different vendors) must
   fail the original wrong answer and pass the answer you accepted before any
   model is scored. An implementation case's hidden tests must also accept at
   least one other reasonable implementation, and must not assert wording or
   names the candidate is never shown (`lint-case`). The kit refuses to run a
   case whose current files have not passed these checks.
5. **Run the matrix.** Planning cases score an answer plus a delivery plan.
   Implementation cases let the candidate edit code, then score it with the
   real fix's own tests, placed only after the candidate stops. Delivery modes:
   `solo`, `review` (a fixed reviewer, then revision), `adopt` (forced adoption
   of the review), and for implementation `direct`, `split-<planner>` (one
   shared plan per case) and `given-plan`.
6. **Report with cost.** Both judges must agree for a pass; disagreements go to
   you. Each run's list-price cost covers the whole chain, including the
   reviewer and any subagents the candidate spawned.

To measure an instruction change, set `overlay_dir`: the same cases rerun with
your new `AGENTS.md` or SOP files laid over the old snapshots. Every prompt,
report and page string comes from one text table; to run in another language,
name a translated table as `text` in the config.

Requirements: macOS (`sandbox-exec`) or Linux with bubblewrap (`bwrap`), [uv](https://docs.astral.sh/uv/), the
`claude` and `codex` CLIs with native logins, or your own
OpenAI/Anthropic-compatible gateway. Start with
`skills/engineering/agent-eval/SKILL.md`; the agent walks you through scoping,
case writing and the run.

## questionnaire-review

Claude Code agents ask you to decide through multiple-choice questionnaires,
with one option marked recommended. Each time you pick something else, the
agent's default judgment and yours differed, and those differences are not
random: they cluster by what the recommendation does and by theme.
`questionnaire-review` finds them in your session logs every two weeks and turns
the recurring ones into rules you accept one by one.

How it works:

1. **Extract.** Every questionnaire and your answer come out of
   `~/.claude/projects`: the options, which one was recommended, what you chose
   or wrote instead, and how long you took to answer.
2. **Label.** A small model (Claude Haiku by default) labels what each
   recommended option does (act now, defer, keep the old path, hand you a manual
   step, file a ticket, split the work, …) and, for an override, what you chose
   and what the difference is about. The counting stays in the script.
3. **Read and audit.** The agent reads every override and every answer you wrote
   yourself, groups them into themes, and checks each theme against your
   project's rules: covered, partly covered or missing, with file:line.
4. **Report.** A page shows acceptance overall and by recommended action, the
   themes with dated examples, and the change since the previous round's rules.
5. **Decide.** One question per candidate rule. Accepted rules go into your
   project's rules in one PR; declined ones are recorded so the next round skips
   them.
6. **Enforce.** The first round adds a short checklist and a PreToolUse hook:
   before each questionnaire is shown, the agent gets the checklist back and
   rewrites its question against it. The hook is registered in the project's
   `.claude/settings.json`, so every checkout, machine and cloud session gets it.

Raw rows and quotes are stored only on your machine; the classifier call sends
excerpts to Anthropic (see below), and the PR carries counts and rule text.

Requirements: Claude Code, Python 3.11+ or [uv](https://docs.astral.sh/uv/),
`node`, and the `claude` CLI for the classifier. Start with
`skills/engineering/questionnaire-review/SKILL.md`.

## i-have-ocd

Keep the current task moving without making the human manage engineering
ownership. Each session has its own main line. Consequential findings keep a
responsible owner and a durable record; existing work is linked rather than
queued again. Responsibility, delivery, human decisions and completion have
separate states. A handoff or an ACK never answers a human question.

An explicitly requested review presents every pending decision across all
lanes at once. Answers and resume do not start another review. A real “later”
answer has an event-based reopening condition. Urgent risks are raised immediately.
Routine replies carry no global backlog count.

The standard-library helper keeps one SQLite store per project on this machine,
shared by its sessions and worktrees. It reads no logs and sends nothing.
Markdown is a read-only generated view. Format 1 stores require an explicit,
mapped migration with history and a SQLite backup. This release supports only
the local backend; shared backend requests return an unsupported error.
Start with `skills/engineering/i-have-ocd/SKILL.md`.

## massive-bug-miner

In Claude Code, run `/luoy2-skills:massive-bug-miner` with the plugin installed.
A standalone personal installation uses `/massive-bug-miner`. In Codex, invoke
`$massive-bug-miner`. Give the agent a goal and an authorized environment.

Here is a Claude Code example for a preview site.

> `/luoy2-skills:massive-bug-miner` Try our preview as an editor returning to a
> saved document. Only edit a disposable draft. Record what gets in the way,
> investigate it and show me the proposed issues before filing.

The coordinator fills in the brief from context. The short intake borrows
the recommendation-first approach from [Grill Me](https://github.com/mattpocock/skills/tree/main/skills/productivity/grill-me).
It has no plugin dependency. Expect zero to two questions, with at most one
follow-up if the first answers change the task. An existing report goes straight
to investigation. Suggestions never grant permission to write data.

An operator gets a neutral brief and a short guide to visible controls.
Keep past findings private until each operator has finished. The first HTML
table plays a silent clip for each finding. A separate investigator checks
what happened, groups related findings, and prepares Markdown issues with
sources and acceptance criteria.

For a release regression, two independent operators try every scoped action.
The coordinator keeps the baseline private until both finish. The regression
table pairs their observations and labels on-site, replay and fixture evidence.
The [publisher](skills/engineering/massive-bug-miner/references/verified-delivery.md)
checks the run, date, environment, build, expected rows and recording identities.
It decodes the clips, opens the table offline, plays each row and checks its
keyframe against the reviewed interval. The portable table and its verification
receipt stay local. Publication needs Node 18+, playwright-core and Chrome
or Chromium in addition to the video tools.

A separate picture edition for phone readers is available on request. It has no video: for each finding it shows
one to three pictures from the recording, the tester's words, the effect, the
cause and the draft issue, in one HTML file below 8 MB. The recording stays on
your computer, and the report names its file and second. It ends with one
approval that lists the issues and the tracker. Only what you approve is opened,
and nothing without a named tracker. The local renderer checks the read-back
against the drafts you were shown and adds links without rewriting the original
report. If the [Musagetes](https://github.com/luoy2/musagetes) inbox is connected,
the agent can send an approved copy there with your permission. Otherwise it asks in the chat.
[See an example](examples/massive-bug-miner/phone-report.html), with an invented product.

The agent answers in your language. Report labels exist in English and Chinese and
follow the findings. A [recording guide](skills/engineering/massive-bug-miner/references/recording.md)
and a small script film the browser with Playwright's command line; other
recorders work too. Your agent provides the authorized tracker connection.
Rendering clips and pictures requires Python 3.9+, ffmpeg with libx264 and ffprobe. The review step also works from a previously
generated report. Keep real recordings and project profiles outside this repository.
Start with the [skill](skills/engineering/massive-bug-miner/SKILL.md) or its
[worked example](skills/engineering/massive-bug-miner/references/report-example.md).

## What it reads and where it sends data

Your session logs stay on your computer, and nothing goes to me: the plugin has
no server, account or telemetry. A step that calls an AI model puts only what
its row lists into the prompt, and sends it only to the model you chose for that
step, through your own `claude` or `codex` login. Those providers handle it
under their own terms, as they do your other prompts.

agent-eval can also send its model calls through a gateway. It is off unless
your config sets `gateway`, and it is meant for a model proxy you run or use
yourself, for example when you reach some models only through one. The plugin
never supplies a gateway address.

Each step reads and writes only what its row says. A step that isn't listed
reads only the files you pass it and sends nothing.

### massive-bug-miner

| Step | Reads | Sends, and to whom | Writes |
| --- | --- | --- | --- |
| Trial and investigation | The scoped brief, authorized product screens, recordings and relevant technical evidence | Browser actions go to the product. The host agent processes the evidence you provide with your chosen model | Local ledgers, timelines, videos and screenshots |
| `film.py` | The page you name, through `playwright-cli` and a fresh browser profile | Browser actions go to the product | A video, one picture and one line for each action, typed text included, in the folder you name |
| Prompt checks, evaluation and report generation | Local briefs, test data, reviewed recordings, investigation and issue responses | Nothing from the helper scripts | Local HTML with embedded video or pictures, playback receipts, the list of issues offered for approval, Markdown drafts and evaluation data |
| Asking for the approval | The phone report | With permission, the agent sends a copy to a connected Musagetes inbox. Otherwise nothing leaves the conversation | Nothing |
| Issue filing | Approved drafts and tracker metadata | The agent queries the chosen tracker and sends approved issue text or comments | Tracker entries, local read-back and an updated report |

### questionnaire-review

| Step | Reads | Sends, and to whom | Writes |
| --- | --- | --- | --- |
| `questionnaires.py extract` | Claude Code session logs: `~/.claude/projects/**/*.jsonl`, or the folder given as `--projects` | Nothing | One row per question (the question, its options, your answer, timestamps) to the `--out` file |
| `questionnaires.py classify` | Those rows | Anthropic, through `claude -p` with no tools (default model Claude Haiku), 25 questions per call: each question (first 600 characters), its options, which one was recommended, your answer (first 600 characters) and whether you took the recommendation | Labels to the `--labels` file |
| `questionnaires.py stats`, `leads` | Rows and labels | Nothing | Standard output; `leads` replaces secret-shaped strings with `[redacted]` |
| `decision-check.mjs` hook | The questionnaire Claude Code is about to show (the hook's input) and your checklist file | Nothing over the network. The denial returns the checklist to Claude, so its text becomes part of that conversation | A marker holding a timestamp and the tool call id in the system temp folder (`DECISION_CHECK_STATE_DIR` changes it); the retry removes it |

The hook runs only in a project where you copied it and registered it in
`.claude/settings.json`
([setup](skills/engineering/questionnaire-review/references/setup.md));
installing the plugin doesn't register it.

### agent-eval

| Step | Reads | Sends, and to whom | Writes |
| --- | --- | --- | --- |
| `mine_corrections.py extract` | Logs of the Claude Code projects named with `--claude-project`; with `--codex-home`, Codex sessions (`<codex-home>/sessions/**/rollout-*.jsonl`) whose working directory starts with `--codex-cwd` | Nothing | Each message you typed after an agent turn (first 4,000 characters), the end of that agent turn (last 1,500) and your previous message (first 600), to the `--out` file |
| `mine_corrections.py classify` | Those messages | The classifier you pick, 20 messages per call: Anthropic through `claude -p` with no tools (default, Claude Haiku), or OpenAI through `codex exec` in read-only mode (`--classifier codex:<model>`). Per message: your text (first 1,500 characters), the end of the agent turn (last 1,200) and your previous message (first 600) | Labels to the `--labels` file |
| `find_snapshot.py` | A checkout's git reflog | Nothing | Standard output |
| `picker_page.py`, `review_page.py` | Candidate and case files | Nothing. The pages they write load the IBM Plex fonts from Google Fonts when you open them | An HTML page |
| `evalkit.py run`, `adopt`, `judge`, `calibrate` | The config, the cases, and your repository's tracked files at each case's commit (`git archive`) | The models in the config (candidates, reviewer, judges), through `claude` (Anthropic), `codex` (OpenAI) or, if you set one, your own gateway. A candidate gets the case prompt (the messages, facts and attachments written in the case) and reads files from the snapshot; the reviewer gets the case and the candidate's answer; a judge gets the case, its Trap and rubric and the answer, plus the diff and test results for an implementation case. Your gateway also gets the key that your `token_command` prints | Snapshots and each run's output under `scratch_root`; ledgers and reports under `results_dir` |
| `evalkit.py check-isolation`, `calibrate-tests`, `lint-case`, `recompute`, `report`, `text` | The config, cases, snapshots and results | Nothing | Files under `scratch_root` and `results_dir`, reports |

A Codex model and an implementation run start with a minimal environment:
`PATH`, your gateway key if you use one, and `HOME` and `TMPDIR` inside the
run's folder. A
Claude planning run or Claude judge keeps your environment minus
`ANTHROPIC_API_KEY` and the variables that start with the config's
`forbidden_env_prefixes` (by default `GH_`, `GITHUB_`, `OP_`, `AWS_` and
`SSH_AUTH_SOCK`), so it can use your `claude` login. `uv` downloads Python 3.11
or later if your machine has none; the scripts import only the standard library.

## Privacy and support

[Privacy policy](https://github.com/luoy2/skills/blob/main/PRIVACY.md). Questions and problems:
[GitHub issues](https://github.com/luoy2/skills/issues). Security problems:
[report privately](https://github.com/luoy2/skills/security/advisories/new).

## License

MIT

# Recorded trial, step by step

**What is delivered.** A table that plays offline and shows what the user wanted to do, what they saw, where they got stuck, and what that did to the rest of the task. Trial, investigation and decision are recorded separately and can be delivered one at a time, as far as permission goes.

| Role | Gets | Delivers |
| --- | --- | --- |
| Coordinator | business goal, environment, permissions, earlier feedback | frozen scope, brief, evaluation record, reports |
| Operator A | this round's brief and the guide to the controls | own film, timeline and what got in the way |
| Operator B | the same brief, in a separate session | a second film, timeline and observations, without hints |
| Investigator | the sealed observations and the technical records they may read | reproduction, limits of the evidence, finding by finding, and draft tickets |

## 0. Settle only what changes this round

The coordinator first sorts what is known, by the [opening rules of the brief](persona-brief.md). Usually zero to two questions, three at most. If the user gave goal, start and limits, go to step 1. With a finished trial table, start at step 8. Repeating the same scope uses the same brief; check only what changed. Questions and answers stay with the coordinator. The operator still gets only the seven fields and the neutral guide.

## 1. Who uses it, and for what

The coordinator chooses one end-to-end task with the [methodology](operator-methodology.md) and the [task matrix](operator-task-matrix.md). Fill in the [brief](persona-brief.md): user, product, habits from similar tools, goal, natural steps, authorised environment and active time. Add a guide to what can be done on the page, by visible control. Say which actions change data and where to stop.

Give each operator a fresh context and an isolated browser session. Default: five active minutes each. Do not let an operator load the whole skill. Hand over only the filled [operator prompt](operator-prompt.md), the guide and [how to film](recording.md). They do not inherit the coordinator's conversation, the last report, known problems, another operator's notes or the scoring. If there is no independent operator, keep the single record and arrange a separate session before you speak of reproduction.

## 2. Check that the prompt is general

Set `S` to the absolute folder of `SKILL.md` and work in this round's private folder. Prepare `brief.json` with the seven fields and the project's own words in `terms.json`, a nonempty array of strings: names of the product, competitors, fields and internal components. The list and the result are for the coordinator only.

```sh
umask 077
mkdir -p private
python3 "$S/scripts/check_operator_prompt.py" \
  --prompt "$S/references/operator-prompt.md" \
  --fixtures "$S/references/generality-fixtures.json" \
  --terms terms.json --brief brief.json --render private/operator.md \
  --output private/prompt-generality.json
```

The check wants all seven fields, no product words in the core prompt, at least three different tasks filled in as a test (data analysis, service forms, content editing), and nothing left unfilled. Give each operator only `private/operator.md` and the way to film. Read the result once before you send it: is the path natural, and does nothing hint at an answer? The brief may hold real words of the field. The scan cannot find every kind of overfitting.

## 3. Freeze scope and private baseline

- **Scope of the round.** Before the test, freeze the [run identity, evidence modes and operator labels](verified-delivery.md) and save `operator-scope.json` in [this format](acceptance-report.md). Each goal has a stable ID, action, visible result and source of evidence. Include open tasks from the last round. If one action must be checked in several environments, make one entry for each. After an interruption, keep the IDs.
- **Baseline for the method.** Merge what people found by hand and earlier independent observations into `private/baseline.json`. Remove duplicates by step, visible symptom and effect; keep source and conditions. Separate tested problems from suggestions and guesses. The operator never gets the baseline.
- **Run record.** Write down the deployed version, time and time zone, role, browser, permissions and how to undo. One folder of raw material per round and person. Restrict access. Avoid recording keys, sign-ins and personal data.

## 4. Use the product and film it all

1. In the isolated environment check the page, input, scrolling, dialogs, filming and replay; [here is how to film](recording.md). Preparation, sign-in, debugging, lost connections and idle time are not active time. Waiting for the page is part of the experience: keep what happens before and after it.
2. Film from before the first real action until the final state and any recovery. Follow the user's habits through the whole path. Use the time left for reasonable variants and ways back. Keep a timeline in step with the film. If needed, the investigator separately keeps redacted network, event and service logs and business receipts.
3. The operator keeps words, action, visible state, effect, start and end second and film in the [ledger format](operator-friction-schema.json). Nothing that was not experienced, no verdict of passed, no guess at a cause. Seal the raw record and edit only copies.
4. Compare the timeline with the picture and the film's length (`ffprobe`, see [filming](recording.md)) and confirm the required active time. If a film is too short, lost frames at a key action or never reached the result, test on and keep the earlier record. If one unbroken stretch was required, film a complete one again.

Use test devices chosen for this, separate browser profiles and environments you are allowed to use. Leave everyday sessions alone and clean up only what this round created. Film a few seconds first to check picture and time, then start the real film. Choose the browser for viewing the report as agreed for the task.

Start with test data that can be taken back; real environments are read-only. Writing, changing, undoing or affecting others needs permission. Respect permissions, confirmations and duplicate checks. A message on screen, a sent request, an accepted request and a finished business result are four things, each with its own evidence. When the state is unclear, look first and do not repeat the action. A rehearsal in isolation says only what happens there.

## 5. Independent reproduction, then seal

Important scenarios are repeated by B in a separate session from the same start. After every release A and B each go through the affected flows and the related regressions, with separate films. Neither sees the other's result before both have handed in. It counts as independently reproduced only when two reviewed films show the same action and the same symptom. If they differ, record the differences in version, time, role, input and picture.

Seal everyone's original film and notes. Keep a separate map of all sources of the same symptom. Technical evidence goes only to the investigator. A blocker may be recorded by itself; the steps after it still need to be checked in the environment that was agreed.

## 6. Evaluate, correct, repeat

Use this when there is a comparable baseline. Without one, keep the first record, review it against the frozen scope, and do not claim to cover all earlier problems. `baseline.json` has the form `{"frictions":[{"id":"baseline-001"}]}`; the real entries also keep symptom, source and conditions in private. In a private copy, add `baseline_id` to findings that match; leave it out for new ones. Keep the original format of the observations. For one operator omit the last argument.

```sh
MBM_TERMS_FILE=terms.json "$S/scripts/run_operator_evaluation.sh" private/baseline.json \
  private/a-eval.json private/evaluation private/b-eval.json
```

- When you tune the prompt, go through the merged baseline one by one. The aim: every confirmed finding is met, filmed and told from the user's side, with no special case in the core prompt. Record what is new, or why nothing is. Empty sets, matching categories, film paths and scores prove nothing by themselves.
- For a miss, first check whether the task got there, under the same conditions, with complete evidence. Put a way of observing that carries over into the general test, go back to step 2, and repeat in a new session. Do not put the known answer into the brief. If a symptom is gone in a new version, say so; there is no number to reach.
- Compare every entry of the frozen scope with what was really done and seen. Tasks without friction keep a reviewed `clean_checks` entry. Any gap is tested further: do not rename or remove it, and do not let a rehearsal stand in for the real site. If permission or access truly blocks it, tell the user separately and keep the last complete report.

## 7. Publish the verified table

Use [verified delivery](verified-delivery.md). Export a release regression as a separate table of observations, with both recordings for each case, the source and the limits of each observation. Never silently fill a missing online observation with a replay or fixture. The original finding-only table stays separate. Share only the verified files for the requested step. A picture-only companion requires a separate request.

Give the complete copy of the observations and the reviewed `operator-table.json` to the strict renderer, as in [recording and delivery](acceptance-report.md). Make a private preview first; keep sources, key frames, original films and screenshots. Check that everything is redacted. Check action, result, position, filters, original film and a narrow window. The publisher opens each clip offline and verifies its keyframe. Replace the official file only when every scenario is done and the evidence holds. One finding per row; no list of passes, no open tasks, no diagnosis, no advice. After sealing you may look at the [example](report-example.md).

## 8. Investigate, summarise, open tickets

For an investigation let another agent, the investigator, take over the sealed table, the material for reproduction and the version evidence they may read. Check and test hypotheses finding by finding as described in [investigation](investigation.md). Merge findings with the same root cause and the same delivery; tell apart what already has a ticket, what needs a new one, and what has a proven reason for none. A mere relation is not enough to merge. Deliver a table that plays the original clips, drafts and criteria for success, and ask for the decision: one approval that names the tickets.

Look for duplicates and create or amend only what was approved. Record each action, read link and text back, and make the version with the tickets entered. Change the product only with permission to fix. After the release go back to step 4: two operators each check the original task and the paths around it. It is solved when both independent films reach the result, the technical evidence agrees, and nothing else broke. If only the tickets were approved, stop once they are entered.

## 9. Observing over time, and stopping

A single round ends with its delivery. While observing, summarise every 4 active business hours. Merge repeated symptoms; keep first and latest evidence and the count; mark what changed; carry undecided items over. If a report is not complete when it is due, tell the user the progress separately and finish it. Do not send half a report.

Count the time in which the business could really be used. Sessions side by side count once: two people with 4 hours each are not 8 hours in a row. Every record keeps a stable number, first and last time seen, environment, count, latest evidence and decision. Report loss of important data, side effects that cannot be undone and the like at once, separately.

Pause when 8 active hours in a row, or the agreed two or three business days, bring no problem. A new problem, a lost connection, no usable business data, a blocked sign-in or a missed test breaks the count. A request, a related release, a changed dependency or a new symptom can start a new round.

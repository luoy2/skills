# Verify the table before delivery

The coordinator does this in a **private run folder**. Hand operators only the neutral brief, controls and recording instructions. This procedure applies equally in Claude Code and Codex. Keep the last complete edition until the new one passes.

## 1. Freeze the assignment

Before filming, write `scope.json`. Keep its SHA-256 with the assignment. Take the run ID, local business date, environment and deployed version from the request and the product. Give independent operators anonymous names. For a normal trial one name is enough. For a regression use exactly two.

```json
{
  "run": {"id":"drafts-r2","date":"2025-06-18","environment":"Preview","version":"v2"},
  "operators": ["A","B"],
  "cases": [
    {"id":"open","goal":"Return to the list and reopen the saved draft","source":"Preview","mode":"online"}
  ]
}
```

A release requires a fresh pair of isolated sessions and contexts. Give both people the same tasks and access without the expected symptoms. Each must reach **every** scoped step. Seal both films, timelines and raw ledgers before comparing them. If an active interval falls short or misses an action, record the rest in another independent session. Record the actual active times in the private log. A file hash can disprove independence but cannot establish it by itself.

Use one case per source and condition. Keep three evidence modes distinct.

| Mode | What the recording can show |
| --- | --- |
| `online` | A real visit to the named environment. The film's source must match the requested environment. |
| `replay` | Recorded inputs played back in isolation. |
| `fixture` | A controlled example in isolation. |

A recording of a historical **page** demonstrates what that page shows today. It cannot prove a past transition happened on screen. If the event did not occur, record the observed window and the exact limit. Keep an unreachable downstream step open in the private log. Do not use an unrelated clean check or count a replay as evidence of the online event. Do not cause a disruptive event to get a picture. If a required path is still blocked, report the obstacle separately. A separately scoped replay can accompany an online table.

## 2. Seal the inputs

Keep the operators' ledgers unchanged. Make one coordinator copy `candidate.json`. Retain every finding with a unique ID and map it privately to the raw ID. Add an exact copy of `run`, the frozen scope hash and a film register. Calculate hashes from the original bytes, for example with `shasum -a 256`. The timestamps below include the local UTC offset. Replace example hashes and times with measured ones.

```json
{
  "run": {"id":"drafts-r2","date":"2025-06-18","environment":"Preview","version":"v2"},
  "scope_sha256":"SHA256_OF_SCOPE",
  "films":[
    {"recording":"a.webm","sha256":"SHA256_OF_A","operator":"A","session":"session-a",
     "started_at":"2025-06-18T10:00:00+01:00","run_id":"drafts-r2","version":"v2","source":"Preview","mode":"online"},
    {"recording":"b.webm","sha256":"SHA256_OF_B","operator":"B","session":"session-b",
     "started_at":"2025-06-18T10:01:00+01:00","run_id":"drafts-r2","version":"v2","source":"Preview","mode":"online"}
  ],
  "frictions":[]
}
```

A film must stay under the evidence root. Redact it before sealing or use the reviewed crop. Never transfer credentials, complete recordings or private logs to a public repository. Keep original seconds when cropping. Review lead-in, action, outcome, wait and recovery in the actual clip. A positive review is a human or agent decision, never inferred from a decoder.

## 3. Choose the view

**Operator table.** Use the [finding-only view](acceptance-report.md) with the same `run` and a named `operator` on every row and clean check. Only findings become public rows. Every finding appears once. Clean observations stay private, including on a run with zero findings.

**Regression table.** Use `regression.json` after the two independent handovers. It uses the same template and player. Each case has a reviewed observation for **each** operator. Record what was visible and what it establishes, including any differences. Do not add a verdict column. Link the original finding IDs on the precise film interval containing them. Use an empty list if there was no friction. Add a separate row for an additional clip. Keep related observations adjacent. Reserve an actual finding-only table for any later investigation.

```json
{
  "run":{"id":"drafts-r2","date":"2025-06-18","environment":"Preview","version":"v2"},
  "title":"Reopening saved drafts",
  "rows":[
    {"id":"open-a","case":"open","operator":"A","source":"Preview","recording":"a.webm",
     "observation":"The list showed the saved title.","detail":"I returned from the editor and opened the first item.",
     "result":"I could continue from the saved text.","findings":[],"reviewed":true,"start":2,"focus":5,"end":8},
    {"id":"open-b","case":"open","operator":"B","source":"Preview","recording":"b.webm",
     "observation":"The new title appeared on returning to the list.","detail":"I opened it from the recent items.",
     "result":"The editor showed the saved text.","findings":[],"reviewed":true,"start":3,"focus":4,"end":9}
  ]
}
```

## 4. Publish and read back

Use Python 3.9+, ffmpeg with libx264, ffprobe, Node 18+, `playwright-core` in the working directory or `NODE_PATH`, and an installed Chrome. Supply `--browser /path/to/chromium` if needed. Use an existing installation or the host's approved setup. The publisher never downloads software or uses an everyday browser profile.

Count the expected rows independently from the sealed records. Use the agreed run and environment, not values inferred from the HTML. The commands below illustrate an observation table with two rows, a separate one-finding trial, and an investigation of that trial.

```sh
python3 "$S/scripts/publish_report.py" --kind regression \
  --run-id drafts-r2 --date 2025-06-18 --environment Preview --rows 2 \
  --scope scope.json --candidate candidate.json --view regression.json --output regression.html

python3 "$S/scripts/publish_report.py" --kind operator \
  --run-id edits-r1 --date 2025-06-17 --environment Preview --rows 1 \
  --scope edits-scope.json --candidate edits-candidate.json --view edits-table.json --output operator.html

python3 "$S/scripts/publish_report.py" --kind investigation \
  --run-id edits-r1 --date 2025-06-17 --environment Preview --rows 1 \
  --operator operator.html --review review.json --output investigation.html
```

For a filing read-back add `--receipts` and, if applicable, `--offer` to the investigation command and choose another output. Keep the original operator HTML and its matching `.verified.json` together.

The publisher validates the input identity, hashes, sources, scope, actors, row count and mappings, then encodes and fully decodes each unique clip. It opens the staged HTML **without its media directory or a network**, clicks every row, checks the bytes that reached the player, visible frames, duration and keyframe, and checks a phone viewport. The sidecar records the HTML hash, row keys, sources, offsets and clip hashes. Retain it privately. Its validity ends if the HTML changes. A failed check must not be bypassed by sending the staged file, an older run or a picture page.

Open the exact published file and check the heading, filters and visual legibility against the task. Send the verified light table as the main link. Full films and screenshots stay in private storage. Only add a picture edition if requested. Never send a report outside the authorised destination.

## If a release changes during a visit

Keep the frozen assignment and the first handovers. Save the release served at each navigation with its recording time. Give both operators fresh windows on the replacement version and the same neutral instructions for every affected case. Freeze this return visit before they begin. Link the two scope hashes in the private record. The second run needs its own ID, the same date, environment and operators, and an unchanged subset of the first cases.

If a film spans a switch, its version is the one at the start. Add a field such as `"release_changes":[{"at":42.7,"version":"v3"}]` to that film's entry in the coordinator copy. Keep clips on one side of the transition. Confirm the new version from the page actually served. If the version changes during the return, record that transition too. Both operators must have footage of each affected case on the same replacement release. List successive changes in recording order. If a switch cannot be placed, use separate stable recordings. The table assigns short version labels and lists the full identifiers under the trial details.

For one table, use the original regression command with the **combined** count in `--rows` and add `--repeat return/visit.json`. This example describes two extra rows. The three paths are relative to the folder containing the JSON. Use the two exact digests recorded at freezing.

```json
{
  "run_id":"drafts-r2-return", "rows":2,
  "previous_scope_sha256":"SHA256_OF_ORIGINAL_SCOPE",
  "scope_sha256":"SHA256_OF_RETURN_SCOPE",
  "scope":"scope.json", "candidate":"candidate.json", "view":"regression.json"
}
```

Both sets are checked independently. Each affected task retains both original observations and both new observations. The table identifies original footage after a switch separately. The receipt preserves the run and version of every row. Use the main title and explanation to cover the entire visit.

### When a later event becomes visible

If a relevant event first appears after the handover, give each operator the same neutral task again in a fresh session. Freeze the applicable subset against the original assignment before recording. A later event can happen without a release change. If the original film shows a switch, the first return must still match that replacement version. Keep the earlier window and its limits in the table. Describe when each observation was made. A later event cannot establish what was on screen earlier.

Add another `--repeat later/visit.json` in chronological order to the same command and count the additional rows in `--rows`. Each plan points to its own folder and uses the digest of the **original** scope for `previous_scope_sha256`. Each visit has a unique run ID. Cases, environment, operator labels and business date must still match. Sessions and recordings cannot be reused across visits. A single observation from one visit cannot complete a pair on another. The receipt preserves each run and the version attached to each clip.

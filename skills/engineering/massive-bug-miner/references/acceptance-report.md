# Operator report with in-table video

Use `assets/operator-table.html` and the strict renderer for the operator report, never a page
of your own ([report contract](report-contract.md)). The table contains only observed frictions. One click plays the
relevant clip directly under its row. Readers can filter by source, search,
sort, jump to the keyframe, expand the player and switch to the full recording.

For publication and paired regressions, begin with [verified delivery](verified-delivery.md).
The minimal examples below describe private rendering. The portable edition includes
only embedded, reviewed clips and no links to local screenshots or full recordings.

## 1. Fix the scope before testing

Write a separate `operator-scope.json`. Keep its original IDs through every
rerun. Include all required outcomes, including any carried over from an
earlier round. Use a separate case for each environment or distinct step
that needs evidence. An optional source pins a case to an environment.
Do not give historical findings, answers or evaluator notes to the operator.

```json
{
  "cases": [
    {"id":"save","goal":"Save a change and find the record again","source":"Preview"},
    {"id":"restore","goal":"Come back to the page and find the draft","source":"Preview"}
  ]
}
```

Keep a private work log. If a recording misses the action, only shows a nearby
page, loses the outcome, or stops before the task is complete, continue testing
in another authorized session. Do not replace a production case with isolated
evidence. A permission message can be a friction in its own right. It cannot
prove a downstream action that never ran. Escalate genuine access or safety
blocks separately and keep the last reviewed file intact.

## 2. Review footage and observations

Preserve the raw ledgers and recordings. A consolidated candidate follows
`operator-friction-schema.json`. Keep a private map to the raw IDs and times
when merging duplicates. For every observation, watch the lead-in, the action,
its visible outcome and recovery. Compare the final interval against the exact
cropped video. Redact headers, account numbers, tokens and other private data
in full recordings and screenshots before linking them. Keep audio out of
the evidence unless explicitly required and authorized.

Write `operator-table.json` after review. The view must include every candidate
ID once. The renderer requires `reviewed: true`, a source label, an explicit
keyframe and a playable range. Mark a row reviewed only after watching it.
Use short source names for environments. For multiple operators, add a short
anonymous `operator` label to each row. It is independently filterable and
does not change the frozen `source`. Never use personal account names. One finding may cover multiple declared cases only
when the same clip shows each required action. Use an empty `cases` list for
a discovery outside the original scope.

A completed check where no friction occurred belongs in `clean_checks` with a
reviewed video, interval, source and concrete observation. Such checks count
toward scope coverage and never appear as pass rows. A permission error,
missing setup, skipped action or failed recording never counts as clean.

```json
{
  "title": "Trial feedback",
  "badge": "Preview",
  "round": "Round 1",
  "period": "10:00–10:05",
  "subtitle": "Edit a record, leave, and find it again.",
  "details": [["User and goal", "A content editor with the habits of common document tools goes back to the list to find the change just saved."]],
  "rows": [
    {
      "id": "friction-001", "operator": "A", "area": "Managing content", "task": "Find the record again",
      "headline": "The list does not show my new title after saving",
      "impact": "I have to search again before I can go on editing.",
      "detail": "After the saved message is gone, the list still shows the old title. The new one appears only after another search.",
      "cases": ["save"], "source": "Preview", "reviewed": true,
      "start": 2, "focus": 4.5, "end": 7
    }
  ],
  "clean_checks": [
    {
      "id": "restore", "source": "Preview", "reviewed": true,
      "recording": "proofs/session.mp4", "start": 12, "focus": 16, "end": 19,
      "observation": "The draft opened again with the title and text it had before."
    }
  ]
}
```

The labels follow the language of the findings. `"lang": "en"` in this file, or `--lang`,
overrides that. `user_words` from the ledger go into the phone report as they were said,
beside a shorter `headline`: redact them in the consolidated copy if you must.

Use original video seconds for `start`, `focus` and `end`. Optional `crop` values
are even pixels in x, y, width, height order. `--crop-top N` excludes a header
from all embedded clips. It leaves the full recording intact. A matching ID
in a second run is only category overlap. Independent reproduction requires
its own operator, observations and reviewed recording.

## 3. Build privately and verify

Set `S` to the absolute directory containing `SKILL.md`. Use Python 3.9+, ffprobe and ffmpeg with libx264 from the folder holding the
recordings and ledgers. Supply `--evidence-root` when recordings live elsewhere.
Use `--brief` for optional metadata. Keep staged and released files in the
same directory so the relative media URLs continue to work.

```sh
python3 "$S/scripts/render_operator_report.py" \
  --scope operator-scope.json --candidate operator-findings.json \
  --view operator-table.json --output .reviewed-preview.html
```

If validation or encoding fails, repair the evidence or repeat the action.
Keep all cases and all observed findings. Do not disable validation, drop a
case, promote a partial run or show the recipient work yet to be performed.
Never use the final path for drafts.

Play every row in the staged file. Check the event, timestamps, legibility,
keyframe, seek, playback speed, full recording alignment, screenshot access,
source filters, keyboard controls, mobile playback and playback from a detached
copy. Every inline clip must remain usable without the recording directory
or a network connection. Publish from the reviewed inputs with `publish_report.py`. Retain its verification receipt alongside the table.

The notes summarize the represented user, product context, competitor habit,
goal, time window and environments. State any simulation boundary plainly.
Keep clean observations and technical findings out of the operator table. For an authorized investigation use [the separate review](investigation.md),
for a phone the [phone report](report-contract.md). Carry existing
frictions into the next review until the requester acts. Obtain approval
before opening issues or implementing product changes.

# Operator report with in-table video

本文件和 `assets/operator-table.html` 是唯一的 Operator 报告模板来源。生成和交付规则见[报告契约](report-contract.md)。不要用临时 HTML 摘要替代下面的卡点表。

Use `assets/operator-table.html` and the strict renderer for the operator report. The table contains only observed frictions. One click plays the
relevant clip directly under its row. Readers can filter by source, search,
sort, jump to the keyframe, expand the player and switch to the full recording.

## 1. Fix the scope before testing

Write a separate `operator-scope.json`. Keep its original IDs through every
rerun. Include all required outcomes, including any carried over from an
earlier round. Use a separate case for each environment or distinct step
that needs evidence. An optional source pins a case to an environment.
Do not give historical findings, answers or evaluator notes to the operator.

```json
{
  "cases": [
    {"id":"save","goal":"保存改动并重新找到记录","source":"预览站"},
    {"id":"restore","goal":"重新进入页面并找回草稿","source":"预览站"}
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
  "title": "试用反馈",
  "badge": "预览站",
  "round": "第 1 轮",
  "period": "10:00–10:05",
  "subtitle": "编辑一条记录，离开后再找回它。",
  "details": [["使用者与目标", "内容编辑按常用文档工具的习惯，回到列表查找刚保存的修改。"]],
  "rows": [
    {
      "id": "friction-001", "operator": "A", "area": "内容管理", "task": "找回记录",
      "headline": "保存后列表里没看到新标题",
      "impact": "我得重新搜索才能继续编辑。",
      "detail": "保存提示消失后，列表仍显示旧标题。重新搜索后才出现新标题。",
      "cases": ["save"], "source": "预览站", "reviewed": true,
      "start": 2, "focus": 4.5, "end": 7
    }
  ],
  "clean_checks": [
    {
      "id": "restore", "source": "预览站", "reviewed": true,
      "recording": "proofs/session.mp4", "start": 12, "focus": 16, "end": 19,
      "observation": "重新打开草稿，标题和正文保留了离开前的修改。"
    }
  ]
}
```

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
or a network connection. Publish by replacing the file only after this check.

The notes summarize the represented user, product context, competitor habit,
goal, time window and environments. State any simulation boundary plainly.
Keep clean observations and technical findings out of the operator table. For an authorized investigation use [the separate review](investigation.md). Carry existing
frictions into the next review until the requester acts. Obtain approval
before opening issues or implementing product changes.

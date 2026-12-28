# Report contract

The HTML reports of `massive-bug-miner` come from bundled offline templates. Every client uses the same files. Do not write a different page for a product, a page or an environment.

## Primary delivery

Use [verified delivery](verified-delivery.md) for all three video tables. Match the requested run, date, environment, release, scope and row count. Play each row in the offline browser before publishing. Name the verified HTML explicitly in the handoff. A phone edition is an optional companion only when requested.

## Report formats

| Report | For whom | Template | Script |
| --- | --- | --- | --- |
| **Operator report**: a table, one row per finding, with step, finding, effect, source and an inline clip. The clips are embedded and play offline. | reading and checking on a computer | `assets/operator-table.html` | `render_operator_report.py` |
| **Investigation report**: the same table with investigation, evidence and draft tickets added. | the same | the same, with `review.css` and `review.js` | `render_review.py` |
| **Regression report** with two independent films for each scoped action and explicit evidence sources | comparing observations after a release | `assets/operator-table.html` | `publish_report.py --kind regression` |
| **Phone report**: no video. For each finding one to three pictures, the tester's words, the effect, the cause and the draft ticket; at the end one approval. | reading on a phone, sending, approving | `assets/phone-report.html` | `render_phone_report.py` |

The words that the scripts add themselves stand once, in `assets/labels.json`, one line per label with every language in it. For another language, add a column.

## Private rendering and optional phone copy

`S` is the skill folder. `--help` has the last word on parameters.

```sh
python3 "$S/scripts/render_operator_report.py" \
  --scope operator-scope.json --candidate operator-findings.json \
  --view operator-table.json --output operator-report.html

python3 "$S/scripts/render_review.py" \
  --operator operator-report.html --review review.json --output investigation-report.html

python3 "$S/scripts/render_phone_report.py" \
  --operator operator-report.html --review review.json --output phone-report.html
```

Use these renderers for private inspection and draft export. Use the [publisher](verified-delivery.md) for the delivered operator, regression and investigation tables. Keep the original operator hash when handing it to the investigator.

## The phone report

- It is made from the sealed operator report, so its pictures are frames of the reviewed clips and keep their privacy crop. The page stays below 8 MB; pictures are made smaller until it fits.
- The recording stays on the computer. Under the pictures stand its file and second.
- Without more information it shows the key frame, `focus`. If one picture does not tell it, or a desktop screen is too small to read on a phone, name up to three in the finding in `review.json`: `"stills": [131.4, {"at": 137, "crop": [640, 0, 640, 420]}]`. Seconds are those of the recording and lie within the clip; a crop is x, y, width, height in pixels of the clip.
- `"tracker"` in `review.json` names where the tickets go, as the address of the repository or project, for example `https://github.com/example/notes`. Without it the page says that no ticket can be opened, and has no approval.
- Everything that goes into a ticket stands open on the page; only evidence of findings without a ticket is folded.
- `--title` gives the page its outcome as one sentence. Without `--review` the page shows only findings, after step 2.
- Beside the page the script writes `phone-report.offer.json` with the tracker, the words of the approval, and title and text hash of every ticket. Keep it: `--offer` compares it when the opened tickets are entered.

Open the page at phone and desktop width, in light and dark. Look at every picture: does it show what the words say, and nothing private? Share only with permission and include the verified table link.

## Not a replacement

A short summary may point to a report but not replace it. Not acceptable as a delivery:

- a hand-made page with a title, some numbers and a list
- a table without `reportData` and `videoData`
- an operator or investigation report with screenshots or external video links instead of inline clips
- an operator report with technical findings, ticket states or a "passed" column

If the host cannot run the scripts, keep the raw records and say what blocks you. Before delivery check at least that the file opens offline, that the number of rows matches the reviewed data, that every row plays, and that the investigation still uses the same table.

# From a finding to a ticket

## Handover and investigation

The operator hands over the original film, the timeline and their own observations. The coordinator seals the raw record and keeps the map between numbers before and after merging. The investigator gets the reviewed HTML, version, permissions and the technical evidence needed, and does not rewrite the user's words. An older report from the user can be taken over directly. First check which version and time the material belongs to; test again only within the permission given.

1. Play each row: what led to it, the action, the result, the recovery. Pin down role, environment, data, version, input, business object, time zone and related times. Give the shortest path to reproduce it. Mark apart: reproduced independently by a second person, reproduced on purpose by the investigator, the same film replayed, and inferred from reading.
2. If an investigation skill is installed, call it the way this client does (`$investigate` in Codex, the registered command in Claude Code), its diagnosis only. Without it the steps below are enough. During the investigation do not change the product, write tickets or touch real business objects.
3. Line up what the user saw with the timeline of actions. From the interface event through request, response, background work and update to the business result that can be checked, find the first difference. Choose evidence by the real architecture and skip layers that do not exist. Name build, source file and line, test, log or event. One message on screen does not show that the work behind it was done.
4. Give the most likely explanation and one alternative. Make the smallest comparison with everything else equal, and record a counterexample or evidence that tells the two apart. Without technical evidence, keep to the behaviour that can be seen. If the test is complete and the cause still unknown, begin `analysis` with "Not known". Missing business steps must be tested further.
5. Look in the target project for open and recently closed tickets, related changes and deployment times. Point to an existing ticket for the same problem. A film older than the fix is only historical evidence. Do not reopen closed tickets on your own. Findings with the same cause, delivery and check can be merged. If one picture shows two problems, keep the mapping to the original row and treat them separately.
6. Give each row one destination. `proposal` names the draft ticket, `existing` a ticket that exists, `no_issue` the proven reason for none. To split a row, first give the two symptoms separate numbers in a working copy, and keep the link to the original row and clip. To merge, let several rows name the same draft. Without findings both lists are empty.

## Build the investigation table

The scripts only read local files and cannot write tickets. Work in the private run folder; `S` is the skill folder. This prints the hash of the original table, the stable IDs and the rows. Only tables made by this skill are read. For another format, first line up records and material as in [recording and delivery](acceptance-report.md) and rebuild the table in a copy; do not change the original evidence.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$S/scripts" python3 - <<'PY'
from pathlib import Path
from render_review import read_operator
report, _, sha = read_operator(Path("operator-report.html"))
print(sha)
for row in report["rows"]:
    print(row["key"], row["num"], row["headline"])
PY
```

Write `review.json`; there is a [complete example](report-example.md). `run` holds source, round, time and time zone, fit for the readers of the tickets. `version` holds build, environment, data and what was simulated. `tracker` is the address of the repository or project where tickets go; leave it out until the user has named one. `findings` match the `key`s of the trial table one to one, and may name `stills` for the [phone report](report-contract.md). Each draft has a short unique ID, a one-line title, steps, expected result, scope, and criteria that can really be checked: at least the main path and the most relevant error or recovery. If the project has its own ticket rules, line up fields and evidence with them first.

```sh
python3 "$S/scripts/render_review.py" --operator operator-report.html \
  --review review.json --output investigation-report.html --drafts drafts-v1
```

`--drafts` is optional and takes a new folder each time. `index.json` lists title, rows and text hash; the other files are the Markdown texts, one per ticket. Keep the HTML in the folder of the original table, so that the relative paths to films and screenshots hold. The script reuses only the data and embedded clips of the original table and puts them in the bundled template. Check row numbers, player, evidence, grouping of drafts, downloads and the narrow view.

Publish with [verified delivery](verified-delivery.md) using `--kind investigation`, the verified operator table and the same review JSON. Only add a phone copy on request. Ask for the approval described in the [contract](report-contract.md). Without permission the delivery ends here.

## After the approval

Confirm who approved, which tracker, which version of the drafts and which IDs. If only some were approved, handle only those. Check every text for its readers: remove local paths, sensitive identities, credentials, unrelated records and internal entry points. Do not put films, reports, logs or data that is not redacted in a public repository. If redaction, scope or criteria change, make the drafts again and ask again.

- Look for duplicates once more, and check the project's categories, permissions and rules. Create the tickets, or amend existing ones, one by one with the authorised tool. After a timeout look for the result by target, title and evidence before you try again. Adding old evidence to a ticket needs permission too.
- Read back project, number, link, type, labels, title, text and source of each ticket. Keep the approval and write `receipts.json`: `approved` is the list of approved draft IDs; each entry of `receipts` has `id`, the ticket number `key` as a string, the direct `url`, `title` and `body` as really read back, and `verified: true` once a person or tool has checked them. Use only links without tokens. Never fill in the draft where the read-back belongs.
- The script compares the approved IDs, titles and text hashes, ignoring only line breaks and blank space at the ends. With `--offer phone-report.offer.json` it also refuses a ticket or tracker that differs from what was offered for approval. Every approved ID needs exactly one receipt. Everything else stays a draft. An existing ticket is linked; if you commented on it, use the link of the comment.
- Make a new file, check every link, and keep the version that was approved. If a read-back differs, find the difference; do not open the ticket again. Work, release and closing after that follow their own permissions.

```sh
python3 "$S/scripts/render_review.py" --operator operator-report.html --review review.json \
  --receipts receipts.json --offer phone-report.offer.json --output filed-report.html
```

For the delivered filing version run the investigation publisher with the applicable read-back arguments. `render_phone_report.py` takes the same `--receipts` and `--offer`, and then shows what was opened in place of the approval.

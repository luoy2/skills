# Invented example: finding the title just saved

It only shows the format of the handover. In real use replace hash, IDs, times and evidence with those of this round's trial table. Real reports and films stay in the authorised private run folder. After sealing, the coordinator may look at earlier cases in `~/.local/state/massive-bug-miner/examples/` on this computer.

| What the user wanted | The user's words | What was seen | Effect | Original film |
| --- | --- | --- | --- | --- |
| Find the draft in the list | Where did the title go that I just changed? | It said saved. Back in the list the old title was there; after a reload the new one. | Has to stop and check whether the change was kept. | 2.00–7.00 s |

The investigator compares the list after saving with the list after a reload, and judges how far the evidence goes. The case matches the first row of the [example trial table](acceptance-report.md). Replace the placeholder hash with the value read as described in [investigation](investigation.md).

```json
{
  "operator_sha256": "REPLACE_WITH_OPERATOR_SHA256",
  "run": "Editing, round 1 · 2026-06-05 10:00–10:05 UTC · operator A",
  "version": "Preview v1.2 · temporary draft · nothing published",
  "tracker": "https://github.com/example/notes",
  "findings": [
    {
      "id": "friction-001",
      "reproduction": "Reproduced in the same preview version with another temporary draft: going back and reloading give different results.",
      "analysis": "Going straight back, the list keeps the title from before the save. After a reload it shows the saved one.",
      "evidence": "In comparison R2 the title in the save response and the title read after the reload agree. The list reused the old entry on the way back.",
      "limits": "Covers only the change of a title in this session. No content was seen to be lost.",
      "stills": [
        4.5,
        6.5
      ],
      "proposal": "A"
    }
  ],
  "proposals": [
    {
      "id": "A",
      "title": "Show the new title in the list after a successful save",
      "steps": [
        "Open your own temporary draft and change its title",
        "Save, go back to the list, then reload the list and compare"
      ],
      "expected": "Going straight back shows the same new title as a reload.",
      "scope": "Only the draft list and the editor of the current space.",
      "criteria": [
        "Change title one to two. After the saved message, list and detail show two without a reload.",
        "Simulate a failed save. The list still shows one, and the editor keeps the change that was not saved and lets you try again."
      ]
    }
  ]
}
```

If a ticket of the same project already tracks the symptom, replace `"proposal": "A"` with `"existing": "https://example.org/issues/42"` and delete drafts that are no longer used. If no ticket is needed, give the reason in `no_issue`. Keep film and analysis in both cases.

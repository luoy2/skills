"""Exercise the handoff from sealed observations to review and tracker read-back."""

import copy
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import render_review as review


def source():
    rows = []
    for num in (1, 2):
        rows.append(dict(key=f"f{num}", num=num, kind="s1", start=num + 0.1, end=num + 1,
                         task="找回记录", headline=f"改动 {num}", detail="旧标题",
                         impact="我得再找一遍", full="private/scene.mp4",
                         shots=["private/frame.jpg"]))
    page = {"title": "Editor", "lang": "zh", "rows": rows, "sources": {"s1": "预览"}}
    findings = [dict(id=row["key"], reproduction="定向重现", analysis="返回后旧标题仍在",
                     evidence="对照记录 R2", limits="同一会话", proposal="A") for row in rows]
    issue = dict(id="A", title="改名后同步标题", steps=["打开记录", "改名并保存"],
                 expected="显示新标题", scope="当前列表", criteria=["无须刷新即可看到新标题"])
    notes = dict(operator_sha256="d"*64, run="Preview · 12:00 UTC",
                 version="v1", findings=findings, proposals=[issue])
    return page, notes


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.page, self.data = source()

    def build(self, receipts=None):
        return review.assemble(copy.deepcopy(self.page), self.data, "d"*64, receipts)

    def receipt(self):
        ticket = self.build()["A"]
        return {"approved": ["A"], "receipts": [
            dict(id="A", url="https://example.org/issues/7", key="#7",
                 title=ticket["title"], body=ticket["body"].replace("\n", "\r\n")+"\n",
                 verified=True)]}

    def test_grouped_provenance_without_local_links(self):
        issue = self.build()["A"]
        self.assertEqual(issue["rows"], [1, 2])
        for value in ("Preview", "f1", "f2", "1.10", "2.10", "v1", "R2", "C1", "d"*64):
            self.assertIn(value, issue["body"])
        self.assertNotIn("private/", issue["body"])
        self.assertNotIn("receipt", issue)

    def test_example_uses_current_format(self):
        doc = (ROOT / "references/report-example.md").read_text(encoding="utf8")
        self.data = json.loads(re.search(r"```json\n(.*?)\n```", doc, re.S)[1])
        self.page["rows"] = [dict(self.page["rows"][0], key="friction-001")]
        self.data["operator_sha256"] = "d"*64
        self.assertEqual(self.build()["A"]["rows"], [1])

    def test_disposition_for_every_row(self):
        self.data["findings"][0].pop("proposal")
        self.data["findings"][1].pop("proposal")
        self.data["findings"][0]["existing"] = "https://example.org/issues/75#comment"
        self.data["findings"][1]["no_issue"] = "用户主动放弃"
        self.data["proposals"] = []
        self.assertEqual(self.build(), {})
        self.data["findings"][0]["no_issue"] = "a second decision"
        with self.assertRaises(ValueError):
            self.build()

    def test_reject_mismatched_source_unexplained_rows_or_criteria(self):
        for change in (
            lambda d: d.update(operator_sha256="e"*64),
            lambda d: d["findings"].pop(),
            lambda d: d["findings"].append(d["findings"][0]),
            lambda d: d["findings"][1].update(proposal="Z"),
            lambda d: d["findings"][1].update(analysis="待补测"),
            lambda d: d["proposals"][0].update(criteria=[]),
            lambda d: d["proposals"].append(dict(d["proposals"][0], id="unused")),
            lambda d: d["proposals"].append(dict(d["proposals"][0], id="../escape")),
        ):
            with self.subTest(change=change):
                self.page, self.data = source()
                change(self.data)
                with self.assertRaises(ValueError):
                    self.build()

    def test_ticket_speaks_the_language_of_the_report(self):
        chinese = self.build()["A"]["body"]
        self.assertIn("## 验收条件", chinese)
        self.assertIn("影响　我得再找一遍", chinese)
        self.page["lang"] = "en"
        english = self.build()["A"]["body"]
        self.assertIn("## Acceptance criteria", english)
        self.assertIn("Effect: ", english)
        self.assertNotIn("验收条件", english)

    def test_only_what_was_offered_in_the_named_tracker(self):
        self.data["tracker"] = "https://github.com/example/notes"
        receipts = self.receipt()
        receipts["receipts"][0]["url"] = "https://github.com/example/notes/issues/7"
        ticket = self.build()["A"]
        offer = {"tracker": self.data["tracker"], "tickets": [
            {k: ticket[k] for k in ("id", "title", "body_sha256")}]}
        check = lambda r, o: review.assemble(copy.deepcopy(self.page), self.data, "d"*64, r, o)
        self.assertEqual(check(receipts, offer)["A"]["receipt"]["key"], "#7")
        for change in (lambda o: o.update(tickets=[]),
                       lambda o: o.update(tracker="https://github.com/example/other"),
                       lambda o: o["tickets"][0].update(body_sha256="0"*64)):
            other = copy.deepcopy(offer)
            change(other)
            with self.assertRaises(ValueError):
                check(receipts, other)
        for link in ("https://github.com/example/notes-old/issues/7", "https://example.org/issues/7"):
            receipts["receipts"][0]["url"] = link
            with self.assertRaises(ValueError):
                check(receipts, offer)
        for home in ("https://github.com/example", "https://github.com/example/notes/issues", "notes"):
            self.data["tracker"] = home
            with self.assertRaises(ValueError):
                self.build()

    def test_no_friction_does_not_force_a_ticket(self):
        self.page["rows"].clear()
        self.data.update(findings=[], proposals=[])
        self.assertFalse(self.build())

    def test_partial_approval_retains_an_unfiled_draft(self):
        self.data["findings"][1]["proposal"] = "B"
        self.data["proposals"].append(dict(self.data["proposals"][0], id="B", title="第二项"))
        result = self.build(self.receipt())
        self.assertEqual(result["A"]["receipt"]["key"], "#7")
        self.assertNotIn("receipt", result["B"])

    def test_no_false_confirmation(self):
        for change in (
            lambda d: d.update(approved=[]),
            lambda d: d.update(approved=["B"]),
            lambda d: d.update(receipts=[]),
            lambda d: d["receipts"][0].update(title="another proposal"),
            lambda d: d["receipts"][0].update(body="another body"),
            lambda d: d["receipts"][0].update(verified=False),
            lambda d: d["receipts"][0].update(url="javascript:void(0)"),
            lambda d: d["receipts"][0].update(url="https://example.org/7?private=1"),
        ):
            receipts = self.receipt()
            change(receipts)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build(receipts)

    def test_export_is_fresh_and_is_the_verified_body(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)/"tickets"
            review.export(folder, self.build())
            meta = json.loads((folder/"index.json").read_text())
            self.assertEqual(meta[0]["body_sha256"], review.fingerprint((folder/"A.md").read_text()))
            with self.assertRaises(FileExistsError):
                review.export(folder, self.build())

    def test_refuse_replacing_operator_source(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"operator.html"
            path.write_text("original")
            with self.assertRaises(ValueError):
                review.build(SimpleNamespace(operator=path, output=path))
            self.assertEqual(path.read_text(), "original")


if __name__ == "__main__":
    unittest.main()

"""Regression tests for the operator report release checks. Runs entirely offline."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import render_operator_report as renderer
import render_review


class ReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.root = Path(cls.folder.name)
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x90:rate=25:duration=2",
                "-c:v",
                "libx264",
                str(cls.root / "sample.mp4"),
            ],
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        self.args = SimpleNamespace(
            scope=self.root / "scope.json",
            view=self.root / "view.json",
            candidate=self.root / "ledger.json",
            output=self.root / "feedback.html",
            evidence_root=None,
            brief=None,
            title=None,
            crop_top=0,
        )
        self.scope = {"cases": [{"id": "one", "goal": "恢复记录", "source": "预览"}]}
        self.item = {
            "id": "friction-001",
            "step": "继续编辑",
            "user_words": "新标题没有保留",
            "observed_state": "回到列表后是原来的标题。",
            "impact_on_task": "我得重新修改。",
            "recording": "sample.mp4",
            "start_seconds": 0.1,
            "end_seconds": 1.6,
            "screenshots": [],
        }
        self.ledger = {"frictions": [self.item]}
        self.row = {
            "id": "friction-001",
            "cases": ["one"],
            "focus": 0.7,
            "source": "预览",
            "reviewed": True,
        }
        self.view = {"rows": [self.row]}
        self.args.output.write_text("last complete edition")

    def render(self):
        for name, data in (
            ("scope", self.scope),
            ("candidate", self.ledger),
            ("view", self.view),
        ):
            getattr(self.args, name).write_text(json.dumps(data))
        renderer.build(self.args)
        return self.args.output.read_text()

    def blocked(self):
        with self.assertRaises((ValueError, KeyError, TypeError)):
            self.render()
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    def test_real_clip(self):
        doc = self.render()
        self.assertIn("新标题没有保留", doc)
        self.assertIn('"clip":"1"', doc)
        self.assertIn('id="film"', doc)
        self.assertIn("预览", doc)
        self.assertNotIn("待补测", doc)

    def test_investigation_keeps_original_clip_and_escapes_input(self):
        original = self.render()
        _, media, sha = render_review.read_operator(self.args.output)
        raw = {
            "operator_sha256": sha, "run": "Demo", "version": "test",
            "findings": [{"id": self.row["id"], "analysis": "</script><b>diagnosis</b>",
                          "reproduction": "two runs", "evidence": "local test",
                          "limits": "one user", "no_issue": "by design"}],
            "proposals": [],
        }
        args = SimpleNamespace(operator=self.args.output, review=self.root/"review.json",
                               output=self.root/"investigation.html", receipts=None, drafts=None)
        args.review.write_text(json.dumps(raw))
        render_review.build(args)
        self.assertEqual(args.operator.read_text(), original)
        page = args.output.read_text()
        self.assertIn(media["1"], page)
        self.assertNotIn("</script><b>diagnosis", page)
        with self.assertRaises(ValueError):
            render_review.read_operator(args.output)
        mutated = original.replace(media["1"], "dGVzdA==")
        args.operator.write_text(mutated)
        with self.assertRaises(ValueError):
            render_review.read_operator(args.operator)
        self.assertEqual(args.output.read_text(), page)

    def test_every_case_requires_observation(self):
        self.scope["cases"].append({"id": "two", "goal": "关闭内容后重新打开"})
        self.blocked()

    def test_deleted_row(self):
        self.view["rows"] = []
        self.blocked()

    def test_deleted_candidate_and_row(self):
        self.view["rows"] = []
        self.ledger["frictions"] = []
        self.blocked()

    def test_duplicate(self):
        self.view["rows"] *= 2
        self.blocked()

    def test_wrong_environment(self):
        self.row["source"] = "隔离"
        self.blocked()

    def test_legacy_status_rejected(self):
        for state in ("pending", "missing", "unreviewed", "seen"):
            with self.subTest(state=state):
                self.row["kind"] = state
                self.blocked()

    def test_positive_review_required(self):
        for flag in (None, False, "true", 1):
            with self.subTest(flag=flag):
                self.row["reviewed"] = flag
                self.blocked()

    def test_future_action_rejected(self):
        self.row["next"] = "重跑"
        self.blocked()

    def test_no_placeholder_in_notes_or_text(self):
        for value in ("待补测", "待 核 对", "待\u200b验证", "待补录", "TBD"):
            with self.subTest(value=value):
                self.view["details"] = [["说明", value]]
                self.blocked()
                self.view["details"] = []
                self.row["detail"] = value
                self.blocked()
                del self.row["detail"]

    def test_missing_movie(self):
        self.item["recording"] = "absent.mp4"
        self.blocked()

    def test_corrupt_recording_never_replaces_last_file(self):
        (self.root / "unreadable.mp4").write_bytes(b"invalid video")
        self.item["recording"] = "unreadable.mp4"
        with self.assertRaises(subprocess.CalledProcessError):
            self.render()
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    def test_missing_still(self):
        self.item["screenshots"] = ["missing.png"]
        self.blocked()

    def test_invalid_timing(self):
        for a, f, b in (
            (1, 1, 1),
            (0, 2, 2),
            (0, 1, 4),
            (0, -1, 1),
            (-1, 0, 1),
            (0, None, 1),
        ):
            with self.subTest(bounds=(a, f, b)):
                self.row.update(start=a, focus=f, end=b)
                self.blocked()

    def test_invalid_crop(self):
        self.row["crop"] = [50, 0, 140, 88]
        self.blocked()
        self.row["crop"] = [0, 0, 100, 88]
        self.args.crop_top = 12
        self.blocked()

    def test_clean_checks_stay_internal(self):
        self.scope["cases"].append({"id": "two", "goal": "退出"})
        self.view["clean_checks"] = [
            {
                "id": "two",
                "observation": "内部观察备注",
                "reviewed": True,
                "recording": "sample.mp4",
                "start": 0.2,
                "focus": 1.3,
                "end": 1.8,
                "source": "预览",
            }
        ]
        doc = self.render()
        self.assertNotIn("内部观察备注", doc)
        self.assertIn("新标题没有保留", doc)

    def test_unrecorded_clean_check(self):
        self.ledger["frictions"] = []
        self.view = {
            "rows": [],
            "clean_checks": [
                {
                    "id": "one",
                    "source": "预览",
                    "reviewed": True,
                    "observation": "没有卡点",
                    "start": 0,
                    "focus": 1,
                    "end": 2,
                }
            ],
        }
        self.blocked()

    def test_labels_follow_the_findings_or_the_choice(self):
        self.assertIn("<th scope=\"col\">卡点</th>", self.render())
        self.item.update(step="Edit", user_words="My title is gone", observed_state="The old title is back.",
                         impact_on_task="I have to type it again.")
        self.scope["cases"][0]["source"] = self.row["source"] = "Preview"
        doc = self.render()
        self.assertIn('<html lang="en">', doc)
        self.assertNotRegex(doc, "[\u4e00-\u9fff]")
        self.assertNotIn("{{", doc)
        self.view["lang"] = "zh"
        self.assertIn('<html lang="zh-CN">', self.render())
        self.args.lang = "en"
        self.assertIn('<html lang="en">', self.render())

    def test_table_made_before_the_labels_had_a_language(self):
        doc = self.render()
        data = json.loads(doc.split('<script id="reportData" type="application/json">')[1].split("</script>")[0])
        old = {k: v for k, v in data.items() if k not in ("lang", "labels")}
        self.args.output.write_text(doc.replace(renderer.safe_json(data), renderer.safe_json(old)))
        report, _, _ = render_review.read_operator(self.args.output)
        self.assertEqual(report["lang"], "zh")

    def test_text_safety(self):
        self.row["detail"] = "</script><b>测试</b>"
        doc = self.render()
        self.assertNotIn("</script><b>测试", doc)


if __name__ == "__main__":
    unittest.main()

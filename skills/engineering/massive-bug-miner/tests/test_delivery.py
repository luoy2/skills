"""Run the publication contract against two generated, silent, non-product films."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import delivery
import publish_report
from render_review import read_operator


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg and ffprobe needed")
class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.root = Path(cls.folder.name)
        for actor, colour in [("A", "green"), ("B", "yellow")]:
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            f"testsrc2=s=320x180:r=25:d=2,drawbox=color={colour}:w=20:h=20:t=fill",
                            "-c:v", "libx264", str(cls.root / (actor + ".mp4"))], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def write(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj), encoding="utf-8")
        return path

    def setUp(self):
        run = dict(id="second", date="2025-06-18", environment="Preview", version="v2")
        self.scope = dict(run=run.copy(), operators=["A", "B"], cases=[
            dict(id="open", goal="Reopen a draft", source="Preview", mode="online")])
        scope_file = self.write("scope.json", self.scope)
        films, rows = [], []
        for actor in ("A", "B"):
            movie = actor + ".mp4"
            films.append(dict(recording=movie, operator=actor, source="Preview",
                              started_at="2025-06-18T09:30:03+01:00", run_id="second", version="v2",
                              session=actor, mode="online", sha256=delivery.file_hash(self.root / movie)))
            rows.append(dict(id="open-" + actor, operator=actor, source="Preview", recording=movie,
                             case="open", start=.1, focus=.5, end=1.6, reviewed=True,
                             observation="The draft reopened", result="I continued editing",
                             detail="The list kept my change", findings=[]))
        self.candidate = dict(run=run.copy(), scope_sha256=delivery.file_hash(scope_file),
                              films=films, frictions=[])
        self.view = dict(run=run.copy(), title="Editing", rows=rows)
        self.args = SimpleNamespace(kind="regression", scope=scope_file,
                                    candidate=self.root / "notes.json", view=self.root / "table.json",
                                    output=self.root / "edition.html", browser=os.getenv("MINER_BROWSER"),
                                    title=None, brief=None, lang=None, crop_top=0, rows=2,
                                    date=run["date"], environment=run["environment"], run_id=run["id"],
                                    evidence_root=None, receipts=None, offer=None)
        self.args.output.write_text("last complete edition")

    def sync(self):
        self.write("notes.json", self.candidate)
        self.write("table.json", self.view)

    def reject(self):
        self.sync()
        with self.assertRaises((ValueError, KeyError, TypeError)):
            delivery.check_run(self.args)
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    def test_wrong_identity_count_or_scope(self):
        for field, wrong in [("date", "2025-06-19"), ("date", "yesterday"),
                             ("environment", "Other"), ("run_id", "old"), ("rows", 7)]:
            with self.subTest(field=field):
                with patch.object(self.args, field, wrong):
                    self.reject()
        for obj in [self.candidate, self.view]:
            with patch.dict(obj["run"], version="old"):
                self.reject()
        self.candidate["scope_sha256"] = "changed"
        self.reject()

    def test_two_labels_do_not_prove_independence(self):
        b = self.candidate["films"][1]
        with patch.dict(b, session="A"):
            self.reject()
        shutil.copyfile(self.root / "A.mp4", self.root / "copy.mp4")
        b.update(recording="copy.mp4", sha256=self.candidate["films"][0]["sha256"])
        self.view["rows"][1]["recording"] = "copy.mp4"
        self.reject()

    def test_absent_actor_or_evidence_drift(self):
        b = self.candidate["films"][1]
        for changes in [dict(mode="replay"), dict(mode="fixture"), dict(sha256="changed"),
                        dict(source="Elsewhere"), dict(operator="A"), dict(recording="../bad.mp4"),
                        dict(started_at="2025-06-17T09:30:03+01:00"), dict(started_at="2025-06-18"),
                        dict(run_id="older"), dict(version="v1")]:
            with self.subTest(changes=changes), patch.dict(b, changes):
                self.reject()
        self.view["rows"].pop()
        self.args.rows = 1
        self.reject()

    def test_every_actor_visits_each_case(self):
        other = dict(self.scope["cases"][0], id="again")
        self.scope["cases"].append(other)
        self.candidate["scope_sha256"] = delivery.file_hash(self.write("scope.json", self.scope))
        self.view["rows"][1]["case"] = "again"
        self.reject()

    def test_no_lost_or_misplaced_observations(self):
        fact = dict(id="f1", recording="A.mp4", start_seconds=.2, end_seconds=1.4)
        self.candidate["frictions"].append(fact)
        self.reject()
        with patch.dict(self.view["rows"][1], findings=["f1"]):
            self.reject()
        self.view["rows"][0]["findings"] = ["f1"]
        with patch.dict(fact, end_seconds=1.9):
            self.reject()
        self.sync()
        report, clips = delivery.check_run(self.args)
        self.assertTrue(report["regression"])
        self.assertEqual(len(clips), 2)
        self.assertEqual(report["rows"][0]["findings"], ["f1"])

    def test_replay_label_survives_packaging(self):
        self.scope["cases"][0]["mode"] = "replay"
        self.candidate["scope_sha256"] = delivery.file_hash(self.write("scope.json", self.scope))
        for film in self.candidate["films"]:
            film["mode"] = "replay"
        self.sync()
        report, _ = delivery.check_run(self.args)
        self.assertIn("Replay", report["sources"]["s1"])

    def test_browser_failure_cannot_publish(self):
        self.sync()
        original = subprocess.run

        def fail_browser(args, **kwargs):
            if args[0] == "node":
                raise subprocess.CalledProcessError(1, args)
            return original(args, **kwargs)

        with patch.object(subprocess, "run", fail_browser), self.assertRaises(subprocess.CalledProcessError):
            publish_report.publish(self.args)
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    @unittest.skipUnless(os.getenv("MINER_BROWSER"), "Set MINER_BROWSER for real offline playback")
    def test_same_length_video_swap_cannot_publish(self):
        self.sync()
        original = publish_report.write_report

        def swapped(report, clips, output):
            original(report, {"1": clips["2"], "2": clips["1"]}, output)

        with patch.object(publish_report, "write_report", swapped), self.assertRaises(subprocess.CalledProcessError):
            publish_report.publish(self.args)
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    @unittest.skipUnless(os.getenv("MINER_BROWSER"), "Set MINER_BROWSER for real offline playback")
    def test_finding_free_edition_does_not_leak_clean_checks(self):
        self.args.kind = "operator"
        self.args.rows = 0
        self.view["clean_checks"] = [dict(self.view["rows"][0], id="open", observation="Private proof")]
        self.view["rows"] = []
        self.sync()
        result = publish_report.publish(self.args)
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["clips"], 0)
        self.assertNotIn("Private proof", self.args.output.read_text())

    @unittest.skipUnless(os.getenv("MINER_BROWSER"), "Set MINER_BROWSER for real offline playback")
    def test_browser_regression_operator_and_investigation(self):
        self.sync()
        result = publish_report.publish(self.args)
        self.assertEqual(result["clips"], 2)
        self.assertIn("What we saw", self.args.output.read_text())
        with self.assertRaises(ValueError):
            read_operator(self.args.output)
        self.args.kind = "operator"
        self.args.rows = 1
        self.candidate["frictions"] = [
            dict(id="f1", recording="A.mp4", step="Save", user_words="It vanished",
                 impact_on_task="I had to start over", observed_state="An empty page",
                 start_seconds=.1, end_seconds=1.6)]
        self.view["rows"] = [dict(id="f1", operator="A", source="Preview", reviewed=True,
                                  cases=["open"], start=.1, end=1.6, focus=.5)]
        self.sync()
        receipt = publish_report.publish(self.args)
        self.args.kind = "investigation"
        self.args.operator = self.args.output
        self.args.output = self.root / "review.html"
        self.args.review = self.write("review.json", dict(
            run="Second", version="v2", operator_sha256=receipt["sha256"], proposals=[],
            findings=[dict(id="f1", analysis="A new list loaded", reproduction="Open the draft",
                           evidence="Film A", limits="One run", no_issue="Already replaced")]))
        evidence = publish_report.publish(self.args)
        self.assertEqual(evidence["rows"], receipt["rows"])
        self.args.operator.write_bytes(self.args.operator.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            publish_report.publish(self.args)


if __name__ == "__main__":
    unittest.main()

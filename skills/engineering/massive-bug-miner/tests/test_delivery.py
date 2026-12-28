"""Run the publication contract against generated, silent, non-product films."""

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
        for actor, colour in [("A", "green"), ("B", "yellow"), ("C", "blue"), ("D", "red"),
                              ("E", "orange"), ("F", "purple")]:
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

    def repeat(self):
        from copy import deepcopy
        self.sync()
        scope, next_input, view = deepcopy((self.scope, self.candidate, self.view))
        for data in scope, next_input, view:
            data["run"].update(id="third", version="v3")
        for f, row, name in zip(next_input["films"], view["rows"], ["C.mp4", "D.mp4"]):
            f.pop("release_changes", None)
            f.update(recording=name, run_id="third", version="v3", session=name,
                     sha256=delivery.file_hash(self.root / name), started_at="2025-06-18T11:00:00+01:00")
            row.update(recording=name)
        next_input["scope_sha256"] = delivery.file_hash(self.write("next.json", scope))
        self.args.repeat = self.write("repeat.json", dict(
            previous_scope_sha256=self.candidate["scope_sha256"], scope_sha256=next_input["scope_sha256"],
            scope="next.json", candidate="next-in.json", view="next-view.json", run_id="third", rows=2))
        self.args.rows = 4
        self.write("next-in.json", next_input)
        self.write("next-view.json", view)
        return scope, next_input, view

    def late_visit(self):
        from copy import deepcopy
        data = self.repeat()
        scope, notes, view = deepcopy(data)
        for item in (scope, notes, view):
            item["run"].update(id="fourth", version="v4")
        for i, (film, row) in enumerate(zip(notes["films"], view["rows"])):
            name = ("E.mp4", "F.mp4")[i]
            row["recording"] = name
            film.update(recording=name, run_id="fourth", version="v4", session=name,
                        sha256=delivery.file_hash(self.root / name), started_at="2025-06-18T12:00:00+01:00")
        notes["scope_sha256"] = delivery.file_hash(self.write("late.json", scope))
        self.write("late-in.json", notes)
        self.write("late-view.json", view)
        extra = self.write("later.json", dict(previous_scope_sha256=self.candidate["scope_sha256"],
                           scope_sha256=notes["scope_sha256"], scope="late.json", candidate="late-in.json",
                           view="late-view.json", run_id="fourth", rows=2))
        self.args.repeat = [self.args.repeat, extra]
        self.args.rows = 6
        return data, (scope, notes, view)

    def test_same_release_can_show_a_later_event_but_cannot_hide_a_switch(self):
        scope, data, view = self.repeat()
        for item in scope, data, view:
            item["run"]["version"] = "v2"
        for film in data["films"]:
            film["version"] = "v2"
        plan = json.loads(self.args.repeat.read_text())
        digest = delivery.file_hash(self.write("next.json", scope))
        self.write("repeat.json", dict(plan, scope_sha256=digest))
        self.write("next-in.json", dict(data, scope_sha256=digest))
        self.write("next-view.json", view)
        result, _ = publish_report.join(self.args)
        self.assertEqual(len(result["sources"]), 2)
        self.assertEqual({row["version"] for row in result["rows"]}, {"v2"})
        self.candidate["films"][0]["release_changes"] = [{"at": .03, "version": "v3"}]
        self.sync()
        with self.assertRaisesRegex(ValueError, "replacement"):
            publish_report.join(self.args)

    def test_returns_do_not_mix_singletons_across_visits(self):
        (_, first, _), (_, second, _) = self.late_visit()
        first["films"][0]["release_changes"] = [{"at": .03, "version": "v5"}]
        second["films"][1]["release_changes"] = [{"at": .03, "version": "v5"}]
        self.write("next-in.json", first)
        self.write("late-in.json", second)
        with self.assertRaisesRegex(ValueError, "both return observations"):
            publish_report.join(self.args)

    def test_later_observations_have_new_sessions_and_ordered_times(self):
        _, (_, notes, _) = self.late_visit()
        for change in (dict(session="A"), dict(session="D.mp4"),
                       dict(started_at="2025-06-18T10:30:00+01:00")):
            with self.subTest(change=change), patch.dict(notes["films"][0], change):
                self.write("late-in.json", notes)
                with self.assertRaisesRegex(ValueError, "reuse|must start"):
                    publish_report.join(self.args)
        self.args.repeat[1] = self.args.repeat[0]
        with self.assertRaisesRegex(ValueError, "own run"):
            publish_report.join(self.args)

    @unittest.skipUnless(os.getenv("MINER_BROWSER"), "Set MINER_BROWSER for real offline playback")
    def test_multiple_returns_appear_in_one_verified_table(self):
        self.late_visit()
        result = publish_report.publish(self.args)
        self.assertEqual(result["repeat"]["id"], "third")
        self.assertEqual([run["id"] for run in result["repeats"]], ["third", "fourth"])
        self.assertEqual([r["run_id"] for r in result["rows"]], ["second"]*2 + ["third"]*2 + ["fourth"]*2)
        self.assertEqual(len({r["key"] for r in result["rows"]}), 6)
        self.assertEqual(len({r["clip_sha256"] for r in result["rows"]}), 6)

    def test_switch_cannot_be_silently_published(self):
        self.candidate["films"][0]["release_changes"] = [{"at": .4, "version": "v3"}]
        self.reject()
        self.view["rows"][0]["recording"] = "./A.mp4"
        self.repeat()
        with self.assertRaisesRegex(ValueError, "straddle"):
            publish_report.publish(self.args)
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    def test_switched_case_cannot_be_excluded_from_the_repeat(self):
        self.candidate["films"][0]["release_changes"] = [{"at": .01, "version": "v3"}]
        self.repeat()
        self.scope["cases"].append(dict(self.scope["cases"][0], id="read", goal="Read changes"))
        sha = delivery.file_hash(self.write("scope.json", self.scope))
        self.candidate["scope_sha256"] = sha
        plan = json.loads(self.args.repeat.read_text())
        self.write("repeat.json", dict(plan, previous_scope_sha256=sha))
        self.view["rows"] += [dict(row, id="read-"+row["operator"], case="read") for row in self.view["rows"]]
        self.args.rows = 6
        self.sync()
        with self.assertRaisesRegex(ValueError, "affected step"):
            publish_report.publish(self.args)

    def test_change_during_return_requires_both_people_on_that_release(self):
        _, data, _ = self.repeat()
        data["films"][0]["release_changes"] = [{"at": .05, "version": "v4"}]
        self.write("next-in.json", data)
        with self.assertRaisesRegex(ValueError, "both return observations"):
            publish_report.publish(self.args)
        data["films"][1]["release_changes"] = [{"at": .07, "version": "v4"}]
        self.write("next-in.json", data)
        report, _ = publish_report.join(self.args)
        self.assertEqual([x["version"] for x in report["rows"]], ["v2", "v2", "v4", "v4"])

    def test_multiple_observed_boundaries_are_ordered_and_labeled(self):
        _, data, _ = self.repeat()
        for f in data["films"]:
            f["release_changes"] = [{"at": .03, "version": "v4"}, {"at": .08, "version": "v5"}]
        self.write("next-in.json", data)
        report, _ = publish_report.join(self.args)
        self.assertEqual([x["version"] for x in report["rows"]], ["v2", "v2", "v5", "v5"])
        for film in data["films"]:
            film["release_changes"].reverse()
        self.write("next-in.json", data)
        with self.assertRaisesRegex(ValueError, "successive times"):
            publish_report.join(self.args)

    def test_return_cannot_change_assignment_or_reuse_a_session(self):
        scope, data, view = self.repeat()
        plan = json.loads(self.args.repeat.read_text())
        for edit in [dict(previous_scope_sha256="old"), dict(scope_sha256="old"), dict(run_id="second")]:
            with patch.dict(plan, edit), self.assertRaises(ValueError):
                self.write("repeat.json", plan)
                publish_report.publish(self.args)
        for edit in [dict(operators=["A", "C"]),
                     dict(cases=[dict(scope["cases"][0], goal="Different task")])]:
            with patch.dict(scope, edit), self.assertRaises(ValueError):
                sha = delivery.file_hash(self.write("next.json", scope))
                self.write("repeat.json", dict(plan, scope_sha256=sha))
                self.write("next-in.json", dict(data, scope_sha256=sha))
                publish_report.publish(self.args)
        self.write("repeat.json", plan)
        self.write("next.json", scope)
        for edit in [dict(session="A"), dict(started_at="2025-06-18T09:20:00+01:00"),
                     dict(version="v2"), dict(run_id="second"), dict(operator="B")]:
            with patch.dict(data["films"][0], edit), self.assertRaises(ValueError):
                self.write("next-in.json", data)
                publish_report.publish(self.args)
        self.write("next-in.json", data)
        self.write("next-view.json", dict(view, rows=view["rows"][:1]))
        with self.assertRaises(ValueError):
            publish_report.publish(self.args)
        self.assertEqual(self.args.output.read_text(), "last complete edition")

    @unittest.skipUnless(os.getenv("MINER_BROWSER"), "Set MINER_BROWSER for real offline playback")
    def test_publish_paired_return_with_mode_and_version_for_each_row(self):
        self.candidate["films"][0]["release_changes"] = [{"at": .06, "version": "v3"}]
        self.repeat()
        receipt = publish_report.publish(self.args)
        self.assertEqual(receipt["repeat"]["id"], "third")
        self.assertEqual([x["version"] for x in receipt["rows"]], ["v3", "v2", "v3", "v3"])
        self.assertEqual([x["run_id"] for x in receipt["rows"]], ["second"] * 2 + ["third"] * 2)
        self.assertEqual(len({x["key"] for x in receipt["rows"]}), 4)
        self.assertEqual(len({x["clip_sha256"] for x in receipt["rows"]}), 4)
        self.assertIn("After switch", self.args.output.read_text())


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

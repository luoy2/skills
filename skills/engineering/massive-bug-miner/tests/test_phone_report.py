"""The phone report: pictures instead of video, the words, the drafts and one exact approval."""

import base64
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import render_phone_report as phone
import render_review
from labels import LANGUAGES, TABLE

CLIPS = {}


def film(folder, picture="testsrc2=size=160x90:rate=25:duration=2"):
    """Two seconds of film, made once per picture."""
    if picture not in CLIPS:
        path = folder / "made.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", picture, "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(path)], check=True)
        CLIPS[picture] = base64.b64encode(path.read_bytes()).decode()
    return CLIPS[picture]


class PhoneReportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.clips = {"1": film(self.root)}
        self.rows = [self.row(1), self.row(2)]
        self.review = {"run": "Round 1", "version": "v1", "tracker": "https://github.com/example/notes",
                       "findings": [self.finding(1, proposal="A"), self.finding(2, proposal="B")],
                       "proposals": [self.draft("A"), self.draft("B")]}

    def row(self, n, **changes):
        return dict(dict(key=f"f{n}", num=n, area="", operator="A", kind="s1", start=60.0, end=62.0, focus=61.0,
                         length=90.0, full="a%20b/film.mp4", cropped=False, shots=[], task="Find it",
                         headline=f"Headline {n}", words=f"<i>Words</i> {n}", impact="I must look again",
                         detail="The old title", clip="1"), **changes)

    def finding(self, n, **changes):
        return dict(id=f"f{n}", reproduction="twice", analysis="A stale list", evidence="log 7", limits="one browser",
                    **changes)

    def draft(self, key):
        return dict(id=key, title=f"Title {key}", steps=["Open it"], expected="The new title", scope="The list",
                    criteria=["It shows the new title"])

    def build(self, review=True, receipts=None, offer=None, lang="en", output="phone.html"):
        operator = self.root / "operator.html"
        report = dict(lang=lang, title="Trial", round="Round 1", period="", badge="", subtitle="", details=[],
                      rows=self.rows, sources={"s1": "Preview"})
        operator.write_text("".join(f'<script id="{name}" type="application/json">{json.dumps(data)}</script>'
                                    for name, data in (("reportData", report), ("videoData", self.clips))))
        args = SimpleNamespace(operator=operator, output=self.root/output, title=None, review=None,
                               receipts=None, offer=None)
        if review:
            self.review["operator_sha256"] = hashlib.sha256(operator.read_bytes()).hexdigest()
        for name, data in (("review", self.review if review else None), ("receipts", receipts), ("offer", offer)):
            if data:
                setattr(args, name, self.root / f"{name}.json")
                getattr(args, name).write_text(json.dumps(data))
        phone.build(args)
        page = args.output.read_text()
        written = args.output.with_suffix(".offer.json")
        return page, json.loads(written.read_text()) if written.exists() else None

    def refused(self):
        with self.assertRaises((ValueError, KeyError)):
            self.build()

    def test_pictures_words_and_drafts_without_video(self):
        page, _ = self.build()
        self.assertEqual(page.count("data:image/jpeg;base64,/9j/"), 2)
        for value in ("&lt;i&gt;Words&lt;/i&gt; 1", "Headline 2", "I must look again", "A stale list",
                      "a b/film.mp4 · 1:01.0 (61.0 s)", "Title A", "It shows the new title"):
            self.assertIn(value, page)
        for value in ("<video", "<script", "<i>Words", "<!--PAGE", "http-equiv"):
            self.assertNotIn(value, page)
        self.assertNotIn(self.clips["1"], page)
        self.assertFalse(re.search(r'(?:src|href)="(?!data:)', page))

    def test_the_one_approval_names_what_will_be_opened(self):
        page, offer = self.build()
        self.assertEqual(offer["approve"], "Open tickets A, B in github.com/example/notes")
        self.assertEqual(page.count('class="ask"'), 1)
        last = page[page.index('class="ask"'):]
        self.assertIn(offer["approve"], last)
        self.assertIn("Title A", last)
        self.assertIn("Title B", last)
        self.assertNotIn("<h2>", last.split("</h2>", 1)[1])
        self.assertEqual([t["id"] for t in offer["tickets"]], ["A", "B"])
        self.assertEqual(offer["report_sha256"], hashlib.sha256(page.encode()).hexdigest())

    def test_what_is_approved_is_not_folded_away(self):
        page, _ = self.build()
        open_text = re.sub(r"<details>.*?</details>", "", page, flags=re.S)
        for value in ("The old title", "twice", "log 7", "one browser", "Open it", "The new title", "The list"):
            self.assertIn(value, open_text)

    def test_nothing_to_approve_without_a_tracker_or_a_draft(self):
        del self.review["tracker"]
        page, offer = self.build()
        self.assertNotIn('class="ask"', page)
        self.assertIn("No tracker is named", page)
        self.assertEqual((offer["tickets"], offer["approve"]), ([], None))
        self.review.update(tracker="https://github.com/example/notes", proposals=[], findings=[
            self.finding(1, no_issue="As designed"), self.finding(2, existing="https://example.org/issues/7")])
        page, offer = self.build()
        self.assertNotIn('class="ask"', page)
        self.assertIn("As designed", page)
        self.assertIn("https://example.org/issues/7", page)
        self.assertEqual(offer["tickets"], [])

    def test_after_filing_it_shows_what_was_opened(self):
        _, offer = self.build()
        report, _, sha = render_review.read_operator(self.root / "operator.html")
        ticket = render_review.assemble(report, json.loads((self.root/"review.json").read_text()), sha)["A"]
        receipts = {"approved": ["A"], "receipts": [dict(
            id="A", key="#7", url="https://github.com/example/notes/issues/7", title=ticket["title"],
            body=ticket["body"], verified=True)]}
        page, written = self.build(receipts=receipts, offer=offer, output="filed.html")
        self.assertIn("Opened #7", page)
        self.assertIn("not opened", page)
        self.assertNotIn('class="ask"', page)
        self.assertIsNone(written)
        # The text was changed after the approval.
        self.review["proposals"][0]["scope"] = "Everything"
        with self.assertRaises(ValueError):
            self.build(receipts=receipts, offer=offer, output="other.html")
        self.assertFalse((self.root/"other.html").exists())

    def test_merged_findings_share_one_draft(self):
        self.review["findings"][1]["proposal"] = "A"
        self.review["proposals"].pop()
        page, offer = self.build()
        self.assertEqual(page.count("<h3>"), 1)
        self.assertIn("Part of draft ticket A, under finding 1", page)
        self.assertEqual(offer["approve"], "Open ticket A in github.com/example/notes")

    def test_named_stills_and_crop(self):
        self.review["findings"][0]["stills"] = [60, {"at": 61.5, "crop": [80, 0, 40, 90]}, 62.0]
        page, _ = self.build()
        self.assertEqual(page.count("data:image/jpeg"), 4)
        self.assertIn('class="tall" alt="The screen at 1:01.5 (61.5 s) in a b/film.mp4" width="40" height="90"', page)

    def test_the_picture_is_the_named_second(self):
        # Black for one second, then white.
        self.clips["1"] = film(self.root, "color=black:size=160x90:rate=25:duration=1[a];"
                               "color=white:size=160x90:rate=25:duration=1[b];[a][b]concat")
        self.review["findings"][0]["stills"] = [60.5, 61.5]
        page, _ = self.build()
        grey = []
        for data in re.findall(r"base64,([^\"]+)", page)[:2]:
            (self.root/"shot.jpg").write_bytes(base64.b64decode(data))
            grey.append(subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(self.root/"shot.jpg"), "-vf",
                        "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"])[0])
        self.assertLess(grey[0], 40)
        self.assertGreater(grey[1], 215)

    def test_refuses_pictures_that_were_not_reviewed(self):
        for stills in ([59], [63], ["61"], [60, 60.5, 61, 61.5], [{"at": 61, "crop": [100, 0, 100, 90]}],
                       [{"at": 61, "crop": [0, 0, 0, 90]}], 61):
            with self.subTest(stills=stills):
                self.review["findings"][0]["stills"] = stills
                self.refused()
        self.assertFalse((self.root/"phone.html").exists())

    def test_twenty_findings_with_three_stills_stay_below_eight_megabytes(self):
        # Noise is far harder to compress than any screen.
        self.clips["1"] = film(self.root, "color=gray:size=720x450:rate=5:duration=2,noise=alls=80:allf=t")
        self.rows = [self.row(n) for n in range(1, 21)]
        self.review.update(proposals=[self.draft("A")], findings=[
            self.finding(n, proposal="A", stills=[60, 61, 61.8]) for n in range(1, 21)])
        page, _ = self.build()
        self.assertEqual(page.count("data:image/jpeg"), 60)
        self.assertLess(len(page.encode()), 8_000_000)

    def test_findings_alone_before_an_investigation(self):
        page, offer = self.build(review=False)
        self.assertIn("Headline 1", page)
        self.assertNotIn("Cause", page)
        self.assertEqual(offer["tickets"], [])

    def test_chinese_labels(self):
        page, offer = self.build(lang="zh")
        self.assertIn('<html lang="zh-CN">', page)
        self.assertIn("影响　", page)
        self.assertEqual(offer["approve"], "在 github.com/example/notes 开工单 A, B")

    def test_every_label_stands_in_every_language_with_the_same_gaps(self):
        gaps = lambda text: sorted(re.findall(r"\{\w+\}", text))
        for key, row in TABLE.items():
            with self.subTest(key=key):
                self.assertEqual(tuple(row), LANGUAGES)
                self.assertTrue(all(row.values()))
                self.assertEqual(len({tuple(gaps(v)) for v in row.values()}), 1)

    def test_every_label_is_used_and_every_use_has_a_label(self):
        code = "\n".join(p.read_text(encoding="utf-8") for p in [
            *(ROOT/"scripts").glob("*.py"), *(ROOT/"assets").glob("*.js"), ROOT/"assets/operator-table.html"])
        used = set(re.findall(r"\{\{(\w+)\}\}|say\('(\w+)'", code))
        self.assertLessEqual({a or b for a, b in used}, TABLE.keys())
        self.assertEqual([k for k in TABLE if not re.search(rf"(?:['\"]|\{{\{{){k}(?:['\"]|\}}\}})", code)], [])


if __name__ == "__main__":
    unittest.main()

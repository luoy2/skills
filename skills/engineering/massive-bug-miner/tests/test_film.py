"""The recorder's bookkeeping, with a stand-in for playwright-cli. No browser is opened."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/film.py"
STAND_IN = """#!{python}
import json, os, subprocess, sys, time
from pathlib import Path
session, *a = sys.argv[1:]
with open("calls.jsonl", "a") as f: f.write(json.dumps([session, *a]) + "\\n")
if a[:2] == ["--raw", "eval"]: print("393x659")
if a[0] == "video-start": Path("began").write_text(str(time.time()))
if a[0] == "video-stop":
    length = float(os.environ.get("LENGTH") or time.time() - float(Path("began").read_text()))
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=64x64:rate=25:duration={{length}}",
                    "raw.webm"], check=True)
if a[0] == "click" and a[1] == "e99": sys.exit("no such element")
"""


class FilmTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        fake = self.root / "cli"
        fake.write_text(STAND_IN.format(python=sys.executable))
        fake.chmod(0o755)
        self.env = dict(os.environ, PLAYWRIGHT_CLI=str(fake))

    def film(self, *args, **env):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.root, env=dict(self.env, **env),
                              capture_output=True, text=True)

    def calls(self):
        return [json.loads(line) for line in (self.root/"a/calls.jsonl").read_text().splitlines()]

    def test_a_film_with_its_seconds(self):
        run = self.film("start", "a", "https://example.org", "--device", "iPhone 15")
        self.assertEqual(run.returncode, 0, run.stderr)
        time.sleep(0.5)
        run = self.film("do", "a", "fill", "e1", "--draft", "Trip notes")
        self.assertRegex(run.stdout, r"^film \d+\.\d–\d+\.\d s")
        self.assertNotEqual(self.film("do", "a", "click", "e99").returncode, 0)
        run = self.film("stop", "a")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue((self.root/"a/film.mp4").is_file())
        lines = [json.loads(line) for line in (self.root/"a/timeline.jsonl").read_text().splitlines()]
        self.assertEqual([entry["do"][0] for entry in lines], ["goto", "fill", "click"])
        self.assertEqual(lines[1]["do"], ["fill", "e1", "--draft", "Trip notes"])
        self.assertTrue(lines[2]["failed"])
        self.assertGreaterEqual(lines[1]["from"], 0.5)
        calls = self.calls()
        self.assertEqual(len({c[0] for c in calls}), 1)
        # The film starts before the product is opened, in the size of the device.
        names = [c[1] for c in calls]
        self.assertLess(names.index("video-start"), names.index("goto"))
        self.assertIn("--size=392x658", calls[names.index("video-start")])
        self.assertEqual(names[-1], "close")

    def test_a_film_of_another_length_is_not_trusted(self):
        self.assertEqual(self.film("start", "a", "https://example.org").returncode, 0)
        run = self.film("stop", "a", LENGTH="9")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("clock says", run.stderr)

    def test_one_new_folder_for_each_film(self):
        self.film("start", "a", "https://example.org")
        self.assertIn("own new folder", self.film("start", "a", "https://example.org").stderr)

    def test_a_missing_tool_is_named(self):
        run = self.film("start", "b", "https://example.org", PLAYWRIGHT_CLI="no-such-cli")
        self.assertIn("no-such-cli", run.stderr)


if __name__ == "__main__":
    unittest.main()

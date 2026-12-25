"""Offline checks for the blind operator brief and its command-line guard."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_operator_prompt import PLACEHOLDERS, check

PROMPT = (ROOT / "references/operator-prompt.md").read_text(encoding="utf-8")
FIXTURES = json.loads((ROOT / "references/generality-fixtures.json").read_text(encoding="utf-8"))


class OperatorPromptTest(unittest.TestCase):
    def test_shipped_examples(self):
        self.assertTrue(check(PROMPT, FIXTURES)["generality_pass"])
        for name in ("report-example.md", "operator-friction-report.html", "baseline_id"):
            self.assertNotIn(name, PROMPT)

    def test_all_seven_variables_required(self):
        for key in PLACEHOLDERS:
            with self.subTest(key=key):
                result = check(PROMPT.replace(key, ""), FIXTURES)
                self.assertEqual(result["missing_placeholders"], [key])
                self.assertFalse(result["generality_pass"])

    def test_three_distinct_fixtures(self):
        for few in [[], FIXTURES[:2], FIXTURES[:2] + FIXTURES[:1]]:
            self.assertFalse(check(PROMPT, few)["generality_pass"])

    def test_blank_brief_field(self):
        incomplete = [dict(FIXTURES[0], environment=" ")] + FIXTURES[1:]
        self.assertFalse(check(PROMPT, incomplete)["generality_pass"])

    def test_domain_vocabulary_stays_in_brief(self):
        domain = [dict(FIXTURES[0], environment="DemoDesk")] + FIXTURES[1:]
        self.assertTrue(check(PROMPT, domain, ["DemoDesk"])["generality_pass"])
        self.assertFalse(check(PROMPT + " DemoDesk", FIXTURES, ["demodesk"])["generality_pass"])

    def test_blind_handoff_excludes_evaluation_material(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path/"terms").write_text('["PrivateMarker"]')
            (path/"input").write_text(json.dumps(FIXTURES[1]))
            cmd = [sys.executable, str(ROOT/"scripts/check_operator_prompt.py"),
                   "--prompt", str(ROOT/"references/operator-prompt.md"),
                   "--fixtures", str(ROOT/"references/generality-fixtures.json"),
                   "--brief", str(path/"input"), "--terms", str(path/"terms"),
                   "--render", str(path/"handoff"), "--output", str(path/"check")]
            subprocess.run(cmd, check=True, capture_output=True)
            handoff = (path/"handoff").read_text()
            self.assertIn(FIXTURES[1]["business_outcome"], handoff)
            self.assertNotIn("PrivateMarker", handoff)
            self.assertNotIn(FIXTURES[0]["business_outcome"], handoff)
            (path/"handoff").unlink()
            for changes in ({"answers": "private"}, {"time_budget": " "},
                            {"task_steps": "{{environment}}"}):
                (path/"input").write_text(json.dumps(dict(FIXTURES[1], **changes)))
                self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
                self.assertFalse((path/"handoff").exists())

    def test_invalid_cli_writes_diagnostics_and_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "input.md").write_text(PROMPT + " {{answer_key}}", encoding="utf-8")
            process = subprocess.run([
                sys.executable, str(ROOT / "scripts/check_operator_prompt.py"),
                "--prompt", str(path / "input.md"),
                "--fixtures", str(ROOT / "references/generality-fixtures.json"),
                "--output", str(path / "result.json"),
            ], capture_output=True)
            self.assertEqual(process.returncode, 1)
            result = json.loads((path / "result.json").read_text(encoding="utf-8"))
            self.assertFalse(result["generality_pass"])
            self.assertIn("{{answer_key}}", result["renders"][0]["unresolved"])


if __name__ == "__main__":
    unittest.main()

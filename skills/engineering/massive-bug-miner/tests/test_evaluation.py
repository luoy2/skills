"""The offline score is diagnostic. Missing evidence cannot become a perfect score."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/run_operator_evaluation.sh"


class EvaluationTest(unittest.TestCase):
    def run_pair(self, baseline, candidate, terms=True):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            env = dict(os.environ)
            env.pop("MBM_TERMS_FILE", None)
            if terms:
                (base/"terms file").write_text('["ReaderTest"]')
                env["MBM_TERMS_FILE"] = str(base/"terms file")
            for name, data in [("original", baseline), ("one", candidate),
                               ("two", {"frictions": candidate})]:
                (base/name).write_text(json.dumps(data))
            proc = subprocess.run([str(SCRIPT), "original", "one", "out", "two"],
                                  env=env, cwd=base, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return [json.loads((base/"out"/(name+"-evaluation.json")).read_text())
                    for name in ("operator", "second-operator", "reproduction")]

    def test_shared_categories_do_not_include_additional_findings(self):
        obs = dict(step="编辑", user_words="我刚才改的字呢", observed_state="界面提示保存失败",
                   impact_on_task="我得重试", recording="review.webm", start_seconds=1, end_seconds=3)
        a, b, shared = self.run_pair([{"id": "old"}], [
            dict(obs, id="1", baseline_id="old"), dict(obs, id="2")])
        self.assertEqual(a, b)
        self.assertTrue(a["meets_thresholds"])
        self.assertEqual(a["new_friction_count"], 1)
        self.assertEqual(shared["shared_category_ids"], ["old"])

    def test_no_score_on_empty_runs(self):
        a, _, common = self.run_pair([], [], terms=False)
        self.assertFalse(a["meets_thresholds"])
        self.assertIsNone(a["coverage"])
        self.assertIsNone(a["overfit_rate"])
        self.assertIsNone(common["category_overlap_rate"])

    def test_category_id_without_user_observation(self):
        a, _, _ = self.run_pair([{"id": "x"}], [dict(id="missing", baseline_id="x",
                               recording=" ", start_seconds=False, end_seconds=1)])
        self.assertEqual(a["evidence_rate"], 0)
        self.assertEqual(a["user_view_rate"], 0)
        self.assertFalse(a["meets_thresholds"])


if __name__ == "__main__":
    unittest.main()

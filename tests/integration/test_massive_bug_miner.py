"""Run the same portable checks used by a standalone skill installation."""

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/engineering/massive-bug-miner"


def test_miner_is_packaged():
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
    assert SKILL.resolve() in {(ROOT / p).resolve() for p in plugin["skills"]}
    assert all((SKILL / f).is_file() for f in (
        "SKILL.md", "assets/operator-table.html", "assets/review.js", "assets/review.css",
        "assets/phone-report.html", "assets/labels.json", "scripts/labels.py", "scripts/film.py",
        "scripts/render_operator_report.py", "scripts/render_review.py",
        "scripts/render_phone_report.py",
    ))


@pytest.mark.parametrize("suite", sorted(p.name for p in (SKILL / "tests").glob("test_*.py")))
def test_installed_skill_suite(suite, tmp_path):
    if suite in ("test_operator_report.py", "test_phone_report.py", "test_film.py") and not all(shutil.which(p) for p in ("ffmpeg", "ffprobe")):
        pytest.skip("Video encoding requires ffmpeg and ffprobe")
    subprocess.run(
        [sys.executable, "-B", str(SKILL / "tests" / suite)],
        cwd=tmp_path,
        check=True,
    )

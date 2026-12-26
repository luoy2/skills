"""Every word a report adds of its own, in each language. One table: assets/labels.json."""

import json
import re
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parents[1] / "assets/labels.json").read_text(encoding="utf-8"))
LANGUAGES = tuple(TABLE["html_lang"])


def labels(language):
    if language not in LANGUAGES:
        raise ValueError(f"Labels exist in {', '.join(LANGUAGES)}. Use one of them, or add a column to assets/labels.json")
    return {key: row[language] for key, row in TABLE.items()}


def language(chosen, report):
    """The one asked for, else the one of the findings. The text itself is never translated."""
    if chosen:
        labels(chosen)
        return chosen
    said = " ".join([str(report.get("title", ""))] + [str(row.get("headline", "")) for row in report["rows"]])
    # Kana or Hangul beside the Han characters means Japanese or Korean, not Chinese.
    chinese = re.search(r"[\u4e00-\u9fff]", said) and not re.search(r"[\u3040-\u30ff\uac00-\ud7af]", said)
    return "zh" if chinese else "en"

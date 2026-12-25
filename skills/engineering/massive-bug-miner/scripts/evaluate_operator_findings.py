#!/usr/bin/env python3
"""Evaluate a user-friction ledger against a normalized baseline.

This evaluator compares normalized category IDs and evidence fields. It does not
infer a root cause and it does not decide whether the product passed.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from check_operator_prompt import load_terms, product_terms

USER_VIEW_BANNED = [
    "root cause", "frontend", "backend", "gateway", "database", "bug",
    "能力缺口", "根因", "前端", "后端", "网关", "数据库", "缺陷", "验收通过", "测试失败",
]

def load(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "frictions" in data:
        return data["frictions"]
    if isinstance(data, list):
        return data
    raise ValueError(f"{path} must be a list or an object with frictions")

def has_evidence(item):
    return (
        isinstance(item.get("recording"), str)
        and bool(item["recording"].strip())
        and all(type(item.get(k)) in (int, float) and math.isfinite(item[k])
                for k in ("start_seconds", "end_seconds"))
        and item["end_seconds"] > item["start_seconds"] >= 0
    )

def user_view_clean(item):
    fields = ("step", "user_words", "observed_state", "impact_on_task")
    if not all(isinstance(item.get(k), str) and item[k].strip() for k in fields):
        return False
    if {"root_cause", "diagnosis", "severity", "suggestion", "status"} & item.keys():
        return False
    return not product_terms(" ".join(item[k] for k in fields), USER_VIEW_BANNED)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--prompt", type=Path)
    parser.add_argument("--terms", type=Path)
    parser.add_argument("--domain-term", action="append", default=[])
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    baseline = load(args.baseline)
    candidate = load(args.candidate)
    baseline_ids = {x["id"] for x in baseline}
    if len(baseline_ids) != len(baseline) or len({x["id"] for x in candidate}) != len(candidate):
        parser.error("Duplicate finding ID in a single ledger")
    candidate_ids = {x.get("baseline_id") for x in candidate if x.get("baseline_id")}
    matched = baseline_ids & candidate_ids
    if candidate_ids - baseline_ids:
        parser.error("Unknown baseline ID. Leave baseline_id empty on new findings")
    new = [x for x in candidate if not x.get("baseline_id")]
    prompt_text = args.prompt.read_text(encoding="utf-8") if args.prompt else ""
    terms = set(load_terms(args.terms)) | {t.strip().casefold() for t in args.domain_term if t.strip()}
    if terms and not args.prompt:
        parser.error("Term checks require --prompt")
    prompt_hits = product_terms(prompt_text, terms)
    evidence_count = sum(has_evidence(x) for x in candidate)
    clean_count = sum(user_view_clean(x) for x in candidate)
    result = {
        "purpose": "internal category and field checks only",
        "baseline_count": len(baseline_ids),
        "candidate_count": len(candidate),
        "matched_baseline_count": len(matched),
        "matched_baseline_ids": sorted(matched),
        "missing_baseline_ids": sorted(baseline_ids - matched),
        "new_friction_count": len(new),
        "coverage": round(len(matched) / len(baseline_ids), 4) if baseline_ids else None,
        "evidence_rate": round(evidence_count / len(candidate), 4) if candidate else None,
        "user_view_rate": round(clean_count / len(candidate), 4) if candidate else None,
        "prompt_domain_term_hits": prompt_hits,
        "overfit_rate": round(len(prompt_hits) / len(terms), 4) if terms else None,
        "candidate_without_evidence": [x.get("id") for x in candidate if not has_evidence(x)],
        "candidate_with_diagnostic_language": [x.get("id") for x in candidate if not user_view_clean(x)],
        "thresholds": {
            "coverage_at_least": 1.0,
            "evidence_rate_at_least": 1.0,
            "user_view_rate_at_least": 1.0,
            "overfit_rate_equal": 0.0,
        },
    }
    result["meets_thresholds"] = (
        bool(baseline and candidate and terms)
        and result["coverage"] >= 1.0
        and result["evidence_rate"] >= 1.0
        and result["user_view_rate"] >= 1.0
        and not prompt_hits and len(matched) == len(baseline_ids)
        and clean_count == evidence_count == len(candidate)
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

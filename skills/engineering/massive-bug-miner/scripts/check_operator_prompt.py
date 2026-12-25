#!/usr/bin/env python3
"""Check a shared operator prompt and render one restricted, blind handoff."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

FIELDS = (
    "user_profile", "product_positioning", "competitor_baseline",
    "business_outcome", "task_steps", "environment", "time_budget",
)
PLACEHOLDERS = ["{{" + key + "}}" for key in FIELDS]
SLOT = re.compile(r"\{\{([^{}]+)\}\}")


def load_terms(path):
    if not path:
        return []
    terms = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(terms, list) or not terms or not all(
        isinstance(t, str) and t.strip() for t in terms
    ):
        raise ValueError("Use a nonempty JSON array of project-specific terms")
    return sorted({t.strip().casefold() for t in terms})


def product_terms(text, terms):
    lower = text.casefold()
    return sorted({
        term for term in terms
        if re.search(rf"(?<![a-z0-9]){re.escape(term.casefold())}(?![a-z0-9])", lower)
        or (not term.isascii() and term.casefold() in lower)
    })


def fill(text, brief):
    def value(match):
        candidate = brief.get(match[1])
        if match[1] in FIELDS and isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
        return match[0]
    return SLOT.sub(value, text)


def check(text, fixtures, terms=()):
    missing = [key for key in PLACEHOLDERS if key not in text]
    hits = product_terms(text, terms)
    renders = []
    for brief in fixtures:
        rendered = fill(text, brief)
        renders.append({
            "id": brief["id"],
            "unresolved": sorted(set(m[0] for m in SLOT.finditer(rendered))),
        })
    distinct = len({r["id"].strip() for r in renders if r["id"].strip()})
    outcomes = {f.get("business_outcome", "").strip() for f in fixtures}
    return {
        "fixture_count": len(fixtures),
        "distinct_fixture_count": distinct,
        "required_placeholders_present": not missing,
        "missing_placeholders": missing,
        "term_count": len(terms),
        "prompt_product_term_hits": hits,
        "renders": renders,
        "generality_pass": distinct >= 3 and len(outcomes) >= 3 and not missing and not hits
                           and all(not r["unresolved"] for r in renders),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("prompt", "fixtures", "output", "terms", "brief", "render"):
        parser.add_argument("--" + key, type=Path, required=key in {"prompt", "fixtures", "output"})
    args = parser.parse_args()
    if bool(args.brief) != bool(args.render) or (args.render and not args.terms):
        parser.error("For a handoff provide --brief, --render and --terms together")
    if args.render and args.render.exists():
        parser.error("Use a fresh handoff file for each run")
    try:
        text = args.prompt.read_text(encoding="utf-8")
        fixtures = json.loads(args.fixtures.read_text(encoding="utf-8"))
        result = check(text, fixtures, load_terms(args.terms))
        if args.brief:
            brief = json.loads(args.brief.read_text(encoding="utf-8"))
            if not isinstance(brief, dict) or set(brief) - set(FIELDS) - {"id"}:
                raise ValueError("Only the seven brief fields and an optional id are allowed")
            rendered = fill(text, brief)
            if SLOT.search(rendered):
                raise ValueError("Unresolved or nested brief fields")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    if not result["generality_pass"]:
        raise SystemExit(1)
    if args.render:
        args.render.parent.mkdir(parents=True, exist_ok=True)
        with args.render.open("x", encoding="utf-8") as handle:
            handle.write(rendered)


if __name__ == "__main__":
    main()

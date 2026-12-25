#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 3 || $# -gt 4 ]]; then
  echo "Usage: $0 BASELINE.json CANDIDATE.json OUTPUT_DIR [SECOND_CANDIDATE.json]" >&2
  exit 2
fi
BASELINE="$1"
CANDIDATE="$2"
OUT="$3"
SECOND="${4:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
PROMPT="$ROOT/references/operator-prompt.md"
FIXTURES="$ROOT/references/generality-fixtures.json"
checks=(--prompt "$PROMPT")
if [[ -n "${MBM_TERMS_FILE:-}" ]]; then checks+=(--terms "$MBM_TERMS_FILE"); fi
mkdir -p "$OUT"
python3 "$ROOT/scripts/check_operator_prompt.py" "${checks[@]}" --fixtures "$FIXTURES" --output "$OUT/prompt-generality.json" >/dev/null
python3 "$ROOT/scripts/evaluate_operator_findings.py" --baseline "$BASELINE" --candidate "$CANDIDATE" "${checks[@]}" --output "$OUT/operator-evaluation.json" >/dev/null
if [[ -n "$SECOND" ]]; then
  python3 "$ROOT/scripts/evaluate_operator_findings.py" --baseline "$BASELINE" --candidate "$SECOND" "${checks[@]}" --output "$OUT/second-operator-evaluation.json" >/dev/null
  python3 - "$CANDIDATE" "$SECOND" "$OUT/reproduction-evaluation.json" <<'PY'
import json, pathlib, sys
def ledger(path):
    data = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    return data['frictions'] if isinstance(data, dict) else data
a, b = map(ledger, sys.argv[1:3])
ids_a={x['baseline_id'] for x in a if x.get('baseline_id')}
ids_b={x['baseline_id'] for x in b if x.get('baseline_id')}
union=ids_a|ids_b
out={'run_a_count':len(a),'run_b_count':len(b),'shared_category_ids':sorted(ids_a&ids_b),'shared_category_count':len(ids_a&ids_b),'run_a_only':sorted(ids_a-ids_b),'run_b_only':sorted(ids_b-ids_a),'category_overlap_rate':round(len(ids_a&ids_b)/len(union),4) if union else None,'metric':'category_overlap_only'}
pathlib.Path(sys.argv[3]).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
PY
fi
printf '%s\n' "evaluation artifacts written to $OUT"

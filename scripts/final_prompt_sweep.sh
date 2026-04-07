#!/usr/bin/env bash

set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8000}"
MODEL="${MODEL:-groq-llama-3.3-70b}"
OUT_DIR_ROOT="${OUT_DIR_ROOT:-/tmp/narrative_ledger_prompt_runs}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_DIR="${OUT_DIR_ROOT}/${TIMESTAMP}"
mkdir -p "${OUT_DIR}"

if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required but not found" >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required but not found" >&2
  exit 1
fi

health="$(curl -s "${BASE_URL}/health" || true)"
if [[ -z "${health}" ]]; then
  echo "Backend not reachable at ${BASE_URL}. Start it first: ./venv/bin/python run_backend.py" >&2
  exit 1
fi

echo "Health: ${health}"
echo "Writing run artifacts to: ${OUT_DIR}"
echo

declare -a CASES=(
  "T1|verified|Did Joe Biden win the 2020 presidential election?"
  "T2|verified|Did Joe Biden lose the 2020 presidential election?"
  "T3|quick_check|Did Biden lower gas prices?"
  "T4|quick_check|What is Joe Biden's approval rating?"
  "T5|verified|Did Senator Elizabeth Warren vote for the Infrastructure Investment and Jobs Act?"
  "T6|verified|Did Joe Biden lose the popular vote in 2020?"
  "T7|deep_analysis|Did Joe Biden win the 2020 presidential election?"
)

submit_case() {
  local label="$1"
  local mode="$2"
  local claim="$3"

  local payload
  payload="$(
    CLAIM="${claim}" MODE="${mode}" MODEL="${MODEL}" python3 - <<'PY'
import json
import os

print(
    json.dumps(
        {
            "claim": os.environ["CLAIM"],
            "models": [os.environ["MODEL"]],
            "agents": ["auto"],
            "mode": os.environ["MODE"],
            "settings": {
                "evidence_quality_threshold": "high",
                "cross_reference_minimum": 2,
                "temporal_range": "all_time",
                "include_partisan_sources": True,
                "assume_typical_if_ambiguous": True,
                "show_alternative_interpretations": True,
            },
        }
    )
)
PY
  )"

  local submit_resp
  submit_resp="$(curl -s -X POST "${BASE_URL}/api/analyze" -H "Content-Type: application/json" -d "${payload}")"
  echo "${submit_resp}" > "${OUT_DIR}/${label}_submit.json"

  local analysis_id
  analysis_id="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["analysis_id"])' <<< "${submit_resp}")"

  local final_json=""
  for _ in $(seq 1 90); do
    final_json="$(curl -s "${BASE_URL}/api/analysis/${analysis_id}")"
    status="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("status"))' <<< "${final_json}")"
    if [[ "${status}" == "complete" || "${status}" == "failed" || "${status}" == "pending" ]]; then
      needs="$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(bool((d.get("result") or {}).get("needs_clarification")))' <<< "${final_json}")"
      if [[ "${status}" != "pending" || "${needs}" == "True" ]]; then
        break
      fi
    fi
    sleep 1
  done

  echo "${final_json}" > "${OUT_DIR}/${label}_analysis.json"

  python3 - "${label}" "${mode}" "${claim}" "${OUT_DIR}/${label}_analysis.json" <<'PY'
import json
import sys
from pathlib import Path

label, mode, claim, path = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
obj = json.loads(Path(path).read_text())
status = obj.get("status")
result = obj.get("result") or {}

print(f"[{label}] mode={mode}")
print(f"claim: {claim}")
print(f"status: {status}")

if result.get("needs_clarification"):
    print("needs_clarification: true")
    print("ambiguities:", len(result.get("ambiguities", [])))
    print("---")
    raise SystemExit(0)

es = result.get("executive_summary", {})
evidence = result.get("evidence_summary", {})
model_full = result.get("full_model_analyses") or [{}]
analysis_text = (model_full[0].get("analysis") or "").replace("\n", " ").strip()
analysis_text = analysis_text[:200] + ("..." if len(analysis_text) > 200 else "")

print("verdict:", es.get("verdict"))
print("confidence:", es.get("confidence"))
print("consensus:", es.get("consensus_type"))
print("evidence_total:", evidence.get("total_evidence_pieces"))
print("primary:", evidence.get("primary_sources"))
print("secondary:", evidence.get("secondary_sources"))
print("bundle_id:", result.get("bundle_id"))
print("chain_valid:", (result.get("chain_integrity") or {}).get("hash_chain_valid"))
print("ai_summary:", analysis_text)
print("---")
PY
}

for item in "${CASES[@]}"; do
  IFS="|" read -r label mode claim <<< "${item}"
  submit_case "${label}" "${mode}" "${claim}"
done

echo
echo "Done. Full JSON outputs saved to ${OUT_DIR}"

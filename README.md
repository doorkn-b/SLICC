# Narrative Ledger

Narrative Ledger is an AI-assisted political claim analysis system focused on transparency, inspectability, and reproducibility.

It combines:
- multi-model analysis (`quick_check`, `verified`, `deep_analysis`)
- evidence collection and credibility scoring
- uncertainty disclosures and source-quality signals
- hash-chained trace events
- downloadable evidence bundles (`ZIP + manifest + trace`) for external verification

## What This Project Does

Given a claim, the pipeline:
1. Parses and classifies the claim
2. Detects ambiguity (and can request clarification or apply defaults)
3. Collects evidence from legislative/media-style sources
4. Verifies evidence quality and provenance
5. Runs model council analysis
6. Synthesizes verdict + confidence + caveats
7. Writes trace-chain events for integrity
8. Builds a downloadable evidence bundle

## Repository Layout

```text
backend/        FastAPI API, orchestration, verification, synthesis
frontend/       React + Vite UI
scripts/        Utility scripts (includes final_prompt_sweep.sh)
tests/          Automated tests
run_backend.py  Local backend launcher
.env.example    Environment template
```

## Quick Start

### 1) Backend

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
python run_backend.py
```

Open docs: `http://localhost:8000/docs`

### 2) Frontend

```bash
cd frontend
npm install
npm run dev
```

Open app: `http://localhost:5173`

## Core API Endpoints

- `GET /health`
- `POST /api/analyze`
- `GET /api/analysis/{analysis_id}`
- `GET /api/analysis/{analysis_id}/progress`
- `GET /api/analysis/{analysis_id}/trace`
- `GET /api/evidence/{evidence_id}`
- `GET /api/evidence/analysis/{analysis_id}`
- `GET /api/bundle/{bundle_id}`
- `GET /api/bundle/{bundle_id}/download`
- `GET /api/bundle/{bundle_id}/manifest`
- `GET /api/bundle/{bundle_id}/verify`

## cURL Example

### Submit claim

```bash
curl -sS -X POST http://localhost:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "claim": "Did Joe Biden win the 2020 U.S. presidential election?",
    "mode": "verified",
    "models": ["groq-llama-3.3-70b", "gemini-1.5-pro", "ollama-llama3.2"],
    "settings": {
      "assume_typical_if_ambiguous": false,
      "show_alternative_interpretations": true
    }
  }'
```

### Poll result

```bash
curl -sS http://localhost:8000/api/analysis/<analysis_id>
```

### Inspect trace integrity

```bash
curl -sS http://localhost:8000/api/analysis/<analysis_id>/trace
```

### Verify bundle

```bash
curl -sS http://localhost:8000/api/bundle/<bundle_id>/verify
```

## Scenario Matrix (What to Test)

Use this matrix to validate behavior across common and edge-case conditions.

| Scenario Type | Prompt Example | Recommended Mode | Expected Behavior |
|---|---|---|---|
| Clear factual TRUE | `Did Joe Biden win the 2020 U.S. presidential election?` | `verified` | Stable verdict, strong consensus, high confidence |
| Clear factual FALSE | `Did Joe Biden lose the 2020 U.S. presidential election?` | `verified` | Stable false verdict, clear evidence trail |
| Context-dependent partial | `Did Biden lower gas prices?` | `quick_check` then `verified` | Often `PARTIALLY_TRUE`, caveats + timeframe sensitivity |
| Ambiguity-heavy claim | `What is Joe Biden's approval rating?` | `quick_check` | Clarification/default interpretation flow + uncertainty disclosure |
| Contradictory pair check | Run true/false versions of same event | `verified` | Opposite verdicts with coherent reasoning |
| High-time-pressure triage | Short, broad claim with no qualifiers | `quick_check` | Fast answer + explicit assumptions |
| Deep audit path | High-stakes claim needing full rationale | `deep_analysis` | Full model analyses, disagreement details, caveats |
| Source-quality sensitivity | Claim with mostly secondary reporting | `verified` | Confidence moderated by evidence profile |
| Unverifiable/insufficient evidence | Niche or underspecified claim | `verified` | Lower confidence, explicit missing-evidence notes |
| Adversarial/malformed prompt | Biased or noisy wording | `verified` | Robust parsing + uncertainty rather than false precision |
| Bundle integrity workflow | Any completed run with bundle id | `verified` | `/bundle/{id}/verify` returns valid trace-chain state |

## Recommended Prompt Pack

### Likely TRUE
- `Did Joe Biden win the 2020 U.S. presidential election?`
- `Was the Inflation Reduction Act signed into law in August 2022?`
- `Did the U.S. Supreme Court overturn Roe v. Wade in 2022?`

### Likely FALSE
- `Did Joe Biden lose the 2020 U.S. presidential election?`
- `Was the Inflation Reduction Act signed in 2020?`
- `Did the EU AI Act enter into force in 2026?`

### Likely PARTIAL / AMBIGUOUS
- `Did Biden lower gas prices?`
- `What is Joe Biden's approval rating?`
- `Has inflation been solved in the U.S.?`

## Automated Sweep

Run the included prompt sweep script:

```bash
bash scripts/final_prompt_sweep.sh
```

It submits multiple test prompts, polls completion, and prints verdict/confidence/evidence summaries.

## Notes

- Configure `.env` with the model/API providers you want to use.
- `frontend/node_modules` and runtime artifacts are intentionally excluded from version control.
- This system is designed as transparent decision support, not an automated truth authority.

NARRATIVE LEDGER

Overview
Narrative Ledger is a political claim analysis system that combines multi-model reasoning,
source collection, uncertainty-aware synthesis, and tamper-evident trace records.
The system provides:
- Quick Check, Verified Check, and Deep Analysis modes
- Evidence retrieval and source-quality metadata
- Claim verdicts with confidence and assumptions
- Hash-chained trace logs for run integrity
- Downloadable evidence bundles for external review

Repository Contents
- backend/: FastAPI backend, analysis pipeline, model clients, evidence/bundle APIs
- frontend/: React + Vite UI
- scripts/: helper scripts (includes final_prompt_sweep.sh)
- tests/: automated tests
- run_backend.py: local backend launcher
- pyproject.toml: Python project config
- .env.example: environment variable template

Quick Start (Backend)
1) Create and activate a virtual environment.
2) Install dependencies:
   pip install -r backend/requirements.txt
3) Configure environment variables:
   cp .env.example .env
4) Run backend:
   python run_backend.py
5) Open API docs:
   http://localhost:8000/docs

Quick Start (Frontend)
1) Install Node dependencies:
   cd frontend
   npm install
2) Run dev server:
   npm run dev
3) Open UI (default):
   http://localhost:5173

Core API Endpoints
- GET  /health
- POST /api/analyze
- GET  /api/analysis/{analysis_id}
- GET  /api/analysis/{analysis_id}/progress
- GET  /api/analysis/{analysis_id}/trace
- GET  /api/evidence/{evidence_id}
- GET  /api/evidence/analysis/{analysis_id}
- GET  /api/bundle/{bundle_id}
- GET  /api/bundle/{bundle_id}/download
- GET  /api/bundle/{bundle_id}/manifest
- GET  /api/bundle/{bundle_id}/verify

Example cURL Flow
1) Submit a claim:
   curl -X POST http://localhost:8000/api/analyze \
     -H "Content-Type: application/json" \
     -d '{
       "claim": "Did Joe Biden win the 2020 U.S. presidential election?",
       "mode": "quick",
       "generate_bundle": true
     }'

2) Check result by analysis id:
   curl http://localhost:8000/api/analysis/<analysis_id>

3) Inspect trace:
   curl http://localhost:8000/api/analysis/<analysis_id>/trace

4) Verify bundle integrity:
   curl http://localhost:8000/api/bundle/<bundle_id>/verify

Suggested Prompt Set
Likely TRUE
- Did Joe Biden win the 2020 U.S. presidential election?
- Was the Inflation Reduction Act signed into law in August 2022?

Likely FALSE
- Did Joe Biden lose the 2020 U.S. presidential election?
- Was the Inflation Reduction Act signed in 2020?

Likely PARTIAL / AMBIGUOUS
- Did Biden lower gas prices?
- What is Joe Biden's approval rating?

Notes
- For best results, configure available model/API keys in .env.
- Outputs should be interpreted as decision support, not authoritative truth automation.

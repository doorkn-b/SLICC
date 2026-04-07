"""
Evidence retrieval endpoints.
"""

from fastapi import APIRouter, HTTPException
import structlog

logger = structlog.get_logger()
router = APIRouter()

# In-memory evidence storage for MVP
evidence_store: dict[str, dict] = {}


@router.get("/evidence/{evidence_id}")
async def get_evidence(evidence_id: str):
    """
    Get a specific piece of evidence by ID.
    """
    if evidence_id not in evidence_store:
        raise HTTPException(status_code=404, detail="Evidence not found")

    return evidence_store[evidence_id]


@router.get("/evidence/analysis/{analysis_id}")
async def get_evidence_for_analysis(analysis_id: str):
    """
    Get all evidence pieces for a specific analysis.
    """
    matching_evidence = [
        e for e in evidence_store.values()
        if e.get("analysis_id") == analysis_id
    ]

    if not matching_evidence:
        raise HTTPException(status_code=404, detail="No evidence found for this analysis")

    return {
        "analysis_id": analysis_id,
        "evidence_count": len(matching_evidence),
        "evidence": matching_evidence
    }


def store_evidence(evidence_id: str, analysis_id: str, evidence_data: dict):
    """Store a piece of evidence (internal helper)."""
    evidence_store[evidence_id] = {
        "evidence_id": evidence_id,
        "analysis_id": analysis_id,
        **evidence_data
    }

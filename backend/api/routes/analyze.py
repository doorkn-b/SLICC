"""
Analysis endpoints for claim verification.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException
import structlog

from backend.agents.orchestrator import AgentOrchestrator
from backend.api.models import (
    ClaimAnalysisRequest,
    ClaimAnalysisResponse,
    ClaimAnalysisStatus,
    ClaimDecomposition,
    EvidenceType,
    FinalReport,
)
from backend.api.routes.bundles import register_bundle
from backend.api.routes.evidence import store_evidence
from backend.bundles.builder import build_evidence_bundle
from backend.council.orchestrator import CouncilOrchestrator
from backend.council.synthesis import Synthesizer
from backend.utils.claim_parser import ClaimParser
from backend.utils.hasher import hash_dict
from backend.verification.credibility import CredibilityVerifier

logger = structlog.get_logger()
router = APIRouter()

# In-memory storage for MVP (replace with database later)
analyses: dict[str, dict[str, Any]] = {}


@router.post("/analyze", response_model=ClaimAnalysisResponse)
async def analyze_claim(
    request: ClaimAnalysisRequest,
    background_tasks: BackgroundTasks
):
    """
    Start analysis of a political claim.

    Returns an analysis ID that can be used to check progress and retrieve results.
    """
    analysis_id = f"analysis_{uuid.uuid4().hex[:12]}"

    logger.info(
        "Starting claim analysis",
        analysis_id=analysis_id,
        claim_length=len(request.claim),
        models=request.models,
        agents=request.agents,
        mode=request.mode,
    )

    analyses[analysis_id] = {
        "id": analysis_id,
        "request": request.model_dump(),
        "status": ClaimAnalysisStatus.PENDING,
        "created_at": datetime.utcnow().isoformat(),
        "result": None,
        "error": None,
        "trace_events": [],
        "progress": {
            "stage": "pending",
            "overall": 0.0,
            "details": {}
        }
    }

    background_tasks.add_task(run_analysis, analysis_id, request)

    return ClaimAnalysisResponse(
        analysis_id=analysis_id,
        status=ClaimAnalysisStatus.PENDING,
        estimated_time=estimate_analysis_time(request),
        websocket_url=f"/ws/{analysis_id}",
    )


@router.get("/analysis/{analysis_id}")
async def get_analysis(analysis_id: str):
    """
    Get the status and results of an analysis.
    """
    if analysis_id not in analyses:
        raise HTTPException(status_code=404, detail="Analysis not found")

    analysis = analyses[analysis_id]

    return {
        "analysis_id": analysis_id,
        "status": analysis["status"],
        "progress": analysis["progress"],
        "result": analysis["result"],
        "error": analysis["error"],
        "trace_events": analysis.get("trace_events", []),
        "created_at": analysis["created_at"],
    }


@router.get("/analysis/{analysis_id}/progress")
async def get_analysis_progress(analysis_id: str):
    """
    Get detailed progress information for an analysis.
    """
    if analysis_id not in analyses:
        raise HTTPException(status_code=404, detail="Analysis not found")

    return analyses[analysis_id]["progress"]


@router.get("/analysis/{analysis_id}/trace")
async def get_analysis_trace(analysis_id: str):
    """
    Get hash-chain trace events for an analysis.
    """
    if analysis_id not in analyses:
        raise HTTPException(status_code=404, detail="Analysis not found")

    trace_events = analyses[analysis_id].get("trace_events", [])
    return {
        "analysis_id": analysis_id,
        "events_count": len(trace_events),
        "hash_chain_valid": verify_trace_chain(trace_events),
        "trace_events": trace_events,
    }


async def run_analysis(analysis_id: str, request: ClaimAnalysisRequest):
    """
    Execute the full analysis pipeline.
    """
    trace_events: list[dict[str, Any]] = []
    previous_chain_hash = "sha256:genesis"

    def append_trace(stage: str, details: str, payload: dict[str, Any]) -> None:
        nonlocal previous_chain_hash
        payload_hash = hash_dict(payload)
        chain_hash = hash_dict(
            {
                "previous_chain_hash": previous_chain_hash,
                "payload_hash": payload_hash,
                "stage": stage,
            }
        )
        event = {
            "stage": stage,
            "details": details,
            "payload_hash": payload_hash,
            "previous_chain_hash": previous_chain_hash,
            "chain_hash": chain_hash,
            "timestamp": datetime.utcnow().isoformat(),
        }
        trace_events.append(event)
        previous_chain_hash = chain_hash
        analyses[analysis_id]["trace_events"] = trace_events

    try:
        append_trace(
            "analysis_started",
            "Accepted claim for analysis",
            {
                "claim": request.claim,
                "mode": request.mode,
                "models": request.models,
                "agents": request.agents,
                "clarifications": request.clarifications or {},
            },
        )

        # Stage 1: Claim decomposition
        update_progress(analysis_id, "decomposing", 0.1, "Parsing claim...")
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.DECOMPOSING

        parser = ClaimParser()
        decomposition = await parser.parse(
            request.claim,
            clarifications=request.clarifications,
            mode=request.mode,
        )
        append_trace(
            "decomposition_complete",
            "Claim decomposition completed",
            {
                "needs_clarification": decomposition.needs_clarification,
                "sub_claims": len(decomposition.sub_claims),
                "claim_type": decomposition.claim_type.value,
            },
        )

        if decomposition.needs_clarification:
            assume_typical = bool(
                (request.settings or {}).get("assume_typical_if_ambiguous", False)
            )
            typical_interpretation = build_typical_clarifications(decomposition)

            if assume_typical:
                merged = dict(request.clarifications or {})
                merged.update(typical_interpretation)
                request.clarifications = merged

                append_trace(
                    "auto_clarification_applied",
                    "Auto-applied typical interpretation",
                    {"clarifications": merged},
                )
                decomposition = await parser.parse(
                    request.claim,
                    clarifications=merged,
                    mode=request.mode,
                )

            if decomposition.needs_clarification:
                analyses[analysis_id]["status"] = ClaimAnalysisStatus.PENDING
                analyses[analysis_id]["result"] = {
                    "needs_clarification": True,
                    "ambiguities": [a.model_dump() for a in decomposition.ambiguities],
                    "typical_interpretation": typical_interpretation,
                }
                append_trace(
                    "clarification_requested",
                    "User clarification required to continue",
                    {"ambiguities": len(decomposition.ambiguities)},
                )
                return

        update_progress(
            analysis_id,
            "decomposing",
            0.2,
            f"Identified {len(decomposition.sub_claims)} sub-claims",
        )

        # Stage 2: Evidence gathering
        update_progress(analysis_id, "gathering_evidence", 0.25, "Dispatching agents...")
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.GATHERING_EVIDENCE

        orchestrator = AgentOrchestrator()
        agent_results = await orchestrator.gather_evidence(
            decomposition,
            agents=request.agents,
            settings=request.settings,
        )
        evidence_count = sum(len(r.findings) for r in agent_results)
        update_progress(
            analysis_id,
            "gathering_evidence",
            0.5,
            f"Collected {evidence_count} evidence pieces",
        )
        append_trace(
            "evidence_gathered",
            "Evidence gathering complete",
            {
                "agent_runs": len(agent_results),
                "evidence_count": evidence_count,
            },
        )

        # Store evidence for retrieval endpoints
        for result in agent_results:
            for evidence in result.findings:
                store_evidence(
                    evidence.evidence_id,
                    analysis_id,
                    evidence.model_dump(mode="json"),
                )

        # Stage 3: Evidence verification
        update_progress(analysis_id, "verifying", 0.55, "Verifying evidence...")
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.VERIFYING

        verifier = CredibilityVerifier()
        evidence_pool = await verifier.verify(agent_results)
        update_progress(
            analysis_id,
            "verifying",
            0.6,
            f"Evidence quality: {evidence_pool.overall_evidence_quality}",
        )
        append_trace(
            "evidence_verified",
            "Evidence credibility pass complete",
            {
                "evidence_quality": evidence_pool.overall_evidence_quality,
                "verified_evidence": len(evidence_pool.evidence),
            },
        )

        # Stage 4: AI council analysis
        update_progress(analysis_id, "analyzing", 0.65, "AI council analyzing...")
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.ANALYZING

        council = CouncilOrchestrator()
        model_analyses = await council.analyze(
            claim=request.claim,
            decomposition=decomposition,
            evidence_pool=evidence_pool,
            models=request.models,
        )
        update_progress(
            analysis_id,
            "analyzing",
            0.85,
            f"Received {len(model_analyses)} model analyses",
        )
        append_trace(
            "council_complete",
            "Model council completed",
            {"model_analyses": len(model_analyses)},
        )

        # Stage 5: Synthesis
        update_progress(analysis_id, "synthesizing", 0.9, "Synthesizing results...")
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.SYNTHESIZING

        synthesizer = Synthesizer()
        final_report = await synthesizer.synthesize(
            claim=request.claim,
            decomposition=decomposition,
            evidence_pool=evidence_pool,
            model_analyses=model_analyses,
        )
        append_trace(
            "synthesis_complete",
            "Final report synthesized",
            {
                "verdict": final_report.executive_summary.verdict.value,
                "confidence": final_report.executive_summary.confidence,
            },
        )

        # Enrich output with UX-facing trust fields
        selected_interpretation = request.clarifications or {}
        breakdown, provenance = build_source_quality_view(agent_results)
        final_report.selected_interpretation = selected_interpretation
        final_report.source_quality_breakdown = breakdown
        final_report.evidence_provenance = provenance
        final_report.evidence_catalog = build_evidence_catalog(
            agent_results=agent_results,
            evidence_pool=evidence_pool,
        )
        final_report.uncertainty_disclosure = build_uncertainty_disclosure(
            request=request,
            final_report=final_report,
            source_quality_breakdown=breakdown,
            agent_results=agent_results,
        )

        if bool((request.settings or {}).get("show_alternative_interpretations", True)):
            final_report.alternative_interpretations = build_alternative_interpretations(
                parser=parser,
                claim=request.claim,
                selected_interpretation=selected_interpretation,
            )

        final_report.trace_events = trace_events
        final_report.chain_integrity = {
            "events_count": len(trace_events),
            "final_chain_hash": trace_events[-1]["chain_hash"] if trace_events else "sha256:genesis",
            "hash_chain_valid": verify_trace_chain(trace_events),
        }

        # Build evidence bundle
        bundle_data = build_evidence_bundle(
            analysis_id=analysis_id,
            request_payload=request.model_dump(mode="json"),
            decomposition=decomposition,
            agent_results=agent_results,
            evidence_pool=evidence_pool,
            model_analyses=model_analyses,
            final_report=final_report,
            trace_events=trace_events,
        )
        register_bundle(bundle_data["bundle_id"], bundle_data)
        final_report.bundle_id = bundle_data["bundle_id"]
        final_report.bundle_url = f"/api/bundle/{bundle_data['bundle_id']}/download"

        # Complete
        update_progress(analysis_id, "complete", 1.0, "Analysis complete")
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.COMPLETE
        analyses[analysis_id]["result"] = final_report.model_dump(mode="json")
        analyses[analysis_id]["trace_events"] = trace_events

        logger.info(
            "Analysis complete",
            analysis_id=analysis_id,
            verdict=final_report.executive_summary.verdict.value,
            confidence=final_report.executive_summary.confidence,
            consensus=final_report.executive_summary.consensus_type.value,
            bundle_id=final_report.bundle_id,
        )

    except Exception as e:
        logger.error("Analysis failed", analysis_id=analysis_id, error=str(e))
        analyses[analysis_id]["status"] = ClaimAnalysisStatus.FAILED
        analyses[analysis_id]["error"] = str(e)
        update_progress(analysis_id, "failed", 0, f"Error: {str(e)}")


def update_progress(analysis_id: str, stage: str, overall: float, details: str):
    """Update analysis progress."""
    if analysis_id in analyses:
        analyses[analysis_id]["progress"] = {
            "stage": stage,
            "overall": overall,
            "details": details,
            "timestamp": datetime.utcnow().isoformat(),
        }


def estimate_analysis_time(request: ClaimAnalysisRequest) -> int:
    """Estimate analysis time in seconds based on request complexity."""
    base_time = 40 if request.mode == "quick_check" else 60
    model_time = len(request.models) * 12
    agent_count = len(request.agents) if request.agents != ["auto"] else 3
    agent_time = agent_count * 15
    return base_time + model_time + agent_time


def build_typical_clarifications(decomposition: ClaimDecomposition) -> dict[str, str]:
    """Select the first option for each ambiguity as the default interpretation."""
    typical = {}
    for i, ambiguity in enumerate(decomposition.ambiguities):
        key = f"{ambiguity.type}_{i}"
        if ambiguity.options:
            typical[key] = ambiguity.options[0]
    return typical


def verify_trace_chain(trace_events: list[dict[str, Any]]) -> bool:
    """Validate hash-chain integrity for trace events."""
    previous_chain_hash = "sha256:genesis"
    for event in trace_events:
        payload_hash = event.get("payload_hash")
        stage = event.get("stage")
        expected_chain_hash = hash_dict(
            {
                "previous_chain_hash": previous_chain_hash,
                "payload_hash": payload_hash,
                "stage": stage,
            }
        )
        if event.get("previous_chain_hash") != previous_chain_hash:
            return False
        if event.get("chain_hash") != expected_chain_hash:
            return False
        previous_chain_hash = expected_chain_hash
    return True


def build_source_quality_view(
    agent_results: list[Any],
) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """
    Build UI-friendly source quality labels:
    - primary_source
    - secondary_reporting
    - advocacy_source
    - unknown_provenance
    """
    counts = {
        "primary_source": 0,
        "secondary_reporting": 0,
        "advocacy_source": 0,
        "unknown_provenance": 0,
    }
    source_summary: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "label": "unknown_provenance", "url": None}
    )

    for result in agent_results:
        for finding in result.findings:
            label = classify_source_label(finding)
            counts[label] += 1

            src = source_summary[finding.source]
            src["count"] += 1
            src["label"] = label
            src["url"] = src["url"] or finding.source_url

    provenance = [
        {
            "source": source,
            "label": data["label"],
            "count": data["count"],
            "source_url": data["url"],
        }
        for source, data in sorted(
            source_summary.items(),
            key=lambda item: item[1]["count"],
            reverse=True,
        )
    ]
    return counts, provenance


def classify_source_label(finding) -> str:
    evidence_type = finding.evidence_type
    if isinstance(evidence_type, str):
        try:
            evidence_type = EvidenceType(evidence_type)
        except ValueError:
            evidence_type = None

    if evidence_type == EvidenceType.PRIMARY:
        return "primary_source"

    metadata = finding.metadata or {}
    bias = str(metadata.get("bias_label", "")).lower()
    source_tier = metadata.get("source_tier")

    try:
        tier_num = int(source_tier) if source_tier is not None else None
    except (TypeError, ValueError):
        tier_num = None

    if bias in {"left", "right"} and (tier_num is None or tier_num >= 3):
        return "advocacy_source"
    if tier_num is not None:
        return "secondary_reporting"
    return "unknown_provenance"


def build_uncertainty_disclosure(
    request: ClaimAnalysisRequest,
    final_report: FinalReport,
    source_quality_breakdown: dict[str, int],
    agent_results: list[Any],
) -> dict[str, Any]:
    assumptions = []
    if request.clarifications:
        for key, value in request.clarifications.items():
            assumptions.append(f"{key.replace('_', ' ')} = {value}")
    elif bool((request.settings or {}).get("assume_typical_if_ambiguous", False)):
        assumptions.append("Typical interpretation auto-selected for ambiguous dimensions.")

    if request.mode == "quick_check":
        assumptions.append("Quick-check mode prioritizes speed over full methodological depth.")

    mock_used = any(
        finding.metadata.get("mock")
        for result in agent_results
        for finding in result.findings
    )

    unavailable = []
    if mock_used:
        unavailable.append(
            "Some live external APIs were unavailable; mock evidence was used for local validation."
        )
    if source_quality_breakdown.get("primary_source", 0) == 0:
        unavailable.append("No direct primary-source evidence was found in this run.")
    if not unavailable:
        unavailable.append("No major evidence gaps detected in the configured scope.")

    change_conditions = [
        "New primary evidence or corrected source documents become available.",
        "A different timeframe or metric interpretation is selected.",
        "A key cited source is retracted, updated, or contradicted.",
    ]

    confidence = final_report.executive_summary.confidence
    if confidence >= 85:
        confidence_statement = "Likely reliable under the stated assumptions, but not certainty."
    elif confidence >= 70:
        confidence_statement = "Moderate confidence; treat as directional and inspect evidence before citing."
    else:
        confidence_statement = "Low confidence; verdict should be treated as provisional."

    return {
        "confidence_statement": confidence_statement,
        "assumptions": assumptions,
        "unavailable_evidence": unavailable,
        "change_conditions": change_conditions,
    }


def build_evidence_catalog(
    agent_results: list[Any],
    evidence_pool,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """
    Build a compact list of evidence entries for frontend display.
    """
    verification_by_id = {v.evidence_id: v for v in evidence_pool.evidence}
    rows: list[dict[str, Any]] = []

    for result in agent_results:
        for finding in result.findings:
            verified = verification_by_id.get(finding.evidence_id)
            rows.append(
                {
                    "evidence_id": finding.evidence_id,
                    "agent_type": result.agent_type.value,
                    "source": finding.source,
                    "source_url": finding.source_url,
                    "claim": finding.claim,
                    "evidence_type": finding.evidence_type.value
                    if hasattr(finding.evidence_type, "value")
                    else str(finding.evidence_type),
                    "credibility_score": verified.credibility_score if verified else None,
                    "verification_status": (
                        verified.verification_status.value
                        if verified and hasattr(verified.verification_status, "value")
                        else None
                    ),
                    "cross_reference_count": verified.cross_reference_count if verified else None,
                }
            )

    # Prefer higher credibility, then higher cross-reference counts
    rows.sort(
        key=lambda r: (
            r.get("credibility_score") or 0,
            r.get("cross_reference_count") or 0,
        ),
        reverse=True,
    )
    return rows[:limit]


def build_alternative_interpretations(
    parser: ClaimParser,
    claim: str,
    selected_interpretation: dict[str, str],
) -> list[dict[str, Any]]:
    ambiguities = parser.suggest_alternative_interpretations(claim)
    if not ambiguities:
        return []

    interpretation_rows = []
    for idx, ambiguity in enumerate(ambiguities):
        default_key = f"{ambiguity.type}_{idx}"
        selected = (
            selected_interpretation.get(default_key)
            or next(
                (
                    value
                    for key, value in selected_interpretation.items()
                    if ambiguity.type in key
                ),
                ambiguity.options[0] if ambiguity.options else "Not specified",
            )
        )
        alternatives = [option for option in ambiguity.options if option != selected]
        interpretation_rows.append(
            {
                "dimension": ambiguity.type,
                "question": ambiguity.question,
                "selected": selected,
                "alternatives": alternatives[:3],
                "potential_impact": (
                    "Verdict direction may change when this interpretation changes."
                ),
            }
        )

    return interpretation_rows

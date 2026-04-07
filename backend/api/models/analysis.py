"""
Data models for AI council analysis and final reports.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class Verdict(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    PARTIALLY_TRUE = "PARTIALLY_TRUE"
    UNVERIFIABLE = "UNVERIFIABLE"


class ConsensusType(str, Enum):
    STRONG = "strong"   # All models agree
    WEAK = "weak"       # Majority agrees
    NONE = "none"       # Significant disagreement


class EvidenceCitation(BaseModel):
    """Reference to a piece of evidence in an analysis."""

    evidence_id: str
    description: str
    weight: str = Field(..., description="primary, supporting, contextual")


class ModelAnalysis(BaseModel):
    """Analysis from a single AI model."""

    model: str
    verdict: Verdict
    confidence: int = Field(ge=0, le=100)
    analysis: str = Field(..., description="Detailed reasoning")

    key_supporting_evidence: list[EvidenceCitation] = Field(default_factory=list)
    key_contradicting_evidence: list[EvidenceCitation] = Field(default_factory=list)

    caveats: Optional[str] = None
    areas_of_disagreement: Optional[str] = None

    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ModelOpinionSummary(BaseModel):
    """Condensed model opinion for display."""

    model: str
    verdict: Verdict
    confidence: int
    key_points: list[str]


class ExecutiveSummary(BaseModel):
    """High-level summary of the analysis."""

    verdict: Verdict
    confidence: int
    consensus_type: ConsensusType
    evidence_quality: str  # A+, A, B+, etc.
    summary: str


class EvidenceSummary(BaseModel):
    """Summary of evidence used in analysis."""

    total_evidence_pieces: int
    primary_sources: int
    secondary_sources: int
    tertiary_sources: int
    quality_grade: str
    strongest_evidence: list[dict]


class SynthesisResult(BaseModel):
    """Result of synthesizing multiple model analyses."""

    consensus_type: ConsensusType
    majority_verdict: Verdict
    average_confidence: float
    model_breakdown: dict[str, int]  # verdict -> count
    common_evidence: list[str]  # Evidence IDs cited by multiple models
    unique_perspectives: list[dict]  # Model-specific insights


class FinalReport(BaseModel):
    """Complete analysis report for a claim."""

    claim_id: str
    original_claim: str
    analysis_timestamp: datetime = Field(default_factory=datetime.utcnow)

    executive_summary: ExecutiveSummary

    model_opinions: list[ModelOpinionSummary]
    full_model_analyses: list[ModelAnalysis] = Field(default_factory=list)

    disagreements: list[dict] = Field(default_factory=list)

    evidence_summary: EvidenceSummary

    caveats_and_context: list[str] = Field(default_factory=list)

    # Structured disclosure and trust UX fields
    selected_interpretation: dict[str, str] = Field(default_factory=dict)
    uncertainty_disclosure: dict[str, Any] = Field(default_factory=dict)
    source_quality_breakdown: dict[str, int] = Field(default_factory=dict)
    evidence_provenance: list[dict[str, Any]] = Field(default_factory=list)
    evidence_catalog: list[dict[str, Any]] = Field(default_factory=list)
    alternative_interpretations: list[dict[str, Any]] = Field(default_factory=list)
    chain_integrity: dict[str, Any] = Field(default_factory=dict)
    trace_events: list[dict[str, Any]] = Field(default_factory=list)

    reproducibility_hash: str
    evidence_bundle_available: bool = True
    bundle_url: Optional[str] = None
    bundle_id: Optional[str] = None


class AnalysisProgress(BaseModel):
    """Real-time progress update for analysis."""

    analysis_id: str
    stage: str
    stage_progress: float = Field(ge=0, le=1)
    overall_progress: float = Field(ge=0, le=1)
    current_step: str
    details: Optional[dict] = None
    estimated_remaining_seconds: Optional[int] = None

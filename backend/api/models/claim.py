"""
Data models for claims and claim decomposition.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class ClaimType(str, Enum):
    LEGISLATIVE_ACTION = "legislative_action"
    VOTING_RECORD = "voting_record"
    POLICY_POSITION = "policy_position"
    FACTUAL_STATEMENT = "factual_statement"
    ECONOMIC_CLAIM = "economic_claim"
    QUOTE_VERIFICATION = "quote_verification"
    HISTORICAL_CLAIM = "historical_claim"
    SUBJECTIVE_ASSESSMENT = "subjective_assessment"


class ClaimComplexity(str, Enum):
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"
    VERY_COMPLEX = "very_complex"


class VerificationType(str, Enum):
    LEGISLATIVE_RECORD = "legislative_record"
    BILL_ANALYSIS = "bill_analysis"
    VOTING_RECORD = "voting_record"
    MEDIA_COVERAGE = "media_coverage"
    SOCIAL_MEDIA = "social_media"
    ECONOMIC_DATA = "economic_data"
    VIDEO_AUDIO = "video_audio"
    ACADEMIC_RESEARCH = "academic_research"


class SubClaim(BaseModel):
    """A decomposed sub-claim that can be independently verified."""

    id: str = Field(..., description="Unique identifier for the sub-claim")
    claim: str = Field(..., description="The specific sub-claim text")
    verification_type: VerificationType
    specificity: str = Field(..., description="low, medium, or high")
    required_agents: list[str] = Field(default_factory=list)


class TemporalConstraints(BaseModel):
    """Time-based constraints for the claim."""

    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    implied_timeframe: str = Field(default="recent", description="recent, historical, specific")


class AmbiguityItem(BaseModel):
    """Represents an ambiguity that needs clarification."""

    type: str = Field(..., description="temporal, scope, entity, metric")
    question: str
    options: list[str]


class ClaimDecomposition(BaseModel):
    """The result of parsing and decomposing a user's claim."""

    original_claim: str
    claim_type: ClaimType
    complexity: ClaimComplexity
    sub_claims: list[SubClaim] = Field(default_factory=list)
    temporal_constraints: TemporalConstraints = Field(default_factory=TemporalConstraints)
    complexity_score: int = Field(ge=1, le=10)
    estimated_analysis_time: str = Field(default="1-2 minutes")

    # If clarification is needed
    needs_clarification: bool = False
    ambiguities: list[AmbiguityItem] = Field(default_factory=list)


class ClaimAnalysisRequest(BaseModel):
    """Request to analyze a political claim."""

    claim: str = Field(..., min_length=10, max_length=2000)
    models: list[str] = Field(
        default=["claude-sonnet-4-5", "gpt-4o", "gemini-1.5-pro"],
        description="AI models to use for analysis"
    )
    agents: list[str] = Field(
        default=["auto"],
        description="Evidence gathering agents to use, or 'auto' for automatic selection"
    )
    mode: str = Field(
        default="verified",
        description="quick_check, verified, or deep_analysis"
    )
    clarifications: Optional[dict[str, str]] = Field(
        default=None,
        description="User-provided clarification answers for ambiguous claims"
    )
    settings: Optional[dict] = Field(
        default_factory=lambda: {
            "evidence_quality_threshold": "high",
            "cross_reference_minimum": 2,
            "temporal_range": "all_time",
            "include_partisan_sources": True,
            "assume_typical_if_ambiguous": False,
            "show_alternative_interpretations": True
        }
    )


class ClaimAnalysisStatus(str, Enum):
    PENDING = "pending"
    DECOMPOSING = "decomposing"
    GATHERING_EVIDENCE = "gathering_evidence"
    VERIFYING = "verifying"
    ANALYZING = "analyzing"
    SYNTHESIZING = "synthesizing"
    COMPLETE = "complete"
    FAILED = "failed"


class ClaimAnalysisResponse(BaseModel):
    """Initial response when analysis is started."""

    analysis_id: str
    status: ClaimAnalysisStatus
    estimated_time: int = Field(description="Estimated seconds to complete")
    websocket_url: Optional[str] = None

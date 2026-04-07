"""
Data models for evidence and evidence verification.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class EvidenceType(str, Enum):
    PRIMARY = "primary"       # Direct sources: official records, direct quotes
    SECONDARY = "secondary"   # News reports, analyses
    TERTIARY = "tertiary"     # Opinion pieces, summaries


class AgentType(str, Enum):
    LEGISLATIVE = "legislative"
    MEDIA = "media"
    SOCIAL_MEDIA = "social_media"
    VIDEO_AUDIO = "video_audio"
    ECONOMIC_DATA = "economic_data"
    ACADEMIC = "academic"


class SourceTier(int, Enum):
    TIER_1 = 1  # High trust: AP, Reuters, PBS, NPR
    TIER_2 = 2  # Generally reliable: Major cable news, regional papers
    TIER_3 = 3  # Mixed reliability: Partisan sources with editorial oversight
    TIER_4 = 4  # Low trust: Blogs, opinion sites


class BiasLabel(str, Enum):
    LEFT = "left"
    CENTER_LEFT = "center_left"
    CENTER = "center"
    CENTER_RIGHT = "center_right"
    RIGHT = "right"
    UNKNOWN = "unknown"


class EvidencePiece(BaseModel):
    """A single piece of evidence gathered by an agent."""

    evidence_id: str
    agent_type: AgentType
    sub_claim_id: str = Field(..., description="ID of the sub-claim this evidence relates to")

    # Core content
    claim: str = Field(..., description="What this evidence claims or shows")
    content: Optional[str] = Field(None, description="Full text content if applicable")

    # Source information
    source: str = Field(..., description="Name of the source")
    source_url: str
    source_tier: Optional[SourceTier] = None

    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    date_published: Optional[datetime] = None
    extraction_method: str = Field(..., description="api, scrape, manual")

    # Quality indicators
    confidence: float = Field(ge=0, le=1, description="Agent's confidence in this evidence")
    evidence_type: EvidenceType

    # Verification hash
    hash: str = Field(..., description="SHA-256 hash of evidence content")

    # Additional structured data (varies by agent type)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LegislativeEvidence(EvidencePiece):
    """Evidence specific to legislative records."""

    vote_details: Optional[dict] = Field(
        None,
        description="Vote-specific data: bill, vote, date, result"
    )
    bill_details: Optional[dict] = Field(
        None,
        description="Bill-specific data: sponsors, text, status"
    )


class MediaEvidence(EvidencePiece):
    """Evidence specific to media sources."""

    headline: str
    relevant_excerpt: str
    bias_score: float = Field(ge=-1, le=1, description="-1 left to +1 right")
    bias_label: BiasLabel = BiasLabel.UNKNOWN


class SocialMediaEvidence(EvidencePiece):
    """Evidence from social media platforms."""

    platform: str
    account: str
    verified: bool = False
    post_content: str
    engagement: Optional[dict] = None  # likes, shares, etc.


class CrossReference(BaseModel):
    """Cross-reference analysis for a specific claim."""

    claim: str
    sources_confirming: int
    sources_disputing: int
    consistency_score: float = Field(ge=0, le=1)


class AgentResult(BaseModel):
    """Results from a single evidence-gathering agent."""

    agent_type: AgentType
    sub_claim_id: str
    findings: list[EvidencePiece] = Field(default_factory=list)
    cross_references: list[CrossReference] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    execution_time: float
    status: str = Field(..., description="success, partial, failed")
    error_message: Optional[str] = None


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    VERIFIED_WITH_CONTEXT = "verified_with_context"
    PARTIALLY_VERIFIED = "partially_verified"
    UNVERIFIED = "unverified"
    DISPUTED = "disputed"


class VerifiedEvidence(BaseModel):
    """Evidence after verification processing."""

    evidence_id: str
    credibility_score: int = Field(ge=0, le=100)
    cross_reference_count: int
    consistency_score: float = Field(ge=0, le=100)
    temporal_relevance: str  # current, dated, historical
    bias_label: Optional[BiasLabel] = None
    verification_status: VerificationStatus
    flags: list[str] = Field(default_factory=list)


class EvidencePool(BaseModel):
    """Aggregated, verified evidence ready for AI analysis."""

    evidence: list[VerifiedEvidence]
    overall_evidence_quality: str  # A+, A, A-, B+, etc.
    quality_breakdown: dict = Field(
        default_factory=lambda: {
            "primary_sources": 0,
            "secondary_sources": 0,
            "tertiary_sources": 0,
            "cross_referenced_claims": 0,
            "uncorroborated_claims": 0
        }
    )

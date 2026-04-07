"""
Credibility Verification Layer

Assesses quality, credibility, and consistency of gathered evidence
before presenting to the AI council for analysis.
"""

from collections import defaultdict
from typing import Optional
import structlog

from backend.api.models import (
    AgentResult,
    EvidencePiece,
    EvidenceType,
    SourceTier,
    BiasLabel,
    VerificationStatus,
    VerifiedEvidence,
    EvidencePool,
)

logger = structlog.get_logger()


# Credibility score ranges by evidence type
CREDIBILITY_RANGES = {
    EvidenceType.PRIMARY: (80, 100),
    EvidenceType.SECONDARY: (50, 80),
    EvidenceType.TERTIARY: (20, 50),
}

# Source tier credibility modifiers
TIER_MODIFIERS = {
    SourceTier.TIER_1: 1.0,
    SourceTier.TIER_2: 0.85,
    SourceTier.TIER_3: 0.65,
    SourceTier.TIER_4: 0.35,
}


class CredibilityVerifier:
    """
    Verifies and scores evidence for credibility before AI analysis.

    Verification steps:
    1. Source credibility scoring
    2. Cross-reference analysis
    3. Temporal consistency checking
    4. Bias detection and labeling
    """

    def __init__(self):
        self.logger = logger.bind(component="verifier")

    async def verify(
        self,
        agent_results: list[AgentResult]
    ) -> EvidencePool:
        """
        Verify all evidence from agent results.

        Args:
            agent_results: Results from all evidence-gathering agents

        Returns:
            EvidencePool with verified evidence and quality metrics
        """
        self.logger.info(
            "Starting evidence verification",
            results_count=len(agent_results)
        )

        # Collect all evidence pieces
        all_evidence = []
        for result in agent_results:
            all_evidence.extend(result.findings)

        if not all_evidence:
            return self._empty_pool()

        # Build cross-reference map
        cross_ref_map = self._build_cross_reference_map(all_evidence)

        # Verify each piece of evidence
        verified_evidence = []
        for evidence in all_evidence:
            verified = self._verify_evidence(evidence, cross_ref_map)
            verified_evidence.append(verified)

        # Calculate overall quality metrics
        quality_metrics = self._calculate_quality_metrics(verified_evidence, all_evidence)

        pool = EvidencePool(
            evidence=verified_evidence,
            overall_evidence_quality=quality_metrics["grade"],
            quality_breakdown=quality_metrics["breakdown"]
        )

        self.logger.info(
            "Evidence verification complete",
            total_evidence=len(verified_evidence),
            quality_grade=pool.overall_evidence_quality
        )

        return pool

    def _verify_evidence(
        self,
        evidence: EvidencePiece,
        cross_ref_map: dict
    ) -> VerifiedEvidence:
        """
        Verify a single piece of evidence.
        """
        # Calculate credibility score
        credibility_score = self._calculate_credibility_score(evidence)

        # Get cross-reference count
        cross_ref_count = cross_ref_map.get(evidence.evidence_id, 0)

        # Calculate consistency score based on cross-references
        consistency_score = self._calculate_consistency_score(
            evidence, cross_ref_count
        )

        # Determine temporal relevance
        temporal_relevance = self._assess_temporal_relevance(evidence)

        # Get bias label from metadata
        bias_label = self._get_bias_label(evidence)

        # Determine verification status
        verification_status = self._determine_verification_status(
            credibility_score, cross_ref_count, consistency_score
        )

        # Generate flags for any concerns
        flags = self._generate_flags(evidence, credibility_score, bias_label)

        return VerifiedEvidence(
            evidence_id=evidence.evidence_id,
            credibility_score=credibility_score,
            cross_reference_count=cross_ref_count,
            consistency_score=consistency_score,
            temporal_relevance=temporal_relevance,
            bias_label=bias_label,
            verification_status=verification_status,
            flags=flags
        )

    def _calculate_credibility_score(self, evidence: EvidencePiece) -> int:
        """
        Calculate credibility score (0-100) for evidence.

        Factors:
        - Evidence type (primary/secondary/tertiary)
        - Source tier
        - Extraction method confidence
        """
        # Base score from evidence type
        evidence_type = evidence.evidence_type
        if isinstance(evidence_type, str):
            evidence_type = EvidenceType(evidence_type)

        base_min, base_max = CREDIBILITY_RANGES.get(evidence_type, (20, 50))
        base_score = (base_min + base_max) / 2

        # Modify by source tier
        source_tier = evidence.metadata.get("source_tier")
        if source_tier:
            if isinstance(source_tier, int):
                source_tier = SourceTier(source_tier)
            tier_modifier = TIER_MODIFIERS.get(source_tier, 0.5)
            base_score *= tier_modifier

        # Modify by agent's confidence
        base_score *= evidence.confidence

        # Cap at 100
        return min(100, int(base_score * 1.2))  # Slight boost for primary sources

    def _build_cross_reference_map(
        self,
        evidence_list: list[EvidencePiece]
    ) -> dict[str, int]:
        """
        Build a map of how many sources confirm each piece of evidence.

        Cross-references are identified by:
        - Same sub-claim being addressed
        - Similar claims from different sources
        """
        cross_refs = defaultdict(int)

        # Group by sub-claim
        by_sub_claim = defaultdict(list)
        for e in evidence_list:
            by_sub_claim[e.sub_claim_id].append(e)

        # Count cross-references within each sub-claim group
        for sub_claim_id, evidence_group in by_sub_claim.items():
            # Each piece of evidence is cross-referenced by other pieces
            # addressing the same sub-claim
            count = len(evidence_group)
            for e in evidence_group:
                cross_refs[e.evidence_id] = count - 1  # Don't count self

        return dict(cross_refs)

    def _calculate_consistency_score(
        self,
        evidence: EvidencePiece,
        cross_ref_count: int
    ) -> float:
        """
        Calculate consistency score based on cross-references.

        Strong consensus (90-100%): 5+ independent sources
        Moderate consensus (70-89%): 3-4 sources
        Weak consensus (50-69%): 2-3 sources
        No consensus (<50%): Single source
        """
        if cross_ref_count >= 5:
            return 95.0
        elif cross_ref_count >= 3:
            return 80.0
        elif cross_ref_count >= 2:
            return 65.0
        elif cross_ref_count >= 1:
            return 55.0
        else:
            return 40.0

    def _assess_temporal_relevance(self, evidence: EvidencePiece) -> str:
        """
        Assess temporal relevance of evidence.
        """
        from datetime import datetime, timedelta

        published = evidence.date_published or evidence.timestamp

        if isinstance(published, str):
            try:
                published = datetime.fromisoformat(published.replace('Z', '+00:00'))
            except ValueError:
                return "unknown"

        now = datetime.utcnow()
        if published.tzinfo:
            now = now.replace(tzinfo=published.tzinfo)

        age = now - published

        if age < timedelta(days=30):
            return "current"
        elif age < timedelta(days=365):
            return "recent"
        elif age < timedelta(days=365 * 5):
            return "dated"
        else:
            return "historical"

    def _get_bias_label(self, evidence: EvidencePiece) -> Optional[BiasLabel]:
        """Extract bias label from evidence metadata."""
        bias = evidence.metadata.get("bias_label")
        if bias:
            if isinstance(bias, BiasLabel):
                return bias
            try:
                return BiasLabel(bias)
            except ValueError:
                pass
        return None

    def _determine_verification_status(
        self,
        credibility_score: int,
        cross_ref_count: int,
        consistency_score: float
    ) -> VerificationStatus:
        """
        Determine overall verification status.
        """
        if credibility_score >= 80 and cross_ref_count >= 2:
            return VerificationStatus.VERIFIED
        elif credibility_score >= 60 and cross_ref_count >= 1:
            return VerificationStatus.VERIFIED_WITH_CONTEXT
        elif credibility_score >= 40:
            return VerificationStatus.PARTIALLY_VERIFIED
        elif consistency_score < 50:
            return VerificationStatus.DISPUTED
        else:
            return VerificationStatus.UNVERIFIED

    def _generate_flags(
        self,
        evidence: EvidencePiece,
        credibility_score: int,
        bias_label: Optional[BiasLabel]
    ) -> list[str]:
        """
        Generate warning flags for evidence.
        """
        flags = []

        # Low credibility warning
        if credibility_score < 40:
            flags.append("low_credibility")

        # Partisan source warning
        if bias_label in [BiasLabel.LEFT, BiasLabel.RIGHT]:
            flags.append("partisan_source")

        # Mock data warning
        if evidence.metadata.get("mock"):
            flags.append("mock_data")

        # Old evidence warning
        if evidence.metadata.get("dated"):
            flags.append("dated_evidence")

        return flags

    def _calculate_quality_metrics(
        self,
        verified: list[VerifiedEvidence],
        original: list[EvidencePiece]
    ) -> dict:
        """
        Calculate overall quality metrics for the evidence pool.
        """
        if not verified:
            return {
                "grade": "F",
                "breakdown": {
                "primary_sources": 0,
                "secondary_sources": 0,
                "tertiary_sources": 0,
                "cross_referenced_claims": 0,
                "uncorroborated_claims": 0
            }
        }

        # Count by type
        primary = sum(1 for e in original if e.evidence_type == EvidenceType.PRIMARY)
        secondary = sum(1 for e in original if e.evidence_type == EvidenceType.SECONDARY)
        tertiary = sum(1 for e in original if e.evidence_type == EvidenceType.TERTIARY)

        # Count cross-referenced vs uncorroborated
        cross_referenced = sum(1 for v in verified if v.cross_reference_count >= 1)
        uncorroborated = len(verified) - cross_referenced

        # Calculate average credibility
        avg_credibility = sum(v.credibility_score for v in verified) / len(verified)

        # Determine grade
        if avg_credibility >= 90 and primary >= 3:
            grade = "A+"
        elif avg_credibility >= 85 and primary >= 2:
            grade = "A"
        elif avg_credibility >= 80:
            grade = "A-"
        elif avg_credibility >= 75:
            grade = "B+"
        elif avg_credibility >= 70:
            grade = "B"
        elif avg_credibility >= 65:
            grade = "B-"
        elif avg_credibility >= 60:
            grade = "C+"
        elif avg_credibility >= 50:
            grade = "C"
        else:
            grade = "D"

        return {
            "grade": grade,
            "breakdown": {
                "primary_sources": primary,
                "secondary_sources": secondary,
                "tertiary_sources": tertiary,
                "cross_referenced_claims": cross_referenced,
                "uncorroborated_claims": uncorroborated
            }
        }

    def _empty_pool(self) -> EvidencePool:
        """Return an empty evidence pool."""
        return EvidencePool(
            evidence=[],
            overall_evidence_quality="F",
            quality_breakdown={
                "primary_sources": 0,
                "secondary_sources": 0,
                "tertiary_sources": 0,
                "cross_referenced_claims": 0,
                "uncorroborated_claims": 0
            }
        )

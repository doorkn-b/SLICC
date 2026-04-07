"""
Synthesis Layer

Aggregates analyses from multiple AI models, detects consensus
and disagreements, and produces the final report.
"""

import uuid
from collections import Counter
from datetime import datetime
from typing import Optional
import structlog

from backend.api.models import (
    ClaimDecomposition,
    EvidencePool,
    ModelAnalysis,
    Verdict,
    ConsensusType,
    ModelOpinionSummary,
    ExecutiveSummary,
    EvidenceSummary,
    SynthesisResult,
    FinalReport,
    EvidenceType,
)
from backend.utils.hasher import hash_dict

logger = structlog.get_logger()


class Synthesizer:
    """
    Synthesizes multiple model analyses into a final report.

    Key responsibilities:
    - Detect consensus or disagreement
    - Aggregate evidence citations
    - Generate executive summary
    - Calculate reproducibility hash
    """

    def __init__(self):
        self.logger = logger.bind(component="synthesizer")

    async def synthesize(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool,
        model_analyses: list[ModelAnalysis]
    ) -> FinalReport:
        """
        Synthesize model analyses into a final report.

        Args:
            claim: Original claim text
            decomposition: Parsed claim structure
            evidence_pool: Verified evidence
            model_analyses: Analyses from AI council

        Returns:
            FinalReport with verdict, evidence summary, and model opinions
        """
        self.logger.info(
            "Synthesizing results",
            models_count=len(model_analyses)
        )

        if not model_analyses:
            return self._empty_report(claim)

        # Analyze consensus
        synthesis_result = self._analyze_consensus(model_analyses)

        # Build model opinion summaries
        model_opinions = self._build_opinion_summaries(model_analyses)

        # Build executive summary
        executive_summary = self._build_executive_summary(
            claim, synthesis_result, evidence_pool
        )

        # Build evidence summary
        evidence_summary = self._build_evidence_summary(evidence_pool, model_analyses)

        # Extract caveats from all models
        caveats = self._extract_caveats(model_analyses)

        # Identify disagreements
        disagreements = self._identify_disagreements(model_analyses, synthesis_result)

        # Calculate reproducibility hash
        repro_hash = self._calculate_reproducibility_hash(
            claim, evidence_pool, model_analyses
        )

        # Generate claim ID
        claim_id = f"claim_{uuid.uuid4().hex[:12]}"

        report = FinalReport(
            claim_id=claim_id,
            original_claim=claim,
            analysis_timestamp=datetime.utcnow(),
            executive_summary=executive_summary,
            model_opinions=model_opinions,
            full_model_analyses=model_analyses,
            disagreements=disagreements,
            evidence_summary=evidence_summary,
            caveats_and_context=caveats,
            reproducibility_hash=repro_hash,
            evidence_bundle_available=True
        )

        self.logger.info(
            "Synthesis complete",
            verdict=executive_summary.verdict.value,
            consensus=executive_summary.consensus_type.value,
            confidence=executive_summary.confidence
        )

        return report

    def _analyze_consensus(
        self,
        analyses: list[ModelAnalysis]
    ) -> SynthesisResult:
        """
        Analyze consensus among model analyses.
        """
        # Count verdicts
        verdict_counts = Counter(a.verdict for a in analyses)

        # Determine majority verdict
        majority_verdict = verdict_counts.most_common(1)[0][0]

        # Calculate average confidence
        avg_confidence = sum(a.confidence for a in analyses) / len(analyses)

        # Determine consensus type
        total_models = len(analyses)
        majority_count = verdict_counts[majority_verdict]

        if majority_count == total_models:
            # All models agree
            confidence_spread = max(a.confidence for a in analyses) - min(a.confidence for a in analyses)
            if confidence_spread <= 10:
                consensus_type = ConsensusType.STRONG
            else:
                consensus_type = ConsensusType.WEAK
        elif majority_count >= total_models * 0.6:
            consensus_type = ConsensusType.WEAK
        else:
            consensus_type = ConsensusType.NONE

        # Find commonly cited evidence
        evidence_citations = []
        for a in analyses:
            evidence_citations.extend([e.evidence_id for e in a.key_supporting_evidence])
        evidence_counts = Counter(evidence_citations)
        common_evidence = [eid for eid, count in evidence_counts.items() if count >= 2]

        # Find unique perspectives
        unique_perspectives = []
        for a in analyses:
            if a.verdict != majority_verdict:
                unique_perspectives.append({
                    "model": a.model,
                    "verdict": a.verdict.value,
                    "key_point": a.analysis[:200] if a.analysis else "No analysis"
                })

        return SynthesisResult(
            consensus_type=consensus_type,
            majority_verdict=majority_verdict,
            average_confidence=avg_confidence,
            model_breakdown={v.value: c for v, c in verdict_counts.items()},
            common_evidence=common_evidence,
            unique_perspectives=unique_perspectives
        )

    def _build_opinion_summaries(
        self,
        analyses: list[ModelAnalysis]
    ) -> list[ModelOpinionSummary]:
        """
        Build condensed opinion summaries for each model.
        """
        summaries = []

        for a in analyses:
            # Extract key points from analysis
            key_points = self._extract_key_points(a)

            summaries.append(ModelOpinionSummary(
                model=a.model,
                verdict=a.verdict,
                confidence=a.confidence,
                key_points=key_points
            ))

        return summaries

    def _extract_key_points(self, analysis: ModelAnalysis) -> list[str]:
        """Extract 2-3 key points from an analysis."""
        key_points = []

        # Add verdict-related point
        if analysis.key_supporting_evidence:
            key_points.append(
                f"Supported by {len(analysis.key_supporting_evidence)} evidence piece(s)"
            )

        if analysis.key_contradicting_evidence:
            key_points.append(
                f"Contradicted by {len(analysis.key_contradicting_evidence)} piece(s)"
            )

        # Extract first sentence of analysis as key point
        if analysis.analysis:
            first_sentence = analysis.analysis.split('.')[0]
            if len(first_sentence) < 100:
                key_points.append(first_sentence)

        # Add caveat if present
        if analysis.caveats and len(key_points) < 3:
            key_points.append(f"Note: {analysis.caveats[:80]}...")

        return key_points[:3]  # Max 3 points

    def _build_executive_summary(
        self,
        claim: str,
        synthesis: SynthesisResult,
        evidence_pool: EvidencePool
    ) -> ExecutiveSummary:
        """
        Build the executive summary from synthesis results.
        """
        # Generate summary text
        verdict_text = synthesis.majority_verdict.value.replace("_", " ").title()

        if synthesis.consensus_type == ConsensusType.STRONG:
            consensus_phrase = "with strong agreement among all models"
        elif synthesis.consensus_type == ConsensusType.WEAK:
            consensus_phrase = "with majority agreement"
        else:
            consensus_phrase = "with mixed opinions from models"

        summary = (
            f"The claim has been assessed as {verdict_text} {consensus_phrase}. "
            f"This conclusion is based on {len(evidence_pool.evidence)} pieces of verified evidence "
            f"with an overall quality grade of {evidence_pool.overall_evidence_quality}."
        )

        return ExecutiveSummary(
            verdict=synthesis.majority_verdict,
            confidence=int(synthesis.average_confidence),
            consensus_type=synthesis.consensus_type,
            evidence_quality=evidence_pool.overall_evidence_quality,
            summary=summary
        )

    def _build_evidence_summary(
        self,
        evidence_pool: EvidencePool,
        analyses: list[ModelAnalysis]
    ) -> EvidenceSummary:
        """
        Build evidence summary with statistics.
        """
        # Get breakdown from pool
        breakdown = evidence_pool.quality_breakdown

        # Find strongest evidence (cited by most models)
        evidence_citations = []
        for a in analyses:
            for e in a.key_supporting_evidence:
                evidence_citations.append(e.evidence_id)

        citation_counts = Counter(evidence_citations)
        strongest = [
            {"evidence_id": eid, "citations": count, "type": "supporting"}
            for eid, count in citation_counts.most_common(3)
        ]

        return EvidenceSummary(
            total_evidence_pieces=len(evidence_pool.evidence),
            primary_sources=breakdown.get("primary_sources", 0),
            secondary_sources=breakdown.get("secondary_sources", 0),
            tertiary_sources=breakdown.get("tertiary_sources", 0),
            quality_grade=evidence_pool.overall_evidence_quality,
            strongest_evidence=strongest
        )

    def _extract_caveats(self, analyses: list[ModelAnalysis]) -> list[str]:
        """Extract unique caveats from all model analyses."""
        caveats = set()

        for a in analyses:
            if a.caveats:
                caveats.add(a.caveats)
            if a.areas_of_disagreement:
                caveats.add(f"Note: {a.areas_of_disagreement}")

        return list(caveats)

    def _identify_disagreements(
        self,
        analyses: list[ModelAnalysis],
        synthesis: SynthesisResult
    ) -> list[dict]:
        """
        Identify and document disagreements among models.
        """
        if synthesis.consensus_type == ConsensusType.STRONG:
            return []

        disagreements = []

        # Group by verdict
        by_verdict = {}
        for a in analyses:
            if a.verdict not in by_verdict:
                by_verdict[a.verdict] = []
            by_verdict[a.verdict].append(a)

        # If multiple verdicts exist
        if len(by_verdict) > 1:
            for verdict, group in by_verdict.items():
                if verdict != synthesis.majority_verdict:
                    disagreements.append({
                        "type": "verdict_disagreement",
                        "minority_verdict": verdict.value,
                        "models": [a.model for a in group],
                        "reasoning": group[0].analysis[:200] if group[0].analysis else None
                    })

        return disagreements

    def _calculate_reproducibility_hash(
        self,
        claim: str,
        evidence_pool: EvidencePool,
        analyses: list[ModelAnalysis]
    ) -> str:
        """
        Calculate a hash for reproducibility verification.

        Hash includes: claim, all evidence hashes, and all model responses.
        """
        data = {
            "claim": claim,
            "evidence_ids": [e.evidence_id for e in evidence_pool.evidence],
            "model_verdicts": [
                {"model": a.model, "verdict": a.verdict.value, "confidence": a.confidence}
                for a in analyses
            ]
        }

        return hash_dict(data)

    def _empty_report(self, claim: str) -> FinalReport:
        """Return an empty report when no analyses are available."""
        return FinalReport(
            claim_id=f"claim_{uuid.uuid4().hex[:12]}",
            original_claim=claim,
            executive_summary=ExecutiveSummary(
                verdict=Verdict.UNVERIFIABLE,
                confidence=0,
                consensus_type=ConsensusType.NONE,
                evidence_quality="F",
                summary="Unable to analyze claim - no model analyses available."
            ),
            model_opinions=[],
            evidence_summary=EvidenceSummary(
                total_evidence_pieces=0,
                primary_sources=0,
                secondary_sources=0,
                tertiary_sources=0,
                quality_grade="F",
                strongest_evidence=[]
            ),
            caveats_and_context=["No analysis was performed due to missing model responses."],
            reproducibility_hash="none",
            evidence_bundle_available=False
        )

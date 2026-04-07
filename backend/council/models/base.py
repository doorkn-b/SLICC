"""
Base Model Client for AI Council

Abstract base class for AI model integrations.
"""

from abc import ABC, abstractmethod
from typing import Optional
import structlog

from backend.api.models import (
    ClaimDecomposition,
    EvidencePool,
    ModelAnalysis,
)

logger = structlog.get_logger()


# Prompt template for council analysis
ANALYSIS_PROMPT_TEMPLATE = """You are an expert political analyst tasked with evaluating the following claim:

CLAIM: "{claim}"

SUB-CLAIMS ANALYZED:
{sub_claims}

EVIDENCE BUNDLE:
{evidence}

EVIDENCE QUALITY: {evidence_quality}

YOUR TASK:
1. Analyze the evidence objectively
2. Determine if the claim is TRUE, FALSE, PARTIALLY TRUE, or UNVERIFIABLE
3. Explain your reasoning, citing specific evidence
4. Note any important caveats or context
5. Assign a confidence level (0-100%)
6. If relevant, note areas where reasonable people might disagree

IMPORTANT GUIDELINES:
- Be objective and non-partisan
- Consider source credibility and bias
- Distinguish between facts and interpretations
- Note where evidence is strong vs weak
- If the claim is subjective (e.g., "is X good?"), acknowledge multiple valid perspectives
- Cite evidence by ID (e.g., [leg_001], [media_003])
- If the user input is a value-seeking question (e.g., "What is X approval rating?"), provide a direct best-estimate answer/range with date context in the analysis text.
- For value-seeking questions with some evidence available, prefer PARTIALLY_TRUE over UNVERIFIABLE unless evidence is missing or contradictory.

Provide your analysis in this exact JSON format:
{{
  "verdict": "TRUE|FALSE|PARTIALLY_TRUE|UNVERIFIABLE",
  "confidence": 0-100,
  "analysis": "Your detailed reasoning here...",
  "key_supporting_evidence": [
    {{"evidence_id": "xxx", "description": "...", "weight": "primary|supporting|contextual"}}
  ],
  "key_contradicting_evidence": [
    {{"evidence_id": "xxx", "description": "...", "weight": "primary|supporting|contextual"}}
  ],
  "caveats": "Important nuances, limitations, or additional context",
  "areas_of_disagreement": "If applicable, where reasonable interpretations may differ"
}}

IMPORTANT: Respond with valid JSON only, no other text."""


class BaseModelClient(ABC):
    """
    Abstract base class for AI model clients.

    Each model client wraps a specific AI API (Claude, OpenAI, Gemini, etc.)
    and provides a consistent interface for the council orchestrator.
    """

    model_name: str
    model_id: str

    def __init__(self):
        self.logger = logger.bind(model=self.model_name)

    @abstractmethod
    async def analyze(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> ModelAnalysis:
        """
        Analyze a claim with evidence and return structured analysis.

        Args:
            claim: The original claim text
            decomposition: Parsed claim with sub-claims
            evidence_pool: Verified evidence from agents

        Returns:
            ModelAnalysis with verdict, confidence, and reasoning
        """
        pass

    def build_prompt(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> str:
        """
        Build the analysis prompt from claim and evidence.
        """
        # Format sub-claims
        sub_claims_text = "\n".join([
            f"- [{sc.id}] {sc.claim} (verification: {sc.verification_type.value})"
            for sc in decomposition.sub_claims
        ])

        # Format evidence - include original evidence details
        evidence_text = self._format_evidence(evidence_pool)

        return ANALYSIS_PROMPT_TEMPLATE.format(
            claim=claim,
            sub_claims=sub_claims_text,
            evidence=evidence_text,
            evidence_quality=evidence_pool.overall_evidence_quality
        )

    def _format_evidence(self, evidence_pool: EvidencePool) -> str:
        """Format evidence pool for the prompt."""
        lines = []

        for ve in evidence_pool.evidence:
            status = ve.verification_status.value if hasattr(ve.verification_status, 'value') else ve.verification_status
            bias = ve.bias_label.value if ve.bias_label and hasattr(ve.bias_label, 'value') else "unknown"

            lines.append(
                f"[{ve.evidence_id}] "
                f"Credibility: {ve.credibility_score}/100, "
                f"Cross-refs: {ve.cross_reference_count}, "
                f"Status: {status}, "
                f"Bias: {bias}"
            )
            if ve.flags:
                lines.append(f"  Flags: {', '.join(ve.flags)}")

        return "\n".join(lines) if lines else "No evidence available"

    def _mock_analysis(self, claim: str) -> ModelAnalysis:
        """Return a mock analysis for testing."""
        from datetime import datetime
        from backend.api.models import Verdict, EvidenceCitation

        return ModelAnalysis(
            model=self.model_id,
            verdict=Verdict.PARTIALLY_TRUE,
            confidence=70,
            analysis=f"Mock analysis for: {claim[:50]}... This is a placeholder analysis generated without actual model inference.",
            key_supporting_evidence=[
                EvidenceCitation(
                    evidence_id="mock_001",
                    description="Mock supporting evidence",
                    weight="supporting"
                )
            ],
            key_contradicting_evidence=[],
            caveats="This is mock data for demonstration purposes.",
            areas_of_disagreement=None,
            timestamp=datetime.utcnow()
        )

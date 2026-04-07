"""
Claude Model Client

Integration with Anthropic's Claude models for council analysis.
"""

import json
from datetime import datetime
from typing import Optional
import anthropic
import structlog

from backend.council.models.base import BaseModelClient
from backend.api.models import (
    ClaimDecomposition,
    EvidencePool,
    ModelAnalysis,
    Verdict,
    EvidenceCitation,
)
from backend.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class ClaudeClient(BaseModelClient):
    """
    Claude model client for AI council.

    Supports:
    - Claude Sonnet 4.5
    - Claude Opus 4.1
    """

    def __init__(self, model_id: str = "claude-sonnet-4-5-20250514"):
        self.model_id = model_id
        self.model_name = self._get_model_name(model_id)
        super().__init__()

        api_key = settings.anthropic_api_key
        if api_key:
            self.client = anthropic.Anthropic(api_key=api_key)
        else:
            self.client = None
            self.logger.warning("No Anthropic API key - using mock analysis")

    def _get_model_name(self, model_id: str) -> str:
        """Convert model ID to display name."""
        names = {
            "claude-sonnet-4-5-20250514": "Claude Sonnet 4.5",
            "claude-opus-4-1-20250415": "Claude Opus 4.1",
        }
        return names.get(model_id, model_id)

    async def analyze(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> ModelAnalysis:
        """
        Analyze the claim using Claude.
        """
        self.logger.info(
            "Starting Claude analysis",
            model=self.model_name,
            claim_length=len(claim)
        )

        if not self.client:
            return self._mock_analysis(claim)

        prompt = self.build_prompt(claim, decomposition, evidence_pool)

        try:
            response = self.client.messages.create(
                model=self.model_id,
                max_tokens=2000,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            response_text = response.content[0].text

            # Parse JSON response
            analysis_data = json.loads(response_text)

            return self._build_analysis(analysis_data)

        except json.JSONDecodeError as e:
            self.logger.error("Failed to parse Claude response as JSON", error=str(e))
            return self._mock_analysis(claim)
        except Exception as e:
            self.logger.error("Claude analysis failed", error=str(e))
            return self._mock_analysis(claim)

    def _build_analysis(self, data: dict) -> ModelAnalysis:
        """Build ModelAnalysis from parsed JSON."""

        # Parse verdict
        verdict_str = data.get("verdict", "UNVERIFIABLE").upper()
        verdict_map = {
            "TRUE": Verdict.TRUE,
            "FALSE": Verdict.FALSE,
            "PARTIALLY_TRUE": Verdict.PARTIALLY_TRUE,
            "UNVERIFIABLE": Verdict.UNVERIFIABLE,
        }
        verdict = verdict_map.get(verdict_str, Verdict.UNVERIFIABLE)

        # Parse evidence citations
        supporting = [
            EvidenceCitation(
                evidence_id=e.get("evidence_id", "unknown"),
                description=e.get("description", ""),
                weight=e.get("weight", "supporting")
            )
            for e in data.get("key_supporting_evidence", [])
        ]

        contradicting = [
            EvidenceCitation(
                evidence_id=e.get("evidence_id", "unknown"),
                description=e.get("description", ""),
                weight=e.get("weight", "supporting")
            )
            for e in data.get("key_contradicting_evidence", [])
        ]

        return ModelAnalysis(
            model=self.model_id,
            verdict=verdict,
            confidence=data.get("confidence", 50),
            analysis=data.get("analysis", "No analysis provided"),
            key_supporting_evidence=supporting,
            key_contradicting_evidence=contradicting,
            caveats=data.get("caveats"),
            areas_of_disagreement=data.get("areas_of_disagreement"),
            timestamp=datetime.utcnow()
        )

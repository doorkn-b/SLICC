"""
Google Gemini API Client for AI Council

Gemini has a generous free tier:
- 1500 requests per day
- 1 million tokens per minute
Sign up at: https://ai.google.dev
"""

import json
from datetime import datetime
from typing import Optional
import structlog

from backend.api.models import (
    ClaimDecomposition,
    EvidencePool,
    ModelAnalysis,
    Verdict,
    EvidenceCitation,
)
from backend.council.models.base import BaseModelClient
from backend.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class GeminiClient(BaseModelClient):
    """
    Client for Google Gemini API (generous free tier).

    Supports models:
    - gemini-1.5-pro (recommended)
    - gemini-1.5-flash (faster)
    """

    def __init__(self, model_id: str = "gemini-1.5-pro"):
        self.model_id = model_id
        self.model_name = f"gemini-{model_id}"
        self.api_key = settings.google_api_key
        super().__init__()

    async def analyze(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> ModelAnalysis:
        """Analyze claim using Google Gemini API."""

        # If no API key, return mock analysis
        if not self.api_key:
            self.logger.warning("No Google API key configured, using mock analysis")
            return self._mock_analysis(claim)

        self.logger.info(
            "Starting Gemini analysis",
            model=self.model_id,
            claim_length=len(claim)
        )

        prompt = self.build_prompt(claim, decomposition, evidence_pool)

        try:
            import google.generativeai as genai

            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(self.model_id)

            response = await model.generate_content_async(
                prompt,
                generation_config={
                    "temperature": 0.3,
                    "max_output_tokens": 2000,
                    "response_mime_type": "application/json",
                }
            )

            # Extract and parse the response
            content = response.text
            analysis_data = self._parse_response(content)

            self.logger.info(
                "Gemini analysis complete",
                verdict=analysis_data["verdict"],
                confidence=analysis_data["confidence"]
            )

            return ModelAnalysis(
                model=self.model_name,
                verdict=Verdict(analysis_data["verdict"]),
                confidence=analysis_data["confidence"],
                analysis=analysis_data["analysis"],
                key_supporting_evidence=[
                    EvidenceCitation(**e)
                    for e in analysis_data.get("key_supporting_evidence", [])
                ],
                key_contradicting_evidence=[
                    EvidenceCitation(**e)
                    for e in analysis_data.get("key_contradicting_evidence", [])
                ],
                caveats=analysis_data.get("caveats"),
                areas_of_disagreement=analysis_data.get("areas_of_disagreement"),
                timestamp=datetime.utcnow()
            )

        except Exception as e:
            self.logger.error("Gemini analysis failed", error=str(e))
            if "not found" in str(e).lower() or "not supported" in str(e).lower():
                self.logger.warning(
                    "Disabling Gemini API for this session due to unsupported model/version"
                )
                self.api_key = None
            return self._mock_analysis(claim)

    def _parse_response(self, content: str) -> dict:
        """Parse JSON response from model."""
        try:
            # Try to extract JSON if wrapped in markdown
            if "```json" in content:
                start = content.find("```json") + 7
                end = content.find("```", start)
                content = content[start:end].strip()
            elif "```" in content:
                start = content.find("```") + 3
                end = content.find("```", start)
                content = content[start:end].strip()

            return json.loads(content)
        except json.JSONDecodeError as e:
            self.logger.error("Failed to parse model response", error=str(e))
            import re

            verdict_match = re.search(r"\b(TRUE|FALSE|PARTIALLY_TRUE|UNVERIFIABLE)\b", content)
            confidence_match = re.search(r"\b([0-9]{1,3})\s*%\b", content)
            verdict = verdict_match.group(1) if verdict_match else (
                "PARTIALLY_TRUE" if re.search(r"\b[0-9]{1,3}\b", content) else "UNVERIFIABLE"
            )
            confidence = int(confidence_match.group(1)) if confidence_match else 60
            confidence = max(0, min(100, confidence))

            cleaned = re.sub(r"```(?:json)?", "", content).strip()
            return {
                "verdict": verdict,
                "confidence": confidence,
                "analysis": cleaned[:3000] if cleaned else "Model returned malformed JSON response.",
                "key_supporting_evidence": [],
                "key_contradicting_evidence": [],
                "caveats": "Response parsing fallback applied due to malformed JSON."
            }

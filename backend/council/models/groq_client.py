"""
Groq API Client for AI Council

Groq provides very fast inference for open-source models like Llama.
Free tier: 14,400 requests/day with Llama 3.3 70B
Sign up at: https://console.groq.com
"""

import json
from datetime import datetime
from typing import Optional
import httpx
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


class GroqClient(BaseModelClient):
    """
    Client for Groq API (free tier available).

    Supports models:
    - llama-3.3-70b-versatile (recommended)
    - llama-3.1-70b-versatile
    - mixtral-8x7b-32768
    """

    def __init__(self, model_id: str = "llama-3.3-70b-versatile"):
        self.model_id = model_id
        self.model_name = f"groq-{model_id}"
        self.api_key = settings.groq_api_key
        self.base_url = "https://api.groq.com/openai/v1"
        super().__init__()

    async def analyze(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> ModelAnalysis:
        """Analyze claim using Groq API."""

        # If no API key, return mock analysis
        if not self.api_key:
            self.logger.warning("No Groq API key configured, using mock analysis")
            return self._mock_analysis(claim)

        self.logger.info(
            "Starting Groq analysis",
            model=self.model_id,
            claim_length=len(claim)
        )

        prompt = self.build_prompt(claim, decomposition, evidence_pool)

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                json={
                    "model": self.model_id,
                    "messages": [
                            {
                                "role": "system",
                                "content": "You are an expert political analyst. Respond only with valid JSON."
                            },
                            {
                                "role": "user",
                                "content": prompt
                        }
                    ],
                    "temperature": 0.3,
                    "max_tokens": 2000,
                    "response_format": {"type": "json_object"},
                }
            )

                response.raise_for_status()
                result = response.json()

                # Extract and parse the response
                content = result["choices"][0]["message"]["content"]
                analysis_data = self._parse_response(content)

                self.logger.info(
                    "Groq analysis complete",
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
            self.logger.error("Groq analysis failed", error=str(e))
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
            # Heuristic fallback to avoid losing a useful analysis when JSON is malformed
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

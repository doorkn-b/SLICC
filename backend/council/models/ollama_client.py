"""
Ollama API Client for AI Council

Ollama runs models locally - completely free and private.
Install: https://ollama.ai
Usage: `ollama run llama3.2`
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


class OllamaClient(BaseModelClient):
    """
    Client for Ollama (local model runner - completely free).

    Supports any model available on Ollama:
    - llama3.2 (recommended for speed)
    - llama3.1:70b (best quality)
    - mistral
    - mixtral
    """

    def __init__(self, model_id: str = "llama3.2"):
        self.model_id = model_id
        self.model_name = f"ollama-{model_id}"
        base_url = settings.ollama_base_url or "http://localhost:11434"
        if not base_url.startswith(("http://", "https://")):
            base_url = f"http://{base_url}"
        self.base_url = base_url.rstrip("/")
        super().__init__()

    async def analyze(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> ModelAnalysis:
        """Analyze claim using local Ollama model."""

        self.logger.info(
            "Starting Ollama analysis",
            model=self.model_id,
            claim_length=len(claim)
        )

        prompt = self.build_prompt(claim, decomposition, evidence_pool)

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model_id,
                        "prompt": prompt,
                        "format": "json",
                        "stream": False,
                        "options": {
                            "temperature": 0.3,
                            "num_predict": 2000,
                        }
                    }
                )

                response.raise_for_status()
                result = response.json()

                # Extract and parse the response
                content = result["response"]
                analysis_data = self._parse_response(content)

                self.logger.info(
                    "Ollama analysis complete",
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

        except httpx.ConnectError:
            self.logger.warning(
                "Ollama not running - install from ollama.ai and run 'ollama serve'",
                model=self.model_id
            )
            return self._mock_analysis(claim)
        except Exception as e:
            self.logger.error("Ollama analysis failed", error=str(e))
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
